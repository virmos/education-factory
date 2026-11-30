from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from uuid import uuid4

from psycopg.types.json import Jsonb

from khtn.domain import pedagogical_recommendations as recommendations
from khtn.domain.assessment_common import as_uuid, ensure_enrolled, require_teacher, self_student
from khtn.domain.errors import require
from khtn.domain.recent_evidence import summarize
from khtn.domain.scope import authorize_class

VARIANT_DRAFT = "DRAFT"
VARIANT_PUBLISHED = "PUBLISHED"


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False, default=str)


def _digest(value):
    return hashlib.sha256(_canonical(value).encode("utf-8")).hexdigest()


def _stored_source(c, objective_id):
    row = c.execute(
        """SELECT version,title,packet FROM lesson_curriculum_concepts
           WHERE concept_id=%s ORDER BY version DESC LIMIT 1""",
        (objective_id,),
    ).fetchone()
    require(row is not None, "VARIANT_SOURCE_MISSING",
            "Chưa có nội dung bài học đã lưu cho mục tiêu này.", 409)
    packet = row["packet"] if isinstance(row["packet"], dict) else {}
    claims = [entry.get("text") for entry in packet.get("claims", []) if entry.get("text")]
    by_id = {entry.get("id"): entry.get("text") for entry in packet.get("claims", [])}
    corrections = [by_id.get(entry.get("correction_claim_id"))
                   for entry in packet.get("misconceptions", []) if entry.get("correction_claim_id")]
    corrections = [text for text in corrections if text]
    require(bool(claims), "VARIANT_SOURCE_MISSING", "Nội dung nguồn chưa có luận điểm học tập.", 409)
    return {
        "concept_id": objective_id,
        "title": row["title"],
        "description": packet.get("description") or "",
        "claims": claims,
        "corrections": corrections,
        "source_sha256": _digest(packet),
        "version": row["version"],
    }


def _source_activity(material):
    objective_text = " ".join(part for part in (material["title"], material["description"]) if part).strip()
    return recommendations.SourceActivity(
        objective_id=material["concept_id"],
        objective_text=objective_text or material["title"],
        source_revision=1,
        maximum_ticks=100,
        answer_key=tuple(material["claims"]),
    )


def _scaffold_text(level, material):
    lead = material["claims"][0]
    if level == "EASY":
        return f"Ví dụ mẫu: {lead} Sau đó làm theo từng bước đã hướng dẫn."
    if level == "STRETCH":
        return f"Vận dụng độc lập: {material['title']}. Tự lập luận từ {lead}"
    return f"Hướng dẫn từng bước: đọc {material['title']} và liên hệ {lead}"


def _materialize(level, material, adjustments=None):
    if adjustments is None:
        adjustments = {}
    base = recommendations.build_variants(_source_activity(material), adjustments)[level]
    pool = material["corrections"] or material["claims"]
    hint_texts = tuple(pool[index % len(pool)] for index in range(base.hints))
    practice_texts = tuple(material["claims"][index % len(material["claims"])]
                           for index in range(base.practice_items))
    return replace(base, scaffold_text=_scaffold_text(level, material),
                   hint_texts=hint_texts, practice_texts=practice_texts)


def _content(variant):
    return {
        "level": variant.level,
        "scaffold": variant.scaffold,
        "scaffold_text": variant.scaffold_text,
        "hints": variant.hints,
        "hint_texts": list(variant.hint_texts),
        "practice_items": variant.practice_items,
        "practice_texts": list(variant.practice_texts),
        "time_allowance_minutes": variant.time_allowance_minutes,
        "reading": variant.reading,
        "objective_id": variant.objective_id,
        "objective_text": variant.objective_text,
        "source_revision": variant.source_revision,
        "maximum_ticks": variant.maximum_ticks,
        "answer_key_hidden": True,
    }


