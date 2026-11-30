import pytest
from .conftest import login


@pytest.mark.parametrize('path',['/server.py','/.local/database.json','/data/demo.db','/evidence/','/docs/mvc/README.md',
                                 '/demo/../README.md','/demo/%2e%2e/README.md','/api/export.csv','/api/state','/api/reset'])
def test_no_source_path_or_legacy_api_escape(pg_app,path):
    client,app,dsn=pg_app
    assert client.get(path).status_code==404
    assert client.get('/').status_code==200


def test_origin_csrf_host_and_bounded_schema(pg_app):
    client,app,dsn=pg_app
    assert client.post('/api/v1/auth/demo',json={'subject':'teacher-khtn'}).status_code==403
    client.headers['Origin']='https://evil.example'
    assert client.post('/api/v1/auth/demo',json={'subject':'teacher-khtn'}).status_code==403
    login(client)
    del client.headers['X-CSRF-Token']
    assert client.post('/api/v1/auth/logout',json={}).status_code==403
    invalid=client.post('/api/v1/auth/demo',json={'subject':'teacher-khtn','actor':'admin'})
    assert invalid.status_code==422 and 'actor' not in invalid.json()['error'].get('message','')
    raw='private-observation-do-not-echo'
    bad=client.post('/api/v1/auth/demo',content=raw,headers={'Content-Type':'application/json'})
    assert bad.status_code==422 and raw not in bad.text
    assert client.get('/api/v1/session',headers={'Host':'evil.example'}).status_code==400
    too_big=client.post('/api/v1/auth/demo',content='x'*(app.state.settings.max_body_bytes+1),headers={'Content-Type':'application/json'})
    assert too_big.status_code==413
    assert client.post('/api/v1/auth/demo',content='{}',headers={'Content-Type':'text/plain'}).status_code==415
    assert client.get('/').headers['content-security-policy'].startswith("default-src 'self'")


def test_algorithm_lab_is_synthetic_only_and_report_source_bound(pg_app, monkeypatch):
    from khtn.api import algorithm_lab
    client, app, _ = pg_app
    monkeypatch.setattr(algorithm_lab, 'current_report', lambda: {'promotion_allowed':False})
    assert client.get('/algorithm-lab.html').status_code == 200
    assert client.get('/api/v1/demo/algorithm-report').json() == {'promotion_allowed':False}
    app.state.settings.mode = 'production'
    try:
        assert client.get('/api/v1/demo/algorithm-report').status_code == 404
    finally:
        app.state.settings.mode = 'synthetic'
