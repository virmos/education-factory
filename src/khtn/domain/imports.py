from __future__ import annotations
import csv
from datetime import datetime, timedelta, timezone
import hashlib
import io
import unicodedata
from uuid import UUID,uuid4
from psycopg.types.json import Jsonb
from .errors import require
from .scope import authorize_class
from .content import snapshot
from .evidence import save as save_evidence,flagged
from khtn.governance.acceptance import digest

HEADERS=['external_student_id','question_id','criterion_id','outcome_code','recorded_answer','recorded_unit','scoring_source']
VI_HEADERS=['Mã học sinh','Câu hỏi','Tiêu chí chấm','Kết quả chấm','Câu trả lời','Đơn vị','Nguồn chấm']
VI_OUTCOMES={'đã làm được':'UNDERSTANDS','chưa làm được':'DIFFICULTY','chưa đủ thông tin':'NEUTRAL'}
PROFILE='teacher-scored-csv-v1'


def resolve_vietnamese_outcome(value, question):
    direction=VI_OUTCOMES.get(value.casefold())
    if direction is None:return value
    matches=[code for code,item in question['outcomes'].items() if item['direction']==direction]
    return matches[0] if len(matches)==1 else None


def attempt(c,actor,attempt_id,lock=False):
    if lock:
        # Immutable assessment rows have no UPDATE grant. Serialize commits by
        # tenant/attempt identity without granting mutation privileges to lock.
        c.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))',(str(actor.tenant_id)+':'+str(attempt_id),))
    row=c.execute('SELECT * FROM assessment_attempts WHERE tenant_id=%s AND id=%s',
                  (actor.tenant_id,attempt_id)).fetchone()
    require(bool(row),'NOT_FOUND','Không tìm thấy lần đánh giá.',404)
    authorize_class(c,actor,row['class_id'],'import')
    return row


