"""Closed SelectedExecutionSpec compiled at the PRE to generation boundary."""
from __future__ import annotations

import hashlib
import json
from typing import Literal

from pydantic import BaseModel, Field

from .errors import require
from .lesson_contracts import EquipmentScope, GroupMode, Strict

SPEC_VERSION = "selected-execution-v1"
OBSERVATION_MODES = {
    "A": "STUDENT_LAB",
    "B": "TEACHER_DEMO",
    "C": "SIMULATION",
    "D": "WORKED_EXAMPLE",
    "E": "INDIVIDUAL_RETRIEVAL",
    "F": "GROUP_JIGSAW",
}
GROUP_MODE = {"TEAMS": "TEAM", "TEAM": "TEAM", "THINK_PAIR_SHARE": "THINK_PAIR_SHARE",
              "SOLO": "SOLO", "PAIR": "PAIR"}
PER_GROUP_BASIS = {"PER_GROUP"}


class SpecRole(Strict):
    seat: int = Field(ge=1, le=60)
    functions: list[str] = Field(min_length=1, max_length=4)


class SpecGroup(Strict):
    id: str = Field(min_length=1, max_length=20)
    seats: list[int] = Field(min_length=1, max_length=60)
    roles: list[SpecRole] = Field(default_factory=list, max_length=60)


class SpecGrouping(Strict):
    mode: GroupMode
    structure: str = Field(min_length=1, max_length=80)
    layout: str = Field(min_length=1, max_length=80)
    group_sizes: list[int] = Field(min_length=1, max_length=60)
    groups: list[SpecGroup] = Field(default_factory=list, max_length=60)
    roles: list[str] = Field(default_factory=list, max_length=8)
    transition_minutes: int = Field(ge=0, le=45)
    individual_accountability: str = Field(default="", max_length=1000)
    visual_cue: str = Field(default="", max_length=300)
    audible_cue: str = Field(default="", max_length=300)


class SpecResource(Strict):
    resource_id: str = Field(min_length=1, max_length=120)
    scope: EquipmentScope
    quantity: int = Field(ge=0, le=1000)
    total_required: int = Field(ge=0, le=10000)
    available_count: int = Field(ge=0, le=1000000)
    alternative: str | None = Field(default=None, max_length=300)


class SpecSource(Strict):
    recommendation_id: str = Field(min_length=1, max_length=64)
    recommendation_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    annotation_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    policy_version: str = Field(min_length=1, max_length=80)
    policy_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    context_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    profile_revision: int = Field(ge=1)


class SelectedExecutionSpec(Strict):
    schema_version: Literal["selected-execution-v1"] = SPEC_VERSION
    candidate_id: str = Field(min_length=1, max_length=8)
    strategy: str = Field(min_length=1, max_length=80)
    framework: str = Field(min_length=1, max_length=40)
    activity_patterns: list[str] = Field(min_length=1, max_length=8)
    period_totals: list[int] = Field(min_length=1, max_length=2)
    observation_mode: str = Field(min_length=1, max_length=40)
    equipment_tier: str = Field(min_length=1, max_length=60)
    class_size: int = Field(ge=1, le=60)
    duration_minutes: Literal[45, 90]
    grouping: SpecGrouping
    resources: list[SpecResource] = Field(default_factory=list, max_length=30)
    source: SpecSource
    spec_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")


def _canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def payload_without_hash(value):
    data = value.model_dump(mode="json") if isinstance(value, BaseModel) else dict(value)
    data.pop("spec_sha256", None)
    return data


def spec_sha256(value):
    return hashlib.sha256(_canonical(payload_without_hash(value))).hexdigest()


def selected_candidate(record, choice):
    choice = str(choice or "").upper()
    require(choice in {"PRIMARY", "FALLBACK"}, "INVALID_REQUEST",
            "Lựa chọn chiến lược không hợp lệ.", 422)
    if choice == "FALLBACK":
        fallback = record.get("fallback") or {}
        require(fallback.get("status") == "AVAILABLE" and fallback.get("candidate") is not None,
                "FALLBACK_UNAVAILABLE", "Phương án dự phòng không khả dụng.", 409)
        return fallback["candidate"], fallback["resolved_context"]
    return record["primary"], record["resolved_context"]


def _requirements(annotation, candidate_id):
    if not isinstance(annotation, dict):
        return []
    for item in annotation.get("candidate_resources", []):
        if item.get("candidate_id") == candidate_id:
            return item.get("requirements", [])
    return []


