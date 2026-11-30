"""Narrow deterministic clauses, validated per assertion and reporting period."""
from datetime import datetime,date,time,timedelta,timezone
from zoneinfo import ZoneInfo
from uuid import UUID
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from .errors import require,DomainError
from .scope import authorize_student
from .content import snapshot
from khtn.governance.acceptance import digest

PREDICATES={'demonstrated','needs-practice','improved'}


class ClaimReference(BaseModel):
    model_config=ConfigDict(extra='forbid')
    event_id:UUID
    revision_id:UUID
    assertion_index:int=Field(ge=0,strict=True)


class Claim(BaseModel):
    model_config=ConfigDict(extra='forbid')
    predicate:Literal['demonstrated','needs-practice','improved']
    concept_id:str=Field(min_length=1,max_length=100)
    references:list[ClaimReference]=Field(min_length=1,max_length=2)
    variant:Literal['observed-v1']


def validate_shape(clauses):
    try:
        return [Claim.model_validate(item).model_dump(mode='json') for item in clauses]
    except (ValidationError,TypeError):
        raise DomainError('CLAUSE_SCHEMA','Nhận định hoặc nguồn tham chiếu không hợp lệ.',422) from None


def period(start,end,tz):
    start,end=date.fromisoformat(str(start)),date.fromisoformat(str(end))
    require(start<=end,'PERIOD_INVALID','Khoảng báo cáo không hợp lệ.')
    zone=ZoneInfo(tz)
    return datetime.combine(start,time.min,zone).astimezone(timezone.utc),datetime.combine(end+timedelta(days=1),time.min,zone).astimezone(timezone.utc)


def compile_clauses(c,actor,student_id,class_id,start,end,clauses,synthetic):
    clauses=validate_shape(clauses)
    authorize_student(c,actor,student_id,class_id,'comment')
    tz=c.execute('SELECT timezone FROM tenants WHERE id=%s',(actor.tenant_id,)).fetchone()['timezone']
    begin,finish=period(start,end,tz);sentences=[];references=[]
    require(len(clauses)<=8,'CLAUSE_LIMIT','Tối đa tám ý trong nhận xét.')
    for clause in clauses:
        require(set(clause)=={'predicate','concept_id','references','variant'},'CLAUSE_SCHEMA','Không hỗ trợ trường hoặc câu văn tự do trong nhận xét.')
        pred=clause['predicate'];concept=clause['concept_id']
        require(pred in PREDICATES and clause['variant']=='observed-v1','PREDICATE_INVALID','Loại nhận định hoặc mẫu diễn đạt chưa được hỗ trợ.')
        refs=clause['references'];require(len(refs)==(2 if pred=='improved' else 1),'CLAIM_REFERENCES','Số nguồn không phù hợp với nhận định.')
        events=[];assertions=[];title=None
        for ref in refs:
            require(set(ref)=={'event_id','revision_id','assertion_index'},'REFERENCE_SCHEMA','Nguồn minh chứng không hợp lệ.')
            row=c.execute('''SELECT e.student_id,e.class_id,e.source_event_id,e.id AS event_id,r.* FROM evidence_events e
                JOIN evidence_revisions r ON r.tenant_id=e.tenant_id AND r.id=e.current_revision_id
                WHERE e.tenant_id=%s AND e.id=%s AND r.id=%s''',(actor.tenant_id,UUID(ref['event_id']),UUID(ref['revision_id']))).fetchone()
            require(bool(row) and row['student_id']==student_id and row['class_id']==class_id and row['status']=='APPROVED',
                    'EVIDENCE_NOT_CURRENT','Nguồn không còn được duyệt hoặc không thuộc học sinh này.',409)
            require(begin<=row['observed_at']<finish,'EVIDENCE_OUTSIDE_PERIOD','Nguồn nằm ngoài kỳ báo cáo.')
            idx=ref['assertion_index'];require(isinstance(idx,int) and 0<=idx<len(row['assertions']),'ASSERTION_REFERENCE','Nhận định tham chiếu không tồn tại.')
            a=row['assertions'][idx]
            require(a['concept_id']==concept and a['teacher_confirmed'] is True,'CLAIM_CONCEPT','Nguồn không xác nhận đúng khái niệm này.')
            content=snapshot(c,row['content_id'],synthetic)
            title=next(n['title'] for n in content['concepts'] if n['id']==concept).lower()
            events.append(row);assertions.append(a);references.append({'revision_id':str(row['id']),'assertion':a})
        dates=[r['observed_at'].astimezone(ZoneInfo(tz)).strftime('%d/%m/%Y') for r in events]
        if pred=='demonstrated':
            require(assertions[0]['direction']=='UNDERSTANDS','CLAIM_DIRECTION','Nguồn chưa thể hiện kết quả đạt được.')
            sentences.append(f"Ở lần quan sát ngày {dates[0]}, em đã thể hiện được kỹ năng {title}.")
        elif pred=='needs-practice':
            require(assertions[0]['direction']=='DIFFICULTY','CLAIM_DIRECTION','Nguồn chưa ghi nhận khó khăn này.')
            # Later positive evidence for the same concept makes a blanket
            # difficulty sentence inappropriate; require teacher reconciliation.
            newer=c.execute('''SELECT r.assertions FROM evidence_events e JOIN evidence_revisions r
                ON r.tenant_id=e.tenant_id AND r.id=e.current_revision_id WHERE e.tenant_id=%s AND e.student_id=%s
                AND e.class_id=%s AND r.status='APPROVED' AND r.observed_at>=%s AND r.observed_at<%s''',
                (actor.tenant_id,student_id,class_id,events[0]['observed_at'],finish)).fetchall()
            require(not any(a['concept_id']==concept and a['direction']=='UNDERSTANDS' for r in newer for a in r['assertions']),
                    'CONFLICTING_EVIDENCE','Có minh chứng đạt được mới hơn; cần đối chiếu trước khi dùng nhận định khó khăn.')
            sentences.append(f"Ở lần quan sát ngày {dates[0]}, em chưa thể hiện được kỹ năng {title}; cần kiểm tra lại kỹ năng này.")
        else:
            before,after=events;a,b=assertions
            require(a['direction']=='DIFFICULTY' and b['direction']=='UNDERSTANDS','CLAIM_DIRECTION','Thay đổi cần khó khăn trước và thể hiện được sau.')
            require(before['source_event_id']!=after['source_event_id'] and before['observed_at']<after['observed_at'],
                    'COMPARISON_ORDER','Hai quan sát phải độc lập và đúng thứ tự thời gian.')
            require(all(a[k]==b[k] and a[k] not in {'unknown','unspecified'} for k in ['task_family','rubric_version','conditions']),
                    'INCOMPARABLE','Hai quan sát chưa có dạng bài, tiêu chí và điều kiện tương đương.')
            sentences.append(f"Ở lần kiểm tra ngày {dates[0]}, em chưa thể hiện được kỹ năng {title}; ở lần kiểm tra cùng dạng ngày {dates[1]}, em đã thực hiện được.")
    text=' '.join(sentences)
    return {'rendered_text':text,'rendered_hash':digest(text),'evidence_hash':digest(references),'references':references}


