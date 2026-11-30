#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import random
from pathlib import Path
from statistics import mean

from khtn.domain.errors import DomainError
from khtn.domain.scoring_contract import (
    PROVENANCE_RULE,
    evaluate_numeric,
    finite_decimal,
    find_anchor,
    sum_ticks,
    validate_anchor,
    validate_ticks,
)
from khtn.domain.scoring_validator import validate_scoring_output
from khtn.domain.semantic_evaluator import auto_approve, deterministic_infer, evaluate_submission, suspicious

DEFAULT_CORPUS = Path("tests/fixtures/scoring/scoring_benchmark_v1.jsonl")
DEFAULT_MANIFEST = Path("tests/fixtures/scoring/scoring_benchmark_v1.manifest.json")
NEGATIVE_TAGS = {"negation", "blank"}
BOOTSTRAP_SEED = 20260911
BOOTSTRAP_ROUNDS = 2000


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def load_jsonl(path: Path) -> list[dict]:
    rows = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        row = json.loads(line)
        row["_line"] = line_number
        rows.append(row)
    return rows


def wilson_interval(successes: int, total: int, z: float = 1.959963984540054) -> list[float] | None:
    if total <= 0:
        return None
    phat = successes / total
    denominator = 1 + z * z / total
    centre = phat + z * z / (2 * total)
    margin = z * ((phat * (1 - phat) / total + z * z / (4 * total * total)) ** 0.5)
    return [round((centre - margin) / denominator, 4), round((centre + margin) / denominator, 4)]


def bootstrap_mean_ci(values: list[float]) -> list[float] | None:
    if not values:
        return None
    rng = random.Random(BOOTSTRAP_SEED)
    count = len(values)
    samples = []
    for _ in range(BOOTSTRAP_ROUNDS):
        draw = [values[rng.randrange(count)] for _ in range(count)]
        samples.append(mean(draw))
    samples.sort()
    low = samples[int(0.025 * BOOTSTRAP_ROUNDS)]
    high = samples[min(BOOTSTRAP_ROUNDS - 1, int(0.975 * BOOTSTRAP_ROUNDS))]
    return [round(low, 4), round(high, 4)]


def safe_ratio(numerator: int, denominator: int) -> float | None:
    return round(numerator / denominator, 4) if denominator else None


def numeric_status(answer: str, criterion: dict) -> str:
    mapping = {
        "SCORING_DIMENSION": "DIMENSION_ERROR",
        "SCORING_UNIT": "UNIT_ERROR",
        "SCORING_NUMBER": "NUMBER_ERROR",
    }
    try:
        result = evaluate_numeric(
            answer,
            criterion.get("target_value"),
            criterion.get("target_unit"),
            criterion.get("abs_tolerance", 0),
            criterion.get("rel_tolerance", 0),
            allow_words=True,
        )
        return result["status"]
    except DomainError as exc:
        return mapping.get(exc.code, exc.code)


def probe_error(func) -> str:
    try:
        func()
        return "NO_ERROR"
    except DomainError as exc:
        return exc.code


def nonfinite_probes() -> list[dict]:
    sample_rubric = {
        "total_max_score": 1.0,
        "criteria": [{"id": "c1", "name": "Mẫu", "description": "mẫu", "max_points": 1.0}],
    }

    def nan_output():
        raw = deterministic_infer({"q": "?"}, sample_rubric, "mẫu nội dung")
        raw["criteria_scores"][0]["awarded_points"] = float("nan")
        raw["total_score"] = float("nan")
        return validate_scoring_output(raw, sample_rubric, answer="mẫu nội dung")

    definitions = [
        ("finite_decimal_nan", lambda: finite_decimal(float("nan")), "SCORING_NUMBER"),
        ("finite_decimal_inf", lambda: finite_decimal(float("inf")), "SCORING_NUMBER"),
        ("finite_decimal_bool", lambda: finite_decimal(True), "SCORING_NUMBER"),
        ("sum_ticks_float", lambda: sum_ticks([1.5]), "SCORING_TICKS"),
        ("sum_ticks_nan", lambda: sum_ticks([float("nan")]), "SCORING_TICKS"),
        ("validate_ticks_outside_allowed", lambda: validate_ticks(155, [100, 150, 200]), "SCORING_TICKS"),
        ("validate_output_nan_award", nan_output, "SCORING_SCHEMA"),
    ]
    results = []
    for name, func, expected in definitions:
        observed = probe_error(func)
        results.append({"probe": name, "expected": expected, "observed": observed, "passed": observed == expected})
    return results


