"""Different disposable databases share cluster roles: serialize provisioning."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from threading import Barrier
from uuid import uuid4

import psycopg
from psycopg import sql

from scripts.migrate import migrate
from tests.integration.conftest import RedactedDSN


def test_parallel_database_migrations_share_role_lock():
    config = json.loads(Path('.local/database.json').read_text())
    base = f"postgresql://postgres:{config['admin_password']}@127.0.0.1:{config['port']}"
    names = ['khtn_test_' + uuid4().hex for _ in range(4)]
    start = Barrier(len(names))
    def run(name):
        start.wait()
        return migrate(RedactedDSN(base + '/' + name), config)
    try:
        with psycopg.connect(base + '/khtn', autocommit=True) as connection:
            for name in names:
                connection.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(name)))
        with ThreadPoolExecutor(max_workers=len(names)) as pool:
            results = list(pool.map(run, names))
        expected = sorted(p.name for p in Path('src/khtn/persistence/migrations').glob('*.sql'))
        assert all(result == expected for result in results)
    finally:
        with psycopg.connect(base + '/khtn', autocommit=True) as connection:
            for name in names:
                connection.execute(sql.SQL('DROP DATABASE IF EXISTS {} WITH (FORCE)').format(sql.Identifier(name)))
