"""Export contracts and use cases shared by HTTP and background workers.

Callers own the scoped transaction. Rendering stays outside that transaction;
publication revalidates the same selections before persisting either artifact.
"""

from datetime import date
import base64
import csv
import hashlib
import io
import json
import os
import tempfile
import zipfile
from typing import Literal
from uuid import UUID, uuid4

from docx import Document
from openpyxl import Workbook, load_workbook
from pydantic import BaseModel, ConfigDict, Field
from psycopg.types.json import Jsonb
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer

from khtn.domain.assessment_common import self_student
from khtn.domain.errors import DomainError, require
from khtn.domain.scope import Principal, active_user, authorize_class, authorize_student
from khtn.domain.reporting import get
from khtn.domain.claims import compile_clauses
from khtn.governance.authorization import authorize_processing
from khtn.persistence import jobs
from khtn.rendering.exports import PROFILE, HEADERS

FEEDBACK_COLUMNS = ("student_id", "student_external_id", "student_name", "evaluation_id",
                    "revision", "awarded_ticks", "tick_scale")
ANSWER_KEY_FIELDS = ("answer_key", "target", "benchmark_exemplars")
FEEDBACK_PART = "khtn/feedback.json"
FEEDBACK_MARKER = b"%KHtnFeedback "
FEEDBACK_BUNDLE_PROFILE = "evaluation-feedback-v1"
FEEDBACK_BUNDLE_COLUMNS = ("student_id", "student_external_id", "student_name", "assignment_id",
                           "question_id", "evaluation_id", "authority_revision", "feedback_text",
                           "awarded_ticks", "tick_scale", "criterion_ticks")
FEEDBACK_BUNDLE_FORMATS = ("csv", "xlsx", "pdf", "docx")
FEEDBACK_AUDIENCES = ("STUDENT", "TEACHER")
FORMULA_LEAD = ("=", "+", "-", "@")
DEJAVU_FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
DEJAVU_FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FEEDBACK_PUBLISH_HOOK = None


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Selection(Strict):
    comment_id: UUID
    revision_id: UUID


class Export(Strict):
    class_id: UUID
    period_start: date
    period_end: date
    selections: list[Selection] = Field(min_length=1, max_length=100)
    allow_exclusions: bool = False
    profile_version: str = PROFILE


class FeedbackSelection(Strict):
    evaluation_id: UUID
    authority_revision: int = Field(ge=1)


class FeedbackExport(Strict):
    class_id: UUID
    assignment_id: UUID
    format: Literal["csv", "xlsx", "pdf", "docx"] = "pdf"
    audience: Literal["STUDENT", "TEACHER"] = "STUDENT"
    selections: list[FeedbackSelection] = Field(min_length=1, max_length=500)
    profile_version: str = FEEDBACK_BUNDLE_PROFILE


class FeedbackPreview(Strict):
    class_id: UUID
    audience: Literal["STUDENT", "TEACHER"] = "STUDENT"
    evaluation_ids: list[UUID] = Field(min_length=1, max_length=500)


def validate_selection(c, actor, selection, class_id, start, end, synthetic):
    comment, r, stale = get(c, actor, selection.comment_id)
    require(
        comment["class_id"] == class_id
        and str(comment["period_start"]) == str(start)
        and str(comment["period_end"]) == str(end),
        "EXPORT_SCOPE",
        "Nhận xét không thuộc đúng lớp và kỳ báo cáo.",
        409,
    )
    require(
        not stale and r["status"] == "APPROVED" and r["id"] == selection.revision_id,
        "COMMENT_NOT_READY",
        "Chỉ xuất đúng bản nhận xét hiện hành đã được duyệt.",
        409,
    )
    latest = c.execute(
        """SELECT id FROM comments WHERE tenant_id=%s AND student_id=%s AND class_id=%s AND period_start=%s AND period_end=%s
        ORDER BY created_at DESC,id DESC LIMIT 1""",
        (actor.tenant_id, comment["student_id"], class_id, start, end),
    ).fetchone()
    require(
        latest["id"] == comment["id"], "NEWER_REVIEW_PENDING", "Có bản nhận xét mới hơn cần xem xét.", 409
    )
    compiled = compile_clauses(c, actor, comment["student_id"], class_id, start, end, r["clauses"], synthetic)
    require(
        compiled["rendered_hash"] == r["rendered_hash"] and compiled["evidence_hash"] == r["evidence_hash"],
        "STALE_COMMENT",
        "Minh chứng hoặc nội dung nhận xét đã thay đổi.",
        409,
    )
    return comment, r


