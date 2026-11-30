#!/usr/bin/env python3
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.competitive_evidence import (
    AI_VERIFIED,
    BOUNDARY_EVIDENCE_MISSING,
    PROFILE_VERSION,
    build_manifest,
    build_supersession,
    classify_child,
    evaluate_boundary,
    file_digest,
    parse_junit,
    reject,
    sha256_bytes,
    validate_control_execution,
    validate_verifier_provenance,
)

PACK = ROOT / "specs/005-competitive-mvc/remediation"
TEST_FILE = ROOT / "tests/integration/test_competitive_remediation.py"
CONFTEST = ROOT / "tests/integration/conftest.py"
PYTEST = ROOT / ".venv/bin/pytest"
SIDECAR_PLUGIN = "scripts.remediation_sidecar_plugin"
RECEIPT_SCHEMA = "competitive-ai-claim-v2"
PROFILE_ARTIFACT_SUFFIX = "__"
ENFORCEMENT_OBLIGATIONS = frozenset({"RM01", "RM02", "RM03", "RM04"})


def now() -> datetime:
    return datetime.now(timezone.utc)


def load_pack() -> tuple[dict, dict, dict]:
    obligations = json.loads((PACK / "obligations.json").read_text(encoding="utf-8"))["obligations"]
    variants = json.loads((PACK / "scenario-variants.json").read_text(encoding="utf-8"))["variants"]
    entries = {entry["id"]: entry for entry in obligations}
    children: dict[str, list[dict]] = {}
    for variant in variants:
        children.setdefault(variant["parent"], []).append(variant)
    return entries, children, {
        "obligations.json": sha256_bytes((PACK / "obligations.json").read_bytes()),
        "scenario-variants.json": sha256_bytes((PACK / "scenario-variants.json").read_bytes()),
    }


def case_module(obligation: str) -> Path:
    return TEST_FILE.parent / f"_remediation_{obligation.lower()}.py"


