"""Teacher review queue, score override and immutable audit of grade changes."""
from decimal import Decimal, InvalidOperation
from uuid import uuid4

from psycopg.types.json import Jsonb

from .assessment_common import as_uuid, require_teacher
from .errors import require
from .scope import authorize_class
from .scoring_contract import answer_sha256
from .knowledge_diagnostics import recompute_for_submission
from . import evidence_events

_AUDIT_ACTOR = "actor_id"


def edit_feedback(row, payload):
    feedback = payload.get("updated_feedback")
    if feedback is None:
        return row["feedback_text"]
    require(isinstance(feedback, str) and len(feedback) <= 5000, "REVIEW_FEEDBACK", "Nhận xét không hợp lệ.", 422,
            [{"field": "updated_feedback", "code": "length"}])
    return feedback


def learner_feedback(submission, evaluation):
    answer = submission["answer_text"]
    digest = answer_sha256(answer)
    criteria = []
    for item in evaluation.get("criteria_scores", []):
        quote = item.get("evidence_quote") or ""
        anchor = item.get("evidence_anchor")
        if anchor is not None:
            require(anchor.get("answer_sha256") == digest, "FEEDBACK_BINDING",
                    "Phản hồi không gắn với bài làm của học sinh.", 422,
                    [{"field": "feedback", "code": "binding"}])
        if quote:
            require(quote in answer, "FEEDBACK_BINDING", "Trích dẫn phản hồi không thuộc bài làm của học sinh.",
                    422, [{"field": "feedback.evidence_quote", "code": "binding"}])
        criteria.append({"criterion_id": item["criterion_id"], "awarded_points": item["awarded_points"],
                         "max_points": item["max_points"], "feedback_text": item.get("reasoning", ""),
                         "evidence_quote": quote})
    return {"student_id": str(submission["student_id"]), "submission_id": str(submission["id"]),
            "total_score": evaluation["total_score"], "feedback_text": evaluation["feedback_text"],
            "criteria": criteria}


def review_batch(requested_ids, decisions):
    requested = [str(item) for item in requested_ids]
    require(len(requested) == len(set(requested)), "BATCH_REVIEW", "Mã kết quả chấm bị lặp.", 422,
            [{"field": "evaluation_ids", "code": "duplicate"}])
    indexed = {}
    for decision in decisions:
        key = str(decision["evaluation_id"])
        require(key in set(requested) and key not in indexed, "BATCH_REVIEW",
                "Kết quả hàng loạt không khớp yêu cầu.", 422, [{"field": "evaluation_ids", "code": "mismatch"}])
        indexed[key] = decision
    require(set(indexed) == set(requested), "BATCH_REVIEW", "Kết quả hàng loạt thiếu mã yêu cầu.", 422,
            [{"field": "evaluation_ids", "code": "missing"}])
    items, approved_ids, rejected = [], [], []
    for key in requested:
        decision = indexed[key]
        if decision.get("approved"):
            approved_ids.append(key)
            items.append({"id": key, "state": "APPROVED", "total_score": decision["result"].get("total_score"),
                          "result": decision["result"]})
        else:
            reason = decision.get("reason", "ERROR")
            rejected.append({"id": key, "reason": reason})
            items.append({"id": key, "state": "REJECTED", "reason": reason})
    return {"requested_ids": requested, "approved_ids": approved_ids, "approved": len(approved_ids),
            "rejected": rejected, "items": items, "state": "READY" if not rejected else "PARTIAL"}


def mutation_fields(receipt):
    return {"schema_version": receipt["schema_version"], "evidence_revision": receipt["evidence_revision"],
            "evidence_event_id": receipt["event_id"], "target_watermark": receipt["target_watermark"],
            "projection_state": receipt["projection_state"]}


def _dec(value, field, message):
    require(isinstance(value, (int, float)) and not isinstance(value, bool), "REVIEW_VALUE", message, 422,
            [{"field": field, "code": "number"}])
    try:
        number = Decimal(str(value))
        require(number.is_finite(), 'REVIEW_VALUE', message, 422,
                [{'field': field, 'code': 'finite'}])
        return number
    except (InvalidOperation, ValueError):
        require(False, "REVIEW_VALUE", message, 422, [{"field": field, "code": "number"}])


