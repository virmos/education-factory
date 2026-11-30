"""Frozen score scales constrain teacher corrections without rounding authority."""
import pytest
from khtn.domain.evaluation_review import _apply_criteria
from khtn.domain.errors import DomainError


def test_review_uses_frozen_scale_and_allowed_values():
    row = {'criteria_scores': [{'criterion_id': 'crit_a', 'awarded_points': 1,
                                'max_points': 1, 'proposed_ticks': 4}]}
    rubric = {'criteria': [{'id': 'crit_a', 'tick_scale': 4,
                            'allowed_tick_values': [0, 1, 3, 4]}]}
    corrected = _apply_criteria(row, [{'criterion_id': 'crit_a', 'awarded_points': .25,
                                      'score_ticks': 1}], rubric=rubric)
    assert corrected[0]['proposed_ticks'] == 1
    assert corrected[0]['tick_scale'] == 4
    assert row['criteria_scores'][0]['proposed_ticks'] == 4
    with pytest.raises(DomainError) as rejected:
        _apply_criteria(row, [{'criterion_id': 'crit_a', 'awarded_points': .5}], rubric=rubric)
    assert rejected.value.code == 'REVIEW_TICKS'
