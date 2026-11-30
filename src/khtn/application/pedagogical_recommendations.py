"""Classroom profile publication and deterministic PRE card persistence (Proposed026)."""
from __future__ import annotations

import copy
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

from psycopg.types.json import Jsonb

from khtn.domain import lesson_planner, pedagogy_advisor
from khtn.domain.classroom_context import context_sha256, validate_context
from khtn.domain.errors import DomainError, require
from khtn.domain.lesson_curriculum import load_concept
from khtn.domain.scope import authorize_class

EXPRESS_OVERRIDES = ("equipment_tier", "room_layout", "pace")
PROFILE_MANAGER_ROLES = {"administrator", "lead"}
RECOMMENDATION_TTL_SECONDS = 900
INVENTORY_MAX_AGE = timedelta(days=30)
ANNOTATION_FIELDS = ("knowledge_domain", "misconception_severity", "empirical_misconception",
                     "cognitive_load_index", "eligible_candidate_ids", "candidate_resources",
                     "observation_claim_ids", "simulation_claim_ids", "visual_claim_ids",
                     "worked_example_claim_ids", "spoken_claim_ids", "jigsaw_segment_ids")


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _role(c, actor):
    row = c.execute("SELECT role FROM users WHERE tenant_id=%s AND id=%s AND active",
                    (actor.tenant_id, actor.user_id)).fetchone()
    return row["role"] if row else None


def _class_exists(c, actor, class_id):
    return bool(c.execute("SELECT 1 FROM classes WHERE tenant_id=%s AND id=%s",
                          (actor.tenant_id, class_id)).fetchone())


def authorize_manager(c, actor, class_id):
    role = _role(c, actor)
    require(role in PROFILE_MANAGER_ROLES, "PROFILE_ACCESS_DENIED",
            "Chỉ quản trị viên hoặc tổ trưởng được quản lý hồ sơ.", 403)
    require(_class_exists(c, actor, class_id), "PROFILE_ACCESS_DENIED", "Không có quyền quản lý hồ sơ lớp.", 403)
    membership = c.execute(
        """SELECT 1 FROM memberships WHERE tenant_id=%s AND class_id=%s AND user_id=%s
           AND revoked_at IS NULL AND starts_at<=now() AND now()<ends_at AND %s=ANY(actions)""",
        (actor.tenant_id, class_id, actor.user_id, "classroom_profile_manage")).fetchone()
    require(bool(membership), "PROFILE_ACCESS_DENIED", "Thiếu quyền quản lý hồ sơ của lớp.", 403)


def authorize_read(c, actor, class_id):
    authorize_class(c, actor, class_id, "read")


def _require_lesson_author(c, actor, class_id):
    authorize_class(c, actor, class_id, "read")
    membership = c.execute(
        """SELECT 1 FROM memberships WHERE tenant_id=%s AND class_id=%s AND user_id=%s
           AND revoked_at IS NULL AND starts_at<=now() AND now()<ends_at AND %s=ANY(actions)""",
        (actor.tenant_id, class_id, actor.user_id, "lesson_author")).fetchone()
    require(bool(membership), "RECOMMENDATION_ACCESS_DENIED",
            "Thiếu quyền soạn giáo án cho lớp.", 403)


def _require_reviewer(c, actor, class_id):
    authorize_class(c, actor, class_id, "read")
    membership = c.execute(
        """SELECT 1 FROM memberships WHERE tenant_id=%s AND class_id=%s AND user_id=%s
           AND revoked_at IS NULL AND starts_at<=now() AND now()<ends_at AND %s=ANY(actions)""",
        (actor.tenant_id, class_id, actor.user_id, "lesson_review")).fetchone()
    require(bool(membership), "RECOMMENDATION_ACCESS_DENIED",
            "Chỉ tác giả hoặc người duyệt được xem thẻ gợi ý.", 403)


def _head(c, actor, class_id, lock=False):
    return c.execute("SELECT * FROM classroom_profiles WHERE tenant_id=%s AND class_id=%s"
                     + (" FOR UPDATE" if lock else ""), (actor.tenant_id, class_id)).fetchone()


