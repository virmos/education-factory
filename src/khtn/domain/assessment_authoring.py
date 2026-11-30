"""Teacher authoring of open-ended questions and versioned analytic rubrics."""
import re
from decimal import Decimal, ROUND_HALF_UP
from uuid import uuid4

from psycopg.types.json import Jsonb

from .assessment_common import current_rubric, question_row, require_teacher
from .errors import require
from .scoring_contract import (PERSISTED_CRITERION_SCHEMA, criteria_sha256, sum_ticks,
                               validate_persisted_criterion)

CRITERION_ID = re.compile(r"^crit_[A-Za-z0-9_-]+$")
MISCONCEPTION_CODE = re.compile(r"^[A-Z0-9_]+$")
CHOICE_ID = re.compile(r"^[A-Za-z0-9_-]{1,40}$")
DIFFICULTIES = {"FOUNDATIONAL", "STANDARD", "ADVANCED"}


def _number(value, code, label):
    require(
        isinstance(value, (int, float)) and not isinstance(value, bool),
        code, f"{label} phải là số.",
        422, [{"field": label, "code": "number"}],
    )
    return float(value)


def criterion_maximum_ticks(criterion):
    maximum = criterion.get("maximum_ticks")
    if maximum is not None:
        return int(maximum)
    scale = criterion.get("tick_scale")
    if scale is None:
        return None
    return int(round(float(criterion["max_points"]) * scale))


def rubric_maximum_ticks(criteria):
    maxima = [criterion_maximum_ticks(item) for item in criteria]
    if any(item is None for item in maxima):
        return None
    return sum(maxima)


def derived_total_score(awarded_ticks, tick_scale):
    require(isinstance(tick_scale, int) and not isinstance(tick_scale, bool) and tick_scale > 0,
            "RUBRIC_TICKS", "Tỉ lệ tick không hợp lệ.", 422, [{"field": "tick_scale", "code": "integer"}])
    total = sum_ticks(awarded_ticks)
    return float((Decimal(total) / Decimal(tick_scale)).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP))


