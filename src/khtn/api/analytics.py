from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Query, Request

from .auth import principal
from khtn.domain import aggregate_snapshot, instructional_planner, knowledge_diagnostics

router = APIRouter(prefix="/api/v1")


@router.get("/analytics/student/{student_id}/learning-path")
def learning_path(student_id: UUID, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        return knowledge_diagnostics.learning_path(c, actor, student_id)


@router.get("/analytics/class/{class_id}/aggregate-snapshot")
def aggregate_class_snapshot(class_id: UUID, request: Request, concept_id: list[str] = Query(default=[]),
                             as_of: datetime | None = None):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        return aggregate_snapshot.build_snapshot(c, actor, class_id, concept_id, as_of)


@router.get("/analytics/class/{class_id}/instructional-plan")
def instructional_plan(class_id: UUID, request: Request, concept_id: str | None = None,
                       band: str | None = Query(default=None, pattern=r"^(INSUFFICIENT|PRELIMINARY|CORROBORATED|CONFLICTED)$"),
                       since: datetime | None = None, offset: int = 0, limit: int = 50):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        return instructional_planner.class_plan(c, actor, class_id, concept_id, band, since, limit, offset)
