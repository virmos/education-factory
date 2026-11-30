import subprocess
import unicodedata
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from khtn.application.assessment_scoring import scoring_dispatch
from khtn.domain import scoring_research
from khtn.domain.assessment_authoring import validate_rubric
from khtn.domain.errors import DomainError
from khtn.domain.scoring_contract import (
    NORMALIZATION_VERSION,
    SUPPORTED,
    answer_sha256,
    canonicalize_answer,
    criteria_sha256,
)
from khtn.domain.scoring_quality import propose_criterion
from khtn.domain.semantic_evaluator import deterministic_infer
from scripts import benchmark_scoring
from tests.integration._assessment import TENANT, create_assignment, create_question, score_now, submit
from tests.integration.conftest import login

ROOT = Path(__file__).resolve().parents[2]
CONCEPT = "KHTN8.CHEM.MASS_CONSERVATION"


def numeric_question_body(target_value="2", target_unit="m", abs_tolerance="0.01", rel_tolerance="0",
                          max_points=4.0):
    maximum_ticks = int(max_points * 100)
    return {
        "concept_id": CONCEPT,
        "title": "Đổi đơn vị độ dài",
        "prompt": "Đổi giá trị độ dài đã cho sang đơn vị đích và ghi rõ đơn vị.",
        "expected_outcome": "Đổi đúng đơn vị đo độ dài trong dung sai đã chốt.",
        "difficulty_level": "STANDARD",
        "rubric": {
            "criteria": [
                {"id": "crit_unit", "name": "Đổi đơn vị độ dài", "max_points": max_points,
                 "description": "Đổi giá trị độ dài về đúng đơn vị đích trong dung sai cho phép",
                 "benchmark_exemplars": ["200 cm"],
                 "evaluator_kind": "NUMERIC_WITH_UNIT", "target": "2 mét",
                 "target_value": target_value, "target_unit": target_unit,
                 "abs_tolerance": abs_tolerance, "rel_tolerance": rel_tolerance,
                 "unit_required": True, "unit_dimension": "length",
                 "conversion_table_version": "si-length-v1", "tick_scale": 100,
                 "maximum_ticks": maximum_ticks,
                 "allowed_tick_values": [0, maximum_ticks // 4, maximum_ticks // 2,
                                         3 * maximum_ticks // 4, maximum_ticks]},
            ],
            "misconceptions": [],
        },
    }


def unicode_question_body():
    return {
        "concept_id": CONCEPT,
        "title": "Bảo toàn khối lượng cùng ghi chú",
        "prompt": "Phát biểu định luật bảo toàn khối lượng và ghi chú.",
        "expected_outcome": "Nêu được định luật bảo toàn khối lượng.",
        "difficulty_level": "STANDARD",
        "rubric": {
            "criteria": [
                {"id": "crit_law", "name": "Phát biểu định luật", "max_points": 10.0,
                 "description": "Khối lượng các chất được bảo toàn trong phản ứng kín",
                 "benchmark_exemplars": ["Khối lượng các chất được bảo toàn"],
                 "evaluator_kind": "EXACT_MATCH", "target": "Khối lượng các chất được bảo toàn",
                 "tick_scale": 100, "maximum_ticks": 1000,
                 "allowed_tick_values": [0, 250, 500, 750, 1000]},
            ],
            "misconceptions": [],
        },
    }


def _submission_row(dsn, submission_id):
    with psycopg.connect(dsn, row_factory=dict_row) as c:
        return c.execute("SELECT * FROM student_submissions WHERE id=%s", (submission_id,)).fetchone()


def _evaluation(dsn, submission_id):
    with psycopg.connect(dsn, row_factory=dict_row) as c:
        return c.execute("SELECT * FROM student_evaluations WHERE submission_id=%s", (submission_id,)).fetchone()


def _score_answer(client, app, question_id, answer, key):
    login(client, "teacher-khtn")
    assignment = create_assignment(client, question_id, key=f"{key}-a")
    login(client, "student-stu-001")
    receipt = submit(client, assignment["id"], question_id, answer, key=key)
    assert receipt.status_code == 201, receipt.text
    submission_id = receipt.json()["id"]
    assert score_now(app)["state"] == "SCORED"
    return submission_id


def test_persisted_numeric(pg_app):
    client, app, dsn = pg_app
    login(client, "teacher-khtn")
    question = create_question(client, numeric_question_body(), key="rg014-q")

    with psycopg.connect(dsn, row_factory=dict_row) as c:
        rubric = c.execute(
            "SELECT criteria, criteria_sha256, schema_version FROM question_rubrics "
            "WHERE tenant_id=%s AND question_id=%s AND version=1", (TENANT, question["id"])).fetchone()
    assert rubric["schema_version"] == "persisted-criterion-v2"
    assert rubric["criteria"][0]["evaluator_kind"] == "NUMERIC_WITH_UNIT"
    assert rubric["criteria"][0]["unit_dimension"] == "length"
    assert rubric["criteria"][0]["conversion_table_version"] == "si-length-v1"
    assert rubric["criteria"][0]["allowed_tick_values"] == [0, 100, 200, 300, 400]
    assert rubric["criteria_sha256"] == criteria_sha256(rubric["criteria"])

    cases = [("200cm", SUPPORTED, 4.0), ("201cm", SUPPORTED, 4.0), ("202cm", "CONTRADICTED", 0.0),
             ("200s", "REQUIRES_REVIEW", 0.0), ("kết quả là 2", "REQUIRES_REVIEW", 0.0)]
    for index, (answer, expected_status, expected_points) in enumerate(cases):
        submission_id = _score_answer(client, app, question["id"], answer, f"rg014-{index}")
        evaluation = _evaluation(dsn, submission_id)
        item = evaluation["criteria_scores"][0]
        assert item["awarded_points"] == expected_points, (answer, item)
        assert item["status"] == expected_status, (answer, item)
        assert item["authoritative"] is False
        assert item["proposed_ticks"] is None

        login(client, "teacher-khtn")
        evaluation_id = client.get(f"/api/v1/submissions/{submission_id}").json()["evaluation"]["id"]
        approved = client.post(f"/api/v1/evaluations/{evaluation_id}/approve",
                               json={"reason": "Giáo viên đối chiếu kết quả số và xác nhận."},
                               headers={"Idempotency-Key": f"rg014-approve-{index}"})
        assert approved.status_code == 200, approved.text
        assert approved.json()["state"] == "TEACHER_APPROVED"

        login(client, "student-stu-001")
        readback = client.get(f"/api/v1/submissions/{submission_id}").json()
        assert readback["evaluation"]["state"] == "TEACHER_APPROVED"
        assert readback["answer_normalization_version"] == NORMALIZATION_VERSION
        assert readback["evaluation"]["criteria_scores"][0]["awarded_points"] == expected_points

    login(client, "teacher-khtn")
    wide = create_question(client, numeric_question_body(abs_tolerance="0.02"), key="rg014-wide-q")
    wide_submission = _score_answer(client, app, wide["id"], "202cm", "rg014-wide")
    assert _evaluation(dsn, wide_submission)["criteria_scores"][0]["awarded_points"] == 4.0

    with_domain_errors = [
        ({"criteria": [dict(numeric_question_body()["rubric"]["criteria"][0], evaluator_kind="FREETEXT_AI")]},
         "RUBRIC_EVALUATOR"),
        ({"criteria": [dict(numeric_question_body()["rubric"]["criteria"][0], abs_tolerance="Infinity")]},
         "SCORING_NUMBER"),
        ({"criteria": [dict(numeric_question_body()["rubric"]["criteria"][0], target_value="NaN")]},
         "SCORING_NUMBER"),
    ]
    for payload, expected_code in with_domain_errors:
        try:
            validate_rubric(payload)
            raise AssertionError(f"expected {expected_code}")
        except DomainError as exc:
            assert exc.code == expected_code, (exc.code, expected_code)

    login(client, "teacher-khtn")
    rejected = client.post("/api/v1/questions",
                           json={**numeric_question_body(),
                                 "rubric": {"criteria": [dict(numeric_question_body()["rubric"]["criteria"][0],
                                                              evaluator_kind="FREETEXT_AI")]}},
                           headers={"Idempotency-Key": "rg014-unsupported"})
    assert rejected.status_code == 422, rejected.text

    unsupported = propose_criterion({"id": "c", "name": "x", "max_points": 1.0,
                                     "target": "Khối lượng bảo toàn", "evaluator_kind": "FREETEXT_AI"},
                                    "Khối lượng bảo toàn")
    assert unsupported["awarded_points"] == 0.0
    assert unsupported["status"] == "REQUIRES_REVIEW"
    assert unsupported["authoritative"] is False

    login(client, "teacher-khtn")
    stale_question = create_question(client, numeric_question_body(), key="rg014-stale-q")
    stale_assignment = create_assignment(client, stale_question["id"], key="rg014-stale-a")
    login(client, "student-stu-001")
    stale_receipt = submit(client, stale_assignment["id"], stale_question["id"], "200cm", key="rg014-stale")
    stale_id = stale_receipt.json()["id"]
    with psycopg.connect(dsn) as c, c.transaction():
        c.execute("UPDATE student_submissions SET rubric_snapshot=jsonb_set("
                  "rubric_snapshot,'{criteria_sha256}',%s) WHERE id=%s",
                  ('"0000000000000000000000000000000000000000000000000000000000000000"', stale_id))
    assert score_now(app)["state"] == "SCORED"
    stale_evaluation = _evaluation(dsn, stale_id)
    assert stale_evaluation["scoring_source"] == "FALLBACK"
    assert stale_evaluation["state"] == "PENDING_REVIEW"
    assert stale_evaluation["total_score"] == 0.0
    assert all(item["authoritative"] is False for item in stale_evaluation["criteria_scores"])
    with psycopg.connect(dsn, row_factory=dict_row) as c:
        audit = c.execute("SELECT category, detail FROM scoring_audit_logs WHERE submission_id=%s", (stale_id,)).fetchone()
    assert audit["category"] == "SCORING_FALLBACK_REVIEW"
    assert audit["detail"]["reason"] == "SCORING_RUBRIC_STALE"

    default_settings = app.state.settings
    assert default_settings.assessment_model_scoring_enabled is False
    infer_fn, provenance = scoring_dispatch(default_settings, None)
    assert infer_fn is deterministic_infer and provenance == "DETERMINISTIC_RULE"
    enabled = default_settings.model_copy(update={"assessment_model_scoring_enabled": True,
                                                  "library_provider_url": "https://provider.invalid/v1"})
    pinned_fn, pinned_provenance = scoring_dispatch(enabled, None, numeric_question_body()["rubric"])
    assert pinned_fn is deterministic_infer and pinned_provenance == "DETERMINISTIC_RULE"


def test_unicode_readback(pg_app):
    client, app, dsn = pg_app
    login(client, "teacher-khtn")
    question = create_question(client, unicode_question_body(), key="rg015-q")

    decomposed = unicodedata.normalize("NFD", "Nước")
    raw_answer = (f"💧 {decomposed} ở trong bình.\r\n"
                  "Khối lượng các chất được bảo toàn.\n"
                  "Công thức $x^2$ và <b>markup</b> thô.")
    canonical = canonicalize_answer(raw_answer)
    assert "\r" not in canonical and "Nước" in canonical and decomposed not in canonical

    login(client, "student-stu-001")
    submission_id = _score_answer(client, app, question["id"], raw_answer, "rg015")

    row = _submission_row(dsn, submission_id)
    assert row["answer_text"] == canonical
    assert row["answer_sha256"] == answer_sha256(canonical)
    assert row["answer_normalization_version"] == NORMALIZATION_VERSION

    login(client, "teacher-khtn")
    teacher_view = client.get(f"/api/v1/submissions/{submission_id}").json()["evaluation"]
    criterion = teacher_view["criteria_scores"][0]
    anchor = criterion["evidence_anchor"]
    quote = criterion["evidence_quote"]
    assert quote
    assert anchor["answer_sha256"] == answer_sha256(canonical)
    assert canonical[anchor["start"]:anchor["end"]] == quote
    assert anchor["start"] > 0

    evaluation_id = teacher_view["id"]
    approved = client.post(f"/api/v1/evaluations/{evaluation_id}/approve",
                           json={"reason": "Xác nhận trích dẫn bằng đúng vị trí mã điểm."},
                           headers={"Idempotency-Key": "rg015-approve"})
    assert approved.status_code == 200, approved.text

    login(client, "student-stu-001")
    student_view = client.get(f"/api/v1/submissions/{submission_id}").json()
    student_anchor = student_view["evaluation"]["criteria_scores"][0]["evidence_anchor"]
    assert student_view["answer_text"] == canonical
    assert canonical[student_anchor["start"]:student_anchor["end"]] == quote

    module_source = (ROOT / "web/unicode_anchor.mjs").read_text(encoding="utf-8")
    assert "Array.from" in module_source
    assert "textContent" in module_source
    assert "innerHTML" not in module_source
    for page in ("web/teacher_review.js", "web/student_exam.js"):
        page_source = (ROOT / page).read_text(encoding="utf-8")
        assert "unicode_anchor.mjs" in page_source
        assert "renderHighlightedText" in page_source
        assert "evidence_anchor" in page_source
    assert "unicode_anchor.mjs" in (ROOT / "src/khtn/main.py").read_text(encoding="utf-8")

    node = subprocess.run(["node", "--test", "web/unicode_anchor.test.mjs"], cwd=ROOT,
                          capture_output=True, text=True)
    assert node.returncode == 0, node.stdout + node.stderr

    login(client, "teacher-khtn")
    stale_question = create_question(client, unicode_question_body(), key="rg015-stale-q")
    stale_assignment = create_assignment(client, stale_question["id"], key="rg015-stale-a")
    login(client, "student-stu-001")
    stale_receipt = submit(client, stale_assignment["id"], stale_question["id"], "Khối lượng bảo toàn.",
                           key="rg015-stale")
    stale_id = stale_receipt.json()["id"]
    with psycopg.connect(dsn) as c, c.transaction():
        c.execute("UPDATE student_submissions SET answer_normalization_version='nfd-v0' WHERE id=%s", (stale_id,))
    assert score_now(app)["state"] == "SCORED"
    stale_evaluation = _evaluation(dsn, stale_id)
    assert stale_evaluation["scoring_source"] == "FALLBACK"
    assert stale_evaluation["state"] == "PENDING_REVIEW"
    assert stale_evaluation["total_score"] == 0.0
    assert all(item["authoritative"] is False for item in stale_evaluation["criteria_scores"])


def test_scoring_research_boundary(pg_app):
    client, app, dsn = pg_app
    settings = app.state.settings
    assert settings.assessment_model_scoring_enabled is False
    dispatch_fn, provenance = scoring_dispatch(settings, None)
    assert dispatch_fn is deterministic_infer and provenance == "DETERMINISTIC_RULE"

    output, exit_code = benchmark_scoring.run(benchmark_scoring.DEFAULT_CORPUS, benchmark_scoring.DEFAULT_MANIFEST)
    assert exit_code == 0
    structural = output["structural"]
    assert structural["authoritative_score_coverage"] == 0
    assert structural["can_output_authoritative_scores"] is False
    assert structural["state_breakdown"] == {"PENDING_REVIEW": output["cases"]}
    assert structural["scoring_source_breakdown"] == {"DETERMINISTIC_RULE": output["cases"]}
    assert output["safety"]["violations"] == []
    assert output["safety"]["passed"] is True
    assert all(case["authoritative"] is False for case in output["per_case"])
    assert all(case["auto_approve_enabled"] is False for case in output["per_case"])
    assert all(case["state"] == "PENDING_REVIEW" for case in output["per_case"])
    limitations = " ".join(output["limitations"]).lower()
    assert "synthetic" in limitations and "single-author" in limitations
    assert "human" in limitations or "multi-reviewer" in limitations

    protocol = scoring_research.load_protocol()
    assert protocol["schema_version"] == scoring_research.PROTOCOL_SCHEMA
    assert protocol["status"] == "DECLARED_PRECONDITION_ONLY"
    assert protocol["runtime_grading_enabled"] is False
    assert protocol["human_irr"] is None and protocol["uncertainty"] is None
    assert protocol["authorization"]["authorized"] is False
    assert protocol["corpus"]["rights_cleared"] is False
    assert scoring_research.dispatch_allowed(protocol) is False
    try:
        scoring_research.require_dispatch_authorization(protocol)
        raise AssertionError("unauthorized protocol must fail closed")
    except DomainError as error:
        assert error.code == "SCORING_RESEARCH_UNAUTHORIZED"
    assert scoring_research.agent_consensus_is_human_irr() is False
    consensus = {"schema_version": scoring_research.PROTOCOL_SCHEMA, "runtime_grading_enabled": False,
                 "authorization": {"authorized": False}, "human_irr": None, "uncertainty": None,
                 "corpus": {"rights_cleared": True}, "agent_consensus": "UNANIMOUS"}
    assert scoring_research.dispatch_allowed(consensus) is False

    corpus_locations = {
        "scoring_benchmark_v1": ROOT / "tests/fixtures/scoring/scoring_benchmark_v1.jsonl",
        "scoring_benchmark_holdout_v1": ROOT / "evidence/codex-gauntlet-20260911-04-review/"
                                             "scoring_benchmark_holdout_v1.jsonl",
        "scoring_benchmark_holdout_v2": ROOT / "evidence/codex-gauntlet-20260911-05-review/"
                                             "scoring_benchmark_holdout_v2.jsonl",
        "scoring_benchmark_holdout_v3": ROOT / "evidence/codex-gauntlet-20260911-06-review/"
                                             "scoring_benchmark_holdout_v3.jsonl",
    }
    declared = {item["corpus_id"]: item["cases"] for item in protocol["exposed_corpora"]}
    assert declared == {key: value["cases"] for key, value in scoring_research.EXPOSED_CORPORA.items()}
    for corpus_id, path in corpus_locations.items():
        cases = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        assert len(cases) == scoring_research.EXPOSED_CORPORA[corpus_id]["cases"]
        try:
            scoring_research.assert_holdout_eligible(corpus_id)
            raise AssertionError(f"{corpus_id} must stay exposed")
        except DomainError as error:
            assert error.code == "SCORING_HOLDOUT_EXPOSED"
    assert scoring_research.assert_holdout_eligible("fresh-rights-cleared-holdout") is True
