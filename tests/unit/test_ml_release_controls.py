import json
from concurrent.futures import ThreadPoolExecutor

import pytest


def test_training_handoff_excludes_calibration_and_binds_exact_bytes(tmp_path):
    from ml.release_controls import build_partition_manifest, verify_training_handoff

    rows = [dict(id=str(i), text=f'case {i}', split='train' if i == 0 else 'dev',
                 author_id=f'author{i}', source_family=f'source{i}', scenario_family=f'scenario{i}',
                 paraphrase_origin=f'origin{i}', source_pages=[]) for i in range(3)]
    manifest = build_partition_manifest(rows, {'0': 'train', '1': 'selection', '2': 'calibration'})
    path = tmp_path / 'partition.json'
    path.write_text(json.dumps(manifest))
    verify_training_handoff(rows[:2], path)
    with pytest.raises(ValueError, match='reserved'):
        verify_training_handoff(rows, path)
    with pytest.raises(ValueError, match='commitment'):
        verify_training_handoff([rows[0], dict(rows[1], text='changed')], path)
    with pytest.raises(ValueError, match='family'):
        build_partition_manifest([rows[0], dict(rows[1], author_id='author0'), rows[2]],
                                 {'0': 'train', '1': 'selection', '2': 'calibration'})


def test_consumption_ledger_blocks_renamed_output_and_overlapping_splits(tmp_path):
    from ml.release_controls import claim_evaluation

    ledger = tmp_path / 'ledger.sqlite3'
    claim_evaluation(ledger, ['row-a', 'row-b'], 'evaluation-one')
    with pytest.raises(ValueError, match='consumed'):
        claim_evaluation(ledger, ['row-b'], 'evaluation-two')
    claim_evaluation(ledger, ['row-c'], 'evaluation-three')


def test_concurrent_evaluation_claim_has_one_winner(tmp_path):
    from ml.release_controls import claim_evaluation

    def claim(index):
        try:
            claim_evaluation(tmp_path / 'ledger.sqlite3', ['same-row'], str(index))
            return True
        except ValueError:
            return False

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sum(pool.map(claim, range(2))) == 1


@pytest.mark.parametrize('module_name', ['ml.train', 'ml.train_embedding'])
def test_reviewed_trainers_require_partition_before_loading_content(tmp_path, module_name):
    from importlib import import_module
    from types import SimpleNamespace
    path = tmp_path / 'train.jsonl'
    path.write_text(json.dumps({'id': 'x', 'split': 'train'}) + '\n')
    with pytest.raises(ValueError, match='partition manifest'):
        import_module(module_name).run(SimpleNamespace(data=path, device='cpu', experimental=False))


@pytest.mark.parametrize('module_name', ['ml.train', 'ml.train_embedding'])
def test_trainers_reject_explicit_calibration_before_loading_content(tmp_path, module_name):
    from importlib import import_module
    from types import SimpleNamespace
    path = tmp_path / 'calibration.jsonl'
    path.write_text(json.dumps({'id': 'x', 'split': 'calibration'}) + '\n')
    with pytest.raises(ValueError, match='keep sealed data separate'):
        import_module(module_name).run(SimpleNamespace(data=path, device='cpu', experimental=True))


def test_promoted_registry_binds_checkpoint_manifest_and_acceptance(tmp_path):
    from khtn.ai.relevance_model import checkpoint_hash
    from ml.promotion_registry import verify_policy_binding, verify_promoted_release
    import hashlib

    checkpoint = tmp_path / 'checkpoint'
    checkpoint.mkdir()
    (checkpoint / 'model.safetensors').write_bytes(b'weights')
    manifest_path = checkpoint / 'manifest.json'
    manifest_path.write_text(json.dumps({'status': 'PROMOTED', 'promotion_allowed': True,
                                         'acceptance_eligible': True, 'content_id': 'content-v1'}))
    checkpoint_sha, _ = checkpoint_hash(checkpoint)
    dossier = tmp_path / 'acceptance-dossier.json'
    dossier.write_text('{"status":"ACCEPTED","verifier":"independent"}')
    policy = tmp_path / 'policy.json'; policy.write_text('{"status":"PROMOTED_MARGIN_POLICY"}')
    registry = {
        'schema_version': 1, 'status': 'PROMOTED', 'promotion_allowed': True,
        'checkpoint_sha256': checkpoint_sha,
        'checkpoint_manifest_sha256': hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
        'content_id': 'content-v1',
        'policy_sha256': hashlib.sha256(policy.read_bytes()).hexdigest(),
        'acceptance': {'status': 'ACCEPTED', 'dossier_path': dossier.name,
                       'dossier_sha256': hashlib.sha256(dossier.read_bytes()).hexdigest(),
                       'verified_at': '2026-09-06T00:00:00Z', 'verifier_id': 'operator-verifier'},
    }
    path = tmp_path / 'release.json'; path.write_text(json.dumps(registry))
    assert verify_promoted_release(path, checkpoint)['status'] == 'PROMOTED'
    with pytest.raises(ValueError, match='registry'):
        verify_promoted_release(None, checkpoint)
    registry['promotion_allowed'] = False; path.write_text(json.dumps(registry))
    with pytest.raises(ValueError, match='promotion'):
        verify_promoted_release(path, checkpoint)