def _revision(c, actor, profile_id, revision):
    return c.execute(
        "SELECT * FROM classroom_profile_revisions WHERE tenant_id=%s AND profile_id=%s AND revision=%s",
        (actor.tenant_id, profile_id, revision)).fetchone()


def _view(c, actor, head):
    revision = _revision(c, actor, head["id"], head["current_revision"])
    return {
        "schema_version": "classroom-context-v1",
        "id": str(head["id"]),
        "class_id": str(head["class_id"]),
        "revision": head["current_revision"],
        "school_template_id": (str(revision["school_template_id"])
                               if revision["school_template_id"] is not None else None),
        "school_template_revision": revision["school_template_revision"],
        "status": head["state"],
        "valid_from": revision["valid_from"].isoformat(),
        "valid_until": revision["valid_until"].isoformat(),
        "verified_by": str(revision["verified_by"]),
        "verified_at": revision["verified_at"].isoformat(),
        "context": revision["context"],
        "context_sha256": revision["context_sha256"],
    }


def _profile_snapshot(head, revision):
    return {"profile_id": head["id"], "revision": head["current_revision"],
            "context": revision["context"], "context_sha256": revision["context_sha256"]}


def _parse_time(value, field, code="INVALID_REQUEST"):
    require(isinstance(value, str) and value.strip(), code, "Thời gian hiệu lực không hợp lệ.", 422,
            [{"field": field, "code": "required"}])
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        parsed = None
    require(parsed is not None and parsed.tzinfo is not None, code,
            "Thời gian hiệu lực phải kèm múi giờ.", 422, [{"field": field, "code": "format"}])
    return parsed.astimezone(timezone.utc)


def _verify_inventory(context, verified_at):
    for item in context["inventory"]:
        seen = _parse_time(item["verified_at"], "inventory.verified_at", "INVENTORY_VERIFICATION")
        require(seen <= verified_at, "INVENTORY_VERIFICATION",
                "Thiết bị được xác minh sau thời điểm xác minh hồ sơ.", 422,
                [{"field": "inventory." + item["resource_id"], "code": "future"}])
        require(verified_at - seen <= INVENTORY_MAX_AGE, "INVENTORY_VERIFICATION",
                "Thiết bị được xác minh quá 30 ngày.", 422,
                [{"field": "inventory." + item["resource_id"], "code": "stale"}])


