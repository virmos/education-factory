"""Materialize a compact, hash-linked summary of the local CUDA experiment."""

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from khtn.ai.relevance_model import checkpoint_hash


def metric(report, name):
    value = report[name]
    return {
        "numerator": value["numerator"],
        "denominator": value["denominator"],
        "estimate": value["estimate"],
        "ci95": value["ci95"],
    }


def main(args):
    training_summary = json.loads(args.training_summary.read_text())
    dataset_manifest = json.loads(args.dataset_manifest.read_text())
    runs = []
    for seed in args.seeds:
        calibration = json.loads(Path(str(args.calibration_template).format(seed=seed)).read_text())
        evaluation = json.loads(Path(str(args.evaluation_template).format(seed=seed)).read_text())
        training = next(run for run in training_summary["runs"] if run["seed"] == seed)
        actual_checkpoint, _ = checkpoint_hash(Path(str(args.checkpoint_template).format(seed=seed)))
        metrics = evaluation["metrics"]
        runs.append({
            "seed": seed,
            "checkpoint_sha256": training["checkpoint_sha256"],
            "checkpoint_hash_matches_manifest": actual_checkpoint == training["checkpoint_sha256"],
            "elapsed_seconds": training["elapsed_seconds"],
            "last_development_loss": training["learning_curve"][-1].get(
                "development_objective_loss", training["learning_curve"][-1].get("development_pair_loss")),
            "thresholds": calibration["thresholds"],
            "calibration_status": {name: policy["status"] for name, policy in calibration["policies"].items()},
            "test_observations": evaluation["observations"],
            "latency_ms": evaluation["latency_ms"],
            "trained": {name: metric(metrics["trained"], name) for name in ["raw_top1", "raw_top3", "top1", "coverage", "no_match_false_suggestion"]},
            "lexical": {name: metric(metrics["lexical"], name) for name in ["raw_top1", "raw_top3", "top1", "coverage", "no_match_false_suggestion"]},
            "unadapted_encoder": {name: metric(metrics["unadapted_encoder"], name) for name in ["raw_top1", "raw_top3", "top1", "coverage", "no_match_false_suggestion"]},
            "promotion": evaluation["promotion"],
        })
    best_seed = min(runs, key=lambda run: run["last_development_loss"])["seed"]
    speedup = args.cpu_seconds_per_step / args.cuda_seconds_per_step
    result = {
        "id": args.id,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": "EXPERIMENTAL_DIAGNOSTIC_ONLY",
        "device_comparison": {
            "workload": "identical MiniLM ranker 32-pair forward/backward batch; 5 synchronized steps after one warmup",
            "cpu": {"torch": args.cpu_torch, "seconds_per_step": args.cpu_seconds_per_step},
            "cuda": {"torch": args.cuda_torch, "seconds_per_step": args.cuda_seconds_per_step, "gpu": args.gpu, "cuda_runtime": args.cuda_runtime, "max_memory_allocated_bytes": args.cuda_memory},
            "cuda_speedup_vs_cpu": speedup,
        },
        "dataset": {
            "path": str(args.data),
            "manifest": str(args.dataset_manifest),
            "dataset_sha256": dataset_manifest["dataset_sha256"],
            "test_id_sha256": dataset_manifest["test_id_sha256"],
            "rows": dataset_manifest["rows"],
            "split_counts": dataset_manifest["split_counts"],
            "origin_counts": dataset_manifest["origin_counts"],
            "independent_test": dataset_manifest.get("independent_test", False),
            "admission": dataset_manifest.get("admission", dataset_manifest.get("status", "not_recorded")),
        },
        "training": {
            "path": str(args.training_summary),
            "device": "cuda",
            "objective": "balanced_bce",
            "seeds_completed": args.seeds,
            "selected_seed_by_development_loss": best_seed,
            "runs": runs,
            "ranknet_follow_up": "NOT_RUN; sealed-input guard rejected the retired full v3 file before model loading",
        },
        "quality_conclusion": {
            "raw_top3": "trained model is 0.933-0.960 on the 300 in-scope test rows and clears the 0.90 diagnostic target",
            "selective": "trained model is 0.067-0.203 coverage, 0.733-0.750 emitted top-1, and 0.345-0.405 OOS false suggestion across seeds",
            "baseline": "unadapted encoder is the strongest simple comparator in this diagnostic: 0.933 raw top-3 or higher, 0.713-0.787 coverage, 0.886-0.916 emitted top-1, and 0.0 OOS false suggestion",
            "promotion": "NOT PROMOTABLE; selective gates fail and matched-coverage paired advantage is unavailable",
        },
        "acceptance": {
            "A_data": "FAILED/RETIRED: generator split leakage and synthetic-only source grounding; v3 is not an independent benchmark",
            "B_matching": "FAILED_DIAGNOSTIC_ONLY: raw top-3 passes for adapted runs, but coverage and OOS safety fail",
            "C_advantage": "NOT_DEMONSTRATED: no matched-coverage, equivalent-OOS improvement over the strongest simple baseline",
            "D_downstream": "PENDING: no qualified reviewer adjudication",
            "E_workflow": "PENDING_THIS_RUN: fallback browser proof only, not full model-backed workflow",
            "F_operation": "PARTIAL: checkpoint hashes and CUDA latency recorded; acceptance-ready deployment absent",
        },
        "artifacts": {
            "dataset_validation": str(args.dataset_validation),
            "cuda_training": str(args.training_summary),
            "calibration_pattern": str(args.calibration_template),
            "evaluation_pattern": str(args.evaluation_template),
            "mac_hardware": str(args.mac_hardware),
            "browser_fallback": str(args.browser_fallback),
        },
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"status": result["status"], "cuda_speedup_vs_cpu": speedup, "selected_seed": best_seed}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--id", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--dataset-manifest", type=Path, required=True)
    parser.add_argument("--dataset-validation", type=Path, required=True)
    parser.add_argument("--training-summary", type=Path, required=True)
    parser.add_argument("--checkpoint-template", type=Path, required=True)
    parser.add_argument("--calibration-template", type=Path, required=True)
    parser.add_argument("--evaluation-template", type=Path, required=True)
    parser.add_argument("--mac-hardware", type=Path, required=True)
    parser.add_argument("--browser-fallback", type=Path, required=True)
    parser.add_argument("--seeds", type=int, nargs="+", default=[17, 29, 43])
    parser.add_argument("--cpu-torch", required=True)
    parser.add_argument("--cpu-seconds-per-step", type=float, required=True)
    parser.add_argument("--cuda-torch", required=True)
    parser.add_argument("--cuda-seconds-per-step", type=float, required=True)
    parser.add_argument("--gpu", required=True)
    parser.add_argument("--cuda-runtime", required=True)
    parser.add_argument("--cuda-memory", type=int, required=True)
    main(parser.parse_args())
