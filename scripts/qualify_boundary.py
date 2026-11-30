#!/usr/bin/env python3
"""Fail-closed local evidence qualification for the system-boundary pack.

This validates receipt completeness and freshness, not the truth of arbitrary
external receipts. Reviewers must still inspect the cited native evidence.
"""

import argparse
import hashlib
import json
from pathlib import Path

FEATURE = Path("specs/008-system-boundary-remediation")
PHASES = (
    "startup",
    "domain_impact",
    "reproduction",
    "fix",
    "harness_update",
    "mapped_checks",
    "exact_verification",
)
NATIVE = {
    "OB-001": {"api", "browser"},
    "OB-002": {"api", "browser"},
    "OB-003": {"api", "browser"},
    "OB-004": {"worker", "database"},
    "OB-005": {"worker", "artifact", "render"},
    "OB-006": {"api", "browser"},
    "OB-007": {"api", "browser"},
    "OB-008": {"api", "browser"},
    "OB-009": {"api"},
    "OB-010": {"api", "browser"},
    "OB-011": {"api", "database"},
    "OB-012": {"api", "database"},
    "OB-013": {"api", "browser"},
    "OB-014": {"api", "browser"},
    "OB-015": {"database"},
    "OB-016": {"database"},
    "OB-017": {"worker", "api"},
    "OB-018": {"api", "database"},
    "OB-019": {"migration", "database"},
    "OB-020": {"api", "browser", "artifact"},
    "OB-021": {"api", "browser"},
    "OB-022": {"migration", "worker", "database"},
}


def source_inventory(repo):
    paths = set()
    generated_dirs = {
        "__pycache__",
        ".mypy_cache",
        ".pytest_cache",
        ".ruff_cache",
        ".coverage",
        "node_modules",
        "dist",
        "build",
    }
    for folder in ("src", "web", "scripts", "tests", "specs/008-system-boundary-remediation"):
        for path in (repo / folder).rglob("*"):
            if (
                path.is_file()
                and not any(part in generated_dirs for part in path.parts)
                and path.suffix in {".py", ".js", ".mjs", ".sql", ".json", ".md", ".css", ".html"}
            ):
                paths.add(path.relative_to(repo).as_posix())
    for name in ("pyproject.toml", "requirements.txt", "feature_list.json"):
        if (repo / name).is_file():
            paths.add(name)
    return {name: hashlib.sha256((repo / name).read_bytes()).hexdigest() for name in sorted(paths)}


