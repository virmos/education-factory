#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GENERATOR_VERSION = "scoring-synth-v6"
ORIGIN = "SYNTHETIC_MACHINE_VERIFICATION"
LABEL_SOURCE = "MACHINE_VERIFICATION_V1"
DEFAULT_SEED = 20260912
DEFAULT_SOURCE = ROOT / "ml/source_register_v1.json"
DEFAULT_V5 = ROOT / ".local/scoring-data/scoring-synth-v5"
DEFAULT_OUTPUT = ROOT / ".local/scoring-data" / GENERATOR_VERSION
SPLITS = ("train", "dev", "test")
SPLIT_WEIGHTS = {"train": 0.70, "dev": 0.15, "test": 0.15}
ALLOWED_PURPOSES = ["training", "evaluation", "regression"]


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_source_rows(root: Path) -> list[dict]:
    rows: list[dict] = []
    for name in SPLITS:
        path = root / (name + ".jsonl")
        if not path.is_file():
            raise SystemExit(f"missing source split {path}")
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                row["split"] = name
                rows.append(row)
    return rows


def normalize_text(value):
    import sys
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from ml.data_custody import _normalized_identity
    return _normalized_identity(value)


def family_key(row: dict) -> str:
    concept = row.get("concept_id")
    if isinstance(concept, str) and concept.strip():
        return "family::" + concept
    target = row.get("criterion_target")
    if isinstance(target, str) and target.strip():
        return "target::" + target
    return "row::" + json.dumps(row, sort_keys=True, ensure_ascii=False)


def pair_key(row: dict) -> tuple:
    return (row.get("answer"), row.get("criterion_target"))


def component_keys(row: dict) -> list[str]:
    keys = [family_key(row)]
    target = row.get("criterion_target")
    if isinstance(target, str) and target.strip():
        keys.append("target::" + target)
        keys.append("normalized-target::" + normalize_text(target))
    answer = row.get("answer")
    keys.append("pair::" + json.dumps([answer, target], sort_keys=True, ensure_ascii=False))
    keys.append("normalized-pair::" + json.dumps([normalize_text(answer), normalize_text(target)],
                                                 sort_keys=True, ensure_ascii=False))
    for field in ("rubric_family", "source_template_family", "question_family"):
        value = row.get(field)
        if isinstance(value, str) and value.strip():
            keys.append(field + "::" + value)
    return keys


class UnionFind:
    def __init__(self, size: int):
        self._parent = list(range(size))

    def find(self, item: int) -> int:
        parent = self._parent
        while parent[item] != item:
            parent[item] = parent[parent[item]]
            item = parent[item]
        return item

    def union(self, left: int, right: int) -> None:
        root_left, root_right = self.find(left), self.find(right)
        if root_left != root_right:
            self._parent[max(root_left, root_right)] = min(root_left, root_right)


def components(rows: list[dict]) -> tuple[UnionFind, dict]:
    union = UnionFind(len(rows))
    seen: dict[str, int] = {}
    for index, row in enumerate(rows):
        for key in component_keys(row):
            if key in seen:
                union.union(seen[key], index)
            else:
                seen[key] = index
    grouped: dict[int, list[int]] = {}
    for index in range(len(rows)):
        grouped.setdefault(union.find(index), []).append(index)
    return union, grouped


def balance(grouped: dict, total: int) -> dict:
    targets = {name: total * weight for name, weight in SPLIT_WEIGHTS.items()}
    fill = {name: 0 for name in SPLITS}
    assignment: dict[int, str] = {}
    order = sorted(grouped.items(), key=lambda item: (-len(item[1]), min(item[1])))
    for root, members in order:
        name = min(SPLITS, key=lambda split: ((fill[split] + len(members)) / targets[split],
                                              SPLITS.index(split)))
        assignment[root] = name
        fill[name] += len(members)
    return assignment


def row_signature(row: dict) -> str:
    payload = {key: value for key, value in row.items() if key not in ("id", "split")}
    return json.dumps(payload, sort_keys=True, ensure_ascii=False)


def assign_ids(rows: list[dict]) -> None:
    counts = {name: 0 for name in SPLITS}
    for row in sorted(rows, key=lambda item: (item["split"], row_signature(item))):
        name = row["split"]
        counts[name] += 1
        digest = sha256_text(f"{GENERATOR_VERSION}:{name}:{counts[name]}:"
                             f"{row['criterion_target']}:{row['answer']}")
        row["id"] = f"syn-{name}-{digest[:16]}"


