from __future__ import annotations

import contextlib
from collections.abc import Callable
from uuid import UUID

import psycopg
from psycopg.rows import dict_row

from khtn.domain.errors import DomainError
from khtn.domain.scope import Principal
from khtn.persistence import jobs
from scripts.seed_mvc import fixture_id
from tests.integration import conftest
from tests.integration._assessment import TENANT

CLASS_ID = fixture_id("class-8a1")


@contextlib.contextmanager
def _pg():
    generator = conftest.pg_app.__wrapped__()
    value = next(generator)
    try:
        yield value
    finally:
        with contextlib.suppress(StopIteration):
            next(generator)


def _fetch(dsn, sql, params=()):
    with psycopg.connect(dsn, row_factory=dict_row) as connection:
        return connection.execute(sql, params).fetchone()


def _worker():
    return Principal(TENANT, UUID(int=0), UUID(int=0), "", "", "worker")


def _teacher(dsn):
    user_id = _fetch(dsn, "SELECT id FROM users WHERE tenant_id=%s AND role='teacher' LIMIT 1", (TENANT,))["id"]
    return Principal(TENANT, user_id, UUID(int=0), "", "", "teacher")


def _enqueue(app, dsn, payload=None):
    actor = _teacher(dsn)
    with app.state.db.transaction(actor) as connection:
        job = jobs.enqueue(connection, actor, CLASS_ID, "EXPORT", payload or {})
    return UUID(job["id"])


def _state(dsn, job_id):
    return _fetch(dsn, "SELECT state,attempts FROM durable_jobs WHERE id=%s", (job_id,))


def _reject(operation, code, status=409):
    try:
        operation()
    except DomainError as error:
        assert error.code == code, (error.code, code)
        assert error.status == status, (error.status, status)
        return
    raise AssertionError(f"expected {code}")


def _commit_publish_gap():
    with _pg() as (client, app, dsn):
        worker = _worker()
        with app.state.db.transaction(worker) as connection:
            assert jobs.claim(connection, TENANT) is None

        job_id = _enqueue(app, dsn)
        committed = _state(dsn, job_id)
        assert committed["state"] == "QUEUED" and committed["attempts"] == 0

        with app.state.db.transaction(worker) as connection:
            claimed = jobs.claim(connection, TENANT)
        assert claimed is not None and claimed["id"] == job_id and claimed["state"] == "RUNNING"
        with app.state.db.transaction(worker) as connection:
            jobs.finish(connection, claimed, "READY", result_id=job_id)
        assert _state(dsn, job_id)["state"] == "READY"


def _kill_after_commit():
    with _pg() as (client, app, dsn):
        worker = _worker()
        job_id = _enqueue(app, dsn)
        with app.state.db.transaction(worker) as connection:
            claimed = jobs.claim(connection, TENANT)
        with app.state.db.transaction(worker) as connection:
            jobs.finish(connection, claimed, "READY", result_id=job_id)

        with app.state.db.transaction(worker) as connection:
            assert jobs.claim(connection, TENANT) is None
        committed = _state(dsn, job_id)
        assert committed["state"] == "READY" and committed["attempts"] == 1

        control = _enqueue(app, dsn)
        with app.state.db.transaction(worker) as connection:
            second = jobs.claim(connection, TENANT)
        assert second is not None and second["id"] == control
        with app.state.db.transaction(worker) as connection:
            jobs.finish(connection, second, "READY", result_id=control)
        assert _state(dsn, control)["state"] == "READY"


def _lease_lost():
    with _pg() as (client, app, dsn):
        worker = _worker()
        job_id = _enqueue(app, dsn)
        with app.state.db.transaction(worker) as connection:
            old = jobs.claim(connection, TENANT)
        with psycopg.connect(dsn) as connection:
            connection.execute("UPDATE durable_jobs SET lease_until=now()-interval '1 second' WHERE id=%s",
                               (job_id,))
        with app.state.db.transaction(worker) as connection:
            new = jobs.claim(connection, TENANT)
        assert new is not None and new["attempts"] == 2
        assert new["lease_token"] != old["lease_token"]

        def stale_publish():
            with app.state.db.transaction(worker) as connection:
                jobs.finish(connection, old, "READY", result_id=job_id)

        _reject(stale_publish, "LEASE_LOST")
        assert _state(dsn, job_id)["state"] == "RUNNING"

        with app.state.db.transaction(worker) as connection:
            jobs.finish(connection, new, "READY", result_id=job_id)
        assert _state(dsn, job_id)["state"] == "READY"


