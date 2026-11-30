"""V2 scoring producer: frozen inputs, actual imports and atomic receipts."""
from __future__ import annotations

import json
import os
import random
import sys
from pathlib import Path

from khtn.governance.scoring_acceptance import confined_path, strict_json, verify_policy_anchor
from khtn.governance.scoring_execution import (
    atomic_json, canonical_sha, capture_identity, execute_attempt, manifest_hashes,
    sha, verify_identity, verify_result_binding, verify_installed_lock,
)

MODES = {'deterministic':'deterministic', 'semantic':'hybrid', 'semantic_pure':'pure'}


def worker(args):
    from scripts.benchmark_scoring import run
    from khtn.domain.scoring_contract import PROVENANCE_MODEL, PROVENANCE_RULE

    manifest = strict_json(args.input_manifest)
    if verify_installed_lock(Path(manifest['code_root'])/'uv.lock', manifest['installed_versions']):
        raise ValueError('RUN_IDENTITY_MISMATCH: dependency lock')
    config = manifest['effective_configs'][args.path]
    from ml.scoring_model import validate_effective_configuration
    validate_effective_configuration(config)
    mode = MODES[args.path]
    if config['mode'] != mode or manifest['label'] != args.label:
        raise ValueError('RUN_IDENTITY_MISMATCH')
    seed = config['seed']
    random.seed(seed)
    infer = None
    scorer = None
    if mode != 'deterministic':
        import torch
        from ml.scoring_model import RubricSemanticScorer
        torch.manual_seed(seed)
        torch.use_deterministic_algorithms(True)
        scorer = RubricSemanticScorer.load_v2(manifest['artifact']['root'], mode=mode)
        if scorer is None:
            raise ValueError('model unavailable')
        if (scorer.effective_configuration != config
                or dict(scorer.config) != config['scoring'] or dict(scorer.ordinal) != config['ordinal']
                or scorer.max_length != config['max_length']
                or str(next(scorer.model.parameters()).dtype) != config['dtype']
                or config['truncation'] != 'longest_first'):
            raise ValueError('RUN_IDENTITY_MISMATCH: effective configuration')
        infer = scorer.infer
    root = Path(manifest['repo_root'])
    corpus = confined_path(root, manifest['corpus'])
    corpus_manifest = confined_path(root, manifest['corpus_manifest'])
    identity = capture_identity(Path(manifest['code_root']), seed=seed)
    if identity['python_hash_seed'] != str(seed) or verify_identity(
            identity, Path(manifest['code_root']), manifest['code_files'],
            manifest['installed_versions'], seed=seed):
        raise ValueError('RUN_IDENTITY_MISMATCH: imports/environment')
    result, code = run(corpus, corpus_manifest, None, infer=infer,
                       provenance=PROVENANCE_RULE if mode == 'deterministic' else PROVENANCE_MODEL,
                       version=2)
    # Capture again after lazy imports/inference, never describe only the parent.
    identity = capture_identity(Path(manifest['code_root']), seed=seed)
    if verify_identity(identity, Path(manifest['code_root']), manifest['code_files'],
                       manifest['installed_versions'], seed=seed):
        raise ValueError('RUN_IDENTITY_MISMATCH: post-inference imports')
    atomic_json(Path('identity.json'), identity)
    atomic_json(Path('result.json'), result)
    return code


