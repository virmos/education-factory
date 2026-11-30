"""Shared constants and scope helpers for the adaptive assessment subsystem."""
from decimal import Decimal
from uuid import UUID

from .errors import require
from .scope import active_user

DRAFT_AUTOSAVE_INTERVAL_SECONDS = 15
MAX_SUBMISSION_LENGTH_CHARS = 20000
MIN_SUBMISSION_LENGTH_CHARS = 2
IDEMPOTENCY_KEY_MAX_LENGTH = 128
SCORING_JOB_TIMEOUT_SECONDS = 180
LLM_SCORING_TEMPERATURE = 0.0
AUTO_APPROVAL_CONFIDENCE_THRESHOLD = Decimal("0.92")
MIN_EVIDENCE_FOR_CORROBORATION = 2
RECOMMENDED_QUESTIONS_COUNT = 2
MAX_GRAPH_TRAVERSAL_DEPTH = 4
MASTERY_SUCCESS_THRESHOLD = Decimal("0.6")
ANOMALOUS_VELOCITY_SECONDS = 5


def as_uuid(value):
    try:
        return value if isinstance(value, UUID) else UUID(str(value))
    except (TypeError, ValueError):
        require(False, "INVALID_ID", "Mã định danh không hợp lệ.", 400)


def require_teacher(c, principal, action="read"):
    user = active_user(c, principal)
    require(user["role"] in {"teacher", "lead", "administrator"}, "FORBIDDEN",
            "Chỉ giáo viên được thực hiện thao tác này.", 403)
    return user


def self_student(c, principal, student_id=None, lock=False, active_only=True):
    active_user(c, principal)
    row = c.execute(
        "SELECT * FROM students WHERE tenant_id=%s AND user_id=%s"
        + (" AND active" if active_only else "")
        + (" FOR UPDATE" if lock else ""),
        (principal.tenant_id, principal.user_id),
    ).fetchone()
    require(row is not None, "FORBIDDEN", "Không có quyền truy cập bài làm.", 403)
    if student_id is not None:
        require(row["id"] == as_uuid(student_id), "FORBIDDEN", "Không có quyền truy cập bài làm.", 403)
    return row


def student_class_id(c, tenant_id, student_id):
    row = c.execute(
        """SELECT e.class_id FROM enrollments e WHERE e.tenant_id=%s AND e.student_id=%s
           AND e.starts_at<=now() AND now()<e.ends_at ORDER BY e.starts_at DESC, e.id LIMIT 1""",
        (tenant_id, student_id),
    ).fetchone()
    require(row is not None, "NOT_FOUND", "Không tìm thấy lớp của học sinh.", 404)
    return row["class_id"]


def ensure_enrolled(c, tenant_id, student_id, class_id):
    row = c.execute(
        """SELECT 1 FROM enrollments WHERE tenant_id=%s AND student_id=%s AND class_id=%s
           AND starts_at<=now() AND now()<ends_at""",
        (tenant_id, student_id, class_id),
    ).fetchone()
    require(row is not None, "FORBIDDEN", "Học sinh không thuộc lớp của bài tập.", 403)


def question_row(c, tenant_id, question_id, lock=False):
    row = c.execute(
        "SELECT * FROM questions WHERE tenant_id=%s AND id=%s" + (" FOR UPDATE" if lock else ""),
        (tenant_id, as_uuid(question_id)),
    ).fetchone()
    require(row is not None, "NOT_FOUND", "Không tìm thấy câu hỏi.", 404)
    return row


def current_rubric(c, tenant_id, question, lock=False):
    row = c.execute(
        "SELECT * FROM question_rubrics WHERE tenant_id=%s AND question_id=%s AND version=%s"
        + (" FOR SHARE" if lock else ""),
        (tenant_id, question["id"], question["current_rubric_version"]),
    ).fetchone()
    require(row is not None, "NOT_FOUND", "Không tìm thấy tiêu chí chấm của câu hỏi.", 404)
    return row
