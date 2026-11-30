from __future__ import annotations

import hashlib
import json
from uuid import UUID, uuid4

from psycopg.types.json import Jsonb

from khtn.domain.assessment_common import as_uuid, require_teacher
from khtn.domain.errors import require
from khtn.domain.scope import authorize_class

DEFAULT_ITEM_TYPE = "SHORT_ANSWER"
BANK_PAGE_SIZE = 40
SELECTION_INCOMPLETE = "INCOMPLETE"
BLUEPRINT_REVIEWABLE = "REVIEWABLE"
BLUEPRINT_INCOMPLETE = "INCOMPLETE"
BLUEPRINT_PUBLISHED = "PUBLISHED"

ITEM_TYPE_CONTRACTS = {
    "MCQ": {
        "authoring_fields": ["prompt", "criteria", "choices", "target"],
        "renderer": "CHOICE_LIST",
        "answer_schema": {"type": "choice_id", "key_field": "target", "learner_visible": False},
        "grading": "EXACT_MATCH",
        "rubric_binding": "criterion",
    },
    "TRUE_FALSE": {
        "authoring_fields": ["prompt", "criteria", "target"],
        "renderer": "BOOLEAN_TOGGLE",
        "answer_schema": {"type": "boolean", "key_field": "target", "learner_visible": False},
        "grading": "EXACT_MATCH",
        "rubric_binding": "criterion",
    },
    "SHORT_ANSWER": {
        "authoring_fields": ["prompt", "criteria", "benchmark_exemplars"],
        "renderer": "FREE_TEXT",
        "answer_schema": {"type": "text", "key_field": None, "learner_visible": False},
        "grading": "HUMAN_ONLY",
        "rubric_binding": "criterion",
    },
}


def item_type_contract():
    return {"item_types": ITEM_TYPE_CONTRACTS, "default": DEFAULT_ITEM_TYPE}


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)


def _sha256(value):
    return hashlib.sha256(_canonical(value).encode("utf-8")).hexdigest()


def _declared_item_type(criteria):
    if isinstance(criteria, list):
        for criterion in criteria:
            if isinstance(criterion, dict) and criterion.get("item_type"):
                return str(criterion["item_type"])
    return DEFAULT_ITEM_TYPE


def question_content_digest(row):
    return _sha256({
        "concept_id": row["concept_id"],
        "title": row["title"],
        "prompt": row["prompt"],
        "expected_outcome": row["expected_outcome"],
        "difficulty_level": row["difficulty_level"],
        "item_type": _declared_item_type(row["criteria"]),
        "rubric_version": row["rubric_version"],
        "criteria_sha256": row["criteria_sha256"],
    })


def _bank_item(row):
    return {
        "id": str(row["question_id"]),
        "revision": int(row["rubric_version"]),
        "concept_id": row["concept_id"],
        "item_type": _declared_item_type(row["criteria"]),
        "status": row["status"],
        "prompt": row["prompt"],
        "content_sha256": question_content_digest(row),
        "rubric_id": str(row["rubric_id"]),
        "rubric_version": int(row["rubric_version"]),
        "difficulty_level": row["difficulty_level"],
    }


_BANK_SELECT = """SELECT q.id AS question_id,q.concept_id,q.title,q.prompt,q.expected_outcome,
    q.difficulty_level,q.status,q.current_rubric_version,r.id AS rubric_id,r.version AS rubric_version,
    r.criteria,r.criteria_sha256
  FROM questions q JOIN question_rubrics r
    ON r.tenant_id=q.tenant_id AND r.question_id=q.id AND r.version=q.current_rubric_version"""


def _bank_where(tenant_id, concept_id=None, item_type=None, demand=None):
    clauses = ["q.tenant_id=%s", "q.status='ACTIVE'"]
    params = [tenant_id]
    if concept_id:
        clauses.append("q.concept_id=%s")
        params.append(concept_id)
    if demand:
        clauses.append("q.difficulty_level=%s")
        params.append(demand)
    if item_type:
        clauses.append("COALESCE(r.criteria->0->>'item_type',%s)=%s")
        params.extend([DEFAULT_ITEM_TYPE, item_type])
    return " AND ".join(clauses), params


