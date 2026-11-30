#!/usr/bin/env python3
from __future__ import annotations

import argparse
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
    ALL_PROFILES,
    AI_VERIFIED,
    BOUNDARY_EVIDENCE_MISSING,
    canonical_json,
    classify_child,
    evaluate_boundary,
    is_sha256,
    parse_junit,
    reject,
    sha256_bytes,
    validate_artifact,
)

PACK = ROOT / "specs/006-data-correctness-usability"
TEST_FILE = ROOT / "tests/integration/test_data_correctness_usability.py"
PYTEST = ROOT / ".venv/bin/pytest"
SIDECAR_PLUGIN = "scripts.data_sidecar_plugin"
ARTIFACT_ENV = "KHTN_DATA_ARTIFACTS"
NONCE_ENV = "KHTN_DATA_NONCE"
SIDECAR_ENV = "KHTN_DATA_SIDECAR"
EVIDENCE_ROOT = ROOT / "evidence/data-correctness-usability"
PROFILE_ARTIFACT_SUFFIX = "__"
STATUS = {0: "ACCEPTED", 2: "REJECTED", 3: "FAILED", 4: "BLOCKED"}


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_pack():
    obligations = json.loads((PACK / "obligations.json").read_text(encoding="utf-8"))["obligations"]
    variants = json.loads((PACK / "scenario-variants.json").read_text(encoding="utf-8"))["variants"]
    entries = {entry["id"]: entry for entry in obligations}
    children: dict[str, list[dict]] = {}
    for variant in variants:
        children.setdefault(variant["obligation_id"], []).append(variant)
    contract = {
        oid: {
            "evaluator_selector": entry["evaluator_selector"],
            "profile": entry["profile"],
            "required_children": sorted(entry["required_children"]),
            "evaluator_command": entry["evaluator_command"],
            "verification_command": entry["verification_command"],
        }
        for oid, entry in entries.items()
    }
    manifest = {
        "obligations.contract": sha256_bytes(canonical_json(contract)),
        "scenario-variants.json": sha256_bytes((PACK / "scenario-variants.json").read_bytes()),
    }
    return entries, children, manifest


def _case_module(obligation: str) -> Path:
    return TEST_FILE.parent / f"_data_{obligation.lower()}.py"


def _read_envelope(path: Path) -> dict | None:
    if path.suffix != ".json" or PROFILE_ARTIFACT_SUFFIX not in path.name:
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(payload, dict) or "type" not in payload:
        return None
    return payload


def _child_artifacts(artifact_dir: Path, log_path: Path, xml_path: Path, sidecar_path: Path) -> list[dict]:
    artifacts = [
        {"path": str(log_path), "type": "pytest-log", "native": True},
        {"path": str(xml_path), "type": "junit-xml", "native": True},
    ]
    if sidecar_path.is_file():
        artifacts.append({"path": str(sidecar_path), "type": "pytest-sidecar", "native": True})
    if artifact_dir.is_dir():
        for path in sorted(artifact_dir.rglob("*.json")):
            payload = _read_envelope(path)
            if payload is None:
                continue
            artifacts.append({"path": str(path), "type": str(payload["type"]),
                              "native": payload.get("native") is True})
    return artifacts


def reconcile_children(child_receipts, profile):
    owners: dict[str, str] = {}
    union: list[dict] = []
    seen: set[str] = set()
    for child in child_receipts:
        for artifact in child.get("artifacts", []):
            raw = artifact.get("path")
            if not isinstance(raw, str):
                return reject(BOUNDARY_EVIDENCE_MISSING, detail={"child": child.get("child_id"),
                                                                 "cause": "ARTIFACT_PATH_INVALID"})
            key = str(Path(raw).resolve())
            if key in owners and owners[key] != child.get("child_id"):
                return reject("SIBLING_ARTIFACT_REUSED",
                              detail={"child": child.get("child_id"), "path": raw,
                                      "owner": owners[key]})
            owners[key] = child.get("child_id", "")
            if key not in seen:
                seen.add(key)
                union.append(artifact)
    return evaluate_boundary(profile, {"artifacts": union}, enforcement=True)


