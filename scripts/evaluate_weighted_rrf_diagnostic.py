"""Evaluate a weighted BM25/dense rank-fusion challenger on dev only.

The dense prediction artifact is immutable; this runner recomputes BM25 from
the declared catalog and fuses within-source ranks.  It never reads test,
sealed-test or challenge rows and cannot produce a promotion-eligible result.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from khtn.ai.relevance_model import file_hash
from khtn.ai.scope_gate import scope_decisions
from ml.metrics import summarize
from ml.retrieval import BM25, weighted_reciprocal_rank_fusion
from ml.selection import fit_conformal_policy, fit_margin_policy, fit_policy


def _rows(path: Path) -> list[dict]:
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not rows or any(row.get("split") != "dev" for row in rows):
        raise ValueError("weighted RRF evaluation accepts development-only input")
    if len({row["id"] for row in rows}) != len(rows):
        raise ValueError("weighted RRF evaluation requires distinct row IDs")
    return rows


def run(args: argparse.Namespace) -> None:
    rows = _rows(args.data)
    content = json.loads(args.content.read_text(encoding="utf-8"))
    concepts = {
        concept["id"]: concept["title"] + ". " + concept["description"]
        for concept in content["concepts"]
    }
    dense_result = json.loads(args.dense_result.read_text(encoding="utf-8"))
    if dense_result.get("status") != "DIAGNOSTIC_ONLY_NO_PROMOTION":
        raise ValueError("dense input must be a diagnostic-only prediction artifact")
    dense = dense_result.get("predictions")
    if not isinstance(dense, dict) or set(dense) != {row["id"] for row in rows}:
        raise ValueError("dense predictions and dev rows must have identical IDs")
    if any(set(scores) != set(concepts) for scores in dense.values()):
        raise ValueError("dense prediction vocabulary does not match the catalog")
    if args.bm25_weight <= 0 or args.dense_weight <= 0 or args.rrf_k <= 0:
        raise ValueError("weights and rank constant must be positive")

    index = BM25(concepts, k1=args.bm25_k1, b=args.bm25_b)
    predictions = {
        row["id"]: weighted_reciprocal_rank_fusion(
            index.score(row["text"]), dense[row["id"]],
            weights=[args.bm25_weight, args.dense_weight], k=args.rrf_k,
        )
        for row in rows
    }
    decisions = scope_decisions(rows)
    score_policy = fit_policy(rows, predictions)
    margin_policy = fit_margin_policy(rows, predictions)
    conformal_policy = fit_conformal_policy(rows, predictions)
    output = {
        "schema_version": 1,
        "status": "DIAGNOSTIC_ONLY_NO_PROMOTION",
        "promotion_allowed": False,
        "independent_held_out": False,
        "candidate": args.candidate,
        "data_sha256": file_hash(args.data),
        "content_sha256": file_hash(args.content),
        "dense_result": str(args.dense_result),
        "dense_result_sha256": file_hash(args.dense_result),
        "dense_candidate": dense_result.get("candidate"),
        "parameters": {
            "bm25_k1": args.bm25_k1,
            "bm25_b": args.bm25_b,
            "bm25_weight": args.bm25_weight,
            "dense_weight": args.dense_weight,
            "rrf_k": args.rrf_k,
            "rank_fusion": "weighted_reciprocal_rank_fusion",
        },
        "observations": len(rows),
        "reports": {
            "raw_ranking": summarize(rows, predictions, -2, scope_decisions=decisions),
            "score_policy": {
                "selection": score_policy,
                "selected": summarize(
                    rows, predictions, score_policy["policy"]["threshold"],
                    scope_decisions=decisions,
                ) if score_policy["policy"] else None,
            },
            "margin_policy": {
                "selection": margin_policy,
                "selected": summarize(
                    rows, predictions, margin_policy["policy"]["threshold"],
                    scope_decisions=decisions,
                    margin_threshold=margin_policy["policy"]["margin"],
                ) if margin_policy["policy"] else None,
            },
            "conformal_policy": {"selection": conformal_policy},
        },
        "scope_decisions": decisions,
        "predictions": predictions,
        "source_code_sha256": file_hash(Path(__file__)),
        "limitations": [
            "Rows are generated/source-derived and not teacher adjudicated.",
            "The development projection is not an independent sealed benchmark.",
            "Thresholds and conformal policy are fitted on this dev projection only.",
            "The weighted parameters are a diagnostic choice and require transfer validation.",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
    print(json.dumps({
        "candidate": output["candidate"],
        "raw_top1": output["reports"]["raw_ranking"]["raw_top1"]["estimate"],
        "raw_top3": output["reports"]["raw_ranking"]["raw_top3"]["estimate"],
        "score_policy": score_policy["status"],
        "margin_policy": margin_policy["status"],
        "conformal_policy": conformal_policy["status"],
    }))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--content", type=Path, required=True)
    parser.add_argument("--dense-result", type=Path, required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--bm25-weight", type=float, default=0.3)
    parser.add_argument("--dense-weight", type=float, default=0.7)
    parser.add_argument("--rrf-k", type=int, default=60)
    parser.add_argument("--bm25-k1", type=float, default=1.2)
    parser.add_argument("--bm25-b", type=float, default=0.75)
    run(parser.parse_args())
