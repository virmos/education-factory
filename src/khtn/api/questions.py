from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Request, Response
from pydantic import Field

from .auth import principal
from .evidence import Strict
from khtn.application import assessment_blueprints
from khtn.domain import assessment_authoring
from khtn.domain.blueprint_selection import (
    BLUEPRINT_INCOMPLETE,
    BLUEPRINT_READY,
    ITEM_TYPES,
    bank_reference,
    build_blueprint,
)
from khtn.domain.errors import require
from khtn.governance.acceptance import digest
from khtn.persistence.commands import execute_command

router = APIRouter(prefix="/api/v1")


class ChoiceOption(Strict):
    id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,40}$")
    text: str = Field(min_length=1, max_length=500)


class Misconception(Strict):
    code: str = Field(pattern=r"^[A-Z0-9_]+$")
    name: str = Field(min_length=3, max_length=100)
    deduction_guideline: str = Field(max_length=500)


class ScoreLevel(Strict):
    id: str = Field(pattern=r'^[A-Za-z0-9_-]{1,100}$')
    ticks: int = Field(ge=0, strict=True)
    description: str = Field(min_length=1,max_length=1000)
    evidence_condition: Literal['SUPPORT','CONTRADICTION','OMISSION']


class ScoringComponent(Strict):
    id: str = Field(pattern=r'^[A-Za-z0-9_-]{1,100}$')
    ticks: int = Field(gt=0, strict=True)
    description: str = Field(min_length=1,max_length=1000)
    evaluator_kind: Literal['SEMANTIC_RUBRIC','EXACT_MATCH','NUMERIC_WITH_UNIT','SYMBOLIC_RESTRICTED']
    target: str | None = None
    target_value: str | float | None = None
    target_unit: str | None = None
    unit_dimension: str | None = Field(default=None, max_length=40)
    abs_tolerance: str | float | None = None
    rel_tolerance: str | float | None = None


class RubricCriterion(Strict):
    concept_id: str | None = Field(default=None, min_length=1, max_length=200)
    mapping_version: int | None = Field(default=None, gt=0)
    skill_id: str | None = Field(default=None, min_length=1, max_length=100)
    id: str = Field(pattern=r"^crit_[A-Za-z0-9_-]+$")
    name: str = Field(min_length=3, max_length=120)
    max_points: float = Field(ge=0.5, le=50.0)
    description: str = Field(min_length=5, max_length=1000)
    benchmark_exemplars: list[str] = Field(min_length=1)
    misconception_codes: list[str] = Field(default_factory=list)
    evaluator_kind: Literal["HUMAN_ONLY", "EXACT_MATCH", "NUMERIC_WITH_UNIT", "SYMBOLIC_RESTRICTED", "SEMANTIC_RUBRIC", "HYBRID_COMPONENTS"] | None = None
    score_basis: Literal['COMPONENTS', 'ORDINAL_LEVEL'] | None = None
    score_levels: list[ScoreLevel] | None = Field(default=None, min_length=1, max_length=64)
    components: list[ScoringComponent] | None = Field(default=None, min_length=1, max_length=64)
    target: str | None = Field(default=None, max_length=2000)
    target_value: float | str | None = None
    target_unit: str | None = Field(default=None, max_length=40)
    target_quantity: str | None = Field(default=None, min_length=1, max_length=200)
    abs_tolerance: str | float | None = None
    rel_tolerance: str | float | None = None
    unit_required: bool | None = None
    unit_dimension: str | None = Field(default=None, max_length=40)
    conversion_table_version: str | None = Field(default=None, max_length=80)
    tick_scale: int | None = Field(default=None, gt=0, le=100000)
    maximum_ticks: int | None = Field(default=None, gt=0, le=100000000)
    allowed_tick_values: list[int] | None = None
    item_type: Literal["MCQ", "TRUE_FALSE", "SHORT_ANSWER"] | None = None
    choices: list[ChoiceOption] | None = None


class Rubric(Strict):
    criteria: list[RubricCriterion] = Field(min_length=1)
    misconceptions: list[Misconception] = Field(default_factory=list)
    tick_scale: int | None = Field(default=None,gt=0,le=100000)
    maximum_ticks: int | None = Field(default=None,gt=0)
    credit_allocation_policy: Literal['INDEPENDENT_CRITERIA','EXCLUSIVE_EVIDENCE'] | None = None


class QuestionCreate(Strict):
    concept_id: str = Field(min_length=3)
    title: str = Field(min_length=3, max_length=200)
    prompt: str = Field(min_length=10, max_length=10000)
    expected_outcome: str = Field(min_length=5)
    difficulty_level: Literal["FOUNDATIONAL", "STANDARD", "ADVANCED"]
    rubric: Rubric


class QuestionUpdate(QuestionCreate):
    pass


class BlueprintCell(Strict):
    item_type: Literal["MCQ", "TRUE_FALSE", "SHORT_ANSWER"]
    concept_id: str = Field(min_length=3, max_length=200)
    count: int = Field(gt=0, le=200)