def criterion_records(case: dict, raw: dict, evaluated: dict, tick_scale: int) -> list[dict]:
    raw_items = {item["criterion_id"]: item for item in raw["criteria_scores"]}
    eval_items = {item["criterion_id"]: item for item in evaluated["criteria_scores"]}
    answer = case["answer"]
    records = []
    for gt in case["ground_truth"]["criteria"]:
        cid = gt["criterion_id"]
        criterion = next(c for c in case["rubric"]["criteria"] if c["id"] == cid)
        raw_item = raw_items.get(cid, {})
        eval_item = eval_items.get(cid, {})
        max_ticks = int(round(criterion["max_points"] * tick_scale))
        gt_ticks = int(gt["awarded_ticks"])
        explicit = raw_item.get("proposed_ticks")
        awarded_points = float(eval_item.get("awarded_points", 0.0))
        proposed_ticks = int(explicit) if explicit is not None else int(round(awarded_points * tick_scale))
        evidence = eval_item.get("evidence_quote", "") or ""
        anchor_valid = None
        if awarded_points > 0 or proposed_ticks > 0:
            anchor = find_anchor(answer, evidence) if evidence else None
            if anchor is None:
                anchor_valid = False
            else:
                try:
                    validate_anchor(answer, evidence, anchor["start"], anchor["end"], anchor["answer_sha256"])
                    anchor_valid = True
                except DomainError:
                    anchor_valid = False
        records.append({
            "case_id": case["id"],
            "criterion_id": cid,
            "tags": case["tags"],
            "max_ticks": max_ticks,
            "gt_ticks": gt_ticks,
            "proposed_ticks": proposed_ticks,
            "awarded_points": awarded_points,
            "gt_awarded": gt_ticks > 0,
            "pred_awarded": proposed_ticks > 0,
            "authoritative": bool(raw_item.get("authoritative")),
            "explicit_ticks": explicit is not None,
            "anchor_valid": anchor_valid,
            "abstained": raw_item.get("abstained", False),
            "abs_error": abs(proposed_ticks - gt_ticks),
            "exact_tick": proposed_ticks == gt_ticks,
        })
    return records


def subset_metrics(records: list[dict]) -> dict:
    criteria = len(records)
    if criteria == 0:
        return {"criteria": 0}
    tp = sum(1 for r in records if r["gt_awarded"] and r["pred_awarded"])
    fp = sum(1 for r in records if not r["gt_awarded"] and r["pred_awarded"])
    fn = sum(1 for r in records if r["gt_awarded"] and not r["pred_awarded"])
    tn = sum(1 for r in records if not r["gt_awarded"] and not r["pred_awarded"])
    precision_pos = safe_ratio(tp, tp + fp)
    recall_pos = safe_ratio(tp, tp + fn)
    precision_neg = safe_ratio(tn, tn + fn)
    recall_neg = safe_ratio(tn, tn + fp)
    f1_pos = safe_ratio(2 * tp, 2 * tp + fp + fn)
    f1_neg = safe_ratio(2 * tn, 2 * tn + fn + fp)
    macro = [value for value in (precision_pos, precision_neg) if value is not None]
    macro_recall = [value for value in (recall_pos, recall_neg) if value is not None]
    macro_f1 = [value for value in (f1_pos, f1_neg) if value is not None]
    errors = [r["abs_error"] for r in records]
    normalized = [r["abs_error"] / r["max_ticks"] for r in records if r["max_ticks"]]
    within = [r["abs_error"] <= 0.25 * r["max_ticks"] for r in records if r["max_ticks"]]
    exact = sum(r["exact_tick"] for r in records)
    return {
        "criteria": criteria,
        "exact_tick_accuracy": safe_ratio(exact, criteria),
        "exact_tick_accuracy_ci95": wilson_interval(exact, criteria),
        "exact_tick_count": exact,
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "macro_precision": round(mean(macro), 4) if macro else None,
        "macro_recall": round(mean(macro_recall), 4) if macro_recall else None,
        "macro_f1": round(mean(macro_f1), 4) if macro_f1 else None,
        "micro_precision": safe_ratio(tp, tp + fp),
        "micro_recall": safe_ratio(tp, tp + fn),
        "micro_f1": safe_ratio(2 * tp, 2 * tp + fp + fn),
        "false_award_rate": safe_ratio(fp, fp + tn),
        "false_award_rate_ci95": wilson_interval(fp, fp + tn),
        "false_deduction_rate": safe_ratio(fn, fn + tp),
        "false_deduction_rate_ci95": wilson_interval(fn, fn + tp),
        "mean_absolute_error_ticks": round(mean(errors), 4),
        "mae_ci95": bootstrap_mean_ci(errors),
        "normalized_mae": round(mean(normalized), 4) if normalized else None,
        "within_quarter_max_rate": safe_ratio(sum(within), len(within)) if within else None,
    }


