"""Evaluate a score-plus-margin policy without retuning a held-out diagnostic."""

import argparse
import json
from pathlib import Path

from khtn.ai.relevance_model import file_hash
from ml.metrics import summarize
from ml.selection import fit_margin_policy


def main(args):
    rows = [json.loads(line) for line in args.data.read_text().splitlines() if line.strip()]
    if not rows or any(row.get("split") != "dev" for row in rows):
        raise ValueError("Margin policy evaluation accepts development-only input")
    source = json.loads(args.result.read_text())
    predictions = source["predictions"][args.candidate]
    if set(predictions) != {row["id"] for row in rows}:
        raise ValueError("Result/data observation IDs do not match")
    decisions = source.get("scope_decisions")
    if args.frozen_policy:
        frozen = json.loads(args.frozen_policy.read_text())
        policy = frozen.get("policy")
        if policy is None and isinstance(frozen.get("selection"), dict):
            policy = frozen["selection"].get("policy")
        if policy is None:
            raise ValueError("Frozen margin policy is unavailable")
        selection = {
            "status": "FROZEN",
            "policy": policy,
            "selection_split": frozen.get("selection_split", "dev"),
            "policy_type": "score_and_top1_top2_margin",
        }
        policy_source = file_hash(args.frozen_policy)
    else:
        selection = fit_margin_policy(rows, predictions)
        policy_source = None
    policy = selection["policy"]
    threshold = policy["threshold"] if policy is not None else None
    margin = policy["margin"] if policy is not None else None
    output = {
        "status": "DEVELOPMENT_ONLY_MARGIN_POLICY",
        "promotion_allowed": False,
        "candidate": args.candidate,
        "data_sha256": file_hash(args.data),
        "source_result_sha256": file_hash(args.result),
        "policy_source_sha256": policy_source,
        "selection": selection,
        "raw_ranking": summarize(rows, predictions, -2, scope_decisions=decisions),
        "selected": summarize(rows, predictions, threshold, scope_decisions=decisions,
                               margin_threshold=margin) if policy is not None else None,
        "threshold": threshold,
        "margin": margin,
        "scope_gate": "scope-gate-v1" if decisions is not None else None,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output, indent=2, allow_nan=False) + "\n")
    print(json.dumps({
        "status": selection["status"],
        "policy": policy,
        "selected_top1": None if output["selected"] is None else output["selected"]["top1"]["estimate"],
        "selected_coverage": None if output["selected"] is None else output["selected"]["coverage"]["estimate"],
        "selected_oos": None if output["selected"] is None else output["selected"]["no_match_false_suggestion"]["estimate"],
    }))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--result", type=Path, required=True)
    parser.add_argument("--candidate", default="e5")
    parser.add_argument("--frozen-policy", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    main(parser.parse_args())
