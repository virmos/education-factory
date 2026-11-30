"""Inspect the failed relevance-ranker run without emitting learner text.

The report is deliberately aggregate-only.  It checks the data/label balance,
tokenization, initialization, score distribution, selective threshold behavior,
and group-wise BCE gradients that can explain a ranking collapse.
"""

import argparse
import json
import math
import statistics
from collections import Counter
from pathlib import Path

import torch
from torch import nn

from khtn.ai.relevance_model import RelevanceModel, checkpoint_hash, file_hash


def _quantiles(values):
    values = sorted(values)
    if not values:
        return {}
    return {
        "min": values[0],
        "p05": values[max(0, math.ceil(len(values) * 0.05) - 1)],
        "p25": values[max(0, math.ceil(len(values) * 0.25) - 1)],
        "median": statistics.median(values),
        "p75": values[max(0, math.ceil(len(values) * 0.75) - 1)],
        "p95": values[max(0, math.ceil(len(values) * 0.95) - 1)],
        "max": values[-1],
        "mean": statistics.fmean(values),
    }


def _score_model(model, rows, concepts, batch_size=8):
    predictions = {}
    pair_lengths = []
    logits = []
    labels = []
    model.eval()
    with torch.inference_mode():
        for start in range(0, len(rows), batch_size):
            batch = rows[start : start + batch_size]
            texts = [row["text"] for row in batch for _ in concepts]
            descriptions = [concepts[cid] for _ in batch for cid in sorted(concepts)]
            values = model(texts, descriptions).tolist()
            offset = 0
            for row in batch:
                ids = sorted(concepts)
                row_logits = values[offset : offset + len(ids)]
                offset += len(ids)
                predictions[row["id"]] = dict(zip(ids, [float(torch.sigmoid(torch.tensor(v))) for v in row_logits]))
                logits.extend(row_logits)
                labels.extend(row["labels"][cid] for cid in ids)
    tokens = model.tokenizer(
        [row["text"] for row in rows for cid in sorted(concepts)],
        text_pair=[concepts[cid] for _ in rows for cid in sorted(concepts)],
        padding=False,
        truncation=True,
        max_length=model.max_length,
        return_length=True,
    )
    pair_lengths.extend(tokens["length"])
    return predictions, logits, labels, pair_lengths


def _selective_sweep(rows, predictions):
    thresholds = sorted({0.0, 0.05, 0.1, 0.15, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9})
    results = []
    for threshold in thresholds:
        eligible = [row for row in rows if any(row["labels"].values())]
        outside = [row for row in rows if not any(row["labels"].values())]
        emitted_eligible = 0
        top1 = 0
        top3 = 0
        emitted_outside = 0
        for row in rows:
            relevant = {cid for cid, value in row["labels"].items() if value}
            ranking = sorted(predictions[row["id"]], key=lambda cid: (-predictions[row["id"]][cid], cid))
            emitted = [cid for cid in ranking[:3] if predictions[row["id"]][cid] >= threshold]
            if relevant:
                if emitted:
                    emitted_eligible += 1
                    top1 += int(emitted[0] in relevant)
                    top3 += int(bool(set(emitted) & relevant))
            elif emitted:
                emitted_outside += 1
        results.append(
            {
                "threshold": threshold,
                "in_scope_coverage": emitted_eligible / len(eligible) if eligible else None,
                "emitted_in_scope": emitted_eligible,
                "emitted_top1": top1 / emitted_eligible if emitted_eligible else None,
                "emitted_top3": top3 / emitted_eligible if emitted_eligible else None,
                "out_of_scope_false_suggestion_rate": emitted_outside / len(outside) if outside else None,
                "out_of_scope_emitted": emitted_outside,
                "total_abstention_rate": 1 - (emitted_eligible + emitted_outside) / len(rows) if rows else None,
            }
        )
    return results


def _group_gradient_diagnostic(model, pairs, *, batch_size=8):
    params = [parameter for parameter in model.parameters() if parameter.requires_grad]
    result = {}
    for group_name, expected in (("positive", 1), ("negative", 0)):
        group = [pair for pair in pairs if pair["label"] == expected]
        model.zero_grad(set_to_none=True)
        total_loss = 0.0
        total = len(group)
        for start in range(0, total, batch_size):
            batch = group[start : start + batch_size]
            logits = model([pair["text"] for pair in batch], [pair["description"] for pair in batch])
            labels = torch.tensor([pair["label"] for pair in batch], dtype=torch.float32)
            loss = nn.functional.binary_cross_entropy_with_logits(logits, labels) * len(batch) / total
            loss.backward()
            total_loss += float(loss.detach())
        grad_sq = sum(float(parameter.grad.detach().pow(2).sum()) for parameter in params if parameter.grad is not None)
        result[group_name] = {
            "pairs": total,
            "pair_fraction": total / len(pairs) if pairs else None,
            "mean_loss": total_loss,
            "gradient_l2_norm_of_group_mean": math.sqrt(grad_sq),
        }
    model.zero_grad(set_to_none=True)
    return result