def _qualify(repo, evidence):
    repo, evidence = Path(repo).resolve(), Path(evidence).resolve()
    errors = []

    def load(path, label, expected_type=dict):
        try:
            value = json.loads(path.read_text())
            if not isinstance(value, expected_type):
                raise ValueError("wrong root type")
            return value
        except (OSError, ValueError) as exc:
            errors.append(f"{label}: missing or invalid JSON ({type(exc).__name__})")
            return {} if expected_type is dict else []

    manifest = load(evidence / "release-manifest.json", "manifest")
    obligations = load(repo / FEATURE / "obligations.json", "obligations", list)
    variants = load(repo / FEATURE / "scenario-variants.json", "variants", list)
    children = {item["id"] for item in variants}
    if (
        not children
        or set(manifest.get("children", [])) != children
        or len(manifest.get("children", [])) != len(children)
    ):
        errors.append("manifest children must exactly enumerate the current scenario inventory")
    if manifest.get("schema_version") != 1:
        errors.append("manifest schema_version must be 1")
    run_id, environment = manifest.get("run_id"), manifest.get("environment")
    if not isinstance(run_id, str) or not run_id:
        errors.append("manifest run_id is required")
    if environment not in {"LOCAL_SYNTHETIC", "CI_SYNTHETIC", "SHARED_RUNTIME"}:
        errors.append("manifest environment is required")
    inventory = source_inventory(repo)
    if manifest.get("source_hashes") != inventory:
        errors.append("manifest source/config inventory is missing, stale or incomplete")
    for key in ("postgres_version", "runtime_role", "transaction_isolation", "fixture_provenance"):
        if not manifest.get(key):
            errors.append(f"manifest {key} is required")
    run = load(evidence / "run.json", "run")
    if run.get("codex_harness_run_id") != run_id or run.get("scope") != environment:
        errors.append("run identity/environment does not match manifest")
    for phase in PHASES:
        if run.get("phases", {}).get(phase, {}).get("status") != "complete":
            errors.append(f"phase {phase} is incomplete")
    known = {item["id"] for item in obligations}
    if {p.stem for p in evidence.glob("OB-*.json")} != known:
        errors.append("obligation receipt inventory is incomplete or contains unknown IDs")
    for obligation in obligations:
        oid = obligation["id"]
        receipt = load(evidence / (oid + ".json"), oid)
        if (
            receipt.get("obligation") != oid
            or receipt.get("run_id") != run_id
            or receipt.get("environment") != environment
        ):
            errors.append(f"{oid}: receipt identity/environment mismatch")
        if receipt.get("source_hashes") != inventory:
            errors.append(f"{oid}: stale source hashes")
        artifacts = receipt.get("artifacts", [])
        verified = set()
        kinds = set()
        for artifact in artifacts:
            if not isinstance(artifact, dict):
                errors.append(f"{oid}: invalid artifact")
                continue
            name = artifact.get("path", "")
            path = (evidence / name).resolve()
            if not name or not path.is_relative_to(evidence) or not path.is_file():
                errors.append(f"{oid}: missing or unsafe artifact path")
                continue
            if hashlib.sha256(path.read_bytes()).hexdigest() != artifact.get("sha256"):
                errors.append(f"{oid}: stale artifact {name}")
                continue
            verified.add(name)
            kinds.add(artifact.get("kind"))
        if not NATIVE.get(oid, set()) <= kinds:
            errors.append(f"{oid}: missing native proof types")
        commands = receipt.get("commands", [])
        if not commands or any(
            not isinstance(x, dict)
            or x.get("exit_code") != 0
            or not x.get("argv")
            or x.get("log") not in verified
            for x in commands
        ):
            errors.append(f"{oid}: missing successful command/log evidence")
        first = receipt.get("fail_first", {})
        if (
            not isinstance(first, dict)
            or not isinstance(first.get("exit_code"), int)
            or first.get("exit_code") == 0
            or first.get("log") not in verified
        ):
            errors.append(f"{oid}: missing fail-first rejection evidence")
        results = receipt.get("children", [])
        expected = set(obligation["children"])
        if (
            not isinstance(results, list)
            or {x.get("id") for x in results if isinstance(x, dict)} != expected
            or len(results) != len(expected)
        ):
            errors.append(f"{oid}: child inventory mismatch")
            continue
        for result in results:
            cid = result["id"]
            if (
                result.get("status") != "passed"
                or not result.get("expected")
                or result.get("expected") != result.get("actual")
            ):
                errors.append(f"{cid}: wrong/skipped/missing exact result")
            control = result.get("control", {})
            if (
                not control.get("identity")
                or not control.get("expected")
                or control.get("expected") != control.get("actual")
            ):
                errors.append(f"{cid}: missing unaffected control")
            if not result.get("artifacts") or not set(result["artifacts"]) <= verified:
                errors.append(f"{cid}: missing native artifacts")
    return {
        "qualified": not errors,
        "scope": environment,
        "run_id": run_id,
        "errors": errors,
        "obligations": len(obligations),
        "children": len(children),
    }


def qualify(repo, evidence):
    try:
        return _qualify(repo, evidence)
    except (TypeError, KeyError, AttributeError, ValueError) as exc:
        return {"qualified": False, "errors": [f"malformed receipt schema: {type(exc).__name__}"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    result = qualify(args.repo, args.evidence)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(0 if result["qualified"] else 1)


if __name__ == "__main__":
    main()
