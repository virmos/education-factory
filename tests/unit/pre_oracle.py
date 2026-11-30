from __future__ import annotations

import copy
import math

WEIGHT_ORDER = ("misconception_resolution", "cognitive_load_fit", "time_feasibility",
                "active_engagement")
WEIGHTS = {"misconception_resolution": 35, "cognitive_load_fit": 30,
           "time_feasibility": 20, "active_engagement": 15}
CATALOG = {
    "A": ("FIVE_E_LAB_POE", "FIVE_E", 35, 3, 4, "NUMBERED_HEADS_TOGETHER"),
    "B": ("FIVE_E_DEMO_POE", "FIVE_E", 30, 2, 2, "THINK_PAIR_SHARE"),
    "C": ("FIVE_E_SIM_POE", "FIVE_E", 30, 2, 2, "THINK_PAIR_SHARE"),
    "D": ("GUIDED_WORKED_DUAL", "GAGNE", 25, 2, 3, "THINK_PAIR_SHARE"),
    "E": ("EXPLICIT_RETRIEVAL", "GAGNE", 24, 1, 3, "SOLO_RETRIEVAL"),
    "F": ("JIGSAW_TRANSFER", "GAGNE", 60, 8, 4, "JIGSAW"),
}


def partition(n):
    if n <= 2:
        return [n]
    if n == 5:
        return [3, 2]
    k = math.ceil(n / 4)
    return [4] * (n - 3 * k) + [3] * (4 * k - n)


def functions(size):
    if size == 4:
        return [["LEADER"], ["SCRIBE"], ["TECHNICIAN"], ["SPEAKER"]]
    if size == 3:
        return [["LEADER"], ["SCRIBE", "SPEAKER"], ["TECHNICIAN"]]
    if size == 2:
        return [["LEADER", "SPEAKER"], ["SCRIBE", "TECHNICIAN"]]
    return [["LEADER", "SCRIBE", "TECHNICIAN", "SPEAKER"]]


