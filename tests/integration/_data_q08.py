from __future__ import annotations

import copy
import json
import os
import socket
from collections.abc import Callable
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID

import psycopg
from psycopg.rows import dict_row
from pydantic import SecretStr

from khtn.domain.assessment_authoring import derived_total_score
from khtn.domain.errors import DomainError
from khtn.domain.scoring_contract import (
    PROVENANCE_MODEL,
    PROVENANCE_RULE,
    REQUIRES_REVIEW,
    answer_sha256,
    find_anchor,
    validate_anchor,
)
from khtn.domain.scoring_quality import snap_fraction
from khtn.domain.scoring_validator import validate_scoring_output
from khtn.domain.semantic_evaluator import deterministic_infer, evaluate_submission
from ml.ordinal_calibration import component_ticks
from tests.integration._assessment import CLASS_8A1, TENANT, score_now, submit
from tests.integration._data_harness import emit, login, pg

FUNCTION = "test_scoring_paths"

TICK_SCALE = 100
ANSWER = ("Khối lượng các chất được bảo toàn trong phản ứng kín. "
          "Khối lượng sản phẩm bằng tổng khối lượng chất tham gia.")

RUBRIC = {
    "tick_scale": TICK_SCALE,
    "total_max_score": 5.0,
    "criteria": [
        {"id": "crit_a", "name": "Tiêu chí A", "description": "Mô tả tiêu chí A đủ dài để hợp lệ",
         "max_points": 2.0, "allowed_tick_values": [0, 150, 200], "target": "alpha",
         "benchmark_exemplars": ["alpha"]},
        {"id": "crit_b", "name": "Tiêu chí B", "description": "Mô tả tiêu chí B đủ dài để hợp lệ",
         "max_points": 3.0, "allowed_tick_values": [0, 200, 300], "target": "beta",
         "benchmark_exemplars": ["beta"]},
    ],
}


def _criteria(rubric):
    return {item["id"]: item for item in rubric["criteria"]}


def _raw(rubric, awards, answer, quotes):
    expected = _criteria(rubric)
    criteria = []
    total = Decimal("0")
    for criterion_id, awarded, quote in zip(expected, awards, quotes):
        value = quote or ""
        criteria.append({"criterion_id": criterion_id, "awarded_points": awarded,
                         "max_points": expected[criterion_id]["max_points"],
                         "reasoning": "Kiểm tra số học chính xác.", "evidence_quote": value,
                         "status": REQUIRES_REVIEW, "proposed_ticks": None, "authoritative": False})
        total += Decimal(str(awarded))
    return {"total_score": float(total), "max_score": float(rubric["total_max_score"]),
            "criteria_scores": criteria, "detected_misconceptions": [],
            "feedback_text": "Đề xuất cần giáo viên xác nhận.", "confidence_score": 0.5,
            "confidence_kind": "diagnostic_not_probability", "confidence_calibrated": False,
            "requires_review": True}


def _expect_domain_error(callback, code):
    try:
        callback()
    except DomainError as error:
        assert error.code == code, (error.code, code)
        return error
    raise AssertionError(f"expected DomainError {code}")


def _deterministic():
    from khtn.application.assessment_scoring import scoring_dispatch

    settings = SimpleNamespace(mode="synthetic", assessment_semantic_scoring_enabled=False,
                               assessment_model_scoring_enabled=False, library_provider_url="")
    infer, provenance = scoring_dispatch(settings, rubric=RUBRIC)
    assert infer is deterministic_infer, infer
    assert provenance == PROVENANCE_RULE, provenance
    assert snap_fraction(0.75, 2.0, [0, 150, 200]) == 1.5
    assert snap_fraction(Decimal("2") / Decimal("3"), 3.0, [0, 200, 300]) == 2.0
    assert derived_total_score([150, 200], TICK_SCALE) == 3.5
    answer = "alpha beta"
    raw = _raw(RUBRIC, [1.5, 2.0], answer, ["alpha", "beta"])
    validated = validate_scoring_output(raw, RUBRIC, answer=answer, answer_sha256=answer_sha256(answer))
    assert validated["total_score"] == 3.5, validated["total_score"]
    assert validated["max_score"] == 5.0, validated["max_score"]
    assert [row["awarded_points"] for row in validated["criteria_scores"]] == [1.5, 2.0]
    drift = copy.deepcopy(raw)
    drift["total_score"] = 3.499999999999
    _expect_domain_error(lambda: validate_scoring_output(drift, RUBRIC, answer=answer), "SCORING_SUM")
    first = validate_scoring_output(raw, RUBRIC, answer=answer)
    second = validate_scoring_output(raw, RUBRIC, answer=answer)
    assert first == second, (first, second)
    emit("api-trace", "deterministic", {"route": provenance, "total_score": validated["total_score"]})


