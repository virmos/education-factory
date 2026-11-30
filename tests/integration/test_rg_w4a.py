import base64
import json
import random
from uuid import UUID, uuid4

import psycopg
from psycopg.rows import dict_row

from scripts.seed_mvc import fixture_id
from khtn.domain import canonical_replay, evidence_events
from khtn.domain.scope import Principal
from tests.integration._assessment import TENANT, create_assignment, create_question, score_now, submit
from tests.integration.conftest import login

CONCEPT = "KHTN8.CHEM.MASS_CONSERVATION"
STUDENT = fixture_id("stu-001")


def _criteria(total):
    first = min(5.0, total)
    return [{"criterion_id": "crit_law", "awarded_points": first},
            {"criterion_id": "crit_apply", "awarded_points": total - first}]


def _question_and_submission(app, client, key, answer):
    login(client, "teacher-khtn")
    question = create_question(client, key=f"{key}-q")
    assignment = create_assignment(client, question["id"], key=f"{key}-a")
    login(client, "student-stu-001")
    receipt = submit(client, assignment["id"], question["id"], answer, key=key)
    assert receipt.status_code == 201, receipt.text
    submission_id = receipt.json()["id"]
    assert score_now(app)["state"] == "SCORED"
    login(client, "teacher-khtn")
    evaluation_id = client.get(f"/api/v1/submissions/{submission_id}").json()["evaluation"]["id"]
    return evaluation_id, submission_id


def _score_only(app, client, key):
    return _question_and_submission(app, client, key, f"Bài làm {key} nêu định luật bảo toàn khối lượng.")[0]


def _confirm(app, client, key, total, answer=None):
    evaluation_id, submission_id = _question_and_submission(
        app, client, key, answer or f"Bài làm {key} nêu định luật bảo toàn khối lượng.")
    response = client.post(f"/api/v1/evaluations/{evaluation_id}/override",
                           json={"override_total_score": total, "criteria_overrides": _criteria(total),
                                 "reason": "Chốt điểm kiểm chứng độc lập"},
                           headers={"Idempotency-Key": f"{key}-ovr"})
    assert response.status_code == 200, response.text
    return evaluation_id, submission_id, response.json()


def _correct(client, evaluation_id, total, expected_revision, key):
    return client.post(f"/api/v1/evaluations/{evaluation_id}/correct",
                       json={"expected_evidence_revision": expected_revision,
                             "override_total_score": total, "criteria_overrides": _criteria(total),
                             "reason": "Đối chiếu bản gốc và sửa lại điểm"},
                       headers={"Idempotency-Key": key})


def _retract(client, evaluation_id, expected_revision, key, reason_code="REVIEW_ERROR", reason="Phát hiện lỗi chấm"):
    return client.post(f"/api/v1/evaluations/{evaluation_id}/retract",
                       json={"expected_evidence_revision": expected_revision, "reason_code": reason_code,
                             "reason": reason},
                       headers={"Idempotency-Key": key})


def _lineage(client, evaluation_id, **params):
    return client.get(f"/api/v1/evaluations/{evaluation_id}/lineage", params=params)


def _events(dsn):
    with psycopg.connect(dsn, row_factory=dict_row) as c:
        return c.execute("SELECT * FROM evaluation_evidence_events WHERE student_id=%s AND concept_id=%s "
                         "ORDER BY sequence,id", (STUDENT, CONCEPT)).fetchall()


def _mastery(dsn):
    with psycopg.connect(dsn, row_factory=dict_row) as c:
        return c.execute("SELECT * FROM student_mastery_states WHERE student_id=%s AND concept_id=%s",
                         (STUDENT, CONCEPT)).fetchone()


def _projection(dsn):
    with psycopg.connect(dsn, row_factory=dict_row) as c:
        return c.execute("SELECT * FROM trusted_mastery_projections WHERE student_id=%s AND concept_id=%s",
                         (STUDENT, CONCEPT)).fetchone()


def _assert_matches_production(dsn, events):
    oracle = canonical_replay.replay(events)
    mastery = _mastery(dsn)
    assert oracle["mastery_score"] == str(mastery["mastery_score"])
    assert oracle["evidence_band"] == mastery["evidence_band"]
    assert oracle["observed_attempts"] == mastery["observed_attempts"]
    assert oracle["successful_attempts"] == mastery["successful_attempts"]
    return oracle


