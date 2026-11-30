#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def evaluate(model_path: str, rows: list[dict], device: str, max_length: int, batch_size: int) -> dict:
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(model_path, local_files_only=True)
    model = AutoModelForSequenceClassification.from_pretrained(model_path, local_files_only=True)
    model.to(device)
    model.eval()
    labels = {int(key): str(value).lower() for key, value in model.config.id2label.items()}
    index = {value: key for key, value in labels.items()}
    predictions = []
    probability_rows = []
    with torch.inference_mode():
        for start in range(0, len(rows), batch_size):
            batch = rows[start:start + batch_size]
            encoded = tokenizer([row["answer"] for row in batch],
                                [row.get("criterion_target") or row.get("target") for row in batch],
                                padding=True, truncation="only_first", max_length=max_length,
                                return_tensors="pt").to(device)
            probabilities = torch.softmax(model(**encoded).logits.float(), dim=-1).cpu().tolist()
            for row in probabilities:
                record = {label: 0.0 for label in ("entailment", "neutral", "contradiction")}
                for label, position in index.items():
                    if label in record:
                        record[label] = float(row[position])
                probability_rows.append(record)
                predictions.append(max(record, key=record.get))
    golds = [row["label"] for row in rows]
    accuracy = sum(1 for p, g in zip(predictions, golds) if p == g) / len(golds) if golds else 0.0
    positive = [i for i, g in enumerate(golds) if g == "entailment"]
    hard = [i for i, g in enumerate(golds) if g == "contradiction"]
    entailment_recall = sum(1 for i in positive if predictions[i] == "entailment") / len(positive) if positive else 0.0
    contradiction_recall = sum(1 for i in hard if predictions[i] == "contradiction") / len(hard) if hard else 0.0
    return {"rows": len(rows), "accuracy": round(accuracy, 4),
            "entailment_recall": round(entailment_recall, 4),
            "contradiction_recall": round(contradiction_recall, 4),
            "positive_rows": len(positive), "contradiction_rows": len(hard),
            "probability_rows": probability_rows, "predictions": predictions, "golds": golds}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True)
    parser.add_argument("--data", type=Path, default=ROOT / ".local/scoring-data/scoring-synth-v6/dev.jsonl")
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--max-length", type=int, default=256)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()
    from ml.data_custody import admit_scoring_eval_data
    try:
        admitted = admit_scoring_eval_data(args.data, purpose="evaluation")
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(json.dumps({"status": "REJECTED", "reason": str(exc)}))
        return 2
    rows = admitted["rows"]
    result = evaluate(args.model, rows, args.device, args.max_length, args.batch_size)
    summary = {key: result[key] for key in ("rows", "accuracy", "entailment_recall",
                                            "contradiction_recall", "positive_rows", "contradiction_rows")}
    summary["model"] = args.model
    summary["data"] = str(args.data)
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps({"summary": summary, "rows": [
            {"target": row["criterion_target"], "answer": row["answer"], "gold": gold, "pred": pred,
             "probabilities": prob}
            for row, gold, pred, prob in zip(rows, result["golds"], result["predictions"],
                                             result["probability_rows"])]},
            ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
