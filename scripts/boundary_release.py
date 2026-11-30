#!/usr/bin/env python3
"""Build and evaluate the fail-closed Feature 008 release gate.

The manifest records the environment and source inventory used for a run.  It
does not manufacture obligation receipts or turn local synthetic evidence into
an authorization to serve the feature.  A rollout decision is enabled only
when the ordinary evidence qualifier passes and every rollback rehearsal
assertion is explicitly true.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import tempfile
from typing import Any

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.qualify_boundary import qualify, source_inventory

ROOT = Path(__file__).resolve().parents[1]
FEATURE = Path("specs/008-system-boundary-remediation")
ENVIRONMENTS = {"LOCAL_SYNTHETIC", "CI_SYNTHETIC", "SHARED_RUNTIME"}
ROLLBACK_FIELDS = (
    "forward_migration_rehearsed",
    "backward_compatibility_rehearsed",
    "diagnostics_disabled_on_rollback",
    "graph_imports_paused_on_rollback",
    "graph_guard_preserved",
    "audit_preserved",
    "pending_worker_compatible",
    "open_attempt_preserved",
)


def _required_text(name: str, value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")
    return value.strip()


def _children(repo: Path) -> list[str]:
    path = repo / FEATURE / "scenario-variants.json"
    try:
        values = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError("scenario inventory is missing or invalid") from exc
    if not isinstance(values, list):
        raise ValueError("scenario inventory must be a JSON array")
    identifiers = []
    for value in values:
        if not isinstance(value, dict) or not isinstance(value.get("id"), str) or not value["id"].strip():
            raise ValueError("scenario inventory contains an invalid child")
        identifiers.append(value["id"].strip())
    if len(set(identifiers)) != len(identifiers):
        raise ValueError("scenario inventory contains duplicate child IDs")
    return sorted(identifiers)


def _validate_rollout(rehearsal: Any) -> dict[str, bool]:
    if not isinstance(rehearsal, dict):
        raise ValueError("rollout_rehearsal is required")
    result: dict[str, bool] = {}
    for field in ROLLBACK_FIELDS:
        value = rehearsal.get(field)
        if type(value) is not bool:
            raise ValueError(f"rollout_rehearsal.{field} must be boolean")
        result[field] = value
    return result


def build_release_manifest(
    repo: Path | str,
    *,
    run_id: str,
    environment: str,
    postgres_version: str,
    runtime_role: str,
    transaction_isolation: str,
    fixture_provenance: str,
    rollout_rehearsal: dict[str, Any],
) -> dict[str, Any]:
    """Create a source-bound manifest from explicit runtime observations.

    This function is intentionally strict: callers must supply observed
    runtime and rehearsal values, rather than receiving defaults that could be
    mistaken for evidence.
    """
    repo = Path(repo).resolve()
    if environment not in ENVIRONMENTS:
        raise ValueError("environment is unsupported")
    if transaction_isolation.lower() != "serializable":
        raise ValueError("transaction_isolation must be serializable")
    return {
        "schema_version": 1,
        "run_id": _required_text("run_id", run_id),
        "environment": environment,
        "children": _children(repo),
        "source_hashes": source_inventory(repo),
        "postgres_version": _required_text("postgres_version", postgres_version),
        "runtime_role": _required_text("runtime_role", runtime_role),
        "transaction_isolation": "serializable",
        "fixture_provenance": _required_text("fixture_provenance", fixture_provenance),
        "rollout_rehearsal": _validate_rollout(rollout_rehearsal),
    }


def write_release_manifest(path: Path | str, manifest: dict[str, Any], *, replace: bool = False) -> None:
    """Atomically write a mode-0600 manifest without accidental overwrite."""
    path = Path(path)
    if path.exists() and not replace:
        raise FileExistsError(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = (json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "wb") as output:
            output.write(payload)
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary, path)
        os.chmod(path, 0o600)
    except Exception:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass
        raise


def _load_manifest(evidence: Path) -> dict[str, Any]:
    path = evidence / "release-manifest.json"
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError("release manifest is missing or invalid") from exc
    if not isinstance(value, dict):
        raise ValueError("release manifest must be an object")
    return value


def rollout_decision(
    repo: Path | str,
    evidence: Path | str,
    *,
    environment: str | None = None,
) -> dict[str, Any]:
    """Return an auditable ENABLED/DISABLED decision for a recorded run."""
    repo, evidence = Path(repo).resolve(), Path(evidence).resolve()
    reasons: list[str] = []
    try:
        manifest = _load_manifest(evidence)
    except ValueError as exc:
        return {"decision": "DISABLED", "qualified": False, "reasons": ["manifest_invalid", str(exc)]}

    recorded_environment = manifest.get("environment")
    if environment is not None and environment != recorded_environment:
        reasons.append("environment_mismatch")
    qualification = qualify(repo, evidence)
    if not qualification.get("qualified"):
        reasons.append("qualification_incomplete")
    if qualification.get("run_id") != manifest.get("run_id"):
        reasons.append("run_identity_mismatch")
    if qualification.get("scope") != recorded_environment:
        reasons.append("scope_mismatch")

    rehearsal = manifest.get("rollout_rehearsal")
    if not isinstance(rehearsal, dict):
        reasons.append("rollout_rehearsal_missing")
    else:
        for field in ROLLBACK_FIELDS:
            if rehearsal.get(field) is not True:
                reasons.append(field)

    enabled = not reasons
    return {
        "decision": "ENABLED" if enabled else "DISABLED",
        "qualified": bool(qualification.get("qualified")),
        "run_id": manifest.get("run_id"),
        "environment": recorded_environment,
        "reasons": sorted(set(reasons)),
        "qualification": qualification,
        "rollback_rehearsal": rehearsal,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    manifest_parser = subparsers.add_parser("manifest")
    manifest_parser.add_argument("--repo", type=Path, default=ROOT)
    manifest_parser.add_argument("--output", type=Path, required=True)
    manifest_parser.add_argument("--run-id", required=True)
    manifest_parser.add_argument("--environment", choices=sorted(ENVIRONMENTS), required=True)
    manifest_parser.add_argument("--postgres-version", required=True)
    manifest_parser.add_argument("--runtime-role", required=True)
    manifest_parser.add_argument("--transaction-isolation", required=True)
    manifest_parser.add_argument("--fixture-provenance", required=True)
    manifest_parser.add_argument("--rollout-json", type=Path, required=True)
    manifest_parser.add_argument("--replace", action="store_true")

    decision_parser = subparsers.add_parser("decision")
    decision_parser.add_argument("--repo", type=Path, default=ROOT)
    decision_parser.add_argument("--evidence", type=Path, required=True)
    decision_parser.add_argument("--environment", choices=sorted(ENVIRONMENTS))
    decision_parser.add_argument("--output", type=Path)

    args = parser.parse_args()
    if args.command == "manifest":
        rehearsal = json.loads(args.rollout_json.read_text(encoding="utf-8"))
        manifest = build_release_manifest(
            args.repo,
            run_id=args.run_id,
            environment=args.environment,
            postgres_version=args.postgres_version,
            runtime_role=args.runtime_role,
            transaction_isolation=args.transaction_isolation,
            fixture_provenance=args.fixture_provenance,
            rollout_rehearsal=rehearsal,
        )
        write_release_manifest(args.output, manifest, replace=args.replace)
        print(json.dumps({"path": str(args.output), "run_id": args.run_id}, ensure_ascii=False))
        return 0

    result = rollout_decision(args.repo, args.evidence, environment=args.environment)
    encoded = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(encoded, encoding="utf-8")
    print(encoded, end="")
    return 0 if result["decision"] == "ENABLED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
