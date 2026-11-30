#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import random
from pathlib import Path

from khtn.domain.scoring_quality import tokens as quality_tokens
from scripts import build_scoring_training_data as v3

ROOT = Path(__file__).resolve().parents[1]
GENERATOR_VERSION = "scoring-synth-v4"
ORIGIN = "SYNTHETIC_MACHINE_VERIFICATION"
LABEL_SOURCE = "MACHINE_VERIFICATION_V1"
DEFAULT_SEED = 20260912
DEFAULT_SOURCE = ROOT / "ml/source_register_v1.json"
DEFAULT_FROZEN = ROOT / "tests/fixtures/scoring/scoring_benchmark_v1.jsonl"
DEFAULT_OUTPUT = ROOT / ".local/scoring-data" / GENERATOR_VERSION
VI_EN = "Helsinki-NLP/opus-mt-vi-en"
EN_VI = "Helsinki-NLP/opus-mt-en-vi"
LOW_OVERLAP_THRESHOLD = 0.5


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def overlap_ratio(answer: str, target: str) -> float:
    target_terms = quality_tokens(target)
    if not target_terms:
        return 0.0
    return len(quality_tokens(answer) & target_terms) / len(target_terms)


def load_translator(name: str, device: str):
    import torch
    from transformers import MarianMTModel, MarianTokenizer

    tokenizer = MarianTokenizer.from_pretrained(name)
    model = MarianMTModel.from_pretrained(name)
    model.eval()
    model.to(device)
    return tokenizer, model, torch


def translate(texts, tokenizer, model, torch, device, batch_size=32, max_length=192, max_new_tokens=160,
              do_sample=False, seed=0):
    outputs = []
    model.eval()
    if do_sample:
        torch.manual_seed(seed)
    with torch.inference_mode():
        for start in range(0, len(texts), batch_size):
            batch = [text for text in texts[start:start + batch_size]]
            encoded = tokenizer(batch, padding=True, return_tensors="pt", truncation=True,
                                max_length=max_length).to(device)
            kwargs = {"max_new_tokens": max_new_tokens}
            if do_sample:
                kwargs.update({"do_sample": True, "top_k": 50, "top_p": 0.92, "temperature": 0.9})
            else:
                kwargs.update({"num_beams": 4})
            generated = model.generate(**encoded, **kwargs)
            outputs.extend(tokenizer.batch_decode(generated, skip_special_tokens=True))
    return outputs


def concept_targets(concept: dict) -> list[str]:
    targets = []
    for key in ("anchor", "description", "method", "title"):
        value = v3.normalize(concept.get(key) or "")
        if value and value not in targets:
            targets.append(value)
    return targets


