"""Lesson candidate construction. Synthetic mode is deterministic; no learner data is sent."""
from __future__ import annotations

from uuid import uuid4

from khtn.domain.lesson_contracts import PlanContent

FIVE_E_PLAN = [("ENGAGE", 5), ("EXPLORE", 12), ("EXPLAIN", 10), ("ELABORATE", 10), ("EVALUATE", 8)]
GAGNE_PLAN = [(1, "ATTENTION", 5), (1, "OBJECTIVES", 10), (1, "PRESENT", 20), (1, "GUIDANCE", 10),
              (2, "RECALL", 5), (2, "PRACTICE", 20), (2, "FEEDBACK", 10), (2, "ASSESS", 10)]
FIVE_E_CYCLE = [("ENGAGE", 5), ("EXPLORE", 12), ("EXPLAIN", 10), ("ELABORATE", 10), ("EVALUATE", 8)]
GAGNE_ONE_PERIOD = [("ATTENTION", 2), ("OBJECTIVES", 3), ("RECALL", 4), ("PRESENT", 10),
                    ("GUIDANCE", 6), ("PRACTICE", 10), ("FEEDBACK", 5), ("ASSESS", 5)]
GAGNE_FIRST_PERIOD = [("ATTENTION", 5), ("OBJECTIVES", 10), ("PRESENT", 20), ("GUIDANCE", 10)]
GAGNE_SECOND_PERIOD = [("RECALL", 5), ("PRACTICE", 20), ("FEEDBACK", 10), ("ASSESS", 10)]
TIER_DEMANDS = {
    "ENGAGE": ("NHAN_BIET", "THONG_HIEU", "VAN_DUNG"),
    "EXPLORE": ("NHAN_BIET", "THONG_HIEU", "VAN_DUNG"),
    "EXPLAIN": ("THONG_HIEU", "THONG_HIEU", "VAN_DUNG"),
    "ELABORATE": ("THONG_HIEU", "VAN_DUNG", "VAN_DUNG_CAO"),
    "EVALUATE": ("NHAN_BIET", "THONG_HIEU", "VAN_DUNG"),
    "APPLICATION": ("THONG_HIEU", "VAN_DUNG", "VAN_DUNG_CAO"),
    "ATTENTION": ("NHAN_BIET", "THONG_HIEU", "VAN_DUNG"),
    "OBJECTIVES": ("NHAN_BIET", "THONG_HIEU", "VAN_DUNG"),
    "PRESENT": ("NHAN_BIET", "THONG_HIEU", "VAN_DUNG"),
    "GUIDANCE": ("THONG_HIEU", "THONG_HIEU", "VAN_DUNG"),
    "RECALL": ("NHAN_BIET", "THONG_HIEU", "VAN_DUNG"),
    "PRACTICE": ("THONG_HIEU", "VAN_DUNG", "VAN_DUNG_CAO"),
    "FEEDBACK": ("NHAN_BIET", "THONG_HIEU", "VAN_DUNG"),
    "ASSESS": ("THONG_HIEU", "VAN_DUNG", "VAN_DUNG_CAO"),
    "TRANSFER": ("THONG_HIEU", "VAN_DUNG", "VAN_DUNG_CAO"),
}
STAGE_LABEL = {
    "ENGAGE": "Khơi gợi", "EXPLORE": "Khám phá", "EXPLAIN": "Giải thích", "ELABORATE": "Vận dụng",
    "EVALUATE": "Đánh giá", "APPLICATION": "Vận dụng ngoài lớp", "ATTENTION": "Gây chú ý",
    "OBJECTIVES": "Nêu mục tiêu", "RECALL": "Nhắc lại", "PRESENT": "Trình bày", "GUIDANCE": "Hướng dẫn",
    "PRACTICE": "Luyện tập", "FEEDBACK": "Phản hồi", "ASSESS": "Đánh giá", "TRANSFER": "Chuyển giao",
}


def partition(class_size):
    if class_size == 1:
        return "SOLO", [1]
    if class_size == 2:
        return "PAIR", [2]
    sizes, remaining = [], class_size
    while remaining > 6:
        sizes.append(4)
        remaining -= 4
    if remaining == 6:
        sizes += [3, 3]
    elif remaining == 5:
        sizes += [3, 2]
    elif remaining > 0:
        sizes.append(remaining)
    return "TEAM", sizes


def _equipment():
    return [
        {"name": "Bộ dụng cụ thí nghiệm", "quantity": 1, "scope": "PER_GROUP", "alternative": None},
        {"name": "Bảng phụ", "quantity": 1, "scope": "PER_GROUP", "alternative": None},
        {"name": "Máy chiếu", "quantity": 1, "scope": "WHOLE_CLASS", "alternative": "Bảng và thẻ hình"},
    ]


