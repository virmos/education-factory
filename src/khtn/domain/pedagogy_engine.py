"""Deterministic pedagogical, time and logistics validation for lesson content."""
from .errors import DomainError, require
from .lesson_contracts import FIVE_E_STAGES, GAGNE_EVENTS

ALL_DEMANDS = {"NHAN_BIET", "THONG_HIEU", "VAN_DUNG", "VAN_DUNG_CAO"}
POE_STAGES = ["PREDICT", "OBSERVE", "EXPLAIN"]
PERIOD_MINUTES = 45
TIME_BUDGET_INFEASIBLE = "TIME_BUDGET_INFEASIBLE"
FIVE_E_PREFERRED = {"ENGAGE": 5, "EXPLORE": 15, "EXPLAIN": 9, "ELABORATE": 9, "EVALUATE": 7}


def _field(field, code="invalid"):
    return [{"field": field, "code": code}]


def validate_content(content, concept_packet=None):
    duration = content.duration_minutes
    activities = content.activities
    orders = [activity.order for activity in activities]
    require(sorted(orders) == list(range(1, len(orders) + 1)), "LESSON_ORDER",
            "Thứ tự hoạt động không liên tục.", 422, _field("activities.order", "sequence"))
    ids = [activity.id for activity in activities]
    require(len(set(ids)) == len(ids), "LESSON_ACTIVITY_ID", "Mã hoạt động bị trùng.", 422,
            _field("activities.id", "duplicate"))
    in_class = [a for a in activities if a.setting == "IN_CLASS"]
    outside = [a for a in activities if a.setting == "OUTSIDE_CLASS"]
    require(bool(in_class), "LESSON_ACTIVITIES", "Cần ít nhất một hoạt động trên lớp.", 422,
            _field("activities", "min_items"))
    require(all(a.period is None for a in outside), "LESSON_PERIOD",
            "Hoạt động ngoài lớp không có tiết.", 422, _field("activities.period", "outside"))
    total = sum(a.duration_minutes for a in in_class)
    require(total == duration, "LESSON_TIME_TOTAL",
            f"Tổng thời gian trên lớp phải bằng {duration} phút.", 422, _field("activities.duration_minutes", "sum"))
    periods = {1: 0, 2: 0}
    for activity in in_class:
        require(activity.period in (1, 2), "LESSON_PERIOD", "Tiết học không hợp lệ.", 422,
                _field("activities.period", "range"))
        require(activity.period <= duration // 45, "LESSON_PERIOD", "Tiết vượt quá thời lượng bài.", 422,
                _field("activities.period", "range"))
        periods[activity.period] += activity.duration_minutes
    expected_periods = duration // 45
    for period in range(1, expected_periods + 1):
        require(periods[period] == 45, "LESSON_TIME_PERIOD",
                f"Tiết {period} phải đúng 45 phút.", 422, _field("activities.duration_minutes", "period_sum"))

    patterns = {a.pedagogy.pattern for a in activities}
    stages = {stage.upper() for a in activities for stage in a.pedagogy.stages}
    if "GAGNE" in patterns:
        missing = [event for event in GAGNE_EVENTS if event not in stages]
        require(not missing, "LESSON_GAGNE", f"Thiếu sự kiện Gagné: {', '.join(missing)}.", 422,
                _field("activities.pedagogy.stages", "coverage"))
    if "FIVE_E" in patterns:
        missing = [stage for stage in FIVE_E_STAGES if stage not in stages]
        require(not missing, "LESSON_FIVE_E", f"Thiếu giai đoạn 5E: {', '.join(missing)}.", 422,
                _field("activities.pedagogy.stages", "coverage"))
    if "POE" in patterns:
        missing = [stage for stage in POE_STAGES if stage not in stages]
        require(not missing, "LESSON_POE", f"Thiếu bước POE: {', '.join(missing)}.", 422,
                _field("activities.pedagogy.stages", "coverage"))

    covered_demands = set()
    for index, activity in enumerate(activities):
        tiers = sorted(activity.tiers, key=lambda tier: tier.tier)
        require([tier.tier for tier in tiers] == [1, 2, 3], "LESSON_TIERS",
                "Mỗi hoạt động phải có đủ ba mức hỗ trợ.", 422, _field(f"activities.{index}.tiers", "coverage"))
        covered_demands.update(tier.demand for tier in tiers)
        grouped = activity.logistics.group_sizes
        if activity.setting == "IN_CLASS":
            sizes_ok = {
                "SOLO": bool(grouped) and all(size == 1 for size in grouped)
                and sum(grouped) == content.class_size,
                "PAIR": bool(grouped) and all(size == 2 for size in grouped)
                and sum(grouped) == content.class_size,
                "THINK_PAIR_SHARE": bool(grouped) and all(size == 2 for size in grouped)
                and sum(grouped) == content.class_size,
                "TEAM": bool(grouped) and all(2 <= size <= 4 for size in grouped)
                and sum(grouped) == content.class_size,
            }[activity.logistics.mode]
            require(sizes_ok, "LESSON_GROUPS", "Cách chia nhóm không khớp sĩ số lớp.", 422,
                    _field(f"activities.{index}.logistics.group_sizes", "partition"))
        for equipment in activity.logistics.equipment:
            require(not (equipment.scope == "PER_GROUP" and equipment.quantity <= 0), "LESSON_EQUIPMENT",
                    "Thiết bị theo nhóm phải có số lượng dương.", 422,
                    _field(f"activities.{index}.logistics.equipment", "quantity"))
            if equipment.scope == "UNAVAILABLE":
                require(bool(equipment.alternative), "LESSON_EQUIPMENT_ALTERNATIVE",
                        "Thiết bị không có phải nêu phương án thay thế an toàn.", 422,
                        _field(f"activities.{index}.logistics.equipment", "alternative"))
    require(covered_demands == ALL_DEMANDS, "LESSON_DEMAND_COVERAGE",
            "Bài học phải bao phủ đủ bốn mức năng lực.", 422, _field("activities.tiers.demand", "coverage"))

    if concept_packet is not None:
        require(concept_packet.get("concept_id") == content.concept_id, "CONCEPT_GROUNDING_MISSING",
                "Nội dung không khớp gói chương trình đã duyệt.", 422, _field("concept_id", "mismatch"))
        require(concept_packet.get("prerequisites_complete") is not None, "CONCEPT_GROUNDING_MISSING",
                "Gói chương trình thiếu thông tin tiên quyết.", 422, _field("concept_id", "prerequisites_complete"))
    return content