def validate_rubric(rubric):
    require(isinstance(rubric, dict), "RUBRIC", "Thiếu cấu trúc tiêu chí chấm.")
    criteria = rubric.get("criteria")
    require(isinstance(criteria, list) and len(criteria) >= 1, "RUBRIC_CRITERIA",
            "Tiêu chí chấm cần ít nhất một mục.", 422, [{"field": "rubric.criteria", "code": "min_items"}])
    seen = set()
    total = 0.0
    for index, criterion in enumerate(criteria):
        field = f"rubric.criteria.{index}"
        require(isinstance(criterion, dict), "RUBRIC_CRITERION", "Tiêu chí chấm không hợp lệ.", 422,
                [{"field": field, "code": "object"}])
        cid = criterion.get("id")
        require(isinstance(cid, str) and CRITERION_ID.match(cid), "RUBRIC_CRITERION_ID",
                "Mã tiêu chí chấm không hợp lệ.", 422, [{"field": f"{field}.id", "code": "pattern"}])
        require(cid not in seen, "RUBRIC_CRITERION_DUPLICATE", "Mã tiêu chí chấm bị trùng.", 422,
                [{"field": f"{field}.id", "code": "duplicate"}])
        seen.add(cid)
        name = criterion.get("name")
        require(isinstance(name, str) and 3 <= len(name) <= 120, "RUBRIC_CRITERION_NAME",
                "Tên tiêu chí chấm không hợp lệ.", 422, [{"field": f"{field}.name", "code": "length"}])
        max_points = _number(criterion.get("max_points"), "RUBRIC_POINTS", f"{field}.max_points")
        require(0.5 <= max_points <= 50.0, "RUBRIC_POINTS", "Điểm tối đa của tiêu chí ngoài khoảng cho phép.", 422,
                [{"field": f"{field}.max_points", "code": "range"}])
        description = criterion.get("description")
        require(isinstance(description, str) and 5 <= len(description) <= 1000, "RUBRIC_DESCRIPTION",
                "Mô tả tiêu chí chấm không hợp lệ.", 422, [{"field": f"{field}.description", "code": "length"}])
        exemplars = criterion.get("benchmark_exemplars")
        require(isinstance(exemplars, list) and len(exemplars) >= 1
                and all(isinstance(x, str) and x.strip() for x in exemplars), "RUBRIC_EXEMPLARS",
                "Cần ít nhất một mẫu câu trả lời đạt.", 422, [{"field": f"{field}.benchmark_exemplars", "code": "min_items"}])
        codes = criterion.get("misconception_codes", [])
        require(isinstance(codes, list) and all(isinstance(x, str) and MISCONCEPTION_CODE.match(x) for x in codes),
                "RUBRIC_MISCONCEPTION_CODES", "Mã lỗi sai thường gặp không hợp lệ.", 422,
                [{"field": f"{field}.misconception_codes", "code": "pattern"}])
        item_type = criterion.get("item_type")
        choices = criterion.get("choices")
        require(item_type is None or item_type in {"MCQ", "TRUE_FALSE", "SHORT_ANSWER"},
                "RUBRIC_ITEM_TYPE", "Loại câu hỏi không được hỗ trợ.", 422,
                [{"field": f"{field}.item_type", "code": "enum"}])
        # MCQ requires an authored option list.  TRUE_FALSE renders its two
        # boolean states directly, so its contract intentionally carries only
        # the target value and does not require a choices array.
        if item_type == "MCQ":
            require(isinstance(choices, list) and 2 <= len(choices) <= 20,
                    "RUBRIC_CHOICES", "Câu lựa chọn cần từ 2 đến 20 phương án.", 422,
                    [{"field": f"{field}.choices", "code": "count"}])
        if item_type == "TRUE_FALSE":
            require(isinstance(criterion.get("target"), str)
                    and criterion["target"].strip().casefold() in {"true", "false"},
                    "RUBRIC_TARGET", "Đáp án Đúng/Sai không hợp lệ.", 422,
                    [{"field": f"{field}.target", "code": "boolean"}])
        if choices is not None:
            require(isinstance(choices, list) and 2 <= len(choices) <= 20,
                    "RUBRIC_CHOICES", "Danh sách phương án không hợp lệ.", 422,
                    [{"field": f"{field}.choices", "code": "count"}])
            choice_ids = []
            for choice_index, choice in enumerate(choices):
                choice_field = f"{field}.choices.{choice_index}"
                require(isinstance(choice, dict) and isinstance(choice.get("id"), str)
                        and CHOICE_ID.fullmatch(choice["id"])
                        and isinstance(choice.get("text"), str)
                        and 1 <= len(choice["text"].strip()) <= 500,
                        "RUBRIC_CHOICES", "Phương án lựa chọn không hợp lệ.", 422,
                        [{"field": choice_field, "code": "shape"}])
                choice_ids.append(choice["id"])
            require(len(set(choice_ids)) == len(choice_ids), "RUBRIC_CHOICES",
                    "Mã phương án bị trùng.", 422, [{"field": f"{field}.choices", "code": "duplicate"}])
            if criterion.get("target") is not None:
                require(criterion["target"] in set(choice_ids), "RUBRIC_CHOICES",
                        "Đáp án đúng không thuộc danh sách phương án.", 422,
                        [{"field": f"{field}.target", "code": "choice"}])
        total += max_points
    misconceptions = rubric.get("misconceptions", [])
    require(isinstance(misconceptions, list), "RUBRIC_MISCONCEPTIONS", "Danh sách lỗi sai thường gặp không hợp lệ.")
    codes = set()
    for index, item in enumerate(misconceptions):
        field = f"rubric.misconceptions.{index}"
        require(isinstance(item, dict), "RUBRIC_MISCONCEPTION", "Lỗi sai thường gặp không hợp lệ.", 422,
                [{"field": field, "code": "object"}])
        code = item.get("code")
        require(isinstance(code, str) and MISCONCEPTION_CODE.match(code), "RUBRIC_MISCONCEPTION_CODE",
                "Mã lỗi sai thường gặp không hợp lệ.", 422, [{"field": f"{field}.code", "code": "pattern"}])
        require(code not in codes, "RUBRIC_MISCONCEPTION_DUPLICATE", "Mã lỗi sai bị trùng.", 422,
                [{"field": f"{field}.code", "code": "duplicate"}])
        codes.add(code)
        require(isinstance(item.get("name"), str) and 3 <= len(item["name"]) <= 100, "RUBRIC_MISCONCEPTION_NAME",
                "Tên lỗi sai thường gặp không hợp lệ.", 422, [{"field": f"{field}.name", "code": "length"}])
        require(isinstance(item.get("deduction_guideline"), str) and len(item["deduction_guideline"]) <= 500,
                "RUBRIC_MISCONCEPTION_GUIDE", "Hướng dẫn trừ điểm không hợp lệ.", 422,
                [{"field": f"{field}.deduction_guideline", "code": "length"}])
    normalized_criteria = [validate_persisted_criterion(item) for item in criteria]
    for index, item in enumerate(normalized_criteria):
        if item.get("maximum_ticks") is not None and item.get("tick_scale") is not None:
            derived = int(round(float(item["max_points"]) * item["tick_scale"]))
            require(item["maximum_ticks"] == derived, "RUBRIC_TICKS",
                    "Số tick tối đa không khớp điểm tối đa và tỉ lệ tick.", 422,
                    [{"field": f"rubric.criteria.{index}.maximum_ticks", "code": "mismatch"}])
    declared_ticks = rubric.get("maximum_ticks")
    if declared_ticks is not None:
        require(isinstance(declared_ticks, int) and not isinstance(declared_ticks, bool) and declared_ticks > 0,
                "RUBRIC_TICKS", "Số tick tối đa của bài không hợp lệ.", 422,
                [{"field": "maximum_ticks", "code": "integer"}])
    maxima = [criterion_maximum_ticks(item) for item in normalized_criteria]
    complete_maxima = all(item is not None for item in maxima)
    if declared_ticks is not None or any(item is not None for item in maxima):
        require(complete_maxima, "RUBRIC_TICKS", "Thiếu số tick tối đa của tiêu chí.", 422,
                [{"field": "rubric.criteria", "code": "ticks"}])
        require(declared_ticks is None or sum(maxima) == declared_ticks, "RUBRIC_TICKS",
                "Tổng tick tối đa của tiêu chí không khớp điểm tối đa của bài.", 422,
                [{"field": "maximum_ticks", "code": "sum"}])
    maximum_ticks = declared_ticks if declared_ticks is not None else (sum(maxima) if complete_maxima else None)
    semantic = any(item.get('evaluator_kind') in {'SEMANTIC_RUBRIC', 'HYBRID_COMPONENTS'}
                   for item in normalized_criteria)
    if semantic:
        from .scoring_proposals import routing_plan
        routing_plan(dict(rubric, criteria=normalized_criteria))
        require(all(item.get('tick_scale') == rubric['tick_scale'] for item in normalized_criteria),
                'RUBRIC_TICKS', 'Tỉ lệ tick của các tiêu chí phải khớp rubric.', 422)
    return {"criteria": normalized_criteria, "misconceptions": misconceptions, "total_max_score": round(total, 2),
            "criteria_sha256": criteria_sha256(normalized_criteria),
            "schema_version": 'persisted-criterion-v3' if semantic else PERSISTED_CRITERION_SCHEMA,
            "tick_scale": rubric.get("tick_scale"), "maximum_ticks": maximum_ticks,
            **({'credit_allocation_policy': rubric.get('credit_allocation_policy')} if semantic else {})}


