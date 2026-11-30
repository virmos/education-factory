"""Verify evidence integrity and applicability, never infer expert approval.

The reviewer registry is an operator-controlled trust input, separate from the
submitted dossier. A verifier cannot establish scientific validity or legal
applicability; it checks the designated reviewers' explicit recorded decisions.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REQUIREMENTS = {f"A{i}" for i in range(1, 7)}
VERSIONS = {"build", "config", "schema", "model", "content", "vendor", "dependencies"}
SCOPE = {"environment", "deployment", "cohort", "purposes", "recipients", "region"}
REVIEW_ROLES = {
    "A1": {"ml", "curriculum"}, "A2": {"independent_evaluation"},
    "A3": {"school", "integration"}, "A4": {"independent_security", "security"},
    "A5": {"legal", "school", "product"}, "A6": {"independent_evaluation"},
}
ARTIFACT_KINDS = {
    "A1": {"data_rights", "splits", "training_run", "checkpoint", "held_out_evaluation", "inference"},
    "A2": {"protocol", "power", "authorization", "allocation", "outcomes", "analysis", "review"},
    "A3": {"interface", "authorization", "receipt", "readback", "reconciliation", "failure_tests"},
    "A4": {"control_matrix", "assessment", "retest", "isolation", "restore", "deletion", "incident"},
    "A5": {"applicability", "obligations", "executed_documents", "authorization", "operational_tests"},
    "A6": {"protocol", "paired_times", "quality", "analysis", "review"},
}


def digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                    separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def instant(value: str) -> datetime:
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("timezone required")
    return dt.astimezone(timezone.utc)


def _require_fields(obj: dict, keys: set[str], label: str, errors: list[str]) -> None:
    for key in sorted(keys):
        if key not in obj or obj[key] is None or obj[key] == "" or obj[key] == []:
            errors.append(f"{label}: missing {key}")


def _review(decisions: list[dict], required: set[str], registry: dict,
            record_hash: str, now: datetime, errors: list[str]) -> None:
    covered = set()
    for decision in decisions:
        reviewer = registry.get("reviewers", {}).get(decision.get("reviewer_id"), {})
        role = decision.get("role")
        try:
            valid = (reviewer.get("name") and reviewer.get("active") is True
                     and role in reviewer.get("roles", [])
                     and decision.get("decision") == "APPROVED"
                     and decision.get("record_hash") == record_hash
                     and instant(decision["decided_at"]) <= now
                     and instant(reviewer["expires_at"]) > now)
        except (KeyError, TypeError, ValueError):
            valid = False
        if not valid:
            errors.append("invalid, unassigned, expired or mismatched reviewer decision")
        else:
            covered.add(role)
    if not required <= covered:
        errors.append(f"review roles missing: {','.join(sorted(required - covered))}")


def verify(manifest: dict, release: dict, registry: dict, artifact_root: Path,
           now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    errors: list[str] = []
    _require_fields(release.get("versions", {}), VERSIONS, "release versions", errors)
    _require_fields(release.get("scope", {}), SCOPE, "release scope", errors)
    records = manifest.get("records", [])
    ids = [r.get("requirement") for r in records]
    if len(ids) != 6 or set(ids) != REQUIREMENTS:
        errors.append("exactly one record for every A1–A6 is mandatory")
    results = []
    for record in records:
        issues: list[str] = []
        rid = record.get("requirement")
        if rid not in REQUIREMENTS:
            results.append({"requirement": rid, "valid": False, "errors": ["unknown requirement"]})
            continue
        _require_fields(record, {"id", "requirement", "status", "owner", "criterion_version",
                                 "protocol_version", "protocol_frozen_at", "versions", "scope",
                                 "artifacts", "collected_at", "observed_result", "limitations",
                                 "review_decisions", "acceptance_decisions", "review_by"}, rid, issues)
        if "supersedes" not in record:
            issues.append("supersedes must be explicit (null for first record)")
        if record.get("status") != "ACCEPTED":
            issues.append("requirement is not ACCEPTED")
        expected_criterion = release.get("criteria", {}).get(rid)
        if not expected_criterion or record.get("criterion_version") != expected_criterion:
            issues.append("criterion does not match frozen release")
        try:
            frozen, collected, expiry = map(instant, (record["protocol_frozen_at"], record["collected_at"], record["review_by"]))
            if not frozen < collected <= now < expiry:
                issues.append("protocol must precede collection; evidence cannot be future or expired")
        except (KeyError, ValueError, TypeError):
            issues.append("invalid evidence dates")
        _require_fields(record.get("versions", {}), VERSIONS, "record versions", issues)
        _require_fields(record.get("scope", {}), SCOPE, "record scope", issues)
        if record.get("scope") != release.get("scope"):
            issues.append("scope mismatch: new authorization/evidence required")
        if record.get("versions") != release.get("versions"):
            review = record.get("applicability_review", {})
            changed = {k for k in VERSIONS if record.get("versions", {}).get(k) != release.get("versions", {}).get(k)}
            # Identity/purpose/hosting, model/content/vendor changes cannot be
            # silently called cosmetic; they reopen the affected requirement.
            material = changed & {"config", "schema", "model", "content", "vendor"}
            binding = {"original_record": record.get("id"), "from": record.get("versions"),
                       "to": release.get("versions"), "scope": release.get("scope"),
                       "rationale": review.get("rationale"), "regressions": review.get("regressions")}
            if material or not review.get("rationale") or not review.get("regressions"):
                issues.append("version mismatch: impact review/new evidence required")
            else:
                _review(review.get("decisions", []), REVIEW_ROLES[rid], registry, digest(binding), now, issues)
                if any(a not in [x.get("sha256") for x in record.get("artifacts", [])]
                       for a in review["regressions"]):
                    issues.append("applicability review regression artifacts missing")
        kinds = set()
        for artifact in record.get("artifacts", []):
            kinds.add(artifact.get("kind"))
            try:
                uri = artifact["uri"]
                # Restricted artifacts are mounted by the operator, never
                # downloaded or exposed by the application for verification.
                relative = Path(uri)
                path = (artifact_root / relative).resolve()
                if relative.is_absolute() or not path.is_relative_to(artifact_root.resolve()):
                    raise ValueError("artifact outside configured root")
                if not path.is_file() or path.stat().st_size == 0:
                    raise ValueError("artifact missing or empty")
                if hashlib.sha256(path.read_bytes()).hexdigest() != artifact["sha256"]:
                    raise ValueError("artifact checksum mismatch")
            except (KeyError, ValueError, OSError, TypeError) as exc:
                issues.append(f"artifact invalid: {exc}")
        if not ARTIFACT_KINDS[rid] <= kinds:
            issues.append(f"artifact categories missing: {','.join(sorted(ARTIFACT_KINDS[rid] - kinds))}")
        result = record.get("observed_result", {})
        if result.get("criterion_met") is not True:
            issues.append("criterion not met, failed or inconclusive")
        if rid in {"A1", "A2", "A6"}:
            _require_fields(result, {"denominator", "estimate", "uncertainty", "analysis_version"}, "observed result", issues)
            if not isinstance(result.get("denominator"), int) or result.get("denominator", 0) <= 0:
                issues.append("positive observation/participant denominator required")
        if rid in {"A2", "A6"} and result.get("data_kind") != "AUTHORIZED_REAL_STUDY":
            issues.append("synthetic data cannot close outcome evidence")
        if rid == "A1" and result.get("execution_mode") != "TRAINED_CHECKPOINT":
            issues.append("fallback/unadapted inference cannot close A1")
        if rid == "A3" and result.get("destination_verified") is not True:
            issues.append("actual destination receipt/readback required")
        if rid == "A4" and result.get("unresolved_critical_high") != 0:
            issues.append("zero unresolved critical/high findings required")
        if rid == "A5" and result.get("all_applicable_obligations_complete") is not True:
            issues.append("applicable legal obligations remain incomplete")
        payload = {k: v for k, v in record.items() if k not in {"review_decisions", "acceptance_decisions", "applicability_review"}}
        record_hash = digest(payload)
        _review(record.get("review_decisions", []), REVIEW_ROLES[rid], registry, record_hash, now, issues)
        _review(record.get("acceptance_decisions", []), {"school_sponsor", "product_owner"}, registry, record_hash, now, issues)
        results.append({"requirement": rid, "valid": not issues, "record_hash": record_hash, "errors": issues})
    return {"accepted": not errors and len(results) == 6 and all(r["valid"] for r in results),
            "checked_at": now.isoformat(), "errors": errors, "records": results,
            "limitation": "Integrity/applicability check; scientific and legal judgments belong to designated reviewers."}
