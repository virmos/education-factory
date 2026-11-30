#!/usr/bin/env python3
"""Rehearse a local PostgreSQL restore and a read through the runtime boundary.

The source database is the explicitly isolated synthetic development database.
The destination is a uniquely named temporary database that is dropped in a
``finally`` block.  This command never resets, deletes, or writes to the
source database and never prints credentials or learner content.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from uuid import uuid4

import psycopg
from psycopg import sql
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from khtn.config import Settings
from khtn.main import create_app
from scripts.migrate import migrate
from scripts.seed_mvc import fixture_id


ROOT = Path(__file__).resolve().parents[1]
CONTAINER = "education-mvc-postgres-dev"
TABLES = (
    "tenants",
    "users",
    "classes",
    "students",
    "enrollments",
    "assessment_attempts",
    "content_snapshots",
)


def _local_config() -> dict:
    path = ROOT / ".local" / "database.json"
    if not path.exists():
        raise SystemExit("Local database configuration is missing; run scripts/dev_database.py first")
    return json.loads(path.read_text())


def _admin_dsn(config: dict, database: str = "khtn") -> str:
    return f"postgresql://postgres:{config['admin_password']}@127.0.0.1:{config['port']}/{database}"


def _runtime_dsn(config: dict, role: str, database: str) -> str:
    password_key = "runtime_password" if role == "khtn_runtime" else "identity_password"
    return f"postgresql://{role}:{config[password_key]}@127.0.0.1:{config['port']}/{database}"


def _counts(dsn: str) -> dict[str, int]:
    with psycopg.connect(dsn) as connection:
        return {
            table: int(connection.execute(
                sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier(table))).fetchone()[0])
            for table in TABLES
        }


def _schema_summary(dsn: str) -> dict[str, object]:
    with psycopg.connect(dsn) as connection:
        rows = connection.execute(
            "SELECT version, sha256 FROM schema_migrations ORDER BY version"
        ).fetchall()
        return {
            "migration_count": len(rows),
            "migration_versions": [row[0] for row in rows],
            "migration_hashes": {row[0]: row[1] for row in rows},
        }


def _run(argv: list[str], label: str, *, stdin=None, stdout=None) -> None:
    result = subprocess.run(argv, cwd=ROOT, stdin=stdin,
                            stdout=subprocess.PIPE if stdout is None else stdout,
                            stderr=subprocess.PIPE, timeout=600)
    if result.returncode:
        # Do not copy pg_dump/restore output into evidence: it can include
        # object names and environment details that are not useful here.
        raise RuntimeError(f"{label} failed with exit code {result.returncode}")


def _create_database(config: dict, database: str) -> None:
    with psycopg.connect(_admin_dsn(config), autocommit=True) as admin:
        admin.execute(f'CREATE DATABASE "{database}" TEMPLATE template0')


def _drop_database(config: dict, database: str) -> None:
    with psycopg.connect(_admin_dsn(config), autocommit=True) as admin:
        admin.execute(f'DROP DATABASE IF EXISTS "{database}" WITH (FORCE)')


def _restore_dump(config: dict, database: str, dump_path: Path) -> None:
    with dump_path.open("rb") as dump:
        _run(["docker", "exec", "-i", CONTAINER, "pg_restore", "--exit-on-error", "--no-owner",
              "--no-acl", "-U", "postgres", "--dbname", database], "pg_restore", stdin=dump)


def rehearse(output: Path | None = None) -> dict[str, object]:
    config = _local_config()
    source_database = "khtn"
    source_dsn = _admin_dsn(config, source_database)

    # A source connection proves that the command is pointed at the expected
    # local database before any external process is started.
    with psycopg.connect(source_dsn) as connection:
        synthetic = int(
            connection.execute("SELECT count(*) FROM tenants WHERE synthetic IS TRUE").fetchone()[0]
        )
        if synthetic < 2:
            raise RuntimeError("Recovery rehearsal requires the isolated synthetic tenants")

    source_counts = _counts(source_dsn)
    source_schema = _schema_summary(source_dsn)
    target_database = f"khtn_recovery_{uuid4().hex[:16]}"
    target_dsn = _admin_dsn(config, target_database)
    probe = subprocess.run(["docker", "inspect", CONTAINER], capture_output=True, timeout=30)
    if probe.returncode:
        raise RuntimeError("isolated PostgreSQL container is unavailable")
    container = json.loads(probe.stdout)[0]
    if container.get("Config", {}).get("Labels", {}).get("khtn.purpose") != "isolated-synthetic-development":
        raise RuntimeError("refusing a PostgreSQL container without the isolated synthetic label")

    with tempfile.TemporaryDirectory(prefix="khtn-recovery-") as temporary:
        dump_path = Path(temporary) / "source.dump"
        try:
            with dump_path.open("wb") as dump:
                _run(["docker", "exec", CONTAINER, "pg_dump", "--format=custom", "--no-owner", "--no-acl",
                      "-U", "postgres", "-d", source_database], "pg_dump", stdout=dump)
            _create_database(config, target_database)
            _restore_dump(config, target_database, dump_path)

            # Re-run the checksummed migration operation against the restored
            # destination.  A changed or missing migration fails closed here.
            migration_after_restore = migrate(target_dsn, config)
            target_counts = _counts(target_dsn)
            target_schema = _schema_summary(target_dsn)
            if source_counts != target_counts:
                raise RuntimeError("Restored business counts differ from the source snapshot")
            if source_schema != target_schema:
                raise RuntimeError("Restored migration manifest differs from the source snapshot")
            source_counts_after = _counts(source_dsn)
            source_schema_after = _schema_summary(source_dsn)
            if source_counts_after != source_counts or source_schema_after != source_schema:
                raise RuntimeError("Source database changed during the restore rehearsal")

            # Exercise the same non-owner runtime and identity roles used by the
            # application, including a fresh synthetic session and scoped read.
            settings = Settings(
                mode="synthetic",
                database_url=_runtime_dsn(config, "khtn_runtime", target_database),
                identity_database_url=_runtime_dsn(config, "khtn_identity", target_database),
            )
            restart_roster_counts = []
            for _ in range(2):
                with TestClient(create_app(settings), base_url=settings.public_origin) as client:
                    client.headers["Origin"] = settings.public_origin
                    login = client.post("/api/v1/auth/demo", json={"subject": "teacher-khtn"})
                    if login.status_code != 200:
                        raise RuntimeError("Restored runtime could not create a synthetic session")
                    client.headers["X-CSRF-Token"] = login.json()["csrf_token"]
                    roster = client.get(f"/api/v1/classes/{fixture_id('class-8a1')}/students")
                    if roster.status_code != 200:
                        raise RuntimeError("Restored runtime could not read the scoped class roster")
                    roster_count = len(roster.json().get("items", []))
                    if roster_count <= 0:
                        raise RuntimeError("Restored runtime returned an empty scoped class roster")
                    restart_roster_counts.append(roster_count)
            if restart_roster_counts[0] != restart_roster_counts[1]:
                raise RuntimeError("Runtime restart changed the restored scoped roster")

            # A truncated custom dump must fail closed.  Restore it only into a
            # second temporary database and drop that database immediately.
            corrupt_database = f"khtn_recovery_bad_{uuid4().hex[:16]}"
            corrupt_path = Path(temporary) / "corrupt.dump"
            raw_dump = dump_path.read_bytes()
            corrupt_path.write_bytes(raw_dump[:-16])
            _create_database(config, corrupt_database)
            try:
                with corrupt_path.open("rb") as corrupt:
                    failed = subprocess.run(
                        ["docker", "exec", "-i", CONTAINER, "pg_restore", "--exit-on-error", "--no-owner",
                         "--no-acl", "-U", "postgres", "--dbname", corrupt_database],
                        cwd=ROOT, stdin=corrupt, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=600,
                    )
                if failed.returncode == 0:
                    raise RuntimeError("Corrupt dump was accepted")
            finally:
                _drop_database(config, corrupt_database)

            result: dict[str, object] = {
                "source": "isolated-local-synthetic",
                "destination": target_database,
                "dump_format": "custom",
                "source_counts": source_counts,
                "source_counts_after": source_counts_after,
                "restored_counts": target_counts,
                "source_schema": source_schema,
                "source_schema_after": source_schema_after,
                "restored_schema": target_schema,
                "migrations_after_restore": migration_after_restore,
                "runtime_restart_roster_counts": restart_roster_counts,
                "corrupt_dump_rejected": True,
                "source_untouched": True,
                "temporary_destination_dropped": False,
            }
        finally:
            _drop_database(config, target_database)
            if "result" in locals():
                result["temporary_destination_dropped"] = True

    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", action="store_true", help="Use the isolated .local PostgreSQL database")
    parser.add_argument("--output", type=Path, help="Optional JSON evidence path")
    args = parser.parse_args()
    if not args.local:
        parser.error("only --local is supported; shared or production databases are refused")
    try:
        print(json.dumps(rehearse(args.output), ensure_ascii=False, indent=2))
    except (OSError, RuntimeError, psycopg.Error) as exc:
        print(json.dumps({"recovery_rehearsal": "FAILED", "error_type": type(exc).__name__,
                          "error": str(exc)}))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
