from __future__ import annotations

from collections.abc import Callable

from khtn.evaluation.studies import (
    ACCEPTED,
    AGENT_SYNTHETIC,
    BLOCKED_EXTERNAL,
    FULL_BUNDLE_NOT_POSITIVE,
    GENUINE_TEACHER_DATA_REQUIRED,
    INCONCLUSIVE,
    INCOMPLETE_WORKFLOW_ACCOUNTING,
    QUALITY_GUARDRAIL_FAILED,
    REJECTED,
    TEACHER_OBSERVED,
    analyze_teacher_time,
)


def _require(condition, message):
    if not condition:
        raise AssertionError(message)


def _flags(result):
    _require(result["authentic_qualified"] is False, result)
    _require(result["serving_authorized"] is False, result)
    _require(result["superiority_claim"] is False, result)
    _require(result["claim_scope"] == "LOCAL_SYNTHETIC", result)
    _require(result["dataset_origin"] == "SYNTHETIC", result)


def _rows(active_app=500, quality_app=0.9, operator="TEACHER"):
    rows = []
    for teacher in ("t1", "t2"):
        rows.append({"teacher_id": teacher, "task_id": "bundle", "condition": "MANUAL",
                     "active_ms": 1000, "quality_score": 0.9, "operator_kind": operator})
        rows.append({"teacher_id": teacher, "task_id": "bundle", "condition": "APP",
                     "active_ms": active_app, "quality_score": quality_app, "operator_kind": operator})
    return rows


def _payload(rows=None, **overrides):
    payload = {
        "data_kind": "AUTHORIZED_REAL_STUDY",
        "protocol_version": "cm33-v1",
        "reduction_threshold": 0.3,
        "quality_floor": 0.8,
        "rows": rows if rows is not None else _rows(),
    }
    payload.update(overrides)
    return payload


def _phase_rows(rework_ms):
    rows = []
    for teacher in ("t1", "t2"):
        rows.append({"teacher_id": teacher, "task_id": "bundle", "condition": "MANUAL",
                     "phase": "RECURRING", "active_ms": 1000, "quality_score": 0.9,
                     "operator_kind": "TEACHER"})
        rows.append({"teacher_id": teacher, "task_id": "bundle", "condition": "APP",
                     "phase": "RECURRING", "active_ms": 500, "quality_score": 0.9,
                     "operator_kind": "TEACHER"})
        rows.append({"teacher_id": teacher, "task_id": "bundle", "condition": "APP",
                     "phase": "REWORK", "active_ms": rework_ms, "quality_score": 0.9,
                     "operator_kind": "TEACHER"})
    return rows


def _agent_label():
    agent = analyze_teacher_time(_payload(_rows(operator="AI")))
    _require(agent["status"] == AGENT_SYNTHETIC, agent)
    _require(agent["timing_label"] == AGENT_SYNTHETIC, agent)
    _require(agent["counts_toward_teacher_time"] is False, agent)
    _require(agent["criterion_met"] is False, agent)
    _flags(agent)

    control = analyze_teacher_time(_payload())
    _require(control["timing_label"] == TEACHER_OBSERVED, control)
    _require(control["counts_toward_teacher_time"] is True, control)
    _require(control["status"] == ACCEPTED, control)
    _require(control["criterion_met"] is True, control)
    _flags(control)


def _abandoned_effort():
    rows = _rows() + [
        {"teacher_id": "t1", "task_id": "lost", "condition": "APP",
         "status": "ABANDONED", "active_ms": 100000, "quality_score": 0},
    ]
    result = analyze_teacher_time(_payload(rows=rows))
    _require(result["excluded"]["ABANDONED"] == 1, result)
    _require(result["excluded_active_ms"]["APP"] == 100000, result)
    _require(result["analysis_status"] == INCOMPLETE_WORKFLOW_ACCOUNTING, result)
    _require(result["status"] == INCONCLUSIVE, result)
    _require(result["criterion_met"] is False, result)
    _flags(result)

    control = analyze_teacher_time(_payload())
    _require(control["excluded"] == {}, control)
    _require(control["status"] == ACCEPTED, control)
    _require(control["criterion_met"] is True, control)


def _prep_rework():
    heavy = analyze_teacher_time(_payload(rows=_phase_rows(900)))
    _require(heavy["estimate"] == 0.5, heavy)
    _require(heavy["full_bundle_savings_ms"] < 0, heavy)
    _require(heavy["status"] == REJECTED, heavy)
    _require(heavy["reason"] == FULL_BUNDLE_NOT_POSITIVE, heavy)
    _require(heavy["criterion_met"] is False, heavy)
    _flags(heavy)

    control = analyze_teacher_time(_payload(rows=_phase_rows(200)))
    _require(control["full_bundle_savings_ms"] > 0, control)
    _require(control["full_bundle_reduction"] > 0, control)
    _require(control["status"] == ACCEPTED, control)
    _require(control["criterion_met"] is True, control)
    _flags(control)


def _paired_teachers():
    payload = _payload()
    del payload["data_kind"]
    blocked = analyze_teacher_time(payload)
    _require(blocked["status"] == BLOCKED_EXTERNAL, blocked)
    _require(blocked["reason"] == GENUINE_TEACHER_DATA_REQUIRED, blocked)
    _require(blocked["eligible_for_acceptance"] is False, blocked)
    _require(blocked["criterion_met"] is False, blocked)
    _flags(blocked)

    control = analyze_teacher_time(_payload())
    _require(control["teacher_denominator"] == 2, control)
    _require(control["paired_tasks"] == 2, control)
    _require(control["status"] == ACCEPTED, control)
    _require(control["criterion_met"] is True, control)
    _flags(control)


def _quality_guardrail():
    degraded = analyze_teacher_time(_payload(_rows(quality_app=0.5)))
    _require(degraded["app_quality_mean"] == 0.5, degraded)
    _require(degraded["status"] == REJECTED, degraded)
    _require(degraded["reason"] == QUALITY_GUARDRAIL_FAILED, degraded)
    _require(degraded["criterion_met"] is False, degraded)
    _flags(degraded)

    control = analyze_teacher_time(_payload())
    _require(control["app_quality_mean"] >= 0.8, control)
    _require(control["quality_delta"] >= 0, control)
    _require(control["status"] == ACCEPTED, control)
    _require(control["criterion_met"] is True, control)
    _flags(control)


CASES: dict[str, Callable[[], None]] = {
    "agent_label": _agent_label,
    "abandoned_effort": _abandoned_effort,
    "prep_rework": _prep_rework,
    "paired_teachers": _paired_teachers,
    "quality_guardrail": _quality_guardrail,
}
