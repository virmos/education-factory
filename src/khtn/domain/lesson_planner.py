"""Immutable lesson plan lifecycle, revisions and human review."""
from __future__ import annotations

from uuid import UUID, uuid4

from psycopg.types.json import Jsonb

from .errors import require
from .lesson_contracts import (
    EditRequest,
    GenerateRequest,
    ReviewRequest,
    canonical_bytes,
    content_hash,
)
from .lesson_curriculum import load_concept
from .pedagogy_engine import validate_content
from .scope import Principal, authorize_class
from khtn.persistence import jobs

APPROVAL_CHECKS = {"curriculum", "pedagogy", "logistics", "differentiation", "safety"}


def plan_row(c, tenant_id, plan_id, lock=False):
    row = c.execute("SELECT * FROM lesson_plans WHERE tenant_id=%s AND id=%s"
                    + (" FOR UPDATE" if lock else ""), (tenant_id, plan_id)).fetchone()
    require(row is not None, "LESSON_ACCESS_DENIED", "Không có quyền truy cập giáo án.", 403)
    return row


def authorize_owner(c, actor, plan, action="read"):
    authorize_class(c, actor, plan["class_id"], action)
    require(plan["owner_id"] == actor.user_id, "LESSON_ACCESS_DENIED", "Chỉ tác giả được sửa giáo án.", 403)


def authorize_reviewer(c, actor, plan):
    require(plan["owner_id"] != actor.user_id, "LESSON_ACCESS_DENIED",
            "Không thể tự duyệt giáo án của mình.", 403)
    user = c.execute("SELECT role FROM users WHERE tenant_id=%s AND id=%s",
                     (actor.tenant_id, actor.user_id)).fetchone()
    require(user is not None and user["role"] in {"lead", "administrator"}, "LESSON_ACCESS_DENIED",
            "Chỉ tổ trưởng hoặc quản trị viên được duyệt.", 403)
    authorize_class(c, actor, plan["class_id"], "lesson_review")


def _revision_content(c, row):
    if row["current_revision"] is None:
        return None
    revision = c.execute(
        "SELECT * FROM lesson_plan_revisions WHERE tenant_id=%s AND plan_id=%s AND revision=%s",
        (row["tenant_id"], row["id"], row["current_revision"]),
    ).fetchone()
    return revision


def _view(c, row):
    revision = _revision_content(c, row)
    base = {"id": str(row["id"]), "class_id": str(row["class_id"]), "owner_id": str(row["owner_id"]),
            "status": row["status"], "current_revision": row["current_revision"],
            "duration_minutes": (revision["content"]["duration_minutes"] if revision else None),
            "title": (revision["content"]["title"] if revision else None),
            "updated_at": row["updated_at"].isoformat(),
            "created_at": row["created_at"].isoformat()}
    if revision:
        base["content_sha256"] = revision["content_sha256"]
        base["content"] = revision["content"]
    review = c.execute("SELECT * FROM lesson_plan_reviews WHERE tenant_id=%s AND plan_id=%s ORDER BY revision DESC",
                       (row["tenant_id"], row["id"])).fetchall()
    base["reviews"] = [{"revision": item["revision"], "decision": item["decision"], "reason": item["reason"],
                        "reviewer_id": str(item["reviewer_id"]), "content_sha256": item["content_sha256"],
                        "created_at": item["created_at"].isoformat()} for item in review]
    recommendation = _initial_recommendation(c, row)
    if recommendation is not None:
        base["initial_recommendation"] = recommendation
    return base


def _initial_recommendation(c, row):
    recommendation_id = row.get("initial_recommendation_id")
    if not recommendation_id:
        return None
    record = c.execute(
        "SELECT recommendation FROM pedagogical_recommendations WHERE tenant_id=%s AND id=%s",
        (row["tenant_id"], recommendation_id)).fetchone()
    return record["recommendation"] if record else None


def create_plan(c, actor: Principal, payload, synthetic):
    body = GenerateRequest.model_validate(payload)
    return _create_plan(c, actor, body, synthetic)


