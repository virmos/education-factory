"""Idempotent 15-second draft auto-save for student free responses."""
from .assessment_common import MAX_SUBMISSION_LENGTH_CHARS, as_uuid, ensure_enrolled, self_student
from .errors import require
from .assignments import authorize_learner, require_available


def _assignment_question(c, tenant_id, student_id, assignment_id, question_id):
    assignment = authorize_learner(c, tenant_id, student_id, assignment_id)
    require_available(c, tenant_id, student_id, assignment)
    require(str(question_id) in assignment["question_ids"], "NOT_FOUND", "Câu hỏi không thuộc bài tập này.", 404)
    return assignment


def _draft_response(row):
    return {
        "assignment_id": str(row["assignment_id"]),
        "student_id": str(row["student_id"]),
        "question_id": str(row["question_id"]),
        "draft_text": row["draft_text"],
        "character_count": len(row["draft_text"]),
        "draft_saved_at": row["last_saved_at"].isoformat(),
    }


def upsert_draft(c, principal, assignment_id, body):
    student = self_student(c, principal)
    assignment_id, question_id = as_uuid(assignment_id), as_uuid(body.get("question_id"))
    text = body.get("draft_text", "")
    require(isinstance(text, str) and len(text) <= MAX_SUBMISSION_LENGTH_CHARS, "PAYLOAD_TOO_LARGE",
            "Bản nháp vượt quá độ dài cho phép.", 400)
    _assignment_question(c, principal.tenant_id, student["id"], assignment_id, question_id)
    row = c.execute(
        """INSERT INTO student_drafts(tenant_id,assignment_id,student_id,question_id,draft_text,last_saved_at)
           VALUES(%s,%s,%s,%s,%s,now())
           ON CONFLICT(tenant_id,assignment_id,student_id,question_id)
           DO UPDATE SET draft_text=EXCLUDED.draft_text,last_saved_at=now() RETURNING *""",
        (principal.tenant_id, assignment_id, student["id"], question_id, text),
    ).fetchone()
    return _draft_response(row)


def get_draft(c, principal, assignment_id, question_id):
    student = self_student(c, principal)
    assignment_id, question_id = as_uuid(assignment_id), as_uuid(question_id)
    _assignment_question(c, principal.tenant_id, student["id"], assignment_id, question_id)
    row = c.execute(
        "SELECT * FROM student_drafts WHERE tenant_id=%s AND assignment_id=%s AND student_id=%s AND question_id=%s",
        (principal.tenant_id, assignment_id, student["id"], question_id),
    ).fetchone()
    if row is None:
        return {"assignment_id": str(assignment_id), "student_id": str(student["id"]),
                "question_id": str(question_id), "character_count": 0, "draft_saved_at": None}
    return _draft_response(row)
