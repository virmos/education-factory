from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Request, Query
from pydantic import Field

from .auth import principal
from .evidence import Strict
from khtn.domain import telemetry
from khtn.domain.scope import allowed_classes, authorize_class
from khtn.persistence.commands import execute_command


router = APIRouter(prefix="/api/v1")


class TelemetryEvent(Strict):
    session_id: UUID
    class_id: UUID | None = None
    event_type: Literal[
        "TASK_STARTED", "TASK_SAVED", "TASK_REVIEWED", "TASK_APPROVED", "TASK_ABANDONED",
        "SOURCE_PREPARED", "SOURCE_OPENED", "CORRECTION_RECORDED", "HANDOFF_ACCEPTED",
        "MISSING_FOLLOWUP", "EXPORT_RECONCILED", "VENDOR_RECONCILED",
    ]
    scenario: str = Field(min_length=1, max_length=80)
    entity_key_hash: str | None = Field(default=None, min_length=64, max_length=64, pattern=r"^[0-9a-f]{64}$")
    active_ms: int | None = Field(default=None, ge=0, le=28800000)
    elapsed_ms: int | None = Field(default=None, ge=0, le=86400000)
    outcome: Literal["SUCCESS", "FAILURE", "ABANDONED", "UNAVAILABLE", "PENDING"]
    metadata: dict = Field(default_factory=dict)


@router.post("/telemetry/events")
def record(body: TelemetryEvent, request: Request):
    actor = principal(request)
    payload = body.model_dump(mode="python")
    with request.app.state.db.transaction(actor) as c:
        return execute_command(c, actor, "TELEMETRY_EVENT", request.headers.get("idempotency-key"),
                               body.model_dump(mode="json"), request.state.request_id,
                               lambda: telemetry.record(c, actor, payload))


@router.get("/evaluation/metrics")
def metrics(request: Request, class_id: UUID | None = None, scenario: str | None = Query(default=None, max_length=80)):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        if class_id:
            authorize_class(c, actor, class_id, "read")
            allowed = None
        else:
            # A caller may only see aggregate telemetry for classes they can
            # read; the local tenant fixture intentionally has no global leak.
            require_classes = allowed_classes(c, actor, "read")
            if not require_classes:
                from khtn.domain.errors import require
                require(False, "NOT_FOUND", "Không tìm thấy lớp trong phạm vi được phép.", 404)
            allowed = [row["id"] for row in require_classes]
        return telemetry.metrics(c, actor, scenario, class_id, allowed)
