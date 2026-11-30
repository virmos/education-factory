#!/usr/bin/env python3
"""Ordered, checksummed PostgreSQL migrations; requires a migration-role DSN."""
import argparse
import hashlib
import json
from pathlib import Path
import os
import psycopg
from psycopg import sql

ROOT = Path(__file__).resolve().parents[1]
SCOPED = ['users','classes','students','enrollments','memberships','idempotency_records','audit_events']


def provision_roles(c, local_config=None):
    for role in ['khtn_runtime','khtn_identity']:
        if not c.execute("SELECT 1 FROM pg_roles WHERE rolname=%s",(role,)).fetchone():
            c.execute(sql.SQL("CREATE ROLE {} LOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE").format(sql.Identifier(role)))
        if local_config:
            password = local_config['runtime_password' if role == 'khtn_runtime' else 'identity_password']
            c.execute(sql.SQL("ALTER ROLE {} PASSWORD {}").format(sql.Identifier(role),sql.Literal(password)))


def migrate(dsn: str, local_config: dict | None = None, until: str | None = None):
    # Roles are cluster-wide, while advisory locks are database-local. Every
    # disposable local DB must lock on the SAME maintenance database before
    # touching shared credentials. Do not hold this lock during schema work.
    if local_config:
        maintenance_dsn = psycopg.conninfo.make_conninfo(dsn, dbname='postgres')
        with psycopg.connect(maintenance_dsn) as roles, roles.transaction():
            roles.execute("SELECT pg_advisory_xact_lock(740082)")
            provision_roles(roles, local_config)
    applied = []
    with psycopg.connect(dsn) as c, c.transaction():
        c.execute('SET TRANSACTION ISOLATION LEVEL SERIALIZABLE')
        c.execute("SELECT pg_advisory_xact_lock(740081)")
        c.execute("CREATE TABLE IF NOT EXISTS schema_migrations(version text PRIMARY KEY,sha256 text NOT NULL,applied_at timestamptz NOT NULL DEFAULT now())")
        if not local_config:
            provision_roles(c)
        files = sorted((ROOT/'src/khtn/persistence/migrations').glob('*.sql'))
        if until is not None and until not in {file.name for file in files}:
            raise ValueError(f'Unknown migration boundary: {until}')
        for file in files:
            checksum = hashlib.sha256(file.read_bytes()).hexdigest()
            old = c.execute("SELECT sha256 FROM schema_migrations WHERE version=%s",(file.name,)).fetchone()
            if old:
                if old[0] != checksum:
                    raise RuntimeError(f"Applied migration changed: {file.name}")
                continue
            c.execute(file.read_text())
            c.execute("INSERT INTO schema_migrations(version,sha256) VALUES(%s,%s)",(file.name,checksum))
            applied.append(file.name)
            if until is not None and file.name == until:
                break
        c.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
        c.execute("GRANT USAGE ON SCHEMA public TO khtn_runtime,khtn_identity")
        for table in ['tenants'] + SCOPED:
            col = 'id' if table == 'tenants' else 'tenant_id'
            c.execute(sql.SQL("ALTER TABLE {} ENABLE ROW LEVEL SECURITY").format(sql.Identifier(table)))
            c.execute(sql.SQL("ALTER TABLE {} FORCE ROW LEVEL SECURITY").format(sql.Identifier(table)))
            c.execute(sql.SQL("DROP POLICY IF EXISTS tenant_scope ON {}").format(sql.Identifier(table)))
            expression=sql.SQL("{}=NULLIF(current_setting('app.tenant_id',true),'')::uuid").format(sql.Identifier(col))
            c.execute(sql.SQL("CREATE POLICY tenant_scope ON {} USING ({}) WITH CHECK ({})").format(sql.Identifier(table),expression,expression))
            c.execute(sql.SQL("GRANT SELECT ON {} TO khtn_runtime").format(sql.Identifier(table)))
        c.execute("GRANT INSERT,UPDATE ON idempotency_records TO khtn_runtime")
        c.execute("GRANT INSERT ON audit_events TO khtn_runtime")
        c.execute("GRANT SELECT ON accounts TO khtn_identity")
        c.execute("GRANT SELECT,INSERT,UPDATE,DELETE ON auth_sessions,oidc_transactions TO khtn_identity")
    return applied


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--local',action='store_true')
    parser.add_argument('--until', help='stop after this checksummed migration (for disposable rehearsal only)')
    args=parser.parse_args()
    config=None
    if args.local:
        config=json.loads((ROOT/'.local/database.json').read_text())
        dsn=f"postgresql://postgres:{config['admin_password']}@127.0.0.1:{config['port']}/khtn"
    else:
        dsn=os.environ['KHTN_MIGRATION_DATABASE_URL']
    print(json.dumps({'applied':migrate(dsn,config,args.until),'schema_source':'checksummed SQL migrations'}))
