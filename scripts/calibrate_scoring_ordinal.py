#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

DEFAULT_DATA = ROOT / ".local/scoring-data/scoring-ordinal-v1/dev.jsonl"
DEFAULT_MODEL = ROOT / ".local/models/scoring-nli-v4"
DEFAULT_OUTPUT = DEFAULT_MODEL / "ordinal_calibration.json"
EVIDENCE = ROOT / "evidence/gauntlet-scoring-r4/ordinal_calibration.json"
SCHEMA = "scoring-ordinal-v1"


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def metrics(rows: list[dict]) -> dict:
    exact = 0
    error = 0.0
    for row in rows:
        predicted = int(row["awarded_ticks"])
        true_ticks = int(row["true_ticks"])
        exact += int(predicted == true_ticks)
        error += abs(predicted - true_ticks)
    count = len(rows) or 1
    return {"rows": len(rows), "exact_tick_accuracy": round(exact / count, 4),
            "mae_ticks": round(error / count, 4)}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--device", default="cpu")
    args = parser.parse_args()

    from ml.data_custody import admit_scoring_eval_data
    try:
        admitted = admit_scoring_eval_data(args.data, purpose="evaluation")
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(json.dumps({"status": "REJECTED", "reason": str(exc)}))
        return 2

    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    from khtn.domain.scoring_quality import propose_criterion
    from ml.ordinal_calibration import ordinal_cap
    from scripts import train_scoring_model as trainer

    rows = admitted["rows"]
    tokenizer = AutoTokenizer.from_pretrained(str(args.model), local_files_only=True)
    model = AutoModelForSequenceClassification.from_pretrained(str(args.model), local_files_only=True)
    model.to(args.device)
    model.eval()
    labels = {int(key): str(value).lower() for key, value in model.config.id2label.items()}

    prepared = []
    with torch.inference_mode():
        for start in range(0, len(rows), 32):
            batch = rows[start:start + 32]
            encoded = tokenizer([row["answer"] for row in batch],
                                [row["criterion_target"] for row in batch], padding=True,
                                truncation="only_first", max_length=256, return_tensors="pt").to(args.device)
            probabilities = torch.softmax(model(**encoded).logits.float(), dim=-1).cpu().tolist()
            for row, scores in zip(batch, probabilities):
                record = {label: 0.0 for label in trainer.LABELS}
                for index, label in labels.items():
                    if label in record:
                        record[label] = float(scores[index])
                criterion = {"id": "c1", "target": row["criterion_target"], "max_points": row["max_points"],
                             "allowed_tick_values": row["allowed_tick_values"],
                             "evaluator_kind": row["evaluator_kind"]}
                proposal = propose_criterion(criterion, row["answer"])
                prepared.append({**row, "awarded_ticks": int(round(float(proposal["awarded_points"]) * 100)),
                                 "entailment": record["entailment"],
                                 "contradiction": record["contradiction"]})

    before = metrics(prepared)
    grid = []
    best = None
    for confidence in (0.55, 0.6, 0.65, 0.7, 0.75):
        for contradiction_cap in (0.3, 0.5):
            evaluated = []
            for row in prepared:
                capped = ordinal_cap(row["awarded_ticks"] / 100.0, row["max_points"],
                                     row["allowed_tick_values"], row["entailment"], row["contradiction"],
                                     {"enabled": True, "full_confidence": confidence,
                                      "cap_contradiction": contradiction_cap})
                evaluated.append({**row, "awarded_ticks": int(round(capped * 100))})
            result = metrics(evaluated)
            record = {"full_confidence": confidence, "cap_contradiction": contradiction_cap, **result}
            grid.append(record)
            if best is None or (record["exact_tick_accuracy"], -record["mae_ticks"],
                               record["full_confidence"], record["cap_contradiction"]) > \
                    (best["exact_tick_accuracy"], -best["mae_ticks"],
                     best["full_confidence"], best["cap_contradiction"]):
                best = record

    selected = {"schema": SCHEMA, "enabled": True,
                "full_confidence": best["full_confidence"],
                "cap_contradiction": best["cap_contradiction"]}
    after = {"rows": best["rows"], "exact_tick_accuracy": best["exact_tick_accuracy"],
             "mae_ticks": best["mae_ticks"]}

    weight_fingerprint = hashlib.sha256()
    for path in sorted(args.model.glob("*.safetensors")):
        weight_fingerprint.update(path.read_bytes())
    artifact = {
        **selected,
        "schema": SCHEMA,
        "model_fingerprint": weight_fingerprint.hexdigest(),
        "selected": selected,
        "grid": grid,
        "dev_before": before,
        "dev_after": after,
        "data": {"path": str(args.data), "rows": len(rows), "sha256": sha256_file(args.data)},
        "origin": "SYNTHETIC_MACHINE_VERIFICATION",
        "authentic": False,
        "calibrated_on": "synthetic ordinal component-coverage split only",
    }
    rendered = json.dumps(artifact, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(rendered, encoding="utf-8")
    EVIDENCE.parent.mkdir(parents=True, exist_ok=True)
    EVIDENCE.write_text(rendered, encoding="utf-8")
    print(json.dumps({"selected": selected, "dev_before": before, "dev_after": after,
                      "grid_size": len(grid), "output": str(args.output)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
