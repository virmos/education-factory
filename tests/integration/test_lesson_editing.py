import copy

from tests.integration._lesson import create_plan, generate
from tests.integration.conftest import login


def _generated(pg_app):
    client, app, dsn = pg_app
    login(client, "teacher-khtn")
    created = create_plan(client)
    assert generate(app)["state"] == "READY"
    return client, app, dsn, created, client.get(f"/api/v1/lesson-plans/{created['id']}").json()


def _rebalanced(content):
    updated = copy.deepcopy(content)
    targets = {"ENGAGE": 5, "EXPLORE": 15, "EXPLAIN": 9, "ELABORATE": 9, "EVALUATE": 7}
    for activity in updated["activities"]:
        if activity["setting"] == "IN_CLASS":
            activity["duration_minutes"] = targets[activity["stage"]]
    return updated


def test_edit_rebalances_and_increments_revision(pg_app):
    client, app, dsn, created, detail = _generated(pg_app)
    body = {"expected_revision": 1, "content": _rebalanced(detail["content"])}
    response = client.put(f"/api/v1/lesson-plans/{created['id']}", json=body,
                          headers={"Idempotency-Key": "edit-1"})
    assert response.status_code == 200, response.text
    assert response.json()["revision"] == 2
    reread = client.get(f"/api/v1/lesson-plans/{created['id']}").json()
    assert reread["current_revision"] == 2
    in_class = [a for a in reread["content"]["activities"] if a["setting"] == "IN_CLASS"]
    assert [a["duration_minutes"] for a in in_class] == [5, 15, 9, 9, 7]
    assert sum(a["duration_minutes"] for a in in_class) == 45


def test_noop_edit_keeps_revision(pg_app):
    client, app, dsn, created, detail = _generated(pg_app)
    body = {"expected_revision": 1, "content": detail["content"]}
    response = client.put(f"/api/v1/lesson-plans/{created['id']}", json=body,
                          headers={"Idempotency-Key": "edit-noop"})
    assert response.status_code == 200
    assert response.json()["revision"] == 1
    assert response.json()["no_op"] is True


def test_stale_writer_conflicts(pg_app):
    client, app, dsn, created, detail = _generated(pg_app)
    changed = _rebalanced(detail["content"])
    client.put(f"/api/v1/lesson-plans/{created['id']}",
               json={"expected_revision": 1, "content": changed}, headers={"Idempotency-Key": "edit-a"})
    stale = client.put(f"/api/v1/lesson-plans/{created['id']}",
                       json={"expected_revision": 1, "content": changed}, headers={"Idempotency-Key": "edit-b"})
    assert stale.status_code == 409
    assert stale.json()["error"]["code"] == "VERSION_CONFLICT"


def test_invalid_time_total_rejected_without_new_revision(pg_app):
    client, app, dsn, created, detail = _generated(pg_app)
    broken = copy.deepcopy(detail["content"])
    broken["activities"][0]["duration_minutes"] = 6
    response = client.put(f"/api/v1/lesson-plans/{created['id']}",
                          json={"expected_revision": 1, "content": broken}, headers={"Idempotency-Key": "edit-bad"})
    assert response.status_code == 422
    reread = client.get(f"/api/v1/lesson-plans/{created['id']}").json()
    assert reread["current_revision"] == 1
    assert reread["content_sha256"] == detail["content_sha256"]
