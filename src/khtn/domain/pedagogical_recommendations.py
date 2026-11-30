"""Differentiated instructional variants that keep one shared objective and source."""

import math
from dataclasses import dataclass, replace

from .errors import require

LEVELS = ("EASY", "STANDARD", "STRETCH")
READING_MODES = ("SIMPLIFIED", "SOURCE")
LEVEL_PROFILE = {
    "EASY": {"scaffold": "WORKED_EXAMPLE", "hints": 3, "practice_items": 4,
             "time_allowance_minutes": 15, "reading": "SIMPLIFIED"},
    "STANDARD": {"scaffold": "GUIDED_PRACTICE", "hints": 1, "practice_items": 3,
                 "time_allowance_minutes": 12, "reading": "SOURCE"},
    "STRETCH": {"scaffold": "INDEPENDENT_TRANSFER", "hints": 0, "practice_items": 2,
                "time_allowance_minutes": 10, "reading": "SOURCE"},
}
MASTERY_MAP = {
    "EMERGING": "EASY",
    "DEVELOPING": "EASY",
    "PROFICIENT": "STANDARD",
    "MASTERED": "STRETCH",
    "ADVANCED": "STRETCH",
}
ACCOMMODATION_FIELDS = frozenset({"hints", "practice_items", "time_allowance_minutes", "reading"})
IMMUTABLE_FIELDS = ("objective_id", "objective_text", "source_revision", "maximum_ticks", "answer_key")


@dataclass(frozen=True)
class SourceActivity:
    objective_id: str
    objective_text: str
    source_revision: int
    maximum_ticks: int
    answer_key: tuple = ()


@dataclass(frozen=True)
class Variant:
    level: str
    objective_id: str
    objective_text: str
    source_revision: int
    maximum_ticks: int
    scaffold: str
    hints: int
    practice_items: int
    time_allowance_minutes: int
    reading: str
    answer_key: tuple
    answer_key_hidden: bool = True
    scaffold_text: str = ""
    hint_texts: tuple = ()
    practice_texts: tuple = ()


def _validated_source(source):
    require(getattr(source, "objective_id", ""), "OBJECTIVE_REQUIRED", "Thiếu mục tiêu gốc.", 422)
    require(getattr(source, "objective_text", ""), "OBJECTIVE_REQUIRED", "Thiếu nội dung mục tiêu.", 422)
    require(isinstance(source.source_revision, int) and source.source_revision > 0,
            "SOURCE_REVISION_REQUIRED", "Thiếu phiên bản nguồn.", 422)
    require(isinstance(source.maximum_ticks, int) and source.maximum_ticks > 0,
            "MAXIMUM_TICKS_REQUIRED", "Thiếu thang điểm tối đa.", 422)


def build_variants(source, adjustments=None):
    _validated_source(source)
    adjustments = adjustments or {}
    variants = {}
    for level in LEVELS:
        require(level not in adjustments or isinstance(adjustments[level], dict),
                "VARIANT_ADJUSTMENT_INVALID", "Điều chỉnh biến thể không hợp lệ.", 422)
        merged = dict(LEVEL_PROFILE[level])
        for field, value in (adjustments.get(level) or {}).items():
            require(field not in IMMUTABLE_FIELDS or value == getattr(source, field),
                    "VARIANT_OBJECTIVE_CHANGED", "Biến thể không được đổi mục tiêu hoặc nguồn.", 422)
            require(field in merged, "VARIANT_FIELD_UNKNOWN", "Trường biến thể không được hỗ trợ.", 422)
            merged[field] = value
        variants[level] = Variant(
            level=level,
            objective_id=source.objective_id,
            objective_text=source.objective_text,
            source_revision=source.source_revision,
            maximum_ticks=source.maximum_ticks,
            answer_key=tuple(source.answer_key),
            **merged,
        )
    return variants