def audit_run(run_dir: Path, *, obligations: list[str] | None = None) -> dict:
    entries, _, manifest = load_pack()
    selected = obligations if obligations is not None else [oid for oid in sorted(entries) if oid != "Q20"]
    report = []
    for oid in sorted(selected):
        entry = entries.get(oid)
        if entry is None:
            report.append({"obligation": oid, "ok": False, "reason": "UNKNOWN_OBLIGATION"})
            continue
        path = run_dir / f"{oid}.json"
        if not path.is_file():
            report.append({"obligation": oid, "ok": False, "reason": "EVIDENCE_MISSING"})
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            report.append({"obligation": oid, "ok": False, "reason": "EVIDENCE_INVALID"})
            continue
        if data.get("status") != "ACCEPTED":
            report.append({"obligation": oid, "ok": False,
                           "reason": data.get("reason") or "NOT_ACCEPTED"})
            continue
        if data.get("input_sha256") != manifest:
            report.append({"obligation": oid, "ok": False, "reason": "STALE_MANIFEST"})
            continue
        union: list[dict] = []
        failure = None
        for child in data.get("children", []):
            for artifact in child.get("artifacts", []):
                raw = artifact.get("path")
                if not isinstance(raw, str):
                    failure = "ARTIFACT_PATH_INVALID"
                    break
                expected = artifact.get("sha256")
                outcome = validate_artifact(Path(raw),
                                            run_root=run_dir,
                                            expected_sha256=expected if is_sha256(expected) else None)
                if not outcome["ok"]:
                    failure = outcome["reason"]
                    break
                union.append(artifact)
            if failure:
                break
        if failure:
            report.append({"obligation": oid, "ok": False, "reason": failure})
            continue
        boundary = evaluate_boundary(entry.get("profile", "UNIT"), {"artifacts": union},
                                     enforcement=True)
        report.append({"obligation": oid, "ok": boundary["ok"],
                       "reason": boundary.get("reason"), "detail": boundary.get("detail")})
    failed = [row["obligation"] for row in report if not row["ok"]]
    return {"ok": not failed, "reason": None if not failed else "ALL_DECLARED_PROFILES_INCOMPLETE",
            "failed_obligations": failed, "obligations": report}



def run_child(entry: dict, variant: dict, run_dir: Path, nonce: str) -> dict:
    child_id = variant["id"]
    slug = child_id.split(".", 1)[1]
    selector = f"{entry['evaluator_selector']}[{slug}]"
    xml_path = run_dir / f"{entry['id']}.{slug}.xml"
    sidecar_path = run_dir / f"{entry['id']}.{slug}.sidecar.json"
    log_path = run_dir / f"{entry['id']}.{slug}.log"
    artifact_dir = run_dir / f"{entry['id']}.artifacts" / slug
    artifact_dir.mkdir(parents=True, exist_ok=True)
    record = {
        "schema_version": "data-correctness-usability-child-v1",
        "obligation_id": entry["id"],
        "child_id": child_id,
        "profile": entry.get("profile"),
        "selector": selector,
        "run_nonce": nonce,
        "actor_kind": "AI",
        "claim_scope": "LOCAL_SYNTHETIC",
        "authentic_qualified": False,
        "serving_authorized": False,
        "superiority_claim": False,
        "started_at": now(),
    }
    if not _case_module(entry["id"]).is_file() or "::" not in entry["evaluator_selector"]:
        record.update(result="BLOCKED", reason="TEST_NOT_IMPLEMENTED", exit_code=4,
                      started_at=now(), finished_at=now(), artifacts=[])
        return record
    command = [str(PYTEST), "-q", "--tb=short", f"--junitxml={xml_path}", "-p", SIDECAR_PLUGIN, selector]
    env = dict(os.environ, **{SIDECAR_ENV: str(sidecar_path), NONCE_ENV: nonce,
                              ARTIFACT_ENV: str(artifact_dir)})
    try:
        process = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=3600,
                                 check=False, env=env)
    except (OSError, subprocess.TimeoutExpired) as exc:
        record.update(result="BLOCKED", reason="EXECUTION_UNAVAILABLE", exit_code=4, detail=str(exc),
                      started_at=record["started_at"], finished_at=now(), artifacts=[])
        return record
    log_path.write_text(process.stdout + process.stderr, encoding="utf-8")
    junit = parse_junit(xml_path) if xml_path.is_file() else reject("JUNIT_INVALID")
    sidecar = json.loads(sidecar_path.read_text(encoding="utf-8")) if sidecar_path.is_file() else None
    outcome = classify_child(process_exit=process.returncode, junit=junit, expected_nodeid=selector,
                             run_nonce=nonce, sidecar=sidecar)
    artifacts = _child_artifacts(artifact_dir, log_path, xml_path, sidecar_path)
    record.update(
        result=AI_VERIFIED if outcome["ok"] else outcome["reason"],
        reason=outcome.get("reason"),
        exit_code=outcome.get("exit_code", 3),
        expected_nodeid=selector,
        observed={"pytest_exit_code": process.returncode, "junit": junit, "sidecar": sidecar},
        artifacts=artifacts,
        finished_at=now(),
    )
    return record