def parse(c,actor,assessment,source,synthetic):
    require(len(source.encode())<=5*1024*1024,'FILE_TOO_LARGE','Tệp vượt quá 5 MiB.',413)
    content=snapshot(c,assessment['content_id'],synthetic)
    questions={q['id']:q for q in content['assessment']['questions']}
    roster={r['external_id']:r for r in c.execute('''SELECT s.id,s.external_id FROM students s JOIN enrollments e
        ON e.tenant_id=s.tenant_id AND e.student_id=s.id WHERE s.tenant_id=%s AND e.class_id=%s
        AND e.starts_at<=%s AND %s<e.ends_at''',(actor.tenant_id,assessment['class_id'],assessment['administered_at'],assessment['administered_at']))}
    source=unicodedata.normalize('NFC',source.lstrip('\ufeff'))
    reader=csv.DictReader(io.StringIO(source,newline=''))
    localized=reader.fieldnames==VI_HEADERS
    if localized:reader.fieldnames=HEADERS
    issues=[];rows=[];seen=set();supplied_cells=set()
    if reader.fieldnames!=HEADERS:
        return {'rows':[],'issues':[{'row':1,'field':'headers','code':'HEADERS','message':'Tên hoặc thứ tự cột chưa đúng. Hãy dùng tệp CSV mẫu và giữ nguyên dòng tên cột.'}],
                'supplied':0,'valid':0,'invalid':1,'missing':len(roster)*len(questions),'canonical_hash':digest([]),'source':source}
    for line,raw in enumerate(reader,2):
        require(line<=10001,'ROW_LIMIT','Tệp vượt quá 10.000 dòng.',413)
        errors=[]
        def err(field,code,message):errors.append({'row':line,'field':field,'code':code,'message':message})
        if None in raw or any(v is None for v in raw.values()):
            err('row','CELL_COUNT','Số ô không khớp tiêu đề.')
        row={k:(raw.get(k) or '').strip() for k in HEADERS}
        if localized:
            row['scoring_source']={'giáo viên':'teacher','nhà trường':'school'}.get(row['scoring_source'].casefold(),row['scoring_source'])
            q_code = row['question_id'].strip().casefold()
            for idx, q_item in enumerate(content.get('assessment', {}).get('questions', []), 1):
                if q_code in (f"câu {idx}", f"cau {idx}", f"câu hỏi {idx}"):
                    row['question_id'] = q_item['id']
                    break
            crit_name = row['criterion_id'].strip().casefold()
            for c_item in content.get('concepts', []):
                if crit_name in (c_item['title'].strip().casefold(), c_item['id'].casefold()):
                    row['criterion_id'] = c_item['id']
                    break
        q=questions.get(row['question_id']);student=roster.get(row['external_student_id'])
        if not student:err('external_student_id','STUDENT_SCOPE','Mã học sinh không thuộc lớp tại thời điểm đánh giá.')
        if not q:err('question_id','QUESTION','Câu hỏi không thuộc bản đánh giá.')
        ambiguous_outcome=False
        if localized and q:
            mapped=resolve_vietnamese_outcome(row['outcome_code'],q)
            if mapped is None:
                ambiguous_outcome=True
                err('outcome_code','OUTCOME_MAPPING','Không xác định được duy nhất kết quả chấm. Hãy dùng mã kết quả do nhà trường cung cấp.')
            else:row['outcome_code']=mapped
        if q:
            if row['criterion_id']!=q['criterion_id']:err('criterion_id','CRITERION','Tiêu chí không thuộc câu hỏi.')
            if not ambiguous_outcome and row['outcome_code'] not in q['outcomes']:err('outcome_code','OUTCOME','Mã kết quả chưa được định nghĩa.')
            if row['recorded_unit'] not in q['allowed_units']:err('recorded_unit','UNIT_NOT_ALLOWED','Đơn vị không nằm trong danh sách được hỗ trợ.')
        if row['scoring_source'] not in {'teacher','school'}:err('scoring_source','SCORING_SOURCE','Chỉ nhận kết quả đã được giáo viên/nhà trường chấm.')
        if any(v.lstrip().startswith(('=','+','-','@','\t','\r')) for v in row.values()):err('row','FORMULA','Không nhận công thức trong trường nhập điểm.')
        if any(len(v)>500 for v in row.values()):err('row','TEXT_LIMIT','Nội dung ô quá dài.')
        if any(flagged(v) for v in row.values()):err('row','QUARANTINE','Nội dung cần biên tập trước khi nhập.')
        key=(row['external_student_id'],row['question_id'],row['criterion_id'])
        if key in seen:err('row','DUPLICATE_ROW','Trùng học sinh/câu hỏi/tiêu chí.')
        seen.add(key)
        if student and q and row['criterion_id']==q['criterion_id']:supplied_cells.add(key)
        rows.append({'line':line,'values':row,'student_id':str(student['id']) if student else None,'issues':errors})
        issues.extend(errors)
    if not rows:issues.append({'row':1,'field':'file','code':'EMPTY_FILE','message':'Tệp chưa có kết quả.'})
    canonical=sorted([r['values'] for r in rows],key=lambda r:(r['external_student_id'],r['question_id'],r['criterion_id']))
    return {'rows':rows,'issues':issues,'supplied':len(rows),'valid':sum(not r['issues'] for r in rows),
            'invalid':sum(bool(r['issues']) for r in rows) or (1 if issues else 0),'missing':len(roster)*len(questions)-len(supplied_cells),
            'canonical_hash':digest(canonical),'source':source}


