from datetime import datetime,timezone
from uuid import UUID,uuid4
from psycopg.types.json import Jsonb
from .errors import require
from .scope import authorize_class,authorize_student,Principal
from .evidence import flagged,get_event
from .trends import project


def assignees(c,actor,class_id):
    authorize_class(c,actor,class_id,'assign')
    return c.execute('''SELECT DISTINCT u.id,u.display_name FROM users u JOIN memberships m
      ON m.tenant_id=u.tenant_id AND m.user_id=u.id WHERE u.tenant_id=%s AND m.class_id=%s
      AND u.active AND m.revoked_at IS NULL AND m.starts_at<=now() AND now()<m.ends_at
      AND 'instruct'=ANY(m.actions) AND 'evidence'=ANY(m.actions) ORDER BY u.display_name,u.id''',
      (actor.tenant_id,class_id)).fetchall()


def assign(c,actor,payload,synthetic):
    class_id=UUID(payload['class_id']);authorize_class(c,actor,class_id,'assign')
    assignee=UUID(payload['assignee_id'])
    require(assignee in {u['id'] for u in assignees(c,actor,class_id)},'ASSIGNEE_SCOPE','Người nhận chưa có quyền thực hiện trong lớp.',409)
    due=datetime.fromisoformat(payload['due_at'].replace('Z','+00:00'))
    require(due>datetime.now(timezone.utc),'DUE_TIME','Thời hạn cần ở tương lai.')
    purpose=payload['purpose'].strip();require(bool(purpose) and not flagged(purpose),'PURPOSE','Mô tả mục đích học tập phù hợp.')
    projection=project(c,actor,class_id,UUID(payload['attempt_id']),synthetic)
    require(projection['query_hash']==payload['query_hash'],'GROUP_STALE','Nguồn nhóm đã thay đổi. Tải lại nhóm trước khi giao.',409)
    group=next((q for q in projection['concepts'] if q['concept_id']==payload['concept_id']),None)
    require(group is not None,'CONCEPT','Nhóm không thuộc lần đánh giá.')
    selected=payload['student_ids'];require(len(selected)==len(set(selected)) and set(selected)<=set(group['members']),'GROUP_MEMBERS','Thành viên không khớp nhóm cần kiểm tra.',409)
    members=[]
    for sid in selected:
        student=authorize_student(c,actor,UUID(sid),class_id,'assign')
        cells=[cell for cell in group['cells'] if cell['student_id']==sid and cell['direction']=='DIFFICULTY']
        members.append({'student_id':sid,'external_id':student['external_id'],'sources':cells})
    job=uuid4()
    c.execute('''INSERT INTO team_assignments(tenant_id,id,class_id,attempt_id,concept_id,query_hash,member_snapshot,
       requester_id,assignee_id,purpose,due_at,state) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'OPEN')''',
       (actor.tenant_id,job,class_id,UUID(payload['attempt_id']),payload['concept_id'],payload['query_hash'],Jsonb(members),actor.user_id,assignee,purpose,due))
    return {'id':str(job),'version':1,'state':'OPEN','members':len(members)}


def get(c,actor,assignment_id,lock=False):
    row=c.execute('SELECT * FROM team_assignments WHERE tenant_id=%s AND id=%s'+(' FOR UPDATE' if lock else ''),
                  (actor.tenant_id,assignment_id)).fetchone()
    require(bool(row),'NOT_FOUND','Không tìm thấy phân công.',404)
    authorize_class(c,actor,row['class_id'],'instruct')
    require(actor.user_id in {row['requester_id'],row['assignee_id']},'NOT_FOUND','Không tìm thấy phân công trong phạm vi.',404)
    row['source_stale']=c.execute('''SELECT EXISTS(SELECT 1 FROM evidence_dependencies
      WHERE tenant_id=%s AND dependent_kind='assignment' AND dependent_id=%s AND stale) AS stale''',
      (actor.tenant_id,assignment_id)).fetchone()['stale']
    return row