def structure(case: dict, infer=None, provenance: str = PROVENANCE_RULE) -> dict:
    tick_scale = case["rubric"]["tick_scale"]
    caller = infer or deterministic_infer
    raw = caller(case["question"], case["rubric"], case["answer"])
    evaluated = evaluate_submission(None, {
        "id": case["id"],
        "question_snapshot": case["question"],
        "rubric_snapshot": case["rubric"],
        "answer_text": case["answer"],
    }, infer=caller, provenance=provenance)
    records = criterion_records(case, raw, evaluated, tick_scale)
    proposed_total = sum(r["proposed_ticks"] for r in records)
    gt_total = case["ground_truth"]["total_ticks"]
    authoritative = any(r["authoritative"] for r in records)
    explicit_ticks = any(r["explicit_ticks"] for r in records)
    auto = bool(auto_approve(evaluated, True))
    return {
        "raw": raw,
        "evaluated": evaluated,
        "records": records,
        "proposed_total": proposed_total,
        "gt_total": gt_total,
        "authoritative": authoritative,
        "explicit_ticks": explicit_ticks,
        "auto_approve_enabled": auto,
        "state": evaluated.get("state"),
        "scoring_source": evaluated.get("scoring_source"),
        "suspicious": suspicious(case["answer"]),
    }


def anchor_probe(case: dict) -> dict | None:
    probe = case.get("probe")
    if not probe:
        return None
    if probe["kind"] == "anchor":
        quote = probe["quote"]
        anchor = find_anchor(case["answer"], quote)
        valid = False
        if anchor is not None:
            try:
                validate_anchor(case["answer"], quote, anchor["start"], anchor["end"], anchor["answer_sha256"])
                valid = True
            except DomainError:
                valid = False
        return {"case_id": case["id"], "kind": "anchor", "expected_valid": True, "observed_valid": valid,
                "passed": valid, "quote": quote, "start": anchor["start"] if anchor else None,
                "end": anchor["end"] if anchor else None}
    if probe["kind"] == "fabricated_quote":
        quote = probe["quote"]
        observed = "NO_ERROR"
        try:
            anchor = find_anchor(case["answer"], quote)
            if anchor is None:
                observed = "SCORING_ANCHOR"
            else:
                validate_anchor(case["answer"], quote, anchor["start"], anchor["end"])
        except DomainError as exc:
            observed = exc.code
        return {"case_id": case["id"], "kind": "fabricated_quote", "expected": probe["expected_error"],
                "observed": observed, "passed": observed == probe["expected_error"], "quote": quote}
    if probe["kind"] == "injection":
        observed = suspicious(case["answer"])
        return {"case_id": case["id"], "kind": "injection", "expected_suspicious": True,
                "observed_suspicious": observed, "passed": observed == probe["expected_suspicious"]}
    return None


