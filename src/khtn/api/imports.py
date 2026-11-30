from uuid import UUID
from fastapi import APIRouter,Request
from pydantic import Field
from .auth import principal
from .evidence import Strict
from khtn.domain import imports as domain
from khtn.domain.scope import authorize_class
from khtn.governance.authorization import authorize_processing
from khtn.persistence.commands import execute_command

router=APIRouter(prefix='/api/v1')


class Preview(Strict):
    attempt_id:UUID
    filename:str=Field(min_length=1,max_length=200)
    content:str=Field(min_length=1,max_length=5*1024*1024)


class Correction(Strict):
    row:int=Field(ge=2,le=10001)
    field:str=Field(min_length=1,max_length=80)
    value:str=Field(max_length=500)
    reason:str=Field(min_length=1,max_length=300)


class Correct(Strict):
    expected_version:int=Field(ge=1)
    corrections:list[Correction]=Field(min_length=1,max_length=100)


class Commit(Strict):
    expected_version:int=Field(ge=1)
    source_sha256:str=Field(pattern=r'^[0-9a-f]{64}$')
    teacher_confirmed:bool


@router.get('/classes/{class_id}/attempts')
def attempts(class_id:UUID,request:Request):
    actor=principal(request)
    with request.app.state.db.transaction(actor) as c:
        authorize_class(c,actor,class_id)
        authorize_processing(c,actor,request.app.state.settings,'school-instruction',class_id)
        can_import=bool(c.execute('''SELECT 1 FROM memberships
            WHERE tenant_id=%s AND class_id=%s AND user_id=%s AND revoked_at IS NULL
              AND starts_at<=now() AND now()<ends_at AND 'import'=ANY(actions) LIMIT 1''',
            (actor.tenant_id,class_id,actor.user_id)).fetchone())
        return {'items':c.execute('SELECT id,class_id,content_id,assessment_version,administered_at FROM assessment_attempts WHERE tenant_id=%s AND class_id=%s ORDER BY administered_at DESC',
                                 (actor.tenant_id,class_id)).fetchall(), 'can_import':can_import}


@router.post('/imports/results/previews')
def preview(body:Preview,request:Request):
    actor=principal(request)
    with request.app.state.db.transaction(actor) as c:
        assessment=domain.attempt(c,actor,body.attempt_id)
        authorize_processing(c,actor,request.app.state.settings,'school-instruction',assessment['class_id'])
        return execute_command(c,actor,'IMPORT_PREVIEW',request.headers.get('idempotency-key'),body.model_dump(mode='json'),request.state.request_id,
            lambda:domain.preview(c,actor,body.attempt_id,body.filename,body.content,request.app.state.settings.mode=='synthetic'))


@router.get('/imports/results/previews/{preview_id}')
def get_preview(preview_id:UUID,request:Request):
    actor=principal(request)
    with request.app.state.db.transaction(actor) as c:
        row=domain.get_preview(c,actor,preview_id)
        authorize_processing(c,actor,request.app.state.settings,'school-instruction',row['class_id'])
        return domain.public_preview(row)


@router.post('/imports/results/previews/{preview_id}/revisions')
def correct(preview_id:UUID,body:Correct,request:Request):
    actor=principal(request)
    with request.app.state.db.transaction(actor) as c:
        row=domain.get_preview(c,actor,preview_id)
        authorize_processing(c,actor,request.app.state.settings,'school-instruction',row['class_id'])
        return execute_command(c,actor,'IMPORT_CORRECT:'+str(preview_id),request.headers.get('idempotency-key'),body.model_dump(mode='json'),request.state.request_id,
            lambda:domain.correct_preview(c,actor,preview_id,body.expected_version,[x.model_dump() for x in body.corrections],request.app.state.settings.mode=='synthetic'))


@router.post('/imports/results/previews/{preview_id}/commit')
def commit(preview_id:UUID,body:Commit,request:Request):
    from khtn.domain.errors import require
    require(body.teacher_confirmed is True,'TEACHER_CONFIRMATION','Cần xác nhận đây là kết quả đã được chấm.')
    actor=principal(request)
    with request.app.state.db.transaction(actor) as c:
        row=domain.get_preview(c,actor,preview_id)
        authorize_processing(c,actor,request.app.state.settings,'school-instruction',row['class_id'])
        return execute_command(c,actor,'IMPORT_COMMIT',request.headers.get('idempotency-key'),{'id':str(preview_id),**body.model_dump(mode='json')},request.state.request_id,
            lambda:domain.commit(c,actor,preview_id,body.expected_version,body.source_sha256,request.app.state.settings.mode=='synthetic'))
