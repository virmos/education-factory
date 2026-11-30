#!/usr/bin/env python3
"""Local-first demo server for Trợ lý Minh chứng KHTN.

The P0 demo deliberately keeps the critical path deterministic and auditable:
teacher-scored result imports, curated prerequisite traversal, typed comment
claims, and explicit teacher approvals. Optional model calls can be added
behind the ModelGateway boundary without changing the product contract.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import re
import sqlite3
import uuid
import zipfile
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse
from xml.sax.saxutils import escape as xml_escape


ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
DB_PATH = Path(os.environ.get("KHTN_DB_PATH", DATA_DIR / "demo.db"))
DEMO_MODE = True

ALLOWED_OUTCOMES = {
    "MISSED_UNIT_CONVERSION": "Nhầm đổi đơn vị",
    "MISSED_CHEMISTRY_CONCEPT": "Cần kiểm tra khái niệm hoá học",
    "UNDERSTOOD": "Đã thể hiện hiểu",
    "NEEDS_REVIEW": "Cần giáo viên xem lại",
}
ALLOWED_DIRECTIONS = {"DIFFICULTY", "UNDERSTANDS", "NEUTRAL"}
ALLOWED_SCORING_SOURCES = {"teacher", "school"}
ALLOWED_RESULT_UNITS = {"", "none", "cm³", "cm3", "L", "l", "mL", "ml", "mol", "g", "kg"}
SENSITIVE_TERMS = {
    "sức khỏe", "suc khoe", "bệnh", "benh", "thuốc", "thuoc", "tâm lý", "tam ly",
    "gia đình", "gia dinh", "kỷ luật", "ky luat", "trầm cảm", "tram cam", "chẩn đoán", "chan doan",
    "health", "family", "discipline", "diagnosis", "depression",
}
BLOCKED_COMMENT_TERMS = {"lười", "luoi", "kém thông minh", "không thông minh", "lazy", "stupid", "root cause", "chắc chắn thất bại"}
EXPORT_HEADERS = ["student_external_id", "student_name", "class", "comment", "evidence_assistant_draft_id", "export_profile", "exported_at"]


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def db_connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA journal_mode = WAL")
    return connection


def json_load(value: str | None, fallback: Any = None) -> Any:
    if not value:
        return fallback
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return fallback


def row_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    return dict(row) if row else None


def hash_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def sensitive_terms(value: str) -> list[str]:
    normalized = value.casefold()
    return sorted(term for term in SENSITIVE_TERMS if term in normalized)


def validate_rendered_comment(text: str) -> list[str]:
    normalized = text.casefold()
    return [term for term in BLOCKED_COMMENT_TERMS if term in normalized]


def audit(connection: sqlite3.Connection, actor: str, action: str, target: str, outcome: str, detail: dict[str, Any] | None = None) -> None:
    connection.execute(
        """INSERT INTO audit_events
        (id, actor_id, action, target, outcome, detail_json, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (f"AUD-{uuid.uuid4().hex[:10].upper()}", actor, action, target, outcome, json.dumps(detail or {}, ensure_ascii=False), utc_now()),
    )


def init_schema(connection: sqlite3.Connection) -> None:
    connection.executescript(
        """
        CREATE TABLE IF NOT EXISTS tenants (
          id TEXT PRIMARY KEY, name TEXT NOT NULL, region TEXT NOT NULL,
          school_year TEXT NOT NULL, live_gate TEXT NOT NULL DEFAULT 'NO-GO',
          retention_version TEXT NOT NULL, created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS users (
          id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL REFERENCES tenants(id),
          name TEXT NOT NULL, role TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS classes (
          id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL REFERENCES tenants(id),
          name TEXT NOT NULL, grade INTEGER NOT NULL, subject TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS students (
          id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL REFERENCES tenants(id),
          external_id TEXT NOT NULL, display_name TEXT NOT NULL,
          class_id TEXT NOT NULL REFERENCES classes(id), seat INTEGER NOT NULL,
          status TEXT NOT NULL DEFAULT 'ACTIVE', UNIQUE(tenant_id, external_id)
        );
        CREATE TABLE IF NOT EXISTS curriculum_nodes (
          id TEXT PRIMARY KEY, code TEXT UNIQUE NOT NULL, title TEXT NOT NULL,
          subject TEXT NOT NULL, grade INTEGER NOT NULL, description TEXT NOT NULL,
          version TEXT NOT NULL, review_state TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS prerequisite_edges (
          id TEXT PRIMARY KEY, prerequisite_id TEXT NOT NULL REFERENCES curriculum_nodes(id),
          dependent_id TEXT NOT NULL REFERENCES curriculum_nodes(id), rationale TEXT NOT NULL,
          reviewer TEXT NOT NULL, version TEXT NOT NULL, review_state TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS assessments (
          id TEXT PRIMARY KEY, version TEXT NOT NULL, title TEXT NOT NULL,
          subject TEXT NOT NULL, created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS questions (
          id TEXT PRIMARY KEY, assessment_id TEXT NOT NULL REFERENCES assessments(id),
          question_no TEXT NOT NULL, skill TEXT NOT NULL, concept_id TEXT NOT NULL REFERENCES curriculum_nodes(id),
          secondary_concept_id TEXT REFERENCES curriculum_nodes(id)
        );
        CREATE TABLE IF NOT EXISTS assessment_imports (
          id TEXT PRIMARY KEY, filename TEXT NOT NULL, checksum TEXT NOT NULL,
          status TEXT NOT NULL, valid_rows INTEGER NOT NULL DEFAULT 0,
          rejected_rows INTEGER NOT NULL DEFAULT 0, preview_json TEXT,
          idempotency_key TEXT, created_at TEXT NOT NULL, committed_at TEXT,
          UNIQUE(checksum, status)
        );
        CREATE TABLE IF NOT EXISTS question_results (
          id TEXT PRIMARY KEY, import_id TEXT NOT NULL REFERENCES assessment_imports(id),
          student_id TEXT NOT NULL REFERENCES students(id), question_id TEXT NOT NULL REFERENCES questions(id),
          outcome_code TEXT NOT NULL, answer_text TEXT, unit TEXT, scoring_source TEXT NOT NULL,
          source_line INTEGER NOT NULL, created_at TEXT NOT NULL,
          UNIQUE(import_id, student_id, question_id)
        );
        CREATE TABLE IF NOT EXISTS evidence_events (
          id TEXT PRIMARY KEY, student_id TEXT NOT NULL REFERENCES students(id),
          class_id TEXT NOT NULL REFERENCES classes(id), source_kind TEXT NOT NULL,
          source_id TEXT, normalized_text TEXT NOT NULL, direction TEXT NOT NULL,
          outcome_code TEXT, scoring_source TEXT, status TEXT NOT NULL,
          observed_at TEXT NOT NULL, author_id TEXT NOT NULL, approved_by TEXT,
          approved_at TEXT, metadata_json TEXT NOT NULL DEFAULT '{}',
          created_at TEXT NOT NULL, superseded_by TEXT
        );
        CREATE TABLE IF NOT EXISTS evidence_concepts (
          evidence_id TEXT NOT NULL REFERENCES evidence_events(id),
          node_id TEXT NOT NULL REFERENCES curriculum_nodes(id), teacher_confirmed INTEGER NOT NULL DEFAULT 0,
          strength TEXT NOT NULL DEFAULT 'teacher-confirmed', PRIMARY KEY(evidence_id, node_id)
        );
        CREATE TABLE IF NOT EXISTS hypothesis_runs (
          id TEXT PRIMARY KEY, student_id TEXT NOT NULL REFERENCES students(id),
          target_node_id TEXT NOT NULL REFERENCES curriculum_nodes(id), algorithm_version TEXT NOT NULL,
          status TEXT NOT NULL, confidence TEXT NOT NULL, summary_json TEXT NOT NULL,
          decision TEXT, decision_note TEXT, created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS verification_checks (
          id TEXT PRIMARY KEY, hypothesis_id TEXT NOT NULL REFERENCES hypothesis_runs(id),
          template_version TEXT NOT NULL, state TEXT NOT NULL, items_json TEXT NOT NULL,
          result_code TEXT, result_note TEXT, reviewed_by TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS interventions (
          id TEXT PRIMARY KEY, hypothesis_id TEXT NOT NULL REFERENCES hypothesis_runs(id),
          template_version TEXT NOT NULL, state TEXT NOT NULL, worksheet_html TEXT NOT NULL,
          answer_key_html TEXT NOT NULL, parameter_json TEXT NOT NULL,
          administered_at TEXT, result_code TEXT, result_note TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS comment_drafts (
          id TEXT PRIMARY KEY, student_id TEXT NOT NULL REFERENCES students(id),
          period_start TEXT NOT NULL, period_end TEXT NOT NULL, status TEXT NOT NULL,
          claims_json TEXT NOT NULL, rendered_text TEXT NOT NULL, model_version TEXT NOT NULL,
          approved_text TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS audit_events (
          id TEXT PRIMARY KEY, actor_id TEXT NOT NULL, action TEXT NOT NULL,
          target TEXT NOT NULL, outcome TEXT NOT NULL, detail_json TEXT NOT NULL, created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS jobs (
          id TEXT PRIMARY KEY, job_type TEXT NOT NULL, state TEXT NOT NULL,
          idempotency_key TEXT UNIQUE, payload_json TEXT NOT NULL, attempt_count INTEGER NOT NULL DEFAULT 0,
          created_at TEXT NOT NULL
        );
        """
    )