def _validate_question(payload):
    require(isinstance(payload.get("concept_id"), str) and len(payload["concept_id"]) >= 3, "CONCEPT",
            "Mã khái niệm không hợp lệ.", 422, [{"field": "concept_id", "code": "length"}])
    require(isinstance(payload.get("title"), str) and 3 <= len(payload["title"]) <= 200, "TITLE",
            "Tiêu đề câu hỏi không hợp lệ.", 422, [{"field": "title", "code": "length"}])
    require(isinstance(payload.get("prompt"), str) and 10 <= len(payload["prompt"]) <= 10000, "PROMPT",
            "Nội dung câu hỏi không hợp lệ.", 422, [{"field": "prompt", "code": "length"}])
    require(isinstance(payload.get("expected_outcome"), str) and len(payload["expected_outcome"]) >= 5,
            "OUTCOME", "Chuẩn đầu ra mong đợi không hợp lệ.", 422, [{"field": "expected_outcome", "code": "length"}])
    require(payload.get("difficulty_level") in DIFFICULTIES, "DIFFICULTY",
            "Mức độ câu hỏi không hợp lệ.", 422, [{"field": "difficulty_level", "code": "enum"}])
    return validate_rubric(payload.get("rubric"))


def _proposal_policy(rubric):
    if rubric['schema_version'] != 'persisted-criterion-v3':
        return {}
    return {key: rubric[key] for key in ('tick_scale', 'maximum_ticks', 'credit_allocation_policy')}


