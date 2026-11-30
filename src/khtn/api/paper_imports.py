from __future__ import annotations

import base64
import binascii
from uuid import UUID

from fastapi import APIRouter, Request, Response
from pydantic import Field

from .auth import principal
from .evidence import Strict
from khtn.application import paper_assessments
from khtn.domain import student_submissions
from khtn.domain.errors import DomainError
from khtn.persistence.commands import execute_command

router = APIRouter(prefix="/api/v1", tags=["paper-imports"])


class UploadBody(Strict):
    media_type: str = Field(min_length=1, max_length=80)
    content_b64: str = Field(min_length=1)
    filename: str | None = Field(default=None, max_length=200)


class AdmitBody(Strict):
    object_id: UUID
    class_id: UUID
    assignment_id: UUID
    template_id: str = Field(min_length=1, max_length=80)
    page_count: int | None = Field(default=None, ge=1, le=20)
    learner_id: UUID | None = None
    expected_items: list[dict] = Field(min_length=1, max_length=200)
    idempotency_key: str = Field(min_length=1, max_length=128)


class TranscriptionBody(Strict):
    expected_revision: int = Field(ge=0)
    learner_id: UUID
    corrected: bool = False
    items: list[dict] = Field(min_length=1, max_length=200)


class SubmitBody(Strict):
    expected_revision: int = Field(ge=1)
    idempotency_key: str = Field(min_length=1, max_length=128)


@router.post("/paper-imports/uploads", status_code=201)
def upload(body: UploadBody, request: Request):
    actor = principal(request)
    try:
        content = base64.b64decode(body.content_b64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise DomainError("PAPER_UPLOAD_ENCODING", "Nội dung bản quét không hợp lệ.", 422) from exc
    with request.app.state.db.transaction(actor) as c:
        return paper_assessments.store_object(c, actor, content=content, media_type=body.media_type)


@router.post("/paper-imports", status_code=202)
def admit(body: AdmitBody, request: Request):
    actor = principal(request)
    payload = body.model_dump(mode="json")
    with request.app.state.db.transaction(actor) as c:
        return execute_command(c, actor, "PAPER_ADMIT", body.idempotency_key, payload,
                               request.state.request_id,
                               lambda: paper_assessments.admit_import(c, actor, payload))


@router.get("/paper-imports/{import_id}")
def detail(import_id: UUID, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        return paper_assessments.get_import(c, actor, import_id)


@router.get("/paper-imports/{import_id}/pages/{page_index}/image")
def page_image(import_id: UUID, page_index: int, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        content = paper_assessments.page_image(c, actor, import_id, page_index)
    return Response(content=content, media_type="image/png")


@router.get("/paper-imports/{import_id}/regions/{question_id}/crop")
def region_crop(import_id: UUID, question_id: UUID, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        content = paper_assessments.region_crop(c, actor, import_id, question_id)
    return Response(content=content, media_type="image/png")


@router.get("/paper-imports/{import_id}/results")
def results(import_id: UUID, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        return paper_assessments.import_results(c, actor, import_id)


@router.patch("/paper-imports/{import_id}/transcription")
def transcription(import_id: UUID, body: TranscriptionBody, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        return paper_assessments.patch_transcription(c, actor, import_id, body.model_dump(mode="json"))


@router.post("/paper-imports/{import_id}/submit", status_code=202)
def submit(import_id: UUID, body: SubmitBody, request: Request, response: Response):
    actor = principal(request)
    payload = body.model_dump(mode="json")
    with request.app.state.db.transaction(actor) as c:
        result = execute_command(
            c, actor, f"PAPER_SUBMIT:{import_id}", body.idempotency_key, payload, request.state.request_id,
            lambda: student_submissions.submit_paper_revision(c, actor, import_id=import_id,
                                                              expected_revision=body.expected_revision,
                                                              idempotency_key=body.idempotency_key))
    response.status_code = 202
    return result
