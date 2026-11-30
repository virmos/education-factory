#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ml.scoring_model import DEFAULT_CONFIG as SERVING_DEFAULT_CONFIG
DATA_ROOT = ROOT / ".local/scoring-data/scoring-synth-v6"
BASE_MODEL_DIR = ROOT / ".local/models/mDeBERTa-v3-base-mnli-xnli"
DEFAULT_OUTPUT = ROOT / ".local/models/scoring-nli-v3"
TRAINING_VERSION = "scoring-nli-v3"
LABELS = ("entailment", "neutral", "contradiction")
LABEL_TARGET = {"entailment": 1.0, "neutral": 0.5, "contradiction": 0.0}
CALIBRATION_SCHEMA = "scoring-calibration-v2"
DEFAULT_CONFIG = {
    "entailment_threshold": 0.5,
    "contradiction_threshold": 0.5,
    "neutral_weight": 0.5,
    "partial_min": 0.25,
    "veto_threshold": 0.75,
    "veto_margin": 0.2,
    "entailment_partial": 0.4,
    "entailment_full": 0.6,
    "upgrade_threshold": 0.6,
    "upgrade_strong": 0.85,
    "override_entailment": 0.9,
    "bidirectional": 0.0,
}


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def label_id(label: str) -> int:
    return LABELS.index(label)


class PairDataset:
    def __init__(self, rows, tokenizer, max_length):
        self.rows = rows
        self.tokenizer = tokenizer
        self.max_length = max_length

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, index):
        row = self.rows[index]
        encoded = self.tokenizer(row["answer"], row["criterion_target"], truncation="only_first",
                                 max_length=self.max_length, padding="max_length", return_tensors="pt")
        item = {key: value[0] for key, value in encoded.items()}
        item["labels"] = label_id(row["label"])
        return item


def macro_f1(predictions, labels, num_labels=3):
    scores = []
    for label in range(num_labels):
        tp = sum(1 for pred, gold in zip(predictions, labels) if pred == label and gold == label)
        fp = sum(1 for pred, gold in zip(predictions, labels) if pred == label and gold != label)
        fn = sum(1 for pred, gold in zip(predictions, labels) if pred != label and gold == label)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        scores.append(2 * precision * recall / (precision + recall) if precision + recall else 0.0)
    return sum(scores) / len(scores)


def expected_calibration_error(probability_rows, labels, buckets=10):
    total = len(labels)
    if not total:
        return 0.0
    confidences = []
    corrects = []
    for row, gold in zip(probability_rows, labels):
        top = max(row, key=row.get)
        confidences.append(row[top])
        corrects.append(1 if LABELS.index(top) == gold else 0)
    error = 0.0
    for bucket in range(buckets):
        low, high = bucket / buckets, (bucket + 1) / buckets
        members = [(confidence, correct) for confidence, correct in zip(confidences, corrects)
                   if low <= confidence < high or (bucket == buckets - 1 and confidence == 1.0)]
        if not members:
            continue
        mean_confidence = sum(confidence for confidence, _ in members) / len(members)
        accuracy = sum(correct for _, correct in members) / len(members)
        error += abs(mean_confidence - accuracy) * len(members) / total
    return round(error, 4)


def score_fraction(entailment, neutral, contradiction, config):
    if contradiction >= config["veto_threshold"] and \
            (contradiction - entailment) >= config["veto_margin"]:
        return 0.0
    if entailment >= config["entailment_full"] and entailment > contradiction:
        return 1.0
    if entailment >= config["entailment_partial"] and entailment > contradiction:
        span = max(1e-6, config["entailment_full"] - config["entailment_partial"])
        ratio = (entailment - config["entailment_partial"]) / span
        return min(1.0, config["partial_min"] + (1.0 - config["partial_min"]) * ratio)
    fraction = entailment + config["neutral_weight"] * neutral
    return fraction if fraction >= config["partial_min"] else 0.0


