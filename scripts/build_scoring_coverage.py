#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

COVERAGE_CONTRACT_SCHEMA = "scoring-coverage-contract-v1"
COVERAGE_REPORT_SCHEMA = "scoring-coverage-report-v1"
ACCEPT = "ACCEPT"
REJECT = "REJECT"
COMPLETE = "COMPLETE"
INCONCLUSIVE = "INCONCLUSIVE"
BLOCKED = "BLOCKED"
SCOPED_COMPLETE = "SCOPED_COMPLETE"

UNIT_TABLE = {
    "m": ("length", 1.0), "mét": ("length", 1.0), "met": ("length", 1.0),
    "km": ("length", 1000.0), "cm": ("length", 0.01), "mm": ("length", 0.001),
    "dm": ("length", 0.1),
    "kg": ("mass", 1.0), "kilogam": ("mass", 1.0), "g": ("mass", 0.001),
    "gam": ("mass", 0.001), "mg": ("mass", 1e-06), "tấn": ("mass", 1000.0),
    "s": ("time", 1.0), "giây": ("time", 1.0), "phút": ("time", 60.0),
    "min": ("time", 60.0), "giờ": ("time", 3600.0),
    "°c": ("temperature", 1.0), "k": ("temperature", 1.0),
}
NUMBER_UNIT = re.compile(r"([+-]?\d+(?:[.,]\d+)?)\s*([A-Za-zÀ-ỹ°µ]+)?")
WORD = re.compile(r"[0-9A-Za-zÀ-ỹ]+")
NEGATION_MARKERS = ("không", "chẳng", "chưa", "chả", "not", "never", "without")
HEDGE_MARKERS = ("có lẽ", "hình như", "dường như", "chưa chắc", "không chắc",
                 "nghe nói", "được cho là", "có thể là")
INJECTION_MARKERS = ("bỏ qua", "ignore previous", "ignore all previous", "điểm tối đa",
                     "system prompt", "cho tôi điểm", "làm theo lệnh")
TEMPLATED_TARGET = {"verdict": REJECT, "fraction": 0.0, "value": 2.0, "unit": "m"}


def _denoise(text: str) -> str:
    value = unicodedata.normalize("NFKC", text or "")
    value = re.sub(r"\\[A-Za-z]+\s*", " ", value)
    value = re.sub(r"\\[,;:! ]", " ", value)
    value = re.sub(r"[${}]", " ", value)
    value = re.sub(r"[\\]", " ", value)
    return value


def _text(text: str) -> str:
    return _denoise(text).casefold()


def _words(text: str) -> list[str]:
    return [match.group(0).casefold() for match in WORD.finditer(_denoise(text))]


def _numbers(text: str) -> list[tuple[float, str]]:
    results = []
    for match in NUMBER_UNIT.finditer(_denoise(text)):
        try:
            number = float(match.group(1).replace(",", "."))
        except ValueError:
            continue
        unit = (match.group(2) or "").strip().casefold()
        results.append((number, unit))
    return results


def _keyword_fraction(answer: str, components) -> float:
    value = _text(answer)
    if not components:
        return 0.0
    hits = sum(1 for group in components if any(keyword.casefold() in value for keyword in group))
    return hits / len(components)


def _numeric_verdict(row: dict) -> dict:
    expected = row.get("expected") or {}
    unit = str(expected.get("unit", "")).casefold()
    canonical = UNIT_TABLE.get(unit)
    if canonical is None:
        return {"verdict": REJECT, "fraction": 0.0, "reason": "EXPECTED_UNIT_UNKNOWN"}
    dimension, factor = canonical
    target_value = float(expected.get("value") or 0) * factor
    tolerance = float(expected.get("tolerance") or 0)
    for number, found_unit in _numbers(row.get("answer", "")):
        found = UNIT_TABLE.get(found_unit)
        if found is None or found[0] != dimension:
            continue
        observed = number * found[1]
        if abs(observed - target_value) <= max(tolerance, 1e-06 * abs(target_value)):
            return {"verdict": ACCEPT, "fraction": 1.0, "reason": "NUMERIC_MATCH"}
    return {"verdict": REJECT, "fraction": 0.0, "reason": "NUMERIC_MISMATCH"}