def seed_demo(connection: sqlite3.Connection) -> None:
    if connection.execute("SELECT COUNT(*) FROM tenants").fetchone()[0]:
        return
    now = utc_now()
    tenant_id = "tenant-demo-school"
    connection.execute(
        "INSERT INTO tenants VALUES (?, ?, ?, ?, ?, ?, ?)",
        (tenant_id, "Lighthouse Academy · Campus Tây Hồ", "Vietnam", "2026–27", "NO-GO", "retention-v1", now),
    )
    users = [
        ("usr-teacher-khtn", "Nguyễn Lan Anh", "KHTN teacher"),
        ("usr-teacher-math", "Trần Minh Quân", "Math teacher"),
        ("usr-lead", "Phạm Thu Hà", "Academic lead"),
        ("usr-admin", "Lê Quốc Bảo", "Data administrator"),
    ]
    connection.executemany("INSERT INTO users(id, tenant_id, name, role) VALUES (?, ?, ?, ?)", [(i, tenant_id, n, r) for i, n, r in users])
    classes = [("class-8a1", "8A1", 8, "KHTN"), ("class-8a2", "8A2", 8, "KHTN")]
    connection.executemany("INSERT INTO classes(id, tenant_id, name, grade, subject) VALUES (?, ?, ?, ?, ?)", [(i, tenant_id, n, g, s) for i, n, g, s in classes])

    names = [
        "Minh Nguyễn", "An Trần", "Bảo Lê", "Chi Phạm", "Duy Võ", "Giang Đỗ", "Hà Nguyễn", "Hiếu Trần",
        "Khanh Lê", "Linh Phạm", "Long Võ", "Mai Đỗ", "Nam Nguyễn", "Ngân Trần", "Nhi Lê", "Phong Phạm",
        "Quân Võ", "Quỳnh Đỗ", "Sơn Nguyễn", "Thảo Trần", "Thắng Lê", "Trang Phạm", "Tuấn Võ", "Uyên Đỗ",
        "Vân Nguyễn", "Việt Trần", "Yến Lê", "Đức Phạm", "Huy Võ", "Khôi Đỗ", "Ly Nguyễn", "Mạnh Trần",
        "My Lê", "Nghĩa Phạm", "Oanh Võ", "Phúc Đỗ", "Quang Nguyễn", "Thư Trần", "Tiến Lê", "Tú Phạm",
        "Vy Võ", "Xuân Đỗ", "Anh Khoa Nguyễn", "Bình Trần", "Cường Lê", "Diễm Phạm", "Đạt Võ", "Hạnh Đỗ",
        "Khoa Nguyễn", "Lộc Trần", "Mỹ Lê", "Nhật Phạm", "Phương Võ", "Quyên Đỗ", "Tâm Nguyễn", "Thủy Trần",
        "Toàn Lê", "Trúc Phạm", "Vũ Võ", "Xuân Mai Đỗ", "Yến Nhi Nguyễn", "Đăng Trần", "Hoài Lê", "Khang Phạm",
        "Lâm Võ", "Mộc Đỗ", "Ngọc Nguyễn", "Phát Trần", "Quỳnh Lê", "Thịnh Phạm", "Uy Võ", "Việt Anh Đỗ",
        "Ánh Nguyễn", "Bình Minh Trần", "Cẩm Lê", "Dũng Phạm", "Hương Võ", "Khánh Đỗ", "Lý Nguyễn", "Minh Châu Trần",
        "Nguyên Lê", "Phúc An Phạm", "Quỳnh Anh Võ", "Thanh Đỗ", "Vinh Nguyễn", "Yên Trần", "Bách Lê", "Châu Phạm",
    ]
    names = names[:84]
    students = []
    for index, name in enumerate(names, 1):
        class_id = "class-8a1" if index <= 42 else "class-8a2"
        students.append((f"stu-{index:03d}", tenant_id, f"8A1-{index:03d}" if index <= 42 else f"8A2-{index-42:03d}", name, class_id, index if index <= 42 else index - 42))
    connection.executemany("INSERT INTO students(id, tenant_id, external_id, display_name, class_id, seat) VALUES (?, ?, ?, ?, ?, ?)", students)

    nodes = [
        ("node-khtn-calc", "KHTN8.CHEM.CALC_EQ", "Tính toán theo phương trình hoá học", "KHTN", 8, "Thiết lập và thực hiện phép tính từ phương trình hoá học đã cân bằng.", "KNTT-2026-v1"),
        ("node-math-volume", "MATH6.UNIT.VOLUME", "Đổi đơn vị thể tích", "Toán", 6, "Chuyển đổi giữa cm³, mL và L trong ngữ cảnh bài toán.", "KNTT-2026-v1"),
        ("node-math-ratio", "MATH6.RATIO.PROPORTION", "Quan hệ tỉ lệ và phân số", "Toán", 6, "Sử dụng phân số và quan hệ tỉ lệ để hoàn thành phép tính.", "KNTT-2026-v1"),
        ("node-khtn-density", "KHTN8.CHEM.DENSITY", "Khối lượng riêng và thể tích", "KHTN", 8, "Liên hệ khối lượng, thể tích và khối lượng riêng trong bài toán hoá học.", "KNTT-2026-v1"),
        ("node-math-fractions", "MATH7.FRACTION.OPERATIONS", "Thực hiện phép tính với phân số", "Toán", 7, "Cộng, trừ, nhân, chia phân số trong tính toán nhiều bước.", "KNTT-2026-v1"),
        ("node-khtn-concept", "KHTN8.CHEM.CONCEPT", "Nhận biết chất và phương trình", "KHTN", 8, "Nhận diện chất và đọc thông tin từ phương trình hoá học.", "KNTT-2026-v1"),
    ]
    connection.executemany("INSERT INTO curriculum_nodes(id, code, title, subject, grade, description, version, review_state) VALUES (?, ?, ?, ?, ?, ?, ?, 'PUBLISHED')", nodes)
    edges = [
        ("edge-volume-calc", "node-math-volume", "node-khtn-calc", "Đổi đơn vị là thao tác đầu vào để diễn giải kết quả tính theo phương trình.", "Cô Hà · tổ Toán–KHTN"),
        ("edge-ratio-calc", "node-math-ratio", "node-khtn-calc", "Quan hệ tỉ lệ hỗ trợ việc lập tỉ số giữa đại lượng trong phương trình.", "Cô Hà · tổ Toán–KHTN"),
        ("edge-fractions-ratio", "node-math-fractions", "node-math-ratio", "Phân số là thao tác nền cho biểu diễn quan hệ tỉ lệ.", "Cô Hà · tổ Toán–KHTN"),
        ("edge-density-calc", "node-khtn-density", "node-khtn-calc", "Bài toán khối lượng riêng tạo ngữ cảnh chuyển đổi và lập tỉ lệ.", "Cô Hà · tổ Toán–KHTN"),
        ("edge-concept-calc", "node-khtn-concept", "node-khtn-calc", "Đọc đúng chất và phương trình là điều kiện để chọn dữ liệu tính.", "Cô Hà · tổ Toán–KHTN"),
    ]
    connection.executemany("INSERT INTO prerequisite_edges(id, prerequisite_id, dependent_id, rationale, reviewer, version, review_state) VALUES (?, ?, ?, ?, ?, 'KNTT-2026-v1', 'PUBLISHED')", edges)
    connection.execute("INSERT INTO assessments(id, version, title, subject, created_at) VALUES ('assessment-chem-01', 'KHTN8-CHEM-2026-08-v1', 'Kiểm tra nhanh · Tính toán theo phương trình', 'KHTN', ?)", (now,))
    questions = [
        ("q1", "1", "Nhận biết thông tin phương trình", "node-khtn-concept", None),
        ("q2", "2", "Lập quan hệ tỉ lệ", "node-khtn-calc", "node-math-ratio"),
        ("q3", "3", "Đổi đơn vị trong bài toán", "node-khtn-calc", "node-math-volume"),
        ("q4", "4", "Tính kết quả cuối", "node-khtn-calc", "node-math-fractions"),
    ]
    connection.executemany("INSERT INTO questions(id, assessment_id, question_no, skill, concept_id, secondary_concept_id) VALUES (?, 'assessment-chem-01', ?, ?, ?, ?)", questions)

    seeded_evidence = [
        ("E-081", "stu-001", "class-8a1", "TEXT_OBSERVATION", "obs-math-081", "Minh còn gặp khó khăn khi áp dụng tỉ lệ với phân số trong bài tập khối lượng riêng.", "DIFFICULTY", None, None, "APPROVED", "2026-08-26T02:00:00+00:00", "usr-teacher-math", "usr-teacher-math", "2026-08-26T02:02:00+00:00", json.dumps({"source_label": "Math team note", "demo": True}, ensure_ascii=False), now),
        ("E-097", "stu-001", "class-8a1", "TEXT_OBSERVATION", "obs-khtn-097", "Minh vẫn nhầm cm³ và L trong bài tập khối lượng riêng.", "DIFFICULTY", None, None, "APPROVED", "2026-08-30T02:00:00+00:00", "usr-teacher-khtn", "usr-teacher-khtn", "2026-08-30T02:02:00+00:00", json.dumps({"source_label": "KHTN team note", "demo": True}, ensure_ascii=False), now),
        ("E-103", "stu-001", "class-8a1", "TEXT_OBSERVATION", "obs-khtn-103", "Minh nhận diện đúng chất tham gia phương trình trong phần khởi động.", "UNDERSTANDS", None, None, "APPROVED", "2026-09-01T02:00:00+00:00", "usr-teacher-khtn", "usr-teacher-khtn", "2026-09-01T02:02:00+00:00", json.dumps({"source_label": "KHTN warm-up", "demo": True}, ensure_ascii=False), now),
    ]
    connection.executemany("""INSERT INTO evidence_events
      (id, student_id, class_id, source_kind, source_id, normalized_text, direction,
       outcome_code, scoring_source, status, observed_at, author_id, approved_by,
       approved_at, metadata_json, created_at)
      VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""", seeded_evidence)
    connection.executemany("INSERT INTO evidence_concepts(evidence_id, node_id, teacher_confirmed) VALUES (?, ?, 1)", [("E-081", "node-math-ratio"), ("E-097", "node-math-volume"), ("E-103", "node-khtn-concept")])
    audit(connection, "usr-admin", "DEMO_SEED", tenant_id, "SUCCESS", {"students": len(students), "fictional_data": True})
    connection.commit()


