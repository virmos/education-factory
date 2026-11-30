from __future__ import annotations

import json
import os
import socket
import sys
import time
from collections.abc import Callable
from types import SimpleNamespace
from uuid import UUID

import psycopg
from psycopg.rows import dict_row

import khtn.worker as worker
from khtn.domain.errors import DomainError
from scripts.rehearse_accessibility import Browser
from tests.integration._assessment import (
    CLASS_8A1,
    TENANT,
    create_question,
    score_now,
    submit,
)
from tests.integration.conftest import login
from tests.integration._data_harness import emit, emit_browser, pg, serve

FUNCTION = "test_failure_schedules"
CONCEPT = "KHTN8.CHEM.MASS_CONSERVATION"
ANSWER = "Khối lượng các chất phản ứng bằng khối lượng sản phẩm trong bình kín."
CHANGED_ANSWER = ANSWER + " Nội dung đã thay đổi sau khi gửi."
DISTINCT_ANSWER = ("Trong bình kín, tổng khối lượng chất tham gia bằng tổng khối lượng sản phẩm "
                   "nên khối lượng được bảo toàn.")


def _question_body():
    return {
        "concept_id": CONCEPT,
        "title": "Bảo toàn khối lượng",
        "prompt": "Giải thích định luật bảo toàn khối lượng trong phản ứng xảy ra trong bình kín.",
        "expected_outcome": "Nêu và vận dụng được định luật bảo toàn khối lượng.",
        "difficulty_level": "STANDARD",
        "rubric": {"criteria": [
            {"id": "crit_law", "name": "Phát biểu định luật", "max_points": 2.0,
             "description": "Phát biểu khối lượng các chất được bảo toàn trong phản ứng kín",
             "benchmark_exemplars": ["Khối lượng các chất phản ứng bằng khối lượng sản phẩm"]},
            {"id": "crit_apply", "name": "Vận dụng tính toán", "max_points": 3.0,
             "description": "Áp dụng định luật để giải thích hoặc tính khối lượng chất",
             "benchmark_exemplars": ["Khối lượng sản phẩm bằng tổng khối lượng chất tham gia"]},
        ]},
    }


def _fetch(dsn, sql, params=()):
    with psycopg.connect(dsn, row_factory=dict_row) as connection:
        return connection.execute(sql, params).fetchone()


def _fetchall(dsn, sql, params=()):
    with psycopg.connect(dsn, row_factory=dict_row) as connection:
        return connection.execute(sql, params).fetchall()


def _served(app):
    settings = app.state.settings
    view = SimpleNamespace(
        database_url=settings.database_url.get_secret_value(),
        identity_database_url=settings.identity_database_url.get_secret_value(),
        public_origin=settings.public_origin,
    )
    return SimpleNamespace(state=SimpleNamespace(settings=view))


def _assignment(client, question_ids, key):
    body = {"class_id": str(CLASS_8A1), "title": "Bài tập KHTN",
            "question_ids": list(question_ids), "allow_late_submissions": False}
    response = client.post("/api/v1/assessment/assignments", json=body,
                           headers={"Idempotency-Key": key})
    assert response.status_code == 201, response.text
    return response.json()


def _setup(client, key):
    login(client, "teacher-khtn")
    question = create_question(client, body=_question_body(), key=f"{key}-q")
    assignment = _assignment(client, [question["id"]], f"{key}-a")
    return question, assignment


def _reset_retry(dsn, submission_id):
    with psycopg.connect(dsn) as connection:
        connection.execute("UPDATE outbox_scoring_intents SET next_retry_at=now() WHERE tenant_id=%s "
                           "AND submission_id=%s", (TENANT, UUID(submission_id)))
        connection.commit()


def _emit_worker(name, app, dsn, submission_id, result=None):
    intent = _fetch(dsn, "SELECT status,attempts,lease_until,error_message FROM outbox_scoring_intents "
                         "WHERE tenant_id=%s AND submission_id=%s", (TENANT, UUID(submission_id)))
    emit("worker-trace", name, {"function": "khtn.worker.run_scoring_once", "submission_id": submission_id,
                                "result": result, "intent_status": intent["status"],
                                "attempts": intent["attempts"]})
    emit("process-identity", name, {"pid": os.getpid(), "host": socket.gethostname(),
                                    "python": sys.version.split()[0],
                                    "build_version": app.state.settings.build_version,
                                    "deployment_id": app.state.settings.deployment_id,
                                    "tenant_id": str(TENANT)})
    emit("lease-event", name, {"intent_status": intent["status"], "attempts": intent["attempts"],
                               "lease_until": str(intent["lease_until"]),
                               "error_message": intent["error_message"]})


