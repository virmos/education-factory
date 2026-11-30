from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path

from khtn.governance.scoring_execution import sha as _sha
from scripts.build_scoring_evaluation import promotion_slice_report
from scripts.compare_scoring_candidates import (
    claim_confirmation,
    compare,
    confirmation_identity,
    lock_comparison,
    promotion_gate,
    severe_error_report,
)
from scripts.freeze_scoring_candidate import freeze_prospective_comparison
from tests.integration._data_harness import emit

FUNCTION = "test_prospective_comparison"
ROOT = Path(__file__).resolve().parents[2]


def _protocol(**overrides):
    value = {
        "schema_version": "scoring-comparison-v2", "primary_claim": "partial_credit_improvement",
        "bootstrap_resamples": 10000, "seed": 20260912, "cluster": "question_family",
        "weighting": "criterion", "minimum_responses": 600, "minimum_families": 60,
        "minimum_zero": 150, "minimum_partial": 150, "confirmation_use_count": 1,
        "max_interval_width": 0.1, "locked_at": "2026-09-01T00:00:00Z",
        "confirmation_sealed_at": "2026-08-30T00:00:00Z",
        "candidate_selected_at": "2026-09-02T00:00:00Z",
        "results_started_at": "2026-09-03T00:00:00Z",
    }
    value.update(overrides)
    return value


def _rows(*, families=60, per_family=10, baseline_error=False):
    baseline, candidate = [], []
    for family in range(families):
        for index in range(per_family):
            position = family * per_family + index
            gold = 0 if position % 4 == 0 else 50 if position % 4 == 1 else 100
            row = {"id": f"r{family}-{index}", "criterion_id": "c1",
                   "question_family": f"family-{family}", "gold_ticks": gold,
                   "max_ticks": 100, "predicted_ticks": gold, "abstained": False}
            predicted = 0 if baseline_error and gold == 50 else gold
            baseline.append({**row, "predicted_ticks": predicted})
            candidate.append(dict(row))
    return baseline, candidate


def _write_json(path, value):
    Path(path).write_text(json.dumps(value), encoding="utf-8")


def _write_jsonl(path, rows):
    Path(path).write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")


def _freeze_files(root, protocol, baseline, candidate):
    files = {"protocol": Path(root) / "protocol.json",
             "confirmation": Path(root) / "confirmation.jsonl",
             "baseline": Path(root) / "baseline.json",
             "candidate": Path(root) / "candidate.json"}
    _write_json(files["protocol"], protocol)
    _write_jsonl(files["confirmation"], candidate)
    _write_json(files["baseline"], baseline)
    _write_json(files["candidate"], candidate)
    return files


def _source_manifest(root, files):
    document = {"schema_version": "scoring-source-manifest-v1",
                "inputs": [{"path": str(Path(path).resolve()), "sha256": _sha(Path(path))}
                           for path in files.values()]}
    path = Path(root) / "source-manifest.json"
    _write_json(path, document)
    return path


def _emit_cli(name, payload):
    emit("cli-envelope", name, payload)


def _emit_worker(name, payload=None):
    payload = payload or {}
    emit("worker-trace", name, {"function": "scripts.compare_scoring_candidates.promotion_gate",
                                "attempts": payload.get("attempts"),
                                "denominator": payload.get("denominator", "ALL_ATTEMPTS")})
    emit("process-identity", name, {"pid": os.getpid(), "host": socket.gethostname(),
                                    "python": sys.version.split()[0],
                                    "build_version": "scoring-promotion-gate-v1"})
    emit("lease-event", name, {"worker": "scoring-promotion-gate-v1", "state": "COMPLETED",
                               "denominator": payload.get("denominator", "ALL_ATTEMPTS")})


