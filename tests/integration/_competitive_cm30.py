from __future__ import annotations

import hashlib
import tempfile
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

from khtn.application.vendor import (
    LOCAL_SYNTHETIC,
    SIMULATOR,
    DestinationTimeout,
    LmsSimulator,
    verify_receipt,
)
from khtn.domain.errors import DomainError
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
STUDENT = "ext-student"
ASSIGNMENT = "ext-assignment"
QUESTION = "ext-question"


def _reject(call, code):
    try:
        call()
    except DomainError as error:
        assert error.code == code, (error.code, code)
        return
    raise AssertionError(f"expected rejection {code}")


def _simulator():
    simulator = LmsSimulator()
    simulator.load_roster([{"external_id": STUDENT, "display_name": "Synthetic Learner"}])
    simulator.bind_mapping(entity_type="STUDENT", internal_id="student-1", external_id=STUDENT,
                           valid_from="2026-01-01")
    simulator.bind_mapping(entity_type="QUESTION", internal_id="question-1", external_id=QUESTION,
                           valid_from="2026-01-01")
    return simulator


def _a3_gate(*, actor="HUMAN", scope="VENDOR", interface=True, receipt=True):
    packet = {"actor_kind": actor, "claim_scope": scope, "authorized_interface": interface,
              "actual_destination_receipt": receipt, "authentic_qualified": False,
              "serving_authorized": False, "superiority_claim": False}
    return external_gate("A3", packet)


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


def _a3_errors(result):
    for row in result["records"]:
        if row["requirement"] == "A3":
            return row["errors"]
    raise AssertionError("missing A3")


def _fixture_only():
    simulator = _simulator()
    receipt = simulator.publish_grade(
        tenant_id="tenant-1", assignment_external_id=ASSIGNMENT, learner_external_id=STUDENT,
        revision=1, score=8.0, payload_digest="digest-1", idempotency_key="key-1")
    assert receipt["destination_kind"] == SIMULATOR, receipt
    assert receipt["claim_scope"] == LOCAL_SYNTHETIC, receipt
    assert receipt["authentic_qualified"] is False, receipt
    assert receipt["serving_authorized"] is False, receipt
    assert verify_receipt(receipt)["destination_kind"] == SIMULATOR, receipt
    _reject(lambda: verify_receipt({**receipt, "destination_kind": "VENDOR"}), "VENDOR_RECEIPT_UNAVAILABLE")
    _reject(lambda: verify_receipt({**receipt, "authentic_qualified": True}), "VENDOR_RECEIPT_UNAVAILABLE")
    packet = local_preparation("A3")
    assert packet["external_verdict"] == BLOCKED_EXTERNAL, packet
    gate = external_gate("A3", packet)
    assert gate["result"] == BLOCKED_EXTERNAL, gate
    assert gate["reason"] == AUTHENTIC_EXTERNAL_EVIDENCE_REQUIRED, gate


def _unsupported_interface():
    simulator = _simulator()
    unsupported = simulator.import_submission({"format": "LTI_EXTERNAL_TOOL", "learner_external_id": STUDENT,
                                               "question_external_id": QUESTION, "source_text": ""})
    assert unsupported["status"] == "UNSUPPORTED_SUBMISSION", unsupported
    assert unsupported["reason"] == "EXTERNAL_TOOL_UNSUPPORTED", unsupported
    assert unsupported["grade_writes"] == 0, unsupported
    assert unsupported["destination_kind"] == SIMULATOR, unsupported
    intake = load_intake("A3")
    assert intake["vendor"]["interface_type"] is None, intake
    assert intake["external_acceptance"]["verdict"] == BLOCKED_EXTERNAL, intake
    native = simulator.import_submission({"format": "NATIVE", "learner_external_id": STUDENT,
                                          "question_external_id": QUESTION, "assignment_external_id": ASSIGNMENT,
                                          "source_text": "v = s / t"})
    assert native["status"] == "IMPORTED", native
    assert native["claim_scope"] == LOCAL_SYNTHETIC, native


def _actual_receipt():
    gate = _a3_gate(receipt=False)
    assert gate["result"] == BLOCKED_EXTERNAL, gate
    assert gate["missing"] == ["actual_destination_receipt"], gate
    control_gate = _a3_gate(receipt=True)
    assert control_gate["result"] == DELEGATED_EXTERNAL, control_gate
    directory = tempfile.TemporaryDirectory()
    root = Path(directory.name)
    with directory:
        manifest, release, registry = _dossier(
            root, "A3", lambda record: {**record,
                                        "observed_result": {**record["observed_result"],
                                                            "destination_verified": False}})
        result = verify(manifest, release, registry, root, now=NOW)
        assert result["accepted"] is False, result
        assert "actual destination receipt/readback required" in _a3_errors(result), _a3_errors(result)
    control_directory = tempfile.TemporaryDirectory()
    control_root = Path(control_directory.name)
    with control_directory:
        control_manifest, control_release, control_registry = _dossier(control_root, "A3")
        control = verify(control_manifest, control_release, control_registry, control_root, now=NOW)
        assert control["accepted"] is True, control


def _reconciliation():
    simulator = _simulator()
    try:
        simulator.publish_grade(tenant_id="tenant-1", assignment_external_id=ASSIGNMENT,
                                learner_external_id=STUDENT, revision=2, score=7.0,
                                payload_digest="digest-2", idempotency_key="key-2", simulate_timeout=True)
        raise AssertionError("destination timeout expected")
    except DestinationTimeout as timeout:
        destination_id = str(timeout)
    assert simulator.write_count() == 1, simulator.write_count()
    readback = simulator.read_grade(tenant_id="tenant-1", assignment_external_id=ASSIGNMENT,
                                    learner_external_id=STUDENT, revision=2)
    assert readback["payload_digest"] == "digest-2", readback
    assert readback["destination_grade_id"] == destination_id, readback
    reconciled = simulator.reconcile_grade(tenant_id="tenant-1", assignment_external_id=ASSIGNMENT,
                                           learner_external_id=STUDENT, revision=2, payload_digest="digest-2")
    assert reconciled["reconciled"] is True, reconciled
    assert simulator.write_count() == 1, simulator.write_count()
    _reject(lambda: simulator.reconcile_grade(tenant_id="tenant-1", assignment_external_id=ASSIGNMENT,
                                              learner_external_id=STUDENT, revision=2,
                                              payload_digest="wrong"), "VENDOR_READBACK")
    assert simulator.write_count() == 1, simulator.write_count()


CASES: dict[str, Callable[[], None]] = {
    "fixture_only": _fixture_only,
    "unsupported_interface": _unsupported_interface,
    "actual_receipt": _actual_receipt,
    "reconciliation": _reconciliation,
}
