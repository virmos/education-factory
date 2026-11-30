"""Execution receipts bind actual process identity and preserve failed attempts."""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_execution_identity(tmp_path):
    module = importlib.util.find_spec('khtn.governance.scoring_execution')
    assert module is not None, 'actual worker execution identity capture is absent'
    output = tmp_path/'identity.json'
    process = subprocess.run([sys.executable, '-c', '''
import json, sys
from pathlib import Path
from khtn.governance.scoring_execution import capture_identity
import khtn.domain.scoring_contract
Path(sys.argv[1]).write_text(json.dumps(capture_identity(Path(sys.argv[2]), seed=17)))
''', str(output), str(ROOT)], cwd=ROOT, capture_output=True, text=True)
    assert process.returncode == 0, process.stderr
    identity = json.loads(output.read_text())
    assert identity['seed'] == 17
    assert identity['python_executable'] == str(Path(sys.executable).resolve())
    assert identity['installed_versions']['pytest'] == '8.4.2'
    sources = {item['module']: item for item in identity['imports']}
    assert sources['khtn.domain.scoring_contract']['resolved_path'] == str(
        ROOT/'src/khtn/domain/scoring_contract.py')
    from khtn.governance.scoring_execution import verify_identity, source_inventory
    expected = source_inventory(ROOT)
    assert verify_identity(identity, ROOT, expected, identity['installed_versions'], seed=17) == []
    identity['seed'] = 99
    assert 'RUN_IDENTITY_MISMATCH' in verify_identity(
        identity, ROOT, expected, identity['installed_versions'], seed=17)
    identity['seed'] = 17
    sources['khtn.domain.scoring_contract']['resolved_path'] = '/wrong/source.py'
    assert 'RUN_IDENTITY_MISMATCH' in verify_identity(
        identity, ROOT, expected, identity['installed_versions'], seed=17)


def test_result_binding(tmp_path):
    module = importlib.util.find_spec('khtn.governance.scoring_execution')
    assert module is not None, 'producer-bound result verification is absent'
    from khtn.governance.scoring_execution import canonical_sha, verify_result_binding, sha
    manifest = tmp_path/'inputs.json'
    manifest.write_text('{"code":"original"}')
    result = tmp_path/'result.json'
    result.write_text('{"predicted_ticks":100}')
    receipt = {'state':'SUCCEEDED', 'worker_exit':0, 'input_manifest_sha256':sha(manifest),
               'post_input_manifest_sha256':sha(manifest), 'result_sha256':sha(result),
               'path':'semantic', 'mode':'hybrid', 'label':'candidate',
               'artifact_sha256':canonical_sha({'weights':'a','tokenizer':'b'}),
               'effective_config_sha256':canonical_sha({'seed':17})}
    expected = {k:receipt[k] for k in ('path','mode','label','artifact_sha256','effective_config_sha256')}
    assert verify_result_binding(receipt, manifest, result, expected) == []
    # A new code freeze with old predictions must fail, even if the result is unchanged.
    manifest.write_text('{"code":"changed"}')
    assert 'STALE_RESULT' in verify_result_binding(receipt, manifest, result, expected)
    manifest.write_text('{"code":"original"}')
    result.write_text('{"predicted_ticks":0}')
    assert 'STALE_RESULT' in verify_result_binding(receipt, manifest, result, expected)
    result.write_text('{"predicted_ticks":100}')
    receipt['mode'] = 'pure'
    assert 'RUN_IDENTITY_MISMATCH' in verify_result_binding(receipt, manifest, result, expected)


