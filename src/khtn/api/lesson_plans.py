from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Request, Response
from pydantic import Field, StrictBool

from .auth import principal
from .evidence import Strict
from khtn.application import lesson_assessments, lesson_exports
from khtn.domain import lesson_planner
from khtn.domain.errors import require
from khtn.domain.lesson_contracts import EditRequest, GenerateRequest, ReviewRequest
from khtn.persistence.commands import execute_command

router = APIRouter(prefix="/api/v1")


class AssessmentLinkRequest(Strict):
    activity_id: UUID
    question_id: UUID
    rubric_id: UUID
    rubric_version: int = Field(ge=1)
    snapshot_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")


class ExportRequest(Strict):
    revision: int = Field(ge=1)
    format: Literal["DOCX", "PDF"] = "DOCX"


class SelectionV2(Strict):
    recommendation_id: UUID
    recommendation_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    choice: Literal["PRIMARY", "FALLBACK"]


class GenerateRequestV2(GenerateRequest):
    selection: SelectionV2


class ReviewRequestV2(Strict):
    expected_revision: int = Field(ge=1)
    content_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    checks: dict[str, StrictBool] = Field(default_factory=dict)



@router.get("/lesson-curriculum")
def curriculum(request: Request, concept_id: str | None = None, include_synthetic: bool = False):
    actor = principal(request)
    synthetic = request.app.state.settings.mode == "synthetic" and include_synthetic
    with request.app.state.db.transaction(actor) as c:
        if concept_id:
            from khtn.domain.lesson_curriculum import load_concept

            versions = c.execute(
                """SELECT p.version,p.status FROM lesson_curriculum_packets p
                   JOIN lesson_curriculum_concepts cc ON cc.version=p.version
                   WHERE cc.concept_id=%s AND (p.status='PUBLISHED' OR (%s AND p.status='INTERNAL_DRAFT'))
                   AND p.valid_from<=now() AND now()<p.valid_until ORDER BY p.version""",
                (concept_id, synthetic),
            ).fetchall()
            require(len(versions) >= 1, "CONCEPT_GROUNDING_MISSING", "Không tìm thấy gói chương trình.", 422)
            version = versions[0]["version"]
            concept = load_concept(c, version, concept_id, allow_draft=synthetic)
            return {"concept_id": concept_id, "curriculum_version": version, "title": concept.get("title"),
                    "status": versions[0]["status"], "concept": concept}
        rows = c.execute(
            """SELECT DISTINCT cc.concept_id, cc.title, cc.version, p.status FROM lesson_curriculum_concepts cc
               JOIN lesson_curriculum_packets p ON p.version=cc.version
               WHERE (p.status='PUBLISHED' OR (%s AND p.status='INTERNAL_DRAFT'))
               AND p.valid_from<=now() AND now()<p.valid_until
               ORDER BY cc.title, cc.concept_id""",
            (synthetic,),
        ).fetchall()
        return {"items": [{"concept_id": row["concept_id"], "title": row["title"],
                           "curriculum_version": row["version"], "status": row["status"]} for row in rows]}


@router.post("/lesson-plans")
def create_plan(body: GenerateRequest, request: Request, response: Response):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        payload = body.model_dump(mode="json")
        result = execute_command(c, actor, "LESSON_GENERATE", request.headers.get("idempotency-key"), payload,
                                 request.state.request_id,
                                 lambda: lesson_planner.create_plan(c, actor, payload,
                                                                    request.app.state.settings.mode == "synthetic"))
    response.status_code = 202
    return result


@router.get("/lesson-plans")
def list_plans(request: Request, class_id: UUID | None = None, q: str | None = None,
               status: Literal["GENERATING", "DRAFT", "IN_REVIEW", "APPROVED", "ARCHIVED", "FAILED"] | None = None,
               duration: int | None = None,
               sort: Literal["updated_asc", "updated_desc", "title_asc", "title_desc"] = "updated_desc",
               offset: int = 0, limit: int = 25):
    actor = principal(request)
    if duration is not None:
        require(duration in {45, 90}, "INVALID_REQUEST", "Thời lượng chỉ nhận 45 hoặc 90 phút.", 422,
                [{"field": "query.duration", "code": "literal_error"}])
    with request.app.state.db.transaction(actor) as c:
        return lesson_planner.list_plans(c, actor, class_id, q, status, duration, sort, offset, limit)


