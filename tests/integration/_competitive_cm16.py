from __future__ import annotations

import contextlib
import copy
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID, uuid4

import psycopg
from psycopg.types.json import Jsonb

from khtn.domain import aggregate_snapshot as agg
from khtn.domain.scope import Principal
from scripts.seed_mvc import fixture_id
from tests.integration import conftest
from tests.integration._assessment import CLASS_8A1, TENANT

TEACHER = fixture_id("school-demo:teacher-khtn")
CONCEPT = "KHTN8.CHEM.MASS_CONSERVATION"
OTHER_CONCEPT = "KHTN8.CHEM.MOLE_CONCEPT"
NOW = datetime(2026, 9, 1, 12, 0, tzinfo=timezone.utc)


@contextlib.contextmanager
def _pg():
    generator = conftest.pg_app.__wrapped__()
    value = next(generator)
    try:
        yield value
    finally:
        with contextlib.suppress(StopIteration):
            next(generator)


def _principal(tenant, user):
    return Principal(tenant, user, UUID(int=0), "", "", "teacher")


def _row(evaluation_id, student_id, *, state="TEACHER_APPROVED", score=50, concept="A",
         semantic_state="OK", reviewed_at=None, submitted_at=None):
    stamp = reviewed_at if reviewed_at is not None else NOW - timedelta(days=1)
    return {"id": evaluation_id, "state": state, "semantic_state": semantic_state, "reviewed_at": stamp,
            "max_score": 100, "total_score": score, "student_id": student_id,
            "submitted_at": submitted_at if submitted_at is not None else stamp, "concept_id": concept}


def _approved_cohort(concept="A", size=8):
    return [_row(f"eval-{concept}-{index}", f"student-{index}", score=50 + index * 5, concept=concept,
                 reviewed_at=NOW - timedelta(days=index + 1)) for index in range(size)]


def _approved_only():
    pending = _row("eval-pending", "student-pending", state="PENDING_REVIEW", score=100)
    rows = _approved_cohort() + [pending]
    result = agg.aggregate_evidence(rows, 10, ["A"], NOW)
    snapshot = result["per_concept"][0]
    assert snapshot["eligible_count"] == 8
    assert "PROJECTION_PENDING" in result["reason_codes"]
    approved = [row for row in rows if row["state"] == "TEACHER_APPROVED"]
    statistics = agg._statistics(approved)
    assert statistics["grading_derived_count"] == 8
    with_pending = agg._statistics(rows)
    assert with_pending["grading_derived_count"] == 9
    assert statistics["mean_score_ratio"] != with_pending["mean_score_ratio"]
    control_rows = _approved_cohort() + [_row("eval-pending", "student-pending", score=100,
                                              reviewed_at=NOW - timedelta(days=1))]
    control = agg.aggregate_evidence(control_rows, 10, ["A"], NOW)
    assert control["per_concept"][0]["eligible_count"] == 9


def _history():
    rows = _approved_cohort() + [_row("eval-pending", "student-pending", state="PENDING_REVIEW")]
    before = agg.aggregate_evidence(rows, 10, ["A"], NOW)
    pinned = copy.deepcopy(before)
    corrected = agg.apply_correction(rows, "eval-pending", "TEACHER_APPROVED", NOW - timedelta(hours=1))
    after = agg.aggregate_evidence(corrected, 10, ["A"], NOW)
    assert before["fingerprint"] != after["fingerprint"]
    assert pinned == before
    assert rows[-1]["state"] == "PENDING_REVIEW"
    assert after["per_concept"][0]["eligible_count"] == 9


def _filter_count():
    rows = _approved_cohort("A", 6) + _approved_cohort("B", 4)
    combined = agg.aggregate_evidence(rows, 10, ["A", "B"], NOW)
    only_a = agg.aggregate_evidence(rows, 10, ["A"], NOW)
    only_b = agg.aggregate_evidence(rows, 10, ["B"], NOW)
    assert [item["concept_id"] for item in combined["per_concept"]] == ["A", "B"]
    assert combined["eligible_count"] == only_a["eligible_count"] + only_b["eligible_count"]
    assert combined["eligible_count"] == 10
    assert combined["per_concept"][0] == only_a["per_concept"][0]
    assert combined["per_concept"][1] == only_b["per_concept"][0]
    assert agg.aggregate_evidence(rows, 10, ["A", "B"], NOW)["fingerprint"] == combined["fingerprint"]


def _multi_assessment():
    rows = [
        _row("late", "s1", score=80, reviewed_at=NOW - timedelta(days=1)),
        _row("early", "s1", score=20, reviewed_at=NOW - timedelta(days=10)),
        _row("other", "s2", score=60, reviewed_at=NOW - timedelta(days=3)),
    ]
    latest = agg._latest_per_student(rows)
    assert latest["s1"]["id"] == "late"
    statistics = agg._statistics(rows)
    assert statistics["grading_derived_count"] == 2
    assert agg._latest_per_student(rows)["s2"]["id"] == "other"


