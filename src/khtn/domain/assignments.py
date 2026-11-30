"""Assignment distribution of published questions to a class."""
from uuid import uuid4

from psycopg.types.json import Jsonb

from .assessment_common import as_uuid, ensure_enrolled, require_teacher, self_student
from .errors import require
from .scope import authorize_class

ACTIVE_STATES = {"DRAFT", "PUBLISHED", "CLOSED"}


def _assignment_response(row, questions=None):
    payload = {
        "id": str(row["id"]),
        "class_id": str(row["class_id"]),
        "title": row["title"],
        "question_ids": [str(q) for q in row["question_ids"]],
        "start_at": row["start_at"].isoformat() if row["start_at"] else None,
        "due_date": row["due_date"].isoformat() if row["due_date"] else None,
        "time_limit_minutes": row["time_limit_minutes"],
        "allow_late_submissions": row["allow_late_submissions"],
        "allow_auto_approval": row["allow_auto_approval"],
        "status": row["status"],
        "created_at": row["created_at"].isoformat(),
    }
    if questions is not None:
        payload["questions"] = questions
    return payload


def _validate(body):
    require(isinstance(body.get("title"), str) and 3 <= len(body["title"]) <= 200, "TITLE",
            "Tiêu đề bài tập không hợp lệ.", 422, [{"field": "title", "code": "length"}])
    ids = body.get("question_ids")
    require(isinstance(ids, list) and len(ids) >= 1, "QUESTION_IDS", "Cần chọn ít nhất một câu hỏi.", 422,
            [{"field": "question_ids", "code": "min_items"}])
    parsed = [as_uuid(x) for x in ids]
    require(len(set(parsed)) == len(parsed), "QUESTION_IDS", "Danh sách câu hỏi bị trùng.", 422,
            [{"field": "question_ids", "code": "duplicate"}])
    limit = body.get("time_limit_minutes")
    require(limit is None or (isinstance(limit, int) and not isinstance(limit, bool) and limit > 0),
            "TIME_LIMIT", "Giới hạn thời gian không hợp lệ.", 422, [{"field": "time_limit_minutes", "code": "range"}])
    return parsed


def create_assignment(c, actor, body):
    require_teacher(c, actor)
    class_id = as_uuid(body.get("class_id"))
    authorize_class(c, actor, class_id, "assign")
    parsed = _validate(body)
    rows = c.execute(
        "SELECT id,status FROM questions WHERE tenant_id=%s AND id=ANY(%s)",
        (actor.tenant_id, parsed),
    ).fetchall()
    found = {row["id"]: row for row in rows}
    require(len(found) == len(parsed), "QUESTION_NOT_FOUND", "Có câu hỏi không tồn tại trong phạm vi.", 422,
            [{"field": "question_ids", "code": "not_found"}])
    inactive = [str(q) for q in parsed if found[q]["status"] != "ACTIVE"]
    require(not inactive, "QUESTION_NOT_ACTIVE", "Chỉ giao câu hỏi đang hoạt động.", 409,
            [{"field": "question_ids", "code": "not_active"}])
    row = c.execute(
        """INSERT INTO assignments(tenant_id,id,class_id,title,question_ids,start_at,due_date,time_limit_minutes,
             allow_late_submissions,allow_auto_approval,status,created_by)
           VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'PUBLISHED',%s) RETURNING *""",
        (actor.tenant_id, uuid4(), class_id, body["title"].strip(), Jsonb([str(q) for q in parsed]),
         body.get("start_at"), body.get("due_date"), body.get("time_limit_minutes"),
         bool(body.get("allow_late_submissions", False)), bool(body.get("allow_auto_approval", False)), actor.user_id),
    ).fetchone()
    row = freeze_publication(c, actor.tenant_id, row["id"])
    return _assignment_response(row)


def get_assignment(c, actor, assignment_id):
    row = c.execute("SELECT * FROM assignments WHERE tenant_id=%s AND id=%s",
                    (actor.tenant_id, as_uuid(assignment_id))).fetchone()
    require(row is not None, "NOT_FOUND", "Không tìm thấy bài tập.", 404)
    authorize_class(c, actor, row["class_id"], "read")
    return _assignment_response(row)


