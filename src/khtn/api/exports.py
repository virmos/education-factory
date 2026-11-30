from uuid import UUID
from fastapi import APIRouter, Request
from fastapi.responses import Response

from .auth import principal
from khtn.application.exports import (
    Export,
    FeedbackExport,
    FeedbackPreview,
    feedback_bundle_download,
    feedback_bundle_status,
    load_manifest,
    prepare_export,
    prepare_feedback_bundle,
    preview_feedback_bundle,
)
from khtn.domain.context_authority import authorize_context_scope
from khtn.domain.errors import DomainError, require
from khtn.domain.scope import authorize_class
from khtn.governance.authorization import authorize_processing
from khtn.persistence.commands import execute_command

router = APIRouter(prefix="/api/v1")


def _fence(c, actor, class_id, operation):
    if class_id is None:
        return None
    return authorize_context_scope(c, actor, class_id, operation)


def _bundle_class(c, actor, bundle_id):
    row = c.execute("SELECT class_id FROM feedback_bundles WHERE tenant_id=%s AND id=%s",
                    (actor.tenant_id, bundle_id)).fetchone()
    return row["class_id"] if row else None


def _export_class(c, actor, export_id):
    row = c.execute("SELECT class_id FROM durable_jobs WHERE tenant_id=%s AND id=%s AND kind='EXPORT'",
                    (actor.tenant_id, export_id)).fetchone()
    return row["class_id"] if row else None


@router.post("/exports", status_code=202)
def create_export(body: Export, request: Request):
    from khtn.persistence.jobs import enqueue

    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        _fence(c, actor, body.class_id, "mutate")
        prepare_export(c, actor, body, request.app.state.settings)
        return execute_command(
            c,
            actor,
            "EXPORT_CREATE",
            request.headers.get("idempotency-key"),
            body.model_dump(mode="json"),
            request.state.request_id,
            lambda: enqueue(c, actor, body.class_id, "EXPORT", body.model_dump(mode="json")),
        )


@router.get("/exports")
def recent_exports(class_id: UUID, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        _fence(c, actor, class_id, "read")
        authorize_class(c, actor, class_id, "export")
        authorize_processing(c, actor, request.app.state.settings, "school-reporting", class_id)
        return {
            "items": c.execute(
                """SELECT id,state,error_code,created_at,attempts FROM durable_jobs WHERE tenant_id=%s
           AND actor_id=%s AND class_id=%s AND kind='EXPORT' ORDER BY created_at DESC LIMIT 20""",
                (actor.tenant_id, actor.user_id, class_id),
            ).fetchall()
        }


@router.get("/exports/{export_id}")
def export_manifest(export_id: UUID, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        job = c.execute(
            "SELECT id,class_id,state,error_code,attempts FROM durable_jobs WHERE tenant_id=%s AND id=%s",
            (actor.tenant_id, export_id),
        ).fetchone()
        if job:
            authorize_class(c, actor, job["class_id"], "export")
            authorize_processing(c, actor, request.app.state.settings, "school-reporting", job["class_id"])
            if job["state"] != "READY":
                return job
        row = load_manifest(c, actor, export_id, request.app.state.settings)
        return {"state": "READY", **{k: v for k, v in row.items() if k not in {"csv_bytes", "xlsx_bytes"}}}


@router.post("/feedback-exports", status_code=202)
def create_feedback_export(body: FeedbackExport, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        _fence(c, actor, body.class_id, "mutate")
        return execute_command(
            c,
            actor,
            "FEEDBACK_EXPORT_CREATE",
            request.headers.get("idempotency-key"),
            body.model_dump(mode="json"),
            request.state.request_id,
            lambda: prepare_feedback_bundle(c, actor, body, request.app.state.settings),
        )


@router.post("/feedback-exports/preview")
def preview_feedback_export(body: FeedbackPreview, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        _fence(c, actor, body.class_id, "read")
        return preview_feedback_bundle(c, actor, body, request.app.state.settings)


@router.get("/feedback-exports/{bundle_id}")
def feedback_export_status(bundle_id: UUID, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        _fence(c, actor, _bundle_class(c, actor, bundle_id), "read")
        view, stale = feedback_bundle_status(c, actor, bundle_id, request.app.state.settings)
    if stale:
        raise DomainError("EXPORT_STALE", "Bản phản hồi đã cũ do kết quả chấm thay đổi.", 409)
    return view


@router.get("/feedback-exports/{bundle_id}/download")
def feedback_export_download(bundle_id: UUID, request: Request, format: str | None = None):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        _fence(c, actor, _bundle_class(c, actor, bundle_id), "download")
        result = feedback_bundle_download(c, actor, bundle_id, request.app.state.settings, format)
    if result.get("stale"):
        raise DomainError("EXPORT_STALE", "Bản phản hồi đã cũ do kết quả chấm thay đổi.", 409)
    return Response(
        result["content"],
        media_type=result["media_type"],
        headers={"Content-Disposition": f'attachment; filename="{result["filename"]}"'},
    )


@router.get("/feedback-exports/{bundle_id}/answer-key")
def feedback_answer_key(bundle_id: UUID, request: Request, format: str = "csv"):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        _fence(c, actor, _bundle_class(c, actor, bundle_id), "download")
        result = feedback_bundle_download(c, actor, bundle_id, request.app.state.settings, format,
                                          include_key=True)
    if result.get("stale"):
        raise DomainError("EXPORT_STALE", "Bản phản hồi đã cũ do kết quả chấm thay đổi.", 409)
    return Response(
        result["content"],
        media_type=result["media_type"],
        headers={"Content-Disposition": f'attachment; filename="{result["filename"]}"'},
    )


@router.get("/exports/{export_id}/download")
def download(export_id: UUID, request: Request, format: str = "csv"):
    require(format in {"csv", "xlsx"}, "FORMAT", "Định dạng chưa được hỗ trợ.")
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        _fence(c, actor, _export_class(c, actor, export_id), "download")
        row = load_manifest(c, actor, export_id, request.app.state.settings)
        raw = bytes(row[format + "_bytes"])
    media = (
        "text/csv; charset=utf-8"
        if format == "csv"
        else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    return Response(
        raw,
        media_type=media,
        headers={"Content-Disposition": f'attachment; filename="khtn-{export_id}.{format}"'},
    )
