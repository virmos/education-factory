#!/usr/bin/env python3
"""Fail-closed competitive MVC dispatcher.

A ledger entry is a design; only an executed scoped child produces a receipt.
Absent commands, absent tests and absent children are BLOCKED, never passes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import uuid
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from scripts.competitive_evidence import (
    build_manifest,
    classify_child,
    classify_suites,
    close_ledger,
    compare_installed_dependency,
    compare_runtime_build,
    evaluate_boundary,
    parse_junit,
    promote_receipt_v2,
    reconcile_catalog_inventory,
    reconcile_final,
    rollback_plan,
    run_validity,
    validate_artifact,
    validate_artifact_inventory,
    validate_control_execution,
    validate_correlation,
    validate_manifest,
    validate_verifier_provenance,
)

__all__ = [
    "build_manifest",
    "classify_child",
    "classify_suites",
    "close_ledger",
    "compare_installed_dependency",
    "compare_runtime_build",
    "evaluate_boundary",
    "independent_challenge",
    "parse_junit",
    "promote_receipt_v2",
    "reconcile_catalog_inventory",
    "reconcile_final",
    "rollback_plan",
    "run_validity",
    "validate_artifact",
    "validate_artifact_inventory",
    "validate_control_execution",
    "validate_correlation",
    "validate_manifest",
    "validate_verifier_provenance",
]

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / 'specs/005-competitive-mvc'
TEST_FILE = ROOT / 'tests/integration/test_competitive_mvc.py'
PYTEST = ROOT / '.venv/bin/pytest'

LOCAL_IDS = [f'CM{i:02}' for i in range(1, 25)] + ['CM26', 'CM27', 'CM34']
COMPETITIVE_EXTRA = ['CM25']
SCHOOL_EXTRA = ['CM28', 'CM29', 'CM30', 'CM31', 'CM32', 'CM33']
SCOPES = {'LOCAL': LOCAL_IDS, 'COMPETITIVE': LOCAL_IDS + COMPETITIVE_EXTRA,
          'SCHOOL': LOCAL_IDS + COMPETITIVE_EXTRA + SCHOOL_EXTRA}
EXTERNAL_BY_SCOPE = {'LOCAL': frozenset(), 'COMPETITIVE': frozenset({'CM25'}),
                     'SCHOOL': frozenset({'CM25', *SCHOOL_EXTRA})}

ACTOR_KIND = 'AI'
ACTOR_ID = 'competitive-mvc-dispatcher'
VERIFIER_ID = 'independent-suite'


def digest(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def digest_text(text: str) -> str:
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def now() -> datetime:
    return datetime.now(timezone.utc)


def load_catalog() -> tuple[dict, dict, dict]:
    obligations = json.loads((PACK / 'obligations.json').read_text())['obligations']
    variants = json.loads((PACK / 'scenario-variants.json').read_text())['variants']
    entries = {entry['id']: entry for entry in obligations}
    if len(entries) != len(obligations):
        raise ValueError('duplicate obligation id')
    children: dict[str, list[dict]] = {}
    for variant in variants:
        children.setdefault(variant['parent'], []).append(variant)
    return entries, children, {
        'obligations.json': digest(PACK / 'obligations.json'),
        'scenario-variants.json': digest(PACK / 'scenario-variants.json'),
        'contracts/interfaces.md': digest(PACK / 'contracts/interfaces.md'),
        'contracts/ai-claim.schema.json': digest(PACK / 'contracts/ai-claim.schema.json'),
    }


def select(obligation: str | None, scope: str | None, entries: dict) -> list[str]:
    if obligation:
        if obligation not in entries:
            raise ValueError(f'unknown obligation {obligation!r}')
        return [obligation]
    if scope:
        selected = SCOPES[scope]
    else:
        raise ValueError('scope or obligation required')
    return selected


def _child_selector(entry: dict, child_id: str) -> str:
    base = entry['evaluator_selector']
    return f'{base}[{child_id.split(".", 1)[1]}]'


def _classify_junit(report: dict) -> tuple[str, int, str]:
    tests = report.get('tests', 0)
    failures = report.get('failures', 0) + report.get('errors', 0)
    skipped = report.get('skipped', 0)
    if tests == 0:
        return 'BLOCKED', 4, 'CHILD_MISSING'
    if skipped > 0 and failures == 0:
        return 'BLOCKED', 4, 'CHILD_SKIPPED'
    if failures > 0:
        return 'FAILED', 3, 'CHILD_FAILED'
    return 'AI_VERIFIED', 0, 'EXECUTED_CHILD_PASS'


def _read_junit(path: Path) -> dict:
    root = ET.parse(path).getroot()
    suite = root.find('testsuite') if root.tag == 'testsuites' else root
    if suite is None:
        return {'tests': 0, 'failures': 0, 'errors': 0, 'skipped': 0}
    return {key: int(suite.get(key, 0) or 0)
            for key in ('tests', 'failures', 'errors', 'skipped')}


def run_child(entry: dict, child_id: str, receipt_dir: Path, run_id: str) -> dict:
    started = now()
    selector = _child_selector(entry, child_id)
    xml_path = receipt_dir / f'{entry["id"]}_{child_id.split(".", 1)[1]}.xml'
    record = {
        'schema_version': 'competitive-ai-claim-v1',
        'run_id': run_id,
        'obligation_id': entry['id'],
        'child_id': child_id,
        'actor_kind': ACTOR_KIND,
        'actor_id': ACTOR_ID,
        'verifier_id': VERIFIER_ID,
        'model_identity': 'deterministic-pytest-selector',
        'prompt_sha256': digest_text(entry.get('oracle', '')),
        'claim_scope': 'LOCAL_SYNTHETIC',
        'dataset_origin': 'SYNTHETIC',
        'environment': f'python={sys.version.split()[0]};cwd={ROOT}',
        'source_manifest_sha256': digest(entry['implementation_path'])
        if (ROOT / entry['implementation_path']).is_file() else None,
        'input_sha256': digest(TEST_FILE) if TEST_FILE.is_file() else None,
        'protocol_sha256': digest(PACK / 'scenario-variants.json'),
        'command': ['.venv/bin/pytest', '-q', '--tb=short', f'--junitxml={xml_path}', selector],
        'expected': {'oracle': entry.get('oracle')},
        'observed': {'selector': selector},
        'negative_control': entry.get('wrong_behavior'),
        'nearest_control': entry.get('nearest_control'),
        'limitations': [entry['boundary']] if entry.get('boundary') else [],
        'authentic_qualified': False,
        'serving_authorized': False,
        'superiority_claim': False,
        'artifacts': [],
    }
    if not PYTEST.is_file():
        record['observed']['reason'] = 'PYTEST_MISSING'
        record.update(result='BLOCKED', exit_code=4, started_at=started.isoformat(),
                      finished_at=now().isoformat())
        return record
    if not TEST_FILE.is_file() or not (ROOT / entry['implementation_path']).is_file():
        record['observed']['reason'] = 'BINDING_MISSING'
        record.update(result='BLOCKED', exit_code=4, started_at=started.isoformat(),
                      finished_at=now().isoformat())
        return record
    log = receipt_dir / f'{entry["id"]}_{child_id.split(".", 1)[1]}.log'
    try:
        process = subprocess.run(record['command'], cwd=ROOT, capture_output=True, text=True,
                                 timeout=900, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        record['observed']['reason'] = 'EXECUTION_UNAVAILABLE'
        record['observed']['detail'] = str(exc)
        record.update(result='BLOCKED', exit_code=4, started_at=started.isoformat(),
                      finished_at=now().isoformat())
        return record
    log.write_text(process.stdout + process.stderr, encoding='utf-8')
    record['artifacts'] = [{'path': str(log), 'sha256': digest(log), 'type': 'pytest-log'}]
    if xml_path.is_file():
        report = _read_junit(xml_path)
        record['artifacts'].append({'path': str(xml_path), 'sha256': digest(xml_path),
                                    'type': 'junit-xml'})
    else:
        report = {'tests': 0, 'failures': 0, 'errors': 0, 'skipped': 0}
    result, code, reason = _classify_junit(report)
    record['observed'].update({'pytest_exit_code': process.returncode, 'junit': report,
                               'reason': reason})
    record.update(result=result, exit_code=code, started_at=started.isoformat(),
                  finished_at=now().isoformat(),
                  expires_at=(now() + timedelta(days=30)).isoformat())
    return record


def _case_module(entry: dict) -> Path:
    return TEST_FILE.parent / f'_competitive_{entry["id"].lower()}.py'


def dispatch(selected: list[str], entries: dict, children: dict, receipt_dir: Path,
             run_id: str, external_ids: frozenset[str] = frozenset()) -> dict:
    results = []
    for oid in selected:
        entry = entries[oid]
        if oid in external_ids:
            results.append({'obligation_id': oid, 'result': 'BLOCKED_EXTERNAL',
                            'reason': 'GENUINE_EXTERNAL_EVIDENCE_REQUIRED', 'exit_code': 4,
                            'children': [{'child_id': child_id, 'result': 'BLOCKED_EXTERNAL',
                                          'reason': 'GENUINE_EXTERNAL_EVIDENCE_REQUIRED'}
                                         for child_id in sorted(entry.get('required_children', []))]})
            continue
        expected_children = sorted(entry.get('required_children', []))
        available = sorted(child['id'] for child in children.get(oid, []))
        if expected_children != available or not expected_children:
            results.append({'obligation_id': oid, 'result': 'BLOCKED', 'reason': 'CHILD_INVENTORY_MISMATCH',
                            'expected': expected_children, 'observed': available, 'children': []})
            continue
        if not _case_module(entry).is_file():
            results.append({'obligation_id': oid, 'result': 'BLOCKED', 'reason': 'TEST_NOT_IMPLEMENTED',
                            'exit_code': 4, 'children': [
                                {'child_id': child_id, 'result': 'BLOCKED',
                                 'reason': 'TEST_NOT_IMPLEMENTED'} for child_id in expected_children]})
            continue
        child_records = [run_child(entry, child_id, receipt_dir, run_id)
                         for child_id in expected_children]
        for child_record in child_records:
            (receipt_dir / f'{oid}.{child_record["child_id"].split(".", 1)[1]}.json').write_text(
                json.dumps(child_record, indent=2) + '\n', encoding='utf-8')
        failed = [row for row in child_records if row['result'] != 'AI_VERIFIED']
        if not failed:
            result, code, reason = 'ACCEPTED', 0, 'ALL_CHILDREN_EXECUTED'
        elif any(row['result'] == 'BLOCKED' for row in failed):
            result, code, reason = 'BLOCKED', 4, 'CHILD_BLOCKED'
        else:
            result, code, reason = 'FAILED', 3, 'CHILD_FAILED'
        results.append({'obligation_id': oid, 'result': result, 'reason': reason,
                        'exit_code': code,
                        'children': [{'child_id': row['child_id'], 'result': row['result'],
                                      'reason': row['observed'].get('reason')} for row in child_records]})
    codes = {row.get('exit_code', 4) for row in results}
    code = next((candidate for candidate in (3, 2, 1, 4) if candidate in codes), 0)
    return {
        'schema_version': 'competitive-mvc-dispatch-v1',
        'run_id': run_id,
        'selected_ids': selected,
        'executed_ids': [row['obligation_id'] for row in results if row['children']],
        'evidenced_ids': [row['obligation_id'] for row in results
                          if row['result'] == 'ACCEPTED'],
        'results': results,
        'exit_code': code,
        'status': {0: 'ACCEPTED', 2: 'REJECTED', 3: 'FAILED', 4: 'BLOCKED'}.get(code, 'REJECTED'),
        'scope_selected': True,
        'serving_authorized': False,
    }


def independent_challenge(*, command, cwd=ROOT, timeout=900, verifier_id='independent-challenge',
                          source_path=None):
    source = Path(source_path) if source_path is not None else Path(__file__).resolve()
    try:
        process = subprocess.run(list(command), cwd=cwd, capture_output=True, text=True,
                                 timeout=timeout, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {'ok': False, 'reason': 'CHALLENGE_UNAVAILABLE', 'executed': False, 'detail': str(exc)}
    receipt = {
        'executed': True,
        'verifier_id': verifier_id,
        'command': list(command),
        'returncode': process.returncode,
        'stdout_sha256': digest_text(process.stdout),
        'source_sha256': digest(source) if source.is_file() else None,
    }
    if process.returncode != 0:
        receipt.update(ok=False, reason='CHALLENGE_FAILED')
        return receipt
    receipt.update(ok=True, reason=None)
    return receipt


def self_test() -> int:
    """Negative controls: absent command, absent child and skipped child are BLOCKED."""
    entries = {
        'CM99': {
            'id': 'CM99', 'implementation_path': 'does/not/exist.py',
            'evaluator_selector': 'tests/integration/test_competitive_mvc.py::test_cm99',
            'oracle': 'x', 'wrong_behavior': 'x', 'nearest_control': 'x', 'boundary': 'x',
            'required_children': ['CM99.fake'],
        }
    }
    children = {'CM99': [{'id': 'CM99.fake'}]}
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        outcome = dispatch(['CM99'], entries, children, Path(tmp), 'self-test')
        skipped_xml = Path(tmp) / 'skipped.xml'
        skipped_xml.write_text('<testsuite tests="1" failures="0" errors="0" skipped="1"/>',
                               encoding='utf-8')
        missing_xml = Path(tmp) / 'missing.xml'
        missing_xml.write_text('<testsuite tests="0" failures="0" errors="0" skipped="0"/>',
                               encoding='utf-8')
        passed_xml = Path(tmp) / 'passed.xml'
        passed_xml.write_text('<testsuite tests="1" failures="0" errors="0" skipped="0"/>',
                              encoding='utf-8')
        skipped_result = _classify_junit(_read_junit(skipped_xml))[0]
        missing_result = _classify_junit(_read_junit(missing_xml))[0]
        passed_result = _classify_junit(_read_junit(passed_xml))[0]
    checks = {
        'missing_command_blocked': outcome['status'] == 'BLOCKED',
        'missing_child_inventory': all(
            row['result'] == 'BLOCKED' for row in outcome['results']),
        'never_evidenced': outcome['evidenced_ids'] == [],
        'skipped_child_blocked': skipped_result == 'BLOCKED',
        'absent_child_blocked': missing_result == 'BLOCKED',
        'passed_child_verified': passed_result == 'AI_VERIFIED',
    }
    print(json.dumps({'self_test': checks, 'ok': all(checks.values())}))
    return 0 if all(checks.values()) else 3


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--obligation')
    group.add_argument('--scope', choices=sorted(SCOPES))
    group.add_argument('--self-test', action='store_true')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    if args.output is None:
        print(json.dumps({'status': 'INVALID', 'reason': 'OUTPUT_REQUIRED'}))
        return 2
    args.output.parent.mkdir(parents=True, exist_ok=True)
    try:
        handle = args.output.open('x', encoding='utf-8')
    except FileExistsError:
        print(json.dumps({'status': 'REJECTED', 'exit_code': 2, 'reason': 'RUN_EXISTS'}))
        return 2
    run_id = 'competitive-mvc-' + uuid.uuid4().hex
    receipt_dir = args.output.parent / run_id
    receipt_dir.mkdir()
    try:
        entries, children, manifest = load_catalog()
        selected = select(args.obligation, args.scope, entries)
        if len(selected) != len(set(selected)):
            raise ValueError('duplicate selection')
        external_ids = EXTERNAL_BY_SCOPE.get(args.scope, frozenset()) if args.scope else frozenset()
        result = dispatch(selected, entries, children, receipt_dir, run_id, external_ids)
        result['external_ids'] = sorted(oid for oid in external_ids if oid in selected)
        if any(digest(PACK / name) != sha for name, sha in manifest.items()):
            raise ValueError('INPUT_HASH_MISMATCH')
        result['input_sha256'] = manifest
        result['finished_at'] = now().isoformat()
    except (OSError, ValueError, KeyError, TypeError) as exc:
        result = {'status': 'INVALID', 'exit_code': 3, 'reason': 'POLICY_INVALID',
                  'run_id': run_id, 'detail': str(exc)}
    with handle:
        handle.write(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result))
    return result['exit_code']


if __name__ == '__main__':
    raise SystemExit(main())