def _bounds(spec):
    lower = int(spec.get("lower", 1))
    upper = int(spec.get("upper", PERIOD_MINUTES))
    lock = spec.get("locked")
    if lock is not None:
        lock = int(lock)
        require(lower <= lock <= upper, TIME_BUDGET_INFEASIBLE,
                "Khoảng thời gian đã khóa không nằm trong giới hạn đã duyệt.", 422,
                _field("activities.duration_minutes", "locked"))
        return [lock]
    require(lower >= 1 and lower <= upper, TIME_BUDGET_INFEASIBLE,
            "Giới hạn thời gian đã duyệt không hợp lệ.", 422,
            _field("activities.duration_minutes", "bounds"))
    return list(range(lower, upper + 1))


def _objective(spec, duration):
    weight = int(spec.get("weight", 1))
    preferred = int(spec.get("preferred", spec.get("lower", 1)))
    return weight * (duration - preferred) * (duration - preferred)


def allocate_period(specs, total=PERIOD_MINUTES):
    specs = list(specs)
    allowed = [_bounds(spec) for spec in specs]
    count = len(specs)
    suffix = [[None] * (total + 1) for _ in range(count + 1)]
    suffix[count][0] = 0
    for index in range(count - 1, -1, -1):
        for remaining in range(total + 1):
            best = None
            for duration in allowed[index]:
                if duration > remaining:
                    continue
                rest = suffix[index + 1][remaining - duration]
                if rest is None:
                    continue
                cost = _objective(specs[index], duration) + rest
                if best is None or cost < best:
                    best = cost
            suffix[index][remaining] = best
    if suffix[0][total] is None:
        fields = [{"field": f"activities.{index}.duration_minutes", "code": "infeasible",
                   "lower": allowed[index][0], "upper": allowed[index][-1]}
                  for index in range(count)]
        raise DomainError(TIME_BUDGET_INFEASIBLE,
                          "Không thể phân bổ đủ thời gian đã duyệt cho tiết học.", 422, fields)
    durations, remaining = [], total
    for index in range(count):
        chosen = None
        for duration in allowed[index]:
            if duration > remaining:
                continue
            rest = suffix[index + 1][remaining - duration]
            if rest is None:
                continue
            if _objective(specs[index], duration) + rest == suffix[index][remaining]:
                chosen = duration
                break
        durations.append(chosen)
        remaining -= chosen
    return durations


def rebalance(activities, duration_minutes):
    in_class = [a for a in activities if a.setting == "IN_CLASS"]
    require(bool(in_class), "LESSON_REBALANCE", "Không có hoạt động trên lớp để cân bằng lại.", 422,
            _field("activities", "min_items"))
    specs = [{"id": a.id, "lower": 1, "upper": duration_minutes, "preferred": a.duration_minutes,
              "locked": a.duration_minutes if a.duration_locked else None, "weight": 1}
             for a in in_class]
    durations = allocate_period(specs, duration_minutes)
    proposal = []
    for activity, minutes in zip(in_class, durations):
        if not activity.duration_locked:
            proposal.append((activity.id, minutes))
    require(bool(proposal), "LESSON_REBALANCE", "Không còn hoạt động nào để cân bằng lại.", 422,
            _field("activities.duration_minutes", "unlocked"))
    return proposal