def _local_semantic():
    from ml.scoring_model import RubricSemanticScorer

    root = Path(__file__).resolve().parents[2]
    scorer = RubricSemanticScorer.load_v2(root / ".local/models/scoring-nli-v4-explicit-v2", mode="hybrid")
    assert scorer is not None
    criterion = {"id": "crit_components", "name": "Thành phần", "target": "alpha beta gamma delta",
                 "max_points": 1.0, "allowed_tick_values": [0, 25, 50, 75, 100],
                 "components": [{"id": "a", "target": "alpha", "weight": 25},
                                {"id": "b", "target": "beta", "weight": 25},
                                {"id": "c", "target": "gamma", "weight": 25},
                                {"id": "d", "target": "delta", "weight": 25}]}
    rubric = {"criteria": [criterion], "tick_scale": TICK_SCALE, "total_max_score": 1.0}
    answer = "alpha beta"
    expected_ticks = component_ticks(criterion, ["a", "b"], tick_scale=TICK_SCALE)
    raw = scorer.infer({}, rubric, answer)
    assert raw["provenance"] == PROVENANCE_MODEL, raw.get("provenance")
    row = raw["criteria_scores"][0]
    assert row["awarded_points"] == expected_ticks / TICK_SCALE, (row["awarded_points"], expected_ticks)
    validated = validate_scoring_output(raw, rubric, answer=answer)
    assert validated["criteria_scores"][0]["awarded_points"] == expected_ticks / TICK_SCALE
    assert validated["total_score"] == expected_ticks / TICK_SCALE
    assert validated["criteria_scores"][0]["evidence_quote"] == "alpha beta"
    emit("worker-trace", "local_semantic", {"ticks": expected_ticks,
                                            "awarded": validated["total_score"]})


def _provider_fixture():
    from unittest.mock import patch

    from khtn.application import assessment_scoring, llm_boundary

    answer = "alpha beta"
    content = json.dumps(_raw(RUBRIC, [1.5, 2.0], answer, ["alpha", "beta"]))
    body = {"model": "fixture-model-v1",
            "choices": [{"finish_reason": "stop", "message": {"content": content}}]}

    class _Response:
        status_code = 200

        def json(self):
            return body

    class _Client:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, *args, **kwargs):
            return _Response()

    settings = SimpleNamespace(mode="production", assessment_model_scoring_enabled=True,
                               assessment_semantic_scoring_enabled=False,
                               library_provider_url="https://provider.invalid/score",
                               library_provider_model="fixture-model-v1",
                               library_provider_timeout_seconds=5,
                               library_provider_key=SecretStr("fixture-key"))
    with patch.object(llm_boundary.httpx, "Client", _Client):
        infer, provenance = assessment_scoring.scoring_dispatch(settings, rubric=RUBRIC)
        assert provenance == PROVENANCE_MODEL, provenance
        raw = infer({}, RUBRIC, answer)
        assert raw["total_score"] == 3.5, raw
        validated = validate_scoring_output(raw, RUBRIC, answer=answer)
        assert validated["total_score"] == 3.5
        assert [row["awarded_points"] for row in validated["criteria_scores"]] == [1.5, 2.0]
    disabled = SimpleNamespace(mode="production", assessment_model_scoring_enabled=False,
                               assessment_semantic_scoring_enabled=False,
                               library_provider_url="https://provider.invalid/score",
                               library_provider_model="fixture-model-v1",
                               library_provider_timeout_seconds=5,
                               library_provider_key=SecretStr("fixture-key"))
    infer_disabled, provenance_disabled = assessment_scoring.scoring_dispatch(disabled, rubric=RUBRIC)
    assert provenance_disabled == PROVENANCE_RULE, provenance_disabled
    assert infer_disabled is deterministic_infer, infer_disabled
    emit("api-trace", "provider_fixture", {"provenance": provenance, "total_score": 3.5})