def test_canonical_lineage(pg_app):
    client, app, dsn = pg_app
    observations = []
    for index, total in enumerate([1, 10, 10, 10, 10, 10]):
        key = f"w4a-canon-{index}"
        evaluation_id, submission_id, receipt = _confirm(
            app, client, key, total, answer=f"Bài làm kiểm chứng số {index} về bảo toàn khối lượng.")
        observations.append({"evaluation_id": evaluation_id, "submission_id": submission_id, "total": total,
                             "revision": receipt["evidence_revision"]})

    events = _events(dsn)
    assert len(events) == 6
    oracle = _assert_matches_production(dsn, events)
    assert oracle["observed_attempts"] == 6

    duplicated = canonical_replay.replay(list(events) + list(events))
    assert duplicated["projection_sha256"] == oracle["projection_sha256"]

    shuffled = list(events)
    random.Random(11).shuffle(shuffled)
    assert canonical_replay.replay(shuffled)["projection_sha256"] == oracle["projection_sha256"]

    projection_row = _projection(dsn)
    assert projection_row["state"] == "CURRENT"
    assert projection_row["projection_sha256"] == oracle["projection_sha256"]
    assert projection_row["applied_watermark"] == projection_row["target_watermark"]

    second_newest = observations[-2]
    corrected = _correct(client, second_newest["evaluation_id"], 6, second_newest["revision"], "w4a-correct-1")
    assert corrected.status_code == 200, corrected.text
    events = _events(dsn)
    second_events = [row for row in events if str(row["evaluation_id"]) == second_newest["evaluation_id"]]
    assert [row["kind"] for row in second_events] == ["CONFIRMED", "CORRECTED"]
    assert str(second_events[-1]["supersedes_event_id"]) == str(second_events[0]["id"])
    _assert_matches_production(dsn, events)

    before_retract = canonical_replay.replay(_events(dsn))
    newest = observations[-1]
    retracted = _retract(client, newest["evaluation_id"], newest["revision"], "w4a-retract-1")
    assert retracted.status_code == 202, retracted.text
    payload = retracted.json()
    assert payload["schema_version"] == "evidence-mutation-v1"
    assert payload["projection_state"] == "PENDING"
    assert payload["evidence_revision"] == newest["revision"] + 1

    pending_lineage = _lineage(client, newest["evaluation_id"]).json()
    assert pending_lineage["projection"]["state"] == "PENDING"
    assert pending_lineage["projection"]["applied_watermark"] < pending_lineage["projection"]["target_watermark"]

    processed = evidence_events.run_projections(app.state.db, TENANT)
    assert processed

    events = _events(dsn)
    oracle_after = _assert_matches_production(dsn, events)
    newest_events = [row for row in events if str(row["evaluation_id"]) == newest["evaluation_id"]]
    assert newest_events[-1]["kind"] == "RETRACTED"
    assert len(oracle_after["eligible_event_ids"]) == 5
    retracted_observation = newest_events[0]
    naive = canonical_replay.naive_counter_decrement(before_retract, retracted_observation)
    assert naive["mastery_score"] == before_retract["mastery_score"]
    assert naive["mastery_score"] != oracle_after["mastery_score"]

    lineage = _lineage(client, newest["evaluation_id"], limit=1).json()
    assert lineage["schema_version"] == "evidence-lineage-v1"
    assert lineage["evaluation_id"] == newest["evaluation_id"]
    assert lineage["answer_revision"] == str(newest["submission_id"])
    assert lineage["current_evidence_revision"] == newest["revision"] + 1
    assert lineage["snapshot_watermark"] > 0
    assert len(lineage["events"]) == 1
    assert lineage["next_cursor"]
    assert "reviewer_audit" in lineage
    assert lineage["events"][0]["kind"] == "CONFIRMED"
    second_page = _lineage(client, newest["evaluation_id"], limit=1, cursor=lineage["next_cursor"]).json()
    assert [event["kind"] for event in second_page["events"]] == ["RETRACTED"]
    assert second_page["next_cursor"] is None

    projection = lineage["projection"]
    assert projection["state"] == "CURRENT"
    assert projection["applied_watermark"] == projection["target_watermark"]
    assert projection["projection_version"] == "trusted-v2"
    assert projection["projection_sha256"] == oracle_after["projection_sha256"]

    with psycopg.connect(dsn, row_factory=dict_row) as c, c.transaction():
        watermark = c.execute("SELECT COALESCE(MAX(sequence),0) AS watermark FROM evaluation_evidence_events "
                              "WHERE student_id=%s AND concept_id=%s", (STUDENT, CONCEPT)).fetchone()["watermark"]
        c.execute("DELETE FROM trusted_mastery_projections WHERE student_id=%s AND concept_id=%s",
                  (STUDENT, CONCEPT))
        c.execute("""INSERT INTO evaluation_projection_outbox(tenant_id,id,evaluation_id,submission_id,student_id,
             concept_id,target_watermark,input_watermark,status,next_retry_at)
           VALUES(%s,%s,%s,%s,%s,%s,%s,%s,'PENDING',now())""",
                  (TENANT, uuid4(), newest["evaluation_id"], newest["submission_id"], STUDENT, CONCEPT,
                   watermark, watermark))
    rebuilt = evidence_events.run_projection_once(app.state.db, TENANT)
    assert rebuilt["state"] == "CURRENT"
    assert rebuilt["projection_sha256"] == oracle_after["projection_sha256"]


