from uuid import UUID
from fastapi import APIRouter,Request
from .auth import principal
from khtn.domain.trends import project
from khtn.governance.authorization import authorize_processing

router=APIRouter(prefix='/api/v1')


@router.get('/classes/{class_id}/concept-trends')
def trends(class_id:UUID,attempt_id:UUID,request:Request):
    actor=principal(request)
    with request.app.state.db.transaction(actor) as c:
        authorize_processing(c,actor,request.app.state.settings,'school-instruction',class_id)
        return project(c,actor,class_id,attempt_id,request.app.state.settings.mode=='synthetic')