def initialize(reset: bool = False) -> None:
    if reset and DB_PATH.exists():
        DB_PATH.unlink()
    connection = db_connect()
    init_schema(connection)
    seed_demo(connection)
    connection.commit()
    connection.close()


def parse_results_csv(content: str, connection: sqlite3.Connection) -> dict[str, Any]:
    content = content.lstrip("\ufeff")
    checksum = hash_text(content)
    required = {"external_student_id", "question_id", "outcome_code", "recorded_answer", "recorded_unit", "scoring_source"}
    reader = csv.DictReader(io.StringIO(content))
    headers = set(reader.fieldnames or [])
    global_issues = []
    if not required.issubset(headers):
        missing = sorted(required - headers)
        global_issues.append({"code": "MISSING_HEADER", "message": f"Thiếu cột bắt buộc: {', '.join(missing)}"})
    valid: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    students = {row["external_id"]: row for row in connection.execute("SELECT * FROM students WHERE tenant_id = 'tenant-demo-school'")}
    questions = {row["id"]: row for row in connection.execute("SELECT * FROM questions")}
    if global_issues:
        return {"checksum": checksum, "valid": valid, "errors": [{"line": 1, **issue} for issue in global_issues], "headers": sorted(headers)}
    for line_no, raw in enumerate(reader, 2):
        row = {key: (value or "").strip() for key, value in raw.items()}
        row_errors: list[dict[str, Any]] = []
        student = students.get(row["external_student_id"])
        question = questions.get(row["question_id"])
        if not student:
            row_errors.append({"code": "UNKNOWN_STUDENT", "message": "Không tìm thấy mã học sinh trong tenant demo."})
        if not question:
            row_errors.append({"code": "UNKNOWN_QUESTION", "message": "Câu hỏi không thuộc phiên đánh giá đã chọn."})
        if row["outcome_code"] not in ALLOWED_OUTCOMES:
            row_errors.append({"code": "OUTCOME_CODE", "message": "Outcome code chưa được nhà trường phê duyệt."})
        if row["scoring_source"] not in ALLOWED_SCORING_SOURCES:
            row_errors.append({"code": "SCORING_SOURCE", "message": "Nguồn chấm phải là teacher hoặc school."})
        if row["recorded_unit"] not in ALLOWED_RESULT_UNITS:
            row_errors.append({"code": "UNIT", "message": "Đơn vị không nằm trong vocabulary của assessment."})
        key = (row["external_student_id"], row["question_id"])
        if key in seen:
            row_errors.append({"code": "DUPLICATE_ROW", "message": "Trùng học sinh + câu hỏi trong cùng file."})
        seen.add(key)
        parsed = {"line": line_no, **row, "student_id": student["id"] if student else None, "question": row["question_id"] if question else None}
        if row_errors:
            errors.append({"line": line_no, "row": row, "issues": row_errors})
        else:
            valid.append(parsed)
    return {"checksum": checksum, "valid": valid, "errors": errors, "headers": sorted(headers)}


def preview_results(filename: str, content: str, connection: sqlite3.Connection, actor: str = "usr-teacher-khtn") -> dict[str, Any]:
    parsed = parse_results_csv(content, connection)
    preview_id = f"IMP-{uuid.uuid4().hex[:10].upper()}"
    preview = {"filename": filename, **parsed}
    connection.execute("""INSERT INTO assessment_imports
      (id, filename, checksum, status, valid_rows, rejected_rows, preview_json, created_at)
      VALUES (?, ?, ?, 'PREVIEW', ?, ?, ?, ?)""", (preview_id, filename, parsed["checksum"], len(parsed["valid"]), len(parsed["errors"]), json.dumps(preview, ensure_ascii=False), utc_now()))
    audit(connection, actor, "RESULT_IMPORT_PREVIEW", preview_id, "SUCCESS", {"valid": len(parsed["valid"]), "rejected": len(parsed["errors"]), "checksum": parsed["checksum"][:12]})
    connection.commit()
    return {"preview_id": preview_id, "filename": filename, "checksum": parsed["checksum"], "valid_count": len(parsed["valid"]), "error_count": len(parsed["errors"]), "errors": parsed["errors"], "sample_rows": parsed["valid"][:6]}


