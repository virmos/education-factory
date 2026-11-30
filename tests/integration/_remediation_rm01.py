from __future__ import annotations

from collections.abc import Callable

from scripts.competitive_evidence import (
    COMPONENT_VERIFIED,
    EXTERNAL_REQUIRED,
    PARTIAL_IMPLEMENTATION,
    VERIFICATION_REQUIRED,
    classify_task,
)
from scripts.qualify_competitive_mvc import (
    apply_supersession,
    build_supersession,
    promote_receipt_v2,
    resolve_selection,
)

ENTRIES = [
    {"parent_obligation": "CM34", "implementation_status": "VERIFICATION_REAUDIT_REQUIRED",
     "verification_status": "REOPEN_REQUIRED", "implementation_task": "T104",
     "verification_task": "T105", "reopen_implementation": False,
     "reason": "Common dispatcher did not enforce complete boundary/dependency proof",
     "current_effect": "not eligible for renewed acceptance until requalification"},
    {"parent_obligation": "CM25", "implementation_status": "EXTERNAL_REQUIRED",
     "verification_status": "REOPEN_REQUIRED", "implementation_task": "T077",
     "verification_task": "T078", "reopen_implementation": False,
     "reason": "Synthetic preparation cannot complete actual external verification",
     "current_effect": "external only"},
]
RECEIPTS = {"CM34": {"sha256": "a" * 64}, "CM25": {"sha256": "b" * 64}}


def _history() -> None:
    outcome = apply_supersession(RECEIPTS, ENTRIES)
    assert outcome["ok"] is True, outcome
    assert outcome["overlay"]["bytes_preserved"] is True, outcome
    by_obligation = {entry["parent_obligation"]: entry for entry in outcome["overlay"]["entries"]}
    assert by_obligation["CM34"]["original_receipt_sha256"] == "a" * 64, outcome
    assert by_obligation["CM25"]["original_receipt_sha256"] == "b" * 64, outcome
    mutated = apply_supersession(RECEIPTS, ENTRIES, mutate=True)
    assert mutated["ok"] is False, mutated
    assert mutated["reason"] == "HISTORICAL_RECEIPT_MUTATED", mutated
    overlay = build_supersession(ENTRIES, RECEIPTS)
    assert overlay["mass_uncheck_forbidden"] is True, overlay


def _partial() -> None:
    helper_only = classify_task(kind="I", helper_implemented=True, real_boundary_implemented=False,
                                real_boundary_verified=False, external_required=False,
                                verification_passed=True)
    assert helper_only == PARTIAL_IMPLEMENTATION, helper_only
    missing_boundary_v = classify_task(kind="V", helper_implemented=True, real_boundary_implemented=False,
                                       real_boundary_verified=False, external_required=False,
                                       verification_passed=False)
    assert missing_boundary_v == VERIFICATION_REQUIRED, missing_boundary_v
    executed_helper_e = classify_task(kind="E", helper_implemented=True, real_boundary_implemented=False,
                                      real_boundary_verified=False, external_required=False,
                                      verification_passed=True)
    assert executed_helper_e == COMPONENT_VERIFIED, executed_helper_e


def _external() -> None:
    external = classify_task(kind="V", helper_implemented=True, real_boundary_implemented=True,
                             real_boundary_verified=False, external_required=True,
                             verification_passed=False)
    assert external == EXTERNAL_REQUIRED, external
    catalog = {oid: {"required_children": [], "implementation_path": None, "source_manifest_sha256": None}
               for oid in ("CM25", "CM28", "CM34")}
    preparation = resolve_selection(purpose="preparation", evidence_level="COMPONENT", scope="SCHOOL",
                                    obligation="CM28", catalog=catalog)
    assert preparation["ok"] is True, preparation
    assert preparation["readiness_claim"] is False, preparation
    assert "CM28" in preparation["external_ids"], preparation


def _legacy() -> None:
    legacy = {"schema_version": "competitive-ai-claim-v1", "result": "AI_VERIFIED"}
    snapshot = dict(legacy)
    outcome = promote_receipt_v2(legacy)
    assert outcome["ok"] is False, outcome
    assert outcome["reason"] == "LEGACY_RECEIPT_UNQUALIFIED", outcome
    assert legacy == snapshot, "legacy bytes must remain unmodified"
    current = {"schema_version": "competitive-ai-claim-v2", "release": "release-1"}
    accepted = promote_receipt_v2(current, release="release-1")
    assert accepted["ok"] is True, accepted


CASES: dict[str, Callable[[], None]] = {
    "history": _history,
    "partial": _partial,
    "external": _external,
    "legacy": _legacy,
}