def preview(c,actor,attempt_id,filename,source,synthetic,replaces=None,corrections=None):
    assessment=attempt(c,actor,attempt_id)
    parsed=parse(c,actor,assessment,source,synthetic)
    preview_id=uuid4();version=1
    if replaces:
        old=get_preview(c,actor,replaces,True)
        require(old['state'] in {'VALID','INVALID'},'PREVIEW_STATE','Bản xem trước không còn sửa được.',409)
        version=old['version']+1
        c.execute("UPDATE import_previews SET state='SUPERSEDED' WHERE tenant_id=%s AND id=%s",(actor.tenant_id,replaces))
    state='INVALID' if parsed['issues'] else 'VALID'
    c.execute('''INSERT INTO import_previews(tenant_id,id,attempt_id,class_id,author_id,filename,source_sha256,
       canonical_hash,parser_version,profile_version,version,state,payload,corrections,replaces,expires_at)
       VALUES(%s,%s,%s,%s,%s,%s,%s,%s,'csv-v1',%s,%s,%s,%s,%s,%s,%s)''',
       (actor.tenant_id,preview_id,attempt_id,assessment['class_id'],actor.user_id,filename,hashlib.sha256(source.encode()).hexdigest(),
        parsed['canonical_hash'],PROFILE,version,state,Jsonb(parsed),Jsonb(corrections or []),replaces,datetime.now(timezone.utc)+timedelta(hours=2)))
    return public_preview(get_preview(c,actor,preview_id))


def get_preview(c,actor,preview_id,lock=False):
    row=c.execute('SELECT * FROM import_previews WHERE tenant_id=%s AND id=%s'+(' FOR UPDATE' if lock else ''),
                  (actor.tenant_id,preview_id)).fetchone()
    require(bool(row),'NOT_FOUND','Không tìm thấy bản xem trước.',404)
    authorize_class(c,actor,row['class_id'],'import')
    return row


def public_preview(row):
    p=row['payload']
    return {'id':str(row['id']),'attempt_id':str(row['attempt_id']),'class_id':str(row['class_id']),'version':row['version'],
            'state':row['state'],'filename':row['filename'],'source_sha256':row['source_sha256'],'canonical_hash':row['canonical_hash'],
            'supplied':p['supplied'],'valid':p['valid'],'invalid':p['invalid'],'missing':p['missing'],'issues':p['issues'],
            'rows':p['rows'],'corrections':row['corrections'],'expires_at':row['expires_at'].isoformat()}


def correct_preview(c,actor,preview_id,expected,corrections,synthetic):
    old=get_preview(c,actor,preview_id,True)
    require(old['version']==expected,'VERSION_CONFLICT','Bản xem trước đã thay đổi.',409)
    reader=csv.DictReader(io.StringIO(old['payload']['source']))
    headers=reader.fieldnames
    localized=headers==VI_HEADERS
    rows=list(reader)
    require(not any(i['code'] in {'HEADERS','CELL_COUNT'} for i in old['payload']['issues']),'CORRECTION_FILE_SHAPE','Hãy sửa cấu trúc cột trong tệp và tải lại trước khi sửa ô.',409)
    history=list(old['corrections'])
    for correction in corrections:
        line,field,value,reason=correction['row'],correction['field'],correction['value'],correction['reason']
        require(2<=line<=len(rows)+1 and field in HEADERS and bool(reason.strip()),'CORRECTION_INVALID','Dòng, trường hoặc lý do sửa không hợp lệ.')
        require(not flagged(reason),'SENSITIVE_NOTE','Lý do cần biên tập.')
        source_field=VI_HEADERS[HEADERS.index(field)] if localized else field
        before=rows[line-2][source_field];rows[line-2][source_field]=value
        history.append({'row':line,'field':field,'before':before,'after':value,'reason':reason})
    stream=io.StringIO(newline='');writer=csv.DictWriter(stream,fieldnames=headers);writer.writeheader();writer.writerows(rows)
    return preview(c,actor,old['attempt_id'],old['filename'],stream.getvalue(),synthetic,preview_id,history)