def _nonfinite_bounds():
    answer = "alpha beta"
    raw = _raw(RUBRIC, [1.5, 2.0], answer, ["alpha", "beta"])
    validate_scoring_output(raw, RUBRIC, answer=answer)
    cases = []
    nan_award = copy.deepcopy(raw)
    nan_award["criteria_scores"][0]["awarded_points"] = float("nan")
    cases.append((nan_award, "SCORING_SCHEMA"))
    inf_total = copy.deepcopy(raw)
    inf_total["total_score"] = float("inf")
    cases.append((inf_total, "SCORING_SCHEMA"))
    over = copy.deepcopy(raw)
    over["criteria_scores"][0]["awarded_points"] = 2.5
    over["total_score"] = 4.5
    cases.append((over, "SCORING_BOUNDS"))
    negative = copy.deepcopy(raw)
    negative["criteria_scores"][1]["awarded_points"] = -0.5
    negative["total_score"] = 1.0
    cases.append((negative, "SCORING_BOUNDS"))
    bad_confidence = copy.deepcopy(raw)
    bad_confidence["confidence_score"] = 1.5
    cases.append((bad_confidence, "SCORING_SCHEMA"))
    for payload, code in cases:
        _expect_domain_error(lambda payload=payload: validate_scoring_output(payload, RUBRIC, answer=answer), code)
    accepted = validate_scoring_output(raw, RUBRIC, answer=answer)
    assert accepted["total_score"] == 3.5
    emit("api-trace", "nonfinite_bounds", {"rejected": [code for _, code in cases]})


def _evidence_spans():
    rubric = {"tick_scale": TICK_SCALE, "total_max_score": 2.0,
              "criteria": [{"id": "crit_a", "name": "Tiêu chí A",
                            "description": "Mô tả tiêu chí A đủ dài để hợp lệ", "max_points": 2.0,
                            "allowed_tick_values": [0, 150, 200], "target": "khối lượng",
                            "benchmark_exemplars": ["Khối lượng các chất được bảo toàn"]}]}
    answer = "Khối lượng các chất được bảo toàn trong bình kín."
    quote = "Khối lượng các chất được bảo toàn"
    anchor = find_anchor(answer, quote)
    assert anchor is not None and answer[anchor["start"]:anchor["end"]] == quote
    valid = _raw(rubric, [1.5], answer, [quote])
    validated = validate_scoring_output(valid, rubric, answer=answer, answer_sha256=answer_sha256(answer))
    assert validated["criteria_scores"][0]["evidence_anchor"] == anchor
    assert validate_anchor(answer, quote, anchor["start"], anchor["end"]) == anchor
    fabricated = _raw(rubric, [1.5], answer, ["trích dẫn không tồn tại trong bài làm"])
    _expect_domain_error(lambda: validate_scoring_output(fabricated, rubric, answer=answer), "SCORING_ANCHOR")
    absent = _raw(rubric, [1.5], answer, [""])
    _expect_domain_error(lambda: validate_scoring_output(absent, rubric, answer=answer), "SCORING_EVIDENCE")
    offset = _raw(rubric, [1.5], answer, [quote])
    offset["criteria_scores"][0]["evidence_start"] = 0
    offset["criteria_scores"][0]["evidence_end"] = 1
    _expect_domain_error(lambda: validate_scoring_output(offset, rubric, answer=answer), "SCORING_ANCHOR")
    _expect_domain_error(lambda: validate_anchor(answer, quote, 0, len(answer) + 1), "SCORING_ANCHOR")
    emit("api-trace", "evidence_spans", {"anchor": anchor})


