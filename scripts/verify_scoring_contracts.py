#!/usr/bin/env python3
"""Explicit scoring obligation dispatcher; absent runtime bindings fail closed.

A ledger entry is a design, never executable acceptance evidence. Bindings are
installed with each implementation task after its real-boundary adapter exists.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / 'specs/004-scoring-competitiveness'
# Each future adapter must emit exact child outcomes and artifact references.
# Never execute arbitrary commands from a submitted dossier or infer test names.
BINDINGS: dict[str, tuple[str, ...]] = {
    'O16': ('.venv/bin/python', 'scripts/scoring_contract_adapter.py', '--obligation', 'O16'),
    'O17': ('.venv/bin/python', 'scripts/scoring_contract_adapter.py', '--obligation', 'O17'),
    'O18': ('.venv/bin/python', 'scripts/scoring_contract_adapter.py', '--obligation', 'O18'),
    'O19': ('.venv/bin/python', 'scripts/scoring_contract_adapter.py', '--obligation', 'O19'),
    'O20': ('.venv/bin/python', 'scripts/scoring_contract_adapter.py', '--obligation', 'O20'),
    'O21': ('.venv/bin/python', 'scripts/scoring_contract_adapter.py', '--obligation', 'O21'),
    'O22': ('.venv/bin/python', 'scripts/scoring_contract_adapter.py', '--obligation', 'O22'),

    'O01': ('.venv/bin/python', 'scripts/scoring_contract_adapter.py', '--obligation', 'O01'),
    'O02': ('.venv/bin/python', 'scripts/scoring_contract_adapter.py', '--obligation', 'O02'),
    'O03': ('.venv/bin/python', 'scripts/scoring_contract_adapter.py', '--obligation', 'O03'),
    'O04': ('.venv/bin/python', 'scripts/scoring_contract_adapter.py', '--obligation', 'O04'),
    'O05': ('.venv/bin/python', 'scripts/scoring_contract_adapter.py', '--obligation', 'O05'),
    'O06': ('.venv/bin/python', 'scripts/scoring_contract_adapter.py', '--obligation', 'O06'),
    'O07': ('.venv/bin/python', 'scripts/scoring_contract_adapter.py', '--obligation', 'O07'),
    'O11': ('.venv/bin/python', 'scripts/scoring_contract_adapter.py', '--obligation', 'O11'),
    'O12': ('.venv/bin/python', 'scripts/scoring_contract_adapter.py', '--obligation', 'O12'),
    'O13': ('.venv/bin/python', 'scripts/scoring_contract_adapter.py', '--obligation', 'O13'),
    'O14': ('.venv/bin/python', 'scripts/scoring_contract_adapter.py', '--obligation', 'O14'),
    'O15': ('.venv/bin/python', 'scripts/scoring_contract_adapter.py', '--obligation', 'O15'),
    'O10': ('.venv/bin/python', 'scripts/scoring_contract_adapter.py', '--obligation', 'O10'),
    'O09': ('.venv/bin/python', 'scripts/scoring_contract_adapter.py', '--obligation', 'O09'),
    'O08': ('.venv/bin/python', 'scripts/scoring_contract_adapter.py', '--obligation', 'O08'),
}


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def select(obligations: list[str] | None, gate: str | None) -> tuple[list[str], dict]:
    ledger = json.loads((PACK / 'obligations.json').read_text())['obligations']
    entries = {entry['id']: entry for entry in ledger}
    if len(entries) != len(ledger) or set(entries) != {f'O{i:02}' for i in range(1, 37)}:
        raise ValueError('invalid obligation inventory')
    if gate:
        gates = json.loads((PACK / 'quality-gates.json').read_text())['gates']
        catalog = {entry['id']: entry for entry in gates}
        if len(catalog) != len(gates) or gate not in catalog or gate == 'G0':
            raise ValueError('unknown runtime gate; use authoring validator for G0')
        selected = []
        seen = set()

        def expand(name):
            if name in seen:
                return
            seen.add(name)
            for prerequisite in catalog[name]['prerequisites']:
                expand(prerequisite)
            selected.extend(catalog[name]['obligations'])

        expand(gate)
    else:
        selected = obligations or []
    if not selected or len(selected) != len(set(selected)) or any(x not in entries for x in selected):
        raise ValueError('empty, duplicate or unknown obligation selection')
    return selected, entries


def dispatch(selected: list[str], entries: dict, directory: Path) -> dict:
    results = []
    for oid in selected:
        argv = BINDINGS.get(oid)
        if not argv:
            results.append({'id': oid, 'exit_code': 4, 'reason': 'BINDING_MISSING', 'executed': False})
            continue
        output = directory / f'{oid}.json'
        command = [str(ROOT / argv[0]), *argv[1:], '--output', str(output)]
        log = directory / f'{oid}.log'
        try:
            with log.open('wb') as handle:
                process = subprocess.run(command, cwd=ROOT, stdout=handle, stderr=subprocess.STDOUT,
                                         timeout=1800, check=False)
            code = process.returncode
            result = {'id': oid, 'command': command, 'worker_exit': code, 'executed': True,
                      'artifacts': {str(log): digest(log)}}
            if code != 0:
                result.update(exit_code=2, reason='EXECUTION_FAILED')
            elif not output.is_file():
                result.update(exit_code=4, reason='EVIDENCE_MISSING')
            else:
                receipt = json.loads(output.read_text())
                children = [oid, *entries[oid].get('required_scenario_ids', [])]
                exact = all(sorted(receipt.get(key, [])) == sorted(children)
                            for key in ('selected_ids', 'executed_ids', 'evidenced_ids'))
                valid = exact and receipt.get('status') == 'ACCEPTED' and receipt.get('exit_code') == 0
                result.update(exit_code=0 if valid else 2,
                              reason='ACCEPTED' if valid else 'INCOMPLETE_EVIDENCE')
                result['artifacts'][str(output)] = digest(output)
        except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
            result = {'id': oid, 'command': command, 'exit_code': 2,
                      'reason': 'EXECUTION_FAILED', 'detail': str(exc), 'executed': True}
            if log.is_file():
                result['artifacts'] = {str(log): digest(log)}
        results.append(result)
    codes = {r['exit_code'] for r in results}
    code = next((c for c in (3, 2, 1, 4) if c in codes), 0)
    return {'selected_ids': selected, 'executed_ids': [r['id'] for r in results if r['executed']],
            'evidenced_ids': [r['id'] for r in results if r['exit_code'] == 0],
            'results': results, 'exit_code': code,
            'status': {0: 'ACCEPTED', 1: 'REJECTED', 2: 'REJECTED', 3: 'INVALID', 4: 'BLOCKED'}[code]}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--obligation', action='append')
    group.add_argument('--gate')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    # Evidence output ownership is exclusive; repeat invocations use new paths.
    args.output.parent.mkdir(parents=True, exist_ok=True)
    try:
        handle = args.output.open('x', encoding='utf-8')
    except FileExistsError:
        print(json.dumps({'status': 'INVALID', 'exit_code': 3, 'reason': 'RUN_EXISTS'}))
        return 3
    manifest = {str(p.relative_to(ROOT)): digest(p) for p in
                [PACK / 'obligations.json', PACK / 'quality-gates.json', PACK / 'scenario-variants.json',
                 Path(__file__).resolve()]}
    run_id = 'scoring-contracts-' + uuid.uuid4().hex
    directory = args.output.parent / run_id
    directory.mkdir()
    try:
        selected, entries = select(args.obligation, args.gate)
        result = dispatch(selected, entries, directory)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        result = {'status': 'INVALID', 'exit_code': 3, 'reason': 'POLICY_INVALID', 'detail': str(exc)}
    if any(digest(ROOT / name) != sha for name, sha in manifest.items()):
        result.update(status='REJECTED', exit_code=2, reason='INPUT_HASH_MISMATCH')
    result.update(version='scoring-contract-dispatch-v2', scope=args.gate or 'selected_obligations',
                  run_id=run_id, input_sha256=manifest, serving_authorized=False)
    with handle:
        handle.write(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result))
    return result['exit_code']


if __name__ == '__main__':
    sys.exit(main())
