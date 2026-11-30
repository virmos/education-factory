from uuid import uuid4
import psycopg
import pytest
from .conftest import login
from scripts.seed_mvc import fixture_id


def post(client,path,payload,key=None):
    return client.post('/api/v1'+path,json=payload,headers={'Idempotency-Key':key or str(uuid4())})


def capture(client,student='stu-001',text='Đổi đơn vị trong bài kiểm tra.',when='2026-09-03T02:00:00Z'):
    return post(client,'/evidence',{'student_id':str(fixture_id(student)),'class_id':str(fixture_id('class-8a1')),
        'content_id':'mvc-content-draft-v1','text':text,'observed_at':when})


def assertion(concept='volume',direction='DIFFICULTY'):
    return {'concept_id':concept,'direction':direction,'assertion_code':{'DIFFICULTY':'not_demonstrated','UNDERSTANDS':'demonstrated','NEUTRAL':'not_observed'}[direction],
            'task_family':'volume-basic','rubric_version':'volume-v1','conditions':'independent-no-aid','teacher_confirmed':True}


def timeline(client,student='stu-001'):
    return client.get(f"/api/v1/classes/{fixture_id('class-8a1')}/students/{fixture_id(student)}/timeline")


def test_save_resume_approve_immutable_correct_and_control(pg_app):
    client,app,dsn=pg_app;login(client)
    saved=capture(client).json();control=capture(client,'stu-002').json()
    assert saved['status']=='NEEDS_REVIEW'
    assert timeline(client).json()['items']==[]
    detail=client.get('/api/v1/evidence/'+saved['id']).json()
    assert detail['current']['text']=='Đổi đơn vị trong bài kiểm tra.'
    approved=post(client,f"/evidence/{saved['id']}/approve",{'expected_version':1,'assertions':[assertion()]},'approve-1')
    assert approved.status_code==200,approved.text
    assert timeline(client).json()['items'][0]['assertions'][0]['direction']=='DIFFICULTY'
    assert post(client,f"/evidence/{saved['id']}/approve",{'expected_version':1,'assertions':[assertion()]},'approve-1').json()==approved.json()
    assert post(client,f"/evidence/{saved['id']}/approve",{'expected_version':1,'assertions':[assertion()]},'new-key').status_code==409
    dependent=uuid4()
    with psycopg.connect(dsn) as c:
        c.execute("INSERT INTO evidence_dependencies(tenant_id,revision_id,dependent_kind,dependent_id) VALUES(%s,%s,'comment',%s)",
                  (fixture_id('school-demo'),approved.json()['revision_id'],dependent))
    corrected=post(client,f"/evidence/{saved['id']}/correct",{'expected_version':2,'text':'Đổi đúng đơn vị trong bài kiểm tra.',
                  'assertions':[assertion(direction='UNDERSTANDS')],'reason':'Sửa kết quả đối chiếu bản gốc.'})
    assert corrected.status_code==200,corrected.text
    detail=client.get('/api/v1/evidence/'+saved['id']).json()
    assert len(detail['revisions'])==3
    assert detail['revisions'][1]['assertions'][0]['direction']=='DIFFICULTY'
    assert detail['current']['assertions'][0]['direction']=='UNDERSTANDS'
    assert client.get('/api/v1/evidence/'+control['id']).json()['event']['version']==1
    with psycopg.connect(dsn) as c:
        assert c.execute('SELECT stale FROM evidence_dependencies WHERE dependent_id=%s',(dependent,)).fetchone()[0]
    with pytest.raises(psycopg.errors.RaiseException):
        with psycopg.connect(dsn) as c:c.execute("UPDATE evidence_revisions SET text='tampered' WHERE id=%s",(approved.json()['revision_id'],))


def test_quarantine_redact_then_explicit_approval(pg_app):
    client,app,dsn=pg_app;login(client)
    saved=capture(client,text='Ghi chú về sức khỏe.').json()
    assert saved['status']=='QUARANTINED'
    assert post(client,f"/evidence/{saved['id']}/approve",{'expected_version':1,'assertions':[assertion()]}).status_code==409
    redacted=post(client,f"/evidence/{saved['id']}/revise",{'expected_version':1,'text':'Đổi đơn vị cần kiểm tra lại.','reason':'Loại nội dung ngoài mục đích học tập.'})
    assert redacted.status_code==200 and redacted.json()['status']=='NEEDS_REVIEW'
    assert timeline(client).json()['items']==[]
    assert post(client,f"/evidence/{saved['id']}/approve",{'expected_version':2,'assertions':[assertion()]}).status_code==200


def test_unknown_unconfirmed_assertions_and_foreign_student_rejected(pg_app):
    client,app,dsn=pg_app;login(client)
    saved=capture(client).json()
    for change in [{'concept_id':'invented'},{'teacher_confirmed':False},{'assertion_code':'demonstrated'}]:
        a=assertion();a.update(change)
        assert post(client,f"/evidence/{saved['id']}/approve",{'expected_version':1,'assertions':[a]}).status_code==422
    assert capture(client,'stu-043').status_code==404
    assert capture(client,when='2099-01-01T00:00:00Z').status_code==422
    login(client,'control-teacher')
    assert client.get('/api/v1/evidence/'+saved['id']).status_code==404
    assert timeline(client).status_code==404
