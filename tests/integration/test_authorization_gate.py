from uuid import uuid4
import psycopg
from psycopg.types.json import Jsonb
import pytest
from khtn.domain.scope import Principal
from khtn.domain.errors import DomainError
from khtn.governance.authorization import authorize_processing
from scripts.seed_mvc import fixture_id


def test_exact_operating_scope_gate_and_negative_controls(pg_app):
    client,app,dsn=pg_app
    actor=Principal(fixture_id('school-demo'),fixture_id('school-demo:teacher-khtn'),uuid4(),'','','fixture')
    # Explicit synthetic test of gate mechanics; these are not legal approvals.
    settings=app.state.settings.model_copy(update={'mode':'production'})
    with psycopg.connect(dsn) as c:
        c.execute('UPDATE tenants SET synthetic=false WHERE id=%s',(actor.tenant_id,))
    def invoke(config=settings,cl=fixture_id('class-8a1'),purpose='school-instruction'):
        with app.state.db.transaction(actor) as c:
            return authorize_processing(c,actor,config,purpose,cl)
    with pytest.raises(DomainError):invoke()
    gate=uuid4()
    with psycopg.connect(dsn) as c:
        c.execute('''INSERT INTO authorization_gates(tenant_id,id,status,deployment,build_version,config_version,
            model_version,content_version,region,purposes,recipients,cohort_class_ids,effective_at,expires_at,evidence_refs,reviewer_decisions)
            VALUES(%s,%s,'AUTHORIZED',%s,%s,%s,%s,%s,%s,%s,%s,%s,now()-interval '1h',now()+interval '1h',%s,%s)''',
            (actor.tenant_id,gate,settings.deployment_id,settings.build_version,settings.config_version,settings.model_version,
             settings.content_version,settings.region,['school-instruction'],['internal-school'],[fixture_id('class-8a1')],
             Jsonb(['FICTIONAL-TEST-ONLY']),Jsonb(['FICTIONAL-TEST-ONLY'])))
    assert invoke()['authorization_id']==str(gate)
    for field in ['build_version','config_version','model_version','content_version','region','deployment_id']:
        with pytest.raises(DomainError):invoke(settings.model_copy(update={field:'changed'}))
    with pytest.raises(DomainError):invoke(cl=fixture_id('class-8a2'))
    with pytest.raises(DomainError):invoke(purpose='training')
    with psycopg.connect(dsn) as c:
        c.execute("UPDATE authorization_gates SET effective_at=now()-interval '2h',expires_at=now()-interval '1h' WHERE id=%s",(gate,))
    with pytest.raises(DomainError):invoke()
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        with app.state.db.transaction(actor) as c:
            c.execute("UPDATE authorization_gates SET status='AUTHORIZED'")


def test_synthetic_server_refuses_real_tenant(pg_app):
    client,app,dsn=pg_app
    actor=Principal(fixture_id('school-demo'),fixture_id('school-demo:teacher-khtn'),uuid4(),'','','fixture')
    with psycopg.connect(dsn) as c:c.execute('UPDATE tenants SET synthetic=false WHERE id=%s',(actor.tenant_id,))
    with pytest.raises(DomainError,match='hư cấu'):
        with app.state.db.transaction(actor) as c:authorize_processing(c,actor,app.state.settings,'school-instruction')