def _response(question, rubric):
    return {
        "id": str(question["id"]),
        "concept_id": question["concept_id"],
        "title": question["title"],
        "prompt": question["prompt"],
        "expected_outcome": question["expected_outcome"],
        "difficulty_level": question["difficulty_level"],
        "rubric_version": question["current_rubric_version"],
        "rubric_id": str(rubric["id"]),
        "total_max_score": float(rubric["total_max_score"]),
        "criteria_sha256": rubric["criteria_sha256"],
        "rubric_schema_version": rubric["schema_version"],
        **({'proposal_policy': rubric['proposal_policy']} if rubric.get('proposal_policy') else {}),
        "criteria": rubric["criteria"],
        "misconceptions": rubric["misconceptions"],
        "status": question["status"],
        "created_at": question["created_at"].isoformat(),
    }


def create_question(c, actor, payload, status="ACTIVE"):
    require_teacher(c, actor)
    rubric = _validate_question(payload)
    _require_concept_scope(c, actor, payload["concept_id"])
    review_criterion_mappings(c, actor, rubric)
    question_id, rubric_id = uuid4(), uuid4()
    row = c.execute(
        """INSERT INTO questions(tenant_id,id,concept_id,title,prompt,expected_outcome,difficulty_level,status,created_by)
           VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *""",
        (actor.tenant_id, question_id, payload["concept_id"], payload["title"].strip(), payload["prompt"].strip(),
         payload["expected_outcome"].strip(), payload["difficulty_level"], status, actor.user_id),
    ).fetchone()
    rubric_row = c.execute(
        """INSERT INTO question_rubrics(tenant_id,id,question_id,version,total_max_score,criteria,misconceptions,
             criteria_sha256,schema_version,created_by,proposal_policy)
           VALUES(%s,%s,%s,1,%s,%s,%s,%s,%s,%s,%s) RETURNING *""",
        (actor.tenant_id, rubric_id, question_id, rubric["total_max_score"], Jsonb(rubric["criteria"]),
         Jsonb(rubric["misconceptions"]), rubric["criteria_sha256"], rubric["schema_version"], actor.user_id,
         Jsonb(_proposal_policy(rubric))),
    ).fetchone()
    return _response(row, rubric_row)


