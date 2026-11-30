from types import SimpleNamespace

import pytest

from khtn.domain.assessment_authoring import validate_rubric
from khtn.domain.errors import DomainError
from khtn.application.assessment_scoring import scoring_dispatch
from tests.integration._assessment import question_body


def semantic_rubric():
    value = question_body()["rubric"]
    value["tick_scale"] = 100
    value["credit_allocation_policy"] = "INDEPENDENT_CRITERIA"
    for criterion in value["criteria"]:
        criterion.update(
            evaluator_kind="SEMANTIC_RUBRIC",
            tick_scale=100,
            maximum_ticks=500,
            score_basis="ORDINAL_LEVEL",
            score_levels=[
                {
                    "id": "missing",
                    "ticks": 0,
                    "description": "Chưa có minh chứng",
                    "evidence_condition": "OMISSION",
                },
                {
                    "id": "full",
                    "ticks": 500,
                    "description": "Đáp ứng tiêu chí",
                    "evidence_condition": "SUPPORT",
                },
            ],
        )
    return value


def test_new_policy_persists_without_legacy_dispatch():
    value = semantic_rubric()
    normalized = validate_rubric(value)
    assert normalized["schema_version"] == "persisted-criterion-v3"
    assert normalized["credit_allocation_policy"] == "INDEPENDENT_CRITERIA"
    assert normalized["criteria"][0]["score_levels"] == value["criteria"][0]["score_levels"]
    settings = SimpleNamespace(assessment_semantic_scoring_enabled=True)
    # Reject before loading a local checkpoint or calling an injected legacy scorer.
    caller, _ = scoring_dispatch(
        settings, infer=lambda *args: pytest.fail("legacy invoked"), rubric=normalized
    )
    with pytest.raises(DomainError) as error:
        caller({}, normalized, "Bài làm hợp lệ")
    assert error.value.code == "SCORING_PROPOSAL_ROUTE_REQUIRED"


def test_new_policy_requires_consistent_tick_scale():
    value = semantic_rubric()
    value["criteria"][0]["tick_scale"] = 10
    with pytest.raises(DomainError):
        validate_rubric(value)


def test_legacy_rubric_keeps_schema():
    assert validate_rubric(question_body()["rubric"])["schema_version"] == "persisted-criterion-v2"
