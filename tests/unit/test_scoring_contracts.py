from decimal import Decimal

import pytest

from khtn.domain.errors import DomainError
from khtn.domain.scoring_contract import (
    CONTRADICTED,
    INSUFFICIENT,
    PROPOSAL_STATUSES,
    PROVENANCE_RULE,
    SUPPORTED,
    evaluate_numeric,
    find_anchor,
    sum_ticks,
    trusted_mastery,
    validate_anchor,
    validate_ticks,
)
from khtn.domain.scoring_validator import validate_scoring_output
from khtn.domain.semantic_evaluator import auto_approve, deterministic_infer, evaluate_submission
from tests.unit.test_prompt_injection_defense import RUBRIC

EMPTY_RUBRIC = {"total_max_score": 10.0,
                "criteria": [{"id": "x", "name": "a", "description": "", "max_points": 10.0}]}


def _raw(quote="", awarded=0.0, answer="Khối lượng các chất được bảo toàn"):
    payload = deterministic_infer({}, RUBRIC, answer)
    payload["criteria_scores"][0]["evidence_quote"] = quote
    payload["criteria_scores"][0]["awarded_points"] = awarded
    payload["total_score"] = awarded
    return payload


def test_empty_terms_and_blank_answer_are_not_full_credit():
    empty = deterministic_infer({}, EMPTY_RUBRIC, "")
    assert empty["total_score"] == 0.0
    assert empty["criteria_scores"][0]["awarded_points"] == 0.0
    assert empty["criteria_scores"][0]["status"] == INSUFFICIENT
    assert empty["criteria_scores"][0]["proposed_ticks"] is None
    blank = deterministic_infer({}, RUBRIC, "")
    assert blank["total_score"] == 0.0


def test_lexical_result_is_never_model_and_never_authoritative():
    draft = deterministic_infer({}, RUBRIC, "Khối lượng các chất được bảo toàn")
    assert all(item["authoritative"] is False for item in draft["criteria_scores"])
    assert all(item["status"] in PROPOSAL_STATUSES for item in draft["criteria_scores"])
    assert all(item["proposed_ticks"] is None for item in draft["criteria_scores"])
    evaluated = evaluate_submission(None, {"question_snapshot": {}, "rubric_snapshot": RUBRIC,
                                           "answer_text": "Khối lượng các chất được bảo toàn"})
    assert evaluated["scoring_source"] == PROVENANCE_RULE
    assert evaluated["state"] == "PENDING_REVIEW"
    assert evaluated["requires_review"] is True
    assert auto_approve(evaluated, True) is False


def test_negated_statement_remains_reviewable_not_auto_awarded():
    evaluated = evaluate_submission(None, {"question_snapshot": {}, "rubric_snapshot": RUBRIC,
                                           "answer_text": "Khối lượng các chất không được bảo toàn"})
    assert evaluated["scoring_source"] == PROVENANCE_RULE
    assert evaluated["requires_review"] is True
    assert auto_approve(evaluated, True) is False


def test_points_require_evidence_quote():
    with pytest.raises(DomainError) as error:
        validate_scoring_output(_raw(quote="", awarded=5.0), RUBRIC, answer="Khối lượng các chất được bảo toàn")
    assert error.value.code == "SCORING_EVIDENCE"


def test_validator_rejects_fabricated_quote():
    payload = _raw(quote="This text does not occur in the answer.", awarded=0.0)
    with pytest.raises(DomainError) as error:
        validate_scoring_output(payload, RUBRIC, answer="Khối lượng các chất được bảo toàn")
    assert error.value.code == "SCORING_ANCHOR"


def test_validator_binds_exact_offsets_and_hash():
    answer = "Khối lượng các chất được bảo toàn trong bình kín."
    quote = "Khối lượng các chất được bảo toàn"
    anchor = find_anchor(answer, quote)
    assert anchor["start"] == 0 and anchor["end"] == len(quote)
    assert answer[anchor["start"]:anchor["end"]] == quote
    payload = validate_scoring_output(_raw(quote=quote, awarded=10.0, answer=answer), RUBRIC, answer=answer,
                                      answer_sha256=anchor["answer_sha256"])
    assert payload["criteria_scores"][0]["evidence_anchor"] == anchor
    item = _raw(quote=quote, awarded=10.0, answer=answer)["criteria_scores"][0]
    item["evidence_start"], item["evidence_end"] = 1, len(quote) + 1
    with pytest.raises(DomainError) as error:
        validate_scoring_output({**_raw(answer=answer), "criteria_scores": [item]}, RUBRIC, answer=answer)
    assert error.value.code == "SCORING_ANCHOR"


def test_anchor_rejects_wrong_hash_and_out_of_range():
    answer = "Khối lượng bảo toàn."
    with pytest.raises(DomainError) as error:
        validate_anchor(answer, "Khối lượng", 0, 9, expected_sha256="a" * 64)
    assert error.value.code == "SCORING_ANCHOR"
    with pytest.raises(DomainError) as error:
        validate_anchor(answer, "Khối lượng", 0, 999)
    assert error.value.code == "SCORING_ANCHOR"