def backtranslation_rows(register: dict, seed: int, device: str, frozen_path: Path,
                         include_frozen: bool, variants: int = 4) -> tuple[list[dict], list[dict]]:
    sources = []
    for concept in register.get("concepts", []):
        for target in concept_targets(concept):
            sources.append((concept, target))
    if include_frozen and frozen_path.exists():
        seen = set()
        for line in frozen_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            case = json.loads(line)
            for criterion in case["rubric"]["criteria"]:
                target = v3.normalize(criterion.get("target") or criterion.get("description")
                                      or criterion.get("name") or "")
                if target and target not in seen:
                    seen.add(target)
                    sources.append(({"id": f"frozen::{case['id']}", "domain": "general"}, target))
    if not sources:
        return [], []
    texts = [target for _, target in sources]
    rng = random.Random(seed)
    rows: list[dict] = []
    dev_pairs: list[dict] = []
    seen_pairs = set()
    tokenizer, model, torch = load_translator(VI_EN, device)
    english_by_variant = []
    for variant in range(max(1, variants)):
        english_by_variant.append(translate(texts, tokenizer, model, torch, device,
                                            do_sample=variant > 0, seed=seed + variant))
    del model, tokenizer
    tokenizer, model, torch = load_translator(EN_VI, device)
    for variant, english in enumerate(english_by_variant):
        vietnamese = translate(english, tokenizer, model, torch, device,
                               do_sample=variant > 0, seed=seed + 1000 + variant)
        for (concept, target), pivot, answer in zip(sources, english, vietnamese):
            answer = v3.normalize(answer)
            if not answer or answer == target:
                continue
            key = (target, answer)
            if key in seen_pairs:
                continue
            seen_pairs.add(key)
            ratio = overlap_ratio(answer, target)
            kind = "back_translation_low_overlap" if ratio < LOW_OVERLAP_THRESHOLD else "back_translation"
            split = v3.split_for(f"family::{concept.get('id')}", seed)
            base = {"concept_id": concept.get("id"), "domain": concept.get("domain"),
                    "criterion_target": target, "criterion_source": "back_translation",
                    "overlap_ratio": round(ratio, 4), "pivot_en": pivot, "variant": variant, "split": split}
            row = v3.record(base, answer, kind, "entailment", rng)
            rows.append(row)
            if ratio < LOW_OVERLAP_THRESHOLD and split != "train":
                dev_pairs.append({"target": target, "answer": answer, "label": "entailment",
                                  "answer_kind": kind, "overlap_ratio": round(ratio, 4),
                                  "concept_id": concept.get("id"), "split": split})
    return rows, dev_pairs


def semantic_filter(rows: list[dict], model_path: Path, device: str) -> tuple[list[dict], int]:
    if not rows or not (model_path / "config.json").exists():
        return rows, 0
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(str(model_path), local_files_only=True)
    model = AutoModelForSequenceClassification.from_pretrained(str(model_path), local_files_only=True)
    model.to(device)
    model.eval()
    labels = {int(key): str(value).lower() for key, value in model.config.id2label.items()}
    entail = labels.get(0, "entailment")
    contradiction = labels.get(2, "contradiction")
    kept = []
    removed = 0
    with torch.inference_mode():
        for start in range(0, len(rows), 32):
            batch = rows[start:start + 32]
            encoded = tokenizer([row["answer"] for row in batch],
                                [row.get("criterion_target") or row.get("target") for row in batch],
                                padding=True, truncation="only_first", max_length=256,
                                return_tensors="pt").to(device)
            probabilities = torch.softmax(model(**encoded).logits.float(), dim=-1).cpu()
            for row, scores in zip(batch, probabilities.tolist()):
                record = {labels[i]: scores[i] for i in labels}
                if record[entail] > record[contradiction] and record[entail] >= 0.35:
                    kept.append(row)
                else:
                    removed += 1
    return kept, removed


def build(seed: int, source_path: Path, frozen_path: Path, include_benchmark: bool,
          device: str, include_backtranslation: bool, filter_model: Path | None = None) -> dict:
    built = v3.build(seed, source_path, frozen_path, include_benchmark)
    rows = built["rows"]
    register = built["register"]
    paraphrase_dev: list[dict] = []
    removed = 0
    if include_backtranslation:
        bt_rows, paraphrase_dev = backtranslation_rows(register, seed, device, frozen_path, include_benchmark)
        if filter_model is not None:
            bt_rows, removed = semantic_filter(bt_rows, filter_model, device)
            paraphrase_dev, _ = semantic_filter(paraphrase_dev, filter_model, device)
        rows.extend(bt_rows)
    components = v3.reassign_component_splits(rows, seed)
    v3.assign_ids(rows)
    return {"rows": rows, "register": register, "paraphrase_dev": paraphrase_dev,
            "backtranslation_removed": removed, "components": components}


