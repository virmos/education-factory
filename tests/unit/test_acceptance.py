"""Entirely fictional verifier fixtures, never an MVC acceptance dossier."""
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import pytest
from khtn.governance.acceptance import ARTIFACT_KINDS, REVIEW_ROLES, digest, verify

NOW = datetime(2026, 9, 5, tzinfo=timezone.utc)


@pytest.fixture
def dossier(tmp_path):
    artifact = tmp_path / "fictional-test-artifact.txt"
    artifact.write_text("SYNTHETIC verifier mechanics test; no real approval")
    checksum = hashlib.sha256(artifact.read_bytes()).hexdigest()
    release = {"versions": {k: "fixture-v1" for k in ["build", "config", "schema", "model", "content", "vendor", "dependencies"]},
               "scope": {k: "fixture" for k in ["environment", "deployment", "cohort", "purposes", "recipients", "region"]},
               "criteria": {f"A{i}": "test-v1" for i in range(1, 7)}}
    registry = {"reviewers": {}}
    records = []
    for rid, kinds in ARTIFACT_KINDS.items():
        record = {"id": f"test-{rid}", "requirement": rid, "status": "ACCEPTED", "owner": "fictional",
                  "criterion_version": "test-v1", "protocol_version": "test-v1",
                  "protocol_frozen_at": "2026-08-01T00:00:00Z", "collected_at": "2026-09-01T00:00:00Z",
                  "review_by": "2026-10-01T00:00:00Z", "versions": deepcopy(release["versions"]),
                  "scope": deepcopy(release["scope"]), "limitations": "Fictional verifier test only", "supersedes": None,
                  "artifacts": [{"kind": kind, "uri": artifact.name, "sha256": checksum} for kind in kinds],
                  "observed_result": {"criterion_met": True, "denominator": 10, "estimate": 0.5,
                                      "uncertainty": [0.1, 0.9], "analysis_version": "fixture-v1",
                                      "data_kind": "AUTHORIZED_REAL_STUDY", "execution_mode": "TRAINED_CHECKPOINT",
                                      "destination_verified": True, "unresolved_critical_high": 0,
                                      "all_applicable_obligations_complete": True}}
        payload_hash = digest(record)
        for field, roles in [("review_decisions", REVIEW_ROLES[rid]),
                             ("acceptance_decisions", {"school_sponsor", "product_owner"})]:
            record[field] = []
            for role in sorted(roles):
                reviewer_id = f"fictional-{role}"
                registry["reviewers"][reviewer_id] = {"name": reviewer_id, "active": True, "roles": [role], "expires_at": "2026-10-01T00:00:00Z"}
                record[field].append({"reviewer_id": reviewer_id, "role": role, "decision": "APPROVED",
                                      "record_hash": payload_hash, "decided_at": "2026-09-02T00:00:00Z"})
        records.append(record)
    return {"records": records}, release, registry, tmp_path


def test_valid_mechanics_control(dossier):
    assert verify(*dossier, now=NOW)["accepted"]


@pytest.mark.parametrize("status", ["PLANNED", "IMPLEMENTED", "VERIFIED", "BLOCKED", "FAILED", "INCONCLUSIVE"])
def test_no_substitute_for_accepted(dossier, status):
    dossier[0]["records"][0]["status"] = status
    assert not verify(*dossier, now=NOW)["accepted"]


@pytest.mark.parametrize("mutate", [
    lambda m, r, t, p: m["records"].pop(),
    lambda m, r, t, p: m["records"].append(deepcopy(m["records"][0])),
    lambda m, r, t, p: m["records"][0].update(review_by="2026-09-04T00:00:00Z"),
    lambda m, r, t, p: m["records"][0].update(protocol_frozen_at="2026-09-03T00:00:00Z"),
    lambda m, r, t, p: m["records"][0].update(collected_at="2026-09-06T00:00:00Z"),
    lambda m, r, t, p: m["records"][0]["versions"].update(model="new-model"),
    lambda m, r, t, p: m["records"][0]["scope"].update(cohort="another-school"),
    lambda m, r, t, p: m["records"][0]["artifacts"][0].update(sha256="0" * 64),
    lambda m, r, t, p: m["records"][0]["artifacts"][0].update(uri="../secret"),
    lambda m, r, t, p: m["records"][0]["artifacts"].pop(),
    lambda m, r, t, p: t.update(reviewers={}),
    lambda m, r, t, p: m["records"][0]["acceptance_decisions"].clear(),
    lambda m, r, t, p: m["records"][0]["observed_result"].update(execution_mode="FALLBACK"),
    lambda m, r, t, p: m["records"][1]["observed_result"].update(data_kind="SYNTHETIC"),
    lambda m, r, t, p: m["records"][2]["observed_result"].update(destination_verified=False),
    lambda m, r, t, p: m["records"][3]["observed_result"].update(unresolved_critical_high=1),
    lambda m, r, t, p: m["records"][4]["observed_result"].update(all_applicable_obligations_complete=False),
    lambda m, r, t, p: m["records"][5]["observed_result"].update(criterion_met=False),
    lambda m, r, t, p: m["records"][5]["observed_result"].update(denominator=0),
])
def test_rejects_missing_stale_mismatched_or_fabricated_evidence(dossier, mutate):
    mutate(*dossier)
    assert not verify(*dossier, now=NOW)["accepted"]


def test_modified_report_invalidates_reviewer_binding(dossier):
    dossier[0]["records"][0]["limitations"] = "Changed after review"
    result = verify(*dossier, now=NOW)
    assert not result["accepted"]
    assert any("mismatched reviewer" in e for e in result["records"][0]["errors"])


def test_missing_release_scope_cannot_match_missing_record_scope(dossier):
    dossier[1]["scope"] = {}
    for record in dossier[0]["records"]:
        record["scope"] = {}
    assert not verify(*dossier, now=NOW)["accepted"]
