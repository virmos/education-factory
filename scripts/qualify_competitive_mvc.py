from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from scripts.competitive_evidence import (
    EXTERNAL_EVIDENCE_REQUIRED,
    accept as _accept,
    apply_supersession,
    build_supersession,
    classify_task,
    evaluate_boundary,
    evaluate_external_bundle,
    is_sha256,
    promote_receipt_v2,
    reconcile_catalog_inventory,
    reconcile_final,
    reject as _reject,
    validate_artifact,
)

__all__ = [
    "EXTERNAL_EVIDENCE_REQUIRED",
    "apply_supersession",
    "build_supersession",
    "classify_task",
    "evaluate_external_bundle",
    "promote_receipt_v2",
    "reconcile_catalog_inventory",
    "reconcile_final",
    "resolve_selection",
    "scope_qualification",
]

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "specs/005-competitive-mvc"
SCHEMA_VERSION = "competitive-mvc-qualifier-v1"

PURPOSES = ("preparation", "qualification")
EVIDENCE_LEVELS = ("COMPONENT", "INTEGRATED")
SELECTION_SCOPES = ("LOCAL", "COMPETITIVE", "SCHOOL")

LOCAL_IDS = [f"CM{i:02}" for i in range(1, 25)] + ["CM26", "CM27", "CM34"]
COMPETITIVE_EXTRA = ["CM25"]
SCHOOL_EXTRA = ["CM28", "CM29", "CM30", "CM31", "CM32", "CM33"]
SCOPES = {"LOCAL": LOCAL_IDS, "COMPETITIVE": LOCAL_IDS + COMPETITIVE_EXTRA,
          "SCHOOL": LOCAL_IDS + COMPETITIVE_EXTRA + SCHOOL_EXTRA}
EXTERNAL_BY_SCOPE = {"LOCAL": frozenset(), "COMPETITIVE": frozenset({"CM25"}),
                     "SCHOOL": frozenset({"CM25", *SCHOOL_EXTRA})}

FAILURE_RATE_LIMIT = 0.01
LATENCY_SLO_MULTIPLIER = 2.0
MIN_WINDOW_ATTEMPTS = 100
REQUIRED_STOP_WINDOWS = 2

CONTINUE = "CONTINUE"
PAUSE = "PAUSE"
STOP = "STOP"
INSUFFICIENT_DATA = "INSUFFICIENT_DATA"
AUTHORITY_STOP = "AUTHORITY_STOP"
FAILURE_WINDOW_REASON = "FAILURE_WINDOWS"
LATENCY_WINDOW_REASON = "LATENCY_WINDOWS"
ALERT_NOT_DELIVERED = "ALERT_NOT_DELIVERED"
PRIOR_ARTIFACT_UNAVAILABLE = "PRIOR_ARTIFACT_UNAVAILABLE"
MANUAL_PATH_UNAVAILABLE = "MANUAL_PATH_UNAVAILABLE"

AI_VERIFIED = "AI_VERIFIED"
AI_ENGINEERING_READY = "AI_ENGINEERING_READY"
BLOCKED = "BLOCKED"
STALE = "STALE"
REJECTED = "REJECTED"
BLOCKED_EXTERNAL = "BLOCKED_EXTERNAL"
DELEGATED_EXTERNAL = "DELEGATED_EXTERNAL"

MISSING_CHILD = "MISSING_CHILD"
STALE_MANIFEST = "STALE_MANIFEST"
SCOPE_MIX = "SCOPE_MIX"
CHILD_NOT_VERIFIED = "CHILD_NOT_VERIFIED"
UNKNOWN_OBLIGATION = "UNKNOWN_OBLIGATION"
EMPTY_SCOPE = "EMPTY_SCOPE"
AUTHENTIC_A1_A6_EVIDENCE_REQUIRED = "AUTHENTIC_A1_A6_EVIDENCE_REQUIRED"
FABRICATED_EXTERNAL_EVIDENCE_FORBIDDEN = "FABRICATED_EXTERNAL_EVIDENCE_FORBIDDEN"
SCHOOL_ACCEPTANCE_DELEGATED = "SCHOOL_ACCEPTANCE_DELEGATED"
SCOPE_COMPLETE = "SCOPE_COMPLETE"