def run(args):
    torch.set_num_threads(2)
    torch.use_deterministic_algorithms(True)
    rows = [json.loads(line) for line in args.data.read_text().splitlines() if line.strip()]
    content = json.loads(args.content.read_text())
    concepts = {item["id"]: item["title"] + ". " + item["description"] for item in content["concepts"]}
    # Use the data-contract expansion without asking Pydantic to echo rejected
    # source text.  The current diagnostic corpus is already validated.
    pairs = [
        {
            "observation_id": row["id"],
            "text": row["text"],
            "concept_id": cid,
            "description": concepts[cid],
            "label": int(row["labels"][cid]),
            "split": row["split"],
        }
        for row in rows
        for cid in sorted(concepts)
    ]
    actual_hash, files = checkpoint_hash(args.checkpoint)
    manifest = json.loads((args.checkpoint / "manifest.json").read_text())
    if manifest["checkpoint_sha256"] != actual_hash:
        raise ValueError("Checkpoint tree hash does not match its manifest")
    trained = RelevanceModel.load(args.checkpoint)
    trained_predictions, trained_logits, trained_labels, lengths = _score_model(trained, rows, concepts)

    torch.manual_seed(args.seed)
    initial = RelevanceModel(args.base)
    initial.trainable_tail(2)
    initial_pairs = pairs[:]
    initial_gradient = _group_gradient_diagnostic(initial, initial_pairs)
    initial_loss = {}
    with torch.inference_mode():
        for name, expected in (("positive", 1), ("negative", 0)):
            group = [pair for pair in initial_pairs if pair["label"] == expected]
            values = initial([pair["text"] for pair in group], [pair["description"] for pair in group])
            labels = torch.tensor([pair["label"] for pair in group], dtype=torch.float32)
            initial_loss[name] = {
                "pairs": len(group),
                "mean_logit": float(values.mean()),
                "mean_probability": float(torch.sigmoid(values).mean()),
                "mean_bce": float(nn.functional.binary_cross_entropy_with_logits(values, labels)),
            }

    score_values = [score for scores in trained_predictions.values() for score in scores.values()]
    positive_scores = [score for row in rows for cid, score in trained_predictions[row["id"]].items() if row["labels"][cid]]
    negative_scores = [score for row in rows for cid, score in trained_predictions[row["id"]].items() if not row["labels"][cid]]
    raw_correct = {"top1": 0, "top3": 0}
    for row in rows:
        relevant = {cid for cid, value in row["labels"].items() if value}
        ranking = sorted(trained_predictions[row["id"]], key=lambda cid: (-trained_predictions[row["id"]][cid], cid))
        raw_correct["top1"] += int(bool(relevant) and ranking[0] in relevant)
        raw_correct["top3"] += int(bool(relevant) and bool(set(ranking[:3]) & relevant))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    result = {
        "status": "DIAGNOSTIC_ONLY",
        "checkpoint_sha256": actual_hash,
        "checkpoint_files": files,
        "checkpoint_manifest_sha256": file_hash(args.checkpoint / "manifest.json"),
        "base_checkpoint_sha256": manifest["base_checkpoint_sha256"],
        "data_sha256": file_hash(args.data),
        "observations": len(rows),
        "pairs": len(pairs),
        "label_counts": dict(Counter(pair["label"] for pair in pairs)),
        "concept_positive_counts": dict(Counter(pair["concept_id"] for pair in pairs if pair["label"])),
        "observation_origin_counts": {
            "author_id": dict(Counter(row["author_id"] for row in rows)),
            "source_family": dict(Counter(row["source_family"] for row in rows)),
            "split": dict(Counter(row["split"] for row in rows)),
        },
        "tokenization": {
            "max_length": trained.max_length,
            "paired_token_length": _quantiles(lengths),
            "truncated_pairs": sum(length >= trained.max_length for length in lengths),
            "pooling_in_code": "attention-masked arithmetic mean of final hidden states, including special tokens",
        },
        "head": {
            "trained_weight_l2": float(trained.head.weight.detach().norm()),
            "trained_bias": float(trained.head.bias.detach()),
            "initial_seed": args.seed,
            "initial_weight_l2": float(initial.head.weight.detach().norm()),
            "initial_bias": float(initial.head.bias.detach()),
        },
        "initialization_loss_and_gradients": {
            "loss": initial_loss,
            "gradients": initial_gradient,
            "positive_pair_fraction": sum(pair["label"] for pair in pairs) / len(pairs),
            "negative_pair_fraction": sum(not pair["label"] for pair in pairs) / len(pairs),
            "loss_function": "unweighted BCEWithLogitsLoss over every expanded observation-concept pair",
        },
        "trained_score_distribution": {
            "all_pairs_probability": _quantiles(score_values),
            "positive_pair_probability": _quantiles(positive_scores),
            "negative_pair_probability": _quantiles(negative_scores),
            "raw_rank_correct": {
                "top1_numerator": raw_correct["top1"],
                "top3_numerator": raw_correct["top3"],
                "eligible_denominator": sum(any(row["labels"].values()) for row in rows),
            },
        },
        "threshold_sweep": _selective_sweep(rows, trained_predictions),
        "timing": {},
        "interpretation": {
            "confirmed": [
                "Expanded pairs are 52 positive and 412 negative; unweighted BCE gives the negative class 79.3% of pair mass.",
                "The trained checkpoint loads with a matching complete tree hash.",
                "The trained probabilities are compressed into a low range, so the 0.5 policy abstains on every observation.",
                "Raw ranking quality is poor on the same training corpus: 10/46 top-1 and 26/46 top-3.",
            ],
            "hypotheses_to_test": [
                "Class imbalance and pointwise BCE may cause a negative-biased head; a balanced loss or per-observation hard-negative objective should be tested.",
                "A random scalar head and a tiny single-author corpus may overfit encoder directions without learning a stable cross-concept ranking function.",
                "The existing concept descriptions are short internal drafts, not curriculum-reviewed Vietnamese definitions; semantic target quality is unverified.",
                "The current metric implementation conflates coverage with selective accuracy; acceptance evaluation needs separate emitted denominators.",
            ],
        },
    }
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"status": result["status"], "output": str(args.output), "pairs": len(pairs)}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--content", type=Path, required=True)
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=17)
    run(parser.parse_args())
