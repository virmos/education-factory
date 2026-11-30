import psycopg
from .conftest import login
from .test_evidence import capture,post,assertion
from scripts.seed_mvc import fixture_id


def test_saved_observation_manual_fallback_has_no_approval_authority(pg_app):
    client,app,dsn=pg_app;login(client)
    event=capture(client).json()
    result=client.get('/api/v1/evidence/'+event['id']+'/suggestions')
    assert result.status_code==200 and result.json()['mode']=='MANUAL'
    assert result.json()['items']==[] and result.json()['evidence_revision_id']==event['revision_id']
    assert client.get('/api/v1/evidence/'+event['id']).json()['current']['status']=='NEEDS_REVIEW'
    with psycopg.connect(dsn) as c:
        audit=c.execute("SELECT detail FROM audit_events WHERE action='CONCEPT_INFERENCE'").fetchone()[0]
        assert set(audit)<={'mode','reason','model_version','checkpoint_sha256','latency_ms'}
    login(client,'control-teacher');assert client.get('/api/v1/evidence/'+event['id']+'/suggestions').status_code==404


def test_scope_revoked_during_inference_does_not_publish_output(pg_app,monkeypatch):
    client,app,dsn=pg_app;login(client);event=capture(client).json()
    def revoke(*_):
        with psycopg.connect(dsn) as c:
            c.execute('UPDATE memberships SET revoked_at=now() WHERE user_id=%s',(fixture_id('school-demo:teacher-khtn'),))
        return {'mode':'EXPERIMENTAL_TRAINED','items':[]}
    monkeypatch.setattr('khtn.ai.concept_ranker.suggest',revoke)
    response=client.get('/api/v1/evidence/'+event['id']+'/suggestions')
    assert response.status_code==404
    with psycopg.connect(dsn) as c:assert c.execute("SELECT count(*) FROM audit_events WHERE action='CONCEPT_INFERENCE'").fetchone()[0]==0


def test_quarantined_or_approved_text_does_not_reach_model(pg_app,monkeypatch):
    client,app,dsn=pg_app;login(client)
    def forbidden(*_):raise AssertionError('model should not run')
    monkeypatch.setattr('khtn.ai.concept_ranker.suggest',forbidden)
    event=capture(client).json()
    assert post(client,'/evidence/'+event['id']+'/approve',{'expected_version':1,'assertions':[assertion()]}).status_code==200
    assert client.get('/api/v1/evidence/'+event['id']+'/suggestions').status_code==409