EXTERNAL_ACTOR_KINDS = {"HUMAN", "EXTERNAL_AUTHORIZED"}
EXTERNAL_CLAIM_SCOPES = {"HUMAN_FIELD", "VENDOR", "SCHOOL", "PRODUCTION"}
MONITORING_CHILDREN = ("authority_stop", "failure_windows", "latency_windows",
                       "insufficient_data", "alert_delivery", "rollback")


def file_digest(path):
    if not path:
        return None
    candidate = Path(path)
    if not candidate.is_absolute():
        candidate = ROOT / candidate
    return hashlib.sha256(candidate.read_bytes()).hexdigest() if candidate.is_file() else None


def load_catalog(pack=None, *, source_hashes=None):
    root = Path(pack) if pack is not None else PACK
    obligations = json.loads((root / "obligations.json").read_text())["obligations"]
    hashes = source_hashes or {}
    catalog = {}
    for entry in obligations:
        oid = entry["id"]
        digest = hashes.get(oid)
        if digest is None:
            digest = file_digest(entry.get("implementation_path"))
        catalog[oid] = {"required_children": sorted(entry.get("required_children", [])),
                        "implementation_path": entry.get("implementation_path"),
                        "source_manifest_sha256": digest}
    return catalog


def evaluate_authority(events):
    unauthorized = [event.get("kind", "UNKNOWN_AUTHORITY_EVENT")
                    for event in (events or []) if event.get("authorized") is not True]
    if unauthorized:
        return {"action": STOP, "reason": AUTHORITY_STOP, "unauthorized": unauthorized}
    return {"action": CONTINUE, "reason": "AUTHORITY_CLEAR", "unauthorized": []}


def evaluate_resilience(windows, *, slo_ms):
    records = []
    qualifying = failure_streak = latency_streak = max_failure = max_latency = 0
    for window in windows or []:
        attempts = int(window.get("attempts", 0))
        failures = int(window.get("failures", 0))
        p95 = window.get("p95_ms")
        sufficient = attempts >= MIN_WINDOW_ATTEMPTS
        qualifying += 1 if sufficient else 0
        rate = (failures / attempts) if attempts else None
        over_failure = sufficient and rate is not None and rate > FAILURE_RATE_LIMIT
        over_latency = (sufficient and p95 is not None
                        and float(p95) > LATENCY_SLO_MULTIPLIER * float(slo_ms))
        failure_streak = failure_streak + 1 if over_failure else 0
        latency_streak = latency_streak + 1 if over_latency else 0
        max_failure = max(max_failure, failure_streak)
        max_latency = max(max_latency, latency_streak)
        records.append({"attempts": attempts, "failures": failures, "failure_rate": rate, "p95_ms": p95,
                        "sufficient": sufficient, "over_failure": over_failure,
                        "over_latency": over_latency})
    insufficient = qualifying < REQUIRED_STOP_WINDOWS
    if insufficient:
        action, reason = INSUFFICIENT_DATA, INSUFFICIENT_DATA
    elif max_failure >= REQUIRED_STOP_WINDOWS:
        action, reason = PAUSE, FAILURE_WINDOW_REASON
    elif max_latency >= REQUIRED_STOP_WINDOWS:
        action, reason = PAUSE, LATENCY_WINDOW_REASON
    else:
        action, reason = CONTINUE, "SUSTAINED_HEALTH"
    return {"action": action, "reason": reason, "windows": records, "qualifying_windows": qualifying,
            "insufficient": insufficient, "failure_streak": max_failure, "latency_streak": max_latency,
            "thresholds": {"failure_rate_limit": FAILURE_RATE_LIMIT,
                           "latency_slo_multiplier": LATENCY_SLO_MULTIPLIER,
                           "min_window_attempts": MIN_WINDOW_ATTEMPTS,
                           "required_stop_windows": REQUIRED_STOP_WINDOWS}}


