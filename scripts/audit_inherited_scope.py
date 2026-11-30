from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PARENT_PACK = ROOT / "specs/005-competitive-mvc"
REMEDIATION_PACK = PARENT_PACK / "remediation"

CM03_REQUIRED = {
    "attempts_per_path": 1000,
    "clauses": (1, 4, 16, 64),
    "criteria": (1, 4, 8),
    "concurrency": (1, 4, 8),
    "cold_starts": 30,
}

INHERITED_CM = [f"CM{i:02}" for i in range(1, 35)]
INHERITED_VARIANTS = 14


def load_parent_catalog() -> dict:
    variants = json.loads((PARENT_PACK / "scenario-variants.json").read_text(encoding="utf-8"))["variants"]
    parents: dict[str, list[str]] = {}
    for variant in variants:
        parents.setdefault(variant["parent"], []).append(variant["id"])
    return {"schema_version": "inherited-scope-v1", "parents": parents,
            "child_count": len(variants), "parent_count": len(parents)}


def audit_children(catalog: Mapping[str, object], *, evidence: Mapping[str, object],
                   gaps: Mapping[str, str] | None = None) -> dict:
    parents = catalog.get("parents", {})
    gaps = gaps or {}
    evidenced, unresolved, named_gaps = [], [], []
    seen: set[str] = set()
    for parent, children in parents.items():
        for child in children:
            if child in seen:
                return {"ok": False, "reason": "DUPLICATE_AUDIT_CHILD", "child": child}
            seen.add(child)
            if child in evidence:
                record = evidence[child]
                if record.get("profile_ok") is True and record.get("fresh") is True:
                    evidenced.append(child)
                else:
                    unresolved.append({"child": child, "reason": "STALE_OR_INSUFFICIENT"})
            elif child in gaps:
                named_gaps.append({"child": child, "reason": gaps[child]})
            else:
                unresolved.append({"child": child, "reason": "NO_EVIDENCE"})
    return {"ok": True, "evidenced": sorted(evidenced), "gaps": sorted(named_gaps, key=lambda row: row["child"]),
            "unresolved": sorted(unresolved, key=lambda row: row["child"]),
            "audited": sorted(seen), "complete": not unresolved}


def detect_scope_shrink(required: Sequence[str], audited: Sequence[str]) -> dict:
    required_set, audited_set = set(required), set(audited)
    missing = sorted(required_set - audited_set)
    extra = sorted(audited_set - required_set)
    if missing or extra:
        return {"ok": False, "reason": "SCOPE_SHRINK", "missing": missing, "extra": extra}
    return {"ok": True, "count": len(required_set)}


def audit_runtime(child: str, actual: Mapping[str, object]) -> dict:
    if child != "CM03.runtime":
        return {"ok": False, "reason": "UNKNOWN_RUNTIME_CHILD", "child": child}
    attempts = int(actual.get("attempts_per_path", 0))
    clauses = tuple(sorted(int(value) for value in actual.get("clauses", ())))
    criteria = tuple(sorted(int(value) for value in actual.get("criteria", ())))
    concurrency = tuple(sorted(int(value) for value in actual.get("concurrency", ())))
    cold_starts = int(actual.get("cold_starts", 0))
    finite = bool(actual.get("costs_finite", False))
    if attempts < CM03_REQUIRED["attempts_per_path"]:
        return {"ok": False, "reason": "ATTEMPTS_BELOW_FROZEN", "observed": attempts}
    if clauses != tuple(sorted(CM03_REQUIRED["clauses"])):
        return {"ok": False, "reason": "CLAUSE_INVENTORY_MISMATCH", "observed": clauses}
    if criteria != tuple(sorted(CM03_REQUIRED["criteria"])):
        return {"ok": False, "reason": "CRITERIA_INVENTORY_MISMATCH", "observed": criteria}
    if concurrency != tuple(sorted(CM03_REQUIRED["concurrency"])):
        return {"ok": False, "reason": "CONCURRENCY_INVENTORY_MISMATCH", "observed": concurrency}
    if cold_starts < CM03_REQUIRED["cold_starts"]:
        return {"ok": False, "reason": "COLD_START_BELOW_FROZEN", "observed": cold_starts}
    if not finite:
        return {"ok": False, "reason": "NONFINITE_COST"}
    return {"ok": True, "child": child}


def audit_model_transport(execution: Mapping[str, object]) -> dict:
    if execution.get("fixture_authorized") is True and execution.get("actual_invocation") is not True:
        return {"ok": False, "reason": "FIXTURE_AUTHORITY_NOT_REAL", "detail": dict(execution)}
    if execution.get("actual_invocation") is not True:
        return {"ok": False, "reason": "MODEL_TRANSPORT_ABSENT", "detail": dict(execution)}
    if not execution.get("model_identity"):
        return {"ok": False, "reason": "MODEL_IDENTITY_ABSENT"}
    return {"ok": True, "model_identity": execution.get("model_identity")}


def audit_ops(events: Sequence[Mapping[str, object]]) -> dict:
    for event in events:
        if event.get("delivered") is True and event.get("actual_channel") is not True:
            return {"ok": False, "reason": "DICTIONARY_DELIVERY_NOT_REAL", "event": dict(event)}
        if event.get("restored") is True and event.get("prior_artifact_available") is not True:
            return {"ok": False, "reason": "RESTORE_WITHOUT_PRIOR_ARTIFACT", "event": dict(event)}
    return {"ok": True, "events": len(events)}


def register_escape(gaps: dict, child: str, mapping: Mapping[str, object]) -> dict:
    if not mapping.get("evaluator_task") or not mapping.get("implementation_task") or not mapping.get("verification_task"):
        return {"ok": False, "reason": "INCOMPLETE_EIV_MAPPING", "child": child}
    gaps[child] = mapping.get("reason", "NEWLY_DISCOVERED_GAP")
    return {"ok": True, "child": child, "mapping": dict(mapping)}
