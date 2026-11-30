from datetime import datetime,timedelta,timezone
import psycopg
from .conftest import login
from .test_evidence import post
from .test_import_transactions import preview,commit,trends
from scripts.seed_mvc import fixture_id


def assign(client):
    projection=trends(client).json();q=next(q for q in projection['concepts'] if q['concept_id']=='volume')
    payload={'class_id':projection['class_id'],'attempt_id':projection['attempt_id'],'query_hash':projection['query_hash'],
        'concept_id':'volume','student_ids':q['members'],'assignee_id':str(fixture_id('school-demo:teacher-math')),
        'due_at':(datetime.now(timezone.utc)+timedelta(days=1)).isoformat(),'purpose':'Kiểm tra lại cách đổi đơn vị thể tích.'}
    response=post(client,'/assignments',payload);assert response.status_code==200,response.text
    return response.json(),payload


def test_eleven_member_handoff_accept_decline_and_absence_control(pg_app):
    client,app,dsn=pg_app;login(client);assert commit(client,preview(client)).status_code==200
    task,payload=assign(client);assert task['members']==11
    path='/assignments/'+task['id']
    assert post(client,path+'/accept',{'expected_version':1}).status_code==403
    login(client,'teacher-math')
    assert client.get('/api/v1/assignments?class_id='+payload['class_id']).json()['items'][0]['id']==task['id']
    assert post(client,path+'/complete',{'expected_version':1}).status_code==409
    accepted=post(client,path+'/accept',{'expected_version':1},'accept-once');assert accepted.status_code==200
    assert post(client,path+'/accept',{'expected_version':1},'accept-once').json()==accepted.json()
    missing=[{'student_id':s,'status':'ABSENT','evidence_ids':[],'note':'Vắng buổi kiểm tra.'} for s in payload['student_ids']]
    assert post(client,path+'/complete',{'expected_version':2,'contributions':missing[:-1]}).status_code==422
    assert post(client,path+'/complete',{'expected_version':2,'contributions':missing}).status_code==200
    login(client)
    detail=client.get('/api/v1'+path).json();assert detail['state']=='COMPLETED' and len(detail['member_snapshot'])==11
    assert all(x['status']=='ABSENT' and not x['evidence_ids'] for x in detail['contributions'])
    other,_=assign(client);login(client,'teacher-math')
    assert post(client,'/assignments/'+other['id']+'/decline',{'expected_version':1,'reason':'Chưa sắp xếp được tiết phù hợp.'}).status_code==200
    assert post(client,'/assignments/'+other['id']+'/complete',{'expected_version':2,'contributions':missing}).status_code==409


def test_stale_group_unassigned_and_revoked_membership_denied(pg_app):
    client,app,dsn=pg_app;login(client);commit(client,preview(client));task,payload=assign(client)
    bad={**payload,'query_hash':'0'*64};assert post(client,'/assignments',bad).status_code==409
    bad={**payload,'assignee_id':str(fixture_id('school-demo:unassigned'))};assert post(client,'/assignments',bad).status_code==409
    bad={**payload,'student_ids':[str(fixture_id('stu-042'))]};assert post(client,'/assignments',bad).status_code==409
    login(client,'unassigned');assert client.get('/api/v1/assignments/'+task['id']).status_code==404
    login(client,'control-teacher');assert client.get('/api/v1/assignments/'+task['id']).status_code==404
    login(client,'teacher-math')
    with psycopg.connect(dsn) as c:c.execute('UPDATE memberships SET revoked_at=now() WHERE user_id=%s',(fixture_id('school-demo:teacher-math'),))
    assert post(client,'/assignments/'+task['id']+'/accept',{'expected_version':1}).status_code==404
    login(client);assert client.get('/api/v1/assignments/'+task['id']).json()['state']=='OPEN'


