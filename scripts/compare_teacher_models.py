"""Fixed development probe of the current eight-concept teacher model, not acceptance."""

import argparse
import hashlib
import json
from pathlib import Path
import statistics
import time
import torch
from khtn.ai.relevance_model import RelevanceModel, checkpoint_hash
from khtn.ai.scope_gate import classify_scope
from ml.embedding_retriever import EmbeddingRetriever
from ml.retrieval import BM25, reciprocal_rank_fusion

ROOT = Path(__file__).resolve().parents[1]


def run(output):
    if output.exists():
        raise ValueError("Do not overwrite diagnostic evidence")
    cases_path = ROOT / "demo/model-diagnostics/teacher-v1.json"
    fixture = json.loads(cases_path.read_text())
    if fixture["promotion_allowed"] or fixture["independent_reviewers"] != 0:
        raise ValueError("Development probe only")
    content = json.loads((ROOT / "demo/mvc-v1/content.json").read_text())
    concepts = {x["id"]: x["title"] + ". " + x["description"] for x in content["concepts"]}
    torch.set_num_threads(2)
    output.parent.mkdir(parents=True, exist_ok=True)
    report = {
        "promotion_allowed": False,
        "fixture_sha256": hashlib.sha256(cases_path.read_bytes()).hexdigest(),
        "selection": fixture["selection"],
        "models": {},
        "limitations": [
            "20 AI-authored development cases; not independent teacher labels",
            "No threshold selection; raw rank hit rates do not measure safe suggestion precision",
            "Eight-label demo catalog only; not whole curriculum",
        ],
    }
    sources = [
        "demo/model-diagnostics/teacher-v1.json",
        "demo/mvc-v1/content.json",
        "scripts/compare_teacher_models.py",
        "ml/embedding_retriever.py",
        "ml/retrieval.py",
        "src/khtn/ai/relevance_model.py",
        "src/khtn/ai/scope_gate.py",
    ]
    report["sources"] = {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in sources}
    models = [
        ("bm25", None),
        ("frozen_e5", ROOT / ".local/models/multilingual-e5-small"),
        ("current_seed17", ROOT / ".local/models/experimental-relevance-v1/seed-17"),
        (
            "balanced_seed17",
            ROOT / ".local/models/balanced-reproduction-bfae632b-8db3-43aa-bd37-7e34eaa6e8c1-mac/seed-17",
        ),
    ]
    for name, path in models:
        model = (
            BM25(concepts)
            if name == "bm25"
            else EmbeddingRetriever(path, concepts, recipe="e5")
            if name == "frozen_e5"
            else RelevanceModel.load(path)
        )
        identity = checkpoint_hash(path)[0] if path else None
        rows = []
        for case in fixture["cases"]:
            start = time.perf_counter()
            scores = (
                model.score(case["text"])
                if name in {"bm25", "frozen_e5"}
                else model.score(case["text"], concepts)
            )
            elapsed = (time.perf_counter() - start) * 1000
            ranking = sorted(scores, key=lambda x: (-scores[x], x))
            scope = classify_scope(case["text"], supported_topics=set(concepts))
            rows.append(
                {
                    "id": case["id"],
                    "expected": case["concept"],
                    "top3": ranking[:3],
                    "scores": scores,
                    "scope": scope["status"],
                    "ms": round(elapsed, 3),
                }
            )
        eligible = [r for r in rows if r["expected"]]
        accentless = [r for r in eligible if r["id"].endswith("2")]
        report["models"][name] = {
            "checkpoint_sha256": identity,
            "rows": rows,
            "top1_hits": sum(r["expected"] == r["top3"][0] for r in eligible),
            "top3_hits": sum(r["expected"] in r["top3"] for r in eligible),
            "eligible": len(eligible),
            "accentless_top1_hits": sum(r["expected"] == r["top3"][0] for r in accentless),
            "accentless_count": len(accentless),
            "median_ms": statistics.median(r["ms"] for r in rows),
        }
        print(
            name,
            {k: v for k, v in report["models"][name].items() if k not in ["rows", "checkpoint_sha256"]},
            flush=True,
        )
        del model
    training_path = ROOT / ".local/ml-data/experimental-v1.jsonl"
    training = [json.loads(line) for line in training_path.read_text().splitlines()]
    if any(r["split"] != "train" for r in training):
        raise ValueError("Prototype source must contain training records only")
    prototypes = {k: [v] for k, v in concepts.items()}
    for row in training:
        if row["rights_id"] != "original-generated-development" or row["no_match"]:
            continue
        for cid, relevant in row["labels"].items():
            if relevant:
                prototypes[cid].append(row["text"])
    report["prototype_protocol"] = {
        "status": "EXPLORATORY_AFTER_BASELINE",
        "promotion_allowed": False,
        "training_sha256": hashlib.sha256(training_path.read_bytes()).hexdigest(),
        "counts": {k: len(v) for k, v in prototypes.items()},
        "aggregation": "max",
        "rrf": "existing equal rank fusion, no parameter sweep",
    }
    dense_model = EmbeddingRetriever(ROOT / ".local/models/multilingual-e5-small", prototypes, recipe="e5")
    lexical = BM25({k: " ".join(v) for k, v in prototypes.items()})
    rows = []
    for case in fixture["cases"]:
        dense = dense_model.score(case["text"])
        bm = lexical.score(case["text"])
        rows.append(
            {
                "id": case["id"],
                "expected": case["concept"],
                "dense": dense,
                "bm25": bm,
                "rrf": reciprocal_rank_fusion(bm, dense),
            }
        )
    report["prototype_rows"] = rows
    report["prototype_summary"] = {}
    for name in ["dense", "bm25", "rrf"]:
        eligible = [r for r in rows if r["expected"]]
        def rank(r):
            return sorted(r[name], key=lambda k: (-r[name][k], k))
        report["prototype_summary"][name] = {
            "top1_hits": sum(rank(r)[0] == r["expected"] for r in eligible),
            "top3_hits": sum(r["expected"] in rank(r)[:3] for r in eligible),
            "eligible": len(eligible),
        }
    if any(
        hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != value
        for name, value in report["sources"].items()
    ):
        raise ValueError("Diagnostic source changed during inference")
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print("prototypes", report["prototype_summary"], flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    run(a.output)
