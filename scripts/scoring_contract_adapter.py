#!/usr/bin/env python3
"""Run installed real-boundary evaluators with owned raw artifacts and no skips."""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SELECTORS = {
    'O16': ('tests/integration/test_scoring_evaluation.py::test_data_provenance',
            'tests/integration/test_scoring_evaluation.py::test_admission_handoff',
            'tests/integration/test_scoring_evaluation.py::test_admitted_scoring_cli',
            'tests/integration/test_scoring_evaluation.py::test_training_admission_boundary',
            'tests/integration/test_scoring_evaluation.py::test_training_boundary_purpose_tracing',
            'tests/integration/test_scoring_evaluation.py::test_eval_consumer_admission_gate'),
    'O17': ('tests/integration/test_scoring_evaluation.py::test_split_custody',
            'tests/integration/test_scoring_evaluation.py::test_split_receipt_consumption',
            'tests/integration/test_scoring_evaluation.py::test_split_bound_comparison_lock'),
    'O18': ('tests/integration/test_scoring_evaluation.py::test_human_annotation',
            'tests/integration/test_scoring_evaluation.py::test_human_annotation_agreement_denominator'),
    'O19': ('tests/integration/test_scoring_evaluation.py::test_statistical_protocol',
            'tests/integration/test_scoring_evaluation.py::test_confirmation_lock',
            'tests/integration/test_scoring_evaluation.py::test_paired_execution_custody'),
    'O20': ('tests/integration/test_scoring_evaluation.py::test_controlled_ablations',),
    'O21': ('tests/integration/test_scoring_evaluation.py::test_partial_improvement',),
    'O22': ('tests/integration/test_scoring_evaluation.py::test_performance_budget',),

    'O01': ('tests/integration/test_acceptance_v2.py::test_mandatory_policy',),
    'O02': ('tests/integration/test_acceptance_v2.py::test_trusted_policy_hashes',),
    'O03': ('tests/integration/test_execution_receipts.py::test_execution_identity',
            'tests/integration/test_execution_receipts.py::test_real_benchmark_receipt'),
    'O04': ('tests/integration/test_execution_receipts.py::test_result_binding',
            'tests/integration/test_execution_receipts.py::test_real_benchmark_receipt'),
    'O05': ('tests/integration/test_execution_receipts.py::test_worker_publication',
            'tests/integration/test_execution_receipts.py::test_real_benchmark_receipt'),
    'O06': ('tests/integration/test_acceptance_v2.py::test_inventory_completeness',),
    'O07': ('tests/integration/test_acceptance_v2.py::test_metric_recomputation',),
    'O11': ('tests/integration/test_criterion_scoring.py::test_criterion_isolation',),
    'O12': ('tests/integration/test_criterion_scoring.py::test_contradiction_scope',),
    'O13': ('tests/integration/test_criterion_scoring.py::test_symbolic_and_evidence',),
    'O14': ('tests/integration/test_criterion_scoring.py::test_partial_credit',),
    'O15': ('tests/integration/test_criterion_scoring.py::test_confidence_and_abstention',),
    'O10': ('tests/integration/test_artifact_contract.py::test_artifact_lineage',
            'tests/integration/test_execution_receipts.py::test_real_benchmark_receipt'),
    'O09': ('tests/integration/test_artifact_contract.py::test_effective_configuration',
            'tests/integration/test_artifact_contract.py::test_configuration_restart',
            'tests/integration/test_execution_receipts.py::test_real_benchmark_receipt'),
    'O08': ('tests/integration/test_acceptance_v2.py::test_sealed_regression',
            'tests/integration/test_acceptance_v2.py::test_pinned_quality_replay'),
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inputs():
    files = [ROOT/'pyproject.toml', ROOT/'uv.lock']
    for folder in ('src', 'ml', 'scripts', 'tests', 'web', 'specs/004-scoring-competitiveness'):
        files += [p for p in (ROOT/folder).rglob('*') if p.is_file()
                  and p.suffix in ('.py', '.json', '.md', '.js', '.sql', '.html', '.css')
                  and '__pycache__' not in p.parts and 'restricted' not in p.parts]
    return {str(p.relative_to(ROOT)): sha(p) for p in files}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--obligation', choices=SELECTORS, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    work = args.output.parent / (args.obligation + '-artifacts')
    work.mkdir(parents=True, exist_ok=False)
    before = inputs()
    junit = work/'tests.xml'
    log = work/'pytest.log'
    selectors = SELECTORS[args.obligation]
    command = [sys.executable, '-m', 'pytest', '-q', *selectors, '--junitxml', str(junit),
               '--basetemp', str(work/'fixtures')]
    with log.open('wb') as handle:
        completed = subprocess.run(command, cwd=ROOT, stdout=handle, stderr=subprocess.STDOUT,
                                   timeout=300, check=False)
    errors = []
    if completed.returncode:
        errors.append('EVALUATOR_FAILED')
    try:
        cases = ET.parse(junit).findall('.//testcase')
        if (sorted(case.get('name', '') for case in cases)
                != sorted(selector.split('::')[-1] for selector in selectors)
                or any(list(case) for case in cases)):
            errors.append('INCOMPLETE_OR_SKIPPED_EVALUATOR')
    except (OSError, ET.ParseError):
        errors.append('EVALUATOR_RECEIPT_MISSING')
    if before != inputs():
        errors.append('INPUT_HASH_MISMATCH')
    code = 2 if errors else 0
    result = {'version': 'scoring-obligation-evidence-v2', 'scope': 'contract_enforcement',
              'status': 'REJECTED' if errors else 'ACCEPTED', 'exit_code': code,
              'selected_ids': [args.obligation], 'executed_ids': [args.obligation],
              'evidenced_ids': [] if errors else [args.obligation],
              'command': command, 'worker_exit': completed.returncode,
              'input_sha256': before, 'reason_codes': errors,
              'artifacts': {str(p): sha(p) for p in work.rglob('*') if p.is_file()},
              'serving_authorized': False,
              'limitation': 'Synthetic contract-enforcement proof, not corpus or serving qualification.'}
    args.output.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps({'obligation': args.obligation, 'exit_code': code}))
    return code


if __name__ == '__main__':
    sys.exit(main())