def list_assignments(c, actor, class_id=None):
    require_teacher(c, actor)
    if class_id is not None:
        authorize_class(c, actor, as_uuid(class_id), "read")
        rows = c.execute("SELECT * FROM assignments WHERE tenant_id=%s AND class_id=%s ORDER BY created_at DESC,id",
                         (actor.tenant_id, as_uuid(class_id))).fetchall()
    else:
        rows = c.execute(
            """SELECT a.* FROM assignments a WHERE a.tenant_id=%s AND EXISTS (
                 SELECT 1 FROM memberships m WHERE m.tenant_id=a.tenant_id AND m.class_id=a.class_id
                 AND m.user_id=%s AND m.revoked_at IS NULL AND m.starts_at<=now() AND now()<m.ends_at
                 AND 'read'=ANY(m.actions)) ORDER BY a.created_at DESC,a.id""",
            (actor.tenant_id, actor.user_id),
        ).fetchall()
    return {"items": [_assignment_response(r) for r in rows], "total": len(rows)}


def student_assignments(c, principal):
    student = self_student(c, principal)
    class_id = c.execute(
        """SELECT e.class_id FROM enrollments e WHERE e.tenant_id=%s AND e.student_id=%s
           AND e.starts_at<=now() AND now()<e.ends_at ORDER BY e.starts_at DESC,e.id LIMIT 1""",
        (principal.tenant_id, student["id"]),
    ).fetchone()
    require(class_id is not None, "NOT_FOUND", "Học sinh chưa được xếp lớp.", 404)
    rows = c.execute(
        "SELECT * FROM assignments WHERE tenant_id=%s AND class_id=%s AND status='PUBLISHED' ORDER BY created_at DESC,id",
        (principal.tenant_id, class_id["class_id"]),
    ).fetchall()
    items = []
    from .errors import DomainError
    for row in rows:
        try:
            authorize_learner(c, principal.tenant_id, student["id"], row["id"])
        except DomainError as exc:
            if exc.code == 'FORBIDDEN':
                continue
            raise
        now = c.execute('SELECT clock_timestamp() AS now').fetchone()['now']
        visible = (row['published_snapshot'] is not None and
                   (row['start_at'] is None or now >= row['start_at']) and
                   (row['due_date'] is None or now < row['due_date']))
        if visible:
            attempt = c.execute(
                'SELECT deadline FROM assignment_attempts '
                'WHERE tenant_id=%s AND assignment_id=%s AND student_id=%s',
                (principal.tenant_id, row['id'], student['id'])).fetchone()
            # A per-learner timed attempt has the same hard boundary as the
            # detail, draft, and submit routes. Do not advertise an attempt
            # that those routes would reject as expired.
            if attempt and attempt['deadline'] is not None and now >= attempt['deadline']:
                continue
        items.append(_assignment_response(row, published_questions(row) if visible else []))
    return {"items": items, "total": len(items)}


def _question_view(row):
    return {
        "id": str(row["id"]),
        "title": row["title"],
        "prompt": row["prompt"],
        "difficulty_level": row["difficulty_level"],
        "concept_id": row["concept_id"],
    }


def get_student_assignment(c, principal, assignment_id):
    student = self_student(c, principal)
    row = authorize_learner(c, principal.tenant_id, student['id'], assignment_id)
    attempt = require_available(c, principal.tenant_id, student['id'], row)
    return {**_assignment_response(row, published_questions(row)),
            'attempt_started_at': attempt['started_at'].isoformat(),
            'deadline': attempt['deadline'].isoformat() if attempt['deadline'] else None,
            'server_now': c.execute('SELECT clock_timestamp() AS now').fetchone()['now'].isoformat()}


