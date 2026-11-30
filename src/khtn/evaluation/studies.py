from __future__ import annotations

import math
from collections import defaultdict
from statistics import mean, median, stdev

REAL = "AUTHORIZED_REAL_STUDY"
SIMULATED = "SIMULATED"
ACCEPTED = "ACCEPTED"
REJECTED = "REJECTED"
INCONCLUSIVE = "INCONCLUSIVE"
BLOCKED_EXTERNAL = "BLOCKED_EXTERNAL"
AGENT_SYNTHETIC = "AGENT_SYNTHETIC"
TEACHER_OBSERVED = "TEACHER_OBSERVED"
TEACHER_OPERATOR = "TEACHER"
AGENT_OPERATORS = frozenset({"AI", "AGENT", "AI_SYNTHETIC_OPERATOR"})
SIMULATED_KINDS = frozenset({"SIMULATED", "SYNTHETIC", "TEST_FIXTURE", "LOCAL_SYNTHETIC", "AI_SIMULATION"})
CLAIM_SCOPE = "LOCAL_SYNTHETIC"
DATASET_ORIGIN = "SYNTHETIC"

AUTHORIZATION_REQUIRED = "AUTHORIZATION_REQUIRED"
SIMULATED_NOT_OUTCOME_EVIDENCE = "SIMULATED_NOT_OUTCOME_EVIDENCE"
DELAYED_OUTCOME_REQUIRED = "DELAYED_OUTCOME_REQUIRED"
EXCESSIVE_ATTRITION = "EXCESSIVE_ATTRITION"
INSUFFICIENT_DENOMINATOR = "INSUFFICIENT_DENOMINATOR"
INTERVAL_IMPRECISE = "INTERVAL_IMPRECISE"
CRITERION_NOT_MET = "CRITERION_NOT_MET"
INCOMPLETE_WORKFLOW_ACCOUNTING = "INCOMPLETE_WORKFLOW_ACCOUNTING"
GENUINE_TEACHER_DATA_REQUIRED = "GENUINE_TEACHER_DATA_REQUIRED"
AGENT_TIMING_NOT_TEACHER = "AGENT_TIMING_NOT_TEACHER"
QUALITY_GUARDRAIL_FAILED = "QUALITY_GUARDRAIL_FAILED"
FULL_BUNDLE_NOT_POSITIVE = "FULL_BUNDLE_NOT_POSITIVE"
RECURRING_REDUCTION_NOT_MET = "RECURRING_REDUCTION_NOT_MET"

RECURRING_PHASE = "RECURRING"
RECURRING_OUTCOME_TOKENS = ("DELAY", "RETENTION", "TRANSFER")
IMMEDIATE_TIMINGS = frozenset({"IMMEDIATE", "POST_ONLY", "SAME_DAY"})
DELAYED_TIMINGS = frozenset({"DELAYED", "FOLLOW_UP", "RETENTION", "TRANSFER"})
OUTCOME_LABEL = "SIMULATED_NOT_STUDENT_OUTCOME"


