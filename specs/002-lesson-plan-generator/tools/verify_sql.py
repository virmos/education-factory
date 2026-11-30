#!/usr/bin/env python3
"""Rehearse proposed DDL in an owned disposable DB, never the working DB."""
from __future__ import annotations
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from uuid import uuid4
import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb

PACK = Path(__file__).resolve().parents[1]
ROOT = PACK.parents[1]
sys.path.insert(0, str(ROOT))
from scripts.migrate import migrate


def main():
    config = json.loads((ROOT / '.local/database.json').read_text())
    inspected = subprocess.run(['docker', 'inspect', config['container']], capture_output=True, check=True)
    container = json.loads(inspected.stdout)[0]
    assert container['Config'].get('Labels', {}).get('khtn.purpose') == 'isolated-synthetic-development'
    assert container['State']['Running']
    admin = psycopg.conninfo.make_conninfo(host='127.0.0.1', port=config['port'], user='postgres',
                                         password=config['admin_password'], dbname='postgres')
    dbname = 'lesson_spec_' + uuid4().hex[:16]
    dsn = psycopg.conninfo.make_conninfo(admin, dbname=dbname)
    checks = []
    with psycopg.connect(admin, autocommit=True) as maintenance:
        maintenance.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(dbname)))
    try:
        applied = migrate(dsn)
        assert len(applied) == 22, 'Discovery changed: recheck base migration manifest'
        checks.append('existing22 migrations apply')
        ddl = (PACK / 'contracts/schema.sql').read_text()
        with psycopg.connect(dsn) as c:
            c.execute(ddl)
        checks.append('proposed024 DDL executes against actual PostgreSQL')
        tenant, foreign, actor, reviewer, class_id, plan_id = [uuid4() for _ in range(6)]
        content = json.loads((PACK / 'examples/lesson-45.json').read_text())
        digest = lambda v: hashlib.sha256(json.dumps(v, ensure_ascii=False, sort_keys=True,
                                                   separators=(',', ':')).encode()).hexdigest()
        def write_revision(c, revision, value):
            c.execute('INSERT INTO lesson_plan_revisions(tenant_id,plan_id,revision,curriculum_version,concept_id,content,content_sha256,created_by) VALUES(%s,%s,%s,%s,%s,%s,%s,%s)',
                      (tenant, plan_id, revision, value['curriculum_version'], value['concept_id'], Jsonb(value), digest(value), actor))
            for a in value['activities']:
                c.execute('INSERT INTO learning_activities(tenant_id,plan_id,revision,id,ordinal,setting,period,duration_minutes,duration_locked,payload) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)',
                          (tenant, plan_id, revision, a['id'], a['order'], a['setting'], a['period'],
                           a['duration_minutes'], a['duration_locked'], Jsonb(a)))
        with psycopg.connect(dsn) as c:
            c.execute("INSERT INTO tenants(id,name,synthetic) VALUES(%s,'spec school',true),(%s,'control school',true)", (tenant, foreign))
            c.execute("INSERT INTO users(tenant_id,id,display_name,role) VALUES(%s,%s,'author','teacher'),(%s,%s,'reviewer','lead')", (tenant, actor, tenant, reviewer))
            c.execute("INSERT INTO classes(tenant_id,id,name,school_year,grade) VALUES(%s,%s,'8A','2026',8)", (tenant,class_id))
            c.execute("INSERT INTO lesson_curriculum_packets(version,sha256,payload,status,reviewer_records,valid_from,valid_until) VALUES(%s,%s,'{}','INTERNAL_DRAFT','[]',now()-interval '1 day',now()+interval '1 day')", (content['curriculum_version'], 'b'*64))
            c.execute("INSERT INTO lesson_curriculum_concepts(version,concept_id,title,packet) VALUES(%s,'solution','fixture','{}')", (content['curriculum_version'],))
            c.execute("INSERT INTO lesson_plans(tenant_id,id,class_id,owner_id,status) VALUES(%s,%s,%s,%s,'GENERATING')", (tenant,plan_id,class_id,actor))
            write_revision(c, 1, content)
            c.execute("UPDATE lesson_plans SET current_revision=1,status='DRAFT' WHERE tenant_id=%s AND id=%s", (tenant,plan_id))
        checks.append('six-activity45-minute+outside10 positive commits')
        def rejected(label, action, expected):
            try:
                with psycopg.connect(dsn) as c:
                    action(c)
            except psycopg.Error as exc:
                assert expected in str(exc), f'{label}: wrong rejection category {exc.sqlstate}'
                checks.append('reject:' + label)
            else:
                raise AssertionError(label + ' was accepted')
        bad = copy.deepcopy(content)
        bad['activities'][0]['duration_minutes'] = 4
        rejected('44minute revision', lambda c: write_revision(c,2,bad), 'TIME_TOTAL_INVALID')
        bad_tiers = copy.deepcopy(content)
        bad_tiers['activities'][0]['tiers'][2]['tier'] = 2
        rejected('duplicate tier2', lambda c: write_revision(c,2,bad_tiers), 'DIFFERENTIATION_INVALID')
        rejected('immutable revision', lambda c: c.execute("UPDATE lesson_plan_revisions SET content_sha256=%s", ('d'*64,)), 'immutable')
        rejected('owner rewrite', lambda c: c.execute('UPDATE lesson_plans SET owner_id=%s', (reviewer,)), 'LESSON_IDENTITY_IMMUTABLE')
        rejected('approval without review', lambda c: c.execute("UPDATE lesson_plans SET status='APPROVED'"), 'LESSON_APPROVAL_REQUIRED')
        checks_json = Jsonb(dict.fromkeys(['curriculum','pedagogy','logistics','differentiation','safety'],True))
        rejected('self review', lambda c: c.execute("INSERT INTO lesson_plan_reviews(tenant_id,id,plan_id,revision,reviewer_id,decision,content_sha256,reason,checks) VALUES(%s,%s,%s,1,%s,'APPROVE',%s,'',%s)", (tenant,uuid4(),plan_id,actor,digest(content),checks_json)), 'LESSON_REVIEW_MISMATCH')
        with psycopg.connect(dsn) as c:
            c.execute("INSERT INTO lesson_plan_reviews(tenant_id,id,plan_id,revision,reviewer_id,decision,content_sha256,reason,checks) VALUES(%s,%s,%s,1,%s,'APPROVE',%s,'',%s)", (tenant,uuid4(),plan_id,reviewer,digest(content),checks_json))
            c.execute("UPDATE lesson_plans SET status='APPROVED'")
        checks.append('independent review identity and matching hash accepted at SQL layer')
        with psycopg.connect(dsn) as c:
            c.execute('SET LOCAL ROLE khtn_runtime')
            c.execute("SELECT set_config('app.tenant_id',%s,true)", (str(tenant),))
            assert c.execute('SELECT count(*) FROM lesson_plans').fetchone()[0] == 1
            c.execute("SELECT set_config('app.tenant_id',%s,true)", (str(foreign),))
            assert c.execute('SELECT count(*) FROM lesson_plans').fetchone()[0] == 0
        checks.append('runtime RLS own1 foreign0')
        def foreign_insert(c):
            c.execute('SET LOCAL ROLE khtn_runtime')
            c.execute("SELECT set_config('app.tenant_id',%s,true)", (str(foreign),))
            c.execute("INSERT INTO lesson_plans(tenant_id,id,class_id,owner_id,status) VALUES(%s,%s,%s,%s,'GENERATING')", (tenant,uuid4(),class_id,actor))
        rejected('foreign runtime write',foreign_insert,'row-level security')
        with psycopg.connect(dsn) as c:
            assert c.execute('SELECT count(*) FROM lesson_plan_revisions').fetchone()[0] == 1
            assert c.execute('SELECT count(*) FROM learning_activities').fetchone()[0] == 6
        checks.append('negative transactions leave1revision6activities')
        pre_ddl = None
        if '--pre' in sys.argv:
            from verify_pre_sql import verify_pre
            pre_ddl = verify_pre(dsn, PACK, tenant, foreign, actor, class_id, plan_id, rejected, checks)
        result = {'status':'PASS','scope':'PROPOSED_DDL_ONLY','database':dbname,'checks':checks,
                  'ddl_sha256':hashlib.sha256(ddl.encode()).hexdigest(),
                  'pre_ddl_sha256':hashlib.sha256(pre_ddl.encode()).hexdigest() if pre_ddl else None,
                  'not_verified':['lesson API/worker/browser','real curriculum or scientific content','optional025/feature001','deployment acceptance']}
    finally:
        with psycopg.connect(admin, autocommit=True) as c:
            c.execute(sql.SQL('DROP DATABASE {} WITH (FORCE)').format(sql.Identifier(dbname)))
    result['owned_database_dropped'] = True
    print(json.dumps(result,indent=2))


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        # No DSN, password or raw exception detail is printed.
        print(json.dumps({'status':'FAIL','error_type':type(exc).__name__,'message':'DDL rehearsal failed; inspect the local script assertion, not credentials.'}))
        sys.exit(1)
