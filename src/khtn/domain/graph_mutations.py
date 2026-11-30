"""One serializable boundary for reviewed whole-graph and equation publication."""
from uuid import uuid4
import psycopg
from psycopg.types.json import Jsonb
from .assessment_common import require_teacher, as_uuid
from .errors import require, DomainError
from .curriculum_graph import MAX_EDGES, MAX_NODES, validate_graph
from .boundary_activation import require_enabled

QUANTITY_UNITS = {
    'dimensionless': {'1'}, 'mass': {'g', 'kg', 'mg'}, 'length': {'m', 'cm', 'mm'},
    'volume': {'m3', 'cm3', 'l', 'ml'}, 'time': {'s', 'min'},
    'density': {'kg/m3', 'g/cm3'}, 'speed': {'m/s'}, 'force': {'N'}, 'pressure': {'Pa'},
    'energy': {'J'}, 'power': {'W'}, 'voltage': {'V'}, 'electric_current': {'A'},
    'resistance': {'ohm'}, 'temperature': {'K', '°C'},
}


def _require_concept_scope(c, actor, concept_id):
    local = c.execute(
        'SELECT 1 FROM curriculum_concepts WHERE tenant_id=%s AND concept_id=%s',
        (actor.tenant_id, concept_id)).fetchone()
    if local is None:
        foreign = c.execute(
            'SELECT boundary_concept_exists_other_tenant(%s,%s) AS exists_other',
            (actor.tenant_id, concept_id)).fetchone()['exists_other']
        require(not foreign, 'FORBIDDEN', 'Khái niệm nằm ngoài phạm vi hiện tại.', 403)
    require(local is not None, 'GRAPH_ENDPOINT_INVALID', 'Khái niệm không thuộc phạm vi hiện tại.', 422)


def graph_transaction(db, actor, operation):
    for attempt in range(3):
        try:
            with db.pool.connection() as c, c.transaction():
                c.execute('SET TRANSACTION ISOLATION LEVEL SERIALIZABLE')
                c.execute("SET LOCAL statement_timeout='30s'")
                c.execute("SET LOCAL lock_timeout='30s'")
                c.execute("SELECT set_config('app.tenant_id',%s,true),set_config('app.actor_id',%s,true)",
                          (str(actor.tenant_id), str(actor.user_id)))
                require_teacher(c, actor)
                return operation(c)
        except (psycopg.errors.SerializationFailure, psycopg.errors.DeadlockDetected):
            if attempt == 2:
                raise DomainError('GRAPH_WRITE_RETRY_EXHAUSTED', 'Vui lòng thử lại thay đổi đồ thị.', 409) from None
        except psycopg.errors.CheckViolation as exc:
            code = 'CURRICULUM_CYCLE_DETECTED' if 'CURRICULUM_CYCLE_DETECTED' in str(exc) else 'GRAPH_REJECTED'
            raise DomainError(code, 'Thay đổi đồ thị bị từ chối.', 422) from None
        except (psycopg.errors.QueryCanceled, psycopg.errors.LockNotAvailable):
            raise DomainError('GRAPH_WRITE_TIMEOUT', 'Hết thời gian cập nhật đồ thị.', 409) from None


def graph_view(c, actor):
    require_teacher(c, actor)
    nodes = c.execute('''SELECT c.concept_id,c.name,c.subject,c.grade,
          COALESCE(v.version,1) AS mapping_version,COALESCE(v.status,'ACTIVE') AS status
        FROM curriculum_concepts c
        LEFT JOIN LATERAL (
          SELECT version,status FROM curriculum_concept_versions
          WHERE tenant_id=c.tenant_id AND concept_id=c.concept_id
          ORDER BY version DESC LIMIT 1
        ) v ON true
        WHERE c.tenant_id=%s ORDER BY c.concept_id''',
                      (actor.tenant_id,)).fetchall()
    edges = c.execute('SELECT concept_id,prerequisite_id FROM curriculum_prerequisites WHERE tenant_id=%s '
                      'ORDER BY concept_id,prerequisite_id', (actor.tenant_id,)).fetchall()
    guard = c.execute('SELECT revision,state,audit_report FROM curriculum_graph_guards WHERE tenant_id=%s',
                      (actor.tenant_id,)).fetchone()
    return {'nodes': [n['concept_id'] for n in nodes], 'edges': [[e['concept_id'],e['prerequisite_id']] for e in edges],
            'concepts': nodes,
            **(guard or {'revision': 0, 'state': 'VALID', 'audit_report': []})}


