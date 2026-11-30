from __future__ import annotations

import hashlib
import json
import tempfile
from collections.abc import Callable
from pathlib import Path

from scripts.competitive_evidence import (
    ALL_PROFILES,
    ARTIFACT_HASH_MISMATCH,
    BOUNDARY_EVIDENCE_INVALID,
    BOUNDARY_EVIDENCE_MISSING,
    evaluate_boundary,
)
from scripts.qualify_competitive_mvc import ROOT, reconcile_remediation
from scripts.verify_data_correctness_usability import reconcile_children
from tests.integration._data_harness import emit

FUNCTION = "test_evidence_consumption"
_PROFILE = "CLI+SUBPROCESS+BROWSER"


def _digest(tag: str) -> str:
    return hashlib.sha256(tag.encode("utf-8")).hexdigest()


def _artifacts(*types: str, native: bool = True) -> list[dict]:
    return [{"type": kind, "path": f"{kind}.json", "native": native} for kind in types]


def _label_only() -> None:
    partial = evaluate_boundary("BROWSER", {"artifacts": _artifacts("browser-trace")}, enforcement=True)
    emit("cli-envelope", "label_only", {"partial": partial})
    assert partial["ok"] is False, partial
    assert partial["reason"] == BOUNDARY_EVIDENCE_MISSING, partial
    assert partial["detail"]["missing"] == ["screenshot", "network-log"], partial
    non_native = evaluate_boundary("BROWSER", {"artifacts": _artifacts(
        "browser-trace", "screenshot", "network-log", native=False)}, enforcement=True)
    assert non_native["reason"] == BOUNDARY_EVIDENCE_INVALID, non_native


def _manifest_bypass() -> None:
    bypass = evaluate_boundary("BROWSER", {"artifacts": _artifacts("evidence-manifest", "browser-trace")},
                               enforcement=True)
    emit("cli-envelope", "manifest_bypass", {"bypass": bypass})
    assert bypass["ok"] is False, bypass
    assert bypass["reason"] == BOUNDARY_EVIDENCE_MISSING, bypass


def _empty_all() -> None:
    empty = evaluate_boundary(ALL_PROFILES, {"artifacts": []}, enforcement=True)
    emit("cli-envelope", "empty_all", {"empty": empty})
    assert empty["ok"] is False, empty
    assert empty["reason"] == BOUNDARY_EVIDENCE_MISSING, empty
    declared = evaluate_boundary(ALL_PROFILES, {"declared_profiles": []}, enforcement=True)
    assert declared["ok"] is False, declared


def _unknown_profile() -> None:
    unknown = evaluate_boundary("BROWSER+MOON", {"artifacts": _artifacts("cli-envelope")}, enforcement=True)
    emit("cli-envelope", "unknown_profile", {"unknown": unknown})
    assert unknown["ok"] is False, unknown
    assert unknown["reason"] == BOUNDARY_EVIDENCE_INVALID, unknown
    blank = evaluate_boundary("", {"artifacts": []}, enforcement=True)
    assert blank["ok"] is False, blank


def _rm_catalog() -> dict:
    payload = json.loads((ROOT / "specs/005-competitive-mvc/remediation/obligations.json").read_text())
    return {entry["id"]: entry for entry in payload["obligations"]}


def _forged_run(root: Path, *, mutate=None) -> None:
    catalog = _rm_catalog()
    for oid, entry in catalog.items():
        children = [{"child_id": child_id, "result": "AI_VERIFIED", "reason": None,
                     "exit_code": 0, "run_nonce": "a" * 32, "artifacts": []}
                    for child_id in entry["required_children"]]
        receipt = {"obligation_id": oid, "result": "ACCEPTED", "reason": "ALL_CHILDREN_EXECUTED",
                   "run_nonce": "a" * 32, "boundary": {"ok": True}, "children": children}
        if mutate is not None:
            mutate(oid, receipt)
        (root / f"{oid}.json").write_text(json.dumps(receipt), encoding="utf-8")


def _forged_receipts() -> None:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        _forged_run(root)
        outcome = reconcile_remediation(root)
        emit("cli-envelope", "forged_receipts", {"result": outcome["result"], "problems": len(outcome["problems"])})
        assert outcome["result"] != "AI_ENGINEERING_READY_LOCAL_SYNTHETIC", outcome
        assert outcome["accepted_obligations"] == [], outcome
        assert outcome["problems"], outcome


