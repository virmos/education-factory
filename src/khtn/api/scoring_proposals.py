"""Explicit teacher-only proposal commands; drafts cannot publish grades."""

from uuid import UUID
from typing import Literal

from fastapi import APIRouter, Query, Request
from pydantic import Field

from khtn.api.auth import principal
from khtn.api.evidence import Strict
from khtn.application.scoring_packets import _submission, read_packet, _digest
from khtn.application.scoring_validation import VALIDATOR_VERSION
from khtn.application.scoring_admission import admit_configuration, schedule_proposal
from khtn.domain.errors import require
from khtn.domain.assessment_common import require_teacher
from khtn.domain.scope import authorize_class
from khtn.persistence.commands import execute_command
from khtn.application.proposal_decisions import decision_context, publish_decision

router = APIRouter(prefix="/api/v2/assessment-proposal-runs")


class ProposalRunCreate(Strict):
    submission_id: UUID
    expected_answer_revision: str = Field(min_length=1, max_length=100)


class CriterionDecision(Strict):
    criterion_id: str = Field(min_length=1, max_length=100)
    score_ticks: int = Field(ge=0, strict=True)
    evidence_action: Literal['GROUNDED', 'UNAVAILABLE']
    evidence_quote: str | None = Field(default=None, max_length=20000)
    reasoning: str = Field(min_length=5, max_length=2000)


class ProposalDecision(Strict):
    expected_packet_sha256: str = Field(pattern='^[a-f0-9]{64}$')
    expected_revision: int = Field(ge=0, strict=True)
    criteria: list[CriterionDecision] = Field(min_length=1, max_length=64)
    feedback: str = Field(min_length=5, max_length=5000)
    reason: str = Field(min_length=5, max_length=500)


@router.post('/{run_id}/decision')
def decide(run_id: UUID, body: ProposalDecision, request: Request):
    actor = principal(request)
    key = request.headers.get('Idempotency-Key')
    raw = body.model_dump(mode='json')
    with request.app.state.db.transaction(actor) as c:
        # Current permission and packet checks apply even to cached commands.
        decision_context(c, actor, run_id)
        return execute_command(c, actor, 'PROPOSAL_DECISION:' + str(run_id), key, raw,
            request.state.request_id,
            lambda: publish_decision(c, actor, run_id, raw, request.state.request_id, key))


@router.post("", status_code=202)
def create_run(body: ProposalRunCreate, request: Request):
    actor = principal(request)
    settings = request.app.state.settings
    admit_configuration(settings)
    raw = body.model_dump(mode="json")
    with request.app.state.db.transaction(actor) as c:
        submission = _submission(c, actor, body.submission_id, "instruct")
        require(
            body.expected_answer_revision == str(submission["id"]),
            "ANSWER_REVISION_CONFLICT",
            "Bản bài làm đã thay đổi; hãy tải lại.",
            409,
        )

        def apply():
            return schedule_proposal(c, actor, body.submission_id, settings)

        return execute_command(
            c,
            actor,
            "SCORING_PROPOSAL_CREATE",
            request.headers.get("Idempotency-Key"),
            raw,
            request.state.request_id,
            apply,
        )


@router.get("")
def list_runs(request: Request, class_id: UUID, offset: int = Query(0, ge=0),
              limit: int = Query(25, ge=1, le=50)):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        require_teacher(c, actor)
        authorize_class(c, actor, class_id, "read")
        rows = c.execute(
            """SELECT j.id AS run_id,j.state,p.submission_id,s.question_snapshot
            FROM durable_jobs j JOIN ai_scoring_job_inputs i
              ON i.tenant_id=j.tenant_id AND i.job_id=j.id
            JOIN ai_scoring_packets p ON p.tenant_id=i.tenant_id AND p.id=i.packet_id
            JOIN student_submissions s ON s.tenant_id=p.tenant_id AND s.id=p.submission_id
            JOIN assignments a ON a.tenant_id=s.tenant_id AND a.id=s.assignment_id
            WHERE j.tenant_id=%s AND a.class_id=%s
            ORDER BY j.created_at DESC,j.id DESC LIMIT %s OFFSET %s""",
            (actor.tenant_id, class_id, limit + 1, offset),
        ).fetchall()
        return {"class_id": str(class_id), "offset": offset, "has_more": len(rows) > limit,
                "items": [{"run_id": str(row["run_id"]), "state": row["state"],
                           "submission_id": str(row["submission_id"]),
                           "question_title": row["question_snapshot"].get("title", "")}
                          for row in rows[:limit]]}


