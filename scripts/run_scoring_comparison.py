#!/usr/bin/env python3
"""Run both frozen scoring manifests after consuming a confirmation claim.

This produces local execution evidence, not independent custody approval or a
competitiveness verdict. Existing policy anchors remain mandatory for each run.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from khtn.governance.scoring_acceptance import confined_path, strict_json  # noqa: E402
from khtn.governance.scoring_execution import atomic_json, sha, verify_result_binding  # noqa: E402
from scripts.compare_scoring_candidates import claim_confirmation  # noqa: E402


def execute_pair(lock_path, custody, expected_digest, anchor, output):
    lock_path, anchor, output = (Path(path).resolve() for path in (lock_path, anchor, output))
    if sha(lock_path) != expected_digest:
        raise ValueError('COMPARISON_INPUT_DRIFT')
    lock = strict_json(lock_path)
    bindings = lock['bindings']
    if lock.get('schema_version') == 'scoring-comparison-lock-v4':
        if set(bindings) != {'protocol', 'confirmation', 'candidate', 'baseline',
                             'split_receipt', 'split_admission'}:
            raise ValueError('COMPARISON_LOCK_INVALID')
        from scripts.build_scoring_evaluation import consume_split_receipt, _Reject
        try:
            consume_split_receipt(bindings['split_receipt']['path'], bindings['confirmation']['path'],
                                  bindings['split_admission']['path'],
                                  Path(custody) / 'split-access' / 'access.json')
        except _Reject as exc:
            raise ValueError(exc.reason) from None
    protocol = strict_json(Path(bindings['protocol']['path']))
    paths = protocol.get('execution_paths')
    if (not isinstance(paths, list) or not paths or len(paths) != len(set(paths))
            or any(path not in ('deterministic', 'semantic', 'semantic_pure') for path in paths)):
        raise ValueError('COMPARISON_PATHS_INVALID')
    manifests = {role: strict_json(Path(bindings[role]['path'])) for role in ('baseline', 'candidate')}
    for manifest in manifests.values():
        corpus = confined_path(Path(manifest['repo_root']), manifest['corpus'])
        if (corpus.resolve() != Path(bindings['confirmation']['path']).resolve()
                or sha(corpus) != bindings['confirmation']['sha256']
                or any(path not in manifest['effective_configs'] for path in paths)):
            raise ValueError('COMPARISON_CORPUS_MISMATCH')
    # An existing output is rejected before consuming data; after the claim,
    # every failure leaves the confirmation consumed and preserves its logs.
    anchor_digest = sha(anchor)
    output.mkdir(parents=True, exist_ok=False)
    claim = claim_confirmation(lock_path, custody, expected_lock_sha256=expected_digest)
    atomic_json(output/'claim.json', claim)
    runs = {}
    try:
        for role, manifest in manifests.items():
            if (sha(lock_path) != expected_digest or sha(anchor) != anchor_digest
                    or any(sha(Path(item['path'])) != item['sha256'] for item in bindings.values())):
                raise ValueError('COMPARISON_INPUT_DRIFT')
            command = [sys.executable, str(ROOT/'scripts/run_scoring_round_paths.py'),
                       '--input-manifest', bindings[role]['path'], '--anchor', str(anchor),
                       '--label', manifest['label'], '--output-dir', str(output/role),
                       '--paths', ','.join(paths)]
            with (output/(role+'.log')).open('wb') as log:
                process = subprocess.run(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
                                         timeout=1800 * len(paths) + 60, check=False)
            if process.returncode != 0:
                raise ValueError('COMPARISON_WORKER_FAILED')
            receipts = {}
            for path in paths:
                receipt_path = output/role/path/'receipt.json'
                receipt = strict_json(receipt_path)
                result_path = output/role/path/'result.json'
                if (receipt['policy_anchor_sha256'] != anchor_digest
                        or receipt['corpus_sha256'] != bindings['confirmation']['sha256']
                        or verify_result_binding(receipt, Path(bindings[role]['path']), result_path,
                                                 {'path': path, 'label': manifest['label']})):
                    raise ValueError('COMPARISON_RESULT_MISMATCH')
                receipts[path] = {'receipt_sha256': sha(receipt_path), 'result_sha256': sha(result_path)}
            runs[role] = receipts
        if (sha(lock_path) != expected_digest or sha(anchor) != anchor_digest
                or any(sha(Path(item['path'])) != item['sha256'] for item in bindings.values())):
            raise ValueError('COMPARISON_INPUT_DRIFT')
        state, reason = 'SUCCEEDED', None
    except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired) as exc:
        state, reason = 'FAILED', str(exc)
    receipt = {'schema_version': 'scoring-paired-execution-v1', 'state': state,
               'reason': reason, 'runs': runs, 'lock_sha256': expected_digest,
               'claim_sha256': sha(output/'claim.json'), 'policy_anchor_sha256': anchor_digest,
               'confirmation_identity_sha256': claim['confirmation_identity_sha256'],
               'superiority_claim': False, 'serving_authorized': False}
    atomic_json(output/'paired-execution.json', receipt)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('lock', 'custody', 'anchor', 'output'):
        parser.add_argument('--'+name, type=Path, required=True)
    parser.add_argument('--expected-lock-sha256', required=True)
    args = parser.parse_args()
    try:
        receipt = execute_pair(args.lock, args.custody, args.expected_lock_sha256, args.anchor, args.output)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(json.dumps({'state': 'REJECTED', 'reason': str(exc), 'serving_authorized': False}))
        return 2
    print(json.dumps(receipt))
    return 0 if receipt['state'] == 'SUCCEEDED' else 2


if __name__ == '__main__':
    raise SystemExit(main())