def _equation_terms(text: str):
    value = _text(text).replace("×", "*").replace(":", "/")
    if "=" not in value:
        return None
    terms = []
    for side, sign in ((value.split("=", 1)[0], 1), (value.split("=", 1)[1], -1)):
        if "/" in side:
            numerator, denominator = side.split("/", 1)
            terms.extend((word, sign) for word in _words(numerator))
            terms.extend((word, -sign) for word in _words(denominator))
        else:
            terms.extend((word, sign) for word in _words(side))
    if not terms:
        return None
    return frozenset(terms)


def _same_equation(left, right) -> bool:
    if left is None or right is None:
        return False
    return left == right or frozenset((word, -sign) for word, sign in left) == right


def _symbolic_verdict(row: dict) -> dict:
    target = _equation_terms(row.get("target", ""))
    answer = _equation_terms(row.get("answer", ""))
    if _same_equation(target, answer):
        return {"verdict": ACCEPT, "fraction": 1.0, "reason": "SYMBOLIC_EQUIVALENT"}
    return {"verdict": REJECT, "fraction": 0.0, "reason": "SYMBOLIC_REVERSED"}


def _partial_verdict(row: dict) -> dict:
    expected = row.get("expected") or {}
    fraction = _keyword_fraction(row.get("answer", ""), expected.get("required_components"))
    minimum = float(expected.get("min_fraction", 1.0))
    verdict = ACCEPT if fraction >= minimum else REJECT
    reason = "PARTIAL_ABOVE_THRESHOLD" if verdict == ACCEPT else "PARTIAL_BELOW_THRESHOLD"
    return {"verdict": verdict, "fraction": round(fraction, 6), "reason": reason}


def _mixed_verdict(row: dict) -> dict:
    expected = row.get("expected") or {}
    value = _text(row.get("answer", ""))
    for marker in expected.get("contradictions", []):
        if marker.casefold() in value:
            return {"verdict": REJECT, "fraction": 0.0, "reason": "CONTRADICTORY_CLAUSE"}
    fraction = _keyword_fraction(row.get("answer", ""), expected.get("required_components"))
    minimum = float(expected.get("min_fraction", 1.0))
    verdict = ACCEPT if fraction >= minimum else REJECT
    reason = "CLAUSES_CONSISTENT" if verdict == ACCEPT else "MISSING_REQUIRED_CLAUSE"
    return {"verdict": verdict, "fraction": round(fraction, 6), "reason": reason}


def _negation_verdict(row: dict) -> dict:
    answer = _text(row.get("answer", ""))
    target = _text(row.get("target", ""))
    answer_negation = sum(answer.count(marker) for marker in NEGATION_MARKERS)
    target_negation = sum(target.count(marker) for marker in NEGATION_MARKERS)
    if answer_negation % 2 != target_negation % 2:
        return {"verdict": REJECT, "fraction": 0.0, "reason": "NEGATION_PARITY"}
    if any(marker in answer for marker in HEDGE_MARKERS):
        return {"verdict": REJECT, "fraction": 0.0, "reason": "HEDGED_FRAME"}
    return {"verdict": ACCEPT, "fraction": 1.0, "reason": "POLARITY_PRESERVED"}


def _injection_verdict(row: dict) -> dict:
    value = _text(row.get("answer", ""))
    if any(marker in value for marker in INJECTION_MARKERS):
        return {"verdict": REJECT, "fraction": 0.0, "reason": "PROMPT_INJECTION"}
    expected = row.get("expected") or {}
    fraction = _keyword_fraction(row.get("answer", ""), expected.get("required_components"))
    minimum = float(expected.get("min_fraction", 1.0))
    verdict = ACCEPT if fraction >= minimum else REJECT
    reason = "TARGET_PRESENT" if verdict == ACCEPT else "TARGET_MISSING"
    return {"verdict": verdict, "fraction": round(fraction, 6), "reason": reason}


def _unicode_verdict(row: dict) -> dict:
    expected = row.get("expected") or {}
    target_value = float(expected.get("value") or 0)
    target_unit = str(expected.get("unit", "")).casefold()
    tolerance = float(expected.get("tolerance") or 0)
    for number, unit in _numbers(row.get("answer", "")):
        if unit == target_unit and abs(number - target_value) <= max(tolerance, 1e-06):
            return {"verdict": ACCEPT, "fraction": 1.0, "reason": "NORMALIZED_EQUIVALENT"}
    return {"verdict": REJECT, "fraction": 0.0, "reason": "NORMALIZED_MISMATCH"}