class BlueprintCreate(Strict):
    class_id: UUID
    title: str = Field(min_length=3, max_length=200)
    cells: list[BlueprintCell] = Field(min_length=1, max_length=20)
    demand: Literal["FOUNDATIONAL", "STANDARD", "ADVANCED"] | None = None


class BlueprintPublish(Strict):
    expected_revision: int = Field(ge=1)


class BlueprintClone(Strict):
    title: str | None = Field(default=None, min_length=3, max_length=200)


def _admit_proposal_rubric(body, request):
    if any(c.evaluator_kind in {'SEMANTIC_RUBRIC', 'HYBRID_COMPONENTS'} for c in body.rubric.criteria):
        require(request.app.state.settings.assessment_proposal_scoring_enabled,
                'SCORING_PROPOSALS_DISABLED', 'Tính năng tiêu chí ngữ nghĩa chưa được bật.', 403)


@router.post("/questions")
def create_question(body: QuestionCreate, request: Request, response: Response):
    _admit_proposal_rubric(body, request)
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        payload = body.model_dump(mode="json")
        result = execute_command(c, actor, "QUESTION_CREATE", request.headers.get("idempotency-key"), payload,
                                 request.state.request_id,
                                 lambda: assessment_authoring.create_question(c, actor, payload))
    response.status_code = 201
    return result


@router.get("/questions")
def list_questions(request: Request, concept_id: str | None = None,
                   status: Literal["DRAFT", "ACTIVE", "ARCHIVED"] | None = None,
                   offset: int = 0, limit: int = 50):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        return assessment_authoring.list_questions(c, actor, concept_id, status, offset, limit)


@router.get("/questions/{question_id}")
def get_question(question_id: UUID, request: Request, version: int | None = None):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        return assessment_authoring.get_question(c, actor, question_id, version)


@router.put("/questions/{question_id}")
def update_question(question_id: UUID, body: QuestionUpdate, request: Request):
    _admit_proposal_rubric(body, request)
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        payload = body.model_dump(mode="json")
        return execute_command(c, actor, "QUESTION_UPDATE:" + str(question_id),
                               request.headers.get("idempotency-key"), payload, request.state.request_id,
                               lambda: assessment_authoring.update_question(c, actor, question_id, payload))


@router.get("/assessment-blueprints/bank")
def blueprint_bank(request: Request, concept_id: str | None = None,
                   item_type: Literal["MCQ", "TRUE_FALSE", "SHORT_ANSWER"] | None = None,
                   demand: Literal["FOUNDATIONAL", "STANDARD", "ADVANCED"] | None = None,
                   offset: int = 0, limit: int = 40):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        return assessment_blueprints.query_bank(c, actor, concept_id=concept_id, item_type=item_type,
                                                demand=demand, offset=offset, limit=limit)


@router.get("/assessment-blueprints/item-types")
def blueprint_item_types(request: Request):
    principal(request)
    return assessment_blueprints.item_type_contract()


@router.post("/assessment-blueprints")
def create_blueprint(body: BlueprintCreate, request: Request, response: Response):
    actor = principal(request)
    key = request.headers.get("idempotency-key")
    raw = body.model_dump(mode="json")
    payload = {**raw, "idempotency_key": key, "payload_hash": digest(raw)}
    with request.app.state.db.transaction(actor) as c:
        result = execute_command(c, actor, "BLUEPRINT_CREATE", key, raw, request.state.request_id,
                                 lambda: assessment_blueprints.create_blueprint(c, actor, payload))
    response.status_code = 201
    return result


@router.get("/assessment-blueprints/{blueprint_id}")
def get_blueprint(blueprint_id: UUID, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        return assessment_blueprints.get_blueprint(c, actor, blueprint_id)


@router.post("/assessment-blueprints/{blueprint_id}/publish")
def publish_blueprint(blueprint_id: UUID, body: BlueprintPublish, request: Request, response: Response):
    actor = principal(request)
    key = request.headers.get("idempotency-key")
    payload = body.model_dump(mode="json")
    with request.app.state.db.transaction(actor) as c:
        result = execute_command(c, actor, "BLUEPRINT_PUBLISH:" + str(blueprint_id), key, payload,
                                 request.state.request_id,
                                 lambda: assessment_blueprints.publish_blueprint(c, actor, blueprint_id,
                                                                                 body.expected_revision))
    response.status_code = 201
    return result


@router.post("/assessment-blueprints/{blueprint_id}/clone")
def clone_blueprint(blueprint_id: UUID, body: BlueprintClone, request: Request, response: Response):
    actor = principal(request)
    key = request.headers.get("idempotency-key")
    raw = body.model_dump(mode="json")
    payload = {**raw, "idempotency_key": key, "payload_hash": digest(raw)}
    with request.app.state.db.transaction(actor) as c:
        result = execute_command(c, actor, "BLUEPRINT_CLONE:" + str(blueprint_id), key, raw,
                                 request.state.request_id,
                                 lambda: assessment_blueprints.clone_blueprint(c, actor, blueprint_id, payload))
    response.status_code = 201
    return result