def write_outputs(built: dict, output: Path, seed: int, source_path: Path, frozen_path: Path,
                  backtranslation: bool) -> dict:
    rows = built["rows"]
    output.mkdir(parents=True, exist_ok=True)
    splits: dict[str, list[dict]] = {"train": [], "dev": [], "test": []}
    for row in rows:
        splits[row["split"]].append(row)
    files = {}
    for name, items in splits.items():
        items.sort(key=lambda item: item["id"])
        payload = "".join(json.dumps(item, ensure_ascii=False, sort_keys=True) + "\n" for item in items)
        path = output / f"{name}.jsonl"
        path.write_text(payload, encoding="utf-8")
        files[name] = {"path": str(path), "rows": len(items), "sha256": sha256_text(payload)}
    paraphrase_dev = sorted(built["paraphrase_dev"], key=lambda item: (item["target"], item["answer"]))
    dev_payload = "".join(json.dumps(item, ensure_ascii=False, sort_keys=True) + "\n" for item in paraphrase_dev)
    dev_path = output / "paraphrase_dev.jsonl"
    dev_path.write_text(dev_payload, encoding="utf-8")
    low_overlap_total = sum(1 for row in rows if row.get("answer_kind") == "back_translation_low_overlap")
    manifest = {
        "schema_version": "scoring-training-data-v1",
        "generator_version": GENERATOR_VERSION,
        "seed": seed,
        "origin": ORIGIN,
        "label_source": LABEL_SOURCE,
        "diagnostic_only": True,
        "authentic": False,
        "rights_status": "AUTHORIZED",
        "allowed_purposes": ["training", "evaluation", "regression"],
        "production_dispatch": "DEFAULT_OFF",
        "source_register_sha256": sha256_text(source_path.read_text(encoding="utf-8")),
        "frozen_template_sha256": sha256_text(frozen_path.read_text(encoding="utf-8")) if frozen_path.exists() else None,
        "split_method": "sha256(seed:canonical-component-key) bucket 0-69 train, 70-84 dev, 85-99 test; rows are unioned by concept_id family and exact (answer, criterion_target) pair, then each component is assigned one split before augmentation so no derived row crosses a split",
        "backtranslation": {
            "enabled": backtranslation,
            "vi_en": VI_EN,
            "en_vi": EN_VI,
            "low_overlap_threshold": LOW_OVERLAP_THRESHOLD,
            "low_overlap_rows": low_overlap_total,
            "paraphrase_dev_rows": len(paraphrase_dev),
            "semantic_filter_removed": built.get("backtranslation_removed", 0),
        },
        "files": files,
        "counts": {
            "total": len(rows),
            "by_split": v3.counts_by(rows, "split"),
            "by_label": v3.counts_by(rows, "label"),
            "by_answer_kind": v3.counts_by(rows, "answer_kind"),
            "by_criterion_source": v3.counts_by(rows, "criterion_source"),
        },
        "provenance": (
            "Machine-generated diagnostic rows. Negatives are synthesized by a deterministic procedural "
            "generator; positives include round-trip back-translations (vi->en->vi) produced by local "
            "Helsinki-NLP opus-mt models. Not student data and not human-adjudicated ground truth."
        ),
        "limitations": [
            "Synthetic and machine-labeled: not a substitute for independent teacher-scored answers.",
            "Back-translation paraphrases can be ungrammatical and may drift in meaning.",
            "Concept/lexical distribution is closed-domain KHTN8 and does not cover open free text.",
        ],
    }
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                                          encoding="utf-8")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--frozen", type=Path, default=DEFAULT_FROZEN)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--no-benchmark-templates", action="store_true")
    parser.add_argument("--no-backtranslation", action="store_true")
    parser.add_argument("--filter-model", type=Path, default=ROOT / ".local/models/mDeBERTa-v3-base-mnli-xnli")
    args = parser.parse_args()
    built = build(args.seed, args.source, args.frozen, not args.no_benchmark_templates,
                  args.device, not args.no_backtranslation, args.filter_model)
    manifest = write_outputs(built, args.output, args.seed, args.source, args.frozen,
                             not args.no_backtranslation)
    print(json.dumps({"output": str(args.output), "counts": manifest["counts"],
                      "backtranslation": manifest["backtranslation"], "files": manifest["files"]},
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
