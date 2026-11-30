from __future__ import annotations

import json
import os
from collections.abc import Callable
from pathlib import Path

from scripts.competitive_evidence import (
    DELEGATED_EXTERNAL,
    EXTERNAL_EVIDENCE_REQUIRED,
    EXTERNAL_VERIFIER_REJECTED,
    INVENTORY_MISMATCH,
    evaluate_external_bundle,
    reconcile_catalog_inventory,
)
from scripts.qualify_competitive_mvc import (
    resolve_selection,
    scope_qualification,
)


def _catalog(ids) -> dict:
    return {oid: {"required_children": [], "implementation_path": None, "source_manifest_sha256": None}
            for oid in ids}


def _emit(name: str, payload: dict) -> None:
    directory = os.environ.get("KHTN_REMEDIATION_ARTIFACTS")
    if not directory:
        return
    target = Path(directory)
    target.mkdir(parents=True, exist_ok=True)
    (target / f"cli-envelope__{name}.json").write_text(json.dumps(payload, default=str), encoding="utf-8")


def _local() -> None:
    catalog = _catalog(["CM01", "CM25", "CM28", "CM34"])
    outcome = resolve_selection(purpose="qualification", evidence_level="INTEGRATED", scope="LOCAL",
                                obligation=None, catalog=catalog)
    assert outcome["ok"] is True, outcome
    assert outcome["readiness_claim"] is True, outcome
    assert outcome["external_ids"] == [], outcome
    wrong = resolve_selection(purpose="qualification", evidence_level="COMPONENT", scope="LOCAL",
                              obligation=None, catalog=catalog)
    assert wrong["ok"] is False and wrong["reason"] == "QUALIFICATION_REQUIRES_INTEGRATED", wrong
    component = [{"obligation_id": "CM01", "child_id": "CM01.valid_ai_receipt",
                  "result": "COMPONENT_VERIFIED", "source_manifest_sha256": None}]
    verdict = scope_qualification(scope="LOCAL", receipts=component, catalog=catalog)
    assert verdict["result"] != "AI_ENGINEERING_READY", verdict
    _emit("local", {"selected": outcome["selected_ids"], "readiness_claim": outcome["readiness_claim"]})


def _selector_consistency() -> None:
    catalog = _catalog(["CM25", "CM28", "CM34"])
    single = resolve_selection(purpose="qualification", evidence_level="INTEGRATED", scope="SCHOOL",
                               obligation="CM28", catalog=catalog)
    assert single["ok"] is True and single["readiness_claim"] is False, single
    assert "CM28" in single["external_ids"], single
    synthetic = [{"obligation_id": "CM28", "child_id": "CM28.ai_packet", "result": "AI_VERIFIED",
                  "source_manifest_sha256": None}]
    verdict = scope_qualification(scope="SCHOOL", receipts=synthetic, catalog=catalog)
    assert verdict["result"] != "DELEGATED_EXTERNAL", verdict
    assert "CM28" in verdict["external_ids"], verdict
    assert "CM28" not in verdict["local_verdict"].get("evidenced_ids", []), verdict
    assert verdict["external_verdicts"]["CM28"]["reason"] == EXTERNAL_EVIDENCE_REQUIRED, verdict
    _emit("selector", {"external_ids": single["external_ids"], "verdict": verdict["result"]})


def _external_missing() -> None:
    outcome = evaluate_external_bundle(None, purpose="SCHOOL", scope="SCHOOL")
    assert outcome["ok"] is False and outcome["reason"] == EXTERNAL_EVIDENCE_REQUIRED, outcome
    assert outcome["exit_code"] == 4, outcome
    local = evaluate_external_bundle(None, purpose="SCHOOL", scope="LOCAL")
    assert local["reason"] == EXTERNAL_EVIDENCE_REQUIRED, local


def _external_rejected() -> None:
    valid = {"actor_kind": "EXTERNAL_AUTHORIZED", "purpose": "SCHOOL", "scope": "SCHOOL",
             "bundle_sha256": "a" * 64, "expires_epoch": 1000}
    assert evaluate_external_bundle(valid, purpose="SCHOOL", scope="SCHOOL",
                                    now_epoch=500)["ok"] is True, valid
    assert evaluate_external_bundle(valid, purpose="SCHOOL", scope="SCHOOL",
                                    now_epoch=2000)["reason"] == EXTERNAL_VERIFIER_REJECTED
    wrong_purpose = dict(valid, purpose="COMPETITIVE")
    assert evaluate_external_bundle(wrong_purpose, purpose="SCHOOL", scope="SCHOOL",
                                    now_epoch=500)["reason"] == EXTERNAL_VERIFIER_REJECTED
    caller = dict(valid, caller_declared_authentic=True)
    assert evaluate_external_bundle(caller, purpose="SCHOOL", scope="SCHOOL",
                                    now_epoch=500)["reason"] == EXTERNAL_VERIFIER_REJECTED
    untrusted = dict(valid, actor_kind="AI")
    assert evaluate_external_bundle(untrusted, purpose="SCHOOL", scope="SCHOOL",
                                    now_epoch=500)["reason"] == EXTERNAL_VERIFIER_REJECTED
    delegated = evaluate_external_bundle(valid, purpose="SCHOOL", scope="SCHOOL", now_epoch=500)
    assert delegated["result"] == DELEGATED_EXTERNAL, delegated


def _catalog_duplicates() -> None:
    expected = {"children": ["CM01.a", "CM01.b"], "catalog_sha256": "d" * 64}
    duplicate = {"children": ["CM01.a", "CM01.a"], "catalog_sha256": "d" * 64}
    outcome = reconcile_catalog_inventory(duplicate, expected)
    assert outcome["ok"] is False and outcome["reason"] == INVENTORY_MISMATCH, outcome
    missing = {"children": ["CM01.a"], "catalog_sha256": "d" * 64}
    assert reconcile_catalog_inventory(missing, expected)["reason"] == INVENTORY_MISMATCH
    control = reconcile_catalog_inventory(expected, expected)
    assert control["ok"] is True, control


CASES: dict[str, Callable[[], None]] = {
    "local": _local,
    "selector_consistency": _selector_consistency,
    "external_missing": _external_missing,
    "external_rejected": _external_rejected,
    "catalog_duplicates": _catalog_duplicates,
}

CONTROLS: dict[str, dict] = {
    "RM15.local": {"executed": True, "rejected_reason": "QUALIFICATION_REQUIRES_INTEGRATED",
                   "nearest_passed": True},
    "RM15.selector_consistency": {"executed": True, "rejected_reason": "BLOCKED_EXTERNAL",
                                  "nearest_passed": True},
    "RM15.external_missing": {"executed": True, "rejected_reason": EXTERNAL_EVIDENCE_REQUIRED,
                              "nearest_passed": True},
    "RM15.external_rejected": {"executed": True, "rejected_reason": EXTERNAL_VERIFIER_REJECTED,
                               "nearest_passed": True},
    "RM15.catalog_duplicates": {"executed": True, "rejected_reason": INVENTORY_MISMATCH,
                                "nearest_passed": True},
}
