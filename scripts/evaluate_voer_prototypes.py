"""Evaluate a candidate VOER prototype catalog without threshold retuning.

The runner is intentionally diagnostic-only.  It compares the same frozen
E5 checkpoint with the existing draft catalog and the provenance-linked VOER
enrichment on retired/generated data and a generated stress slice.  It never
uses these results for promotion.
"""

import argparse
import gc
import json
from datetime import datetime, timezone
from pathlib import Path

import torch

from khtn.ai.relevance_model import checkpoint_hash, file_hash
from khtn.ai.scope_gate import scope_decisions
from ml.embedding_retriever import EmbeddingRetriever
from ml.metrics import summarize
from ml.evaluate import select_device


def _rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _catalog(catalog_path):
    value = json.loads(catalog_path.read_text(encoding="utf-8"))
    concepts = {
        concept_id: item.get("fields", [item["text"]])
        for concept_id, item in value["prototypes"].items()
    }
    return value, concepts


def _score(model_path, concepts, rows, device):
    model = EmbeddingRetriever(model_path, concepts, recipe="e5", device=device, aggregation="max")
    predictions = {row["id"]: model.score(row["text"]) for row in rows}
    del model
    gc.collect()
    if device.type == "cuda":
        torch.cuda.empty_cache()
    return predictions


def _paired(base_summary, enriched_summary):
    base = base_summary["by_observation"]
    enriched = enriched_summary["by_observation"]
    ids = sorted(base)
    return {
        "observations": len(ids),
        "top1_changed": sum(base[i]["raw_top1"] != enriched[i]["raw_top1"] for i in ids),
        "top1_gain": sum(enriched[i]["raw_top1"] - base[i]["raw_top1"] for i in ids),
        "top3_changed": sum(base[i]["raw_top3"] != enriched[i]["raw_top3"] for i in ids),
        "top3_gain": sum(enriched[i]["raw_top3"] - base[i]["raw_top3"] for i in ids),
        "top1_flip_ids": [i for i in ids if base[i]["raw_top1"] != enriched[i]["raw_top1"]],
    }


def _topic_slice(rows, summary):
    by_id = summary["by_observation"]
    result = {}
    for concept_id in sorted(rows[0]["labels"]):
        selected = [by_id[row["id"]] for row in rows
                    if row["labels"].get(concept_id) == 1 and not row.get("ambiguous")]
        if not selected:
            continue
        result[concept_id] = {
            "observations": len(selected),
            "raw_top1": sum(item["raw_top1"] for item in selected) / len(selected),
            "raw_top3": sum(item["raw_top3"] for item in selected) / len(selected),
        }
    return result


def evaluate_dataset(model_path, catalogs, rows, device):
    decisions = scope_decisions(rows)
    reports = {}
    predictions_by_catalog = {}
    for catalog_name, concepts in catalogs.items():
        predictions = _score(model_path, concepts, rows, device)
        predictions_by_catalog[catalog_name] = predictions
        reports[catalog_name] = summarize(
            rows, predictions, -2, scope_decisions=decisions
        )
        reports[catalog_name]["topic_slice"] = _topic_slice(rows, reports[catalog_name])
    return {
        "rows": len(rows),
        "scope_status_counts": {
            status: sum(1 for value in decisions.values() if value["status"] == status)
            for status in sorted({value["status"] for value in decisions.values()})
        },
        "reports": {
            name: {key: value for key, value in report.items() if key != "by_observation"}
            for name, report in reports.items()
        },
        "paired_base_to_voer": _paired(reports["draft"], reports["voer"]),
        # Keep a compact per-row record for auditability without duplicating all
        # model scores.  Scores remain reproducible from the fingerprints.
        "top1_by_observation": {
            name: {row_id: reports[name]["by_observation"][row_id]["raw_top1"]
                   for row_id in sorted(reports[name]["by_observation"])}
            for name in reports
        },
    }


def main(args):
    device = select_device(args.device)
    torch.set_num_threads(2)
    draft, draft_concepts = _catalog(args.draft_catalog)
    voer, voer_concepts = _catalog(args.voer_catalog)
    if draft["content_id"] != voer["content_id"]:
        raise ValueError("draft and VOER catalog content IDs differ")
    if set(draft_concepts) != set(voer_concepts):
        raise ValueError("draft and VOER catalog vocabularies differ")
    datasets = {
        "retired_dev": _rows(args.retired_data),
        "synthetic_stress": _rows(args.stress_data),
    }
    if any(row.get("split") != "dev" for rows in datasets.values() for row in rows):
        raise ValueError("all inputs must be development-only")
    catalogs = {"draft": draft_concepts, "voer": voer_concepts}
    result = {
        "id": args.id,
        "status": "EXPERIMENTAL_VOER_RETRIEVAL_DIAGNOSTIC_ONLY",
        "promotion_allowed": False,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "device": str(device),
        "model": {
            "path": str(args.model),
            "sha256": checkpoint_hash(args.model)[0],
            "recipe": "e5",
            "aggregation": "max",
        },
        "catalogs": {
            "draft": {"id": draft["id"], "sha256": file_hash(args.draft_catalog)},
            "voer": {"id": voer["id"], "sha256": file_hash(args.voer_catalog)},
        },
        "datasets": {
            name: {
                "path": str(path),
                "sha256": file_hash(path),
                "rows": len(datasets[name]),
                "origin": "retired/generated development diagnostic",
            }
            for name, path in [("retired_dev", args.retired_data), ("synthetic_stress", args.stress_data)]
        },
        "method": {
            "score_threshold": -2,
            "threshold_retuned": False,
            "scope_gate": "scope-gate-v1",
            "comparison": "paired raw ranking with the same checkpoint and observations",
        },
        "results": {},
        "limitations": [
            "Both corpora are generated or retired and cannot support teacher-use promotion.",
            "VOER page mappings are candidate hypotheses pending page-exception, legal, and subject review.",
            "Raw ranking does not establish evidence entailment, calibration, or teacher trust.",
        ],
    }
    for name, rows in datasets.items():
        result["results"][name] = evaluate_dataset(args.model, catalogs, rows, device)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
    print(json.dumps({
        name: {
            catalog: {
                "raw_top1": report["reports"][catalog]["raw_top1"]["estimate"],
                "raw_top3": report["reports"][catalog]["raw_top3"]["estimate"],
            }
            for catalog in report["reports"]
        }
        for name, report in result["results"].items()
    }, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--draft-catalog", type=Path, required=True)
    parser.add_argument("--voer-catalog", type=Path, required=True)
    parser.add_argument("--retired-data", type=Path, required=True)
    parser.add_argument("--stress-data", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--id", required=True)
    parser.add_argument("--device", choices=["cpu", "cuda", "mps"], default="cpu")
    main(parser.parse_args())
