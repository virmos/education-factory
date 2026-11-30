"""File-backed acceptance v2 controls; synthetic policy files contain no R6 items."""
import copy
import json
import subprocess
import sys
from pathlib import Path

from khtn.governance import scoring_acceptance

ROOT = Path(__file__).resolve().parents[2]
POLICY = ROOT / 'src/khtn/governance/scoring_policy_v2.json'


def test_mandatory_policy(tmp_path):
    policy = json.loads(POLICY.read_text())
    validator = getattr(scoring_acceptance, 'validate_mandatory_policy', None)
    assert callable(validator), 'mandatory policy enforcement is absent'
    assert validator(policy) == []
    mutants = []
    for field in ('paths', 'strict_paths', 'threshold_paths', 'model_paths', 'required_metric_paths',
                  'thresholds', 'critical_slices'):
        for bad in ([], None, False, 'semantic', [None], [True]):
            mutant = copy.deepcopy(policy)
            mutant[field] = bad
            mutants.append((field, mutant))
        mutant = copy.deepcopy(policy)
        mutant[field].append(mutant[field][0])
        mutants.append((field + '-duplicate', mutant))
    for field in ('thresholds', 'critical_slices'):
        mutant = copy.deepcopy(policy)
        mutant[field][0]['id'] = 'unknown'
        mutants.append((field + '-unknown', mutant))
    for bad in ([], None, False):
        mutant = copy.deepcopy(policy)
        mutant['baseline_relative'] = {'metrics': bad}
        mutants.append(('relative', mutant))
    mutant = copy.deepcopy(policy)
    mutant['thresholds'][0]['value'] = 0.1
    mutants.append(('weakened-floor', mutant))
    mutant = copy.deepcopy(policy)
    mutant['critical_slices'][0]['tolerance'] = True
    mutants.append(('bool-tolerance', mutant))
    for label, mutant in mutants:
        errors = validator(mutant)
        assert errors, label
        assert all(error['reason'] == 'POLICY_INVALID' for error in errors), label
    # Raw CLI parser must reject duplicate object keys, numeric strings and NaN.
    for index, document in enumerate([policy, *[m for _, m in mutants]]):
        spec = tmp_path / f'policy-{index}.json'
        output = tmp_path / f'result-{index}.json'
        spec.write_text(json.dumps(document))
        process = subprocess.run([sys.executable, str(ROOT / 'scripts/scoring_acceptance.py'),
                                  '--spec', str(spec), '--validate-policy-only', '--output', str(output)],
                                 capture_output=True, text=True)
        assert process.returncode == (0 if index == 0 else 3), (index, process.stdout, process.stderr)
        result = json.loads(output.read_text())
        assert result['scope'] == 'policy_validation'
        assert result['serving_authorized'] is False
        assert result['status'] == ('VALID' if index == 0 else 'INVALID')
    for index, raw in enumerate(['{"paths": [], "paths": []}', '{"value": NaN}']):
        spec = tmp_path / f'raw-{index}.json'
        output = tmp_path / f'raw-result-{index}.json'
        spec.write_text(raw)
        process = subprocess.run([sys.executable, str(ROOT / 'scripts/scoring_acceptance.py'),
                                  '--spec', str(spec), '--validate-policy-only', '--output', str(output)],
                                 capture_output=True, text=True)
        assert process.returncode == 3
        assert json.loads(output.read_text())['reason_codes'] == ['POLICY_INVALID']


