from typing import Literal
from uuid import UUID
from fastapi import APIRouter, Request, Query
from fastapi.responses import Response
import hashlib
from khtn.application.worksheets import prepare_worksheet, render_material
from pydantic import Field
from .auth import principal
from .evidence import Strict
from khtn.domain import curriculum, instruction
from khtn.domain.errors import require
from khtn.governance.authorization import authorize_processing
from khtn.persistence.commands import execute_command

router = APIRouter(prefix='/api/v1')


class CandidateRun(Strict):
    class_id: UUID
    student_id: UUID
    attempt_id: UUID
    target_concept: str = Field(min_length=1, max_length=80)
    lookback_days: int = Field(default=60, ge=1, le=365)


class CandidateDecision(Strict):
    expected_version: int = Field(ge=1)
    decision: Literal['SELECT', 'DISMISS', 'ABSTAIN']
    reason: str = Field(default='', max_length=300)


class CheckCreate(Strict):
    run_id: UUID
    candidate_id: UUID
    purpose: Literal['EXPLORATORY_GROUP', 'EXPLORATORY_PRACTICE', 'TARGETED_PRACTICE']
    template_id: str | None = Field(default=None, max_length=100)


class CheckTransition(Strict):
    expected_version: int = Field(ge=1)


class Attendance(Strict):
    student_id: UUID
    status: Literal['PRESENT', 'ABSENT', 'NOT_ADMINISTERED']


class Administer(CheckTransition):
    attendance: list[Attendance] = Field(min_length=1, max_length=1)


class ItemReview(Strict):
    item_id: str = Field(min_length=1, max_length=100)
    outcome: Literal['UNDERSTANDS', 'DIFFICULTY', 'NEUTRAL']
    recorded_answer: str = Field(default='', max_length=500)
    note: str = Field(default='', max_length=300)
    evidence_id: UUID | None = None


class Review(CheckTransition):
    item_reviews: list[ItemReview] = Field(default_factory=list, max_length=20)


class Support(CheckTransition):
    reason: str = Field(min_length=1, max_length=300)


class Exit(CheckTransition):
    outcome: Literal['UNDERSTANDS', 'DIFFICULTY', 'NEUTRAL']
    recorded_answer: str = Field(default='', max_length=500)


