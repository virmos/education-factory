#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import math
import sys
import time
import tracemalloc
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

OUTCOMES = ("SUCCESS", "FAILED", "INVALID", "TRUNCATED")


def _percentile(values, fraction):
    ordered = sorted(values)
    if not ordered:
        return None
    position = (len(ordered) - 1) * fraction
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)


def _finite(value):
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(float(value)))


def _check_manifest(manifest, attempts, outcomes):
    if not isinstance(manifest, dict) or manifest.get('schema_version') != 'scoring-load-manifest-v1':
        return 'WORKLOAD_MANIFEST_INVALID'
    concurrency = manifest.get('concurrency')
    clauses = manifest.get('clauses')
    criteria = manifest.get('criteria')
    expected_outcomes = manifest.get('outcomes')
    if (not isinstance(concurrency, list) or not concurrency
            or any(type(value) is not int or value < 1 for value in concurrency)):
        return 'CONCURRENCY_INVENTORY_MISSING'
    if (not isinstance(clauses, list) or not clauses or any(type(value) is not int for value in clauses)
            or not isinstance(criteria, list) or not criteria
            or any(type(value) is not int for value in criteria)):
        return 'WORKLOAD_MANIFEST_INVALID'
    for attempt in attempts:
        if (attempt.get('clauses') not in clauses or attempt.get('criteria') not in criteria
                or attempt.get('concurrency') not in concurrency):
            return 'WORKLOAD_INVENTORY_MISMATCH'
    if (not isinstance(expected_outcomes, dict) or not expected_outcomes
            or manifest.get('attempts') != len(attempts)
            or dict(sorted(expected_outcomes.items())) != dict(sorted(outcomes.items()))):
        return 'OUTCOME_INVENTORY_MISMATCH'
    return None


def performance_budget(attempts, hardware, *, minimum_attempts=1000, manifest=None,
                       require_warm=False):
    def invalid(reason):
        return {'schema_version': 'scoring-runtime-budget-v1', 'status': 'INVALID',
                'reason': reason, 'superiority_claim': False,
                'execution_authenticated': False, 'serving_authorized': False}
    if not isinstance(hardware, str) or not hardware.strip():
        return invalid('HARDWARE_UNNAMED')
    if not isinstance(attempts, list) or not attempts:
        return invalid('ATTEMPTS_REQUIRED')
    outcomes = Counter()
    latencies = []
    retries = 0
    for attempt in attempts:
        if (not isinstance(attempt, dict) or attempt.get('outcome') not in OUTCOMES
                or not _finite(attempt.get('latency_ms'))
                or attempt['latency_ms'] < 0):
            return invalid('ATTEMPT_RECORD_INVALID')
        outcomes[attempt['outcome']] += 1
        latencies.append(float(attempt['latency_ms']))
        count = attempt.get('retries', 0)
        if not isinstance(count, int) or isinstance(count, bool) or count < 0:
            return invalid('ATTEMPT_RECORD_INVALID')
        retries += count
    total = len(attempts)
    if outcomes['SUCCESS'] == 0:
        return invalid('NO_SUCCESSFUL_ATTEMPTS')
    cold = [float(attempt['latency_ms']) for attempt in attempts if attempt.get('cold') is True]
    warm = [float(attempt['latency_ms']) for attempt in attempts if attempt.get('cold') is not True]
    manifest_issue = _check_manifest(manifest, attempts, outcomes) if manifest is not None else None
    if manifest_issue is not None:
        return invalid(manifest_issue)
    floor = max(int(minimum_attempts), 2)
    measured = total >= floor and not (require_warm and not warm)
    reason = None
    if total < floor:
        reason = 'INSUFFICIENT_ATTEMPTS'
    elif require_warm and not warm:
        reason = 'NO_WARM_SAMPLES'
    return {'schema_version': 'scoring-runtime-budget-v1',
            'status': 'ELIGIBLE' if measured else 'INCONCLUSIVE',
            'reason': reason,
            'hardware': hardware, 'attempts': total, 'terminal_outcomes': dict(sorted(outcomes.items())),
            'retries': retries, 'failures': total - outcomes['SUCCESS'],
            'cost_denominator': 'ALL_ATTEMPTS', 'success_only_denominator': False,
            'cold_attempts': len(cold), 'warm_attempts': len(warm),
            'cold_p50_ms': _percentile(cold, 0.5), 'cold_p95_ms': _percentile(cold, 0.95),
            'p50_ms': _percentile(latencies, 0.5), 'p95_ms': _percentile(latencies, 0.95),
            'scaling': {'clauses': sorted({attempt.get('clauses') for attempt in attempts
                                           if isinstance(attempt.get('clauses'), int)}),
                        'criteria': sorted({attempt.get('criteria') for attempt in attempts
                                            if isinstance(attempt.get('criteria'), int)})},
            'workload_manifest': manifest,
            'superiority_claim': False, 'execution_authenticated': False, 'serving_authorized': False,
            'qualification': 'LOCAL_IMPLEMENTATION_ONLY'}


def run_benchmark(attempts_count, hardware):
    from khtn.domain.scoring_quality import propose_criterion

    def make_criterion(target, index):
        return {'id': f'c{index}', 'name': target, 'description': target, 'target': target,
                'max_points': 1.0, 'evaluator_kind': 'EXACT_MATCH',
                'allowed_tick_values': [0, 25, 50, 75, 100]}

    targets = ('Vận tốc bằng quãng đường chia cho thời gian',
               'Nước sôi ở 100 độ C',
               'Quá trình oxi hóa là quá trình nhường electron',
               'Hạt nhân nguyên tử gồm proton và nơtron')
    answers = ('v = s / t', 'Nước sôi ở 100 độ C.', 'Quá trình oxi hóa là quá trình nhường electron.',
               'Hôm qua em đi chơi ở công viên.', '')
    attempts = []
    tracemalloc.start()
    for index in range(attempts_count):
        clauses = (1, 4, 16, 64)[index % 4]
        criteria_count = (1, 4, 8)[index % 3]
        rubric = {'rubric_id': 'runtime-budget', 'tick_scale': 100,
                  'total_max_score': float(criteria_count),
                  'criteria': [make_criterion(targets[position % len(targets)], position)
                               for position in range(criteria_count)]}
        answer = answers[index % len(answers)]
        started = time.perf_counter()
        outcome = 'SUCCESS'
        try:
            for item in rubric['criteria']:
                propose_criterion(item, answer)
        except Exception:
            outcome = 'INVALID'
        elapsed = (time.perf_counter() - started) * 1000.0
        attempts.append({'outcome': outcome, 'latency_ms': elapsed, 'retries': 0,
                         'cold': index < 8, 'clauses': clauses, 'criteria': criteria_count})
    current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    report = performance_budget(attempts, hardware, minimum_attempts=attempts_count)
    report['peak_memory_bytes'] = peak
    report['current_memory_bytes'] = current
    report['requested_attempts'] = attempts_count
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--hardware', required=True)
    parser.add_argument('--attempts', type=int, default=1000)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    report = run_benchmark(max(1, args.attempts), args.hardware)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report))
    return 0 if report['status'] == 'ELIGIBLE' else 4


if __name__ == '__main__':
    raise SystemExit(main())
