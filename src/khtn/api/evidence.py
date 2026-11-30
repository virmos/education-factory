from typing import Literal
from uuid import UUID
from fastapi import APIRouter, Request, Query
from pydantic import BaseModel, ConfigDict, Field, AwareDatetime
from .auth import principal
from khtn.domain import evidence as domain
from khtn.domain.scope import authorize_class, authorize_student
from khtn.governance.authorization import authorize_processing
from khtn.persistence.commands import execute_command

router=APIRouter(prefix='/api/v1')


class Strict(BaseModel):
    model_config=ConfigDict(extra='forbid')


class Assertion(Strict):
    concept_id:str=Field(min_length=1,max_length=80)
    direction:Literal['DIFFICULTY','UNDERSTANDS','NEUTRAL']
    assertion_code:Literal['demonstrated','not_demonstrated','not_observed']
    task_family:str=Field(min_length=1,max_length=100)
    rubric_version:str=Field(min_length=1,max_length=100)
    conditions:str=Field(min_length=1,max_length=100)
    teacher_confirmed:bool


class Capture(Strict):
    class_id:UUID
    student_id:UUID
    content_id:str=Field(min_length=1,max_length=80)
    text:str=Field(min_length=1,max_length=500)
    observed_at:AwareDatetime


class Revision(Strict):
    expected_version:int=Field(ge=1)
    assertions:list[Assertion]=Field(default_factory=list,max_length=3)
    text:str|None=Field(default=None,min_length=1,max_length=500)
    observed_at:AwareDatetime|None=None
    reason:str=Field(default='',max_length=300)


@router.get('/content')
def content(request:Request):
    actor=principal(request)
    with request.app.state.db.transaction(actor) as c:
        authorize_processing(c,actor,request.app.state.settings,'school-instruction')
        from khtn.domain.content import snapshot
        from khtn.domain.errors import DomainError
        rows=c.execute("SELECT id,status,checksum FROM content_snapshots WHERE status='PUBLISHED' OR (%s AND status='INTERNAL_DRAFT') ORDER BY created_at DESC,id",
                       (request.app.state.settings.mode=='synthetic',)).fetchall()
        items=[]
        unavailable=[]
        for row in rows:
            try:
                row['payload']=snapshot(c,row['id'],request.app.state.settings.mode=='synthetic')
            except DomainError as error:
                unavailable.append({'id':row['id'],'reason':error.code})
                continue
            items.append(row)
        return {'items':items,'unavailable':unavailable}


@router.post('/evidence')
def capture(body:Capture,request:Request):
    actor=principal(request)
    with request.app.state.db.transaction(actor) as c:
        authorize_processing(c,actor,request.app.state.settings,'school-instruction',body.class_id)
        return execute_command(c,actor,'EVIDENCE_SAVE',request.headers.get('idempotency-key'),body.model_dump(mode='json'),
            request.state.request_id,lambda:domain.save(c,actor,body.model_dump(mode='json'),request.app.state.settings.mode=='synthetic'))


def attach_result_payloads(c, actor, rows):
    """Attach exact linked result revisions in one scoped read; never parse prose."""
    ids = [row.get('revision_id', row.get('id')) for row in rows]
    if not ids:
        return rows
    linked = c.execute(
        'SELECT evidence_revision_id,payload FROM result_revisions WHERE tenant_id=%s AND evidence_revision_id=ANY(%s)',
        (actor.tenant_id, ids),
    ).fetchall()
    payloads = {row['evidence_revision_id']: row['payload'] for row in linked}
    return [{**row, 'result_payload': payloads.get(row.get('revision_id', row.get('id')))} for row in rows]


@router.get('/evidence')
def inbox(request:Request,class_id:UUID,status:Literal['NEEDS_REVIEW','QUARANTINED','APPROVED','DISCARDED','REVOKED']='NEEDS_REVIEW',
          student_id:UUID|None=None,offset:int=Query(0,ge=0),limit:int=Query(30,ge=1,le=100)):
    actor=principal(request)
    with request.app.state.db.transaction(actor) as c:
        authorize_class(c,actor,class_id,'evidence')
        authorize_processing(c,actor,request.app.state.settings,'school-instruction',class_id)
        rows=c.execute('''SELECT e.id,e.student_id,e.class_id,e.version,r.id AS revision_id,r.text,
              r.observed_at,r.status,r.assertions,r.content_id,s.display_name FROM evidence_events e
              JOIN evidence_revisions r ON r.tenant_id=e.tenant_id AND r.id=e.current_revision_id
              JOIN students s ON s.tenant_id=e.tenant_id AND s.id=e.student_id
              WHERE e.tenant_id=%s AND e.class_id=%s AND r.status=%s AND (%s::uuid IS NULL OR e.student_id=%s)
              ORDER BY r.created_at DESC,e.id LIMIT %s OFFSET %s''',
              (actor.tenant_id,class_id,status,student_id,student_id,limit,offset)).fetchall()
        return {'items':attach_result_payloads(c,actor,rows)}


