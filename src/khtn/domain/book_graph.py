"""Staged, source-grounded book graph proposals.

Extraction can suggest several relation kinds.  Only an owner-approved
``LEARNING_PREREQUISITE`` edge with high direction confidence is allowed to
enter the prerequisite DAG; equation associations and uncertain directions
remain review records.
"""

import hashlib
import json
from uuid import UUID, uuid4

from psycopg.types.json import Jsonb

from .assessment_common import require_teacher
from .boundary_activation import require_enabled
from .curriculum_graph import cycle_report, validate_graph
from .errors import require
from .graph_mutations import _require_concept_scope, graph_view, replace_graph

SCHEMA_VERSION = "book-graph-v1"
RELATION_TYPES = {"LEARNING_PREREQUISITE", "EQUATION_ASSOCIATION", "UNKNOWN"}
CONFIDENCE = {"HIGH", "MEDIUM", "LOW", "UNCERTAIN"}
REVIEW_STATES = {"PENDING", "ACCEPTED", "REJECTED"}


def _token(value, field):
    require(isinstance(value, str) and 1 <= len(value.strip()) <= 240,
            "GRAPH_IMPORT_IDENTIFIER", "Mã khái niệm trong đề xuất không hợp lệ.", 422,
            [{"field": field, "code": "identifier"}])
    return value.strip()


def _nodes(raw):
    require(isinstance(raw, list) and 1 <= len(raw) <= 10000,
            "GRAPH_IMPORT_NODES", "Danh sách khái niệm nhập vào không hợp lệ.", 422)
    result = []
    for index, value in enumerate(raw):
        if isinstance(value, dict):
            value = value.get("id")
        result.append(_token(value, f"nodes.{index}"))
    require(len(set(result)) == len(result), "GRAPH_IMPORT_NODE_DUPLICATE",
            "Mã khái niệm nhập vào bị trùng.", 422)
    return result


def _source_ref(value, field):
    require(isinstance(value, dict), "GRAPH_IMPORT_SOURCE_REQUIRED",
            "Quan hệ cần vị trí nguồn trang/đoạn/miền.", 422,
            [{"field": field, "code": "locator"}])
    markers = {key: value.get(key) for key in ("page", "paragraph", "region", "locator") if key in value}
    require(markers and any(item not in (None, "", []) for item in markers.values()),
            "GRAPH_IMPORT_SOURCE_REQUIRED", "Quan hệ cần vị trí nguồn trang/đoạn/miền.", 422,
            [{"field": field, "code": "locator"}])
    for key in ("page", "paragraph"):
        if key in markers:
            require(type(markers[key]) is int and markers[key] > 0,
                    "GRAPH_IMPORT_SOURCE_INVALID", "Số trang hoặc đoạn nguồn không hợp lệ.", 422,
                    [{"field": f"{field}.{key}", "code": "positive_integer"}])
    for key in ("region", "locator"):
        if key in markers:
            require(isinstance(markers[key], str) and 1 <= len(markers[key].strip()) <= 500,
                    "GRAPH_IMPORT_SOURCE_INVALID", "Vùng hoặc định vị nguồn không hợp lệ.", 422,
                    [{"field": f"{field}.{key}", "code": "text"}])
    return value