def _roles(mode):
    if mode == "TEAM":
        return ["Nhóm trưởng", "Thư ký", "Kỹ thuật", "Phát ngôn"]
    if mode == "PAIR":
        return ["Người thực hiện", "Người ghi chép"]
    return []


def _tiers(stage, claim_text):
    demands = TIER_DEMANDS[stage]
    prompts = [
        f"Gợi ý bước đầu cho {STAGE_LABEL[stage].lower()}: {claim_text}",
        f"Trình bày kết quả {STAGE_LABEL[stage].lower()} theo tiêu chí.",
        f"Mở rộng và giải thích sâu hơn về {STAGE_LABEL[stage].lower()}.",
    ]
    return [
        {"tier": index + 1, "demand": demands[index], "prompt": prompts[index][:2000],
         "hints": [f"Xem lại minh chứng: {claim_text}"[:300], "Trao đổi với bạn cùng nhóm"] if index == 0 else [],
         "expected_evidence": f"Sản phẩm {STAGE_LABEL[stage].lower()} của nhóm."}
        for index in range(3)
    ]


def _allocate(template, total):
    count = len(template)
    weights = [max(minutes, 1) for _, minutes in template]
    scaled = [weight * total / sum(weights) for weight in weights]
    minutes = [max(1, int(value)) for value in scaled]
    remainder = total - sum(minutes)
    order = sorted(range(count), key=lambda index: (-(scaled[index] - minutes[index]), index))
    cursor = 0
    while remainder > 0:
        minutes[order[cursor % count]] += 1
        remainder -= 1
        cursor += 1
    while remainder < 0:
        for index in sorted(range(count), key=lambda item: -minutes[item]):
            if minutes[index] > 1:
                minutes[index] -= 1
                remainder += 1
                if remainder == 0:
                    break
    return [(template[index][0], minutes[index]) for index in range(count)]


def _spec_plan(pattern, periods):
    if pattern == "GAGNE":
        templates = ([GAGNE_ONE_PERIOD] if len(periods) == 1
                     else [GAGNE_FIRST_PERIOD, GAGNE_SECOND_PERIOD] + [GAGNE_SECOND_PERIOD] * (len(periods) - 2))
    else:
        templates = [FIVE_E_CYCLE] * len(periods)
    plan = []
    for period, (template, total) in enumerate(zip(templates, periods), start=1):
        for stage, minutes in _allocate(template, total):
            plan.append((period, stage, minutes))
    return plan


def _activity(order, stage, duration, period, pattern, concept, mode, sizes, roles, equipment=None,
              spec_context=None):
    claim_text = concept["claims"][0]["text"]
    content = f"Hoạt động {STAGE_LABEL[stage].lower()} dựa trên minh chứng: {claim_text}"
    rationale = f"Giai đoạn {STAGE_LABEL[stage].lower()} có chức năng học tập riêng."
    transition_minutes = 1
    visual_cue = "Thẻ màu xanh báo bắt đầu."
    audible_cue = "Một tiếng vỗ tay báo chuyển hoạt động."
    if spec_context is not None:
        transition_minutes = spec_context["transition_minutes"]
        visual_cue = spec_context["visual_cue"] or visual_cue
        audible_cue = spec_context["audible_cue"]
        content = f"Hoạt động {STAGE_LABEL[stage].lower()} [{spec_context['observation_mode']}] " \
                  f"dựa trên minh chứng: {claim_text}"
        rationale = (f"{rationale} Quan sát: {spec_context['observation_mode']}. "
                     f"Bố trí: {spec_context['layout']}. Mẫu: {', '.join(spec_context['activity_patterns'])}. "
                     f"Trách nhiệm cá nhân: {spec_context['individual_accountability']}")
    return {
        "id": str(uuid4()),
        "order": order,
        "setting": "IN_CLASS",
        "period": period,
        "duration_minutes": duration,
        "duration_locked": False,
        "title": f"{STAGE_LABEL[stage]} — {concept['title']}",
        "stage": stage,
        "content": content,
        "expected_product": f"Sản phẩm học tập của hoạt động {STAGE_LABEL[stage].lower()}.",
        "objectives": [f"Đạt được {STAGE_LABEL[stage].lower()} theo chuẩn đầu ra."],
        "pedagogy": {
            "pattern": pattern,
            "stages": [stage],
            "rationale": rationale,
            "steps": [f"Bước 1: nêu nhiệm vụ {STAGE_LABEL[stage].lower()}.",
                      "Bước 2: học sinh thực hiện.", "Bước 3: chia sẻ và chốt kiến thức."],
            "cognitive_load": "Giảm tải nhận thức bằng cách chia nhỏ nhiệm vụ.",
            "dual_coding": "Kết hợp lời nói và sơ đồ trực quan.",
            "worked_example": "Ví dụ mẫu có hướng dẫn từng bước.",
            "retrieval": "Học sinh tự nhắc lại không nhìn tài liệu trước khi phản hồi.",
            "omission_rationale": None,
        },
        "logistics": {
            "mode": mode,
            "group_sizes": sizes,
            "roles": roles,
            "equipment": _equipment() if equipment is None else equipment,
            "setup_minutes": 1,
            "transition_minutes": transition_minutes,
            "cleanup_minutes": 1,
            "visual_cue": visual_cue,
            "audible_cue": audible_cue,
            "safety": "Sử dụng dụng cụ an toàn, không nếm hoá chất.",
        },
        "tiers": _tiers(stage, claim_text),
    }


