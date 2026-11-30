from __future__ import annotations

import contextlib
from collections.abc import Callable
from uuid import UUID

import psycopg
from psycopg.rows import dict_row

from khtn.domain import evidence_events
from khtn.domain.scope import Principal
from scripts.seed_mvc import fixture_id
from tests.integration import conftest
from tests.integration._assessment import TENANT, create_assignment, create_question, score_now, submit
from tests.integration.conftest import login

REASON = "Đối chiếu bài gốc, nhập nhầm điểm"
ANSWER = "Khối lượng bảo toàn trong bình kín."
STUDENT_A = fixture_id("stu-001")
STUDENT_B = fixture_id("stu-002")
STUDENT_C = fixture_id("stu-003")


@contextlib.contextmanager
def _pg():
    generator = conftest.pg_app.__wrapped__()
    value = next(generator)
    try:
        yield value
    finally:
        with contextlib.suppress(StopIteration):
            next(generator)


def _fetch(dsn, sql, params=()):
    with psycopg.connect(dsn, row_factory=dict_row) as connection:
        return connection.execute(sql, params).fetchone()


def _fetchall(dsn, sql, params=()):
    with psycopg.connect(dsn, row_factory=dict_row) as connection:
        return connection.execute(sql, params).fetchall()


def _submission(client, app, subject, key, answer=ANSWER):
    login(client, "teacher-khtn")
    question = create_question(client, key=key + "-q")
    assignment = create_assignment(client, question["id"], key=key + "-a")
    login(client, subject)
    receipt = submit(client, assignment["id"], question["id"], answer, key=key)
    assert receipt.status_code == 201, receipt.text
    submission_id = receipt.json()["submission_id"]
    assert score_now(app)["state"] == "SCORED"
    login(client, "teacher-khtn")
    evaluation_id = client.get(f"/api/v1/submissions/{submission_id}").json()["evaluation"]["id"]
    return evaluation_id, submission_id


def _approve(client, evaluation_id, key):
    response = client.post(f"/api/v1/evaluations/{evaluation_id}/approve", json={},
                           headers={"Idempotency-Key": key})
    assert response.status_code == 200, response.text
    return response.json()


def _correct(client, evaluation_id, revision, key, total=7.5):
    return client.post(f"/api/v1/evaluations/{evaluation_id}/correct",
                       json={"override_total_score": total, "criteria_overrides": [
                           {"criterion_id": "crit_law", "awarded_points": min(5, total)},
                           {"criterion_id": "crit_apply", "awarded_points": max(0, total - 5)}],
                             "reason": REASON, "expected_evidence_revision": revision},
                       headers={"Idempotency-Key": key})


def _retract(client, evaluation_id, revision, key):
    return client.post(f"/api/v1/evaluations/{evaluation_id}/retract",
                       json={"expected_evidence_revision": revision,
                             "reason_code": "REVIEW_ERROR", "reason": "Thu hồi do chấm nhầm"},
                       headers={"Idempotency-Key": key})


def _events(dsn, evaluation_id):
    return _fetchall(
        dsn,
        "SELECT * FROM evaluation_evidence_events WHERE tenant_id=%s AND evaluation_id=%s ORDER BY sequence",
        (TENANT, UUID(evaluation_id)))


def _projection(dsn, student_id):
    return _fetch(dsn, "SELECT * FROM trusted_mastery_projections WHERE tenant_id=%s AND student_id=%s",
                  (TENANT, student_id))


def _mastery(dsn, student_id):
    return _fetch(dsn, "SELECT * FROM student_mastery_states WHERE tenant_id=%s AND student_id=%s",
                  (TENANT, student_id))


def _teacher_principal(dsn):
    user_id = _fetch(dsn, "SELECT id FROM users WHERE tenant_id=%s AND role='teacher' LIMIT 1", (TENANT,))["id"]
    return Principal(TENANT, user_id, UUID(int=0), "", "", "teacher")