def publish_profile(c, actor, class_id, payload, expected_revision):
    authorize_manager(c, actor, class_id)
    require(_is_int(expected_revision) and expected_revision >= 0, "INVALID_REQUEST",
            "Số phiên bản mong đợi không hợp lệ.", 422,
            [{"field": "expected_revision", "code": "invalid"}])
    context = validate_context(payload.get("context"))
    digest = context_sha256(context)
    valid_from = _parse_time(payload.get("valid_from"), "valid_from")
    valid_until = _parse_time(payload.get("valid_until"), "valid_until")
    require(valid_until > valid_from, "INVALID_REQUEST", "Thời điểm hết hiệu lực phải sau thời điểm bắt đầu.", 422,
            [{"field": "valid_until", "code": "order"}])
    require(valid_until <= valid_from + timedelta(days=30), "INVALID_REQUEST",
            "Hồ sơ lớp chỉ có hiệu lực tối đa 30 ngày.", 422, [{"field": "valid_until", "code": "range"}])
    now = datetime.now(timezone.utc)
    require(valid_from <= now + INVENTORY_MAX_AGE, "INVALID_REQUEST",
            "Thời điểm bắt đầu hiệu lực quá xa trong tương lai.", 422,
            [{"field": "valid_from", "code": "future"}])
    require(valid_from >= now - INVENTORY_MAX_AGE, "INVALID_REQUEST",
            "Thời điểm bắt đầu hiệu lực quá xa trong quá khứ.", 422,
            [{"field": "valid_from", "code": "past"}])
    _verify_inventory(context, now)
    template_id = payload.get("school_template_id")
    template_revision = payload.get("school_template_revision")
    require((template_id is None) == (template_revision is None), "INVALID_REQUEST",
            "Mã và phiên bản mẫu trường phải cùng có hoặc cùng rỗng.", 422,
            [{"field": "school_template_revision", "code": "pair"}])
    require(template_revision is None or (_is_int(template_revision) and template_revision > 0),
            "INVALID_REQUEST", "Phiên bản mẫu trường không hợp lệ.", 422,
            [{"field": "school_template_revision", "code": "invalid"}])
    if template_id is not None:
        UUID(str(template_id))
    if expected_revision == 0:
        profile_id = uuid4()
        inserted = c.execute(
            """INSERT INTO classroom_profiles(tenant_id,id,class_id,current_revision,state)
               VALUES(%s,%s,%s,1,'VERIFIED') ON CONFLICT (tenant_id,class_id) DO NOTHING RETURNING id""",
            (actor.tenant_id, profile_id, class_id)).fetchone()
        require(inserted is not None, "VERSION_CONFLICT", "Lớp đã có hồ sơ bối cảnh.", 409)
        revision = 1
    else:
        head = _head(c, actor, class_id, lock=True)
        require(head is not None, "VERSION_CONFLICT", "Chưa có hồ sơ bối cảnh cho lớp.", 409)
        require(head["state"] == "VERIFIED", "PROFILE_REVOKED", "Hồ sơ bối cảnh đã bị thu hồi.", 409)
        require(head["current_revision"] == expected_revision, "VERSION_CONFLICT",
                "Hồ sơ bối cảnh đã thay đổi ở phiên khác.", 409)
        profile_id = head["id"]
        revision = expected_revision + 1
    c.execute(
        """INSERT INTO classroom_profile_revisions(tenant_id,profile_id,revision,context,context_sha256,
             school_template_id,school_template_revision,verified_by,verified_at,valid_from,valid_until)
           VALUES(%s,%s,%s,%s,%s,%s,%s,%s,LEAST(now(),%s::timestamptz),%s,%s)""",
        (actor.tenant_id, profile_id, revision, Jsonb(context), digest, template_id, template_revision,
         actor.user_id, valid_from, valid_from, valid_until))
    if expected_revision != 0:
        c.execute("UPDATE classroom_profiles SET current_revision=%s WHERE tenant_id=%s AND id=%s",
                  (revision, actor.tenant_id, profile_id))
    return _view(c, actor, _head(c, actor, class_id))


def revoke_profile(c, actor, class_id):
    authorize_manager(c, actor, class_id)
    head = _head(c, actor, class_id, lock=True)
    require(head is not None, "PROFILE_NOT_FOUND", "Lớp chưa có hồ sơ bối cảnh.", 404)
    if head["state"] != "REVOKED":
        c.execute("UPDATE classroom_profiles SET state='REVOKED' WHERE tenant_id=%s AND id=%s",
                  (actor.tenant_id, head["id"]))
    return _view(c, actor, _head(c, actor, class_id))


def _profile_class(c, actor, profile_id):
    row = c.execute("SELECT class_id FROM classroom_profiles WHERE tenant_id=%s AND id=%s",
                    (actor.tenant_id, profile_id)).fetchone()
    require(row is not None, "PROFILE_NOT_FOUND", "Không tìm thấy hồ sơ bối cảnh.", 404)
    return row["class_id"]


def update_profile(c, actor, profile_id, payload, expected_revision, class_id=None):
    target = _profile_class(c, actor, profile_id)
    if class_id is not None:
        require(str(target) == str(class_id), "PROFILE_CLASS_MISMATCH",
                "Mã lớp không khớp hồ sơ bối cảnh.", 422)
    payload = {**payload, "class_id": str(target)}
    return publish_profile(c, actor, target, payload, expected_revision)


def revoke_profile_by_id(c, actor, profile_id):
    return revoke_profile(c, actor, _profile_class(c, actor, profile_id))


