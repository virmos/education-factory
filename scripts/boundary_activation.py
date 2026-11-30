#!/usr/bin/env python3
"""Maintenance-only tenant activation and rollback for Feature 008."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
from uuid import UUID, uuid4

import psycopg
from psycopg.types.json import Jsonb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.boundary_release import rollout_decision


def _config() -> dict:
    path = ROOT / ".local" / "database.json"
    if not path.exists():
        raise RuntimeError("local database configuration is missing")
    return json.loads(path.read_text(encoding="utf-8"))


def _dsn(config: dict, database: str) -> str:
    return f"postgresql://postgres:{config['admin_password']}@127.0.0.1:{config['port']}/{database}"


def activate(database: str, tenant_id: UUID, *, action: str, evidence: Path | None = None) -> dict:
    config = _config()
    if action == "enable":
        if evidence is None:
            raise ValueError("--evidence is required when enabling")
        decision = rollout_decision(ROOT, evidence, environment="LOCAL_SYNTHETIC")
        if decision.get("decision") != "ENABLED":
            return {"decision": "DISABLED", "reason": "release_gate", "release": decision}
        manifest_hash = hashlib.sha256((evidence / "release-manifest.json").read_bytes()).hexdigest()
    elif action == "rollback":
        decision = None
        manifest_hash = None
    else:
        raise ValueError("action must be enable or rollback")

    with psycopg.connect(_dsn(config, database)) as connection, connection.transaction():
        actor = connection.execute(
            "SELECT id FROM users WHERE tenant_id=%s AND role='administrator' ORDER BY id LIMIT 1",
            (tenant_id,),
        ).fetchone()
        if actor is None:
            raise RuntimeError("tenant administrator is required for an auditable activation change")
        if action == "enable":
            row = connection.execute(
                "UPDATE boundary_feature_activation SET diagnostics_enabled=true,"
                "recommendation_enabled=true,graph_imports_enabled=true,"
                "release_manifest_sha256=%s,activated_at=now(),deactivated_at=NULL,updated_at=now() "
                "WHERE tenant_id=%s RETURNING tenant_id,diagnostics_enabled,recommendation_enabled,"
                "graph_imports_enabled,release_manifest_sha256",
                (manifest_hash, tenant_id),
            ).fetchone()
            action_name = "BOUNDARY_ACTIVATE"
            detail = {"manifest_sha256": manifest_hash, "decision": decision}
        else:
            row = connection.execute(
                "UPDATE boundary_feature_activation SET diagnostics_enabled=false,"
                "recommendation_enabled=false,graph_imports_enabled=false,"
                "release_manifest_sha256=NULL,deactivated_at=now(),updated_at=now() "
                "WHERE tenant_id=%s RETURNING tenant_id,diagnostics_enabled,recommendation_enabled,"
                "graph_imports_enabled,release_manifest_sha256",
                (tenant_id,),
            ).fetchone()
            action_name = "BOUNDARY_ROLLBACK"
            detail = {"graph_guards_retained": True, "audit_retained": True,
                      "pending_workers_compatible": True, "open_attempts_retained": True}
        if row is None:
            raise RuntimeError("tenant activation row is missing")
        connection.execute(
            "INSERT INTO audit_events(tenant_id,id,actor_id,request_id,action,target_id,outcome,detail) "
            "VALUES(%s,%s,%s,%s,%s,%s,'SUCCESS',%s)",
            (tenant_id, uuid4(), actor[0], uuid4(), action_name, str(tenant_id), Jsonb(detail)),
        )
    activation = {
        "tenant_id": str(row[0]),
        "diagnostics_enabled": row[1],
        "recommendation_enabled": row[2],
        "graph_imports_enabled": row[3],
        "release_manifest_sha256": row[4],
    }
    return {"decision": "ENABLED" if action == "enable" else "ROLLED_BACK",
            "tenant_id": str(tenant_id), "activation": activation, "audit_action": action_name}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", action="store_true", help="required safety flag")
    parser.add_argument("--database", required=True)
    parser.add_argument("--tenant", required=True, type=UUID)
    parser.add_argument("--action", choices=("enable", "rollback"), required=True)
    parser.add_argument("--evidence", type=Path)
    args = parser.parse_args()
    if not args.local:
        parser.error("only --local is supported; shared and production runtimes are refused")
    try:
        result = activate(args.database, args.tenant, action=args.action, evidence=args.evidence)
    except (OSError, RuntimeError, ValueError, psycopg.Error) as exc:
        print(json.dumps({"decision": "DISABLED", "error_type": type(exc).__name__, "error": str(exc)}))
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
    return 0 if result["decision"] in {"ENABLED", "ROLLED_BACK"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
