"""The briefing must not add overlapping groups or call missing data success."""
import json
from pathlib import Path
import subprocess


def project(data):
    source = (Path(__file__).resolve().parents[2] / 'web/overview.js').read_text()
    script = f"""
      const module = await import('data:text/javascript,' + encodeURIComponent({json.dumps(source)}));
      console.log(JSON.stringify(module.summarizeAssessment({json.dumps(data)})));
    """
    result = subprocess.run(['node', '--input-type=module', '-e', script], capture_output=True, text=True, check=True)
    return json.loads(result.stdout)


def test_overlapping_groups_use_authoritative_union_and_cell_denominators():
    result = project({'roster': [{}, {}, {}], 'distinct_difficulty_union': 2, 'concepts': [
        {'question_id': 'q1', 'observed': 3, 'eligible': 3, 'difficulty': 2},
        {'question_id': 'q2', 'observed': 2, 'eligible': 3, 'difficulty': 1},
    ]})
    assert result['needsCheck'] == 2  # not the sum, 3
    assert result['observed'] == 5 and result['eligible'] == 6
    assert result['missingCells'] == 1 and result['coverage'] == 83
    assert result['priority']['question_id'] == 'q1'


def test_no_observations_are_unavailable_not_a_perfect_class():
    result = project({'roster': [], 'distinct_difficulty_union': 0, 'concepts': []})
    assert result['priority'] is None and result['coverage'] is None


def test_observed_without_difficulty_does_not_invent_priority():
    result = project({'roster': [{}], 'distinct_difficulty_union': 0, 'concepts': [
        {'question_id': 'q1', 'observed': 1, 'eligible': 1, 'difficulty': 0},
    ]})
    assert result['priority'] is None and result['coverage'] == 100


def test_malformed_counts_are_bounded_and_missing_data_is_safe():
    result = project({'roster': None, 'distinct_difficulty_union': 'not-a-count', 'concepts': [
        {'question_id': 'q1', 'observed': 9, 'eligible': 3, 'difficulty': 'not-a-count'},
    ]})
    assert result['learners'] == 0 and result['needsCheck'] == 0
    assert result['observed'] == 3 and result['eligible'] == 3
    assert result['missingCells'] == 0 and result['coverage'] == 100
    assert result['priority'] is None
