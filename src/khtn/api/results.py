from uuid import UUID
from fastapi import APIRouter,Request
from pydantic import Field
from .auth import principal
from .evidence import Strict
from khtn.domain import results as domain
from khtn.domain.errors import require
from khtn.governance.authorization import authorize_processing
from khtn.persistence.commands import execute_command

router=APIRouter(prefix='/api/v1')


class Correction(Strict):
    expected_revision_id:UUID
    outcome_code:str=Field(min_length=1,max_length=80)
    recorded_answer:str=Field(max_length=500)
    recorded_unit:str=Field(max_length=80)
    reason:str=Field(min_length=1,max_length=300)
    teacher_confirmed:bool


@router.get('/results/{result_id}')
def detail(result_id:UUID,request:Request):
    actor=principal(request)
    with request.app.state.db.transaction(actor) as c:
        key,r,assessment,question,student=domain.get(c,actor,result_id,request.app.state.settings.mode=='synthetic')
        authorize_processing(c,actor,request.app.state.settings,'school-instruction',key['class_id'])
        history=c.execute('SELECT * FROM result_revisions WHERE tenant_id=%s AND key_id=%s ORDER BY created_at,id',
                          (actor.tenant_id,result_id)).fetchall()
        return {'key':key,'current':r,'history':history,'question':question,'student':{'display_name':student['display_name'],'external_id':student['external_id']}}


@router.post('/results/{result_id}/corrections')
def correct(result_id:UUID,body:Correction,request:Request):
    require(body.teacher_confirmed is True,'TEACHER_CONFIRMATION','Cần xác nhận đối chiếu kết quả đã chấm.')
    actor=principal(request)
    with request.app.state.db.transaction(actor) as c:
        key,*_=domain.get(c,actor,result_id,request.app.state.settings.mode=='synthetic')
        authorize_processing(c,actor,request.app.state.settings,'school-instruction',key['class_id'])
        values=body.model_dump(include={'outcome_code','recorded_answer','recorded_unit'})
        return execute_command(c,actor,'RESULT_CORRECT:'+str(result_id),request.headers.get('idempotency-key'),body.model_dump(mode='json'),request.state.request_id,
            lambda:domain.correct(c,actor,result_id,body.expected_revision_id,values,body.reason,request.app.state.settings.mode=='synthetic'))
