from __future__ import annotations

import hashlib
from collections.abc import Callable

from scripts.qualify_competitive_mvc import (
    AI_ENGINEERING_READY,
    AI_VERIFIED,
    AUTHENTIC_A1_A6_EVIDENCE_REQUIRED,
    BLOCKED,
    BLOCKED_EXTERNAL,
    FABRICATED_EXTERNAL_EVIDENCE_FORBIDDEN,
    LOCAL_IDS,
    MISSING_CHILD,
    REJECTED,
    SCOPE_MIX,
    STALE,
    STALE_MANIFEST,
    qualify_school,
    reconcile_all,
    reconcile_scope,
)


def _digest(tag):
    return hashlib.sha256(tag.encode("utf-8")).hexdigest()


def _catalog():
    return {
        "CM01": {
            "required_children": ["CM01.valid_ai_receipt", "CM01.human_relabel"],
            "source_manifest_sha256": _digest("CM01"),
        },
        "CM02": {
            "required_children": ["CM02.valid_pair"],
            "source_manifest_sha256": _digest("CM02"),
        },
        "CM25": {
            "required_children": ["CM25.paired_inventory"],
            "source_manifest_sha256": _digest("CM25"),
        },
        "CM28": {
            "required_children": ["CM28.ai_packet", "CM28.missing_rights"],
            "source_manifest_sha256": _digest("CM28"),
        },
    }


def _receipt(obligation_id, child_id, manifest, *, result=AI_VERIFIED,
             actor_kind="AI", claim_scope="LOCAL_SYNTHETIC"):
    return {
        "obligation_id": obligation_id,
        "child_id": child_id,
        "result": result,
        "source_manifest_sha256": manifest,
        "actor_kind": actor_kind,
        "claim_scope": claim_scope,
    }


def _complete_local(catalog, overrides=None):
    overrides = overrides or {}
    receipts = []
    for oid, entry in catalog.items():
        if oid not in LOCAL_IDS:
            continue
        manifest = overrides.get(oid, entry["source_manifest_sha256"])
        for child in entry["required_children"]:
            receipts.append(_receipt(oid, child, manifest))
    return receipts


def _missing_child():
    catalog = _catalog()
    partial = [_receipt("CM01", "CM01.valid_ai_receipt", _digest("CM01"))]
    blocked = reconcile_scope("LOCAL", partial, catalog)
    assert blocked["result"] == BLOCKED, blocked
    assert blocked["reason"] == MISSING_CHILD, blocked
    assert blocked["ready"] is False, blocked
    assert "CM01.human_relabel" in blocked["missing_children"], blocked
    assert "CM02" in blocked["missing_obligations"], blocked
    control = reconcile_scope("LOCAL", _complete_local(catalog), catalog)
    assert control["result"] == AI_ENGINEERING_READY, control
    assert control["ready"] is True, control
    assert control["missing_children"] == [], control
    assert control["selected_ids"] == control["executed_ids"] == control["evidenced_ids"], control


def _stale_manifest():
    catalog = _catalog()
    control = reconcile_scope("LOCAL", _complete_local(catalog), catalog)
    assert control["result"] == AI_ENGINEERING_READY, control
    stale = _complete_local(catalog, {"CM02": _digest("CM02-changed")})
    result = reconcile_scope("LOCAL", stale, catalog)
    assert result["result"] == STALE, result
    assert result["reason"] == STALE_MANIFEST, result
    assert result["ready"] is False, result
    assert result["stale"][0]["obligation_id"] == "CM02", result
    assert result["stale"][0]["observed_manifest_sha256"] == _digest("CM02-changed"), result


def _scope_mix():
    catalog = _catalog()
    local = _complete_local(catalog)
    cm25 = _receipt("CM25", "CM25.paired_inventory", _digest("CM25"))
    mixed = reconcile_scope("LOCAL", local + [cm25], catalog)
    assert mixed["result"] == REJECTED, mixed
    assert mixed["reason"] == SCOPE_MIX, mixed
    assert mixed["ready"] is False, mixed
    assert "CM25" in mixed["foreign_obligations"], mixed
    competitive = reconcile_scope("COMPETITIVE", local + [cm25], catalog)
    assert competitive["result"] == AI_ENGINEERING_READY, competitive
    assert competitive["scope"] == "COMPETITIVE", competitive
    assert competitive["ready"] is True, competitive


def _all_local():
    catalog = _catalog()
    local = _complete_local(catalog)
    outcome = reconcile_all({"LOCAL": local}, catalog)
    assert outcome["local_readiness"] is True, outcome
    assert outcome["scope_verdicts"]["LOCAL"]["result"] == AI_ENGINEERING_READY, outcome
    assert outcome["scope_verdicts"]["LOCAL"]["identity_exact"] is True, outcome
    assert outcome["competitor_verdict"] != AI_ENGINEERING_READY, outcome
    assert outcome["school_verdict"] == BLOCKED_EXTERNAL, outcome
    assert outcome["scope_separated"] is True, outcome
    for field in ("authentic_qualified", "serving_authorized", "superiority_claim"):
        assert outcome[field] is False, outcome
    empty = reconcile_scope("LOCAL", [], catalog)
    assert empty["result"] == BLOCKED, empty
    assert empty["reason"] == MISSING_CHILD, empty


def _school_rejection_control():
    catalog = _catalog()
    local = _complete_local(catalog)
    absent = qualify_school([], catalog)
    assert absent["result"] == BLOCKED_EXTERNAL, absent
    assert absent["reason"] == AUTHENTIC_A1_A6_EVIDENCE_REQUIRED, absent
    assert absent["school_acceptance_claimed"] is False, absent
    assert "CM28" in absent["missing"], absent
    forged = _receipt(
        "CM28", "CM28.ai_packet", _digest("CM28"),
        actor_kind="AI", claim_scope="LOCAL_SYNTHETIC",
    )
    rejected = qualify_school([forged], catalog)
    assert rejected["result"] == REJECTED, rejected
    assert rejected["reason"] == FABRICATED_EXTERNAL_EVIDENCE_FORBIDDEN, rejected
    assert rejected["school_acceptance_claimed"] is False, rejected
    assert rejected["authentic_qualified"] is False, rejected
    outcome = reconcile_all({"LOCAL": local, "SCHOOL": []}, catalog)
    assert outcome["local_readiness"] is True, outcome
    assert outcome["school_verdict"] == BLOCKED_EXTERNAL, outcome
    assert outcome["scope_verdicts"]["SCHOOL"]["school_acceptance_claimed"] is False, outcome


CASES: dict[str, Callable[[], None]] = {
    "missing_child": _missing_child,
    "stale_manifest": _stale_manifest,
    "scope_mix": _scope_mix,
    "all_local": _all_local,
    "school_rejection_control": _school_rejection_control,
}
