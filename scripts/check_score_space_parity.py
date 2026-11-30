"""Check raw E5 cosine diagnostics against the bounded serving score space.

The retriever keeps raw cosine scores for scientific diagnostics.  The
loopback ranker clips those values to ``[0, 1]`` to satisfy the adapter
contract.  This check makes the boundary explicit and fails if clipping
changes a top-one/top-three ranking, a conformal set, or the emitted set on
the supplied development artifact.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from ml.embedding_retriever import to_serving_score
from ml.selection import apply_conformal_policy


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _ranking(scores: dict[str, float]) -> list[str]:
    return sorted(scores, key=lambda concept: (-scores[concept], concept))


def run(args: argparse.Namespace) -> dict:
    source = json.loads(args.result.read_text(encoding="utf-8"))
    if source.get("status") != "DIAGNOSTIC_ONLY_NO_PROMOTION":
        raise ValueError("score-space parity accepts diagnostic prediction artifacts only")
    predictions = source.get("predictions")
    if not isinstance(predictions, dict) or not predictions:
        raise ValueError("prediction artifact must contain a nonempty mapping")
    policy_document = json.loads(args.policy.read_text(encoding="utf-8"))
    if policy_document.get("status") != "DEVELOPMENT_ONLY_CONFORMAL_POLICY":
        raise ValueError("score-space parity requires the development conformal policy")
    policy = policy_document.get("policy")
    if not isinstance(policy, dict) or policy.get("policy_type") != "split_conformal_prediction_set":
        raise ValueError("policy must contain a split-conformal prediction-set policy")

    score_count = negative_count = changed_count = 0
    top1_changed = top3_changed = margin_changed = conformal_changed = 0
    raw_in_contract = True
    serving_in_contract = True
    examples = []
    for row_id, raw_scores in sorted(predictions.items()):
        if not isinstance(raw_scores, dict) or not raw_scores:
            raise ValueError(f"row {row_id} has no score mapping")
        serving_scores = {
            concept: to_serving_score(score) for concept, score in raw_scores.items()
        }
        score_count += len(raw_scores)
        negative_count += sum(float(score) < 0 for score in raw_scores.values())
        changed = any(float(raw_scores[concept]) != serving_scores[concept] for concept in raw_scores)
        changed_count += int(changed)
        raw_in_contract = raw_in_contract and all(0 <= float(score) <= 1 for score in raw_scores.values())
        serving_in_contract = serving_in_contract and all(0 <= score <= 1 for score in serving_scores.values())

        raw_rank = _ranking(raw_scores)
        serving_rank = _ranking(serving_scores)
        top1_diff = raw_rank[:1] != serving_rank[:1]
        top3_diff = raw_rank[:3] != serving_rank[:3]
        raw_margin = raw_scores[raw_rank[0]] - raw_scores[raw_rank[1]] if len(raw_rank) > 1 else float("inf")
        serving_margin = (
            serving_scores[serving_rank[0]] - serving_scores[serving_rank[1]]
            if len(serving_rank) > 1 else float("inf")
        )
        margin_diff = raw_margin != serving_margin
        raw_set = apply_conformal_policy(raw_scores, policy)
        serving_set = apply_conformal_policy(serving_scores, policy)
        conformal_diff = raw_set != serving_set
        top1_changed += int(top1_diff)
        top3_changed += int(top3_diff)
        margin_changed += int(margin_diff)
        conformal_changed += int(conformal_diff)
        if (top1_diff or top3_diff or margin_diff or conformal_diff) and len(examples) < 10:
            examples.append({
                "id": row_id,
                "raw_top3": raw_rank[:3],
                "serving_top3": serving_rank[:3],
                "raw_conformal": raw_set,
                "serving_conformal": serving_set,
            })

    status = "PASS" if not any((top1_changed, top3_changed, margin_changed, conformal_changed)) else "REVIEW_REQUIRED"
    output = {
        "schema_version": 1,
        "id": "e5-score-space-parity-v1",
        "status": status,
        "promotion_allowed": False,
        "independent_held_out": False,
        "score_contract": "raw_cosine_for_diagnostics_then_finite_clip_to_[0,1]_for_ranker_api",
        "source_result": str(args.result),
        "source_result_sha256": _sha256(args.result),
        "policy": str(args.policy),
        "policy_sha256": _sha256(args.policy),
        "observations": len(predictions),
        "score_count": score_count,
        "negative_score_count": negative_count,
        "rows_with_clipped_scores": changed_count,
        "raw_scores_already_in_serving_contract": raw_in_contract,
        "serving_scores_in_contract": serving_in_contract,
        "behavioral_differences": {
            "top1_ranking_rows": top1_changed,
            "top3_ranking_rows": top3_changed,
            "top1_top2_margin_rows": margin_changed,
            "conformal_set_rows": conformal_changed,
        },
        "examples": examples,
        "limitations": [
            "This is a development artifact and does not establish held-out generalization.",
            "Raw lower-order ranking ties can change after clipping even when the serving policy is unchanged.",
            "Future score or threshold policies must rerun this check before serving.",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(output, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--result", type=Path, required=True)
    parser.add_argument("--policy", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    print(json.dumps(run(parser.parse_args()), ensure_ascii=False))
