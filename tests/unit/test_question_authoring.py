import pytest

from khtn.domain.assessment_authoring import validate_rubric
from khtn.domain.errors import DomainError


def criterion(**overrides):
    base = {"id": "crit_1", "name": "Tiêu chí một", "max_points": 3.0,
            "description": "Mô tả đủ dài cho tiêu chí", "benchmark_exemplars": ["Câu trả lời mẫu"]}
    base.update(overrides)
    return base


def test_valid_rubric_sums_points():
    result = validate_rubric({"criteria": [criterion(), criterion(id="crit_2", max_points=2.0)],
                              "misconceptions": [{"code": "UNIT_ERROR", "name": "Sai đơn vị", "deduction_guideline": "Trừ 1"}]})
    assert result["total_max_score"] == 5.0


@pytest.mark.parametrize("points", [0, -1, 0.4, 51, True, "3"])
def test_rubric_rejects_invalid_points(points):
    with pytest.raises(DomainError) as error:
        validate_rubric({"criteria": [criterion(max_points=points)]})
    assert error.value.code == "RUBRIC_POINTS"


def test_rubric_requires_criteria():
    with pytest.raises(DomainError) as error:
        validate_rubric({"criteria": []})
    assert error.value.code == "RUBRIC_CRITERIA"


def test_rubric_requires_exemplars_and_description():
    with pytest.raises(DomainError) as error:
        validate_rubric({"criteria": [criterion(benchmark_exemplars=[])]})
    assert error.value.code == "RUBRIC_EXEMPLARS"
    with pytest.raises(DomainError) as error:
        validate_rubric({"criteria": [criterion(description="x")]})
    assert error.value.code == "RUBRIC_DESCRIPTION"


def test_rubric_rejects_duplicate_criterion_ids():
    with pytest.raises(DomainError) as error:
        validate_rubric({"criteria": [criterion(), criterion()]})
    assert error.value.code == "RUBRIC_CRITERION_DUPLICATE"


def test_rubric_rejects_bad_misconception_code():
    with pytest.raises(DomainError) as error:
        validate_rubric({"criteria": [criterion()],
                         "misconceptions": [{"code": "bad code", "name": "Sai", "deduction_guideline": "x"}]})
    assert error.value.code == "RUBRIC_MISCONCEPTION_CODE"
