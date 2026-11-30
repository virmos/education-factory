#!/usr/bin/env python3
"""Rehearse a worker-process interruption and recovery in disposable PostgreSQL.

A queued synthetic export is claimed by a first runtime and that runtime is
closed before publication. The lease is expired, a fresh application/worker is
started, and the job is published once. The old lease is then fenced. The
persistent development database is never opened for writes; the temporary
fixture database is dropped in ``finally``.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from uuid import UUID, uuid4

import psycopg
from fastapi.testclient import TestClient
from psycopg import sql

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from khtn.config import Settings
from khtn.domain.errors import DomainError
from khtn.main import create_app
from khtn.persistence import jobs
from khtn.worker import run_once, worker_actor
from scripts.migrate import migrate
from scripts.seed_mvc import fixture_id

ROOT = Path(__file__).resolve().parents[1]
TENANT = fixture_id("school-demo")
CLASS_ID = fixture_id("class-8a1")


def _config() -> dict:
    path = ROOT / ".local" / "database.json"
    if not path.exists():
        raise RuntimeError("local database configuration is missing")
    return json.loads(path.read_text())


def _dsn(config: dict, database: str, role: str = "postgres") -> str:
    key = {"postgres": "admin_password", "khtn_runtime": "runtime_password", "khtn_identity": "identity_password"}[role]
    return f"postgresql://{role}:{config[key]}@127.0.0.1:{config['port']}/{database}"


def _post(client: TestClient, path: str, body: dict):
    return client.post("/api/v1" + path, json=body, headers={"Idempotency-Key": str(uuid4())})


def _login(client: TestClient) -> None:
    client.headers["Origin"] = "http://127.0.0.1:8872"
    response = client.post("/api/v1/auth/demo", json={"subject": "teacher-khtn"})
    if response.status_code != 200:
        raise RuntimeError(f"synthetic login failed: HTTP {response.status_code}")
    client.headers["X-CSRF-Token"] = response.json()["csrf_token"]


def _queue_export(client: TestClient) -> str:
    student = fixture_id("stu-001")
    evidence = _post(client, "/evidence", {"student_id": str(student), "class_id": str(CLASS_ID), "content_id": "mvc-content-draft-v1", "text": "Đổi đơn vị trong bài kiểm tra.", "observed_at": "2026-09-03T02:00:00Z"}).json()
    assertion = {"concept_id": "volume", "direction": "DIFFICULTY", "assertion_code": "not_demonstrated", "task_family": "volume-basic", "rubric_version": "volume-v1", "conditions": "independent-no-aid", "teacher_confirmed": True}
    _post(client, f"/evidence/{evidence['id']}/approve", {"expected_version": 1, "assertions": [assertion]})
    batch = _post(client, "/comments/batches", {"class_id": str(CLASS_ID), "student_ids": [str(student)], "period_start": "2026-09-01", "period_end": "2026-09-30"})
    if batch.status_code != 200:
        raise RuntimeError(f"comment draft failed: HTTP {batch.status_code}")
    comment = batch.json()["items"][0]
    ready = _post(client, f"/comments/{comment['id']}/approve", {"expected_version": comment["version"], "rendered_hash": comment["rendered_hash"]})
    if ready.status_code != 200:
        raise RuntimeError(f"comment approval failed: HTTP {ready.status_code}")
    export = _post(client, "/exports", {"class_id": str(CLASS_ID), "period_start": "2026-09-01", "period_end": "2026-09-30", "selections": [{"comment_id": comment["id"], "revision_id": ready.json()["revision_id"]}]})
    if export.status_code != 202:
        raise RuntimeError(f"export queue failed: HTTP {export.status_code}")
    return export.json()["id"]


def _job_state(dsn: str, job_id: str) -> dict[str, object]:
    with psycopg.connect(dsn) as connection:
        row = connection.execute("SELECT state,attempts,error_code FROM durable_jobs WHERE id=%s", (UUID(job_id),)).fetchone()
        manifest = int(connection.execute("SELECT count(*) FROM export_manifests WHERE id=%s", (UUID(job_id),)).fetchone()[0])
    return {"state": row[0], "attempts": int(row[1]), "error_code": row[2], "manifests": manifest}


def rehearse(output: Path | None = None) -> dict[str, object]:
    config = _config()
    database = f"khtn_restart_{uuid4().hex[:16]}"
    dsn = _dsn(config, database)
    result: dict[str, object] = {"environment": "isolated-local-synthetic", "database": database, "temporary_database_dropped": False}
    with psycopg.connect(_dsn(config, "khtn"), autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(sql.Identifier(database)))
    first_app = None
    try:
        migrate(dsn, config)
        from scripts.seed_mvc import seed
        seed(dsn)
        settings = Settings(mode="synthetic", database_url=_dsn(config, database, "khtn_runtime"), identity_database_url=_dsn(config, database, "khtn_identity"))
        with TestClient(create_app(settings), base_url=settings.public_origin, raise_server_exceptions=False) as client:
            first_app = client.app
            _login(client)
            job_id = _queue_export(client)
            with first_app.state.db.transaction(worker_actor(TENANT)) as connection:
                claimed = jobs.claim(connection, TENANT)
            if not claimed or str(claimed["id"]) != job_id or claimed["state"] != "RUNNING":
                raise RuntimeError("first worker did not claim the queued export")
            before_crash = _job_state(dsn, job_id)
            result["before_crash"] = before_crash
            # Simulate process loss between the prepare/claim phase and the
            # publication phase; no finish call is made by the crashed worker.
            first_app.state.db.close()
        with psycopg.connect(dsn) as connection:
            connection.execute("UPDATE durable_jobs SET lease_until=now()-interval '1 second' WHERE id=%s", (UUID(job_id),))
        restart_app = create_app(settings)
        with TestClient(restart_app, base_url=settings.public_origin, raise_server_exceptions=False):
            recovered = run_once(restart_app.state.db, settings, TENANT)
            if not recovered or recovered.get("state") != "READY":
                raise RuntimeError(f"fresh worker did not recover export: {recovered}")
            result["after_restart"] = _job_state(dsn, job_id)
            try:
                with restart_app.state.db.transaction(worker_actor(TENANT)) as connection:
                    jobs.finish(connection, claimed, "READY", result_id=UUID(job_id))
            except DomainError as exc:
                result["old_lease_fenced"] = exc.code == "LEASE_LOST"
                result["old_lease_error"] = exc.code
            else:
                result["old_lease_fenced"] = False
            result["final"] = _job_state(dsn, job_id)
        result["pass"] = bool(result.get("before_crash", {}).get("state") == "RUNNING" and result.get("after_restart", {}).get("state") == "READY" and result.get("after_restart", {}).get("manifests") == 1 and result.get("final", {}).get("manifests") == 1 and result.get("old_lease_fenced") is True)
    finally:
        with psycopg.connect(_dsn(config, "khtn"), autocommit=True) as admin:
            admin.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(database)))
        result["temporary_database_dropped"] = True
    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", action="store_true", help="required safety flag for local synthetic runtime")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if not args.local:
        parser.error("only --local is supported; shared and production runtimes are refused")
    try:
        result = rehearse(args.output)
    except (OSError, RuntimeError, psycopg.Error) as exc:
        print(json.dumps({"pass": False, "error_type": type(exc).__name__, "error": str(exc)}))
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("pass") else 1


if __name__ == "__main__":
    raise SystemExit(main())