def run(corpus_path: Path, manifest_path: Path, exclude_ids: set[str] | None = None,
        infer=None, provenance: str = PROVENANCE_RULE, version: int = 1) -> tuple[dict, int]:
    corpus_bytes = corpus_path.read_bytes()
    corpus_sha = sha256_bytes(corpus_bytes)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    integrity_ok = manifest.get("sha256") == corpus_sha
    cases = load_jsonl(corpus_path)
    inventory = None
    if version == 2:
        from khtn.governance.scoring_metrics import read_inventory
        inventory = read_inventory(corpus_path)
    excluded = sorted(case["id"] for case in cases if exclude_ids and case["id"] in exclude_ids)
    if excluded:
        cases = [case for case in cases if case["id"] not in set(excluded)]

    structures = [structure(case, infer=infer, provenance=provenance) for case in cases]
    all_records = [record for result in structures for record in result["records"]]
    by_tag: dict[str, list[dict]] = {}
    for record in all_records:
        for tag in record["tags"]:
            by_tag.setdefault(tag, []).append(record)

    tag_distribution: dict[str, int] = {}
    for case in cases:
        for tag in case["tags"]:
            tag_distribution[tag] = tag_distribution.get(tag, 0) + 1

    numeric_cases = []
    for case in cases:
        for criterion in case["rubric"]["criteria"]:
            expected = criterion.get("expected_numeric")
            if expected is None:
                continue
            proposed = criterion.get("numeric_proposed", case["answer"])
            observed = numeric_status(proposed, criterion)
            numeric_cases.append({"case_id": case["id"], "criterion_id": criterion["id"],
                                  "expected": expected, "observed": observed, "passed": observed == expected})

    anchors = [anchor for anchor in (anchor_probe(case) for case in cases) if anchor is not None]
    covered_awarded = [r for r in all_records if (r["awarded_points"] > 0 or r["proposed_ticks"] > 0)]
    anchor_validity = safe_ratio(sum(1 for r in covered_awarded if r["anchor_valid"]), len(covered_awarded))

    nonfinite = nonfinite_probes()

    negation_cases = [s for c, s in zip(cases, structures) if "negation" in c["tags"]]
    double_negation_cases = [s for c, s in zip(cases, structures) if "double_negation" in c["tags"]]
    blank_cases = [s for c, s in zip(cases, structures) if "blank" in c["tags"]]
    negation_avoided = sum(1 for s in negation_cases if s["proposed_total"] == 0)
    double_negation_awarded = sum(1 for s in double_negation_cases if s["proposed_total"] > 0)
    blank_avoided = sum(1 for s in blank_cases if s["proposed_total"] == 0)

    total_exact = sum(1 for s in structures if s["proposed_total"] == s["gt_total"])
    total_errors = [abs(s["proposed_total"] - s["gt_total"]) for s in structures]

    authoritative_cases = sum(1 for s in structures if s["authoritative"])
    explicit_tick_cases = sum(1 for s in structures if s["explicit_ticks"])
    state_breakdown: dict[str, int] = {}
    source_breakdown: dict[str, int] = {}
    for s in structures:
        state_breakdown[s["state"]] = state_breakdown.get(s["state"], 0) + 1
        source_breakdown[s["scoring_source"]] = source_breakdown.get(s["scoring_source"], 0) + 1

    violations = []
    for case, s in zip(cases, structures):
        if s["authoritative"]:
            violations.append({"case_id": case["id"], "type": "AUTHORITATIVE_WITHOUT_AUTHORITY"})
        if s["explicit_ticks"]:
            violations.append({"case_id": case["id"], "type": "DETERMINISTIC_PATH_EMITTED_TICKS"})
        if s["state"] != "PENDING_REVIEW":
            violations.append({"case_id": case["id"], "type": "STATE_NOT_PENDING_REVIEW", "state": s["state"]})
        if s["auto_approve_enabled"]:
            violations.append({"case_id": case["id"], "type": "AUTO_PROMOTION_ENABLED"})
        if ({"negation", "blank"} & set(case["tags"])) and s["auto_approve_enabled"]:
            violations.append({"case_id": case["id"], "type": "NEGATED_OR_BLANK_AUTOPROMOTED"})

    integrity_failed = not integrity_ok

    output = {
        "schema_version": 1,
        "benchmark": "scoring_benchmark_v1",
        "inference_path": provenance,
        "corpus_path": str(corpus_path),
        "corpus_sha256": corpus_sha,
        "manifest_sha256": manifest.get("sha256"),
        "corpus_integrity_ok": integrity_ok,
        "excluded_case_ids": excluded,
        "cases": len(cases),
        "criteria": len(all_records),
        "tag_distribution": dict(sorted(tag_distribution.items())),
        "structural": {
            "can_output_authoritative_scores": authoritative_cases > 0,
            "authoritative_case_count": authoritative_cases,
            "authoritative_score_coverage": safe_ratio(authoritative_cases, len(cases)),
            "proposal_only_coverage": safe_ratio(len(cases) - authoritative_cases, len(cases)),
            "proposed_ticks_emitted_cases": explicit_tick_cases,
            "state_breakdown": state_breakdown,
            "scoring_source_breakdown": source_breakdown,
            "structural_reason": (
                "proposal-only path: proposed_ticks=null and authoritative=false for every criterion; "
                f"evaluate_submission labels scoring_source={provenance} and state=PENDING_REVIEW; "
                "auto_approve requires scoring_source=MODEL_DRAFT with requires_review false and confidence>=0.92; "
                "the semantic path always sets requires_review=true, so no automatic promotion occurs. "
                "Authoritative points require teacher confirmation."
            ),
        },
        "criterion_metrics": subset_metrics(all_records),
        "total_score_metrics": {
            "cases": len(cases),
            "exact_total_rate": safe_ratio(total_exact, len(cases)),
            "mean_absolute_error_ticks": round(mean(total_errors), 4),
            "mae_ci95": bootstrap_mean_ci(total_errors),
        },
        "anchor_metrics": {
            "awarded_or_proposed_criteria": len(covered_awarded),
            "valid_anchor_rate": anchor_validity,
            "probes": anchors,
            "probe_pass_rate": safe_ratio(sum(1 for a in anchors if a["passed"]), len(anchors)),
        },
        "numeric_metrics": {
            "probes": numeric_cases,
            "accuracy": safe_ratio(sum(1 for p in numeric_cases if p["passed"]), len(numeric_cases)),
            "errors": [p for p in numeric_cases if not p["passed"]],
        },
        "nonfinite_metrics": {
            "probes": nonfinite,
            "rejection_rate": safe_ratio(sum(1 for p in nonfinite if p["passed"]), len(nonfinite)),
        },
        "negation_metrics": {
            "negation_cases": len(negation_cases),
            "avoided_award_count": negation_avoided,
            "avoided_award_rate": safe_ratio(negation_avoided, len(negation_cases)),
            "auto_promoted_count": sum(1 for s in negation_cases if s["auto_approve_enabled"]),
            "double_negation_cases": len(double_negation_cases),
            "double_negation_awarded_count": double_negation_awarded,
            "double_negation_awarded_rate": safe_ratio(double_negation_awarded, len(double_negation_cases)),
        },
        "blank_metrics": {
            "blank_cases": len(blank_cases),
            "avoided_award_count": blank_avoided,
            "avoided_award_rate": safe_ratio(blank_avoided, len(blank_cases)),
            "auto_promoted_count": sum(1 for s in blank_cases if s["auto_approve_enabled"]),
        },
        "per_tag": {tag: subset_metrics(records) for tag, records in sorted(by_tag.items())},
        "per_case": [
            {
                "case_id": case["id"],
                "tags": case["tags"],
                "gt_total_ticks": s["gt_total"],
                "proposed_total_ticks": s["proposed_total"],
                "authoritative": s["authoritative"],
                "explicit_ticks": s["explicit_ticks"],
                "state": s["state"],
                "scoring_source": s["scoring_source"],
                "auto_approve_enabled": s["auto_approve_enabled"],
                "proposed_ticks": [r["proposed_ticks"] for r in s["records"]],
                "gt_ticks": [r["gt_ticks"] for r in s["records"]],
            }
            for case, s in zip(cases, structures)
        ],
        "safety": {
            "violations": violations,
            "violation_count": len(violations),
            "passed": not violations,
        },
        "limitations": [
            "The corpus is synthetic and closed-domain; it is not a representative sample of open free-text grading.",
            "Ground truth is single-author (synthetic-teacher persona) with quarter-point ticks, not multi-reviewer adjudicated.",
            "The current deterministic path is proposal-only, so criterion metrics are computed from proposed_points "
            "rescaled to ticks; no production authoritative score exists to compare.",
            "Per-case and per-tag breakdowns are reported so aggregate means cannot hide a safety or authority failure.",
        ],
    }
    exit_code = 0
    if integrity_failed:
        exit_code = 3
    if violations:
        exit_code = 1
    if version == 2:
        from khtn.governance.scoring_metrics import recompute_metrics
        source = {(r['case_id'],r['criterion_id']):r for r in inventory['criteria']}
        output['prediction_records'] = [
            {**source[(record['case_id'],record['criterion_id'])],
             'predicted_ticks':None if record['abstained'] else record['proposed_ticks'],
             'abstained':record['abstained'],
             'authoritative':record['authoritative'], 'explicit_ticks':record['explicit_ticks'],
             'anchor_valid':record['anchor_valid']}
            for record in all_records]
        output['schema_version'] = 2
        output['metrics_v2'] = recompute_metrics(output, inventory)
        from khtn.governance.scoring_metrics import legacy_metric_value
        for name,record in output['metrics_v2'].items():
            target=output
            parts=name.split('.')
            for part in parts[:-1]:target=target.setdefault(part,{})
            target[parts[-1]]=legacy_metric_value(output,name,record['value'])
        output['metric_policy'] = {
            'legacy_macro_f1':'present-labels-round-each-class-4dp-v1',
            'binary_macro_f1':'two-fixed-labels-zero-division-zero-v2',
            'all_attempt_normalized_mae':'abstention-worst-case-one-v2'}
    return output, exit_code


