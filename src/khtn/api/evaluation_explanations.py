"""Role-filtered explanations read from immutable authority revisions."""
from uuid import UUID

from fastapi import APIRouter, Query, Request

from khtn.api.auth import principal
from khtn.domain import evidence_events
from khtn.domain.errors import DomainError, require
from khtn.domain.context_authority import authorize_context_scope

router = APIRouter(prefix='/api/v2/evaluations')


@router.get('/{evaluation_id}/explanation')
def explanation(evaluation_id: UUID, request: Request, revision: int = Query(..., ge=1)):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        _, submission, assignment, _, _ = evidence_events._evaluation_context(c, actor, evaluation_id)
        teacher = evidence_events._authorize_lineage(c, actor, submission, assignment)
        can_decide = False
        if teacher:
            try:
                authorize_context_scope(c, actor, assignment['class_id'], 'mutate')
                can_decide = True
            except DomainError:
                pass
        event = c.execute('''SELECT * FROM evaluation_evidence_events
            WHERE tenant_id=%s AND evaluation_id=%s AND evidence_revision=%s''',
            (actor.tenant_id, evaluation_id, revision)).fetchone()
        require(event is not None, 'DECISION_REVISION_CONFLICT', 'Không có phiên bản quyết định đã yêu cầu.', 409)
        head = evidence_events.head_for(c, actor.tenant_id, evaluation_id)
        require(head is not None, 'DECISION_REVISION_CONFLICT', 'Không có quyết định hiện tại.', 409)
        criteria = []
        for decision in event['criterion_decisions']:
            explanation = decision.get('teacher_explanation') or {}
            item = {key: decision.get(key) for key in ('criterion_id', 'ticks', 'tick_scale', 'awarded_points', 'max_points')}
            item.update(anchors=decision.get('anchors') or [],
                        reasoning=explanation.get('reasoning'),
                        evidence_quote=explanation.get('evidence_quote'),
                        evidence_availability=explanation.get('evidence_availability'),
                        explanation_available=bool(explanation))
            if teacher:
                item['proposal_provenance'] = decision.get('proposal_provenance')
            criteria.append(item)
        return {'evaluation_id': str(evaluation_id), 'revision': revision,
                'current_revision': head['evidence_revision'],
                'historical': revision != head['evidence_revision'], 'kind': event['kind'],
                'answer_revision': event['answer_revision'], 'answer_sha256': event['answer_sha256'],
                'rubric_sha256': event['rubric_sha256'], 'criteria': criteria,
                'actionable': can_decide and revision == head['evidence_revision'] and event['kind'] in {'CONFIRMED', 'CORRECTED'}}