def query_bank(c, actor, *, concept_id=None, item_type=None, demand=None, offset=0, limit=BANK_PAGE_SIZE):
    require_teacher(c, actor)
    require(isinstance(offset, int) and not isinstance(offset, bool) and offset >= 0, "BANK_OFFSET",
            "Vị trí trang không hợp lệ.", 422)
    require(isinstance(limit, int) and not isinstance(limit, bool) and 1 <= limit <= 200, "BANK_LIMIT",
            "Kích thước trang không hợp lệ.", 422)
    where, params = _bank_where(actor.tenant_id, concept_id, item_type, demand)
    total = c.execute(f"SELECT count(*) AS n FROM questions q JOIN question_rubrics r "
                      f"ON r.tenant_id=q.tenant_id AND r.question_id=q.id AND r.version=q.current_rubric_version "
                      f"WHERE {where}", tuple(params)).fetchone()["n"]
    rows = c.execute(f"{_BANK_SELECT} WHERE {where} ORDER BY q.created_at,q.id LIMIT %s OFFSET %s",
                     (*params, limit, offset)).fetchall()
    return {"items": [_bank_item(row) for row in rows], "total": int(total),
            "offset": offset, "limit": limit,
            "filters": {"concept_id": concept_id, "item_type": item_type, "demand": demand,
                        "status": "ACTIVE"}}


def load_bank(c, actor, *, concept_id=None, item_type=None, demand=None):
    collected, offset = [], 0
    while True:
        page = query_bank(c, actor, concept_id=concept_id, item_type=item_type, demand=demand,
                          offset=offset, limit=BANK_PAGE_SIZE)
        collected.extend(page["items"])
        if len(page["items"]) < BANK_PAGE_SIZE or len(collected) >= page["total"]:
            break
        offset += BANK_PAGE_SIZE
    unique, seen_ids, seen_digests = [], set(), set()
    for item in collected:
        fingerprint = item.get("content_sha256")
        if item["id"] in seen_ids or (fingerprint is not None and fingerprint in seen_digests):
            continue
        seen_ids.add(item["id"])
        if fingerprint is not None:
            seen_digests.add(fingerprint)
        unique.append(item)
    return unique


def _load_cells_bank(c, actor, cells, demand):
    combined, seen = [], set()
    for cell in cells:
        for item in load_bank(c, actor, concept_id=cell.get("concept_id"),
                              item_type=cell.get("item_type"), demand=demand):
            if item["id"] in seen:
                continue
            seen.add(item["id"])
            combined.append(item)
    return combined


def _blueprint_items(c, tenant_id, blueprint_id, revision):
    rows = c.execute(
        """SELECT i.id,i.cell_index,i.position,i.question_id,i.question_revision,i.rubric_id,
                  i.rubric_version,i.content_sha256,q.prompt,q.expected_outcome,q.difficulty_level,
                  r.criteria
           FROM assessment_blueprint_items i
           JOIN questions q ON q.tenant_id=i.tenant_id AND q.id=i.question_id
           JOIN question_rubrics r ON r.tenant_id=i.tenant_id AND r.id=i.rubric_id
           WHERE i.tenant_id=%s AND i.blueprint_id=%s AND i.blueprint_revision=%s
           ORDER BY i.cell_index,i.position,i.id""",
        (tenant_id, blueprint_id, revision),
    ).fetchall()
    items = []
    for row in rows:
        criteria = row["criteria"] if isinstance(row["criteria"], list) else []
        clean_criteria = [{key: value for key, value in item.items() if value is not None}
                          for item in criteria]
        question_view = {"id": row["question_id"], "prompt": row["prompt"],
                         "expected_outcome": row["expected_outcome"],
                         "difficulty_level": row["difficulty_level"]}
        rubric_view = {"criteria": clean_criteria}
        from khtn.domain.assessment_authoring import learner_question_view, teacher_answer_key

        items.append({
            "id": str(row["id"]), "cell_index": row["cell_index"], "position": row["position"],
            "question_id": str(row["question_id"]), "question_revision": row["question_revision"],
            "rubric_id": str(row["rubric_id"]), "rubric_version": row["rubric_version"],
            "content_sha256": row["content_sha256"],
            "item_type": _declared_item_type(criteria),
            "learner_view": learner_question_view(question_view, rubric_view),
            "teacher_key": teacher_answer_key(question_view, rubric_view),
        })
    return items


def _missing_for_cells(cells, items):
    counts = {}
    for item in items:
        counts[item["cell_index"]] = counts.get(item["cell_index"], 0) + 1
    missing = []
    for index, cell in enumerate(cells):
        selected = counts.get(index, 0)
        if selected < int(cell["count"]):
            missing.append({"cell_index": index, "item_type": cell.get("item_type"),
                            "concept_id": cell.get("concept_id"), "missing": int(cell["count"]) - selected})
    return missing


def _blueprint_response(row, items):
    cells = row["cells"] if isinstance(row["cells"], list) else []
    return {
        "id": str(row["id"]),
        "class_id": str(row["class_id"]),
        "title": row["title"],
        "revision": row["revision"],
        "status": row["status"],
        "ready": row["status"] in {BLUEPRINT_REVIEWABLE, BLUEPRINT_PUBLISHED},
        "cells": cells,
        "query": row["query"],
        "content_digest": row["content_digest"],
        "assignment_id": str(row["assignment_id"]) if row["assignment_id"] else None,
        "items": items,
        "total": len(items),
        "missing": _missing_for_cells(cells, items),
        "item_types": ITEM_TYPE_CONTRACTS,
    }