def _evaluation_view(row, submission=None, student=None, question=None):
    view = {
        "id": str(row["id"]),
        "submission_id": str(row["submission_id"]),
        "total_score": float(row["total_score"]),
        "max_score": float(row["max_score"]),
        "criteria_scores": row["criteria_scores"],
        "detected_misconceptions": row["detected_misconceptions"],
        "feedback_text": row["feedback_text"],
        "confidence_score": float(row["confidence_score"]),
        "state": row["state"],
        "semantic_state": row["semantic_state"],
        "teacher_notes": row["teacher_notes"],
        "reviewed_by": str(row["reviewed_by"]) if row["reviewed_by"] else None,
        "reviewed_at": row["reviewed_at"].isoformat() if row["reviewed_at"] else None,
        "evidence_revision": row.get('evidence_revision'),
    }
    if submission is not None:
        view["submitted_at"] = submission["submitted_at"].isoformat()
        view["is_late"] = submission["is_late"]
        view["anomaly_flags"] = submission["anomaly_flags"]
        view["student_id"] = str(submission["student_id"])
        view["question_id"] = str(submission["question_id"])
        view["answer_text"] = submission["answer_text"]
    if student is not None:
        view["student_name"] = student["display_name"]
    if question is not None:
        view["question_title"] = question["title"]
    view["needs_review"] = (row["state"] == "PENDING_REVIEW" or float(row["confidence_score"]) < 0.85
                            or bool(row["detected_misconceptions"]) or bool(
                                submission and submission["anomaly_flags"]))
    return view


def _context(c, actor, evaluation_id, lock=False):
    row = c.execute("SELECT * FROM student_evaluations WHERE tenant_id=%s AND id=%s"
                    + (" FOR UPDATE" if lock else ""), (actor.tenant_id, as_uuid(evaluation_id))).fetchone()
    require(row is not None, "NOT_FOUND", "Không tìm thấy kết quả chấm.", 404)
    submission = c.execute("SELECT * FROM student_submissions WHERE tenant_id=%s AND id=%s",
                           (actor.tenant_id, row["submission_id"])).fetchone()
    assignment = c.execute("SELECT * FROM assignments WHERE tenant_id=%s AND id=%s",
                           (actor.tenant_id, submission["assignment_id"])).fetchone()
    return row, submission, assignment


def review_queue(c, actor, class_id, state=None, needs_review=None, offset=0, limit=50):
    """Return one page of the scoped review queue.

    Offset paging follows the immutable total order (submitted_at DESC, id).
    Approving or correcting a row never moves rows already listed, so paging
    the all-state queue cannot silently drop or duplicate rows under unrelated
    edits. Rows inserted with a newer submitted_at shift later pages, so plain
    offsets are not repeatable across inserts; clients re-fetch offset 0 after a
    mutation. total is authoritative for the same scoped filters as the page.
    """
    require_teacher(c, actor)
    class_id = as_uuid(class_id)
    authorize_class(c, actor, class_id, "read")
    page_size = min(max(limit, 1), 200)
    offset = max(offset, 0)
    clauses = ["e.tenant_id=%s", "a.class_id=%s"]
    params = [actor.tenant_id, class_id]
    if state:
        clauses.append("e.state=%s")
        params.append(state)
    if needs_review:
        clauses.append("(e.state='PENDING_REVIEW' OR e.confidence_score<0.85 OR e.detected_misconceptions<>'[]'::jsonb)")
    joins = """JOIN student_submissions s ON s.tenant_id=e.tenant_id AND s.id=e.submission_id
               JOIN assignments a ON a.tenant_id=s.tenant_id AND a.id=s.assignment_id"""
    where = " AND ".join(clauses)
    total = int(c.execute(
        f"SELECT count(*) AS total FROM student_evaluations e {joins} WHERE {where}",
        tuple(params)).fetchone()["total"])
    rows = c.execute(
        f"""SELECT e.*, h.evidence_revision, s.answer_text, s.submitted_at, s.is_late, s.anomaly_flags, s.student_id, s.question_id,
              st.display_name AS student_name, q.title AS question_title
            FROM student_evaluations e
            {joins}
            LEFT JOIN evaluation_evidence_heads h ON h.tenant_id=e.tenant_id AND h.evaluation_id=e.id
            JOIN students st ON st.tenant_id=s.tenant_id AND st.id=s.student_id
            JOIN questions q ON q.tenant_id=s.tenant_id AND q.id=s.question_id
            WHERE {where}
            ORDER BY s.submitted_at DESC, e.id
            LIMIT %s OFFSET %s""",
        (*params, page_size, offset),
    ).fetchall()
    items = []
    for row in rows:
        submission = {key: row[key] for key in ("answer_text", "submitted_at", "is_late", "anomaly_flags",
                                                "student_id", "question_id")}
        student = {"display_name": row["student_name"]}
        question = {"title": row["question_title"]}
        items.append(_evaluation_view(row, submission, student, question))
    next_offset = offset + len(items)
    return {"class_id": str(class_id), "items": items, "total": total, "offset": offset,
            "limit": page_size, "page_size": page_size, "has_more": next_offset < total,
            "next_offset": next_offset if next_offset < total else None}


