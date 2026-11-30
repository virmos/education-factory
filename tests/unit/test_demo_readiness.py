"""Readiness must fail closed after partial success, including malformed APIs."""
import json
import sys

import pytest

from scripts import demo_readiness


@pytest.mark.parametrize('failure', [RuntimeError('offline'), ValueError('bad JSON'), TypeError('bad shape')])
def test_readiness_exception_after_fixture_success_is_blocked(monkeypatch, tmp_path, failure):
    def call(*args, **kwargs):
        raise failure
    monkeypatch.setattr(demo_readiness.LocalClient, 'call', call)
    output = tmp_path / 'readiness.json'
    monkeypatch.setattr(sys, 'argv', ['demo_readiness', '--output', str(output)])
    code = demo_readiness.main()
    result = json.loads(output.read_text())
    assert result['checks'] and all(c['status'] == 'PASS' for c in result['checks'])
    assert result['status'] == 'BLOCKED'
    assert code == 1
    assert result['error']
