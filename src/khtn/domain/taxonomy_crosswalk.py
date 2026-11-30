"""Owner-reviewed mappings between legacy/content taxonomies and the KHTN taxonomy."""

import re
from uuid import uuid4

from psycopg.types.json import Jsonb

from .assessment_common import require_teacher
from .boundary_activation import require_enabled
from .errors import require

_TOKEN = re.compile(r"^[A-Za-z0-9_.:/-]+$")


def _owner(c, actor):
    user = require_teacher(c, actor)
    require(user["role"] in {"lead", "administrator"}, "CURRICULUM_OWNER_REQUIRED",
            "Chỉ chủ chương trình được duyệt ánh xạ.", 403)
    return user


def _validate_token(value, field):
    require(isinstance(value, str) and 1 <= len(value.strip()) <= 240 and _TOKEN.fullmatch(value.strip()),
            "CROSSWALK_IDENTIFIER_INVALID", "Mã ánh xạ không hợp lệ.", 422,
            [{"field": field, "code": "pattern"}])
    return value.strip()


def _target_version(c, actor, concept_id, mapping_version):
    concept_id = _validate_token(concept_id, "concept_id")
    require(type(mapping_version) is int and mapping_version > 0, "CROSSWALK_VERSION_INVALID",
            "Phiên bản khái niệm không hợp lệ.", 422)
    row = c.execute(
        "SELECT status FROM curriculum_concept_versions "
        "WHERE tenant_id=%s AND concept_id=%s AND version=%s",
        (actor.tenant_id, concept_id, mapping_version),
    ).fetchone()
    if row is None:
        foreign = c.execute(
            "SELECT boundary_concept_exists_other_tenant(%s,%s) AS exists_other",
            (actor.tenant_id, concept_id),
        ).fetchone()["exists_other"]
        require(not foreign, "FORBIDDEN", "Khái niệm nằm ngoài phạm vi hiện tại.", 403)
    require(row is not None, "CONCEPT_NOT_FOUND", "Không tìm thấy phiên bản khái niệm.", 422)
    require(row["status"] == "ACTIVE", "CROSSWALK_TARGET_RETIRED",
            "Không thể ánh xạ tới khái niệm đã nghỉ.", 422)
    return concept_id


def _lock_key(actor, namespace, source_id):
    return f"boundary-crosswalk:{actor.tenant_id}:{namespace}:{source_id}"


def propose(c, actor, payload):
    """Create a pending immutable mapping proposal for owner review."""
    require_enabled(c, actor.tenant_id, "graph_imports")
    require_teacher(c, actor)
    namespace = _validate_token(payload.get("source_namespace"), "source_namespace")
    source_id = _validate_token(payload.get("source_concept_id"), "source_concept_id")
    concept_id = _target_version(c, actor, payload.get("concept_id"), payload.get("mapping_version"))
    c.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,982))",
              (_lock_key(actor, namespace, source_id),))
    next_version = c.execute(
        "SELECT COALESCE(max(crosswalk_version),0)+1 AS version FROM curriculum_taxonomy_crosswalks "
        "WHERE tenant_id=%s AND source_namespace=%s AND source_concept_id=%s",
        (actor.tenant_id, namespace, source_id),
    ).fetchone()["version"]
    row = c.execute(
        "INSERT INTO curriculum_taxonomy_crosswalks(tenant_id,source_namespace,source_concept_id,"
        "crosswalk_version,concept_id,mapping_version,status) VALUES(%s,%s,%s,%s,%s,%s,'PENDING') "
        "RETURNING *",
        (actor.tenant_id, namespace, source_id, next_version, concept_id, payload["mapping_version"]),
    ).fetchone()
    return _view(row)