def test_worker_publication(tmp_path):
    module = importlib.util.find_spec('khtn.governance.scoring_execution')
    assert module is not None, 'exclusive atomic worker publication is absent'
    from khtn.governance.scoring_execution import execute_attempt, sha
    source = tmp_path/'input.json'
    source.write_text('{}')
    command = [sys.executable, '-c', "from pathlib import Path; Path('result.json').write_text('{}')"]
    output = tmp_path/'ok'
    receipt = execute_attempt(command, output, {str(source):sha(source)}, timeout=5)
    assert receipt['state'] == 'SUCCEEDED'
    assert receipt['worker_exit'] == 0
    assert receipt['result_sha256'] == sha(output/'result.json')
    original = (output/'terminal.json').read_bytes()
    retry = execute_attempt(command, output, {str(source):sha(source)}, timeout=5)
    assert retry['reason_codes'] == ['RUN_EXISTS']
    assert (output/'terminal.json').read_bytes() == original
    failed = execute_attempt([sys.executable, '-c', "from pathlib import Path; Path('result.json').write_text('{}'); raise SystemExit(7)"],
                             tmp_path/'failed', {str(source):sha(source)}, timeout=5)
    assert failed['state'] == 'FAILED' and failed['worker_exit'] == 7
    assert failed['result_sha256'] is None
    timeout = execute_attempt([sys.executable, '-c', 'import time; time.sleep(10)'],
                              tmp_path/'timeout', {str(source):sha(source)}, timeout=.1)
    assert timeout['state'] == 'FAILED' and 'TIMEOUT' in timeout['reason_codes']
    drift = execute_attempt([sys.executable, '-c', f"from pathlib import Path; Path({str(source)!r}).write_text('changed'); Path('result.json').write_text('{{}}')"],
                            tmp_path/'drift', {str(source):sha(source)}, timeout=5)
    assert drift['state'] == 'FAILED' and 'INPUT_HASH_MISMATCH' in drift['reason_codes']