def replace_graph(c, actor, payload):
    require_enabled(c, actor.tenant_id, "graph_imports")
    view = graph_view(c, actor)
    require(type(payload.get('expected_revision')) is int and payload['expected_revision'] == view['revision'],
            'GRAPH_REVISION_CONFLICT', 'Phiên bản đồ thị đã thay đổi.', 409)
    require(view['state'] == 'VALID', 'GRAPH_QUARANTINED', 'Cần chủ chương trình rà soát đồ thị.', 409)
    edges = payload.get('edges')
    require(isinstance(edges, list), 'GRAPH_EDGE_INVALID', 'Thiếu danh sách quan hệ.', 422)
    # Incremental input is checked against the complete committed graph.
    candidate = view['edges'] + edges if payload.get('mode') == 'append' else edges
    require(len(candidate) <= MAX_EDGES, 'GRAPH_LIMIT_EXCEEDED',
            'Đồ thị vượt giới hạn quan hệ cho phép.', 422)
    endpoints = set()
    for edge in candidate:
        require(isinstance(edge, (list, tuple)) and len(edge) == 2,
                'GRAPH_EDGE_INVALID', 'Quan hệ không hợp lệ.', 422)
        endpoints.update(item for item in edge if isinstance(item, str))
    require(len(endpoints) <= MAX_NODES, 'GRAPH_LIMIT_EXCEEDED',
            'Đồ thị vượt giới hạn khái niệm cho phép.', 422)
    # RLS intentionally hides foreign-tenant concepts from the normal catalog.
    # A narrow SECURITY DEFINER boolean lets the boundary return a generic
    # forbidden response without exposing the foreign tenant or its metadata.
    local_nodes = set(view['nodes'])
    for concept_id in sorted(endpoints - local_nodes):
        foreign = c.execute('SELECT boundary_concept_exists_other_tenant(%s,%s) AS exists_other',
                            (actor.tenant_id, concept_id)).fetchone()['exists_other']
        require(not foreign, 'FORBIDDEN', 'Khái niệm nằm ngoài phạm vi hiện tại.', 403)
    validate_graph(view['nodes'], candidate)
    c.execute('DELETE FROM curriculum_prerequisites WHERE tenant_id=%s', (actor.tenant_id,))
    if candidate:
        with c.cursor() as cursor:
            cursor.executemany('INSERT INTO curriculum_prerequisites VALUES(%s,%s,%s)',
                               [(actor.tenant_id, a, b) for a, b in candidate])
    result = graph_view(c, actor)
    c.execute("INSERT INTO audit_events(tenant_id,id,actor_id,request_id,action,target_id,outcome,detail) "
              "VALUES(%s,%s,%s,%s,'GRAPH_REPLACE',%s,'SUCCESS',%s)",
              (actor.tenant_id, uuid4(), actor.user_id, uuid4(), str(actor.tenant_id),
               Jsonb({'from_revision': view['revision'], 'to_revision': result['revision'],
                      'source_ref': payload.get('source_ref')})))
    return result


def publish_equation(c, actor, payload):
    require_teacher(c, actor)
    expression, participants = payload.get('expression'), payload.get('participants')
    require(isinstance(expression, str) and 1 <= len(expression) <= 2000 and isinstance(participants, list)
            and 1 <= len(participants) <= 100, 'EQUATION_INVALID', 'Công thức không hợp lệ.', 422)
    require(isinstance(payload.get('source_ref'), dict) and bool(payload['source_ref']),
            'EQUATION_PROVENANCE_REQUIRED', 'Cần nguồn công thức đã rà soát.', 422)
    symbols = set()
    for item in participants:
        require(isinstance(item, dict) and all(isinstance(item.get(k), str) and item[k].strip()
                for k in ['variable_symbol', 'concept_id', 'quantity_kind', 'unit']),
                'EQUATION_PARTICIPANT_INVALID', 'Thành phần công thức không hợp lệ.', 422)
        require(item['variable_symbol'] not in symbols and
                item['unit'] in QUANTITY_UNITS.get(item['quantity_kind'], set()),
                'EQUATION_PARTICIPANT_INVALID', 'Biến trùng hoặc đơn vị không phù hợp với đại lượng.', 422)
        symbols.add(item['variable_symbol'])
        _require_concept_scope(c, actor, item['concept_id'])
    eid = as_uuid(payload['id']) if payload.get('id') else uuid4()
    version = payload.get('version', 1)
    require(type(version) is int and version > 0, 'EQUATION_VERSION_INVALID', 'Phiên bản không hợp lệ.', 422)
    c.execute('INSERT INTO curriculum_equations(tenant_id,id,version,expression,source_ref,reviewed_by) '
              'VALUES(%s,%s,%s,%s,%s,%s)', (actor.tenant_id,eid,version,expression,Jsonb(payload['source_ref']),actor.user_id))
    for item in participants:
        c.execute('INSERT INTO curriculum_equation_participants VALUES(%s,%s,%s,%s,%s,%s,%s)',
                  (actor.tenant_id,eid,version,item['variable_symbol'],item['concept_id'],item['quantity_kind'],item['unit']))
    return {'id': str(eid), 'version': version, 'expression': expression, 'participants': participants}