def commit_results(preview_id: str, idempotency_key: str, connection: sqlite3.Connection, actor: str = "usr-teacher-khtn") -> dict[str, Any]:
    preview_row = connection.execute("SELECT * FROM assessment_imports WHERE id = ?", (preview_id,)).fetchone()
    if not preview_row:
        raise ValueError("Không tìm thấy bản xem trước import.")
    if preview_row["status"] == "COMMITTED":
        return {"import_id": preview_id, "already_committed": True, "committed_rows": preview_row["valid_rows"], "rejected_rows": preview_row["rejected_rows"]}
    prior = connection.execute("SELECT * FROM assessment_imports WHERE checksum = ? AND status = 'COMMITTED'", (preview_row["checksum"],)).fetchone()
    if prior:
        return {"import_id": prior["id"], "already_committed": True, "committed_rows": prior["valid_rows"], "rejected_rows": prior["rejected_rows"]}
    preview = json.loads(preview_row["preview_json"])
    now = utc_now()
    try:
        connection.execute("BEGIN")
        connection.execute("UPDATE assessment_imports SET status = 'COMMITTED', idempotency_key = ?, committed_at = ? WHERE id = ?", (idempotency_key, now, preview_id))
        for item in preview["valid"]:
            result_id = f"QRES-{uuid.uuid4().hex[:10].upper()}"
            connection.execute("""INSERT INTO question_results
              (id, import_id, student_id, question_id, outcome_code, answer_text, unit, scoring_source, source_line, created_at)
              VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""", (result_id, preview_id, item["student_id"], item["question_id"], item["outcome_code"], item["recorded_answer"], item["recorded_unit"], item["scoring_source"], item["line"], now))
            question = connection.execute("SELECT * FROM questions WHERE id = ?", (item["question_id"],)).fetchone()
            concept_id = question["secondary_concept_id"] if item["outcome_code"] == "MISSED_UNIT_CONVERSION" and question["secondary_concept_id"] else question["concept_id"]
            direction = "DIFFICULTY" if item["outcome_code"].startswith("MISSED") else ("UNDERSTANDS" if item["outcome_code"] == "UNDERSTOOD" else "NEUTRAL")
            evidence_id = f"E-{uuid.uuid4().hex[:6].upper()}"
            answer = f" · Ghi nhận: {item['recorded_answer']} {item['recorded_unit']}" if item["recorded_answer"] or item["recorded_unit"] else ""
            text = f"Câu {question['question_no']} · {ALLOWED_OUTCOMES[item['outcome_code']]}{answer}"
            student = connection.execute("SELECT class_id FROM students WHERE id = ?", (item["student_id"],)).fetchone()
            metadata = {"import_id": preview_id, "checksum": preview["checksum"], "assessment_version": "KHTN8-CHEM-2026-08-v1", "question_id": item["question_id"], "source_line": item["line"], "teacher_confirmed": True}
            connection.execute("""INSERT INTO evidence_events
              (id, student_id, class_id, source_kind, source_id, normalized_text, direction,
               outcome_code, scoring_source, status, observed_at, author_id, approved_by, approved_at, metadata_json, created_at)
              VALUES (?, ?, ?, 'STRUCTURED_RESULT', ?, ?, ?, ?, ?, 'APPROVED', ?, ?, ?, ?, ?, ?)""", (evidence_id, item["student_id"], student["class_id"], result_id, text, direction, item["outcome_code"], item["scoring_source"], now, actor, actor, now, json.dumps(metadata, ensure_ascii=False), now))
            connection.execute("INSERT INTO evidence_concepts(evidence_id, node_id, teacher_confirmed) VALUES (?, ?, 1)", (evidence_id, concept_id))
        audit(connection, actor, "RESULT_IMPORT_COMMIT", preview_id, "SUCCESS", {"committed": len(preview["valid"]), "rejected": len(preview["errors"]), "atomic": True, "idempotency_key": idempotency_key})
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    return {"import_id": preview_id, "already_committed": False, "committed_rows": len(preview["valid"]), "rejected_rows": len(preview["errors"]), "checksum": preview["checksum"]}


def get_node(connection: sqlite3.Connection, node_id: str) -> sqlite3.Row | None:
    return connection.execute("SELECT * FROM curriculum_nodes WHERE id = ? AND review_state = 'PUBLISHED'", (node_id,)).fetchone()


def evidence_for_student(connection: sqlite3.Connection, student_id: str) -> list[dict[str, Any]]:
    rows = connection.execute("""SELECT e.*, s.display_name, c.name AS class_name
      FROM evidence_events e JOIN students s ON s.id=e.student_id JOIN classes c ON c.id=e.class_id
      WHERE e.student_id=? AND e.status='APPROVED' ORDER BY e.observed_at DESC, e.created_at DESC""", (student_id,)).fetchall()
    result = []
    for row in rows:
        item = row_dict(row)
        concepts = connection.execute("""SELECT n.id, n.code, n.title, ec.strength FROM evidence_concepts ec
          JOIN curriculum_nodes n ON n.id=ec.node_id WHERE ec.evidence_id=?""", (row["id"],)).fetchall()
        item["concepts"] = [row_dict(concept) for concept in concepts]
        item["metadata"] = json_load(row["metadata_json"], {})
        result.append(item)
    return result


def traverse_prerequisites(connection: sqlite3.Connection, target_id: str, max_depth: int = 3) -> list[dict[str, Any]]:
    visited = {target_id}
    frontier = [(target_id, 0, [])]
    candidates = []
    while frontier:
        current, depth, path = frontier.pop(0)
        if depth >= max_depth:
            continue
        edges = connection.execute("""SELECT e.*, n.title, n.code, n.description, n.subject, n.grade
          FROM prerequisite_edges e JOIN curriculum_nodes n ON n.id=e.prerequisite_id
          WHERE e.dependent_id=? AND e.review_state='PUBLISHED'""", (current,)).fetchall()
        for edge in edges:
            next_id = edge["prerequisite_id"]
            if next_id in visited:
                continue
            visited.add(next_id)
            candidates.append({"node_id": next_id, "code": edge["code"], "title": edge["title"], "description": edge["description"], "subject": edge["subject"], "grade": edge["grade"], "depth": depth + 1, "path": path + [{"node_id": current, "title": connection.execute("SELECT title FROM curriculum_nodes WHERE id=?", (current,)).fetchone()[0], "rationale": edge["rationale"]}]})
            frontier.append((next_id, depth + 1, path + [{"node_id": current, "title": connection.execute("SELECT title FROM curriculum_nodes WHERE id=?", (current,)).fetchone()[0], "rationale": edge["rationale"]}]))
    return candidates


def create_hypothesis(student_id: str, target_node_id: str, connection: sqlite3.Connection, actor: str = "usr-teacher-khtn") -> dict[str, Any]:
    target = get_node(connection, target_node_id)
    student = connection.execute("SELECT * FROM students WHERE id=?", (student_id,)).fetchone()
    if not target or not student:
        raise ValueError("Học sinh hoặc concept không hợp lệ.")
    all_evidence = evidence_for_student(connection, student_id)
    by_node: dict[str, list[dict[str, Any]]] = {}
    for event in all_evidence:
        for concept in event["concepts"]:
            by_node.setdefault(concept["id"], []).append(event)
    candidates = []
    for candidate in traverse_prerequisites(connection, target_node_id):
        related = by_node.get(candidate["node_id"], [])
        supporting = [e for e in related if e["direction"] == "DIFFICULTY"]
        conflicting = [e for e in related if e["direction"] == "UNDERSTANDS"]
        if not related:
            continue
        source_kinds = {e["source_kind"] for e in supporting}
        if supporting and len(supporting) >= 2 and len(source_kinds) >= 2:
            confidence = "MEDIUM"
        elif supporting:
            confidence = "PRELIMINARY"
        else:
            confidence = "INSUFFICIENT"
        candidates.append({
            "node_id": candidate["node_id"], "code": candidate["code"], "title": candidate["title"], "description": candidate["description"],
            "depth": candidate["depth"], "path": candidate["path"], "confidence": confidence,
            "supporting": [{"id": e["id"], "text": e["normalized_text"], "date": e["observed_at"], "source_kind": e["source_kind"], "direction": e["direction"]} for e in supporting],
            "conflicting": [{"id": e["id"], "text": e["normalized_text"], "date": e["observed_at"], "source_kind": e["source_kind"], "direction": e["direction"]} for e in conflicting],
            "missing_check": "Một câu hỏi ngắn tách riêng đổi đơn vị / tỉ lệ khỏi việc thực hiện quy trình hoá học.",
        })
    candidates.sort(key=lambda item: ({"MEDIUM": 0, "PRELIMINARY": 1, "INSUFFICIENT": 2}[item["confidence"]], -len(item["supporting"]), item["depth"]))
    best = candidates[0] if candidates else None
    if best and best["confidence"] == "MEDIUM":
        summary = "Minh chứng hiện có gợi ý nên kiểm tra kỹ năng nền trước khi dạy lại quy trình hoá học. Đây là giả thuyết hướng dẫn, không phải chẩn đoán nguyên nhân."
    elif best:
        summary = "Có một minh chứng liên quan; cần thêm một kiểm tra phân biệt trước khi gọi đây là khoảng trống kiến thức."
    else:
        summary = "Chưa đủ minh chứng liên quan để tạo giả thuyết an toàn; hãy ghi nhận thêm quan sát đã được giáo viên xác nhận."
    confidence = best["confidence"] if best else "INSUFFICIENT"
    summary_json = {"target": {"id": target["id"], "code": target["code"], "title": target["title"]}, "summary": summary, "best_candidate": best, "candidates": candidates, "guardrails": ["teacher_review_required", "no_causal_claim", "max_depth_3"]}
    hypothesis_id = f"HYP-{uuid.uuid4().hex[:10].upper()}"
    connection.execute("""INSERT INTO hypothesis_runs
      (id, student_id, target_node_id, algorithm_version, status, confidence, summary_json, created_at)
      VALUES (?, ?, ?, 'heuristic-graph-v1', 'NEEDS_REVIEW', ?, ?, ?)""", (hypothesis_id, student_id, target_node_id, confidence, json.dumps(summary_json, ensure_ascii=False), utc_now()))
    audit(connection, actor, "HYPOTHESIS_RUN", hypothesis_id, "SUCCESS", {"confidence": confidence, "candidate_count": len(candidates), "grounded": True})
    connection.commit()
    return get_hypothesis(connection, hypothesis_id)