def normalize(payload):
    require(isinstance(payload, dict) and payload.get("schema_version") == SCHEMA_VERSION,
            "GRAPH_IMPORT_SCHEMA", "Phiên bản gói đồ thị không được hỗ trợ.", 422)
    nodes = _nodes(payload.get("nodes"))
    node_set = set(nodes)
    raw_edges = payload.get("edges")
    require(isinstance(raw_edges, list) and 1 <= len(raw_edges) <= 50000,
            "GRAPH_IMPORT_EDGES", "Danh sách quan hệ nhập vào không hợp lệ.", 422)
    edges = []
    seen = set()
    for index, edge in enumerate(raw_edges):
        require(isinstance(edge, dict), "GRAPH_IMPORT_EDGE", "Quan hệ nhập vào không hợp lệ.", 422)
        prerequisite = _token(edge.get("prerequisite"), f"edges.{index}.prerequisite")
        dependent = _token(edge.get("dependent"), f"edges.{index}.dependent")
        require(prerequisite in node_set and dependent in node_set,
                "GRAPH_IMPORT_ENDPOINT", "Quan hệ tham chiếu khái niệm ngoài gói.", 422)
        require(prerequisite != dependent, "GRAPH_IMPORT_SELF_LOOP", "Quan hệ không thể tự trỏ.", 422)
        relation_type = edge.get("relation_type", "UNKNOWN")
        confidence = edge.get("direction_confidence", "UNCERTAIN")
        review_state = edge.get("review_state", "PENDING")
        require(relation_type in RELATION_TYPES, "GRAPH_IMPORT_RELATION_UNKNOWN",
                "Loại quan hệ cần được phân loại lại.", 422)
        require(confidence in CONFIDENCE, "GRAPH_IMPORT_DIRECTION_UNCERTAIN",
                "Hướng quan hệ chưa hợp lệ.", 422)
        require(review_state in REVIEW_STATES, "GRAPH_IMPORT_REVIEW_STATE", "Trạng thái rà soát không hợp lệ.", 422)
        pair = (dependent, prerequisite, relation_type)
        require(pair not in seen, "GRAPH_IMPORT_EDGE_DUPLICATE", "Quan hệ nhập vào bị trùng.", 422)
        seen.add(pair)
        edges.append({
            "prerequisite": prerequisite,
            "dependent": dependent,
            "relation_type": relation_type,
            "direction_confidence": confidence,
            "review_state": review_state,
            "source_ref": _source_ref(edge.get("source_ref"), f"edges.{index}.source_ref"),
        })
    return {"schema_version": SCHEMA_VERSION, "nodes": nodes, "edges": edges,
            "source_document_id": payload.get("source_document_id"),
            "source_version_id": payload.get("source_version_id"),
            "source_revision": payload.get("source_revision")}


def activation_edges(edges):
    return [(edge["dependent"], edge["prerequisite"]) for edge in edges
            if edge["relation_type"] == "LEARNING_PREREQUISITE"
            and edge["direction_confidence"] == "HIGH"
            and edge.get("review_state", "PENDING") == "ACCEPTED"]


def proposed_learning_edges(edges):
    """High-confidence learning edges are checked before review as a safety preview."""
    return [(edge["dependent"], edge["prerequisite"]) for edge in edges
            if edge["relation_type"] == "LEARNING_PREREQUISITE"
            and edge["direction_confidence"] == "HIGH"]


def validate_book_graph(payload, existing_edges=(), *, allow_cycles=False):
    normalized = normalize(payload)
    nodes = set(normalized["nodes"])
    current = [(str(a), str(b)) for a, b in existing_edges]
    nodes.update(item for edge in current for item in edge)
    proposed = proposed_learning_edges(normalized["edges"])
    candidate = current + proposed
    # The synchronous authoring path keeps the historical fail-closed
    # contract (``validate_graph`` raises on a cycle).  The leased worker
    # needs the same SCC report in order to persist a durable
    # ``FAILED_VALIDATION`` record, so it explicitly opts into the reporting
    # variant.
    reports = cycle_report(sorted(nodes), candidate) if allow_cycles else validate_graph(sorted(nodes), candidate)
    return {**normalized, "cycle_report": reports, "proposed_edges": proposed,
            "activation_edges": activation_edges(normalized["edges"]),
            "blocked_edges": [edge for edge in normalized["edges"]
                              if not (edge["relation_type"] == "LEARNING_PREREQUISITE"
                                      and edge["direction_confidence"] == "HIGH")]}


def _existing_edges(c, tenant_id):
    return [(row["concept_id"], row["prerequisite_id"]) for row in c.execute(
        "SELECT concept_id,prerequisite_id FROM curriculum_prerequisites WHERE tenant_id=%s",
        (tenant_id,)).fetchall()]


