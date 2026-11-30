"""Per-test PostgreSQL databases; never run destructive tests on user/live data."""
import json
import os
from pathlib import Path
from uuid import uuid4
import psycopg
from psycopg import sql
import pytest
from fastapi.testclient import TestClient
from khtn.config import Settings
from khtn.main import create_app
from scripts.migrate import migrate
from scripts.seed_mvc import seed, fixture_id

ROOT = Path(__file__).resolve().parents[2]

TEMPLATE_DB = 'khtn_test_template'


class RedactedDSN(str):
    def __repr__(self):
        return '<isolated test database DSN; credentials redacted>'


def _migration_files():
    return sorted((ROOT / 'src/khtn/persistence/migrations').glob('*.sql'))


def _template_ready(config):
    """Clone from a pre-migrated template only when it matches the current schema.

    Measured on this host on 2026-11-29: migrate+seed costs ~556 ms and
    ``CREATE DATABASE ... TEMPLATE`` costs ~57 ms. The template is rebuilt when
    its applied migration count differs from the files on disk, because a stale
    template would silently run tests against an old schema — worse than being
    slow. Set ``KHTN_TEST_TEMPLATE=0`` to force the slow, always-fresh path.
    """
    if os.environ.get('KHTN_TEST_TEMPLATE', '1') != '1':
        return False
    base = f"postgresql://postgres:{config['admin_password']}@127.0.0.1:{config['port']}"
    with psycopg.connect(base + '/khtn', autocommit=True) as admin:
        row = admin.execute("SELECT 1 FROM pg_database WHERE datname=%s", (TEMPLATE_DB,)).fetchone()
    if row is None:
        return False
    try:
        with psycopg.connect(base + '/' + TEMPLATE_DB) as template:
            applied = template.execute("SELECT count(*) FROM schema_migrations").fetchone()[0]
    except psycopg.Error:
        return False
    return applied == len(_migration_files())


def build_template(config):
    base = f"postgresql://postgres:{config['admin_password']}@127.0.0.1:{config['port']}"
    with psycopg.connect(base + '/khtn', autocommit=True) as admin:
        admin.execute(sql.SQL('DROP DATABASE IF EXISTS {} WITH (FORCE)').format(sql.Identifier(TEMPLATE_DB)))
        admin.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(TEMPLATE_DB)))
    dsn = base + '/' + TEMPLATE_DB
    migrate(dsn, config)
    seed(dsn)
    return dsn


@pytest.fixture(scope='session')
def pg_template():
    sandbox = os.environ.get('KHTN_SANDBOX_PG_CONFIG')
    if sandbox and Path(sandbox).exists():
        config = json.loads(Path(sandbox).read_text())
        yield _sandbox_config(config)
        return
    path = ROOT / '.local/database.json'
    if not path.exists():
        pytest.fail('PostgreSQL prerequisite missing: run scripts/dev_database.py; required test cannot skip')
    config = json.loads(path.read_text())
    if not _template_ready(config):
        build_template(config)
    yield config


def _sandbox_config(config):
    """Normalise the disposable-container config into the shape tests use.

    The container's socket lives on the host at ``socket_dir``; tests connect
    over that Unix socket rather than TCP, because the container publishes no
    port. Without this branch an ``--isolated-db`` verify silently fell back to
    the developer's long-lived cluster, which is the opposite of isolated.
    """
    socket_dir = config.get('host') or config.get('socket_dir')
    normalised = dict(config)
    normalised['socket_dir'] = socket_dir
    normalised['template_db'] = config.get('template_db', 'khtn_template')
    normalised['isolated'] = True
    return normalised


def _connect_base(config):
    """Admin DSN for the control database, over TCP or the Unix socket."""
    if config.get('isolated'):
        return (f"postgresql://postgres:{config['admin_password']}@/"
                f"khtn?host={config['socket_dir']}")
    return f"postgresql://postgres:{config['admin_password']}@127.0.0.1:{config['port']}"


def _role_dsn(config, role, database):
    password_key = 'runtime_password' if role == 'khtn_runtime' else 'identity_password'
    password = config[password_key]
    if config.get('isolated'):
        return f"postgresql://{role}:{password}@/{database}?host={config['socket_dir']}"
    return f"postgresql://{role}:{password}@127.0.0.1:{config['port']}/{database}"


@pytest.fixture
def pg_app(pg_template):
    config = pg_template
    base = _connect_base(config)
    template_db = config.get('template_db', TEMPLATE_DB)
    name = 'khtn_test_' + uuid4().hex
    with psycopg.connect(base, autocommit=True) as admin:
        admin.execute(sql.SQL('CREATE DATABASE {} TEMPLATE {}').format(
            sql.Identifier(name), sql.Identifier(template_db)))
    if config.get('isolated'):
        dsn = RedactedDSN(
            f"postgresql://postgres:{config['admin_password']}@/{name}"
            f"?host={config['socket_dir']}")
    else:
        dsn = RedactedDSN(base + '/' + name)
    try:
        settings = Settings(
            mode='synthetic',
            database_url=_role_dsn(config, 'khtn_runtime', name),
            identity_database_url=_role_dsn(config, 'khtn_identity', name))
        app = create_app(settings)
        with TestClient(app, base_url=settings.public_origin, raise_server_exceptions=False) as client:
            yield client, app, dsn
    finally:
        with psycopg.connect(base, autocommit=True) as admin:
            admin.execute(sql.SQL('DROP DATABASE {} WITH (FORCE)').format(sql.Identifier(name)))


def login(client,subject='teacher-khtn'):
    client.headers['Origin']='http://127.0.0.1:8872'
    response=client.post('/api/v1/auth/demo',json={'subject':subject})
    assert response.status_code==200,response.text
    client.headers['X-CSRF-Token']=response.json()['csrf_token']
    return response