def groups(context, candidate):
    n, blocks = context["class_size"], context["seat_blocks"]
    if sum(blocks) != n:
        raise ValueError("PROFILE_CONTEXT_INVALID")
    if candidate in ("A", "F"):
        if context["room_layout"] == "FIXED_ROWS" or (
                context["room_layout"] == "MOVABLE_DESKS" and not context["movement_allowed"]):
            raise ValueError("ROOM_MOVEMENT")
        sizes = (partition(n) if context["room_layout"] == "MOVABLE_DESKS"
                 else [s for b in blocks for s in partition(b)])
        if any(s < 3 for s in sizes):
            raise ValueError("TEAM_CAPACITY")
    else:
        sizes = ([1] * n if candidate == "E"
                 else [s for b in blocks for s in ([2] * (b // 2) + ([1] if b % 2 else []))])
    result, seat = [], 1
    for index, size in enumerate(sizes, 1):
        seats = list(range(seat, seat + size))
        seat += size
        fs = functions(size)
        result.append({"id": f"g{index}", "seats": seats,
                       "roles": [{"seat": p, "functions": f} for p, f in zip(seats, fs)]})
    return result


def utility(context, annotation, candidate):
    empirical = annotation["empirical_misconception"]
    severity = annotation["misconception_severity"]
    m = ({"A": 4, "B": 4, "C": 4, "D": 3, "E": 2, "F": 2}[candidate]
         if empirical and severity == "HIGH"
         else 3 if empirical and severity == "MEDIUM" and candidate in "ABC" else 2)
    need = (annotation["cognitive_load_index"] >= 4 or context["pace"] == "NEEDS_SUPPORT"
            or context["learner_variance"] == "HIGH_VARIANCE_WIDE_GAP")
    domain = annotation["knowledge_domain"]
    if need:
        c = {"A": 2, "B": 2, "C": 2, "D": 4, "E": 3, "F": 1}[candidate]
    elif domain == "PROCEDURAL":
        c = 4 if candidate == "D" else 3 if candidate == "E" else 2
    elif domain == "CONCEPTUAL":
        c = 4 if candidate in "ABC" else 3
    elif domain == "FACTUAL":
        c = 4 if candidate == "E" else 3 if candidate == "D" else 2
    else:
        c = 4 if candidate == "F" else 3 if candidate in "DE" else 2
    minimum = CATALOG[candidate][2]
    slack = context["duration_minutes"] - minimum
    t = 4 if slack >= 10 else 3 if slack >= 5 else 2
    factors = dict(zip(WEIGHT_ORDER, [m, c, t, CATALOG[candidate][4]]))
    score = sum(WEIGHTS[key] * value for key, value in factors.items())
    return factors, score


def _prune_reasons(context, annotation, candidate, reqs, inventory, exclude):
    reasons, fields = [], []

    def prune(reason, field):
        reasons.append(reason)
        fields.append(field)

    if candidate == exclude:
        prune("EXCLUDED_PRIMARY", "primary.candidate_id")
    if candidate not in annotation["eligible_candidate_ids"]:
        prune("CONTENT_NOT_ADMITTED", "eligible_candidate_ids")
    if CATALOG[candidate][2] > context["duration_minutes"]:
        prune("TIME_MINIMUM", "duration_minutes")
    try:
        grouping = groups(context, candidate)
    except ValueError as error:
        grouping = []
        prune(str(error), "room_layout")
    if candidate in "AB" and candidate in annotation["eligible_candidate_ids"] and not reqs.get(candidate):
        prune("RESOURCE_REQUIREMENTS_MISSING", "candidate_resources")
    if candidate == "A":
        if context["equipment_tier"] != "FULL_LAB_KITS":
            prune("STUDENT_KITS_DISABLED", "equipment_tier")
        if not annotation["observation_claim_ids"]:
            prune("OBSERVATION_MISSING", "observation_claim_ids")
    if candidate == "B":
        if context["equipment_tier"] == "NO_EQUIPMENT_DIGITAL_ONLY":
            prune("DEMO_DISABLED", "equipment_tier")
        if not annotation["observation_claim_ids"]:
            prune("OBSERVATION_MISSING", "observation_claim_ids")
    if candidate == "C" and not (annotation["simulation_claim_ids"] and context["projector"]
                                 and (context["internet"] or context["offline_simulation"])):
        prune("SIMULATION_UNAVAILABLE", "projector, internet, offline_simulation, simulation_claim_ids")
    if candidate == "D" and not (annotation["visual_claim_ids"] and annotation["worked_example_claim_ids"]
                                 and (context["board"] or context["projector"] or context["printed_sources"])):
        prune("REPRESENTATION_UNAVAILABLE",
              "visual_claim_ids, worked_example_claim_ids, board, projector, printed_sources")
    if candidate == "E" and not annotation["spoken_claim_ids"]:
        prune("SPOKEN_OUTCOME_UNAVAILABLE", "spoken_claim_ids")
    if candidate == "F" and not (context["room_layout"] == "MOVABLE_DESKS" and context["movement_allowed"]
                                 and context["class_size"] >= 6 and context["noise"] != "QUIET_ONLY"
                                 and context["printed_sources"] and len(annotation["jigsaw_segment_ids"]) == 3):
        prune("JIGSAW_PRECONDITION",
              "room_layout, movement_allowed, class_size, noise, printed_sources, jigsaw_segment_ids")
    resources = []
    for req in reqs.get(candidate, []):
        count = req["count"] * (len(grouping) if req["basis"] == "PER_GROUP" else 1)
        available = inventory.get(req["resource_id"], 0)
        resources.append({"resource_id": req["resource_id"], "required_count": count, "available_count": available})
        if available < count:
            prune("RESOURCE_SHORTAGE", "inventory." + req["resource_id"])
    return reasons, fields, resources, grouping


def rank(context, annotation, exclude=None, catalog_order=None):
    if not 1 <= context["class_size"] <= 60 or context["duration_minutes"] not in (45, 90):
        raise ValueError("PROFILE_CONTEXT_INVALID")
    if sum(context["seat_blocks"]) != context["class_size"]:
        raise ValueError("PROFILE_CONTEXT_INVALID")
    if context["room_layout"] == "FIXED_ROWS" and context["movement_allowed"]:
        raise ValueError("CONTEXT_CONTRADICTION")
    inventory = {x["resource_id"]: x["count"] for x in context["inventory"]}
    if len(inventory) != len(context["inventory"]):
        raise ValueError("PROFILE_CONTEXT_INVALID")
    reqs = {x["candidate_id"]: x["requirements"] for x in annotation["candidate_resources"]}
    if set(reqs) != set(annotation["eligible_candidate_ids"]):
        raise ValueError("CONTENT_REVIEW_REQUIRED")
    survivors, pruned = [], []
    for candidate in (catalog_order or tuple(CATALOG)):
        reasons, fields, resources, grouping = _prune_reasons(context, annotation, candidate, reqs, inventory, exclude)
        if reasons:
            pruned.append({"candidate_id": candidate, "reason_codes": sorted(set(reasons)),
                           "context_fields": sorted(set(fields))})
            continue
        factors, score = utility(context, annotation, candidate)
        survivors.append({"candidate_id": candidate, "strategy": CATALOG[candidate][0],
                          "framework": CATALOG[candidate][1], "factors": factors, "score": score,
                          "minimum_minutes": CATALOG[candidate][2],
                          "group_count": len(grouping),
                          "group_sizes": [len(group["seats"]) for group in grouping],
                          "transition_minutes": CATALOG[candidate][3],
                          "required_resources": resources})
    survivors.sort(key=lambda item: (-item["score"], item["transition_minutes"], item["candidate_id"]))
    return survivors, pruned


def feasible_ids(context, annotation, exclude=None, catalog_order=None):
    survivors, _ = rank(context, annotation, exclude, catalog_order)
    return sorted(item["candidate_id"] for item in survivors)


def fallback(context, annotation, primary, catalog_order=None):
    changed = copy.deepcopy(context)
    removed = []
    if primary["candidate_id"] == "A":
        trigger = "STUDENT_KITS_UNAVAILABLE"
        req = {r["resource_id"] for c in annotation["candidate_resources"]
               if c["candidate_id"] == "A" for r in c["requirements"]}
        for item in changed["inventory"]:
            if item["resource_id"] in req:
                item["count"] = 0
                removed.append(item["resource_id"])
        demo = next((x["requirements"] for x in annotation["candidate_resources"]
                     if x["candidate_id"] == "B"), None)
        inv = {x["resource_id"]: x["count"] for x in changed["inventory"]}
        complete = bool(demo) and all(inv.get(x["resource_id"], 0) >= x["count"] for x in demo)
        changed["equipment_tier"] = "TEACHER_DEMO_ONLY" if complete else "NO_EQUIPMENT_DIGITAL_ONLY"
    elif primary["required_resources"]:
        trigger = "PRIMARY_RESOURCE_UNAVAILABLE"
        removed = [sorted(x["resource_id"] for x in primary["required_resources"])[0]]
        for item in changed["inventory"]:
            if item["resource_id"] in removed:
                item["count"] = 0
    else:
        trigger = "ALTERNATIVE_METHOD"
    ranked, pruned = rank(changed, annotation, exclude=primary["candidate_id"], catalog_order=catalog_order)
    return changed, trigger, sorted(removed), ranked, pruned


def recommend(context, annotation, catalog_order=None):
    ranked, pruned = rank(context, annotation, catalog_order=catalog_order)
    primary = ranked[0] if ranked else None
    if primary is None:
        return {"primary": None, "ranked_candidates": [], "pruned": pruned,
                "fallback": {"status": "UNAVAILABLE", "candidate": None,
                             "removed_resources": [], "pruned": []}}
    changed, trigger, removed, fallback_ranked, fallback_pruned = fallback(
        context, annotation, primary, catalog_order=catalog_order)
    candidate = fallback_ranked[0] if fallback_ranked else None
    return {"primary": primary, "ranked_candidates": ranked, "pruned": pruned,
            "fallback": {"status": "AVAILABLE" if candidate else "UNAVAILABLE", "candidate": candidate,
                         "removed_resources": removed, "resolved_context": changed,
                         "pruned": fallback_pruned, "trigger": trigger}}


def family_held_out_evaluation(manifest=None):
    required = ("rights_cleared_corpus_sha256", "family_partition_sha256", "paired_interval_plan_sha256")
    if not isinstance(manifest, dict):
        return {"status": "BLOCKED_EXTERNAL", "reason": "MISSING_MANIFEST",
                "metrics": None, "precondition_passed": False}
    missing = [key for key in required if not manifest.get(key)]
    if missing:
        return {"status": "BLOCKED_EXTERNAL", "reason": "MISSING_PRECONDITION",
                "missing": missing, "metrics": None, "precondition_passed": False}
    if manifest.get("families_disjoint") is not True:
        return {"status": "BLOCKED_EXTERNAL", "reason": "FAMILIES_NOT_DISJOINT",
                "metrics": None, "precondition_passed": False}
    return {"status": "NOT_EXECUTED", "reason": "PROTOCOL_ONLY",
            "metrics": None, "precondition_passed": True}
