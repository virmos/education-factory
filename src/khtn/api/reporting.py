from datetime import date
from uuid import UUID
from fastapi import APIRouter,Request,Query
from pydantic import Field
from .auth import principal
from .evidence import Strict
from khtn.domain import reporting as domain
from khtn.domain.scope import authorize_class
from khtn.governance.authorization import authorize_processing
from khtn.persistence.commands import execute_command

router=APIRouter(prefix='/api/v1')


class Batch(Strict):
    class_id:UUID
    student_ids:list[UUID]=Field(min_length=1,max_length=100)
    period_start:date
    period_end:date


class ClauseRevision(Strict):
    expected_version:int=Field(ge=1)
    clauses:list[dict]=Field(max_length=8)


class Approve(Strict):
    expected_version:int=Field(ge=1)
    rendered_hash:str=Field(pattern=r'^[a-f0-9]{64}$')


@router.post('/comments/batches')
def batch(body:Batch,request:Request):
    from khtn.domain.errors import require
    require(body.period_start<=body.period_end,'PERIOD_INVALID','Khoảng báo cáo không hợp lệ.')
    require(len(set(body.student_ids))==len(body.student_ids),'DUPLICATE_STUDENT','Danh sách học sinh bị trùng.')
    actor=principal(request)
    with request.app.state.db.transaction(actor) as c:
        authorize_class(c,actor,body.class_id,'comment')
        authorize_processing(c,actor,request.app.state.settings,'school-instruction',body.class_id)
        def apply():
            return {'id':str(body.class_id),'items':[domain.draft(c,actor,body.class_id,sid,body.period_start,body.period_end,request.app.state.settings.mode=='synthetic') for sid in body.student_ids]}
        return execute_command(c,actor,'COMMENT_BATCH',request.headers.get('idempotency-key'),body.model_dump(mode='json'),request.state.request_id,apply)


@router.get('/comments')
def queue(request:Request,class_id:UUID,period_start:date,period_end:date,limit:int=Query(50,ge=1,le=100),offset:int=Query(0,ge=0)):
    actor=principal(request)
    with request.app.state.db.transaction(actor) as c:
        authorize_class(c,actor,class_id,'comment')
        authorize_processing(c,actor,request.app.state.settings,'school-instruction',class_id)
        return {'items':c.execute('''SELECT c.id,c.student_id,c.version,s.display_name,s.external_id,r.id AS revision_id,
          r.status,r.rendered_text,r.rendered_hash,EXISTS(SELECT 1 FROM evidence_dependencies d WHERE d.tenant_id=c.tenant_id
          AND d.dependent_id=r.id AND d.stale) AS stale FROM comments c
          JOIN comment_revisions r ON r.tenant_id=c.tenant_id AND r.id=c.current_revision_id
          JOIN students s ON s.tenant_id=c.tenant_id AND s.id=c.student_id
          WHERE c.tenant_id=%s AND c.class_id=%s AND c.period_start=%s AND c.period_end=%s
          AND c.id=(SELECT c2.id FROM comments c2 WHERE c2.tenant_id=c.tenant_id AND c2.class_id=c.class_id
                    AND c2.student_id=c.student_id AND c2.period_start=c.period_start AND c2.period_end=c.period_end
                    ORDER BY c2.created_at DESC,c2.id DESC LIMIT 1)
          ORDER BY s.external_id LIMIT %s OFFSET %s''',(actor.tenant_id,class_id,period_start,period_end,limit,offset)).fetchall()}


@router.get('/comments/{comment_id}')
def detail(comment_id:UUID,request:Request):
    actor=principal(request)
    with request.app.state.db.transaction(actor) as c:
        comment,revision,stale=domain.get(c,actor,comment_id)
        authorize_processing(c,actor,request.app.state.settings,'school-instruction',comment['class_id'])
        return {'comment':comment,'current':revision,'stale':stale}


@router.post('/comments/{comment_id}/revisions')
def revise(comment_id:UUID,body:ClauseRevision,request:Request):
    actor=principal(request)
    with request.app.state.db.transaction(actor) as c:
        comment,_,_=domain.get(c,actor,comment_id)
        authorize_processing(c,actor,request.app.state.settings,'school-instruction',comment['class_id'])
        return execute_command(c,actor,'COMMENT_REVISE:'+str(comment_id),request.headers.get('idempotency-key'),body.model_dump(mode='json'),request.state.request_id,
             lambda:domain.revise(c,actor,comment_id,body.expected_version,body.clauses,request.app.state.settings.mode=='synthetic'))


@router.post('/comments/{comment_id}/approve')
def approve(comment_id:UUID,body:Approve,request:Request):
    actor=principal(request)
    with request.app.state.db.transaction(actor) as c:
        comment,_,_=domain.get(c,actor,comment_id)
        authorize_processing(c,actor,request.app.state.settings,'school-instruction',comment['class_id'])
        return execute_command(c,actor,'COMMENT_APPROVE:'+str(comment_id),request.headers.get('idempotency-key'),body.model_dump(mode='json'),request.state.request_id,
             lambda:domain.approve(c,actor,comment_id,body.expected_version,body.rendered_hash,request.app.state.settings.mode=='synthetic'))