def review(c, actor, source_namespace, source_concept_id, payload):
    """Activate or retire one proposal while preserving every prior version."""
    require_enabled(c, actor.tenant_id, "graph_imports")
    _owner(c, actor)
    namespace = _validate_token(source_namespace, "source_namespace")
    source_id = _validate_token(source_concept_id, "source_concept_id")
    expected = payload.get("expected_version")
    decision = payload.get("decision")
    reason = payload.get("reason")
    require(type(expected) is int and expected > 0, "CROSSWALK_VERSION_INVALID",
            "Cần phiên bản ánh xạ hiện tại.", 422)
    require(decision in {"ACTIVATE", "RETIRE"}, "CROSSWALK_DECISION_INVALID",
            "Quyết định ánh xạ không hợp lệ.", 422)
    require(isinstance(reason, str) and 5 <= len(reason.strip()) <= 1000,
            "CROSSWALK_REVIEW_REQUIRED", "Cần lý do rà soát ánh xạ.", 422)
    c.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,982))",
              (_lock_key(actor, namespace, source_id),))
    row = c.execute(
        "SELECT * FROM curriculum_taxonomy_crosswalks WHERE tenant_id=%s AND source_namespace=%s "
        "AND source_concept_id=%s AND crosswalk_version=%s FOR UPDATE",
        (actor.tenant_id, namespace, source_id, expected),
    ).fetchone()
    require(row is not None, "CROSSWALK_NOT_FOUND", "Không tìm thấy phiên bản ánh xạ.", 404)
    require(row["status"] == "PENDING" if decision == "ACTIVATE" else row["status"] in {"PENDING", "ACTIVE"},
            "CROSSWALK_STATE_INVALID", "Phiên bản ánh xạ không còn chờ rà soát.", 409)
    if decision == "ACTIVATE":
        _target_version(c, actor, row["concept_id"], row["mapping_version"])
        c.execute(
            "UPDATE curriculum_taxonomy_crosswalks SET status='RETIRED',retired_at=now(),"
            "review_reason=%s,reviewed_by=%s,reviewed_at=now() WHERE tenant_id=%s AND "
            "source_namespace=%s AND source_concept_id=%s AND status='ACTIVE'",
            (reason.strip(), actor.user_id, actor.tenant_id, namespace, source_id),
        )
        row = c.execute(
            "UPDATE curriculum_taxonomy_crosswalks SET status='ACTIVE',reviewed_by=%s,"
            "reviewed_at=now(),review_reason=%s,retired_at=NULL WHERE tenant_id=%s AND "
            "source_namespace=%s AND source_concept_id=%s AND crosswalk_version=%s RETURNING *",
            (actor.user_id, reason.strip(), actor.tenant_id, namespace, source_id, expected),
        ).fetchone()
        action = "TAXONOMY_CROSSWALK_ACTIVATE"
    else:
        row = c.execute(
            "UPDATE curriculum_taxonomy_crosswalks SET status='RETIRED',retired_at=now(),"
            "reviewed_by=%s,reviewed_at=now(),review_reason=%s WHERE tenant_id=%s AND "
            "source_namespace=%s AND source_concept_id=%s AND crosswalk_version=%s RETURNING *",
            (actor.user_id, reason.strip(), actor.tenant_id, namespace, source_id, expected),
        ).fetchone()
        action = "TAXONOMY_CROSSWALK_RETIRE"
    c.execute(
        "INSERT INTO audit_events(tenant_id,id,actor_id,request_id,action,target_id,outcome,detail) "
        "VALUES(%s,%s,%s,%s,%s,%s,'SUCCESS',%s)",
        (actor.tenant_id, uuid4(), actor.user_id, uuid4(), action,
         f"{namespace}:{source_id}:{expected}", Jsonb({"reason": reason.strip(), "decision": decision})),
    )
    return _view(row)


def list_crosswalk(c, actor, *, source_namespace=None, status=None):
    require_teacher(c, actor)
    clauses = ["tenant_id=%s"]
    params = [actor.tenant_id]
    if source_namespace:
        clauses.append("source_namespace=%s")
        params.append(_validate_token(source_namespace, "source_namespace"))
    if status and status != "ALL":
        require(status in {"PENDING", "ACTIVE", "RETIRED"}, "CROSSWALK_STATUS_INVALID",
                "Trạng thái ánh xạ không hợp lệ.", 422)
        clauses.append("status=%s")
        params.append(status)
    rows = c.execute(
        "SELECT * FROM curriculum_taxonomy_crosswalks WHERE " + " AND ".join(clauses) +
        " ORDER BY source_namespace,source_concept_id,crosswalk_version", tuple(params),
    ).fetchall()
    return {"items": [_view(row) for row in rows], "total": len(rows)}


def resolve(c, tenant_id, source_namespace, source_concept_id):
    """Resolve only an active crosswalk whose target version is still active."""
    row = c.execute(
        "SELECT x.* FROM curriculum_taxonomy_crosswalks x "
        "JOIN curriculum_concept_versions v ON v.tenant_id=x.tenant_id AND v.concept_id=x.concept_id "
        "AND v.version=x.mapping_version AND v.status='ACTIVE' WHERE x.tenant_id=%s "
        "AND x.source_namespace=%s AND x.source_concept_id=%s AND x.status='ACTIVE'",
        (tenant_id, source_namespace, source_concept_id),
    ).fetchone()
    return _view(row) if row else None


def audit_rows(c, tenant_id):
    """Return mapping rows and target problems for a migration audit report."""
    rows = c.execute(
        "SELECT x.source_namespace,x.source_concept_id,x.crosswalk_version,x.concept_id,"
        "x.mapping_version,x.status,x.reviewed_by,v.status AS target_status "
        "FROM curriculum_taxonomy_crosswalks x LEFT JOIN curriculum_concept_versions v ON "
        "v.tenant_id=x.tenant_id AND v.concept_id=x.concept_id AND v.version=x.mapping_version "
        "WHERE x.tenant_id=%s ORDER BY x.source_namespace,x.source_concept_id,x.crosswalk_version",
        (tenant_id,),
    ).fetchall()
    invalid = [dict(row) for row in rows if row["status"] == "ACTIVE" and row["target_status"] != "ACTIVE"]
    return {"rows": [dict(row) for row in rows], "invalid_active": invalid,
            "unmapped_sources": []}


def _view(row):
    if row is None:
        return None
    return {key: (str(value) if key in {"tenant_id", "reviewed_by"} and value is not None else value)
            for key, value in dict(row).items() if key not in {"created_at", "reviewed_at", "retired_at"}}