def freeze_publication(c, tenant_id, assignment_id, selected_learners=None):
    """Freeze one committed question/rubric inventory under authoring row locks."""
    from .assessment_common import current_rubric
    from .student_submissions import _snapshots
    row = c.execute('SELECT * FROM assignments WHERE tenant_id=%s AND id=%s FOR UPDATE',
                    (tenant_id, assignment_id)).fetchone()
    if row['published_snapshot'] is not None:
        return row
    snapshots = {}
    # Consistent lock order prevents multi-question publish/edit deadlocks.
    for qid in sorted(row['question_ids']):
        question = c.execute('SELECT * FROM questions WHERE tenant_id=%s AND id=%s FOR SHARE',
                             (tenant_id, as_uuid(qid))).fetchone()
        require(question is not None and question['status'] == 'ACTIVE', 'QUESTION_NOT_ACTIVE',
                'Câu hỏi không còn hoạt động.', 409)
        rubric = current_rubric(c, tenant_id, question)
        q, r = _snapshots(question, rubric)
        first = (r['criteria'] or [{}])[0]
        q['question_type'] = first.get('item_type') or 'SHORT_ANSWER'
        # TRUE_FALSE is a boolean renderer rather than an authored MCQ list.
        # Publish stable IDs in the learner snapshot so the generic assignment
        # surface can render and validate the same frozen input.
        if q['question_type'] == 'TRUE_FALSE' and not first.get('choices'):
            q['choices'] = [{'id': 'true', 'text': 'Đúng'}, {'id': 'false', 'text': 'Sai'}]
        else:
            q['choices'] = first.get('choices') or []
        snapshots[qid] = {'question': q, 'rubric': r}
    return c.execute('UPDATE assignments SET published_snapshot=%s,selected_learner_ids=%s '
                     'WHERE tenant_id=%s AND id=%s RETURNING *',
                     (Jsonb(snapshots), Jsonb([str(x) for x in selected_learners]) if selected_learners is not None else None,
                      tenant_id, assignment_id)).fetchone()


def authorize_learner(c, tenant_id, student_id, assignment_id):
    row = c.execute('SELECT * FROM assignments WHERE tenant_id=%s AND id=%s FOR SHARE',
                    (tenant_id, as_uuid(assignment_id))).fetchone()
    require(row is not None, 'FORBIDDEN', 'Không có quyền truy cập bài tập.', 403)
    ensure_enrolled(c, tenant_id, student_id, row['class_id'])
    selected = row['selected_learner_ids']
    allowed = selected is None or str(student_id) in selected
    # Legacy variants must also fail closed even before a recoverable backfill.
    variants = c.execute('SELECT learner_id FROM assessment_variant_assignments WHERE tenant_id=%s AND assignment_id=%s',
                         (tenant_id, row['id'])).fetchall()
    require(allowed and (not variants or student_id in {v['learner_id'] for v in variants}),
            'FORBIDDEN', 'Học sinh chưa được giao bài tập này.', 403)
    return row


def require_available(c, tenant_id, student_id, assignment, start_attempt=True):
    require(assignment['status'] == 'PUBLISHED', 'ASSIGNMENT_CLOSED', 'Bài tập đã đóng.', 409)
    now = c.execute('SELECT clock_timestamp() AS now').fetchone()['now']
    require(assignment['start_at'] is None or now >= assignment['start_at'],
            'ASSIGNMENT_NOT_STARTED', 'Bài tập chưa bắt đầu.', 409)
    require(assignment['due_date'] is None or now < assignment['due_date'],
            'ASSIGNMENT_EXPIRED', 'Bài tập đã hết thời gian.', 409)
    require(assignment['published_snapshot'] is not None, 'ASSIGNMENT_REPUBLICATION_REQUIRED',
            'Bài tập cũ cần được giáo viên xuất bản lại.', 409)
    if not start_attempt:
        return
    from datetime import timedelta
    seconds = assignment['time_limit_minutes'] * 60 if assignment['time_limit_minutes'] else None
    deadline = now + timedelta(seconds=seconds) if seconds else assignment['due_date']
    if deadline and assignment['due_date']:
        deadline = min(deadline, assignment['due_date'])
    c.execute('INSERT INTO assignment_attempts(tenant_id,assignment_id,student_id,started_at,allowed_seconds,deadline) '
              'VALUES(%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING',
              (tenant_id, assignment['id'], student_id, now, seconds, deadline))
    attempt = c.execute('SELECT * FROM assignment_attempts WHERE tenant_id=%s AND assignment_id=%s AND student_id=%s',
                         (tenant_id, assignment['id'], student_id)).fetchone()
    require(attempt['deadline'] is None or now < attempt['deadline'],
            'ASSIGNMENT_EXPIRED', 'Bài tập đã hết thời gian.', 409)
    return attempt


def published_questions(row):
    fields = ('id', 'title', 'prompt', 'difficulty_level', 'concept_id', 'question_type', 'choices')
    return [{key: item['question'].get(key) for key in fields}
            for item in row['published_snapshot'].values()]