def monitoring_decision(windows, *, slo_ms, authority_events=()):
    authority = evaluate_authority(authority_events)
    if authority["action"] == STOP:
        return {"action": STOP, "reason": authority["reason"], "stop_class": "AUTHORITY",
                "authority": authority, "resilience": None}
    resilience = evaluate_resilience(windows, slo_ms=slo_ms)
    stop_class = None if resilience["action"] == CONTINUE else "THRESHOLD"
    return {"action": resilience["action"], "reason": resilience["reason"], "stop_class": stop_class,
            "authority": authority, "resilience": resilience}


class LocalAlertSink:
    def __init__(self, sink_id="local-ops-sink"):
        self.sink_id = sink_id
        self.deliveries = []

    def deliver(self, alert):
        receipt = {"sink_id": self.sink_id, "channel": "LOCAL_TEST_SINK", "delivered": True,
                   "alert_id": alert["alert_id"], "action": alert["action"],
                   "reason": alert["reason"], "sequence": len(self.deliveries) + 1}
        self.deliveries.append(receipt)
        return receipt


def build_alert(decision, *, artifact_id=None):
    if decision["action"] not in (STOP, PAUSE):
        return None
    material = f'{decision["action"]}|{decision["reason"]}|{artifact_id or "none"}'
    return {"alert_id": "alert-" + hashlib.sha256(material.encode("utf-8")).hexdigest()[:12],
            "action": decision["action"], "reason": decision["reason"],
            "artifact_id": artifact_id, "local_only": True}


def deliver_alert(sink, alert):
    if sink is None or alert is None:
        return {"delivered": False, "reason": ALERT_NOT_DELIVERED, "channel": None}
    return sink.deliver(alert)


def close_operations(decision, *, sink=None, artifact_id=None):
    if decision["action"] not in (STOP, PAUSE):
        return {"closed": False, "reason": "NO_STOP_DECISION", "active": True}
    alert = build_alert(decision, artifact_id=artifact_id)
    delivery = deliver_alert(sink, alert)
    if not delivery.get("delivered"):
        return {"closed": False, "reason": ALERT_NOT_DELIVERED, "active": True,
                "alert": alert, "delivery": delivery}
    return {"closed": True, "reason": decision["reason"], "action": decision["action"],
            "active": False, "alert": alert, "delivery": delivery}


def restore_prior_path(*, artifacts, prior_id, current_id, manual_path, evidence):
    if prior_id not in artifacts:
        return {"restored": False, "reason": PRIOR_ARTIFACT_UNAVAILABLE,
                "manual_path_active": False, "historical_evidence_preserved": False}
    if not manual_path:
        return {"restored": False, "reason": MANUAL_PATH_UNAVAILABLE,
                "manual_path_active": False, "historical_evidence_preserved": False}
    retained = list(evidence or [])
    if current_id and current_id not in retained:
        retained.append(current_id)
    return {"restored": True, "active_artifact_id": prior_id, "active_artifact": artifacts[prior_id],
            "manual_path": manual_path, "manual_path_active": True,
            "retained_artifact_ids": retained, "historical_evidence_preserved": True,
            "superseded_artifact_id": current_id}


def monitoring_readiness(results):
    present = {name for name, value in (results or {}).items() if value}
    missing = sorted(set(MONITORING_CHILDREN) - present)
    return {"ready": not missing, "missing": missing, "required": sorted(MONITORING_CHILDREN)}


def _selected_ids(scope, catalog):
    allowed = set(SCOPES[scope])
    return sorted(oid for oid in catalog if oid in allowed)


def _child_ids(receipts):
    return {receipt.get("child_id") for receipt in receipts}


