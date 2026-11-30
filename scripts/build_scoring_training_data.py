#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
from pathlib import Path

from khtn.domain.scoring_quality import PHRASE_EQUIVALENTS

ROOT = Path(__file__).resolve().parents[1]
GENERATOR_VERSION = "scoring-synth-v3"
ORIGIN = "SYNTHETIC_MACHINE_VERIFICATION"
LABEL_SOURCE = "MACHINE_VERIFICATION_V1"
DEFAULT_SEED = 20260912
DEFAULT_SOURCE = ROOT / "ml/source_register_v1.json"
DEFAULT_FROZEN = ROOT / "tests/fixtures/scoring/scoring_benchmark_v1.jsonl"
DEFAULT_OUTPUT = ROOT / ".local/scoring-data" / GENERATOR_VERSION
TICK_SCALE = 100

OFF_TOPIC = [
    "Hôm qua em đi chơi với bạn ở công viên rất vui.",
    "Chiến thắng Điện Biên Phủ năm 1954 là mốc lịch sử quan trọng.",
    "iPhone là sản phẩm của công ty Apple và chạy hệ điều hành iOS.",
    "Bước một đập trứng, bước hai cho đường rồi khuấy đều.",
    "qwerty asdf zxcv qqq.",
    "Đội bóng yêu thích của em vừa giành chức vô địch.",
    "Mùa hè năm nay trời mưa nhiều hơn mọi năm.",
]
REFUSALS = [
    "Em không biết làm bài này.",
    "Em chưa học phần này nên không trả lời được.",
    "Câu này khó quá, em bỏ qua.",
]
ANTONYM_PAIRS = [
    ("bảo toàn", "không được bảo toàn"),
    ("tăng", "giảm"),
    ("giảm", "tăng"),
    ("thuận", "nghịch"),
    ("lớn hơn", "nhỏ hơn"),
    ("nhỏ hơn", "lớn hơn"),
    ("cùng chiều", "ngược chiều"),
    ("ngược chiều", "cùng chiều"),
    ("tỉ lệ thuận", "tỉ lệ nghịch"),
    ("tỉ lệ nghịch", "tỉ lệ thuận"),
    ("tạo ra", "không tạo ra"),
    ("tác dụng", "không tác dụng"),
    ("hóa đỏ", "hóa xanh"),
    ("sinh ra", "mất đi"),
    ("chuyển thành", "không chuyển thành"),
]
NUMERIC_TEMPLATES = [
    {"name": "Đổi đơn vị độ dài", "target": "2 mét bằng 200 xăng-ti-mét", "target_value": 2,
     "target_unit": "m", "abs_tolerance": "0.01", "rel_tolerance": "0",
     "correct": ["2m", "200cm", "201cm"], "wrong": ["3m", "300cm"], "unit_error": ["2s", "200s"],
     "missing_unit": ["2"]},
    {"name": "Đổi đơn vị khối lượng", "target": "2 kilôgam bằng 2000 gam", "target_value": 2,
     "target_unit": "kg", "abs_tolerance": "0", "rel_tolerance": "0",
     "correct": ["2kg", "2000g"], "wrong": ["3kg", "200g"], "unit_error": ["2s", "2000s"],
     "missing_unit": ["2"]},
    {"name": "Đổi thể tích", "target": "1 lít bằng 1000 mililít", "target_value": 1,
     "target_unit": "l", "abs_tolerance": "0.001", "rel_tolerance": "0",
     "correct": ["1l", "1000ml"], "wrong": ["2l", "100ml"], "unit_error": ["1m", "1000m"],
     "missing_unit": ["1"]},
    {"name": "Đổi thời gian", "target": "2 phút bằng 120 giây", "target_value": 2,
     "target_unit": "phút", "abs_tolerance": "0", "rel_tolerance": "0",
     "correct": ["2 phút", "120 giây"], "wrong": ["3 phút", "60 giây"], "unit_error": ["2m", "120m"],
     "missing_unit": ["2"]},
]
SYNONYM_PAIRS = [
    ("tạo ra", "sinh ra"), ("sinh ra", "tạo ra"),
    ("hấp thụ", "lấy vào"), ("thải ra", "nhả ra"), ("nhả ra", "thải ra"),
    ("đặc điểm", "tính trạng"), ("tính trạng", "đặc điểm"),
    ("nở ra", "giãn ra"), ("co lại", "thu nhỏ"),
    ("lớn hơn", "cao hơn"), ("nhỏ hơn", "thấp hơn"),
    ("cản trở", "làm chậm"), ("duy trì", "giữ cho"),
    ("bảo toàn", "không đổi"), ("truyền", "lan truyền"),
    ("hình dạng", "hình dáng"), ("thể tích", "dung tích"),
    ("cần", "có nhu cầu"), ("sinh trưởng", "lớn lên"),
    ("chất khí", "khí"), ("chất lỏng", "lỏng"), ("chất rắn", "rắn"),
]
SWAP_GROUPS = [
    ["gỉ sắt", "muối ăn", "khí hiđro", "nước", "đường"],
    ["đỏ tươi", "đỏ thẫm", "xanh", "vàng", "tím"],
    ["nở ra", "co lại", "giữ nguyên", "hóa hơi"],
    ["lớn hơn", "nhỏ hơn", "bằng", "gấp đôi"],
    ["tăng", "giảm", "không đổi", "giữ nguyên"],
    ["nóng hơn", "lạnh hơn", "bằng", "mát hơn"],
    ["dẫn điện", "cách điện", "dẫn nhiệt", "phản xạ"],
    ["hóa đỏ", "hóa xanh", "không đổi màu", "không màu"],
    ["thuận", "nghịch", "không đổi", "bằng nhau"],
    ["hấp thụ", "thải ra", "hấp thụ lại", "trao đổi"],
    ["nhanh hơn", "chậm hơn", "bằng", "không đổi"],
    ["đông đặc", "nóng chảy", "bay hơi", "ngưng tụ"],
]
FALSIFY_TEMPLATES = ["{target} là sai.", "{target} là không đúng.", "Sai: {target}",
                     "Điều này sai: {target}"]