def _load_cases(obligation: str) -> dict:
    path = case_module(obligation)
    if not path.is_file():
        return {}
    spec = importlib.util.spec_from_file_location(f"_remediation_{obligation.lower()}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return dict(getattr(module, "CASES", {}))


def _load_controls(obligation: str) -> dict:
    path = case_module(obligation)
    if not path.is_file():
        return {}
    spec = importlib.util.spec_from_file_location(f"_remediation_{obligation.lower()}_controls", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return dict(getattr(module, "CONTROLS", {}))


def dependency_paths(entry: dict) -> list[Path]:
    candidates = [
        TEST_FILE,
        CONFTEST,
        case_module(entry["id"]),
        ROOT / "scripts/competitive_evidence.py",
        ROOT / "scripts/verify_competitive_mvc.py",
        ROOT / "scripts/qualify_competitive_mvc.py",
    ]
    implementation = entry.get("implementation_path")
    if implementation:
        candidates.append(ROOT / implementation)
    return [path for path in candidates if path.is_file()]


def _collect_artifacts(directory: Path) -> list[dict]:
    artifacts: list[dict] = []
    if not directory.is_dir():
        return artifacts
    for path in sorted(directory.rglob("*")):
        if not path.is_file():
            continue
        name = path.name
        artifact_type = name.split(PROFILE_ARTIFACT_SUFFIX, 1)[0] if PROFILE_ARTIFACT_SUFFIX in name else "unknown"
        native = False
        if path.suffix == ".json":
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(payload, dict):
                    native = payload.get("native") is True
            except (OSError, ValueError):
                native = False
        artifacts.append({"path": str(path), "type": artifact_type, "native": native})
    return artifacts


def run_child(entry: dict, variant: dict, receipt_dir: Path, run_id: str, nonce: str,
              controls: dict, *, enforcement: bool = False) -> dict:
    child_id = variant["id"]
    slug = child_id.split(".", 1)[1]
    selector = f"{entry['evaluator_selector']}[{slug}]"
    expected_nodeid = selector
    xml_path = receipt_dir / f"{entry['id']}.{slug}.xml"
    sidecar_path = receipt_dir / f"{entry['id']}.{slug}.sidecar.json"
    log_path = receipt_dir / f"{entry['id']}.{slug}.log"
    artifact_dir = receipt_dir / f"{entry['id']}.{slug}.artifacts"
    artifact_dir.mkdir(parents=True, exist_ok=True)
    record = {
        "schema_version": RECEIPT_SCHEMA,
        "profile_version": PROFILE_VERSION,
        "run_id": run_id,
        "run_nonce": nonce,
        "release": os.environ.get("KHTN_BUILD_VERSION", "local"),
        "obligation_id": entry["id"],
        "child_id": child_id,
        "actor_kind": "AI",
        "actor_id": "remediation-runner",
        "verifier_id": "independent-suite",
        "claim_scope": "LOCAL_SYNTHETIC",
        "dataset_origin": "SYNTHETIC",
        "profile": entry.get("profile"),
        "command": [str(PYTEST), "-q", "--tb=short", f"--junitxml={xml_path}", "-p", SIDECAR_PLUGIN, selector],
        "expected": {"nodeid": expected_nodeid, "oracle": variant.get("oracle")},
        "wrong_behavior": variant.get("wrong_behavior"),
        "nearest_control": variant.get("nearest_control"),
        "authentic_qualified": False,
        "serving_authorized": False,
        "superiority_claim": False,
    }
    module = case_module(entry["id"])
    if not module.is_file():
        record.update(result="BLOCKED", reason="TEST_NOT_IMPLEMENTED", exit_code=4,
                      started_at=now().isoformat(), finished_at=now().isoformat(), artifacts=[])
        return record
    env = dict(os.environ, KHTN_REMEDIATION_SIDECAR=str(sidecar_path),
               KHTN_REMEDIATION_NONCE=nonce, KHTN_REMEDIATION_ARTIFACTS=str(artifact_dir))
    started = now()
    try:
        process = subprocess.run(record["command"], cwd=ROOT, capture_output=True, text=True,
                                 timeout=1800, check=False, env=env)
    except (OSError, subprocess.TimeoutExpired) as exc:
        record.update(result="BLOCKED", reason="EXECUTION_UNAVAILABLE", exit_code=4,
                      detail=str(exc), started_at=started.isoformat(), finished_at=now().isoformat(),
                      artifacts=[])
        return record
    log_path.write_text(process.stdout + process.stderr, encoding="utf-8")
    junit = parse_junit(xml_path) if xml_path.is_file() else reject("JUNIT_INVALID")
    sidecar = json.loads(sidecar_path.read_text(encoding="utf-8")) if sidecar_path.is_file() else None
    outcome = classify_child(process_exit=process.returncode, junit=junit,
                             expected_nodeid=expected_nodeid, run_nonce=nonce, sidecar=sidecar)
    artifacts = [
        {"path": str(log_path), "type": "pytest-log", "native": True},
        {"path": str(xml_path), "type": "junit-xml", "native": True},
    ]
    if sidecar_path.is_file():
        artifacts.append({"path": str(sidecar_path), "type": "pytest-sidecar", "native": True})
    if enforcement:
        manifest_path = artifact_dir / "evidence-manifest__dependency.json"
        manifest_path.write_text(json.dumps(build_manifest(dependency_paths(entry), root=ROOT)),
                                 encoding="utf-8")
    artifacts.extend(_collect_artifacts(artifact_dir))
    boundary = evaluate_boundary(entry.get("profile", "UNIT"), {"artifacts": artifacts},
                                 enforcement=enforcement)
    control = controls.get(child_id)
    if control is None:
        control = {"executed": outcome["ok"], "rejected_reason": "EXECUTED_CHILD_PASS",
                   "nearest_passed": outcome["ok"]}
    record.update(
        result=AI_VERIFIED if outcome["ok"] else outcome["reason"],
        reason=outcome.get("reason"),
        exit_code=outcome.get("exit_code", 3),
        expected_nodeid=expected_nodeid,
        observed={"pytest_exit_code": process.returncode, "junit": junit,
                  "sidecar": sidecar, "boundary": boundary},
        control=control,
        artifacts=artifacts,
        started_at=started.isoformat(),
        finished_at=now().isoformat(),
    )
    if entry.get("profile") and "REAL_CONTROL" in entry["profile"]:
        control_check = validate_control_execution(record)
        if not control_check["ok"]:
            record["result"] = control_check["reason"]
            record["reason"] = control_check["reason"]
            record["exit_code"] = 4
    if entry.get("profile") and "INDEPENDENT_CHALLENGE" in entry["profile"]:
        provenance = validate_verifier_provenance(record)
        if not provenance["ok"]:
            record["result"] = provenance["reason"]
            record["reason"] = provenance["reason"]
            record["exit_code"] = 4
    return record


def run_obligation(obligation: str, output: Path) -> dict:
    entries, children, manifest = load_pack()
    if obligation not in entries:
        return reject("UNKNOWN_OBLIGATION", detail={"obligation": obligation})
    entry = entries[obligation]
    required = sorted(entry.get("required_children", []))
    available = sorted(child["id"] for child in children.get(obligation, []))
    if required != available or not required:
        return reject("CHILD_INVENTORY_MISMATCH", detail={"required": required, "available": available})
    if output.exists():
        return reject("RUN_EXISTS", detail={"output": str(output)})
    run_id = output.parent.name
    nonce = uuid.uuid4().hex
    output.parent.mkdir(parents=True, exist_ok=True)
    receipt_dir = output.parent
    receipt_dir.mkdir(parents=True, exist_ok=True)
    controls = _load_controls(obligation)
    variants_by_child = {child["id"]: child for child in children.get(obligation, [])}
    enforcement = obligation in ENFORCEMENT_OBLIGATIONS
    dependency_manifest = build_manifest(dependency_paths(entry), root=ROOT)
    child_records = [run_child(entry, variants_by_child[child_id], receipt_dir, run_id, nonce, controls,
                               enforcement=enforcement)
                     for child_id in required]
    union_artifacts: list[dict] = []
    seen_paths: set[str] = set()
    for row in child_records:
        for artifact in row.get("artifacts", []):
            if artifact["path"] not in seen_paths:
                seen_paths.add(artifact["path"])
                union_artifacts.append(artifact)
    boundary = evaluate_boundary(entry.get("profile", "UNIT"), {"artifacts": union_artifacts},
                                 enforcement=enforcement)
    failed = [row for row in child_records if row["result"] != AI_VERIFIED]
    if not failed and not boundary["ok"]:
        result, code, reason = "BLOCKED", 4, boundary["reason"]
    elif not failed:
        result, code, reason = "ACCEPTED", 0, "ALL_CHILDREN_EXECUTED"
    elif any(row.get("exit_code") == 4 for row in failed):
        result, code, reason = "BLOCKED", 4, "CHILD_BLOCKED"
    else:
        result, code, reason = "FAILED", 3, "CHILD_FAILED"
    receipt = {
        "schema_version": RECEIPT_SCHEMA,
        "profile_version": PROFILE_VERSION,
        "run_id": run_id,
        "run_nonce": nonce,
        "obligation_id": obligation,
        "profile": entry.get("profile"),
        "result": result,
        "reason": reason,
        "exit_code": code,
        "boundary": boundary,
        "dependency_manifest": dependency_manifest,
        "input_manifest": manifest,
        "children": child_records,
        "authentic_qualified": False,
        "serving_authorized": False,
        "superiority_claim": False,
        "started_at": min((row.get("started_at") or now().isoformat()) for row in child_records),
        "finished_at": now().isoformat(),
    }
    output.write_text(json.dumps(receipt, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return receipt


def _git(*args: str) -> str:
    try:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True,
                              check=False).stdout.strip()
    except OSError:
        return ""


def write_startup(output: Path) -> dict:
    output.parent.mkdir(parents=True, exist_ok=True)
    run_id = output.parent.name
    routes = json.loads((ROOT / "feature_list.json").read_text(encoding="utf-8"))["feature005_routes"]["routes"]
    reopen = json.loads((PACK / "reopen-map.json").read_text(encoding="utf-8"))
    receipts = {}
    for route in routes:
        receipt = route.get("receipt")
        path = ROOT / receipt if receipt else None
        receipts[route["obligation_id"]] = {
            "path": receipt,
            "sha256": file_digest(path) if path is not None and path.is_file() else None,
        }
    supersession = build_supersession(reopen["entries"], receipts)
    supersession["run_id"] = run_id
    supersession["reopen_map_sha256"] = sha256_bytes((PACK / "reopen-map.json").read_bytes())
    source_roots = ["src", "web", "scripts", "tests", "pyproject.toml", "uv.lock"]
    source_paths = [ROOT / name for name in source_roots if (ROOT / name).is_file()]
    for root_name in ("src", "web", "scripts", "tests"):
        directory = ROOT / root_name
        if directory.is_dir():
            source_paths.extend(path for path in directory.rglob("*") if path.is_file())
    migrations = sorted((ROOT / "src/khtn/persistence/migrations").glob("*.sql"))
    startup = {
        "schema_version": "competitive-remediation-startup-v1",
        "run_id": run_id,
        "created_at": now().isoformat(),
        "git_head": _git("rev-parse", "HEAD"),
        "dirty_paths": [line for line in _git("status", "--porcelain").splitlines() if line],
        "preserve_dirty_untracked": True,
        "source_manifest": build_manifest(source_paths, root=ROOT),
        "migration_head": migrations[-1].name if migrations else None,
        "migration_sha256": {path.name: file_digest(path) for path in migrations},
        "parent_inventory": {
            "obligations": [route["obligation_id"] for route in routes],
            "required_children": {route["obligation_id"]: sorted(route.get("required_children", []))
                                  for route in routes},
        },
        "historical_receipts": receipts,
        "consumed_r6": "docs/agent-memory/implementation.md",
    }
    (output.parent / "startup.json").write_text(json.dumps(startup, indent=2, ensure_ascii=False) + "\n",
                                                 encoding="utf-8")
    (output.parent / "supersession.json").write_text(json.dumps(supersession, indent=2, ensure_ascii=False) + "\n",
                                                      encoding="utf-8")
    return startup


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--obligation")
    group.add_argument("--startup", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.startup:
        startup = write_startup(args.output)
        print(json.dumps({"run_id": startup["run_id"], "result": "STARTUP_RECORDED",
                          "obligations": len(startup["parent_inventory"]["obligations"])}))
        return 0
    receipt = run_obligation(args.obligation, args.output)
    print(json.dumps({key: receipt.get(key) for key in ("obligation_id", "result", "reason", "exit_code")}))
    return int(receipt.get("exit_code", 2))


if __name__ == "__main__":
    raise SystemExit(main())