def test_retract_http_contract(pg_app):
    client, app, dsn = pg_app
    evaluation_id, submission_id, receipt = _confirm(app, client, "w4a-http", 8)
    revision = receipt["evidence_revision"]

    first = _retract(client, evaluation_id, revision, "w4a-idem")
    assert first.status_code == 202, first.text
    replay = _retract(client, evaluation_id, revision, "w4a-idem")
    assert replay.status_code == 202
    assert replay.json() == first.json()

    conflict = client.post(f"/api/v1/evaluations/{evaluation_id}/retract",
                           json={"expected_evidence_revision": revision, "reason_code": "ANSWER_REVISION",
                                 "reason": "Nội dung khác"},
                           headers={"Idempotency-Key": "w4a-idem"})
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"

    stale_id, _, stale_receipt = _confirm(app, client, "w4a-http-stale", 9)
    stale = _retract(client, stale_id, stale_receipt["evidence_revision"] + 5, "w4a-stale")
    assert stale.status_code == 409, stale.text
    assert stale.json()["error"]["code"] == "EVIDENCE_REVISION_STALE"

    scored_id = _score_only(app, client, "w4a-http-pending")
    illegal = _retract(client, scored_id, 1, "w4a-illegal")
    assert illegal.status_code == 422, illegal.text
    assert illegal.json()["error"]["code"] == "EVIDENCE_STATE_INVALID"

    double = _retract(client, evaluation_id, revision + 1, "w4a-double")
    assert double.status_code == 422, double.text
    assert double.json()["error"]["code"] == "EVIDENCE_STATE_INVALID"

    login(client, "student-stu-001")
    forbidden = _retract(client, evaluation_id, revision, "w4a-student")
    assert forbidden.status_code == 403, forbidden.text

    login(client, "teacher-khtn")
    assert _lineage(client, str(uuid4())).status_code == 404
    assert _lineage(client, evaluation_id, cursor="not-a-cursor").status_code == 422
    long_reason = client.post(f"/api/v1/evaluations/{stale_id}/retract",
                              json={"expected_evidence_revision": stale_receipt["evidence_revision"],
                                    "reason_code": "REVIEW_ERROR", "reason": "x" * 1001},
                              headers={"Idempotency-Key": "w4a-long"})
    assert long_reason.status_code == 422

    valid = _lineage(client, evaluation_id).json()
    tampered = dict(valid["projection"])
    assert tampered
    forged = base64.urlsafe_b64encode(json.dumps(
        {"evaluation_id": str(uuid4()), "snapshot_watermark": valid["snapshot_watermark"], "sequence": 1,
         "event_id": str(valid["events"][0]["event_id"])}).encode()).decode()
    assert _lineage(client, evaluation_id, cursor=forged).status_code == 422


def test_lineage_access_and_student_privacy(pg_app):
    client, app, dsn = pg_app
    evaluation_id, _, _ = _confirm(app, client, "w4a-privacy", 10)
    login(client, "student-stu-001")
    own = _lineage(client, evaluation_id)
    assert own.status_code == 200, own.text
    assert "reviewer_audit" not in own.json()
    assert own.json()["events"][0]["kind"] == "CONFIRMED"

    login(client, "teacher-khtn")
    other = create_question(client, key="w4a-privacy-other-q")
    assignment = create_assignment(client, other["id"], key="w4a-privacy-other-a")
    login(client, "student-stu-002")
    receipt = submit(client, assignment["id"], other["id"], "Bài làm của học sinh khác về bảo toàn khối lượng.",
                     key="w4a-privacy-other")
    assert receipt.status_code == 201, receipt.text
    other_submission = receipt.json()["id"]
    assert score_now(app)["state"] == "SCORED"
    login(client, "teacher-khtn")
    other_evaluation = client.get(f"/api/v1/submissions/{other_submission}").json()["evaluation"]["id"]

    login(client, "student-stu-001")
    assert _lineage(client, other_evaluation).status_code == 403
    login(client, "unassigned")
    assert _lineage(client, evaluation_id).status_code == 403


def test_stale_projection_requeues(pg_app):
    client, app, dsn = pg_app
    evaluation_id, _, _ = _confirm(app, client, "w4a-stale-proj", 10)
    with psycopg.connect(dsn, row_factory=dict_row) as c:
        outbox = c.execute("SELECT * FROM evaluation_projection_outbox ORDER BY created_at DESC LIMIT 1").fetchone()
    stale = {"tenant_id": TENANT, "id": outbox["id"], "student_id": outbox["student_id"],
             "concept_id": outbox["concept_id"], "input_watermark": 0, "target_watermark": 0}
    principal = Principal(TENANT, UUID(int=0), UUID(int=0), "", "", "worker")
    with app.state.db.transaction(principal) as c:
        result = evidence_events.publish_projection(c, stale)
    assert result["state"] == "REQUEUED"
    with psycopg.connect(dsn, row_factory=dict_row) as c:
        row = c.execute("SELECT status FROM evaluation_projection_outbox WHERE id=%s", (outbox["id"],)).fetchone()
    assert row["status"] == "PENDING"
