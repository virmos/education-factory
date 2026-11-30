from __future__ import annotations

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Request, Response
from pydantic import Field

from .auth import principal
from .evidence import Strict
from khtn.application import assessment_variants
from khtn.governance.acceptance import digest
from khtn.persistence.commands import execute_command

router = APIRouter(prefix="/api/v1", tags=["assessment-variants"])


class VariantCreate(Strict):
    class_id: UUID
    objective_id: str = Field(min_length=3, max_length=200)
    level: Literal["EASY", "STANDARD", "STRETCH"]
    accommodations: dict | None = None


class VariantPatch(Strict):
    expected_revision: int = Field(ge=1)
    accommodations: dict | None = None
    reset: bool = False


class VariantAssign(Strict):
    expected_revision: int = Field(ge=1)
    learner_ids: list[UUID] = Field(min_length=1)
    source_assignment_id: UUID | None = None
    approved_by: str | None = None


class VariantDraft(Strict):
    question_id: UUID
    draft_text: str


class VariantSubmit(Strict):
    question_id: UUID
    answer_text: str
    idempotency_key: str
    response_duration_seconds: int | None = Field(default=None, ge=0, le=86400)


@router.get("/assessment-variants/preview")
def preview_variants(request: Request, class_id: UUID, objective_id: str):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        return assessment_variants.preview_variants(c, actor, class_id, objective_id)


@router.post("/assessment-variants")
def create_variant(body: VariantCreate, request: Request, response: Response):
    actor = principal(request)
    key = request.headers.get("idempotency-key")
    raw = body.model_dump(mode="json")
    payload = {**raw, "idempotency_key": key, "payload_hash": digest(raw)}
    with request.app.state.db.transaction(actor) as c:
        result = execute_command(c, actor, "VARIANT_CREATE", key, raw, request.state.request_id,
                                 lambda: assessment_variants.create_variant(c, actor, payload))
    response.status_code = 201
    return result


@router.get("/assessment-variants/{variant_id}")
def get_variant(variant_id: UUID, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        return assessment_variants.get_variant(c, actor, variant_id)


@router.patch("/assessment-variants/{variant_id}")
def patch_variant(variant_id: UUID, body: VariantPatch, request: Request):
    actor = principal(request)
    raw = body.model_dump(mode="json")
    with request.app.state.db.transaction(actor) as c:
        return assessment_variants.patch_variant(c, actor, variant_id, raw)


@router.post("/assessment-variants/{variant_id}/assign")
def assign_variant(variant_id: UUID, body: VariantAssign, request: Request, response: Response):
    actor = principal(request)
    key = request.headers.get("idempotency-key")
    raw = body.model_dump(mode="json")
    with request.app.state.db.transaction(actor) as c:
        result = execute_command(c, actor, "VARIANT_ASSIGN:" + str(variant_id), key, raw,
                                 request.state.request_id,
                                 lambda: assessment_variants.assign_variant(c, actor, variant_id, raw))
    response.status_code = 201
    return result


@router.get("/assessment-variants/assigned/{assignment_id}")
def student_variant(assignment_id: UUID, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        return assessment_variants.student_variant_view(c, actor, assignment_id)


@router.post("/assessment-variants/assigned/{assignment_id}/draft")
def student_variant_draft(assignment_id: UUID, body: VariantDraft, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        return assessment_variants.student_variant_draft(c, actor, assignment_id, body.model_dump(mode="json"))


@router.post("/assessment-variants/assigned/{assignment_id}/submit")
def student_variant_submit(assignment_id: UUID, body: VariantSubmit, request: Request, response: Response):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        receipt, status = assessment_variants.student_variant_submit(c, actor, assignment_id,
                                                                     body.model_dump(mode="json"))
    response.status_code = status
    return receipt