def transition(c,actor,assignment_id,expected,command,reason,contributions):
    row=get(c,actor,assignment_id,True)
    require(row['version']==expected,'VERSION_CONFLICT','Phân công đã thay đổi. Hãy tải lại.',409)
    require(not flagged(reason),'SENSITIVE_NOTE','Lý do cần biên tập.')
    allowed={'accept':('OPEN','ACCEPTED'),'decline':('OPEN','DECLINED'),'complete':('ACCEPTED','COMPLETED')}
    if command=='cancel':
        require(actor.user_id==row['requester_id'] and row['state'] in {'OPEN','ACCEPTED'},'STATE_CONFLICT','Chỉ người giao có thể hủy phân công đang mở.',409)
        state='CANCELLED'
    else:
        require(command in allowed and actor.user_id==row['assignee_id'],'ACTION_SCOPE','Chỉ người nhận thực hiện được thao tác này.',403)
        old,state=allowed[command];require(row['state']==old,'STATE_CONFLICT','Trạng thái phân công không phù hợp.',409)
    if command in {'decline','cancel'}:require(bool(reason.strip()),'REASON_REQUIRED','Cần ghi lý do.')
    if command!='complete':require(not contributions,'CONTRIBUTION_STATE','Chỉ trả minh chứng khi hoàn tất.',409)
    if command=='complete':
        member_ids={m['student_id'] for m in row['member_snapshot']}
        require(len(contributions)==len(member_ids) and {x['student_id'] for x in contributions}==member_ids,
                'MEMBER_RESULTS','Cần ghi trạng thái cho từng thành viên đã giao, không thêm người ngoài nhóm.')
        # Serialize dependency registration with corrections, in a stable lock order.
        ids=sorted({UUID(ident) for result in contributions for ident in result['evidence_ids']})
        if ids:
            c.execute('SELECT id FROM evidence_events WHERE tenant_id=%s AND id=ANY(%s) ORDER BY id FOR UPDATE',
                      (actor.tenant_id,ids)).fetchall()
        used=set()
        for result in contributions:
            result['sources']=[]
            sid=UUID(result['student_id']);authorize_student(c,actor,sid,row['class_id'],'evidence')
            require(not flagged(result['note']),'SENSITIVE_NOTE','Ghi chú cần biên tập.')
            if result['status'] in {'ABSENT','NOT_OBSERVED'}:
                require(not result['evidence_ids'],'ABSENCE_EVIDENCE','Chưa quan sát không được mang kết quả đạt được.')
            else:
                require(result['evidence_ids'],'EVIDENCE_REQUIRED','Kết quả hoàn tất cần minh chứng đã xác nhận.')
                for ident in result['evidence_ids']:
                    require(ident not in used,'DUPLICATE_SOURCE','Nguồn bị lặp.');used.add(ident)
                    event,r=get_event(c,actor,UUID(ident),'evidence')
                    require(event['student_id']==sid and event['class_id']==row['class_id'] and r['status']=='APPROVED' and
                        r['observed_at']>=row['created_at'] and any(a['concept_id']==row['concept_id'] for a in r['assertions']),
                        'CONTRIBUTION_SOURCE','Minh chứng chưa đúng học sinh, thời điểm hoặc khái niệm.',409)
                    result['sources'].append({'evidence_id':str(event['id']),'revision_id':str(r['id'])})
                    c.execute('''INSERT INTO evidence_dependencies(tenant_id,revision_id,dependent_kind,dependent_id)
                      VALUES(%s,%s,'assignment',%s) ON CONFLICT DO NOTHING''',
                      (actor.tenant_id,r['id'],assignment_id))
    c.execute('''UPDATE team_assignments SET state=%s,version=version+1,response_reason=%s,contributions=%s,updated_at=now()
       WHERE tenant_id=%s AND id=%s''',(state,reason,Jsonb(contributions),actor.tenant_id,assignment_id))
    return {'id':str(assignment_id),'state':state,'version':expected+1}