def _variant_from_row(row):
    content = row["content"] if isinstance(row["content"], dict) else {}
    return recommendations.Variant(
        level=row["level"],
        objective_id=row["objective_id"],
        objective_text=row["objective_text"],
        source_revision=row["base_revision"],
        maximum_ticks=row["maximum_ticks"],
        scaffold=content.get("scaffold") or recommendations.LEVEL_PROFILE[row["level"]]["scaffold"],
        hints=int(content.get("hints", recommendations.LEVEL_PROFILE[row["level"]]["hints"])),
        practice_items=int(content.get("practice_items",
                                      recommendations.LEVEL_PROFILE[row["level"]]["practice_items"])),
        time_allowance_minutes=content.get("time_allowance_minutes",
                                           recommendations.LEVEL_PROFILE[row["level"]]["time_allowance_minutes"]),
        reading=content.get("reading") or recommendations.LEVEL_PROFILE[row["level"]]["reading"],
        answer_key=tuple(),
        answer_key_hidden=True,
        scaffold_text=content.get("scaffold_text") or "",
        hint_texts=tuple(content.get("hint_texts") or ()),
        practice_texts=tuple(content.get("practice_texts") or ()),
    )


def _loader_view(content):
    return {"level": content["level"], "scaffold": content["scaffold"],
            "scaffold_text": content["scaffold_text"], "hints": content["hints"],
            "hint_texts": list(content["hint_texts"]), "practice_items": content["practice_items"],
            "practice_texts": list(content["practice_texts"]),
            "time_allowance_minutes": content["time_allowance_minutes"], "reading": content["reading"],
            "objective_id": content["objective_id"], "objective_text": content["objective_text"],
            "source_revision": content["source_revision"], "maximum_ticks": content["maximum_ticks"],
            "answer_key_hidden": True}


def _variant_response(row, extra=None):
    payload = {
        "id": str(row["id"]),
        "class_id": str(row["class_id"]),
        "objective_id": row["objective_id"],
        "objective_text": row["objective_text"],
        "base_revision": row["base_revision"],
        "level": row["level"],
        "content": row["content"],
        "maximum_ticks": row["maximum_ticks"],
        "source_sha256": row["source_sha256"],
        "evidence_watermark": row["evidence_watermark"],
        "revision": row["revision"],
        "status": row["status"],
        "approved_by": str(row["approved_by"]) if row["approved_by"] else None,
        "created_at": row["created_at"].isoformat(),
    }
    if extra:
        payload.update(extra)
    return payload


def _criterion_mastery(c, tenant_id, student_id, objective_id):
    """Project reviewed criterion evidence for variant authoring.

    Integrated questions keep their primary concept as navigation metadata.
    Variant assignment therefore reads the same active criterion observation
    window used by diagnosis instead of relying on a question-level mastery
    row that must not be synthesized for the primary concept.
    """
    rows = c.execute(
        """SELECT o.*,
                  (h.head_event_id=e.id AND e.kind IN ('CONFIRMED','CORRECTED')) AS active
             FROM criterion_concept_observations o
             JOIN evaluation_evidence_events e
               ON e.tenant_id=o.tenant_id AND e.id=o.event_id
             JOIN evaluation_evidence_heads h
               ON h.tenant_id=e.tenant_id AND h.evaluation_id=e.evaluation_id
             WHERE o.tenant_id=%s AND o.student_id=%s AND o.concept_id=%s
             ORDER BY o.observed_at,o.event_id""",
        (tenant_id, student_id, objective_id),
    ).fetchall()
    if not rows:
        return None
    observations = [{**row, "source_id": row["submission_id"],
                     "revision": row["authority_revision"], "reviewed": True}
                    for row in rows]
    summary = summarize(observations)
    if summary["independent_observations"] == 0 or summary["normalized_criterion_score"] is None:
        return None
    return {
        "student_id": student_id,
        "mastery_score": summary["normalized_criterion_score"],
        "evidence_band": summary["state"],
        "observed_attempts": summary["independent_observations"],
    }


def _mastery_row(c, tenant_id, student_id, objective_id):
    mapped = _criterion_mastery(c, tenant_id, student_id, objective_id)
    if mapped is not None:
        return mapped
    return c.execute(
        """SELECT student_id,mastery_score,evidence_band,observed_attempts
             FROM student_mastery_states
             WHERE tenant_id=%s AND student_id=%s AND concept_id=%s""",
        (tenant_id, student_id, objective_id),
    ).fetchone()


