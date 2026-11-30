from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Query, Request
from pydantic import Field

from .auth import principal
from .evidence import Strict
from khtn.application import data_reviews
from khtn.persistence.commands import execute_command

router = APIRouter(prefix="/api/v1", tags=["data-reviews"])


class RoundItem(Strict):
    content: dict
    author_id: UUID
    model_label: dict


class RoundBody(Strict):
    class_id: UUID
    title: str = Field(min_length=3, max_length=200)
    items: list[RoundItem] = Field(min_length=1, max_length=200)
    reviewer_ids: list[UUID] = Field(min_length=2, max_length=20)
    adjudicator_ids: list[UUID] = Field(min_length=1, max_length=10)
    idempotency_key: str = Field(min_length=1, max_length=128)


class DraftBody(Strict):
    item_id: UUID
    label: dict
    expected_revision: int = Field(ge=0)


class CommitBody(Strict):
    item_id: UUID
    label: dict
    expected_revision: int = Field(ge=0)
    idempotency_key: str = Field(min_length=1, max_length=128)


class RevealBody(Strict):
    pass


class AdjudicationBody(Strict):
    item_id: UUID
    decision: dict
    expected_revision: int = Field(ge=0)
    idempotency_key: str = Field(min_length=1, max_length=128)


class WithdrawalBody(Strict):
    reason: str = Field(min_length=3, max_length=500)
    idempotency_key: str = Field(min_length=1, max_length=128)


class CorrectionBody(Strict):
    item_id: UUID
    decision: dict
    expected_revision: int = Field(ge=0)
    idempotency_key: str = Field(min_length=1, max_length=128)


@router.post("/data-reviews/rounds", status_code=201)
def create_round(body: RoundBody, request: Request):
    actor = principal(request)
    payload = body.model_dump(mode="json")
    with request.app.state.db.transaction(actor) as c:
        return execute_command(c, actor, "DATA_REVIEW_ROUND", body.idempotency_key, payload,
                               request.state.request_id,
                               lambda: data_reviews.create_round(c, actor, payload))


@router.get("/data-reviews/rounds")
def list_rounds(request: Request, page: int = Query(default=1, ge=1), page_size: int = Query(default=50, ge=1, le=100)):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        return data_reviews.list_rounds(c, actor, page=page, page_size=page_size)


@router.get("/data-reviews/rounds/{round_id}/items")
def list_items(round_id: UUID, request: Request, page: int = Query(default=1, ge=1),
               page_size: int = Query(default=50, ge=1, le=100)):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        return data_reviews.list_items(c, actor, round_id, page=page, page_size=page_size)


@router.post("/data-reviews/rounds/{round_id}/labels")
def save_draft(round_id: UUID, body: DraftBody, request: Request):
    actor = principal(request)
    payload = body.model_dump(mode="json")
    with request.app.state.db.transaction(actor) as c:
        return data_reviews.save_draft(c, actor, round_id, payload)


@router.post("/data-reviews/rounds/{round_id}/commit", status_code=201)
def commit(round_id: UUID, body: CommitBody, request: Request):
    actor = principal(request)
    payload = body.model_dump(mode="json")
    with request.app.state.db.transaction(actor) as c:
        return execute_command(c, actor, f"DATA_REVIEW_COMMIT:{round_id}:{body.item_id}",
                               body.idempotency_key, payload, request.state.request_id,
                               lambda: data_reviews.commit(c, actor, round_id, payload))


@router.post("/data-reviews/rounds/{round_id}/reveal")
def reveal(round_id: UUID, body: RevealBody, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        return data_reviews.reveal(c, actor, round_id)


@router.post("/data-reviews/rounds/{round_id}/adjudications", status_code=201)
def adjudicate(round_id: UUID, body: AdjudicationBody, request: Request):
    actor = principal(request)
    payload = body.model_dump(mode="json")
    with request.app.state.db.transaction(actor) as c:
        return execute_command(c, actor, f"DATA_REVIEW_ADJUDICATE:{round_id}:{body.item_id}",
                               body.idempotency_key, payload, request.state.request_id,
                               lambda: data_reviews.adjudicate(c, actor, round_id, payload))


@router.post("/data-reviews/rounds/{round_id}/withdrawals", status_code=201)
def withdraw_round(round_id: UUID, body: WithdrawalBody, request: Request):
    actor = principal(request)
    payload = body.model_dump(mode="json")
    with request.app.state.db.transaction(actor) as c:
        return execute_command(c, actor, f"DATA_REVIEW_WITHDRAW:{round_id}",
                               body.idempotency_key, payload, request.state.request_id,
                               lambda: data_reviews.withdraw_round(c, actor, round_id, payload))


@router.post("/data-reviews/rounds/{round_id}/corrections", status_code=201)
def correct_label(round_id: UUID, body: CorrectionBody, request: Request):
    actor = principal(request)
    payload = body.model_dump(mode="json")
    with request.app.state.db.transaction(actor) as c:
        return execute_command(c, actor, f"DATA_REVIEW_CORRECT:{round_id}:{body.item_id}",
                               body.idempotency_key, payload, request.state.request_id,
                               lambda: data_reviews.correct_label(c, actor, round_id, payload))
