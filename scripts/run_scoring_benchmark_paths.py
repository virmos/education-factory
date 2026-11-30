#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path

from khtn.domain.scoring_contract import PROVENANCE_MODEL, PROVENANCE_RULE
from ml.scoring_model import load_scoring_model
from scripts import benchmark_scoring as bs

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "evidence/gauntlet-scoring-r4"
CORPORA = (
    ("frozen_v1", ROOT / "tests/fixtures/scoring/scoring_benchmark_v1.jsonl",
     ROOT / "tests/fixtures/scoring/scoring_benchmark_v1.manifest.json"),
    ("holdout_v1", ROOT / "evidence/codex-gauntlet-20260911-04-review/scoring_benchmark_holdout_v1.jsonl",
     ROOT / "evidence/codex-gauntlet-20260911-04-review/scoring_benchmark_holdout_v1.manifest.json"),
    ("holdout_v2", ROOT / "evidence/codex-gauntlet-20260911-05-review/scoring_benchmark_holdout_v2.jsonl",
     ROOT / "evidence/codex-gauntlet-20260911-05-review/scoring_benchmark_holdout_v2.manifest.json"),
    ("holdout_v3", ROOT / "evidence/codex-gauntlet-20260911-06-review/scoring_benchmark_holdout_v3.jsonl",
     ROOT / "evidence/codex-gauntlet-20260911-06-review/scoring_benchmark_holdout_v3.manifest.json"),
    ("r1_diagnostics", ROOT / "evidence/gauntlet-scoring-r1-review/scoring_benchmark_holdout_r1.jsonl",
     ROOT / "evidence/gauntlet-scoring-r1-review/scoring_benchmark_holdout_r1.manifest.json"),
    ("r2_sealed", ROOT / "evidence/gauntlet-scoring-r2-review/scoring_benchmark_holdout_r2.jsonl",
     ROOT / "evidence/gauntlet-scoring-r2-review/scoring_benchmark_holdout_r2.manifest.json"),
    ("r3_sealed", ROOT / "evidence/gauntlet-scoring-r3-review/scoring_benchmark_holdout_r3.jsonl",
     ROOT / "evidence/gauntlet-scoring-r3-review/scoring_benchmark_holdout_r3.manifest.json"),
    ("r4_diagnostics", ROOT / "evidence/gauntlet-scoring-r4-review/scoring_benchmark_holdout_r4.jsonl",
     ROOT / "evidence/gauntlet-scoring-r4-review/scoring_benchmark_holdout_r4.manifest.json"),
)
METRIC_KEYS = ("exact_tick_accuracy", "macro_f1", "false_award_rate", "false_deduction_rate",
               "mean_absolute_error_ticks", "normalized_mae")


def compact(output):
    criterion = output["criterion_metrics"]
    return {
        "cases": output["cases"],
        "criteria": output["criteria"],
        "corpus_sha256": output["corpus_sha256"],
        "corpus_integrity_ok": output["corpus_integrity_ok"],
        "inference_path": output["inference_path"],
        "scoring_source_breakdown": output["structural"]["scoring_source_breakdown"],
        "authoritative_score_coverage": output["structural"]["authoritative_score_coverage"],
        "state_breakdown": output["structural"]["state_breakdown"],
        "exact_tick_accuracy": criterion["exact_tick_accuracy"],
        "exact_tick_accuracy_ci95": criterion["exact_tick_accuracy_ci95"],
        "macro_f1": criterion["macro_f1"],
        "macro_precision": criterion["macro_precision"],
        "macro_recall": criterion["macro_recall"],
        "false_award_rate": criterion["false_award_rate"],
        "false_award_rate_ci95": criterion["false_award_rate_ci95"],
        "false_deduction_rate": criterion["false_deduction_rate"],
        "mean_absolute_error_ticks": criterion["mean_absolute_error_ticks"],
        "normalized_mae": criterion["normalized_mae"],
        "total_exact_rate": output["total_score_metrics"]["exact_total_rate"],
        "negation_avoided_rate": output["negation_metrics"]["avoided_award_rate"],
        "negation_cases": output["negation_metrics"]["negation_cases"],
        "safety_passed": output["safety"]["passed"],
        "safety_violations": output["safety"]["violation_count"],
    }


def run_path(name, infer, provenance, device, mode, output_dir, model_path=None):
    scorer = None
    if infer == "semantic":
        scorer = load_scoring_model(model_path=model_path, device=device, mode=mode)
        if scorer is None:
            raise SystemExit("semantic scorer unavailable")
    runs = {}
    for corpus_id, corpus_path, manifest_path in CORPORA:
        output, exit_code = bs.run(corpus_path, manifest_path,
                                   infer=(scorer.infer if scorer is not None else None), provenance=provenance)
        record = compact(output)
        record["exit_code"] = exit_code
        runs[corpus_id] = record
        destination = output_dir / f"{name}_{corpus_id}.json"
        destination.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"{name} {corpus_id} exact={record['exact_tick_accuracy']} f1={record['macro_f1']} "
              f"fa={record['false_award_rate']} fd={record['false_deduction_rate']} "
              f"mae={record['mean_absolute_error_ticks']} neg={record['negation_avoided_rate']} "
              f"safe={record['safety_passed']}")
    return runs


def markdown_table(comparison):
    lines = ["| Corpus | Path | exact-tick | macro F1 | false-award | false-deduction | MAE ticks | total exact | negation avoided | safety |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for corpus_id, _, _ in CORPORA:
        for path_name in ("deterministic", "semantic", "semantic_pure"):
            row = comparison[path_name][corpus_id]
            lines.append(
                f"| {corpus_id} | {path_name} | {row['exact_tick_accuracy']} | {row['macro_f1']} | "
                f"{row['false_award_rate']} | {row['false_deduction_rate']} | {row['mean_absolute_error_ticks']} | "
                f"{row['total_exact_rate']} | {row['negation_avoided_rate']} | {row['safety_passed']} |")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--model", default="")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    model_path = args.model or None
    deterministic = run_path("deterministic", None, PROVENANCE_RULE, args.device, None, args.output)
    semantic = run_path("semantic", "semantic", PROVENANCE_MODEL, args.device, "hybrid", args.output, model_path)
    pure = run_path("semantic_pure", "semantic", PROVENANCE_MODEL, args.device, "pure", args.output, model_path)
    comparison = {"deterministic": deterministic, "semantic": semantic, "semantic_pure": pure,
                  "semantic_definition": (
                      "semantic = trained local multilingual NLI cross-encoder used as a contradiction veto over "
                      "the deterministic proposal (numeric criteria always defer to the deterministic verifier); "
                      "semantic_pure = model-only tick mapping, reported as an ablation")}
    (args.output / "comparison.json").write_text(json.dumps(comparison, ensure_ascii=False, indent=2) + "\n",
                                                 encoding="utf-8")
    table = markdown_table(comparison)
    (args.output / "comparison.md").write_text(
        "# Scoring gauntlet r4: deterministic vs semantic (non-authoritative proposals)\n\n"
        "All numbers are criterion-level proposals, not delivered grades. The frozen corpora and holdouts are "
        "exposed diagnostics; the semantic ensemble and its calibration were fit on synthetic v4 dev data only. "
        "`r1_diagnostics`, `r2_sealed`, `r3_sealed` and `r4_diagnostics` are sealed diagnostics. Authoritative "
        "report: report.md.\n\n" +
        table + "\n", encoding="utf-8")
    print(table)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