def get_hypothesis(connection: sqlite3.Connection, hypothesis_id: str) -> dict[str, Any]:
    row = connection.execute("""SELECT h.*, s.display_name, n.title AS target_title, n.code AS target_code
      FROM hypothesis_runs h JOIN students s ON s.id=h.student_id JOIN curriculum_nodes n ON n.id=h.target_node_id WHERE h.id=?""", (hypothesis_id,)).fetchone()
    if not row:
        raise ValueError("Không tìm thấy hypothesis.")
    item = row_dict(row)
    item["summary"] = json.loads(item.pop("summary_json"))
    checks = connection.execute("SELECT * FROM verification_checks WHERE hypothesis_id=? ORDER BY created_at DESC", (hypothesis_id,)).fetchall()
    interventions = connection.execute("SELECT id, template_version, state, result_code, result_note, created_at, updated_at FROM interventions WHERE hypothesis_id=? ORDER BY created_at DESC", (hypothesis_id,)).fetchall()
    item["verification_checks"] = [dict(row_dict(check), items=json_load(check["items_json"], {}).get("items", [])) for check in checks]
    for check in item["verification_checks"]:
        check.pop("items_json", None)
    item["interventions"] = [row_dict(intervention) for intervention in interventions]
    return item


def validate_typed_claims(claims: list[dict[str, Any]], connection: sqlite3.Connection, student_id: str) -> list[str]:
    approved = {event["id"]: event for event in evidence_for_student(connection, student_id)}
    errors = []
    for claim in claims:
        evidence_ids = claim.get("evidence_ids", [])
        if not evidence_ids or any(eid not in approved for eid in evidence_ids):
            errors.append(f"Claim {claim.get('predicate')} thiếu evidence được phê duyệt.")
            continue
        claim_concept = claim.get("concept_id")
        evidence_concepts = {concept["id"] for eid in evidence_ids for concept in approved[eid]["concepts"]}
        if claim_concept not in evidence_concepts:
            errors.append(f"Claim concept {claim_concept} không khớp evidence.")
        predicate = claim.get("predicate")
        directions = {approved[eid]["direction"] for eid in evidence_ids}
        if predicate == "improved" and not ({"DIFFICULTY", "UNDERSTANDS"} <= directions):
            errors.append("Claim improved cần evidence trước là DIFFICULTY và sau là UNDERSTANDS.")
        if predicate == "needs-practice" and "DIFFICULTY" not in directions:
            errors.append("Claim needs-practice cần evidence DIFFICULTY.")
        if claim.get("start_date") and claim.get("end_date") and claim["start_date"] > claim["end_date"]:
            errors.append("Khoảng thời gian của claim không hợp lệ.")
    return errors


def draft_verification(hypothesis_id: str, connection: sqlite3.Connection, actor: str = "usr-teacher-khtn") -> dict[str, Any]:
    hypothesis = get_hypothesis(connection, hypothesis_id)
    candidate = hypothesis["summary"].get("best_candidate")
    if not candidate:
        raise ValueError("Chưa có candidate để xác minh.")
    items = [
        {"id": "check-1", "prompt": "Đổi 250 cm³ sang lít. Ghi rõ đơn vị.", "answer_key": "0,25 L", "skill": "Đổi đơn vị thể tích"},
        {"id": "check-2", "prompt": "Hoàn thành tỉ lệ: 1/2 : 3/4 = __ : __.", "answer_key": "2 : 3", "skill": "Quan hệ tỉ lệ và phân số"},
        {"id": "check-3", "prompt": "Từ phương trình đã cho, chọn dữ liệu cần dùng để tính lượng chất.", "answer_key": "Theo phương trình · giáo viên đối chiếu", "skill": "Đọc quy trình hoá học"},
    ]
    check_id = f"CHK-{uuid.uuid4().hex[:10].upper()}"
    now = utc_now()
    connection.execute("INSERT INTO verification_checks(id, hypothesis_id, template_version, state, items_json, created_at, updated_at) VALUES (?, ?, 'verify-gap-v1', 'DRAFT', ?, ?, ?)", (check_id, hypothesis_id, json.dumps({"candidate": candidate["title"], "items": items}, ensure_ascii=False), now, now))
    audit(connection, actor, "VERIFICATION_DRAFT", check_id, "SUCCESS", {"template": "verify-gap-v1"})
    connection.commit()
    return get_hypothesis(connection, hypothesis_id)


def draft_intervention(hypothesis_id: str, connection: sqlite3.Connection, actor: str = "usr-teacher-khtn") -> dict[str, Any]:
    hypothesis = get_hypothesis(connection, hypothesis_id)
    candidate = hypothesis["summary"].get("best_candidate")
    if not candidate:
        raise ValueError("Chưa có candidate để tạo hoạt động.")
    worksheet = """<article class='worksheet'><div class='worksheet-kicker'>5 PHÚT · PHIẾU BỔ TRỢ</div><h2>Đổi đơn vị trước khi tính</h2><p>Đọc từng bước, ghi cả số và đơn vị.</p><ol><li>Đổi <strong>250 cm³</strong> sang L.</li><li>Hoàn thành tỉ lệ <strong>1/2 : 3/4</strong>.</li><li>Đánh dấu dữ liệu cần lấy từ phương trình hoá học.</li></ol><div class='worksheet-note'>Mục tiêu kiểm tra: __CANDIDATE__</div></article>""".replace("__CANDIDATE__", candidate["title"])
    answer = """<article class='answer-key'><div class='worksheet-kicker'>ĐÁP ÁN · GIÁO VIÊN ĐỐI CHIẾU</div><ol><li>0,25 L</li><li>2 : 3</li><li>Đối chiếu dữ liệu theo phương trình đã cân bằng.</li></ol><p>Ghi nhận outcome code sau khi giáo viên xem bài; hệ thống không tự chấm.</p></article>"""
    intervention_id = f"INT-{uuid.uuid4().hex[:10].upper()}"
    now = utc_now()
    connection.execute("INSERT INTO interventions(id, hypothesis_id, template_version, state, worksheet_html, answer_key_html, parameter_json, created_at, updated_at) VALUES (?, ?, 'five-minute-v1', 'DRAFT', ?, ?, ?, ?, ?)", (intervention_id, hypothesis_id, worksheet, answer, json.dumps({"candidate": candidate["title"], "items": 3}, ensure_ascii=False), now, now))
    audit(connection, actor, "INTERVENTION_DRAFT", intervention_id, "SUCCESS", {"template": "five-minute-v1"})
    connection.commit()
    return {"intervention_id": intervention_id, "hypothesis_id": hypothesis_id, "state": "DRAFT", "worksheet_html": worksheet, "answer_key_html": answer, "candidate": candidate}


def draft_comment(student_id: str, period_start: str, period_end: str, connection: sqlite3.Connection, actor: str = "usr-teacher-khtn") -> dict[str, Any]:
    events = evidence_for_student(connection, student_id)
    in_period = [event for event in events if period_start <= event["observed_at"][:10] <= period_end]
    volume_events = [event for event in in_period if any(c["id"] == "node-math-volume" for c in event["concepts"])]
    before = next((event for event in reversed(volume_events) if event["direction"] == "DIFFICULTY"), None)
    after = next((event for event in volume_events if event["direction"] == "UNDERSTANDS"), None)
    claims: list[dict[str, Any]] = []
    if before and after:
        claims.append({"predicate": "improved", "concept_id": "node-math-volume", "start_date": before["observed_at"][:10], "end_date": after["observed_at"][:10], "evidence_ids": [before["id"], after["id"]]})
    difficulty = next((event for event in in_period if event["direction"] == "DIFFICULTY" and any(c["id"] == "node-khtn-calc" for c in event["concepts"])), None)
    if difficulty:
        claims.append({"predicate": "needs-practice", "concept_id": "node-khtn-calc", "start_date": difficulty["observed_at"][:10], "end_date": period_end, "evidence_ids": [difficulty["id"]]})
    errors = validate_typed_claims(claims, connection, student_id)
    if errors or not claims:
        text = "Chưa đủ minh chứng đã được giáo viên xác nhận để tạo nhận xét cụ thể trong kỳ này."
        coverage = "LOW"
        claims = []
    else:
        text = "Em đã có tiến bộ trong việc đổi đơn vị thể tích qua các lần kiểm tra ngắn và hoạt động bổ trợ."
        if any(claim["predicate"] == "needs-practice" for claim in claims):
            text += " Cần tiếp tục trình bày rõ các bước tính toán theo phương trình hoá học."
        coverage = "SUFFICIENT"
    comment_id = f"COM-{uuid.uuid4().hex[:10].upper()}"
    now = utc_now()
    connection.execute("""INSERT INTO comment_drafts
      (id, student_id, period_start, period_end, status, claims_json, rendered_text, model_version, created_at, updated_at)
      VALUES (?, ?, ?, ?, 'DRAFT', ?, ?, 'bounded-template-v1', ?, ?)""", (comment_id, student_id, period_start, period_end, json.dumps({"claims": claims, "coverage": coverage, "validator_errors": errors}, ensure_ascii=False), text, now, now))
    audit(connection, actor, "COMMENT_DRAFT", comment_id, "SUCCESS", {"coverage": coverage, "claim_count": len(claims), "grounded": not errors and bool(claims)})
    connection.commit()
    return get_comment(connection, comment_id)