def test_promoted_registry_requires_dossier_bytes(tmp_path):
    from khtn.ai.relevance_model import checkpoint_hash
    from ml.promotion_registry import verify_promoted_release
    import hashlib

    checkpoint = tmp_path / 'checkpoint'; checkpoint.mkdir()
    (checkpoint / 'model.safetensors').write_bytes(b'weights')
    manifest_path = checkpoint / 'manifest.json'
    manifest_path.write_text(json.dumps({'status': 'PROMOTED', 'promotion_allowed': True,
                                         'acceptance_eligible': True, 'content_id': 'content-v1'}))
    checkpoint_sha, _ = checkpoint_hash(checkpoint)
    dossier = tmp_path / 'dossier.json'; dossier.write_text('{"accepted":true}')
    registry = {
        'schema_version': 1, 'status': 'PROMOTED', 'promotion_allowed': True,
        'checkpoint_sha256': checkpoint_sha,
        'checkpoint_manifest_sha256': hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
        'content_id': 'content-v1', 'policy_sha256': 'a' * 64,
        'acceptance': {'status': 'ACCEPTED', 'dossier_path': dossier.name,
                       'dossier_sha256': hashlib.sha256(dossier.read_bytes()).hexdigest(),
                       'verified_at': '2026-09-06T00:00:00Z', 'verifier_id': 'operator'},
    }
    path = tmp_path / 'release.json'; path.write_text(json.dumps(registry))
    dossier.write_text('{"accepted":false}')
    with pytest.raises(ValueError, match='dossier hash'):
        verify_promoted_release(path, checkpoint)


def test_promoted_policy_requires_exact_release_binding(tmp_path):
    from ml.promotion_registry import verify_policy_binding

    policy = tmp_path / 'policy.json'; policy.write_text('{}')
    document = {'policy_sha256': __import__('hashlib').sha256(policy.read_bytes()).hexdigest()}
    verify_policy_binding(document, policy)
    other = tmp_path / 'other.json'; other.write_text('{"changed":true}')
    with pytest.raises(ValueError, match='match'):
        verify_policy_binding(document, other)


def test_production_server_requires_registry_before_model_loading(tmp_path):
    from khtn.ai.relevance_model import checkpoint_hash
    from ml.serve import app_for

    checkpoint = tmp_path / 'candidate'; checkpoint.mkdir()
    (checkpoint / 'weights.bin').write_bytes(b'candidate')
    manifest = checkpoint / 'manifest.json'
    manifest.write_text(json.dumps({'status': 'EXPERIMENTAL_NOT_PROMOTED', 'checkpoint_sha256': '', 'concepts': {}}))
    actual, _ = checkpoint_hash(checkpoint)
    manifest.write_text(json.dumps({'status': 'EXPERIMENTAL_NOT_PROMOTED', 'checkpoint_sha256': actual, 'concepts': {}}))
    with pytest.raises(ValueError, match='registry'):
        app_for(checkpoint, 't' * 32, experimental=False)


def test_promoted_server_requires_bound_policy_and_reports_production_mode(tmp_path, monkeypatch):
    import hashlib
    from fastapi.testclient import TestClient
    from khtn.ai.relevance_model import checkpoint_hash
    from ml.serve import app_for

    checkpoint = tmp_path / 'candidate'; checkpoint.mkdir()
    (checkpoint / 'weights.bin').write_bytes(b'candidate')
    manifest = checkpoint / 'manifest.json'
    manifest.write_text(json.dumps({'status': 'PROMOTED', 'promotion_allowed': True,
                                    'acceptance_eligible': True, 'content_id': 'content-v1',
                                    'concepts': {'density': 'density'},
                                    'objective': 'supervised_e5_contrastive'}))
    actual, _ = checkpoint_hash(checkpoint)
    manifest.write_text(json.dumps({'status': 'PROMOTED', 'promotion_allowed': True,
                                    'acceptance_eligible': True, 'content_id': 'content-v1',
                                    'concepts': {'density': 'density'},
                                    'objective': 'supervised_e5_contrastive',
                                    'checkpoint_sha256': actual}))
    actual, _ = checkpoint_hash(checkpoint)
    policy = tmp_path / 'policy.json'
    policy.write_text(json.dumps({'status': 'PROMOTED_MARGIN_POLICY', 'promotion_allowed': True,
                                  'checkpoint_sha256': actual, 'content_id': 'content-v1',
                                  'policy': {'threshold': 0.1, 'margin': 0.0}}))
    dossier = tmp_path / 'dossier.json'; dossier.write_text('{"accepted":true}')
    registry = {
        'schema_version': 1, 'status': 'PROMOTED', 'promotion_allowed': True,
        'checkpoint_sha256': actual,
        'checkpoint_manifest_sha256': hashlib.sha256(manifest.read_bytes()).hexdigest(),
        'content_id': 'content-v1',
        'policy_sha256': hashlib.sha256(policy.read_bytes()).hexdigest(),
        'acceptance': {'status': 'ACCEPTED', 'dossier_path': dossier.name,
                       'dossier_sha256': hashlib.sha256(dossier.read_bytes()).hexdigest(),
                       'verified_at': '2026-09-06T00:00:00Z', 'verifier_id': 'operator'},
    }
    release = tmp_path / 'release.json'; release.write_text(json.dumps(registry))

    class FakeRetriever:
        def __init__(self, *args, **kwargs):
            pass
        def score(self, text):
            return {'density': 0.9}

    monkeypatch.setattr('ml.serve.EmbeddingRetriever', FakeRetriever)
    with pytest.raises(ValueError, match='policy'):
        app_for(checkpoint, 't' * 32, experimental=False, release_path=release)
    app = app_for(checkpoint, 't' * 32, experimental=False, release_path=release, policy_path=policy)
    response = TestClient(app).post('/rank', headers={'Authorization': 'Bearer ' + 't' * 32},
                                     json={'text': 'Mật độ của vật liệu', 'content_id': 'content-v1'})
    assert response.status_code == 200
    assert response.json()['mode'] == 'TRAINED'
