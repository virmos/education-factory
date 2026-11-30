from __future__ import annotations

import importlib.util
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _module():
    path = ROOT / 'scripts/compare_scoring_candidates.py'
    spec = importlib.util.spec_from_file_location('competitive_cm02_compare', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _eligible_comparison():
    return {
        'status': 'ELIGIBLE',
        'partial_relative_reduction': 0.5,
        'partial_delta_ci95': [-0.4, -0.1],
        'false_award_delta': 0.0,
        'false_award_delta_ci95': [0.0, 0.0],
    }


def _assert_invalid(comparison):
    outcome = _module().partial_improvement(comparison)
    assert outcome['status'] == 'INELIGIBLE', outcome
    assert outcome['reason'] == 'IMPROVEMENT_POLICY_INVALID', outcome
    assert outcome['superiority_claim'] is False, outcome


def _assert_eligible(comparison):
    outcome = _module().partial_improvement(comparison)
    assert outcome['status'] == 'ELIGIBLE', outcome
    assert outcome['superiority_claim'] is False, outcome
    assert outcome['execution_authenticated'] is False, outcome


def _invalid_status():
    comparison = _eligible_comparison()
    comparison['status'] = 'INVALID'
    _assert_invalid(comparison)
    _assert_eligible(_eligible_comparison())


def _missing_status():
    comparison = _eligible_comparison()
    del comparison['status']
    _assert_invalid(comparison)
    _assert_eligible(_eligible_comparison())


def _nan_interval():
    comparison = _eligible_comparison()
    comparison['partial_delta_ci95'] = [float('nan'), -0.1]
    _assert_invalid(comparison)
    _assert_eligible(_eligible_comparison())


def _reversed_interval():
    comparison = _eligible_comparison()
    comparison['partial_delta_ci95'] = [-0.1, -0.4]
    _assert_invalid(comparison)
    _assert_eligible(_eligible_comparison())


def _valid_pair():
    _assert_eligible(_eligible_comparison())
    inconclusive = _eligible_comparison()
    inconclusive['status'] = 'INCONCLUSIVE'
    inconclusive['reason'] = 'INSUFFICIENT_SAMPLE'
    outcome = _module().partial_improvement(inconclusive)
    assert outcome['status'] == 'INCONCLUSIVE', outcome
    assert outcome['reason'] == 'INSUFFICIENT_SAMPLE', outcome


CASES: dict[str, Callable[[], None]] = {
    'invalid_status': _invalid_status,
    'missing_status': _missing_status,
    'nan_interval': _nan_interval,
    'reversed_interval': _reversed_interval,
    'valid_pair': _valid_pair,
}
