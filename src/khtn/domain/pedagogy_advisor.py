"""Deterministic PRE policy: hard pruning, integer utility, grouping and fallback.

Pure functions only: no model, no network, no learner data. The arithmetic is
checked against the published design vectors.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math

from .classroom_context import FIELD_ORDER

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
POLICY_VERSION = "pre-policy-v1"
NO_FEASIBLE_REASON = "NO_DISTINCT_FEASIBLE_STRATEGY"
EQUIPMENT_TIER_RANK = {"NO_EQUIPMENT_DIGITAL_ONLY": 0, "TEACHER_DEMO_ONLY": 1, "FULL_LAB_KITS": 2}
PRINCIPLES = {
    "CLT_2019": "https://link.springer.com/article/10.1007/s10648-019-09465-5",
    "CONCEPTUAL_CHANGE_1982": "https://doi.org/10.1002/sce.3730660207",
    "COOPERATIVE_ACCOUNTABILITY": "https://www.co-operation.org/what-is-cooperative-learning",
    "DUAL_CODING_1991": "https://link.springer.com/article/10.1007/BF01320076",
    "JIGSAW": "https://www.jigsaw.org/",
}
RULE_SOURCE_SHA256 = "12e65d1e074b99ebd0f8c484d254a73205094aabdf8f50e4e2c08dbb27aefffc"
POLICY = {
    "policy_version": POLICY_VERSION,
    "weights": WEIGHTS,
    "catalog": {
        candidate: {"strategy": values[0], "framework": values[1], "minimum_minutes": values[2],
                    "transition_minutes": values[3], "engagement": values[4], "structure": values[5]}
        for candidate, values in CATALOG.items()
    },
    "rule_version": "research-pre-rules-v1",
    "science_status": "UNCALIBRATED_PRODUCT_HEURISTICS",
    "principles": PRINCIPLES,
    "rule_source_sha256": RULE_SOURCE_SHA256,
}


def policy_sha256():
    return digest(POLICY)


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()


def partition(n):
    if n <= 2:
        return [n]
    if n == 5:
        return [3, 2]
    k = math.ceil(n / 4)
    return [4] * (n - 3 * k) + [3] * (4 * k - n)


def _functions(size):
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
        functions = _functions(size)
        result.append({"id": f"g{index}", "seats": seats,
                       "roles": [{"seat": p, "functions": f} for p, f in zip(seats, functions)]})
    return result


def _utility(context, annotation, candidate, empirical, severity, groups_length):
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
    factors = dict(zip(WEIGHTS, [m, c, t, CATALOG[candidate][4]]))
    score = sum(WEIGHTS[key] * value for key, value in factors.items())
    return factors, score


def _rationale(context, annotation, candidate, empirical, severity, groups_length, resources, transition):
    if candidate in "ABC" and empirical:
        advantage = ("Dự đoán–quan sát–giải thích giúp đối chiếu ngộ nhận thực nghiệm "
                     f"mức {severity} với bằng chứng đã duyệt.")
        principles = ["CONCEPTUAL_CHANGE_1982"]
    elif candidate in "ABC":
        advantage = "Chuỗi dự đoán–quan sát–giải thích nối dự đoán cá nhân với quan sát đã duyệt."
        principles = ["CLT_2019"]
    elif candidate == "D":
        advantage = ("Ví dụ có hướng dẫn cùng biểu diễn bằng lời và hình hỗ trợ xử lý từng bước; "
                     f"mức hỗ trợ {context['pace']}, tải nội dung {annotation['cognitive_load_index']}/5.")
        principles = ["DUAL_CODING_1991", "CLT_2019"]
    elif candidate == "E":
        advantage = "Mỗi em tự nhớ lại và giải thích sau hướng dẫn rõ ràng; không cần thêm thiết bị trình chiếu."
        principles = ["CLT_2019"]
    else:
        advantage = "Ba phần nội dung bổ sung nhau tạo trách nhiệm dạy lại ở nhóm gốc sau trao đổi nhóm chuyên gia."
        principles = ["COOPERATIVE_ACCOUNTABILITY"]
    resource_text = ", ".join(
        f"{x['required_count']}/{x['available_count']} {x['resource_id']}" for x in resources
    ) or "không cần bộ dụng cụ bổ sung"
    why = [
        {"code": "PEDAGOGICAL_FIT", "text_vi": advantage, "principle_ids": principles,
         "context_fields": ["knowledge_domain", "misconception_severity", "pace", "cognitive_load_index"]},
        {"code": "FEASIBLE_CONTEXT",
         "text_vi": (f"{groups_length} nhóm/phần cá nhân bao phủ {context['class_size']} em trong bố trí "
                     f"{context['room_layout']}; {resource_text}; {transition} phút chuyển bước đã nằm trong "
                     f"{context['duration_minutes']} phút."),
         "principle_ids": ["CLT_2019"] if candidate == "E" else ["COOPERATIVE_ACCOUNTABILITY"],
         "context_fields": ["room_layout", "class_size", "inventory", "duration_minutes"]},
    ]
    return why


def rank(context, annotation, exclude=None):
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
    for candidate, (strategy, framework, minimum, transition, engagement, structure) in CATALOG.items():
        reasons, fields = [], []

        def prune(reason, field):
            reasons.append(reason)
            fields.append(field)

        if candidate == exclude:
            prune("EXCLUDED_PRIMARY", "primary.candidate_id")
        if candidate not in annotation["eligible_candidate_ids"]:
            prune("CONTENT_NOT_ADMITTED", "eligible_candidate_ids")
        if minimum > context["duration_minutes"]:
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
            resources.append({"resource_id": req["resource_id"], "required_count": count,
                              "available_count": available})
            if available < count:
                prune("RESOURCE_SHORTAGE", "inventory." + req["resource_id"])
        if reasons:
            pruned.append({"candidate_id": candidate, "reason_codes": sorted(set(reasons)),
                           "context_fields": sorted(set(fields))})
            continue
        empirical = annotation["empirical_misconception"]
        severity = annotation["misconception_severity"]
        factors, score = _utility(context, annotation, candidate, empirical, severity, len(grouping))
        expert = []
        if candidate == "F":
            for segment_index, segment in enumerate(annotation["jigsaw_segment_ids"]):
                seats = [seat for group in grouping for index, seat in enumerate(group["seats"])
                         if index % 3 == segment_index]
                start = 0
                for size in partition(len(seats)):
                    expert.append({"segment_id": segment, "seats": seats[start:start + size]})
                    start += size
        layout = ("INDIVIDUAL" if candidate == "E"
                  else ("MOVABLE_TEAMS" if context["room_layout"] == "MOVABLE_DESKS" else "BENCH_LOCAL")
                  if candidate in "AF" else "NEIGHBOR_PAIRS")
        group_view = {
            "mode": "SOLO" if candidate == "E" else "TEAMS" if candidate in "AF" else "THINK_PAIR_SHARE",
            "structure": structure, "layout": layout, "groups": grouping, "expert_groups": expert,
            "individual_accountability": "Mỗi em chuẩn bị câu trả lời riêng và nộp phiếu cuối hoạt động.",
            "shared_goal": "Giải thích có bằng chứng và kiểm tra cách hiểu của nhóm.",
            "turn_protocol": "Luân phiên lượt theo số chỗ; phản hồi cá nhân trước khi chia sẻ.",
            "reflection_prompt": "Điều gì giúp nhóm hiểu rõ hơn?",
            "visual_cue": "Hiển thị thẻ chuyển bước.",
            "audible_cue": "" if context["noise"] == "QUIET_ONLY" else "Tín hiệu ngắn, tùy chọn.",
            "transition_minutes": transition,
        }
        why = _rationale(context, annotation, candidate, empirical, severity, len(grouping), resources, transition)
        survivors.append({
            "candidate_id": candidate, "strategy": strategy, "framework": framework,
            "activity_patterns": (["POE", "RETRIEVAL"] if candidate in "ABC"
                                  else ["GUIDED_PRACTICE", "RETRIEVAL"] if candidate == "D"
                                  else ["TRANSFER", "RETRIEVAL"] if candidate == "F"
                                  else ["DIRECT_INSTRUCTION", "RETRIEVAL"]),
            "factors": factors, "score": score, "minimum_minutes": minimum,
            "period_totals": [45] * (context["duration_minutes"] // 45),
            "required_resources": resources, "grouping": group_view, "reasons": why,
        })
    survivors.sort(key=lambda item: (-item["score"], item["grouping"]["transition_minutes"], item["candidate_id"]))
    return survivors, pruned


def fallback(context, annotation, primary):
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
    ranked, pruned = rank(changed, annotation, exclude=primary["candidate_id"])
    return changed, trigger, sorted(removed), ranked, pruned


def recommend(context, annotation):
    ranked, pruned = rank(context, annotation)
    primary = ranked[0] if ranked else None
    if primary is None:
        return {"primary": None, "ranked_candidates": [], "pruned": pruned,
                "fallback": {"status": "UNAVAILABLE", "candidate": None, "reason": NO_FEASIBLE_REASON,
                             "removed_resources": [], "resolved_context": None, "pruned": []}}
    changed, trigger, removed, fallback_ranked, fallback_pruned = fallback(context, annotation, primary)
    fallback_candidate = fallback_ranked[0] if fallback_ranked else None
    return {
        "primary": primary,
        "ranked_candidates": ranked,
        "pruned": pruned,
        "fallback": {
            "status": "AVAILABLE" if fallback_candidate else "UNAVAILABLE",
            "candidate": fallback_candidate,
            "reason": trigger,
            "removed_resources": removed,
            "resolved_context": changed,
            "pruned": fallback_pruned,
        },
    }


def resolved_context(context, metadata, primary_context=None, delta=False):
    overrides = metadata.get("overrides") or {}
    sources = []
    ordered = [field for field in FIELD_ORDER if field in context]
    ordered += [field for field in context if field not in FIELD_ORDER]
    for field in ordered:
        if delta and primary_context is not None and context[field] != primary_context[field]:
            origin = "FALLBACK_DELTA"
        elif field in overrides:
            origin = "EXPLICIT_OVERRIDE"
        else:
            origin = "VERIFIED_CLASS_PROFILE"
        sources.append({"field": field, "origin": origin, "source_revision": metadata["profile_revision"]})
    return {
        "profile_id": str(metadata["profile_id"]),
        "profile_revision": metadata["profile_revision"],
        "profile_context_sha256": metadata["profile_context_sha256"],
        "context_sha256": digest(context),
        "context": context,
        "overrides": overrides,
        "field_sources": sources,
    }


def recommend_record(context, annotation, metadata):
    ranked, pruned = rank(context, annotation)
    if not ranked:
        raise ValueError(NO_FEASIBLE_REASON)
    primary = ranked[0]
    changed, trigger, removed, fallback_ranked, fallback_pruned = fallback(context, annotation, primary)
    fallback_candidate = fallback_ranked[0] if fallback_ranked else None
    record = {
        "schema_version": "pedagogical-recommendation-v1",
        "id": str(metadata["id"]),
        "class_id": str(metadata["class_id"]),
        "actor_id": str(metadata["actor_id"]),
        "concept_id": metadata["concept_id"],
        "curriculum_version": metadata["curriculum_version"],
        "packet_sha256": metadata["packet_sha256"],
        "annotation_sha256": digest(annotation),
        "policy_version": POLICY_VERSION,
        "policy_sha256": policy_sha256(),
        "weights": dict(WEIGHTS),
        "resolved_context": resolved_context(context, metadata),
        "primary": primary,
        "ranked_candidates": ranked,
        "pruned": pruned,
        "fallback": {
            "status": "AVAILABLE" if fallback_candidate else "UNAVAILABLE",
            "trigger": trigger,
            "removed_resource_ids": removed,
            "resolved_context": resolved_context(changed, metadata, context, delta=True),
            "candidate": fallback_candidate,
            "pruned": fallback_pruned,
            "unavailable_reason": None if fallback_candidate else NO_FEASIBLE_REASON,
        },
        "created_at": metadata["created_at"],
        "expires_at": metadata["expires_at"],
    }
    signed = {key: value for key, value in record.items()
              if key not in ("id", "created_at", "expires_at", "recommendation_sha256")}
    record["recommendation_sha256"] = digest(signed)
    return record
