"""Fit and evaluate a development-only split-conformal retrieval policy.

The command consumes scores from a frozen retrieval diagnostic.  It never
reads test/challenge rows and cannot mark a checkpoint or catalog promotable.
The full conformal set is reported separately from the bounded teacher-facing
set, because rejecting an over-large set changes the coverage guarantee.
"""

import argparse
import json
from pathlib import Path

from khtn.ai.relevance_model import file_hash
from ml.selection import apply_conformal_policy, fit_conformal_policy


def _rows(path):
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not rows or any(row.get("split") != "dev" for row in rows):
        raise ValueError("Conformal policy evaluation accepts development-only input")
    return rows


def _evaluate(rows, predictions, policy):
    in_scope = [row for row in rows if any(row["labels"].values())]
    out_of_scope = [row for row in rows if not any(row["labels"].values())]
    details = {}
    set_hits = 0
    accepted_hits = 0
    accepted_in_scope = 0
    singleton_correct = 0
    singleton_emitted = 0
    accepted_oos = 0
    total_set_size = 0
    for row in rows:
        result = apply_conformal_policy(predictions[row["id"]], policy)
        relevant = {concept for concept, value in row["labels"].items() if value}
        hit = bool(relevant.intersection(result["prediction_set"]))
        if relevant:
            set_hits += int(hit)
            accepted_in_scope += int(result["accepted"])
            accepted_hits += int(result["accepted"] and hit)
            singleton_emitted += int(result["accepted"] and result["set_size"] == 1)
            singleton_correct += int(
                result["accepted"] and result["set_size"] == 1 and hit
            )
        else:
            accepted_oos += int(result["accepted"])
        total_set_size += result["set_size"]
        details[row["id"]] = result

    def rate(numerator, denominator):
        return None if not denominator else numerator / denominator

    return {
        "in_scope_observations": len(in_scope),
        "out_of_scope_observations": len(out_of_scope),
        "set_coverage": {
            "numerator": set_hits,
            "denominator": len(in_scope),
            "estimate": rate(set_hits, len(in_scope)),
        },
        "bounded_set_coverage": {
            "numerator": accepted_hits,
            "denominator": len(in_scope),
            "estimate": rate(accepted_hits, len(in_scope)),
        },
        "bounded_coverage": {
            "numerator": accepted_in_scope,
            "denominator": len(in_scope),
            "estimate": rate(accepted_in_scope, len(in_scope)),
        },
        "oos_false_suggestion": {
            "numerator": accepted_oos,
            "denominator": len(out_of_scope),
            "estimate": rate(accepted_oos, len(out_of_scope)),
        },
        "singleton_accuracy": {
            "numerator": singleton_correct,
            "denominator": singleton_emitted,
            "estimate": rate(singleton_correct, singleton_emitted),
        },
        "mean_prediction_set_size": rate(total_set_size, len(rows)),
        "by_observation": details,
    }


def main(args):
    rows = _rows(args.data)
    source = json.loads(args.result.read_text(encoding="utf-8"))
    predictions = source["predictions"][args.candidate]
    if set(predictions) != {row["id"] for row in rows}:
        raise ValueError("Result/data observation IDs do not match")
    if args.frozen_policy:
        document = json.loads(args.frozen_policy.read_text(encoding="utf-8"))
        policy = document.get("policy")
        if policy is None and isinstance(document.get("selection"), dict):
            policy = document["selection"].get("policy")
        if not isinstance(policy, dict) or policy.get("policy_type") != "split_conformal_prediction_set":
            raise ValueError("Frozen conformal policy is unavailable")
        selection = {"status": "FROZEN", "policy": policy, "selection_split": "dev"}
        policy_source = file_hash(args.frozen_policy)
    else:
        policy = fit_conformal_policy(
            rows,
            predictions,
            target_coverage=args.target_coverage,
            max_set_size=args.max_set_size,
            max_oos=args.max_oos,
        )
        selection = {"status": policy["status"], "policy": policy, "selection_split": "dev"}
        policy_source = None
    report = _evaluate(rows, predictions, policy)
    output = {
        "status": "DEVELOPMENT_ONLY_CONFORMAL_POLICY",
        "promotion_allowed": False,
        "candidate": args.candidate,
        "data_sha256": file_hash(args.data),
        "source_result_sha256": file_hash(args.result),
        "policy_source_sha256": policy_source,
        "selection": selection,
        "evaluation": report,
        "scope_gate": source.get("scope_decisions"),
        "source_code_sha256": file_hash(Path(__file__)),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": selection["status"],
        "threshold": policy["effective_threshold"],
        "set_coverage": report["set_coverage"]["estimate"],
        "bounded_set_coverage": report["bounded_set_coverage"]["estimate"],
        "bounded_oos_false_suggestion": report["oos_false_suggestion"]["estimate"],
    }))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--result", type=Path, required=True)
    parser.add_argument("--candidate", default="e5")
    parser.add_argument("--frozen-policy", type=Path)
    parser.add_argument("--target-coverage", type=float, default=.90)
    parser.add_argument("--max-set-size", type=int, default=3)
    parser.add_argument("--max-oos", type=float, default=.05)
    parser.add_argument("--output", type=Path, required=True)
    main(parser.parse_args())