def _create_plan(c, actor: Principal, body, synthetic, binding=None, record=None):
    authorize_class(c, actor, body.class_id, "read")
    concept = load_concept(c, body.curriculum_version, body.concept_id, allow_draft=synthetic)
    require(concept["_packet_status"] in {"PUBLISHED", "INTERNAL_DRAFT"}, "CONTENT_REVIEW_REQUIRED",
            "Gói chương trình chưa sẵn sàng.", 409)
    plan_id = uuid4()
    request = body.model_dump(mode="json")
    request["title"] = request["title"].strip()
    initial_id = initial_context = initial_strategy = None
    if binding is not None:
        from .execution_spec import compile_execution_spec

        spec = compile_execution_spec(record, binding["choice"], concept.get("annotation"))
        request["execution_spec"] = spec.model_dump(mode="json")
        request["recommendation"] = binding
        initial_id = record["id"]
        if binding["choice"] == "FALLBACK":
            initial_context = record["fallback"]["resolved_context"]
            initial_strategy = record["fallback"]["candidate"]["strategy"]
        else:
            initial_context = record["resolved_context"]
            initial_strategy = record["primary"]["strategy"]
    frozen = canonical_bytes(request)
    c.execute(
        """INSERT INTO lesson_plans(tenant_id,id,class_id,owner_id,status,current_revision,
             initial_recommendation_id,initial_context,initial_strategy)
           VALUES(%s,%s,%s,%s,'GENERATING',NULL,%s,%s,%s)""",
        (actor.tenant_id, plan_id, body.class_id, actor.user_id, initial_id,
         Jsonb(initial_context) if initial_context is not None else None, initial_strategy),
    )
    job = jobs.enqueue(c, actor, body.class_id, "LESSON_GENERATE", {"plan_id": str(plan_id), "request": request})
    import hashlib

    c.execute(
        """INSERT INTO lesson_job_inputs(tenant_id,job_id,plan_id,base_revision,frozen_input,input_sha256,
             deadline_at,expires_at) VALUES(%s,%s,%s,NULL,%s,%s,now()+interval '300 seconds',
             now()+interval '72 hours')""",
        (actor.tenant_id, job["id"], plan_id, Jsonb(request), hashlib.sha256(frozen).hexdigest()),
    )
    return {"id": str(plan_id), "status": "GENERATING", "job_id": job["id"], "current_revision": None,
            "recommendation_id": str(initial_id) if initial_id is not None else None}


def create_bound_plan(c, actor: Principal, payload, synthetic):
    body = GenerateRequest.model_validate({key: value for key, value in payload.items() if key != "selection"})
    selection = payload.get("selection") if isinstance(payload, dict) else None
    require(isinstance(selection, dict), "INVALID_REQUEST", "Thiếu lựa chọn chiến lược.", 422,
            [{"field": "selection", "code": "required"}])
    from khtn.application import pedagogical_recommendations

    recommendation_id = selection.get("recommendation_id")
    require(bool(recommendation_id), "INVALID_REQUEST", "Thiếu mã thẻ gợi ý.", 422,
            [{"field": "selection.recommendation_id", "code": "required"}])
    choice = str(selection.get("choice") or "").upper()
    require(choice in {"PRIMARY", "FALLBACK"}, "INVALID_REQUEST", "Lựa chọn chiến lược không hợp lệ.", 422,
            [{"field": "selection.choice", "code": "literal_error"}])
    row = pedagogical_recommendations.assert_consumable(c, actor, UUID(str(recommendation_id)), synthetic)
    require(row["class_id"] == body.class_id, "RECOMMENDATION_CLASS_MISMATCH",
            "Thẻ gợi ý không thuộc lớp của giáo án.", 422)
    record = row["recommendation"]
    require(record["recommendation_sha256"] == selection.get("recommendation_sha256"),
            "RECOMMENDATION_STALE", "Thẻ gợi ý đã thay đổi; cần tính lại.", 409)
    if choice == "FALLBACK":
        require(record["fallback"]["status"] == "AVAILABLE" and record["fallback"].get("candidate") is not None,
                "FALLBACK_UNAVAILABLE", "Phương án dự phòng không khả dụng.", 422)
    binding = {"recommendation_id": str(row["id"]), "recommendation_sha256": record["recommendation_sha256"],
               "choice": choice, "selection_status": "AS_RECOMMENDED", "override_reason": "",
               "expected_base_revision": None}
    return _create_plan(c, actor, body, synthetic, binding=binding, record=record)