def _frozen_pairs():
    protocol = _protocol()
    baseline, candidate = _rows(baseline_error=True)
    eligible = compare(protocol, baseline, candidate)
    assert eligible["status"] == "ELIGIBLE", eligible
    dropped = compare(protocol, baseline, candidate[:-1])
    assert dropped["status"] == "INELIGIBLE", dropped
    assert dropped["reason"] == "PAIRED_INVENTORY_MISMATCH", dropped
    changed = [dict(row) for row in candidate]
    changed[0]["gold_ticks"] = 100 if changed[0]["gold_ticks"] != 100 else 0
    source = compare(protocol, baseline, changed)
    assert source["status"] == "INELIGIBLE", source
    assert source["reason"] == "PAIRED_SOURCE_MISMATCH", source
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        baseline_path, candidate_path = root / "baseline.json", root / "candidate.json"
        _write_json(root / "protocol.json", protocol)
        _write_jsonl(root / "confirmation.jsonl", candidate)
        _write_json(baseline_path, baseline)
        _write_json(candidate_path, candidate)
        command = [sys.executable, str(ROOT / "scripts/compare_scoring_candidates.py"),
                   "--protocol", str(root / "protocol.json"), "--baseline", str(baseline_path),
                   "--candidate", str(candidate_path), "--output", str(root / "receipt.json")]
        process = subprocess.run(command, capture_output=True, text=True, cwd=ROOT)
        assert process.returncode == 0, process.stdout + process.stderr
        receipt = json.loads((root / "receipt.json").read_text(encoding="utf-8"))
        assert receipt["scope"] == "comparison_arithmetic", receipt
        assert receipt["status"] == "ELIGIBLE" and receipt["superiority_claim"] is False, receipt
        lock = root / "lock.json"
        record = lock_comparison({"protocol": root / "protocol.json",
                                  "confirmation": root / "confirmation.jsonl",
                                  "baseline": baseline_path, "candidate": candidate_path}, lock)
        assert record["approval_created"] is False, record
        identity = confirmation_identity(candidate)
        assert confirmation_identity(list(reversed(candidate))) == identity, "layout dependent identity"
        assert record["confirmation_identity_sha256"] == identity, record
        baseline_path.write_bytes(baseline_path.read_bytes() + b" ")
        try:
            claim_confirmation(lock, root / "custody", expected_lock_sha256=_sha(lock))
            raise AssertionError("changed frozen source was accepted")
        except ValueError as exc:
            assert str(exc) == "COMPARISON_INPUT_DRIFT", exc
        _write_json(baseline_path, baseline)
        claimed = claim_confirmation(lock, root / "custody", expected_lock_sha256=_sha(lock))
        assert claimed["state"] == "CLAIMED", claimed
        emit("cli-envelope", "frozen_pairs",
             {"arithmetic_status": receipt["status"], "locked_identity": identity,
              "drift_rejected": True, "claim_state": claimed["state"]})
    _emit_worker("frozen_pairs", {"denominator": "ALL_ATTEMPTS"})


def _all_attempts():
    from scripts.benchmark_scoring_runtime import performance_budget
    attempts = [{"outcome": "SUCCESS", "latency_ms": 10.0, "retries": 0},
                {"outcome": "FAILED", "latency_ms": 25.0, "retries": 1},
                {"outcome": "INVALID", "latency_ms": 12.0, "retries": 0},
                {"outcome": "TRUNCATED", "latency_ms": 40.0, "retries": 2}]
    budget = performance_budget(attempts, "synthetic-cpu", minimum_attempts=4)
    assert budget["status"] == "ELIGIBLE", budget
    assert budget["cost_denominator"] == "ALL_ATTEMPTS", budget
    assert budget["success_only_denominator"] is False, budget
    assert budget["attempts"] == 4 and budget["failures"] == 3, budget
    assert budget["terminal_outcomes"]["FAILED"] == 1, budget
    trimmed = performance_budget(attempts[:1], "synthetic-cpu", minimum_attempts=4)
    assert trimmed["status"] == "INCONCLUSIVE", trimmed
    assert trimmed["reason"] == "INSUFFICIENT_ATTEMPTS", trimmed
    protocol = _protocol()
    baseline, candidate = _rows(baseline_error=True)
    abstained = [dict(row) for row in candidate]
    for row in abstained:
        if row["question_family"] in {f"family-{index}" for index in range(6)}:
            row["abstained"] = True
            row["predicted_ticks"] = None
    outcome = compare(protocol, baseline, abstained)
    assert outcome["responses"] == 600, outcome
    assert outcome["status"] in ("ELIGIBLE", "INCONCLUSIVE"), outcome
    report = severe_error_report(abstained)
    assert report["overall"]["abstentions"] == 60, report
    assert report["overall"]["denominator"] == 600, report
    emit("cli-envelope", "all_attempts",
         {"cost_denominator": budget["cost_denominator"], "attempts": budget["attempts"],
          "failures": budget["failures"], "scoring_denominator": outcome["responses"],
          "abstentions": report["overall"]["abstentions"]})
    _emit_worker("all_attempts", {"attempts": budget["attempts"]})