@router.get('/evidence/{event_id}')
def detail(event_id:UUID,request:Request):
    actor=principal(request)
    with request.app.state.db.transaction(actor) as c:
        event,current=domain.get_event(c,actor,event_id,'evidence')
        authorize_processing(c,actor,request.app.state.settings,'school-instruction',event['class_id'])
        student=authorize_student(c,actor,event['student_id'],event['class_id'],'evidence')
        result=c.execute('SELECT k.id FROM result_keys k JOIN result_revisions r ON r.tenant_id=k.tenant_id AND r.id=k.current_revision_id WHERE k.tenant_id=%s AND r.evidence_id=%s',(actor.tenant_id,event_id)).fetchone()
        history=c.execute('SELECT * FROM evidence_revisions WHERE tenant_id=%s AND event_id=%s ORDER BY revision',
                          (actor.tenant_id,event_id)).fetchall()
        history=attach_result_payloads(c,actor,history)
        current={**current,'result_payload':next(row['result_payload'] for row in history if row['id']==current['id'])}
    return {'event':event,'result_id':str(result['id']) if result else None,'student':{'id':student['id'],'display_name':student['display_name'],'external_id':student['external_id']},'current':current,'revisions':history}


@router.post('/evidence/{event_id}/{command}')
def revise(event_id:UUID,command:Literal['approve','correct','revise','discard','revoke'],body:Revision,request:Request):
    actor=principal(request)
    payload=body.model_dump(mode='json',exclude_none=True)
    with request.app.state.db.transaction(actor) as c:
        event,_=domain.get_event(c,actor,event_id,'evidence')
        authorize_processing(c,actor,request.app.state.settings,'school-instruction',event['class_id'])
        return execute_command(c,actor,'EVIDENCE_'+command.upper()+':'+str(event_id),request.headers.get('idempotency-key'),payload,
            request.state.request_id,lambda:domain.revise(c,actor,event_id,payload,request.app.state.settings.mode=='synthetic',command))


@router.get('/classes/{class_id}/students/{student_id}/timeline')
def timeline(class_id:UUID,student_id:UUID,request:Request,limit:int=Query(50,ge=1,le=100),offset:int=Query(0,ge=0)):
    actor=principal(request)
    with request.app.state.db.transaction(actor) as c:
        authorize_student(c,actor,student_id,class_id)
        authorize_processing(c,actor,request.app.state.settings,'school-instruction',class_id)
        rows=c.execute('''SELECT e.id,e.student_id,e.class_id,e.source_event_id,e.source_kind,e.version,
            r.id AS revision_id,r.text,r.observed_at,r.assertions,r.approved_at,r.reviewer_id,r.content_id
            FROM evidence_events e JOIN evidence_revisions r ON r.tenant_id=e.tenant_id AND r.id=e.current_revision_id
            WHERE e.tenant_id=%s AND e.student_id=%s AND e.class_id=%s AND r.status='APPROVED'
            ORDER BY r.observed_at DESC,e.id LIMIT %s OFFSET %s''',(actor.tenant_id,student_id,class_id,limit,offset)).fetchall()
        rows=attach_result_payloads(c,actor,rows)
    return {'student_id':student_id,'class_id':class_id,'items':rows}


@router.get('/evidence/{event_id}/suggestions')
def suggestions(event_id:UUID,request:Request):
    from khtn.domain.content import snapshot
    from khtn.ai.concept_ranker import suggest
    from khtn.domain.errors import require
    actor=principal(request)
    with request.app.state.db.transaction(actor) as c:
        event,r=domain.get_event(c,actor,event_id,'evidence')
        authorize_processing(c,actor,request.app.state.settings,'school-instruction',event['class_id'])
        require(r['status']=='NEEDS_REVIEW','SUGGESTION_STATE','Chỉ gợi ý cho quan sát đang chờ xác nhận.',409)
        content=snapshot(c,r['content_id'],request.app.state.settings.mode=='synthetic')
        concepts={n['id']:n['title']+'. '+n['description'] for n in content['concepts']}
    result=suggest(r['text'],concepts,r['content_id'],request.app.state.settings)
    # Recheck permission/current revision after the external inference boundary.
    with request.app.state.db.transaction(actor) as c:
        _,current=domain.get_event(c,actor,event_id,'evidence')
        authorize_processing(c,actor,request.app.state.settings,'school-instruction',event['class_id'])
        require(current['id']==r['id'] and current['status']=='NEEDS_REVIEW','VERSION_CONFLICT','Quan sát đã thay đổi. Hãy tải lại.',409)
        from uuid import uuid4
        from psycopg.types.json import Jsonb
        c.execute('''INSERT INTO audit_events(tenant_id,id,actor_id,action,target_id,request_id,outcome,detail)
          VALUES(%s,%s,%s,'CONCEPT_INFERENCE',%s,%s,%s,%s)''',
          (actor.tenant_id,uuid4(),actor.user_id,str(event_id),request.state.request_id,result['mode'],
           Jsonb({k:v for k,v in result.items() if k in {'mode','reason','model_version','checkpoint_sha256','latency_ms'}})))
    return {'event_id':str(event_id),'evidence_revision_id':str(r['id']),**result}