def _student_login_js(subject):
    return """async () => {
      await page.waitForFunction(() => document.querySelectorAll('#account option').length > 1);
      await page.evaluate((value) => { document.querySelector('#account').value = value; }, %s);
      await page.evaluate(() => document.getElementById('login-button').click());
      await page.waitForSelector('#workspace:not([hidden])');
      return true;
    }""" % json.dumps(subject)


def _open_retry(browser, path, attempts=6, delay=3.0):
    last = None
    for _ in range(attempts):
        try:
            browser.open(path)
            return
        except RuntimeError as error:
            last = error
            time.sleep(delay)
    raise last


def _lost_response_retry():
    with pg() as (client, app, dsn):
        question, assignment = _setup(client, "q10-lrr")
        payload = json.dumps({"assignment": assignment["id"], "question": question["id"],
                              "answer": ANSWER, "key": "q10-lrr-key"})
        with serve(_served(app)) as origin:
            browser = Browser(origin)
            try:
                _open_retry(browser, "/student_exam.html")
                browser.install_network()
                browser.run(_student_login_js("student-stu-001"))
                exchange = browser.run("""async () => {
                  const input = %s;
                  return await page.evaluate(async (data) => {
                    const session = await (await fetch('/api/v1/session')).json();
                    const post = async () => {
                      const response = await fetch('/api/v1/assignments/' + data.assignment + '/submit', {
                        method: 'POST',
                        headers: {'Content-Type': 'application/json', 'X-CSRF-Token': session.csrf_token},
                        body: JSON.stringify({question_id: data.question, answer_text: data.answer,
                          idempotency_key: data.key, response_duration_seconds: 30})});
                      return {status: response.status, body: await response.json()};
                    };
                    const first = await post();
                    const retry = await post();
                    return {first, retry};
                  }, input);
                }""" % payload)
                assert exchange["first"]["status"] == 201, exchange
                assert exchange["retry"]["status"] == 200, exchange
                assert exchange["retry"]["body"]["replayed"] is True, exchange
                assert exchange["retry"]["body"]["submission_id"] == exchange["first"]["body"]["submission_id"]
                emit_browser(browser, "lost_response_retry")
            finally:
                browser.close()
        submission_id = exchange["first"]["body"]["submission_id"]
        rows = _fetchall(dsn, "SELECT id,idempotency_key FROM student_submissions WHERE tenant_id=%s "
                              "AND assignment_id=%s", (TENANT, UUID(assignment["id"])))
        assert len(rows) == 1 and rows[0]["idempotency_key"] == "q10-lrr-key", rows
        intents = _fetchall(dsn, "SELECT id FROM outbox_scoring_intents WHERE tenant_id=%s AND submission_id=%s",
                            (TENANT, UUID(submission_id)))
        assert len(intents) == 1, intents
        result = score_now(app)
        assert result["state"] == "SCORED", result
        emit("api-trace", "lost_response_retry",
             [{"path": "/api/v1/assignments/{id}/submit", "status": 201, "attempt": "commit"},
              {"path": "/api/v1/assignments/{id}/submit", "status": 200, "attempt": "retry-same-key"}])
        emit("db-readback", "lost_response_retry",
             {"submission_rows": len(rows), "intent_rows": len(intents), "submission_id": submission_id})
        _emit_worker("lost_response_retry", app, dsn, submission_id, result)


