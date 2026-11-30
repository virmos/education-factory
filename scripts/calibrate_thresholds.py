"""Select abstention thresholds from development observations only."""

import argparse
import json
import math
from datetime import datetime, timezone
from pathlib import Path

from ml.selection import fit_policy
from ml.evaluate import lexical, select_device
from khtn.ai.relevance_model import RelevanceModel, checkpoint_hash, file_hash


def score_model(model, rows, concepts, *, baseline=False):
    scorer = model.baseline if baseline else model.score
    return {row["id"]: scorer(row["text"], concepts) for row in rows}


def selected_thresholds(policies):
    """Failed development constraints must not become an executable policy."""
    thresholds = {}
    for name, policy in policies.items():
        if policy['status'] != 'SELECTED' or policy['policy'] is None:
            thresholds[name] = None
            continue
        threshold = policy['policy']['threshold']
        if not math.isfinite(threshold):
            raise ValueError('Nonfinite threshold')
        thresholds[name] = threshold
    return thresholds


def main(args):
    manifest = json.loads((args.checkpoint / "manifest.json").read_text())
    actual_checkpoint, _ = checkpoint_hash(args.checkpoint)
    if actual_checkpoint != manifest["checkpoint_sha256"]:
        raise ValueError("Checkpoint changed")
    actual_base, _ = checkpoint_hash(args.base)
    if actual_base != manifest["base_checkpoint_sha256"]:
        raise ValueError("Baseline does not match the training base")
    dataset_sha256 = file_hash(args.data)
    all_rows = [json.loads(line) for line in args.data.read_text().splitlines() if line.strip()]
    rows = all_rows
    if not rows or any(row.get("split") != "dev" for row in rows):
        raise ValueError("Calibration input must contain development rows only")
    concepts = manifest["concepts"]
    device = select_device(args.device)

    lexical_predictions = {row["id"]: lexical(row["text"], concepts) for row in rows}
    model = RelevanceModel(args.base).to(device)
    unadapted_predictions = score_model(model, rows, concepts, baseline=True)
    del model
    model = RelevanceModel.load(args.checkpoint).to(device)
    trained_predictions = score_model(model, rows, concepts)
    del model

    prediction_sets = {
        "trained": trained_predictions,
        "lexical": lexical_predictions,
        "unadapted_encoder": unadapted_predictions,
    }
    policies = {name: fit_policy(rows, predictions,
                                 min_coverage=args.min_coverage,
                                 min_accuracy=args.min_accuracy,
                                 max_oos=args.max_oos)
                for name, predictions in prediction_sets.items()}
    thresholds = selected_thresholds(policies)
    fallback_reasons = {name: 'NO_FEASIBLE_POLICY; manual selection required'
                        for name, threshold in thresholds.items() if threshold is None}

    result = {
        "status": "SELECTED" if all(v is not None for v in thresholds.values()) else "NO_FEASIBLE_POLICY",
        "scope": "DEVELOPMENT_ONLY_NOT_PROMOTION",
        "scoring_contract": {"unadapted_encoder": "normalized_embedding_cosine", "trained": "sigmoid_relevance_head"},
        "id": args.id,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "selection_split": "dev",
        "test_labels_used": False,
        "checkpoint_sha256": actual_checkpoint,
        "base_checkpoint_sha256": actual_base,
        "dataset_sha256": dataset_sha256,
        "development_observations": len(rows),
        "device": str(device),
        "selection_rule": "highest feasible development coverage, then emitted top1, then higher threshold",
        "constraints": {
            "min_coverage": args.min_coverage,
            "min_emitted_top1": args.min_accuracy,
            "max_oos_false_suggestion": args.max_oos,
        },
        "thresholds": thresholds,
        "fallback_reasons": fallback_reasons,
        "policies": policies,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as handle:
        handle.write(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"status": result["status"], "thresholds": thresholds, "development_observations": len(rows)}))
    return 0 if result["status"] == "SELECTED" else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--id", required=True)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--device", choices=["auto", "cpu", "cuda", "mps"], default="cpu")
    parser.add_argument("--min-coverage", type=float, default=0.70)
    parser.add_argument("--min-accuracy", type=float, default=0.85)
    parser.add_argument("--max-oos", type=float, default=0.05)
    raise SystemExit(main(parser.parse_args()))