def _learner_class_parity():
    rows = _approved_cohort("A", 8)
    result = agg.aggregate_evidence(rows, 10, ["A"], NOW)
    latest = agg._latest_per_student(rows)
    ratios = [Decimal(str(row["total_score"])) / Decimal(str(row["max_score"])) for row in latest.values()]
    expected_mean = sum(ratios) / Decimal(len(ratios))
    statistics = result["per_concept"][0]["statistics"]
    assert statistics["grading_derived_count"] == len(latest) == result["eligible_count"] == 8
    assert Decimal(statistics["mean_score_ratio"]) == expected_mean
    assert statistics["mastery_rate"] == str(Decimal(sum(1 for ratio in ratios if ratio >= Decimal("0.6")))
                                             / Decimal(len(ratios)))


def _seed_pinned_evaluation(dsn, tenant, teacher, student_id, concept):
    question_id, rubric_id, assignment_id, submission_id, evaluation_id = (uuid4() for _ in range(5))
    snapshot = {"id": str(question_id), "concept_id": concept, "prompt": "Giải thích định luật."}
    with psycopg.connect(dsn) as connection:
        connection.execute(
            "INSERT INTO questions(tenant_id,id,concept_id,title,prompt,expected_outcome,difficulty_level,"
            "current_rubric_version,status,created_by) "
            "VALUES(%s,%s,%s,'Bảo toàn khối lượng','Giải thích định luật bảo toàn khối lượng.',"
            "'Nêu và vận dụng định luật.','STANDARD',1,'ACTIVE',%s)",
            (tenant, question_id, concept, teacher))
        connection.execute(
            "INSERT INTO question_rubrics(tenant_id,id,question_id,version,total_max_score,criteria,"
            "misconceptions,created_by) VALUES(%s,%s,%s,1,100,%s,'[]',%s)",
            (tenant, rubric_id, question_id, Jsonb([{"id": "crit_a", "max_points": 1.0}]), teacher))
        connection.execute(
            "INSERT INTO assignments(tenant_id,id,class_id,title,question_ids,created_by) "
            "VALUES(%s,%s,%s,'Bài kiểm tra',%s,%s)",
            (tenant, assignment_id, CLASS_8A1, Jsonb([str(question_id)]), teacher))
        connection.execute(
            "INSERT INTO student_submissions(tenant_id,id,assignment_id,student_id,question_id,rubric_id,"
            "answer_text,question_snapshot,rubric_snapshot,idempotency_key,status) "
            "VALUES(%s,%s,%s,%s,%s,%s,'Khối lượng được bảo toàn.',%s,%s,%s,'SCORED')",
            (tenant, submission_id, assignment_id, student_id, question_id, rubric_id, Jsonb(snapshot),
             Jsonb({"criteria": []}), f"cm16-{submission_id}"))
        connection.execute(
            "INSERT INTO student_evaluations(tenant_id,id,submission_id,total_score,max_score,criteria_scores,"
            "feedback_text,confidence_score,scoring_source,state,reviewed_by,reviewed_at) "
            "VALUES(%s,%s,%s,80,100,%s,'Đạt yêu cầu.',0.9,'MODEL','TEACHER_APPROVED',%s,%s)",
            (tenant, evaluation_id, submission_id, Jsonb([]), teacher, NOW - timedelta(hours=1)))
    return question_id


def _concept_pin():
    with _pg() as (_client, app, dsn):
        with psycopg.connect(dsn) as connection:
            student_id = connection.execute(
                "SELECT student_id FROM enrollments WHERE tenant_id=%s AND class_id=%s ORDER BY student_id LIMIT 1",
                (TENANT, CLASS_8A1)).fetchone()[0]
        question_id = _seed_pinned_evaluation(dsn, TENANT, TEACHER, student_id, CONCEPT)
        actor = _principal(TENANT, TEACHER)
        with app.state.db.transaction(actor) as c:
            before = agg.build_snapshot(c, actor, CLASS_8A1, [CONCEPT], as_of=NOW, use_cache=False)
        assert before["per_concept"][0]["eligible_count"] == 1
        with psycopg.connect(dsn) as connection:
            connection.execute("UPDATE questions SET concept_id=%s WHERE tenant_id=%s AND id=%s",
                               (OTHER_CONCEPT, TENANT, question_id))
        with app.state.db.transaction(actor) as c:
            pinned = agg.build_snapshot(c, actor, CLASS_8A1, [CONCEPT], as_of=NOW, use_cache=False)
            moved = agg.build_snapshot(c, actor, CLASS_8A1, [OTHER_CONCEPT], as_of=NOW, use_cache=False)
        assert pinned["per_concept"][0]["eligible_count"] == 1
        assert moved["per_concept"][0]["eligible_count"] == 0


CASES: dict[str, Callable[[], None]] = {
    "approved_only": _approved_only,
    "history": _history,
    "concept_pin": _concept_pin,
    "filter_count": _filter_count,
    "multi_assessment": _multi_assessment,
    "learner_class_parity": _learner_class_parity,
}
