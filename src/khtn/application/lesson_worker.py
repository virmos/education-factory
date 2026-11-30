"""Durable lesson generation worker. Network/render never runs inside a transaction."""
from __future__ import annotations

import hashlib
import logging
from uuid import UUID, uuid4

from khtn.domain import lesson_planner
from khtn.domain.errors import DomainError, require
from khtn.domain.lesson_curriculum import load_concept
from khtn.domain.pedagogy_engine import validate_content
from khtn.domain.scope import Principal, authorize_class
from khtn.persistence import jobs
from psycopg.types.json import Jsonb
from .lesson_provider import default_generate

log = logging.getLogger("khtn.lesson_worker")


def worker_actor(tenant, user=UUID(int=0)):
    return Principal(tenant, user, UUID(int=0), "", "", "worker")


def _job_input(c, tenant_id, job_id):
    row = c.execute("SELECT * FROM lesson_job_inputs WHERE tenant_id=%s AND job_id=%s",
                    (tenant_id, job_id)).fetchone()
    require(row is not None, "LESSON_STATE", "Thiếu dữ liệu đầu vào của tác vụ.", 409)
    return row


def _deadline_ok(c, job_id, tenant_id):
    row = c.execute("SELECT now()<deadline_at AS ok FROM lesson_job_inputs WHERE tenant_id=%s AND job_id=%s",
                    (tenant_id, job_id)).fetchone()
    return bool(row and row["ok"])


def run_lesson_once(db, settings, tenant_id):
    with db.transaction(worker_actor(tenant_id)) as c:
        job = jobs.claim(c, tenant_id, kinds=["LESSON_GENERATE"])
    if not job:
        return None
    actor = worker_actor(tenant_id, job["actor_id"])
    plan_id = None
    try:
        with db.transaction(actor) as c:
            jobs.fence(c, job)
            info = _job_input(c, tenant_id, job["id"])
            plan_id = info["plan_id"]
            plan = lesson_planner.plan_row(c, tenant_id, plan_id)
            authorize_class(c, actor, plan["class_id"], "read")
            require(_deadline_ok(c, job["id"], tenant_id), "GENERATION_TIMEOUT",
                    "Tác vụ đã quá hạn tuyệt đối.", 409)
            request = info["frozen_input"]
            concept = load_concept(c, request["curriculum_version"], request["concept_id"],
                                   allow_draft=settings.mode == "synthetic")
        content = default_generate(settings, request, concept)
        validate_content(content, concept)
        with db.transaction(actor) as c:
            jobs.fence(c, job)
            plan = lesson_planner.plan_row(c, tenant_id, plan_id)
            authorize_class(c, actor, plan["class_id"], "read")
            require(_deadline_ok(c, job["id"], tenant_id), "GENERATION_TIMEOUT",
                    "Tác vụ đã quá hạn tuyệt đối.", 409)
            recommendation_id = None
            binding = request.get("recommendation") if isinstance(request, dict) else None
            spec_payload = request.get("execution_spec") if isinstance(request, dict) else None
            if binding:
                from khtn.application import pedagogical_recommendations
                from khtn.domain.execution_spec import validate_execution_spec
                from khtn.domain.lesson_contracts import bind_content

                expected_base = binding.get("expected_base_revision")
                require(expected_base is None or plan["current_revision"] == expected_base,
                        "LESSON_STATE", "Giáo án đã thay đổi kể từ khi chọn chiến lược.", 409)
                recommendation = pedagogical_recommendations._recommendation_row(
                    c, actor, UUID(str(binding["recommendation_id"])))
                require(recommendation is not None, "RECOMMENDATION_STALE",
                        "Thẻ gợi ý không còn khả dụng.", 409)
                require(recommendation["recommendation"]["recommendation_sha256"] == binding["recommendation_sha256"],
                        "RECOMMENDATION_STALE", "Thẻ gợi ý đã thay đổi; cần tính lại.", 409)
                pedagogical_recommendations._assert_current(c, actor, recommendation,
                                                            settings.mode == "synthetic")
                content = bind_content(content, recommendation["recommendation"], binding["choice"],
                                       binding.get("selection_status", "AS_RECOMMENDED"),
                                       binding.get("override_reason", ""))
                validate_execution_spec(content, spec_payload, recommendation["recommendation"],
                                        binding["choice"], concept.get("annotation"))
                recommendation_id = recommendation["id"]
            result = lesson_planner.publish_revision(c, actor, plan_id, content,
                                                     recommendation_id=recommendation_id)
            jobs.finish(c, job, "READY", result_id=job["id"])
        return {"id": str(job["id"]), "state": "READY", "plan_id": str(plan_id),
                "revision": result["revision"], "recommendation_id": recommendation_id}
    except Exception as exc:
        code = exc.code if isinstance(exc, DomainError) else "WORKER_ERROR"
        state = "BLOCKED" if isinstance(exc, DomainError) and code != "GENERATION_TIMEOUT" else (
            "RETRY" if job["attempts"] < 5 and not code == "GENERATION_TIMEOUT" else "FAILED")
        log.warning("lesson job=%s error_code=%s", job["id"], code)
        try:
            with db.transaction(actor) as c:
                jobs.finish(c, job, state, error_code=code)
                if plan_id and state == "FAILED":
                    c.execute("""UPDATE lesson_plans SET
                                 status=CASE WHEN current_revision IS NULL THEN 'FAILED' ELSE 'DRAFT' END,
                                 updated_at=now() WHERE tenant_id=%s AND id=%s""",
                              (tenant_id, plan_id))
        except DomainError as fence_error:
            if fence_error.code != "LEASE_LOST":
                raise
        return {"id": str(job["id"]), "state": state, "error_code": code}