def calibrate(probabilities, labels):
    best = None
    grid = {"entailment_partial": [0.3, 0.4, 0.5, 0.6],
            "entailment_full": [0.55, 0.6, 0.65, 0.7, 0.75],
            "neutral_weight": [0.3, 0.5, 0.7],
            "partial_min": [0.2, 0.25, 0.3, 0.4]}
    for entailment_partial in grid["entailment_partial"]:
        for entailment_full in grid["entailment_full"]:
            if entailment_full <= entailment_partial:
                continue
            for neutral_weight in grid["neutral_weight"]:
                for partial_min in grid["partial_min"]:
                    config = {"entailment_partial": entailment_partial,
                              "entailment_full": entailment_full,
                              "neutral_weight": neutral_weight, "partial_min": partial_min,
                              "veto_threshold": 1.1, "veto_margin": 0.0}
                    error = 0.0
                    zeros = 0
                    for row, gold in zip(probabilities, labels):
                        fraction = score_fraction(row["entailment"], row["neutral"], row["contradiction"], config)
                        error += abs(fraction - LABEL_TARGET[gold])
                        if fraction == 0.0 and gold == "contradiction":
                            zeros += 1
                    contradiction_total = sum(1 for gold in labels if gold == "contradiction") or 1
                    objective = error / len(labels) - 0.25 * (zeros / contradiction_total)
                    if best is None or objective < best["objective"]:
                        best = {"config": config, "objective": round(objective, 5),
                                "mae": round(error / len(labels), 5),
                                "contradiction_zero_rate": round(zeros / contradiction_total, 5)}
    return best


def calibrate_veto(probabilities, labels):
    curve = []
    best = None
    for threshold_step in range(40, 100, 5):
        threshold = threshold_step / 100
        for margin_step in range(0, 21, 5):
            margin = margin_step / 100
            tp = fp = fn = tn = 0
            for row, gold in zip(probabilities, labels):
                veto = row["contradiction"] >= threshold and \
                    (row["contradiction"] - row["entailment"]) >= margin
                if gold == "contradiction":
                    if veto:
                        tp += 1
                    else:
                        fn += 1
                elif veto:
                    fp += 1
                else:
                    tn += 1
            precision = tp / (tp + fp) if tp + fp else 0.0
            recall = tp / (tp + fn) if tp + fn else 0.0
            f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
            f_half = 1.25 * precision * recall / (0.25 * precision + recall) if precision + recall else 0.0
            specificity = tn / (tn + fp) if tn + fp else 0.0
            balanced = (recall + specificity) / 2
            candidate = {"threshold": round(threshold, 2), "margin": round(margin, 2),
                         "precision": round(precision, 4), "recall": round(recall, 4),
                         "specificity": round(specificity, 4), "f1": round(f1, 4),
                         "f0_5": round(f_half, 4), "balanced_accuracy": round(balanced, 4)}
            curve.append(candidate)
    eligible = [item for item in curve if item["precision"] >= 0.95]
    if eligible:
        best_f0_5 = max(item["f0_5"] for item in eligible)
        safety = [item for item in eligible if item["f0_5"] >= best_f0_5 - 0.01]
        best = max(safety, key=lambda item: (item["threshold"], item["margin"]))
    return best or {"threshold": 0.9, "margin": 0.1, "precision": None, "recall": None,
                    "specificity": None, "f1": None, "f0_5": None, "balanced_accuracy": None}, curve


