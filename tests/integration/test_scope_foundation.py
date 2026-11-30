from uuid import uuid4
from pathlib import Path
import psycopg
import pytest
from khtn.domain.scope import Principal
from scripts.seed_mvc import fixture_id
from .conftest import login


def roster(cl='class-8a1'):
    return f'/api/v1/classes/{fixture_id(cl)}/students'


def test_login_class_roster_pagination_and_actual_identity(pg_app):
    client,app,dsn=pg_app
    assert client.get(roster()).status_code==401
    login(client)
    session=client.get('/api/v1/session').json()
    assert session['user']['legacy_id']=='teacher-khtn'
    assert len(session['classes'])==2
    first=client.get(roster()).json()
    assert first['total']==42 and len(first['items'])==20 and first['next_offset']==20
    assert first['items'][0]['display_name']=='Minh Nguyễn'
    last=client.get(roster()+'?offset=40').json()
    assert len(last['items'])==2 and last['next_offset'] is None
    an=client.get(roster()+'?q=8A1-002').json()
    assert [r['display_name'] for r in an['items']]==['An Trần']
    detail=client.get(roster()+'/'+str(fixture_id('stu-002'))).json()
    assert detail['student']['display_name']=='An Trần'
    assert detail['student']['id']==str(fixture_id('stu-002'))


@pytest.mark.parametrize('subject,expected', [('teacher-math',1),('unassigned',0),('admin',0),('control-teacher',1)])
def test_scoped_roles_are_not_implicit_grants(pg_app,subject,expected):
    client,app,dsn=pg_app
    login(client,subject)
    assert len(client.get('/api/v1/session').json()['classes'])==expected
    assert client.get(roster()).status_code==(200 if subject=='teacher-math' else 404)
    assert client.get(roster('class-8a2')).status_code==404


def test_read_only_lead_sees_attempts_but_cannot_import(pg_app):
    client,app,dsn=pg_app
    login(client,'lead')
    class_id=fixture_id('class-8a1')
    attempts=client.get(f'/api/v1/classes/{class_id}/attempts')
    assert attempts.status_code==200 and attempts.json()['can_import'] is False
    source=Path('demo/mvc-v1/results-valid.csv').read_text()
    rejected=client.post('/api/v1/imports/results/previews',json={'attempt_id':str(fixture_id('attempt:class-8a1')),'filename':'lead.csv','content':source},headers={'Idempotency-Key':str(uuid4())})
    assert rejected.status_code==404
    login(client,'teacher-khtn')
    assert client.get(f'/api/v1/classes/{class_id}/attempts').json()['can_import'] is True


def test_cross_class_tenant_and_actor_spoof(pg_app):
    client,app,dsn=pg_app
    login(client,'teacher-math')
    client.headers['X-Actor-Id']='teacher-khtn'
    assert client.get(roster('class-8a2')).status_code==404
    assert client.get(roster('class-control')).status_code==404
    assert client.get(roster()+'/'+str(fixture_id('stu-043'))).status_code==404
    assert client.get(roster()+'/'+str(fixture_id('ctrl-1'))).status_code==404
    assert client.get(roster()+'/'+str(uuid4())).status_code==404
    assert client.get(roster()+'/'+str(fixture_id('stu-001'))).status_code==200


def test_revoke_membership_takes_effect_on_next_request(pg_app):
    client,app,dsn=pg_app
    login(client,'teacher-math')
    assert client.get(roster()).status_code==200
    with psycopg.connect(dsn) as c:
        c.execute('UPDATE memberships SET revoked_at=now() WHERE user_id=%s',(fixture_id('school-demo:teacher-math'),))
    assert client.get(roster()).status_code==404
    assert client.get('/api/v1/session').json()['classes']==[]
    login(client,'teacher-khtn')
    assert client.get(roster()).status_code==200


def test_logout_and_session_rotation_revoke_saved_cookie(pg_app):
    client,app,dsn=pg_app
    login(client)
    old=client.cookies.get('khtn_session')
    login(client,'unassigned')
    new=client.cookies.get('khtn_session')
    assert new!=old
    client.cookies.set('khtn_session',old,domain='127.0.0.1',path='/')
    assert client.get('/api/v1/session').status_code==401
    client.cookies.set('khtn_session',new,domain='127.0.0.1',path='/')
    assert client.post('/api/v1/auth/logout',json={}).status_code==200
    client.cookies.set('khtn_session',new,domain='127.0.0.1',path='/')
    assert client.get('/api/v1/session').status_code==401


def test_revoked_account_and_expired_session(pg_app):
    client,app,dsn=pg_app
    login(client)
    with psycopg.connect(dsn) as c:
        c.execute('UPDATE accounts SET active=false WHERE subject=%s',('teacher-khtn',))
    assert client.get('/api/v1/session').status_code==401
    assert client.post('/api/v1/auth/demo',json={'subject':'teacher-khtn'}).status_code==401
    login(client,'teacher-math')
    with psycopg.connect(dsn) as c:
        c.execute("UPDATE auth_sessions SET issued_at=now()-interval '2h',expires_at=now()-interval '1h'")
    assert client.get('/api/v1/session').status_code==401


def test_rls_pool_context_and_identity_role_separation(pg_app):
    client,app,dsn=pg_app
    for tenant,expected,subject in [('school-demo',84,'teacher-khtn'),('school-control',2,'control-teacher'),('school-demo',84,'teacher-khtn')]:
        actor=Principal(fixture_id(tenant),fixture_id(f'{tenant}:{subject}'),uuid4(),'test','test','fixture')
        with app.state.db.transaction(actor) as c:
            assert c.execute('SELECT count(*) AS n FROM students').fetchone()['n']==expected
        with app.state.db.pool.connection() as c:
            assert c.execute('SELECT count(*) AS n FROM students').fetchone()['n']==0
            assert c.execute("SELECT NULLIF(current_setting('app.tenant_id',true),'') AS scope").fetchone()['scope'] is None
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        with app.state.db.identity_pool.connection() as c:
            c.execute('SELECT * FROM students')
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        with app.state.db.pool.connection() as c:
            c.execute('SELECT * FROM auth_sessions')
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        with app.state.db.pool.connection() as c:
            c.execute("UPDATE audit_events SET action='tamper'")


def test_composite_foreign_keys_reject_cross_tenant_reference(pg_app):
    client,app,dsn=pg_app
    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        with psycopg.connect(dsn) as c:
            c.execute('UPDATE enrollments SET student_id=%s WHERE student_id=%s',
                      (fixture_id('ctrl-1'),fixture_id('stu-001')))