def evidence_watermark(c, tenant_id, class_id, objective_id):
    enrolled = c.execute(
        """SELECT DISTINCT student_id FROM enrollments
           WHERE tenant_id=%s AND class_id=%s AND starts_at<=now() AND now()<ends_at
           ORDER BY student_id""",
        (tenant_id, class_id),
    ).fetchall()
    rows = []
    for enrollment in enrolled:
        row = _mastery_row(c, tenant_id, enrollment["student_id"], objective_id)
        if row is None:
            continue
        rows.append({"student_id": str(row["student_id"]), "score": str(row["mastery_score"]),
                     "band": row["evidence_band"], "attempts": row["observed_attempts"]})
    return _digest(rows)


def preview_variants(c, actor, class_id, objective_id):
    require_teacher(c, actor)
    authorize_class(c, actor, as_uuid(class_id), "read")
    material = _stored_source(c, objective_id)
    preview = []
    for level in recommendations.LEVELS:
        preview.append(_loader_view(_content(_materialize(level, material))))
    return {"objective_id": objective_id, "source_sha256": material["source_sha256"],
            "variants": preview}


def create_variant(c, actor, payload):
    require_teacher(c, actor)
    class_id = as_uuid(payload.get("class_id"))
    authorize_class(c, actor, class_id, "assign")
    objective_id = payload.get("objective_id")
    require(isinstance(objective_id, str) and objective_id.strip(), "VARIANT_OBJECTIVE",
            "Thiếu mã mục tiêu.", 422)
    level = payload.get("level")
    require(level in recommendations.LEVELS, "VARIANT_LEVEL", "Mức độ biến thể không hợp lệ.", 422,
            [{"field": "level", "code": "enum"}])
    material = _stored_source(c, objective_id)
    variant = _materialize(level, material)
    variant_id = uuid4()
    watermark = evidence_watermark(c, actor.tenant_id, class_id, objective_id)
    row = c.execute(
        """INSERT INTO assessment_variants(tenant_id,id,actor_id,class_id,objective_id,objective_text,
             base_revision,level,content,maximum_ticks,source_sha256,evidence_watermark,revision,status,
             idempotency_key,payload_hash)
           VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,1,'DRAFT',%s,%s) RETURNING *""",
        (actor.tenant_id, variant_id, actor.user_id, class_id, variant.objective_id,
         variant.objective_text, variant.source_revision, variant.level, Jsonb(_content(variant)),
         variant.maximum_ticks, material["source_sha256"], watermark,
         payload.get("idempotency_key"), payload.get("payload_hash")),
    ).fetchone()
    return _variant_response(row)


def get_variant(c, actor, variant_id):
    row = c.execute("SELECT * FROM assessment_variants WHERE tenant_id=%s AND id=%s",
                    (actor.tenant_id, as_uuid(variant_id))).fetchone()
    require(row is not None, "NOT_FOUND", "Không tìm thấy biến thể.", 404)
    authorize_class(c, actor, row["class_id"], "read")
    assignments = c.execute(
        """SELECT id,assignment_id,learner_id,variant_revision,created_at
           FROM assessment_variant_assignments WHERE tenant_id=%s AND variant_id=%s
           ORDER BY created_at,id""",
        (actor.tenant_id, row["id"]),
    ).fetchall()
    return _variant_response(row, {"assignments": [
        {"id": str(item["id"]), "assignment_id": str(item["assignment_id"]),
         "learner_id": str(item["learner_id"]), "variant_revision": item["variant_revision"],
         "created_at": item["created_at"].isoformat()} for item in assignments]})


