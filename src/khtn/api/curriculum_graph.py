from fastapi import APIRouter, Request
from pydantic import Field
from typing import Literal
from uuid import UUID
from .auth import principal
from .evidence import Strict
from khtn.domain import graph_mutations, taxonomy_crosswalk
from khtn.domain.assessment_common import require_teacher
from khtn.domain.boundary_activation import require_enabled
from khtn.persistence import jobs
from khtn.persistence.commands import execute_command

router = APIRouter(prefix='/api/v1/curriculum-graph')


class GraphReplace(Strict):
    expected_revision: int = Field(ge=0)
    # Keep the transport cap above the domain limit so an over-limit request
    # reaches the stable GRAPH_LIMIT_EXCEEDED error instead of a generic
    # Pydantic list-length response.
    edges: list[tuple[str, str]] = Field(max_length=100000)
    mode: Literal['replace', 'append'] = 'replace'
    source_ref: dict = Field(min_length=1)


class EquationParticipant(Strict):
    variable_symbol: str = Field(min_length=1, max_length=80)
    concept_id: str = Field(min_length=1, max_length=200)
    quantity_kind: str = Field(min_length=1, max_length=100)
    unit: str = Field(min_length=1, max_length=40)


class Equation(Strict):
    expression: str = Field(min_length=1, max_length=2000)
    participants: list[EquationParticipant] = Field(min_length=1, max_length=100)
    source_ref: dict = Field(min_length=1)


class CrosswalkCreate(Strict):
    source_namespace: str = Field(min_length=1, max_length=120, pattern=r"^[A-Za-z0-9_.:/-]+$")
    source_concept_id: str = Field(min_length=1, max_length=240, pattern=r"^[A-Za-z0-9_.:/-]+$")
    concept_id: str = Field(min_length=1, max_length=240, pattern=r"^[A-Za-z0-9_.:/-]+$")
    mapping_version: int = Field(gt=0)


class CrosswalkReview(Strict):
    expected_version: int = Field(gt=0)
    decision: Literal['ACTIVATE', 'RETIRE']
    reason: str = Field(min_length=5, max_length=1000)


class BookGraphEdge(Strict):
    prerequisite: str = Field(min_length=1, max_length=240)
    dependent: str = Field(min_length=1, max_length=240)
    relation_type: Literal['LEARNING_PREREQUISITE', 'EQUATION_ASSOCIATION', 'UNKNOWN'] = 'UNKNOWN'
    direction_confidence: Literal['HIGH', 'MEDIUM', 'LOW', 'UNCERTAIN'] = 'UNCERTAIN'
    review_state: Literal['PENDING', 'ACCEPTED', 'REJECTED'] = 'PENDING'
    source_ref: dict = Field(min_length=1)


class BookGraphProposal(Strict):
    schema_version: Literal['book-graph-v1']
    nodes: list[str] = Field(min_length=1, max_length=10000)
    edges: list[BookGraphEdge] = Field(min_length=1, max_length=50000)
    source_document_id: UUID | None = None
    source_version_id: UUID | None = None
    source_revision: int | None = Field(default=None, gt=0)


class BookGraphReviewEdge(Strict):
    ordinal: int = Field(gt=0)
    decision: Literal['ACCEPT', 'REJECT']


class BookGraphReview(Strict):
    expected_revision: int = Field(ge=0)
    decision: Literal['ACTIVATE', 'REJECT']
    reason: str = Field(min_length=5, max_length=1000)
    edges: list[BookGraphReviewEdge] = Field(min_length=1, max_length=50000)


