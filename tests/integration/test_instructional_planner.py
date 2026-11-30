import psycopg

from khtn.worker import reconcile_orphaned_scoring_jobs
from tests.integration._assessment import CLASS_8A1, create_assignment, create_question, score_now, submit
from tests.integration.conftest import login
from scripts.seed_mvc import fixture_id

TENANT = fixture_id("school-demo")


def _mastery(dsn, student_legacy, concept_id, score, band="CORROBORATED", observed=3):
    with psycopg.connect(dsn) as c, c.transaction():
        c.execute(
            """INSERT INTO student_mastery_states(tenant_id,student_id,concept_id,mastery_score,evidence_band,
                 observed_attempts,successful_attempts)
               VALUES(%s,%s,%s,%s,%s,%s,%s)
               ON CONFLICT(tenant_id,student_id,concept_id) DO UPDATE SET mastery_score=EXCLUDED.mastery_score,
                 evidence_band=EXCLUDED.evidence_band,observed_attempts=EXCLUDED.observed_attempts,
                 successful_attempts=EXCLUDED.successful_attempts,last_evaluated_at=now()""",
            (TENANT, fixture_id(student_legacy), concept_id, score, band, observed,
             0 if score < 0.6 else observed),
        )


def test_class_heatmap_aggregates_and_ranks(pg_app):
    client, app, dsn = pg_app
    for index in range(1, 27):
        _mastery(dsn, f"stu-{index:03d}", "KHTN8.CHEM.STOICH", 0.2)
    for legacy in ("stu-004", "stu-005"):
        _mastery(dsn, legacy, "KHTN8.PHYS.FORCE", 0.9)
    login(client, "teacher-khtn")
    response = client.get(f"/api/v1/analytics/class/{CLASS_8A1}/instructional-plan")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["student_count"] == 42
    by_concept = {row["concept_id"]: row for row in body["concept_mastery_summary"]}
    assert by_concept["KHTN8.CHEM.STOICH"]["struggling_student_count"] == 26
    assert body["top_deficiencies"][0]["concept_id"] == "KHTN8.CHEM.STOICH"
    assert body["top_deficiencies"][0]["gap_severity"] == "CRITICAL"
    assert body["recommended_instructional_actions"][0]["suggested_duration_minutes"] == 15


def test_class_heatmap_filters_at_database_level(pg_app):
    client, app, dsn = pg_app
    _mastery(dsn, "stu-001", "KHTN8.CHEM.STOICH", 0.2, band="CONFLICTED")
    _mastery(dsn, "stu-002", "KHTN8.CHEM.STOICH", 0.9, band="CORROBORATED")
    login(client, "teacher-khtn")
    filtered = client.get(f"/api/v1/analytics/class/{CLASS_8A1}/instructional-plan",
                          params={"band": "CONFLICTED"}).json()
    concepts = {row["concept_id"] for row in filtered["concept_mastery_summary"]}
    assert concepts == {"KHTN8.CHEM.STOICH"}
    assert filtered["concept_mastery_summary"][0]["struggling_student_count"] == 1


def test_learning_path_traces_unknown_prerequisite_without_inventing_bottleneck(pg_app):
    client, app, dsn = pg_app
    login(client, "teacher-khtn")
    create_question(client, {"concept_id": "KHTN8.CHEM.UNIT_CONVERSION", "title": "Đổi đơn vị",
                             "prompt": "Đổi 2 mol sang số hạt và trình bày cách đổi đơn vị đo lường.",
                             "expected_outcome": "Đổi đúng đơn vị đo lường.",
                             "difficulty_level": "FOUNDATIONAL",
                             "rubric": {"criteria": [{"id": "crit_unit", "name": "Đổi đơn vị", "max_points": 5.0,
                                        "description": "Trình bày đúng cách đổi đơn vị đo lường",
                                        "benchmark_exemplars": ["Đổi mol sang số hạt bằng số Avogadro"]}]}})
    _mastery(dsn, "stu-001", "KHTN8.CHEM.STOICH", 0.1)
    response = client.get(f"/api/v1/analytics/student/{fixture_id('stu-001')}/learning-path")
    assert response.status_code == 200, response.text
    body = response.json()
    concepts = {gap["concept_id"]: gap for gap in body["diagnosed_gaps"]}
    assert "KHTN8.CHEM.UNIT_CONVERSION" in concepts
    assert concepts["KHTN8.CHEM.UNIT_CONVERSION"]["is_bottleneck"] is False
    assert concepts["KHTN8.CHEM.UNIT_CONVERSION"]["state"] == "UNKNOWN"
    assert concepts["KHTN8.CHEM.UNIT_CONVERSION"]["prerequisite_path"] == ["KHTN8.CHEM.STOICH",
                                                                          "KHTN8.CHEM.MOLE_CONCEPT",
                                                                          "KHTN8.CHEM.UNIT_CONVERSION"]
    assert any(item["concept_id"] == "KHTN8.CHEM.UNIT_CONVERSION"
               and item["purpose"] == "DIAGNOSTIC_CHECK" for item in body["recommended_questions"])


def test_orphaned_scoring_jobs_are_requeued(pg_app):
    client, app, dsn = pg_app
    login(client, "teacher-khtn")
    question = create_question(client)
    assignment = create_assignment(client, question["id"])
    login(client, "student-stu-001")
    submit(client, assignment["id"], question["id"], "Khối lượng bảo toàn trong bình kín.", key="orphan")
    with psycopg.connect(dsn) as c, c.transaction():
        c.execute("""UPDATE outbox_scoring_intents SET status='PROCESSING',lease_until=now()-interval '10 minutes',
                     updated_at=now()-interval '10 minutes'""")
        c.execute("UPDATE student_submissions SET status='SCORING'")
    result = reconcile_orphaned_scoring_jobs(app.state.db, app.state.settings, TENANT)
    assert result["requeued"] == 1
    assert score_now(app)["state"] == "SCORED"