def _missing_child() -> None:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        _forged_run(root, mutate=lambda oid, receipt: receipt.__setitem__(
            "children", receipt["children"][:-1]) if oid == "RM01" else None)
        outcome = reconcile_remediation(root)
        emit("cli-envelope", "missing_child", {"problems": outcome["problems"][:1]})
        reasons = {problem["reason"] for problem in outcome["problems"]}
        assert "CHILD_INVENTORY_MISMATCH" in reasons, outcome


def _skipped_child() -> None:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        _forged_run(root, mutate=lambda oid, receipt: receipt["children"][0].update(
            {"exit_code": 3, "result": "CHILD_SKIPPED"}) if oid == "RM01" else None)
        outcome = reconcile_remediation(root)
        emit("cli-envelope", "skipped_child", {"problems": outcome["problems"][:1]})
        reasons = {problem["reason"] for problem in outcome["problems"]}
        assert "CHILD_NOT_VERIFIED" in reasons, outcome


def _failed_child() -> None:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        _forged_run(root, mutate=lambda oid, receipt: receipt["children"][0].update(
            {"result": "CHILD_EXECUTION_FAILED", "reason": "CHILD_EXECUTION_FAILED", "exit_code": 3})
            if oid == "RM02" else None)
        outcome = reconcile_remediation(root)
        emit("cli-envelope", "failed_child", {"problems": outcome["problems"][:1]})
        reasons = {problem["reason"] for problem in outcome["problems"]}
        assert "CHILD_NOT_VERIFIED" in reasons, outcome


def _stale_hash() -> None:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        artifact = root / "trace.json"
        artifact.write_text("{}", encoding="utf-8")
        catalog = _rm_catalog()
        required = catalog["RM01"]["required_children"]

        def mutate(oid: str, receipt: dict) -> None:
            if oid != "RM01":
                return
            receipt["children"][0]["artifacts"] = [
                {"path": str(artifact), "type": "cli-envelope", "native": True,
                 "sha256": "0" * 64}]

        _forged_run(root, mutate=mutate)
        outcome = reconcile_remediation(root)
        emit("cli-envelope", "stale_hash", {"problems": outcome["problems"][:1]})
        problem = next(row for row in outcome["problems"] if row["obligation"] == "RM01")
        assert problem["reason"] == ARTIFACT_HASH_MISMATCH, (required, problem)


def _wrong_nonce() -> None:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        _forged_run(root, mutate=lambda oid, receipt: receipt["children"][0].__setitem__(
            "run_nonce", "b" * 32) if oid == "RM01" else None)
        outcome = reconcile_remediation(root)
        emit("cli-envelope", "wrong_nonce", {"problems": outcome["problems"][:1]})
        reasons = {problem["reason"] for problem in outcome["problems"]}
        assert "NONCE_MISMATCH" in reasons, outcome


def _sibling_artifact() -> None:
    shared = {"path": "/tmp/shared-artifact.json", "type": "cli-envelope", "native": True}
    first = {"child_id": "Q02.one", "artifacts": [dict(shared)]}
    second = {"child_id": "Q02.two", "artifacts": [dict(shared)]}
    outcome = reconcile_children([first, second], "CLI")
    emit("cli-envelope", "sibling_artifact", {"outcome": outcome})
    assert outcome["ok"] is False, outcome
    assert outcome["reason"] == "SIBLING_ARTIFACT_REUSED", outcome


def _native_valid() -> None:
    complete = {
        "child_id": "Q02.native_valid",
        "artifacts": _artifacts("cli-envelope", "junit-xml", "pytest-sidecar",
                                "browser-trace", "screenshot", "network-log"),
    }
    outcome = reconcile_children([complete], _PROFILE)
    emit("cli-envelope", "native_valid", {"outcome": outcome})
    emit("browser-trace", "native_valid", {"events": ["open", "read"]})
    emit("screenshot", "native_valid", b"\x89PNG\r\n\x1a\n" + b"0" * 32)
    emit("network-log", "native_valid", {"requests": ["/api/v1/health"]})
    assert outcome["ok"] is True, outcome


CASES: dict[str, Callable[[], None]] = {
    "label_only": _label_only,
    "manifest_bypass": _manifest_bypass,
    "empty_all": _empty_all,
    "unknown_profile": _unknown_profile,
    "forged_receipts": _forged_receipts,
    "missing_child": _missing_child,
    "skipped_child": _skipped_child,
    "failed_child": _failed_child,
    "stale_hash": _stale_hash,
    "wrong_nonce": _wrong_nonce,
    "sibling_artifact": _sibling_artifact,
    "native_valid": _native_valid,
}
