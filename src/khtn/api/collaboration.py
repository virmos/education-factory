from typing import Literal
from uuid import UUID
from fastapi import APIRouter,Request,Query
from pydantic import Field,AwareDatetime
from .auth import principal
from .evidence import Strict
from khtn.domain import collaboration as domain
from khtn.domain.scope import authorize_class
from khtn.governance.authorization import authorize_processing
from khtn.persistence.commands import execute_command
from khtn.domain.scope import authorize_student
from khtn.domain.errors import require
router=APIRouter(prefix='/api/v1')


class Assignment(Strict):
    class_id:UUID
    attempt_id:UUID
    concept_id:str=Field(min_length=1,max_length=80)
    query_hash:str=Field(pattern='^[a-f0-9]{64}$')
    student_ids:list[UUID]=Field(min_length=1,max_length=100)
    assignee_id:UUID
    due_at:AwareDatetime
    purpose:str=Field(min_length=1,max_length=300)


class Contribution(Strict):
    student_id:UUID
    status:Literal['OBSERVED','ABSENT','NOT_OBSERVED']
    evidence_ids:list[UUID]=Field(default_factory=list,max_length=10)
    note:str=Field(default='',max_length=300)


class Transition(Strict):
    expected_version:int=Field(ge=1)
    reason:str=Field(default='',max_length=300)
    contributions:list[Contribution]=Field(default_factory=list,max_length=100)


@router.get('/classes/{class_id}/assignees')
def assignees(class_id:UUID,request:Request):
    actor=principal(request)
    with request.app.state.db.transaction(actor) as c:
        authorize_processing(c,actor,request.app.state.settings,'school-instruction',class_id)
        return {'items':domain.assignees(c,actor,class_id)}


@router.post('/assignments')
def assign(body:Assignment,request:Request):
    actor=principal(request)
    with request.app.state.db.transaction(actor) as c:
        authorize_processing(c,actor,request.app.state.settings,'school-instruction',body.class_id)
        return execute_command(c,actor,'ASSIGNMENT_CREATE',request.headers.get('idempotency-key'),body.model_dump(mode='json'),request.state.request_id,
            lambda:domain.assign(c,actor,body.model_dump(mode='json'),request.app.state.settings.mode=='synthetic'))


@router.get('/assignments')
def inbox(class_id:UUID,request:Request):
    actor=principal(request)
    with request.app.state.db.transaction(actor) as c:
        authorize_class(c,actor,class_id,'instruct');authorize_processing(c,actor,request.app.state.settings,'school-instruction',class_id)
        return {'items':c.execute('''SELECT a.*,u.display_name AS assignee_name,r.display_name AS requester_name FROM team_assignments a
          JOIN users u ON u.tenant_id=a.tenant_id AND u.id=a.assignee_id JOIN users r ON r.tenant_id=a.tenant_id AND r.id=a.requester_id
          WHERE a.tenant_id=%s AND a.class_id=%s AND (a.assignee_id=%s OR a.requester_id=%s) ORDER BY a.created_at DESC LIMIT 100''',
          (actor.tenant_id,class_id,actor.user_id,actor.user_id)).fetchall()}


@router.get('/assignments/{assignment_id}')
def detail(assignment_id:UUID,request:Request):
    actor=principal(request)
    with request.app.state.db.transaction(actor) as c:
        row=domain.get(c,actor,assignment_id);authorize_processing(c,actor,request.app.state.settings,'school-instruction',row['class_id'])
        return row


@router.post('/assignments/{assignment_id}/{command}')
def transition(assignment_id:UUID,command:Literal['accept','decline','complete','cancel'],body:Transition,request:Request):
    actor=principal(request)
    with request.app.state.db.transaction(actor) as c:
        row=domain.get(c,actor,assignment_id);authorize_processing(c,actor,request.app.state.settings,'school-instruction',row['class_id'])
        return execute_command(c,actor,'ASSIGNMENT_'+command.upper()+':'+str(assignment_id),request.headers.get('idempotency-key'),body.model_dump(mode='json'),request.state.request_id,
            lambda:domain.transition(c,actor,assignment_id,body.expected_version,command,body.reason,[x.model_dump(mode='json') for x in body.contributions]))


@router.get('/assignments/{assignment_id}/sources')
def sources(assignment_id:UUID,student_id:UUID,request:Request,
            after:UUID|None=None,limit:int=Query(30,ge=1,le=100)):
    actor=principal(request)
    with request.app.state.db.transaction(actor) as c:
        task=domain.get(c,actor,assignment_id)
        authorize_processing(c,actor,request.app.state.settings,'school-instruction',task['class_id'])
        require(str(student_id) in {m['student_id'] for m in task['member_snapshot']},
                'NOT_FOUND','Học sinh không thuộc phân công.',404)
        authorize_student(c,actor,student_id,task['class_id'],'evidence')
        rows=c.execute('''SELECT e.id,r.id AS revision_id,r.text,r.observed_at,r.assertions
          FROM evidence_events e JOIN evidence_revisions r
            ON r.tenant_id=e.tenant_id AND r.id=e.current_revision_id
          WHERE e.tenant_id=%s AND e.class_id=%s AND e.student_id=%s
            AND r.status='APPROVED' AND r.observed_at >= %s
            AND EXISTS(SELECT 1 FROM jsonb_array_elements(r.assertions) a WHERE a->>'concept_id'=%s)
            AND (%s::uuid IS NULL OR e.id>%s)
          ORDER BY e.id LIMIT %s''',
          (actor.tenant_id,task['class_id'],student_id,task['created_at'],task['concept_id'],after,after,limit+1)).fetchall()
        return {'items':rows[:limit],'next_after':str(rows[limit-1]['id']) if len(rows)>limit else None}
