import hashlib
import json
from pathlib import Path
from scripts.qualify_boundary import qualify


def fixture(tmp_path):
    repo = tmp_path / 'repo'; repo.mkdir()
    spec = repo / 'specs/008-system-boundary-remediation'; spec.mkdir(parents=True)
    (spec/'obligations.json').write_text(json.dumps([{'id':'OB-001','children':['OB-001-failure']}]))
    (spec/'scenario-variants.json').write_text(json.dumps([{'id':'OB-001-failure','obligation':'OB-001'}]))
    (repo/'src').mkdir(); (repo/'src/product.py').write_text('VERSION = 1\n')
    evidence = tmp_path/'evidence'; evidence.mkdir()
    return repo,evidence


def test_missing_manifest_never_qualifies(tmp_path):
    repo,evidence=fixture(tmp_path)
    result=qualify(repo,evidence)
    assert result['qualified'] is False
    assert 'manifest' in ' '.join(result['errors'])


def test_empty_child_inventory_never_qualifies(tmp_path):
    repo,evidence=fixture(tmp_path)
    (evidence/'release-manifest.json').write_text(json.dumps({'schema_version':1,'run_id':'test','environment':'LOCAL_SYNTHETIC','children':[]}))
    result=qualify(repo,evidence)
    assert not result['qualified']
    assert any('children' in error for error in result['errors'])


def test_malformed_receipt_is_reported_not_crashed(tmp_path):
    repo,evidence=fixture(tmp_path)
    (evidence/'release-manifest.json').write_text('[]')
    assert not qualify(repo,evidence)['qualified']


def complete_fixture(tmp_path):
    from scripts.qualify_boundary import source_inventory, PHASES
    repo,evidence=fixture(tmp_path)
    hashes=source_inventory(repo)
    manifest={'schema_version':1,'run_id':'test','environment':'LOCAL_SYNTHETIC',
              'children':['OB-001-failure'],'source_hashes':hashes,'postgres_version':'unit-fixture',
              'runtime_role':'unit-fixture','transaction_isolation':'serializable','fixture_provenance':'unit-only'}
    (evidence/'release-manifest.json').write_text(json.dumps(manifest))
    (evidence/'run.json').write_text(json.dumps({'codex_harness_run_id':'test','scope':'LOCAL_SYNTHETIC',
        'phases':{p:{'status':'complete'} for p in PHASES}}))
    (evidence/'api.log').write_text('unit fixture output')
    digest=hashlib.sha256((evidence/'api.log').read_bytes()).hexdigest()
    receipt={'obligation':'OB-001','run_id':'test','environment':'LOCAL_SYNTHETIC','source_hashes':hashes,
        'artifacts':[{'path':'api.log','sha256':digest,'kind':kind} for kind in ['api','browser']],
        'commands':[{'argv':['unit-fixture'],'exit_code':0,'log':'api.log'}],
        'fail_first':{'exit_code':1,'log':'api.log'},
        'children':[{'id':'OB-001-failure','status':'passed','expected':{'count':1},'actual':{'count':1},
            'control':{'identity':'control','expected':{'count':0},'actual':{'count':0}},'artifacts':['api.log']}]}
    (evidence/'OB-001.json').write_text(json.dumps(receipt))
    return repo,evidence


def test_complete_current_inventory_then_source_mutation(tmp_path):
    repo,evidence=complete_fixture(tmp_path)
    assert qualify(repo,evidence)['qualified']
    (repo/'src/product.py').write_text('VERSION = 2\n')
    result=qualify(repo,evidence)
    assert not result['qualified'] and any('stale' in error for error in result['errors'])


def test_skipped_child_and_tampered_artifact_rejected(tmp_path):
    repo,evidence=complete_fixture(tmp_path)
    path=evidence/'OB-001.json';receipt=json.loads(path.read_text())
    receipt['children'][0]['status']='skipped';path.write_text(json.dumps(receipt))
    (evidence/'api.log').write_text('tampered')
    result=qualify(repo,evidence)
    assert not result['qualified']
    assert any('stale artifact' in error for error in result['errors'])
    assert any('skipped' in error for error in result['errors'])