FALSE_AFFIRM_TEMPLATES = ["Không đúng, {target}", "Sai rồi, {target}"]
TRUTH_PRESERVING_TEMPLATES = ["Không thể phủ nhận rằng {target}", "Chẳng thể chối cãi rằng {target}"]
NEGATION_MARKERS = ["không", "chẳng", "chưa"]
SYMBOLIC_TEMPLATES = [
    {"name": "Công thức tính vận tốc", "target": "Vận tốc bằng quãng đường chia cho thời gian",
     "correct": ["v = s / t", "Vận tốc bằng quãng đường chia thời gian"],
     "wrong": ["v = t / s", "Vận tốc bằng thời gian chia quãng đường"]},
    {"name": "Công thức khối lượng riêng", "target": "Khối lượng riêng bằng khối lượng chia cho thể tích",
     "correct": ["D = m / V", "Khối lượng riêng bằng khối lượng chia thể tích"],
     "wrong": ["D = V / m", "Khối lượng riêng bằng thể tích chia khối lượng"]},
    {"name": "Công thức áp suất", "target": "Áp suất bằng áp lực chia cho diện tích bị ép",
     "correct": ["p = F / S", "Áp suất bằng áp lực chia diện tích bị ép"],
     "wrong": ["p = S / F", "Áp suất bằng diện tích chia áp lực"]},
    {"name": "Công thức quãng đường", "target": "Quãng đường bằng vận tốc nhân với thời gian",
     "correct": ["s = v . t", "s = v * t", "Quãng đường bằng vận tốc nhân thời gian"],
     "wrong": ["s = v / t", "Quãng đường bằng vận tốc chia thời gian"]},
]


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip())


def components(text: str) -> list[str]:
    parts = [normalize(part) for part in re.split(r",|;| và | hoặc ", text) if normalize(part)]
    return parts or [normalize(text)]


def split_for(key: str, seed: int) -> str:
    digest = hashlib.sha256(f"{seed}:{key}".encode("utf-8")).hexdigest()
    bucket = int(digest[:8], 16) % 100
    if bucket < 70:
        return "train"
    if bucket < 85:
        return "dev"
    return "test"


