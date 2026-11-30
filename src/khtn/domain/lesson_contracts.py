"""Closed typed schemas for lesson authoring, matching the 024 projection checks."""
from __future__ import annotations

import hashlib
import json
from typing import Annotated, Literal, Union
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, model_validator


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


Demand = Literal["NHAN_BIET", "THONG_HIEU", "VAN_DUNG", "VAN_DUNG_CAO"]
Pattern = Literal["FIVE_E", "GAGNE", "DIRECT_INSTRUCTION", "POE"]
GroupMode = Literal["SOLO", "PAIR", "THINK_PAIR_SHARE", "TEAM"]
EquipmentScope = Literal["PER_GROUP", "WHOLE_CLASS", "UNAVAILABLE"]

FIVE_E_STAGES = ["ENGAGE", "EXPLORE", "EXPLAIN", "ELABORATE", "EVALUATE"]
GAGNE_EVENTS = ["ATTENTION", "OBJECTIVES", "RECALL", "PRESENT", "GUIDANCE", "PRACTICE",
                "FEEDBACK", "ASSESS", "TRANSFER"]


class Equipment(Strict):
    name: str = Field(min_length=1, max_length=120)
    quantity: int = Field(ge=0, le=1000)
    scope: EquipmentScope
    alternative: str | None = Field(default=None, max_length=300)


class Pedagogy(Strict):
    pattern: Pattern
    stages: list[str] = Field(min_length=1, max_length=9)
    rationale: str = Field(min_length=1, max_length=2000)
    steps: list[str] = Field(min_length=1, max_length=12)
    cognitive_load: str = Field(min_length=1, max_length=1000)
    dual_coding: str | None = Field(default=None, max_length=500)
    worked_example: str | None = Field(default=None, max_length=500)
    retrieval: str | None = Field(default=None, max_length=500)
    omission_rationale: str | None = Field(default=None, max_length=500)


class Logistics(Strict):
    mode: GroupMode
    group_sizes: list[int] = Field(default_factory=list, max_length=60)
    roles: list[str] = Field(default_factory=list, max_length=8)
    equipment: list[Equipment] = Field(default_factory=list, max_length=30)
    setup_minutes: int = Field(ge=0, le=45)
    transition_minutes: int = Field(ge=0, le=45)
    cleanup_minutes: int = Field(ge=0, le=45)
    visual_cue: str = Field(min_length=1, max_length=300)
    audible_cue: str | None = Field(default=None, max_length=300)
    safety: str = Field(min_length=1, max_length=1000)


class Tier(Strict):
    tier: Literal[1, 2, 3]
    demand: Demand
    prompt: str = Field(min_length=3, max_length=2000)
    hints: list[str] = Field(default_factory=list, max_length=5)
    expected_evidence: str = Field(min_length=3, max_length=1000)

    @model_validator(mode="after")
    def tier1_has_hint(self):
        if self.tier == 1 and not self.hints:
            raise ValueError("Tier 1 requires at least one hint")
        return self


class Activity(Strict):
    id: UUID
    order: int = Field(ge=1, le=18)
    setting: Literal["IN_CLASS", "OUTSIDE_CLASS"]
    period: int | None = Field(default=None, ge=1, le=2)
    duration_minutes: int = Field(ge=1, le=45)
    duration_locked: bool
    title: str = Field(min_length=3, max_length=200)
    stage: str = Field(min_length=1, max_length=40)
    content: str = Field(min_length=5, max_length=4000)
    expected_product: str = Field(min_length=1, max_length=1000)
    objectives: list[str] = Field(min_length=1, max_length=6)
    pedagogy: Pedagogy
    logistics: Logistics
    tiers: list[Tier] = Field(min_length=3, max_length=3)


class Objectives(Strict):
    knowledge: list[str] = Field(min_length=1, max_length=6)
    competencies: list[str] = Field(min_length=1, max_length=6)
    qualities: list[str] = Field(min_length=1, max_length=6)


class AssessmentLink(Strict):
    activity_id: UUID
    question_id: UUID
    rubric_id: UUID
    rubric_version: int = Field(ge=1)
    snapshot_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")