def _compile_resources(candidate, context, annotation):
    rules = {item["resource_id"]: item for item in _requirements(annotation, candidate["candidate_id"])}
    groups = candidate.get("grouping", {}).get("groups", [])
    group_count = len(groups)
    full_lab = context.get("equipment_tier") == "FULL_LAB_KITS"
    resources = []
    for required in candidate.get("required_resources", []):
        resource_id, required_count = required["resource_id"], required["required_count"]
        rule = rules.get(resource_id)
        if rule is not None and rule.get("basis") in PER_GROUP_BASIS and group_count:
            scope, quantity = "PER_GROUP", int(rule.get("count", 1))
        elif rule is not None:
            scope, quantity = "WHOLE_CLASS", required_count
        elif full_lab and group_count and required_count >= group_count and required_count % group_count == 0:
            scope, quantity = "PER_GROUP", required_count // group_count
        else:
            scope, quantity = "WHOLE_CLASS", required_count
        resources.append({
            "resource_id": resource_id, "scope": scope, "quantity": quantity,
            "total_required": required_count, "available_count": required.get("available_count", 0),
            "alternative": None,
        })
    return resources


def _compile_grouping(candidate):
    grouping = candidate["grouping"]
    groups = grouping.get("groups", [])
    sizes = [len(item.get("seats", [])) for item in groups]
    roles = list(dict.fromkeys(function for group in groups for role in group.get("roles", [])
                               for function in role.get("functions", [])))
    mode = GROUP_MODE.get(grouping.get("mode", "SOLO"), "SOLO")
    return {
        "mode": mode,
        "structure": grouping.get("structure", mode),
        "layout": grouping.get("layout", "INDIVIDUAL"),
        "group_sizes": sizes,
        "groups": groups,
        "roles": roles,
        "transition_minutes": grouping.get("transition_minutes", 0),
        "individual_accountability": grouping.get("individual_accountability", ""),
        "visual_cue": grouping.get("visual_cue", ""),
        "audible_cue": grouping.get("audible_cue", ""),
    }


def compile_execution_spec(record, choice, annotation=None):
    candidate, resolved = selected_candidate(record, choice)
    context = resolved["context"]
    payload = {
        "schema_version": SPEC_VERSION,
        "candidate_id": candidate["candidate_id"],
        "strategy": candidate["strategy"],
        "framework": candidate["framework"],
        "activity_patterns": list(candidate.get("activity_patterns", [])),
        "period_totals": list(candidate.get("period_totals", [context["duration_minutes"]])),
        "observation_mode": OBSERVATION_MODES.get(candidate["candidate_id"], "NONE"),
        "equipment_tier": context["equipment_tier"],
        "class_size": context["class_size"],
        "duration_minutes": context["duration_minutes"],
        "grouping": _compile_grouping(candidate),
        "resources": _compile_resources(candidate, context, annotation),
        "source": {
            "recommendation_id": str(record["id"]),
            "recommendation_sha256": record["recommendation_sha256"],
            "annotation_sha256": record["annotation_sha256"],
            "policy_version": record["policy_version"],
            "policy_sha256": record["policy_sha256"],
            "context_sha256": resolved["context_sha256"],
            "profile_revision": resolved["profile_revision"],
        },
    }
    payload["spec_sha256"] = spec_sha256(payload)
    return SelectedExecutionSpec.model_validate(payload)


def equipment_for(spec):
    data = spec.model_dump(mode="json") if isinstance(spec, BaseModel) else dict(spec)
    return [{"name": item["resource_id"], "quantity": item["quantity"], "scope": item["scope"],
             "alternative": item.get("alternative")} for item in data["resources"]]


def _field(path, code="mismatch"):
    return [{"field": path, "code": code}]


def _reject(code, message, path):
    require(False, code, message, 422, _field(path))


def _validate_framework(in_class, spec):
    for index, activity in enumerate(in_class):
        pattern = activity.get("pedagogy", {}).get("pattern")
        require(pattern == spec["framework"], "EXECUTION_FRAMEWORK_MISMATCH",
                "Khung sư phạm của hoạt động không khớp chiến lược đã chọn.", 422,
                _field(f"activities.{index}.pedagogy.pattern"))
        activity_spec = activity.get("pedagogy", {}).get("stages", [])
        require(bool(activity_spec), "EXECUTION_FRAMEWORK_MISMATCH",
                "Hoạt động thiếu giai đoạn sư phạm.", 422, _field(f"activities.{index}.pedagogy.stages"))