def _scan_receipts(by_obligation, catalog):
    stale, unverified = [], []
    for oid, rows in by_obligation.items():
        expected = catalog[oid]["source_manifest_sha256"]
        for row in rows:
            observed = row.get("source_manifest_sha256")
            if expected is None or observed != expected:
                stale.append({"obligation_id": oid, "child_id": row.get("child_id"),
                              "expected_manifest_sha256": expected,
                              "observed_manifest_sha256": observed})
            if row.get("result") != AI_VERIFIED:
                unverified.append({"obligation_id": oid, "child_id": row.get("child_id"),
                                   "result": row.get("result")})
    return stale, unverified


def _evidenced_ids(selected, by_obligation, catalog):
    evidenced = []
    for oid in selected:
        rows = by_obligation.get(oid, [])
        required = set(catalog[oid]["required_children"])
        expected = catalog[oid]["source_manifest_sha256"]
        if not required or expected is None or _child_ids(rows) != required:
            continue
        if all(row.get("result") == AI_VERIFIED and row.get("source_manifest_sha256") == expected
               for row in rows):
            evidenced.append(oid)
    return sorted(evidenced)


def reconcile_scope(scope, receipts, catalog):
    if scope not in SCOPES:
        raise ValueError(f"unknown scope {scope!r}")
    selected = _selected_ids(scope, catalog)
    selected_set = set(selected)
    by_obligation = {}
    unknown = []
    for receipt in list(receipts or []):
        oid = receipt.get("obligation_id")
        if oid not in catalog:
            unknown.append(oid)
            continue
        by_obligation.setdefault(oid, []).append(receipt)
    foreign = sorted(oid for oid in by_obligation if oid not in selected_set)
    missing_obligations, missing_children = [], []
    for oid in selected:
        rows = by_obligation.get(oid, [])
        if not rows:
            missing_obligations.append(oid)
            missing_children.extend(catalog[oid]["required_children"])
            continue
        present = _child_ids(rows)
        missing_children.extend(child for child in catalog[oid]["required_children"]
                                if child not in present)
    stale, unverified = _scan_receipts(by_obligation, catalog)
    executed_ids = sorted(by_obligation)
    evidenced_ids = _evidenced_ids(selected, by_obligation, catalog)
    if not selected:
        result, reason, ready = REJECTED, EMPTY_SCOPE, False
    elif unknown:
        result, reason, ready = REJECTED, UNKNOWN_OBLIGATION, False
    elif foreign:
        result, reason, ready = REJECTED, SCOPE_MIX, False
    elif missing_children or missing_obligations:
        result, reason, ready = BLOCKED, MISSING_CHILD, False
    elif stale:
        result, reason, ready = STALE, STALE_MANIFEST, False
    elif unverified:
        result, reason, ready = REJECTED, CHILD_NOT_VERIFIED, False
    elif executed_ids != selected or evidenced_ids != selected:
        result, reason, ready = BLOCKED, MISSING_CHILD, False
    else:
        result, reason, ready = AI_ENGINEERING_READY, SCOPE_COMPLETE, True
    return {"scope": scope, "result": result, "reason": reason, "ready": ready,
            "selected_ids": selected, "executed_ids": executed_ids, "evidenced_ids": evidenced_ids,
            "identity_exact": executed_ids == selected and evidenced_ids == selected,
            "missing_children": sorted(missing_children),
            "missing_obligations": sorted(missing_obligations), "stale": stale, "unverified": unverified,
            "foreign_obligations": foreign, "unknown_obligations": sorted(set(unknown)),
            "claim_scope": "LOCAL_SYNTHETIC", "authentic_qualified": False,
            "serving_authorized": False, "superiority_claim": False}


