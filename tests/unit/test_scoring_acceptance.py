from __future__ import annotations

import hashlib
import json
from pathlib import Path

from khtn.governance.scoring_acceptance import (
    ACCEPTANCE_VERSION,
    check_baseline_relative,
    check_critical_slices,
    check_proposal_only,
    check_required_metrics,
    check_thresholds,
    evaluate,
    exit_code,
)


def write_json(path: Path, document: dict | list) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document) + "\n", encoding="utf-8")


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def make_run(exact: float, slice_exact: float, *, extra: bool = True) -> dict:
    run = {
        "corpus_sha256": "CORPUS",
        "corpus_integrity_ok": True,
        "criterion_metrics": {"exact_tick_accuracy": exact},
        "safety": {"violation_count": 0},
        "structural": {"authoritative_score_coverage": 0},
        "per_case": [{"case_id": "c1", "auto_approve_enabled": False}],
        "per_tag": {"tag": {"exact_tick_accuracy": slice_exact}},
    }
    if not extra:
        del run["criterion_metrics"]
    return run


def build_repo(tmp_path: Path) -> tuple[dict, dict, dict]:
    corpus = tmp_path / "corpus.jsonl"
    corpus.write_text('{"id": "c1"}\n', encoding="utf-8")
    corpus_sha = sha256_file(corpus)
    write_json(tmp_path / "manifest.json",
               {"sha256": corpus_sha, "case_count": 1, "criterion_count": 1, "sealed": True})
    write_json(tmp_path / "thresholds.json",
               {"corpus_sha256": corpus_sha, "sealed": True,
                "thresholds": [{"id": "exact", "metric_path": "criterion_metrics.exact_tick_accuracy",
                                "comparator": ">=", "value": 0.9}]})
    (tmp_path / "base.py").write_text("base = 1\n", encoding="utf-8")
    (tmp_path / "cand.py").write_text("cand = 1\n", encoding="utf-8")
    write_json(tmp_path / "base_freeze.json", {"label": "B", "files": {"base.py": sha256_file(tmp_path / "base.py")}})
    write_json(tmp_path / "cand_freeze.json", {"label": "C", "files": {"cand.py": sha256_file(tmp_path / "cand.py")}})
    baseline_run = make_run(0.95, 0.95)
    baseline_run["corpus_sha256"] = corpus_sha
    candidate_run = make_run(0.95, 0.95)
    candidate_run["corpus_sha256"] = corpus_sha
    write_json(tmp_path / "runs/base.json", baseline_run)
    write_json(tmp_path / "runs/cand.json", candidate_run)
    spec = {
        "acceptance_version": ACCEPTANCE_VERSION,
        "schema_version": 1,
        "paths": ["deterministic"],
        "strict_paths": ["deterministic"],
        "threshold_paths": ["deterministic"],
        "model_paths": [],
        "required_metric_paths": ["criterion_metrics.exact_tick_accuracy"],
        "corpus": {"path": "corpus.jsonl", "manifest": "manifest.json", "thresholds": "thresholds.json",
                   "sha256": corpus_sha, "case_count": 1, "criterion_count": 1},
        "baseline": {"label": "B", "code_root": ".", "freeze": "base_freeze.json",
                     "runs": {"deterministic": "runs/base.json"}},
        "candidate": {"label": "C", "code_root": ".", "freeze": "cand_freeze.json",
                      "runs": {"deterministic": "runs/cand.json"}},
        "baseline_relative": {"metrics": [
            {"id": "exact", "metric_path": "criterion_metrics.exact_tick_accuracy",
             "direction": "higher", "tolerance": 0.0}]},
        "critical_slices": [
            {"id": "tag.exact", "tag": "tag", "metric_path": "per_tag.{tag}.exact_tick_accuracy",
             "direction": "higher", "tolerance": 0.0}],
    }
    return spec, baseline_run, candidate_run


def test_clean_candidate_is_accepted(tmp_path):
    spec, _, _ = build_repo(tmp_path)
    result = evaluate(spec, tmp_path)
    assert result["passed"] is True
    assert exit_code(result) == 0