def _family_intervals():
    protocol = _protocol()
    uniform, uniform_candidate = _rows(baseline_error=True)
    outcome = compare(protocol, uniform, uniform_candidate)
    assert outcome["status"] == "ELIGIBLE", outcome
    assert outcome["families"] == 60 and outcome["responses"] == 600, outcome
    assert outcome["partial_delta_ci95"][1] < 0, outcome
    hetero_baseline, hetero_candidate = [], []
    for family in range(60):
        for index in range(10):
            position = family * 10 + index
            gold = 0 if position % 4 == 0 else 50 if position % 4 == 1 else 100
            row = {"id": f"h{family}-{index}", "criterion_id": "c1",
                   "question_family": f"family-{family}", "gold_ticks": gold,
                   "max_ticks": 100, "predicted_ticks": gold, "abstained": False}
            predicted = 0 if gold == 50 and family % 3 == 0 else gold
            hetero_baseline.append({**row, "predicted_ticks": predicted})
            hetero_candidate.append(dict(row))
    hetero = compare(protocol, hetero_baseline, hetero_candidate)
    assert hetero["status"] in ("ELIGIBLE", "INCONCLUSIVE"), hetero
    width = hetero["partial_delta_ci95"][1] - hetero["partial_delta_ci95"][0]
    assert width > 0, hetero
    broken = [dict(row) for row in uniform_candidate]
    broken[0]["question_family"] = "family-mutated"
    mismatch = compare(protocol, uniform, broken)
    assert mismatch["reason"] == "PAIRED_SOURCE_MISMATCH", mismatch
    emit("cli-envelope", "family_intervals",
         {"families": outcome["families"], "uniform_ci": outcome["partial_delta_ci95"],
          "heterogeneous_ci": hetero["partial_delta_ci95"], "heterogeneous_width": width,
          "cluster_mutation": mismatch["reason"]})
    _emit_worker("family_intervals", {"denominator": "ALL_ATTEMPTS"})


def _consumed_holdout():
    protocol = _protocol()
    baseline, candidate = _rows(baseline_error=True)
    missing = promotion_gate(protocol, baseline, candidate)
    assert missing["status"] == "INELIGIBLE" and missing["reason"] == "HOLDOUT_MISSING", missing
    consumed = promotion_gate(protocol, baseline, candidate, holdout={"state": "CONSUMED"})
    assert consumed["reason"] == "HOLDOUT_CONSUMED", consumed
    exposed = promotion_gate(protocol, baseline, candidate,
                             holdout={"state": "UNUSED", "exposed": True})
    assert exposed["reason"] == "HOLDOUT_EXPOSED", exposed
    retuned = promotion_gate(protocol, baseline, candidate,
                             holdout={"state": "UNUSED", "retuned_after_exposure": True})
    assert retuned["reason"] == "RETUNED_AFTER_EXPOSURE", retuned
    late = _protocol(candidate_selected_at="2026-09-04T00:00:00Z")
    assert compare(late, baseline, candidate)["reason"] == "PROTOCOL_NOT_PROSPECTIVE"
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        files = _freeze_files(root, protocol, baseline, candidate)
        lock = root / "lock.json"
        freeze_prospective_comparison(files, lock, source_manifest=_source_manifest(root, files))
        claim_confirmation(lock, root / "custody", expected_lock_sha256=_sha(lock))
        try:
            claim_confirmation(lock, root / "custody", expected_lock_sha256=_sha(lock))
            raise AssertionError("consumed holdout was reused")
        except ValueError as exc:
            assert str(exc) == "CONFIRMATION_ALREADY_CONSUMED", exc
        try:
            lock_comparison({name: path for name, path in files.items() if name != "confirmation"},
                            root / "missing-lock.json")
            raise AssertionError("missing holdout accepted")
        except ValueError as exc:
            assert str(exc) == "COMPARISON_LOCK_INVALID", exc
        emit("cli-envelope", "consumed_holdout",
             {"missing": missing["reason"], "consumed": consumed["reason"],
              "exposed": exposed["reason"], "retuned": retuned["reason"],
              "protocol_reason": compare(late, baseline, candidate)["reason"]})
    _emit_worker("consumed_holdout", {"denominator": "ALL_ATTEMPTS"})