def test_trusted_policy_hashes(tmp_path):
    import hashlib

    verify = getattr(scoring_acceptance, 'verify_policy_anchor', None)
    assert callable(verify), 'trusted policy byte binding is absent'
    root = tmp_path / 'dossier'
    root.mkdir()
    spec = json.loads(POLICY.read_text())
    spec.update(corpus={'thresholds': 'thresholds.json', 'manifest': 'corpus-manifest.json'},
                baseline={'input_manifest': 'baseline-inputs.json',
                          'reference_inventory': 'baseline-references.json'},
                candidate={'input_manifest': 'candidate-inputs.json'},
                evaluator_manifest='evaluator.json')
    (root / 'policy.json').write_text(json.dumps(spec))
    (root / 'thresholds.json').write_text(json.dumps({'thresholds': spec['thresholds']}))
    for name in ('corpus-manifest', 'baseline-inputs', 'candidate-inputs', 'baseline-references'):
        (root / f'{name}.json').write_text('{}\n')
    sources = ['src/khtn/governance/scoring_acceptance.py',
               'src/khtn/governance/scoring_policy_v2.json', 'scripts/scoring_acceptance.py', 'src/khtn/governance/scoring_execution.py',
         'specs/004-scoring-competitiveness/contracts/run-receipt.schema.json',
         'src/khtn/governance/scoring_metrics.py']
    (root / 'evaluator.json').write_text(json.dumps({name: hashlib.sha256((ROOT/name).read_bytes()).hexdigest()
                                                  for name in sources}))
    roles = {'policy': 'policy.json', 'thresholds': 'thresholds.json',
             'corpus_manifest': 'corpus-manifest.json', 'baseline_inputs': 'baseline-inputs.json',
             'candidate_inputs': 'candidate-inputs.json', 'baseline_references': 'baseline-references.json',
             'evaluator': 'evaluator.json'}
    anchor = {'anchor_id': 'synthetic-control', 'approver': 'TEST_FIXTURE_ONLY',
              'approved_scope': 'offline', 'approved_at': '2026-09-12T00:00:00Z',
              'bindings': {role: {'path': name, 'sha256': hashlib.sha256((root/name).read_bytes()).hexdigest()}
                           for role, name in roles.items()}}
    path = tmp_path / 'approved-anchor.json'
    path.write_text(json.dumps(anchor))
    assert verify(root/'policy.json', path, root) == []
    def cli(expected_code, expected_reason):
        output = tmp_path / 'verdict.json'
        result = subprocess.run([sys.executable, str(ROOT/'scripts/scoring_acceptance.py'),
                                 '--spec', str(root/'policy.json'), '--anchor', str(path),
                                 '--repo-root', str(root), '--output', str(output)],
                                capture_output=True, text=True)
        assert result.returncode == expected_code, result.stderr
        assert expected_reason in json.loads(output.read_text())['reason_codes']
    # Valid byte provenance cannot confer acceptance before runtime receipts exist.
    cli(4, 'EXECUTION_BINDING_MISSING')
    for role, name in roles.items():
        original = (root/name).read_bytes()
        (root/name).write_bytes(original+b' ')
        errors = verify(root/'policy.json', path, root)
        assert any(e['reason'] == 'INPUT_HASH_MISMATCH' for e in errors), role
        cli(2, 'INPUT_HASH_MISMATCH')
        (root/name).write_bytes(original)
    for field in ('approver', 'approved_at', 'approved_scope', 'anchor_id'):
        mutated = copy.deepcopy(anchor)
        del mutated[field]
        path.write_text(json.dumps(mutated))
        assert any(e['reason'] == 'POLICY_INVALID' for e in verify(root/'policy.json', path, root))
    path.write_text(json.dumps(anchor))
    # Same approved hashes cannot be redirected outside the recorded repository.
    mutated = copy.deepcopy(anchor)
    mutated['bindings']['candidate_inputs']['path'] = '../candidate-inputs.json'
    path.write_text(json.dumps(mutated))
    assert any(e['reason'] == 'POLICY_INVALID' for e in verify(root/'policy.json', path, root))


def open_benchmark(tmp_path):
    import hashlib
    from scripts.benchmark_scoring import run
    corpus=tmp_path/'open.jsonl'
    lines=(ROOT/'tests/fixtures/scoring/scoring_benchmark_v1.jsonl').read_text().splitlines()[:2]
    corpus.write_text('\n'.join(lines)+'\n')
    manifest=tmp_path/'open.manifest.json'
    manifest.write_text(json.dumps({'sha256':hashlib.sha256(corpus.read_bytes()).hexdigest(),'case_count':2}))
    result,code=run(corpus,manifest,version=2)
    assert code==0
    return corpus,result