def propose(c,actor,student_id,class_id,start,end,synthetic):
    tz=c.execute('SELECT timezone FROM tenants WHERE id=%s',(actor.tenant_id,)).fetchone()['timezone']
    begin,finish=period(start,end,tz)
    rows=c.execute('''SELECT e.id AS event_id,r.* FROM evidence_events e JOIN evidence_revisions r
        ON r.tenant_id=e.tenant_id AND r.id=e.current_revision_id WHERE e.tenant_id=%s AND e.student_id=%s
        AND e.class_id=%s AND r.status='APPROVED' AND r.observed_at>=%s AND r.observed_at<%s
        ORDER BY r.observed_at DESC,r.id''',(actor.tenant_id,student_id,class_id,begin,finish)).fetchall()
    by_concept={}
    for r in rows:
        for idx,a in enumerate(r['assertions']):by_concept.setdefault(a['concept_id'],[]).append((r,idx,a))
    clauses=[]
    def ref(r,idx):return {'event_id':str(r['event_id']),'revision_id':str(r['id']),'assertion_index':idx}
    for concept,items in by_concept.items():
        latest,index,a=items[0]
        if a['direction']=='NEUTRAL':continue
        clause={'predicate':'demonstrated' if a['direction']=='UNDERSTANDS' else 'needs-practice','concept_id':concept,'references':[ref(latest,index)],'variant':'observed-v1'}
        if a['direction']=='UNDERSTANDS':
            for earlier,idx,b in items[1:]:
                candidate={**clause,'predicate':'improved','references':[ref(earlier,idx),ref(latest,index)]}
                try:compile_clauses(c,actor,student_id,class_id,start,end,[candidate],synthetic)
                except DomainError:continue
                clause=candidate;break
        try:compile_clauses(c,actor,student_id,class_id,start,end,[clause],synthetic)
        except DomainError:continue
        clauses.append(clause)
    return clauses[:8]
