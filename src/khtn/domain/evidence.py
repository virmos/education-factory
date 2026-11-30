from datetime import datetime, timezone
from uuid import UUID, uuid4
from psycopg.types.json import Jsonb
from .errors import require
from .scope import authorize_student, authorize_class
from .content import snapshot

# A deliberately limited quarantine heuristic, not comprehensive detection.
# Every free-text ingress should call this shared function; logs store categories.
SENSITIVE=('sức khỏe','bệnh','thuốc','tâm lý','gia đình','kỷ luật','trầm cảm','chẩn đoán',
           'suc khoe','benh','thuoc','tam ly','gia dinh','ky luat','health','diagnosis','discipline','lười','kém thông minh')


def flagged(text):
    return any(term in text.casefold() for term in SENSITIVE)


def validate_assertions(assertions,content):
    concepts={n['id']:n for n in content['concepts']}
    require(1<=len(assertions)<=3,'ASSERTIONS_REQUIRED','Chọn từ một đến ba nhận định được xác nhận.')
    for a in assertions:
        require(set(a)=={'concept_id','direction','assertion_code','task_family','rubric_version','conditions','teacher_confirmed'},
                'ASSERTION_SCHEMA','Nhận định có trường không hợp lệ.')
        require(a['concept_id'] in concepts and a['direction'] in {'DIFFICULTY','UNDERSTANDS','NEUTRAL'},'ASSERTION_CONCEPT','Khái niệm hoặc hướng quan sát không hợp lệ.')
        require(a['teacher_confirmed'] is True,'REVIEW_REQUIRED','Giáo viên cần xác nhận nhận định.')
        expected={'DIFFICULTY':'not_demonstrated','UNDERSTANDS':'demonstrated','NEUTRAL':'not_observed'}[a['direction']]
        require(a['assertion_code']==expected,'ASSERTION_CODE','Mã nhận định không khớp hướng quan sát.')
        require(all(isinstance(a[k],str) and 0<len(a[k])<=100 for k in ['task_family','rubric_version','conditions']),
                'ASSERTION_CONTEXT','Thiếu ngữ cảnh tiêu chí, dạng bài hoặc điều kiện.')
        require(not any(flagged(a[k]) for k in ['task_family','rubric_version','conditions']),
                'SENSITIVE_CONTEXT','Ngữ cảnh nhận định chứa nội dung cần biên tập.')
    require(len({a['concept_id'] for a in assertions})==len(assertions),'ASSERTION_DUPLICATE','Mỗi khái niệm chỉ có một nhận định trong lần ghi nhận.')


def get_event(c,actor,event_id,action='read',lock=False):
    event=c.execute('SELECT * FROM evidence_events WHERE tenant_id=%s AND id=%s'+(' FOR UPDATE' if lock else ''),
                    (actor.tenant_id,event_id)).fetchone()
    require(bool(event),'NOT_FOUND','Không tìm thấy minh chứng.',404)
    authorize_student(c,actor,event['student_id'],event['class_id'],action)
    row=c.execute('SELECT * FROM evidence_revisions WHERE tenant_id=%s AND id=%s',
                  (actor.tenant_id,event['current_revision_id'])).fetchone()
    return event,row


def save(c,actor,payload,synthetic,source_event_id=None,source_kind='TEXT_OBSERVATION',approved=False):
    student_id,class_id=UUID(payload['student_id']),UUID(payload['class_id'])
    authorize_student(c,actor,student_id,class_id,'evidence')
    content=snapshot(c,payload['content_id'],synthetic)
    text=payload['text'].strip()
    require(bool(text) and len(text)<=500,'TEXT_REQUIRED','Nhập một quan sát tối đa 500 ký tự.')
    observed=datetime.fromisoformat(payload['observed_at'].replace('Z','+00:00'))
    require(observed.tzinfo is not None and observed<=datetime.now(timezone.utc),'OBSERVED_TIME','Thời gian quan sát phải có múi giờ và không ở tương lai.')
    assertions=payload.get('assertions',[])
    if approved:validate_assertions(assertions,content)
    require(not (approved and flagged(text)),'QUARANTINE_REQUIRED','Nội dung cần được biên tập trước khi phê duyệt.')
    event,revision=uuid4(),uuid4()
    status='APPROVED' if approved else 'QUARANTINED' if flagged(text) else 'NEEDS_REVIEW'
    c.execute('''INSERT INTO evidence_events(tenant_id,id,student_id,class_id,source_event_id,source_kind,current_revision_id)
        VALUES(%s,%s,%s,%s,%s,%s,%s)''',(actor.tenant_id,event,student_id,class_id,source_event_id or str(event),source_kind,revision))
    c.execute('''INSERT INTO evidence_revisions(tenant_id,id,event_id,revision,text,observed_at,author_id,
        status,assertions,content_id,reviewer_id,approved_at) VALUES(%s,%s,%s,1,%s,%s,%s,%s,%s,%s,%s,%s)''',
        (actor.tenant_id,revision,event,text,observed,actor.user_id,status,Jsonb(assertions if approved else []),
         payload['content_id'],actor.user_id if approved else None,datetime.now(timezone.utc) if approved else None))
    return {'id':str(event),'revision_id':str(revision),'version':1,'status':status,'student_id':str(student_id),'class_id':str(class_id)}


