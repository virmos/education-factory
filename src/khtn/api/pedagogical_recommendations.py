from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Request, Response
from pydantic import AwareDatetime, Field, StrictInt

from .auth import principal
from .evidence import Strict
from khtn.application import pedagogical_recommendations
from khtn.persistence.commands import execute_command

router = APIRouter(prefix="/api/v1")
router_v2 = APIRouter(prefix="/api/v2")


class ClassroomProfileWrite(Strict):
    expected_revision: StrictInt = Field(ge=0)
    valid_from: AwareDatetime
    valid_until: AwareDatetime
    school_template_id: UUID | None = None
    school_template_revision: StrictInt | None = Field(default=None, ge=1)
    context: dict


class ClassroomProfileWriteV2(ClassroomProfileWrite):
    class_id: UUID


class RecommendationRequest(Strict):
    class_id: UUID
    concept_id: str = Field(min_length=1, max_length=200)
    curriculum_version: str = Field(min_length=1, max_length=200)
    overrides: dict | None = None


class RecommendationRequestV2(Strict):
    concept_id: str = Field(min_length=1, max_length=200)
    class_id: UUID | None = None
    curriculum_version: str | None = Field(default=None, max_length=200)
    profile_id: UUID | None = None
    profile_revision: StrictInt | None = Field(default=None, ge=1)
    overrides: dict | None = None


class RecommendationConsume(Strict):
    plan_id: UUID | None = None
    choice: Literal["PRIMARY", "FALLBACK"] | None = None


class StrategySwitch(Strict):
    recommendation_id: UUID
    choice: Literal["PRIMARY", "FALLBACK"] = "PRIMARY"


class SwitchSelection(Strict):
    recommendation_id: UUID
    recommendation_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    choice: Literal["PRIMARY", "FALLBACK"]


class SwitchRequestV2(Strict):
    expected_revision: StrictInt = Field(ge=1)
    selection: SwitchSelection


def put_classroom_profile(class_id: UUID, body: ClassroomProfileWrite, request: Request, response: Response):
    actor = principal(request)
    payload = body.model_dump(mode="json")
    payload["class_id"] = str(class_id)
    with request.app.state.db.transaction(actor) as c:
        result = execute_command(c, actor, "CLASSROOM_PROFILE:" + str(class_id),
                                 request.headers.get("idempotency-key"), payload, request.state.request_id,
                                 lambda: pedagogical_recommendations.publish_profile(
                                     c, actor, class_id, payload, body.expected_revision))
    response.status_code = 201
    return result