def qualify_school(school_receipts, catalog):
    external = set(EXTERNAL_BY_SCOPE["SCHOOL"])
    selected = sorted(oid for oid in catalog if oid in external)
    rows = list(school_receipts or [])
    forged = [{"obligation_id": row.get("obligation_id"), "child_id": row.get("child_id"),
               "actor_kind": row.get("actor_kind"), "claim_scope": row.get("claim_scope")}
              for row in rows
              if row.get("actor_kind") not in EXTERNAL_ACTOR_KINDS
              or row.get("claim_scope") not in EXTERNAL_CLAIM_SCOPES]
    base = {"scope": "SCHOOL", "selected_ids": selected, "school_acceptance_claimed": False,
            "authentic_qualified": False, "serving_authorized": False, "superiority_claim": False}
    if forged:
        base.update({"result": REJECTED, "reason": FABRICATED_EXTERNAL_EVIDENCE_FORBIDDEN,
                     "forged": forged, "missing": selected})
        return base
    if not selected:
        base.update({"result": BLOCKED_EXTERNAL, "reason": EMPTY_SCOPE, "forged": [], "missing": []})
        return base
    covered = {row.get("obligation_id") for row in rows if row.get("result") == AI_VERIFIED}
    missing = [oid for oid in selected if oid not in covered]
    if missing:
        base.update({"result": BLOCKED_EXTERNAL, "reason": AUTHENTIC_A1_A6_EVIDENCE_REQUIRED,
                     "forged": [], "missing": missing})
        return base
    base.update({"result": DELEGATED_EXTERNAL, "reason": SCHOOL_ACCEPTANCE_DELEGATED,
                 "forged": [], "missing": []})
    return base


def reconcile_all(receipts_by_scope, catalog):
    supplied = receipts_by_scope or {}
    verdicts = {scope: reconcile_scope(scope, supplied.get(scope, []), catalog)
                for scope in ("LOCAL", "COMPETITIVE")}
    verdicts["SCHOOL"] = qualify_school(supplied.get("SCHOOL", []), catalog)
    seen = {}
    for scope, receipts in supplied.items():
        for receipt in receipts:
            seen.setdefault(receipt.get("obligation_id"), set()).add(scope)
    scope_separated = all(len(scopes) == 1 for scopes in seen.values())
    return {"schema_version": SCHEMA_VERSION, "scope_verdicts": verdicts,
            "local_readiness": verdicts["LOCAL"]["result"] == AI_ENGINEERING_READY,
            "scope_separated": scope_separated, "competitor_verdict": verdicts["COMPETITIVE"]["result"],
            "school_verdict": verdicts["SCHOOL"]["result"], "school_acceptance_claimed": False,
            "authentic_qualified": False, "serving_authorized": False, "superiority_claim": False}


def resolve_selection(*, purpose, evidence_level, scope, obligation, catalog):
    if purpose not in PURPOSES or evidence_level not in EVIDENCE_LEVELS or scope not in SELECTION_SCOPES:
        return _reject("INVALID_DIMENSION")
    if purpose == "qualification" and evidence_level != "INTEGRATED":
        return _reject("QUALIFICATION_REQUIRES_INTEGRATED")
    if obligation:
        if obligation not in catalog:
            return _reject(UNKNOWN_OBLIGATION)
        selected = [obligation]
    else:
        selected = _selected_ids(scope, catalog)
    external = sorted(oid for oid in selected if oid in EXTERNAL_BY_SCOPE[scope])
    return _accept(purpose=purpose, evidence_level=evidence_level, scope=scope,
                   selected_ids=selected, external_ids=external,
                   readiness_claim=purpose == "qualification" and scope == "LOCAL")


