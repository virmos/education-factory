from __future__ import annotations

from collections.abc import Callable

from scripts.benchmark_scoring_runtime import performance_budget


def _attempt(latency=10.0, cold=False, clauses=1, criteria=1, concurrency=1,
             outcome='SUCCESS', retries=0):
    return {'outcome': outcome, 'latency_ms': latency, 'cold': cold, 'clauses': clauses,
            'criteria': criteria, 'concurrency': concurrency, 'retries': retries}


def _manifest(attempts, **overrides):
    manifest = {
        'schema_version': 'scoring-load-manifest-v1',
        'clauses': [1, 4],
        'criteria': [1, 4],
        'concurrency': [1, 2],
        'outcomes': {'SUCCESS': 2},
        'attempts': len(attempts),
    }
    manifest.update(overrides)
    return manifest


def _base():
    return [_attempt(latency=10.0, cold=True, clauses=1, criteria=1, concurrency=1),
            _attempt(latency=12.0, cold=False, clauses=4, criteria=4, concurrency=2)]


def _one_attempt():
    attempts = [_attempt(cold=True)]
    outcome = performance_budget(attempts, 'cpu-test', minimum_attempts=1)
    assert outcome['status'] == 'INCONCLUSIVE', outcome
    assert outcome['reason'] == 'INSUFFICIENT_ATTEMPTS', outcome
    control = performance_budget(_base(), 'cpu-test', minimum_attempts=2)
    assert control['status'] == 'ELIGIBLE', control


def _nonfinite():
    attempts = _base()
    attempts[1]['latency_ms'] = float('nan')
    outcome = performance_budget(attempts, 'cpu-test', minimum_attempts=2)
    assert outcome['status'] == 'INVALID', outcome
    assert outcome['reason'] == 'ATTEMPT_RECORD_INVALID', outcome
    assert performance_budget(_base(), 'cpu-test', minimum_attempts=2)['status'] == 'ELIGIBLE'


def _fake_clause_count():
    attempts = _base()
    attempts[1]['clauses'] = 999
    outcome = performance_budget(attempts, 'cpu-test', minimum_attempts=2, manifest=_manifest(attempts))
    assert outcome['status'] == 'INVALID', outcome
    assert outcome['reason'] == 'WORKLOAD_INVENTORY_MISMATCH', outcome
    good = _base()
    assert performance_budget(good, 'cpu-test', minimum_attempts=2,
                              manifest=_manifest(good))['status'] == 'ELIGIBLE'


def _no_concurrency():
    attempts = _base()
    outcome = performance_budget(attempts, 'cpu-test', minimum_attempts=2,
                                 manifest=_manifest(attempts, concurrency=[]))
    assert outcome['status'] == 'INVALID', outcome
    assert outcome['reason'] == 'CONCURRENCY_INVENTORY_MISSING', outcome
    assert performance_budget(attempts, 'cpu-test', minimum_attempts=2,
                              manifest=_manifest(attempts))['status'] == 'ELIGIBLE'


def _cold_restart():
    all_cold = [_attempt(latency=10.0, cold=True), _attempt(latency=11.0, cold=True)]
    outcome = performance_budget(all_cold, 'cpu-test', minimum_attempts=2, require_warm=True)
    assert outcome['status'] == 'INCONCLUSIVE', outcome
    assert outcome['reason'] == 'NO_WARM_SAMPLES', outcome
    control = performance_budget(_base(), 'cpu-test', minimum_attempts=2, require_warm=True)
    assert control['status'] == 'ELIGIBLE', control
    assert control['cold_attempts'] == 1 and control['warm_attempts'] == 1, control


def _all_attempt_cost():
    attempts = _base()
    attempts[1]['outcome'] = 'FAILED'
    attempts[1]['retries'] = 2
    matching = _manifest(attempts, outcomes={'SUCCESS': 1, 'FAILED': 1})
    outcome = performance_budget(attempts, 'cpu-test', minimum_attempts=2, manifest=matching)
    assert outcome['status'] == 'ELIGIBLE', outcome
    assert outcome['cost_denominator'] == 'ALL_ATTEMPTS', outcome
    assert outcome['success_only_denominator'] is False, outcome
    assert outcome['failures'] == 1 and outcome['retries'] == 2, outcome
    assert outcome['terminal_outcomes'] == {'FAILED': 1, 'SUCCESS': 1}, outcome
    dropped = _manifest(attempts, outcomes={'SUCCESS': 2})
    mismatch = performance_budget(attempts, 'cpu-test', minimum_attempts=2, manifest=dropped)
    assert mismatch['status'] == 'INVALID', mismatch
    assert mismatch['reason'] == 'OUTCOME_INVENTORY_MISMATCH', mismatch


CASES: dict[str, Callable[[], None]] = {
    'one_attempt': _one_attempt,
    'nonfinite': _nonfinite,
    'fake_clause_count': _fake_clause_count,
    'no_concurrency': _no_concurrency,
    'cold_restart': _cold_restart,
    'all_attempt_cost': _all_attempt_cost,
}