def bootstrap_uncertainty(probabilities, labels, config, rounds=2000, seed=20260912):
    rng = random.Random(seed)
    count = len(labels)
    if not count:
        return {}
    accuracy_samples, mae_samples, precision_samples, recall_samples = [], [], [], []
    for _ in range(rounds):
        indices = [rng.randrange(count) for _ in range(count)]
        correct = 0
        error = 0.0
        tp = fp = fn = 0
        for index in indices:
            row, gold = probabilities[index], labels[index]
            fraction = score_fraction(row["entailment"], row["neutral"], row["contradiction"], config)
            error += abs(fraction - LABEL_TARGET[gold])
            predicted = "entailment" if fraction >= 0.75 else "contradiction" if fraction <= 0.25 \
                else "neutral"
            correct += 1 if predicted == gold else 0
            veto = row["contradiction"] >= config["veto_threshold"] and \
                (row["contradiction"] - row["entailment"]) >= config["veto_margin"]
            if gold == "contradiction":
                tp += 1 if veto else 0
                fn += 0 if veto else 1
            elif veto:
                fp += 1
        accuracy_samples.append(correct / count)
        mae_samples.append(error / count)
        precision_samples.append(tp / (tp + fp) if tp + fp else 0.0)
        recall_samples.append(tp / (tp + fn) if tp + fn else 0.0)

    def interval(values):
        values = sorted(values)
        return [round(values[int(0.025 * rounds)], 4), round(values[min(rounds - 1, int(0.975 * rounds))], 4)]

    return {"accuracy_ci95": interval(accuracy_samples), "mae_ci95": interval(mae_samples),
            "veto_precision_ci95": interval(precision_samples), "veto_recall_ci95": interval(recall_samples)}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-root", type=Path, default=DATA_ROOT)
    parser.add_argument("--base-model", type=Path, default=BASE_MODEL_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--epochs", type=float, default=8.0)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--learning-rate", type=float, default=1e-3)
    parser.add_argument("--max-length", type=int, default=256)
    parser.add_argument("--seed", type=int, default=20260912)
    parser.add_argument("--freeze-encoder", dest="freeze_encoder", action="store_true", default=True)
    parser.add_argument("--no-freeze-encoder", dest="freeze_encoder", action="store_false")
    parser.add_argument("--unfreeze-last", type=int, default=0)
    parser.add_argument("--encoder-learning-rate", type=float, default=2e-5)
    parser.add_argument("--gradient-checkpointing", action="store_true")
    parser.add_argument("--label-smoothing", type=float, default=0.0)
    parser.add_argument("--training-version", default=TRAINING_VERSION)
    args = parser.parse_args()

    from ml.data_custody import admit_scoring_training_data, verify_scoring_training_inputs
    try:
        admitted = admit_scoring_training_data(args.data_root, purpose="training")
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(json.dumps({"status": "REJECTED", "reason": str(exc)}))
        return 2
    train_rows = admitted["splits"]["train"]
    dev_rows = admitted["splits"]["dev"]
    test_rows = admitted["splits"]["test"]
    train_sha = admitted["input_sha256"][str((args.data_root.resolve()) / "train.jsonl")]
    dev_sha = admitted["input_sha256"][str((args.data_root.resolve()) / "dev.jsonl")]
    test_sha = admitted["input_sha256"][str((args.data_root.resolve()) / "test.jsonl")]

    import numpy as np
    import torch
    from torch.utils.data import DataLoader
    from transformers import AutoModelForSequenceClassification, AutoTokenizer, get_linear_schedule_with_warmup

    random.seed(args.seed)
    np.random.seed(args.seed)
    torch.manual_seed(args.seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(args.seed)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    use_amp = device.type == "cuda"

    tokenizer = AutoTokenizer.from_pretrained(str(args.base_model), local_files_only=True)
    model = AutoModelForSequenceClassification.from_pretrained(str(args.base_model), local_files_only=True,
                                                               num_labels=len(LABELS))
    model.config.id2label = {index: label for index, label in enumerate(LABELS)}
    model.config.label2id = {label: index for index, label in enumerate(LABELS)}
    unfrozen_layers = 0
    if args.freeze_encoder:
        for parameter in model.parameters():
            parameter.requires_grad_(False)
        for parameter in model.classifier.parameters():
            parameter.requires_grad_(True)
        if hasattr(model, "pooler") and model.pooler is not None:
            for parameter in model.pooler.parameters():
                parameter.requires_grad_(True)
        if args.unfreeze_last > 0:
            encoder = model.base_model
            layers = getattr(getattr(encoder, "encoder", encoder), "layer", None)
            if layers is not None:
                for layer in list(layers)[-args.unfreeze_last:]:
                    for parameter in layer.parameters():
                        parameter.requires_grad_(True)
                    unfrozen_layers += 1
    if args.gradient_checkpointing:
        model.gradient_checkpointing_enable()
        if hasattr(model, "enable_input_require_grads"):
            model.enable_input_require_grads()
    model.to(device)
    if torch.cuda.is_available():
        torch.cuda.reset_peak_memory_stats()

    train_dataset = PairDataset(train_rows, tokenizer, args.max_length)
    dev_dataset = PairDataset(dev_rows, tokenizer, args.max_length)
    test_dataset = PairDataset(test_rows, tokenizer, args.max_length)
    class_counts = np.zeros(len(LABELS))
    for row in train_rows:
        class_counts[label_id(row["label"])] += 1
    weights = torch.tensor([1.0 / count if count else 0.0 for count in class_counts], dtype=torch.float)
    weights = weights / weights.sum() * len(LABELS)
    head_params = [parameter for name, parameter in model.named_parameters()
                   if parameter.requires_grad and ("classifier" in name or "pooler" in name)]
    encoder_params = [parameter for name, parameter in model.named_parameters()
                      if parameter.requires_grad and not ("classifier" in name or "pooler" in name)]
    groups = [{"params": head_params, "lr": args.learning_rate}]
    if encoder_params:
        groups.append({"params": encoder_params, "lr": args.encoder_learning_rate})
    optimizer = torch.optim.AdamW(groups, weight_decay=0.01)
    train_loader = DataLoader(train_dataset, batch_size=args.batch_size, shuffle=True)
    updates = max(1, len(train_loader) * math.ceil(args.epochs))
    scheduler = get_linear_schedule_with_warmup(optimizer, num_warmup_steps=max(1, updates // 10),
                                                num_training_steps=updates)
    scaler = torch.amp.GradScaler("cuda", enabled=use_amp)

    def evaluate(dataset):
        loader = DataLoader(dataset, batch_size=args.batch_size * 2)
        model.eval()
        predictions, labels, probability_rows = [], [], []
        with torch.inference_mode():
            for batch in loader:
                inputs = {key: value.to(device) for key, value in batch.items() if key != "labels"}
                gold = batch["labels"].to(device)
                logits = model(**inputs).logits.float()
                probabilities = torch.softmax(logits, dim=-1).cpu()
                predictions.extend(probabilities.argmax(dim=-1).tolist())
                labels.extend(gold.cpu().tolist())
                for row in probabilities.tolist():
                    probability_rows.append({label: row[index] for index, label in enumerate(LABELS)})
        return predictions, labels, probability_rows

    model.train()
    training_started = time.monotonic()
    for epoch in range(math.ceil(args.epochs)):
        epoch_loss = 0.0
        for batch in train_loader:
            optimizer.zero_grad()
            inputs = {key: value.to(device) for key, value in batch.items() if key != "labels"}
            gold = batch["labels"].to(device)
            with torch.autocast(device_type=device.type, dtype=torch.float16, enabled=use_amp):
                logits = model(**inputs).logits
                loss = torch.nn.functional.cross_entropy(logits.float(), gold, weight=weights.to(device),
                                                         label_smoothing=args.label_smoothing)
            scaler.scale(loss).backward()
            scaler.unscale_(optimizer)
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            scaler.step(optimizer)
            scaler.update()
            scheduler.step()
            epoch_loss += float(loss.item())
        predictions, labels, _ = evaluate(dev_dataset)
        accuracy = sum(1 for pred, gold in zip(predictions, labels) if pred == gold) / len(labels)
        print(json.dumps({"epoch": epoch + 1, "loss": round(epoch_loss / max(1, len(train_loader)), 4),
                          "dev_accuracy": round(accuracy, 4), "dev_macro_f1": round(macro_f1(predictions, labels), 4)}))

    dev_predictions, dev_labels, dev_probabilities = evaluate(dev_dataset)
    test_predictions, test_labels, _ = evaluate(test_dataset)
    dev_label_names = [LABELS[index] for index in dev_labels]
    calibration = calibrate(dev_probabilities, dev_label_names)
    veto_calibration, veto_curve = calibrate_veto(dev_probabilities, dev_label_names)
    try:
        verify_scoring_training_inputs(admitted["input_sha256"])
    except ValueError as exc:
        print(json.dumps({"status": "REJECTED", "reason": str(exc)}))
        return 2
    args.output.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(str(args.output))
    tokenizer.save_pretrained(str(args.output))
    config = dict(SERVING_DEFAULT_CONFIG)
    config.update(calibration["config"])
    config["veto_threshold"] = veto_calibration["threshold"]
    config["veto_margin"] = veto_calibration["margin"]
    config["entailment_threshold"] = config["entailment_partial"]
    config["contradiction_threshold"] = config["veto_threshold"]
    config["upgrade_threshold"] = config["entailment_full"]
    (args.output / "scoring_config.json").write_text(json.dumps(config, indent=2, sort_keys=True) + "\n",
                                                    encoding="utf-8")
    uncertainty = bootstrap_uncertainty(dev_probabilities, dev_label_names, config)
    mapping_curve = []
    for entailment_partial in (0.3, 0.4, 0.5, 0.6):
        for entailment_full in (0.55, 0.6, 0.65, 0.7, 0.75):
            if entailment_full <= entailment_partial:
                continue
            probe = dict(config)
            probe["entailment_partial"], probe["entailment_full"] = entailment_partial, entailment_full
            error = sum(abs(score_fraction(row["entailment"], row["neutral"], row["contradiction"], probe)
                            - LABEL_TARGET[gold]) for row, gold in zip(dev_probabilities, dev_label_names))
            mapping_curve.append({"entailment_partial": entailment_partial,
                                  "entailment_full": entailment_full,
                                  "mae": round(error / len(dev_label_names), 5)})
    fingerprint = hashlib.sha256()
    for path in sorted(args.output.glob("*.safetensors")):
        fingerprint.update(path.read_bytes())
    calibration_artifact = {
        "schema": CALIBRATION_SCHEMA,
        "model_fingerprint": fingerprint.hexdigest(),
        "seed": args.seed,
        "device": str(device),
        "label_semantics": "entailment=full, neutral=partial, contradiction=zero",
        "operating_points": config,
        "selected_mapping": calibration,
        "selected_veto": veto_calibration,
        "uncertainty": uncertainty,
        "mapping_curve": mapping_curve,
        "veto_curve": veto_curve,
        "calibration_data": {"path": str(args.data_root / "dev.jsonl"), "rows": len(dev_rows),
                             "sha256": dev_sha},
        "origin": "SYNTHETIC_MACHINE_VERIFICATION",
        "authentic": False,
        "calibrated_on": "synthetic dev split only; exposed benchmark corpora were not used",
    }
    (args.output / "calibration.json").write_text(json.dumps(calibration_artifact, ensure_ascii=False, indent=2,
                                                             sort_keys=True) + "\n", encoding="utf-8")

    dev_confusion = {}
    for pred, gold in zip(dev_predictions, dev_labels):
        key = f"{LABELS[gold]}->{LABELS[pred]}"
        dev_confusion[key] = dev_confusion.get(key, 0) + 1

    elapsed = time.monotonic() - training_started
    peak_memory = torch.cuda.max_memory_allocated() if torch.cuda.is_available() else None
    receipt = {
        "training_version": args.training_version,
        "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "device": str(device),
        "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
        "torch_version": torch.__version__,
        "cuda_version": torch.version.cuda if torch.cuda.is_available() else None,
        "platform": platform.platform(),
        "base_model": str(args.base_model),
        "output": str(args.output),
        "seed": args.seed,
        "throughput": {"epochs": math.ceil(args.epochs), "train_rows": len(train_rows),
                       "seconds": round(elapsed, 2),
                       "rows_per_second": round(len(train_rows) * math.ceil(args.epochs) / elapsed, 2)
                       if elapsed else None,
                       "peak_memory_bytes": peak_memory,
                       "peak_memory_gib": round(peak_memory / (1024 ** 3), 3) if peak_memory else None},
        "hyperparameters": {"epochs": args.epochs, "batch_size": args.batch_size,
                            "learning_rate": args.learning_rate, "max_length": args.max_length,
                            "freeze_encoder": args.freeze_encoder, "unfreeze_last": args.unfreeze_last,
                            "encoder_learning_rate": args.encoder_learning_rate,
                            "gradient_checkpointing": args.gradient_checkpointing,
                            "label_smoothing": args.label_smoothing,
                            "unfrozen_layers": unfrozen_layers},
        "class_weights": weights.tolist(),
        "data": {
            "train": {"path": str(args.data_root / "train.jsonl"), "rows": len(train_rows),
                      "sha256": train_sha},
            "dev": {"path": str(args.data_root / "dev.jsonl"), "rows": len(dev_rows),
                    "sha256": dev_sha},
            "test": {"path": str(args.data_root / "test.jsonl"), "rows": len(test_rows),
                     "sha256": test_sha},
        },
        "admission": {"purpose": admitted["purpose"], "manifest_sha256": admitted["input_sha256"][str(
            (args.data_root.resolve()) / "manifest.json")], "serving_authorized": False},
        "dev": {"accuracy": round(sum(1 for p, g in zip(dev_predictions, dev_labels) if p == g) / len(dev_labels), 4),
                "macro_f1": round(macro_f1(dev_predictions, dev_labels), 4),
                "confusion": dev_confusion,
                "expected_calibration_error": expected_calibration_error(dev_probabilities, dev_labels),
                "calibration": calibration,
                "veto_calibration": veto_calibration},
        "test": {"accuracy": round(sum(1 for p, g in zip(test_predictions, test_labels) if p == g) / len(test_labels), 4),
                 "macro_f1": round(macro_f1(test_predictions, test_labels), 4)},
        "labels": list(LABELS),
        "label_semantics": "entailment=full credit, neutral=partial credit, contradiction=zero credit",
        "origin": "SYNTHETIC_MACHINE_VERIFICATION",
        "authentic": False,
        "production_dispatch": "DEFAULT_OFF",
    }
    (args.output / "training_receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2,
                                                                  sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(receipt, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