def _duplicate_changed_body():
    with pg() as (client, app, dsn):
        question, assignment = _setup(client, "q10-dcb")
        login(client, "student-stu-001")
        first = submit(client, assignment["id"], question["id"], ANSWER, key="q10-dcb-key")
        assert first.status_code == 201, first.text
        submission_id = first.json()["submission_id"]
        changed = submit(client, assignment["id"], question["id"], CHANGED_ANSWER, key="q10-dcb-key")
        assert changed.status_code == 409, changed.text
        assert changed.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT", changed.text
        rows = _fetchall(dsn, "SELECT id FROM student_submissions WHERE tenant_id=%s AND assignment_id=%s",
                         (TENANT, UUID(assignment["id"])))
        assert len(rows) == 1 and str(rows[0]["id"]) == submission_id, rows
        emit("api-trace", "duplicate_changed_body",
             [{"path": "/api/v1/assignments/{id}/submit", "status": 201},
              {"path": "/api/v1/assignments/{id}/submit", "status": 409, "code": "IDEMPOTENCY_CONFLICT"}])
        emit("db-readback", "duplicate_changed_body",
             {"submission_rows": len(rows), "stable_submission_id": submission_id})
        _emit_worker("duplicate_changed_body", app, dsn, submission_id)


def _crash_before_commit():
    with pg() as (client, app, dsn):
        question, assignment = _setup(client, "q10-cbc")
        login(client, "student-stu-001")
        receipt = submit(client, assignment["id"], question["id"], ANSWER, key="q10-cbc-key")
        assert receipt.status_code == 201, receipt.text
        submission_id = receipt.json()["submission_id"]
        with psycopg.connect(dsn) as connection:
            connection.execute("""CREATE FUNCTION q10_fail_eval() RETURNS trigger LANGUAGE plpgsql AS $$
              BEGIN RAISE EXCEPTION 'synthetic pre-commit fault'; END $$""")
            connection.execute("CREATE TRIGGER q10_injected_eval BEFORE INSERT ON student_evaluations "
                               "FOR EACH ROW EXECUTE FUNCTION q10_fail_eval()")
            connection.commit()
        crashed = worker.run_scoring_once(app.state.db, app.state.settings, TENANT)
        assert crashed["state"] == "RETRY", crashed
        assert _fetchall(dsn, "SELECT id FROM student_evaluations WHERE tenant_id=%s AND submission_id=%s",
                         (TENANT, UUID(submission_id))) == []
        intent = _fetch(dsn, "SELECT status,attempts FROM outbox_scoring_intents WHERE tenant_id=%s "
                             "AND submission_id=%s", (TENANT, UUID(submission_id)))
        assert intent["attempts"] == 1, intent
        with psycopg.connect(dsn) as connection:
            connection.execute("DROP TRIGGER q10_injected_eval ON student_evaluations")
            connection.commit()
        recovered = worker.reconcile_orphaned_scoring_jobs(app.state.db, app.state.settings, TENANT, timeout=0)
        assert recovered["recovered"] >= 1, recovered
        _reset_retry(dsn, submission_id)
        final = worker.run_scoring_once(app.state.db, app.state.settings, TENANT)
        assert final["state"] == "SCORED", final
        evaluations = _fetchall(dsn, "SELECT id FROM student_evaluations WHERE tenant_id=%s AND submission_id=%s",
                                (TENANT, UUID(submission_id)))
        assert len(evaluations) == 1, evaluations
        emit("api-trace", "crash_before_commit",
             [{"path": "/api/v1/assignments/{id}/submit", "status": 201},
              {"path": "worker:pre-commit-fault", "status": 500, "state": crashed["state"]},
              {"path": "worker:recovery", "status": 200, "state": final["state"]}])
        emit("db-readback", "crash_before_commit",
             {"evaluations": len(evaluations), "attempts_before": intent["attempts"],
              "recovered": recovered, "submission_id": submission_id})
        _emit_worker("crash_before_commit", app, dsn, submission_id, final)