def _uncertain_review():
    from ml.scoring_model import decide_from_probabilities

    fraction, status = decide_from_probabilities(0.5, 0.3, 0.05)
    assert status == REQUIRES_REVIEW, status
    assert 0.0 < fraction < 1.0, fraction
    empty_fraction, empty_status = decide_from_probabilities(0.05, 0.1, 0.0)
    assert empty_status == "INSUFFICIENT", empty_status
    assert empty_fraction == 0.0, empty_fraction
    rubric = {"tick_scale": TICK_SCALE, "total_max_score": 2.0,
              "criteria": [{"id": "crit_a", "name": "Tiêu chí A",
                            "description": "Mô tả tiêu chí A đủ dài để hợp lệ", "max_points": 2.0,
                            "allowed_tick_values": [0, 150, 200], "target": "quang hợp tạo ra khí oxi",
                            "benchmark_exemplars": ["quang hợp tạo ra khí oxi"]}]}
    answer = "Có lẽ quang hợp tạo ra khí oxi."
    raw = deterministic_infer({}, rubric, answer)
    row = raw["criteria_scores"][0]
    assert row["status"] == REQUIRES_REVIEW, row["status"]
    assert row["authoritative"] is False and row["proposed_ticks"] is None, row
    submission = {"id": "q08-uncertain", "question_snapshot": {}, "rubric_snapshot": rubric,
                  "answer_text": answer}
    evaluated = evaluate_submission(None, submission, infer=deterministic_infer, provenance=PROVENANCE_RULE)
    assert evaluated["scoring_source"] == PROVENANCE_RULE, evaluated["scoring_source"]
    assert evaluated["state"] == "PENDING_REVIEW", evaluated["state"]
    assert evaluated["requires_review"] is True, evaluated
    assert all(item["authoritative"] is False for item in evaluated["criteria_scores"])
    from khtn.domain.semantic_evaluator import auto_approve

    assert auto_approve(evaluated, True) is False
    emit("api-trace", "uncertain_review", {"status": row["status"], "state": evaluated["state"]})


def _scale20_quarter():
    assert derived_total_score([10, 20], 20) == 1.5
    assert derived_total_score([5], 20) == 0.25
    allowed = [0, 5, 10, 15, 20, 25, 30, 35, 40]
    assert snap_fraction(0.125, 2.0, allowed, tick_scale=20) == 0.25
    assert snap_fraction(0.3, 2.0, [0, 10, 20, 30, 40], tick_scale=20) == 0.5
    assert snap_fraction(0.3, 2.0, [0, 10, 20, 30, 40]) == 0.4
    criterion = {"id": "crit_a", "max_points": 2.0, "allowed_tick_values": allowed,
                 "components": [{"id": f"c{index}", "target": f"t{index}", "weight": 5}
                                for index in range(8)]}
    ticks = component_ticks(criterion, ["c0"], tick_scale=20)
    assert ticks == 5, ticks
    assert derived_total_score([ticks], 20) == 0.25
    partial = component_ticks(criterion, ["c0", "c2"], tick_scale=20)
    assert partial == 10, partial
    assert derived_total_score([partial], 20) == 0.5
    emit("api-trace", "scale20_quarter", {"quarter_points": 0.25, "total": 1.5})