def validate_result_cli(tmp_path, corpus, document, name, reason=None):
    path=tmp_path/(name+'.json')
    output=tmp_path/(name+'-verdict.json')
    path.write_text(json.dumps(document))
    process=subprocess.run([sys.executable,str(ROOT/'scripts/scoring_acceptance.py'),'--spec',str(POLICY),
                            '--validate-result',str(path),'--corpus',str(corpus),'--output',str(output)],
                           capture_output=True,text=True)
    assert process.returncode==(2 if reason else 0),process.stdout+process.stderr
    verdict=json.loads(output.read_text())
    assert verdict['scope']=='result_validation'
    assert verdict['reason_codes']==([reason] if reason else [])
    assert verdict['serving_authorized'] is False


def test_inventory_completeness(tmp_path):
    import importlib.util
    assert importlib.util.find_spec('khtn.governance.scoring_metrics') is not None, 'exact inventory evaluator absent'
    from khtn.governance.scoring_metrics import read_inventory, check_inventory
    corpus,result=open_benchmark(tmp_path)
    inventory=read_inventory(corpus)
    assert len(inventory['cases'])==2 and len(inventory['criteria'])==2
    assert check_inventory(result,inventory)==[]
    validate_result_cli(tmp_path,corpus,result,'inventory-control')
    reordered=copy.deepcopy(result)
    reordered['per_case'].reverse()
    reordered['prediction_records'].reverse()
    assert check_inventory(reordered,inventory)==[]
    for field in ('per_case','prediction_records'):
        for operation in ('missing','duplicate','extra'):
            bad=copy.deepcopy(result)
            if operation=='missing':
                bad[field].pop()
            elif operation=='duplicate':
                bad[field].append(copy.deepcopy(bad[field][0]))
            else:
                bad[field][0]['case_id']='extra'
            errors=check_inventory(bad,inventory)
            assert errors and all(e['reason']=='INVENTORY_MISMATCH' for e in errors),(field,operation)
            validate_result_cli(tmp_path,corpus,bad,field+'-'+operation,'INVENTORY_MISMATCH')
    bad=copy.deepcopy(result)
    bad['prediction_records'][0]['gold_ticks']=0
    assert check_inventory(bad,inventory)[0]['reason']=='INVENTORY_MISMATCH'
    bad=copy.deepcopy(result)
    bad['prediction_records'][0]['criterion_id']='unknown'
    assert check_inventory(bad,inventory)[0]['reason']=='INVENTORY_MISMATCH'
    bad=copy.deepcopy(result)
    bad['per_case'][0]['tags']=[]
    assert check_inventory(bad,inventory)[0]['reason']=='INVENTORY_MISMATCH'


