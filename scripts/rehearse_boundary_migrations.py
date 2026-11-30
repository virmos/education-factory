#!/usr/bin/env python3
"""Rehearse Feature 008 migrations and legacy-reader compatibility.

The rehearsal uses a disposable PostgreSQL database. It applies the schema up
to migration 036, applies the boundary migrations forward, and then runs
read-only checks that represent legacy readers and rollback invariants. There
is deliberately no down-migration: populated tables, audit history and DAG
guards must survive a rollback by disabling readers/imports while compatible
workers drain.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from uuid import uuid4

import psycopg
from psycopg import sql

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.migrate import migrate

ROOT = Path(__file__).resolve().parents[1]
BASELINE = "036_data_review_withdrawal.sql"
BOUNDARY_MIGRATIONS = (
    "037_boundary_graph_guard.sql",
    "038_boundary_publications.sql",
    "039_boundary_effective_validity.sql",
    "040_boundary_equations.sql",
    "041_boundary_concept_observations.sql",
    "042_boundary_content_lock.sql",
    "043_boundary_graph_commit_revision.sql",
    "044_boundary_taxonomy_versions.sql",
    "045_boundary_taxonomy_active_version.sql",
    "046_boundary_concept_scope.sql",
    "047_boundary_concept_scope_tenant.sql",
    "048_boundary_feature_activation.sql",
    "049_boundary_taxonomy_crosswalk.sql",
    "050_boundary_book_graph_imports.sql",
    "051_boundary_book_graph_validation.sql",
)
REQUIRED_TABLES = {
    "curriculum_graph_guards",
    "curriculum_graph_revisions",
    "assignment_attempts",
    "curriculum_equations",
    "criterion_concept_observations",
    "curriculum_concept_versions",
    "evaluation_projection_outbox",
    "durable_jobs",
    "export_manifests",
    "boundary_feature_activation",
    "curriculum_taxonomy_crosswalks",
    "curriculum_graph_imports",
    "curriculum_graph_import_edges",
}


def _config() -> dict:
    path = ROOT / ".local" / "database.json"
    if not path.exists():
        raise RuntimeError("local database configuration is missing")
    return json.loads(path.read_text(encoding="utf-8"))


def _dsn(config: dict, database: str) -> str:
    return f"postgresql://postgres:{config['admin_password']}@127.0.0.1:{config['port']}/{database}"


def _create_database(config: dict, database: str) -> None:
    with psycopg.connect(_dsn(config, "khtn"), autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(sql.Identifier(database)))


def _drop_database(config: dict, database: str) -> None:
    with psycopg.connect(_dsn(config, "khtn"), autocommit=True) as admin:
        admin.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(database)))


def rehearse(output: Path | None = None) -> dict[str, object]:
    config = _config()
    database = f"khtn_boundary_migration_{uuid4().hex[:16]}"
    dsn = _dsn(config, database)
    result: dict[str, object] = {
        "environment": "isolated-local-synthetic",
        "database": database,
        "temporary_database_dropped": False,
    }
    _create_database(config, database)
    try:
        baseline_applied = migrate(dsn, config, until=BASELINE)
        with psycopg.connect(dsn) as connection:
            before = [row[0] for row in connection.execute(
                "SELECT version FROM schema_migrations ORDER BY version").fetchall()]
        if before[-1] != BASELINE or any(item in before for item in BOUNDARY_MIGRATIONS):
            raise RuntimeError("baseline migration boundary was not isolated")

        forward_applied = migrate(dsn, config)
        with psycopg.connect(dsn) as connection:
            applied = [row[0] for row in connection.execute(
                "SELECT version FROM schema_migrations ORDER BY version").fetchall()]
            tables = {
                row[0] for row in connection.execute(
                    "SELECT table_name FROM information_schema.tables WHERE table_schema='public'"
                ).fetchall()
            }
            missing = sorted(REQUIRED_TABLES - tables)
            if missing:
                raise RuntimeError(f"boundary tables missing after forward migration: {missing}")

            # Legacy readers still see the original tables and columns. This is
            # the compatibility side of rollback; no populated boundary table
            # is dropped or rewritten.
            connection.execute("SELECT count(*) FROM curriculum_prerequisites").fetchone()
            connection.execute("SELECT id,question_ids FROM assignments LIMIT 1").fetchall()
            connection.execute("SELECT id,answer_text FROM student_submissions LIMIT 1").fetchall()
            connection.execute("SELECT count(*) FROM audit_events").fetchone()

            trigger_names = {
                row[0] for row in connection.execute(
                    "SELECT tgname FROM pg_trigger WHERE NOT tgisinternal"
                ).fetchall()
            }
            required_triggers = {
                "boundary_graph_isolation",
                "boundary_graph_cycle",
                "boundary_graph_revision_insert",
                "boundary_graph_revision_update",
                "boundary_graph_revision_delete",
            }
            if not required_triggers <= trigger_names:
                raise RuntimeError("rollback would lose a graph guard trigger")

        expected = [item for item in BOUNDARY_MIGRATIONS if item not in before]
        if forward_applied != expected:
            raise RuntimeError("forward migration list differs from the boundary migration set")
        result.update({
            "baseline_migrations": baseline_applied,
            "forward_migrations": forward_applied,
            "legacy_readers_compatible": True,
            "pending_worker_schema_preserved": True,
            "open_attempt_schema_preserved": True,
            "corrected_export_schema_preserved": True,
            "graph_guards_preserved": True,
            "rollback_mode": "DISABLE_READERS_AND_PAUSE_IMPORTS_NO_DOWN_MIGRATION",
            "pass": True,
        })
    finally:
        _drop_database(config, database)
        result["temporary_database_dropped"] = True
    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", action="store_true", help="required safety flag for local synthetic PostgreSQL")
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