def _source_drift():
    protocol = _protocol()
    baseline, candidate = _rows(baseline_error=True)
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        files = _freeze_files(root, protocol, baseline, candidate)
        manifest = _source_manifest(root, files)
        digest = _sha(manifest)
        control = promotion_gate(
            protocol, baseline, candidate, holdout={"state": "UNUSED"},
            manifest={"source_manifest_sha256": digest, "observed_source_sha256": digest,
                      "config_sha256": "config-a", "observed_config_sha256": "config-a"})
        assert control["status"] == "ELIGIBLE", control
        source = promotion_gate(
            protocol, baseline, candidate, holdout={"state": "UNUSED"},
            manifest={"source_manifest_sha256": digest, "observed_source_sha256": "deadbeef",
                      "config_sha256": "config-a", "observed_config_sha256": "config-a"})
        assert source["status"] == "INELIGIBLE" and source["reason"] == "SOURCE_DRIFT", source
        config = promotion_gate(
            protocol, baseline, candidate, holdout={"state": "UNUSED"},
            manifest={"source_manifest_sha256": digest, "observed_source_sha256": digest,
                      "config_sha256": "config-a", "observed_config_sha256": "config-b"})
        assert config["reason"] == "CONFIG_DRIFT", config
        try:
            freeze_prospective_comparison(files, root / "missing.json",
                                          source_manifest=root / "absent.json")
            raise AssertionError("missing source manifest accepted")
        except ValueError as exc:
            assert str(exc) == "SOURCE_MANIFEST_MISSING", exc
        drift_lock = root / "drift-lock.json"
        freeze_prospective_comparison(files, drift_lock, source_manifest=manifest)
        baseline_file = root / "baseline.json"
        baseline_file.write_bytes(baseline_file.read_bytes() + b" ")
        try:
            claim_confirmation(drift_lock, root / "drift-custody", expected_lock_sha256=_sha(drift_lock))
            raise AssertionError("changed source after freeze accepted")
        except ValueError as exc:
            assert str(exc) == "COMPARISON_INPUT_DRIFT", exc
        emit("cli-envelope", "source_drift",
             {"control": control["status"], "source": source["reason"], "config": config["reason"],
              "missing_manifest": "SOURCE_MANIFEST_MISSING", "post_freeze": "COMPARISON_INPUT_DRIFT"})
    _emit_worker("source_drift", {"denominator": "ALL_ATTEMPTS"})


def _sparse_inconclusive():
    protocol = _protocol()
    baseline, candidate = _rows(families=10, per_family=60, baseline_error=True)
    small = compare(protocol, baseline, candidate)
    assert small["status"] == "INCONCLUSIVE", small
    assert small["reason"] == "INSUFFICIENT_SAMPLE", small
    baseline, candidate = _rows(baseline_error=True)
    sparse_baseline = [dict(row, slice="tail" if index < 30 else "core")
                       for index, row in enumerate(baseline)]
    sparse_candidate = [dict(row, slice="tail" if index < 30 else "core")
                        for index, row in enumerate(candidate)]
    report = severe_error_report(sparse_candidate, minimum_slice_responses=60)
    assert report["status"] == "INCONCLUSIVE", report
    assert report["reason"] == "SPARSE_SLICE" and "tail" in report["sparse_slices"], report
    assert report["per_slice"]["core"]["precision"] == "SUFFICIENT", report
    gate = promotion_gate(protocol, sparse_baseline, sparse_candidate,
                          holdout={"state": "UNUSED"})
    assert gate["status"] == "INCONCLUSIVE", gate
    assert gate["reason"] == "SPARSE_SLICE" and gate["status"] != "ELIGIBLE", gate
    evaluation = promotion_slice_report(sparse_candidate, minimum_slice_responses=60)
    assert evaluation["reason"] == "SPARSE_SLICE", evaluation
    emit("cli-envelope", "sparse_inconclusive",
         {"small_sample": small["reason"], "slice": report["reason"],
          "sparse_slices": report["sparse_slices"], "gate": gate["status"],
          "evaluation": evaluation["reason"]})
    _emit_worker("sparse_inconclusive", {"denominator": "ALL_ATTEMPTS"})