def scope_qualification(*, scope, receipts, catalog, external_bundles=None):
    selected = _selected_ids(scope, catalog)
    external = sorted(oid for oid in selected if oid in EXTERNAL_BY_SCOPE[scope])
    local_selected = [oid for oid in selected if oid not in set(external)]
    local_verdict = reconcile_scope(scope, [row for row in receipts or []
                                            if row.get("obligation_id") in local_selected], catalog)
    external_verdicts = {}
    for oid in external:
        bundle = (external_bundles or {}).get(oid)
        external_verdicts[oid] = evaluate_external_bundle(bundle, purpose=scope, scope=scope)
    external_ready = all(row["ok"] for row in external_verdicts.values()) if external_verdicts else True
    if local_verdict["result"] != AI_ENGINEERING_READY:
        result, reason = BLOCKED, local_verdict["reason"]
    elif not external_ready:
        result, reason = BLOCKED_EXTERNAL, EXTERNAL_EVIDENCE_REQUIRED
    elif scope == "LOCAL":
        result, reason = AI_ENGINEERING_READY, SCOPE_COMPLETE
    else:
        result, reason = DELEGATED_EXTERNAL, "SCOPE_DELEGATED"
    return {"scope": scope, "result": result, "reason": reason,
            "selected_ids": selected, "local_selected_ids": local_selected,
            "external_ids": external, "external_verdicts": external_verdicts,
            "local_verdict": local_verdict, "authentic_qualified": False,
            "serving_authorized": False, "superiority_claim": False}


def _is_nonce(value):
    return isinstance(value, str) and len(value) == 32 and all(char in "0123456789abcdef" for char in value)


def _resolve_artifact(run, raw):
    candidate = Path(raw)
    if candidate.is_absolute():
        resolved = candidate.resolve()
    else:
        local = run / raw
        resolved = local.resolve() if local.exists() else (ROOT / raw).resolve()
    run_root = run.resolve()
    root = run if resolved == run_root or run_root in resolved.parents else ROOT
    return root, resolved


def reconcile_remediation(run_dir):
    run = Path(run_dir)
    obligations = json.loads((ROOT / "specs/005-competitive-mvc/remediation/obligations.json")
                             .read_text(encoding="utf-8"))["obligations"]
    required = {entry["id"]: sorted(entry["required_children"]) for entry in obligations}
    profiles = {entry["id"]: entry.get("profile", "UNIT") for entry in obligations}
    accepted, problems = [], []
    for oid in sorted(required):
        path = run / f"{oid}.json"
        if not path.is_file():
            problems.append({"obligation": oid, "reason": "RECEIPT_MISSING"})
            continue
        try:
            receipt = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            problems.append({"obligation": oid, "reason": "RECEIPT_INVALID"})
            continue
        if receipt.get("result") != "ACCEPTED":
            problems.append({"obligation": oid, "reason": receipt.get("reason") or "NOT_ACCEPTED"})
            continue
        nonce = receipt.get("run_nonce")
        if not _is_nonce(nonce):
            problems.append({"obligation": oid, "reason": "RUN_NONCE_INVALID"})
            continue
        children = receipt.get("children", [])
        child_ids = sorted(child.get("child_id") for child in children)
        if child_ids != required[oid]:
            problems.append({"obligation": oid, "reason": "CHILD_INVENTORY_MISMATCH",
                             "missing": sorted(set(required[oid]) - set(child_ids)),
                             "extra": sorted(set(child_ids) - set(required[oid]))})
            continue
        owners = {}
        failure = None
        for child in children:
            cid = child.get("child_id")
            if child.get("result") not in ("AI_VERIFIED", "EXECUTED_CHILD_PASS"):
                failure = {"reason": "CHILD_NOT_VERIFIED", "child": cid,
                           "observed": child.get("result")}
                break
            if child.get("exit_code") != 0:
                failure = {"reason": "CHILD_NONZERO_EXIT", "child": cid,
                           "observed": child.get("exit_code")}
                break
            if child.get("run_nonce") != nonce:
                failure = {"reason": "NONCE_MISMATCH", "child": cid,
                           "observed": child.get("run_nonce")}
                break
            artifacts = child.get("artifacts") or []
            if not artifacts:
                failure = {"reason": "CHILD_ARTIFACTS_MISSING", "child": cid}
                break
            reopened = []
            for artifact in artifacts:
                raw = artifact.get("path")
                if not isinstance(raw, str):
                    failure = {"reason": "ARTIFACT_PATH_INVALID", "child": cid}
                    break
                root, resolved = _resolve_artifact(run, raw)
                key = str(resolved)
                if key in owners and owners[key] != cid:
                    failure = {"reason": "SIBLING_ARTIFACT_REUSED", "child": cid,
                               "path": raw, "owner": owners[key]}
                    break
                owners[key] = cid
                expected = artifact.get("sha256") if is_sha256(artifact.get("sha256")) else None
                outcome = validate_artifact(resolved, run_root=root, expected_sha256=expected)
                if not outcome["ok"]:
                    failure = {"reason": outcome["reason"], "child": cid, "path": raw}
                    break
                reopened.append({"path": raw, "type": artifact.get("type"),
                                 "native": artifact.get("native")})
            if failure:
                break
            boundary = evaluate_boundary(profiles[oid], {"artifacts": reopened}, enforcement=True)
            if not boundary["ok"]:
                failure = {"reason": "BOUNDARY_" + str(boundary.get("reason")), "child": cid,
                           "detail": boundary.get("detail")}
                break
        if failure:
            failure["obligation"] = oid
            problems.append(failure)
            continue
        accepted.append(oid)
    return {
        "schema_version": "competitive-remediation-qualifier-v1",
        "run": str(run),
        "selected_ids": sorted(required),
        "accepted_obligations": accepted,
        "problems": problems,
        "result": "AI_ENGINEERING_READY_LOCAL_SYNTHETIC" if not problems else BLOCKED,
        "reason": "REMEDIATION_SCOPE_COMPLETE" if not problems else "REMEDIATION_SCOPE_INCOMPLETE",
        "claim_scope": "LOCAL_SYNTHETIC",
        "authentic_qualified": False,
        "serving_authorized": False,
        "superiority_claim": False,
    }