class PlanContent(Strict):
    schema_version: Literal["lesson-content-v1"] = "lesson-content-v1"
    title: str = Field(min_length=1, max_length=200)
    concept_id: str = Field(min_length=1, max_length=120)
    curriculum_version: str = Field(min_length=1, max_length=80)
    duration_minutes: Literal[45, 90]
    class_size: int = Field(ge=1, le=60)
    objectives: Objectives
    activities: list[Activity] = Field(min_length=4, max_length=18)
    assessment_links: list[AssessmentLink] = Field(default_factory=list)
    notes: str = Field(default="", max_length=2000)


class GenerateRequest(Strict):
    concept_id: str = Field(min_length=1, max_length=120)
    curriculum_version: str = Field(min_length=1, max_length=80)
    class_id: UUID
    title: str = Field(min_length=1, max_length=200)
    duration_minutes: Literal[45, 90] = 45
    class_size: int = Field(ge=1, le=60)
    pattern: Pattern = "FIVE_E"
    notes: str = Field(default="", max_length=2000)


class EditRequest(Strict):
    expected_revision: int = Field(ge=1)
    content: "PlanContentInput"


class RecommendationSelection(Strict):
    recommendation_id: UUID
    recommendation_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    choice: Literal["PRIMARY", "FALLBACK"]


class RecommendationMetadata(Strict):
    schema_version: Literal["pre-selection-v1"] = "pre-selection-v1"
    selection: RecommendationSelection
    candidate_id: str = Field(min_length=1, max_length=8)
    strategy: str = Field(min_length=1, max_length=80)
    policy_version: str = Field(min_length=1, max_length=80)
    policy_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    context: dict
    score: int = Field(ge=0, le=400)
    reasons: list[dict] = Field(min_length=2, max_length=2)
    recommendation_record: dict
    selection_status: Literal["AS_RECOMMENDED", "TEACHER_MODIFIED"]
    override_reason: str = Field(default="", max_length=1000)


class PlanContentV2(PlanContent):
    schema_version: Literal["lesson-content-v2"] = "lesson-content-v2"
    recommendation_metadata: RecommendationMetadata


PlanContentInput = Annotated[Union[PlanContent, PlanContentV2], Field(discriminator="schema_version")]
EditRequest.model_rebuild()
_CONTENT_ADAPTER = TypeAdapter(PlanContentInput)


def parse_plan_content(payload):
    return _CONTENT_ADAPTER.validate_python(payload)


def content_recommendation_id(content):
    metadata = getattr(content, "recommendation_metadata", None)
    return metadata.selection.recommendation_id if metadata is not None else None


def recommendation_metadata(record, choice, selection_status="AS_RECOMMENDED", override_reason=""):
    if choice == "FALLBACK":
        chosen = record["fallback"]["candidate"]
        context = record["fallback"]["resolved_context"]
    else:
        chosen = record["primary"]
        context = record["resolved_context"]
    return RecommendationMetadata(
        selection=RecommendationSelection(recommendation_id=UUID(str(record["id"])),
                                          recommendation_sha256=record["recommendation_sha256"], choice=choice),
        candidate_id=chosen["candidate_id"], strategy=chosen["strategy"],
        policy_version=record["policy_version"], policy_sha256=record["policy_sha256"],
        context=context, score=chosen["score"], reasons=chosen["reasons"],
        recommendation_record=record, selection_status=selection_status, override_reason=override_reason)


def bind_content(content, record, choice, selection_status="AS_RECOMMENDED", override_reason=""):
    payload = content.model_dump(mode="json") if isinstance(content, BaseModel) else dict(content)
    payload["schema_version"] = "lesson-content-v2"
    payload["recommendation_metadata"] = recommendation_metadata(
        record, choice, selection_status, override_reason).model_dump(mode="json")
    return PlanContentV2.model_validate(payload)


class ReviewRequest(Strict):
    expected_revision: int = Field(ge=1)
    decision: Literal["APPROVE", "REJECT"]
    reason: str = Field(default="", max_length=1000)
    checks: dict[str, bool] = Field(default_factory=dict)
    content_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")


def canonical_bytes(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def content_hash(content) -> str:
    payload = content.model_dump(mode="json") if isinstance(content, BaseModel) else content
    return hashlib.sha256(canonical_bytes(payload)).hexdigest()