def run_export_once(db, settings, tenant_id):
    with db.transaction(worker_actor(tenant_id)) as c:
        job = jobs.claim(c, tenant_id, kinds=["LESSON_EXPORT"])
    if not job:
        return None
    actor = worker_actor(tenant_id, job["actor_id"])
    try:
        with db.transaction(actor) as c:
            jobs.fence(c, job)
            info = _job_input(c, tenant_id, job["id"])
            plan = lesson_planner.plan_row(c, tenant_id, info["plan_id"])
            authorize_class(c, actor, plan["class_id"], "read")
            frozen = info["frozen_input"]
            revision = c.execute(
                "SELECT * FROM lesson_plan_revisions WHERE tenant_id=%s AND plan_id=%s AND revision=%s",
                (tenant_id, info["plan_id"], frozen["revision"])).fetchone()
            require(revision is not None, "LESSON_STATE", "Thiếu phiên bản cần xuất.", 409)
        from khtn.rendering.lesson_plan import render_artifact, projection_sha256

        from .lesson_exports import MAGIC

        projection = frozen["projection"]
        require(projection_sha256(projection) == frozen["projection_sha256"],
                "LESSON_EXPORT_FROZEN_MISMATCH", "Bản chiếu đã đóng băng không hợp lệ.", 409)
        try:
            artifact = render_artifact(projection, frozen["format"])
        except Exception as exc:
            raise DomainError("LESSON_CONVERT_FAILED", "Không thể chuyển đổi tài liệu.", 500) from exc
        magic = MAGIC[frozen["format"]]
        require(artifact[:len(magic)] == magic, "LESSON_ARTIFACT_FORMAT_MISMATCH",
                "Định dạng tệp xuất không khớp.", 500)
        with db.transaction(actor) as c:
            jobs.fence(c, job)
            c.execute(
                """INSERT INTO lesson_export_manifests(tenant_id,id,job_id,plan_id,revision,format,projection,
                     content_sha256,artifact_sha256,bytes,expires_at)
                   VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,now()+interval '72 hours')""",
                (tenant_id, uuid4(), job["id"], info["plan_id"], frozen["revision"], frozen["format"],
                 Jsonb(projection), revision["content_sha256"],
                 hashlib.sha256(artifact).hexdigest(), artifact),
            )
            jobs.finish(c, job, "READY", result_id=job["id"])
        return {"id": str(job["id"]), "state": "READY", "revision": frozen["revision"],
                "projection_sha256": frozen["projection_sha256"]}
    except Exception as exc:
        code = exc.code if isinstance(exc, DomainError) else "WORKER_ERROR"
        if code in {"LESSON_CONVERT_FAILED", "LESSON_ARTIFACT_FORMAT_MISMATCH", "LESSON_EXPORT_FROZEN_MISMATCH"}:
            state = "FAILED"
        else:
            state = "BLOCKED" if isinstance(exc, DomainError) else ("RETRY" if job["attempts"] < 5 else "FAILED")
        log.warning("lesson export job=%s error_code=%s", job["id"], code)
        try:
            with db.transaction(actor) as c:
                jobs.finish(c, job, state, error_code=code)
        except DomainError as fence_error:
            if fence_error.code != "LEASE_LOST":
                raise
        return {"id": str(job["id"]), "state": state, "error_code": code}
