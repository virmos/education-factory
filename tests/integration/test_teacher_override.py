import psycopg

from tests.integration._assessment import CLASS_8A1, create_assignment, create_question, score_now, submit
from tests.integration.conftest import login

ANSWER = ("Khối lượng các chất phản ứng bằng khối lượng sản phẩm trong bình kín, "
          "khối lượng được bảo toàn.")


def _scored(pg_app):
    client, app, dsn = pg_app
    login(client, "teacher-khtn")
    question = create_question(client)
    assignment = create_assignment(client, question["id"])
    login(client, "student-stu-001")
    submission_id = submit(client, assignment["id"], question["id"], ANSWER, key="r-sub").json()["submission_id"]
    assert score_now(app)["state"] == "SCORED"
    login(client, "teacher-khtn")
    queue = client.get("/api/v1/evaluations/review-queue", params={"class_id": str(CLASS_8A1)}).json()
    assert queue["total"] == 1
    return client, app, dsn, queue["items"][0], submission_id


def test_override_records_audit_and_approves(pg_app):
    client, app, dsn, item, submission_id = _scored(pg_app)
    response = client.post(
        f"/api/v1/evaluations/{item['id']}/override",
        json={"override_total_score": 9.0, "reason": "Ghi nhận cách giải thích khác hợp lệ",
              "criteria_overrides": [{"criterion_id": "crit_law", "awarded_points": 5.0},
                                     {"criterion_id": "crit_apply", "awarded_points": 4.0}]},
        headers={"Idempotency-Key": "override-1"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["state"] == "TEACHER_APPROVED"
    assert body["total_score"] == 9.0
    with psycopg.connect(dsn) as c:
        row = c.execute("""SELECT detail FROM audit_events WHERE action='SCORE_OVERRIDE'
                           ORDER BY created_at DESC LIMIT 1""").fetchone()
    assert row is not None
    detail = row[0]
    assert detail["previous_score"] != detail["new_score"]
    assert detail["reason"] == "Ghi nhận cách giải thích khác hợp lệ"


def test_override_requires_reason(pg_app):
    client, app, dsn, item, submission_id = _scored(pg_app)
    response = client.post(
        f"/api/v1/evaluations/{item['id']}/override",
        json={"override_total_score": 5.0, "reason": "x"},
        headers={"Idempotency-Key": "override-bad"},
    )
    assert response.status_code == 422


def test_override_cannot_exceed_max(pg_app):
    client, app, dsn, item, submission_id = _scored(pg_app)
    response = client.post(
        f"/api/v1/evaluations/{item['id']}/override",
        json={"override_total_score": 99.0, "reason": "Điểm vượt trần không hợp lệ"},
        headers={"Idempotency-Key": "override-max"},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "REVIEW_BOUNDS"


def test_batch_approve(pg_app):
    client, app, dsn, item, submission_id = _scored(pg_app)
    response = client.post("/api/v1/evaluations/batch-approve",
                           json={"class_id": str(CLASS_8A1), "evaluation_ids": [item["id"]]})
    assert response.status_code == 200
    assert response.json()["approved"] == 1