def stage(c, actor, payload, *, persist_validation_failure=False):
    require_enabled(c, actor.tenant_id, "graph_imports")
    require_teacher(c, actor)
    normalized = validate_book_graph(
        payload, _existing_edges(c, actor.tenant_id), allow_cycles=persist_validation_failure
    )
    for concept_id in normalized["nodes"]:
        _require_concept_scope(c, actor, concept_id)
    source_revision = normalized.get("source_revision")
    require(source_revision is None or type(source_revision) is int and source_revision > 0,
            "GRAPH_IMPORT_SOURCE_REVISION", "Phiên bản nguồn không hợp lệ.", 422)
    cycle_report = normalized["cycle_report"]
    if cycle_report and not persist_validation_failure:
        # A synchronous authoring request must fail before it can create a
        # reviewable proposal.  A queued worker may opt into the durable
        # FAILED_VALIDATION record below so the scoped SCC report remains
        # available to the owner without ever changing the active DAG.
        require(False, "CURRICULUM_CYCLE_DETECTED", "Đồ thị có chu trình.", 422,
                [{"field": "edges", "code": "cycle", **report} for report in cycle_report])
    canonical = json.dumps(normalized, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    input_sha256 = hashlib.sha256(canonical).hexdigest()
    import_id = uuid4()
    state = "FAILED_VALIDATION" if cycle_report else "REVIEW"
    row = c.execute(
        "INSERT INTO curriculum_graph_imports(tenant_id,id,schema_version,source_document_id,source_version_id,"
        "source_revision,input_sha256,state,validation_report,created_by) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *",
        (actor.tenant_id, import_id, SCHEMA_VERSION, normalized.get("source_document_id"),
         normalized.get("source_version_id"), source_revision, input_sha256, state,
         Jsonb(cycle_report), actor.user_id),
    ).fetchone()
    with c.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO curriculum_graph_import_edges(tenant_id,import_id,ordinal,prerequisite_id,dependent_id,"
            "relation_type,direction_confidence,review_state,source_ref) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            [(actor.tenant_id, import_id, index, edge["prerequisite"], edge["dependent"],
              edge["relation_type"], edge["direction_confidence"], edge["review_state"],
              Jsonb(edge["source_ref"])) for index, edge in enumerate(normalized["edges"], 1)],
        )
    return {"id": str(import_id), "state": row["state"], "schema_version": SCHEMA_VERSION,
            "input_sha256": input_sha256, "cycle_report": normalized["cycle_report"],
            "edges": normalized["edges"]}


def get(c, actor, import_id):
    require_teacher(c, actor)
    row = c.execute("SELECT * FROM curriculum_graph_imports WHERE tenant_id=%s AND id=%s",
                    (actor.tenant_id, UUID(str(import_id)))).fetchone()
    require(row is not None, "NOT_FOUND", "Không tìm thấy đề xuất đồ thị.", 404)
    edges = c.execute("SELECT * FROM curriculum_graph_import_edges WHERE tenant_id=%s AND import_id=%s ORDER BY ordinal",
                      (actor.tenant_id, row["id"])).fetchall()
    return {"id": str(row["id"]), "state": row["state"], "schema_version": row["schema_version"],
            "input_sha256": row["input_sha256"], "graph_revision": row["graph_revision"],
            "validation_report": row.get("validation_report") or [],
            "edges": [dict(edge) for edge in edges]}


