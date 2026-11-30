"""Idempotent student submission with a transactional scoring outbox."""
import hashlib
import json
from uuid import uuid4

from psycopg.types.json import Jsonb

from .assessment_common import (
    ANOMALOUS_VELOCITY_SECONDS,
    IDEMPOTENCY_KEY_MAX_LENGTH,
    MAX_SUBMISSION_LENGTH_CHARS,
    MIN_SUBMISSION_LENGTH_CHARS,
    as_uuid,
    current_rubric,
    ensure_enrolled,
    question_row,
    require_teacher,
    self_student,
)
from .errors import require
from .assignments import authorize_learner, require_available
from .scope import authorize_class
from .scoring_contract import NORMALIZATION_VERSION, answer_sha256, canonicalize_answer


def _snapshots(question, rubric):
    return (
        {
            "id": str(question["id"]),
            "concept_id": question["concept_id"],
            "title": question["title"],
            "prompt": question["prompt"],
            "expected_outcome": question["expected_outcome"],
            "difficulty_level": question["difficulty_level"],
        },
        {
            "id": str(rubric["id"]),
            "question_id": str(rubric["question_id"]),
            "version": rubric["version"],
            "total_max_score": float(rubric["total_max_score"]),
            "criteria": rubric["criteria"],
            "misconceptions": rubric["misconceptions"],
            "criteria_sha256": rubric["criteria_sha256"],
            "schema_version": rubric["schema_version"],
            **(rubric.get('proposal_policy') or {}),
        },
    )


def submission_window(due_date, allow_late_submissions, now):
    if due_date is None:
        return {"is_late": False, "closed": False}
    is_late = now > due_date
    return {"is_late": is_late, "closed": is_late and not allow_late_submissions}


def assignment_item_statuses(c, principal, assignment_id):
    student = self_student(c, principal)
    assignment_id = as_uuid(assignment_id)
    assignment = authorize_learner(c, principal.tenant_id, student['id'], assignment_id)
    rows = c.execute(
        """SELECT id,question_id,status,is_late FROM student_submissions
           WHERE tenant_id=%s AND assignment_id=%s AND student_id=%s""",
        (principal.tenant_id, assignment_id, student["id"]),
    ).fetchall()
    submitted = {row["question_id"]: row for row in rows}
    items = []
    for raw_question_id in assignment["question_ids"]:
        question_id = as_uuid(raw_question_id)
        row = submitted.get(question_id)
        items.append({
            "question_id": str(question_id),
            "submission_id": str(row["id"]) if row is not None else None,
            "status": row["status"] if row is not None else "NOT_SUBMITTED",
            "is_late": row["is_late"] if row is not None else False,
        })
    return {"assignment_id": str(assignment_id), "items": items, "total": len(items)}


def _receipt(row, replayed):
    return {
        "id": str(row["id"]),
        "submission_id": str(row["id"]),
        "assignment_id": str(row["assignment_id"]),
        "student_id": str(row["student_id"]),
        "question_id": str(row["question_id"]),
        "status": row["status"],
        "submitted_at": row["submitted_at"].isoformat(),
        "is_late": row["is_late"],
        "anomaly_flags": row["anomaly_flags"],
        "response_duration_seconds": row["response_duration_seconds"],
        "replayed": replayed,
    }


def validate_published_answer(question, answer):
    if question.get('question_type') in {'MCQ', 'TRUE_FALSE'}:
        require(answer in {choice['id'] for choice in question['choices']},
                'ANSWER_CHOICE_INVALID', 'Lựa chọn không hợp lệ.', 422)
    else:
        require(len(answer.strip()) >= MIN_SUBMISSION_LENGTH_CHARS,
                'EMPTY_SUBMISSION', 'Bài làm trống hoặc quá ngắn.', 400)