def _number(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
        raise ValueError(f"{label} must be a finite number")
    return float(value)


def _percentile(values, probability):
    if not values:
        return None
    values = sorted(values)
    if len(values) == 1:
        return values[0]
    position = (len(values) - 1) * probability
    low, high = math.floor(position), math.ceil(position)
    if low == high:
        return values[low]
    return values[low] + (values[high] - values[low]) * (position - low)


def _ci(values):
    if len(values) < 2:
        return {"lower": None, "upper": None, "method": "unavailable_below_two_units"}
    deviation = stdev(values)
    margin = 1.96 * deviation / math.sqrt(len(values))
    estimate = mean(values)
    return {"lower": estimate - margin, "upper": estimate + margin,
            "method": "normal_approximation_over_unit_summaries", "units": len(values)}


def _flags(result):
    result["claim_scope"] = CLAIM_SCOPE
    result["dataset_origin"] = DATASET_ORIGIN
    result["authentic_qualified"] = False
    result["serving_authorized"] = False
    result["superiority_claim"] = False
    return result


def _delayed_measurement(payload):
    timing = str(payload.get("outcome_timing", "")).upper()
    if timing in IMMEDIATE_TIMINGS:
        return False
    if timing in DELAYED_TIMINGS:
        return True
    window = payload.get("measurement_window_days")
    if window is not None:
        return _number(window, "measurement_window_days") >= 7
    explicit = payload.get("delayed_measurement")
    if isinstance(explicit, bool):
        return explicit
    outcome = str(payload.get("primary_outcome", "")).upper()
    return any(token in outcome for token in RECURRING_OUTCOME_TOKENS)


def analyze_instructional(payload):
    required = {"protocol_version", "primary_outcome", "meaningful_effect", "rows"}
    missing = sorted(required - set(payload))
    if missing:
        raise ValueError(f"missing fields: {','.join(missing)}")
    rows = payload["rows"]
    if not isinstance(rows, list) or not rows:
        raise ValueError("rows must be a non-empty list")
    meaningful = _number(payload["meaningful_effect"], "meaningful_effect")
    seen = set()
    complete = []
    attrition = defaultdict(int)
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("each row must be an object")
        participant, cluster, arm = row.get("participant_id"), row.get("cluster_id"), row.get("arm")
        if not isinstance(participant, str) or not participant or participant in seen:
            raise ValueError("participant IDs must be non-empty and unique")
        seen.add(participant)
        if not isinstance(cluster, str) or not cluster:
            raise ValueError("cluster_id is required")
        if arm not in {"INTERVENTION", "CONTROL"}:
            raise ValueError("arm must be INTERVENTION or CONTROL")
        if row.get("complete") is not True:
            attrition[arm] += 1
            continue
        complete.append({"participant_id": participant, "cluster_id": cluster, "arm": arm,
                         "outcome": _number(row.get("primary_outcome"), "primary_outcome")})
    by_cluster = defaultdict(list)
    for row in complete:
        by_cluster[(row["arm"], row["cluster_id"])].append(row["outcome"])
    summaries = {arm: sorted(mean(values) for (unit_arm, _), values in by_cluster.items() if unit_arm == arm)
                 for arm in ("INTERVENTION", "CONTROL")}
    estimate = None
    uncertainty = {"lower": None, "upper": None, "method": "unavailable"}
    if all(summaries[arm] for arm in ("INTERVENTION", "CONTROL")):
        estimate = mean(summaries["INTERVENTION"]) - mean(summaries["CONTROL"])
        if len(summaries["INTERVENTION"]) >= 2 and len(summaries["CONTROL"]) >= 2:
            vi = stdev(summaries["INTERVENTION"]) ** 2 / len(summaries["INTERVENTION"])
            vc = stdev(summaries["CONTROL"]) ** 2 / len(summaries["CONTROL"])
            margin = 1.96 * math.sqrt(vi + vc)
            uncertainty = {"lower": estimate - margin, "upper": estimate + margin,
                           "method": "normal_approximation_over_cluster_means",
                           "intervention_clusters": len(summaries["INTERVENTION"]),
                           "control_clusters": len(summaries["CONTROL"])}
    enrolled = len(rows)
    attrition_rate = sum(attrition.values()) / enrolled
    max_attrition = payload.get("max_attrition")
    excessive_attrition = False
    if max_attrition is not None:
        excessive_attrition = attrition_rate > _number(max_attrition, "max_attrition")
    delayed = _delayed_measurement(payload)
    data_kind = payload.get("data_kind")
    authorized = data_kind == REAL
    criterion = (authorized and delayed and not excessive_attrition and estimate is not None and
                 uncertainty["lower"] is not None and estimate >= meaningful and uncertainty["lower"] > 0)
    if not authorized:
        if data_kind in SIMULATED_KINDS:
            status, reason = SIMULATED, SIMULATED_NOT_OUTCOME_EVIDENCE
        else:
            status, reason = BLOCKED_EXTERNAL, AUTHORIZATION_REQUIRED
    elif not delayed:
        status, reason = REJECTED, DELAYED_OUTCOME_REQUIRED
    elif not complete:
        status, reason = INCONCLUSIVE, INSUFFICIENT_DENOMINATOR
    elif excessive_attrition:
        status, reason = INCONCLUSIVE, EXCESSIVE_ATTRITION
    elif criterion:
        status, reason = ACCEPTED, None
    elif uncertainty["lower"] is None:
        status, reason = INCONCLUSIVE, INTERVAL_IMPRECISE
    else:
        status, reason = INCONCLUSIVE, CRITERION_NOT_MET
    result = {
        "study": "instructional_effectiveness",
        "protocol_version": payload["protocol_version"], "data_kind": data_kind,
        "eligible_for_acceptance": authorized,
        "criterion_met": bool(criterion), "status": status, "reason": reason,
        "outcome_label": "AUTHORIZED_ANALYSIS_ONLY" if authorized else OUTCOME_LABEL,
        "delayed_measurement": delayed,
        "primary_outcome": payload["primary_outcome"],
        "meaningful_effect": meaningful, "estimate": estimate, "uncertainty": uncertainty,
        "denominator": len(complete), "enrolled": enrolled,
        "attrition": dict(attrition), "attrition_rate": attrition_rate,
        "clusters": {arm: len(summaries[arm]) for arm in ("INTERVENTION", "CONTROL")},
        "limitations": "Cluster-level descriptive analysis; the frozen analysis plan and independent review govern acceptance.",
    }
    return _flags(result)


def analyze_teacher_time(payload):
    required = {"protocol_version", "reduction_threshold", "quality_floor", "rows"}
    missing = sorted(required - set(payload))
    if missing:
        raise ValueError(f"missing fields: {','.join(missing)}")
    rows = payload["rows"]
    if not isinstance(rows, list) or not rows:
        raise ValueError("rows must be a non-empty list")
    threshold = _number(payload["reduction_threshold"], "reduction_threshold")
    floor = _number(payload["quality_floor"], "quality_floor")
    if not 0 <= threshold <= 1 or not 0 <= floor <= 1:
        raise ValueError("thresholds must be between zero and one")
    pairs = {}
    excluded = defaultdict(int)
    seen = set()
    excluded_active = defaultdict(float)
    missing_excluded_time = 0
    agent_operated = False
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("each row must be an object")
        teacher, task, condition = row.get("teacher_id"), row.get("task_id"), row.get("condition")
        if not isinstance(teacher, str) or not teacher or not isinstance(task, str) or not task:
            raise ValueError("teacher_id and task_id are required")
        if condition not in {"MANUAL", "APP"}:
            raise ValueError("condition must be MANUAL or APP")
        phase = row.get("phase", RECURRING_PHASE)
        if not isinstance(phase, str) or not phase:
            raise ValueError("phase must be a non-empty string")
        operator = row.get("operator_kind", TEACHER_OPERATOR)
        if operator in AGENT_OPERATORS:
            agent_operated = True
        key = (teacher, task)
        observation = (teacher, task, condition, phase)
        if observation in seen:
            raise ValueError("duplicate teacher/task/condition")
        seen.add(observation)
        status = row.get("status", "COMPLETE")
        if status != "COMPLETE":
            excluded[status] += 1
            if row.get("active_ms") is None:
                missing_excluded_time += 1
            else:
                active = _number(row["active_ms"], "active_ms")
                if active < 0:
                    raise ValueError("active time must be nonnegative")
                excluded_active[condition] += active
            continue
        active = _number(row.get("active_ms"), "active_ms")
        quality = _number(row.get("quality_score"), "quality_score")
        if active <= 0 or not 0 <= quality <= 1:
            raise ValueError("complete rows require positive active time and quality in [0,1]")
        entry = pairs.setdefault(key, {}).setdefault(
            condition, {"active_ms": 0.0, "phases": defaultdict(float), "quality": []})
        entry["active_ms"] += active
        entry["phases"][phase] += active
        entry["quality"].append(quality)
    reductions = []
    quality_deltas = []
    teacher_reductions = defaultdict(list)
    app_quality = []
    manual_quality = []
    manual_total = 0.0
    app_total = 0.0
    for (teacher, _), pair in pairs.items():
        if set(pair) != {"MANUAL", "APP"}:
            excluded["unmatched_pair"] += 1
            for condition, values in pair.items():
                excluded_active[condition] += values["active_ms"]
            continue
        manual, app = pair["MANUAL"], pair["APP"]
        manual_total += manual["active_ms"]
        app_total += app["active_ms"]
        manual_recurring = manual["phases"].get(RECURRING_PHASE, 0.0)
        app_recurring = app["phases"].get(RECURRING_PHASE, 0.0)
        if manual_recurring > 0:
            reduction = (manual_recurring - app_recurring) / manual_recurring
            reductions.append(reduction)
            teacher_reductions[teacher].append(reduction)
        quality_deltas.append(mean(app["quality"]) - mean(manual["quality"]))
        app_quality.append(mean(app["quality"]))
        manual_quality.append(mean(manual["quality"]))
    unit_means = [mean(values) for values in teacher_reductions.values()]
    estimate = median(reductions) if reductions else None
    mean_reduction = mean(unit_means) if unit_means else None
    uncertainty = _ci(unit_means)
    quality_mean = mean(app_quality) if app_quality else None
    quality_delta = mean(quality_deltas) if quality_deltas else None
    full_bundle_savings_ms = manual_total - app_total if manual_total else None
    full_bundle_reduction = (full_bundle_savings_ms / manual_total) if manual_total else None
    complete_accounting = not excluded
    recurring_met = estimate is not None and estimate >= threshold
    quality_met = quality_mean is not None and quality_mean >= floor and quality_delta is not None and quality_delta >= 0
    bundle_met = full_bundle_savings_ms is not None and full_bundle_savings_ms > 0
    criterion = (complete_accounting and payload.get("data_kind") == REAL and not agent_operated and
                 recurring_met and quality_met and bundle_met and
                 uncertainty["lower"] is not None and uncertainty["lower"] >= 0)
    data_kind = payload.get("data_kind")
    if data_kind != REAL:
        status, reason = BLOCKED_EXTERNAL, GENUINE_TEACHER_DATA_REQUIRED
    elif agent_operated:
        status, reason = AGENT_SYNTHETIC, AGENT_TIMING_NOT_TEACHER
    elif not reductions:
        status, reason = INCONCLUSIVE, INSUFFICIENT_DENOMINATOR
    elif not complete_accounting:
        status, reason = INCONCLUSIVE, INCOMPLETE_WORKFLOW_ACCOUNTING
    elif not bundle_met:
        status, reason = REJECTED, FULL_BUNDLE_NOT_POSITIVE
    elif not quality_met:
        status, reason = REJECTED, QUALITY_GUARDRAIL_FAILED
    elif not recurring_met:
        status, reason = INCONCLUSIVE, RECURRING_REDUCTION_NOT_MET
    elif criterion:
        status, reason = ACCEPTED, None
    else:
        status, reason = INCONCLUSIVE, INTERVAL_IMPRECISE
    result = {
        "study": "paired_teacher_time",
        "protocol_version": payload["protocol_version"], "data_kind": data_kind,
        "eligible_for_acceptance": data_kind == REAL,
        "criterion_met": bool(criterion), "status": status, "reason": reason,
        "timing_label": AGENT_SYNTHETIC if agent_operated else TEACHER_OBSERVED,
        "counts_toward_teacher_time": not agent_operated,
        "reduction_threshold": threshold,
        "estimate": estimate, "mean_reduction": mean_reduction, "uncertainty": uncertainty,
        "denominator": len(reductions), "teacher_denominator": len(unit_means),
        "paired_tasks": len(reductions), "app_quality_mean": quality_mean,
        "manual_quality_mean": mean(manual_quality) if manual_quality else None,
        "quality_delta": quality_delta,
        "net_time_ms": {"MANUAL": manual_total, "APP": app_total},
        "full_bundle_savings_ms": full_bundle_savings_ms,
        "full_bundle_reduction": full_bundle_reduction,
        "excluded": dict(excluded),
        "excluded_active_ms": dict(excluded_active),
        "excluded_rows_without_time": missing_excluded_time,
        "analysis_status": "COMPLETE_PAIRS" if complete_accounting else INCOMPLETE_WORKFLOW_ACCOUNTING,
        "limitations": "Completed-pair descriptive savings only. Any failed, abandoned or unmatched work blocks the criterion until a reviewed full-workflow analysis accounts for preparation, waiting and rework. Independent authorization and review remain required.",
    }
    return _flags(result)
