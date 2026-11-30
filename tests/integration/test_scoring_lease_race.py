"""Regression: an expired-lease worker must never clobber a reclaimed intent.

Scenario the fix at ``src/khtn/worker.py:243`` closes, driven through the real
production claim path:

1. Worker A claims intent I (``attempts=1``) and starts a slow scoring call.
2. A's lease expires; Worker B reclaims I via ``_claim_scoring``
   (``attempts=2``, ``PROCESSING``, fresh lease).
3. A's scoring call raises and A enters the failure handler.
4. Before the fix, A saw ``status == 'PROCESSING'`` and reset B's live job to
   ``PENDING`` with a backoff, reporting its own outcome as ``RETRY``: B's work
   is silently duplicated and A spends a retry attempt it no longer owns.
5. After the fix, the ``attempts`` comparison makes A report ``LEASE_LOST`` and
   leave B's row, audit log, and submission status untouched.
"""

import psycopg
from psycopg.rows import dict_row

from khtn.worker import _claim_scoring, run_scoring_once, worker_actor
from tests.integration._assessment import create_assignment, create_question, question_body, submit
from tests.integration.conftest import login
from tests.integration.test_ai_upgrade_receipts import TENANT


def _age_lease(dsn, submission_id):
    with psycopg.connect(dsn) as c:
        c.execute(
            "UPDATE outbox_scoring_intents SET lease_until = now() - interval '1 second' "
            "WHERE tenant_id=%s AND submission_id=%s",
            (TENANT, submission_id),
        )


def _intent(dsn, submission_id):
    with psycopg.connect(dsn, row_factory=dict_row) as c:
        return c.execute(
            "SELECT status, attempts, error_message, lease_until "
            "FROM outbox_scoring_intents WHERE tenant_id=%s AND submission_id=%s",
            (TENANT, submission_id),
        ).fetchone()


def _submission_status(dsn, submission_id):
    with psycopg.connect(dsn, row_factory=dict_row) as c:
        return c.execute(
            "SELECT status FROM student_submissions WHERE tenant_id=%s AND id=%s",
            (TENANT, submission_id),
        ).fetchone()["status"]


def _submitted(pg_app):
    client, app, dsn = pg_app
    login(client)
    question = create_question(client, question_body())
    assignment = create_assignment(client, question["id"])
    login(client, "student-stu-001")
    response = submit(client, assignment["id"], question["id"], "Khối lượng được bảo toàn.")
    assert response.status_code == 201, response.text
    return app, dsn, response.json()["submission_id"]


def test_stale_worker_cannot_reset_reclaimed_lease(pg_app):
    app, dsn, submission_id = _submitted(pg_app)
    assert _intent(dsn, submission_id)["status"] == "PENDING"

    def reclaiming_infer(*args):
        _age_lease(dsn, submission_id)
        with app.state.db.transaction(worker_actor(TENANT)) as c:
            reclaimed = _claim_scoring(c, TENANT)
        assert reclaimed["attempts"] == 2, reclaimed
        raise RuntimeError("lease expired during scoring")

    stale = run_scoring_once(app.state.db, app.state.settings, TENANT, infer=reclaiming_infer)

    assert stale["state"] == "LEASE_LOST", stale
    assert stale["error_code"] == "SCORING_ERROR"

    after = _intent(dsn, submission_id)
    assert after["status"] == "PROCESSING", "reclaiming worker's live lease must survive"
    assert after["attempts"] == 2
    assert after["error_message"] is None
    assert after["lease_until"] is not None

    with psycopg.connect(dsn) as c:
        audits = c.execute(
            "SELECT count(*) FROM scoring_audit_logs WHERE submission_id=%s", (submission_id,)
        ).fetchone()[0]
    assert audits == 0, "a lease-lost worker must not write retry audit rows"
    assert _submission_status(dsn, submission_id) == "SCORING"


def test_worker_holding_its_lease_still_retries(pg_app):
    app, dsn, submission_id = _submitted(pg_app)

    result = run_scoring_once(
        app.state.db, app.state.settings, TENANT,
        infer=lambda *args: (_ for _ in ()).throw(RuntimeError("provider down")),
    )
    assert result["state"] == "RETRY", result
    assert result["error_code"] == "SCORING_ERROR"

    after = _intent(dsn, submission_id)
    assert after["status"] == "PENDING"
    assert after["attempts"] == 1
    assert after["error_message"] == "SCORING_ERROR"
    assert after["lease_until"] is None
    with psycopg.connect(dsn) as c:
        audit = c.execute(
            "SELECT category, detail FROM scoring_audit_logs WHERE submission_id=%s",
            (submission_id,),
        ).fetchone()
        assert audit == ("SCORING_ERROR", {"attempt": 1})
    assert _submission_status(dsn, submission_id) == "SCORING"
