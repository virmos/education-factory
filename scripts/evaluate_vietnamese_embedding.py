"""Evaluate a frozen Vietnamese sentence encoder on a dev-only projection.

This is a diagnostic challenger for the E5/BM25 controls.  The candidate model
expects PhoBERT word segmentation, so segmentation is part of the scored
pipeline and is recorded in the result.  The command refuses test, sealed-test
and challenge records and never writes a promotion-eligible artifact.
"""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import platform
from datetime import datetime, timezone
from pathlib import Path

import torch
from torch.nn import functional as F
from transformers import AutoModel, AutoTokenizer

from khtn.ai.relevance_model import checkpoint_hash, file_hash
from khtn.ai.scope_gate import scope_decisions
from ml.metrics import summarize
from ml.selection import apply_conformal_policy, fit_conformal_policy, fit_margin_policy, fit_policy


def _rows(path: Path) -> list[dict]:
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not rows or any(row.get("split") != "dev" for row in rows):
        raise ValueError("Vietnamese embedding evaluation accepts development-only input")
    return rows


def _device(value: str) -> torch.device:
    device = torch.device(value)
    if device.type == "cuda" and not torch.cuda.is_available():
        raise ValueError("CUDA requested but unavailable")
    if device.type == "mps" and not torch.backends.mps.is_available():
        raise ValueError("MPS requested but unavailable")
    return device


def _segment(texts: list[str], mode: str) -> list[str]:
    if mode == "none":
        return texts
    try:
        from pyvi.ViTokenizer import tokenize
    except ImportError as exc:  # pragma: no cover - exercised by environment setup
        raise RuntimeError("pyvi is required for the PhoBERT Vietnamese candidate") from exc
    return [tokenize(text) for text in texts]


def _weight_format(path: Path, requested: str) -> str:
    safe = (path / "model.safetensors").exists()
    pytorch = (path / "pytorch_model.bin").exists()
    if requested == "safetensors" and not safe:
        raise ValueError("safetensors weight format requested but model.safetensors is absent")
    if requested == "pytorch" and not pytorch:
        raise ValueError("pytorch weight format requested but pytorch_model.bin is absent")
    if requested == "auto":
        if safe:
            return "safetensors"
        if pytorch:
            return "pytorch"
        raise ValueError("model must contain model.safetensors or pytorch_model.bin")
    return requested


class VietnameseEmbedding:
    def __init__(
        self,
        path: Path,
        device: torch.device,
        max_length: int,
        batch_size: int,
        segmentation: str,
        weight_format: str,
        tokenizer_mode: str,
    ):
        self.path = path
        self.device = device
        self.max_length = max_length
        self.batch_size = batch_size
        self.segmentation = segmentation
        self.weight_format = _weight_format(path, weight_format)
        if tokenizer_mode == "auto":
            # Some sentence-transformers exports omit the SentencePiece model
            # required by the slow tokenizer while retaining tokenizer.json.
            tokenizer_mode = "fast" if (path / "tokenizer.json").exists() else "slow"
        self.tokenizer_mode = tokenizer_mode
        self.tokenizer = AutoTokenizer.from_pretrained(
            str(path), local_files_only=True, trust_remote_code=False,
            use_fast=tokenizer_mode == "fast",
        )
        self.model = AutoModel.from_pretrained(
            str(path),
            local_files_only=True,
            trust_remote_code=False,
            use_safetensors=self.weight_format == "safetensors",
        ).to(device)
        self.model.eval()
        self.model.requires_grad_(False)

    @torch.inference_mode()
    def encode(self, texts: list[str]) -> torch.Tensor:
        segmented = _segment(texts, self.segmentation)
        vectors = []
        for start in range(0, len(segmented), self.batch_size):
            tokens = self.tokenizer(
                segmented[start : start + self.batch_size],
                padding=True,
                truncation=True,
                max_length=self.max_length,
                return_tensors="pt",
            )
            tokens = {key: value.to(self.device) for key, value in tokens.items()}
            output = self.model(**tokens).last_hidden_state
            mask = tokens["attention_mask"].unsqueeze(-1)
            pooled = (output * mask).sum(1) / mask.sum(1).clamp(min=1)
            vectors.append(F.normalize(pooled, dim=1))
        return torch.cat(vectors)


