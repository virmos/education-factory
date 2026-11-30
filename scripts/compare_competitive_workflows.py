#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
import math

MANIFEST_SCHEMA = 'competitive-workflow-manifest-v1'
EXPERIMENT_SCHEMA = 'competitive-paired-experiment-v1'

CAPABILITY_FAMILIES = tuple(f'CP{i:02d}' for i in range(1, 17))
WORKFLOW_FAMILIES = tuple(f'WF{i:02d}' for i in range(1, 13))
CASES_PER_FAMILY = 30
TOTAL_CASES = len(WORKFLOW_FAMILIES) * CASES_PER_FAMILY

HOLM_ALPHA = 0.05
COMPLETION_FLOOR = 0.95
COMPLETION_LOWER_BOUND = -0.05
NONCRITICAL_ERROR_UPPER_BOUND = 0.02
MAX_INTERVAL_WIDTH = 0.10
Z_ONE_SIDED = 1.6448536269514722
Z_TWO_SIDED = 1.959963984540054

TIMING_LABEL = 'AGENT_SYNTHETIC'
CLAIM_SCOPE = 'LOCAL_SYNTHETIC'
DATASET_ORIGIN = 'SYNTHETIC'

MANIFEST_FREEZE_INVALID = 'MANIFEST_FREEZE_INVALID'
MANIFEST_IDENTITY_UNBOUND = 'MANIFEST_IDENTITY_UNBOUND'
MANIFEST_CASE_INVENTORY_MISMATCH = 'MANIFEST_CASE_INVENTORY_MISMATCH'
EXPERIMENT_INVALID = 'EXPERIMENT_INVALID'
COMPARATOR_NOT_ACCESSIBLE = 'COMPARATOR_NOT_ACCESSIBLE'
INFERRED_COMPARATOR_OUTPUT = 'INFERRED_COMPARATOR_OUTPUT'
PAIRED_INVENTORY_MISMATCH = 'PAIRED_INVENTORY_MISMATCH'
PAIRED_SOURCE_MISMATCH = 'PAIRED_SOURCE_MISMATCH'
ATTEMPT_RECORD_INVALID = 'ATTEMPT_RECORD_INVALID'
CRITICAL_FAILURE = 'CRITICAL_FAILURE'
COMPLETION_FLOOR_NOT_MET = 'COMPLETION_FLOOR_NOT_MET'
COMPLETION_INFERIORITY = 'COMPLETION_INFERIORITY'
QUALITY_FLOOR_NOT_MET = 'QUALITY_FLOOR_NOT_MET'
INSUFFICIENT_SAMPLE = 'INSUFFICIENT_SAMPLE'
INTERVAL_INVALID = 'INTERVAL_INVALID'
INTERVAL_TOO_WIDE = 'INTERVAL_TOO_WIDE'
MULTIPLE_COMPARISON_INVENTORY_INVALID = 'MULTIPLE_COMPARISON_INVENTORY_INVALID'
CONFIRMATORY_NOT_SIGNIFICANT = 'CONFIRMATORY_NOT_SIGNIFICANT'
SUPERIORITY_CLAIM_FORBIDDEN = 'SUPERIORITY_CLAIM_FORBIDDEN'


def _finite(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _valid_sha(value):
    if not isinstance(value, str) or len(value) != 64:
        return False
    return all(char in '0123456789abcdef' for char in value.lower())


def canonical_sha(value):
    payload = json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True)
    return hashlib.sha256(payload.encode('utf-8')).hexdigest()


def _labels():
    return {
        'authentic_qualified': False,
        'serving_authorized': False,
        'superiority_claim': False,
        'claim_scope': CLAIM_SCOPE,
        'dataset_origin': DATASET_ORIGIN,
        'timing': {'label': TIMING_LABEL, 'counts_toward_teacher_time': False},
    }


def _rejected(reason):
    return {'schema_version': EXPERIMENT_SCHEMA, 'status': 'REJECTED', 'reason': reason, **_labels()}