def patch_variant(c, actor, variant_id, payload):
    require_teacher(c, actor)
    row = c.execute("SELECT * FROM assessment_variants WHERE tenant_id=%s AND id=%s FOR UPDATE",
                    (actor.tenant_id, as_uuid(variant_id))).fetchone()
    require(row is not None, "NOT_FOUND", "Không tìm thấy biến thể.", 404)
    authorize_class(c, actor, row["class_id"], "assign")
    expected = payload.get("expected_revision")
    require(isinstance(expected, int) and not isinstance(expected, bool), "VARIANT_REVISION",
            "Thiếu phiên bản biến thể.", 422)
    require(int(expected) == int(row["revision"]), "VARIANT_STALE",
            "Biến thể đã thay đổi. Hãy tải lại.", 409)
    variant = _variant_from_row(row)
    if payload.get("reset"):
        changes = dict(recommendations.LEVEL_PROFILE[row["level"]])
        changes = {field: changes[field] for field in recommendations.ACCOMMODATION_FIELDS}
    else:
        changes = payload.get("accommodations") or {}
        require(isinstance(changes, dict) and bool(changes), "ACCOMMODATION_EMPTY",
                "Chưa chọn hỗ trợ tiếp cận.", 422)
    updated = recommendations.accommodate(variant, **changes)
    content = _content(updated)
    material_content = dict(row["content"] or {})
    material_content.update(content)
    new_revision = int(row["revision"]) + 1
    saved = c.execute(
        """UPDATE assessment_variants SET content=%s,revision=%s,updated_at=now()
           WHERE tenant_id=%s AND id=%s RETURNING *""",
        (Jsonb(material_content), new_revision, actor.tenant_id, row["id"]),
    ).fetchone()
    return _variant_response(saved)


def _select_question_ids(c, tenant_id, class_id, objective_id, source_assignment_id):
    if source_assignment_id:
        assignment = c.execute("SELECT * FROM assignments WHERE tenant_id=%s AND id=%s",
                               (tenant_id, as_uuid(source_assignment_id))).fetchone()
        require(assignment is not None, "VARIANT_SOURCE_MISSING", "Không tìm thấy bài tập nguồn.", 404)
        require(assignment["class_id"] == as_uuid(class_id), "VARIANT_SOURCE_MISSING",
                "Bài tập nguồn không thuộc lớp này.", 422)
        return list(assignment["question_ids"])
    rows = c.execute(
        """SELECT id FROM questions WHERE tenant_id=%s AND concept_id=%s AND status='ACTIVE'
           ORDER BY created_at,id LIMIT 5""",
        (tenant_id, objective_id),
    ).fetchall()
    return [str(row["id"]) for row in rows]


def _mastery_level(row):
    if row is None or int(row["observed_attempts"]) <= 0:
        return None
    score = float(row["mastery_score"])
    if score >= 0.8:
        band = "MASTERED"
    elif score >= 0.6:
        band = "PROFICIENT"
    else:
        band = "EMERGING"
    return recommendations.recommend_level({"band": band, "evidence_id": str(row["student_id"])})


