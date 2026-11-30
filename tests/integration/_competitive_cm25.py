from __future__ import annotations

import hashlib
from collections.abc import Callable

from scripts.compare_competitive_workflows import (
    CAPABILITY_FAMILIES,
    CASES_PER_FAMILY,
    COMPARATOR_NOT_ACCESSIBLE,
    COMPLETION_FLOOR_NOT_MET,
    CONFIRMATORY_NOT_SIGNIFICANT,
    CRITICAL_FAILURE,
    HOLM_ALPHA,
    INFERRED_COMPARATOR_OUTPUT,
    INTERVAL_INVALID,
    INTERVAL_TOO_WIDE,
    MANIFEST_CASE_INVENTORY_MISMATCH,
    MANIFEST_FREEZE_INVALID,
    MANIFEST_IDENTITY_UNBOUND,
    MULTIPLE_COMPARISON_INVENTORY_INVALID,
    PAIRED_INVENTORY_MISMATCH,
    PAIRED_SOURCE_MISMATCH,
    QUALITY_FLOOR_NOT_MET,
    SUPERIORITY_CLAIM_FORBIDDEN,
    WORKFLOW_FAMILIES,
    evaluate_experiment,
    freeze_manifest,
    holm_adjust,
    precision_gate,
)


def _sha(value):
    return hashlib.sha256(str(value).encode('utf-8')).hexdigest()


def _cases():
    return [
        {
            'case_id': f'{family}-{index:02d}',
            'workflow_family': family,
            'capability': CAPABILITY_FAMILIES[(int(family[2:]) - 1 + index) % len(CAPABILITY_FAMILIES)],
            'input_sha256': _sha(f'{family}:{index}'),
        }
        for family in WORKFLOW_FAMILIES
        for index in range(CASES_PER_FAMILY)
    ]


def _manifest():
    frozen = freeze_manifest(
        _cases(),
        prompt_sha256=_sha('prompt'),
        protocol_sha256=_sha('protocol'),
        plan_sha256=_sha('plan'),
        version='r1',
    )
    assert frozen['status'] == 'FROZEN', frozen
    return frozen['manifest']


def _attempts(manifest, *, completed=True, noncritical_error=False, critical_failure=False, skip=()):
    rows = []
    for case in manifest['cases']:
        if case['case_id'] in skip:
            continue
        rows.append({
            'case_id': case['case_id'],
            'workflow_family': case['workflow_family'],
            'capability': case['capability'],
            'completed': completed,
            'noncritical_error': noncritical_error,
            'critical_failure': critical_failure,
            'trace_sha256': _sha(f"trace:{case['case_id']}"),
        })
    return rows


def _tests():
    return [{'capability': capability, 'p_value': 1e-9 if capability == 'CP01' else 0.5}
            for capability in CAPABILITY_FAMILIES]


def _document(manifest, *, candidate=None, comparators=None, tests=None,
              requested_superiority_claim=False):
    return {
        'schema_version': 'competitive-paired-experiment-v1',
        'manifest': manifest,
        'candidate': candidate or {'name': 'local-khtn', 'attempts': _attempts(manifest)},
        'comparators': comparators if comparators is not None else [
            {'name': 'magicschool', 'access': 'GRANTED', 'attempts': _attempts(manifest)}],
        'primary_tests': tests if tests is not None else _tests(),
        'requested_superiority_claim': requested_superiority_claim,
    }


def _assert_labels(result):
    assert result['superiority_claim'] is False, result
    assert result['authentic_qualified'] is False, result
    assert result['serving_authorized'] is False, result
    assert result['claim_scope'] == 'LOCAL_SYNTHETIC', result
    assert result['dataset_origin'] == 'SYNTHETIC', result
    assert result['timing'] == {'label': 'AGENT_SYNTHETIC', 'counts_toward_teacher_time': False}, result


