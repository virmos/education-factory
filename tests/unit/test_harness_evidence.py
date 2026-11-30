import json
from pathlib import Path
from types import SimpleNamespace

from scripts import verify_mvc


def test_each_rehearsal_owns_fresh_artifacts(monkeypatch, tmp_path):
    (tmp_path / 'evidence').mkdir()
    route = {'id': 'E12', 'implementation_status': 'IMPLEMENTED', 'commands': [
        ['$PYTHON', 'scripts/rehearse_accessibility.py', '--local'],
        ['$PYTHON', 'scripts/rehearse_accessibility.py', '--local']]}
    (tmp_path / 'feature_list.json').write_text(json.dumps({'features': [route]}))
    monkeypatch.setattr(verify_mvc, 'ROOT', tmp_path)
    seen = []
    def execute(args, **kwargs):
        seen.append(args)
        assert '--evidence-dir' in args
        out = Path(args[args.index('--evidence-dir') + 1])
        out.mkdir(parents=True, exist_ok=True)
        (out / 'browser.json').write_text('{"pass":true}')
        return SimpleNamespace(stdout=b'ok', stderr=b'', returncode=0)
    monkeypatch.setattr(verify_mvc.subprocess, 'run', execute)
    result = verify_mvc.run('local', [], 'new-run', 'isolated-local-synthetic')
    assert result['technical_success']
    assert seen[0] != seen[1]
    assert all(str(tmp_path / 'evidence/new-run') in arg[-1] for arg in seen)
    assert len(result['checks'][0]['artifacts']) == 2
    assert all(a['sha256'] for a in result['checks'][0]['artifacts'])


def test_changed_source_cannot_close_verification(monkeypatch, tmp_path):
    (tmp_path / 'evidence').mkdir()
    (tmp_path / 'web').mkdir()
    source = tmp_path / 'web/workspace.js'
    source.write_text('before')
    (tmp_path / 'feature_list.json').write_text(json.dumps({'features': [
        {'id': 'E01', 'implementation_status': 'IMPLEMENTED', 'commands': [['check']]}]}))
    monkeypatch.setattr(verify_mvc, 'ROOT', tmp_path)
    def execute(args, **kwargs):
        source.write_text('after')
        return SimpleNamespace(stdout=b'ok', stderr=b'', returncode=0)
    monkeypatch.setattr(verify_mvc.subprocess, 'run', execute)
    result = verify_mvc.run('local', [], 'changed', 'isolated-local-synthetic')
    assert result['checks'][0]['status'] == 'VERIFIED'
    assert result['source_unchanged'] is False
    assert result['technical_success'] is False
    assert result['mvc_acceptance'] == 'UNMET'
