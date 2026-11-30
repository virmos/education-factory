from __future__ import annotations

import hashlib
import tempfile
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

from khtn.governance.acceptance import ARTIFACT_KINDS, REVIEW_ROLES, digest, verify
from scripts.verify_acceptance import (
    AUTHENTIC_EXTERNAL_EVIDENCE_REQUIRED,
    BLOCKED_EXTERNAL,
    DELEGATED_EXTERNAL,
    external_gate,
    load_intake,
    local_preparation,
)

NOW = datetime(2026, 9, 5, tzinfo=timezone.utc)


def _artifact(root: Path) -> tuple[str, str]:
    path = root / "synthetic-evidence.txt"
    path.write_text("SYNTHETIC_LOCAL_ONLY")
    return path.name, hashlib.sha256(path.read_bytes()).hexdigest()


def _dossier(root: Path, requirement: str, mutate=None):
    uri, checksum = _artifact(root)
    versions = {name: "fixture-v1" for name in ("build", "config", "schema", "model", "content",
                                                "vendor", "dependencies")}
    scope = {name: "fixture" for name in ("environment", "deployment", "cohort", "purposes",
                                          "recipients", "region")}
    release = {"versions": versions, "scope": scope,
               "criteria": {f"A{index}": "test-v1" for index in range(1, 7)}}
    registry = {"reviewers": {}}
    records = []
    for rid, kinds in ARTIFACT_KINDS.items():
        record = {
            "id": f"fictional-{rid}", "requirement": rid, "status": "ACCEPTED", "owner": "fictional",
            "criterion_version": "test-v1", "protocol_version": "test-v1",
            "protocol_frozen_at": "2026-08-01T00:00:00Z", "collected_at": "2026-09-01T00:00:00Z",
            "review_by": "2026-10-01T00:00:00Z", "versions": dict(versions), "scope": dict(scope),
            "limitations": "Fictional verifier test only", "supersedes": None,
            "artifacts": [{"kind": kind, "uri": uri, "sha256": checksum} for kind in kinds],
            "observed_result": {
                "criterion_met": True, "denominator": 10, "estimate": 0.5, "uncertainty": [0.1, 0.9],
                "analysis_version": "fixture-v1", "data_kind": "AUTHORIZED_REAL_STUDY",
                "execution_mode": "TRAINED_CHECKPOINT", "destination_verified": True,
                "unresolved_critical_high": 0, "all_applicable_obligations_complete": True,
            },
        }
        if rid == requirement and mutate is not None:
            record = mutate(record)
        payload = digest(record)
        for field, roles in (("review_decisions", REVIEW_ROLES[rid]),
                             ("acceptance_decisions", {"school_sponsor", "product_owner"})):
            record[field] = []
            for role in sorted(roles):
                reviewer_id = f"fictional-{rid}-{role}"
                registry["reviewers"][reviewer_id] = {"name": reviewer_id, "active": True,
                                                      "roles": [role],
                                                      "expires_at": "2026-10-01T00:00:00Z"}
                record[field].append({"reviewer_id": reviewer_id, "role": role, "decision": "APPROVED",
                                      "record_hash": payload, "decided_at": "2026-09-02T00:00:00Z"})
        records.append(record)
    return {"records": records}, release, registry


def _errors(result: dict, requirement: str) -> list[str]:
    for row in result["records"]:
        if row["requirement"] == requirement:
            return row["errors"]
    raise AssertionError(f"missing {requirement}")


def _verify(root: Path, requirement: str, mutate=None):
    manifest, release, registry = _dossier(root, requirement, mutate)
    return verify(manifest, release, registry, root, now=NOW)


def _control(root: Path) -> dict:
    return _verify(root, "A4")


