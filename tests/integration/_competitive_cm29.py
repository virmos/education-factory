from __future__ import annotations

from collections.abc import Callable

from khtn.evaluation.studies import (
    ACCEPTED,
    AUTHORIZATION_REQUIRED,
    BLOCKED_EXTERNAL,
    DELAYED_OUTCOME_REQUIRED,
    EXCESSIVE_ATTRITION,
    INCONCLUSIVE,
    INTERVAL_IMPRECISE,
    REJECTED,
    SIMULATED,
    SIMULATED_NOT_OUTCOME_EVIDENCE,
    analyze_instructional,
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


def _base_rows():
    return [
        {"participant_id": "i1", "cluster_id": "cA", "arm": "INTERVENTION",
         "complete": True, "primary_outcome": 0.8},
        {"participant_id": "i2", "cluster_id": "cB", "arm": "INTERVENTION",
         "complete": True, "primary_outcome": 0.8},
        {"participant_id": "c1", "cluster_id": "cC", "arm": "CONTROL",
         "complete": True, "primary_outcome": 0.5},
        {"participant_id": "c2", "cluster_id": "cD", "arm": "CONTROL",
         "complete": True, "primary_outcome": 0.5},
    ]


def _payload(**overrides):
    payload = {
        "data_kind": "AUTHORIZED_REAL_STUDY",
        "protocol_version": "cm29-v1",
        "primary_outcome": "delayed_transfer",
        "measurement_window_days": 14,
        "meaningful_effect": 0.2,
        "rows": _base_rows(),
    }
    payload.update(overrides)
    return payload


def _simulation_label():
    simulated = analyze_instructional(_payload(data_kind="SIMULATED"))
    _require(simulated["status"] == SIMULATED, simulated)
    _require(simulated["reason"] == SIMULATED_NOT_OUTCOME_EVIDENCE, simulated)
    _require(simulated["eligible_for_acceptance"] is False, simulated)
    _require(simulated["criterion_met"] is False, simulated)
    _require(simulated["outcome_label"] == "SIMULATED_NOT_STUDENT_OUTCOME", simulated)
    _flags(simulated)

    control = analyze_instructional(_payload())
    _require(control["status"] == ACCEPTED, control)
    _require(control["criterion_met"] is True, control)
    _require(control["outcome_label"] == "AUTHORIZED_ANALYSIS_ONLY", control)
    _flags(control)


def _missing_authorization():
    payload = _payload()
    del payload["data_kind"]
    blocked = analyze_instructional(payload)
    _require(blocked["status"] == BLOCKED_EXTERNAL, blocked)
    _require(blocked["reason"] == AUTHORIZATION_REQUIRED, blocked)
    _require(blocked["eligible_for_acceptance"] is False, blocked)
    _require(blocked["criterion_met"] is False, blocked)
    _flags(blocked)

    pending = analyze_instructional(_payload(data_kind="PENDING_AUTHORIZATION"))
    _require(pending["status"] == BLOCKED_EXTERNAL, pending)
    _require(pending["reason"] == AUTHORIZATION_REQUIRED, pending)

    control = analyze_instructional(_payload())
    _require(control["status"] == ACCEPTED, control)
    _require(control["eligible_for_acceptance"] is True, control)
    _require(control["criterion_met"] is True, control)
    _flags(control)


def _attrition():
    rows = _base_rows() + [
        {"participant_id": "i3", "cluster_id": "cA", "arm": "INTERVENTION", "complete": False},
        {"participant_id": "i4", "cluster_id": "cB", "arm": "INTERVENTION", "complete": False},
        {"participant_id": "c3", "cluster_id": "cC", "arm": "CONTROL", "complete": False},
        {"participant_id": "c4", "cluster_id": "cD", "arm": "CONTROL", "complete": False},
    ]
    result = analyze_instructional(_payload(rows=rows, max_attrition=0.2))
    _require(result["attrition"] == {"INTERVENTION": 2, "CONTROL": 2}, result)
    _require(result["enrolled"] == 8, result)
    _require(result["denominator"] == 4, result)
    _require(result["attrition_rate"] == 0.5, result)
    _require(result["status"] == INCONCLUSIVE, result)
    _require(result["reason"] == EXCESSIVE_ATTRITION, result)
    _require(result["criterion_met"] is False, result)
    _flags(result)

    control = analyze_instructional(_payload(max_attrition=0.2))
    _require(control["attrition"] == {}, control)
    _require(control["attrition_rate"] == 0.0, control)
    _require(control["enrolled"] == control["denominator"] == 4, control)
    _require(control["status"] == ACCEPTED, control)
    _require(control["criterion_met"] is True, control)


def _delayed_outcome():
    immediate = analyze_instructional(_payload(outcome_timing="IMMEDIATE"))
    _require(immediate["status"] == REJECTED, immediate)
    _require(immediate["reason"] == DELAYED_OUTCOME_REQUIRED, immediate)
    _require(immediate["delayed_measurement"] is False, immediate)
    _require(immediate["criterion_met"] is False, immediate)
    _flags(immediate)

    control = analyze_instructional(_payload(measurement_window_days=14))
    _require(control["delayed_measurement"] is True, control)
    _require(control["status"] == ACCEPTED, control)
    _require(control["criterion_met"] is True, control)
    _flags(control)


def _inconclusive():
    rows = [
        {"participant_id": "i1", "cluster_id": "cA", "arm": "INTERVENTION",
         "complete": True, "primary_outcome": 0.9},
        {"participant_id": "c1", "cluster_id": "cC", "arm": "CONTROL",
         "complete": True, "primary_outcome": 0.5},
    ]
    result = analyze_instructional(_payload(rows=rows))
    _require(result["denominator"] == 2, result)
    _require(result["uncertainty"]["lower"] is None, result)
    _require(result["status"] == INCONCLUSIVE, result)
    _require(result["reason"] == INTERVAL_IMPRECISE, result)
    _require(result["criterion_met"] is False, result)
    _flags(result)

    control = analyze_instructional(_payload())
    _require(control["status"] == ACCEPTED, control)
    _require(control["criterion_met"] is True, control)
    _flags(control)


CASES: dict[str, Callable[[], None]] = {
    "simulation_label": _simulation_label,
    "missing_authorization": _missing_authorization,
    "attrition": _attrition,
    "delayed_outcome": _delayed_outcome,
    "inconclusive": _inconclusive,
}
