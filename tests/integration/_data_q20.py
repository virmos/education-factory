from __future__ import annotations

import json
import os
import tempfile
from collections.abc import Callable
from pathlib import Path

from scripts.competitive_evidence import EXTERNAL_EVIDENCE_REQUIRED, evaluate_external_bundle
from scripts.qualify_competitive_mvc import (
    BLOCKED_EXTERNAL,
    DELEGATED_EXTERNAL,
    EXTERNAL_BY_SCOPE,
    SCOPES,
    build_status_overlay,
    load_catalog,
    qualify_school,
)
from scripts.verify_data_correctness_usability import (
    EVIDENCE_ROOT,
    audit_run,
    load_pack,
)
from tests.integration._data_harness import ARTIFACT_ENV, emit

FUNCTION = "test_frozen_qualification"
ROOT = Path(__file__).resolve().parents[2]
REQUIRED_LOCAL = [oid for oid in sorted(load_pack()[0]) if oid != "Q20"]


def _run_dir() -> Path:
    raw = os.environ.get(ARTIFACT_ENV)
    if raw:
        return Path(raw).parents[1]
    candidates = sorted((path for path in EVIDENCE_ROOT.glob("*") if path.is_dir()), reverse=True)
    for candidate in candidates:
        if all((candidate / f"{oid}.json").is_file() for oid in REQUIRED_LOCAL):
            return candidate
    return EVIDENCE_ROOT


def _identifiers(path: Path, key: str = "obligations") -> list[str]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    rows = payload[key] if key in payload else payload
    return sorted(row["id"] for row in rows)


def _e_o_cm_rm_audit() -> None:
    features = json.loads((ROOT / "feature_list.json").read_text(encoding="utf-8"))
    e_ids = sorted(feature["id"] for feature in features["features"])
    o_ids = _identifiers(ROOT / "specs/004-scoring-competitiveness/obligations.json")
    cm_ids = _identifiers(ROOT / "specs/005-competitive-mvc/obligations.json")
    cm_routes = sorted(route["obligation_id"] for route in features["feature005_routes"]["routes"])
    rm_ids = _identifiers(ROOT / "specs/005-competitive-mvc/remediation/obligations.json")
    q_ids = sorted(load_pack()[0])
    audit = {"E": len(e_ids), "O": len(o_ids), "CM": len(cm_ids), "CM_routes": len(cm_routes),
             "RM": len(rm_ids), "Q": len(q_ids)}
    emit("cli-envelope", "E_O_CM_RM_audit", audit)
    assert len(e_ids) == 30 and len(set(e_ids)) == 30, audit
    assert len(o_ids) == 36 and len(set(o_ids)) == 36, audit
    assert len(cm_ids) == 34 and cm_routes == cm_ids, audit
    assert len(rm_ids) == 16 and len(set(rm_ids)) == 16, audit
    assert q_ids == [f"Q{i:02}" for i in range(1, 22)], q_ids
    external = sorted(set(cm_ids) - set(SCOPES["LOCAL"]))
    assert external == ["CM25", "CM28", "CM29", "CM30", "CM31", "CM32", "CM33"], external


def _all_q_children() -> None:
    entries, children, _ = load_pack()
    bound = sorted(
        child for entry in entries.values() for child in entry.get("required_children", []))
    variant_ids = sorted(variant["id"] for rows in children.values() for variant in rows)
    emit("cli-envelope", "all_Q_children", {"obligations": len(entries), "children": len(bound)})
    assert len(entries) == 21, len(entries)
    assert len(bound) == 156, len(bound)
    assert bound == variant_ids, "child inventory mismatch"


def _native_local_complete() -> None:
    run_dir = _run_dir()
    audit = audit_run(run_dir)
    emit("cli-envelope", "native_local_complete", {"run": str(run_dir), "ok": audit["ok"],
                                                   "failed": audit["failed_obligations"][:8]})
    assert audit["ok"] is True, audit


def _missing_parent() -> None:
    with tempfile.TemporaryDirectory() as directory:
        outcome = audit_run(Path(directory))
        emit("cli-envelope", "missing_parent", {"failed": outcome["failed_obligations"][:4]})
        assert outcome["ok"] is False, outcome
        assert "Q01" in outcome["failed_obligations"], outcome
        assert outcome["reason"] == "ALL_DECLARED_PROFILES_INCOMPLETE", outcome


def _scope_separation() -> None:
    catalog = load_catalog()
    overlay = build_status_overlay(catalog, {})
    emit("cli-envelope", "scope_separation", {"local": len(SCOPES["LOCAL"]),
                                              "competitive": len(SCOPES["COMPETITIVE"]),
                                              "school": len(SCOPES["SCHOOL"])})
    assert len(SCOPES["LOCAL"]) == 27, SCOPES["LOCAL"]
    assert len(SCOPES["COMPETITIVE"]) == 28, SCOPES["COMPETITIVE"]
    assert len(SCOPES["SCHOOL"]) == 34, SCOPES["SCHOOL"]
    assert set(EXTERNAL_BY_SCOPE["COMPETITIVE"]) == {"CM25"}, EXTERNAL_BY_SCOPE
    assert overlay["local_selection_count"] == 27, overlay["local_selection"]
    assert overlay["whole_system_ready"] is False, overlay
    assert overlay["school_verdict"]["school_acceptance_claimed"] is False, overlay["school_verdict"]
    for field in ("authentic_qualified", "serving_authorized", "superiority_claim"):
        assert overlay[field] is False, (field, overlay)


def _manifest_drift() -> None:
    run_dir = _run_dir()
    source = run_dir / "Q01.json"
    with tempfile.TemporaryDirectory() as directory:
        target = Path(directory)
        if source.is_file():
            payload = json.loads(source.read_text(encoding="utf-8"))
            payload["input_sha256"] = {name: "0" * 64 for name in payload.get("input_sha256", {})}
            (target / "Q01.json").write_text(json.dumps(payload), encoding="utf-8")
        outcome = audit_run(target, obligations=["Q01"])
        emit("cli-envelope", "manifest_drift", {"outcome": outcome})
        assert outcome["ok"] is False, outcome
        assert outcome["obligations"][0]["reason"] in ("STALE_MANIFEST", "EVIDENCE_MISSING"), outcome


def _external_remains_blocked() -> None:
    absent = evaluate_external_bundle(None, purpose="SCHOOL", scope="SCHOOL")
    forged = evaluate_external_bundle({"actor_kind": "AI", "purpose": "SCHOOL", "scope": "SCHOOL",
                                       "bundle_sha256": "a" * 64}, purpose="SCHOOL", scope="SCHOOL")
    catalog = load_catalog()
    school = qualify_school([], catalog)
    emit("cli-envelope", "external_remains_blocked",
         {"absent": absent["reason"], "forged": forged["reason"], "school": school["reason"]})
    assert absent["ok"] is False and absent["reason"] == EXTERNAL_EVIDENCE_REQUIRED, absent
    assert forged["ok"] is False, forged
    assert school["result"] == BLOCKED_EXTERNAL, school
    assert school["result"] != DELEGATED_EXTERNAL, school
    assert school["school_acceptance_claimed"] is False, school


CASES: dict[str, Callable[[], None]] = {
    "E_O_CM_RM_audit": _e_o_cm_rm_audit,
    "all_Q_children": _all_q_children,
    "native_local_complete": _native_local_complete,
    "missing_parent": _missing_parent,
    "scope_separation": _scope_separation,
    "manifest_drift": _manifest_drift,
    "external_remains_blocked": _external_remains_blocked,
}