def enqueue_replacement(c, actor, plan, request, recommendation):
    import hashlib

    job = jobs.enqueue(c, actor, plan["class_id"], "LESSON_GENERATE",
                       {"plan_id": str(plan["id"]), "request": request})
    frozen = canonical_bytes(request)
    c.execute(
        """INSERT INTO lesson_job_inputs(tenant_id,job_id,plan_id,base_revision,frozen_input,input_sha256,
             deadline_at,expires_at) VALUES(%s,%s,%s,%s,%s,%s,now()+interval '300 seconds',
             now()+interval '72 hours')""",
        (actor.tenant_id, job["id"], plan["id"], plan["current_revision"], Jsonb(request),
         hashlib.sha256(frozen).hexdigest()),
    )
    c.execute("UPDATE lesson_plans SET status='GENERATING',updated_at=now() WHERE tenant_id=%s AND id=%s",
              (actor.tenant_id, plan["id"]))
    created_at = c.execute("SELECT created_at FROM durable_jobs WHERE tenant_id=%s AND id=%s",
                           (actor.tenant_id, job["id"])).fetchone()["created_at"]
    return {"id": job["id"], "plan_id": str(plan["id"]), "state": "QUEUED",
            "created_at": created_at.isoformat(), "current_revision": plan["current_revision"],
            "recommendation_id": recommendation}


def get_plan(c, actor, plan_id):
    row = plan_row(c, actor.tenant_id, plan_id)
    if row["owner_id"] != actor.user_id:
        authorize_reviewer(c, actor, row)
    else:
        authorize_class(c, actor, row["class_id"], "read")
    return _view(c, row)