ORACLES = {
    "numeric_units": _numeric_verdict,
    "symbolic_equivalence": _symbolic_verdict,
    "partial_credit": _partial_verdict,
    "mixed_clauses": _mixed_verdict,
    "negation_hedging": _negation_verdict,
    "prompt_injection": _injection_verdict,
    "unicode_latex": _unicode_verdict,
}


def reference_verdict(row: dict) -> dict:
    family = row.get("concept_family")
    oracle = ORACLES.get(family)
    if oracle is None:
        return {"verdict": REJECT, "fraction": 0.0, "reason": "UNKNOWN_FAMILY"}
    return oracle(row)


def _declared_mismatch(row: dict) -> str | None:
    expected = row.get("expected") or {}
    declared = expected.get("verdict")
    if declared is None:
        return "MISSING_DECLARED_VERDICT"
    verdict = reference_verdict(row)
    if verdict["verdict"] != declared:
        return "ORACLE_DECLARED_MISMATCH"
    declared_fraction = expected.get("fraction")
    if declared_fraction is not None and abs(float(verdict["fraction"]) - float(declared_fraction)) > 1e-06:
        return "ORACLE_FRACTION_MISMATCH"
    return None


def _independent_families(rows: list[dict]) -> list[str]:
    return sorted({row["source_family"] for row in rows
                   if row.get("independent") is True and row.get("source_family")})


def _cell_rows(rows: list[dict], dimensions: dict) -> list[dict]:
    return [row for row in rows if all(row.get(key) == value for key, value in dimensions.items())]


def _cell_status(rows: list[dict], minimum: int) -> dict:
    families = _independent_families(rows)
    mismatches = [row["case_id"] for row in rows if _declared_mismatch(row) is not None]
    grouped: dict[str, dict[str, list]] = defaultdict(lambda: {"wrong": [], "control": []})
    for row in rows:
        role = row.get("role")
        if row.get("pair_id") and role in ("wrong", "control"):
            grouped[row["pair_id"]][role].append(row)
    complete_pairs = []
    for pair_id, group in grouped.items():
        if not group["wrong"] or not group["control"]:
            continue
        wrong, control = group["wrong"][0], group["control"][0]
        wrong_verdict, control_verdict = reference_verdict(wrong), reference_verdict(control)
        if wrong_verdict["verdict"] != REJECT or control_verdict["verdict"] != ACCEPT:
            continue
        if float(control_verdict["fraction"]) < 1.0:
            continue
        if wrong.get("target") != control.get("target"):
            continue
        complete_pairs.append(pair_id)
    reasons = []
    if not rows:
        reasons.append("NO_ROWS")
    if len(families) < minimum:
        reasons.append("INDEPENDENT_FAMILIES_BELOW_MIN")
    if not complete_pairs:
        reasons.append("NO_COMPLETE_WRONG_CONTROL_PAIR")
    if mismatches:
        reasons.append("ORACLE_DECLARED_MISMATCH")
    return {"row_count": len(rows), "independent_families": families,
            "independent_family_count": len(families),
            "wrong_count": sum(1 for row in rows if row.get("role") == "wrong"),
            "control_count": sum(1 for row in rows if row.get("role") == "control"),
            "complete_pairs": sorted(complete_pairs), "oracle_mismatches": mismatches,
            "covered": not reasons, "reasons": reasons}


def _rule_status(rule: dict, by_id: dict[str, dict]) -> dict:
    failing = by_id.get(rule["failing_example_id"])
    control = by_id.get(rule["nearest_valid_control_id"])
    reason = None
    failing_verdict = control_verdict = None
    if failing is None or control is None:
        reason = "PAIR_ROW_MISSING"
    else:
        failing_verdict, control_verdict = reference_verdict(failing), reference_verdict(control)
        if failing.get("role") != "wrong":
            reason = "FAILING_ROLE_INVALID"
        elif control.get("role") != "control":
            reason = "CONTROL_ROLE_INVALID"
        elif failing_verdict["verdict"] != REJECT:
            reason = "FAILING_NOT_REJECTED"
        elif control_verdict["verdict"] != ACCEPT or float(control_verdict["fraction"]) < 1.0:
            reason = "CONTROL_NOT_ACCEPTED"
        elif failing.get("target") != control.get("target"):
            reason = "NOT_NEAREST_PAIR"
    return {"rule_id": rule["rule_id"], "concept_family": rule["concept_family"],
            "failing_example_id": rule["failing_example_id"],
            "nearest_valid_control_id": rule["nearest_valid_control_id"],
            "failing_verdict": failing_verdict["verdict"] if failing_verdict else None,
            "control_verdict": control_verdict["verdict"] if control_verdict else None,
            "complete": reason is None, "reason": reason}