def submit_answer(c, principal, assignment_id, body):
    student = self_student(c, principal)
    assignment_id, question_id = as_uuid(assignment_id), as_uuid(body.get("question_id"))
    raw_answer = body.get("answer_text")
    key = body.get("idempotency_key")
    require(isinstance(key, str) and 1 <= len(key) <= IDEMPOTENCY_KEY_MAX_LENGTH, "IDEMPOTENCY_KEY_REQUIRED",
            "Yêu cầu cần mã nộp bài hợp lệ.", 400)
    require(isinstance(raw_answer, str) and len(raw_answer) <= MAX_SUBMISSION_LENGTH_CHARS, "PAYLOAD_TOO_LARGE",
            "Bài làm vượt quá độ dài cho phép.", 400)
    answer = canonicalize_answer(raw_answer)
    assignment = authorize_learner(c, principal.tenant_id, student["id"], assignment_id)

    existing = c.execute(
        "SELECT * FROM student_submissions WHERE tenant_id=%s AND student_id=%s AND idempotency_key=%s",
        (principal.tenant_id, student["id"], key),
    ).fetchone()
    if existing is not None:
        require(existing["assignment_id"] == assignment_id and existing["question_id"] == question_id
                and existing["answer_text"] == answer, "IDEMPOTENCY_CONFLICT",
                "Mã nộp bài đã được dùng với nội dung khác.", 409)
        return _receipt(existing, True), 200

    prior = c.execute(
        """SELECT * FROM student_submissions WHERE tenant_id=%s AND assignment_id=%s AND student_id=%s
           AND question_id=%s FOR UPDATE""",
        (principal.tenant_id, assignment_id, student["id"], question_id),
    ).fetchone()
    require(prior is None, "ALREADY_SUBMITTED", "Bài làm đã được nộp trước đó.", 409)

    require_available(c, principal.tenant_id, student['id'], assignment)
    require(str(question_id) in assignment['question_ids'], 'NOT_FOUND', 'Câu hỏi không thuộc bài tập.', 404)
    frozen = assignment['published_snapshot'][str(question_id)]
    question_snapshot, rubric_snapshot = frozen['question'], frozen['rubric']
    rubric = {'id': as_uuid(rubric_snapshot['id'])}
    validate_published_answer(question_snapshot, answer)
    is_late = False

    duration = body.get("response_duration_seconds")
    require(duration is None or (isinstance(duration, int) and not isinstance(duration, bool) and duration >= 0),
            "DURATION", "Thời lượng làm bài không hợp lệ.", 422, [{"field": "response_duration_seconds", "code": "range"}])
    flags = ["ANOMALOUS_VELOCITY"] if duration is not None and duration < ANOMALOUS_VELOCITY_SECONDS else []

    submission_id, intent_id = uuid4(), uuid4()
    row = c.execute(
        """INSERT INTO student_submissions(tenant_id,id,assignment_id,student_id,question_id,rubric_id,answer_text,
             answer_sha256,answer_normalization_version,question_snapshot,rubric_snapshot,idempotency_key,is_late,
             anomaly_flags,response_duration_seconds,status)
           VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'QUEUED') RETURNING *""",
        (principal.tenant_id, submission_id, assignment_id, student["id"], question_id, rubric["id"], answer,
         answer_sha256(answer), NORMALIZATION_VERSION, Jsonb(question_snapshot), Jsonb(rubric_snapshot), key,
         is_late, Jsonb(flags), duration),
    ).fetchone()
    c.execute(
        """INSERT INTO outbox_scoring_intents(tenant_id,id,submission_id,status,next_retry_at)
           VALUES(%s,%s,%s,'PENDING',now())""",
        (principal.tenant_id, intent_id, submission_id),
    )
    c.execute("DELETE FROM student_drafts WHERE tenant_id=%s AND assignment_id=%s AND student_id=%s AND question_id=%s",
              (principal.tenant_id, assignment_id, student["id"], question_id))
    return _receipt(row, False), 201


