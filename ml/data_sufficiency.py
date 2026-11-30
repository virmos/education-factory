from __future__ import annotations

import math

SUFFICIENCY_VERSION = "data-sufficiency-v1"
HELD_OUT_IN_SCOPE_MIN = 300
HELD_OUT_OOS_MIN = 200
FINAL_TEST_TOTAL = 500
DESIGN1_FLOOR = 2500
PURPOSES = ("RETRIEVAL_RELEVANCE_ADAPTATION", "LEARNED_PRE_L2", "STUDENT_GRADING_RESEARCH")
PRECISION_PLAN_FIELDS = (
    "purpose",
    "primary_metric",
    "population",
    "sampling_unit",
    "baseline",
    "smallest_relevant_improvement",
    "interval_method",
    "confidence_level",
    "multiplicity_policy",
    "attrition_allowance",
    "clustering_assumption",
    "stopping_rule",
    "requested_counts",
)


def split_arithmetic(total, proportions):
    if not isinstance(total, int) or total < 1:
        raise ValueError("Positive integer row total required")
    if not isinstance(proportions, dict) or not proportions:
        raise ValueError("Split proportions required")
    total_weight = sum(proportions.values())
    if total_weight <= 0:
        raise ValueError("Split proportions must be positive")
    counts = {}
    for role, weight in proportions.items():
        counts[role] = math.floor(total * weight / total_weight)
    counts["total"] = total
    return counts


def evaluate_design1(total, proportions=None):
    proportions = proportions or {"train": 60, "dev": 20, "test": 20}
    counts = split_arithmetic(total, proportions)
    test_rows = counts.get("test", 0)
    return {
        "version": SUFFICIENCY_VERSION,
        "design": "design1",
        "counts": counts,
        "test_rows": test_rows,
        "arithmetic_floor_total": DESIGN1_FLOOR,
        "meets_final_test_total": test_rows >= FINAL_TEST_TOTAL,
        "feasibility_only": True,
        "sufficiency_claim": False,
    }


def evaluate_design2(tranche_total, final_cohort):
    counts = split_arithmetic(tranche_total, {"train": 60, "dev": 20, "test": 20})
    in_scope = int(final_cohort.get("in_scope", 0))
    out_of_scope = int(final_cohort.get("oos", 0))
    separate = bool(final_cohort.get("separate_final_cohort"))
    disjoint = bool(final_cohort.get("author_source_scenario_disjoint"))
    tranche_disposition = final_cohort.get("tranche_test_disposition")
    valid_disposition = tranche_disposition in {"EXPOSED_DIAGNOSTIC", "SEALED_RESERVE"}
    return {
        "version": SUFFICIENCY_VERSION,
        "design": "design2",
        "tranche_counts": counts,
        "tranche_test_disposition": tranche_disposition,
        "final_cohort": {"in_scope": in_scope, "out_of_scope": out_of_scope},
        "meets_in_scope_min": in_scope >= HELD_OUT_IN_SCOPE_MIN,
        "meets_oos_min": out_of_scope >= HELD_OUT_OOS_MIN,
        "separate_final_cohort": separate,
        "author_source_scenario_disjoint": disjoint,
        "tranche_test_disposition_valid": valid_disposition,
        "valid": separate and disjoint and valid_disposition
        and in_scope >= HELD_OUT_IN_SCOPE_MIN and out_of_scope >= HELD_OUT_OOS_MIN,
    }


def evaluate_design(design):
    design_id = design.get("design")
    if design_id == "design1":
        return evaluate_design1(design["total"], design.get("proportions"))
    if design_id == "design2":
        return evaluate_design2(design["tranche_total"], design.get("final_cohort", {}))
    raise ValueError("Unknown preregistration design")


def _independent_units(plan):
    counts = plan.get("requested_counts")
    if not isinstance(counts, dict):
        return False
    independent = counts.get("independent_observations")
    raw_rows = counts.get("raw_rows")
    if not isinstance(independent, int) or independent < 1:
        return False
    if not isinstance(raw_rows, int) or raw_rows < independent:
        return False
    if counts.get("paraphrases_counted_as_independent"):
        return False
    return True


def validate_precision_plan(plan):
    if not isinstance(plan, dict):
        return {"version": SUFFICIENCY_VERSION, "status": "BLOCKED_EXTERNAL", "fail_closed": True,
                "errors": ["MISSING_PRECISION_PLAN"]}
    missing = [field for field in PRECISION_PLAN_FIELDS if not plan.get(field)]
    errors = [f"MISSING_{field.upper()}" for field in missing]
    if plan.get("purpose") and plan["purpose"] not in PURPOSES:
        errors.append("UNKNOWN_PURPOSE")
    if plan.get("purpose") == "RETRIEVAL_RELEVANCE_ADAPTATION":
        counts = plan.get("requested_counts") or {}
        if counts.get("held_out_in_scope", 0) < HELD_OUT_IN_SCOPE_MIN:
            errors.append("INSUFFICIENT_HELD_OUT_IN_SCOPE")
        if counts.get("held_out_oos", 0) < HELD_OUT_OOS_MIN:
            errors.append("INSUFFICIENT_HELD_OUT_OOS")
    if plan.get("purpose") == "LEARNED_PRE_L2":
        counts = plan.get("requested_counts") or {}
        if not isinstance(counts.get("l2_events"), int) or not isinstance(counts.get("l2_contexts"), int):
            errors.append("MISSING_POWER_DESIGN")
    if plan.get("purpose") == "STUDENT_GRADING_RESEARCH":
        if plan.get("separate_authorization") is not True:
            errors.append("GRADER_PROGRAM_NOT_AUTHORIZED")
    if not _independent_units(plan):
        errors.append("INDEPENDENCE_NOT_JUSTIFIED")
    status = "READY" if not errors else "BLOCKED_EXTERNAL"
    return {
        "version": SUFFICIENCY_VERSION,
        "status": status,
        "fail_closed": status != "READY",
        "errors": errors,
        "invented_counts": False,
    }


def design_sufficiency(design, precision_plan):
    evaluation = evaluate_design(design)
    validation = validate_precision_plan(precision_plan)
    retrieval_ready = bool(evaluation.get("valid") or evaluation.get("meets_final_test_total"))
    return {
        "version": SUFFICIENCY_VERSION,
        "design": evaluation,
        "precision_plan": validation,
        "ready": retrieval_ready and validation["status"] == "READY",
    }


def publish_proportions(counts):
    total = sum(value for key, value in counts.items() if key != "total")
    if total <= 0:
        raise ValueError("Nonempty role counts required")
    return {key: value / total for key, value in counts.items() if key != "total"}


def grader_program_status(plan):
    authorized = isinstance(plan, dict) and plan.get("separate_authorization") is True
    return {
        "version": SUFFICIENCY_VERSION,
        "purpose": "STUDENT_GRADING_RESEARCH",
        "authorized": authorized,
        "runtime_grader_in_scope": False,
        "reason": None if authorized else "SEPARATE_AUTHORIZATION_REQUIRED",
    }