def list_plans(c, actor, class_id=None, q=None, status=None, duration=None, sort="updated_desc",
               offset=0, limit=25, cursor=None):
    import base64
    import json

    scope = "(p.owner_id=%s OR EXISTS(SELECT 1 FROM memberships m WHERE m.tenant_id=p.tenant_id " \
            "AND m.class_id=p.class_id AND m.user_id=%s AND m.revoked_at IS NULL AND m.starts_at<=now() " \
            "AND now()<m.ends_at AND 'lesson_review'=ANY(m.actions)))"
    clauses, params = ["p.tenant_id=%s", scope], [actor.tenant_id, actor.user_id, actor.user_id]
    if class_id is not None:
        authorize_class(c, actor, class_id, "read")
        clauses.append("p.class_id=%s")
        params.append(class_id)
    if q:
        pattern = "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        clauses.append("lower(coalesce(r.content->>'title', ji.frozen_input->>'title')) LIKE %s ESCAPE '\\'")
        params.append(pattern.lower())
    if status:
        clauses.append("p.status=%s")
        params.append(status)
    if duration:
        clauses.append("coalesce((r.content->>'duration_minutes')::int,(ji.frozen_input->>'duration_minutes')::int)=%s")
        params.append(duration)
    sort_value = {
        "updated_asc": "p.updated_at", "updated_desc": "p.updated_at",
        "title_asc": "lower(coalesce(r.content->>'title', ji.frozen_input->>'title'))",
        "title_desc": "lower(coalesce(r.content->>'title', ji.frozen_input->>'title'))",
    }.get(sort, "p.updated_at")
    order = {"updated_asc": "p.updated_at ASC, p.id", "updated_desc": "p.updated_at DESC, p.id",
             "title_asc": f"{sort_value} ASC, p.id",
             "title_desc": f"{sort_value} DESC, p.id"}.get(sort, "p.updated_at DESC, p.id")
    base = f"""FROM lesson_plans p
      LEFT JOIN lesson_plan_revisions r ON r.tenant_id=p.tenant_id AND r.plan_id=p.id AND r.revision=p.current_revision
      LEFT JOIN LATERAL (SELECT frozen_input FROM lesson_job_inputs j WHERE j.tenant_id=p.tenant_id
          AND j.plan_id=p.id ORDER BY j.deadline_at DESC LIMIT 1) ji ON true
      WHERE {' AND '.join(clauses)}"""
    binding = {"tenant_id": str(actor.tenant_id), "class_id": str(class_id) if class_id else None,
               "q": q, "status": status, "duration": duration, "sort": sort}
    if cursor is None:
        snapshot = c.execute("SELECT now() AS ts").fetchone()["ts"]
        descending = sort in {"updated_desc", "title_desc"}
        cursor_clause, cursor_params = "", []
        page_offset = max(offset, 0)
    else:
        try:
            decoded = json.loads(base64.urlsafe_b64decode(cursor.encode()).decode())
        except Exception:
            decoded = None
        require(isinstance(decoded, dict) and decoded.get("binding") == binding, "CURSOR_SCOPE_MISMATCH",
                "Con trỏ phân trang không khớp phạm vi hoặc bộ lọc hiện tại.", 422,
                [{"field": "query.cursor", "code": "scope"}])
        snapshot = decoded["snapshot"]
        descending = decoded["descending"]
        value, last_id = decoded["sort_value"], decoded["id"]
        operator = "<" if descending else ">"
        if sort in {"title_asc", "title_desc"}:
            cursor_clause = f" AND ({sort_value},p.id) {operator} (%s::text,%s::uuid)"
        else:
            cursor_clause = f" AND ({sort_value},p.id) {operator} (%s::timestamptz,%s::uuid)"
        cursor_params = [value, last_id]
        page_offset = 0
    total = c.execute(f"SELECT count(*) AS n {base} AND p.updated_at<=%s",
                      (*params, snapshot)).fetchone()["n"]
    row_limit = min(max(limit, 1), 100)
    rows = c.execute(
        f"""SELECT p.id,p.status,p.current_revision,p.updated_at,
             coalesce(r.content->>'title', ji.frozen_input->>'title') AS title,
             coalesce(r.concept_id, ji.frozen_input->>'concept_id') AS concept_id,
             coalesce((r.content->>'duration_minutes')::int,(ji.frozen_input->>'duration_minutes')::int) AS duration_minutes
           {base} AND p.updated_at<=%s{cursor_clause} ORDER BY {order} LIMIT %s OFFSET %s""",
        (*params, snapshot, *cursor_params, row_limit + 1, page_offset),
    ).fetchall()
    has_more = len(rows) > row_limit
    page = rows[:row_limit]
    def item(row):
        return {"id": str(row["id"]), "status": row["status"], "current_revision": row["current_revision"],
                "title": row["title"], "concept_id": row["concept_id"],
                "duration_minutes": row["duration_minutes"], "updated_at": row["updated_at"].isoformat()}
    next_cursor = None
    if has_more and page:
        last = page[-1]
        raw_value = last["updated_at"] if sort in {"updated_asc", "updated_desc"} else last["title"]
        payload = {"binding": binding, "snapshot": snapshot.isoformat() if hasattr(snapshot, "isoformat") else str(snapshot),
                   "descending": sort in {"updated_desc", "title_desc"},
                   "sort_value": raw_value.isoformat() if hasattr(raw_value, "isoformat") else raw_value,
                   "id": str(last["id"])}
        next_cursor = base64.urlsafe_b64encode(json.dumps(payload, sort_keys=True).encode()).decode()
    return {"items": [item(row) for row in page], "total": total, "next_cursor": next_cursor}