def submission_status(c, principal, submission_id):
    submission_id = as_uuid(submission_id)
    row = c.execute("SELECT * FROM student_submissions WHERE tenant_id=%s AND id=%s",
                    (principal.tenant_id, submission_id)).fetchone()
    require(row is not None, "NOT_FOUND", "Không tìm thấy bài làm.", 404)
    owner = c.execute("SELECT user_id FROM students WHERE tenant_id=%s AND id=%s",
                      (principal.tenant_id, row["student_id"])).fetchone()
    if owner is not None and owner['user_id'] == principal.user_id:
        authorize_learner(c, principal.tenant_id, row['student_id'], row['assignment_id'])
    if owner is None or owner["user_id"] != principal.user_id:
        require_teacher(c, principal)
        assignment = c.execute("SELECT class_id FROM assignments WHERE tenant_id=%s AND id=%s",
                               (principal.tenant_id, row["assignment_id"])).fetchone()
        authorize_class(c, principal, assignment["class_id"], "read")
    evaluation = c.execute(
        "SELECT * FROM student_evaluations WHERE tenant_id=%s AND submission_id=%s",
        (principal.tenant_id, submission_id),
    ).fetchone()
    return {"submission_id": str(row["id"]), "status": row["status"], "is_late": row["is_late"],
            "anomaly_flags": row["anomaly_flags"], "submitted_at": row["submitted_at"].isoformat(),
            "response_duration_seconds": row["response_duration_seconds"],
            "answer_text": row["answer_text"], "answer_normalization_version": row["answer_normalization_version"],
            "evaluation": _evaluation_view(evaluation) if evaluation else None}


def _evaluation_view(row):
    return {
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
    }


def _paper_reconcile(c, tenant_id, import_row, revision):
    expected_ids = sorted(str(as_uuid(slot["question_id"])) for slot in import_row["expected_items"])
    assignment = c.execute("SELECT * FROM assignments WHERE tenant_id=%s AND id=%s",
                           (tenant_id, import_row["assignment_id"])).fetchone()
    require(assignment is not None, "NOT_FOUND", "Không tìm thấy bài tập.", 404)
    assignment_ids = {str(as_uuid(value)) for value in assignment["question_ids"]}
    items, seen = [], set()
    for item in revision["items"]:
        question_id = str(as_uuid(item.get("question_id")))
        text = item.get("corrected_text")
        require(isinstance(text, str) and 1 <= len(text.strip())
                <= MAX_SUBMISSION_LENGTH_CHARS, "PAPER_ITEM_TEXT", "Nội dung trả lời không hợp lệ.", 422)
        require(question_id not in seen, "PAPER_DUPLICATE_ITEM", "Câu hỏi bị lặp.", 422)
        require(question_id in assignment_ids, "PAPER_ASSIGNMENT", "Câu hỏi không thuộc bài tập.", 422)
        seen.add(question_id)
        items.append({"question_id": question_id, "corrected_text": canonicalize_answer(text),
                      "source_region_id": item.get("source_region_id")})
    require(sorted(seen) == expected_ids, "PAPER_INVENTORY",
            "Danh sách câu trả lời không khớp bản trích xuất.", 422)
    return items, assignment