def _cancel():
    with _pg() as (client, app, dsn):
        worker = _worker()
        queued = _enqueue(app, dsn)
        with app.state.db.transaction(worker) as connection:
            cancelled = jobs.cancel(connection, TENANT, queued)
        assert cancelled["state"] == "CANCELLED"
        with app.state.db.transaction(worker) as connection:
            assert jobs.claim(connection, TENANT) is None

        def recancel():
            with app.state.db.transaction(worker) as connection:
                jobs.cancel(connection, TENANT, queued)

        _reject(recancel, "JOB_STATE")

        running = _enqueue(app, dsn)
        with app.state.db.transaction(worker) as connection:
            claimed = jobs.claim(connection, TENANT)
        with app.state.db.transaction(worker) as connection:
            jobs.cancel(connection, TENANT, running)

        def late_publish():
            with app.state.db.transaction(worker) as connection:
                jobs.finish(connection, claimed, "READY", result_id=running)

        _reject(late_publish, "LEASE_LOST")
        assert _state(dsn, running)["state"] == "CANCELLED"

        control = _enqueue(app, dsn)
        with app.state.db.transaction(worker) as connection:
            healthy = jobs.claim(connection, TENANT)
        assert healthy is not None and healthy["id"] == control
        with app.state.db.transaction(worker) as connection:
            jobs.finish(connection, healthy, "READY", result_id=control)
        assert _state(dsn, control)["state"] == "READY"


def _retry_exhaustion():
    with _pg() as (client, app, dsn):
        worker = _worker()
        job_id = _enqueue(app, dsn)
        for _ in range(5):
            with app.state.db.transaction(worker) as connection:
                claimed = jobs.claim(connection, TENANT)
            assert claimed is not None and claimed["id"] == job_id
            with app.state.db.transaction(worker) as connection:
                jobs.finish(connection, claimed, "RETRY", error_code="SYNTHETIC_RETRY")
            with psycopg.connect(dsn) as connection:
                connection.execute("UPDATE durable_jobs SET available_at=now() WHERE id=%s", (job_id,))

        with app.state.db.transaction(worker) as connection:
            assert jobs.claim(connection, TENANT) is None
        exhausted = _state(dsn, job_id)
        assert exhausted["state"] == "FAILED" and exhausted["attempts"] == 5

        control = _enqueue(app, dsn)
        with app.state.db.transaction(worker) as connection:
            healthy = jobs.claim(connection, TENANT)
        assert healthy is not None and healthy["id"] == control
        with app.state.db.transaction(worker) as connection:
            jobs.finish(connection, healthy, "READY", result_id=control)
        assert _state(dsn, control)["state"] == "READY"


def _restore():
    with _pg() as (client, app, dsn):
        worker = _worker()
        job_id = _enqueue(app, dsn)

        def restore_active():
            with app.state.db.transaction(worker) as connection:
                jobs.restore(connection, TENANT, job_id)

        _reject(restore_active, "JOB_STATE")

        with app.state.db.transaction(worker) as connection:
            jobs.cancel(connection, TENANT, job_id)
        with app.state.db.transaction(worker) as connection:
            restored = jobs.restore(connection, TENANT, job_id)
        assert restored["state"] == "QUEUED" and restored["attempts"] == 0

        with app.state.db.transaction(worker) as connection:
            claimed = jobs.claim(connection, TENANT)
        assert claimed is not None and claimed["id"] == job_id
        with app.state.db.transaction(worker) as connection:
            jobs.finish(connection, claimed, "READY", result_id=job_id)

        def restore_terminal():
            with app.state.db.transaction(worker) as connection:
                jobs.restore(connection, TENANT, job_id)

        _reject(restore_terminal, "JOB_STATE")

        control = _enqueue(app, dsn)
        with app.state.db.transaction(worker) as connection:
            jobs.cancel(connection, TENANT, control)
        with app.state.db.transaction(worker) as connection:
            jobs.restore(connection, TENANT, control)
        with app.state.db.transaction(worker) as connection:
            healthy = jobs.claim(connection, TENANT)
        assert healthy is not None and healthy["id"] == control
        with app.state.db.transaction(worker) as connection:
            jobs.finish(connection, healthy, "READY", result_id=control)
        assert _state(dsn, control)["state"] == "READY"


CASES: dict[str, Callable[[], None]] = {
    "commit_publish_gap": _commit_publish_gap,
    "kill_after_commit": _kill_after_commit,
    "lease_lost": _lease_lost,
    "cancel": _cancel,
    "retry_exhaustion": _retry_exhaustion,
    "restore": _restore,
}
