import json

import pytest
import psycopg

from khtn.worker import run_scoring_once
from tests.integration._assessment import create_assignment, create_question, question_body, submit
from tests.integration.conftest import login
from tests.integration.test_ai_upgrade_receipts import actor, TENANT, POLICY
from tests.unit.test_ai_upgrade_authoring import semantic_rubric


@pytest.mark.parametrize("mode", ["enabled", "disabled", "revoked", "rollback", "protocol"])
def test_submission_handoff(pg_app, mode, monkeypatch, tmp_path):
    client, app, dsn = pg_app
    app.state.settings = app.state.settings.model_copy(update={
        "assessment_proposal_scoring_enabled": True,
        "assessment_model_scoring_enabled": True,
        "library_provider_url": "https://fixture.invalid",
        "library_provider_model": POLICY["model_id"],
    })
    login(client)
    body = question_body()
    body["rubric"] = semantic_rubric()
    question = create_question(client, body)
    assignment = create_assignment(client, question["id"])
    login(client, "student-stu-001")
    response = submit(client, assignment["id"], question["id"], "Khối lượng được bảo toàn.")
    assert response.status_code == 201, response.text
    sid = response.json()["submission_id"]
    if mode == "disabled":
        app.state.settings = app.state.settings.model_copy(update={"assessment_proposal_scoring_enabled": False})
    if mode == "revoked":
        with psycopg.connect(dsn) as c:
            c.execute("UPDATE memberships SET revoked_at=now() WHERE tenant_id=%s AND user_id=%s",
                      (TENANT, actor().user_id))
    if mode == "protocol":
        app.state.settings = app.state.settings.model_copy(update={"library_provider_protocol": "openai"})
    if mode == "rollback":
        from khtn.application import scoring_admission

        original = scoring_admission.schedule_proposal

        def interrupted(*args, **kwargs):
            original(*args, **kwargs)
            raise RuntimeError("interrupted before outbox completion")

        monkeypatch.setattr(scoring_admission, "schedule_proposal", interrupted)
    result = run_scoring_once(app.state.db, app.state.settings, TENANT)
    if mode == "enabled":
        assert result["state"] == "PROPOSAL_QUEUED"
        login(client)
        queued = client.post("/api/v2/assessment-proposal-runs", json={
            "submission_id": sid, "expected_answer_revision": sid,
        }, headers={"Idempotency-Key": "automatic-replay"})
        assert queued.status_code == 202, queued.text
        assert queued.json()["run_id"] == result["run_id"]
        assert run_scoring_once(app.state.db, app.state.settings, TENANT) is None
    elif mode == "disabled":
        assert result["state"] == "PROPOSAL_REQUIRED"
    elif mode == "revoked":
        assert result["error_code"] == "NOT_FOUND"
    elif mode == "protocol":
        assert result["error_code"] == "SCORING_PROTOCOL_UNSUPPORTED"
    else:
        assert result["state"] == "RETRY"
        assert result["error_code"] == "SCORING_ERROR"
    with app.state.db.transaction(actor()) as c:
        jobs = c.execute("SELECT actor_id,payload FROM durable_jobs WHERE kind='SCORING_PROPOSAL'").fetchall()
        assert len(jobs) == (1 if mode == "enabled" else 0)
        if jobs:
            assert jobs[0]["actor_id"] == actor().user_id
            assert set(jobs[0]["payload"]) == {"packet_id"}
        assert c.execute("SELECT count(*) AS n FROM student_evaluations WHERE submission_id=%s", (sid,)).fetchone()["n"] == 0
        assert c.execute("SELECT count(*) AS n FROM ai_scoring_attempts").fetchone()["n"] == 0
        assert c.execute("SELECT count(*) AS n FROM ai_scoring_packets").fetchone()["n"] == (1 if mode == "enabled" else 0)
        intent = c.execute("SELECT status,error_message FROM outbox_scoring_intents WHERE submission_id=%s", (sid,)).fetchone()
        assert intent["status"] == ("COMPLETED" if mode in {"enabled", "disabled"} else "PENDING")
        if mode == "enabled":
            assert intent["error_message"] is None
        (tmp_path / "handoff-readback.json").write_text(json.dumps({
            "mode": mode, "submission_id": sid, "worker": result,
            "jobs": jobs, "outbox": intent, "evaluations": 0, "attempts": 0,
        }, default=str, ensure_ascii=False, indent=2))
