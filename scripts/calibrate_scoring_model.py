#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from khtn.domain.scoring_quality import opposite_relation, propose_criterion
from ml.scoring_model import DEFAULT_CONFIG as SERVING_DEFAULT_CONFIG
from scripts import train_scoring_model as trainer

DEFAULT_MODEL = ROOT / ".local/models/scoring-nli-v4"
MODEL_FILES = ("config.json", "model.safetensors", "tokenizer.json", "tokenizer_config.json",
               "special_tokens_map.json", "added_tokens.json", "spm.model")
CALIBRATION_SCHEMA = "scoring-calibration-v3"


def probability_rows(model_path: Path, rows: list[dict], device: str, max_length: int) -> list[dict]:
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(str(model_path), local_files_only=True)
    model = AutoModelForSequenceClassification.from_pretrained(str(model_path), local_files_only=True)
    model.to(device)
    model.eval()
    labels = {int(key): str(value).lower() for key, value in model.config.id2label.items()}
    results = []
    with torch.inference_mode():
        for start in range(0, len(rows), 32):
            batch = rows[start:start + 32]
            encoded = tokenizer([row["answer"] for row in batch], [row["criterion_target"] for row in batch],
                                padding=True, truncation="only_first", max_length=max_length,
                                return_tensors="pt").to(device)
            probabilities = torch.softmax(model(**encoded).logits.float(), dim=-1).cpu().tolist()
            for row in probabilities:
                record = {label: 0.0 for label in trainer.LABELS}
                for index, label in labels.items():
                    if label in record:
                        record[label] = float(row[index])
                results.append(record)
    return results


def criterion_for(target: str) -> dict:
    return {"id": "c1", "name": target, "description": target, "target": target, "max_points": 1.0,
            "evaluator_kind": "EXACT_MATCH", "allowed_tick_values": [0, 25, 50, 75, 100]}


def decision_relevant(rows: list[dict], probabilities: list[dict], labels: list[str]):
    relevant_probabilities, relevant_labels = [], []
    for row, probability, label in zip(rows, probabilities, labels):
        proposal = propose_criterion(criterion_for(row["criterion_target"]), row["answer"])
        if float(proposal["awarded_points"]) > 0:
            relevant_probabilities.append(probability)
            relevant_labels.append(label)
    return relevant_probabilities, relevant_labels


def calibrate_hybrid(model_dir: Path, rows: list[dict], probabilities: list[dict], labels: list[str],
                     device: str, seed: int) -> dict:
    from ml.scoring_model import load_scoring_model

    scorer = load_scoring_model(model_path=model_dir, device=device, mode="hybrid")
    if scorer is None:
        return {"operating_points": None, "exact_tick_accuracy": None, "mae": None, "grid_size": 0}
    prepared = []
    for row, probability, label in zip(rows, probabilities, labels):
        criterion = criterion_for(row["criterion_target"])
        proposal = propose_criterion(criterion, row["answer"])
        evidence = scorer.select_evidence(row["answer"], row["criterion_target"])
        hard = opposite_relation(row["answer"], row["criterion_target"])
        prepared.append((criterion, proposal, probability, evidence, hard, label))
    grid = []
    for entailment_partial in (0.4, 0.5, 0.6):
        for entailment_full in (0.55, 0.6, 0.65, 0.7):
            if entailment_full <= entailment_partial:
                continue
            for veto_threshold in (0.6, 0.7, 0.75, 0.8, 0.9, 0.95):
                for veto_margin in (0.1, 0.2):
                    for partial_min in (0.25, 0.3, 0.4):
                        for upgrade_strong in (0.8, 0.85, 0.9):
                            grid.append({"entailment_partial": entailment_partial,
                                         "entailment_full": entailment_full,
                                         "entailment_threshold": entailment_partial,
                                         "partial_min": partial_min,
                                         "veto_threshold": veto_threshold,
                                         "veto_margin": veto_margin,
                                         "contradiction_threshold": veto_threshold,
                                         "upgrade_threshold": entailment_full,
                                         "upgrade_strong": upgrade_strong,
                                         "override_entailment": 0.9,
                                         "neutral_weight": 0.5})
    best = None
    for candidate in grid:
        scorer.config = dict(trainer.DEFAULT_CONFIG)
        scorer.config.update(candidate)
        exact = 0
        error = 0.0
        for criterion, proposal, probability, evidence, hard, label in prepared:
            target = trainer.LABEL_TARGET[label]
            if hard:
                awarded = 0.0
            else:
                awarded, _, _, _ = scorer._hybrid_award(criterion, proposal, probability, evidence, True)
            if round(awarded * 100) == round(target * 100):
                exact += 1
            error += abs(awarded - target)
        record = {"config": candidate, "exact_tick_accuracy": round(exact / len(prepared), 5),
                  "mae": round(error / len(prepared), 5)}
        if best is None or (record["exact_tick_accuracy"], -record["mae"]) > \
                (best["exact_tick_accuracy"], -best["mae"]):
            best = record
    return {"operating_points": best["config"], "exact_tick_accuracy": best["exact_tick_accuracy"],
            "mae": best["mae"], "grid_size": len(grid), "rows": len(prepared),
            "baseline_default": _evaluate_default(scorer, prepared)}


