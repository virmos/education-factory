"""Verified classroom-context validation and canonical hashing (Proposed026)."""
from __future__ import annotations

import copy
import hashlib
from datetime import datetime

from .errors import require
from .lesson_contracts import canonical_bytes

ROOM_LAYOUTS = ("MOVABLE_DESKS", "FIXED_ROWS", "LAB_BENCHES")
EQUIPMENT_TIERS = ("FULL_LAB_KITS", "TEACHER_DEMO_ONLY", "NO_EQUIPMENT_DIGITAL_ONLY")
PACES = ("FAST", "STANDARD", "NEEDS_SUPPORT")
LEARNER_VARIANCES = ("HOMOGENEOUS", "HIGH_VARIANCE_WIDE_GAP")
PRIOR_KNOWLEDGE = ("UNKNOWN", "NOVICE", "FAMILIAR")
ATTENTION = ("STANDARD", "SHORT_SEGMENTS")
NOISE = ("STANDARD", "QUIET_ONLY")
CAPABILITY_FIELDS = ("projector", "board", "internet", "offline_simulation", "printed_sources")
REQUIRED_FIELDS = ("class_size", "duration_minutes", "room_layout", "seat_blocks", "movement_allowed",
                   "equipment_tier", "inventory", "projector", "board", "internet", "offline_simulation",
                   "printed_sources", "pace", "learner_variance", "prior_knowledge", "attention", "noise")
ALLOWED_FIELDS = REQUIRED_FIELDS
FIELD_ORDER = REQUIRED_FIELDS
INVENTORY_FIELDS = ("resource_id", "count", "unit", "verified_at")


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _field(name, code="invalid"):
    return [{"field": name, "code": code}]


def _valid_timestamp(value):
    if not isinstance(value, str) or not value.strip():
        return False
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return False
    return True


def _validate_inventory(inventory):
    require(isinstance(inventory, list) and len(inventory) <= 100, "CONTEXT_INVALID",
            "Danh mục thiết bị không hợp lệ.", 422, _field("inventory"))
    seen = set()
    for index, item in enumerate(inventory):
        field = f"inventory.{index}"
        require(isinstance(item, dict), "CONTEXT_INVALID", "Thiết bị không hợp lệ.", 422, _field(field))
        require(set(item) == set(INVENTORY_FIELDS), "CONTEXT_INVALID", "Thiết bị thiếu hoặc thừa trường.", 422,
                _field(field))
        resource_id = item["resource_id"]
        require(isinstance(resource_id, str) and resource_id.strip() and len(resource_id) <= 200,
                "CONTEXT_INVALID", "Mã thiết bị không hợp lệ.", 422, _field(field + ".resource_id"))
        require(resource_id not in seen, "CONTEXT_INVALID", "Mã thiết bị bị trùng.", 422,
                _field(field + ".resource_id"))
        seen.add(resource_id)
        require(_is_int(item["count"]) and 0 <= item["count"] <= 1000, "CONTEXT_INVALID",
                "Số lượng thiết bị không hợp lệ.", 422, _field(field + ".count"))
        require(isinstance(item["unit"], str) and item["unit"].strip() and len(item["unit"]) <= 200,
                "CONTEXT_INVALID", "Đơn vị thiết bị không hợp lệ.", 422, _field(field + ".unit"))
        require(_valid_timestamp(item["verified_at"]), "CONTEXT_INVALID",
                "Dấu thời gian xác minh không hợp lệ.", 422, _field(field + ".verified_at"))


def validate_context(context):
    require(isinstance(context, dict), "CONTEXT_INVALID", "Bối cảnh lớp học không hợp lệ.", 422)
    unknown = sorted(set(context) - set(ALLOWED_FIELDS))
    require(not unknown, "CONTEXT_INVALID", "Bối cảnh lớp học có trường không được phép.", 422,
            [{"field": field, "code": "unknown"} for field in unknown])
    for field in REQUIRED_FIELDS:
        require(field in context, "CONTEXT_INVALID", "Bối cảnh lớp học thiếu trường bắt buộc.", 422,
                _field(field, "required"))
    class_size = context["class_size"]
    require(_is_int(class_size) and 1 <= class_size <= 60, "CONTEXT_INVALID",
            "Sĩ số lớp phải là số nguyên từ 1 đến 60.", 422, _field("class_size"))
    require(_is_int(context["duration_minutes"]) and context["duration_minutes"] in (45, 90), "CONTEXT_INVALID",
            "Thời lượng phải là 45 hoặc 90 phút.", 422, _field("duration_minutes"))
    require(context["room_layout"] in ROOM_LAYOUTS, "CONTEXT_INVALID", "Bố trí phòng học không hợp lệ.", 422,
            _field("room_layout"))
    require(isinstance(context["movement_allowed"], bool), "CONTEXT_INVALID",
            "Cờ di chuyển phải là boolean.", 422, _field("movement_allowed"))
    require(context["room_layout"] != "FIXED_ROWS" or context["movement_allowed"] is False,
            "CONTEXT_CONTRADICTION", "Phòng xếp hàng cố định không thể cho phép di chuyển.", 422,
            [{"field": "movement_allowed", "code": "contradiction"}])
    require(context["equipment_tier"] in EQUIPMENT_TIERS, "CONTEXT_INVALID",
            "Mức thiết bị không hợp lệ.", 422, _field("equipment_tier"))
    blocks = context["seat_blocks"]
    require(isinstance(blocks, list) and 1 <= len(blocks) <= 60, "CONTEXT_INVALID",
            "Khối chỗ ngồi không hợp lệ.", 422, _field("seat_blocks"))
    require(all(_is_int(value) and 1 <= value <= 60 for value in blocks), "CONTEXT_INVALID",
            "Mỗi khối chỗ ngồi phải từ 1 đến 60.", 422, _field("seat_blocks"))
    require(sum(blocks) == class_size, "CONTEXT_INVALID", "Tổng khối chỗ ngồi phải bằng sĩ số.", 422,
            [{"field": "seat_blocks", "code": "sum"}])
    _validate_inventory(context["inventory"])
    for field, allowed in (("pace", PACES), ("learner_variance", LEARNER_VARIANCES),
                           ("prior_knowledge", PRIOR_KNOWLEDGE), ("attention", ATTENTION), ("noise", NOISE)):
        require(context[field] in allowed, "CONTEXT_INVALID", "Giá trị bối cảnh không hợp lệ.", 422, _field(field))
    for field in CAPABILITY_FIELDS:
        require(isinstance(context[field], bool), "CONTEXT_INVALID",
                "Cờ thiết bị phải là boolean.", 422, _field(field))
    return copy.deepcopy(context)


def context_sha256(context):
    return hashlib.sha256(canonical_bytes(context)).hexdigest()