def _select_items(c, actor, cells, demand):
    from khtn.domain.blueprint_selection import build_blueprint

    bank = _load_cells_bank(c, actor, cells, demand)
    result = build_blueprint(bank, cells)
    selected = []
    for item in result["items"]:
        cell_index = item["cell_index"]
        position = sum(1 for existing in selected if existing["cell_index"] == cell_index)
        source = next(entry for entry in bank if entry["id"] == item["question_id"])
        selected.append({
            "cell_index": cell_index,
            "position": position,
            "question_id": UUID(item["question_id"]),
            "question_revision": int(item["revision"]),
            "rubric_id": UUID(source["rubric_id"]),
            "rubric_version": int(source["rubric_version"]),
            "content_sha256": item["content_sha256"],
        })
    return result, selected


def create_blueprint(c, actor, payload):
    require_teacher(c, actor)
    class_id = as_uuid(payload.get("class_id"))
    authorize_class(c, actor, class_id, "assign")
    title = payload.get("title")
    cells = payload.get("cells")
    require(isinstance(title, str) and 3 <= len(title) <= 200, "BLUEPRINT_TITLE",
            "Tiêu đề ma trận không hợp lệ.", 422, [{"field": "title", "code": "length"}])
    require(isinstance(cells, list) and bool(cells), "BLUEPRINT_CELLS",
            "Ma trận đề cần ít nhất một ô.", 422, [{"field": "cells", "code": "min_items"}])
    demand = payload.get("demand")
    result, selected = _select_items(c, actor, cells, demand)
    blueprint_id = uuid4()
    status = BLUEPRINT_INCOMPLETE if result["status"] == SELECTION_INCOMPLETE else BLUEPRINT_REVIEWABLE
    digest = _sha256(selected) if selected else None
    query = {"source": "question_bank", "page_size": BANK_PAGE_SIZE,
             "filters": {"demand": demand, "status": "ACTIVE"},
             "selection_status": result["status"], "missing": result["missing"]}
    row = c.execute(
        """INSERT INTO assessment_blueprints(tenant_id,id,actor_id,class_id,title,revision,cells,query,status,
             content_digest,idempotency_key,payload_hash)
           VALUES(%s,%s,%s,%s,%s,1,%s,%s,%s,%s,%s,%s) RETURNING *""",
        (actor.tenant_id, blueprint_id, actor.user_id, class_id, title.strip(), Jsonb(cells), Jsonb(query),
         status, digest, payload.get("idempotency_key"), payload.get("payload_hash")),
    ).fetchone()
    for item in selected:
        c.execute(
            """INSERT INTO assessment_blueprint_items(tenant_id,id,blueprint_id,blueprint_revision,cell_index,
                 position,question_id,question_revision,rubric_id,rubric_version,content_sha256)
               VALUES(%s,%s,%s,1,%s,%s,%s,%s,%s,%s,%s)""",
            (actor.tenant_id, uuid4(), blueprint_id, item["cell_index"], item["position"], item["question_id"],
             item["question_revision"], item["rubric_id"], item["rubric_version"], item["content_sha256"]),
        )
    return _blueprint_response(row, _blueprint_items(c, actor.tenant_id, blueprint_id, 1))


def get_blueprint(c, actor, blueprint_id):
    row = c.execute("SELECT * FROM assessment_blueprints WHERE tenant_id=%s AND id=%s",
                    (actor.tenant_id, as_uuid(blueprint_id))).fetchone()
    require(row is not None, "NOT_FOUND", "Không tìm thấy ma trận đề.", 404)
    authorize_class(c, actor, row["class_id"], "read")
    return _blueprint_response(row, _blueprint_items(c, actor.tenant_id, row["id"], row["revision"]))


