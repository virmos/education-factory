from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4
import psycopg
import pytest
from khtn.domain.errors import DomainError
from khtn.domain.scope import Principal
from khtn.persistence.commands import execute_command
from scripts.seed_mvc import fixture_id


def actor():
    return Principal(fixture_id('school-demo'),fixture_id('school-demo:teacher-khtn'),uuid4(),'fixture','fixture','synthetic')


def test_concurrent_replay_has_one_result_and_audit(pg_app):
    client,app,dsn=pg_app
    principal=actor()
    def invoke():
        with app.state.db.transaction(principal) as c:
            return execute_command(c,principal,'TEST_COMMAND','same-key',{'version':1},uuid4(),lambda:{'id':str(uuid4()),'value':42})
    with ThreadPoolExecutor(max_workers=4) as executor:
        results=list(executor.map(lambda _:invoke(),range(4)))
    assert len({r['id'] for r in results})==1
    with psycopg.connect(dsn) as c:
        assert c.execute("SELECT count(*) FROM audit_events WHERE action='TEST_COMMAND'").fetchone()[0]==1
    with pytest.raises(DomainError,match='nội dung khác'):
        with app.state.db.transaction(principal) as c:
            execute_command(c,principal,'TEST_COMMAND','same-key',{'version':2},uuid4(),lambda:{'id':'wrong'})
    assert invoke()==results[0]


def test_failure_rolls_back_payload_replay_and_audit(pg_app):
    client,app,dsn=pg_app
    principal=actor()
    def fail(c):
        c.execute('''INSERT INTO audit_events(tenant_id,id,actor_id,action,target_id,request_id,outcome)
            VALUES(%s,%s,%s,'FAULT_TEST','fixture',%s,'SUCCESS')''',
            (principal.tenant_id,uuid4(),principal.user_id,uuid4()))
        raise RuntimeError('deterministic injected fault')
    with pytest.raises(RuntimeError,match='injected fault'):
        with app.state.db.transaction(principal) as c:
            execute_command(c,principal,'FAULT_TEST','fault-key',{'version':1},uuid4(),lambda:fail(c))
    with psycopg.connect(dsn) as c:
        assert c.execute('SELECT count(*) FROM idempotency_records').fetchone()[0]==0
        assert c.execute('SELECT count(*) FROM audit_events').fetchone()[0]==0
    with app.state.db.transaction(principal) as c:
        result=execute_command(c,principal,'FAULT_TEST','fault-key',{'version':1},uuid4(),lambda:{'id':'recovered'})
        assert result['id']=='recovered'