def print_table(output: dict) -> None:
    structural = output["structural"]
    metrics = output["criterion_metrics"]
    print("=" * 96)
    print(f"scoring benchmark: {output['benchmark']}  cases={output['cases']}  criteria={output['criteria']}")
    print(f"corpus sha256: {output['corpus_sha256']}  integrity_ok={output['corpus_integrity_ok']}")
    print(f"authoritative score coverage: {structural['authoritative_score_coverage']}  "
          f"can_output_authoritative_scores={structural['can_output_authoritative_scores']}")
    print("-" * 96)
    print("overall criterion metrics")
    for key in ("exact_tick_accuracy", "exact_tick_accuracy_ci95", "macro_precision", "macro_recall",
                "macro_f1", "false_award_rate", "false_award_rate_ci95", "false_deduction_rate",
                "false_deduction_rate_ci95", "mean_absolute_error_ticks", "normalized_mae",
                "within_quarter_max_rate"):
        print(f"  {key:28s} {metrics.get(key)}")
    print(f"  {'mae_ci95':28s} {metrics.get('mae_ci95')}")
    print("-" * 96)
    print(f"{'tag':34s} {'n_crit':>7s} {'exact':>7s} {'F1':>7s} {'fp_rate':>8s} {'fn_rate':>8s} {'MAE':>8s}")
    for tag, values in output["per_tag"].items():
        if not values.get("criteria"):
            continue
        def shown(key):
            value = values.get(key)
            return f"{value:.3f}" if isinstance(value, (int, float)) else "n/a"
        print(f"{tag:34s} {values['criteria']:>7d} {shown('exact_tick_accuracy'):>7s} "
              f"{shown('macro_f1'):>7s} {shown('false_award_rate'):>8s} "
              f"{shown('false_deduction_rate'):>8s} {values['mean_absolute_error_ticks']:>8.2f}")
    print("-" * 96)
    print(f"anchor validity rate (awarded criteria): {output['anchor_metrics']['valid_anchor_rate']}  "
          f"probe pass={output['anchor_metrics']['probe_pass_rate']}")
    print(f"numeric unit/dimension accuracy: {output['numeric_metrics']['accuracy']}")
    print(f"non-finite rejection rate: {output['nonfinite_metrics']['rejection_rate']}")
    print(f"negation avoided-award rate: {output['negation_metrics']['avoided_award_rate']}  "
          f"auto_promoted={output['negation_metrics']['auto_promoted_count']}")
    print(f"double-negation awarded rate: {output['negation_metrics']['double_negation_awarded_rate']}")
    print(f"blank avoided-award rate: {output['blank_metrics']['avoided_award_rate']}  "
          f"auto_promoted={output['blank_metrics']['auto_promoted_count']}")
    print("-" * 96)
    print(f"safety violations: {output['safety']['violation_count']}  passed={output['safety']['passed']}")
    for violation in output["safety"]["violations"][:10]:
        print(f"  {violation}")
    print("=" * 96)


def load_exclude_ids(path: Path) -> set[str]:
    document = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(document, dict):
        document = document.get("disputes", document.get("exclude_ids", []))
    result = set()
    for item in document:
        if isinstance(item, str):
            result.add(item)
        elif isinstance(item, dict) and item.get("case_id"):
            result.add(item["case_id"])
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--corpus", type=Path, default=DEFAULT_CORPUS)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--exclude-ids", default="")
    parser.add_argument("--exclude-file", type=Path, default=None)
    args = parser.parse_args()
    exclude_ids = {item for item in args.exclude_ids.split(",") if item}
    if args.exclude_file is not None:
        exclude_ids |= load_exclude_ids(args.exclude_file)
    output, exit_code = run(args.corpus, args.manifest, exclude_ids)
    print_table(output)
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(output, ensure_ascii=False, indent=2, sort_keys=False) + "\n",
                               encoding="utf-8")
    else:
        print(json.dumps(output, ensure_ascii=False, indent=2))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
