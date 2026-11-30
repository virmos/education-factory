from __future__ import annotations

from contextlib import contextmanager
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool


class Database:
    def __init__(self, settings):
        self.pool = ConnectionPool(settings.database_url.get_secret_value(), min_size=1, max_size=6,
                                   kwargs={"row_factory": dict_row}, open=False, timeout=5)
        self.identity_pool = ConnectionPool(settings.identity_database_url.get_secret_value(), min_size=1,
                                            max_size=3, kwargs={"row_factory": dict_row}, open=False, timeout=5)

    def open(self):
        self.pool.open(wait=True)
        self.identity_pool.open(wait=True)
        with self.pool.connection() as c:
            row = c.execute("SELECT rolsuper,rolbypassrls FROM pg_roles WHERE rolname=current_user").fetchone()
            if row["rolsuper"] or row["rolbypassrls"]:
                raise RuntimeError("Runtime role must not be superuser/BYPASSRLS")
            if c.execute("SELECT 1 FROM pg_tables WHERE schemaname='public' AND tableowner=current_user").fetchone():
                raise RuntimeError("Runtime role must not own tables")

    def close(self):
        self.pool.close()
        self.identity_pool.close()

    @contextmanager
    def transaction(self, principal):
        with self.pool.connection() as c, c.transaction():
            c.execute("SELECT set_config('app.tenant_id',%s,true)", (str(principal.tenant_id),))
            c.execute("SELECT set_config('app.actor_id',%s,true)", (str(principal.user_id),))
            c.execute("SET LOCAL statement_timeout='5s'")
            c.execute("SET LOCAL lock_timeout='2s'")
            yield c