def update_question(c, actor, question_id, payload):
    question = question_row(c, actor.tenant_id, question_id, lock=True)
    require_teacher(c, actor)
    require(question["created_by"] == actor.user_id or
            c.execute("SELECT role FROM users WHERE tenant_id=%s AND id=%s", (actor.tenant_id, actor.user_id)).fetchone()["role"]
            in {"lead", "administrator"}, "FORBIDDEN", "Chỉ tác giả hoặc tổ trưởng được sửa câu hỏi.", 403)
    require(question["status"] != "ARCHIVED", "QUESTION_ARCHIVED", "Câu hỏi đã lưu trữ không thể sửa.", 409)
    rubric = _validate_question(payload)
    _require_concept_scope(c, actor, payload["concept_id"])
    review_criterion_mappings(c, actor, rubric)
    new_version = question["current_rubric_version"] + 1
    rubric_row = c.execute(
        """INSERT INTO question_rubrics(tenant_id,id,question_id,version,total_max_score,criteria,misconceptions,
             criteria_sha256,schema_version,created_by,proposal_policy)
           VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *""",
        (actor.tenant_id, uuid4(), question["id"], new_version, rubric["total_max_score"],
         Jsonb(rubric["criteria"]), Jsonb(rubric["misconceptions"]), rubric["criteria_sha256"],
         rubric["schema_version"], actor.user_id, Jsonb(_proposal_policy(rubric))),
    ).fetchone()
    row = c.execute(
        """UPDATE questions SET concept_id=%s,title=%s,prompt=%s,expected_outcome=%s,difficulty_level=%s,
           current_rubric_version=%s,updated_at=now() WHERE tenant_id=%s AND id=%s RETURNING *""",
        (payload["concept_id"], payload["title"].strip(), payload["prompt"].strip(), payload["expected_outcome"].strip(),
         payload["difficulty_level"], new_version, actor.tenant_id, question["id"]),
    ).fetchone()
    return _response(row, rubric_row)


def get_question(c, actor, question_id, version=None):
    require_teacher(c, actor)
    question = question_row(c, actor.tenant_id, question_id)
    if version is None:
        rubric = current_rubric(c, actor.tenant_id, question)
    else:
        rubric = c.execute(
            "SELECT * FROM question_rubrics WHERE tenant_id=%s AND question_id=%s AND version=%s",
            (actor.tenant_id, question["id"], version),
        ).fetchone()
        require(rubric is not None, "NOT_FOUND", "Không tìm thấy phiên bản tiêu chí chấm.", 404)
    return _response(question, rubric)


def list_questions(c, actor, concept_id=None, status=None, offset=0, limit=50):
    require_teacher(c, actor)
    clauses, params = ["tenant_id=%s"], [actor.tenant_id]
    if concept_id:
        clauses.append("concept_id=%s")
        params.append(concept_id)
    if status:
        clauses.append("status=%s")
        params.append(status)
    rows = c.execute(
        f"SELECT * FROM questions WHERE {' AND '.join(clauses)} ORDER BY created_at DESC,id LIMIT %s OFFSET %s",
        (*params, min(max(limit, 1), 200), max(offset, 0)),
    ).fetchall()
    total = c.execute(f"SELECT count(*) AS n FROM questions WHERE {' AND '.join(clauses)}", tuple(params)).fetchone()["n"]
    items = []
    for question in rows:
        rubric = current_rubric(c, actor.tenant_id, question)
        items.append(_response(question, rubric))
    return {"items": items, "total": total}


RUBRIC_DOCUMENT_SCHEMA = "rubric-import-v1"


def import_rubric(document):
    require(isinstance(document, dict), "RUBRIC", "Thiếu cấu trúc tiêu chí chấm.")
    version = document.get("version", 1)
    require(isinstance(version, int) and not isinstance(version, bool) and version >= 1, "RUBRIC_VERSION",
            "Phiên bản tiêu chí chấm không hợp lệ.", 422, [{"field": "version", "code": "integer"}])
    rubric = validate_rubric(document)
    return {"schema_version": RUBRIC_DOCUMENT_SCHEMA, "version": version,
            "criteria": [dict(item) for item in rubric["criteria"]],
            "misconceptions": [dict(item) for item in rubric["misconceptions"]],
            "tick_scale": rubric.get("tick_scale"), "maximum_ticks": rubric.get("maximum_ticks"),
            "total_max_score": rubric["total_max_score"], "criteria_sha256": rubric["criteria_sha256"]}