def orchestrate(args):
    manifest_path = args.input_manifest.resolve()
    manifest = strict_json(manifest_path)
    root = Path(manifest['repo_root'])
    anchor = strict_json(args.anchor)
    errors = verify_policy_anchor(confined_path(root, anchor['bindings']['policy']['path']), args.anchor, root)
    manifest_binding = [anchor['bindings'][role] for role in ('baseline_inputs', 'candidate_inputs')
                        if confined_path(root, anchor['bindings'][role]['path']) == manifest_path]
    if errors or len(manifest_binding) != 1 or manifest_binding[0]['sha256'] != sha(manifest_path):
        print(json.dumps({'status':'REJECTED', 'reason_codes':['INPUT_HASH_MISMATCH'], 'errors':errors}))
        return 2
    if (manifest.get('schema_version') != 'scoring-input-manifest-v2'
            or args.label != manifest['label'] or not args.paths
            or len(set(args.paths)) != len(args.paths)
            or any(path not in MODES or path not in manifest['effective_configs'] for path in args.paths)):
        print(json.dumps({'status':'INVALID', 'reason_codes':['POLICY_INVALID']}))
        return 3
    output = args.output_dir.resolve()
    try:
        output.mkdir(parents=True, exist_ok=False)
    except FileExistsError:
        print(json.dumps({'status':'INVALID', 'reason_codes':['RUN_EXISTS']}))
        return 3
    args.v2_owned_directory = True
    atomic_json(output/'input-manifest.json', manifest)
    input_hashes = manifest_hashes(manifest)
    lock = Path(manifest['code_root'])/'uv.lock'
    if manifest['code_files'].get('uv.lock') != sha(lock):
        raise ValueError('INPUT_HASH_MISMATCH: missing dependency lock binding')
    input_hashes[str(manifest_path)] = sha(manifest_path)
    input_hashes[str(args.anchor.resolve())] = sha(args.anchor)
    results = {}
    for path in args.paths:
        config = manifest['effective_configs'][path]
        if config['mode'] != MODES[path] or type(config['seed']) is not int:
            raise ValueError('invalid effective path configuration')
        command = [sys.executable, str(Path(manifest['code_root'])/'scripts/run_scoring_round_paths.py'),
                   '--worker', '--code-root', manifest['code_root'], '--input-manifest', str(manifest_path),
                   '--label', args.label, '--path', path, '--output-dir', str(output/path)]
        environment = dict(os.environ)
        environment['PYTHONHASHSEED'] = str(config['seed'])
        attempt = execute_attempt(command, output/path, input_hashes, parent_run_id=args.parent_run_id,
                                  environment=environment)
        identity_path = output/path/'identity.json'
        identity = strict_json(identity_path) if identity_path.is_file() else None
        failure_codes = list(attempt['reason_codes'])
        if identity is None:
            failure_codes.append('RUN_IDENTITY_MISMATCH')
        else:
            failure_codes += verify_identity(identity, Path(manifest['code_root']), manifest['code_files'],
                                              manifest['installed_versions'], seed=config['seed'])
        artifact_sha = None if path == 'deterministic' else canonical_sha(manifest['artifact']['files'])
        receipt = {
            'schema_version':'scoring-run-receipt-v2', 'run_id':output.name+'/'+path,
            'parent_run_id':args.parent_run_id, 'label':args.label, 'path':path, 'mode':MODES[path],
            'state':'FAILED' if failure_codes else 'SUCCEEDED',
            'started_at':attempt['started_at'], 'finished_at':attempt['finished_at'],
            'input_manifest_sha256':input_hashes[str(manifest_path)],
            'post_input_manifest_sha256':sha(manifest_path),
            'policy_anchor_sha256':sha(args.anchor),
            'corpus_sha256':manifest['data_files'][manifest['corpus']],
            'artifact_sha256':artifact_sha, 'effective_config_sha256':canonical_sha(config),
            'environment_sha256':sha(identity_path) if identity else canonical_sha({'unavailable':True}),
            'imports':identity['imports'] if identity else [],
            'worker_exit':attempt['worker_exit'] if attempt['worker_exit'] is not None else -1,
            'result_sha256':None if failure_codes else attempt['result_sha256'],
            'case_count':0, 'criterion_count':0, 'failure_codes':sorted(set(failure_codes)),
        }
        if not failure_codes:
            result = strict_json(output/path/'result.json')
            receipt['case_count'] = len(result['per_case'])
            receipt['criterion_count'] = sum(len(row['proposed_ticks']) for row in result['per_case'])
            if receipt['case_count'] == 0 or receipt['criterion_count'] == 0:
                receipt.update(state='FAILED', failure_codes=['INVENTORY_MISMATCH'], result_sha256=None)
            bound_errors = verify_result_binding(receipt, manifest_path, output/path/'result.json',
                                                 {'label':args.label, 'path':path, 'mode':MODES[path]})
            if bound_errors:
                receipt.update(state='FAILED', failure_codes=bound_errors, result_sha256=None)
        atomic_json(output/path/'receipt.json', receipt)
        results[path] = {'state':receipt['state'], 'receipt_sha256':sha(output/path/'receipt.json')}
    success = all(row['state'] == 'SUCCEEDED' for row in results.values())
    atomic_json(output/'summary.json', {'state':'SUCCEEDED' if success else 'FAILED', 'paths':results,
                                       'input_manifest_sha256':sha(manifest_path), 'serving_authorized':False})
    print(json.dumps({'state':'SUCCEEDED' if success else 'FAILED', 'paths':results}))
    return 0 if success else 2