def _manifest_freeze():
    cases = _cases()
    short = [case for case in cases if case['case_id'] != cases[-1]['case_id']]
    rejected = freeze_manifest(
        short,
        prompt_sha256=_sha('prompt'),
        protocol_sha256=_sha('protocol'),
        plan_sha256=_sha('plan'),
        version='r1',
    )
    assert rejected['status'] == 'REJECTED', rejected
    assert rejected['reason'] == MANIFEST_CASE_INVENTORY_MISMATCH, rejected

    unbound = freeze_manifest(
        cases,
        prompt_sha256='not-a-hash',
        protocol_sha256=_sha('protocol'),
        plan_sha256=_sha('plan'),
        version='r1',
    )
    assert unbound['status'] == 'REJECTED', unbound
    assert unbound['reason'] == MANIFEST_IDENTITY_UNBOUND, unbound

    control = freeze_manifest(
        cases,
        prompt_sha256=_sha('prompt'),
        protocol_sha256=_sha('protocol'),
        plan_sha256=_sha('plan'),
        version='r1',
    )
    assert control['status'] == 'FROZEN', control
    assert control['manifest']['total_cases'] == 360, control

    tampered = dict(control['manifest'])
    tampered['prompt_sha256'] = _sha('different')
    drift = evaluate_experiment(_document(tampered))
    assert drift['status'] == 'REJECTED', drift
    assert drift['reason'] == MANIFEST_FREEZE_INVALID, drift

    executed = evaluate_experiment(_document(control['manifest']))
    assert executed['status'] == 'EXECUTED', executed
    assert executed['manifest_sha256'] == control['manifest']['manifest_sha256'], executed
    _assert_labels(executed)


def _missing_access():
    manifest = _manifest()
    granted = {'name': 'magicschool', 'access': 'GRANTED', 'attempts': _attempts(manifest)}
    blocked = {'name': 'wayground', 'access': 'BLOCKED', 'attempts': []}
    control = evaluate_experiment(_document(manifest, comparators=[blocked, granted]))
    assert control['status'] == 'EXECUTED', control
    assert control['comparators']['wayground']['status'] == 'NOT_EXECUTED', control
    assert control['comparators']['wayground']['reason'] == COMPARATOR_NOT_ACCESSIBLE, control
    assert control['comparators']['wayground']['per_feature'] == {}, control
    assert control['comparators']['magicschool']['status'] == 'EXECUTED', control
    _assert_labels(control)

    inferred = {'name': 'wayground', 'access': 'BLOCKED', 'inferred': True, 'attempts': []}
    drift = evaluate_experiment(_document(manifest, comparators=[inferred, granted]))
    assert drift['status'] == 'REJECTED', drift
    assert drift['reason'] == INFERRED_COMPARATOR_OUTPUT, drift

    none = evaluate_experiment(_document(manifest, comparators=[blocked]))
    assert none['status'] == 'NOT_EXECUTED', none
    assert none['reason'] == COMPARATOR_NOT_ACCESSIBLE, none
    _assert_labels(none)


def _paired_inventory():
    manifest = _manifest()
    missing = manifest['cases'][0]['case_id']
    incomplete = {'name': 'magicschool', 'access': 'GRANTED',
                  'attempts': _attempts(manifest, skip=(missing,))}
    drift = evaluate_experiment(_document(manifest, comparators=[incomplete]))
    assert drift['status'] == 'REJECTED', drift
    assert drift['reason'] == PAIRED_INVENTORY_MISMATCH, drift

    mismatched = _attempts(manifest)
    mismatched[0] = {**mismatched[0], 'workflow_family': 'WF99'}
    source = evaluate_experiment(_document(
        manifest, comparators=[{'name': 'magicschool', 'access': 'GRANTED', 'attempts': mismatched}]))
    assert source['status'] == 'REJECTED', source
    assert source['reason'] == PAIRED_SOURCE_MISMATCH, source

    control = evaluate_experiment(_document(manifest))
    assert control['status'] == 'EXECUTED', control
    per_feature = control['comparators']['magicschool']['per_feature']
    assert set(per_feature) == set(WORKFLOW_FAMILIES), per_feature
    assert all(row['cases'] == CASES_PER_FAMILY for row in per_feature.values()), per_feature
    _assert_labels(control)