def _apply_criteria(row, overrides, answer=None, review_reason=None, rubric=None):
    criteria = [dict(item) for item in row["criteria_scores"]]
    by_id = {item["criterion_id"]: item for item in criteria}
    rubric = rubric or {}
    definitions = {item.get('id', item.get('criterion_id')): item for item in rubric.get('criteria', [])
                   if isinstance(item, dict)}
    seen = set()
    for override in overrides:
        cid = override.get("criterion_id")
        require(cid in by_id and cid not in seen, "REVIEW_CRITERIA", "Tiêu chí ghi đè không hợp lệ.", 422,
                [{"field": "criteria_overrides", "code": "unknown"}])
        seen.add(cid)
        points = _dec(override.get("awarded_points"), "criteria_overrides.awarded_points", "Điểm ghi đè không hợp lệ.")
        require(Decimal("0") <= points <= Decimal(str(by_id[cid]["max_points"])), "REVIEW_BOUNDS",
                "Điểm ghi đè vượt quá điểm tối đa.", 422, [{"field": "criteria_overrides.awarded_points", "code": "range"}])
        definition = definitions.get(cid, {})
        scale = definition.get('tick_scale') or rubric.get('tick_scale') or 100
        ticks = points * scale
        require(ticks == ticks.to_integral_value(), 'REVIEW_TICKS',
                'Điểm phải khớp đơn vị điểm của rubric đã phát hành.', 422)
        ticks = int(ticks)
        require(override.get('score_ticks') is None or override['score_ticks'] == ticks,
                'REVIEW_TICKS', 'Số tick không khớp điểm tiêu chí.', 422)
        allowed = definition.get('allowed_tick_values')
        require(allowed is None or ticks in allowed, 'REVIEW_TICKS',
                'Điểm không thuộc tập điểm cho phép của rubric.', 422)
        changed = Decimal(str(by_id[cid]['awarded_points'])) != points
        by_id[cid]["awarded_points"] = float(points)
        by_id[cid].update(proposed_ticks=ticks, tick_scale=scale, component_score=None)
        action = override.get('evidence_action')
        if changed and not action and review_reason:
            by_id[cid]['reasoning'] = review_reason
            by_id[cid]['explanation_source'] = 'TEACHER_REVIEW_REASON'
        if action:
            from .scoring_contract import find_anchor
            item = by_id[cid]
            quote = item.get('evidence_quote') if action == 'PRESERVE' else override.get('evidence_quote')
            if action == 'UNAVAILABLE':
                quote = ''
            else:
                require(bool(quote) and answer is not None and quote in answer, 'FEEDBACK_BINDING',
                        'Trích dẫn phải thuộc bài làm hiện tại.', 422)
            reasoning = override.get('reasoning') or (item.get('reasoning') if action == 'PRESERVE' else None)
            require(bool(reasoning) and len(reasoning.strip()) >= 5, 'REVIEW_EXPLANATION',
                    'Cần giải thích cho từng tiêu chí đã chấm lại.', 422)
            item.update(evidence_quote=quote, evidence_anchor=find_anchor(answer, quote), reasoning=reasoning,
                        evidence_availability='UNAVAILABLE' if action == 'UNAVAILABLE' else 'GROUNDED')
    return criteria


