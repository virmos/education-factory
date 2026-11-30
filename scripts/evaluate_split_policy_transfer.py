"""Transfer development-selected retrieval policies to a disjoint dev slice.

This evaluator never loads a model and never touches test, sealed-test or
challenge rows.  It reuses immutable prediction artifacts, selects score,
margin and conformal policies on a calibration partition, and measures them on
an evaluation partition grouped by source family.  The result is diagnostic
only because both partitions are generated/source-derived development data.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from ml.metrics import summarize
from ml.selection import (
    apply_conformal_policy,
    fit_conformal_policy,
    fit_margin_policy,
    fit_policy,
)


def _load_rows(path: Path) -> list[dict]:
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not rows or any(row.get("split") != "dev" for row in rows):
        raise ValueError("split-policy transfer accepts development-only input")
    ids = [row["id"] for row in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("split-policy transfer requires distinct row IDs")
    return rows


def _partition_rows(rows: list[dict]) -> tuple[list[dict], list[dict], dict]:
    """Make a deterministic grouped calibration/evaluation partition.

    In-scope observations are grouped by source family so paraphrases from one
    source cannot cross the policy boundary.  Synthetic OOS rows have no source
    family, so their sorted IDs are alternated to keep both partitions' OOS
    denominators explicit.
    """
    in_scope = [row for row in rows if any(row["labels"].values())]
    out_of_scope = [row for row in rows if not any(row["labels"].values())]
    families = sorted({row.get("source_family") for row in in_scope})
    if not families or not out_of_scope:
        raise ValueError("both grouped in-scope and OOS development rows are required")
    family_partition = {family: index % 2 for index, family in enumerate(families)}
    row_partition = {}
    for row in in_scope:
        family = row.get("source_family")
        if not family:
            raise ValueError("in-scope rows must carry a source family")
        row_partition[row["id"]] = family_partition[family]
    for index, row in enumerate(sorted(out_of_scope, key=lambda item: item["id"])):
        row_partition[row["id"]] = index % 2
    partitions = [
        [row for row in rows if row_partition[row["id"]] == partition]
        for partition in (0, 1)
    ]
    if any(not any(row["labels"].values()) for row in partitions[0]) is False:
        raise ValueError("calibration partition must contain OOS rows")
    if any(not any(row["labels"].values()) for row in partitions[1]) is False:
        raise ValueError("evaluation partition must contain OOS rows")
    metadata = {
        "strategy": "source_family_round_robin_plus_oos_id_alternation",
        "family_count": len(families),
        "family_partition_counts": {
            str(partition): sum(value == partition for value in family_partition.values())
            for partition in (0, 1)
        },
        "partition_counts": {
            "calibration": {
                "rows": len(partitions[0]),
                "in_scope": sum(any(row["labels"].values()) for row in partitions[0]),
                "out_of_scope": sum(not any(row["labels"].values()) for row in partitions[0]),
            },
            "evaluation": {
                "rows": len(partitions[1]),
                "in_scope": sum(any(row["labels"].values()) for row in partitions[1]),
                "out_of_scope": sum(not any(row["labels"].values()) for row in partitions[1]),
            },
        },
    }
    return partitions[0], partitions[1], metadata


def _subset(mapping: dict, rows: list[dict]) -> dict:
    return {row["id"]: mapping[row["id"]] for row in rows}


def _scope_subset(mapping: dict, rows: list[dict]) -> dict:
    return {row["id"]: mapping[row["id"]] for row in rows}


def _rate(numerator: int, denominator: int) -> dict:
    return {
        "numerator": numerator,
        "denominator": denominator,
        "estimate": numerator / denominator if denominator else None,
    }


def _conformal_evaluation(rows: list[dict], predictions: dict, policy: dict) -> dict:
    in_scope = [row for row in rows if any(row["labels"].values())]
    out_of_scope = [row for row in rows if not any(row["labels"].values())]
    set_hits = bounded_hits = accepted_in_scope = accepted_oos = 0
    singleton_correct = singleton_emitted = 0
    for row in rows:
        result = apply_conformal_policy(predictions[row["id"]], policy)
        relevant = {concept for concept, value in row["labels"].items() if value}
        hit = bool(relevant.intersection(result["prediction_set"]))
        if relevant:
            set_hits += int(hit)
            accepted_in_scope += int(result["accepted"])
            bounded_hits += int(result["accepted"] and hit)
            singleton_emitted += int(result["accepted"] and result["set_size"] == 1)
            singleton_correct += int(result["accepted"] and result["set_size"] == 1 and hit)
        else:
            accepted_oos += int(result["accepted"])
    return {
        "in_scope_observations": len(in_scope),
        "out_of_scope_observations": len(out_of_scope),
        "set_coverage": _rate(set_hits, len(in_scope)),
        "bounded_set_coverage": _rate(bounded_hits, len(in_scope)),
        "bounded_coverage": _rate(accepted_in_scope, len(in_scope)),
        "oos_false_suggestion": _rate(accepted_oos, len(out_of_scope)),
        "singleton_accuracy": _rate(singleton_correct, singleton_emitted),
    }


def _policy_report(name: str, calibration: list[dict], evaluation: list[dict], predictions: dict, scope: dict) -> dict:
    fit = {
        "score": fit_policy,
        "margin": fit_margin_policy,
        "conformal": fit_conformal_policy,
    }[name]
    selected = fit(calibration, _subset(predictions, calibration))
    report = {"selection": selected, "evaluation": None}
    if selected.get("status") != "SELECTED":
        return report
    evaluation_predictions = _subset(predictions, evaluation)
    evaluation_scope = _scope_subset(scope, evaluation)
    if name == "score":
        report["evaluation"] = summarize(
            evaluation, evaluation_predictions, selected["policy"]["threshold"],
            scope_decisions=evaluation_scope,
        )
    elif name == "margin":
        report["evaluation"] = summarize(
            evaluation, evaluation_predictions, selected["policy"]["threshold"],
            scope_decisions=evaluation_scope,
            margin_threshold=selected["policy"]["margin"],
        )
    else:
        report["evaluation"] = _conformal_evaluation(
            evaluation, evaluation_predictions, selected,
        )
    return report


def run(args: argparse.Namespace) -> None:
    rows = _load_rows(args.data)
    result = json.loads(args.result.read_text(encoding="utf-8"))
    if result.get("status") != "DIAGNOSTIC_ONLY_NO_PROMOTION":
        raise ValueError("only diagnostic prediction artifacts may be transferred")
    predictions = result.get("predictions")
    scope = result.get("scope_decisions")
    if not isinstance(predictions, dict) or not isinstance(scope, dict):
        raise ValueError("prediction artifacts must contain predictions and scope decisions")
    if {row["id"] for row in rows} != set(predictions) or set(predictions) != set(scope):
        raise ValueError("data, predictions and scope decisions must have identical IDs")
    calibration, evaluation, partition = _partition_rows(rows)
    output = {
        "schema_version": 1,
        "status": "DIAGNOSTIC_SPLIT_TRANSFER_NO_PROMOTION",
        "promotion_allowed": False,
        "independent_held_out": False,
        "candidate": result.get("candidate"),
        "data_sha256": hashlib.sha256(args.data.read_bytes()).hexdigest(),
        "source_result_sha256": hashlib.sha256(args.result.read_bytes()).hexdigest(),
        "source_result": str(args.result),
        "partition": partition,
        "policies": {
            name: _policy_report(name, calibration, evaluation, predictions, scope)
            for name in ("score", "margin", "conformal")
        },
        "method": {
            "calibration_split": "dev/calibration partition",
            "evaluation_split": "dev/evaluation partition",
            "selection_is_disjoint_from_evaluation": True,
            "grouping": partition["strategy"],
        },
        "source_code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "limitations": [
            "Both partitions are generated/source-derived development data.",
            "No teacher adjudication, authentic observations or sealed subject-held-out benchmark.",
            "OOS control is empirical on the calibration and evaluation partitions, not a deployment guarantee.",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
    print(json.dumps({
        "candidate": output["candidate"],
        "status": output["status"],
        "partition": partition["partition_counts"],
        "score": output["policies"]["score"]["evaluation"] is not None,
        "margin": output["policies"]["margin"]["evaluation"] is not None,
        "conformal": output["policies"]["conformal"]["evaluation"] is not None,
    }))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--result", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args())