def _scale100():
    assert derived_total_score([50, 100], TICK_SCALE) == 1.5
    assert snap_fraction(0.75, 2.0, [0, 50, 100, 150, 200]) == 1.5
    assert snap_fraction(Decimal("2") / Decimal("3"), 3.0, [0, 100, 200, 300]) == 2.0
    criterion = {"id": "crit_a", "max_points": 1.0,
                 "allowed_tick_values": [0, 25, 50, 75, 100],
                 "components": [{"id": "a", "target": "alpha", "weight": 25},
                                {"id": "b", "target": "beta", "weight": 25},
                                {"id": "c", "target": "gamma", "weight": 25},
                                {"id": "d", "target": "delta", "weight": 25}]}
    assert component_ticks(criterion, ["a"], tick_scale=TICK_SCALE) == 25
    assert component_ticks(criterion, ["a", "b"], tick_scale=TICK_SCALE) == 50
    assert derived_total_score([50, 100], TICK_SCALE) == 1.5
    answer = "alpha beta"
    raw = _raw(RUBRIC, [1.5, 2.0], answer, ["alpha", "beta"])
    validated = validate_scoring_output(raw, RUBRIC, answer=answer)
    assert validated["total_score"] == 3.5 and validated["max_score"] == 5.0
    assert [Decimal(str(row["awarded_points"])) for row in validated["criteria_scores"]] == [
        Decimal("1.5"), Decimal("2.0")]
    emit("api-trace", "scale100", {"total": 3.5, "scale": TICK_SCALE})


def _ties_lower():
    assert snap_fraction(0.375, 2.0, [0, 50, 100, 150, 200]) == 0.5
    assert snap_fraction(0.25, 3.0, [0, 50, 100, 150, 200, 250, 300]) == 0.5
    criterion = {"id": "crit_a", "max_points": 1.0, "allowed_tick_values": [0, 50, 100],
                 "components": [{"id": "a", "target": "alpha", "weight": 75},
                                {"id": "b", "target": "beta", "weight": 25}]}
    assert component_ticks(criterion, ["a"], tick_scale=TICK_SCALE) == 50
    assert component_ticks(criterion, ["b"], tick_scale=TICK_SCALE) == 0
    criterion20 = {"id": "crit_a", "max_points": 0.5, "allowed_tick_values": [0, 5, 10],
                   "components": [{"id": "a", "target": "alpha", "weight": 2.5},
                                  {"id": "b", "target": "beta", "weight": 7.5}]}
    assert component_ticks(criterion20, ["a"], tick_scale=20) == 0
    assert component_ticks(criterion20, ["b"], tick_scale=20) == 5
    assert snap_fraction(0.0625, 2.0, [0, 5, 10, 20, 40], tick_scale=20) == 0.0
    emit("api-trace", "ties_lower", {"scale100": 50, "scale20": 0})


def _fetch(dsn, sql, params=()):
    with psycopg.connect(dsn, row_factory=dict_row) as connection:
        return connection.execute(sql, params).fetchone()


