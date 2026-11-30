#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import random
from pathlib import Path

from scripts import build_scoring_training_data as v3
from scripts import build_scoring_training_data_v4 as v4

ROOT = Path(__file__).resolve().parents[1]
GENERATOR_VERSION = "scoring-synth-v5"
ORIGIN = "SYNTHETIC_MACHINE_VERIFICATION"
LABEL_SOURCE = "MACHINE_VERIFICATION_V1"
DEFAULT_SEED = 20260912
DEFAULT_SOURCE = ROOT / "ml/source_register_v1.json"
DEFAULT_FROZEN = ROOT / "tests/fixtures/scoring/scoring_benchmark_v1.jsonl"
DEFAULT_OUTPUT = ROOT / ".local/scoring-data" / GENERATOR_VERSION
VI_EN = "Helsinki-NLP/opus-mt-vi-en"
EN_VI = "Helsinki-NLP/opus-mt-en-vi"
TRANSLATOR_REVISIONS = {
    VI_EN: "c8d2853e77f5fae31124d993e0b35176b1c8914e",
    EN_VI: "989c9fb9ec63987901022baf0182dcec3e149be6",
}
LOW_OVERLAP_THRESHOLD = 0.5
BACKTRANSLATION_VARIANTS = 3

QUANTITIES = (
    "nhiệt độ", "áp suất", "thể tích", "khối lượng", "tốc độ phản ứng", "khối lượng riêng",
    "trọng lượng", "lực", "công", "công suất", "điện trở", "cường độ dòng điện",
    "hiệu điện thế", "chu kì", "tần số", "quãng đường", "vận tốc", "gia tốc", "năng lượng",
    "độ cao", "độ sâu", "chiều dài", "tiết diện", "khoảng cách", "thời gian", "số mol",
    "nhiệt năng", "động năng", "thế năng", "khối lượng chất",
)
FACTORS = (
    "nhiệt độ", "áp suất", "thể tích", "khối lượng", "nồng độ", "chất xúc tác", "diện tích",
    "chiều dài", "tiết diện", "hiệu điện thế", "điện trở", "lực", "vận tốc", "thời gian",
    "độ sâu", "khối lượng riêng", "nhiệt độ môi trường", "diện tích bị ép", "cánh tay đòn",
)
CAUSES = (
    "đá có sẵn bị biến đổi bởi nhiệt độ và áp suất", "macma nguội lạnh",
    "nước bốc hơi và ngưng tụ", "phù sa bồi đắp", "sinh vật phân hủy",
    "phản ứng hóa học", "dòng điện chạy qua", "ánh sáng mặt trời", "sự va chạm",
    "quá trình quang hợp", "quá trình hô hấp", "sự oxi hóa",
)
DIRECTION_SOURCES = ("tim", "phổi", "động mạch", "tĩnh mạch", "thận", "gan", "ruột non", "dạ dày")
DIRECTION_TARGETS = ("các cơ quan", "mô", "tế bào", "phổi", "tim", "thận", "ruột non")
MONOTONE_UP = ("tỉ lệ thuận với", "tăng khi", "càng lớn khi", "cùng tăng theo")
MONOTONE_DOWN = ("tỉ lệ nghịch với", "giảm khi", "càng nhỏ khi", "ngược với")
OFF_TOPIC = (
    "Hôm qua em đi chơi với bạn ở công viên rất vui.",
    "Chiến thắng Điện Biên Phủ năm 1954 là mốc lịch sử quan trọng.",
    "iPhone là sản phẩm của công ty Apple và chạy hệ điều hành iOS.",
    "Bước một đập trứng, bước hai cho đường rồi khuấy đều.",
    "Đội bóng yêu thích của em vừa giành chức vô địch.",
    "Mùa hè năm nay trời mưa nhiều hơn mọi năm.",
)
REFUSALS = (
    "Em không biết làm bài này.",
    "Em chưa học phần này nên không trả lời được.",
    "Câu này khó quá, em bỏ qua.",
)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_translator(name: str, device: str):
    import torch
    from transformers import MarianMTModel, MarianTokenizer

    revision = TRANSLATOR_REVISIONS[name]
    tokenizer = MarianTokenizer.from_pretrained(name, revision=revision)
    model = MarianMTModel.from_pretrained(name, revision=revision)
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


def backtranslation_rows(register: dict, seed: int, device: str, frozen_path: Path,
                         include_frozen: bool, variants: int = BACKTRANSLATION_VARIANTS):
    sources = []
    for concept in register.get("concepts", []):
        for target in v4.concept_targets(concept):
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
            ratio = v4.overlap_ratio(answer, target)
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


def _row(rng, rows, base, answer, kind, label):
    rows.append(v3.record(base, answer, kind, label, rng))