def export_rubric(rubric):
    require(isinstance(rubric, dict) and isinstance(rubric.get("criteria"), list), "RUBRIC",
            "Thiếu cấu trúc tiêu chí chấm.", 422, [{"field": "rubric", "code": "object"}])
    version = rubric.get("version", 1)
    require(isinstance(version, int) and not isinstance(version, bool) and version >= 1, "RUBRIC_VERSION",
            "Phiên bản tiêu chí chấm không hợp lệ.", 422, [{"field": "version", "code": "integer"}])
    return {"version": version, "tick_scale": rubric.get("tick_scale"),
            "maximum_ticks": rubric.get("maximum_ticks"),
            "criteria": [dict(item) for item in rubric["criteria"]],
            "misconceptions": [dict(item) for item in rubric.get("misconceptions", [])]}


def revise_rubric(rubric, document):
    require(isinstance(rubric, dict) and isinstance(rubric.get("version"), int), "RUBRIC_VERSION",
            "Thiếu phiên bản tiêu chí chấm hiện tại.", 422, [{"field": "version", "code": "required"}])
    payload = dict(document)
    payload["version"] = rubric["version"] + 1
    return import_rubric(payload)


def learner_question_view(question, rubric):
    criteria = []
    for item in rubric["criteria"]:
        criteria.append({"id": item["id"], "name": item["name"], "description": item["description"],
                         "max_points": item["max_points"], "tick_scale": item.get("tick_scale"),
                         "maximum_ticks": item.get("maximum_ticks")})
    return {"question_id": str(question["id"]), "prompt": question["prompt"],
            "expected_outcome": question["expected_outcome"], "difficulty_level": question["difficulty_level"],
            "criteria": criteria}


def teacher_answer_key(question, rubric):
    return {"question_id": str(question["id"]),
            "criteria": [{"id": item["id"], "allowed_tick_values": list(item.get("allowed_tick_values", [])),
                          "maximum_ticks": item.get("maximum_ticks"), "target": item.get("target"),
                          "benchmark_exemplars": list(item.get("benchmark_exemplars", []))}
                         for item in rubric["criteria"]]}


def _require_concept_scope(c, actor, concept_id):
    concept = c.execute(
        'SELECT 1 FROM curriculum_concepts WHERE tenant_id=%s AND concept_id=%s',
        (actor.tenant_id, concept_id)).fetchone()
    if concept is None:
        foreign = c.execute(
            'SELECT boundary_concept_exists_other_tenant(%s,%s) AS exists_other',
            (actor.tenant_id, concept_id)).fetchone()['exists_other']
        require(not foreign, 'FORBIDDEN', 'Khái niệm nằm ngoài phạm vi hiện tại.', 403)
    require(concept is not None, 'CONCEPT_NOT_FOUND', 'Không tìm thấy khái niệm trong chương trình.', 422,
            [{'field': 'concept_id', 'code': 'not_found'}])


def review_criterion_mappings(c, actor, rubric):
    for criterion in rubric['criteria']:
        concept = criterion.get('concept_id')
        version = criterion.get('mapping_version')
        if concept is None and version is None:
            continue
        require(concept and type(version) is int and version > 0,
                'CRITERION_MAPPING_INVALID', 'Cần khái niệm và phiên bản ánh xạ.', 422)
        _require_concept_scope(c, actor, concept)
        version_row = c.execute(
            'SELECT status FROM curriculum_concept_versions '
            'WHERE tenant_id=%s AND concept_id=%s AND version=%s',
            (actor.tenant_id, concept, version)).fetchone()
        require(version_row is not None and version_row['status'] == 'ACTIVE',
                'CRITERION_MAPPING_INVALID', 'Khái niệm hoặc phiên bản ánh xạ không còn hiệu lực.', 422)
        criterion['mapping_reviewed_by'] = str(actor.user_id)
    rubric['criteria_sha256'] = criteria_sha256(rubric['criteria'])
