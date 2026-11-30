import pytest

from khtn.domain.assessment_authoring import validate_rubric
from khtn.domain.errors import DomainError
from khtn.domain.curriculum_graph import validate_graph


def _criterion(**extra):
    return {
        "id": "crit_choice", "name": "Chọn đáp án", "max_points": 1,
        "description": "Chọn phương án đúng trong danh sách.",
        "benchmark_exemplars": ["A"], "item_type": "MCQ", "target": "A",
        "choices": [{"id": "A", "text": "Một"}, {"id": "B", "text": "Hai"}],
        **extra,
    }


def test_malformed_choices_are_rejected_by_domain_validation():
    with pytest.raises(DomainError) as error:
        validate_rubric({"criteria": [_criterion(choices=[{"id": "A", "text": "Một"},
                                                           {"id": "A", "text": "Trùng"}])]})
    assert error.value.code == "RUBRIC_CHOICES"


def test_one_character_choice_ids_remain_valid():
    result = validate_rubric({"criteria": [_criterion()]})
    assert result["criteria"][0]["choices"][0]["id"] == "A"


def test_true_false_does_not_require_mcq_choices():
    result = validate_rubric({"criteria": [{
        "id": "crit_truth", "name": "Đúng hay sai", "max_points": 1,
        "description": "Chọn đúng hoặc sai cho mệnh đề.",
        "benchmark_exemplars": ["Đúng"], "item_type": "TRUE_FALSE", "target": "true",
    }]})
    assert result["criteria"][0]["item_type"] == "TRUE_FALSE"


def test_true_false_requires_boolean_target():
    with pytest.raises(DomainError) as error:
        validate_rubric({"criteria": [{
            "id": "crit_truth", "name": "Đúng hay sai", "max_points": 1,
            "description": "Chọn đúng hoặc sai cho mệnh đề.",
            "benchmark_exemplars": ["Đúng"], "item_type": "TRUE_FALSE", "target": "maybe",
        }]})
    assert error.value.code == "RUBRIC_TARGET"


def test_graph_limit_is_fail_closed_before_cycle_work():
    with pytest.raises(DomainError) as error:
        validate_graph(["a"], [["a", "a"]] * 50001)
    assert error.value.code == "GRAPH_LIMIT_EXCEEDED"
