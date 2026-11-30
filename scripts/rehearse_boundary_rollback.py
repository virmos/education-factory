#!/usr/bin/env python3
"""Exercise tenant rollback with a real open attempt and graph guard.

The command creates a disposable, fully migrated synthetic database, publishes
one assignment through the application, opens a learner attempt, then invokes
the maintenance rollback. It verifies that diagnosis/imports are disabled,
the open attempt and graph guard remain, and the rollback is audited.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from urllib.parse import urlparse
from uuid import uuid4

import psycopg
from fastapi.testclient import TestClient
from psycopg import sql

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from khtn.config import Settings
from khtn.main import create_app
from scripts.boundary_activation import activate
from scripts.migrate import migrate
from scripts.seed_mvc import fixture_id, seed
from tests.integration._assessment import create_assignment, create_question, question_body

TENANT = fixture_id("school-demo")
STUDENT = fixture_id("stu-001")
CLASS_ID = fixture_id("class-8a1")


def _config() -> dict:
    path = ROOT / ".local" / "database.json"
    if not path.exists():
        raise RuntimeError("local database configuration is missing")
    return json.loads(path.read_text(encoding="utf-8"))


def _dsn(config: dict, database: str, role: str = "postgres") -> str:
    key = {"postgres": "admin_password", "khtn_runtime": "runtime_password",
           "khtn_identity": "identity_password"}[role]
    return f"postgresql://{role}:{config[key]}@127.0.0.1:{config['port']}/{database}"


def _login(client: TestClient, subject: str) -> None:
    client.headers["Origin"] = "http://127.0.0.1:8872"
    response = client.post("/api/v1/auth/demo", json={"subject": subject})
    if response.status_code != 200:
        raise RuntimeError(f"synthetic login failed: HTTP {response.status_code}")
    client.headers["X-CSRF-Token"] = response.json()["csrf_token"]


def rehearse(output: Path | None = None) -> dict[str, object]:
    config = _config()
    database = f"khtn_boundary_rollback_{uuid4().hex[:16]}"
    dsn = _dsn(config, database)
    result: dict[str, object] = {
        "environment": "isolated-local-synthetic",
        "database": database,
        "temporary_database_dropped": False,
    }
    with psycopg.connect(_dsn(config, "khtn"), autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(sql.Identifier(database)))
    try:
        migrate(dsn, config)
        seed(dsn)
        settings = Settings(mode="synthetic", database_url=_dsn(config, database, "khtn_runtime"),
                            identity_database_url=_dsn(config, database, "khtn_identity"))
        with TestClient(create_app(settings), base_url=settings.public_origin,
                        raise_server_exceptions=False) as client:
            _login(client, "teacher-khtn")
            question = create_question(client, question_body(), key="rollback-question")
            assignment = create_assignment(client, question["id"], key="rollback-assignment")
            assignment_id = assignment["id"]
            _login(client, "student-stu-001")
            opened = client.get(f"/api/v1/student/assignments/{assignment_id}")
            if opened.status_code != 200:
                raise RuntimeError(f"open attempt failed: HTTP {opened.status_code}")

        with psycopg.connect(dsn) as connection:
            before = connection.execute(
                "SELECT count(*) FROM assignment_attempts WHERE tenant_id=%s AND assignment_id=%s",
                (TENANT, assignment_id),
            ).fetchone()[0]
            guard_before = connection.execute(
                "SELECT revision,state FROM curriculum_graph_guards WHERE tenant_id=%s", (TENANT,)
            ).fetchone()
            crosswalk_before = connection.execute(
                "SELECT count(*) FROM curriculum_taxonomy_crosswalks WHERE tenant_id=%s", (TENANT,)
            ).fetchone()[0]
            audit_before = connection.execute(
                "SELECT count(*) FROM audit_events WHERE tenant_id=%s AND action='BOUNDARY_ROLLBACK'",
                (TENANT,),
            ).fetchone()[0]
        if before != 1 or guard_before is None:
            raise RuntimeError("rollback fixture did not contain an open attempt and graph guard")

        rollback = activate(database, TENANT, action="rollback")
        with psycopg.connect(dsn) as connection:
            after = connection.execute(
                "SELECT count(*) FROM assignment_attempts WHERE tenant_id=%s AND assignment_id=%s",
                (TENANT, assignment_id),
            ).fetchone()[0]
            guard_after = connection.execute(
                "SELECT revision,state FROM curriculum_graph_guards WHERE tenant_id=%s", (TENANT,)
            ).fetchone()
            crosswalk_after = connection.execute(
                "SELECT count(*) FROM curriculum_taxonomy_crosswalks WHERE tenant_id=%s", (TENANT,)
            ).fetchone()[0]
            audit_after = connection.execute(
                "SELECT count(*) FROM audit_events WHERE tenant_id=%s AND action='BOUNDARY_ROLLBACK'",
                (TENANT,),
            ).fetchone()[0]
        result.update({
            "rollback": rollback,
            "open_attempt_preserved": after == before == 1,
            "graph_guard_preserved": tuple(guard_after) == tuple(guard_before),
            "taxonomy_crosswalk_preserved": crosswalk_after == crosswalk_before and crosswalk_after > 0,
            "audit_preserved": audit_after == audit_before + 1,
        })
        with TestClient(create_app(settings), base_url=settings.public_origin,
                        raise_server_exceptions=False) as client:
            _login(client, "teacher-khtn")
            denied_graph = client.put("/api/v1/curriculum-graph", json={
                "expected_revision": int(guard_before[0]), "edges": [],
                "source_ref": {"fixture": "rollback-rehearsal"},
            }, headers={"Idempotency-Key": "rollback-graph"})
            result["graph_imports_disabled"] = denied_graph.status_code == 503
            _login(client, "student-stu-001")
            denied_diagnosis = client.get(f"/api/v1/analytics/student/{STUDENT}/learning-path")
            result["diagnostics_disabled"] = denied_diagnosis.status_code == 503
        result["pass"] = all(result.get(key) is True for key in (
            "open_attempt_preserved", "graph_guard_preserved", "taxonomy_crosswalk_preserved", "audit_preserved",
            "graph_imports_disabled", "diagnostics_disabled"))
    finally:
        with psycopg.connect(_dsn(config, "khtn"), autocommit=True) as admin:
            admin.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(database)))
        result["temporary_database_dropped"] = True
    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", action="store_true", help="required safety flag")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if not args.local:
        parser.error("only --local is supported; shared and production runtimes are refused")
    try:
        result = rehearse(args.output)
    except (OSError, RuntimeError, psycopg.Error) as exc:
        print(json.dumps({"pass": False, "error_type": type(exc).__name__, "error": str(exc)}))
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
    return 0 if result.get("pass") else 1


if __name__ == "__main__":
    raise SystemExit(main())