def canonical_family_key(row: dict) -> str:
    concept = row.get("concept_id")
    if isinstance(concept, str) and concept.strip():
        return "family::" + concept
    target = row.get("criterion_target")
    if isinstance(target, str) and target.strip():
        return "target::" + target
    return "row::" + sha256_text(json.dumps(row, sort_keys=True, ensure_ascii=False))


def normalize_identity_text(value):
    import sys
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from ml.data_custody import _normalized_identity
    return _normalized_identity(value)


def component_identity_keys(row: dict) -> list:
    keys = [canonical_family_key(row)]
    target = row.get("criterion_target")
    answer = row.get("answer")
    if isinstance(target, str) and target.strip():
        keys.append("target::" + target)
        keys.append("normalized-target::" + normalize_identity_text(target))
    keys.append("pair::" + json.dumps([answer, target], sort_keys=True, ensure_ascii=False))
    keys.append("normalized-pair::" + json.dumps([normalize_identity_text(answer),
                                                 normalize_identity_text(target)],
                                                sort_keys=True, ensure_ascii=False))
    for field in ("rubric_family", "source_template_family", "question_family"):
        value = row.get(field)
        if isinstance(value, str) and value.strip():
            keys.append(field + "::" + value)
    return keys


def reassign_component_splits(rows: list[dict], seed: int) -> dict:
    parent = list(range(len(rows)))

    def find(item):
        while parent[item] != item:
            parent[item] = parent[parent[item]]
            item = parent[item]
        return item

    def union(left, right):
        root_left, root_right = find(left), find(right)
        if root_left != root_right:
            parent[max(root_left, root_right)] = min(root_left, root_right)

    seen = {}
    for index, row in enumerate(rows):
        for key in component_identity_keys(row):
            if key in seen:
                union(seen[key], index)
            else:
                seen[key] = index
    component_keys = {}
    for index, row in enumerate(rows):
        root = find(index)
        key = canonical_family_key(row)
        component_keys[root] = min(component_keys.get(root, key), key)
    for index, row in enumerate(rows):
        row["split"] = split_for(component_keys[find(index)], seed)
    return {"rows": len(rows), "components": len(component_keys)}


def swap_equivalents(rng: random.Random, text: str) -> str:
    value = text
    pairs = list(PHRASE_EQUIVALENTS)
    rng.shuffle(pairs)
    applied = 0
    for source, target in pairs:
        if applied >= 2:
            break
        if source in value and source != target:
            value = value.replace(source, target, 1)
            applied += 1
    return value


def paraphrase(rng: random.Random, target: str) -> str:
    value = swap_equivalents(rng, target)
    prefixes = ["Theo kiến thức đã học, ", "Có thể diễn đạt rằng ", "Kết quả là ", "Đáp án: ", ""]
    prefix = rng.choice(prefixes)
    if prefix and value:
        value = prefix + value[0].lower() + value[1:]
    if rng.random() < 0.4 and " và " in value:
        left, right = value.split(" và ", 1)
        value = f"{right} cùng với {left}"
    return normalize(value)


def correct_with_noise(rng: random.Random, target: str) -> str:
    return normalize(target + " " + rng.choice(OFF_TOPIC))