def review(c, actor, import_id, payload):
    require_enabled(c, actor.tenant_id, "graph_imports")
    owner = require_teacher(c, actor)
    require(owner["role"] in {"lead", "administrator"}, "CURRICULUM_OWNER_REQUIRED",
            "Chỉ chủ chương trình được duyệt nhập đồ thị.", 403)
    row = c.execute("SELECT * FROM curriculum_graph_imports WHERE tenant_id=%s AND id=%s FOR UPDATE",
                    (actor.tenant_id, UUID(str(import_id)))).fetchone()
    require(row is not None, "NOT_FOUND", "Không tìm thấy đề xuất đồ thị.", 404)
    require(row["state"] == "REVIEW", "GRAPH_IMPORT_STATE", "Đề xuất không còn chờ rà soát.", 409)
    expected = payload.get("expected_revision")
    guard = c.execute("SELECT revision,state FROM curriculum_graph_guards WHERE tenant_id=%s",
                      (actor.tenant_id,)).fetchone()
    require(type(expected) is int and guard is not None and expected == guard["revision"],
            "GRAPH_REVISION_CONFLICT", "Phiên bản đồ thị đã thay đổi.", 409)
    decision = payload.get("decision")
    require(decision in {"ACTIVATE", "REJECT"}, "GRAPH_IMPORT_DECISION", "Quyết định nhập không hợp lệ.", 422)
    reason = payload.get("reason")
    require(isinstance(reason, str) and 5 <= len(reason.strip()) <= 1000,
            "GRAPH_REVIEW_REQUIRED", "Cần lý do rà soát đồ thị.", 422)
    decisions = payload.get("edges")
    require(isinstance(decisions, list), "GRAPH_IMPORT_EDGE_REVIEW", "Cần rà soát từng quan hệ.", 422)
    by_ordinal = {item.get("ordinal"): item.get("decision") for item in decisions if isinstance(item, dict)}
    edges = c.execute("SELECT * FROM curriculum_graph_import_edges WHERE tenant_id=%s AND import_id=%s ORDER BY ordinal",
                      (actor.tenant_id, row["id"])).fetchall()
    require(set(by_ordinal) == {edge["ordinal"] for edge in edges},
            "GRAPH_IMPORT_EDGE_REVIEW", "Mỗi quan hệ phải có một quyết định.", 422)
    for edge in edges:
        edge_decision = by_ordinal[edge["ordinal"]]
        require(edge_decision in {"ACCEPT", "REJECT"}, "GRAPH_IMPORT_EDGE_REVIEW",
                "Quyết định quan hệ không hợp lệ.", 422)
        c.execute("UPDATE curriculum_graph_import_edges SET review_state=%s WHERE tenant_id=%s AND import_id=%s AND ordinal=%s",
                  ("ACCEPTED" if edge_decision == "ACCEPT" else "REJECTED", actor.tenant_id, row["id"], edge["ordinal"]))
    if decision == "REJECT":
        updated = c.execute("UPDATE curriculum_graph_imports SET state='REJECTED',reviewed_by=%s,reviewed_at=now(),"
                            "review_reason=%s WHERE tenant_id=%s AND id=%s RETURNING state",
                            (actor.user_id, reason.strip(), actor.tenant_id, row["id"])).fetchone()
        return {"id": str(row["id"]), "state": updated["state"], "graph_revision": expected}

    accepted = c.execute(
        "SELECT prerequisite_id,dependent_id,relation_type,direction_confidence FROM curriculum_graph_import_edges "
        "WHERE tenant_id=%s AND import_id=%s AND review_state='ACCEPTED'",
        (actor.tenant_id, row["id"]),
    ).fetchall()
    new_edges = [(edge["dependent_id"], edge["prerequisite_id"]) for edge in accepted
                 if edge["relation_type"] == "LEARNING_PREREQUISITE" and edge["direction_confidence"] == "HIGH"]
    current = graph_view(c, actor)
    candidate = sorted(set(tuple(edge) for edge in current["edges"] + [list(edge) for edge in new_edges]))
    nodes = current["nodes"]
    validate_graph(nodes, candidate)
    current_edges = sorted(tuple(edge) for edge in current["edges"])
    if candidate == current_edges:
        # Equation-only or duplicate prerequisite imports do not mutate the
        # active DAG or invalidate unrelated revision-bound candidates.
        graph = {**current, "edges": [list(edge) for edge in candidate]}
    else:
        graph = replace_graph(c, actor, {"expected_revision": expected, "edges": candidate,
                                         "mode": "replace", "source_ref": {"import_id": str(row["id"]),
                                                                              "reason": reason.strip()}})
    updated = c.execute("UPDATE curriculum_graph_imports SET state='ACTIVE',graph_revision=%s,reviewed_by=%s,"
                        "reviewed_at=now(),review_reason=%s WHERE tenant_id=%s AND id=%s RETURNING state,graph_revision",
                        (graph["revision"], actor.user_id, reason.strip(), actor.tenant_id, row["id"])).fetchone()
    return {"id": str(row["id"]), "state": updated["state"], "graph_revision": updated["graph_revision"],
            "graph": graph}
