"""Durable lesson export orchestration and scoped artifact download."""
from __future__ import annotations

import hashlib

from psycopg.types.json import Jsonb

from khtn.domain.errors import require
from khtn.domain.lesson_planner import authorize_owner, plan_row
from khtn.persistence import jobs
from khtn.rendering.lesson_plan import (
    CONVERTER_VERSIONS,
    TEMPLATE_VERSION,
    build_projection,
    projection_sha256,
)

FORMATS = {"DOCX": ("lesson-plan.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
           "PDF": ("lesson-plan.pdf", "application/pdf")}
MAGIC = {"DOCX": b"PK", "PDF": b"%PDF-"}


def _review_view(c, tenant_id, plan_id, revision):
    review = c.execute(
        "SELECT * FROM lesson_plan_reviews WHERE tenant_id=%s AND plan_id=%s AND revision=%s",
        (tenant_id, plan_id, revision)).fetchone()
    return dict(review) if review else None


def create_export(c, actor, plan_id, payload):
    row = plan_row(c, actor.tenant_id, plan_id)
    authorize_owner(c, actor, row, "read")
    revision = payload["revision"]
    require(revision >= 1 and row["current_revision"] is not None, "LESSON_STATE",
            "Giáo án chưa có phiên bản để xuất.", 409)
    fmt = payload["format"]
    require(fmt in FORMATS, "LESSON_EXPORT_FORMAT", "Định dạng xuất không được hỗ trợ.", 422)
    stored = c.execute("SELECT * FROM lesson_plan_revisions WHERE tenant_id=%s AND plan_id=%s AND revision=%s",
                       (actor.tenant_id, plan_id, revision)).fetchone()
    require(stored is not None, "NOT_FOUND", "Không tìm thấy phiên bản cần xuất.", 404)
    review = _review_view(c, actor.tenant_id, plan_id, revision)
    projection = build_projection(stored["content"], review)
    digest = projection_sha256(projection)
    require(digest == projection["projection_sha256"], "LESSON_PROJECTION_INVALID",
            "Mã băm của bản chiếu không hợp lệ.", 500)
    frozen = {"plan_id": str(plan_id), "revision": revision, "format": fmt, "projection_sha256": digest,
              "converter_version": CONVERTER_VERSIONS[fmt], "template_version": TEMPLATE_VERSION,
              "projection": projection}
    job = jobs.enqueue(c, actor, row["class_id"], "LESSON_EXPORT", frozen)
    c.execute(
        """INSERT INTO lesson_job_inputs(tenant_id,job_id,plan_id,base_revision,frozen_input,input_sha256,
             deadline_at,expires_at) VALUES(%s,%s,%s,%s,%s,%s,now()+interval '300 seconds',
             now()+interval '72 hours')""",
        (actor.tenant_id, job["id"], plan_id, revision, Jsonb(frozen),
         hashlib.sha256(f"{plan_id}:{revision}:{fmt}:{digest}".encode()).hexdigest()),
    )
    return {"schema_version": "lesson-export-v2", "plan_id": str(plan_id), "revision": revision, "format": fmt,
            "projection_sha256": digest, "template_version": TEMPLATE_VERSION,
            "converter_version": CONVERTER_VERSIONS[fmt], "job_id": job["id"], "state": "QUEUED",
            "artifact_sha256": None}


def list_exports(c, actor, plan_id):
    row = plan_row(c, actor.tenant_id, plan_id)
    if row["owner_id"] != actor.user_id:
        from khtn.domain.lesson_planner import authorize_reviewer

        authorize_reviewer(c, actor, row)
    else:
        from khtn.domain.scope import authorize_class

        authorize_class(c, actor, row["class_id"], "read")
    rows = c.execute(
        """SELECT id,revision,format,content_sha256,artifact_sha256,projection,created_at,expires_at
           FROM lesson_export_manifests WHERE tenant_id=%s AND plan_id=%s ORDER BY created_at DESC,id""",
        (actor.tenant_id, plan_id),
    ).fetchall()
    return {"plan_id": str(plan_id), "items": [
        {"schema_version": "lesson-export-v2", "id": str(item["id"]), "revision": item["revision"],
         "format": item["format"], "content_sha256": item["content_sha256"],
         "projection_sha256": (item["projection"] or {}).get("projection_sha256"),
         "converter_version": CONVERTER_VERSIONS.get(item["format"]), "template_version": TEMPLATE_VERSION,
         "artifact_sha256": item["artifact_sha256"], "state": "READY",
         "created_at": item["created_at"].isoformat(), "expires_at": item["expires_at"].isoformat()}
        for item in rows], "total": len(rows)}


def download(c, actor, plan_id, manifest_id):
    row = plan_row(c, actor.tenant_id, plan_id)
    if row["owner_id"] != actor.user_id:
        from khtn.domain.lesson_planner import authorize_reviewer

        authorize_reviewer(c, actor, row)
    else:
        from khtn.domain.scope import authorize_class

        authorize_class(c, actor, row["class_id"], "read")
    manifest = c.execute("SELECT * FROM lesson_export_manifests WHERE tenant_id=%s AND plan_id=%s AND id=%s",
                         (actor.tenant_id, plan_id, manifest_id)).fetchone()
    require(manifest is not None and manifest["bytes"] is not None, "NOT_FOUND", "Không tìm thấy tệp xuất.", 404)
    fresh = c.execute("SELECT now()<%s AS ok", (manifest["expires_at"],)).fetchone()["ok"]
    require(fresh, "LESSON_ARTIFACT_EXPIRED", "Tệp xuất đã hết hạn lưu trữ.", 410)
    require(manifest["bytes"][:len(MAGIC[manifest["format"]])] == MAGIC[manifest["format"]],
            "LESSON_ARTIFACT_FORMAT_MISMATCH", "Định dạng tệp xuất không khớp.", 500)
    filename, media = FORMATS[manifest["format"]]
    return manifest["bytes"], filename, media