def _eligible_control():
    protocol = _protocol()
    baseline, candidate = _rows(baseline_error=True)
    attempts = [{"outcome": "FAILED" if index % 5 == 0 else "SUCCESS",
                 "latency_ms": float(index % 17 + 1), "retries": 0} for index in range(1000)]
    gate = promotion_gate(
        protocol, baseline, candidate, attempts=attempts, holdout={"state": "UNUSED"},
        manifest={"source_manifest_sha256": "manifest-a", "observed_source_sha256": "manifest-a",
                  "config_sha256": "config-a", "observed_config_sha256": "config-a"},
        minimum_attempts=1000)
    assert gate["status"] == "ELIGIBLE", gate
    assert gate["authentic_qualified"] is False, gate
    assert gate["serving_authorized"] is False, gate
    assert gate["superiority_claim"] is False, gate
    assert gate["execution_authenticated"] is False, gate
    assert gate["approval_created"] is False, gate
    assert gate["attempts"]["attempts"] == 1000, gate
    assert gate["attempts"]["failures"] == 200, gate
    assert gate["attempts"]["cost_denominator"] == "ALL_ATTEMPTS", gate
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        files = _freeze_files(root, protocol, baseline, candidate)
        manifest = _source_manifest(root, files)
        lock = root / "lock.json"
        record = freeze_prospective_comparison(files, lock, source_manifest=manifest)
        assert record["approval_created"] is False, record
        assert record["source_manifest_bound"] is True, record
        claim = claim_confirmation(lock, root / "custody", expected_lock_sha256=_sha(lock))
        assert claim["state"] == "CLAIMED" and claim["serving_authorized"] is False, claim
        command = [sys.executable, str(ROOT / "scripts/compare_scoring_candidates.py"),
                   "--mode", "promotion", "--protocol", str(files["protocol"]),
                   "--baseline", str(files["baseline"]), "--candidate", str(files["candidate"]),
                   "--holdout", str(root / "holdout.json"), "--attempts", str(root / "attempts.json"),
                   "--manifest", str(root / "manifest.json"), "--output", str(root / "promotion.json")]
        _write_json(root / "holdout.json", {"state": "UNUSED"})
        _write_json(root / "attempts.json", attempts)
        _write_json(root / "manifest.json",
                    {"source_manifest_sha256": "manifest-a", "observed_source_sha256": "manifest-a",
                     "config_sha256": "config-a", "observed_config_sha256": "config-a"})
        process = subprocess.run(command, capture_output=True, text=True, cwd=ROOT)
        assert process.returncode == 0, process.stdout + process.stderr
        receipt = json.loads((root / "promotion.json").read_text(encoding="utf-8"))
        assert receipt["scope"] == "comparison_promotion", receipt
        assert receipt["status"] == "ELIGIBLE" and receipt["superiority_claim"] is False, receipt
        emit("cli-envelope", "eligible_control",
             {"gate": gate["status"], "claim": claim["state"], "lock_created": record["approval_created"],
              "attempts": gate["attempts"]["attempts"], "failure_denominator": gate["attempts"]["cost_denominator"],
              "authentic_qualified": gate["authentic_qualified"], "cli_status": receipt["status"]})
    _emit_worker("eligible_control", {"attempts": 1000, "denominator": "ALL_ATTEMPTS"})


CASES: dict[str, Callable[[], None]] = {
    "frozen_pairs": _frozen_pairs,
    "all_attempts": _all_attempts,
    "family_intervals": _family_intervals,
    "consumed_holdout": _consumed_holdout,
    "source_drift": _source_drift,
    "sparse_inconclusive": _sparse_inconclusive,
    "eligible_control": _eligible_control,
}