def freeze_manifest(cases, *, prompt_sha256, protocol_sha256, plan_sha256, version):
    def reject(reason):
        return {'status': 'REJECTED', 'reason': reason, **_labels()}

    if not all(_valid_sha(item) for item in (prompt_sha256, protocol_sha256, plan_sha256)):
        return reject(MANIFEST_IDENTITY_UNBOUND)
    if not isinstance(version, str) or not version.strip():
        return reject(MANIFEST_IDENTITY_UNBOUND)
    if not isinstance(cases, (list, tuple)):
        return reject(MANIFEST_CASE_INVENTORY_MISMATCH)
    grouped = {}
    seen = set()
    for case in cases:
        if not isinstance(case, dict):
            return reject(MANIFEST_CASE_INVENTORY_MISMATCH)
        case_id = case.get('case_id')
        family = case.get('workflow_family')
        capability = case.get('capability')
        if (not isinstance(case_id, str) or not case_id or not _valid_sha(case.get('input_sha256'))
                or not isinstance(family, str) or not isinstance(capability, str)):
            return reject(MANIFEST_IDENTITY_UNBOUND)
        if case_id in seen or family not in WORKFLOW_FAMILIES or capability not in CAPABILITY_FAMILIES:
            return reject(MANIFEST_IDENTITY_UNBOUND)
        seen.add(case_id)
        grouped.setdefault(family, []).append(case)
    if set(grouped) != set(WORKFLOW_FAMILIES) or any(
            len(rows) != CASES_PER_FAMILY for rows in grouped.values()):
        return reject(MANIFEST_CASE_INVENTORY_MISMATCH)
    body = {
        'schema_version': MANIFEST_SCHEMA,
        'version': version,
        'prompt_sha256': prompt_sha256,
        'protocol_sha256': protocol_sha256,
        'plan_sha256': plan_sha256,
        'capability_families': list(CAPABILITY_FAMILIES),
        'workflow_families': list(WORKFLOW_FAMILIES),
        'cases_per_family': CASES_PER_FAMILY,
        'total_cases': TOTAL_CASES,
        'cases': sorted(cases, key=lambda row: row['case_id']),
    }
    body['manifest_sha256'] = canonical_sha(body)
    return {'status': 'FROZEN', 'manifest': body, **_labels()}


def _manifest_problem(manifest):
    if not isinstance(manifest, dict) or not _valid_sha(manifest.get('manifest_sha256')):
        return MANIFEST_FREEZE_INVALID
    recorded = manifest['manifest_sha256']
    frozen = freeze_manifest(
        manifest.get('cases'),
        prompt_sha256=manifest.get('prompt_sha256'),
        protocol_sha256=manifest.get('protocol_sha256'),
        plan_sha256=manifest.get('plan_sha256'),
        version=manifest.get('version'),
    )
    if frozen['status'] != 'FROZEN':
        return frozen['reason']
    if frozen['manifest']['manifest_sha256'] != recorded:
        return MANIFEST_FREEZE_INVALID
    body = {key: value for key, value in manifest.items() if key != 'manifest_sha256'}
    if canonical_sha(body) != recorded:
        return MANIFEST_FREEZE_INVALID
    return None


def _index_attempts(attempts, manifest_cases):
    if not isinstance(attempts, list):
        return None, PAIRED_INVENTORY_MISMATCH
    index = {}
    for attempt in attempts:
        if not isinstance(attempt, dict):
            return None, ATTEMPT_RECORD_INVALID
        case_id = attempt.get('case_id')
        if not isinstance(case_id, str) or case_id not in manifest_cases:
            return None, PAIRED_INVENTORY_MISMATCH
        if case_id in index:
            return None, PAIRED_INVENTORY_MISMATCH
        source = manifest_cases[case_id]
        if (attempt.get('workflow_family') != source['workflow_family']
                or attempt.get('capability') != source['capability']):
            return None, PAIRED_SOURCE_MISMATCH
        if any(not isinstance(attempt.get(field), bool) for field in
               ('completed', 'noncritical_error', 'critical_failure')):
            return None, ATTEMPT_RECORD_INVALID
        if not _valid_sha(attempt.get('trace_sha256')):
            return None, ATTEMPT_RECORD_INVALID
        index[case_id] = attempt
    if set(index) != set(manifest_cases):
        return None, PAIRED_INVENTORY_MISMATCH
    return index, None


def paired_bounds(candidate_flags, comparator_flags):
    differences = [int(candidate) - int(comparator)
                   for candidate, comparator in zip(candidate_flags, comparator_flags)]
    count = len(differences)
    if count == 0:
        return None
    mean = sum(differences) / count
    variance = sum((value - mean) ** 2 for value in differences) / (count - 1) if count > 1 else 0.0
    standard_error = math.sqrt(variance / count)
    return {
        'mean': mean,
        'standard_error': standard_error,
        'lower_one_sided': mean - Z_ONE_SIDED * standard_error,
        'upper_one_sided': mean + Z_ONE_SIDED * standard_error,
        'interval': [mean - Z_TWO_SIDED * standard_error, mean + Z_TWO_SIDED * standard_error],
    }