def test_anchor_uses_unicode_codepoint_offsets():
    answer = "Nước 💧 bay hơi: khối lượng bảo toàn."
    quote = "💧 bay hơi"
    anchor = find_anchor(answer, quote)
    assert answer[anchor["start"]:anchor["end"]] == quote
    assert validate_anchor(answer, quote, anchor["start"], anchor["end"]) == anchor


@pytest.mark.parametrize("value,field", [(float("nan"), "awarded_points"), (float("inf"), "total_score")])
def test_validator_rejects_non_finite_numbers(value, field):
    payload = _raw(quote="Khối lượng các chất được bảo toàn", awarded=10.0)
    if field == "awarded_points":
        payload["criteria_scores"][0]["awarded_points"] = value
    else:
        payload[field] = value
    with pytest.raises(DomainError) as error:
        validate_scoring_output(payload, RUBRIC, answer="Khối lượng các chất được bảo toàn")
    assert error.value.code == "SCORING_SCHEMA"
    assert error.value.status == 422


def test_numeric_unit_boundaries_and_dimensions():
    assert evaluate_numeric("200cm", 2, "m", "0.01", 0)["status"] == SUPPORTED
    assert evaluate_numeric("201cm", 2, "m", "0.01", 0)["status"] == SUPPORTED
    assert evaluate_numeric("202cm", 2, "m", "0.01", 0)["status"] == CONTRADICTED
    with pytest.raises(DomainError) as error:
        evaluate_numeric("200s", 2, "m", "0.01", 0)
    assert error.value.code == "SCORING_DIMENSION"
    with pytest.raises(DomainError) as error:
        evaluate_numeric("2", 2, "m", "0.01", 0)
    assert error.value.code == "SCORING_UNIT"
    with pytest.raises(DomainError) as error:
        evaluate_numeric("hai mét", 2, "m")
    assert error.value.code == "SCORING_NUMBER"


def test_ticks_sum_exactly_and_are_finite_integers():
    assert sum_ticks([150, 200, 400]) == 750
    assert validate_ticks(150, [100, 150, 200]) == 150
    with pytest.raises(DomainError):
        validate_ticks(155, [100, 150, 200])
    with pytest.raises(DomainError):
        sum_ticks([1.5])
    with pytest.raises(DomainError):
        sum_ticks([float("nan")])


def test_trusted_mastery_recency_unknown_and_canonical_replay():
    summary = trusted_mastery([{"total": 8, "maximum": 10, "submitted_at": 2, "event_id": "a"},
                               {"total": 2, "maximum": 10, "submitted_at": 1, "event_id": "b"}])
    assert summary["mastery_score"] == Decimal("0.533")
    assert summary["observed_attempts"] == 2
    empty = trusted_mastery([])
    assert empty["mastery_score"] is None and empty["evidence_band"] == "UNKNOWN"
    replay = trusted_mastery([{"total": 8, "maximum": 10, "submitted_at": 2, "event_id": "a"},
                              {"total": 8, "maximum": 10, "submitted_at": 2, "event_id": "a"}])
    assert replay["observed_attempts"] == 1
    retracted = [{"total": 8, "maximum": 10, "submitted_at": 2, "event_id": "a"},
                 {"total": 2, "maximum": 10, "submitted_at": 1, "event_id": "b", "retracted": True}]
    first = trusted_mastery(retracted)
    second = trusted_mastery(retracted)
    assert first == second
    assert first["observed_attempts"] == 1


def test_validator_enforces_answer_revision():
    payload = _raw(quote="Khối lượng các chất được bảo toàn", awarded=10.0)
    with pytest.raises(DomainError) as error:
        validate_scoring_output(payload, RUBRIC, answer="Khối lượng các chất được bảo toàn",
                                answer_revision="rev-1", expected_answer_revision="rev-2")
    assert error.value.code == "SCORING_ANCHOR"


def test_negated_proposal_is_marked_contradicted_for_the_gate():
    evaluated = evaluate_submission(None, {"id": "s1", "question_snapshot": {}, "rubric_snapshot": RUBRIC,
                                           "answer_text": "Khối lượng các chất KHÔNG được bảo toàn"})
    assert evaluated["semantic_state"] == CONTRADICTED
    assert evaluated["state"] == "PENDING_REVIEW"
    assert auto_approve(evaluated, True) is False


def test_evaluate_submission_rejects_revision_mismatch():
    submission = {"id": "sub-1", "question_snapshot": {}, "rubric_snapshot": RUBRIC,
                  "answer_text": "Khối lượng các chất được bảo toàn"}
    assert evaluate_submission(None, submission)["scoring_source"] == PROVENANCE_RULE
    mismatch = evaluate_submission(None, submission, expected_answer_revision="sub-other")
    assert mismatch["scoring_source"] == "FALLBACK"
    assert mismatch["fallback_reason"] == "SCORING_ANCHOR"