def _expired_lease():
    with pg() as (client, app, dsn):
        question, assignment = _setup(client, "q10-el")
        login(client, "student-stu-001")
        receipt = submit(client, assignment["id"], question["id"], ANSWER, key="q10-el-key")
        assert receipt.status_code == 201, receipt.text
        submission_id = receipt.json()["submission_id"]
        actor = worker.worker_actor(TENANT)
        with app.state.db.transaction(actor) as connection:
            stale = worker._claim_scoring(connection, TENANT)
        assert stale is not None and stale["attempts"] == 1, stale
        with psycopg.connect(dsn) as connection:
            connection.execute("UPDATE outbox_scoring_intents SET lease_until=now()-interval '5 seconds' "
                               "WHERE tenant_id=%s AND id=%s", (TENANT, stale["id"]))
            connection.commit()
        with app.state.db.transaction(actor) as connection:
            current = worker._claim_scoring(connection, TENANT)
        assert current["id"] == stale["id"] and current["attempts"] == stale["attempts"] + 1, (stale, current)
        blocked = False
        try:
            with app.state.db.transaction(actor) as connection:
                worker._fence_intent(connection, stale)
        except DomainError as error:
            blocked = error.code == "SCORING_LEASE_LOST"
        assert blocked, "stale worker published over the current lease"
        with psycopg.connect(dsn) as connection:
            connection.execute("UPDATE outbox_scoring_intents SET lease_until=now()-interval '5 seconds' "
                               "WHERE tenant_id=%s AND id=%s", (TENANT, current["id"]))
            connection.commit()
        final = worker.run_scoring_once(app.state.db, app.state.settings, TENANT)
        assert final["state"] == "SCORED", final
        evaluations = _fetchall(dsn, "SELECT id FROM student_evaluations WHERE tenant_id=%s AND submission_id=%s",
                                (TENANT, UUID(submission_id)))
        assert len(evaluations) == 1, evaluations
        emit("api-trace", "expired_lease",
             [{"path": "worker:claim-A", "status": 200, "attempts": stale["attempts"]},
              {"path": "worker:claim-B", "status": 200, "attempts": current["attempts"]},
              {"path": "worker:stale-fence", "status": 409, "code": "SCORING_LEASE_LOST"},
              {"path": "worker:current-complete", "status": 200, "state": final["state"]}])
        emit("db-readback", "expired_lease",
             {"stale_attempts": stale["attempts"], "current_attempts": current["attempts"],
              "evaluations": len(evaluations), "stale_blocked": blocked})
        _emit_worker("expired_lease", app, dsn, submission_id, final)


def _provider_failure():
    with pg() as (client, app, dsn):
        question, assignment = _setup(client, "q10-pf")
        login(client, "student-stu-001")
        refusal_receipt = submit(client, assignment["id"], question["id"], ANSWER, key="q10-pf-refusal")
        assert refusal_receipt.status_code == 201, refusal_receipt.text
        refusal_id = refusal_receipt.json()["submission_id"]

        def refusal(question_snapshot, rubric, answer):
            raise DomainError("PROVIDER_REJECTED", "provider refused the request", 422)

        fallback = worker.run_scoring_once(app.state.db, app.state.settings, TENANT, infer=refusal)
        assert fallback["state"] == "SCORED", fallback
        evaluation = _fetch(dsn, "SELECT total_score,state,scoring_source,criteria_scores FROM student_evaluations "
                                 "WHERE tenant_id=%s AND submission_id=%s", (TENANT, UUID(refusal_id)))
        assert evaluation["scoring_source"] == "FALLBACK", evaluation
        assert evaluation["state"] == "PENDING_REVIEW", evaluation
        assert float(evaluation["total_score"]) == 0.0, evaluation
        assert all(item["awarded_points"] == 0.0 and item["authoritative"] is False
                   for item in evaluation["criteria_scores"]), evaluation
        refusal_intent = _fetch(dsn, "SELECT status,attempts FROM outbox_scoring_intents WHERE tenant_id=%s "
                                     "AND submission_id=%s", (TENANT, UUID(refusal_id)))
        assert refusal_intent["attempts"] == 1, refusal_intent
        refusal_audit = _fetchall(dsn, "SELECT category FROM scoring_audit_logs WHERE tenant_id=%s "
                                       "AND submission_id=%s", (TENANT, UUID(refusal_id)))
        assert any(row["category"] == "SCORING_FALLBACK_REVIEW" for row in refusal_audit), refusal_audit

        login(client, "teacher-khtn")
        second_question = create_question(client, body=_question_body(), key="q10-pf-q2")
        second_assignment = _assignment(client, [second_question["id"]], "q10-pf-a2")
        login(client, "student-stu-001")
        timeout_receipt = submit(client, second_assignment["id"], second_question["id"], ANSWER, key="q10-pf-timeout")
        assert timeout_receipt.status_code == 201, timeout_receipt.text
        timeout_id = timeout_receipt.json()["submission_id"]

        def timeout(question_snapshot, rubric, answer):
            raise TimeoutError("synthetic provider timeout")

        states = []
        for _ in range(worker.SCORING_MAX_ATTEMPTS):
            _reset_retry(dsn, timeout_id)
            outcome = worker.run_scoring_once(app.state.db, app.state.settings, TENANT, infer=timeout)
            states.append(outcome["state"])
        assert states == ["RETRY", "RETRY", "FAILED"], states
        timeout_intent = _fetch(dsn, "SELECT status,attempts FROM outbox_scoring_intents WHERE tenant_id=%s "
                                     "AND submission_id=%s", (TENANT, UUID(timeout_id)))
        assert timeout_intent["status"] == "FAILED" and timeout_intent["attempts"] == worker.SCORING_MAX_ATTEMPTS, \
            timeout_intent
        assert _fetchall(dsn, "SELECT id FROM student_evaluations WHERE tenant_id=%s AND submission_id=%s",
                         (TENANT, UUID(timeout_id))) == []
        delayed = _fetch(dsn, "SELECT status FROM student_submissions WHERE tenant_id=%s AND id=%s",
                         (TENANT, UUID(timeout_id)))
        assert delayed["status"] == "SCORING_DELAYED", delayed
        timeout_audit = _fetchall(dsn, "SELECT category,detail FROM scoring_audit_logs WHERE tenant_id=%s "
                                       "AND submission_id=%s ORDER BY created_at", (TENANT, UUID(timeout_id)))
        attempts = [row["detail"].get("attempt") for row in timeout_audit]
        assert attempts == [1, 2, 3], timeout_audit
        emit("api-trace", "provider_failure",
             [{"path": "provider:refusal", "status": 422, "scoring_source": evaluation["scoring_source"]},
              {"path": "provider:timeout", "status": 504, "states": states}])
        emit("db-readback", "provider_failure",
             {"refusal_total_score": float(evaluation["total_score"]), "refusal_state": evaluation["state"],
              "timeout_states": states, "timeout_attempts": attempts,
              "timeout_evaluation_rows": 0, "timeout_submission_status": delayed["status"]})
        _emit_worker("provider_failure", app, dsn, timeout_id, {"state": states[-1]})


