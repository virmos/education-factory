#!/usr/bin/env python3
"""Run the complete synthetic result-import contract in a disposable database.

This rehearsal exercises the runtime API and PostgreSQL transaction boundary for
E01. It never opens or mutates the persistent development database: a uniquely
named temporary database is migrated, seeded, queried, and dropped in finally.
The output records statuses, error codes, counts, and hashes only; it omits
source rows, session values, credentials, and learner text.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
from uuid import uuid4

import psycopg
from fastapi.testclient import TestClient
from psycopg import sql

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from khtn.config import Settings
from khtn.main import create_app
from scripts.migrate import migrate
from scripts.seed_mvc import fixture_id, seed

ROOT = Path(__file__).resolve().parents[1]
RESULT_TABLES = ("result_keys", "result_revisions", "evidence_events")


def _config() -> dict:
    path = ROOT / ".local" / "database.json"
    if not path.exists():
        raise RuntimeError("local database configuration is missing")
    return json.loads(path.read_text())


def _dsn(config: dict, database: str, role: str = "postgres") -> str:
    key = {"postgres": "admin_password", "khtn_runtime": "runtime_password", "khtn_identity": "identity_password"}[role]
    return f"postgresql://{role}:{config[key]}@127.0.0.1:{config['port']}/{database}"


def _counts(dsn: str) -> dict[str, int]:
    with psycopg.connect(dsn) as connection:
        return {table: int(connection.execute(
            sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier(table))).fetchone()[0])
            for table in RESULT_TABLES}


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _login(client: TestClient) -> None:
    client.headers["Origin"] = "http://127.0.0.1:8872"
    response = client.post("/api/v1/auth/demo", json={"subject": "teacher-khtn"})
    if response.status_code != 200:
        raise RuntimeError(f"synthetic login failed: HTTP {response.status_code}")
    client.headers["X-CSRF-Token"] = response.json()["csrf_token"]


def _post(client: TestClient, path: str, body: dict, key: str | None = None):
    headers = {"Idempotency-Key": key or str(uuid4())}
    return client.post("/api/v1" + path, json=body, headers=headers)


def _preview(client: TestClient, source: str, key: str | None = None) -> dict:
    response = _post(client, "/imports/results/previews", {
        "attempt_id": str(fixture_id("attempt:class-8a1")),
        "filename": "matrix.csv",
        "content": source,
    }, key)
    if response.status_code != 200:
        raise RuntimeError(f"preview failed: HTTP {response.status_code}")
    return response.json()


def _commit(client: TestClient, preview: dict, key: str):
    return _post(client, f"/imports/results/previews/{preview['id']}/commit", {
        "expected_version": preview["version"],
        "source_sha256": preview["source_sha256"],
        "teacher_confirmed": True,
    }, key)


def _error_code(response) -> str | None:
    try:
        payload = response.json()
    except ValueError:
        return None
    error = payload.get("error") if isinstance(payload, dict) else None
    return error.get("code") if isinstance(error, dict) else None


def rehearse(output: Path | None = None) -> dict[str, object]:
    config = _config()
    database = f"khtn_import_matrix_{uuid4().hex[:16]}"
    admin_dsn = _dsn(config, database)
    root_dsn = _dsn(config, "khtn")
    fixture = (ROOT / "demo/mvc-v1/results-valid.csv").read_text()
    invalid = (ROOT / "demo/mvc-v1/results-invalid.csv").read_text()
    rows: list[dict[str, object]] = []
    result: dict[str, object] = {
        "environment": "isolated-local-synthetic",
        "database": database,
        "fixture": {"valid_sha256": _hash(fixture), "invalid_sha256": _hash(invalid), "valid_rows": len(fixture.splitlines()) - 1, "invalid_rows": len(invalid.splitlines()) - 1},
        "cases": rows,
        "source_database_touched": False,
        "temporary_database_dropped": False,
    }
    with psycopg.connect(root_dsn) as source:
        source_preview_count_before = int(source.execute(
            "SELECT count(*) FROM import_previews WHERE tenant_id=%s", (fixture_id("school-demo"),)
        ).fetchone()[0])
    with psycopg.connect(_dsn(config, "khtn"), autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(sql.Identifier(database)))
    try:
        migrate(admin_dsn, config)
        seed(admin_dsn)
        settings = Settings(mode="synthetic", database_url=_dsn(config, database, "khtn_runtime"), identity_database_url=_dsn(config, database, "khtn_identity"))
        with TestClient(create_app(settings), base_url=settings.public_origin, raise_server_exceptions=False) as client:
            _login(client)

            # Invalid rows are preview-only until every issue has a correction.
            before = _counts(admin_dsn)
            invalid_preview = _preview(client, invalid)
            invalid_commit = _commit(client, invalid_preview, "matrix-invalid")
            after = _counts(admin_dsn)
            rows.append({"id": "invalid_rows_atomic", "preview": {"supplied": invalid_preview["supplied"], "valid": invalid_preview["valid"], "invalid": invalid_preview["invalid"], "issue_codes": sorted({i["code"] for i in invalid_preview["issues"]})}, "commit_status": invalid_commit.status_code, "commit_error": _error_code(invalid_commit), "counts_before": before, "counts_after": after, "pass": invalid_commit.status_code == 409 and before == after == {k: 0 for k in RESULT_TABLES}})

            malformed = _preview(client, "bad,headers\n1,2\n")
            malformed_commit = _commit(client, malformed, "matrix-malformed")
            rows.append({"id": "malformed_headers", "preview": {"invalid": malformed["invalid"], "issue_codes": sorted({i["code"] for i in malformed["issues"]})}, "commit_status": malformed_commit.status_code, "commit_error": _error_code(malformed_commit), "pass": malformed["issues"][0]["code"] == "HEADERS" and malformed_commit.status_code == 409})

            # Exercise the failure before any successful result import. The
            # trigger fires on the eighth logical row, so the command must
            # roll back every result/evidence/audit/idempotency write.
            fault_preview = _preview(client, fixture)
            with psycopg.connect(admin_dsn) as connection:
                connection.execute("""CREATE FUNCTION injected_import_matrix_fault() RETURNS trigger LANGUAGE plpgsql AS $$
                    BEGIN IF (SELECT count(*) FROM result_keys)>=7 THEN RAISE EXCEPTION 'synthetic injected import matrix fault'; END IF; RETURN NEW; END $$;
                    CREATE TRIGGER import_matrix_fault BEFORE INSERT ON result_keys FOR EACH ROW EXECUTE FUNCTION injected_import_matrix_fault();""")
            fault = _commit(client, fault_preview, "matrix-fault")
            counts_after_fault = _counts(admin_dsn)
            with psycopg.connect(admin_dsn) as connection:
                audit_after_fault = int(connection.execute("SELECT count(*) FROM audit_events WHERE action='IMPORT_COMMIT'").fetchone()[0])
                idempotency_after_fault = int(connection.execute("SELECT count(*) FROM idempotency_records WHERE operation='IMPORT_COMMIT'").fetchone()[0])
                connection.execute("DROP TRIGGER import_matrix_fault ON result_keys")
            retry = _commit(client, fault_preview, "matrix-fault")
            rows.append({"id": "injected_transaction_rollback", "fault_status": fault.status_code, "fault_counts": counts_after_fault, "audit_after_fault": audit_after_fault, "idempotency_after_fault": idempotency_after_fault, "retry_status": retry.status_code, "retry_created": retry.json().get("created"), "pass": fault.status_code == 500 and counts_after_fault == {"result_keys": 0, "result_revisions": 0, "evidence_events": 0} and audit_after_fault == 0 and idempotency_after_fault == 0 and retry.status_code == 200 and retry.json().get("created") == 164})

            # The same semantic source in a different order is a replay, while
            # changed content is rejected for both the original key and a new key.
            baseline = _preview(client, fixture)
            first = _commit(client, baseline, "matrix-key")
            lines = fixture.splitlines()
            reordered = "\n".join([lines[0], *reversed(lines[1:])]) + "\n"
            reordered_preview = _preview(client, reordered)
            reordered_commit = _commit(client, reordered_preview, "matrix-reordered")
            changed = fixture.replace("250,L,teacher", "251,L,teacher", 1)
            changed_preview = _preview(client, changed)
            changed_same = _commit(client, changed_preview, "matrix-key")
            changed_new = _commit(client, changed_preview, "matrix-new-key")
            counts_after_replay = _counts(admin_dsn)
            rows.append({"id": "semantic_identity_conflicts", "first": {"status": first.status_code, "created": first.json().get("created")}, "reordered": {"canonical_hash_equal": reordered_preview["canonical_hash"] == baseline["canonical_hash"], "status": reordered_commit.status_code, "replayed": reordered_commit.json().get("replayed")}, "changed": {"same_key_status": changed_same.status_code, "same_key_error": _error_code(changed_same), "new_key_status": changed_new.status_code, "new_key_error": _error_code(changed_new)}, "counts_after": counts_after_replay, "pass": first.status_code == 200 and reordered_commit.status_code == 200 and reordered_commit.json().get("replayed") == 164 and changed_same.status_code == 409 and _error_code(changed_same) == "IDEMPOTENCY_CONFLICT" and changed_new.status_code == 409 and _error_code(changed_new) == "RESULT_CONFLICT" and counts_after_replay == {"result_keys": 164, "result_revisions": 164, "evidence_events": 164}})

            duplicate = _preview(client, fixture + lines[1] + "\n")
            duplicate_commit = _commit(client, duplicate, "matrix-duplicate")
            rows.append({"id": "duplicate_file", "preview": {"supplied": duplicate["supplied"], "issue_codes": sorted({i["code"] for i in duplicate["issues"]})}, "commit_status": duplicate_commit.status_code, "commit_error": _error_code(duplicate_commit), "counts_after": _counts(admin_dsn), "pass": any(i["code"] == "DUPLICATE_ROW" for i in duplicate["issues"]) and duplicate_commit.status_code == 409})
            result["final_counts"] = _counts(admin_dsn)

        with psycopg.connect(root_dsn) as source:
            source_preview_count_after = int(source.execute(
                "SELECT count(*) FROM import_previews WHERE tenant_id=%s", (fixture_id("school-demo"),)
            ).fetchone()[0])
            result["source_database_touched"] = source_preview_count_before != source_preview_count_after
            result["source_preview_count_before"] = source_preview_count_before
            result["source_preview_count_after"] = source_preview_count_after
            result["source_probe"] = "read-only"
    finally:
        with psycopg.connect(_dsn(config, "khtn"), autocommit=True) as admin:
            admin.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(database)))
        result["temporary_database_dropped"] = True
    result["pass"] = bool(rows) and all(case.get("pass") is True for case in rows) and result.get("temporary_database_dropped") is True
    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", action="store_true", help="required safety flag for the isolated local rehearsal")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if not args.local:
        parser.error("only --local is supported; shared and production databases are refused")
    try:
        result = rehearse(args.output)
    except (OSError, RuntimeError, psycopg.Error) as exc:
        print(json.dumps({"pass": False, "error_type": type(exc).__name__, "error": str(exc)}))
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("pass") else 1


if __name__ == "__main__":
    raise SystemExit(main())
