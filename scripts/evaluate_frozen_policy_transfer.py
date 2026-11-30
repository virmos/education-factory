"""Apply a frozen score-and-margin policy to a new prototype catalog.

The policy is copied from a development selection and is never retuned here.
This runner is for transfer diagnostics only; it does not establish calibrated
probabilities or promotion evidence.
"""

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from khtn.ai.relevance_model import checkpoint_hash, file_hash
from khtn.ai.scope_gate import scope_decisions
from ml.embedding_retriever import EmbeddingRetriever
from ml.metrics import summarize
from ml.evaluate import select_device


def rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def catalog(path):
    value = json.loads(path.read_text(encoding="utf-8"))
    concepts = {key: item.get("fields", [item["text"]]) for key, item in value["prototypes"].items()}
    return value, concepts


def main(args):
    policy_doc = json.loads(args.policy.read_text())
    policy = policy_doc.get("policy") or policy_doc.get("selection", {}).get("policy")
    if not isinstance(policy, dict):
        raise ValueError("policy document has no selected score-and-margin policy")
    draft, draft_concepts = catalog(args.draft_catalog)
    enriched, enriched_concepts = catalog(args.enriched_catalog)
    if draft["content_id"] != enriched["content_id"]:
        raise ValueError("catalog content IDs differ")
    if policy_doc.get("content_id") != draft["content_id"]:
        raise ValueError("policy content does not match catalogs")
    if args.enriched_catalog and policy_doc.get("catalog_sha256") not in {None, file_hash(args.enriched_catalog)}:
        raise ValueError("policy is not bound to the enriched catalog")
    data = rows(args.data)
    if any(row.get("split") != "dev" for row in data):
        raise ValueError("policy transfer accepts development-only observations")
    decisions = scope_decisions(data)
    reports = {}
    for name, concepts in [("draft", draft_concepts), ("enriched", enriched_concepts)]:
        model = EmbeddingRetriever(args.model, concepts, recipe="e5", device=select_device(args.device), aggregation="max")
        predictions = {row["id"]: model.score(row["text"]) for row in data}
        reports[name] = summarize(
            data,
            predictions,
            float(policy["threshold"]),
            scope_decisions=decisions,
            margin_threshold=float(policy["margin"]),
        )
    def compact(report):
        return {key: value for key, value in report.items() if key != "by_observation"}
    draft_by = reports["draft"]["by_observation"]
    enriched_by = reports["enriched"]["by_observation"]
    comparable = sorted(draft_by)
    result = {
        "id": args.id,
        "status": "EXPERIMENTAL_FROZEN_POLICY_TRANSFER_DIAGNOSTIC_ONLY",
        "promotion_allowed": False,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "policy": {
            "path": str(args.policy),
            "sha256": file_hash(args.policy),
            "threshold": float(policy["threshold"]),
            "margin": float(policy["margin"]),
            "threshold_retuned": False,
        },
        "model": {"path": str(args.model), "sha256": checkpoint_hash(args.model)[0]},
        "catalogs": {
            "draft": {"id": draft["id"], "sha256": file_hash(args.draft_catalog)},
            "enriched": {"id": enriched["id"], "sha256": file_hash(args.enriched_catalog)},
        },
        "data": {"path": str(args.data), "sha256": file_hash(args.data), "rows": len(data)},
        "reports": {"draft": compact(reports["draft"]), "enriched": compact(reports["enriched"])},
        "paired_transfer": {
            "observations": len(comparable),
            "emitted_change": sum(enriched_by[key]["emitted"] - draft_by[key]["emitted"] for key in comparable),
            "top1_change": sum(enriched_by[key]["top1"] - draft_by[key]["top1"] for key in comparable),
            "top3_change": sum(enriched_by[key]["top3"] - draft_by[key]["top3"] for key in comparable),
            "changed_ids": [key for key in comparable if enriched_by[key]["top1"] != draft_by[key]["top1"]],
        },
        "limitations": [
            "Policy was selected on generated development data and transferred without retuning.",
            "This corpus is synthetic and unreviewed; metrics cannot support teacher-use promotion.",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
    print(json.dumps({
        name: {key: reports[name][key]["estimate"] for key in ["top1", "top3", "coverage", "no_match_false_suggestion"]}
        for name in reports
    }, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--draft-catalog", type=Path, required=True)
    parser.add_argument("--enriched-catalog", type=Path, required=True)
    parser.add_argument("--policy", type=Path, required=True)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--id", required=True)
    parser.add_argument("--device", choices=["cpu", "cuda", "mps"], default="cpu")
    main(parser.parse_args())