def relation_rows(rng: random.Random, seed: int, count: int = 900) -> tuple[list[dict], list[dict]]:
    rows: list[dict] = []
    paraphrase_dev: list[dict] = []
    for _ in range(count):
        quantity = rng.choice(QUANTITIES)
        factor = rng.choice(FACTORS)
        base = {"concept_id": f"relation::{quantity}", "domain": "general",
                "criterion_source": "relation_template"}
        split = v3.split_for(f"family::{base['concept_id']}", seed)
        base["split"] = split
        if rng.random() < 0.5:
            target_phrase = rng.choice(MONOTONE_UP)
            target = v3.normalize(f"{quantity} {target_phrase} {factor}")
            same = [v3.normalize(f"{quantity} {phrase} {factor}") for phrase in MONOTONE_UP
                    if phrase != target_phrase]
            opposite = v3.normalize(f"{quantity} {rng.choice(MONOTONE_DOWN)} {factor}")
            base["criterion_target"] = target
            _row(rng, rows, base, target, "relation_exact", "entailment")
            for answer in same[:2]:
                _row(rng, rows, base, answer, "relation_paraphrase", "entailment")
            _row(rng, rows, base, opposite, "relation_reversed", "contradiction")
        else:
            target = v3.normalize(f"{quantity} phụ thuộc vào {factor}")
            base["criterion_target"] = target
            _row(rng, rows, base, target, "relation_exact", "entailment")
            other = rng.choice([item for item in FACTORS if item != factor])
            _row(rng, rows, base, v3.normalize(f"{quantity} phụ thuộc vào {other}"),
                 "relation_wrong_factor", "contradiction")
            _row(rng, rows, base, v3.normalize(f"{quantity} không phụ thuộc vào {factor}"),
                 "relation_negated", "contradiction")
            _row(rng, rows, base, v3.normalize(f"{quantity} phụ thuộc vào {factor} mạnh"),
                 "relation_partial", "neutral")
        if split != "train" and rng.random() < 0.3:
            paraphrase_dev.append({"target": base["criterion_target"],
                                   "answer": v3.normalize(base["criterion_target"]),
                                   "label": "entailment", "answer_kind": "relation_exact",
                                   "overlap_ratio": 1.0, "concept_id": base["concept_id"], "split": split})
        if rng.random() < 0.1:
            _row(rng, rows, base, rng.choice(OFF_TOPIC), "off_topic", "neutral")
        if rng.random() < 0.05:
            _row(rng, rows, base, rng.choice(REFUSALS), "insufficient", "neutral")
    cause_rows = []
    for _ in range(count // 3):
        cause = rng.choice(CAUSES)
        subject = rng.choice(("đá biến chất", "đá trầm tích", "núi lửa", "mây", "mưa", "sấm chớp",
                              "muối biển", "dòng sông", "cát", "đất phù sa"))
        split = v3.split_for(f"family::cause::{subject}", seed)
        base = {"concept_id": f"cause::{subject}", "domain": "earth_science",
                "criterion_target": v3.normalize(f"{subject} được tạo thành do {cause}"),
                "criterion_source": "cause_template", "split": split}
        _row(rng, cause_rows, base, base["criterion_target"], "cause_exact", "entailment")
        other = rng.choice([item for item in CAUSES if item != cause])
        _row(rng, cause_rows, base, v3.normalize(f"{subject} được tạo thành do {other}"),
             "cause_wrong", "contradiction")
        _row(rng, cause_rows, base, v3.normalize(f"{subject} không được tạo thành do {cause}"),
             "cause_negated", "contradiction")
        _row(rng, cause_rows, base, v3.normalize(f"{subject} hình thành do {cause}"),
             "cause_paraphrase", "entailment")
    direction_rows = []
    for _ in range(count // 4):
        source = rng.choice(DIRECTION_SOURCES)
        destination = rng.choice(DIRECTION_TARGETS)
        if source == destination:
            continue
        split = v3.split_for(f"family::direction::{source}", seed)
        base = {"concept_id": f"direction::{source}", "domain": "biology",
                "criterion_target": v3.normalize(f"máu đi từ {source} đến {destination}"),
                "criterion_source": "direction_template", "split": split}
        _row(rng, direction_rows, base, base["criterion_target"], "direction_exact", "entailment")
        _row(rng, direction_rows, base, v3.normalize(f"máu đi từ {destination} đến {source}"),
             "direction_swapped", "contradiction")
        _row(rng, direction_rows, base, v3.normalize(f"máu chảy từ {source} đến {destination}"),
             "direction_paraphrase", "entailment")
    return rows + cause_rows + direction_rows, paraphrase_dev


def build(seed: int, source_path: Path, frozen_path: Path, include_benchmark: bool,
          device: str, include_backtranslation: bool, include_relations: bool,
          filter_model: Path | None = None) -> dict:
    built = v3.build(seed, source_path, frozen_path, include_benchmark)
    rows = built["rows"]
    register = built["register"]
    paraphrase_dev: list[dict] = []
    removed = 0
    rng = random.Random(seed)
    if include_relations:
        relation, relation_dev = relation_rows(rng, seed)
        rows.extend(relation)
        paraphrase_dev.extend(relation_dev)
    if include_backtranslation:
        bt_rows, bt_dev = backtranslation_rows(register, seed, device, frozen_path, include_benchmark)
        if filter_model is not None:
            bt_rows, removed = v4.semantic_filter(bt_rows, filter_model, device)
            bt_dev, _ = v4.semantic_filter(bt_dev, filter_model, device)
        rows.extend(bt_rows)
        paraphrase_dev.extend(bt_dev)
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
            "revisions": TRANSLATOR_REVISIONS,
            "variants": BACKTRANSLATION_VARIANTS,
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
            "Machine-generated diagnostic rows. Negatives include structured relation/frame/direction "
            "reversals plus procedural generator outputs; positives include round-trip back-translations "
            "(vi->en->vi) produced by pinned local Helsinki-NLP opus-mt models. Not student data and not "
            "human-adjudicated ground truth."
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
    parser.add_argument("--no-relations", action="store_true")
    parser.add_argument("--filter-model", type=Path, default=ROOT / ".local/models/mDeBERTa-v3-base-mnli-xnli")
    args = parser.parse_args()
    built = build(args.seed, args.source, args.frozen, not args.no_benchmark_templates,
                  args.device, not args.no_backtranslation, not args.no_relations, args.filter_model)
    manifest = write_outputs(built, args.output, args.seed, args.source, args.frozen,
                             not args.no_backtranslation)
    print(json.dumps({"output": str(args.output), "counts": manifest["counts"],
                      "backtranslation": manifest["backtranslation"], "files": manifest["files"]},
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
