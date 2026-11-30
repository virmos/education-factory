import hashlib

from .conftest import login
from .test_evidence import post
from scripts.seed_mvc import fixture_id


TENANT_CLASS = str(fixture_id("class-8a1"))


def event(client, *, key, event_type="TASK_STARTED", outcome="SUCCESS", active_ms=1200,
          elapsed_ms=2000, metadata=None, class_id=TENANT_CLASS,
          session_id="00000000-0000-4000-8000-000000000001"):
    return post(client, "/telemetry/events", {
        "session_id": session_id,
        "class_id": class_id,
        "event_type": event_type,
        "scenario": "teacher-review-v1",
        "entity_key_hash": hashlib.sha256(b"synthetic-task-1").hexdigest(),
        "active_ms": active_ms,
        "elapsed_ms": elapsed_ms,
        "outcome": outcome,
        "metadata": metadata or {"attempt": "one"},
    }, key)


def test_content_free_telemetry_replay_metrics_and_scope(pg_app):
    client, app, dsn = pg_app
    login(client)
    first = event(client, key="telemetry-once")
    assert first.status_code == 200, first.text
    assert first.json()["event_type"] == "TASK_STARTED"
    assert event(client, key="telemetry-once").json() == first.json()
    conflict = event(client, key="telemetry-once", active_ms=1300)
    assert conflict.status_code == 409
    assert event(client, key="telemetry-failure", event_type="TASK_ABANDONED", outcome="ABANDONED",
                 active_ms=800, elapsed_ms=1800).status_code == 200
    assert event(client, key="telemetry-pending", event_type="VENDOR_RECONCILED", outcome="PENDING",
                 active_ms=None, elapsed_ms=None).status_code == 200

    metrics = client.get(f"/api/v1/evaluation/metrics?class_id={TENANT_CLASS}&scenario=teacher-review-v1")
    assert metrics.status_code == 200, metrics.text
    body = metrics.json()
    assert body["totals"]["events"] == 3
    assert body["totals"]["successful"] == 1
    assert body["totals"]["abandoned"] == 1
    assert body["totals"]["active_ms"] == 2000
    assert body["metric_definition"]["denominator"].startswith("all recorded events")

    # Free-form learner text is rejected before it can reach the telemetry
    # table, and a class outside the principal's grant is not accepted.
    invalid = event(client, key="telemetry-sensitive", metadata={"student_name": "Học sinh"})
    assert invalid.status_code == 422
    foreign = event(client, key="telemetry-foreign", class_id=str(fixture_id("class-control")))
    assert foreign.status_code == 404
    assert client.get(f"/api/v1/evaluation/metrics?class_id={fixture_id('class-control')}").status_code == 404


def test_metrics_without_class_are_limited_to_readable_classes(pg_app):
    client, app, dsn = pg_app
    login(client, "teacher-math")
    assert event(client, key="math-telemetry").status_code == 200
    body = client.get("/api/v1/evaluation/metrics?scenario=teacher-review-v1")
    assert body.status_code == 200, body.text
    assert body.json()["totals"]["events"] == 1
    login(client, "control-teacher")
    empty = client.get("/api/v1/evaluation/metrics?scenario=teacher-review-v1")
    assert empty.status_code == 200 and empty.json()["totals"]["events"] == 0