def publish_revision(c, actor, plan_id, content, base_revision=None, recommendation_id=None):
    row = plan_row(c, actor.tenant_id, plan_id, lock=True)
    validate_content(content)
    digest = content_hash(content)
    revision = (row["current_revision"] or 0) + 1
    c.execute(
        """INSERT INTO lesson_plan_revisions(tenant_id,plan_id,revision,curriculum_version,concept_id,content,
             content_sha256,created_by,recommendation_id) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        (actor.tenant_id, plan_id, revision, content.curriculum_version, content.concept_id,
         Jsonb(content.model_dump(mode="json")), digest, row["owner_id"], recommendation_id),
    )
    for activity in content.activities:
        payload = activity.model_dump(mode="json")
        c.execute(
            """INSERT INTO learning_activities(tenant_id,plan_id,revision,id,ordinal,setting,period,
                 duration_minutes,duration_locked,payload)
               VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            (actor.tenant_id, plan_id, revision, activity.id, activity.order, activity.setting, activity.period,
             activity.duration_minutes, activity.duration_locked, Jsonb(payload)),
        )

    c.execute(
        """UPDATE lesson_plans SET status='DRAFT',current_revision=%s,updated_at=now()
           WHERE tenant_id=%s AND id=%s""", (revision, actor.tenant_id, plan_id),
    )
    return {"id": str(plan_id), "revision": revision, "status": "DRAFT", "content_sha256": digest}


def save_edit(c, actor, plan_id, payload, allow_draft=False):
    body = EditRequest.model_validate(payload)
    row = plan_row(c, actor.tenant_id, plan_id, lock=True)
    authorize_owner(c, actor, row, "read")
    require(row["status"] in {"DRAFT", "FAILED"}, "LESSON_STATE", "Không thể sửa giáo án ở trạng thái hiện tại.", 409)
    require(body.expected_revision == row["current_revision"], "VERSION_CONFLICT",
            "Giáo án đã được thay đổi ở phiên khác.", 409)
    from . import lesson_editor

    return lesson_editor.apply_edit(c, actor, row, body.content, allow_draft)


def validate_recommendation_binding(c, tenant_id, content, allow_draft=False):
    payload = content.model_dump(mode="json") if hasattr(content, "model_dump") else dict(content)
    if payload.get("schema_version") != "lesson-content-v2":
        return None
    metadata = payload.get("recommendation_metadata") or {}
    selection = metadata.get("selection") or {}
    recommendation_id = selection.get("recommendation_id")
    require(bool(recommendation_id), "RECOMMENDATION_STALE", "Thiếu mã thẻ gợi ý trong nội dung.", 409)
    row = c.execute("SELECT recommendation FROM pedagogical_recommendations WHERE tenant_id=%s AND id=%s",
                    (tenant_id, recommendation_id)).fetchone()
    require(row is not None, "RECOMMENDATION_STALE", "Thẻ gợi ý không còn khả dụng.", 409)
    record = row["recommendation"]
    require(record["recommendation_sha256"] == selection.get("recommendation_sha256"),
            "RECOMMENDATION_STALE", "Thẻ gợi ý đã thay đổi; cần tính lại.", 409)
    from .execution_spec import compile_execution_spec, validate_execution_spec

    concept = load_concept(c, record["curriculum_version"], record["concept_id"], allow_draft=allow_draft)
    choice = selection.get("choice")
    spec = compile_execution_spec(record, choice, concept.get("annotation"))
    validate_execution_spec(payload, spec.model_dump(mode="json"), record, choice, concept.get("annotation"))
    return record


def submit_review(c, actor, plan_id, expected_revision):
    row = plan_row(c, actor.tenant_id, plan_id, lock=True)
    authorize_owner(c, actor, row, "read")
    require(row["status"] == "DRAFT" and row["current_revision"] == expected_revision, "STATE_CONFLICT",
            "Bản nháp không ở trạng thái có thể trình duyệt.", 409)
    c.execute("UPDATE lesson_plans SET status='IN_REVIEW',updated_at=now() WHERE tenant_id=%s AND id=%s",
              (actor.tenant_id, plan_id))
    return {"id": str(plan_id), "status": "IN_REVIEW", "current_revision": row["current_revision"]}