def get_comment(connection: sqlite3.Connection, comment_id: str) -> dict[str, Any]:
    row = connection.execute("SELECT * FROM comment_drafts WHERE id=?", (comment_id,)).fetchone()
    if not row:
        raise ValueError("Không tìm thấy nhận xét.")
    item = row_dict(row)
    item["claims"] = json_load(item.pop("claims_json"), {})
    return item


def export_table(connection: sqlite3.Connection) -> list[list[str]]:
    rows = connection.execute("""SELECT s.external_id, s.display_name, c.name AS class_name,
      COALESCE(cd.approved_text, cd.rendered_text, 'Chưa có nhận xét đã được giáo viên phê duyệt.') AS comment,
      COALESCE(cd.id, '') AS draft_id
      FROM students s JOIN classes c ON c.id=s.class_id LEFT JOIN comment_drafts cd ON cd.student_id=s.id
        AND cd.id=(SELECT id FROM comment_drafts c2 WHERE c2.student_id=s.id ORDER BY c2.created_at DESC LIMIT 1)
      ORDER BY c.name, s.seat""").fetchall()
    exported_at = utc_now()
    table = [EXPORT_HEADERS]
    table.extend([
        [row["external_id"], row["display_name"], row["class_name"], row["comment"], row["draft_id"], "lighthouse-progress-v1", exported_at]
        for row in rows
    ])
    return table


def xlsx_column(index: int) -> str:
    result = ""
    while index:
        index, remainder = divmod(index - 1, 26)
        result = chr(65 + remainder) + result
    return result


def make_xlsx(table: list[list[str]]) -> bytes:
    sheet_rows = []
    for row_number, values in enumerate(table, start=1):
        cells = []
        for column_number, value in enumerate(values, start=1):
            reference = f"{xlsx_column(column_number)}{row_number}"
            cells.append(f'<c r="{reference}" t="inlineStr"><is><t xml:space="preserve">{xml_escape(str(value))}</t></is></c>')
        sheet_rows.append(f'<row r="{row_number}">' + "".join(cells) + "</row>")
    last_row = max(len(table), 1)
    sheet = f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <dimension ref="A1:G{last_row}"/>
  <sheetData>{"".join(sheet_rows)}</sheetData>
</worksheet>'''
    workbook = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
  <sheets><sheet name="KHTN progress" sheetId="1" r:id="rId1"/></sheets>
</workbook>'''
    workbook_rels = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>
</Relationships>'''
    package_rels = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>
</Relationships>'''
    content_types = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
  <Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