def assign_variant(c, actor, variant_id, payload):
    require_teacher(c, actor)
    row = c.execute("SELECT * FROM assessment_variants WHERE tenant_id=%s AND id=%s FOR UPDATE",
                    (actor.tenant_id, as_uuid(variant_id))).fetchone()
    require(row is not None, "NOT_FOUND", "Không tìm thấy biến thể.", 404)
    authorize_class(c, actor, row["class_id"], "assign")
    expected = payload.get("expected_revision")
    require(isinstance(expected, int) and not isinstance(expected, bool), "VARIANT_REVISION",
            "Thiếu phiên bản biến thể.", 422)
    require(int(expected) == int(row["revision"]), "VARIANT_STALE",
            "Biến thể đã thay đổi. Hãy tải lại.", 409)
    current_watermark = evidence_watermark(c, actor.tenant_id, row["class_id"], row["objective_id"])
    require(current_watermark == row["evidence_watermark"], "VARIANT_STALE",
            "Bằng chứng đã thay đổi. Hãy xem trước lại.", 409)
    learner_ids = payload.get("learner_ids")
    require(isinstance(learner_ids, list) and bool(learner_ids), "VARIANT_MEMBERSHIP",
            "Chưa chọn học sinh để giao.", 422)
    normalized = [as_uuid(item) for item in learner_ids]
    require(len(set(normalized)) == len(normalized), "VARIANT_MEMBERSHIP",
            "Danh sách học sinh bị trùng.", 422)
    assigned, need_check = [], []
    for learner_id in normalized:
        ensure_enrolled(c, actor.tenant_id, learner_id, row["class_id"])
        level_row = _mastery_row(c, actor.tenant_id, learner_id, row["objective_id"])
        recommended = _mastery_level(level_row)
        if recommended is None:
            need_check.append({"learner_id": str(learner_id), "reason": "NEED_FOR_CHECK",
                               "explanation": "Chưa có quan sát đủ tin cậy; cần thu thập bằng chứng.",
                               "recommended_level": None})
            continue
        assigned.append({"learner_id": str(learner_id), "recommended_level": recommended})
    assignment_id = None
    if assigned:
        source_assignment_id = payload.get("source_assignment_id")
        question_ids = _select_question_ids(c, actor.tenant_id, row["class_id"], row["objective_id"],
                                            source_assignment_id)
        require(bool(question_ids), "VARIANT_SOURCE_MISSING",
                "Chưa có câu hỏi đang hoạt động cho mục tiêu này.", 409)
        assignment_id = uuid4()
        c.execute(
            """INSERT INTO assignments(tenant_id,id,class_id,title,question_ids,time_limit_minutes,
                 allow_late_submissions,allow_auto_approval,status,created_by)
               VALUES(%s,%s,%s,%s,%s,%s,false,false,'PUBLISHED',%s)""",
            (actor.tenant_id, assignment_id, row["class_id"],
             f"{row['objective_text']} — {row['level']}", Jsonb(question_ids),
             int(row["content"].get("time_allowance_minutes", 15)), actor.user_id),
        )
        from khtn.domain.assignments import freeze_publication
        freeze_publication(c, actor.tenant_id, assignment_id, [entry['learner_id'] for entry in assigned])
        for entry in assigned:
            c.execute(
                """INSERT INTO assessment_variant_assignments(tenant_id,id,variant_id,variant_revision,
                     assignment_id,learner_id,accommodation)
                   VALUES(%s,%s,%s,%s,%s,%s,%s)""",
                (actor.tenant_id, uuid4(), row["id"], row["revision"], assignment_id,
                 as_uuid(entry["learner_id"]),
                 Jsonb({"effective": row["content"], "content": row["content"],
                        "source_sha256": row["source_sha256"]})),
            )
    saved = c.execute(
        "UPDATE assessment_variants SET status='PUBLISHED',approved_by=%s,updated_at=now() "
        "WHERE tenant_id=%s AND id=%s RETURNING *",
        (actor.user_id, actor.tenant_id, row["id"]),
    ).fetchone()
    membership = [{"learner_id": entry["learner_id"], "level": row["level"],
                   "recommended_level": entry["recommended_level"]} for entry in assigned]
    return _variant_response(saved, {
        "assignment_id": str(assignment_id) if assignment_id else None,
        "assigned": membership,
        "need_for_check": need_check,
        "membership_snapshot": [str(item) for item in normalized],
        "approved_by": str(actor.user_id),
    })


def _assignment_variant(c, principal, assignment_id):
    student = self_student(c, principal)
    row = c.execute(
        """SELECT v.*,a.variant_revision AS pinned_revision,a.assignment_id,a.accommodation
           FROM assessment_variant_assignments a JOIN assessment_variants v
             ON v.tenant_id=a.tenant_id AND v.id=a.variant_id
           WHERE a.tenant_id=%s AND a.assignment_id=%s AND a.learner_id=%s""",
        (principal.tenant_id, as_uuid(assignment_id), student["id"]),
    ).fetchone()
    require(row is not None, "FORBIDDEN", "Học sinh chưa được giao biến thể này.", 403)
    return student, row


def student_variant_view(c, principal, assignment_id):
    student, row = _assignment_variant(c, principal, assignment_id)
    from khtn.domain.assignments import authorize_learner, require_available
    assignment = authorize_learner(c, principal.tenant_id, student['id'], assignment_id)
    require_available(c, principal.tenant_id, student['id'], assignment)
    accommodation = row["accommodation"] if isinstance(row["accommodation"], dict) else {}
    snapshot = accommodation.get("content") or row["content"]
    return {"variant_id": str(row["id"]), "assignment_id": str(row["assignment_id"]),
            "variant_revision": row["pinned_revision"], "source_sha256": row["source_sha256"],
            "content": _loader_view(snapshot)}


def student_variant_draft(c, principal, assignment_id, body):
    from khtn.domain import student_drafts

    _assignment_variant(c, principal, assignment_id)
    return student_drafts.upsert_draft(c, principal, assignment_id, body)


def student_variant_submit(c, principal, assignment_id, body):
    from khtn.domain import student_submissions

    _assignment_variant(c, principal, assignment_id)
    return student_submissions.submit_answer(c, principal, assignment_id, body)
