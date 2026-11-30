import pytest

from khtn.domain.errors import DomainError
from khtn.domain.scoring_contract import ERROR_KINDS
from khtn.domain.scoring_quality import propose_criterion
from khtn.domain.scoring_validator import validate_scoring_output
from khtn.domain.semantic_evaluator import deterministic_infer


RUBRIC = {
    "total_max_score": 1.0,
    "criteria": [{
        "id": "c1",
        "name": "Bảo toàn khối lượng",
        "description": "Khối lượng các chất được bảo toàn trong phản ứng kín",
        "target": "Khối lượng các chất được bảo toàn trong phản ứng kín",
        "max_points": 1.0,
    }],
}


def test_zero_score_has_grounded_unicode_anchor_and_supported_tag():
    answer = "🧪 Khối lượng các chất không được bảo toàn trong bình kín."
    result = deterministic_infer({}, RUBRIC, answer)
    item = result["criteria_scores"][0]
    assert item["awarded_points"] == 0.0
    assert item["error_kind"] in ERROR_KINDS
    quote = item["evidence_quote"]
    anchor = item["evidence_anchor"]
    assert quote and answer[anchor["start"]:anchor["end"]] == quote


def test_partial_score_has_grounded_quote_and_tag():
    criterion = {
        "id": "c1", "name": "Định luật", "target": "Định luật gồm bảo toàn và chuyển hóa",
        "description": "Định luật gồm bảo toàn và chuyển hóa", "max_points": 1.0,
    }
    proposal = propose_criterion(criterion, "Định luật gồm bảo toàn.")
    assert 0 < proposal["awarded_points"] < 1
    assert proposal["evidence_quote"]
    assert proposal["error_kind"] in ERROR_KINDS


def test_unsupported_error_tag_is_rejected():
    raw = deterministic_infer({}, RUBRIC, "Khối lượng các chất không được bảo toàn.")
    raw["criteria_scores"][0]["error_kind"] = "AUTOMATIC_DIAGNOSIS"
    with pytest.raises(DomainError) as error:
        validate_scoring_output(raw, RUBRIC, answer="Khối lượng các chất không được bảo toàn.")
    assert error.value.code == "SCORING_ERROR_KIND"


def test_nonempty_zero_score_cannot_drop_evidence():
    raw = deterministic_infer({}, RUBRIC, "Khối lượng các chất không được bảo toàn.")
    raw["criteria_scores"][0]["evidence_quote"] = ""
    raw["criteria_scores"][0]["evidence_anchor"] = None
    with pytest.raises(DomainError) as error:
        validate_scoring_output(raw, RUBRIC, answer="Khối lượng các chất không được bảo toàn.")
    assert error.value.code == "SCORING_EVIDENCE"