def runtime_dossier(tmp_path, include_model=False, corpus_rows=None):
    from khtn.governance.scoring_execution import installed_versions, sha, source_inventory
    root = tmp_path/'dossier'
    root.mkdir(parents=True)
    # Open development fixture; never consume the sealed R6 item text.
    if corpus_rows is None:
        row = (ROOT/'tests/fixtures/scoring/scoring_benchmark_v1.jsonl').read_text().splitlines()[0]
        corpus_text = row+'\n'
    else:
        corpus_text = '\n'.join(json.dumps(item) for item in corpus_rows)+'\n'
    (root/'corpus.jsonl').write_text(corpus_text)
    case_count = len([line for line in corpus_text.splitlines() if line.strip()])
    (root/'corpus-manifest.json').write_text(json.dumps({'sha256':sha(root/'corpus.jsonl'), 'case_count':case_count}))
    manifest = {'schema_version':'scoring-input-manifest-v2', 'label':'synthetic-candidate',
                'repo_root':str(root), 'code_root':str(ROOT), 'code_files':source_inventory(ROOT),
                'data_files':{name:sha(root/name) for name in ('corpus.jsonl','corpus-manifest.json')},
                'corpus':'corpus.jsonl', 'corpus_manifest':'corpus-manifest.json', 'artifact':None,
                'installed_versions':installed_versions(),
                'effective_configs':{'deterministic':{'schema_version':'scoring-effective-config-v2','mode':'deterministic','seed':0,'device':'cpu'}}}
    manifest['code_files']['uv.lock'] = sha(ROOT/'uv.lock')
    if include_model:
        from ml.scoring_model import DEFAULT_MODEL_DIR, DEFAULT_MAX_LENGTH, load_config
        from ml.ordinal_calibration import load_ordinal
        for path, mode in [('semantic', 'hybrid'), ('semantic_pure', 'pure')]:
            manifest['effective_configs'][path] = {
                'schema_version':'scoring-effective-config-v2','mode':mode, 'seed':0, 'device':'cpu', 'dtype':'torch.float32',
                'max_length':DEFAULT_MAX_LENGTH, 'truncation':'longest_first',
                'scoring':load_config(DEFAULT_MODEL_DIR), 'ordinal':load_ordinal(DEFAULT_MODEL_DIR)}
        # Separate read-only legacy bytes from an explicit test v2 configuration.
        import os
        model_copy=root/'model'
        model_copy.mkdir()
        for source in DEFAULT_MODEL_DIR.rglob('*'):
            if source.is_file() and '.git' not in source.parts:
                target=model_copy/source.relative_to(DEFAULT_MODEL_DIR)
                target.parent.mkdir(parents=True,exist_ok=True)
                os.link(source,target)
        (model_copy/'effective_configuration.json').write_text(json.dumps({
            'schema_version':'scoring-effective-config-v2','paths':{
                path:manifest['effective_configs'][path] for path in ('semantic','semantic_pure')}}))
        # Identity-only fixture lineage tests byte binding, not upstream history.
        (model_copy/'fixture-calibration.json').write_text('{"origin":"TEST_FIXTURE_ONLY"}')
        def binding(name):return {'path':name,'sha256':sha(root/name)}
        lineage={'schema_version':'scoring-artifact-v2','upstream':{
            'repository':'TEST_FIXTURE_ONLY_NO_UPSTREAM_CLAIM','revision':sha(model_copy/'model.safetensors'),
            'weights':[binding('model/model.safetensors')]},'transformations':[],
            'calibration':[{'receipt':binding('model/fixture-calibration.json'),
                            'data':[binding('corpus-manifest.json')]}],
            'historical_receipts':[binding('model/training_receipt.json')],
            'effective_configuration_sha256':sha(model_copy/'effective_configuration.json'),
            'parameter_origins':{path:{f'{section}.{key}':'inherited_fixed_policy'
                for section in ('scoring','ordinal') for key in manifest['effective_configs'][path][section]}
                for path in ('semantic','semantic_pure')},
            'files':{str(p.relative_to(model_copy)):sha(p) for p in model_copy.rglob('*') if p.is_file()}}
        (model_copy/'artifact_lineage.json').write_text(json.dumps(lineage))
    (root/'effective-config.json').write_text(json.dumps(manifest['effective_configs']))
    frozen = subprocess.run([sys.executable, str(ROOT/'scripts/freeze_scoring_candidate.py'),
                             '--format', 'v2', *(['--model',str(model_copy)] if include_model else ['--deterministic-only']),
                             '--label', manifest['label'],
                             '--repo-root', str(root), '--code-root', str(ROOT),
                             '--corpus', str(root/'corpus.jsonl'),
                             '--corpus-manifest', str(root/'corpus-manifest.json'),
                             '--effective-config', str(root/'effective-config.json'),
                             '--output', str(root/'candidate-inputs.json')],
                            cwd=ROOT, capture_output=True, text=True)
    assert frozen.returncode == 0, frozen.stderr + frozen.stdout
    assert json.loads(frozen.stdout)['approval_created'] is False
    (root/'baseline-inputs.json').write_text('{}')
    (root/'baseline-references.json').write_text('{}')
    policy=json.loads((ROOT/'src/khtn/governance/scoring_policy_v2.json').read_text())
    policy.update(corpus={'thresholds':'thresholds.json','manifest':'corpus-manifest.json'},
                  baseline={'input_manifest':'baseline-inputs.json','reference_inventory':'baseline-references.json'},
                  candidate={'input_manifest':'candidate-inputs.json'}, evaluator_manifest='evaluator.json')
    (root/'policy.json').write_text(json.dumps(policy))
    (root/'thresholds.json').write_text(json.dumps({'thresholds':policy['thresholds']}))
    (root/'evaluator.json').write_text(json.dumps({name:sha(ROOT/name) for name in
        ['src/khtn/governance/scoring_acceptance.py','src/khtn/governance/scoring_policy_v2.json',
         'scripts/scoring_acceptance.py', 'src/khtn/governance/scoring_execution.py',
         'specs/004-scoring-competitiveness/contracts/run-receipt.schema.json',
         'src/khtn/governance/scoring_metrics.py']}))
    roles={'policy':'policy.json','thresholds':'thresholds.json','corpus_manifest':'corpus-manifest.json',
           'baseline_inputs':'baseline-inputs.json','candidate_inputs':'candidate-inputs.json',
           'baseline_references':'baseline-references.json','evaluator':'evaluator.json'}
    anchor = tmp_path/'anchor.json'
    anchor.write_text(json.dumps({'anchor_id':'synthetic-test','approver':'TEST_FIXTURE_ONLY',
        'approved_scope':'offline','approved_at':'2026-09-12T00:00:00Z',
        'bindings':{role:{'path':name,'sha256':sha(root/name)} for role,name in roles.items()}}))
    return root, anchor