def test_metric_recomputation(tmp_path):
    from khtn.governance import scoring_metrics
    calculate=getattr(scoring_metrics,'recompute_metrics',None)
    assert callable(calculate), 'raw metric reconstruction is absent'
    corpus,result=open_benchmark(tmp_path)
    inventory=scoring_metrics.read_inventory(corpus)
    metrics=calculate(result,inventory)
    assert metrics['criterion_metrics.exact_tick_accuracy']['value']==1
    assert metrics['criterion_metrics.macro_f1']['value']==1
    assert metrics['criterion_metrics.binary_macro_f1']['value']==0.5
    assert metrics['criterion_metrics.false_award_rate']=={
        'name':'criterion_metrics.false_award_rate','numerator':0,'denominator':0,
        'value':None,'unit':'rate','unavailable_reason':'ZERO_DENOMINATOR'}
    assert scoring_metrics.check_metrics(result,inventory)==[]
    validate_result_cli(tmp_path,corpus,result,'metric-control')
    for index,bad in enumerate((None,True,'100',float('nan'),101)):
        mutant=copy.deepcopy(result)
        mutant['prediction_records'][0]['predicted_ticks']=bad
        assert scoring_metrics.check_metrics(mutant,inventory)[0]['reason']=='METRIC_INVALID'
        validate_result_cli(tmp_path,corpus,mutant,'tick-type-'+str(index),'METRIC_INVALID')
    for bad in (None,True,float('nan'),0.1):
        mutant=copy.deepcopy(result)
        mutant['criterion_metrics']['exact_tick_accuracy']=bad
        assert scoring_metrics.check_metrics(mutant,inventory)[0]['reason']=='METRIC_INVALID'
    mutant=copy.deepcopy(result)
    del mutant['metrics_v2']['criterion_metrics.false_award_rate']
    assert scoring_metrics.check_metrics(mutant,inventory)[0]['reason']=='METRIC_INVALID'
    mutant=copy.deepcopy(result)
    mutant['metrics_v2']['criterion_metrics.false_award_rate']['denominator']=1
    assert scoring_metrics.check_metrics(mutant,inventory)[0]['reason']=='METRIC_INVALID'
    for predicted in (0,25,50,75,100):
        mutant=copy.deepcopy(result)
        mutant['prediction_records'][0]['predicted_ticks']=predicted
        mutant['per_case'][0]['proposed_ticks']=[predicted]
        mutant['per_case'][0]['proposed_total_ticks']=predicted
        computed=calculate(mutant,inventory)
        assert computed['criterion_metrics.normalized_mae']['value']==(100-predicted)/200
        assert computed['criterion_metrics.mean_absolute_error_ticks']['numerator']==100-predicted
    mutant=copy.deepcopy(result)
    mutant['nonfinite_metrics']['probes'].pop()
    assert scoring_metrics.check_metrics(mutant,inventory)[0]['reason']=='METRIC_INVALID'
    mutant=copy.deepcopy(result)
    mutant['prediction_records'][0].update(predicted_ticks=None,abstained=True)
    mutant['per_case'][0].update(proposed_ticks=[0],proposed_total_ticks=0)
    computed=calculate(mutant,inventory)
    assert computed['criterion_metrics.coverage']['value']==0.5
    assert computed['criterion_metrics.exact_tick_accuracy']['value']==0.5
    assert computed['criterion_metrics.normalized_mae']['value']==0
    assert computed['criterion_metrics.all_attempt_normalized_mae']['value']==0.5
    # Independent arithmetic oracles catch accidental normalization by a fixed scale.
    import hashlib
    from scripts.benchmark_scoring import run
    original_rows=[json.loads(line) for line in corpus.read_text().splitlines()]
    for maximum in (200,150):
        rows=copy.deepcopy(original_rows)
        first=rows[0]
        first['rubric']['total_max_score']=maximum/100
        first['rubric']['criteria'][0].update(max_points=maximum/100,
                                            allowed_tick_values=[0,maximum//2,maximum])
        first['ground_truth']['criteria'][0]['awarded_ticks']=maximum//2
        first['ground_truth'].update(total_ticks=maximum//2,total_points=maximum/200,
                                     reviewer='ARITHMETIC_CONTROL_NOT_EDUCATIONAL_LABEL')
        scaled=tmp_path/f'scale-{maximum}.jsonl'
        scaled.write_text('\n'.join(json.dumps(row) for row in rows)+'\n')
        manifest=scaled.with_suffix('.manifest.json')
        manifest.write_text(json.dumps({'sha256':hashlib.sha256(scaled.read_bytes()).hexdigest(),'case_count':2}))
        measured,code=run(scaled,manifest,version=2)
        assert code==0
        assert measured['prediction_records'][0]['predicted_ticks']==maximum
        assert measured['metrics_v2']['criterion_metrics.normalized_mae']['value']==0.25
        assert measured['metrics_v2']['criterion_metrics.mean_absolute_error_ticks']['value']==maximum/4
        validate_result_cli(tmp_path,scaled,measured,f'scale-{maximum}-control')


def quality_fixture(tmp_path):
    import hashlib
    from scripts.benchmark_scoring import run
    from khtn.governance.scoring_metrics import read_inventory
    rows=[json.loads(line) for line in (ROOT/'tests/fixtures/scoring/scoring_benchmark_v1.jsonl').read_text().splitlines()]
    rows[0]['tags'].append('scope')
    corpus=tmp_path/'quality.jsonl'
    corpus.write_text('\n'.join(json.dumps(row) for row in rows)+'\n')
    corpus.with_suffix('.manifest.json').write_text(json.dumps({
        'sha256':hashlib.sha256(corpus.read_bytes()).hexdigest(),'case_count':len(rows)}))
    result,code=run(corpus,corpus.with_suffix('.manifest.json'),version=2)
    assert code==0
    inventory=read_inventory(corpus)
    for row in result['prediction_records']:
        row['predicted_ticks']=row['gold_ticks']
    return refresh_quality_fixture(result,inventory),inventory


def refresh_quality_fixture(result,inventory):
    from khtn.governance.scoring_metrics import recompute_metrics
    records={(r['case_id'],r['criterion_id']):r for r in result['prediction_records']}
    case_sources={r['case_id']:r for r in inventory['cases']}
    for case in result['per_case']:
        selected=[records[(case['case_id'],cid)] for cid in case_sources[case['case_id']]['criterion_ids']]
        case['proposed_ticks']=[r['predicted_ticks'] for r in selected]
        case['proposed_total_ticks']=sum(case['proposed_ticks'])
    result['metrics_v2']=recompute_metrics(result,inventory)
    for name,record in result['metrics_v2'].items():
        target=result
        parts=name.split('.')
        for part in parts[:-1]:target=target.setdefault(part,{})
        target[parts[-1]]=None if record['value'] is None else round(record['value'],4)
    return result


def test_sealed_regression(tmp_path):
    check=getattr(scoring_acceptance,'check_quality',None)
    assert callable(check), 'exact all-path quality enforcement absent'
    policy=json.loads(POLICY.read_text())
    control,inventory=quality_fixture(tmp_path)
    baseline={path:copy.deepcopy(control) for path in policy['paths']}
    candidate=copy.deepcopy(baseline)
    assert check(policy,baseline,candidate)==[]
    for path in policy['paths']:
        mutated=copy.deepcopy(candidate)
        positive=next(row for row in mutated[path]['prediction_records'] if row['gold_ticks']>0)
        positive['predicted_ticks']=0
        refresh_quality_fixture(mutated[path],inventory)
        errors=check(policy,baseline,mutated)
        assert any(e['reason']=='QUALITY_REJECTED' and e['path']==path for e in errors),path
    # Absolute floors apply only to hybrid; unchanged weak ablations still qualify.
    weak=copy.deepcopy(control)
    for row in weak['prediction_records']:row['predicted_ticks']=0
    refresh_quality_fixture(weak,inventory)
    for path in ('deterministic','semantic_pure'):
        baseline[path]=copy.deepcopy(weak);candidate[path]=copy.deepcopy(weak)
    assert check(policy,baseline,candidate)==[]
    unsafe=copy.deepcopy(candidate)
    unsafe['semantic']['per_case'][0]['auto_approve_enabled']=True
    refresh_quality_fixture(unsafe['semantic'],inventory)
    assert any(e['reason']=='QUALITY_REJECTED' for e in check(policy,baseline,unsafe))
    # Equal rounded displays cannot hide a lower raw ratio.
    rounded=copy.deepcopy(candidate)
    record=rounded['semantic']['metrics_v2']['criterion_metrics.exact_tick_accuracy']
    record.update(numerator=9999999,denominator=10000000,value=0.9999999)
    assert any(e['reason']=='QUALITY_REJECTED' for e in check(policy,baseline,rounded))
    missing_base=copy.deepcopy(baseline);missing_candidate=copy.deepcopy(candidate)
    del missing_base['semantic']['metrics_v2']['per_tag.negation.false_award_rate']
    del missing_candidate['semantic']['metrics_v2']['per_tag.negation.false_award_rate']
    assert any(e['reason']=='METRIC_INVALID' for e in check(policy,missing_base,missing_candidate))


def test_pinned_quality_replay(tmp_path):
    """Replay immutable predictions through v2 arithmetic, not new inference."""
    from khtn.governance.scoring_metrics import read_inventory, recompute_metrics
    policy=json.loads(POLICY.read_text())
    old_policy=json.loads((ROOT/'evidence/gauntlet-scoring-r6-acceptance/acceptance-spec.json').read_text())
    inventory=read_inventory(ROOT/old_policy['corpus']['path'])
    results={}
    bindings={}
    for path,name in old_policy['baseline']['references'].items():
        reference=ROOT/name
        result=json.loads(reference.read_text())
        assert scoring_acceptance.file_sha256(reference)==scoring_acceptance.PINNED_BASELINE_RESULTS[path]
        bindings[path]={'path':name,'sha256':scoring_acceptance.file_sha256(reference)}
        cases={row['case_id']:row for row in result['per_case']}
        source_cases={row['case_id']:row for row in inventory['cases']}
        result['prediction_records']=[]
        for row in inventory['criteria']:
            case=cases[row['case_id']]
            index=source_cases[row['case_id']]['criterion_ids'].index(row['criterion_id'])
            result['prediction_records'].append({**row,'predicted_ticks':case['proposed_ticks'][index],
                'abstained':False,'authoritative':case['authoritative'],
                'explicit_ticks':case['explicit_ticks'],'anchor_valid':None})
        result['schema_version']=2
        result['metrics_v2']=recompute_metrics(result,inventory)
        results[path]=result
    # No per-item values are emitted, including on assertion failure.
    errors=scoring_acceptance.check_quality(policy,results,copy.deepcopy(results))
    assert not errors, [(e['reason'],e.get('path'),e.get('metric')) for e in errors]
    reference_inventory=tmp_path/'references.json'
    # Confined root is a temporary dossier; references are copied byte-for-byte.
    for binding in bindings.values():
        destination=tmp_path/binding['path']
        destination.parent.mkdir(parents=True,exist_ok=True)
        destination.write_bytes((ROOT/binding['path']).read_bytes())
    reference_inventory.write_text(json.dumps(bindings))
    spec={'baseline':{'reference_inventory':'references.json'}}
    assert not scoring_acceptance.check_baseline_references(spec,tmp_path,results)
    forged=copy.deepcopy(results)
    forged['deterministic']['per_case'][0]['proposed_total_ticks']+=1
    assert any(e['reason']=='BASELINE_REPLAY_MISMATCH'
               for e in scoring_acceptance.check_baseline_references(spec,tmp_path,forged))
    bindings['semantic']['sha256']='0'*64
    reference_inventory.write_text(json.dumps(bindings))
    assert any(e['reason']=='INPUT_HASH_MISMATCH'
               for e in scoring_acceptance.check_baseline_references(spec,tmp_path,results))
    for role in ('baseline','candidate'):
        for path,result in results.items():
            destination=tmp_path/role/path/'result.json'
            destination.parent.mkdir(parents=True)
            destination.write_text(json.dumps(result))
    command=[sys.executable,str(ROOT/'scripts/scoring_acceptance.py'),'--spec',str(POLICY),
             '--validate-quality','--baseline-dir',str(tmp_path/'baseline'),
             '--candidate-dir',str(tmp_path/'candidate')]
    def run_cli(expected):
        process=subprocess.run(command,capture_output=True,text=True)
        assert process.returncode==expected,process.stderr
        verdict=json.loads(process.stdout)
        assert verdict['execution_authenticated'] is False
        assert verdict['serving_authorized'] is False
        return verdict
    run_cli(0)
    # Strict all-path comparison cannot be hidden by unchanged hybrid output.
    for path in policy['paths']:
        changed=copy.deepcopy(results[path])
        changed['metrics_v2']['criterion_metrics.exact_tick_accuracy']['numerator']-=1
        destination=tmp_path/'candidate'/path/'result.json'
        destination.write_text(json.dumps(changed))
        verdict=run_cli(1)
        assert any(e['reason']=='QUALITY_REJECTED' and e['path']==path for e in verdict['errors'])
        destination.write_text(json.dumps(results[path]))
