from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Query, Request
from pydantic import Field

from .auth import principal
from .evidence import Strict
from khtn.domain import evaluation_review, evidence_events
from khtn.domain.context_authority import authorize_context_scope
from khtn.persistence.commands import execute_command

router = APIRouter(prefix="/api/v1")


def _evaluation_class(c, actor, evaluation_id):
    row = c.execute(
        """SELECT a.class_id FROM student_evaluations e
           JOIN student_submissions s ON s.tenant_id=e.tenant_id AND s.id=e.submission_id
           JOIN assignments a ON a.tenant_id=s.tenant_id AND a.id=s.assignment_id
           WHERE e.tenant_id=%s AND e.id=%s""",
        (actor.tenant_id, evaluation_id),
    ).fetchone()
    return row["class_id"] if row else None


def _fence(c, actor, class_id, operation):
    if class_id is None:
        return None
    return authorize_context_scope(c, actor, class_id, operation)


class CriterionOverride(Strict):
    criterion_id: str
    awarded_points: float = Field(ge=0)
    score_ticks: int | None = Field(default=None, ge=0, strict=True)
    evidence_action: Literal['PRESERVE', 'REPLACE', 'UNAVAILABLE'] | None = None
    evidence_quote: str | None = Field(default=None, max_length=20000)
    reasoning: str | None = Field(default=None, min_length=5, max_length=5000)


class Override(Strict):
    override_total_score: float = Field(ge=0)
    criteria_overrides: list[CriterionOverride] = Field(default_factory=list, max_length=50)
    updated_feedback: str | None = Field(default=None, max_length=5000)
    reason: str = Field(min_length=5, max_length=500)


class Correction(Override):
    expected_evidence_revision: int = Field(ge=1)


class Retract(Strict):
    expected_evidence_revision: int = Field(ge=1)
    reason_code: Literal["RUBRIC_CORRECTION", "ANSWER_REVISION", "REVIEW_ERROR", "AUTHORITY_REVOKED"]
    reason: str = Field(min_length=1, max_length=1000)


class BatchApprove(Strict):
    class_id: UUID
    evaluation_ids: list[UUID] = Field(min_length=1, max_length=100)


class ApproveRequest(Strict):
    reason: str | None = Field(default=None, max_length=1000)


@router.get("/evaluations/review-queue")
def review_queue(request: Request, class_id: UUID,
                 state: Literal["PENDING_REVIEW", "AUTO_VERIFIED", "TEACHER_APPROVED", "FLAGGED",
                                "RETRACTED"] | None = None,
                 needs_review: bool | None = None, offset: int = 0, limit: int = 50):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        authorize_context_scope(c, actor, class_id, "read")
        return evaluation_review.review_queue(c, actor, class_id, state, needs_review, offset, limit)


@router.post("/evaluations/{evaluation_id}/override")
def override(evaluation_id: UUID, body: Override, request: Request):
    actor = principal(request)
    key = request.headers.get("idempotency-key")
    with request.app.state.db.transaction(actor) as c:
        _fence(c, actor, _evaluation_class(c, actor, evaluation_id), "mutate")
        payload = body.model_dump(mode="json")
        return execute_command(c, actor, "EVALUATION_OVERRIDE:" + str(evaluation_id), key, payload,
                               request.state.request_id,
                               lambda: evaluation_review.override(c, actor, evaluation_id, payload,
                                                                  request.state.request_id, key))


@router.post("/evaluations/{evaluation_id}/correct")
def correct(evaluation_id: UUID, body: Correction, request: Request):
    actor = principal(request)
    key = request.headers.get("idempotency-key")
    with request.app.state.db.transaction(actor) as c:
        _fence(c, actor, _evaluation_class(c, actor, evaluation_id), "mutate")
        payload = body.model_dump(mode="json")
        return execute_command(c, actor, "EVALUATION_CORRECT:" + str(evaluation_id), key, payload,
                               request.state.request_id,
                               lambda: evaluation_review.correct(c, actor, evaluation_id, payload,
                                                                 request.state.request_id, key))


@router.post("/evaluations/{evaluation_id}/retract", status_code=202)
def retract(evaluation_id: UUID, body: Retract, request: Request):
    actor = principal(request)
    key = request.headers.get("idempotency-key")
    with request.app.state.db.transaction(actor) as c:
        _fence(c, actor, _evaluation_class(c, actor, evaluation_id), "mutate")
        payload = body.model_dump(mode="json")
        return execute_command(c, actor, "EVALUATION_RETRACT:" + str(evaluation_id), key, payload,
                               request.state.request_id,
                               lambda: evidence_events.retract(c, actor, evaluation_id, payload,
                                                               request.state.request_id))


@router.get("/evaluations/{evaluation_id}/lineage")
def lineage(evaluation_id: UUID, request: Request, limit: int = Query(25, ge=1, le=100),
            cursor: str | None = None):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        _fence(c, actor, _evaluation_class(c, actor, evaluation_id), "read")
        return evidence_events.lineage(c, actor, evaluation_id, limit, cursor)


@router.post("/evaluations/{evaluation_id}/approve")
def approve(evaluation_id: UUID, request: Request, body: ApproveRequest | None = None):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        _fence(c, actor, _evaluation_class(c, actor, evaluation_id), "mutate")
        return evaluation_review.approve(c, actor, evaluation_id, request.state.request_id,
                                         body.reason if body else None,
                                         request.headers.get("idempotency-key"))


@router.post("/evaluations/batch-approve")
def batch_approve(body: BatchApprove, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        authorize_context_scope(c, actor, body.class_id, "mutate")
        return evaluation_review.batch_approve(c, actor, body.class_id, body.evaluation_ids, request.state.request_id)
