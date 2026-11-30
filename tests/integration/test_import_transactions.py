from pathlib import Path
import csv,io
import psycopg
from .conftest import login
from .test_evidence import post
from scripts.seed_mvc import fixture_id


def preview(client,invalid=False,source=None,key=None):
    text=source if source is not None else Path('demo/mvc-v1/results-invalid.csv' if invalid else 'demo/mvc-v1/results-valid.csv').read_text()
    r=post(client,'/imports/results/previews',{'attempt_id':str(fixture_id('attempt:class-8a1')),'filename':'test.csv','content':text},key)
    assert r.status_code==200,r.text
    return r.json()


def commit(client,p,key=None):
    return post(client,f"/imports/results/previews/{p['id']}/commit",{'expected_version':p['version'],'source_sha256':p['source_sha256'],'teacher_confirmed':True},key)


def counts(dsn):
    with psycopg.connect(dsn) as c:
        return tuple(c.execute('SELECT count(*) FROM '+t).fetchone()[0] for t in ['result_keys','result_revisions','evidence_events'])


def trends(client,cl='class-8a1'):
    return client.get(f"/api/v1/classes/{fixture_id(cl)}/concept-trends?attempt_id={fixture_id('attempt:'+cl)}")


def test_commit_requires_teacher_confirmation(pg_app):
    client,app,dsn=pg_app;login(client)
    p=preview(client,source=Path('demo/mvc-v1/results-valid.csv').read_text())
    assert counts(dsn)==(0,0,0)
    body={'expected_version':p['version'],'source_sha256':p['source_sha256'],'teacher_confirmed':False}
    rejected=post(client,f"/imports/results/previews/{p['id']}/commit",body,'unconfirmed-teacher')
    assert rejected.status_code==422,rejected.text
    assert rejected.json()['error']['code']=='TEACHER_CONFIRMATION'
    assert counts(dsn)==(0,0,0)


def test_invalid_correction_atomic_commit_retry_and_exact_projection(pg_app):
    client,app,dsn=pg_app;login(client)
    p=preview(client,invalid=True)
    assert (p['supplied'],p['valid'],p['invalid'],p['missing'])==(164,163,1,4)
    assert counts(dsn)==(0,0,0)
    assert commit(client,p).status_code==409
    assert counts(dsn)==(0,0,0)
    error=p['issues'][0]
    corrected=post(client,f"/imports/results/previews/{p['id']}/revisions",{'expected_version':1,'corrections':[
        {'row':error['row'],'field':'recorded_unit','value':'L','reason':'Sửa tên đơn vị, giữ nguyên kết quả giáo viên đã chấm.'}]})
    assert corrected.status_code==200,corrected.text
    p2=corrected.json()
    assert p2['valid']==164 and p2['invalid']==0 and p2['version']==2
    assert p2['corrections'][0]['before']=='litre-INVALID'
    assert commit(client,p).status_code==409
    result=commit(client,p2,'one-commit');assert result.status_code==200,result.text
    assert (result.json()['created'],result.json()['replayed'])==(164,0)
    assert counts(dsn)==(164,164,164)
    assert commit(client,p2,'one-commit').json()==result.json()
    assert commit(client,preview(client)).json()['replayed']==164
    assert counts(dsn)==(164,164,164)
    view=trends(client).json();q={r['question_id']:r for r in view['concepts']}
    assert (q['q3']['difficulty'],q['q3']['observed'],q['q3']['eligible'])==(11,42,42)
    assert (q['q1']['difficulty'],q['q1']['observed'])==(3,42)
    assert len(set(q['q3']['members'])&set(q['q1']['members']))==2
    assert view['distinct_difficulty_union']==12
    assert (q['q4']['observed'],q['q4']['missing'])==(38,4)
    assert all(q['observed']==0 for q in trends(client,'class-8a2').json()['concepts'])


def test_semantic_identity_reordered_and_changed_content_conflict(pg_app):
    client,app,dsn=pg_app;login(client)
    original=Path('demo/mvc-v1/results-valid.csv').read_text();p=preview(client,source=original)
    assert commit(client,p,'key').status_code==200
    lines=original.splitlines();reordered='\n'.join([lines[0]]+list(reversed(lines[1:])))+'\n'
    p2=preview(client,source=reordered)
    assert p2['canonical_hash']==p['canonical_hash']
    assert commit(client,p2).json()['replayed']==164
    changed=original.replace('250,L,teacher','251,L,teacher',1)
    p3=preview(client,source=changed)
    assert commit(client,p3,'key').json()['error']['code']=='IDEMPOTENCY_CONFLICT'
    assert commit(client,p3,'new-key').json()['error']['code']=='RESULT_CONFLICT'
    assert counts(dsn)==(164,164,164)


def test_headers_duplicates_unknown_scope_and_formula(pg_app):
    client,app,dsn=pg_app;login(client)
    malformed=preview(client,source='bad,headers\n1,2\n')
    assert malformed['issues'][0]['field']=='headers'
    assert commit(client,malformed).status_code==409
    original=Path('demo/mvc-v1/results-valid.csv').read_text();lines=original.splitlines()
    duplicate=preview(client,source=original+lines[1]+'\n')
    assert any(i['code']=='DUPLICATE_ROW' for i in duplicate['issues'])
    foreign=preview(client,source=original.replace('8A1-001','8A2-001',1))
    assert any(i['code']=='STUDENT_SCOPE' for i in foreign['issues'])
    formula=preview(client,source=original.replace('250,L,teacher','=1+1,L,teacher',1))
    assert any(i['code']=='FORMULA' for i in formula['issues'])
    assert counts(dsn)==(0,0,0)