def test_real_benchmark_receipt(tmp_path):
    from khtn.governance.scoring_execution import sha
    root,anchor=runtime_dossier(tmp_path, include_model=True)
    output=root/'run'
    command=[sys.executable,str(ROOT/'scripts/run_scoring_round_paths.py'),
             '--input-manifest',str(root/'candidate-inputs.json'),'--anchor',str(anchor),
             '--label','synthetic-candidate','--output-dir',str(output)]
    result=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,timeout=120)
    assert result.returncode==0,(result.stdout,result.stderr,
        (output/'deterministic/worker.log').read_text() if (output/'deterministic/worker.log').exists() else '')
    receipt=json.loads((output/'deterministic/receipt.json').read_text())
    assert receipt['state']=='SUCCEEDED'
    assert receipt['mode']=='deterministic' and receipt['artifact_sha256'] is None
    assert receipt['case_count']==1 and receipt['criterion_count']==1
    assert receipt['result_sha256']==sha(output/'deterministic/result.json')
    identity=json.loads((output/'deterministic/identity.json').read_text())
    assert identity['python_hash_seed']=='0'
    assert any(row['module']=='scripts.benchmark_scoring' for row in identity['imports'])
    from jsonschema import Draft202012Validator, FormatChecker
    schema=json.loads((ROOT/'specs/004-scoring-competitiveness/contracts/run-receipt.schema.json').read_text())
    Draft202012Validator(schema,format_checker=FormatChecker()).validate(receipt)
    for path, mode in [('semantic', 'hybrid'), ('semantic_pure', 'pure')]:
        model_receipt = json.loads((output/path/'receipt.json').read_text())
        assert model_receipt['state'] == 'SUCCEEDED'
        assert model_receipt['mode'] == mode
        assert model_receipt['artifact_sha256'] is not None
        model_identity = json.loads((output/path/'identity.json').read_text())
        assert any(item['module'] == 'ml.scoring_model' for item in model_identity['imports'])
        assert model_receipt['result_sha256'] == sha(output/path/'result.json')
        Draft202012Validator(schema,format_checker=FormatChecker()).validate(model_receipt)
    from khtn.governance.scoring_acceptance import check_execution_entry
    entry = {'input_manifest':'candidate-inputs.json', 'execution_dir':'run', 'label':'synthetic-candidate'}
    paths = ['deterministic', 'semantic', 'semantic_pure']
    assert check_execution_entry(entry, root, paths, sha(anchor)) == []
    from khtn.governance.scoring_metrics import read_inventory, check_inventory, check_metrics
    inventory = read_inventory(root/'corpus.jsonl')
    for path in paths:
        raw = json.loads((output/path/'result.json').read_text())
        assert check_inventory(raw, inventory) == []
        assert check_metrics(raw, inventory) == []
    original_manifest = (root/'candidate-inputs.json').read_bytes()
    (root/'candidate-inputs.json').write_bytes(original_manifest+b' ')
    assert any(e['reason'] == 'STALE_RESULT' for e in check_execution_entry(entry, root, paths, sha(anchor)))
    (root/'candidate-inputs.json').write_bytes(original_manifest)
    result_path = output/'semantic/result.json'
    original_result = result_path.read_bytes()
    result_path.write_text('{}')
    assert any(e['reason'] == 'STALE_RESULT' for e in check_execution_entry(entry, root, paths, sha(anchor)))
    result_path.write_bytes(original_result)
    replay=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,timeout=30)
    assert replay.returncode==3
    assert json.loads(replay.stdout)['reason_codes']==['RUN_EXISTS']
    # Change the corpus after freeze. No worker may publish a successful result.
    (root/'original-corpus.jsonl').write_bytes((root/'corpus.jsonl').read_bytes())
    (root/'corpus.jsonl').write_text('changed-after-freeze')
    failed_output = root/'drifted-run'
    failed_command = [str(failed_output) if arg == str(output) else arg for arg in command]
    failed = subprocess.run(failed_command, cwd=ROOT, capture_output=True, text=True, timeout=30)
    assert failed.returncode == 2, failed.stdout + failed.stderr
    failed_receipt = json.loads((failed_output/'deterministic/receipt.json').read_text())
    assert failed_receipt['state'] == 'FAILED'
    assert 'INPUT_HASH_MISMATCH' in failed_receipt['failure_codes']
    assert failed_receipt['result_sha256'] is None
    Draft202012Validator(schema,format_checker=FormatChecker()).validate(failed_receipt)