@router.get('')
def read_graph(request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        return graph_mutations.graph_view(c, actor)


@router.put('')
def replace_graph(body: GraphReplace, request: Request):
    actor = principal(request)
    payload = body.model_dump(mode='json')
    return graph_mutations.graph_transaction(request.app.state.db, actor,
        lambda c: execute_command(c, actor, 'CURRICULUM_GRAPH_REPLACE', request.headers.get('idempotency-key'),
            payload, request.state.request_id, lambda: graph_mutations.replace_graph(c, actor, payload)))


@router.get('/taxonomy-crosswalk')
def read_taxonomy_crosswalk(request: Request, source_namespace: str | None = None,
                            status: Literal['PENDING', 'ACTIVE', 'RETIRED', 'ALL'] = 'ACTIVE'):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        return taxonomy_crosswalk.list_crosswalk(c, actor, source_namespace=source_namespace, status=status)


@router.post('/taxonomy-crosswalk', status_code=201)
def propose_taxonomy_crosswalk(body: CrosswalkCreate, request: Request):
    actor = principal(request)
    payload = body.model_dump(mode='json')
    with request.app.state.db.transaction(actor) as c:
        return execute_command(c, actor, 'TAXONOMY_CROSSWALK_PROPOSE', request.headers.get('idempotency-key'),
                               payload, request.state.request_id,
                               lambda: taxonomy_crosswalk.propose(c, actor, payload))


@router.post('/taxonomy-crosswalk/{source_namespace}/{source_concept_id}/review')
def review_taxonomy_crosswalk(source_namespace: str, source_concept_id: str,
                              body: CrosswalkReview, request: Request):
    actor = principal(request)
    payload = body.model_dump(mode='json')
    with request.app.state.db.transaction(actor) as c:
        return execute_command(c, actor, 'TAXONOMY_CROSSWALK_REVIEW', request.headers.get('idempotency-key'),
                               {**payload, 'source_namespace': source_namespace,
                                'source_concept_id': source_concept_id}, request.state.request_id,
                               lambda: taxonomy_crosswalk.review(c, actor, source_namespace,
                                                                source_concept_id, payload))


@router.post('/proposals', status_code=201)
def stage_book_graph(body: BookGraphProposal, request: Request):
    actor = principal(request)
    payload = body.model_dump(mode='json')
    with request.app.state.db.transaction(actor) as c:
        from khtn.domain import book_graph
        return execute_command(c, actor, 'CURRICULUM_GRAPH_PROPOSAL', request.headers.get('idempotency-key'),
                               payload, request.state.request_id,
                               lambda: book_graph.stage(c, actor, payload))


@router.post('/proposals/queue', status_code=202)
def queue_book_graph(body: BookGraphProposal, request: Request):
    """Queue source extraction for the leased library graph worker.

    The existing ``/proposals`` route remains available for a bounded,
    synchronous authoring path.  Imports from book extraction use this route
    so proposal validation and persistence happen behind the durable job
    fence, before an owner can review or activate any edge.
    """
    actor = principal(request)
    payload = body.model_dump(mode='json')
    with request.app.state.db.transaction(actor) as c:
        require_enabled(c, actor.tenant_id, 'graph_imports')
        require_teacher(c, actor)
        return execute_command(c, actor, 'CURRICULUM_GRAPH_PROPOSAL_QUEUE',
                               request.headers.get('idempotency-key'), payload,
                               request.state.request_id,
                               lambda: jobs.enqueue(c, actor, None, 'LIBRARY_GRAPH',
                                                    {'proposal': payload}))


@router.get('/proposals/jobs/{job_id}')
def read_book_graph_job(job_id: UUID, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        require_teacher(c, actor)
        row = c.execute(
            "SELECT id,kind,state,attempts,error_code,created_at,updated_at,metrics,payload "
            "FROM durable_jobs WHERE tenant_id=%s AND id=%s AND kind='LIBRARY_GRAPH' "
            "AND actor_id=%s",
            (actor.tenant_id, job_id, actor.user_id),
        ).fetchone()
        from khtn.domain.errors import require
        require(row is not None, 'NOT_FOUND', 'Không tìm thấy tác vụ nhập đồ thị.', 404)
        return {
            'id': str(row['id']), 'kind': row['kind'], 'state': row['state'],
            'attempts': row['attempts'], 'error_code': row['error_code'],
            'created_at': row['created_at'], 'updated_at': row['updated_at'],
            'metrics': row['metrics'], 'result': row['payload'].get('result'),
        }


@router.get('/proposals/{import_id}')
def read_book_graph(import_id: UUID, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        from khtn.domain import book_graph
        return book_graph.get(c, actor, import_id)


@router.post('/proposals/{import_id}/review')
def review_book_graph(import_id: UUID, body: BookGraphReview, request: Request):
    actor = principal(request)
    payload = body.model_dump(mode='json')
    from khtn.domain import book_graph
    return graph_mutations.graph_transaction(request.app.state.db, actor, lambda c:
        execute_command(c, actor, 'CURRICULUM_GRAPH_PROPOSAL_REVIEW:' + str(import_id),
                        request.headers.get('idempotency-key'), payload, request.state.request_id,
                        lambda: book_graph.review(c, actor, import_id, payload)))


@router.post('/equations', status_code=201)
def publish_equation(body: Equation, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        from khtn.domain.assessment_common import require_teacher
        require_teacher(c, actor)
        payload = body.model_dump(mode='json')
        return execute_command(c, actor, 'CURRICULUM_EQUATION_PUBLISH', request.headers.get('idempotency-key'),
            payload, request.state.request_id, lambda: graph_mutations.publish_equation(c, actor, payload))


@router.get('/equations')
def equations(request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        from khtn.domain.assessment_common import require_teacher
        require_teacher(c, actor)
        rows = c.execute('SELECT id,version,expression,source_ref FROM curriculum_equations WHERE tenant_id=%s '
                         'ORDER BY id,version', (actor.tenant_id,)).fetchall()
        for row in rows:
            row['participants'] = c.execute('SELECT variable_symbol,concept_id,quantity_kind,unit '
                'FROM curriculum_equation_participants WHERE tenant_id=%s AND equation_id=%s AND version=%s '
                'ORDER BY variable_symbol', (actor.tenant_id,row['id'],row['version'])).fetchall()
        return {'items': rows, 'total': len(rows)}