def _conformal_report(rows, predictions, policy):
    in_scope = [row for row in rows if any(row["labels"].values())]
    out_of_scope = [row for row in rows if not any(row["labels"].values())]
    set_hits = bounded_hits = accepted_in_scope = accepted_oos = singleton_correct = singleton_emitted = 0
    details = {}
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
        details[row["id"]] = result

    def rate(numerator, denominator):
        return {"numerator": numerator, "denominator": denominator,
                "estimate": numerator / denominator if denominator else None}

    return {
        "in_scope_observations": len(in_scope),
        "out_of_scope_observations": len(out_of_scope),
        "set_coverage": rate(set_hits, len(in_scope)),
        "bounded_set_coverage": rate(bounded_hits, len(in_scope)),
        "bounded_coverage": rate(accepted_in_scope, len(in_scope)),
        "oos_false_suggestion": rate(accepted_oos, len(out_of_scope)),
        "singleton_accuracy": rate(singleton_correct, singleton_emitted),
        "by_observation": details,
    }


def run(args):
    rows = _rows(args.data)
    content = json.loads(args.content.read_text(encoding="utf-8"))
    concepts = {concept["id"]: concept["title"] + ". " + concept["description"]
                for concept in content["concepts"]}
    ids = sorted(concepts)
    device = _device(args.device)
    if device.type == "cpu":
        torch.set_num_threads(2)
    model = VietnameseEmbedding(
        args.model, device, args.max_length, args.batch_size, args.segmentation,
        args.weight_format, args.tokenizer_mode
    )
    catalog_vectors = model.encode([concepts[concept_id] for concept_id in ids])
    query_vectors = model.encode([row["text"] for row in rows])
    matrix = query_vectors @ catalog_vectors.T
    predictions = {
        row["id"]: {concept_id: float(matrix[index, column].item()) for column, concept_id in enumerate(ids)}
        for index, row in enumerate(rows)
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
        "model_path": str(args.model),
        "model_checkpoint_sha256": checkpoint_hash(args.model)[0],
        "model_revision": args.revision,
        "model_license": args.model_license,
        "model_card_url": args.model_card_url,
        "data_sha256": file_hash(args.data),
        "content_sha256": file_hash(args.content),
        "observations": len(rows),
        "data_origin_counts": {
            value: sum(row.get("data_origin") == value for row in rows)
            for value in sorted({row.get("data_origin") for row in rows})
        },
        "generated_count": sum(bool(row.get("generated")) for row in rows),
        "segmentation": {
            "library": "pyvi" if args.segmentation == "pyvi" else None,
            "version": importlib.metadata.version("pyvi") if args.segmentation == "pyvi" else None,
            "tokenizer": "ViTokenizer.tokenize" if args.segmentation == "pyvi" else "none",
            "required": args.segmentation == "pyvi",
        },
        "encoder": {"device": str(device), "torch": torch.__version__,
                    "python": platform.python_version(), "max_length": args.max_length,
                    "batch_size": args.batch_size, "aggregation": "dot_product_normalized_mean_pool",
                    "weight_format": model.weight_format,
                    "tokenizer": type(model.tokenizer).__name__,
                    "tokenizer_mode": model.tokenizer_mode},
        "reports": {
            "raw_ranking": summarize(rows, predictions, -2, scope_decisions=decisions),
            "score_policy": {"selection": score_policy,
                             "selected": summarize(rows, predictions,
                                                    score_policy["policy"]["threshold"],
                                                    scope_decisions=decisions)
                             if score_policy["policy"] else None},
            "margin_policy": {"selection": margin_policy,
                              "selected": summarize(rows, predictions,
                                                     margin_policy["policy"]["threshold"],
                                                     scope_decisions=decisions,
                                                     margin_threshold=margin_policy["policy"]["margin"])
                              if margin_policy["policy"] else None},
            "conformal_policy": {"selection": conformal_policy,
                                 "evaluation": _conformal_report(rows, predictions, conformal_policy)
                                 if conformal_policy["status"] == "SELECTED" else None},
        },
        "scope_decisions": decisions,
        "predictions": predictions,
        "source_code_sha256": file_hash(Path(__file__)),
        "finished_at": datetime.now(timezone.utc).isoformat(),
        "limitations": [
            "Rows are generated/source-derived and not teacher adjudicated.",
            "The development projection is not an independent sealed benchmark.",
            "Thresholds and conformal policy are fitted on this dev projection only.",
            "A model-card license statement does not replace legal review for serving content.",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
    print(json.dumps({
        "status": output["status"],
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
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--candidate", required=True,
                        help="Stable candidate identifier recorded in the diagnostic artifact")
    parser.add_argument("--revision", required=True)
    parser.add_argument("--model-card-url", required=True)
    parser.add_argument("--model-license", default="Apache-2.0 (model card; verify redistribution terms before serving)")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--device", choices=["cpu", "cuda", "mps"], default="cpu")
    parser.add_argument("--max-length", type=int, default=256)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--segmentation", choices=["pyvi", "none"], default="pyvi")
    parser.add_argument("--weight-format", choices=["auto", "safetensors", "pytorch"], default="auto")
    parser.add_argument("--tokenizer-mode", choices=["slow", "fast", "auto"], default="slow")
    run(parser.parse_args())