def test_mid_import_database_fault_rolls_back_all_writes(pg_app):
    client,app,dsn=pg_app;login(client)
    p=preview(client)
    with psycopg.connect(dsn) as c:
        c.execute('''CREATE FUNCTION injected_import_fault() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN IF (SELECT count(*) FROM result_keys)>=7 THEN RAISE EXCEPTION 'synthetic injected fault'; END IF; RETURN NEW; END $$;
            CREATE TRIGGER fault BEFORE INSERT ON result_keys FOR EACH ROW EXECUTE FUNCTION injected_import_fault();''')
    assert commit(client,p,'fault-retry').status_code==500
    assert counts(dsn)==(0,0,0)
    with psycopg.connect(dsn) as c:
        assert c.execute("SELECT count(*) FROM audit_events WHERE action='IMPORT_COMMIT'").fetchone()[0]==0
        assert c.execute("SELECT count(*) FROM idempotency_records WHERE operation='IMPORT_COMMIT'").fetchone()[0]==0
        c.execute('DROP TRIGGER fault ON result_keys')
    assert commit(client,p,'fault-retry').json()['created']==164


def test_vietnamese_csv_normalizes_and_replays_legacy(pg_app):
    client,app,dsn=pg_app;login(client)
    p=preview(client,source=Path('demo/mvc-v1/results-vietnamese-invalid.csv').read_text())
    assert (p['valid'],p['invalid'])==(163,1)
    issue=p['issues'][0]
    fixed=post(client,f"/imports/results/previews/{p['id']}/revisions",{'expected_version':1,'corrections':[{'row':issue['row'],'field':'recorded_unit','value':'L','reason':'Đối chiếu đơn vị trên bài chấm.'}]}).json()
    assert fixed['valid']==164 and fixed['invalid']==0
    assert commit(client,fixed).json()['created']==164
    legacy=preview(client)
    assert legacy['canonical_hash']==fixed['canonical_hash']
    assert commit(client,legacy).json()['replayed']==164
    assert counts(dsn)==(164,164,164)


def test_structural_csv_error_cannot_be_hidden_by_cell_correction(pg_app):
    client,app,dsn=pg_app;login(client)
    rows=list(csv.reader(Path('demo/mvc-v1/results-valid.csv').read_text().splitlines()))
    rows[1].append('extra-cell')
    stream=io.StringIO();csv.writer(stream).writerows(rows)
    p=preview(client,source=stream.getvalue())
    assert any(x['code']=='CELL_COUNT' for x in p['issues'])
    result=post(client,f"/imports/results/previews/{p['id']}/revisions",{'expected_version':1,'corrections':[{'row':2,'field':'recorded_unit','value':'L','reason':'Không được làm mất ô thừa.'}]})
    assert result.status_code==409
    assert counts(dsn)==(0,0,0)


def test_result_source_payload_tracks_each_revision_and_list_surface(pg_app):
    client,app,dsn=pg_app;login(client)
    assert commit(client,preview(client)).status_code==200
    cl=str(fixture_id('class-8a1'))
    rows=client.get(f'/api/v1/evidence?class_id={cl}&status=APPROVED&limit=100').json()['items']
    source=next(r for r in rows if r['result_payload']['question_id']=='q3' and r['result_payload']['outcome_code']=='DIFFICULTY')
    detail=client.get('/api/v1/evidence/'+source['id']).json()
    original=detail['current']['result_payload']
    assert original==source['result_payload']
    result=client.get('/api/v1/results/'+detail['result_id']).json()
    changed=post(client,'/results/'+detail['result_id']+'/corrections',{'expected_revision_id':result['current']['id'],'outcome_code':'UNDERSTOOD','recorded_answer':'0,25','recorded_unit':'L','reason':'Đối chiếu bài gốc.','teacher_confirmed':True})
    assert changed.status_code==200,changed.text
    updated=client.get('/api/v1/evidence/'+source['id']).json()
    assert updated['revisions'][0]['result_payload']==original
    assert updated['current']['result_payload']['recorded_answer']=='0,25'
    assert updated['current']['result_payload']['outcome_code']=='UNDERSTOOD'
    assert updated['revisions'][0]['text']==detail['current']['text']
    timeline=client.get(f"/api/v1/classes/{cl}/students/{source['student_id']}/timeline").json()['items']
    assert next(r for r in timeline if r['id']==source['id'])['result_payload']==updated['current']['result_payload']
    inbox=client.get(f'/api/v1/evidence?class_id={cl}&status=APPROVED&limit=100').json()['items']
    assert next(r for r in inbox if r['id']==source['id'])['result_payload']==updated['current']['result_payload']
    login(client,'control-teacher')
    assert client.get('/api/v1/evidence/'+source['id']).status_code==404