@router.get("/lesson-plans/{plan_id}")
def get_plan(plan_id: UUID, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        return lesson_planner.get_plan(c, actor, plan_id)


@router.put("/lesson-plans/{plan_id}")
def edit_plan(plan_id: UUID, body: EditRequest, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        payload = body.model_dump(mode="json")
        return execute_command(c, actor, "LESSON_EDIT:" + str(plan_id), request.headers.get("idempotency-key"),
                               payload, request.state.request_id,
                               lambda: lesson_planner.save_edit(c, actor, plan_id, payload,
                                                                request.app.state.settings.mode == "synthetic"))


@router.post("/lesson-plans/{plan_id}/submit")
def submit(plan_id: UUID, request: Request, expected_revision: int):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        return execute_command(c, actor, "LESSON_SUBMIT:" + str(plan_id), request.headers.get("idempotency-key"),
                               {"expected_revision": expected_revision}, request.state.request_id,
                               lambda: lesson_planner.submit_review(c, actor, plan_id, expected_revision))


@router.post("/lesson-plans/{plan_id}/review")
def review(plan_id: UUID, body: ReviewRequest, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        payload = body.model_dump(mode="json")
        return execute_command(c, actor, "LESSON_REVIEW:" + str(plan_id), request.headers.get("idempotency-key"),
                               payload, request.state.request_id,
                               lambda: lesson_planner.review(c, actor, plan_id, payload))


@router.get("/lesson-plans/{plan_id}/assessment-candidates")
def assessment_candidates(plan_id: UUID, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        return lesson_assessments.candidates(c, actor, plan_id)


@router.post("/lesson-plans/{plan_id}/assessment-links")
def link_assessment(plan_id: UUID, body: AssessmentLinkRequest, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        payload = body.model_dump(mode="json")
        return execute_command(c, actor, "LESSON_LINK:" + str(plan_id), request.headers.get("idempotency-key"),
                               payload, request.state.request_id,
                               lambda: lesson_assessments.link(c, actor, plan_id, payload,
                                                               request.app.state.settings.mode == "synthetic"))


@router.post("/lesson-plans/{plan_id}/assessment-links/clear")
def clear_assessment(plan_id: UUID, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        return execute_command(c, actor, "LESSON_UNLINK:" + str(plan_id), request.headers.get("idempotency-key"),
                               {"plan_id": str(plan_id)}, request.state.request_id,
                               lambda: lesson_assessments.clear(c, actor, plan_id,
                                                                request.app.state.settings.mode == "synthetic"))


@router.post("/lesson-plans/{plan_id}/exports")
def create_export(plan_id: UUID, body: ExportRequest, request: Request, response: Response):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        payload = body.model_dump(mode="json")
        result = execute_command(c, actor, "LESSON_EXPORT:" + str(plan_id), request.headers.get("idempotency-key"),
                                 payload, request.state.request_id,
                                 lambda: lesson_exports.create_export(c, actor, plan_id, payload))
    response.status_code = 202
    return result


@router.get("/lesson-plans/{plan_id}/exports")
def list_exports(plan_id: UUID, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        return lesson_exports.list_exports(c, actor, plan_id)


@router.get("/lesson-plans/{plan_id}/exports/{manifest_id}/download")
def download_export(plan_id: UUID, manifest_id: UUID, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        artifact, filename, media = lesson_exports.download(c, actor, plan_id, manifest_id)
    return Response(content=artifact, media_type=media,
                    headers={"Content-Disposition": f'attachment; filename="{filename}"',
                             "X-Artifact-SHA256": __import__("hashlib").sha256(artifact).hexdigest()})


router_v2 = APIRouter(prefix="/api/v2")


@router_v2.post("/lesson-plans")
def create_bound_plan(body: GenerateRequestV2, request: Request, response: Response):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        payload = body.model_dump(mode="json")
        result = execute_command(c, actor, "LESSON_GENERATE_BOUND", request.headers.get("idempotency-key"),
                                 payload, request.state.request_id,
                                 lambda: lesson_planner.create_bound_plan(
                                     c, actor, payload, request.app.state.settings.mode == "synthetic"))
    response.status_code = 202
    return result


@router_v2.post("/lesson-plans/{plan_id}/review")
def review_v2(plan_id: UUID, body: ReviewRequestV2, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        payload = body.model_dump(mode="json")
        return execute_command(c, actor, "LESSON_REVIEW_V2:" + str(plan_id),
                               request.headers.get("idempotency-key"), payload, request.state.request_id,
                               lambda: lesson_planner.review_v2(c, actor, plan_id, payload))


@router_v2.get("/lesson-plans/{plan_id}/projection")
def get_projection_v2(plan_id: UUID, request: Request, revision: int | None = None):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        return lesson_planner.plan_projection(c, actor, plan_id, revision)