def precision_gate(interval, max_width=MAX_INTERVAL_WIDTH):
    base = {'status': None, 'reason': None, **_labels()}
    if not isinstance(interval, (list, tuple)) or len(interval) != 2:
        return {**base, 'status': 'REJECTED', 'reason': INTERVAL_INVALID}
    lower, upper = interval
    if not _finite(lower) or not _finite(upper) or lower > upper:
        return {**base, 'status': 'REJECTED', 'reason': INTERVAL_INVALID}
    width = upper - lower
    if width > max_width:
        return {**base, 'status': 'INCONCLUSIVE', 'reason': INTERVAL_TOO_WIDE, 'width': width}
    return {**base, 'status': 'PRECISE', 'reason': None, 'width': width}


def holm_adjust(p_values, alpha=HOLM_ALPHA):
    values = [float(value) for value in p_values]
    count = len(values)
    order = sorted(range(count), key=lambda index: values[index])
    adjusted = [1.0] * count
    running = 0.0
    for rank, index in enumerate(order):
        candidate = min(1.0, (count - rank) * values[index])
        running = max(running, candidate)
        adjusted[index] = running
    return [{'p_value': values[index], 'adjusted_p': adjusted[index],
             'significant': adjusted[index] <= alpha} for index in range(count)]


def _primary_tests_problem(tests):
    if not isinstance(tests, list) or len(tests) != len(CAPABILITY_FAMILIES):
        return MULTIPLE_COMPARISON_INVENTORY_INVALID
    capabilities = []
    for test in tests:
        if not isinstance(test, dict):
            return MULTIPLE_COMPARISON_INVENTORY_INVALID
        capability = test.get('capability')
        p_value = test.get('p_value')
        if capability not in CAPABILITY_FAMILIES or capability in capabilities:
            return MULTIPLE_COMPARISON_INVENTORY_INVALID
        if not _finite(p_value) or not 0.0 <= p_value <= 1.0:
            return MULTIPLE_COMPARISON_INVENTORY_INVALID
        capabilities.append(capability)
    if set(capabilities) != set(CAPABILITY_FAMILIES):
        return MULTIPLE_COMPARISON_INVENTORY_INVALID
    return None


