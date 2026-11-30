from decimal import Decimal

from khtn.domain.assessment_common import MASTERY_SUCCESS_THRESHOLD, MAX_GRAPH_TRAVERSAL_DEPTH
from khtn.domain.knowledge_diagnostics import _ratio, deficient


def test_traversal_depth_is_bounded():
    assert MAX_GRAPH_TRAVERSAL_DEPTH == 4


def test_ratio_handles_zero_maximum():
    assert _ratio(0, 0) == Decimal("0")
    assert _ratio(3, 4) == Decimal("0.750")


def test_deficient_for_missing_and_low_mastery():
    assert deficient(None) is False
    assert deficient({"mastery_score": None, "evidence_band": "UNKNOWN"}) is False
    assert deficient({"mastery_score": MASTERY_SUCCESS_THRESHOLD - Decimal("0.1"), "evidence_band": "CORROBORATED"}) is True
    assert deficient({"mastery_score": Decimal("0.9"), "evidence_band": "CONFLICTED"}) is True
    assert deficient({"mastery_score": Decimal("0.9"), "evidence_band": "CORROBORATED"}) is False
