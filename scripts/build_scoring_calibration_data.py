#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import random
from pathlib import Path

from khtn.domain.scoring_quality import snap_fraction, target_list_components

ROOT = Path(__file__).resolve().parents[1]
GENERATOR_VERSION = "scoring-ordinal-v1"
ORIGIN = "SYNTHETIC_MACHINE_VERIFICATION"
DEFAULT_SOURCE = ROOT / "ml/source_register_v1.json"
DEFAULT_OUTPUT = ROOT / ".local/scoring-data" / GENERATOR_VERSION
DEFAULT_SEED = 20260912
ALLOWED_SETS = ([0, 25, 50, 75, 100], [0, 33, 66, 100], [0, 20, 40, 60, 80, 100])
SCALED_2X = [0, 50, 100, 150, 200]
PREAMBLES = ("", "Theo kiến thức đã học, ", "Có thể nêu rằng ", "Đáp án: ")


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def components_of(target: str) -> list[str]:
    parts = target_list_components(target)
    if not parts:
        return []
    return [part.strip(" ,;.") for part in parts if part.strip(" ,;.")]


def build_rows(seed: int, source_path: Path) -> list[dict]:
    rng = random.Random(seed)
    register = json.loads(source_path.read_text(encoding="utf-8"))
    rows: list[dict] = []
    index = 0
    for concept in register.get("concepts", []):
        for field in ("anchor", "description", "method"):
            target = (concept.get(field) or "").strip()
            components = components_of(target)
            if len(components) < 2 or len(components) > 6:
                continue
            allowed = ALLOWED_SETS[index % len(ALLOWED_SETS)]
            index += 1
            total = len(components)
            for covered in range(1, total + 1):
                fraction = covered / total
                preamble = rng.choice(PREAMBLES)
                answer = preamble + ", ".join(components[:covered]) + "."
                rows.append(row(concept, target, answer, 1.0, allowed, fraction, covered, total, "verbatim"))
            if total >= 3:
                fragment = components[-1].split()[-1]
                answer = ", ".join(components[:total - 1]) + " và " + fragment + "."
                fraction = (total - 1) / total
                rows.append(row(concept, target, answer, 1.0, allowed, fraction, total - 1, total,
                                "short_fragment"))
            for covered in range(2, total + 1):
                words = components[covered - 1].split()
                if len(words) < 2:
                    continue
                partial = " ".join(words[:-1])
                answer = ", ".join(components[:covered - 1] + [partial]) + "."
                rows.append(row(concept, target, answer, 1.0, allowed, (covered - 1) / total,
                                covered - 1, total, "partial_component"))
            for covered in range(2, total + 1):
                words = components[covered - 1].split()
                if len(words) < 2:
                    continue
                partial = " ".join(words[:-1])
                answer = ", ".join(components[:covered - 1] + [partial]) + "."
                rows.append(row(concept, target, answer, 2.0, SCALED_2X, (covered - 1) / total,
                                covered - 1, total, "partial_component_2x"))
            for covered in range(1, total + 1):
                fraction = covered / total
                answer = ", ".join(components[:covered]) + "."
                rows.append(row(concept, target, answer, 2.0, SCALED_2X, fraction, covered, total,
                                "scaled_2x"))
    for position, item in enumerate(rows):
        key = f"{GENERATOR_VERSION}:{position}:{item['criterion_target']}"
        item["id"] = f"ord-{sha256_text(key)[:16]}"
    return rows


def row(concept, target, answer, max_points, allowed, fraction, covered, total, kind):
    ticks = snap_fraction(fraction, max_points, allowed)
    return {
        "id": "",
        "concept_id": concept.get("id"),
        "domain": concept.get("domain"),
        "criterion_target": target,
        "answer": answer,
        "max_points": max_points,
        "allowed_tick_values": allowed,
        "evaluator_kind": "EXACT_MATCH",
        "answer_kind": kind,
        "components_total": total,
        "components_covered": covered,
        "criterion_fraction": round(fraction, 4),
        "true_ticks": int(round(ticks * 100)),
        "origin": ORIGIN,
        "diagnostic_only": True,
        "authentic": False,
    }


def write_outputs(rows: list[dict], output: Path, seed: int, source_path: Path) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    rows.sort(key=lambda item: item["id"])
    payload = "".join(json.dumps(item, ensure_ascii=False, sort_keys=True) + "\n" for item in rows)
    path = output / "dev.jsonl"
    path.write_text(payload, encoding="utf-8")
    manifest = {
        "schema_version": "scoring-ordinal-data-v1",
        "generator_version": GENERATOR_VERSION,
        "seed": seed,
        "origin": ORIGIN,
        "diagnostic_only": True,
        "authentic": False,
        "rights_status": "AUTHORIZED",
        "allowed_purposes": ["evaluation", "training", "regression"],
        "production_dispatch": "DEFAULT_OFF",
        "source_register_sha256": sha256_text(source_path.read_text(encoding="utf-8")),
        "files": {"dev": {"path": str(path), "rows": len(rows), "sha256": sha256_text(payload)}},
        "counts": {
            "total": len(rows),
            "by_answer_kind": counts(rows, "answer_kind"),
            "by_domain": counts(rows, "domain"),
            "by_max_points": counts(rows, "max_points"),
        },
        "provenance": (
            "Synthetic partial-credit diagnostic rows generated deterministically from the source register. "
            "Answers cover an author-chosen number of target components; the true tick is the allowed-tick "
            "snap of covered/total. Not student data and not human-adjudicated."
        ),
        "limitations": [
            "Closed-domain KHTN8 component lists; does not cover open free text.",
            "Used only to fit an offline ordinal calibration; cannot certify real grader equivalence.",
        ],
    }
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                                          encoding="utf-8")
    return manifest


def counts(rows: list[dict], field: str) -> dict:
    result: dict[str, int] = {}
    for item in rows:
        key = str(item.get(field))
        result[key] = result.get(key, 0) + 1
    return dict(sorted(result.items()))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    rows = build_rows(args.seed, args.source)
    manifest = write_outputs(rows, args.output, args.seed, args.source)
    print(json.dumps({"output": str(args.output), "counts": manifest["counts"], "files": manifest["files"]},
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