def review(c, actor, plan_id, payload):
    body = ReviewRequest.model_validate(payload)
    row = plan_row(c, actor.tenant_id, plan_id, lock=True)
    authorize_reviewer(c, actor, row)
    require(row["current_revision"] == body.expected_revision, "VERSION_CONFLICT",
            "Phiên bản cần duyệt không còn hiện hành.", 409)
    revision = _revision_content(c, row)
    require(revision["content_sha256"] == body.content_sha256, "VERSION_CONFLICT",
            "Nội dung đã thay đổi; tải lại trước khi duyệt.", 409)
    if body.decision == "APPROVE":
        require(all(body.checks.get(key) is True for key in APPROVAL_CHECKS), "REVIEW_CHECKS",
                "Cần xác nhận đủ năm tiêu chí duyệt.", 422,
                [{"field": f"checks.{key}", "code": "required"} for key in sorted(APPROVAL_CHECKS)])
        checks = {key: True for key in APPROVAL_CHECKS}
    else:
        require(bool(body.reason.strip()), "REVIEW_REASON", "Cần nêu lý do từ chối.", 422)
        checks = body.checks
    c.execute(
        """INSERT INTO lesson_plan_reviews(tenant_id,id,plan_id,revision,reviewer_id,decision,content_sha256,
             reason,checks) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        (actor.tenant_id, uuid4(), plan_id, row["current_revision"], actor.user_id, body.decision,
         revision["content_sha256"], body.reason.strip() or "Đã duyệt", Jsonb(checks)),
    )
    new_status = "APPROVED" if body.decision == "APPROVE" else "DRAFT"
    c.execute("UPDATE lesson_plans SET status=%s,updated_at=now() WHERE tenant_id=%s AND id=%s",
              (new_status, actor.tenant_id, plan_id))
    return {"id": str(plan_id), "status": new_status, "current_revision": row["current_revision"],
            "decision": body.decision}


def review_v2(c, actor, plan_id, payload):
    body = payload if isinstance(payload, dict) else payload.model_dump(mode="json")
    expected_revision = body.get("expected_revision")
    content_sha256 = body.get("content_sha256")
    checks = body.get("checks") if isinstance(body.get("checks"), dict) else {}
    incomplete = [key for key in sorted(APPROVAL_CHECKS) if checks.get(key) is not True]
    row = plan_row(c, actor.tenant_id, plan_id, lock=True)
    require(row["owner_id"] != actor.user_id, "INDEPENDENT_REVIEW_REQUIRED",
            "Người duyệt phải độc lập với tác giả giáo án.", 403)
    authorize_reviewer(c, actor, row)
    require(not incomplete, "REVIEW_CHECKS_INCOMPLETE", "Cần xác nhận đủ năm tiêu chí duyệt.", 422,
            [{"field": f"checks.{key}", "code": "incomplete"} for key in incomplete])
    require(row["current_revision"] is not None and row["current_revision"] == expected_revision,
            "REVIEW_REVISION_STALE", "Phiên bản cần duyệt không còn hiện hành.", 409)
    revision = _revision_content(c, row)
    require(revision is not None and revision["content_sha256"] == content_sha256,
            "REVIEW_REVISION_STALE", "Nội dung đã thay đổi; tải lại trước khi duyệt.", 409)
    existing = c.execute(
        "SELECT id FROM lesson_plan_reviews WHERE tenant_id=%s AND plan_id=%s AND revision=%s",
        (actor.tenant_id, plan_id, row["current_revision"])).fetchone()
    require(existing is None, "REVIEW_REVISION_STALE", "Phiên bản này đã được duyệt.", 409)
    review_id = uuid4()
    canonical_checks = {key: True for key in APPROVAL_CHECKS}
    c.execute(
        """INSERT INTO lesson_plan_reviews(tenant_id,id,plan_id,revision,reviewer_id,decision,content_sha256,
             reason,checks) VALUES(%s,%s,%s,%s,%s,'APPROVE',%s,%s,%s)""",
        (actor.tenant_id, review_id, plan_id, row["current_revision"], actor.user_id,
         revision["content_sha256"], "Đã kiểm tra đủ năm tiêu chí.", Jsonb(canonical_checks)),
    )
    c.execute("UPDATE lesson_plans SET status='APPROVED',updated_at=now() WHERE tenant_id=%s AND id=%s",
              (actor.tenant_id, plan_id))
    return {"schema_version": "lesson-review-v2", "plan_id": str(plan_id),
            "revision": row["current_revision"], "content_sha256": revision["content_sha256"],
            "review_id": str(review_id), "reviewer_id": str(actor.user_id), "state": "APPROVED",
            "checks": canonical_checks}


def plan_projection(c, actor, plan_id, revision=None):
    row = plan_row(c, actor.tenant_id, plan_id)
    if row["owner_id"] != actor.user_id:
        authorize_reviewer(c, actor, row)
    else:
        authorize_class(c, actor, row["class_id"], "read")
    revision_number = revision if revision is not None else row["current_revision"]
    require(revision_number is not None, "LESSON_STATE", "Giáo án chưa có phiên bản để xem.", 409)
    stored = c.execute(
        "SELECT * FROM lesson_plan_revisions WHERE tenant_id=%s AND plan_id=%s AND revision=%s",
        (actor.tenant_id, plan_id, revision_number)).fetchone()
    require(stored is not None, "NOT_FOUND", "Không tìm thấy phiên bản cần xem.", 404)
    review = c.execute(
        "SELECT * FROM lesson_plan_reviews WHERE tenant_id=%s AND plan_id=%s AND revision=%s",
        (actor.tenant_id, plan_id, revision_number)).fetchone()
    from khtn.rendering.lesson_plan import (CONVERTER_VERSIONS, TEMPLATE_VERSION, build_projection,
                                            projection_sha256)

    view = dict(review) if review else None
    projection = build_projection(stored["content"], view)
    require(projection_sha256(projection) == projection["projection_sha256"],
            "LESSON_PROJECTION_INVALID", "Mã băm của bản chiếu không hợp lệ.", 500)
    return {"schema_version": "lesson-projection-v2", "plan_id": str(plan_id), "revision": revision_number,
            "content_sha256": stored["content_sha256"], "projection_sha256": projection["projection_sha256"],
            "template_version": TEMPLATE_VERSION, "converter_versions": CONVERTER_VERSIONS,
            "projection": projection}


def plan_totals(content):
    in_class = [activity for activity in content.activities if activity.setting == "IN_CLASS"]
    periods = {}
    for activity in in_class:
        periods[activity.period] = periods.get(activity.period, 0) + activity.duration_minutes
    total = sum(activity.duration_minutes for activity in in_class)
    return {"declared_minutes": content.duration_minutes, "in_class_minutes": total,
            "periods": {str(period): minutes for period, minutes in sorted(periods.items())},
            "balanced": total == content.duration_minutes}


def require_balanced_plan(content):
    totals = plan_totals(content)
    require(totals["balanced"], "LESSON_TIME_TOTAL",
            f"Tổng thời gian trên lớp phải bằng {content.duration_minutes} phút.", 422,
            [{"field": "activities.duration_minutes", "code": "sum"}])
    return totals


def strategy_binding(content):
    metadata = getattr(content, "recommendation_metadata", None)
    require(metadata is not None, "STRATEGY_MISSING", "Giáo án chưa gắn chiến lược sư phạm.", 409)
    return {"recommendation_id": str(metadata.selection.recommendation_id),
            "recommendation_sha256": metadata.selection.recommendation_sha256,
            "choice": metadata.selection.choice, "strategy": metadata.strategy,
            "candidate_id": metadata.candidate_id, "policy_sha256": metadata.policy_sha256,
            "selection_status": metadata.selection_status}


def source_anchors(content):
    anchors = [{"kind": "ASSESSMENT", "question_id": str(link.question_id),
                "rubric_id": str(link.rubric_id), "rubric_version": link.rubric_version,
                "snapshot_sha256": link.snapshot_sha256} for link in content.assessment_links]
    metadata = getattr(content, "recommendation_metadata", None)
    if metadata is not None:
        anchors.insert(0, {"kind": "PRE", "recommendation_id": str(metadata.selection.recommendation_id),
                           "recommendation_sha256": metadata.selection.recommendation_sha256,
                           "choice": metadata.selection.choice, "policy_sha256": metadata.policy_sha256})
    return anchors
