"""Native CLI inventory checks; synthetic records do not establish model quality."""
import copy
import json
import subprocess
import sys
from uuid import uuid4

import pytest

from khtn.governance.scoring_execution import canonical_sha


def inventory_fixture():
    cases = [{"id": "novel-valid", "family": "mass", "source_sha256": "a" * 64},
             {"id": "wrong-arithmetic", "family": "mass", "source_sha256": "b" * 64}]
    identity = {"model_sha256": "c" * 64, "prompt_sha256": "d" * 64,
                "context_sha256": "e" * 64, "budget": 4096}
    protocol = {"schema_version": "ai-upgrade-inventory-v1", "scope": "LOCAL_SYNTHETIC",
                "purpose": "REGRESSION", "cases": cases,
                "corpus_sha256": canonical_sha(cases), "consumed_source_sha256": [],
                "arms": {arm: dict(identity) for arm in "ABCD"}}
    attempts = [{"attempt_id": f"{arm}-{case['id']}", "arm": arm, "case_id": case["id"],
                 "outcome": "REFUSED" if arm == "C" else "SUCCESS"}
                for arm in "ABCD" for case in cases]
    return protocol, attempts


def run_cli(tmp_path, protocol, attempts):
    tmp_path = tmp_path / uuid4().hex
    tmp_path.mkdir()
    for name, value in (("protocol", protocol), ("attempts", attempts)):
        (tmp_path / f"{name}.json").write_text(json.dumps(value))
    output = tmp_path / "receipt.json"
    result = subprocess.run(
        [sys.executable, "scripts/compare_scoring_candidates.py", "--mode", "upgrade-inventory",
         "--protocol", str(tmp_path / "protocol.json"), "--attempts", str(tmp_path / "attempts.json"),
         "--output", str(output)], capture_output=True, text=True)
    assert output.exists(), result.stderr + result.stdout
    return result.returncode, json.loads(output.read_text())


def test_protocol(tmp_path):
    protocol, attempts = inventory_fixture()
    code, receipt = run_cli(tmp_path, protocol, attempts)
    assert code == 0
    assert receipt["status"] == "ELIGIBLE"
    assert receipt["outcomes"]["C"] == {"REFUSED": 2}
    assert receipt["planned_runs"] == receipt["observed_runs"] == 8
    assert receipt["serving_authorized"] is False
    assert receipt["execution_authenticated"] is False
    assert receipt["authentic_qualified"] is False
    assert receipt["input_sha256"].keys() == {"protocol", "attempts"}
    # Dropping refused cases must fail against the frozen planned inventory.
    code, receipt = run_cli(tmp_path, protocol, [r for r in attempts if r["outcome"] != "REFUSED"])
    assert (code, receipt["reason"]) == (2, "ATTEMPT_INVENTORY_MISMATCH")
    # Reclassifying a consumed source as a fresh holdout cannot qualify it.
    protocol["purpose"] = "FRESH_CONFIRMATION"
    protocol["consumed_source_sha256"] = ["a" * 64]
    code, receipt = run_cli(tmp_path, protocol, attempts)
    assert (code, receipt["reason"]) == (2, "HOLDOUT_CONSUMED")


@pytest.mark.parametrize("mutation,reason", [
    ("duplicate", "ATTEMPT_ID_INVALID"),
    ("unknown_case", "ATTEMPT_INVENTORY_MISMATCH"),
    ("pending", "ATTEMPT_OUTCOME_INVALID"),
    ("changed_context", "MATCHED_ARM_IDENTITY_MISMATCH"),
    ("changed_corpus", "CORPUS_DIGEST_MISMATCH"),
    ("missing_arm", "COMPARISON_ARMS_INVALID"),
    ("bad_digest", "PROTOCOL_INVALID"),
])
def test_protocol_rejections(tmp_path, mutation, reason):
    protocol, attempts = copy.deepcopy(inventory_fixture())
    if mutation == "duplicate":
        attempts.append(dict(attempts[0]))
    elif mutation == "unknown_case":
        attempts[0]["case_id"] = "not-planned"
    elif mutation == "pending":
        attempts[0]["outcome"] = "RUNNING"
    elif mutation == "changed_context":
        protocol["arms"]["D"]["context_sha256"] = "f" * 64
    elif mutation == "changed_corpus":
        protocol["cases"][0]["family"] = "renamed"
    elif mutation == "missing_arm":
        del protocol["arms"]["B"]
    elif mutation == "bad_digest":
        protocol["arms"]["C"]["model_sha256"] = "not-a-digest"
    code, receipt = run_cli(tmp_path, protocol, attempts)
    assert (code, receipt["reason"]) == (2, reason)
    assert receipt["serving_authorized"] is False


def test_protocol_repair_attempts_retained(tmp_path):
    protocol, attempts = inventory_fixture()
    attempts.append({**attempts[0], "attempt_id": "repair", "outcome": "INVALID_OUTPUT"})
    code, receipt = run_cli(tmp_path, protocol, attempts)
    assert code == 0
    assert receipt["attempt_count"] == 9
    assert receipt["observed_runs"] == 8
    assert receipt["outcomes"]["A"] == {"SUCCESS": 2, "INVALID_OUTPUT": 1}