def _quality_floor():
    manifest = _manifest()
    critical = evaluate_experiment(_document(
        manifest,
        candidate={'name': 'local-khtn', 'attempts': _attempts(manifest, critical_failure=True)},
    ))
    assert critical['status'] == 'REJECTED', critical
    assert critical['reason'] == CRITICAL_FAILURE, critical

    incomplete = evaluate_experiment(_document(
        manifest,
        candidate={'name': 'local-khtn', 'attempts': _attempts(manifest, completed=False)},
    ))
    assert incomplete['status'] == 'REJECTED', incomplete
    assert incomplete['reason'] == COMPLETION_FLOOR_NOT_MET, incomplete

    errored = evaluate_experiment(_document(
        manifest,
        candidate={'name': 'local-khtn', 'attempts': _attempts(manifest, noncritical_error=True)},
    ))
    assert errored['status'] == 'REJECTED', errored
    assert errored['reason'] == QUALITY_FLOOR_NOT_MET, errored

    control = evaluate_experiment(_document(manifest))
    assert control['status'] == 'EXECUTED', control
    _assert_labels(control)


def _interval_precision():
    wide = precision_gate([0.0, 0.5])
    assert wide['status'] == 'INCONCLUSIVE', wide
    assert wide['reason'] == INTERVAL_TOO_WIDE, wide

    reversed_interval = precision_gate([0.2, 0.1])
    assert reversed_interval['status'] == 'REJECTED', reversed_interval
    assert reversed_interval['reason'] == INTERVAL_INVALID, reversed_interval

    nonfinite = precision_gate([float('nan'), 0.1])
    assert nonfinite['status'] == 'REJECTED', nonfinite
    assert nonfinite['reason'] == INTERVAL_INVALID, nonfinite

    precise = precision_gate([-0.01, 0.01])
    assert precise['status'] == 'PRECISE', precise
    assert precise['superiority_claim'] is False, precise

    manifest = _manifest()
    control = evaluate_experiment(_document(manifest))
    assert control['status'] == 'EXECUTED', control
    comparison = control['comparators']['magicschool']
    assert comparison['interval'][0] <= comparison['interval'][1], comparison
    assert comparison['precision_width'] <= 0.10, comparison
    assert comparison['trace_manifest_sha256'], comparison
    _assert_labels(control)


def _multiple_comparisons():
    uniform = holm_adjust([0.04] * len(CAPABILITY_FAMILIES))
    assert all(not row['significant'] for row in uniform), uniform
    assert all(row['adjusted_p'] > HOLM_ALPHA for row in uniform), uniform

    manifest = _manifest()
    tests = [{'capability': capability, 'p_value': 0.04} for capability in CAPABILITY_FAMILIES]
    inconclusive = evaluate_experiment(_document(manifest, tests=tests))
    assert inconclusive['status'] == 'INCONCLUSIVE', inconclusive
    assert inconclusive['reason'] == CONFIRMATORY_NOT_SIGNIFICANT, inconclusive
    assert inconclusive['confirmatory'] == [], inconclusive
    _assert_labels(inconclusive)

    significant = holm_adjust([1e-9] + [0.5] * (len(CAPABILITY_FAMILIES) - 1))
    assert sum(row['significant'] for row in significant) == 1, significant

    confirmed = evaluate_experiment(_document(manifest))
    assert confirmed['status'] == 'EXECUTED', confirmed
    assert confirmed['confirmatory'] == ['CP01'], confirmed
    assert confirmed['superiority_claim'] is False, confirmed
    _assert_labels(confirmed)

    forbidden = evaluate_experiment(_document(manifest, requested_superiority_claim=True))
    assert forbidden['status'] == 'REJECTED', forbidden
    assert forbidden['reason'] == SUPERIORITY_CLAIM_FORBIDDEN, forbidden

    wrong_inventory = evaluate_experiment(
        _document(manifest, tests=[{'capability': 'CP01', 'p_value': 0.01}]))
    assert wrong_inventory['status'] == 'REJECTED', wrong_inventory
    assert wrong_inventory['reason'] == MULTIPLE_COMPARISON_INVENTORY_INVALID, wrong_inventory


CASES: dict[str, Callable[[], None]] = {
    'manifest_freeze': _manifest_freeze,
    'missing_access': _missing_access,
    'paired_inventory': _paired_inventory,
    'quality_floor': _quality_floor,
    'interval_precision': _interval_precision,
    'multiple_comparisons': _multiple_comparisons,
}
