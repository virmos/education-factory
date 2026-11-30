import psycopg
from .conftest import login
from .test_evidence import post,assertion
from .test_import_transactions import preview,commit,trends


def test_imported_result_cannot_diverge_via_generic_evidence_edit(pg_app):
    client,app,dsn=pg_app;login(client);assert commit(client,preview(client)).status_code==200
    row=next(q for q in trends(client).json()['concepts'] if q['question_id']=='q3')['cells'][0]
    r=post(client,f"/evidence/{row['evidence_id']}/correct",{'expected_version':1,'reason':'Đối chiếu bài gốc',
        'text':'Đã thể hiện đúng ở lần này','assertions':[assertion(direction='UNDERSTANDS')]})
    assert r.status_code==409 and r.json()['error']['code']=='RESULT_CORRECTION_REQUIRED',r.text


def target(client):
    from scripts.seed_mvc import fixture_id
    cell=next(c for q in trends(client).json()['concepts'] if q['question_id']=='q3' for c in q['cells'] if c['student_id']==str(fixture_id('stu-001')))
    detail=client.get('/api/v1/evidence/'+cell['evidence_id']).json()
    return client.get('/api/v1/results/'+detail['result_id']).json()


def body(detail):
    return {'expected_revision_id':detail['current']['id'],'outcome_code':'UNDERSTOOD','recorded_answer':'0.25',
            'recorded_unit':'L','reason':'Đối chiếu bài gốc, nhập nhầm mã và đáp án','teacher_confirmed':True}


def test_result_correction_requires_teacher_confirmation(pg_app):
    client,app,dsn=pg_app;login(client);assert commit(client,preview(client)).status_code==200
    detail=target(client);payload=body(detail);payload['teacher_confirmed']=False
    rejected=post(client,'/results/'+detail['key']['id']+'/corrections',payload,'unconfirmed-teacher')
    assert rejected.status_code==422,rejected.text
    assert rejected.json()['error']['code']=='TEACHER_CONFIRMATION'
    assert len(target(client)['history'])==1


def test_atomic_result_evidence_correction_stales_comment_and_keeps_control(pg_app):
    from .test_reporting import draft,approve
    client,app,dsn=pg_app;login(client);assert commit(client,preview(client)).status_code==200
    details=target(client);original=details['current']
    comments=draft(client,['stu-001','stu-002']);approved=[approve(client,c).json() for c in comments]
    result=post(client,'/results/'+details['key']['id']+'/corrections',body(details),'correct-once')
    assert result.status_code==200,result.text
    assert post(client,'/results/'+details['key']['id']+'/corrections',body(details),'correct-once').json()==result.json()
    assert post(client,'/results/'+details['key']['id']+'/corrections',body(details),'another-reviewer').status_code==409
    current=target(client)
    assert len(current['history'])==2 and current['history'][0]['payload']==original['payload']
    assert current['current']['payload']['outcome_code']=='UNDERSTOOD' and current['current']['replaces']==original['id']
    event=client.get('/api/v1/evidence/'+original['evidence_id']).json()
    assert event['current']['assertions'][0]['direction']=='UNDERSTANDS'
    assert event['current']['id']==current['current']['evidence_revision_id']
    assert client.get('/api/v1/comments/'+approved[0]['id']).json()['stale'] is True
    assert client.get('/api/v1/comments/'+approved[1]['id']).json()['stale'] is False
    q=next(q for q in trends(client).json()['concepts'] if q['question_id']=='q3')
    assert q['difficulty']==10 and q['observed']==42 and q['missing']==0
    assert commit(client,preview(client)).json()['error']['code']=='RESULT_CONFLICT'


def test_invalid_and_mid_write_failures_cannot_split_result_and_evidence(pg_app):
    client,app,dsn=pg_app;login(client);assert commit(client,preview(client)).status_code==200
    detail=target(client);payload=body(detail);payload['recorded_unit']='wrong-unit'
    assert post(client,'/results/'+detail['key']['id']+'/corrections',payload).status_code==422
    with psycopg.connect(dsn) as c:
        c.execute("""CREATE FUNCTION fail_result_revision() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN
          IF NEW.replaces IS NOT NULL THEN RAISE EXCEPTION 'synthetic correction fault'; END IF; RETURN NEW; END $$""")
        c.execute('CREATE TRIGGER injected_failure BEFORE INSERT ON result_revisions FOR EACH ROW EXECUTE FUNCTION fail_result_revision()')
    failed=post(client,'/results/'+detail['key']['id']+'/corrections',body(detail),'retry-key')
    assert failed.status_code==500
    current=target(client);assert current['current']['id']==detail['current']['id'] and len(current['history'])==1
    event=client.get('/api/v1/evidence/'+detail['current']['evidence_id']).json()
    assert event['current']['id']==detail['current']['evidence_revision_id'] and len(event['revisions'])==1
    with psycopg.connect(dsn) as c:c.execute('DROP TRIGGER injected_failure ON result_revisions')
    assert post(client,'/results/'+detail['key']['id']+'/corrections',body(detail),'retry-key').status_code==200