def preview_variants(variants):
    return [
        {
            "level": variant.level,
            "objective_id": variant.objective_id,
            "objective_text": variant.objective_text,
            "source_revision": variant.source_revision,
            "maximum_ticks": variant.maximum_ticks,
            "scaffold": variant.scaffold,
            "hints": variant.hints,
            "practice_items": variant.practice_items,
            "time_allowance_minutes": variant.time_allowance_minutes,
            "reading": variant.reading,
            "scaffold_text": variant.scaffold_text,
            "hint_texts": list(variant.hint_texts),
            "practice_texts": list(variant.practice_texts),
            "answer_key_hidden": variant.answer_key_hidden,
        }
        for variant in (variants[level] for level in LEVELS)
    ]


def recommend_level(mastery):
    require(isinstance(mastery, dict), "MASTERY_EVIDENCE_REQUIRED",
            "Cần bằng chứng trước khi chọn độ khó.", 409)
    band = mastery.get("band")
    require(band is not None and band != "UNKNOWN", "MASTERY_EVIDENCE_REQUIRED",
            "Chưa có quan sát; không mặc định là chưa đạt.", 409)
    require(bool(mastery.get("evidence_id")), "MASTERY_EVIDENCE_REQUIRED",
            "Bằng chứng chọn độ khó phải được định danh.", 409)
    require(band in MASTERY_MAP, "MASTERY_BAND_UNKNOWN", "Mức thành thạo không được hỗ trợ.", 422)
    return MASTERY_MAP[band]


def _validate_accommodation(field, value):
    if field in {"hints", "practice_items"}:
        require(isinstance(value, int) and not isinstance(value, bool) and value >= 0,
                "ACCOMMODATION_BOUNDS", "Số lượng hỗ trợ phải là số nguyên không âm.", 422,
                [{"field": field, "code": "range"}])
    elif field == "time_allowance_minutes":
        require(isinstance(value, (int, float)) and not isinstance(value, bool)
                and math.isfinite(float(value)) and float(value) > 0,
                "ACCOMMODATION_DURATION", "Thời lượng hỗ trợ phải là số hữu hạn dương.", 422,
                [{"field": field, "code": "finite"}])
    elif field == "reading":
        require(value in READING_MODES, "ACCOMMODATION_READING", "Chế độ đọc không được hỗ trợ.", 422,
                [{"field": field, "code": "enum"}])


def accommodate(variant, **changes):
    require(isinstance(variant, Variant), "VARIANT_REQUIRED", "Thiếu biến thể.", 422)
    require(bool(changes), "ACCOMMODATION_EMPTY", "Chưa chọn hỗ trợ tiếp cận.", 422)
    for field in changes:
        require(field in ACCOMMODATION_FIELDS, "ACCOMMODATION_UNSUPPORTED",
                "Hạng mục hỗ trợ không được phép.", 422)
        _validate_accommodation(field, changes[field])
    updated = replace(variant, **changes)
    require(
        all(getattr(updated, field) == getattr(variant, field) for field in IMMUTABLE_FIELDS),
        "ACCOMMODATION_OBJECTIVE_CHANGED",
        "Hỗ trợ tiếp cận không được đổi mục tiêu hoặc nguồn.",
        422,
    )
    return updated


def assign_variant(variant, learner_ids, *, approved_by, approved_at=None):
    require(isinstance(variant, Variant), "VARIANT_REQUIRED", "Thiếu biến thể.", 422)
    require(bool(approved_by), "ASSIGNMENT_NOT_APPROVED",
            "Giáo viên phải duyệt bản xem trước trước khi giao.", 409)
    require(bool(learner_ids), "ASSIGNMENT_NO_LEARNERS", "Chưa chọn học sinh.", 422)
    normalized = [str(item) for item in learner_ids]
    require(len(set(normalized)) == len(normalized), "ASSIGNMENT_DUPLICATE_LEARNER",
            "Danh sách học sinh bị trùng.", 422)
    require(variant.objective_id and variant.source_revision > 0, "SOURCE_REVISION_REQUIRED",
            "Thiếu liên kết mục tiêu/nguồn.", 422)
    return {
        "level": variant.level,
        "objective_id": variant.objective_id,
        "objective_text": variant.objective_text,
        "source_revision": variant.source_revision,
        "maximum_ticks": variant.maximum_ticks,
        "learner_ids": sorted(normalized),
        "approved_by": str(approved_by),
        "approved_at": approved_at,
        "answer_key_hidden": True,
    }
