import psycopg
import pytest
from psycopg.rows import dict_row

from scripts.seed_mvc import fixture_id
from khtn.domain.errors import DomainError
from khtn.domain.semantic_evaluator import deterministic_infer
from khtn.application.assessment_scoring import default_infer, provider_infer, scoring_dispatch
from khtn.worker import run_scoring_once
from tests.integration._assessment import CLASS_8A1, TENANT, create_assignment, create_question, score_now, submit
from tests.integration.conftest import login

STUDENT = fixture_id("stu-001")
CONCEPT = "KHTN8.CHEM.MASS_CONSERVATION"


def _submitted(pg_app, key="trusted-1", answer="Khối lượng bảo toàn trong bình kín."):
    client, app, dsn = pg_app
    login(client, "teacher-khtn")
    question = create_question(client, key=key + "-q")
    assignment = create_assignment(client, question["id"], key=key + "-a")
    login(client, "student-stu-001")
    receipt = submit(client, assignment["id"], question["id"], answer, key=key)
    assert receipt.status_code == 201, receipt.text
    return client, app, dsn, question, assignment, receipt.json()


def _evaluation(dsn, submission_id):
    with psycopg.connect(dsn, row_factory=dict_row) as c:
        return c.execute("SELECT * FROM student_evaluations WHERE submission_id=%s", (submission_id,)).fetchone()


def _mastery(dsn, concept_id=CONCEPT, student_id=STUDENT):
    with psycopg.connect(dsn, row_factory=dict_row) as c:
        return c.execute("SELECT * FROM student_mastery_states WHERE student_id=%s AND concept_id=%s",
                         (student_id, concept_id)).fetchone()


def test_pending_evidence_does_not_enter_trusted_mastery(pg_app):
    client, app, dsn, question, assignment, receipt = _submitted(pg_app)
    result = score_now(app)
    assert result["state"] == "SCORED"
    evaluation = _evaluation(dsn, receipt["id"])
    assert evaluation["state"] == "PENDING_REVIEW"
    assert evaluation["scoring_source"] == "DETERMINISTIC_RULE"
    mastery = _mastery(dsn)
    assert mastery["evidence_band"] == "UNKNOWN"
    assert mastery["mastery_score"] is None
    assert mastery["projection_version"] == "trusted-v2"


def test_teacher_confirmation_promotes_trusted_mastery(pg_app):
    client, app, dsn, question, assignment, receipt = _submitted(pg_app, key="trusted-2")
    assert score_now(app)["state"] == "SCORED"
    assert _mastery(dsn)["evidence_band"] == "UNKNOWN"
    login(client, "teacher-khtn")
    status = client.get(f"/api/v1/submissions/{receipt['id']}").json()
    evaluation_id = status["evaluation"]["id"]
    approved = client.post(f"/api/v1/evaluations/{evaluation_id}/approve", json={},
                           headers={"Idempotency-Key": "approve-1"})
    assert approved.status_code == 200, approved.text
    assert approved.json()["state"] == "TEACHER_APPROVED"
    mastery = _mastery(dsn)
    assert mastery["evidence_band"] == "PRELIMINARY"
    assert mastery["mastery_score"] is not None
    assert mastery["observed_attempts"] == 1
    assert mastery["projection_version"] == "trusted-v2"


def test_fallback_does_not_create_zero_grade(pg_app):
    client, app, dsn, question, assignment, receipt = _submitted(pg_app, key="trusted-3")

    def unavailable(question, rubric, answer):
        raise DomainError("PROVIDER_UNAVAILABLE", "provider off", 503)

    result = run_scoring_once(app.state.db, app.state.settings, TENANT, infer=unavailable)
    assert result["state"] == "SCORED"
    evaluation = _evaluation(dsn, receipt["id"])
    assert evaluation["scoring_source"] == "FALLBACK"
    assert evaluation["state"] == "PENDING_REVIEW"
    mastery = _mastery(dsn)
    assert mastery["evidence_band"] == "UNKNOWN"
    assert mastery["mastery_score"] is None