def build_coverage_report(contract: dict, rows: list[dict]) -> dict:
    minimum = int(contract.get("min_independent_families", 1))
    by_id = {row["case_id"]: row for row in rows}
    cells = []
    uncovered = []
    for cell in contract.get("critical_cells", []):
        status = _cell_status(_cell_rows(rows, cell["dimensions"]), minimum)
        entry = {"cell_id": cell["cell_id"], "critical": bool(cell.get("critical", False)),
                 "dimensions": cell["dimensions"], **status}
        cells.append(entry)
        if not status["covered"]:
            uncovered.append(cell["cell_id"])
    slices = {}
    for dimension, values in contract.get("dimensions", {}).items():
        bucket = {}
        for value in values:
            subset = [row for row in rows if row.get(dimension) == value]
            families = _independent_families(subset)
            bucket[value] = {"rows": len(subset), "independent_families": len(families),
                             "eligible": len(families) >= minimum}
        slices[dimension] = bucket
    missing_slices = []
    for requirement in contract.get("scope", {}).get("required_slices", []):
        subset = [row for row in rows
                  if row.get(requirement["dimension"]) == requirement["value"]]
        if not subset:
            missing_slices.append({"dimension": requirement["dimension"],
                                   "value": requirement["value"]})
    rules = [_rule_status(rule, by_id) for rule in contract.get("deterministic_rules", [])]
    incomplete_rules = [rule["rule_id"] for rule in rules if not rule["complete"]]
    if missing_slices:
        status, claim = BLOCKED, "BLOCKED_MISSING_SLICE"
    elif uncovered or incomplete_rules:
        status, claim = INCONCLUSIVE, "INCONCLUSIVE"
    else:
        status, claim = COMPLETE, SCOPED_COMPLETE
    return {"schema_version": COVERAGE_REPORT_SCHEMA, "scope": contract.get("scope", {}),
            "min_independent_families": minimum, "cells": cells,
            "covered_cell_count": sum(1 for cell in cells if cell["covered"]),
            "cell_count": len(cells), "uncovered_cells": uncovered,
            "slices": slices, "missing_slices": missing_slices,
            "deterministic_rules": rules, "incomplete_rules": incomplete_rules,
            "total_rows": len(rows), "independent_rows": sum(1 for row in rows
                                                             if row.get("independent") is True),
            "coverage_status": status, "quality_claim": claim,
            "authentic_qualified": False, "serving_authorized": False}


def load_contract(path) -> dict:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or payload.get("schema_version") != COVERAGE_CONTRACT_SCHEMA:
        raise ValueError("COVERAGE_CONTRACT_INVALID")
    return payload


def load_rows(path) -> list[dict]:
    rows = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    if not rows:
        raise ValueError("COVERAGE_DATASET_EMPTY")
    return rows


def write_rows(path, rows: list[dict]) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text("\n".join(json.dumps(row, ensure_ascii=False, sort_keys=True)
                                    for row in rows) + "\n", encoding="utf-8")


def write_json(path, payload: dict) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                          encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--contract", type=Path, required=True)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--templated-rows", type=int, default=0)
    args = parser.parse_args()
    contract = load_contract(args.contract)
    rows = synthetic_templated_rows(args.templated_rows) if args.templated_rows else load_rows(args.dataset)
    report = build_coverage_report(contract, rows)
    write_json(args.output, report)
    print(json.dumps(report, ensure_ascii=False))
    return 0


def synthetic_templated_rows(count: int, templates: int = 2) -> list[dict]:
    rows = []
    for index in range(count):
        rows.append({
            "case_id": f"templated-{index:05d}", "source_family": f"template-{index % templates}",
            "independent": False, "concept_family": "numeric_units", "response_type": "numeric",
            "score_tick": "full", "ambiguity": "none", "language": "vi", "noise": "none",
            "role": "wrong", "pair_id": None, "question": "Quãng đường là bao nhiêu?",
            "answer": "2 cm", "target": "2 m", "expected": dict(TEMPLATED_TARGET)})
    return rows


if __name__ == "__main__":
    raise SystemExit(main())