def list_profiles(c, actor, class_id=None):
    clause, params = "", [actor.tenant_id, actor.user_id]
    if class_id is not None:
        clause = " AND p.class_id=%s"
        params.append(class_id)
    rows = c.execute(
        """SELECT p.id,p.class_id,p.current_revision,p.state,
             r.school_template_id,r.school_template_revision,r.valid_from,r.valid_until,
             r.verified_by,r.verified_at,r.context,r.context_sha256
           FROM classroom_profiles p
           JOIN classroom_profile_revisions r ON r.tenant_id=p.tenant_id AND r.profile_id=p.id
             AND r.revision=p.current_revision
           WHERE p.tenant_id=%s
             AND EXISTS (SELECT 1 FROM memberships m WHERE m.tenant_id=p.tenant_id AND m.class_id=p.class_id
               AND m.user_id=%s AND m.revoked_at IS NULL AND m.starts_at<=now() AND now()<m.ends_at
               AND ('read'=ANY(m.actions) OR 'classroom_profile_manage'=ANY(m.actions)))"""
        + clause + " ORDER BY p.class_id", tuple(params)).fetchall()
    items = [{
        "schema_version": "classroom-context-v1",
        "id": str(row["id"]),
        "class_id": str(row["class_id"]),
        "revision": row["current_revision"],
        "school_template_id": (str(row["school_template_id"])
                               if row["school_template_id"] is not None else None),
        "school_template_revision": row["school_template_revision"],
        "status": row["state"],
        "valid_from": row["valid_from"].isoformat(),
        "valid_until": row["valid_until"].isoformat(),
        "verified_by": str(row["verified_by"]),
        "verified_at": row["verified_at"].isoformat(),
        "context": row["context"],
        "context_sha256": row["context_sha256"],
    } for row in rows]
    return {"items": items, "total": len(items)}


def get_profile(c, actor, class_id):
    authorize_read(c, actor, class_id)
    head = _head(c, actor, class_id)
    require(head is not None, "PROFILE_NOT_FOUND", "Lớp chưa có hồ sơ bối cảnh.", 404)
    return _view(c, actor, head)


def resolve_context(profile, overrides=None):
    overrides = overrides or {}
    unknown = sorted(set(overrides) - set(EXPRESS_OVERRIDES))
    require(not unknown, "CONTEXT_OVERRIDE_INVALID", "Chỉ hỗ trợ ghi đè thiết bị, bố trí phòng và nhịp độ.", 422,
            [{"field": field, "code": "unknown"} for field in unknown])
    if "equipment_tier" in overrides:
        requested = pedagogy_advisor.EQUIPMENT_TIER_RANK.get(overrides["equipment_tier"])
        verified = pedagogy_advisor.EQUIPMENT_TIER_RANK.get(profile["context"]["equipment_tier"])
        require(requested is not None and verified is not None and requested <= verified,
                "CONTEXT_OVERRIDE_ESCALATION", "Không thể nâng cấp thiết bị vượt quá hồ sơ đã xác minh.", 422,
                [{"field": "overrides.equipment_tier", "code": "escalation"}])
    resolved = copy.deepcopy(profile["context"])
    for field in EXPRESS_OVERRIDES:
        if field in overrides:
            resolved[field] = overrides[field]
    resolved = validate_context(resolved)
    return pedagogy_advisor.resolved_context(resolved, {
        "profile_id": profile["profile_id"], "profile_revision": profile["revision"],
        "profile_context_sha256": profile["context_sha256"], "overrides": overrides})


def _annotation(concept):
    annotation = concept.get("annotation")
    require(isinstance(annotation, dict), "CONTENT_REVIEW_REQUIRED",
            "Khái niệm thiếu chú giải sư phạm đã duyệt.", 409)
    missing = [field for field in ANNOTATION_FIELDS if field not in annotation]
    require(not missing, "CONTENT_REVIEW_REQUIRED", "Chú giải sư phạm chưa đầy đủ.", 409,
            [{"field": field, "code": "required"} for field in missing])
    return annotation