def submit_paper_revision(c, principal, *, import_id, expected_revision, idempotency_key):
    require_teacher(c, principal, "import")
    import_row = c.execute("SELECT * FROM paper_imports WHERE tenant_id=%s AND id=%s FOR UPDATE",
                           (principal.tenant_id, as_uuid(import_id))).fetchone()
    require(import_row is not None, "PAPER_SCOPE", "Không có quyền truy cập lượt nhập.", 403)
    authorize_class(c, principal, import_row["class_id"], "import")
    require(import_row["status"] == "REVIEWABLE", "PAPER_REVIEW_REQUIRED",
            "Bản nhập chưa sẵn sàng để nộp.", 422)
    revision = c.execute("SELECT * FROM paper_transcription_revisions WHERE tenant_id=%s AND import_id=%s "
                         "AND revision=%s", (principal.tenant_id, import_row["id"], expected_revision)).fetchone()
    require(revision is not None, "PAPER_REVISION_CONFLICT", "Bản hiệu chỉnh không còn hiệu lực.", 409)
    require(revision["revision"] == import_row["review_revision"], "PAPER_REVISION_CONFLICT",
            "Bản hiệu chỉnh đã bị thay thế.", 409)
    learner_id = revision["learner_id"]
    items, assignment = _paper_reconcile(c, principal.tenant_id, import_row, revision)
    assignment = authorize_learner(c, principal.tenant_id, learner_id, assignment["id"])
    require(isinstance(idempotency_key, str) and 1 <= len(idempotency_key) <= IDEMPOTENCY_KEY_MAX_LENGTH,
            "IDEMPOTENCY_KEY_REQUIRED", "Yêu cầu cần mã thao tác hợp lệ.", 400)
    payload_hash = hashlib.sha256(json.dumps({"import_id": str(import_row["id"]),
                                              "revision": revision["revision"],
                                              "learner_id": str(learner_id),
                                              "idempotency_key": idempotency_key},
                                             sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
    existing = c.execute("SELECT * FROM paper_submission_bindings WHERE tenant_id=%s AND import_id=%s "
                         "AND revision=%s AND learner_id=%s",
                         (principal.tenant_id, import_row["id"], revision["revision"], learner_id)).fetchall()
    if existing:
        require(all(row["payload_hash"] == payload_hash for row in existing), "IDEMPOTENCY_CONFLICT",
                "Mã thao tác đã được dùng với nội dung khác.", 409)
        return {"import_id": str(import_row["id"]), "revision": revision["revision"],
                "student_id": str(learner_id), "submission_ids": [str(row["submission_id"]) for row in existing],
                "replayed": True}
    require_available(c, principal.tenant_id, learner_id, assignment)
    submission_ids = []
    for item in items:
        frozen = assignment['published_snapshot'][item['question_id']]
        question_snapshot, rubric_snapshot = frozen['question'], frozen['rubric']
        question = {'id': as_uuid(question_snapshot['id'])}
        validate_published_answer(question_snapshot, item['corrected_text'])
        rubric = {'id': as_uuid(rubric_snapshot['id'])}
        binding_key = hashlib.sha256(f"{idempotency_key}:{item['question_id']}".encode("utf-8")).hexdigest()
        submission_id, intent_id = uuid4(), uuid4()
        row = c.execute(
            """INSERT INTO student_submissions(tenant_id,id,assignment_id,student_id,question_id,rubric_id,
                 answer_text,answer_sha256,answer_normalization_version,question_snapshot,rubric_snapshot,
                 idempotency_key,is_late,anomaly_flags,response_duration_seconds,status)
               VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,false,%s,NULL,'QUEUED') RETURNING id""",
            (principal.tenant_id, submission_id, assignment["id"], learner_id, question["id"], rubric["id"],
             item["corrected_text"], answer_sha256(item["corrected_text"]), NORMALIZATION_VERSION,
             Jsonb(question_snapshot), Jsonb(rubric_snapshot), binding_key, Jsonb([])),
        ).fetchone()
        c.execute("""INSERT INTO outbox_scoring_intents(tenant_id,id,submission_id,status,next_retry_at)
                     VALUES(%s,%s,%s,'PENDING',now())""", (principal.tenant_id, intent_id, submission_id))
        c.execute("""INSERT INTO paper_submission_bindings(tenant_id,id,import_id,revision,learner_id,
                     submission_id,outbox_id,idempotency_key,payload_hash)
                     VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                  (principal.tenant_id, uuid4(), import_row["id"], revision["revision"], learner_id,
                   submission_id, intent_id, binding_key, payload_hash))
        submission_ids.append(str(row["id"]))
    return {"import_id": str(import_row["id"]), "revision": revision["revision"], "student_id": str(learner_id),
            "submission_ids": submission_ids, "replayed": False}