def _correction():
    with _pg() as (client, app, dsn):
        evaluation_a, _ = _submission(client, app, "student-stu-001", "cm14-correct-a")
        evaluation_b, _ = _submission(client, app, "student-stu-002", "cm14-correct-b")
        _approve(client, evaluation_a, "cm14-correct-approve-a")
        _approve(client, evaluation_b, "cm14-correct-approve-b")
        control_before = _projection(dsn, STUDENT_B)
        base = _events(dsn, evaluation_a)
        assert len(base) == 1 and base[0]["kind"] == "CONFIRMED"

        stale = _correct(client, evaluation_a, 2, "cm14-correct-stale")
        assert stale.status_code == 409, stale.text
        assert stale.json()["error"]["code"] == "EVIDENCE_REVISION_STALE"
        assert len(_events(dsn, evaluation_a)) == 1

        response = _correct(client, evaluation_a, 1, "cm14-correct-valid")
        assert response.status_code == 200, response.text
        receipt = response.json()
        assert receipt["evidence_revision"] == 2
        events = _events(dsn, evaluation_a)
        assert len(events) == 2
        assert events[0]["id"] == base[0]["id"]
        assert events[0]["kind"] == "CONFIRMED"
        assert events[1]["kind"] == "CORRECTED"
        assert events[1]["supersedes_event_id"] == events[0]["id"]
        assert events[1]["evidence_revision"] == 2

        replay = _correct(client, evaluation_a, 1, "cm14-correct-valid")
        assert replay.json() == receipt
        assert len(_events(dsn, evaluation_a)) == 2
        assert _projection(dsn, STUDENT_B) == control_before


def _retraction():
    with _pg() as (client, app, dsn):
        evaluation_a, _ = _submission(client, app, "student-stu-001", "cm14-retract-a")
        evaluation_b, _ = _submission(client, app, "student-stu-002", "cm14-retract-b")
        _approve(client, evaluation_a, "cm14-retract-approve-a")
        _approve(client, evaluation_b, "cm14-retract-approve-b")
        control_before = _projection(dsn, STUDENT_B)
        assert _mastery(dsn, STUDENT_A)["mastery_score"] is not None

        response = _retract(client, evaluation_a, 1, "cm14-retract-valid")
        assert response.status_code == 202, response.text
        assert _fetch(dsn, "SELECT state FROM student_evaluations WHERE tenant_id=%s AND id=%s",
                      (TENANT, UUID(evaluation_a)))["state"] == "RETRACTED"
        evidence_events.run_projections(app.state.db, TENANT)

        mastery = _mastery(dsn, STUDENT_A)
        assert mastery["mastery_score"] is None and mastery["evidence_band"] == "UNKNOWN"
        projection = _projection(dsn, STUDENT_A)
        assert projection["eligible_event_ids"] == []

        events = _events(dsn, evaluation_a)
        assert [event["kind"] for event in events] == ["CONFIRMED", "RETRACTED"]
        assert events[0]["evidence_revision"] == 1
        assert projection["target_watermark"] == events[1]["sequence"]

        repeated = _retract(client, evaluation_a, 1, "cm14-retract-again")
        assert repeated.status_code == 422, repeated.text
        assert repeated.json()["error"]["code"] == "EVIDENCE_STATE_INVALID"
        assert len(_events(dsn, evaluation_a)) == 2
        assert _projection(dsn, STUDENT_B) == control_before