def prepare_export(c, actor, body, settings):
    from khtn.domain.errors import DomainError

    require(body.profile_version == PROFILE, "PROFILE_UNAVAILABLE", "Hồ sơ xuất chưa được triển khai.")
    require(body.period_start <= body.period_end, "PERIOD_INVALID", "Khoảng báo cáo không hợp lệ.")
    require(
        len({s.comment_id for s in body.selections}) == len(body.selections),
        "DUPLICATE_SELECTION",
        "Nhận xét bị chọn trùng.",
    )
    cl = authorize_class(c, actor, body.class_id, "export")
    authorize_processing(c, actor, settings, "school-reporting", body.class_id)
    rows = []
    exclusions = []
    for selection in body.selections:
        try:
            comment, r = validate_selection(
                c,
                actor,
                selection,
                body.class_id,
                body.period_start,
                body.period_end,
                settings.mode == "synthetic",
            )
        except DomainError as exc:
            if not body.allow_exclusions:
                raise
            exclusions.append({"comment_id": str(selection.comment_id), "reason": exc.code})
            continue
        student = authorize_student(c, actor, comment["student_id"], body.class_id, "export")
        rows.append(
            {
                "student_id": str(student["id"]),
                "comment_id": str(comment["id"]),
                "comment_revision_id": str(r["id"]),
                "student_external_id": student["external_id"],
                "student_name": student["display_name"],
                "class": cl["name"],
                "period_start": str(body.period_start),
                "period_end": str(body.period_end),
                "comment": r["rendered_text"],
            }
        )
    require(bool(rows), "EMPTY_EXPORT", "Không có nhận xét hợp lệ để xuất.", 409)
    require(
        len({r["student_id"] for r in rows}) == len(rows),
        "DUPLICATE_STUDENT",
        "Mỗi học sinh chỉ có một dòng xuất.",
    )
    return rows, exclusions


