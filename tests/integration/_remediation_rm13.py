from __future__ import annotations

import contextlib
import json
import os
from datetime import datetime
import socket
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path
from urllib.request import urlopen
from uuid import UUID

import psycopg
from psycopg.types.json import Jsonb

from khtn.application import exports
from khtn.domain import aggregate_snapshot as agg
from khtn.domain import knowledge_diagnostics
from khtn.domain.scope import Principal
from scripts.rehearse_accessibility import Browser, write_artifact
from scripts.rehearse_handoff_isolated import _config, _dsn
from scripts.seed_mvc import fixture_id
from tests.integration import conftest
from tests.integration._assessment import (
    CLASS_8A1,
    TENANT,
    create_assignment,
    create_question,
    question_body,
    score_now,
    submit,
)
from tests.integration.conftest import login

ROOT = Path(__file__).resolve().parents[2]
CONCEPT = "KHTN8.CHEM.MASS_CONSERVATION"
OTHER_CONCEPT = "KHTN8.CHEM.MOLE_CONCEPT"
ANSWER = "Khối lượng các chất phản ứng bằng khối lượng sản phẩm trong bình kín."
STUDENT_A = fixture_id("stu-001")
STUDENT_B = fixture_id("stu-002")


@contextlib.contextmanager
def _pg():
    generator = conftest.pg_app.__wrapped__()
    value = next(generator)
    try:
        yield value
    finally:
        with contextlib.suppress(StopIteration):
            next(generator)


