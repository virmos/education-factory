#!/usr/bin/env python3
"""Run the E04 browser handoff against an isolated fresh synthetic seed.

The wrapper creates a uniquely named PostgreSQL database, migrates and seeds
the fictional fixture, imports the canonical result file through the runtime
API, serves the app on an ephemeral loopback port, and then delegates to the
browser rehearsal.  It always drops the temporary database and terminates the
temporary app.  No persistent workspace database or external service is
opened for mutation.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import os
import socket
import subprocess
import sys
import time
from urllib.request import urlopen
from uuid import uuid4

import psycopg
from fastapi.testclient import TestClient
from psycopg import sql

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from khtn.config import Settings
from khtn.main import create_app
from scripts.migrate import migrate
from scripts.rehearse_handoff_browser import rehearse
from scripts.seed_mvc import fixture_id, seed

ROOT = Path(__file__).resolve().parents[1]


def _dsn(config: dict, database: str, role: str = "postgres") -> str:
    key = {
        "postgres": "admin_password",
        "khtn_runtime": "runtime_password",
        "khtn_identity": "identity_password",
    }[role]
    return f"postgresql://{role}:{config[key]}@127.0.0.1:{config['port']}/{database}"


def _config() -> dict:
    path = ROOT / ".local" / "database.json"
    if not path.exists():
        raise RuntimeError("local database configuration is missing")
    return json.loads(path.read_text())


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


def _import_fixture(config: dict, database: str, origin: str) -> None:
    settings = Settings(
        mode="synthetic",
        database_url=_dsn(config, database, "khtn_runtime"),
        identity_database_url=_dsn(config, database, "khtn_identity"),
        public_origin=origin,
    )
    fixture = (ROOT / "demo/mvc-v1/results-valid.csv").read_text()
    with TestClient(create_app(settings), base_url=origin, raise_server_exceptions=False) as client:
        client.headers["Origin"] = origin
        logged = client.post("/api/v1/auth/demo", json={"subject": "teacher-khtn"})
        if logged.status_code != 200:
            raise RuntimeError(f"isolated synthetic login failed: HTTP {logged.status_code}")
        csrf = logged.json()["csrf_token"]
        headers = {"Origin": origin, "X-CSRF-Token": csrf, "Idempotency-Key": "handoff-isolated-import"}
        preview = client.post(
            "/api/v1/imports/results/previews",
            json={
                "attempt_id": str(fixture_id("attempt:class-8a1")),
                "filename": "results-valid.csv",
                "content": fixture,
            },
            headers=headers,
        )
        if preview.status_code != 200:
            raise RuntimeError(f"isolated fixture preview failed: HTTP {preview.status_code}")
        body = preview.json()
        committed = client.post(
            f"/api/v1/imports/results/previews/{body['id']}/commit",
            json={"expected_version": body["version"], "source_sha256": body["source_sha256"], "teacher_confirmed": True},
            headers={**headers, "Idempotency-Key": "handoff-isolated-import-commit"},
        )
        if committed.status_code != 200 or committed.json().get("created") != 164:
            raise RuntimeError(f"isolated fixture commit failed: HTTP {committed.status_code}")


@contextmanager
def isolated_runtime(config: dict, *, import_results: bool = True):
    database = f"khtn_handoff_browser_{uuid4().hex[:16]}"
    admin_dsn = _dsn(config, database)
    port = _free_port()
    origin = f"http://127.0.0.1:{port}"
    app_process = None
    with psycopg.connect(_dsn(config, "khtn"), autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(sql.Identifier(database)))
    try:
        migrate(admin_dsn, config)
        seed(admin_dsn)
        if import_results:
            _import_fixture(config, database, origin)
        app_code = (
            "from khtn.config import Settings; from khtn.main import create_app; "
            "import uvicorn; s=Settings(); uvicorn.run(create_app(s), host='127.0.0.1', "
            "port=int(s.public_origin.rsplit(':',1)[1]), proxy_headers=False, access_log=False)"
        )
        environment = os.environ.copy()
        environment.update(
            {
                "KHTN_MODE": "synthetic",
                "KHTN_DATABASE_URL": _dsn(config, database, "khtn_runtime"),
                "KHTN_IDENTITY_DATABASE_URL": _dsn(config, database, "khtn_identity"),
                "KHTN_PUBLIC_ORIGIN": origin,
                "KHTN_BUILD_VERSION": "development-unaccepted",
                "KHTN_CONFIG_VERSION": "development-unaccepted",
            }
        )
        app_process = subprocess.Popen(
            [sys.executable, "-c", app_code],
            cwd=ROOT,
            env=environment,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        for _ in range(60):
            try:
                with urlopen(f"{origin}/api/v1/health", timeout=1) as response:
                    if response.status == 200:
                        break
            except OSError:
                time.sleep(0.25)
        else:
            raise RuntimeError("isolated app did not become ready")
        yield origin, database
    finally:
        if app_process is not None:
            app_process.terminate()
            try:
                app_process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                app_process.kill()
                app_process.wait(timeout=5)
        with psycopg.connect(_dsn(config, "khtn"), autocommit=True) as admin:
            admin.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(database)))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", action="store_true", help="required safety flag for isolated synthetic runtime")
    parser.add_argument("--evidence-dir", type=Path, default=ROOT / "evidence/codex-mvc-20260905-implementation-01")
    args = parser.parse_args()
    if not args.local:
        parser.error("only --local is supported; shared and production runtimes are refused")
    try:
        config = _config()
        with isolated_runtime(config) as (origin, database):
            result = rehearse(origin, args.evidence_dir, config, database)
        result["isolated_seed"] = {"database_name": database, "dropped": True, "imported_rows": 164}
        output = args.evidence_dir.resolve() / "handoff-e04-rehearsal.json"
        output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    except (OSError, RuntimeError, subprocess.SubprocessError, psycopg.Error) as exc:
        print(json.dumps({"pass": False, "error_type": type(exc).__name__, "error": str(exc)}))
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("pass") else 1


if __name__ == "__main__":
    raise SystemExit(main())