def _apply_score(c, actor, row, payload, action, request_id=None):
    reason = payload.get("reason")
    require(isinstance(reason, str) and 5 <= len(reason) <= 500, "REVIEW_REASON",
            "Cần nêu lý do chỉnh điểm.", 422, [{"field": "reason", "code": "length"}])
    new_total = _dec(payload.get("override_total_score"), "override_total_score", "Điểm ghi đè không hợp lệ.")
    require(Decimal("0") <= new_total <= Decimal(str(row["max_score"])), "REVIEW_BOUNDS",
            "Điểm ghi đè vượt quá điểm tối đa.", 422, [{"field": "override_total_score", "code": "range"}])
    submission = c.execute('SELECT answer_text,rubric_snapshot FROM student_submissions WHERE tenant_id=%s AND id=%s',
                           (actor.tenant_id, row['submission_id'])).fetchone()
    overrides = payload.get('criteria_overrides') or []
    criteria = _apply_criteria(row, overrides, submission['answer_text'], reason.strip(), submission['rubric_snapshot'])
    summed = sum(Decimal(str(item["awarded_points"])) for item in criteria)
    require(payload.get("criteria_overrides") or summed == new_total,
            "CRITERION_ALLOCATION_REQUIRED", "Cần phân bổ điểm cho từng tiêu chí.", 422)
    require(summed == new_total, "REVIEW_SUM", "Tổng điểm không khớp các tiêu chí ghi đè.", 422,
            [{"field": "override_total_score", "code": "sum"}])
    human_regraded = (bool(criteria) and all(item.get('evidence_action') for item in overrides) and
        {item['criterion_id'] for item in payload.get('criteria_overrides') or []} ==
        {item['criterion_id'] for item in criteria}) or row.get('human_regraded', False)
    feedback = edit_feedback(row, payload)
    if payload.get('updated_feedback') is None and (new_total != Decimal(str(row['total_score']))
                                                  or criteria != row['criteria_scores']):
        feedback = f"Giáo viên đã xác nhận {new_total:g}/{Decimal(str(row['max_score'])):g}. {reason.strip()}"
    updated = c.execute(
        """UPDATE student_evaluations SET total_score=%s,criteria_scores=%s,feedback_text=%s,state='TEACHER_APPROVED',
           reviewed_by=%s,reviewed_at=now(),teacher_notes=%s,semantic_state='REVIEWABLE',human_regraded=%s
           WHERE tenant_id=%s AND id=%s RETURNING *""",
        (new_total, Jsonb(criteria), feedback, actor.user_id,
         reason.strip(), human_regraded, actor.tenant_id, row["id"]),
    ).fetchone()
    c.execute(
        """INSERT INTO audit_events(tenant_id,id,actor_id,action,target_id,request_id,outcome,detail)
           VALUES(%s,%s,%s,%s,%s,%s,'SUCCESS',%s)""",
        (actor.tenant_id, uuid4(), actor.user_id, action, str(row["id"]), request_id or uuid4(),
         Jsonb({"previous_score": float(row["total_score"]), "new_score": float(new_total),
                "previous_feedback": row['feedback_text'], "previous_criteria": row['criteria_scores'],
                "reason": reason.strip(), "misconceptions": row["detected_misconceptions"]})),
    )
    return updated


def override(c, actor, evaluation_id, payload, request_id=None, idempotency_key=None):
    row, submission, assignment = _context(c, actor, evaluation_id, lock=True)
    authorize_class(c, actor, assignment["class_id"], "instruct")
    require(row["state"] in {"PENDING_REVIEW", "AUTO_VERIFIED", "FLAGGED"}, "REVIEW_STATE",
            "Kết quả chấm không ở trạng thái có thể chỉnh sửa.", 409)
    updated = _apply_score(c, actor, row, payload, "SCORE_OVERRIDE", request_id)
    recompute_for_submission(c, actor.tenant_id, submission["id"])
    receipt = evidence_events.append_authority(c, actor, updated, submission, assignment, kind="CONFIRMED",
                                               reason="", idempotency_key=idempotency_key, payload=payload)
    return {**_evaluation_view(updated), **mutation_fields(receipt)}