def _validate_grouping(in_class, spec):
    expected_mode = spec["grouping"]["mode"]
    expected_sizes = list(spec["grouping"]["group_sizes"])
    expected_roles = set(spec["grouping"]["roles"])
    for index, activity in enumerate(in_class):
        logistics = activity.get("logistics", {})
        require(logistics.get("mode") == expected_mode, "EXECUTION_GROUPING_MISMATCH",
                "Cách chia nhóm của hoạt động không khớp chiến lược đã chọn.", 422,
                _field(f"activities.{index}.logistics.mode"))
        require(list(logistics.get("group_sizes", [])) == expected_sizes, "EXECUTION_GROUPING_MISMATCH",
                "Cỡ nhóm của hoạt động không khớp chiến lược đã chọn.", 422,
                _field(f"activities.{index}.logistics.group_sizes"))
        require(set(logistics.get("roles", [])) == expected_roles, "EXECUTION_GROUPING_MISMATCH",
                "Vai trò nhóm của hoạt động không khớp chiến lược đã chọn.", 422,
                _field(f"activities.{index}.logistics.roles"))


def _validate_resources(in_class, spec):
    expected = {item["resource_id"]: (item["scope"], item["quantity"]) for item in spec["resources"]}
    for index, activity in enumerate(in_class):
        actual = {}
        for item in activity.get("logistics", {}).get("equipment", []):
            actual.setdefault(item["name"], (item["scope"], item["quantity"]))
        require(actual == expected, "EXECUTION_RESOURCE_MISMATCH",
                "Thiết bị của hoạt động không khớp chiến lược đã chọn.", 422,
                _field(f"activities.{index}.logistics.equipment"))


def _validate_timing(in_class, spec):
    expected = list(spec["period_totals"])
    total = sum(activity.get("duration_minutes", 0) for activity in in_class)
    require(total == sum(expected), "EXECUTION_TIMING_MISMATCH",
            "Tổng thời gian trên lớp không khớp chiến lược đã chọn.", 422,
            _field("activities.duration_minutes"))
    sums = {}
    for activity in in_class:
        period = activity.get("period")
        sums[period] = sums.get(period, 0) + activity.get("duration_minutes", 0)
    observed = [sums.get(period, 0) for period in range(1, len(expected) + 1)]
    require(observed == expected, "EXECUTION_TIMING_MISMATCH",
            "Phân bổ thời gian theo tiết không khớp chiến lược đã chọn.", 422,
            _field("activities.period"))


def _validate_consumption(in_class, spec):
    grouping = spec["grouping"]
    for index, activity in enumerate(in_class):
        logistics = activity.get("logistics", {})
        require(logistics.get("transition_minutes") == grouping["transition_minutes"],
                "EXECUTION_TIMING_MISMATCH", "Thời gian chuyển bước không khớp đặc tả thực thi.", 422,
                _field(f"activities.{index}.logistics.transition_minutes"))
        require(logistics.get("visual_cue") == grouping["visual_cue"],
                "EXECUTION_GROUPING_MISMATCH", "Tín hiệu thị giác không khớp đặc tả thực thi.", 422,
                _field(f"activities.{index}.logistics.visual_cue"))
        require(logistics.get("audible_cue") == grouping["audible_cue"],
                "EXECUTION_GROUPING_MISMATCH", "Tín hiệu âm thanh không khớp đặc tả thực thi.", 422,
                _field(f"activities.{index}.logistics.audible_cue"))
        text = f"{activity.get('content', '')} {activity.get('pedagogy', {}).get('rationale', '')}"
        require(spec["observation_mode"] in text, "EXECUTION_SPEC_MISMATCH",
                "Chế độ quan sát không được thể hiện trong hoạt động.", 422,
                _field(f"activities.{index}.content"))
        require(all(pattern in text for pattern in spec["activity_patterns"]), "EXECUTION_SPEC_MISMATCH",
                "Mẫu hoạt động không được thể hiện trong hoạt động.", 422,
                _field(f"activities.{index}.pedagogy.rationale"))
        require(grouping["layout"] in text, "EXECUTION_GROUPING_MISMATCH",
                "Bố trí lớp không được thể hiện trong hoạt động.", 422,
                _field(f"activities.{index}.pedagogy.rationale"))
        require(grouping["individual_accountability"] in text, "EXECUTION_GROUPING_MISMATCH",
                "Trách nhiệm cá nhân không được thể hiện trong hoạt động.", 422,
                _field(f"activities.{index}.pedagogy.rationale"))