def _valid_control():
    api_trace = []
    with pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        question_response = client.post(
            "/api/v1/questions",
            json={"concept_id": "KHTN8.CHEM.MASS_CONSERVATION", "title": "Bảo toàn khối lượng",
                  "prompt": "Giải thích định luật bảo toàn khối lượng trong phản ứng xảy ra trong bình kín.",
                  "expected_outcome": "Nêu và vận dụng được định luật bảo toàn khối lượng.",
                  "difficulty_level": "STANDARD",
                  "rubric": {"criteria": [
                      {"id": "crit_law", "name": "Phát biểu định luật", "max_points": 2.0,
                       "description": "Phát biểu khối lượng các chất được bảo toàn trong phản ứng kín",
                       "benchmark_exemplars": ["Khối lượng các chất phản ứng bằng khối lượng sản phẩm"]},
                      {"id": "crit_apply", "name": "Vận dụng tính toán", "max_points": 3.0,
                       "description": "Áp dụng định luật để giải thích hoặc tính khối lượng chất",
                       "benchmark_exemplars": ["Khối lượng sản phẩm bằng tổng khối lượng chất tham gia"]}]}},
            headers={"Idempotency-Key": "q08-valid-q"})
        assert question_response.status_code == 201, question_response.text
        api_trace.append({"method": "POST", "path": "/api/v1/questions", "status": 201})
        question = question_response.json()
        assignment_response = client.post(
            "/api/v1/assessment/assignments",
            json={"class_id": str(CLASS_8A1), "title": "Bài tập KHTN", "question_ids": [question["id"]],
                  "allow_late_submissions": False},
            headers={"Idempotency-Key": "q08-valid-a"})
        assert assignment_response.status_code == 201, assignment_response.text
        api_trace.append({"method": "POST", "path": "/api/v1/assessment/assignments", "status": 201})
        assignment = assignment_response.json()
        login(client, "student-stu-001")
        submission_response = submit(client, assignment["id"], question["id"], ANSWER, key="q08-valid-s")
        assert submission_response.status_code == 201, submission_response.text
        api_trace.append({"method": "POST", "path": "/api/v1/assignments/{id}/submit", "status": 201})
        submission_id = submission_response.json()["submission_id"]
        worker_result = score_now(app)
        assert worker_result["state"] == "SCORED", worker_result
        login(client, "teacher-khtn")
        detail = client.get(f"/api/v1/submissions/{submission_id}")
        assert detail.status_code == 200, detail.text
        api_trace.append({"method": "GET", "path": f"/api/v1/submissions/{submission_id}", "status": 200})
        evaluation = _fetch(dsn, "SELECT * FROM student_evaluations WHERE tenant_id=%s AND submission_id=%s",
                            (TENANT, UUID(submission_id)))
        intent = _fetch(dsn, "SELECT status,attempts,lease_until FROM outbox_scoring_intents "
                             "WHERE tenant_id=%s AND submission_id=%s", (TENANT, UUID(submission_id)))
        assert evaluation is not None, "evaluation missing"
        assert evaluation["state"] == "PENDING_REVIEW", evaluation["state"]
        assert evaluation["scoring_source"] == PROVENANCE_RULE, evaluation["scoring_source"]
        criteria = evaluation["criteria_scores"]
        assert criteria, criteria
        awarded = [Decimal(str(item["awarded_points"])) for item in criteria]
        assert all(Decimal("0") <= value <= Decimal(str(item["max_points"])) for value, item in zip(awarded, criteria))
        assert all(Decimal(str(item["awarded_points"])).is_finite() for item in criteria)
        assert Decimal(str(evaluation["total_score"])) == sum(awarded, Decimal("0")), (evaluation["total_score"], awarded)
        assert float(evaluation["max_score"]) == 5.0, evaluation["max_score"]
        assert float(evaluation["total_score"]) > 0.0, evaluation["total_score"]
        anchored = 0
        for item in criteria:
            quote = item["evidence_quote"]
            if quote:
                assert ANSWER[item["evidence_anchor"]["start"]:item["evidence_anchor"]["end"]] == quote, item
                anchored += 1
        assert anchored >= 1, criteria
        assert float(worker_result["score"]) == float(evaluation["total_score"])
        assert intent is not None and intent["status"] == "COMPLETED", intent
        emit("api-trace", "valid_control", api_trace)
        emit("db-readback", "valid_control", {"total_score": float(evaluation["total_score"]),
                                              "max_score": float(evaluation["max_score"]),
                                              "state": evaluation["state"],
                                              "scoring_source": evaluation["scoring_source"],
                                              "criteria": [{"criterion_id": item["criterion_id"],
                                                            "awarded_points": item["awarded_points"]}
                                                           for item in criteria]})
        emit("worker-trace", "valid_control", worker_result)
        emit("process-identity", "valid_control", {"pid": os.getpid(), "host": socket.gethostname(),
                                                   "build_version": app.state.settings.build_version,
                                                   "deployment_id": app.state.settings.deployment_id,
                                                   "tenant_id": str(TENANT)})
        emit("lease-event", "valid_control", {"status": intent["status"], "attempts": intent["attempts"],
                                              "lease_until": str(intent["lease_until"])})


CASES: dict[str, Callable[[], None]] = {
    "deterministic": _deterministic,
    "local_semantic": _local_semantic,
    "provider_fixture": _provider_fixture,
    "nonfinite_bounds": _nonfinite_bounds,
    "evidence_spans": _evidence_spans,
    "uncertain_review": _uncertain_review,
    "scale20_quarter": _scale20_quarter,
    "scale100": _scale100,
    "ties_lower": _ties_lower,
    "valid_control": _valid_control,
}