def commit(c,actor,preview_id,expected,source_hash,synthetic):
    row=get_preview(c,actor,preview_id,True)
    require(row['version']==expected and row['source_sha256']==source_hash,'PREVIEW_CHANGED','Bản xem trước đã thay đổi.',409)
    require(row['expires_at']>datetime.now(timezone.utc),'PREVIEW_EXPIRED','Bản xem trước đã hết hạn.',409)
    require(row['state'] in {'VALID','COMMITTED'} and not row['payload']['issues'],'PREVIEW_HAS_ERRORS','Sửa toàn bộ dòng lỗi trước khi xác nhận.',409)
    assessment=attempt(c,actor,row['attempt_id'],True)
    # Revalidate all scope and mappings at commit, not only when previewed.
    parsed=parse(c,actor,assessment,row['payload']['source'],synthetic)
    require(not parsed['issues'] and parsed['canonical_hash']==row['canonical_hash'],'PREVIEW_STALE','Nguồn hoặc ánh xạ thay đổi. Tạo bản xem trước mới.',409)
    content=snapshot(c,assessment['content_id'],synthetic);questions={q['id']:q for q in content['assessment']['questions']}
    created=0;replayed=0
    for item in parsed['rows']:
        v=item['values'];sid=UUID(item['student_id'])
        old=c.execute('''SELECT k.*,r.payload_hash FROM result_keys k JOIN result_revisions r
            ON r.tenant_id=k.tenant_id AND r.id=k.current_revision_id
            WHERE k.tenant_id=%s AND k.attempt_id=%s AND k.student_id=%s AND k.question_id=%s AND k.criterion_id=%s''',
            (actor.tenant_id,assessment['id'],sid,v['question_id'],v['criterion_id'])).fetchone()
        h=digest(v)
        if old:
            require(old['payload_hash']==h,'RESULT_CONFLICT','Kết quả đã có nội dung khác; dùng quy trình sửa có lý do.',409)
            replayed+=1;continue
        question=questions[v['question_id']];outcome=question['outcomes'][v['outcome_code']]
        assertion={'concept_id':question['concept_id'],**outcome,'task_family':question['task_family'],
                   'rubric_version':question['rubric_version'],'conditions':'teacher-scored-assessment','teacher_confirmed':True}
        key,rev=uuid4(),uuid4()
        event=save_evidence(c,actor,{'student_id':str(sid),'class_id':str(assessment['class_id']),'content_id':assessment['content_id'],
            'text':f"{v['question_id']} · {v['outcome_code']} · {v['recorded_answer']} {v['recorded_unit']}",
            'observed_at':assessment['administered_at'].isoformat(),'assertions':[assertion]},synthetic,
            source_event_id=f"result:{assessment['id']}:{sid}:{v['question_id']}:{v['criterion_id']}",source_kind='TEACHER_SCORED_RESULT',approved=True)
        c.execute('''INSERT INTO result_keys(tenant_id,id,attempt_id,class_id,student_id,question_id,criterion_id,current_revision_id)
            VALUES(%s,%s,%s,%s,%s,%s,%s,%s)''',(actor.tenant_id,key,assessment['id'],assessment['class_id'],sid,v['question_id'],v['criterion_id'],rev))
        c.execute('''INSERT INTO result_revisions(tenant_id,id,key_id,import_id,source_line,payload,payload_hash,evidence_id,author_id,evidence_revision_id)
            VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)''',(actor.tenant_id,rev,key,preview_id,item['line'],Jsonb(v),h,UUID(event['id']),actor.user_id,UUID(event['revision_id'])))
        created+=1
    c.execute("UPDATE import_previews SET state='COMMITTED' WHERE tenant_id=%s AND id=%s",(actor.tenant_id,preview_id))
    return {'id':str(preview_id),'state':'COMMITTED','supplied':parsed['supplied'],'valid':parsed['valid'],'invalid':0,
            'missing':parsed['missing'],'created':created,'replayed':replayed,'canonical_hash':row['canonical_hash'],'source_sha256':row['source_sha256'],'profile_version':PROFILE}