def _build_from_spec(request, concept, spec):
    framework = spec["framework"]
    pattern = framework if framework in {"FIVE_E", "GAGNE", "DIRECT_INSTRUCTION", "POE"} else "FIVE_E"
    grouping = spec["grouping"]
    mode, sizes, roles = grouping["mode"], list(grouping["group_sizes"]), list(grouping["roles"])
    equipment = [{"name": item["resource_id"], "quantity": item["quantity"],
                  "scope": item["scope"], "alternative": item.get("alternative")}
                 for item in spec["resources"]]
    spec_context = {
        "observation_mode": spec["observation_mode"],
        "activity_patterns": list(spec.get("activity_patterns", [])),
        "layout": grouping.get("layout", ""),
        "individual_accountability": grouping.get("individual_accountability", ""),
        "transition_minutes": grouping.get("transition_minutes", 1),
        "visual_cue": grouping.get("visual_cue", ""),
        "audible_cue": grouping.get("audible_cue", ""),
    }
    activities, order = [], 1
    for period, stage, minutes in _spec_plan(pattern, list(spec["period_totals"])):
        activities.append(_activity(order, stage, minutes, period, pattern, concept, mode, sizes, roles,
                                     equipment, spec_context))
        order += 1
    outside_stage = "TRANSFER" if pattern == "GAGNE" else "APPLICATION"
    outside = _activity(order, outside_stage, 15, None, pattern, concept, "SOLO", [1], [], [], spec_context)
    outside["setting"] = "OUTSIDE_CLASS"
    outside["period"] = None
    activities.append(outside)
    return activities


def build_candidate(request, concept):
    duration = request["duration_minutes"]
    spec = request.get("execution_spec")
    if isinstance(spec, dict):
        activities = _build_from_spec(request, concept, spec)
    else:
        activities = _build_legacy(request, concept)
    content = {
        "schema_version": "lesson-content-v1",
        "title": request["title"],
        "concept_id": request["concept_id"],
        "curriculum_version": request["curriculum_version"],
        "duration_minutes": duration,
        "class_size": request["class_size"],
        "objectives": {
            "knowledge": [f"Hiểu {concept['title']}."],
            "competencies": ["Phân tích minh chứng khoa học.", "Hợp tác nhóm."],
            "qualities": ["Trung thực khoa học.", "Trách nhiệm."],
        },
        "activities": activities,
        "assessment_links": [],
        "notes": request.get("notes", ""),
    }
    return PlanContent.model_validate(content)


def _build_legacy(request, concept):
    pattern = request.get("pattern", "FIVE_E")
    mode, sizes = partition(request["class_size"])
    roles = _roles(mode)
    activities, order = [], 1
    if request["duration_minutes"] == 90:
        pattern = "GAGNE"
        for period, stage, minutes in GAGNE_PLAN:
            activities.append(_activity(order, stage, minutes, period, pattern, concept, mode, sizes, roles))
            order += 1
        outside_stage = "TRANSFER"
    else:
        for stage, minutes in FIVE_E_PLAN:
            activities.append(_activity(order, stage, minutes, 1, pattern, concept, mode, sizes, roles))
            order += 1
        outside_stage = "APPLICATION"
    outside = _activity(order, outside_stage, 15, None, pattern, concept, "SOLO", [1], [])
    outside["setting"] = "OUTSIDE_CLASS"
    outside["period"] = None
    activities.append(outside)
    return activities


def default_generate(settings, request, concept):
    return build_candidate(request, concept)