def _evaluate_default(scorer, prepared) -> dict:
    scorer.config = dict(trainer.DEFAULT_CONFIG)
    exact = 0
    error = 0.0
    for criterion, proposal, probability, evidence, hard, label in prepared:
        target = trainer.LABEL_TARGET[label]
        awarded = 0.0 if hard else scorer._hybrid_award(criterion, proposal, probability, evidence, True)[0]
        exact += int(round(awarded * 100) == round(target * 100))
        error += abs(awarded - target)
    return {"exact_tick_accuracy": round(exact / len(prepared), 5), "mae": round(error / len(prepared), 5)}


def comment_fingerprint(model_path: Path, extra: list[Path]) -> str:
    digest = hashlib.sha256()
    paths = sorted(model_path.glob("*.safetensors"))
    for path in paths:
        digest.update(path.read_bytes())
    for path in extra:
        digest.update(path.read_bytes())
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", type=Path, default=ROOT / ".local/models/mDeBERTa-v3-base-mnli-xnli")
    parser.add_argument("--output", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--data-root", type=Path, default=ROOT / ".local/scoring-data/scoring-synth-v6")
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--max-length", type=int, default=256)
    parser.add_argument("--seed", type=int, default=20260912)
    parser.add_argument("--training-version", default="scoring-nli-v4")
    parser.add_argument("--source-note", default="frozen zero-shot mDeBERTa-v3-base-mnli-xnli backbone")
    args = parser.parse_args()

    from ml.data_custody import admit_scoring_training_data, verify_scoring_training_inputs
    try:
        admitted = admit_scoring_training_data(args.data_root, purpose="training")
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(json.dumps({"status": "REJECTED", "reason": str(exc)}))
        return 2

    import numpy as np
    import torch

    torch.manual_seed(args.seed)
    np.random.seed(args.seed)

    args.output.mkdir(parents=True, exist_ok=True)
    for name in MODEL_FILES:
        source = args.model / name
        destination = args.output / name
        if source.exists() and source.resolve() != destination.resolve():
            shutil.copy2(source, destination)

    dev_rows = admitted["splits"]["dev"]
    test_rows = admitted["splits"]["test"]
    dev_probabilities = probability_rows(args.model, dev_rows, args.device, args.max_length)
    dev_labels = [row["label"] for row in dev_rows]
    calibration = trainer.calibrate(dev_probabilities, dev_labels)
    veto_probabilities, veto_labels = decision_relevant(dev_rows, dev_probabilities, dev_labels)
    veto_calibration, veto_curve = trainer.calibrate_veto(veto_probabilities or dev_probabilities,
                                                          veto_labels or dev_labels)
    config = dict(SERVING_DEFAULT_CONFIG)
    config.update(calibration["config"])
    config["veto_threshold"] = veto_calibration["threshold"]
    config["veto_margin"] = veto_calibration["margin"]
    config["entailment_threshold"] = config["entailment_partial"]
    config["contradiction_threshold"] = config["veto_threshold"]
    config["upgrade_threshold"] = config["entailment_full"]
    hybrid_calibration = calibrate_hybrid(args.model, dev_rows, dev_probabilities, dev_labels,
                                          args.device, args.seed)
    if hybrid_calibration.get("operating_points"):
        config = dict(SERVING_DEFAULT_CONFIG)
        config.update(hybrid_calibration["operating_points"])
    try:
        verify_scoring_training_inputs(admitted["input_sha256"])
    except ValueError as exc:
        print(json.dumps({"status": "REJECTED", "reason": str(exc)}))
        return 2
    (args.output / "scoring_config.json").write_text(json.dumps(config, indent=2, sort_keys=True) + "\n",
                                                     encoding="utf-8")

    uncertainty = trainer.bootstrap_uncertainty(dev_probabilities, dev_labels, config)
    mapping_curve = []
    for entailment_partial in (0.3, 0.4, 0.5, 0.6):
        for entailment_full in (0.55, 0.6, 0.65, 0.7, 0.75):
            if entailment_full <= entailment_partial:
                continue
            probe = dict(config)
            probe["entailment_partial"], probe["entailment_full"] = entailment_partial, entailment_full
            error = sum(abs(trainer.score_fraction(row["entailment"], row["neutral"], row["contradiction"], probe)
                            - trainer.LABEL_TARGET[gold]) for row, gold in zip(dev_probabilities, dev_labels))
            mapping_curve.append({"entailment_partial": entailment_partial,
                                  "entailment_full": entailment_full,
                                  "mae": round(error / len(dev_labels), 5)})

    safetensors = sorted(args.output.glob("*.safetensors"))
    weight_fingerprint = hashlib.sha256()
    for path in safetensors:
        weight_fingerprint.update(path.read_bytes())
    calibration_path = args.output / "calibration.json"
    artifact = {
        "schema": CALIBRATION_SCHEMA,
        "model_fingerprint": weight_fingerprint.hexdigest(),
        "seed": args.seed,
        "device": args.device,
        "label_semantics": "entailment=full, neutral=partial, contradiction=zero",
        "operating_points": config,
        "selected_mapping": calibration,
        "selected_veto": veto_calibration,
        "selected_hybrid": hybrid_calibration,
        "uncertainty": uncertainty,
        "mapping_curve": mapping_curve,
        "veto_curve": veto_curve,
        "calibration_data": {"path": str(args.data_root / "dev.jsonl"), "rows": len(dev_rows),
                             "sha256": trainer.sha256_file(args.data_root / "dev.jsonl")},
        "origin": "SYNTHETIC_MACHINE_VERIFICATION",
        "authentic": False,
        "calibrated_on": "synthetic v4 dev split only (includes low-overlap back-translation positives); "
                         "exposed benchmark corpora were not used",
    }
    calibration_path.write_text(json.dumps(artifact, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                                encoding="utf-8")

    artifact_fingerprint = comment_fingerprint(args.output, [args.output / "scoring_config.json", calibration_path])
    receipt = {
        "training_version": args.training_version,
        "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "device": args.device,
        "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
        "torch_version": torch.__version__,
        "platform": platform.platform(),
        "base_model": str(args.model),
        "output": str(args.output),
        "source_note": args.source_note,
        "seed": args.seed,
        "model_fingerprint": weight_fingerprint.hexdigest(),
        "artifact_fingerprint": artifact_fingerprint,
        "data": {
            "dev": {"path": str(args.data_root / "dev.jsonl"), "rows": len(dev_rows),
                    "sha256": trainer.sha256_file(args.data_root / "dev.jsonl")},
            "test": {"path": str(args.data_root / "test.jsonl"), "rows": len(test_rows),
                     "sha256": trainer.sha256_file(args.data_root / "test.jsonl")},
        },
        "dev": {"calibration": calibration, "veto_calibration": veto_calibration,
                "uncertainty": uncertainty},
        "labels": list(trainer.LABELS),
        "origin": "SYNTHETIC_MACHINE_VERIFICATION",
        "authentic": False,
        "production_dispatch": "DEFAULT_OFF",
        "calibrated_on": "synthetic v4 dev split only",
    }
    (args.output / "training_receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2,
                                                                   sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(args.output), "operating_points": config,
                      "selected_mapping": calibration, "selected_veto": veto_calibration,
                      "model_fingerprint": weight_fingerprint.hexdigest(),
                      "artifact_fingerprint": artifact_fingerprint}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
