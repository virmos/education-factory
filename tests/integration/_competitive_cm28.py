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
    FABRICATED_EXTERNAL_EVIDENCE_FORBIDDEN,
    REJECTED,
    external_gate,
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


def _genuine_a1_packet() -> dict:
    return {"actor_kind": "HUMAN", "claim_scope": "SCHOOL", "rights_qualified": True,
            "human_reviewed": True, "deployed_inference": True, "authentic_qualified": False,
            "serving_authorized": False, "superiority_claim": False}


def _with_root(requirement: str, mutate=None):
    directory = tempfile.TemporaryDirectory()
    root = Path(directory.name)
    manifest, release, registry = _dossier(root, requirement, mutate)
    return directory, manifest, release, registry, root


def _ai_packet():
    packet = local_preparation("A1")
    assert packet["prepared_by"] == "AI", packet
    assert packet["claim_scope"] == "LOCAL_SYNTHETIC", packet
    assert packet["dataset_origin"] == "SYNTHETIC", packet
    assert packet["rights_grant_invented"] is False, packet
    assert packet["dataset_and_model_dossier"]["execution_mode"] != "TRAINED_CHECKPOINT", packet
    for field in ("authentic_qualified", "serving_authorized", "superiority_claim"):
        assert packet[field] is False, packet
    assert packet["external_verdict"] == BLOCKED_EXTERNAL, packet
    blocked = external_gate("A1", packet)
    assert blocked["result"] == BLOCKED_EXTERNAL, blocked
    assert blocked["reason"] == AUTHENTIC_EXTERNAL_EVIDENCE_REQUIRED, blocked
    assert set(blocked["missing"]) == {"rights_qualified", "human_reviewed", "deployed_inference"}, blocked
    forged = {**packet, "status": "ACCEPTED", "authentic_qualified": True}
    rejected = external_gate("A1", forged)
    assert rejected["result"] == REJECTED, rejected
    assert rejected["reason"] == FABRICATED_EXTERNAL_EVIDENCE_FORBIDDEN, rejected
    control = external_gate("A1", _genuine_a1_packet())
    assert control["result"] == DELEGATED_EXTERNAL, control
    assert control["authentic_qualified"] is False, control


def _missing_rights():
    blocked = external_gate("A1", {**_genuine_a1_packet(), "rights_qualified": False})
    assert blocked["result"] == BLOCKED_EXTERNAL, blocked
    assert blocked["missing"] == ["rights_qualified"], blocked
    directory, manifest, release, registry, root = _with_root(
        "A1", lambda record: {**record,
                              "artifacts": [a for a in record["artifacts"] if a["kind"] != "data_rights"]})
    with directory:
        result = verify(manifest, release, registry, root, now=NOW)
        assert result["accepted"] is False, result
        assert "artifact categories missing: data_rights" in _errors(result, "A1"), _errors(result, "A1")
    control_directory, control_manifest, control_release, control_registry, control_root = _with_root("A1")
    with control_directory:
        control = verify(control_manifest, control_release, control_registry, control_root, now=NOW)
        assert control["accepted"] is True, control


def _missing_human_review():
    blocked = external_gate("A1", {**_genuine_a1_packet(), "human_reviewed": False})
    assert blocked["result"] == BLOCKED_EXTERNAL, blocked
    assert blocked["missing"] == ["human_reviewed"], blocked
    directory, manifest, release, registry, root = _with_root("A1")
    with directory:
        for record in manifest["records"]:
            if record["requirement"] == "A1":
                record["review_decisions"] = [decision for decision in record["review_decisions"]
                                              if decision["role"] != "curriculum"]
        result = verify(manifest, release, registry, root, now=NOW)
        assert result["accepted"] is False, result
        assert "review roles missing: curriculum" in _errors(result, "A1"), _errors(result, "A1")
    control_directory, control_manifest, control_release, control_registry, control_root = _with_root("A1")
    with control_directory:
        control = verify(control_manifest, control_release, control_registry, control_root, now=NOW)
        assert control["accepted"] is True, control


def _actual_deployed_inference():
    blocked = external_gate("A1", {**_genuine_a1_packet(), "deployed_inference": False})
    assert blocked["result"] == BLOCKED_EXTERNAL, blocked
    assert blocked["missing"] == ["deployed_inference"], blocked
    directory, manifest, release, registry, root = _with_root(
        "A1", lambda record: {**record,
                              "observed_result": {**record["observed_result"],
                                                  "execution_mode": "FALLBACK"}})
    with directory:
        result = verify(manifest, release, registry, root, now=NOW)
        assert result["accepted"] is False, result
        assert "fallback/unadapted inference cannot close A1" in _errors(result, "A1"), _errors(result, "A1")
    control_directory, control_manifest, control_release, control_registry, control_root = _with_root("A1")
    with control_directory:
        control = verify(control_manifest, control_release, control_registry, control_root, now=NOW)
        assert control["accepted"] is True, control


CASES: dict[str, Callable[[], None]] = {
    "ai_packet": _ai_packet,
    "missing_rights": _missing_rights,
    "missing_human_review": _missing_human_review,
    "actual_deployed_inference": _actual_deployed_inference,
}
