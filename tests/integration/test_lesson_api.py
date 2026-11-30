from tests.integration._lesson import CLASS_8A1, approved_checks, create_plan, generate, plan_body
from tests.integration.conftest import login


def _generated(pg_app):
    client, app, dsn = pg_app
    login(client, "teacher-khtn")
    created = create_plan(client)
    assert generate(app)["state"] == "READY"
    detail = client.get(f"/api/v1/lesson-plans/{created['id']}").json()
    return client, app, dsn, created, detail


def test_generation_produces_revision_and_projection(pg_app):
    client, app, dsn, created, detail = _generated(pg_app)
    assert detail["status"] == "DRAFT"
    assert detail["current_revision"] == 1
    activities = detail["content"]["activities"]
    assert len(activities) == 6
    in_class = [a for a in activities if a["setting"] == "IN_CLASS"]
    assert sum(a["duration_minutes"] for a in in_class) == 45
    assert [a["stage"] for a in in_class] == ["ENGAGE", "EXPLORE", "EXPLAIN", "ELABORATE", "EVALUATE"]
    for activity in activities:
        assert sorted(t["tier"] for t in activity["tiers"]) == [1, 2, 3]


def test_idempotent_create_replays_receipt(pg_app):
    client, app, dsn = pg_app
    login(client, "teacher-khtn")
    first = create_plan(client, key="same")
    replay = client.post("/api/v1/lesson-plans", json=plan_body(), headers={"Idempotency-Key": "same"})
    assert replay.status_code == 202
    assert replay.json()["id"] == first["id"]
    changed = client.post("/api/v1/lesson-plans", json=plan_body(title="Đổi tên"),
                          headers={"Idempotency-Key": "same"})
    assert changed.status_code == 409


def test_list_filters_and_sort(pg_app):
    client, app, dsn, created, detail = _generated(pg_app)
    listed = client.get("/api/v1/lesson-plans", params={"class_id": str(CLASS_8A1),
                                                        "status": "DRAFT"}).json()
    assert listed["total"] == 1
    assert listed["items"][0]["title"] == "Dung dịch 8A"
    missing = client.get("/api/v1/lesson-plans", params={"class_id": str(CLASS_8A1), "q": "không có"}).json()
    assert missing["total"] == 0
    other = client.get("/api/v1/lesson-plans", params={"class_id": str(CLASS_8A1), "duration": 90}).json()
    assert other.get("total") == 0, other


def test_foreign_tenant_and_non_reviewer_denied(pg_app):
    client, app, dsn, created, detail = _generated(pg_app)
    login(client, "control-teacher")
    assert client.get(f"/api/v1/lesson-plans/{created['id']}").status_code in {403, 404}
    login(client, "teacher-math")
    denied = client.get(f"/api/v1/lesson-plans/{created['id']}")
    assert denied.status_code == 403


def test_submit_and_independent_review(pg_app):
    client, app, dsn, created, detail = _generated(pg_app)
    owner_review = client.post(f"/api/v1/lesson-plans/{created['id']}/review",
                               json={"expected_revision": 1, "decision": "APPROVE", "reason": "tự duyệt",
                                     "checks": approved_checks(), "content_sha256": detail["content_sha256"]},
                               headers={"Idempotency-Key": "self-review"})
    assert owner_review.status_code == 403
    submitted = client.post(f"/api/v1/lesson-plans/{created['id']}/submit?expected_revision=1", json={},
                            headers={"Idempotency-Key": "submit"})
    assert submitted.status_code == 200 and submitted.json()["status"] == "IN_REVIEW"
    login(client, "lead")
    reviewed = client.post(f"/api/v1/lesson-plans/{created['id']}/review",
                           json={"expected_revision": 1, "decision": "APPROVE", "reason": "Đạt",
                                 "checks": approved_checks(), "content_sha256": detail["content_sha256"]},
                           headers={"Idempotency-Key": "review"})
    assert reviewed.status_code == 200, reviewed.text
    assert reviewed.json()["status"] == "APPROVED"
    history = client.get(f"/api/v1/lesson-plans/{created['id']}").json()
    assert history["reviews"][-1]["decision"] == "APPROVE"


def test_review_requires_all_checks(pg_app):
    client, app, dsn, created, detail = _generated(pg_app)
    client.post(f"/api/v1/lesson-plans/{created['id']}/submit?expected_revision=1", json={},
                headers={"Idempotency-Key": "submit-2"})
    login(client, "lead")
    response = client.post(f"/api/v1/lesson-plans/{created['id']}/review",
                           json={"expected_revision": 1, "decision": "APPROVE", "reason": "Đạt",
                                 "checks": {"curriculum": True}, "content_sha256": detail["content_sha256"]},
                           headers={"Idempotency-Key": "review-2"})
    assert response.status_code == 422