def _local_audit():
    intake = load_intake("A4")
    assert intake["local_ai_preparation"]["environment"] == "LOCAL_TEST", intake
    assert intake["local_ai_preparation"]["production_assessed"] is False, intake
    assert intake["external_acceptance"]["verdict"] == BLOCKED_EXTERNAL, intake
    packet = local_preparation("A4")
    assert packet["external_verdict"] == BLOCKED_EXTERNAL, packet
    gate = external_gate("A4", packet)
    assert gate["result"] == BLOCKED_EXTERNAL, gate
    assert gate["reason"] == AUTHENTIC_EXTERNAL_EVIDENCE_REQUIRED, gate
    assert set(gate["missing"]) == {"exact_deployment", "independent_assessment", "cleared_retest"}, gate
    local_only = {"actor_kind": "HUMAN", "claim_scope": "SCHOOL", "exact_deployment": True,
                  "independent_assessment": False, "cleared_retest": False, "authentic_qualified": False,
                  "serving_authorized": False, "superiority_claim": False}
    assert external_gate("A4", local_only)["result"] == BLOCKED_EXTERNAL, local_only
    genuine = {"actor_kind": "HUMAN", "claim_scope": "SCHOOL", "exact_deployment": True,
               "independent_assessment": True, "cleared_retest": True, "authentic_qualified": False,
               "serving_authorized": False, "superiority_claim": False}
    assert external_gate("A4", genuine)["result"] == DELEGATED_EXTERNAL, genuine

    def drop_assessment(record):
        record["artifacts"] = [item for item in record["artifacts"]
                               if item["kind"] not in {"assessment", "retest"}]
        return record

    directory = tempfile.TemporaryDirectory()
    root = Path(directory.name)
    with directory:
        result = _verify(root, "A4", drop_assessment)
        assert result["accepted"] is False, result
        assert "artifact categories missing: assessment,retest" in _errors(result, "A4"), _errors(result, "A4")
    control_directory = tempfile.TemporaryDirectory()
    control_root = Path(control_directory.name)
    with control_directory:
        control = _control(control_root)
        assert control["accepted"] is True, control


def _deployment_binding():
    directory = tempfile.TemporaryDirectory()
    root = Path(directory.name)
    with directory:
        scope_drift = _verify(root, "A4", lambda record: {
            **record, "scope": {**record["scope"], "environment": "other-deployment"}})
        assert scope_drift["accepted"] is False, scope_drift
        assert "scope mismatch: new authorization/evidence required" in _errors(scope_drift, "A4")
        version_drift = _verify(root, "A4", lambda record: {
            **record, "versions": {**record["versions"], "model": "changed-model"}})
        assert version_drift["accepted"] is False, version_drift
        assert "version mismatch: impact review/new evidence required" in _errors(version_drift, "A4")
    control_directory = tempfile.TemporaryDirectory()
    control_root = Path(control_directory.name)
    with control_directory:
        control = _control(control_root)
        assert control["accepted"] is True, control
        assert all(row["valid"] for row in control["records"]), control


def _critical_finding():
    directory = tempfile.TemporaryDirectory()
    root = Path(directory.name)
    with directory:
        finding = _verify(root, "A4", lambda record: {
            **record, "observed_result": {**record["observed_result"], "unresolved_critical_high": 1}})
        assert finding["accepted"] is False, finding
        assert "zero unresolved critical/high findings required" in _errors(finding, "A4")
    control_directory = tempfile.TemporaryDirectory()
    control_root = Path(control_directory.name)
    with control_directory:
        control = _control(control_root)
        assert control["accepted"] is True, control
        assert all(row["valid"] for row in control["records"]), control


def _retest():
    directory = tempfile.TemporaryDirectory()
    root = Path(directory.name)
    with directory:
        missing = _verify(root, "A4", lambda record: {
            **record, "artifacts": [item for item in record["artifacts"] if item["kind"] != "retest"]})
        assert missing["accepted"] is False, missing
        assert "artifact categories missing: retest" in _errors(missing, "A4")
        assert "scope mismatch" not in " ".join(_errors(missing, "A4")), _errors(missing, "A4")
    control_directory = tempfile.TemporaryDirectory()
    control_root = Path(control_directory.name)
    with control_directory:
        control = _control(control_root)
        assert control["accepted"] is True, control


CASES: dict[str, Callable[[], None]] = {
    "local_audit": _local_audit,
    "deployment_binding": _deployment_binding,
    "critical_finding": _critical_finding,
    "retest": _retest,
}