def publish_blueprint(c, actor, blueprint_id, expected_revision):
    require_teacher(c, actor)
    row = c.execute("SELECT * FROM assessment_blueprints WHERE tenant_id=%s AND id=%s FOR UPDATE",
                    (actor.tenant_id, as_uuid(blueprint_id))).fetchone()
    require(row is not None, "NOT_FOUND", "Không tìm thấy ma trận đề.", 404)
    authorize_class(c, actor, row["class_id"], "assign")
    require(isinstance(expected_revision, int) and not isinstance(expected_revision, bool),
            "BLUEPRINT_REVISION", "Thiếu phiên bản ma trận.", 422)
    require(row["status"] == BLUEPRINT_REVIEWABLE, "BLUEPRINT_STATE",
            "Chỉ phát hành ma trận đã đủ ô.", 409)
    require(int(expected_revision) == int(row["revision"]), "BLUEPRINT_STALE",
            "Ma trận đã thay đổi. Hãy tải lại.", 409)
    items = _blueprint_items(c, actor.tenant_id, row["id"], row["revision"])
    require(bool(items), "BLUEPRINT_INCOMPLETE", "Ma trận chưa có câu hỏi để phát hành.", 409)
    live = c.execute(
        """SELECT q.id,q.status,q.current_rubric_version FROM questions q
           WHERE q.tenant_id=%s AND q.id=ANY(%s) ORDER BY q.id FOR SHARE""",
        (actor.tenant_id, [UUID(item["question_id"]) for item in items]),
    ).fetchall()
    by_id = {row_["id"]: row_ for row_ in live}
    for item in items:
        current = by_id.get(UUID(item["question_id"]))
        require(current is not None and current["status"] == "ACTIVE", "BLUEPRINT_STALE",
                "Câu hỏi trong ma trận không còn hoạt động.", 409)
        require(int(current["current_rubric_version"]) == int(item["question_revision"]), "BLUEPRINT_STALE",
                "Câu hỏi đã có phiên bản mới. Hãy xem trước lại.", 409)
    assignment_id = uuid4()
    c.execute(
        """INSERT INTO assignments(tenant_id,id,class_id,title,question_ids,time_limit_minutes,
             allow_late_submissions,allow_auto_approval,status,created_by)
           VALUES(%s,%s,%s,%s,%s,NULL,false,false,'PUBLISHED',%s)""",
        (actor.tenant_id, assignment_id, row["class_id"], row["title"],
         Jsonb([item["question_id"] for item in items]), actor.user_id),
    )
    from khtn.domain.assignments import freeze_publication
    freeze_publication(c, actor.tenant_id, assignment_id)
    updated = c.execute(
        """UPDATE assessment_blueprints SET status='PUBLISHED',assignment_id=%s,updated_at=now()
           WHERE tenant_id=%s AND id=%s RETURNING *""",
        (assignment_id, actor.tenant_id, row["id"]),
    ).fetchone()
    response = _blueprint_response(updated, items)
    response["assignment_id"] = str(assignment_id)
    response["assignment_question_ids"] = [item["question_id"] for item in items]
    return response


def clone_blueprint(c, actor, blueprint_id, payload=None):
    require_teacher(c, actor)
    payload = payload or {}
    source = c.execute("SELECT * FROM assessment_blueprints WHERE tenant_id=%s AND id=%s",
                       (actor.tenant_id, as_uuid(blueprint_id))).fetchone()
    require(source is not None, "NOT_FOUND", "Không tìm thấy ma trận đề.", 404)
    authorize_class(c, actor, source["class_id"], "assign")
    source_items = _blueprint_items(c, actor.tenant_id, source["id"], source["revision"])
    require(bool(source_items), "BLUEPRINT_INCOMPLETE", "Ma trận nguồn chưa có câu hỏi.", 409)
    clone_id = uuid4()
    query = dict(source["query"] or {})
    query["cloned_from"] = str(source["id"])
    query["cloned_from_revision"] = int(source["revision"])
    title = payload.get("title") or f"{source['title']} (bản sao)"
    status = source["status"]
    if status == BLUEPRINT_PUBLISHED:
        status = BLUEPRINT_REVIEWABLE
    row = c.execute(
        """INSERT INTO assessment_blueprints(tenant_id,id,actor_id,class_id,title,revision,cells,query,status,
             content_digest,idempotency_key,payload_hash)
           VALUES(%s,%s,%s,%s,%s,1,%s,%s,%s,%s,%s,%s) RETURNING *""",
        (actor.tenant_id, clone_id, actor.user_id, source["class_id"], title, Jsonb(source["cells"]),
         Jsonb(query), status, source["content_digest"], payload.get("idempotency_key"),
         payload.get("payload_hash")),
    ).fetchone()
    for item in source_items:
        c.execute(
            """INSERT INTO assessment_blueprint_items(tenant_id,id,blueprint_id,blueprint_revision,cell_index,
                 position,question_id,question_revision,rubric_id,rubric_version,content_sha256)
               VALUES(%s,%s,%s,1,%s,%s,%s,%s,%s,%s,%s)""",
            (actor.tenant_id, uuid4(), clone_id, item["cell_index"], item["position"],
             UUID(item["question_id"]), item["question_revision"], UUID(item["rubric_id"]),
             item["rubric_version"], item["content_sha256"]),
        )
    return _blueprint_response(row, _blueprint_items(c, actor.tenant_id, clone_id, 1))
