from __future__ import annotations

import copy
import json
from collections.abc import Callable

from khtn.domain.assessment_authoring import (
    derived_total_score,
    export_rubric,
    import_rubric,
    learner_question_view,
    revise_rubric,
    rubric_maximum_ticks,
    teacher_answer_key,
)
from khtn.domain.errors import DomainError
from khtn.domain.scoring_contract import sum_ticks

KEY_FIELDS = ("target", "target_value", "target_unit", "benchmark_exemplars", "allowed_tick_values",
              "answer_key")

QUESTION = {"id": "q-cm09", "prompt": "Giải thích định luật bảo toàn khối lượng.",
            "expected_outcome": "Nêu và vận dụng được định luật.", "difficulty_level": "STANDARD"}


def _criterion(criterion_id, max_points, maximum_ticks, allowed):
    return {"id": criterion_id, "name": f"Tiêu chí {criterion_id}", "max_points": max_points,
            "description": "Mô tả đủ dài cho tiêu chí chấm điểm", "benchmark_exemplars": ["Mẫu đạt"],
            "tick_scale": 100, "maximum_ticks": maximum_ticks, "allowed_tick_values": list(allowed),
            "evaluator_kind": "HUMAN_ONLY", "target": f"đáp án bí mật {criterion_id}"}


def _document(maximum_ticks=200):
    return {"tick_scale": 100, "maximum_ticks": maximum_ticks,
            "criteria": [_criterion("crit_a", 1.0, 100, [0, 50, 100]),
                         _criterion("crit_b", 1.0, 100, [0, 50, 100])]}


def _four_component_document(maximum_ticks=200):
    return {"tick_scale": 100, "maximum_ticks": maximum_ticks,
            "criteria": [_criterion(f"crit_{index}", 0.5, 50, [0, 50]) for index in range(4)]}


def _rejected(callback, code):
    try:
        callback()
    except DomainError as error:
        assert error.status == 422, error.status
        assert error.code == code, error.code
        return error
    raise AssertionError(f"expected DomainError {code}")


def _teacher_key_control(rubric):
    key = teacher_answer_key(QUESTION, rubric)
    assert [item["id"] for item in key["criteria"]] == [item["id"] for item in rubric["criteria"]]
    for item in key["criteria"]:
        assert item["allowed_tick_values"] == sorted(set(item["allowed_tick_values"]))
        assert item["allowed_tick_values"][-1] == item["maximum_ticks"]


def _partial_ticks():
    document = _four_component_document()
    rubric = import_rubric(document)
    assert rubric["maximum_ticks"] == 200
    assert rubric_maximum_ticks(rubric["criteria"]) == 200
    awarded = [50, 50, 0, 0]
    assert sum_ticks(awarded) == 100
    assert derived_total_score(awarded, 100) == 1.0
    assert derived_total_score([50, 50, 50, 50], 100) == 2.0
    diverging = _four_component_document(maximum_ticks=150)
    _rejected(lambda: import_rubric(diverging), "RUBRIC_TICKS")
    _teacher_key_control(rubric)


def _total_mismatch():
    mismatched = _document(maximum_ticks=150)
    _rejected(lambda: import_rubric(mismatched), "RUBRIC_TICKS")
    skewed = _criterion("crit_b", 1.0, 75, [0, 75])
    inconsistent = {"tick_scale": 100, "maximum_ticks": 100, "criteria": [skewed]}
    _rejected(lambda: import_rubric(inconsistent), "RUBRIC_TICKS")
    control = import_rubric(_document(maximum_ticks=200))
    assert control["maximum_ticks"] == 200
    _teacher_key_control(control)


def _key_denial():
    document = _four_component_document()
    document["criteria"][0]["answer_key"] = "đáp án riêng tư"
    rubric = import_rubric(document)
    assert rubric["criteria"][0]["allowed_tick_values"] == [0, 50]
    assert rubric["criteria"][0]["benchmark_exemplars"] == ["Mẫu đạt"]
    assert rubric["criteria"][0]["answer_key"] == "đáp án riêng tư"
    view = learner_question_view(QUESTION, rubric)
    rendered = json.dumps(view, ensure_ascii=False, sort_keys=True)
    for field in KEY_FIELDS:
        assert field not in rendered, field
    for item in view["criteria"]:
        assert set(item) == {"id", "name", "description", "max_points", "tick_scale", "maximum_ticks"}
    _teacher_key_control(rubric)


def _rubric_version():
    rubric = import_rubric(_document())
    assert rubric["version"] == 1
    revised = revise_rubric(rubric, export_rubric(rubric))
    assert revised["version"] == 2
    assert rubric["version"] == 1
    assert export_rubric(revised)["version"] == 2
    bad = _document()
    bad["version"] = 0
    _rejected(lambda: import_rubric(bad), "RUBRIC_VERSION")
    _teacher_key_control(rubric)


def _rubric_import_export():
    original = _document(maximum_ticks=200)
    imported = import_rubric(original)
    edited = export_rubric(imported)
    edited["criteria"][1] = _criterion("crit_b", 1.5, 150, [0, 50, 100, 150])
    edited["maximum_ticks"] = 250
    reordered = import_rubric(edited)
    exported = export_rubric(reordered)
    assert [item["id"] for item in exported["criteria"]] == ["crit_a", "crit_b"]
    assert [item["maximum_ticks"] for item in exported["criteria"]] == [100, 150]
    assert [item["allowed_tick_values"] for item in exported["criteria"]] == [[0, 50, 100], [0, 50, 100, 150]]
    assert exported["tick_scale"] == 100
    assert exported["version"] == imported["version"]
    assert original == _document(maximum_ticks=200)
    _rejected(lambda: export_rubric({"version": 1}), "RUBRIC")
    _teacher_key_control(reordered)


def _malformed_rubric_import():
    missing_id = {"tick_scale": 100, "maximum_ticks": 100,
                  "criteria": [{"name": "Thiếu mã", "max_points": 1.0, "description": "Mô tả đủ dài",
                                "benchmark_exemplars": ["Mẫu"], "tick_scale": 100, "maximum_ticks": 100,
                                "allowed_tick_values": [0, 100]}]}
    snapshot = copy.deepcopy(missing_id)
    _rejected(lambda: import_rubric(missing_id), "RUBRIC_CRITERION_ID")
    assert missing_id == snapshot
    inconsistent = _document(maximum_ticks=150)
    inconsistent_snapshot = copy.deepcopy(inconsistent)
    _rejected(lambda: import_rubric(inconsistent), "RUBRIC_TICKS")
    assert inconsistent == inconsistent_snapshot
    control = import_rubric(_document(maximum_ticks=200))
    _teacher_key_control(control)


CASES: dict[str, Callable[[], None]] = {
    "partial_ticks": _partial_ticks,
    "total_mismatch": _total_mismatch,
    "key_denial": _key_denial,
    "rubric_version": _rubric_version,
    "rubric_import_export": _rubric_import_export,
    "malformed_rubric_import": _malformed_rubric_import,
}
