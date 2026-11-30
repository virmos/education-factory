from uuid import UUID

from fastapi import APIRouter, Request, Response
from pydantic import AwareDatetime, Field

from .auth import principal
from .evidence import Strict
from khtn.domain.errors import require
from khtn.domain import assignments, student_drafts, student_submissions
from khtn.persistence.commands import execute_command

router = APIRouter(prefix="/api/v1")


class AssignmentCreate(Strict):
    class_id: UUID
    title: str = Field(min_length=3, max_length=200)
    question_ids: list[UUID] = Field(min_length=1, max_length=100)
    start_at: AwareDatetime | None = None
    due_date: AwareDatetime | None = None
    time_limit_minutes: int | None = Field(default=None, gt=0, le=600)
    allow_late_submissions: bool = False
    allow_auto_approval: bool = False


class DraftSave(Strict):
    question_id: UUID
    draft_text: str


class Submit(Strict):
    question_id: UUID
    answer_text: str
    idempotency_key: str
    response_duration_seconds: int | None = Field(default=None, ge=0, le=86400)


@router.post("/assessment/assignments")
def create_assignment(body: AssignmentCreate, request: Request, response: Response):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        payload = body.model_dump(mode="json")
        result = execute_command(c, actor, "ASSIGNMENT_CREATE", request.headers.get("idempotency-key"), payload,
                                 request.state.request_id,
                                 lambda: assignments.create_assignment(c, actor, payload))
    response.status_code = 201
    return result


@router.get("/assessment/assignments")
def list_assignments(request: Request, class_id: UUID | None = None):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        return assignments.list_assignments(c, actor, class_id)


@router.get("/student/assignments")
def student_assignments(request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        return assignments.student_assignments(c, actor)


@router.get("/student/assignments/{assignment_id}")
def student_assignment(assignment_id: UUID, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        return assignments.get_student_assignment(c, actor, assignment_id)


@router.post("/assignments/{assignment_id}/draft")
def save_draft(assignment_id: UUID, body: DraftSave, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        return student_drafts.upsert_draft(c, actor, assignment_id, body.model_dump(mode="json"))


@router.get("/assignments/{assignment_id}/draft")
def read_draft(assignment_id: UUID, question_id: UUID, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        return student_drafts.get_draft(c, actor, assignment_id, question_id)


@router.post("/assignments/{assignment_id}/submit")
def submit(assignment_id: UUID, body: Submit, request: Request, response: Response):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        receipt, status = student_submissions.submit_answer(c, actor, assignment_id, body.model_dump(mode="json"))
    response.status_code = status
    return receipt


@router.get("/assignments/{assignment_id}/status")
def assignment_status(assignment_id: UUID, question_id: UUID, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        from khtn.domain.assessment_common import self_student
        student = self_student(c, actor)
        assignment = assignments.authorize_learner(c, actor.tenant_id, student['id'], assignment_id)
        require(str(question_id) in assignment['question_ids'], 'NOT_FOUND',
                'Câu hỏi không thuộc bài tập này.', 404)
        submission = c.execute(
            "SELECT id FROM student_submissions WHERE tenant_id=%s AND assignment_id=%s AND question_id=%s "
            "AND student_id=(SELECT id FROM students WHERE tenant_id=%s AND user_id=%s)",
            (actor.tenant_id, assignment_id, question_id, actor.tenant_id, actor.user_id),
        ).fetchone()
        if submission is None:
            return {"assignment_id": str(assignment_id), "question_id": str(question_id), "status": "NOT_SUBMITTED",
                    "evaluation": None}
        return student_submissions.submission_status(c, actor, submission["id"])


@router.get("/submissions/{submission_id}")
def submission_status(submission_id: UUID, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        return student_submissions.submission_status(c, actor, submission_id)
