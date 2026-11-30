from __future__ import annotations

from collections.abc import Callable

from scripts.qualify_competitive_mvc import (
    ALERT_NOT_DELIVERED,
    AUTHORITY_STOP,
    CONTINUE,
    FAILURE_WINDOW_REASON,
    INSUFFICIENT_DATA,
    LATENCY_WINDOW_REASON,
    LocalAlertSink,
    PAUSE,
    STOP,
    close_operations,
    monitoring_decision,
    monitoring_readiness,
    restore_prior_path,
)

HEALTHY = [
    {"attempts": 150, "failures": 0, "p95_ms": 500},
    {"attempts": 150, "failures": 1, "p95_ms": 700},
]


def _decision(windows, *, slo_ms=1000, authority_events=()):
    return monitoring_decision(windows, slo_ms=slo_ms, authority_events=authority_events)


def _authority_stop():
    clear = _decision(HEALTHY, authority_events=[{"kind": "ROLE_CHECK", "authorized": True}])
    assert clear["action"] == CONTINUE, clear
    stopped = _decision(
        HEALTHY,
        authority_events=[{"kind": "CROSS_TENANT_WRITE", "authorized": False}],
    )
    assert stopped["action"] == STOP, stopped
    assert stopped["reason"] == AUTHORITY_STOP, stopped
    assert stopped["stop_class"] == "AUTHORITY", stopped
    sink = LocalAlertSink()
    closed = close_operations(stopped, sink=sink)
    assert closed["closed"] is True, closed
    assert closed["active"] is False, closed
    assert sink.deliveries[0]["channel"] == "LOCAL_TEST_SINK", sink.deliveries
    partial = monitoring_readiness({"authority_stop": True, "failure_windows": True})
    assert partial["ready"] is False, partial
    assert "latency_windows" in partial["missing"], partial
    assert "rollback" in partial["missing"], partial


def _failure_windows():
    over = [
        {"attempts": 100, "failures": 2, "p95_ms": 500},
        {"attempts": 120, "failures": 3, "p95_ms": 500},
    ]
    paused = _decision(over)
    assert paused["action"] == PAUSE, paused
    assert paused["reason"] == FAILURE_WINDOW_REASON, paused
    single = [
        {"attempts": 100, "failures": 2, "p95_ms": 500},
        {"attempts": 100, "failures": 0, "p95_ms": 500},
    ]
    control = _decision(single)
    assert control["action"] == CONTINUE, control
    boundary = _decision(
        [
            {"attempts": 100, "failures": 1, "p95_ms": 500},
            {"attempts": 100, "failures": 1, "p95_ms": 500},
        ]
    )
    assert boundary["action"] == CONTINUE, boundary
    assert paused["resilience"]["failure_streak"] == 2, paused


def _latency_windows():
    slow = [
        {"attempts": 100, "failures": 0, "p95_ms": 2100},
        {"attempts": 100, "failures": 0, "p95_ms": 2500},
    ]
    paused = _decision(slow)
    assert paused["action"] == PAUSE, paused
    assert paused["reason"] == LATENCY_WINDOW_REASON, paused
    control = _decision(
        [
            {"attempts": 100, "failures": 0, "p95_ms": 1999},
            {"attempts": 100, "failures": 0, "p95_ms": 2000},
        ]
    )
    assert control["action"] == CONTINUE, control


def _insufficient_data():
    thin = _decision([{"attempts": 99, "failures": 60, "p95_ms": 9000}])
    assert thin["action"] == INSUFFICIENT_DATA, thin
    assert thin["resilience"]["insufficient"] is True, thin
    control = _decision(HEALTHY)
    assert control["action"] == CONTINUE, control
    assert control["resilience"]["insufficient"] is False, control
    assert control["resilience"]["qualifying_windows"] == 2, control


def _alert_delivery():
    stopped = _decision(
        HEALTHY,
        authority_events=[{"kind": "UNAUTHORIZED_AUTHORITY", "authorized": False}],
    )
    undelivered = close_operations(stopped)
    assert undelivered["closed"] is False, undelivered
    assert undelivered["reason"] == ALERT_NOT_DELIVERED, undelivered
    assert undelivered["active"] is True, undelivered
    sink = LocalAlertSink()
    delivered = close_operations(stopped, sink=sink, artifact_id="candidate-42")
    assert delivered["closed"] is True, delivered
    assert len(sink.deliveries) == 1, sink.deliveries
    assert sink.deliveries[0]["delivered"] is True, sink.deliveries
    assert sink.deliveries[0]["channel"] == "LOCAL_TEST_SINK", sink.deliveries
    assert sink.deliveries[0]["alert_id"] == delivered["alert"]["alert_id"], sink.deliveries
    control = close_operations(_decision(HEALTHY), sink=LocalAlertSink())
    assert control["closed"] is False, control
    assert control["reason"] == "NO_STOP_DECISION", control


def _rollback():
    artifacts = {"artifact-v1": "stable prior artifact", "artifact-v2": "fault injection artifact"}
    restored = restore_prior_path(
        artifacts=artifacts,
        prior_id="artifact-v1",
        current_id="artifact-v2",
        manual_path="manual-grading-workbook",
        evidence=["receipt-1"],
    )
    assert restored["restored"] is True, restored
    assert restored["active_artifact"] == "stable prior artifact", restored
    assert restored["manual_path_active"] is True, restored
    assert "artifact-v2" in restored["retained_artifact_ids"], restored
    assert restored["historical_evidence_preserved"] is True, restored
    missing = restore_prior_path(
        artifacts=artifacts,
        prior_id="artifact-v0",
        current_id="artifact-v2",
        manual_path="manual-grading-workbook",
        evidence=["receipt-1"],
    )
    assert missing["restored"] is False, missing
    assert missing["reason"] == "PRIOR_ARTIFACT_UNAVAILABLE", missing
    no_manual = restore_prior_path(
        artifacts=artifacts,
        prior_id="artifact-v1",
        current_id="artifact-v2",
        manual_path="",
        evidence=["receipt-1"],
    )
    assert no_manual["restored"] is False, no_manual
    assert no_manual["reason"] == "MANUAL_PATH_UNAVAILABLE", no_manual
    control = _decision(HEALTHY)
    assert control["action"] == CONTINUE, control


CASES: dict[str, Callable[[], None]] = {
    "authority_stop": _authority_stop,
    "failure_windows": _failure_windows,
    "latency_windows": _latency_windows,
    "insufficient_data": _insufficient_data,
    "alert_delivery": _alert_delivery,
    "rollback": _rollback,
}
