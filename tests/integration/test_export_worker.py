from concurrent.futures import ThreadPoolExecutor
from uuid import UUID
import psycopg
from .conftest import login
from .test_reporting import evidence,draft,approve
from .test_evidence import post,assertion
from scripts.seed_mvc import fixture_id
from khtn.worker import run_once,worker_actor
from khtn.persistence import jobs

TENANT=fixture_id('school-demo')


def queued(client):
    evidence(client)
    ready=approve(client,draft(client)[0]).json()
    body={'class_id':str(fixture_id('class-8a1')),'period_start':'2026-09-01','period_end':'2026-09-30',
          'selections':[{'comment_id':ready['id'],'revision_id':ready['revision_id']}]}
    response=post(client,'/exports',body)
    assert response.status_code==202,response.text
    return response.json()['id']


def test_durable_queue_and_concurrent_worker_single_publication(pg_app):
    client,app,dsn=pg_app;login(client);job_id=queued(client)
    assert client.get('/api/v1/exports/'+job_id).json()['state']=='QUEUED'
    assert client.get('/api/v1/exports/'+job_id+'/download').status_code==404
    with ThreadPoolExecutor(max_workers=3) as pool:
        results=list(pool.map(lambda _:run_once(app.state.db,app.state.settings,TENANT),range(3)))
    assert len([r for r in results if r and r['state']=='READY'])==1
    manifest=client.get('/api/v1/exports/'+job_id).json()
    assert manifest['state']=='READY' and len(manifest['rows'])==1
    with psycopg.connect(dsn) as c:
        assert c.execute('SELECT count(*) FROM export_manifests WHERE id=%s',(job_id,)).fetchone()[0]==1
    assert run_once(app.state.db,app.state.settings,TENANT) is None


def test_expired_lease_recovery_fences_old_worker(pg_app):
    client,app,dsn=pg_app;login(client);job_id=queued(client)
    with app.state.db.transaction(worker_actor(TENANT)) as c:old=jobs.claim(c,TENANT)
    with psycopg.connect(dsn) as c:c.execute("UPDATE durable_jobs SET lease_until=now()-interval '1 second' WHERE id=%s",(job_id,))
    assert run_once(app.state.db,app.state.settings,TENANT)['state']=='READY'
    import pytest
    from khtn.domain.errors import DomainError
    with pytest.raises(DomainError,match='Tác vụ'):
        with app.state.db.transaction(worker_actor(TENANT)) as c:jobs.finish(c,old,'READY',result_id=UUID(job_id))
    with psycopg.connect(dsn) as c:
        assert c.execute('SELECT attempts FROM durable_jobs WHERE id=%s',(job_id,)).fetchone()[0]==2


def test_source_or_authorization_changed_during_render_blocks_publish(pg_app,monkeypatch):
    client,app,dsn=pg_app;login(client);job_id=queued(client)
    from khtn import worker
    original=worker.render
    def revoke_after_prepare(rows):
        raw=original(rows)
        with psycopg.connect(dsn) as c:
            c.execute('UPDATE memberships SET revoked_at=now() WHERE tenant_id=%s AND user_id=%s',
                (TENANT,fixture_id('school-demo:teacher-khtn')))
        return raw
    monkeypatch.setattr(worker,'render',revoke_after_prepare)
    result=run_once(app.state.db,app.state.settings,TENANT)
    assert result['state']=='BLOCKED' and result['error_code']=='NOT_FOUND'
    with psycopg.connect(dsn) as c:
        assert c.execute('SELECT count(*) FROM export_manifests').fetchone()[0]==0
    assert client.get('/api/v1/exports/'+job_id).status_code==404


def test_render_failure_retries_without_partial_artifact(pg_app,monkeypatch):
    client,app,dsn=pg_app;login(client);job_id=queued(client)
    from khtn import worker
    original=worker.render
    def fail(_):raise OSError('private hypothetical error that must not enter job state')
    monkeypatch.setattr(worker,'render',fail)
    result=run_once(app.state.db,app.state.settings,TENANT)
    assert result['state']=='RETRY' and result['error_code']=='WORKER_ERROR'
    with psycopg.connect(dsn) as c:
        assert c.execute('SELECT count(*) FROM export_manifests').fetchone()[0]==0
        c.execute('UPDATE durable_jobs SET available_at=now() WHERE id=%s',(job_id,))
    monkeypatch.setattr(worker,'render',original)
    assert run_once(app.state.db,app.state.settings,TENANT)['state']=='READY'
    assert client.get('/api/v1/exports/'+job_id+'/download?format=xlsx').status_code==200


def test_changed_evidence_after_prepare_blocks_publication(pg_app,monkeypatch):
    client,app,dsn=pg_app;login(client);job_id=queued(client)
    from khtn import worker
    original=worker.render
    def change(rows):
        r=client.get('/api/v1/comments/'+rows[0]['comment_id']).json()['current']['clauses'][0]['references'][0]
        item=client.get('/api/v1/evidence/'+r['event_id']).json()
        correction=post(client,'/evidence/'+r['event_id']+'/correct',{'expected_version':item['event']['version'],
            'reason':'Đối chiếu bản gốc','text':'Đã thể hiện đúng ở lần này.','assertions':[assertion(direction='UNDERSTANDS')]})
        assert correction.status_code==200,correction.text
        return original(rows)
    monkeypatch.setattr(worker,'render',change)
    assert run_once(app.state.db,app.state.settings,TENANT)['state']=='BLOCKED'
    with psycopg.connect(dsn) as c:assert c.execute('SELECT count(*) FROM export_manifests').fetchone()[0]==0