def _validate_binding(payload, spec):
    metadata = payload.get("recommendation_metadata")
    if not isinstance(metadata, dict):
        _reject("EXECUTION_BINDING_MISMATCH", "Nội dung thiếu liên kết thẻ gợi ý.", "recommendation_metadata")
    selection = metadata.get("selection") or {}
    require(str(selection.get("recommendation_id")) == spec["source"]["recommendation_id"],
            "EXECUTION_BINDING_MISMATCH", "Mã thẻ gợi ý không khớp đặc tả thực thi.", 422,
            _field("recommendation_metadata.selection.recommendation_id"))
    require(selection.get("recommendation_sha256") == spec["source"]["recommendation_sha256"],
            "EXECUTION_BINDING_MISMATCH", "Mã băm thẻ gợi ý không khớp đặc tả thực thi.", 422,
            _field("recommendation_metadata.selection.recommendation_sha256"))
    require(metadata.get("candidate_id") == spec["candidate_id"]
            and metadata.get("strategy") == spec["strategy"],
            "EXECUTION_BINDING_MISMATCH", "Phương án của nội dung không khớp đặc tả thực thi.", 422,
            _field("recommendation_metadata.candidate_id"))


def _anchor_to_policy(spec, expected):
    require(spec["grouping"] == expected["grouping"], "EXECUTION_GROUPING_MISMATCH",
            "Đặc tả thực thi không khớp cách chia nhóm đã được chính sách chọn.", 422,
            _field("spec.grouping"))
    require(spec["resources"] == expected["resources"], "EXECUTION_RESOURCE_MISMATCH",
            "Đặc tả thực thi không khớp thiết bị đã được chính sách chọn.", 422,
            _field("spec.resources"))
    require(spec["period_totals"] == expected["period_totals"]
            and spec["duration_minutes"] == expected["duration_minutes"]
            and spec["class_size"] == expected["class_size"],
            "EXECUTION_TIMING_MISMATCH", "Đặc tả thực thi không khớp thời lượng đã được chính sách chọn.", 422,
            _field("spec.period_totals"))
    require(spec["candidate_id"] == expected["candidate_id"]
            and spec["strategy"] == expected["strategy"]
            and spec["framework"] == expected["framework"]
            and spec["observation_mode"] == expected["observation_mode"]
            and spec["activity_patterns"] == expected["activity_patterns"]
            and spec["source"] == expected["source"],
            "EXECUTION_BINDING_MISMATCH", "Đặc tả thực thi không khớp thẻ gợi ý đã duyệt.", 422,
            _field("spec.source"))
    require(spec["equipment_tier"] == expected["equipment_tier"], "EXECUTION_SPEC_INVALID",
            "Đặc tả thực thi không khớp bối cảnh đã duyệt.", 422, _field("spec.equipment_tier"))


def validate_execution_spec(content, spec, record=None, choice=None, annotation=None):
    payload = content.model_dump(mode="json") if isinstance(content, BaseModel) else dict(content)
    spec = spec.model_dump(mode="json") if isinstance(spec, BaseModel) else dict(spec)
    require(spec_sha256(spec) == spec.get("spec_sha256"), "EXECUTION_SPEC_INVALID",
            "Mã băm của đặc tả thực thi không hợp lệ.", 422, _field("spec_sha256"))
    if record is not None:
        expected = compile_execution_spec(record, choice or payload.get("recommendation_metadata", {})
                                          .get("selection", {}).get("choice"), annotation).model_dump(mode="json")
        _anchor_to_policy(spec, expected)
    require(payload.get("class_size") == spec["class_size"]
            and payload.get("duration_minutes") == spec["duration_minutes"],
            "EXECUTION_SPEC_INVALID", "Sĩ số hoặc thời lượng nội dung không khớp đặc tả thực thi.", 422,
            _field("class_size"))
    in_class = [activity for activity in payload.get("activities", [])
                if activity.get("setting") == "IN_CLASS"]
    require(bool(in_class), "EXECUTION_SPEC_MISMATCH", "Không có hoạt động trên lớp để kiểm chứng.", 422,
            _field("activities"))
    _validate_framework(in_class, spec)
    _validate_grouping(in_class, spec)
    _validate_resources(in_class, spec)
    _validate_timing(in_class, spec)
    _validate_consumption(in_class, spec)
    _validate_binding(payload, spec)
    return spec
