from tests.integration.test_ai_upgrade_receipts import actor
from tests.integration._assessment import question_body, create_assignment, submit
from tests.integration.conftest import login
from tests.unit.test_ai_upgrade_authoring import semantic_rubric


def test_policy_survives_publication_and_submission(pg_app):
    client, app, dsn = pg_app
    body = question_body()
    body["rubric"] = semantic_rubric()
    login(client)
    denied = client.post("/api/v1/questions", json=body, headers={"Idempotency-Key": "semantic-q"})
    assert denied.status_code == 403
    app.state.settings = app.state.settings.model_copy(update={"assessment_proposal_scoring_enabled": True})
    response = client.post("/api/v1/questions", json=body, headers={"Idempotency-Key": "semantic-q"})
    assert response.status_code == 201, response.text
    question = response.json()
    assert question["proposal_policy"] == {
        "tick_scale": 100,
        "maximum_ticks": 1000,
        "credit_allocation_policy": "INDEPENDENT_CRITERIA",
    }
    assignment = create_assignment(client, question["id"])
    login(client, "student-stu-001")
    response = submit(client, assignment["id"], question["id"], "Khối lượng được bảo toàn.")
    assert response.status_code == 201, response.text
    with app.state.db.transaction(actor()) as c:
        row = c.execute(
            "SELECT rubric_snapshot FROM student_submissions WHERE id=%s", (response.json()["submission_id"],)
        ).fetchone()["rubric_snapshot"]
        assert row["schema_version"] == "persisted-criterion-v3"
        assert row["tick_scale"] == 100
        assert row["maximum_ticks"] == 1000
        assert row["credit_allocation_policy"] == "INDEPENDENT_CRITERIA"