</Types>'''
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("_rels/.rels", package_rels)
        archive.writestr("xl/workbook.xml", workbook)
        archive.writestr("xl/_rels/workbook.xml.rels", workbook_rels)
        archive.writestr("xl/worksheets/sheet1.xml", sheet)
    return output.getvalue()


def dashboard_state(connection: sqlite3.Connection) -> dict[str, Any]:
    tenant = row_dict(connection.execute("SELECT * FROM tenants LIMIT 1").fetchone())
    lead = row_dict(connection.execute("SELECT id, name, role FROM users WHERE role='Academic lead'").fetchone())
    student_rows = connection.execute("""SELECT s.id, s.external_id, s.display_name, c.name AS class_name,
      COUNT(CASE WHEN e.status='APPROVED' THEN 1 END) AS evidence_count,
      MAX(e.observed_at) AS latest_event
      FROM students s JOIN classes c ON c.id=s.class_id LEFT JOIN evidence_events e ON e.student_id=s.id
      GROUP BY s.id ORDER BY c.name, s.seat""").fetchall()
    students = [row_dict(row) for row in student_rows]
    heatmap = connection.execute("""SELECT qr.outcome_code, COUNT(*) AS count, q.skill, qr.unit
      FROM question_results qr JOIN questions q ON q.id=qr.question_id GROUP BY qr.outcome_code, q.skill, qr.unit ORDER BY count DESC""").fetchall()
    heatmap_rows = []
    for row in heatmap:
        item = row_dict(row)
        item["label"] = ALLOWED_OUTCOMES.get(item["outcome_code"], item["outcome_code"])
        item["tone"] = "rose" if item["outcome_code"].startswith("MISSED") else "teal"
        heatmap_rows.append(item)
    approved = connection.execute("SELECT COUNT(*) FROM evidence_events WHERE status='APPROVED'").fetchone()[0]
    pending = connection.execute("SELECT COUNT(*) FROM evidence_events WHERE status='NEEDS_REVIEW'").fetchone()[0]
    imports = connection.execute("SELECT COUNT(*) FROM assessment_imports WHERE status='COMMITTED'").fetchone()[0]
    hypotheses = connection.execute("SELECT * FROM hypothesis_runs ORDER BY created_at DESC LIMIT 5").fetchall()
    latest_hypothesis = get_hypothesis(connection, hypotheses[0]["id"]) if hypotheses else None
    comments = connection.execute("SELECT * FROM comment_drafts ORDER BY created_at DESC LIMIT 5").fetchall()
    interventions = connection.execute("SELECT * FROM interventions ORDER BY created_at DESC LIMIT 5").fetchall()
    audit_rows = connection.execute("""SELECT a.*, u.name AS actor_name FROM audit_events a LEFT JOIN users u ON u.id=a.actor_id ORDER BY a.created_at DESC LIMIT 8""").fetchall()
    timeline = evidence_for_student(connection, "stu-001")
    return {
        "tenant": tenant, "lead": lead, "demo_mode": DEMO_MODE,
        "metrics": {"students": len(students), "approved_evidence": approved, "pending_review": pending, "imports": imports, "time_saved": 32, "weekly_active": 3},
        "students": students, "selected_student": {"id": "stu-001", "name": "Minh Nguyễn", "class_name": "8A1", "external_id": "8A1-001", "timeline": timeline},
        "curriculum": [row_dict(row) for row in connection.execute("SELECT * FROM curriculum_nodes WHERE review_state='PUBLISHED' ORDER BY grade, subject, title")],
        "heatmap": heatmap_rows, "latest_hypothesis": latest_hypothesis,
        "comments": [get_comment(connection, row["id"]) for row in comments],
        "interventions": [row_dict(row) for row in interventions],
        "activity": [dict(row_dict(row), detail=json_load(row["detail_json"], {})) for row in audit_rows],
        "pilot": {"live_gate": tenant["live_gate"], "gate_reason": "Public demo uses fictional roster and synthetic artifacts. Real student data remains blocked until the dated legal/AI authorization checklist is signed."},
        "workflow": {"imported": imports > 0, "observation": any(item["source_kind"] == "TEXT_OBSERVATION" and item["id"] not in {"E-081", "E-097", "E-103"} for item in timeline), "hypothesis": bool(hypotheses), "verification": bool(connection.execute("SELECT 1 FROM verification_checks WHERE state='REVIEWED'").fetchone()), "intervention": bool(interventions), "comment": bool(comments), "exported": bool(connection.execute("SELECT 1 FROM audit_events WHERE action='EXPORT' LIMIT 1").fetchone())},
    }


def api_error(message: str, status: int = 400) -> tuple[int, dict[str, Any]]:
    return status, {"error": message}


def body_json(handler: BaseHTTPRequestHandler) -> dict[str, Any]:
    length = int(handler.headers.get("Content-Length", "0"))
    raw = handler.rfile.read(length).decode("utf-8") if length else "{}"
    return json.loads(raw or "{}")


class AppHandler(BaseHTTPRequestHandler):
    server_version = "KHTN-Demo/1.0"

    def log_message(self, format: str, *args: Any) -> None:
        # Keep demo logs useful and avoid printing student content.
        print(f"[server] {self.address_string()} {format % args}")

    def send_json(self, payload: dict[str, Any], status: int = 200) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def send_file(self, path: Path, content_type: str) -> None:
        if not path.exists():
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        raw = path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/health":
            self.send_json({"status": "ok", "demo_mode": DEMO_MODE, "db": str(DB_PATH.name)})
            return
        if parsed.path == "/api/state":
            connection = db_connect()
            try:
                self.send_json(dashboard_state(connection))
            finally:
                connection.close()
            return
        if parsed.path in {"/api/export.csv", "/api/export.xlsx"}:
            connection = db_connect()
            try:
                table = export_table(connection)
                is_xlsx = parsed.path.endswith(".xlsx")
                if is_xlsx:
                    raw = make_xlsx(table)
                    content_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                    filename = "KHTN-progress-demo.xlsx"
                    format_name = "xlsx"
                else:
                    output = io.StringIO()
                    csv.writer(output).writerows(table)
                    raw = output.getvalue().encode("utf-8-sig")
                    content_type = "text/csv; charset=utf-8"
                    filename = "KHTN-progress-demo.csv"
                    format_name = "csv"
                audit(connection, "usr-teacher-khtn", "EXPORT", "export-progress-v1", "SUCCESS", {"rows": len(table) - 1, "format": format_name, "fictional_data": True})
                connection.commit()
                self.send_response(200)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Disposition", f"attachment; filename={filename}")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
            finally:
                connection.close()
            return
        if parsed.path.startswith("/demo/"):
            self.send_file(ROOT / parsed.path.lstrip("/"), "text/csv; charset=utf-8")
            return
        if parsed.path in {"/", "/index.html"}:
            self.send_file(ROOT / "index.html", "text/html; charset=utf-8")
            return
        if parsed.path == "/styles.css":
            self.send_file(ROOT / "styles.css", "text/css; charset=utf-8")
            return
        if parsed.path == "/app.js":
            self.send_file(ROOT / "app.js", "text/javascript; charset=utf-8")
            return
        if parsed.path == "/favicon.svg":
            self.send_file(ROOT / "favicon.svg", "image/svg+xml")
            return
        self.send_error(HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        connection = db_connect()
        try:
            payload = body_json(self)
            status = 200
            result: dict[str, Any]
            if path == "/api/reset":
                connection.close()
                initialize(reset=True)
                connection = db_connect()
                result = {"ok": True}
            elif path == "/api/imports/results/preview":
                result = preview_results(payload.get("filename", "results.csv"), payload.get("content", ""), connection)
            elif path == "/api/imports/results/commit":
                result = commit_results(payload["preview_id"], payload.get("idempotency_key", f"demo-{uuid.uuid4().hex}"), connection)
            elif path == "/api/evidence":
                student = connection.execute("SELECT * FROM students WHERE id=?", (payload.get("student_id", "stu-001"),)).fetchone()
                if not student:
                    raise ValueError("Học sinh không hợp lệ.")
                text_value = re.sub(r"\s+", " ", str(payload.get("text", "")).strip())
                if not text_value or len(text_value) > 500:
                    raise ValueError("Quan sát cần có 1–500 ký tự.")
                flagged_terms = sensitive_terms(text_value)
                evidence_id = f"E-{uuid.uuid4().hex[:6].upper()}"
                connection.execute("""INSERT INTO evidence_events
                  (id, student_id, class_id, source_kind, source_id, normalized_text, direction, status, observed_at, author_id, metadata_json, created_at)
                  VALUES (?, ?, ?, 'TEXT_OBSERVATION', ?, ?, ?, ?, ?, 'usr-teacher-khtn', ?, ?)""", (evidence_id, student["id"], student["class_id"], f"obs-{uuid.uuid4().hex[:8]}", text_value, payload.get("direction", "DIFFICULTY"), "QUARANTINED" if flagged_terms else "NEEDS_REVIEW", payload.get("observed_at", utc_now()), json.dumps({"demo": True, "needs_concept_confirmation": True, "sensitive_terms": flagged_terms}, ensure_ascii=False), utc_now()))
                audit(connection, "usr-teacher-khtn", "EVIDENCE_QUARANTINE" if flagged_terms else "EVIDENCE_CREATE", evidence_id, "QUARANTINED" if flagged_terms else "NEEDS_REVIEW", {"source_kind": "TEXT_OBSERVATION", "sensitive_terms": flagged_terms})
                connection.commit()
                result = {"evidence_id": evidence_id, "status": "QUARANTINED" if flagged_terms else "NEEDS_REVIEW", "text": text_value, "warning": "Nội dung nhạy cảm bị quarantine; cần redaction trước khi review." if flagged_terms else None}
            elif path.startswith("/api/evidence/") and path.endswith("/approve"):
                evidence_id = path.split("/")[3]
                evidence = connection.execute("SELECT * FROM evidence_events WHERE id=?", (evidence_id,)).fetchone()
                if not evidence:
                    raise ValueError("Không tìm thấy evidence.")
                if evidence["status"] == "QUARANTINED":
                    redacted_text = re.sub(r"\s+", " ", str(payload.get("redacted_text", "")).strip())
                    if not redacted_text or sensitive_terms(redacted_text):
                        raise ValueError("Evidence đang quarantine; gửi redacted_text không còn nội dung nhạy cảm.")
                    connection.execute("UPDATE evidence_events SET normalized_text=? WHERE id=?", (redacted_text, evidence_id))
                node_ids = payload.get("node_ids", [])
                if not node_ids or any(not get_node(connection, node_id) for node_id in node_ids[:3]):
                    raise ValueError("Cần chọn ít nhất một curriculum node đã được review.")
                now = utc_now()
                connection.execute("UPDATE evidence_events SET status='APPROVED', approved_by='usr-teacher-khtn', approved_at=? WHERE id=?", (now, evidence_id))
                connection.execute("DELETE FROM evidence_concepts WHERE evidence_id=?", (evidence_id,))
                connection.executemany("INSERT INTO evidence_concepts(evidence_id, node_id, teacher_confirmed) VALUES (?, ?, 1)", [(evidence_id, node_id) for node_id in node_ids[:3]])
                audit(connection, "usr-teacher-khtn", "EVIDENCE_APPROVE", evidence_id, "SUCCESS", {"nodes": node_ids[:3]})
                connection.commit()
                result = {"evidence_id": evidence_id, "status": "APPROVED", "node_ids": node_ids[:3]}
            elif path == "/api/hypotheses":
                result = create_hypothesis(payload.get("student_id", "stu-001"), payload["target_node_id"], connection)
            elif path.startswith("/api/hypotheses/") and path.endswith("/decision"):
                hypothesis_id = path.split("/")[3]
                decision = payload.get("decision", "PROVISIONAL")
                if decision not in {"PROVISIONAL", "CONFIRMED", "DISMISSED", "SUPPORTED"}:
                    raise ValueError("Quyết định không hợp lệ.")
                connection.execute("UPDATE hypothesis_runs SET status=?, decision=?, decision_note=? WHERE id=?", (decision, decision, payload.get("note", ""), hypothesis_id))
                audit(connection, "usr-teacher-khtn", "HYPOTHESIS_DECISION", hypothesis_id, "SUCCESS", {"decision": decision})
                connection.commit()
                result = get_hypothesis(connection, hypothesis_id)
            elif path == "/api/verification/draft":
                result = draft_verification(payload["hypothesis_id"], connection)
            elif path.startswith("/api/verification/") and path.endswith("/approve"):
                check_id = path.split("/")[3]
                connection.execute("UPDATE verification_checks SET state='APPROVED', updated_at=? WHERE id=? AND state='DRAFT'", (utc_now(), check_id))
                audit(connection, "usr-teacher-khtn", "VERIFICATION_APPROVE", check_id, "SUCCESS", {"teacher_review": True})
                connection.commit()
                result = {"check_id": check_id, "state": "APPROVED"}
            elif path.startswith("/api/verification/") and path.endswith("/review"):
                check_id = path.split("/")[3]
                check = connection.execute("SELECT vc.*, h.student_id, h.summary_json FROM verification_checks vc JOIN hypothesis_runs h ON h.id=vc.hypothesis_id WHERE vc.id=?", (check_id,)).fetchone()
                if not check or check["state"] not in {"APPROVED", "ADMINISTERED"}:
                    raise ValueError("Phiếu xác minh chưa được phê duyệt.")
                result_code = payload.get("result_code", "UNRESOLVED")
                if result_code not in {"SUPPORTED", "UNRESOLVED", "DISMISSED"}:
                    raise ValueError("Kết quả xác minh không hợp lệ.")
                now = utc_now()
                candidate = json.loads(check["summary_json"]).get("best_candidate")
                if result_code == "SUPPORTED" and candidate:
                    evidence_id = f"E-{uuid.uuid4().hex[:6].upper()}"
                    student = connection.execute("SELECT class_id FROM students WHERE id=?", (check["student_id"],)).fetchone()
                    connection.execute("""INSERT INTO evidence_events
                      (id, student_id, class_id, source_kind, source_id, normalized_text, direction, outcome_code, scoring_source, status, observed_at, author_id, approved_by, approved_at, metadata_json, created_at)
                      VALUES (?, ?, ?, 'VERIFICATION_CHECK', ?, ?, 'DIFFICULTY', 'VERIFICATION_SUPPORTED', 'teacher', 'APPROVED', ?, 'usr-teacher-khtn', 'usr-teacher-khtn', ?, ?, ?)""", (evidence_id, check["student_id"], student["class_id"], check_id, f"Phiếu xác minh cho thấy cần tiếp tục kiểm tra: {candidate['title']}", now, now, json.dumps({"candidate_node": candidate["node_id"], "teacher_reviewed": True}, ensure_ascii=False), now))
                    connection.execute("INSERT INTO evidence_concepts(evidence_id, node_id, teacher_confirmed) VALUES (?, ?, 1)", (evidence_id, candidate["node_id"]))
                connection.execute("UPDATE verification_checks SET state='REVIEWED', result_code=?, result_note=?, reviewed_by='usr-teacher-khtn', updated_at=? WHERE id=?", (result_code, payload.get("note", ""), now, check_id))
                hypothesis_status = {"SUPPORTED": "SUPPORTED", "UNRESOLVED": "NEEDS_REVIEW", "DISMISSED": "DISMISSED"}[result_code]
                connection.execute("UPDATE hypothesis_runs SET status=?, decision=?, decision_note=? WHERE id=?", (hypothesis_status, result_code, payload.get("note", ""), check["hypothesis_id"]))
                audit(connection, "usr-teacher-khtn", "VERIFICATION_REVIEW", check_id, "SUCCESS", {"result": result_code, "teacher_decided": True})
                connection.commit()
                result = {"check_id": check_id, "state": "REVIEWED", "result_code": result_code}
            elif path == "/api/interventions/draft":
                result = draft_intervention(payload["hypothesis_id"], connection)
            elif path.startswith("/api/interventions/") and path.endswith("/approve"):
                intervention_id = path.split("/")[3]
                connection.execute("UPDATE interventions SET state='APPROVED', updated_at=? WHERE id=? AND state='DRAFT'", (utc_now(), intervention_id))
                audit(connection, "usr-teacher-khtn", "INTERVENTION_APPROVE", intervention_id, "SUCCESS", {"teacher_review": True})
                connection.commit()
                result = {"intervention_id": intervention_id, "state": "APPROVED"}
            elif path.startswith("/api/interventions/") and path.endswith("/administer"):
                intervention_id = path.split("/")[3]
                connection.execute("UPDATE interventions SET state='ADMINISTERED', administered_at=?, updated_at=? WHERE id=? AND state='APPROVED'", (utc_now(), utc_now(), intervention_id))
                audit(connection, "usr-teacher-khtn", "INTERVENTION_ADMINISTER", intervention_id, "SUCCESS", {"teacher_confirmed": True})
                connection.commit()
                result = {"intervention_id": intervention_id, "state": "ADMINISTERED"}
            elif path.startswith("/api/interventions/") and path.endswith("/exit"):
                intervention_id = path.split("/")[3]
                intervention = connection.execute("SELECT i.*, h.student_id, h.summary_json FROM interventions i JOIN hypothesis_runs h ON h.id=i.hypothesis_id WHERE i.id=?", (intervention_id,)).fetchone()
                if not intervention or intervention["state"] not in {"ADMINISTERED", "APPROVED"}:
                    raise ValueError("Hoạt động chưa được phê duyệt hoặc ghi nhận đã dùng.")
                code = payload.get("result_code", "IMPROVED")
                if code not in {"IMPROVED", "NEEDS_PRACTICE"}:
                    raise ValueError("Kết quả exit ticket không hợp lệ.")
                candidate = json.loads(intervention["summary_json"]).get("best_candidate")
                now = utc_now()
                student = connection.execute("SELECT class_id FROM students WHERE id=?", (intervention["student_id"],)).fetchone()
                evidence_id = f"E-{uuid.uuid4().hex[:6].upper()}"
                direction = "UNDERSTANDS" if code == "IMPROVED" else "DIFFICULTY"
                node_id = candidate["node_id"] if candidate else "node-math-volume"
                connection.execute("""INSERT INTO evidence_events
                  (id, student_id, class_id, source_kind, source_id, normalized_text, direction, outcome_code, scoring_source, status, observed_at, author_id, approved_by, approved_at, metadata_json, created_at)
                  VALUES (?, ?, ?, 'EXIT_TICKET', ?, ?, ?, ?, 'teacher', 'APPROVED', ?, 'usr-teacher-khtn', 'usr-teacher-khtn', ?, ?, ?)""", (evidence_id, intervention["student_id"], student["class_id"], intervention_id, f"Exit ticket sau hoạt động · {code}", direction, code, now, now, json.dumps({"candidate_node": node_id, "teacher_reviewed": True, "follow_up": True}, ensure_ascii=False), now))
                connection.execute("INSERT INTO evidence_concepts(evidence_id, node_id, teacher_confirmed) VALUES (?, ?, 1)", (evidence_id, node_id))
                connection.execute("UPDATE interventions SET state='CLOSED', result_code=?, result_note=?, updated_at=? WHERE id=?", (code, payload.get("note", ""), now, intervention_id))
                audit(connection, "usr-teacher-khtn", "EXIT_TICKET_REVIEW", intervention_id, "SUCCESS", {"result": code, "evidence_id": evidence_id})
                connection.commit()
                result = {"intervention_id": intervention_id, "state": "CLOSED", "result_code": code, "evidence_id": evidence_id}
            elif path == "/api/comments/draft":
                result = draft_comment(payload.get("student_id", "stu-001"), payload.get("period_start", "2026-08-01"), payload.get("period_end", "2026-09-30"), connection)
            elif path.startswith("/api/comments/") and path.endswith("/approve"):
                comment_id = path.split("/")[3]
                comment = get_comment(connection, comment_id)
                claim_data = comment["claims"]
                if not claim_data.get("claims"):
                    raise ValueError("Nhận xét thiếu evidence nên không thể đánh dấu đã phê duyệt.")
                errors = validate_typed_claims(claim_data["claims"], connection, comment["student_id"])
                if errors:
                    raise ValueError("Semantic validator từ chối nhận xét: " + " ".join(errors))
                final_text = payload.get("text", comment["rendered_text"])
                blocked = validate_rendered_comment(final_text)
                if blocked:
                    raise ValueError("Safety validator từ chối cụm từ: " + ", ".join(blocked))
                connection.execute("UPDATE comment_drafts SET status='APPROVED', approved_text=?, updated_at=? WHERE id=?", (final_text, utc_now(), comment_id))
                audit(connection, "usr-teacher-khtn", "COMMENT_APPROVE", comment_id, "SUCCESS", {"semantic_validated": True, "edit": final_text != comment["rendered_text"]})
                connection.commit()
                result = get_comment(connection, comment_id)
            elif path == "/api/demo/seed-follow-up":
                # Adapter endpoint used by the demo to make the teacher-reviewed loop visible.
                result = {"ok": True}
            else:
                status, result = api_error("API route không tồn tại.", 404)
            self.send_json(result, status)
        except (KeyError, ValueError, json.JSONDecodeError) as exc:
            connection.rollback()
            self.send_json({"error": str(exc)}, 400)
        except Exception as exc:
            connection.rollback()
            self.send_json({"error": "Lỗi máy chủ demo: " + str(exc)}, 500)
        finally:
            connection.close()


def main() -> None:
    initialize()
    host = os.environ.get("KHTN_HOST", "127.0.0.1")
    port = int(os.environ.get("KHTN_PORT", "8000"))
    server = ThreadingHTTPServer((host, port), AppHandler)
    print(f"Trợ lý Minh chứng KHTN demo: http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping demo server")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