@router.post('/candidate-runs')
def create_run(body: CandidateRun, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        authorize_processing(c, actor, request.app.state.settings, 'school-instruction', body.class_id)
        payload = body.model_dump(mode='json')
        return execute_command(c, actor, 'CANDIDATE_RUN_CREATE', request.headers.get('idempotency-key'), payload, request.state.request_id,
                               lambda: curriculum.create_run(c, actor, payload, request.app.state.settings.mode == 'synthetic'))


@router.get('/candidate-runs/{run_id}')
def get_run(run_id: UUID, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        run = curriculum.get_run(c, actor, run_id)
        authorize_processing(c, actor, request.app.state.settings, 'school-instruction', UUID(run['class_id']))
        return run


@router.post('/candidate-runs/{run_id}/candidates/{candidate_id}/decision')
def decision(run_id: UUID, candidate_id: UUID, body: CandidateDecision, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        run = c.execute('SELECT class_id FROM candidate_runs WHERE tenant_id=%s AND id=%s', (actor.tenant_id, run_id)).fetchone()
        require(bool(run), 'NOT_FOUND', 'Không tìm thấy lượt đối chiếu.', 404)
        authorize_processing(c, actor, request.app.state.settings, 'school-instruction', run['class_id'])
        payload = body.model_dump(mode='json')
        return execute_command(c, actor, 'CANDIDATE_DECISION:'+str(candidate_id), request.headers.get('idempotency-key'), payload, request.state.request_id,
                               lambda: curriculum.decide(c, actor, run_id, candidate_id, body.expected_version, body.decision, body.reason))


@router.post('/instructional-checks')
def create_check(body: CheckCreate, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        run = c.execute('SELECT class_id FROM candidate_runs WHERE tenant_id=%s AND id=%s', (actor.tenant_id, body.run_id)).fetchone()
        require(bool(run), 'NOT_FOUND', 'Không tìm thấy lượt đối chiếu.', 404)
        authorize_processing(c, actor, request.app.state.settings, 'school-instruction', run['class_id'])
        payload = body.model_dump(mode='json')
        return execute_command(c, actor, 'CHECK_CREATE', request.headers.get('idempotency-key'), payload, request.state.request_id,
                               lambda: instruction.create_check(c, actor, payload, request.app.state.settings.mode == 'synthetic'))


@router.get('/instructional-checks/{check_id}')
def get_check(check_id: UUID, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        check = instruction.get_check(c, actor, check_id, request.app.state.settings.mode == 'synthetic')
        authorize_processing(c, actor, request.app.state.settings, 'school-instruction', UUID(check['class_id']))
        return check


@router.post('/instructional-checks/{check_id}/approve')
def approve(check_id: UUID, body: CheckTransition, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        row = instruction._check_row(c, actor, check_id)
        authorize_processing(c, actor, request.app.state.settings, 'school-instruction', row['class_id'])
        return execute_command(c, actor, 'CHECK_APPROVE:'+str(check_id), request.headers.get('idempotency-key'), body.model_dump(mode='json'), request.state.request_id,
                               lambda: instruction.approve(c, actor, check_id, body.expected_version))


@router.post('/instructional-checks/{check_id}/administer')
def administer(check_id: UUID, body: Administer, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        row = instruction._check_row(c, actor, check_id)
        authorize_processing(c, actor, request.app.state.settings, 'school-instruction', row['class_id'])
        payload = body.model_dump(mode='json')
        return execute_command(c, actor, 'CHECK_ADMINISTER:'+str(check_id), request.headers.get('idempotency-key'), payload, request.state.request_id,
                               lambda: instruction.administer(c, actor, check_id, body.expected_version, payload['attendance']))


@router.post('/instructional-checks/{check_id}/review')
def review(check_id: UUID, body: Review, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        row = instruction._check_row(c, actor, check_id)
        authorize_processing(c, actor, request.app.state.settings, 'school-instruction', row['class_id'])
        payload = body.model_dump(mode='json')
        return execute_command(c, actor, 'CHECK_REVIEW:'+str(check_id), request.headers.get('idempotency-key'), payload, request.state.request_id,
                               lambda: instruction.review(c, actor, check_id, body.expected_version, payload['item_reviews']))


@router.post('/instructional-checks/{check_id}/support')
def support(check_id: UUID, body: Support, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        row = instruction._check_row(c, actor, check_id)
        authorize_processing(c, actor, request.app.state.settings, 'school-instruction', row['class_id'])
        payload = body.model_dump(mode='json')
        return execute_command(c, actor, 'CHECK_SUPPORT:'+str(check_id), request.headers.get('idempotency-key'), payload, request.state.request_id,
                               lambda: instruction.support_candidate(c, actor, check_id, body.expected_version, body.reason))


@router.post('/instructional-checks/{check_id}/exit')
def exit_ticket(check_id: UUID, body: Exit, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        row = instruction._check_row(c, actor, check_id)
        authorize_processing(c, actor, request.app.state.settings, 'school-instruction', row['class_id'])
        payload = body.model_dump(mode='json')
        return execute_command(c, actor, 'CHECK_EXIT:'+str(check_id), request.headers.get('idempotency-key'), payload, request.state.request_id,
                               lambda: instruction.exit_ticket(c, actor, check_id, body.expected_version, payload))


@router.get('/instructional-checks/{check_id}/worksheet')
def worksheet(check_id: UUID, request: Request,
              version: int = Query(ge=1), audience: Literal['student', 'teacher'] = 'student'):
    actor = principal(request)
    settings = request.app.state.settings
    with request.app.state.db.transaction(actor) as c:
        snapshot, template_id = prepare_worksheet(c, actor, check_id, version, settings)
    artifact = render_material(snapshot, template_id, audience, synthetic=settings.mode == 'synthetic')
    return Response(artifact, media_type='text/html; charset=utf-8', headers={
        'Content-Disposition': f'attachment; filename="khtn-{check_id}-{audience}.html"',
        'X-Artifact-SHA256': hashlib.sha256(artifact).hexdigest(),
    })
