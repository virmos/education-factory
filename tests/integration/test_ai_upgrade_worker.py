import json

import httpx
import psycopg
from psycopg.types.json import Jsonb

from khtn.application.scoring_packets import freeze_packet
from khtn.application.scoring_worker import enqueue_proposal, run_proposal_once
from tests.integration.test_ai_upgrade_receipts import actor, source, POLICY, TENANT
from tests.unit.test_ai_upgrade_proposals import rubric, proposed


def test_worker_reuses_committed_response_after_lease_recovery(pg_app):
    client, app, dsn = pg_app
    sid, _ = source(client)
    r = rubric()
    r["criteria"] = [r["criteria"][0], r["criteria"][-1]]
    with psycopg.connect(dsn) as c:
        c.execute("UPDATE student_submissions SET rubric_snapshot=%s WHERE id=%s", (Jsonb(r), sid))
    with app.state.db.transaction(actor()) as c:
        packet = freeze_packet(c, actor(), sid, POLICY)
        job = enqueue_proposal(c, actor(), packet["id"])
        assert enqueue_proposal(c, actor(), packet["id"])["id"] == job["id"]
    settings = app.state.settings.model_copy(
        update={
            "assessment_model_scoring_enabled": True,
            "library_provider_url": "https://fixture.invalid",
            "library_provider_model": POLICY["model_id"],
        }
    )
    calls = []

    def provider(request):
        calls.append(request)
        return httpx.Response(
            200,
            json={
                "model": POLICY["model_id"],
                "usage": {"prompt_tokens": 10, "completion_tokens": 4},
                "choices": [
                    {"finish_reason": "stop", "message": {"content": json.dumps({"proposals": [proposed()]})}}
                ],
            },
        )

    result = run_proposal_once(app.state.db, settings, TENANT, transport=httpx.MockTransport(provider))
    assert result["state"] == "READY"
    assert result["proposal_state"] == "INCOMPLETE"
    assert len(calls) == 1
    # A crash after durable validation but before finishing would leave a
    # retryable job. Restore that state without deleting its committed response.
    with psycopg.connect(dsn) as c:
        c.execute("UPDATE durable_jobs SET state='RETRY',available_at=now() WHERE id=%s", (job["id"],))
    replay = run_proposal_once(app.state.db, settings, TENANT, transport=httpx.MockTransport(provider))
    assert replay == result
    assert len(calls) == 1
    with app.state.db.transaction(actor()) as c:
        assert c.execute("SELECT count(*) AS n FROM ai_scoring_validations").fetchone()["n"] == 1
        assert c.execute("SELECT count(*) AS n FROM student_evaluations").fetchone()["n"] == 0


def test_cancel_during_transport_preserves_usage_but_no_visible_result(pg_app):
    client, app, dsn = pg_app
    sid, _ = source(client)
    r = rubric()
    r["criteria"] = [r["criteria"][0]]
    with psycopg.connect(dsn) as c:
        c.execute("UPDATE student_submissions SET rubric_snapshot=%s WHERE id=%s", (Jsonb(r), sid))
    with app.state.db.transaction(actor()) as c:
        packet = freeze_packet(c, actor(), sid, POLICY)
        job = enqueue_proposal(c, actor(), packet["id"])
    settings = app.state.settings.model_copy(
        update={
            "assessment_model_scoring_enabled": True,
            "library_provider_url": "https://fixture.invalid",
            "library_provider_model": POLICY["model_id"],
        }
    )

    def provider(request):
        from khtn.persistence import jobs
        from uuid import UUID

        with app.state.db.transaction(actor()) as c:
            jobs.cancel(c, TENANT, UUID(job["id"]))
        return httpx.Response(
            200,
            json={
                "model": POLICY["model_id"],
                "usage": {"prompt_tokens": 10, "completion_tokens": 4},
                "choices": [
                    {"finish_reason": "stop", "message": {"content": json.dumps({"proposals": [proposed()]})}}
                ],
            },
        )

    result = run_proposal_once(app.state.db, settings, TENANT, transport=httpx.MockTransport(provider))
    assert result["state"] == "LEASE_LOST"
    with app.state.db.transaction(actor()) as c:
        assert (
            c.execute("SELECT input_tokens FROM ai_scoring_attempt_results").fetchone()["input_tokens"] == 10
        )
        assert c.execute("SELECT count(*) AS n FROM ai_scoring_validations").fetchone()["n"] == 0
        row = c.execute("SELECT state,result_id FROM durable_jobs WHERE id=%s", (job["id"],)).fetchone()
        assert row == {"state": "CANCELLED", "result_id": None}