def run_obligation(obligation: str, run_id: str) -> dict:
    entries, children, manifest = load_pack()
    if obligation not in entries:
        return reject("UNKNOWN_OBLIGATION", detail={"obligation": obligation})
    entry = entries[obligation]
    required = sorted(entry.get("required_children", []))
    available = sorted(child["id"] for child in children.get(obligation, []))
    if required != available or not required:
        return reject("CHILD_INVENTORY_MISMATCH", detail={"required": required, "available": available})
    run_dir = EVIDENCE_ROOT / run_id
    if (run_dir / f"{obligation}.json").exists():
        return reject("RUN_EXISTS", detail={"obligation": obligation, "run_id": run_id})
    run_dir.mkdir(parents=True, exist_ok=True)
    nonce = uuid.uuid4().hex
    variants_by_child = {child["id"]: child for child in children.get(obligation, [])}
    child_records = [run_child(entry, variants_by_child[child_id], run_dir, nonce) for child_id in required]
    if entry.get("profile") == ALL_PROFILES:
        boundary = audit_run(run_dir)
    else:
        boundary = reconcile_children(child_records, entry.get("profile", "UNIT"))
    failed = [row for row in child_records if row["result"] != AI_VERIFIED]
    if failed:
        exit_code = 4 if any(row.get("exit_code") == 4 for row in failed) else 3
        status = "BLOCKED" if exit_code == 4 else "FAILED"
        reason = failed[0].get("reason") or "CHILD_FAILED"
    elif not boundary["ok"]:
        exit_code, status, reason = 4, "BLOCKED", boundary["reason"]
    else:
        exit_code, status, reason = 0, "ACCEPTED", "ALL_CHILDREN_EXECUTED"
    result = {
        "schema_version": "data-correctness-usability-dispatch-v1",
        "obligation_id": obligation,
        "run_id": run_id,
        "run_nonce": nonce,
        "profile": entry.get("profile"),
        "status": status,
        "reason": reason,
        "exit_code": exit_code,
        "boundary": boundary,
        "child_count": len(child_records),
        "children": child_records,
        "input_sha256": manifest,
        "claim_scope": "LOCAL_SYNTHETIC",
        "authentic_qualified": False,
        "serving_authorized": False,
        "superiority_claim": False,
    }
    run_dir_obligation = run_dir / obligation
    run_dir_obligation.mkdir(parents=True, exist_ok=True)
    (run_dir_obligation / "summary.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for child in child_records:
        slug = child["child_id"].split(".", 1)[1]
        (run_dir_obligation / f"{slug}.json").write_text(
            json.dumps(child, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (run_dir / f"{obligation}.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return result


def qualify_scope(run_id: str, scope: str = "LOCAL") -> dict:
    run_dir = EVIDENCE_ROOT / run_id
    entries, _, _ = load_pack()
    audit = audit_run(run_dir, obligations=[oid for oid in sorted(entries) if oid != "Q20"])
    final_path = run_dir / "Q20.json"
    final_ok = False
    if final_path.is_file():
        try:
            final_ok = json.loads(final_path.read_text(encoding="utf-8")).get("status") == "ACCEPTED"
        except (OSError, ValueError):
            final_ok = False
    local_ready = audit["ok"] and final_ok
    qualification = {
        "schema_version": "data-correctness-usability-qualification-v1",
        "run_id": run_id,
        "scope_verdicts": {
            "LOCAL": {"result": "AI_ENGINEERING_READY_LOCAL_SYNTHETIC" if local_ready else "BLOCKED",
                      "reason": "SCOPE_COMPLETE" if local_ready else
                      (audit["reason"] or "FINAL_OBLIGATION_NOT_ACCEPTED")},
            "COMPETITIVE": {"result": "BLOCKED_EXTERNAL", "reason": "EXTERNAL_EVIDENCE_REQUIRED"},
            "SCHOOL": {"result": "BLOCKED_EXTERNAL", "reason": "AUTHENTIC_A1_A6_EVIDENCE_REQUIRED"},
        },
        "local_readiness": local_ready,
        "failed_obligations": audit["failed_obligations"],
        "final_obligation_accepted": final_ok,
        "claim_scope": "LOCAL_SYNTHETIC",
        "authentic_qualified": False,
        "serving_authorized": False,
        "superiority_claim": False,
        "human_usability_measured": False,
    }
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "qualification.json").write_text(
        json.dumps(qualification, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return qualification


def self_test() -> int:
    ok = True
    label_only = {"artifacts": [{"type": "browser-trace", "path": "x", "native": True}]}
    outcome = evaluate_boundary("BROWSER", label_only, enforcement=True)
    ok = ok and outcome["ok"] is False
    empty_all = evaluate_boundary(ALL_PROFILES, {"artifacts": []}, enforcement=True)
    ok = ok and empty_all["ok"] is False
    unknown = evaluate_boundary("BROWSER+MOON", {"artifacts": []}, enforcement=True)
    ok = ok and unknown["reason"] == "BOUNDARY_EVIDENCE_INVALID"
    control = evaluate_boundary("BROWSER", {"artifacts": [
        {"type": "browser-trace", "path": "a", "native": True},
        {"type": "screenshot", "path": "b", "native": True},
        {"type": "network-log", "path": "c", "native": True}]}, enforcement=True)
    ok = ok and control["ok"] is True
    print(json.dumps({"self_test": ok}))
    return 0 if ok else 3


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--obligation")
    group.add_argument("--scope", choices=["LOCAL"])
    group.add_argument("--self-test", action="store_true")
    parser.add_argument("--run-id")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    if not args.run_id:
        print(json.dumps({"status": "REJECTED", "reason": "RUN_ID_REQUIRED"}))
        return 2
    if args.scope:
        qualification = qualify_scope(args.run_id, args.scope)
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps(qualification, indent=2, ensure_ascii=False) + "\n",
                                   encoding="utf-8")
        print(json.dumps({"run_id": args.run_id, "scope": args.scope,
                          "result": qualification["scope_verdicts"][args.scope]["result"],
                          "local_readiness": qualification["local_readiness"]}))
        return 0 if qualification["local_readiness"] else 4
    try:
        result = run_obligation(args.obligation, args.run_id)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        result = {"status": "INVALID", "exit_code": 3, "reason": "POLICY_INVALID", "detail": str(exc)}
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({key: result.get(key) for key in ("obligation_id", "status", "reason", "exit_code")}))
    return int(result.get("exit_code", 2))


if __name__ == "__main__":
    raise SystemExit(main())
