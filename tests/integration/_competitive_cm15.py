from __future__ import annotations

from collections.abc import Callable

from khtn.domain.errors import DomainError
from khtn.domain.pedagogical_recommendations import (
    LEVELS,
    SourceActivity,
    accommodate,
    assign_variant,
    build_variants,
    preview_variants,
    recommend_level,
)

SOURCE = SourceActivity(
    objective_id="KHTN8.CHEM.MASS_CONSERVATION",
    objective_text="Vận dụng định luật bảo toàn khối lượng.",
    source_revision=4,
    maximum_ticks=100,
    answer_key=("Khối lượng được bảo toàn.",),
)
LEARNERS = ("stu-001", "stu-002")


def _reject(call, code):
    try:
        call()
    except DomainError as error:
        assert error.code == code, (error.code, code)
        return
    raise AssertionError(f"expected rejection {code}")


def _three_levels():
    variants = build_variants(SOURCE)
    assert tuple(variants) == LEVELS
    scaffolds = {variants[level].scaffold for level in LEVELS}
    assert len(scaffolds) == len(LEVELS)
    for level in LEVELS:
        assert variants[level].answer_key == SOURCE.answer_key
        assert variants[level].answer_key_hidden is True
        assert variants[level].maximum_ticks == SOURCE.maximum_ticks
    assert variants["EASY"].hints > variants["STANDARD"].hints > variants["STRETCH"].hints
    _reject(
        lambda: build_variants(SOURCE, {"EASY": {"objective_text": "Mục tiêu khác"}}),
        "VARIANT_OBJECTIVE_CHANGED",
    )
    control = build_variants(SOURCE, {"EASY": {"hints": 4}})
    assert control["EASY"].hints == 4 and control["EASY"].objective_id == SOURCE.objective_id


def _objective_preserved():
    variants = build_variants(SOURCE)
    for level in LEVELS:
        variant = variants[level]
        assert variant.objective_id == SOURCE.objective_id
        assert variant.objective_text == SOURCE.objective_text
        assert variant.source_revision == SOURCE.source_revision
    _reject(
        lambda: build_variants(SOURCE, {"STRETCH": {"source_revision": 99}}),
        "VARIANT_OBJECTIVE_CHANGED",
    )
    preview = preview_variants(variants)
    assert [item["level"] for item in preview] == list(LEVELS)
    assert all(item["source_revision"] == SOURCE.source_revision for item in preview)
    assert all(item["answer_key_hidden"] for item in preview)


def _unknown_mastery():
    _reject(lambda: recommend_level(None), "MASTERY_EVIDENCE_REQUIRED")
    _reject(lambda: recommend_level({"band": "UNKNOWN", "evidence_id": "ev-0"}),
            "MASTERY_EVIDENCE_REQUIRED")
    _reject(lambda: recommend_level({"band": "PROFICIENT"}), "MASTERY_EVIDENCE_REQUIRED")
    assert recommend_level({"band": "EMERGING", "evidence_id": "ev-1"}) == "EASY"
    assert recommend_level({"band": "PROFICIENT", "evidence_id": "ev-2"}) == "STANDARD"
    assert recommend_level({"band": "MASTERED", "evidence_id": "ev-3"}) == "STRETCH"


def _accommodation():
    variant = build_variants(SOURCE)["STANDARD"]
    updated = accommodate(variant, time_allowance_minutes=20, reading="SIMPLIFIED")
    assert updated.time_allowance_minutes == 20 and updated.reading == "SIMPLIFIED"
    assert updated.objective_id == variant.objective_id
    assert updated.objective_text == variant.objective_text
    assert updated.source_revision == variant.source_revision
    assert updated.maximum_ticks == variant.maximum_ticks
    _reject(lambda: accommodate(variant, objective_text="Mục tiêu khác"), "ACCOMMODATION_UNSUPPORTED")
    _reject(lambda: accommodate(variant), "ACCOMMODATION_EMPTY")
    control = accommodate(variant, hints=2)
    assert control.hints == 2 and control.objective_text == variant.objective_text


def _variant_assign():
    variant = build_variants(SOURCE)["EASY"]
    _reject(lambda: assign_variant(variant, LEARNERS, approved_by=""), "ASSIGNMENT_NOT_APPROVED")
    _reject(
        lambda: assign_variant(variant, LEARNERS + LEARNERS, approved_by="teacher-khtn"),
        "ASSIGNMENT_DUPLICATE_LEARNER",
    )
    _reject(lambda: assign_variant(variant, (), approved_by="teacher-khtn"), "ASSIGNMENT_NO_LEARNERS")
    receipt = assign_variant(variant, LEARNERS, approved_by="teacher-khtn", approved_at="2026-09-13T00:00:00+07:00")
    assert receipt["level"] == "EASY"
    assert receipt["objective_id"] == SOURCE.objective_id
    assert receipt["source_revision"] == SOURCE.source_revision
    assert receipt["learner_ids"] == sorted(LEARNERS)
    assert receipt["answer_key_hidden"] is True


CASES: dict[str, Callable[[], None]] = {
    "three_levels": _three_levels,
    "objective_preserved": _objective_preserved,
    "unknown_mastery": _unknown_mastery,
    "accommodation": _accommodation,
    "variant_assign": _variant_assign,
}