def test_model_scoring_is_disabled_by_default(pg_app):
    client, app, dsn = pg_app
    settings = app.state.settings
    assert settings.assessment_model_scoring_enabled is False
    assert settings.assessment_auto_approval_enabled is False
    with pytest.raises(DomainError) as error:
        provider_infer(settings, {}, {"criteria": [], "total_max_score": 0}, "answer")
    assert error.value.code == "SCORING_MODEL_DISABLED"
    assert default_infer(settings) is deterministic_infer
    infer_fn, provenance = scoring_dispatch(settings, None)
    assert infer_fn is deterministic_infer and provenance == "DETERMINISTIC_RULE"


def test_approved_negated_proposal_is_blocked_or_requires_override(pg_app):
    client, app, dsn, question, assignment, receipt = _submitted(
        pg_app, key="trusted-negated", answer="Khối lượng không được bảo toàn trong phản ứng kín.")
    assert score_now(app)["state"] == "SCORED"
    evaluation = _evaluation(dsn, receipt["id"])
    assert evaluation["semantic_state"] == "CONTRADICTED"
    login(client, "teacher-khtn")
    evaluation_id = client.get(f"/api/v1/submissions/{receipt['id']}").json()["evaluation"]["id"]
    blocked = client.post(f"/api/v1/evaluations/{evaluation_id}/approve", json={},
                          headers={"Idempotency-Key": "approve-negated"})
    assert blocked.status_code == 409, blocked.text
    assert blocked.json()["error"]["code"] == "SEMANTIC_OVERRIDE_REQUIRED"
    assert _mastery(dsn)["evidence_band"] == "UNKNOWN"
    approved = client.post(f"/api/v1/evaluations/{evaluation_id}/approve",
                           json={"reason": "Giáo viên xác nhận ghi đè đề xuất trái ngữ nghĩa."},
                           headers={"Idempotency-Key": "approve-negated-reason"})
    assert approved.status_code == 200, approved.text
    assert approved.json()["semantic_state"] == "REVIEWABLE"


def test_worker_threads_expected_answer_revision(pg_app, monkeypatch):
    import khtn.worker as worker

    client, app, dsn, question, assignment, receipt = _submitted(pg_app, key="trusted-revision")
    captured = {}
    original = worker.evaluate_submission

    def spy(settings, submission, infer=None, provenance=None, expected_answer_revision=None):
        captured["expected"] = expected_answer_revision
        return original(settings, submission, infer=infer, provenance=provenance,
                        expected_answer_revision=expected_answer_revision)

    monkeypatch.setattr(worker, "evaluate_submission", spy)
    assert score_now(app)["state"] == "SCORED"
    assert captured["expected"] == receipt["id"]
    assert _evaluation(dsn, receipt["id"])["scoring_source"] == "DETERMINISTIC_RULE"


def test_class_top_deficits_do_not_depend_on_paging(pg_app):
    client, app, dsn = pg_app
    for index in range(1, 6):
        _seed_mastery(dsn, f"stu-{index:03d}", "KHTN8.CHEM.STOICH", 0.2)
    for legacy in ("stu-006", "stu-007"):
        _seed_mastery(dsn, legacy, "KHTN8.PHYS.FORCE", 0.9)
    login(client, "teacher-khtn")
    paged = client.get(f"/api/v1/analytics/class/{CLASS_8A1}/instructional-plan",
                       params={"limit": 1}).json()
    assert len(paged["concept_mastery_summary"]) == 1
    assert paged["top_deficiencies"][0]["concept_id"] == "KHTN8.CHEM.STOICH"
    assert paged["recommended_instructional_actions"][0]["concept_id"] == "KHTN8.CHEM.STOICH"


def _seed_mastery(dsn, legacy, concept_id, score):
    with psycopg.connect(dsn) as c, c.transaction():
        c.execute(
            """INSERT INTO student_mastery_states(tenant_id,student_id,concept_id,mastery_score,evidence_band,
                 observed_attempts,successful_attempts)
               VALUES(%s,%s,%s,%s,'CORROBORATED',3,%s)
               ON CONFLICT(tenant_id,student_id,concept_id) DO UPDATE SET mastery_score=EXCLUDED.mastery_score""",
            (TENANT, fixture_id(legacy), concept_id, score, 0 if score < 0.6 else 3),
        )