def evaluate_experiment(document):
    if not isinstance(document, dict):
        return _rejected(EXPERIMENT_INVALID)
    if document.get('requested_superiority_claim') is True:
        return _rejected(SUPERIORITY_CLAIM_FORBIDDEN)
    problem = _manifest_problem(document.get('manifest'))
    if problem:
        return _rejected(problem)
    manifest = document['manifest']
    manifest_cases = {case['case_id']: case for case in manifest['cases']}
    candidate_spec = document.get('candidate')
    if not isinstance(candidate_spec, dict) or not isinstance(candidate_spec.get('name'), str):
        return _rejected(EXPERIMENT_INVALID)
    candidate_index, reason = _index_attempts(candidate_spec.get('attempts'), manifest_cases)
    if reason:
        return _rejected(reason)
    comparator_specs = document.get('comparators')
    if not isinstance(comparator_specs, list) or not comparator_specs:
        return _rejected(PAIRED_INVENTORY_MISMATCH)
    comparator_results = {}
    granted = []
    for spec in comparator_specs:
        if not isinstance(spec, dict):
            return _rejected(PAIRED_INVENTORY_MISMATCH)
        name = spec.get('name')
        if (not isinstance(name, str) or not name or name in comparator_results
                or name == candidate_spec.get('name')):
            return _rejected(PAIRED_INVENTORY_MISMATCH)
        if spec.get('access') != 'GRANTED':
            if spec.get('attempts') or spec.get('inferred') or spec.get('output') is not None:
                return _rejected(INFERRED_COMPARATOR_OUTPUT)
            comparator_results[name] = {
                'status': 'NOT_EXECUTED', 'reason': COMPARATOR_NOT_ACCESSIBLE,
                'access': spec.get('access'), 'per_feature': {}, 'interval': None,
                'trace_manifest_sha256': None,
            }
            continue
        index, reason = _index_attempts(spec.get('attempts'), manifest_cases)
        if reason:
            return _rejected(reason)
        granted.append((name, index))
    if not granted:
        result = _rejected(COMPARATOR_NOT_ACCESSIBLE)
        result['status'] = 'NOT_EXECUTED'
        result['comparators'] = comparator_results
        return result
    primary_reason = _primary_tests_problem(document.get('primary_tests'))
    if primary_reason:
        return _rejected(primary_reason)
    families = {family: [case_id for case_id, case in manifest_cases.items()
                         if case['workflow_family'] == family] for family in WORKFLOW_FAMILIES}
    all_cases = sorted(manifest_cases)
    for name, index in granted:
        critical = any(candidate_index[case_id]['critical_failure'] or index[case_id]['critical_failure']
                       for case_id in all_cases)
        if critical:
            return _rejected(CRITICAL_FAILURE)
        per_feature = {}
        candidate_completion_values = []
        comparator_completion_values = []
        candidate_error_values = []
        comparator_error_values = []
        for family, case_ids in families.items():
            candidate_completed = sum(candidate_index[case_id]['completed'] for case_id in case_ids)
            comparator_completed = sum(index[case_id]['completed'] for case_id in case_ids)
            candidate_errors = sum(candidate_index[case_id]['noncritical_error'] for case_id in case_ids)
            comparator_errors = sum(index[case_id]['noncritical_error'] for case_id in case_ids)
            candidate_completion = candidate_completed / len(case_ids)
            if candidate_completion < COMPLETION_FLOOR:
                return _rejected(COMPLETION_FLOOR_NOT_MET)
            per_feature[family] = {
                'cases': len(case_ids),
                'candidate_completion': candidate_completion,
                'comparator_completion': comparator_completed / len(case_ids),
                'candidate_noncritical_error': candidate_errors / len(case_ids),
                'comparator_noncritical_error': comparator_errors / len(case_ids),
            }
            candidate_completion_values.extend(
                candidate_index[case_id]['completed'] for case_id in case_ids)
            comparator_completion_values.extend(index[case_id]['completed'] for case_id in case_ids)
            candidate_error_values.extend(
                candidate_index[case_id]['noncritical_error'] for case_id in case_ids)
            comparator_error_values.extend(index[case_id]['noncritical_error'] for case_id in case_ids)
        if len(candidate_completion_values) < TOTAL_CASES:
            return _rejected(INSUFFICIENT_SAMPLE)
        completion_bounds = paired_bounds(candidate_completion_values, comparator_completion_values)
        error_bounds = paired_bounds(candidate_error_values, comparator_error_values)
        if completion_bounds['lower_one_sided'] < COMPLETION_LOWER_BOUND:
            return _rejected(COMPLETION_INFERIORITY)
        if error_bounds['upper_one_sided'] > NONCRITICAL_ERROR_UPPER_BOUND:
            return _rejected(QUALITY_FLOOR_NOT_MET)
        precision = precision_gate(error_bounds['interval'])
        if precision['status'] == 'REJECTED':
            return _rejected(INTERVAL_INVALID)
        if precision['status'] == 'INCONCLUSIVE':
            result = _rejected(INTERVAL_TOO_WIDE)
            result['status'] = 'INCONCLUSIVE'
            result['comparators'] = comparator_results
            return result
        comparator_results[name] = {
            'status': 'EXECUTED',
            'reason': None,
            'access': 'GRANTED',
            'per_feature': per_feature,
            'completion': completion_bounds,
            'noncritical_error': error_bounds,
            'interval': error_bounds['interval'],
            'precision_width': precision['width'],
            'trace_manifest_sha256': canonical_sha(
                sorted(index[case_id]['trace_sha256'] for case_id in all_cases)),
        }
    tests = document['primary_tests']
    adjusted = holm_adjust([test['p_value'] for test in tests])
    for test, row in zip(tests, adjusted):
        row['capability'] = test['capability']
    confirmatory = sorted(row['capability'] for row in adjusted if row['significant'])
    exploratory = sorted(row['capability'] for row in adjusted if not row['significant'])
    return {
        'schema_version': EXPERIMENT_SCHEMA,
        'status': 'EXECUTED' if confirmatory else 'INCONCLUSIVE',
        'reason': None if confirmatory else CONFIRMATORY_NOT_SIGNIFICANT,
        'manifest_sha256': manifest['manifest_sha256'],
        'candidate': candidate_spec['name'],
        'comparators': comparator_results,
        'confirmatory': confirmatory,
        'exploratory': exploratory,
        'holm': adjusted,
        'holm_alpha': HOLM_ALPHA,
        **_labels(),
    }


def main():
    print(json.dumps({'status': 'NOT_EXECUTED', 'reason': COMPARATOR_NOT_ACCESSIBLE, **_labels()}))
    return 4


if __name__ == '__main__':
    raise SystemExit(main())