def correct(c, actor, evaluation_id, payload, request_id=None, idempotency_key=None):
    row, submission, assignment = _context(c, actor, evaluation_id, lock=True)
    authorize_class(c, actor, assignment["class_id"], "instruct")
    require(row["state"] in {"PENDING_REVIEW", "AUTO_VERIFIED", "FLAGGED", "TEACHER_APPROVED"}, "REVIEW_STATE",
            "Kết quả chấm không ở trạng thái có thể chỉnh sửa.", 409)
    require(evidence_events.head_for(c, actor.tenant_id, row["id"]) is not None, "EVIDENCE_STATE_INVALID",
            "Chưa có bằng chứng đã xác nhận để chỉnh sửa.", 422)
    head = evidence_events.head_for(c, actor.tenant_id, row['id'])
    require(payload.get('expected_evidence_revision') == head['evidence_revision'],
            'EVIDENCE_REVISION_STALE', 'Bằng chứng đã thay đổi, hãy tải lại.', 409)
    updated = _apply_score(c, actor, row, payload, "SCORE_CORRECTION", request_id)
    recompute_for_submission(c, actor.tenant_id, submission["id"])
    receipt = evidence_events.append_authority(c, actor, updated, submission, assignment, kind="CORRECTED",
                                               expected_revision=payload.get("expected_evidence_revision"),
                                               idempotency_key=idempotency_key, payload=payload)
    return {**_evaluation_view(updated), **mutation_fields(receipt)}


def approve(c, actor, evaluation_id, request_id=None, reason=None, idempotency_key=None):
    row, submission, assignment = _context(c, actor, evaluation_id, lock=True)
    authorize_class(c, actor, assignment["class_id"], "instruct")
    require(row["state"] in {"PENDING_REVIEW", "AUTO_VERIFIED", "FLAGGED"}, "REVIEW_STATE",
            "Kết quả chấm đã được xử lý.", 409)
    override_reason = reason.strip() if isinstance(reason, str) else ""
    if row["semantic_state"] == "CONTRADICTED":
        require(len(override_reason) >= 5, "SEMANTIC_OVERRIDE_REQUIRED",
                "Đề xuất trái ngữ nghĩa cần lý do ghi đè rõ ràng.", 409,
                [{"field": "reason", "code": "required"}])
    updated = c.execute(
        """UPDATE student_evaluations SET state='TEACHER_APPROVED',reviewed_by=%s,reviewed_at=now(),
           semantic_state='REVIEWABLE' WHERE tenant_id=%s AND id=%s RETURNING *""",
        (actor.user_id, actor.tenant_id, row["id"]),
    ).fetchone()
    c.execute(
        """INSERT INTO audit_events(tenant_id,id,actor_id,action,target_id,request_id,outcome,detail)
           VALUES(%s,%s,%s,'SCORE_APPROVE',%s,%s,'SUCCESS',%s)""",
        (actor.tenant_id, uuid4(), actor.user_id, str(row["id"]), request_id or uuid4(),
         Jsonb({"previous_score": float(row["total_score"]), "new_score": float(row["total_score"]),
                "reason": override_reason or "Xác nhận điểm tự động",
                "semantic_state": row["semantic_state"]})),
    )
    recompute_for_submission(c, actor.tenant_id, submission["id"])
    receipt = evidence_events.append_authority(c, actor, updated, submission, assignment, kind="CONFIRMED",
                                               reason=override_reason, idempotency_key=idempotency_key,
                                               payload={"operation": "APPROVE", "evaluation_id": str(row["id"]),
                                                        "reason": override_reason})
    return {**_evaluation_view(updated), **mutation_fields(receipt)}


def batch_approve(c, actor, class_id, evaluation_ids, request_id=None):
    require_teacher(c, actor)
    authorize_class(c, actor, as_uuid(class_id), "instruct")
    decisions = []
    for evaluation_id in evaluation_ids:
        try:
            decisions.append({"evaluation_id": str(evaluation_id), "approved": True,
                              "result": approve(c, actor, evaluation_id, request_id)})
        except Exception as exc:
            decisions.append({"evaluation_id": str(evaluation_id), "approved": False,
                              "reason": getattr(exc, "code", "ERROR")})
    return {"class_id": str(class_id), **review_batch([str(item) for item in evaluation_ids], decisions)}