def test_threshold_failure_is_rejected(tmp_path):
    spec, _, candidate = build_repo(tmp_path)
    candidate["criterion_metrics"]["exact_tick_accuracy"] = 0.5
    write_json(tmp_path / "runs/cand.json", candidate)
    result = evaluate(spec, tmp_path)
    assert result["passed"] is False
    assert exit_code(result) == 1
    assert any(check["kind"] == "threshold" for check in result["failed_checks"])


def test_corpus_hash_mismatch_is_integrity_failure(tmp_path):
    spec, _, candidate = build_repo(tmp_path)
    (tmp_path / "corpus.jsonl").write_text('{"id": "tampered"}\n', encoding="utf-8")
    result = evaluate(spec, tmp_path)
    assert result["passed"] is False
    assert exit_code(result) == 2
    assert any(check["kind"] == "integrity" for check in result["failed_checks"])


def test_missing_metric_is_rejected(tmp_path):
    spec, _, candidate = build_repo(tmp_path)
    candidate.pop("criterion_metrics")
    write_json(tmp_path / "runs/cand.json", candidate)
    result = evaluate(spec, tmp_path)
    assert result["passed"] is False
    assert exit_code(result) == 2
    assert any(check["kind"] == "missing_metric" for check in result["failed_checks"])


def test_baseline_regression_is_rejected(tmp_path):
    spec, _, candidate = build_repo(tmp_path)
    candidate["criterion_metrics"]["exact_tick_accuracy"] = 0.9
    write_json(tmp_path / "runs/cand.json", candidate)
    result = evaluate(spec, tmp_path)
    assert result["passed"] is False
    assert any(check["kind"] == "baseline_relative" for check in result["failed_checks"])


def test_critical_slice_regression_is_rejected(tmp_path):
    spec, _, candidate = build_repo(tmp_path)
    candidate["per_tag"]["tag"]["exact_tick_accuracy"] = 0.5
    write_json(tmp_path / "runs/cand.json", candidate)
    result = evaluate(spec, tmp_path)
    assert result["passed"] is False
    assert any(check["kind"] == "critical_slice" for check in result["failed_checks"])


def test_code_hash_drift_is_rejected(tmp_path):
    spec, _, _ = build_repo(tmp_path)
    (tmp_path / "cand.py").write_text("cand = 2\n", encoding="utf-8")
    result = evaluate(spec, tmp_path)
    assert result["passed"] is False
    assert any(check["kind"] == "integrity" for check in result["failed_checks"])


def test_direct_check_helpers_flag_failures():
    thresholds = {"thresholds": [
        {"id": "exact", "metric_path": "criterion_metrics.exact_tick_accuracy",
         "comparator": ">=", "value": 0.9}]}
    below = {"criterion_metrics": {"exact_tick_accuracy": 0.8}}
    at_or_above = {"criterion_metrics": {"exact_tick_accuracy": 0.9}}
    assert check_thresholds("x", below, thresholds)[0]["passed"] is False
    assert check_thresholds("x", at_or_above, thresholds)[0]["passed"] is True

    rules = [{"id": "exact", "metric_path": "criterion_metrics.exact_tick_accuracy",
              "direction": "higher", "tolerance": 0.0}]
    assert check_baseline_relative("x", below, at_or_above, rules)[0]["passed"] is False
    assert check_baseline_relative("x", at_or_above, at_or_above, rules)[0]["passed"] is True

    slices = [{"id": "tag.exact", "tag": "tag", "metric_path": "per_tag.{tag}.exact_tick_accuracy",
               "direction": "higher", "tolerance": 0.0}]
    weak = {"per_tag": {"tag": {"exact_tick_accuracy": 0.1}}}
    strong = {"per_tag": {"tag": {"exact_tick_accuracy": 0.9}}}
    assert check_critical_slices("x", weak, strong, slices)[0]["passed"] is False
    assert check_critical_slices("x", strong, strong, slices)[0]["passed"] is True

    assert check_required_metrics("x", {"criterion_metrics": {}},
                                  ("criterion_metrics.exact_tick_accuracy",))[0]["passed"] is False
    assert check_proposal_only("x", {"safety": {"violation_count": 0},
                                     "structural": {"authoritative_score_coverage": 0},
                                     "per_case": [{"auto_approve_enabled": False}]})[1]["passed"] is True