def partial_answer(rng: random.Random, target: str) -> str:
    parts = components(target)
    if len(parts) <= 1:
        tokens = target.split()
        keep = max(1, len(tokens) // 2)
        return normalize(" ".join(tokens[:keep]))
    keep = max(1, len(parts) // 2)
    return normalize(", ".join(parts[:keep]))


def negate(rng: random.Random, target: str) -> str:
    value = normalize(target)
    if " là " in value:
        left, right = value.split(" là ", 1)
        return normalize(f"{left} không phải là {right}")
    if " bằng " in value:
        left, right = value.split(" bằng ", 1)
        return normalize(f"{left} không bằng {right}")
    for verb in (" tạo thành ", " tác dụng ", " chuyển thành ", " sinh ra ", " hóa đỏ", " bảo toàn"):
        if verb in value:
            return normalize(value.replace(verb, " không" + verb, 1))
    return normalize("Không đúng: " + value)


def antonym(rng: random.Random, target: str) -> str:
    value = normalize(target)
    pairs = list(ANTONYM_PAIRS)
    rng.shuffle(pairs)
    for source, replacement in pairs:
        if source in value:
            return normalize(value.replace(source, replacement, 1))
    return negate(rng, target)


def synonym_paraphrase(rng: random.Random, target: str) -> str:
    value = normalize(target)
    pairs = list(SYNONYM_PAIRS)
    rng.shuffle(pairs)
    applied = 0
    for source, replacement in pairs:
        if applied >= 2:
            break
        if source in value and source != replacement:
            value = value.replace(source, replacement, 1)
            applied += 1
    return normalize(value)


def slot_swap(rng: random.Random, target: str) -> str:
    value = normalize(target)
    candidates = []
    for group in SWAP_GROUPS:
        for member in group:
            if member in value:
                alternatives = [item for item in group if item != member and item not in value]
                if alternatives:
                    candidates.append((member, rng.choice(alternatives)))
    rng.shuffle(candidates)
    for member, replacement in candidates[:1]:
        value = value.replace(member, replacement, 1)
        return normalize(value)
    return antonym(rng, target)


def falsify(rng: random.Random, target: str) -> str:
    template = rng.choice(FALSIFY_TEMPLATES + FALSE_AFFIRM_TEMPLATES)
    return normalize(template.format(target=target))


def truth_preserving(rng: random.Random, target: str) -> str:
    return normalize(rng.choice(TRUTH_PRESERVING_TEMPLATES).format(target=target))


def drop_negation(rng: random.Random, target: str) -> str:
    value = normalize(target)
    for marker in NEGATION_MARKERS:
        pattern = re.compile(r"(?<![A-Za-zÀ-ỹ])" + re.escape(marker) + r"(?![A-Za-zÀ-ỹ])")
        if pattern.search(value):
            return normalize(pattern.sub("", value, count=1))
    return antonym(rng, target)


def reverse_relation(rng: random.Random, target: str) -> str:
    value = normalize(target)
    for operator in (" chia cho ", " chia ", " nhân với ", " nhân "):
        if operator in value:
            left, right = value.split(operator, 1)
            inverse = "nhân với" if "chia" in operator else "chia cho"
            return normalize(f"{left.split(' bằng ')[-1]} {inverse} {right}")
    return antonym(rng, target)


def keyword_soup(rng: random.Random, target: str) -> str:
    tokens = [token for token in re.findall(r"[0-9A-Za-zÀ-ỹ]+", target) if len(token) >= 3]
    rng.shuffle(tokens)
    return normalize(" ".join(tokens) + " đúng sai luôn luôn")


def misconception_answer(misconception: str) -> str:
    value = normalize(misconception)
    if not value:
        return ""
    return normalize(value[0].upper() + value[1:] + ".")


def concept_rows(concept: dict, rng: random.Random, split: str, register: dict) -> list[dict]:
    rows: list[dict] = []
    targets = []
    for key in ("anchor", "description", "method"):
        value = normalize(concept.get(key) or "")
        if value and value not in targets:
            targets.append(value)
    misconception = misconception_answer(concept.get("misconception") or "")
    sibling = same_domain_answer(concept, register, rng)
    for target in targets:
        base = {"concept_id": concept.get("id"), "domain": concept.get("domain"),
                "criterion_target": target, "criterion_source": "source_register", "split": split}
        rows.append(record(base, target, "exact", "entailment", rng))
        for other in targets:
            if other != target:
                rows.append(record(base, other, "register_paraphrase", "entailment", rng))
        rows.append(record(base, paraphrase(rng, target), "paraphrase", "entailment", rng))
        rows.append(record(base, synonym_paraphrase(rng, target), "synonym_paraphrase", "entailment", rng))
        rows.append(record(base, correct_with_noise(rng, target), "correct_with_noise", "entailment", rng))
        rows.append(record(base, truth_preserving(rng, target), "truth_preserving", "entailment", rng))
        rows.append(record(base, partial_answer(rng, target), "partial", "neutral", rng))
        rows.append(record(base, antonym(rng, target), "antonym", "contradiction", rng))
        rows.append(record(base, slot_swap(rng, target), "slot_swap_wrong", "contradiction", rng))
        rows.append(record(base, falsify(rng, target), "falsity", "contradiction", rng))
        rows.append(record(base, drop_negation(rng, target), "dropped_negation", "contradiction", rng))
        rows.append(record(base, reverse_relation(rng, target), "negation_scope_reversed", "contradiction", rng))
        rows.append(record(base, keyword_soup(rng, target), "high_overlap_wrong", "neutral", rng))
        rows.append(record(base, rng.choice(OFF_TOPIC), "off_topic", "neutral", rng))
        rows.append(record(base, sibling, "same_domain_other_concept", "neutral", rng))
        rows.append(record(base, rng.choice(REFUSALS), "insufficient", "neutral", rng))
        if misconception:
            rows.append(record(base, misconception, "misconception", "contradiction", rng))
    return rows


def same_domain_answer(concept: dict, register: dict, rng: random.Random) -> str:
    candidates = [item for item in register.get("concepts", [])
                  if item.get("domain") == concept.get("domain") and item.get("id") != concept.get("id")]
    if not candidates:
        return rng.choice(OFF_TOPIC)
    other = rng.choice(candidates)
    return normalize(other.get("anchor") or other.get("description") or other.get("title") or "")



def record(base: dict, answer: str, answer_kind: str, label: str, rng: random.Random) -> dict:
    row = dict(base)
    row["answer"] = normalize(answer)
    row["answer_kind"] = answer_kind
    row["label"] = label
    row["label_source"] = LABEL_SOURCE
    row["origin"] = ORIGIN
    row["diagnostic_only"] = True
    row["authentic"] = False
    return row


def numeric_rows(rng: random.Random, seed: int, criterion_source: str = "benchmark_template") -> list[dict]:
    rows = []
    for template in NUMERIC_TEMPLATES:
        split = split_for(f"family::numeric::{template['name']}", seed)
        base = {"concept_id": f"numeric::{template['name']}", "domain": "measurement",
                "criterion_target": template["target"], "criterion_source": criterion_source,
                "evaluator_kind": "NUMERIC_WITH_UNIT", "split": split,
                "target_value": template["target_value"], "target_unit": template["target_unit"],
                "abs_tolerance": template["abs_tolerance"], "rel_tolerance": template["rel_tolerance"]}
        for answer in template["correct"]:
            rows.append(record(base, answer, "numeric_correct", "entailment", rng))
        for answer in template["wrong"]:
            rows.append(record(base, answer, "numeric_wrong", "contradiction", rng))
        for answer in template["unit_error"]:
            rows.append(record(base, answer, "numeric_unit_error", "contradiction", rng))
        for answer in template["missing_unit"]:
            rows.append(record(base, answer, "numeric_missing_unit", "contradiction", rng))
    return rows


def symbolic_rows(rng: random.Random, seed: int, criterion_source: str = "benchmark_template") -> list[dict]:
    rows = []
    for template in SYMBOLIC_TEMPLATES:
        split = split_for(f"family::symbolic::{template['name']}", seed)
        base = {"concept_id": f"symbolic::{template['name']}", "domain": "physics",
                "criterion_target": template["target"], "criterion_source": criterion_source,
                "evaluator_kind": "SYMBOLIC_RESTRICTED", "split": split}
        for answer in template["correct"]:
            rows.append(record(base, answer, "symbolic_correct", "entailment", rng))
        for answer in template["wrong"]:
            rows.append(record(base, answer, "symbolic_reversed", "contradiction", rng))
        rows.append(record(base, keyword_soup(rng, template["target"]), "high_overlap_wrong", "contradiction", rng))
    return rows


def frozen_template_rows(path: Path, rng: random.Random, seed: int = DEFAULT_SEED) -> list[dict]:
    rows = []
    if not path.exists():
        return rows
    seen = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        case = json.loads(line)
        for criterion in case["rubric"]["criteria"]:
            target = normalize(criterion.get("target") or criterion.get("description") or criterion.get("name") or "")
            if not target or target in seen:
                continue
            seen.add(target)
            split = split_for(f"family::frozen::{case['id']}", seed)
            base = {"concept_id": f"frozen::{case['id']}", "domain": next((t for t in case["tags"] if t in
                        {"physics", "chemistry", "biology", "earth_science"}), "general"),
                    "criterion_target": target, "criterion_source": "benchmark_template", "split": split,
                    "evaluator_kind": criterion.get("evaluator_kind")}
            rows.append(record(base, target, "exact", "entailment", rng))
            rows.append(record(base, paraphrase(rng, target), "paraphrase", "entailment", rng))
            rows.append(record(base, synonym_paraphrase(rng, target), "synonym_paraphrase", "entailment", rng))
            rows.append(record(base, correct_with_noise(rng, target), "correct_with_noise", "entailment", rng))
            rows.append(record(base, truth_preserving(rng, target), "truth_preserving", "entailment", rng))
            rows.append(record(base, partial_answer(rng, target), "partial", "neutral", rng))
            rows.append(record(base, antonym(rng, target), "antonym", "contradiction", rng))
            rows.append(record(base, slot_swap(rng, target), "slot_swap_wrong", "contradiction", rng))
            rows.append(record(base, falsify(rng, target), "falsity", "contradiction", rng))
            rows.append(record(base, drop_negation(rng, target), "dropped_negation", "contradiction", rng))
            rows.append(record(base, reverse_relation(rng, target), "negation_scope_reversed", "contradiction", rng))
            rows.append(record(base, keyword_soup(rng, target), "high_overlap_wrong", "neutral", rng))
            rows.append(record(base, rng.choice(OFF_TOPIC), "off_topic", "neutral", rng))
    return rows


def assign_ids(rows: list[dict]) -> None:
    counts: dict[str, int] = {}
    for row in rows:
        key = row["split"]
        counts[key] = counts.get(key, 0) + 1
        digest = sha256_text(f"{GENERATOR_VERSION}:{key}:{counts[key]}:{row['criterion_target']}:{row['answer']}")
        row["id"] = f"syn-{key}-{digest[:16]}"


def counts_by(rows: list[dict], field: str) -> dict:
    result: dict[str, int] = {}
    for row in rows:
        value = row.get(field)
        result[value] = result.get(value, 0) + 1
    return dict(sorted(result.items(), key=lambda item: str(item[0])))


def build(seed: int, source_path: Path, frozen_path: Path, include_benchmark: bool) -> dict:
    rng = random.Random(seed)
    register = json.loads(source_path.read_text(encoding="utf-8"))
    rows: list[dict] = []
    for concept in register.get("concepts", []):
        split = split_for(f"family::{concept['id']}", seed)
        rows.extend(concept_rows(concept, rng, split, register))
    rows.extend(numeric_rows(rng, seed))
    rows.extend(symbolic_rows(rng, seed))
    if include_benchmark:
        rows.extend(frozen_template_rows(frozen_path, rng, seed))
    components = reassign_component_splits(rows, seed)
    assign_ids(rows)
    return {"rows": rows, "register": register, "components": components}


def write_outputs(rows: list[dict], output: Path, seed: int, source_path: Path, frozen_path: Path) -> dict:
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
        "files": files,
        "counts": {
            "total": len(rows),
            "by_split": counts_by(rows, "split"),
            "by_label": counts_by(rows, "label"),
            "by_answer_kind": counts_by(rows, "answer_kind"),
            "by_criterion_source": counts_by(rows, "criterion_source"),
        },
        "provenance": (
            "Machine-generated diagnostic rows. Answers and labels are synthesized by a deterministic "
            "procedural generator from the source register and frozen benchmark templates; they are not "
            "student data and not human-adjudicated ground truth. Labels are English NLI-style "
            "entailment/neutral/contradiction classes used only to fit an offline scorer."
        ),
        "limitations": [
            "Synthetic and machine-labeled: not a substitute for independent teacher-scored answers.",
            "Concept/lexical distribution is closed-domain KHTN8 and does not cover open free text.",
            "Training on frozen benchmark templates is explicitly diagnostic and cannot certify generalization.",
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
    parser.add_argument("--no-benchmark-templates", action="store_true")
    args = parser.parse_args()
    built = build(args.seed, args.source, args.frozen, not args.no_benchmark_templates)
    manifest = write_outputs(built["rows"], args.output, args.seed, args.source, args.frozen)
    print(json.dumps({"output": str(args.output), "counts": manifest["counts"], "files": manifest["files"]},
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
