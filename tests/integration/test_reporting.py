from copy import deepcopy
import csv,io,json
from uuid import uuid4
from openpyxl import load_workbook
from .conftest import login
from .test_evidence import capture,assertion,post
from scripts.seed_mvc import fixture_id


def evidence(client,student='stu-001',direction='DIFFICULTY',when='2026-09-03T02:00:00Z',concept='volume'):
    saved=capture(client,student,when=when).json()
    a=assertion(concept,direction)
    r=post(client,f"/evidence/{saved['id']}/approve",{'expected_version':1,'assertions':[a]})
    assert r.status_code==200,r.text
    return r.json()


def draft(client,students=['stu-001']):
    r=post(client,'/comments/batches',{'class_id':str(fixture_id('class-8a1')),'student_ids':[str(fixture_id(s)) for s in students],
             'period_start':'2026-09-01','period_end':'2026-09-30'})
    assert r.status_code==200,r.text
    return r.json()['items']


def approve(client,comment):
    return post(client,f"/comments/{comment['id']}/approve",{'expected_version':comment['version'],'rendered_hash':comment['rendered_hash']})


def export(client,comments):
    response=post(client,'/exports',{'class_id':str(fixture_id('class-8a1')),'period_start':'2026-09-01','period_end':'2026-09-30',
                'selections':[{'comment_id':c['id'],'revision_id':c['revision_id']} for c in comments]})
    if response.status_code!=202:return response
    from khtn.worker import run_once
    app=client.app
    outcome=run_once(app.state.db,app.state.settings,fixture_id('school-demo'))
    assert outcome and outcome['state']=='READY',outcome
    return client.get('/api/v1/exports/'+response.json()['id'])


def test_narrow_rendered_claims_and_injection_rejection(pg_app):
    client,app,dsn=pg_app;login(client)
    evidence(client);evidence(client,'stu-002','UNDERSTANDS')
    comments=draft(client,['stu-001','stu-002','stu-003'])
    assert 'chưa thể hiện' in comments[0]['rendered_text']
    assert 'tiến bộ' not in comments[0]['rendered_text'] and 'trình bày' not in comments[0]['rendered_text']
    assert 'đã thể hiện' in comments[1]['rendered_text']
    assert comments[2]['status']=='INSUFFICIENT' and comments[2]['rendered_text']==''
    assert approve(client,comments[2]).status_code==409
    assert post(client,f"/comments/{comments[0]['id']}/approve",{'expected_version':1,'rendered_hash':comments[0]['rendered_hash'],
                  'text':'Em đạt 10 điểm và đứng đầu lớp.'}).status_code==422
    original=client.get('/api/v1/comments/'+comments[0]['id']).json()['current']['clauses']
    for field,value in [('predicate','is-top-student'),('concept_id','chemistry'),('variant','arbitrary-free-text')]:
        clauses=deepcopy(original);clauses[0][field]=value
        r=post(client,f"/comments/{comments[0]['id']}/revisions",{'expected_version':1,'clauses':clauses})
        assert r.status_code==422,r.text
    assert approve(client,comments[0]).status_code==200


def test_comparable_progress_and_cross_concept_rejection(pg_app):
    client,app,dsn=pg_app;login(client)
    before=evidence(client)
    after=evidence(client,direction='UNDERSTANDS',when='2026-09-04T02:00:00Z')
    comment=draft(client)[0]
    detail=client.get('/api/v1/comments/'+comment['id']).json()
    clause=detail['current']['clauses'][0]
    assert clause['predicate']=='improved'
    assert '03/09/2026' in comment['rendered_text'] and '04/09/2026' in comment['rendered_text']
    reversed_clause=deepcopy(clause);reversed_clause['references'].reverse()
    assert post(client,f"/comments/{comment['id']}/revisions",{'expected_version':1,'clauses':[reversed_clause]}).status_code==422
    foreign=evidence(client,'stu-002',direction='UNDERSTANDS',when='2026-09-04T02:00:00Z',concept='chemistry')
    mixed=deepcopy(clause);mixed['references'][1]={'event_id':foreign['id'],'revision_id':foreign['revision_id'],'assertion_index':0}
    assert post(client,f"/comments/{comment['id']}/revisions",{'expected_version':1,'clauses':[mixed]}).status_code==409
    assert approve(client,comment).status_code==200


def test_approved_export_independent_csv_xlsx_readback_and_stale_control(pg_app):
    client,app,dsn=pg_app;login(client)
    first=evidence(client);evidence(client,'stu-002','UNDERSTANDS')
    drafts=draft(client,['stu-001','stu-002'])
    assert export(client,drafts).status_code==409
    approved=[approve(client,c).json() for c in drafts]
    out=export(client,approved);assert out.status_code==200,out.text
    manifest=out.json()
    csv_response=client.get(f"/api/v1/exports/{manifest['id']}/download?format=csv")
    xlsx_response=client.get(f"/api/v1/exports/{manifest['id']}/download?format=xlsx")
    assert csv_response.status_code==xlsx_response.status_code==200
    csv_rows=list(csv.DictReader(io.StringIO(csv_response.content.decode('utf-8-sig'))))
    workbook=load_workbook(io.BytesIO(xlsx_response.content),data_only=False)
    values=list(workbook.active.values);xlsx_rows=[dict(zip(values[0],r)) for r in values[1:]]
    assert csv_rows==xlsx_rows
    for row,expected in zip(csv_rows,manifest['rows']):
        assert row=={k:expected[k] for k in values[0]}
    assert all(cell.data_type=='s' for row in workbook.active for cell in row)
    control=export(client,[approved[1]]).json()
    changed=post(client,f"/evidence/{first['id']}/correct",{'expected_version':2,'text':'Đã thể hiện đúng trong quan sát này.',
            'reason':'Đối chiếu lại bản gốc.','assertions':[assertion(direction='UNDERSTANDS')]})
    assert changed.status_code==200,changed.text
    assert client.get('/api/v1/comments/'+approved[0]['id']).json()['stale'] is True
    assert client.get(f"/api/v1/exports/{manifest['id']}/download?format=csv").status_code==409
    assert client.get(f"/api/v1/exports/{control['id']}/download?format=xlsx").status_code==200


def test_new_draft_excludes_old_approved_revision(pg_app):
    client,app,dsn=pg_app;login(client);evidence(client)
    approved=approve(client,draft(client)[0]).json()
    assert export(client,[approved]).status_code==200
    draft(client)
    assert export(client,[approved]).json()['error']['code']=='NEWER_REVIEW_PENDING'


def test_malformed_clause_values_are_rejected_without_server_error(pg_app):
    client,app,dsn=pg_app;login(client);evidence(client)
    comment=draft(client)[0]
    original=client.get('/api/v1/comments/'+comment['id']).json()['current']['clauses']
    cases=[]
    for field,value in [('event_id','not-a-uuid'),('revision_id',[]),('assertion_index',True)]:
        clauses=deepcopy(original);clauses[0]['references'][0][field]=value;cases.append(clauses)
    for field,value in [('predicate',[]),('references',None),('concept_id',{}),('references',[None])]:
        clauses=deepcopy(original);clauses[0][field]=value;cases.append(clauses)
    for clauses in cases:
        response=post(client,f"/comments/{comment['id']}/revisions",{'expected_version':1,'clauses':clauses})
        assert response.status_code==422,response.text
    current=client.get('/api/v1/comments/'+comment['id']).json()
    assert current['comment']['version']==1 and current['current']['clauses']==original
    assert approve(client,comment).status_code==200