def revise(c,actor,event_id,payload,synthetic,command,source_correction=False):
    event,old=get_event(c,actor,event_id,'evidence',True)
    require(command!='correct' or event['source_kind']!='TEACHER_SCORED_RESULT' or source_correction,
        'RESULT_CORRECTION_REQUIRED','Kết quả đã nhập phải được sửa cùng minh chứng qua quy trình sửa kết quả.',409)
    require(event['version']==payload['expected_version'],'VERSION_CONFLICT','Minh chứng đã thay đổi. Hãy tải lại.',409)
    content=snapshot(c,old['content_id'],synthetic)
    text=payload.get('text',old['text']).strip()
    reason=payload.get('reason','').strip()
    require(not flagged(reason),'SENSITIVE_NOTE','Lý do chứa nội dung cần biên tập.')
    observed=datetime.fromisoformat(payload.get('observed_at',old['observed_at'].isoformat()).replace('Z','+00:00'))
    require(observed.tzinfo is not None and observed<=datetime.now(timezone.utc),'OBSERVED_TIME','Thời gian quan sát không hợp lệ.')
    assertions=[]
    if command=='approve':
        require(old['status']=='NEEDS_REVIEW','STATE_CONFLICT','Chỉ phê duyệt bản đang chờ xem xét.',409)
        require(text==old['text'] and observed==old['observed_at'],'REVISION_REQUIRED','Nội dung đổi phải được lưu thành bản mới.',409)
        status='APPROVED';assertions=payload['assertions'];validate_assertions(assertions,content)
    elif command=='correct':
        require(old['status']=='APPROVED' and bool(reason),'CORRECTION_REQUIRED','Cần minh chứng đã duyệt và lý do sửa.',409)
        status='APPROVED';assertions=payload['assertions'];validate_assertions(assertions,content)
    elif command=='revise':
        require(old['status'] in {'NEEDS_REVIEW','QUARANTINED'},'STATE_CONFLICT','Bản đã duyệt cần quy trình sửa minh chứng.',409)
        require(bool(reason),'REASON_REQUIRED','Cần ghi lý do thay đổi.')
        status='QUARANTINED' if flagged(text) else 'NEEDS_REVIEW'
    elif command in {'discard','revoke'}:
        require(bool(reason),'REASON_REQUIRED','Cần ghi lý do.')
        require((command=='revoke' and old['status']=='APPROVED') or (command=='discard' and old['status'] in {'NEEDS_REVIEW','QUARANTINED'}),
                'STATE_CONFLICT','Trạng thái minh chứng không phù hợp.',409)
        status='REVOKED' if command=='revoke' else 'DISCARDED'
    else:raise ValueError('Unknown evidence command')
    require(bool(text) and len(text)<=500,'TEXT_REQUIRED','Quan sát phải có từ 1 đến 500 ký tự.')
    require(status!='APPROVED' or not flagged(text),'QUARANTINE_REQUIRED','Nội dung cần biên tập trước khi phê duyệt.')
    revision=uuid4();version=event['version']+1
    c.execute('''INSERT INTO evidence_revisions(tenant_id,id,event_id,revision,text,observed_at,author_id,
      status,assertions,content_id,reviewer_id,approved_at,reason,replaces) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)''',
      (actor.tenant_id,revision,event_id,version,text,observed,actor.user_id,status,Jsonb(assertions),old['content_id'],
       actor.user_id if status=='APPROVED' else None,datetime.now(timezone.utc) if status=='APPROVED' else None,reason,old['id']))
    c.execute('UPDATE evidence_events SET current_revision_id=%s,version=%s WHERE tenant_id=%s AND id=%s',
              (revision,version,actor.tenant_id,event_id))
    c.execute('UPDATE evidence_dependencies SET stale=true WHERE tenant_id=%s AND revision_id=%s',
              (actor.tenant_id,old['id']))
    return {'id':str(event_id),'revision_id':str(revision),'version':version,'status':status,'student_id':str(event['student_id'])}
