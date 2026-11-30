"""Fit and transfer development-only scalar temperature calibration.

The catalog has no learned out-of-scope class, so temperature scaling is
conditional on in-scope concepts and never replaces the independent scope or
conformal abstention boundary.  Calibration is selected on one grouped dev
partition and reported on the other; no test, sealed-test or challenge row is
accepted.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path

from scripts.evaluate_split_policy_transfer import _partition_rows
from ml.selection import apply_temperature_scaling, fit_temperature_scaler, temperature_nll


def _load_rows(path: Path) -> list[dict]:
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not rows or any(row.get("split") != "dev" for row in rows):
        raise ValueError("temperature calibration accepts development-only input")
    ids = [row.get("id") for row in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("temperature calibration requires distinct row IDs")
    return rows


def _extract_predictions(result: dict, rows: list[dict], prediction_key: str | None) -> dict:
    raw = result.get("predictions")
    if not isinstance(raw, dict):
        raise ValueError("prediction artifact must contain a predictions mapping")
    ids = {row["id"] for row in rows}
    if prediction_key is not None:
        if prediction_key not in raw or not isinstance(raw[prediction_key], dict):
            raise ValueError("requested prediction key is missing")
        predictions = raw[prediction_key]
    elif set(raw) == ids:
        predictions = raw
    elif "e5" in raw and isinstance(raw["e5"], dict):
        predictions = raw["e5"]
    else:
        raise ValueError("prediction key is ambiguous; pass --prediction-key")
    if set(predictions) != ids:
        raise ValueError("prediction IDs must match data IDs exactly")
    return predictions


def _subset(predictions: dict, rows: list[dict]) -> dict:
    return {row["id"]: predictions[row["id"]] for row in rows}


def _percentile(values: list[float], probability: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, math.ceil(probability * len(ordered)) - 1))
    return ordered[index]


def _metrics(rows: list[dict], predictions: dict, temperature: float, bins: int = 10) -> dict:
    in_scope = [row for row in rows if any(row["labels"].values())]
    out_of_scope = [row for row in rows if not any(row["labels"].values())]
    if not in_scope:
        raise ValueError("temperature metrics require in-scope rows")
    confidences: list[float] = []
    correctness: list[int] = []
    brier_total = 0.0
    for row in in_scope:
        scores = predictions[row["id"]]
        probabilities = apply_temperature_scaling(scores, temperature)
        positives = {concept for concept, value in row["labels"].items() if value}
        ranking = sorted(scores, key=lambda concept: (-scores[concept], concept))
        confidences.append(max(probabilities.values()))
        correctness.append(int(ranking[0] in positives))
        target_mass = 1.0 / len(positives)
        brier_total += sum(
            (probabilities[concept] - (target_mass if concept in positives else 0.0)) ** 2
            for concept in probabilities
        ) / len(probabilities)
    buckets = [[] for _ in range(bins)]
    for confidence, correct in zip(confidences, correctness):
        buckets[min(bins - 1, int(confidence * bins))].append((confidence, correct))
    ece = sum(
        len(bucket) / len(confidences) * abs(
            sum(item[0] for item in bucket) / len(bucket)
            - sum(item[1] for item in bucket) / len(bucket)
        )
        for bucket in buckets if bucket
    )
    oos_maxima = [max(apply_temperature_scaling(predictions[row["id"]], temperature).values())
                  for row in out_of_scope]
    return {
        "in_scope_rows": len(in_scope),
        "out_of_scope_rows": len(out_of_scope),
        "conditional_nll": temperature_nll(rows, predictions, temperature),
        "multilabel_brier": brier_total / len(in_scope),
        "top1_accuracy": sum(correctness) / len(correctness),
        "expected_calibration_error": ece,
        "mean_top_probability": sum(confidences) / len(confidences),
        "oos_mean_max_probability": sum(oos_maxima) / len(oos_maxima) if oos_maxima else None,
        "oos_p95_max_probability": _percentile(oos_maxima, .95),
        "ece_bins": bins,
        "oos_probability_is_not_a_rejection_rule": True,
    }


def run(args: argparse.Namespace) -> None:
    rows = _load_rows(args.data)
    source = json.loads(args.result.read_text(encoding="utf-8"))
    if source.get("status") != "DIAGNOSTIC_ONLY_NO_PROMOTION":
        raise ValueError("temperature calibration accepts only diagnostic prediction artifacts")
    predictions = _extract_predictions(source, rows, args.prediction_key)
    calibration_rows, evaluation_rows, partition = _partition_rows(rows)
    calibration_predictions = _subset(predictions, calibration_rows)
    selection = fit_temperature_scaler(
        calibration_rows,
        calibration_predictions,
        min_temperature=args.min_temperature,
        max_temperature=args.max_temperature,
        grid_size=args.grid_size,
    )
    output = {
        "schema_version": 1,
        "id": "temperature-calibration-transfer-v1",
        "status": "DIAGNOSTIC_TEMPERATURE_CALIBRATION_NO_PROMOTION",
        "promotion_allowed": False,
        "independent_held_out": False,
        "candidate": source.get("candidate") or source.get("protocol", {}).get("model_hashes", {}),
        "data": {"path": str(args.data), "sha256": hashlib.sha256(args.data.read_bytes()).hexdigest(), "rows": len(rows)},
        "source_result": {"path": str(args.result), "sha256": hashlib.sha256(args.result.read_bytes()).hexdigest()},
        "prediction_key": args.prediction_key or ("direct" if set(source["predictions"]) == {row["id"] for row in rows} else "e5"),
        "partition": partition,
        "selection": selection,
        "calibration": {
            "selection_partition": _metrics(calibration_rows, calibration_predictions, 1.0),
            "selection_partition_temperature": _metrics(
                calibration_rows, calibration_predictions, selection["temperature"]
            ),
        },
        "evaluation": {
            "baseline_temperature": _metrics(evaluation_rows, _subset(predictions, evaluation_rows), 1.0),
            "selected_temperature": _metrics(
                evaluation_rows, _subset(predictions, evaluation_rows), selection["temperature"]
            ),
        },
        "method": {
            "selection_is_disjoint_from_evaluation": True,
            "grouping": partition["strategy"],
            "conditional_scope": "in-scope catalog concepts only",
            "oos_safety": "independent scope gate and split-conformal set policy remain authoritative",
        },
        "source_code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "finished_at": datetime.now(timezone.utc).isoformat(),
        "limitations": [
            "Both partitions are generated/source-derived development data.",
            "Temperature is conditional on in-scope catalog concepts; the catalog has no learned OOS class.",
            "No teacher adjudication, authentic observations or sealed subject-held-out benchmark.",
            "The fitted temperature is a diagnostic calibration artifact, not a deployment probability guarantee.",
        ],
    }
    selected_oos = output["evaluation"]["selected_temperature"]["oos_mean_max_probability"]
    baseline_oos = output["evaluation"]["baseline_temperature"]["oos_mean_max_probability"]
    output["decision"] = {
        "status": "REJECTED_FOR_TEACHER_SERVING" if selection["boundary_hit"] else "DIAGNOSTIC_ONLY",
        "reason": (
            "The fitted temperature hit the lower search boundary and made OOS rows appear highly confident "
            f"(evaluation mean max probability {selected_oos:.4f} versus {baseline_oos:.4f} at temperature 1.0); "
            "retain the independent scope/conformal boundary and do not expose this as a rejection rule."
            if selection["boundary_hit"] else
            "Conditional calibration is recorded for research only; it does not replace scope or conformal abstention."
        ),
        "promotion_allowed": False,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if args.output.exists():
        raise FileExistsError(f"refusing to overwrite {args.output}")
    args.output.write_text(json.dumps(output, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
    print(json.dumps({
        "status": output["status"],
        "temperature": selection["temperature"],
        "decision": output["decision"]["status"],
        "calibration_nll": selection["calibrated_nll"],
        "evaluation_baseline_nll": output["evaluation"]["baseline_temperature"]["conditional_nll"],
        "evaluation_selected_nll": output["evaluation"]["selected_temperature"]["conditional_nll"],
    }))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--result", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--prediction-key")
    parser.add_argument("--min-temperature", type=float, default=.02)
    parser.add_argument("--max-temperature", type=float, default=10.0)
    parser.add_argument("--grid-size", type=int, default=257)
    run(parser.parse_args())
