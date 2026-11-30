"""Evaluate an adapted listwise/pairwise ranker on development-only records.

This deliberately reports raw ranking and policy feasibility separately.  A
failed policy has no executable threshold; the evaluator never substitutes one.
"""

import argparse
import gc
import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path

import torch

from khtn.ai.relevance_model import RelevanceModel, checkpoint_hash, file_hash
from ml.embedding_retriever import EmbeddingRetriever
from ml.evaluate import lexical, select_device, synchronize
from ml.metrics import summarize
from ml.retrieval import BM25, reciprocal_rank_fusion
from ml.selection import fit_policy
from khtn.ai.scope_gate import scope_decisions


def _cross_scores(model, rows, concepts, device):
    ids = sorted(concepts)
    scores = {}
    latencies = []
    for row in rows:
        synchronize(device)
        started = time.perf_counter()
        with torch.inference_mode():
            values = model([row["text"]] * len(ids), [concepts[cid] for cid in ids])
        synchronize(device)
        latencies.append((time.perf_counter() - started) * 1000)
        scores[row["id"]] = dict(zip(ids, torch.sigmoid(values).detach().cpu().tolist()))
    return scores, latencies


def _report(rows, scores, decisions):
    raw = summarize(rows, scores, 0.0)
    policy = fit_policy(rows, scores)
    selected = None
    if policy["policy"] is not None:
        selected = summarize(rows, scores, policy["policy"]["threshold"])
    scope_threshold = policy["policy"]["threshold"] if policy["policy"] is not None else 0.0
    return {
        "raw_ranking": raw,
        "policy": policy,
        "selected": selected,
        "scope_gated": {
            "raw_ranking": summarize(rows, scores, 0.0, scope_decisions=decisions),
            "selected": summarize(rows, scores, scope_threshold, scope_decisions=decisions),
            "threshold_source": "development_policy" if policy["policy"] is not None else "raw_diagnostic",
        },
    }


def main(args):
    rows = [
        json.loads(line)
        for line in args.data.read_text().splitlines()
        if line.strip()
    ]
    if not rows or any(row.get("split") != "dev" for row in rows):
        raise ValueError("Adapted ranker evaluation accepts development-only input")
    content = json.loads(args.content.read_text())
    concepts = {item["id"]: item["title"] + ". " + item["description"] for item in content["concepts"]}
    device = select_device(args.device)
    torch.set_num_threads(2)
    args.output.mkdir(parents=True, exist_ok=False)
    checkpoint_sha256 = checkpoint_hash(args.checkpoint)[0]
    manifest = json.loads((args.checkpoint / "manifest.json").read_text())
    if checkpoint_sha256 != manifest["checkpoint_sha256"]:
        raise ValueError("Checkpoint manifest hash mismatch")
    if manifest["objective"] not in {"ranknet", "listnet"} or manifest["batch_unit"] != "observations":
        raise ValueError("RankNet/ListNet observation-batch checkpoint required")
    if manifest["content_id"] != content["id"]:
        raise ValueError("Checkpoint/content version mismatch")
    base_sha256 = checkpoint_hash(args.base)[0]
    if base_sha256 != manifest["base_checkpoint_sha256"]:
        raise ValueError("Exact adaptation base required")
    protocol = {
        "status": f"DEVELOPMENT_ONLY_{manifest['objective'].upper()}_DIAGNOSTIC",
        "objective": manifest["objective"],
        "independent_held_out": False,
        "promotion_allowed": False,
        "data_sha256": file_hash(args.data),
        "content_sha256": file_hash(args.content),
        "checkpoint_sha256": checkpoint_sha256,
        "base_checkpoint_sha256": base_sha256,
        "selection_split": "dev",
        "raw_threshold": 0.0,
        "scope_gate": "scope-gate-v1",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    (args.output / "protocol.json").write_text(json.dumps(protocol, indent=2) + "\n")

    trained = RelevanceModel.load(args.checkpoint).to(device)
    trained_scores, latency = _cross_scores(trained, rows, concepts, device)
    del trained
    gc.collect()

    e5 = EmbeddingRetriever(args.base, concepts, recipe="e5", device=device)
    e5_scores = {row["id"]: e5.score(row["text"]) for row in rows}
    del e5
    gc.collect()
    bm25 = BM25(concepts)
    bm25_scores = {row["id"]: bm25.score(row["text"]) for row in rows}
    lexical_scores = {row["id"]: lexical(row["text"], concepts) for row in rows}
    hybrid_scores = {
        row["id"]: reciprocal_rank_fusion(bm25_scores[row["id"]], e5_scores[row["id"]])
        for row in rows
    }
    candidates = {
        "e5": e5_scores,
        "bm25": bm25_scores,
        "lexical": lexical_scores,
        "bm25_e5_rrf": hybrid_scores,
    }
    trained_name = f"{manifest['objective']}_e5"
    # Keep the trained predictions in a separately named object so a future
    # refactor cannot accidentally replace them with the frozen baseline.
    candidates[trained_name] = trained_scores
    decisions = scope_decisions(rows)
    reports = {name: _report(rows, scores, decisions) for name, scores in candidates.items()}
    operation = {
        trained_name: {
            "p95_ms": sorted(latency)[max(0, math.ceil(0.95 * len(latency)) - 1)],
            "observations": len(rows),
            "device": str(device),
            "method": "synchronized cross-encoder batches by observation; model load excluded",
            "gpu": torch.cuda.get_device_name(device) if device.type == "cuda" else None,
            "peak_allocated_bytes": torch.cuda.max_memory_allocated(device)
            if device.type == "cuda"
            else None,
        }
    }
    result = {
        "protocol": protocol,
        "operation": operation,
        "observations": len(rows),
        "reports": reports,
        "scope_decisions": decisions,
        "predictions": candidates,
        "finished_at": datetime.now(timezone.utc).isoformat(),
        "status": "DEVELOPMENT_ONLY_NO_PROMOTION",
    }
    (args.output / "result.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(
        json.dumps(
            {
                name: {
                    "top1": report["raw_ranking"]["raw_top1"]["estimate"],
                    "top3": report["raw_ranking"]["raw_top3"]["estimate"],
                    "policy_status": report["policy"]["status"],
                }
                for name, report in reports.items()
            }
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ["data", "content", "base", "checkpoint", "output"]:
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--device", choices=["cpu", "cuda", "mps"], default="cpu")
    main(parser.parse_args())