@router.get("/{run_id}")
def get_run(run_id: UUID, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        job = c.execute(
            """SELECT j.*,i.packet_id FROM durable_jobs j JOIN ai_scoring_job_inputs i
            ON i.tenant_id=j.tenant_id AND i.job_id=j.id
            WHERE j.tenant_id=%s AND j.id=%s AND j.kind='SCORING_PROPOSAL' """,
            (actor.tenant_id, run_id),
        ).fetchone()
        require(job is not None, "NOT_FOUND", "Không tìm thấy lượt đề xuất.", 404)
        record = read_packet(c, actor, job["packet_id"])
        result = None
        if job["state"] == "READY" and job["result_id"] is not None:
            result = c.execute(
                """SELECT * FROM ai_scoring_validations
                WHERE tenant_id=%s AND attempt_id=%s AND validator_version=%s""",
                (actor.tenant_id, job["result_id"], VALIDATOR_VERSION),
            ).fetchone()
            require(
                result is not None
                and result["packet_sha256"] == record["packet_sha256"]
                and result["composition_sha256"] == _digest(result["composition"]),
                "SCORING_VALIDATION_CHANGED",
                "Kết quả kiểm tra không còn khớp.",
                409,
            )
        composition = result["composition"] if result else None
        criterion_names = {row['id']: row.get('name', row['id'])
                           for row in record['packet']['rubric']['criteria']}
        head = c.execute('''SELECT e.id,e.state,e.total_score,e.feedback_text,e.criteria_scores,h.evidence_revision FROM student_evaluations e
            LEFT JOIN evaluation_evidence_heads h ON h.tenant_id=e.tenant_id AND h.evaluation_id=e.id
            WHERE e.tenant_id=%s AND e.submission_id=%s''',
            (actor.tenant_id, record['packet']['submission_id'])).fetchone()
        # Whitelist attempt telemetry: raw provider bodies stay restricted.
        attempts = [
            {key: row[key] for key in ("id", "outcome", "input_tokens", "output_tokens")}
            for row in record["attempts"]
        ]
        return {
            "run_id": str(job["id"]),
            "state": composition["state"] if composition else job["state"],
            "error_code": job["error_code"],
            "packet_sha256": record["packet_sha256"],
            "submission_id": record["packet"]["submission_id"],
            "evaluation_id": str(head['id']) if head else None,
            "decision_revision": head['evidence_revision'] if head and head['evidence_revision'] else 0,
            "current_decision": {
                'revision': head['evidence_revision'], 'state': head['state'],
                'total_score': float(head['total_score']), 'feedback': head['feedback_text'],
                'criteria': [{'criterion_id': row['criterion_id'], 'awarded_points': row['awarded_points'],
                              'reasoning': row.get('reasoning', ''), 'evidence_quote': row.get('evidence_quote', '')}
                             for row in head['criteria_scores']],
            } if head and head['evidence_revision'] else None,
            "answer": record["packet"]["answer"],
            "question_title": record["packet"]["question"].get("title", ""),
            "criteria": [{**row, 'name': criterion_names.get(row['criterion_id'], row['criterion_id'])}
                         for row in composition["criteria"]] if composition else [],
            "findings": composition["findings"] if composition else [],
            "evidence_refs": composition["evidence_refs"] if composition else {},
            "validator_version": result["validator_version"] if result else None,
            "known_ticks": composition["known_ticks"] if composition else None,
            "total_ticks": composition["total_ticks"] if composition else None,
            "tick_scale": composition["tick_scale"]
            if composition
            else record["packet"]["rubric"].get("tick_scale"),
            "attempts": attempts,
            "authoritative": False,
        }