def publish_export(c, actor, export_id, body, rows, exclusions, artifacts, settings):
    current_rows, current_exclusions = prepare_export(c, actor, body, settings)
    require(
        rows == current_rows and exclusions == current_exclusions,
        "EXPORT_CHANGED",
        "Nguồn đã thay đổi trong khi chuẩn bị tệp.",
        409,
    )
    csv_bytes, xlsx_bytes = artifacts
    validation = {
        "profile_version": PROFILE,
        "profile_status": "INTERNAL_EXAMPLE_NOT_VENDOR_APPROVED",
        "columns": HEADERS,
        "included": len(rows),
        "excluded": len(exclusions),
        "all_current_approved": True,
        "formula_policy": "reject",
        "encoding": "UTF-8-BOM",
        "xlsx_types": "string",
    }
    csv_hash = hashlib.sha256(csv_bytes).hexdigest()
    xlsx_hash = hashlib.sha256(xlsx_bytes).hexdigest()
    c.execute(
        """INSERT INTO export_manifests(tenant_id,id,class_id,period_start,period_end,profile_version,actor_id,
        rows,exclusions,validation,csv_bytes,xlsx_bytes,csv_sha256,xlsx_sha256) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        (
            actor.tenant_id,
            export_id,
            body.class_id,
            body.period_start,
            body.period_end,
            PROFILE,
            actor.user_id,
            Jsonb(rows),
            Jsonb(exclusions),
            Jsonb(validation),
            csv_bytes,
            xlsx_bytes,
            csv_hash,
            xlsx_hash,
        ),
    )


def load_manifest(c, actor, export_id, settings):
    row = c.execute(
        "SELECT * FROM export_manifests WHERE tenant_id=%s AND id=%s", (actor.tenant_id, export_id)
    ).fetchone()
    require(bool(row), "NOT_FOUND", "Không tìm thấy bản xuất.", 404)
    authorize_class(c, actor, row["class_id"], "export")
    authorize_processing(c, actor, settings, "school-reporting", row["class_id"])
    for item in row["rows"]:
        validate_selection(
            c,
            actor,
            Selection(comment_id=item["comment_id"], revision_id=item["comment_revision_id"]),
            row["class_id"],
            row["period_start"],
            row["period_end"],
            settings.mode == "synthetic",
        )
    return row


def _canonical(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def public_feedback_row(record):
    row = {key: record.get(key) for key in FEEDBACK_COLUMNS}
    require(all(row[key] is not None for key in FEEDBACK_COLUMNS), "FEEDBACK_ROW",
            "Bản ghi phản hồi thiếu trường bắt buộc.", 422)
    require(all(key not in row for key in ANSWER_KEY_FIELDS), "FEEDBACK_KEY_LEAK",
            "Phản hồi học sinh không được chứa đáp án.", 500)
    return row


def collect_feedback(records):
    latest = {}
    for record in records:
        if record.get("state") != "APPROVED" or record.get("current") is not True:
            continue
        student_id = str(record.get("student_id"))
        revision = int(record.get("revision", 0))
        if student_id not in latest or revision > int(latest[student_id].get("revision", 0)):
            latest[student_id] = record
    rows = [public_feedback_row(record) for record in latest.values()]
    rows.sort(key=lambda row: (str(row["student_external_id"]), str(row["student_id"])))
    return rows


def answer_key_rows(records):
    rows = []
    for record in records:
        if record.get("state") != "APPROVED" or record.get("current") is not True:
            continue
        rows.append({"student_id": str(record.get("student_id")),
                     "question_id": str(record.get("question_id")),
                     "answer_key": record.get("answer_key"), "target": record.get("target"),
                     "benchmark_exemplars": list(record.get("benchmark_exemplars") or [])})
    rows.sort(key=lambda row: (row["student_id"], row["question_id"]))
    return rows


def _cell_text(value):
    if isinstance(value, (list, dict)):
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
    if value is None:
        return ""
    return str(value)


def _safe_cell(text):
    stripped = text.lstrip(" \t\r\n")
    dangerous = bool(stripped) and stripped[0] in FORMULA_LEAD
    controls = any(char in text for char in ("\t", "\n", "\r"))
    if dangerous or controls or (text[:1] in ("\t", "\n", "\r")):
        return "'" + text
    return text


def _row_revision(row):
    return row.get("authority_revision", row.get("revision", ""))


def _feedback_lines(rows):
    lines = ["PHẢN HỒI HỌC SINH"]
    for row in rows:
        lines.append(f"{row.get('student_external_id', '')} | {row.get('student_name', '')} | "
                     f"{row.get('evaluation_id', '')} | revision={_row_revision(row)} | "
                     f"{row.get('awarded_ticks', '')}/{row.get('tick_scale', '')}")
        for criterion in row.get('criterion_ticks') or []:
            lines.append(f"{criterion.get('criterion_id', '')}: {criterion.get('awarded_points', '')}/{criterion.get('max_points', '')}")
            if criterion.get('reasoning'):
                lines.extend(str(criterion['reasoning']).splitlines())
            if criterion.get('evidence_quote'):
                lines.append(str(criterion['evidence_quote']))
        if row.get("feedback_text"):
            lines.extend(str(row["feedback_text"]).splitlines() or [""])
    return lines


def _escape(text):
    return str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _docx_with_metadata(document, rows):
    buffer = io.BytesIO()
    document.save(buffer)
    output = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(buffer.getvalue())) as source:
        with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
            for item in source.infolist():
                archive.writestr(item, source.read(item.filename))
            archive.writestr(FEEDBACK_PART, _canonical(rows))
    return output.getvalue()


def render_feedback_docx(rows):
    document = Document()
    document.add_heading("PHẢN HỒI HỌC SINH", level=1)
    lines = _feedback_lines(rows)
    for line in lines[1:]:
        document.add_paragraph(line)
    for _ in rows[:-1] if len(rows) > 1 else []:
        document.add_page_break()
    return _docx_with_metadata(document, rows)


def _register_fonts():
    if "DejaVuSans" in pdfmetrics.getRegisteredFontNames():
        return
    pdfmetrics.registerFont(TTFont("DejaVuSans", DEJAVU_FONT))
    pdfmetrics.registerFont(TTFont("DejaVuSans-Bold", DEJAVU_FONT_BOLD))


def render_feedback_pdf(rows):
    _register_fonts()
    base = getSampleStyleSheet()
    body = ParagraphStyle("khtn-body", parent=base["Normal"], fontName="DejaVuSans", fontSize=11, leading=15)
    title = ParagraphStyle("khtn-title", parent=body, fontName="DejaVuSans-Bold", fontSize=15, leading=19,
                           spaceAfter=8)
    buffer = io.BytesIO()
    document = SimpleDocTemplate(buffer, pagesize=A4, title="Khtn feedback", author="KHTN")
    flow = [Paragraph("PHẢN HỒI HỌC SINH", title), Spacer(1, 6)]
    for row in rows:
        for line in _feedback_lines([row])[1:]:
            flow.append(Paragraph(_escape(line) or '&nbsp;', body))
        flow.append(PageBreak())
    document.build(flow)
    raw = buffer.getvalue()
    embedded = base64.b64encode(_canonical(rows))
    end = raw.rfind(b"%%EOF")
    require(end != -1, "FEEDBACK_RENDER", "Không thể tạo tệp PDF hợp lệ.", 500)
    return raw[:end] + FEEDBACK_MARKER + embedded + b"\n" + raw[end:]


def _render_csv_rows(rows, columns, sanitize):
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(columns)
    for row in rows:
        values = []
        for column in columns:
            text = _cell_text(row.get(column))
            values.append(_safe_cell(text) if sanitize else text)
        writer.writerow(values)
    return stream.getvalue().encode("utf-8-sig")


def _render_xlsx_rows(rows, columns, sanitize, title):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = title
    sheet.append(list(columns))
    for row in rows:
        values = [_safe_cell(_cell_text(row.get(column))) if sanitize else _cell_text(row.get(column))
                  for column in columns]
        sheet.append(values)
        for cell in sheet[sheet.max_row]:
            cell.data_type = "s"
            cell.number_format = "@"
    output = io.BytesIO()
    workbook.save(output)
    return output.getvalue()


def render_feedback_csv(rows):
    return _render_csv_rows(rows, FEEDBACK_COLUMNS, False)


def render_feedback_xlsx(rows):
    return _render_xlsx_rows(rows, FEEDBACK_COLUMNS, False, "Phan hoi")


def render_feedback(rows, fmt):
    renderers = {"csv": render_feedback_csv, "xlsx": render_feedback_xlsx,
                 "pdf": render_feedback_pdf, "docx": render_feedback_docx}
    require(fmt in renderers, "FEEDBACK_FORMAT", "Định dạng phản hồi chưa được hỗ trợ.", 422)
    return renderers[fmt](rows)


def render_feedback_bundle(rows, fmt, audience="STUDENT"):
    require(fmt in FEEDBACK_BUNDLE_FORMATS, "FEEDBACK_FORMAT", "Định dạng phản hồi chưa được hỗ trợ.", 422)
    require(audience in FEEDBACK_AUDIENCES, "FEEDBACK_AUDIENCE", "Đối tượng nhận phản hồi không hợp lệ.", 422)
    if fmt in ("pdf", "docx"):
        return render_feedback(rows, fmt)
    if fmt == "csv":
        return _render_csv_rows(rows, FEEDBACK_BUNDLE_COLUMNS, True)
    return _render_xlsx_rows(rows, FEEDBACK_BUNDLE_COLUMNS, True, "Phan hoi")


def parse_feedback(raw, fmt):
    if fmt == "csv":
        text = raw.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text))
        return [{column: row[column] for column in FEEDBACK_COLUMNS} for row in reader]
    if fmt == "xlsx":
        workbook = load_workbook(io.BytesIO(raw), read_only=True)
        sheet = workbook.active
        values = list(sheet.iter_rows(values_only=True))
        return [dict(zip(values[0], (str(cell) for cell in row))) for row in values[1:]]
    if fmt == "docx":
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            return json.loads(archive.read(FEEDBACK_PART).decode("utf-8"))
    marker = raw.split(FEEDBACK_MARKER, 1)
    require(len(marker) == 2, "FEEDBACK_PARSE", "Tệp PDF không chứa bản kê phản hồi.", 422)
    encoded = marker[1].split(b"\n", 1)[0]
    return json.loads(base64.b64decode(encoded).decode("utf-8"))


TEACHER_ROLES = frozenset({"teacher", "lead", "administrator"})
ANSWER_KEY_COLUMNS = ("student_id", "student_external_id", "student_name", "question_id", "evaluation_id",
                      "authority_revision", "expected_outcome", "criterion_id", "target", "benchmark_exemplars")
MEDIA_TYPES = {
    "csv": "text/csv; charset=utf-8",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


def _worker_actor(tenant_id, user_id=None):
    return Principal(tenant_id, user_id or UUID(int=0), UUID(int=0), "", "", "worker")


def _contains_key(value, keys):
    if isinstance(value, dict):
        return any(key in keys or _contains_key(item, keys) for key, item in value.items())
    if isinstance(value, (list, tuple)):
        return any(_contains_key(item, keys) for item in value)
    return False


def _eligible_feedback_rows(c, actor, class_id, assignment_id):
    return c.execute(
        """SELECT e.id AS evaluation_id, e.total_score, e.max_score, e.criteria_scores, e.feedback_text,
                  e.state, s.id AS submission_id, s.student_id, s.question_id, s.assignment_id,
                  s.question_snapshot, s.rubric_snapshot,
                  st.external_id AS student_external_id, st.display_name AS student_name,
                  h.evidence_revision, he.kind AS head_kind
           FROM student_evaluations e
           JOIN student_submissions s ON s.tenant_id=e.tenant_id AND s.id=e.submission_id
           JOIN assignments a ON a.tenant_id=s.tenant_id AND a.id=s.assignment_id
           JOIN students st ON st.tenant_id=s.tenant_id AND st.id=s.student_id
           JOIN evaluation_evidence_heads h ON h.tenant_id=e.tenant_id AND h.evaluation_id=e.id
           JOIN evaluation_evidence_events he ON he.tenant_id=h.tenant_id AND he.id=h.head_event_id
           WHERE e.tenant_id=%s AND a.class_id=%s AND s.assignment_id=%s
             AND e.state='TEACHER_APPROVED' AND he.kind IN ('CONFIRMED','CORRECTED')
           ORDER BY st.external_id, s.question_id, e.id""",
        (actor.tenant_id, class_id, assignment_id),
    ).fetchall()


def _feedback_state(c, actor, class_id, assignment_id, evaluation_id):
    return c.execute(
        """SELECT e.state, he.kind AS head_kind FROM student_evaluations e
           JOIN student_submissions s ON s.tenant_id=e.tenant_id AND s.id=e.submission_id
           JOIN assignments a ON a.tenant_id=s.tenant_id AND a.id=s.assignment_id
           LEFT JOIN evaluation_evidence_heads h ON h.tenant_id=e.tenant_id AND h.evaluation_id=e.id
           LEFT JOIN evaluation_evidence_events he ON he.tenant_id=h.tenant_id AND he.id=h.head_event_id
           WHERE e.tenant_id=%s AND e.id=%s AND a.class_id=%s AND s.assignment_id=%s""",
        (actor.tenant_id, evaluation_id, class_id, assignment_id)).fetchone()


def _criterion_tick(item):
    return {"criterion_id": item.get("criterion_id"), "awarded_points": item.get("awarded_points"),
            "max_points": item.get("max_points"), "ticks": item.get("proposed_ticks"),
            "reasoning": item.get("reasoning", ""), "evidence_quote": item.get("evidence_quote", "")}


def _answer_key(row):
    rubric = row["rubric_snapshot"] or {}
    question = row["question_snapshot"] or {}
    criteria = []
    for item in rubric.get("criteria", []) or []:
        criteria.append({"criterion_id": item.get("id"), "name": item.get("name"),
                         "max_points": item.get("max_points"),
                         "target": item.get("target") or item.get("description"),
                         "benchmark_exemplars": list(item.get("benchmark_exemplars") or [])})
    return {"expected_outcome": question.get("expected_outcome"), "target": question.get("expected_outcome"),
            "benchmark_exemplars": [exemplar for item in criteria for exemplar in item["benchmark_exemplars"]],
            "criteria": criteria}


def _feedback_row(row, audience):
    public = {
        "student_id": str(row["student_id"]),
        "student_external_id": row["student_external_id"],
        "student_name": row["student_name"],
        "assignment_id": str(row["assignment_id"]),
        "question_id": str(row["question_id"]),
        "evaluation_id": str(row["evaluation_id"]),
        "authority_revision": int(row["evidence_revision"]),
        "feedback_text": row["feedback_text"],
        "awarded_ticks": float(row["total_score"]),
        "tick_scale": float(row["max_score"]),
        "criterion_ticks": [_criterion_tick(item) for item in (row["criteria_scores"] or [])],
    }
    if audience == "TEACHER":
        public["answer_key"] = _answer_key(row)
    if audience == "STUDENT":
        require(not _contains_key(public, ANSWER_KEY_FIELDS), "FEEDBACK_KEY_LEAK",
                "Phản hồi học sinh không được chứa đáp án.", 500)
    return public


def _pin_selection(c, actor, class_id, assignment_id, selections):
    aligned = [FeedbackSelection(**selection) if isinstance(selection, dict) else selection
               for selection in selections]
    rows = _eligible_feedback_rows(c, actor, class_id, assignment_id)
    by_evaluation = {str(row["evaluation_id"]): row for row in rows}
    pinned = []
    for selection in aligned:
        evaluation_id = str(selection.evaluation_id)
        row = by_evaluation.get(evaluation_id)
        if row is not None and int(row["evidence_revision"]) == int(selection.authority_revision):
            pinned.append(row)
            continue
        state = _feedback_state(c, actor, class_id, assignment_id, selection.evaluation_id)
        require(state is not None, "EXPORT_SELECTION", "Kết quả chấm không thuộc bài tập trong phạm vi.", 422)
        if state["state"] == "TEACHER_APPROVED" and state["head_kind"] in {"CONFIRMED", "CORRECTED"}:
            raise DomainError("EXPORT_STALE", "Kết quả chấm đã thay đổi; cần tạo lại bản xuất.", 409)
        if state["state"] == "RETRACTED":
            raise DomainError("EXPORT_STALE", "Kết quả chấm đã bị thu hồi; cần tạo lại bản xuất.", 409)
        raise DomainError("EXPORT_SELECTION", "Kết quả chấm chưa được giáo viên duyệt.", 422)
    return pinned


def _selection_payload(body, pinned):
    return [{"evaluation_id": str(row["evaluation_id"]), "authority_revision": int(row["evidence_revision"])}
            for row in pinned]


def _evaluation_assignment(c, actor, evaluation_id):
    return c.execute(
        """SELECT s.assignment_id FROM student_evaluations e
           JOIN student_submissions s ON s.tenant_id=e.tenant_id AND s.id=e.submission_id
           WHERE e.tenant_id=%s AND e.id=%s""",
        (actor.tenant_id, evaluation_id),
    ).fetchone()


def _head_revision(c, actor, evaluation_id):
    row = c.execute(
        "SELECT evidence_revision FROM evaluation_evidence_heads WHERE tenant_id=%s AND evaluation_id=%s",
        (actor.tenant_id, evaluation_id),
    ).fetchone()
    return int(row["evidence_revision"]) if row else None


def _preview_row(row):
    return {"evaluation_id": str(row["evaluation_id"]), "student_id": str(row["student_id"]),
            "student_external_id": row["student_external_id"], "student_name": row["student_name"],
            "question_id": str(row["question_id"]), "authority_revision": int(row["evidence_revision"]),
            "awarded_ticks": float(row["total_score"]), "tick_scale": float(row["max_score"])}


def preview_feedback_bundle(c, actor, body, settings):
    user = active_user(c, actor)
    is_teacher = user["role"] in TEACHER_ROLES
    if body.audience == "TEACHER":
        require(is_teacher, "FORBIDDEN", "Chỉ giáo viên được xem đáp án.", 403)
    if is_teacher:
        authorize_class(c, actor, body.class_id, "export")
        student = None
    else:
        student = self_student(c, actor)
    authorize_processing(c, actor, settings, "school-reporting", body.class_id)
    included = []
    excluded = []
    seen = set()
    assignment_id = None
    for evaluation_id in body.evaluation_ids:
        key = str(evaluation_id)
        if key in seen:
            excluded.append({"evaluation_id": key, "reason": "DUPLICATE_SELECTION"})
            continue
        seen.add(key)
        context = _evaluation_assignment(c, actor, evaluation_id)
        if context is None:
            excluded.append({"evaluation_id": key, "reason": "EXPORT_SELECTION"})
            continue
        candidate = str(context["assignment_id"])
        if assignment_id is None:
            assignment_id = candidate
        elif candidate != assignment_id:
            excluded.append({"evaluation_id": key, "reason": "EXPORT_SELECTION"})
            continue
        selection = FeedbackSelection(evaluation_id=evaluation_id,
                                      authority_revision=_head_revision(c, actor, evaluation_id) or 1)
        try:
            pinned = _pin_selection(c, actor, body.class_id, assignment_id, [selection])
        except DomainError as exc:
            excluded.append({"evaluation_id": key, "reason": exc.code})
            continue
        row = pinned[0]
        if student is not None and str(row["student_id"]) != str(student["id"]):
            excluded.append({"evaluation_id": key, "reason": "FORBIDDEN"})
            continue
        included.append(_preview_row(row))
    return {"class_id": str(body.class_id), "assignment_id": assignment_id, "audience": body.audience,
            "included": included, "excluded": excluded, "rows": len(included),
            "excluded_count": len(excluded)}


def prepare_feedback_bundle(c, actor, body, settings):
    require(body.profile_version == FEEDBACK_BUNDLE_PROFILE, "PROFILE_UNAVAILABLE",
            "Hồ sơ xuất phản hồi chưa được triển khai.")
    require(len({str(selection.evaluation_id) for selection in body.selections}) == len(body.selections),
            "DUPLICATE_SELECTION", "Kết quả chấm bị chọn trùng.")
    user = active_user(c, actor)
    is_teacher = user["role"] in TEACHER_ROLES
    if body.audience == "TEACHER":
        require(is_teacher, "FORBIDDEN", "Chỉ giáo viên được xuất đáp án.", 403)
    if is_teacher:
        authorize_class(c, actor, body.class_id, "export")
        student = None
    else:
        student = self_student(c, actor)
    authorize_processing(c, actor, settings, "school-reporting", body.class_id)
    pinned = _pin_selection(c, actor, body.class_id, body.assignment_id, body.selections)
    if student is not None:
        require(all(str(row["student_id"]) == str(student["id"]) for row in pinned),
                "FORBIDDEN", "Học sinh chỉ xem được phản hồi của mình.", 403)
    rows = [_feedback_row(row, body.audience) for row in pinned]
    items = _selection_payload(body, pinned)
    watermark = hashlib.sha256(_canonical(items)).hexdigest()
    bundle_id = uuid4()
    selection = {"profile_version": FEEDBACK_BUNDLE_PROFILE, "audience": body.audience, "items": items}
    payload = {"bundle_id": str(bundle_id), **body.model_dump(mode="json")}
    c.execute(
        """INSERT INTO feedback_bundles(tenant_id,id,actor_id,class_id,assignment_id,selection,format,status,
             revision_watermark,idempotency_key,payload_hash)
           VALUES(%s,%s,%s,%s,%s,%s,%s,'QUEUED',%s,%s,%s)""",
        (actor.tenant_id, bundle_id, actor.user_id, body.class_id, body.assignment_id, Jsonb(selection),
         body.format, watermark, str(bundle_id),
         hashlib.sha256(_canonical(payload)).hexdigest()),
    )
    job = jobs.enqueue(c, actor, body.class_id, "FEEDBACK_EXPORT", payload)
    return {"id": str(bundle_id), "state": "QUEUED", "job_id": job["id"],
            "rows": len(rows), "audience": body.audience, "format": body.format, "selection": items}


def _load_bundle_row(c, actor, bundle_id, lock=False):
    row = c.execute("SELECT * FROM feedback_bundles WHERE tenant_id=%s AND id=%s" + (" FOR UPDATE" if lock else ""),
                    (actor.tenant_id, bundle_id)).fetchone()
    require(bool(row), "NOT_FOUND", "Không tìm thấy bản phản hồi.", 404)
    return row


def _bundle_role(c, actor, row):
    user = active_user(c, actor)
    if user["role"] in TEACHER_ROLES:
        authorize_class(c, actor, row["class_id"], "export")
        return user["role"]
    self_student(c, actor)
    return "student"


def _current_pinned(c, actor, row):
    items = (row["selection"] or {}).get("items") or []
    return _pin_selection(c, actor, row["class_id"], row["assignment_id"], items)


def _assert_actor_scope(c, actor, row):
    user = active_user(c, actor)
    if user["role"] in TEACHER_ROLES:
        authorize_class(c, actor, row["class_id"], "export")
    else:
        self_student(c, actor)


def feedback_bundle_status(c, actor, bundle_id, settings):
    row = _load_bundle_row(c, actor, bundle_id)
    _bundle_role(c, actor, row)
    stale = False
    if row["status"] in {"QUEUED", "RENDERING", "READY", "STALE"}:
        try:
            _current_pinned(c, actor, row)
        except DomainError:
            stale = True
            c.execute("UPDATE feedback_bundles SET status='STALE',updated_at=now() WHERE tenant_id=%s AND id=%s",
                      (actor.tenant_id, bundle_id))
            row = _load_bundle_row(c, actor, bundle_id)
    view = {
        "id": str(row["id"]),
        "state": "STALE" if stale else row["status"],
        "format": row["format"],
        "class_id": str(row["class_id"]),
        "assignment_id": str(row["assignment_id"]),
        "audience": (row["selection"] or {}).get("audience", "STUDENT"),
        "revision_watermark": row["revision_watermark"],
        "content_sha256": row["content_sha256"],
        "updated_at": row["updated_at"].isoformat() if row["updated_at"] else None,
    }
    return view, stale


def _key_row(row):
    key = _answer_key(row)
    criteria = key["criteria"] or [{}]
    entries = []
    for criterion in criteria:
        entries.append({
            "student_id": str(row["student_id"]),
            "student_external_id": row["student_external_id"],
            "student_name": row["student_name"],
            "question_id": str(row["question_id"]),
            "evaluation_id": str(row["evaluation_id"]),
            "authority_revision": int(row["evidence_revision"]),
            "expected_outcome": key["expected_outcome"],
            "criterion_id": criterion.get("criterion_id"),
            "target": criterion.get("target"),
            "benchmark_exemplars": criterion.get("benchmark_exemplars") or [],
        })
    return entries


def feedback_bundle_download(c, actor, bundle_id, settings, fmt=None, include_key=False):
    row = _load_bundle_row(c, actor, bundle_id)
    role = _bundle_role(c, actor, row)
    audience = (row["selection"] or {}).get("audience", "STUDENT")
    fmt = fmt or row["format"]
    require(fmt in FEEDBACK_BUNDLE_FORMATS, "FEEDBACK_FORMAT", "Định dạng phản hồi chưa được hỗ trợ.", 422)
    try:
        pinned = _current_pinned(c, actor, row)
    except DomainError:
        c.execute("UPDATE feedback_bundles SET status='STALE',updated_at=now() WHERE tenant_id=%s AND id=%s",
                  (actor.tenant_id, bundle_id))
        return {"stale": True}
    if include_key:
        require(role != "student", "FORBIDDEN", "Chỉ giáo viên được tải đáp án.", 403)
        require(fmt in ("csv", "xlsx"), "FEEDBACK_FORMAT", "Định dạng đáp án chưa được hỗ trợ.", 422)
        key_rows = [entry for row_data in pinned for entry in _key_row(row_data)]
        raw = (_render_csv_rows(key_rows, ANSWER_KEY_COLUMNS, True) if fmt == "csv"
               else _render_xlsx_rows(key_rows, ANSWER_KEY_COLUMNS, True, "Dap an"))
        return {"stale": False, "content": raw, "media_type": MEDIA_TYPES[fmt],
                "filename": f"khtn-answer-key-{bundle_id}.{fmt}"}
    if role == "student":
        require(audience == "STUDENT", "FORBIDDEN", "Học sinh không được tải đáp án.", 403)
        student = self_student(c, actor)
        manifest = row["manifest"] or {}
        own = [entry for entry in (manifest.get("rows") or []) if entry.get("student_id") == str(student["id"])]
        require(bool(own), "FORBIDDEN", "Không có phản hồi của học sinh trong bản xuất này.", 403)
        raw = render_feedback_bundle(own, fmt, "STUDENT")
    else:
        require(row["content"] is not None, "NOT_FOUND", "Bản phản hồi chưa sẵn sàng để tải.", 404)
        if fmt == row["format"]:
            raw = bytes(row["content"])
        else:
            stored = (row["manifest"] or {}).get("rows") or []
            raw = render_feedback_bundle(stored, fmt, audience)
    return {"stale": False, "content": raw, "media_type": MEDIA_TYPES[fmt],
            "filename": f"khtn-feedback-{bundle_id}.{fmt}", "sha256": hashlib.sha256(raw).hexdigest()}


def _stage_feedback_bytes(raw, fmt):
    handle, path = tempfile.mkstemp(prefix="khtn-feedback-", suffix="." + fmt)
    with os.fdopen(handle, "wb") as stream:
        stream.write(raw)
    return path


def _bundle_manifest(row, rows, raw):
    audience = (row["selection"] or {}).get("audience", "STUDENT")
    return {
        "profile_version": FEEDBACK_BUNDLE_PROFILE,
        "audience": audience,
        "format": row["format"],
        "columns": list(FEEDBACK_BUNDLE_COLUMNS),
        "rows": rows,
        "selection": (row["selection"] or {}).get("items", []),
        "revision_watermark": row["revision_watermark"],
        "content_sha256": hashlib.sha256(raw).hexdigest(),
        "content_bytes": len(raw),
        "formula_policy": "prefix-apostrophe" if row["format"] in ("csv", "xlsx") else "not-applicable",
        "answer_key_included": audience == "TEACHER",
        "student_key_excluded": audience != "TEACHER",
    }


def run_feedback_once(db, settings, tenant_id):
    with db.transaction(_worker_actor(tenant_id)) as c:
        job = jobs.claim(c, tenant_id, kinds=["FEEDBACK_EXPORT"], max_attempts=3)
    if not job:
        return None
    actor = _worker_actor(tenant_id, job["actor_id"])
    payload = dict(job["payload"] or {})
    bundle_id = UUID(str(payload.pop("bundle_id")))
    FeedbackExport.model_validate(payload)
    staged_path = None
    try:
        with db.transaction(actor) as c:
            jobs.fence(c, job)
            row = _load_bundle_row(c, actor, bundle_id, lock=True)
            _assert_actor_scope(c, actor, row)
            audience = (row["selection"] or {}).get("audience", "STUDENT")
            pinned = _current_pinned(c, actor, row)
            rows = [_feedback_row(item, audience) for item in pinned]
            c.execute("UPDATE feedback_bundles SET status='RENDERING',updated_at=now() "
                      "WHERE tenant_id=%s AND id=%s", (actor.tenant_id, bundle_id))
        raw = render_feedback_bundle(rows, row["format"], audience)
        staged_path = _stage_feedback_bytes(raw, row["format"])
        if FEEDBACK_PUBLISH_HOOK is not None:
            FEEDBACK_PUBLISH_HOOK(bundle_id, staged_path)
        with db.transaction(actor) as c:
            jobs.fence(c, job)
            current = _load_bundle_row(c, actor, bundle_id, lock=True)
            _assert_actor_scope(c, actor, current)
            pinned = _current_pinned(c, actor, current)
            rows = [_feedback_row(item, audience) for item in pinned]
            manifest = _bundle_manifest(current, rows, raw)
            digest = hashlib.sha256(raw).hexdigest()
            c.execute("""UPDATE feedback_bundles SET status='READY',content=%s,content_sha256=%s,manifest=%s,
                         updated_at=now() WHERE tenant_id=%s AND id=%s""",
                      (raw, digest, Jsonb(manifest), actor.tenant_id, bundle_id))
            jobs.finish(c, job, "READY", result_id=bundle_id)
        if staged_path:
            os.unlink(staged_path)
        return {"id": str(bundle_id), "state": "READY", "sha256": digest}
    except DomainError as exc:
        code = exc.code
        try:
            with db.transaction(actor) as c:
                jobs.fence(c, job)
                if code == "EXPORT_STALE":
                    c.execute("UPDATE feedback_bundles SET status='STALE',updated_at=now() "
                              "WHERE tenant_id=%s AND id=%s", (actor.tenant_id, bundle_id))
                    jobs.finish(c, job, "FAILED", error_code=code)
                else:
                    jobs.finish(c, job, "BLOCKED", error_code=code)
        except DomainError as fence_error:
            if fence_error.code == "LEASE_LOST":
                return {"id": str(bundle_id), "state": "LEASE_LOST"}
            raise
        return {"id": str(bundle_id), "state": "FAILED" if code == "EXPORT_STALE" else "BLOCKED",
                "error_code": code}
    except Exception as exc:
        code = getattr(exc, "code", "WORKER_ERROR")
        state = "RETRY" if job["attempts"] < 3 else "FAILED"
        try:
            with db.transaction(actor) as c:
                jobs.fence(c, job)
                jobs.finish(c, job, state, error_code=code)
        except DomainError as fence_error:
            if fence_error.code == "LEASE_LOST":
                return {"id": str(bundle_id), "state": "LEASE_LOST"}
            raise
        return {"id": str(bundle_id), "state": state, "error_code": code}