def _stale_revision():
    with _pg() as (client, app, dsn):
        evaluation, _ = _submission(client, app, "student-stu-001", "cm14-stale")
        _approve(client, evaluation, "cm14-stale-approve")

        correction = _correct(client, evaluation, 5, "cm14-stale-correct")
        assert correction.status_code == 409, correction.text
        assert correction.json()["error"]["code"] == "EVIDENCE_REVISION_STALE"

        retraction = _retract(client, evaluation, 5, "cm14-stale-retract")
        assert retraction.status_code == 409, retraction.text
        assert retraction.json()["error"]["code"] == "EVIDENCE_REVISION_STALE"

        assert len(_events(dsn, evaluation)) == 1
        assert _fetch(dsn, "SELECT total_score FROM student_evaluations WHERE tenant_id=%s AND id=%s",
                      (TENANT, UUID(evaluation)))["total_score"] == 5

        accepted = _correct(client, evaluation, 1, "cm14-stale-accepted")
        assert accepted.status_code == 200, accepted.text
        assert accepted.json()["evidence_revision"] == 2


def _projection_crash():
    with _pg() as (client, app, dsn):
        evaluation, submission = _submission(client, app, "student-stu-001", "cm14-crash")
        _approve(client, evaluation, "cm14-crash-approve")
        actor = _teacher_principal(dsn)
        with app.state.db.transaction(actor) as connection:
            row = connection.execute("SELECT * FROM student_evaluations WHERE tenant_id=%s AND id=%s",
                                     (TENANT, UUID(evaluation))).fetchone()
            submission_row = connection.execute("SELECT * FROM student_submissions WHERE tenant_id=%s AND id=%s",
                                                (TENANT, UUID(submission))).fetchone()
            receipt = evidence_events.append_authority(connection, actor, row, submission_row,
                                                       kind="CORRECTED", expected_revision=1,
                                                       payload={"probe": "projection_crash"}, publish=False)
        assert receipt["projection_state"] == "PENDING"
        with app.state.db.transaction(actor) as connection:
            claimed = evidence_events._claim_projection(connection, TENANT)
        assert claimed is not None and claimed["status"] == "PROCESSING"
        with psycopg.connect(dsn) as connection:
            connection.execute("UPDATE evaluation_projection_outbox SET lease_until=now()-interval '1 second' "
                               "WHERE tenant_id=%s", (TENANT,))

        results = evidence_events.run_projections(app.state.db, TENANT)
        assert len(results) == 1 and results[0]["state"] == "CURRENT"
        projection = _projection(dsn, STUDENT_A)
        assert projection["applied_watermark"] == projection["target_watermark"] == 2
        eligible = projection["eligible_event_ids"]
        assert len(eligible) == len(set(eligible)) == 1
        assert evidence_events.run_projections(app.state.db, TENANT) == []
        assert _projection(dsn, STUDENT_A)["projection_sha256"] == projection["projection_sha256"]


def _legacy_receipt():
    with _pg() as (client, app, dsn):
        legacy_id, _ = _submission(client, app, "student-stu-003", "cm14-legacy")
        with psycopg.connect(dsn) as connection:
            connection.execute("UPDATE student_evaluations SET state='TEACHER_APPROVED' "
                               "WHERE tenant_id=%s AND id=%s", (TENANT, UUID(legacy_id)))
        login(client, "teacher-khtn")
        response = client.get(f"/api/v1/evaluations/{legacy_id}/lineage")
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["execution_lineage"] == "LEGACY_UNBOUND"
        assert body["events"] == []
        assert body["current_evidence_revision"] == 0
        assert _fetch(dsn, "SELECT count(*) AS count FROM evaluation_evidence_events WHERE tenant_id=%s "
                           "AND evaluation_id=%s", (TENANT, UUID(legacy_id)))["count"] == 0

        control, _ = _submission(client, app, "student-stu-001", "cm14-legacy-control")
        _approve(client, control, "cm14-legacy-approve")
        bound = client.get(f"/api/v1/evaluations/{control}/lineage")
        assert bound.status_code == 200, bound.text
        assert bound.json()["execution_lineage"] == "BOUND"
        assert len(bound.json()["events"]) == 1


CASES: dict[str, Callable[[], None]] = {
    "correction": _correction,
    "retraction": _retraction,
    "stale_revision": _stale_revision,
    "projection_crash": _projection_crash,
    "legacy_receipt": _legacy_receipt,
}
