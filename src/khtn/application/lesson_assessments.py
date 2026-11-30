"""Optional feature001 assessment handoff. Never creates submissions or scores."""
from __future__ import annotations

import hashlib

from psycopg.types.json import Jsonb

from khtn.domain.errors import require
from khtn.domain.lesson_contracts import (
    AssessmentLink,
    canonical_bytes,
    content_recommendation_id,
    parse_plan_content,
)
from khtn.domain.lesson_planner import authorize_owner, get_plan, plan_row, publish_revision
from khtn.domain.assessment_common import as_uuid, current_rubric, question_row


def capability(c):
    return bool(c.execute("SELECT to_regclass('public.question_rubrics') AS t").fetchone()["t"])


def snapshot_for(c, tenant_id, question, rubric):
    payload = {
        "question_id": str(question["id"]),
        "concept_id": question["concept_id"],
        "prompt": question["prompt"],
        "expected_outcome": question["expected_outcome"],
        "title": question["title"],
        "rubric_id": str(rubric["id"]),
        "rubric_version": rubric["version"],
        "total_max_score": float(rubric["total_max_score"]),
        "criteria": rubric["criteria"],
        "misconceptions": rubric["misconceptions"],
    }
    payload["snapshot_sha256"] = hashlib.sha256(canonical_bytes(payload)).hexdigest()
    return payload


def candidates(c, actor, plan_id):
    row = plan_row(c, actor.tenant_id, plan_id)
    authorize_owner(c, actor, row)
    require(capability(c), "ASSESSMENT_DEPENDENCY_UNAVAILABLE",
            "Chưa cài đặt phân hệ câu hỏi tự luận.", 409)
    revision = get_plan(c, actor, plan_id)
    concept_id = revision["content"]["concept_id"]
    questions = c.execute(
        "SELECT * FROM questions WHERE tenant_id=%s AND concept_id=%s AND status='ACTIVE' ORDER BY title,id",
        (actor.tenant_id, concept_id),
    ).fetchall()
    items = []
    for question in questions:
        rubric = current_rubric(c, actor.tenant_id, question)
        items.append({"question_id": str(question["id"]), "title": question["title"],
                      "rubric_id": str(rubric["id"]), "rubric_version": rubric["version"],
                      "total_max_score": float(rubric["total_max_score"]),
                      "snapshot_sha256": snapshot_for(c, actor.tenant_id, question, rubric)["snapshot_sha256"]})
    return {"plan_id": str(plan_id), "concept_id": concept_id, "items": items, "total": len(items)}


def _apply(c, actor, plan_id, row, content, links, allow_draft=False):
    for link in links:
        activity = next((a for a in content.activities if str(a.id) == str(link["activity_id"])), None)
        require(activity is not None, "ASSESSMENT_ACTIVITY", "Hoạt động không thuộc phiên bản giáo án.", 422,
                [{"field": "activity_id", "code": "not_found"}])
    new_links = [AssessmentLink.model_validate({key: link[key] for key in
                 ("activity_id", "question_id", "rubric_id", "rubric_version", "snapshot_sha256")})
                 for link in links]
    updated = content.model_copy(update={"assessment_links": new_links})
    from khtn.domain import lesson_planner

    lesson_planner.validate_recommendation_binding(c, actor.tenant_id, updated, allow_draft)
    result = publish_revision(c, actor, plan_id, updated,
                              recommendation_id=content_recommendation_id(updated))
    for link in links:
        c.execute(
            """INSERT INTO lesson_assessment_links(tenant_id,plan_id,revision,activity_id,question_id,rubric_id,
                 rubric_version,snapshot,snapshot_sha256) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            (actor.tenant_id, plan_id, result["revision"], as_uuid(link["activity_id"]), as_uuid(link["question_id"]),
             as_uuid(link["rubric_id"]), link["rubric_version"], Jsonb(link["snapshot"]), link["snapshot_sha256"]),
        )
    return result


def link(c, actor, plan_id, payload, allow_draft=False):
    row = plan_row(c, actor.tenant_id, plan_id, lock=True)
    authorize_owner(c, actor, row)
    require(capability(c), "ASSESSMENT_DEPENDENCY_UNAVAILABLE",
            "Chưa cài đặt phân hệ câu hỏi tự luận.", 409)
    current = get_plan(c, actor, plan_id)
    content = parse_plan_content(current["content"])
    question = question_row(c, actor.tenant_id, payload["question_id"])
    require(question["status"] == "ACTIVE", "ASSESSMENT_QUESTION", "Câu hỏi không còn hoạt động.", 409)
    require(question["concept_id"] == content.concept_id, "ASSESSMENT_CONCEPT",
            "Câu hỏi không đúng khái niệm của giáo án.", 422,
            [{"field": "question_id", "code": "concept"}])
    rubric = c.execute("SELECT * FROM question_rubrics WHERE tenant_id=%s AND id=%s AND question_id=%s",
                       (actor.tenant_id, as_uuid(payload["rubric_id"]), question["id"])).fetchone()
    require(rubric is not None and rubric["version"] == payload["rubric_version"], "ASSESSMENT_RUBRIC",
            "Tiêu chí chấm không khớp câu hỏi.", 422, [{"field": "rubric_id", "code": "mismatch"}])
    snapshot = snapshot_for(c, actor.tenant_id, question, rubric)
    require(snapshot["snapshot_sha256"] == payload["snapshot_sha256"], "ASSESSMENT_SNAPSHOT",
            "Bản chụp câu hỏi không khớp dữ liệu hiện hành.", 409)
    retained = [link.model_dump(mode="json") for link in content.assessment_links
                if str(link.question_id) != str(question["id"])]
    retained.append({"activity_id": str(payload["activity_id"]), "question_id": str(question["id"]),
                     "rubric_id": str(rubric["id"]), "rubric_version": rubric["version"],
                     "snapshot_sha256": snapshot["snapshot_sha256"], "snapshot": snapshot})
    return _apply(c, actor, plan_id, row, content, retained, allow_draft)


def clear(c, actor, plan_id, allow_draft=False):
    row = plan_row(c, actor.tenant_id, plan_id, lock=True)
    authorize_owner(c, actor, row)
    require(capability(c), "ASSESSMENT_DEPENDENCY_UNAVAILABLE",
            "Chưa cài đặt phân hệ câu hỏi tự luận.", 409)
    current = get_plan(c, actor, plan_id)
    content = parse_plan_content(current["content"])
    if not content.assessment_links:
        return {"id": str(plan_id), "revision": row["current_revision"], "no_op": True}
    updated = content.model_copy(update={"assessment_links": []})
    from khtn.domain import lesson_planner

    lesson_planner.validate_recommendation_binding(c, actor.tenant_id, updated, allow_draft)
    result = publish_revision(c, actor, plan_id, updated,
                              recommendation_id=content_recommendation_id(updated))
    result["no_op"] = False
    return result