CM_AUDIT_TOTAL = 34


def audit_cm_obligations(catalog, receipts=None, *, local_ids=None, external_ids=None):
    rows = list(receipts or [])
    by_obligation = {}
    for row in rows:
        by_obligation.setdefault(row.get("obligation_id"), []).append(row)
    local_set = set(local_ids if local_ids is not None else LOCAL_IDS)
    external_set = set(external_ids if external_ids is not None else EXTERNAL_BY_SCOPE["SCHOOL"])
    audit = []
    for oid in sorted(catalog):
        entry = catalog[oid]
        required_children = list(entry.get("required_children", []))
        rows_for = by_obligation.get(oid, [])
        present = {row.get("child_id") for row in rows_for}
        missing = [child for child in required_children if child not in present]
        implementation = bool(entry.get("implementation_path"))
        verification = bool(rows_for) and not missing and all(
            row.get("result") == "AI_VERIFIED" for row in rows_for)
        acceptance = verification and oid not in external_set
        audit.append({
            "obligation_id": oid,
            "implementation": implementation,
            "verification": verification,
            "acceptance": acceptance,
            "selected_children": len(required_children),
            "evidenced_children": len(required_children) - len(missing),
            "missing_children": sorted(missing),
            "scope": "LOCAL" if oid in local_set else ("SCHOOL" if oid in external_set else "COMPETITIVE"),
            "external": oid in external_set,
        })
    return audit


