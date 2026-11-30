#!/usr/bin/env python3
"""Validate plan structure only; never certify implementation or runtime behavior."""
import argparse
import json
from pathlib import Path
import re


def validate(root):
    required = ('spec.md', 'plan.md', 'review.md', 'research.md', 'consumer-research.md',
                'data-model.md', 'performance-and-evaluation.md', 'contracts/interfaces.md',
                'quickstart.md', 'agent-context.md', 'obligations.json',
                'algorithms/scoring.md', 'algorithms/curriculum-generation.md', 'algorithms/model-training.md')
    for name in required:
        if not (root / name).is_file():
            raise ValueError('missing artifact: ' + name)
    doc = json.loads((root / 'obligations.json').read_text())
    if doc['readiness'] != 'Draft':
        raise ValueError('this structural tool cannot advance readiness')
    rows = doc['obligations']
    clauses = re.findall(r'^\| ((?:FR|NFR|AR)-\d{3}) \|', (root / 'spec.md').read_text(), re.M)
    expected = ([f'FR-{i:03}' for i in range(1, 25)] + [f'NFR-{i:03}' for i in range(1, 6)]
                + [f'AR-{i:03}' for i in range(1, 21)])
    if clauses != expected or [r['source_clause'] for r in rows] != expected:
        raise ValueError('clause inventory/ledger mismatch')
    ids = set()
    consumers = (root / 'consumer-research.md').read_text()
    for index, row in enumerate(rows, 1):
        for field, prefix in [('id', 'S'), ('implementation_task', 'I'),
                              ('evaluator_task', 'E'), ('verification_task', 'V')]:
            value = row[field]
            if value != f'{prefix}{index:03}' or value in ids:
                raise ValueError('invalid/duplicate handoff ID: ' + value)
            ids.add(value)
        for field in ('oracle', 'wrong_behavior', 'nearest_control', 'owner', 'implementation_path',
                      'evaluator_selector', 'current_rejection_evidence'):
            if not row.get(field):
                raise ValueError('empty field: ' + row['id'] + ':' + field)
        if row['source_clause'].startswith('AR-') and not (root / row.get('algorithm_contract', 'MISSING')).is_file():
            raise ValueError('missing algorithm contract: ' + row['id'])
        if row['status'] != 'PLANNED' or row['consumer'] not in consumers:
            raise ValueError('invalid status/consumer: ' + row['id'])
        if row['command'] != ['.venv/bin/python', '-m', 'pytest', '-q', row['evaluator_selector']]:
            raise ValueError('invalid evaluator command: ' + row['id'])
        if row['current_rejection_evidence'] != 'NOT_EXECUTED':
            if not (root / row['current_rejection_evidence']).is_file():
                raise ValueError('missing evidence: ' + row['id'])
    for path in root.rglob('*.md'):
        for target in re.findall(r'\]\(([^)]+)\)', path.read_text()):
            if '://' in target or target.startswith('#'):
                continue
            if not (path.parent / target.split('#')[0]).exists():
                raise ValueError('broken local link: ' + str(path) + ': ' + target)
    return {'status': 'STRUCTURE_VALID', 'scope': 'DOCUMENT_STRUCTURE_ONLY', 'clauses': len(clauses),
            'obligations': len(rows), 'handoff_ids': len(ids), 'readiness': 'Draft',
            'product_tests_executed_by_this_tool': 0, 'semantic_acceptance': 'NOT_CLAIMED',
            'runtime_acceptance': 'NOT_CLAIMED'}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    try:
        result = validate(args.root)
    except (ValueError, KeyError, OSError) as exc:
        print(json.dumps({'status': 'INVALID', 'reason': str(exc)}))
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