def recommend(c, actor, class_id, concept_id, curriculum_version, overrides=None, synthetic=False,
              profile_id=None, profile_revision=None):
    _require_lesson_author(c, actor, class_id)
    head = _head(c, actor, class_id)
    require(head is not None, "PROFILE_REQUIRED", "Lớp chưa có hồ sơ bối cảnh đã xác minh.", 409)
    require(head["state"] == "VERIFIED", "PROFILE_REQUIRED", "Hồ sơ bối cảnh đã bị thu hồi.", 409)
    if profile_id is not None:
        require(str(head["id"]) == str(profile_id), "PROFILE_REQUIRED",
                "Hồ sơ bối cảnh không còn là hồ sơ hiện hành.", 409)
    if profile_revision is not None:
        require(head["current_revision"] == profile_revision, "RECOMMENDATION_STALE",
                "Hồ sơ bối cảnh đã thay đổi ở phiên khác.", 409)
    revision = _revision(c, actor, head["id"], head["current_revision"])
    now = c.execute("SELECT now() AS ts").fetchone()["ts"]
    require(revision["valid_from"] <= now < revision["valid_until"], "PROFILE_REQUIRED",
            "Hồ sơ bối cảnh đã hết hiệu lực.", 409)
    concept = load_concept(c, curriculum_version, concept_id, allow_draft=synthetic)
    annotation = _annotation(concept)
    profile = _profile_snapshot(head, revision)
    resolved = resolve_context(profile, overrides)
    record_id = uuid4()
    created_at = c.execute("SELECT now() AS ts").fetchone()["ts"]
    metadata = {
        "id": record_id, "class_id": class_id, "actor_id": actor.user_id,
        "concept_id": concept_id, "curriculum_version": curriculum_version,
        "packet_sha256": concept.get("_packet_sha256"),
        "profile_id": head["id"], "profile_revision": head["current_revision"],
        "profile_context_sha256": revision["context_sha256"], "overrides": resolved["overrides"],
        "created_at": created_at.isoformat(),
        "expires_at": (created_at + timedelta(seconds=RECOMMENDATION_TTL_SECONDS)).isoformat(),
    }
    try:
        record = pedagogy_advisor.recommend_record(resolved["context"], annotation, metadata)
    except ValueError:
        raise DomainError("NO_FEASIBLE_STRATEGY", "Không có chiến lược khả thi cho bối cảnh và nội dung này.", 422,
                          [{"field": "primary", "code": "NO_FEASIBLE_STRATEGY"}])
    stored_context = record["resolved_context"]
    c.execute(
        """INSERT INTO pedagogical_recommendations(tenant_id,id,actor_id,class_id,profile_id,profile_revision,
             curriculum_version,concept_id,policy_version,policy_sha256,resolved_context,context_sha256,
             recommendation,recommendation_sha256,created_at,expires_at)
           VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        (actor.tenant_id, record_id, actor.user_id, class_id, head["id"], head["current_revision"],
         curriculum_version, concept_id, record["policy_version"], record["policy_sha256"],
         Jsonb(stored_context), stored_context["context_sha256"], Jsonb(record),
         record["recommendation_sha256"], created_at,
         created_at + timedelta(seconds=RECOMMENDATION_TTL_SECONDS)))
    return record


def _resolve_class(c, actor):
    rows = c.execute(
        """SELECT DISTINCT p.class_id FROM classroom_profiles p WHERE p.tenant_id=%s AND p.state='VERIFIED'
           AND EXISTS (SELECT 1 FROM memberships m WHERE m.tenant_id=p.tenant_id AND m.class_id=p.class_id
           AND m.user_id=%s AND m.revoked_at IS NULL AND m.starts_at<=now() AND now()<m.ends_at
           AND 'lesson_author'=ANY(m.actions))""", (actor.tenant_id, actor.user_id)).fetchall()
    require(len(rows) == 1, "CLASS_CONTEXT_REQUIRED", "Cần chọn đúng một lớp có hồ sơ đã xác minh.", 409)
    return rows[0]["class_id"]


def _resolve_version(c, concept_id, synthetic):
    rows = c.execute(
        """SELECT p.version FROM lesson_curriculum_packets p
           JOIN lesson_curriculum_concepts cc ON cc.version=p.version
           WHERE cc.concept_id=%s AND (p.status='PUBLISHED' OR (%s AND p.status='INTERNAL_DRAFT'))
           AND p.valid_from<=now() AND now()<p.valid_until ORDER BY p.version""",
        (concept_id, synthetic)).fetchall()
    require(len(rows) == 1, "CONCEPT_GROUNDING_MISSING", "Cần đúng một gói chương trình hiện hành.", 409)
    return rows[0]["version"]


def resolve_and_recommend(c, actor, concept_id, class_id=None, curriculum_version=None, overrides=None,
                          synthetic=False, profile_id=None, profile_revision=None):
    if class_id is None:
        class_id = _resolve_class(c, actor)
    if curriculum_version is None:
        curriculum_version = _resolve_version(c, concept_id, synthetic)
    return recommend(c, actor, class_id, concept_id, curriculum_version, overrides, synthetic,
                     profile_id, profile_revision)


def _recommendation_row(c, actor, recommendation_id):
    return c.execute("SELECT * FROM pedagogical_recommendations WHERE tenant_id=%s AND id=%s",
                     (actor.tenant_id, recommendation_id)).fetchone()


def _assert_current(c, actor, row, synthetic=False):
    head = _head(c, actor, row["class_id"])
    require(head is not None and head["state"] == "VERIFIED"
            and head["current_revision"] == row["profile_revision"],
            "RECOMMENDATION_STALE", "Hồ sơ bối cảnh đã thay đổi; cần tính lại thẻ gợi ý.", 409)
    revision = _revision(c, actor, head["id"], head["current_revision"])
    now = c.execute("SELECT now() AS ts").fetchone()["ts"]
    require(revision["valid_from"] <= now < revision["valid_until"],
            "RECOMMENDATION_STALE", "Hồ sơ bối cảnh đã hết hiệu lực.", 409)
    require(now < row["expires_at"], "RECOMMENDATION_STALE", "Thẻ gợi ý đã hết hạn.", 409)
    require(row["policy_version"] == pedagogy_advisor.POLICY_VERSION
            and row["policy_sha256"] == pedagogy_advisor.policy_sha256(),
            "RECOMMENDATION_STALE", "Chính sách sư phạm đã thay đổi; cần tính lại.", 409)
    packet = c.execute(
        "SELECT status,valid_from,valid_until FROM lesson_curriculum_packets WHERE version=%s",
        (row["curriculum_version"],)).fetchone()
    now = c.execute("SELECT now() AS ts").fetchone()["ts"]
    allowed_status = {"PUBLISHED", "INTERNAL_DRAFT"} if synthetic else {"PUBLISHED"}
    require(packet is not None and packet["status"] in allowed_status
            and packet["valid_from"] <= now < packet["valid_until"],
            "RECOMMENDATION_STALE", "Gói chương trình nguồn không còn hiệu lực.", 409)
    concept = c.execute("SELECT packet FROM lesson_curriculum_concepts WHERE version=%s AND concept_id=%s",
                        (row["curriculum_version"], row["concept_id"])).fetchone()
    require(concept is not None, "RECOMMENDATION_STALE", "Nguồn chương trình không còn khả dụng.", 409)
    annotation = concept["packet"].get("annotation")
    require(isinstance(annotation, dict)
            and pedagogy_advisor.digest(annotation) == row["recommendation"]["annotation_sha256"],
            "RECOMMENDATION_STALE", "Chú giải nguồn đã thay đổi; cần tính lại.", 409)


def assert_consumable(c, actor, recommendation_id, synthetic=False):
    row = _recommendation_row(c, actor, recommendation_id)
    require(row is not None, "RECOMMENDATION_NOT_FOUND", "Không tìm thấy thẻ gợi ý.", 404)
    require(row["actor_id"] == actor.user_id, "RECOMMENDATION_ACCESS_DENIED",
            "Chỉ tác giả thẻ gợi ý được sử dụng.", 403)
    _require_lesson_author(c, actor, row["class_id"])
    _assert_current(c, actor, row, synthetic)
    return row


def get_recommendation(c, actor, recommendation_id):
    row = _recommendation_row(c, actor, recommendation_id)
    require(row is not None, "RECOMMENDATION_NOT_FOUND", "Không tìm thấy thẻ gợi ý.", 404)
    if row["actor_id"] != actor.user_id:
        _require_reviewer(c, actor, row["class_id"])
    return row["recommendation"]


def _generation_request(c, actor, plan, record, choice="PRIMARY", annotation=None):
    stored = c.execute(
        """SELECT frozen_input FROM lesson_job_inputs WHERE tenant_id=%s AND plan_id=%s
           ORDER BY deadline_at DESC LIMIT 1""", (actor.tenant_id, plan["id"])).fetchone()
    previous = stored["frozen_input"] if stored else {}
    if not isinstance(previous, dict) or "title" not in previous:
        previous = {}
    concept = c.execute(
        "SELECT title FROM lesson_curriculum_concepts WHERE version=%s AND concept_id=%s",
        (record["curriculum_version"], record["concept_id"])).fetchone()
    fallback_title = concept["title"] if concept else record["concept_id"]
    context = record["resolved_context"]["context"]
    from khtn.domain.execution_spec import compile_execution_spec

    spec = compile_execution_spec(record, choice, annotation)
    return {
        "concept_id": record["concept_id"],
        "curriculum_version": record["curriculum_version"],
        "class_id": str(plan["class_id"]),
        "title": previous.get("title") or fallback_title,
        "duration_minutes": context["duration_minutes"],
        "class_size": context["class_size"],
        "pattern": spec.framework,
        "notes": previous.get("notes", ""),
        "execution_spec": spec.model_dump(mode="json"),
    }


def bind_recommendation(c, actor, plan_id, recommendation_id, choice, expected_revision=None,
                        recommendation_sha256=None, synthetic=False):
    plan = lesson_planner.plan_row(c, actor.tenant_id, plan_id, lock=True)
    lesson_planner.authorize_owner(c, actor, plan, "read")
    _require_lesson_author(c, actor, plan["class_id"])
    if expected_revision is not None:
        require(plan["current_revision"] == expected_revision, "VERSION_CONFLICT",
                "Giáo án đã thay đổi ở phiên khác.", 409)
    row = assert_consumable(c, actor, recommendation_id, synthetic)
    require(row["class_id"] == plan["class_id"], "RECOMMENDATION_CLASS_MISMATCH",
            "Thẻ gợi ý không thuộc lớp của giáo án.", 422)
    record = row["recommendation"]
    if recommendation_sha256 is not None:
        require(record["recommendation_sha256"] == recommendation_sha256, "RECOMMENDATION_STALE",
                "Thẻ gợi ý đã thay đổi; cần tính lại.", 409)
    choice = str(choice or "").upper()
    require(choice in {"PRIMARY", "FALLBACK"}, "INVALID_REQUEST", "Lựa chọn chiến lược không hợp lệ.", 422)
    if choice == "FALLBACK":
        require(record["fallback"]["status"] == "AVAILABLE" and record["fallback"]["candidate"] is not None,
                "FALLBACK_UNAVAILABLE", "Phương án dự phòng không khả dụng.", 409)
    concept = load_concept(c, record["curriculum_version"], record["concept_id"], allow_draft=synthetic)
    request = _generation_request(c, actor, plan, record, choice, concept.get("annotation"))
    request["recommendation"] = {
        "recommendation_id": str(row["id"]),
        "recommendation_sha256": record["recommendation_sha256"],
        "choice": choice,
        "selection_status": "AS_RECOMMENDED",
        "override_reason": "",
        "expected_base_revision": plan["current_revision"],
    }
    result = lesson_planner.enqueue_replacement(c, actor, plan, request, str(recommendation_id))
    result["choice"] = choice
    result["recommendation_id"] = str(row["id"])
    result["recommendation_sha256"] = record["recommendation_sha256"]
    return result


def consume(c, actor, recommendation_id, plan_id=None, choice=None, synthetic=False):
    row = assert_consumable(c, actor, recommendation_id, synthetic)
    if plan_id is None:
        return {"id": str(row["id"]), "class_id": str(row["class_id"]), "status": "CONSUMED",
                "recommendation": row["recommendation"]}
    return bind_recommendation(c, actor, plan_id, recommendation_id, choice or "PRIMARY", synthetic=synthetic)