def dedupe(rows: list[dict]) -> list[dict]:
    kept: dict[tuple, dict] = {}
    signatures: dict[tuple, str] = {}
    for row in rows:
        pair = pair_key(row)
        signature = row_signature(row)
        if pair not in kept or signature < signatures[pair]:
            kept[pair] = row
            signatures[pair] = signature
    return sorted(kept.values(), key=lambda row: (row["split"], signatures[pair_key(row)]))


def counts_by(rows: list[dict], field: str) -> dict:
    result: dict[str, int] = {}
    for row in rows:
        value = row.get(field)
        result[value] = result.get(value, 0) + 1
    return dict(sorted(result.items(), key=lambda item: str(item[0])))


def explicit_pairs(rows: list[dict]) -> dict:
    groups: dict[tuple, set] = {}
    for row in rows:
        groups.setdefault(pair_key(row), set()).add(row["split"])
    return groups


def write_outputs(rows: list[dict], output: Path, source_root: Path, source_manifest: dict,
                  family_count: int, component_count: int) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    assign_ids(rows)
    splits: dict[str, list[dict]] = {name: [] for name in SPLITS}
    for row in rows:
        splits[row["split"]].append(row)
    files = {}
    for name, items in splits.items():
        items.sort(key=lambda item: item["id"])
        payload = "".join(json.dumps(item, ensure_ascii=False, sort_keys=True) + "\n" for item in items)
        path = output / f"{name}.jsonl"
        path.write_text(payload, encoding="utf-8")
        files[name] = {"path": str(path), "rows": len(items), "sha256": sha256_text(payload)}
    cross_split = sum(1 for names in explicit_pairs(rows).values() if len(names) > 1)
    manifest = {
        "schema_version": "scoring-training-data-v1",
        "generator_version": GENERATOR_VERSION,
        "seed": DEFAULT_SEED,
        "origin": ORIGIN,
        "label_source": LABEL_SOURCE,
        "diagnostic_only": True,
        "authentic": False,
        "rights_status": "AUTHORIZED",
        "allowed_purposes": list(ALLOWED_PURPOSES),
        "production_dispatch": "DEFAULT_OFF",
        "source_register_sha256": sha256_file(DEFAULT_SOURCE),
        "frozen_template_sha256": source_manifest.get("frozen_template_sha256"),
        "split_method": (
            "canonical family/component split before augmentation: rows are unioned by concept_id family "
            "and by exact (answer, criterion_target) pair, each component is assigned exactly one split by "
            "greedy size balance and duplicate rows are removed"),
        "canonical_families": family_count,
        "components": component_count,
        "derivation": {
            "method": "deterministic re-split and dedupe of an existing synthetic corpus; no model inference and no new translation",
            "source_dataset": source_root.name,
            "source_files": {name: {"rows": source_manifest["files"][name]["rows"],
                                    "sha256": source_manifest["files"][name]["sha256"]}
                             for name in SPLITS},
            "reason": ("the Helsinki back-translation models cannot be rerun offline, so v6 reuses the "
                       "existing v5 rows and fixes split assignment at canonical family level"),
            "cross_split_exact_pairs": cross_split,
        },
        "files": files,
        "counts": {
            "total": len(rows),
            "by_split": counts_by(rows, "split"),
            "by_label": counts_by(rows, "label"),
            "by_answer_kind": counts_by(rows, "answer_kind"),
            "by_criterion_source": counts_by(rows, "criterion_source"),
        },
        "provenance": (
            "Machine-generated diagnostic rows derived by re-splitting the synthetic v5 corpus at canonical "
            "family/component level and removing duplicates. Not student data and not human-adjudicated "
            "ground truth."
        ),
        "limitations": [
            "Synthetic and machine-labeled: not a substitute for independent teacher-scored answers.",
            "Derived without rerunning the pinned back-translation models; rows are inherited from v5.",
            "Concept/lexical distribution is closed-domain KHTN8 and does not cover open free text.",
        ],
    }
    (output / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest


def build(source_root: Path, output: Path) -> dict:
    source_manifest = json.loads((source_root / "manifest.json").read_text(encoding="utf-8"))
    rows = read_source_rows(source_root)
    union, grouped = components(rows)
    assignment = balance(grouped, len(rows))
    for index, row in enumerate(rows):
        row["split"] = assignment[union.find(index)]
    rows = dedupe(rows)
    families = {family_key(row) for row in rows}
    return write_outputs(rows, output, source_root, source_manifest, len(families), len(grouped))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", type=Path, default=DEFAULT_V5)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    manifest = build(args.source_root, args.output)
    print(json.dumps({"output": str(args.output), "counts": manifest["counts"],
                      "components": manifest["components"], "files": manifest["files"],
                      "cross_split_exact_pairs": manifest["derivation"]["cross_split_exact_pairs"]},
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