def test_nonmember_or_old_evidence_cannot_complete_assignment(pg_app):
    client,app,dsn=pg_app;login(client);commit(client,preview(client));task,payload=assign(client);login(client,'teacher-math')
    post(client,'/assignments/'+task['id']+'/accept',{'expected_version':1})
    results=[{'student_id':s,'status':'NOT_OBSERVED','evidence_ids':[],'note':''} for s in payload['student_ids']]
    q=next(q for q in trends(client).json()['concepts'] if q['concept_id']=='volume')
    old=next(c['evidence_id'] for c in q['cells'] if c['student_id']==results[0]['student_id'])
    results[0].update(status='OBSERVED',evidence_ids=[old])
    response=post(client,'/assignments/'+task['id']+'/complete',{'expected_version':2,'contributions':results})
    assert response.status_code==409 and response.json()['error']['code']=='CONTRIBUTION_SOURCE'
    results[0]['student_id']=str(fixture_id('stu-042'))
    assert post(client,'/assignments/'+task['id']+'/complete',{'expected_version':2,'contributions':results}).status_code==422
    assert client.get('/api/v1/assignments/'+task['id']).json()['version']==2


def test_assignment_sources_scoped_paginated_and_revalidated(pg_app):
    from .test_evidence import capture,assertion
    client,app,dsn=pg_app;login(client);commit(client,preview(client));task,payload=assign(client)
    path='/assignments/'+task['id'];sid=str(fixture_id('stu-001'))
    ids=[]
    for concept,student in [('volume','stu-001'),('volume','stu-001'),('ratio','stu-001'),('volume','stu-002')]:
        saved=capture(client,student,when=datetime.now(timezone.utc).isoformat()).json()
        approved=post(client,'/evidence/'+saved['id']+'/approve',{'expected_version':1,'assertions':[assertion(concept)]})
        assert approved.status_code==200,approved.text
        if concept=='volume' and student=='stu-001':ids.append(saved['id'])
    login(client,'teacher-math');post(client,path+'/accept',{'expected_version':1})
    url='/api/v1'+path+'/sources?student_id='+sid+'&limit=1'
    first=client.get(url);assert first.status_code==200,first.text
    first=first.json();assert len(first['items'])==1 and first['next_after']
    second=client.get(url+'&after='+first['next_after']).json()
    assert {first['items'][0]['id'],second['items'][0]['id']}==set(ids) and second['next_after'] is None
    assert client.get('/api/v1'+path+'/sources?student_id='+str(fixture_id('stu-042'))).status_code==404
    post(client,'/evidence/'+ids[0]+'/revoke',{'expected_version':2,'reason':'Retrait fixture'})
    current=client.get('/api/v1'+path+'/sources?student_id='+sid).json()['items']
    assert [r['id'] for r in current]==[ids[1]]
    login(client,'control-teacher');assert client.get(url).status_code==404


def test_returned_evidence_keeps_revision_and_displays_staleness(pg_app):
    from .test_evidence import capture,assertion
    client,app,dsn=pg_app;login(client);commit(client,preview(client));task,payload=assign(client)
    path='/assignments/'+task['id'];login(client,'teacher-math')
    post(client,path+'/accept',{'expected_version':1})
    saved=capture(client,when=datetime.now(timezone.utc).isoformat()).json()
    approved=post(client,'/evidence/'+saved['id']+'/approve',{'expected_version':1,'assertions':[assertion()]}).json()
    results=[{'student_id':s,'status':'NOT_OBSERVED','evidence_ids':[],'note':''} for s in payload['student_ids']]
    next(r for r in results if r['student_id']==str(fixture_id('stu-001'))).update(status='OBSERVED',evidence_ids=[saved['id']])
    assert post(client,path+'/complete',{'expected_version':2,'contributions':results}).status_code==200
    before=client.get('/api/v1'+path).json()
    observed=next(r for r in before['contributions'] if r['status']=='OBSERVED')
    assert observed['sources']==[{'evidence_id':saved['id'],'revision_id':approved['revision_id']}]
    assert before['source_stale'] is False
    assert post(client,'/evidence/'+saved['id']+'/correct',{'expected_version':2,'assertions':[assertion(direction='UNDERSTANDS')],'reason':'Đối chiếu lại bài làm.'}).status_code==200
    after=client.get('/api/v1'+path).json()
    assert after['source_stale'] is True
    assert after['contributions']==before['contributions'] and after['member_snapshot']==before['member_snapshot']
    assert after['state']=='COMPLETED' and after['version']==3
