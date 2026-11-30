"""Revision editing, reorder and unit-aware time rebalance."""
from __future__ import annotations

from .errors import require
from .lesson_contracts import PlanContent, content_hash, content_recommendation_id
from .pedagogy_engine import FIVE_E_PREFERRED, PERIOD_MINUTES, allocate_period, validate_content
from . import lesson_planner


def apply_edit(c, actor, plan_row, content: PlanContent, allow_draft=False):
    current = c.execute(
        "SELECT * FROM lesson_plan_revisions WHERE tenant_id=%s AND plan_id=%s AND revision=%s",
        (actor.tenant_id, plan_row["id"], plan_row["current_revision"]),
    ).fetchone()
    require(current is not None, "LESSON_STATE", "Bản nháp hiện tại không tồn tại.", 409)
    validate_content(content)
    lesson_planner.validate_recommendation_binding(c, actor.tenant_id, content, allow_draft)
    if content_hash(content) == current["content_sha256"]:
        return {"id": str(plan_row["id"]), "revision": plan_row["current_revision"],
                "status": plan_row["status"], "no_op": True, "content_sha256": current["content_sha256"]}
    result = lesson_planner.publish_revision(c, actor, plan_row["id"], content,
                                             recommendation_id=content_recommendation_id(content))
    result["no_op"] = False
    return result


def _preferred(activity):
    return FIVE_E_PREFERRED.get(activity.stage, activity.duration_minutes)


def _period_specs(activities, period):
    specs = []
    for activity in activities:
        if activity.setting != "IN_CLASS" or activity.period != period:
            continue
        specs.append({"id": activity.id, "lower": 1, "upper": PERIOD_MINUTES,
                      "preferred": _preferred(activity), "weight": 1,
                      "locked": activity.duration_minutes if activity.duration_locked else None})
    return specs


def rebalance_content(content: PlanContent) -> PlanContent:
    durations = {}
    periods = sorted({activity.period for activity in content.activities if activity.setting == "IN_CLASS"})
    for period in periods:
        specs = _period_specs(content.activities, period)
        if not specs:
            continue
        for spec, minutes in zip(specs, allocate_period(specs, PERIOD_MINUTES)):
            durations[spec["id"]] = minutes
    activities = []
    for activity in content.activities:
        minutes = durations.get(activity.id, activity.duration_minutes)
        activities.append(activity.model_copy(update={"duration_minutes": minutes}))
    updated = content.model_copy(update={"activities": activities})
    validate_content(updated)
    return updated