def get_classroom_profile(class_id: UUID, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        return pedagogical_recommendations.get_profile(c, actor, class_id)


def revoke_classroom_profile(class_id: UUID, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        return execute_command(c, actor, "CLASSROOM_PROFILE_REVOKE:" + str(class_id),
                               request.headers.get("idempotency-key"), {"class_id": str(class_id)},
                               request.state.request_id,
                               lambda: pedagogical_recommendations.revoke_profile(c, actor, class_id))


def create_recommendation(body: RecommendationRequest, request: Request, response: Response):
    actor = principal(request)
    synthetic = request.app.state.settings.mode == "synthetic"
    payload = body.model_dump(mode="json")
    with request.app.state.db.transaction(actor) as c:
        result = execute_command(c, actor, "PEDAGOGICAL_RECOMMENDATION", request.headers.get("idempotency-key"),
                                 payload, request.state.request_id,
                                 lambda: pedagogical_recommendations.recommend(
                                     c, actor, body.class_id, body.concept_id, body.curriculum_version,
                                     body.overrides, synthetic))
    response.status_code = 201
    return result


def create_recommendation_v2(body: RecommendationRequestV2, request: Request, response: Response):
    actor = principal(request)
    synthetic = request.app.state.settings.mode == "synthetic"
    payload = body.model_dump(mode="json")
    with request.app.state.db.transaction(actor) as c:
        result = execute_command(c, actor, "PEDAGOGICAL_RECOMMENDATION", request.headers.get("idempotency-key"),
                                 payload, request.state.request_id,
                                 lambda: pedagogical_recommendations.resolve_and_recommend(
                                     c, actor, body.concept_id, body.class_id, body.curriculum_version,
                                     body.overrides, synthetic, body.profile_id, body.profile_revision))
    response.status_code = 200
    return result


def get_recommendation(recommendation_id: UUID, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        return pedagogical_recommendations.get_recommendation(c, actor, recommendation_id)


def consume_recommendation(recommendation_id: UUID, body: RecommendationConsume, request: Request, response: Response):
    actor = principal(request)
    synthetic = request.app.state.settings.mode == "synthetic"
    payload = body.model_dump(mode="json")
    with request.app.state.db.transaction(actor) as c:
        result = execute_command(c, actor, "RECOMMENDATION_CONSUME:" + str(recommendation_id),
                                 request.headers.get("idempotency-key"), payload, request.state.request_id,
                                 lambda: pedagogical_recommendations.consume(
                                     c, actor, recommendation_id, body.plan_id, body.choice, synthetic))
    response.status_code = 200 if result.get("status") == "CONSUMED" else 202
    return result


def switch_strategy(plan_id: UUID, body: StrategySwitch, request: Request, response: Response):
    actor = principal(request)
    synthetic = request.app.state.settings.mode == "synthetic"
    payload = body.model_dump(mode="json")
    payload["plan_id"] = str(plan_id)
    with request.app.state.db.transaction(actor) as c:
        result = execute_command(c, actor, "LESSON_SWITCH_STRATEGY:" + str(plan_id),
                                 request.headers.get("idempotency-key"), payload, request.state.request_id,
                                 lambda: pedagogical_recommendations.bind_recommendation(
                                     c, actor, plan_id, body.recommendation_id, body.choice,
                                     synthetic=synthetic))
    response.status_code = 202
    return result


def switch_strategy_v2(plan_id: UUID, body: SwitchRequestV2, request: Request, response: Response):
    actor = principal(request)
    synthetic = request.app.state.settings.mode == "synthetic"
    payload = body.model_dump(mode="json")
    payload["plan_id"] = str(plan_id)
    with request.app.state.db.transaction(actor) as c:
        result = execute_command(c, actor, "LESSON_SWITCH_STRATEGY:" + str(plan_id),
                                 request.headers.get("idempotency-key"), payload, request.state.request_id,
                                 lambda: pedagogical_recommendations.bind_recommendation(
                                     c, actor, plan_id, body.selection.recommendation_id,
                                     body.selection.choice, body.expected_revision,
                                     body.selection.recommendation_sha256, synthetic))
    response.status_code = 202
    return {"id": result["id"], "plan_id": result["plan_id"], "state": result["state"],
            "created_at": result["created_at"]}


def list_classroom_profiles(request: Request, class_id: UUID | None = None):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        return pedagogical_recommendations.list_profiles(c, actor, class_id)


def put_classroom_profile_v2(profile_id: UUID, body: ClassroomProfileWriteV2, request: Request, response: Response):
    actor = principal(request)
    payload = body.model_dump(mode="json")
    with request.app.state.db.transaction(actor) as c:
        result = execute_command(c, actor, "CLASSROOM_PROFILE_UPDATE:" + str(profile_id),
                                 request.headers.get("idempotency-key"), payload, request.state.request_id,
                                 lambda: pedagogical_recommendations.update_profile(
                                     c, actor, profile_id, payload, body.expected_revision, body.class_id))
    response.status_code = 200
    return result


def revoke_classroom_profile_v2(profile_id: UUID, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        return execute_command(c, actor, "CLASSROOM_PROFILE_REVOKE:" + str(profile_id),
                               request.headers.get("idempotency-key"), {"profile_id": str(profile_id)},
                               request.state.request_id,
                               lambda: pedagogical_recommendations.revoke_profile_by_id(c, actor, profile_id))


def _common(r):
    r.add_api_route("/classes/{class_id}/classroom-profile", put_classroom_profile, methods=["PUT"])
    r.add_api_route("/classes/{class_id}/classroom-profile", get_classroom_profile, methods=["GET"])
    r.add_api_route("/classes/{class_id}/classroom-profile/revoke", revoke_classroom_profile, methods=["POST"])
    r.add_api_route("/pedagogical-recommendations/{recommendation_id}", get_recommendation, methods=["GET"])
    r.add_api_route("/pedagogical-recommendations/{recommendation_id}/consume",
                    consume_recommendation, methods=["POST"])


def register_v1(r):
    _common(r)
    r.add_api_route("/pedagogical-recommendations", create_recommendation, methods=["POST"])
    r.add_api_route("/lesson-plans/{plan_id}/switch-strategy", switch_strategy, methods=["POST"])


def register_v2(r):
    _common(r)
    r.add_api_route("/pedagogical-recommendations", create_recommendation_v2, methods=["POST"])
    r.add_api_route("/lesson-plans/{plan_id}/switch-strategy", switch_strategy_v2, methods=["POST"])
    r.add_api_route("/classroom-profiles", list_classroom_profiles, methods=["GET"])
    r.add_api_route("/classroom-profiles/{profile_id}", put_classroom_profile_v2, methods=["PUT"])
    r.add_api_route("/classroom-profiles/{profile_id}/revoke", revoke_classroom_profile_v2, methods=["POST"])


register_v1(router)
register_v2(router_v2)