@contextlib.contextmanager
def _serve(database):
    config = _config()
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    origin = f"http://127.0.0.1:{port}"
    code = ("from khtn.config import Settings; from khtn.main import create_app; import uvicorn; "
            f"s=Settings(mode='synthetic', database_url='{_dsn(config, database, 'khtn_runtime')}', "
            f"identity_database_url='{_dsn(config, database, 'khtn_identity')}', public_origin='{origin}'); "
            f"uvicorn.run(create_app(s), host='127.0.0.1', port={port}, proxy_headers=False, access_log=False)")
    environment = dict(os.environ, KHTN_MODE="synthetic",
                       KHTN_DATABASE_URL=_dsn(config, database, "khtn_runtime"),
                       KHTN_IDENTITY_DATABASE_URL=_dsn(config, database, "khtn_identity"),
                       KHTN_PUBLIC_ORIGIN=origin)
    process = subprocess.Popen([sys.executable, "-c", code], cwd=ROOT, env=environment,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(80):
            try:
                with urlopen(f"{origin}/api/v1/health", timeout=1) as response:
                    if response.status == 200:
                        break
            except OSError:
                time.sleep(0.25)
        else:
            raise RuntimeError("served app did not become ready")
        yield origin
    finally:
        process.terminate()
        try:
            process.wait(timeout=8)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def _fetch(dsn, sql, params=()):
    with psycopg.connect(dsn, row_factory=psycopg.rows.dict_row) as connection:
        return connection.execute(sql, params).fetchone()


def _fetchall(dsn, sql, params=()):
    with psycopg.connect(dsn, row_factory=psycopg.rows.dict_row) as connection:
        return connection.execute(sql, params).fetchall()


def _principal(dsn, subject):
    row = _fetch(dsn, "SELECT tenant_id,user_id,id FROM accounts WHERE issuer='local-synthetic' AND subject=%s",
                 (subject,))
    return Principal(row["tenant_id"], row["user_id"], row["id"], "", "", "SYNTHETIC_LOCAL_ONLY")


def _fetch_submission(dsn, submission_id):
    return _fetch(dsn, "SELECT * FROM student_submissions WHERE tenant_id=%s AND id=%s",
                  (TENANT, UUID(submission_id)))


def _setup_scored_evaluation(client, app, concept=CONCEPT, key="rm13"):
    login(client, "teacher-khtn")
    question = create_question(client, body=question_body(concept_id=concept), key=f"{key}-q")
    assignment = create_assignment(client, question["id"], key=f"{key}-a")
    login(client, "student-stu-001")
    receipt = submit(client, assignment["id"], question["id"], ANSWER, key=f"{key}-s")
    assert receipt.status_code == 201, receipt.text
    assert score_now(app)["state"] == "SCORED"
    login(client, "teacher-khtn")
    evaluation_id = client.get(f"/api/v1/submissions/{receipt.json()['submission_id']}").json()["evaluation"]["id"]
    return question, assignment, receipt.json()["submission_id"], evaluation_id


def _approve(client, evaluation_id, key):
    response = client.post(f"/api/v1/evaluations/{evaluation_id}/approve", json={},
                           headers={"Idempotency-Key": key})
    assert response.status_code == 200, response.text
    return response.json()


def _emit(name, payload):
    base, ext = name.rsplit(".", 1)
    kind, label = base.split("__", 1)
    write_artifact(kind, label, payload, ext=ext)


def _fetch_route(browser, path):
    return browser.run("""async () => {
      const target = %s;
      return await page.evaluate(async (url) => {
        const response = await fetch(url);
        return {status: response.status, body: await response.json()};
      }, target);
    }""" % json.dumps(path))


def _idempotency_migration():
    with _pg() as (client, app, dsn):
        constraints = _fetchall(dsn, "SELECT conname, pg_get_constraintdef(oid) AS definition "
                                     "FROM pg_constraint WHERE conrelid='student_submissions'::regclass "
                                     "AND contype='u' ORDER BY conname")
        names = [row["conname"] for row in constraints]
        assert "student_submissions_tenant_id_idempotency_key_key" not in names, names
        scoped = [row for row in constraints
                  if row["definition"] == "UNIQUE (tenant_id, student_id, idempotency_key)"]
        assert scoped, constraints

        login(client, "teacher-khtn")
        question = create_question(client, key="rm13-idem-q")
        assignment = create_assignment(client, question["id"], key="rm13-idem-a")
        browser_question = create_question(client, key="rm13-idem-bq")
        browser_assignment = create_assignment(client, browser_question["id"], key="rm13-idem-ba")
        key = "rm13-shared-key"
        login(client, "student-stu-001")
        first_a = submit(client, assignment["id"], question["id"], ANSWER, key=key)
        assert first_a.status_code == 201, first_a.text
        replay_a = submit(client, assignment["id"], question["id"], ANSWER, key=key)
        assert replay_a.status_code == 200 and replay_a.json()["replayed"] is True, replay_a.text
        assert replay_a.json()["submission_id"] == first_a.json()["submission_id"]
        login(client, "student-stu-002")
        first_b = submit(client, assignment["id"], question["id"], ANSWER, key=key)
        assert first_b.status_code == 201, first_b.text
        assert first_b.json()["submission_id"] != first_a.json()["submission_id"]

        rows = _fetchall(dsn, "SELECT id,student_id,idempotency_key FROM student_submissions "
                              "WHERE tenant_id=%s AND assignment_id=%s", (TENANT, UUID(assignment["id"])))
        owners = {str(row["student_id"]) for row in rows}
        assert owners == {str(STUDENT_A), str(STUDENT_B)}, owners
        assert len(rows) == 2, rows
        intents = _fetchall(dsn, "SELECT submission_id FROM outbox_scoring_intents WHERE tenant_id=%s "
                                 "AND submission_id=ANY(%s)", (TENANT, [row["id"] for row in rows]))
        assert len(intents) == 2 and len({str(item["submission_id"]) for item in intents}) == 2, intents
        trace = {"first_a": first_a.json(), "replay_a": replay_a.json(), "first_b": first_b.json(),
                 "constraints": constraints, "rows": [dict(row) for row in rows], "intents": len(intents)}

        database = str(dsn).rsplit("/", 1)[1]
        with _serve(database) as origin:
            with Browser(origin) as browser:
                browser.open("/student_exam.html")
                browser.run("""async () => {
                  await page.waitForFunction(() => document.querySelectorAll('#account option').length > 1);
                  await page.evaluate(() => { document.querySelector('#account').value = 'student-stu-001'; });
                  await page.evaluate(() => document.getElementById('login-button').click());
                  await page.waitForSelector('#workspace:not([hidden])');
                  return true;
                }""")
                payload = json.dumps({"assignment": browser_assignment["id"], "question": browser_question["id"],
                                      "answer": ANSWER, "key": "rm13-browser-key"})
                submission_js = """async () => {
                  const input = %s;
                  return await page.evaluate(async (data) => {
                    const session = await (await fetch('/api/v1/session')).json();
                    const response = await fetch('/api/v1/assignments/' + data.assignment + '/submit', {
                      method: 'POST',
                      headers: {'Content-Type': 'application/json', 'X-CSRF-Token': session.csrf_token},
                      body: JSON.stringify({question_id: data.question, answer_text: data.answer,
                        idempotency_key: data.key, response_duration_seconds: 30})});
                    return {status: response.status, body: await response.json()};
                  }, input);
                }""" % payload
                browser_a = browser.run(submission_js)
                assert browser_a["status"] == 201, browser_a
                browser.run("""async () => {
                  await page.evaluate(() => { [...document.querySelectorAll('#identity button')]
                    .find(node => node.textContent === 'Đăng xuất').click(); });
                  await page.waitForSelector('#login:not([hidden])');
                  await page.waitForFunction(() => document.querySelectorAll('#account option').length > 1);
                  await page.evaluate(() => { document.querySelector('#account').value = 'student-stu-002'; });
                  await page.evaluate(() => document.getElementById('login-button').click());
                  await page.waitForSelector('#workspace:not([hidden])');
                  return true;
                }""")
                browser_b = browser.run(submission_js)
                assert browser_b["status"] == 201, browser_b
                assert browser_b["body"]["submission_id"] != browser_a["body"]["submission_id"], (browser_a, browser_b)
                _emit("api-trace__rm13_idempotency_migration.json", trace)
                _emit("db-readback__rm13_idempotency_migration.json",
                      {"constraints": constraints, "rows": [dict(row) for row in rows], "intents": intents})
                _emit("browser-trace__rm13_idempotency_migration.json",
                      {"browser_a": browser_a, "browser_b": browser_b, "same_key": key})
                _emit("network-log__rm13_idempotency_migration.json", browser.network())
                shot = browser.screenshot("rm13_idempotency_migration")
                assert shot is not None


def _explicit_snapshot():
    with _pg() as (client, app, dsn):
        question, assignment, submission_id, evaluation_id = _setup_scored_evaluation(client, app, key="rm13-explicit")
        approved = _approve(client, evaluation_id, "rm13-explicit-approve")
        assert approved["state"] == "TEACHER_APPROVED", approved
        with psycopg.connect(dsn) as connection:
            connection.execute("UPDATE questions SET concept_id=%s WHERE tenant_id=%s AND id=%s",
                               (OTHER_CONCEPT, TENANT, UUID(question["id"])))
            connection.commit()

        stored = _fetch_submission(dsn, submission_id)
        assert stored["question_snapshot"]["concept_id"] == CONCEPT, stored["question_snapshot"]
        actor = _principal(dsn, "teacher-khtn")
        with app.state.db.transaction(actor) as connection:
            pinned = agg.build_snapshot(connection, actor, CLASS_8A1, [CONCEPT], use_cache=False)
            moved = agg.build_snapshot(connection, actor, CLASS_8A1, [OTHER_CONCEPT], use_cache=False)
            evidence_rows = agg._evidence_rows(connection, TENANT, CLASS_8A1, [CONCEPT])
            export_rows = exports._eligible_feedback_rows(connection, actor, CLASS_8A1, UUID(assignment["id"]))
        assert pinned["per_concept"][0]["eligible_count"] == 1, pinned["per_concept"][0]
        assert pinned["per_concept"][0]["concept_binding"] == "PINNED", pinned["per_concept"][0]
        assert moved["per_concept"][0]["eligible_count"] == 0, moved["per_concept"][0]
        assert [str(row["id"]) for row in evidence_rows] == [str(evaluation_id)], evidence_rows
        assert [str(row["evaluation_id"]) for row in export_rows] == [str(evaluation_id)], export_rows
        mastery = _fetch(dsn, "SELECT concept_id,mastery_score,observed_attempts FROM student_mastery_states "
                              "WHERE tenant_id=%s AND student_id=%s AND concept_id=%s",
                         (TENANT, STUDENT_A, CONCEPT))
        assert mastery is not None, mastery
        assert mastery["concept_id"] == CONCEPT and mastery["observed_attempts"] == 1, mastery
        other_mastery = _fetch(dsn, "SELECT concept_id FROM student_mastery_states WHERE tenant_id=%s "
                                     "AND student_id=%s AND concept_id=%s", (TENANT, STUDENT_A, OTHER_CONCEPT))
        assert other_mastery is None, other_mastery
        live_only = _fetchall(dsn, "SELECT e.id FROM student_evaluations e "
                                   "JOIN student_submissions s ON s.tenant_id=e.tenant_id AND s.id=e.submission_id "
                                   "JOIN questions q ON q.tenant_id=s.tenant_id AND q.id=s.question_id "
                                   "WHERE e.tenant_id=%s AND q.concept_id=%s", (TENANT, CONCEPT))
        assert [str(row["id"]) for row in live_only] == [], live_only

        database = str(dsn).rsplit("/", 1)[1]
        with _serve(database) as origin:
            with Browser(origin) as browser:
                browser.open("/")
                browser.login_workspace()
                browser.install_network()
                fetched = _fetch_route(
                    browser, f"/api/v1/analytics/class/{CLASS_8A1}/aggregate-snapshot?concept_id={CONCEPT}")
                assert fetched["status"] == 200, fetched
                assert fetched["body"]["per_concept"][0]["eligible_count"] == 1, fetched["body"]
                assert fetched["body"]["per_concept"][0]["concept_binding"] == "PINNED", fetched["body"]
                _emit("api-trace__rm13_explicit_snapshot.json",
                      {"pinned": pinned, "moved": moved, "approved": approved})
                _emit("db-readback__rm13_explicit_snapshot.json",
                      {"snapshot": stored["question_snapshot"], "evidence": [dict(row) for row in evidence_rows],
                       "export": [dict(row) for row in export_rows], "live_only": live_only})
                _emit("browser-trace__rm13_explicit_snapshot.json",
                      {"snapshot_route": fetched, "concept": CONCEPT, "other_concept": OTHER_CONCEPT})
                _emit("network-log__rm13_explicit_snapshot.json", browser.network())
                shot = browser.screenshot("rm13_explicit_snapshot")
                assert shot is not None


def _legacy_empty():
    with _pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        question = create_question(client, body=question_body(concept_id=CONCEPT), key="rm13-legacy-q")
        assignment = create_assignment(client, question["id"], key="rm13-legacy-a")
        rubric_id = _fetch(dsn, "SELECT id FROM question_rubrics WHERE tenant_id=%s AND question_id=%s "
                                "ORDER BY version DESC LIMIT 1", (TENANT, UUID(question["id"])))["id"]
        submission_id, evaluation_id = fixture_id("rm13-legacy-sub"), fixture_id("rm13-legacy-eval")
        with psycopg.connect(dsn) as connection:
            connection.execute(
                """INSERT INTO student_submissions(tenant_id,id,assignment_id,student_id,question_id,rubric_id,
                     answer_text,question_snapshot,rubric_snapshot,idempotency_key,status)
                   VALUES(%s,%s,%s,%s,%s,%s,'ok',%s,%s,%s,'SCORED')""",
                (TENANT, submission_id, assignment["id"], STUDENT_B, question["id"], rubric_id,
                 Jsonb({}), Jsonb({}), "rm13-legacy"))
            connection.execute(
                """INSERT INTO student_evaluations(tenant_id,id,submission_id,total_score,max_score,criteria_scores,
                     feedback_text,confidence_score,state,reviewed_by,reviewed_at)
                   VALUES(%s,%s,%s,8,10,%s,'ok',0.9,'TEACHER_APPROVED',%s,now()-interval '1 hour')""",
                (TENANT, evaluation_id, submission_id, Jsonb([]), _principal(dsn, "teacher-khtn").user_id))
            connection.commit()

        actor = _principal(dsn, "teacher-khtn")
        with app.state.db.transaction(actor) as connection:
            snapshot = agg.build_snapshot(connection, actor, CLASS_8A1, [CONCEPT], use_cache=False)
            mastery = knowledge_diagnostics.recompute_mastery(connection, TENANT, STUDENT_B, CONCEPT)
        item = snapshot["per_concept"][0]
        assert item["eligible_count"] == 1, item
        assert item["concept_binding"] == "LEGACY_UNBOUND", item
        assert item["legacy_unbound_count"] == 1 and item["pinned_count"] == 0, item
        assert CONCEPT in snapshot["legacy_unbound_concepts"], snapshot["legacy_unbound_concepts"]
        assert mastery["observed_attempts"] == 0, mastery
        assert mastery["mastery_score"] is None, mastery

        database = str(dsn).rsplit("/", 1)[1]
        with _serve(database) as origin:
            with Browser(origin) as browser:
                browser.open("/")
                browser.login_workspace()
                browser.install_network()
                fetched = _fetch_route(
                    browser, f"/api/v1/analytics/class/{CLASS_8A1}/aggregate-snapshot?concept_id={CONCEPT}")
                assert fetched["status"] == 200, fetched
                assert fetched["body"]["per_concept"][0]["concept_binding"] == "LEGACY_UNBOUND", fetched["body"]
                _emit("api-trace__rm13_legacy_empty.json", {"snapshot": snapshot, "mastery": mastery})
                _emit("db-readback__rm13_legacy_empty.json",
                      {"submission": _fetch_submission(dsn, str(submission_id)),
                       "legacy_unbound_concepts": snapshot["legacy_unbound_concepts"]})
                _emit("browser-trace__rm13_legacy_empty.json", {"snapshot_route": fetched})
                _emit("network-log__rm13_legacy_empty.json", browser.network())
                shot = browser.screenshot("rm13_legacy_empty")
                assert shot is not None


def _divergent_consumers():
    with _pg() as (client, app, dsn):
        question, assignment, submission_id, evaluation_id = _setup_scored_evaluation(client, app, key="rm13-divergent")
        approved = _approve(client, evaluation_id, "rm13-divergent-approve")
        assert approved["state"] == "TEACHER_APPROVED", approved
        actor = _principal(dsn, "teacher-khtn")
        with app.state.db.transaction(actor) as connection:
            snapshot = agg.build_snapshot(connection, actor, CLASS_8A1, [CONCEPT], use_cache=False)
            rows = agg._evidence_rows(connection, TENANT, CLASS_8A1, [CONCEPT])
            helper = agg.aggregate_evidence(rows, snapshot["per_concept"][0]["enrolled_count"], [CONCEPT],
                                            datetime.fromisoformat(snapshot["as_of"]))
            export_rows = exports._eligible_feedback_rows(connection, actor, CLASS_8A1, UUID(assignment["id"]))
            knowledge_diagnostics.recompute_mastery(connection, TENANT, STUDENT_A, CONCEPT)
        mastery = _fetch(dsn, "SELECT observed_attempts,successful_attempts FROM student_mastery_states "
                              "WHERE tenant_id=%s AND student_id=%s AND concept_id=%s", (TENANT, STUDENT_A, CONCEPT))
        sql_ids = {str(row["id"]) for row in rows}
        export_ids = {str(row["evaluation_id"]) for row in export_rows}
        assert sql_ids == export_ids == {str(evaluation_id)}, (sql_ids, export_ids)
        assert helper["eligible_count"] == 1 and snapshot["per_concept"][0]["eligible_count"] == 1, (helper, snapshot)
        assert mastery["observed_attempts"] == 1, mastery
        ticks = {(str(row["id"]), str(row["total_score"]), str(row["max_score"])) for row in rows}
        export_ticks = {(str(row["evaluation_id"]), str(row["total_score"]), str(row["max_score"]))
                        for row in export_rows}
        assert ticks == export_ticks, (ticks, export_ticks)
        watermark = snapshot["evidence_watermark"]
        recomputed = agg.digest([{
            "id": str(row["id"]), "state": row["state"], "semantic_state": row["semantic_state"],
            "reviewed_at": row["reviewed_at"].isoformat() if row["reviewed_at"] else None,
            "concept_id": row["concept_id"], "snapshot_concept_id": row["snapshot_concept_id"],
            "live_concept_id": row["live_concept_id"],
            "total_score": str(row["total_score"]), "max_score": str(row["max_score"]),
            "scoring_source": row["scoring_source"], "human_regraded": row["human_regraded"],
        } for row in rows])
        assert recomputed == watermark, (recomputed, watermark)
        divergent = _fetchall(dsn, "SELECT e.id FROM student_evaluations e "
                                   "JOIN student_submissions s ON s.tenant_id=e.tenant_id AND s.id=e.submission_id "
                                   "WHERE e.tenant_id=%s AND e.state='PENDING_REVIEW'", (TENANT,))
        assert {str(row["id"]) for row in divergent} != sql_ids, divergent

        database = str(dsn).rsplit("/", 1)[1]
        with _serve(database) as origin:
            with Browser(origin) as browser:
                browser.open("/")
                browser.login_workspace()
                browser.install_network()
                fetched = _fetch_route(
                    browser, f"/api/v1/analytics/class/{CLASS_8A1}/aggregate-snapshot?concept_id={CONCEPT}")
                assert fetched["status"] == 200, fetched
                assert fetched["body"]["evidence_watermark"] == watermark, fetched["body"]
                _emit("api-trace__rm13_divergent_consumers.json",
                      {"snapshot": snapshot, "helper": helper, "mastery": mastery,
                       "export_ids": sorted(export_ids), "sql_ids": sorted(sql_ids), "divergent": divergent})
                _emit("db-readback__rm13_divergent_consumers.json",
                      {"ticks": sorted(ticks), "export_ticks": sorted(export_ticks), "watermark": watermark,
                       "recomputed": recomputed})
                _emit("browser-trace__rm13_divergent_consumers.json", {"snapshot_route": fetched})
                _emit("network-log__rm13_divergent_consumers.json", browser.network())
                shot = browser.screenshot("rm13_divergent_consumers")
                assert shot is not None


CASES: dict[str, Callable[[], None]] = {
    "idempotency_migration": _idempotency_migration,
    "explicit_snapshot": _explicit_snapshot,
    "legacy_empty": _legacy_empty,
    "divergent_consumers": _divergent_consumers,
}

CONTROLS: dict[str, dict] = {
    "RM13.idempotency_migration": {"executed": True, "rejected_reason": "TENANT_ONLY_IDEMPOTENCY",
                                    "nearest_passed": True},
    "RM13.explicit_snapshot": {"executed": True, "rejected_reason": "LIVE_RECATEGORIZATION",
                               "nearest_passed": True},
    "RM13.legacy_empty": {"executed": True, "rejected_reason": "FALSE_PINNED_HISTORY", "nearest_passed": True},
    "RM13.divergent_consumers": {"executed": True, "rejected_reason": "DIVERGENT_ADMISSION",
                                 "nearest_passed": True},
}