def build_status_overlay(catalog, receipts_by_scope=None, *, historical_accepted=None):
    supplied = receipts_by_scope or {}
    audit = audit_cm_obligations(
        catalog,
        [row for rows in supplied.values() for row in rows],
        local_ids=[oid for oid in catalog if oid in set(SCOPES["LOCAL"])],
    )
    local_selected = sorted(oid for oid in catalog if oid in set(SCOPES["LOCAL"]))
    local_receipts = supplied.get("LOCAL", [])
    local_verdict = reconcile_scope("LOCAL", local_receipts, catalog)
    competitive_verdict = reconcile_scope("COMPETITIVE", supplied.get("COMPETITIVE", []), catalog)
    school_verdict = qualify_school(supplied.get("SCHOOL", []), catalog)
    historical = sorted(historical_accepted or [])
    if historical:
        historical_view = {
            "accepted_obligations": historical,
            "status": "HISTORICAL_ACCEPTED_SUBSET",
            "promoted_to_current": False,
        }
    else:
        historical_view = {"accepted_obligations": [], "status": "NONE", "promoted_to_current": False}
    components = {
        "implementation": any(row["implementation"] for row in audit),
        "verification": all(row["verification"] for row in audit),
        "acceptance": all(row["acceptance"] for row in audit),
    }
    return {
        "schema_version": "data-correctness-usability-status-overlay-v1",
        "components": components,
        "cm_audit": audit,
        "cm_audited": len(audit),
        "local_selection": local_selected,
        "local_selection_count": len(local_selected),
        "local_verdict": local_verdict,
        "competitive_verdict": competitive_verdict,
        "school_verdict": school_verdict,
        "historical": historical_view,
        "whole_system_ready": bool(components["implementation"] and components["verification"]
                                   and components["acceptance"] and len(audit) == CM_AUDIT_TOTAL
                                   and local_verdict["result"] == AI_ENGINEERING_READY
                                   and competitive_verdict["result"] == AI_ENGINEERING_READY
                                   and school_verdict["result"] == DELEGATED_EXTERNAL),
        "claim_scope": "LOCAL_SYNTHETIC",
        "authentic_qualified": False,
        "serving_authorized": False,
        "superiority_claim": False,
    }


def main(argv=None):
    import argparse

    parser = argparse.ArgumentParser(description="Scope-separated competitive MVC qualifier")
    parser.add_argument("--scope", choices=SELECTION_SCOPES)
    parser.add_argument("--obligation")
    parser.add_argument("--purpose", default="qualification", choices=PURPOSES)
    parser.add_argument("--evidence-level", default="INTEGRATED", choices=EVIDENCE_LEVELS)
    parser.add_argument("--rm-run", type=Path)
    parser.add_argument("--receipts", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    catalog = load_catalog()
    if args.rm_run is not None:
        remediation = reconcile_remediation(args.rm_run)
        verdicts = {
            "LOCAL": {"result": BLOCKED, "reason": "INHERITED_PARENT_REQUALIFICATION_OUTSTANDING"},
            "COMPETITIVE": {"result": BLOCKED_EXTERNAL, "reason": EXTERNAL_EVIDENCE_REQUIRED},
            "SCHOOL": {"result": BLOCKED_EXTERNAL, "reason": AUTHENTIC_A1_A6_EVIDENCE_REQUIRED},
        }
        result = {"schema_version": SCHEMA_VERSION, "remediation": remediation,
                  "scope_verdicts": verdicts, "local_readiness": False,
                  "authentic_qualified": False, "serving_authorized": False, "superiority_claim": False}
        code = 0 if remediation["result"].startswith("AI_ENGINEERING_READY") else 4
    elif args.scope:
        selection = resolve_selection(purpose=args.purpose, evidence_level=args.evidence_level,
                                      scope=args.scope, obligation=args.obligation, catalog=catalog)
        if not selection["ok"]:
            result, code = {"status": REJECTED, "reason": selection["reason"]}, 2
        else:
            receipts = json.loads(args.receipts.read_text(encoding="utf-8")) if args.receipts else []
            result = scope_qualification(scope=args.scope, receipts=receipts, catalog=catalog)
            result["selection"] = selection
            code = 0 if result["result"] in (AI_ENGINEERING_READY, DELEGATED_EXTERNAL) else 4
    else:
        parser.error("--scope or --rm-run required")
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(result))
    return code


if __name__ == "__main__":
    raise SystemExit(main())