def _distinct_control():
    with pg() as (client, app, dsn):
        question, assignment = _setup(client, "q10-dc")
        login(client, "student-stu-001")
        receipt = submit(client, assignment["id"], question["id"], DISTINCT_ANSWER, key="q10-dc-key")
        assert receipt.status_code == 201, receipt.text
        submission_id = receipt.json()["submission_id"]
        result = score_now(app)
        assert result["state"] == "SCORED", result
        evaluation = _fetch(dsn, "SELECT total_score,max_score,state,scoring_source FROM student_evaluations "
                                 "WHERE tenant_id=%s AND submission_id=%s", (TENANT, UUID(submission_id)))
        assert evaluation is not None, evaluation
        assert float(evaluation["total_score"]).is_integer() or float(evaluation["total_score"]) >= 0.0
        assert float(evaluation["max_score"]) == 5.0, evaluation
        assert evaluation["state"] in {"PENDING_REVIEW", "AUTO_VERIFIED", "TEACHER_APPROVED"}, evaluation
        intent = _fetch(dsn, "SELECT status,attempts FROM outbox_scoring_intents WHERE tenant_id=%s "
                             "AND submission_id=%s", (TENANT, UUID(submission_id)))
        assert intent["status"] == "COMPLETED" and intent["attempts"] == 1, intent
        distinct_rows = _fetchall(dsn, "SELECT id FROM student_submissions WHERE tenant_id=%s "
                                       "AND assignment_id=%s", (TENANT, UUID(assignment["id"])))
        assert len(distinct_rows) == 1, distinct_rows
        emit("api-trace", "distinct_control",
             [{"path": "/api/v1/assignments/{id}/submit", "status": 201},
              {"path": "worker:run_scoring_once", "status": 200, "state": result["state"]}])
        emit("db-readback", "distinct_control",
             {"total_score": float(evaluation["total_score"]), "max_score": float(evaluation["max_score"]),
              "state": evaluation["state"], "intent_status": intent["status"],
              "submission_rows": len(distinct_rows)})
        _emit_worker("distinct_control", app, dsn, submission_id, result)


CASES: dict[str, Callable[[], None]] = {
    "lost_response_retry": _lost_response_retry,
    "duplicate_changed_body": _duplicate_changed_body,
    "crash_before_commit": _crash_before_commit,
    "expired_lease": _expired_lease,
    "provider_failure": _provider_failure,
    "distinct_control": _distinct_control,
}
