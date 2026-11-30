from __future__ import annotations

import base64
import csv
import io
import json
import zipfile
from collections.abc import Callable

from openpyxl import load_workbook

from khtn.application.exports import (
    FEEDBACK_COLUMNS,
    answer_key_rows,
    collect_feedback,
    parse_feedback,
    render_feedback,
)
from khtn.domain.errors import DomainError


def _reject(callback, code, status):
    try:
        callback()
    except DomainError as error:
        assert error.code == code, (error.code, code)
        assert error.status == status, (error.status, status)
        return error
    raise AssertionError(f"expected DomainError {code}")


def _record(student_id, external_id, name, evaluation_id, revision, ticks, *, state="APPROVED",
            current=True, scale=100, answer_key=None):
    return {"student_id": student_id, "student_external_id": external_id, "student_name": name,
            "evaluation_id": evaluation_id, "revision": revision, "awarded_ticks": ticks,
            "tick_scale": scale, "state": state, "current": current, "question_id": f"q-{student_id}",
            "answer_key": answer_key or f"key-{student_id}", "target": f"target-{student_id}",
            "benchmark_exemplars": [f"exemplar-{student_id}"]}


def _records():
    return [
        _record("s1", "E02", "=SUM(A1:A2)", "eval-s1-r2", 2, 75),
        _record("s1", "E02", "=SUM(A1:A2)", "eval-s1-r1", 1, 50, current=False),
        _record("s3", "E01", "Bình", "eval-s3", 1, 40),
        _record("s4", "E04", "Chi", "eval-s4", 1, 10, state="DRAFT"),
        _record("s4", "E04", "Chi", "eval-s4-old", 0, 90, current=False),
    ]


def _expected():
    return [
        {"student_id": "s3", "student_external_id": "E01", "student_name": "Bình",
         "evaluation_id": "eval-s3", "revision": "1", "awarded_ticks": "40", "tick_scale": "100"},
        {"student_id": "s1", "student_external_id": "E02", "student_name": "=SUM(A1:A2)",
         "evaluation_id": "eval-s1-r2", "revision": "2", "awarded_ticks": "75", "tick_scale": "100"},
    ]


def _normalize(rows):
    return [{column: str(row[column]) for column in FEEDBACK_COLUMNS} for row in rows]


def _manifest():
    rows = collect_feedback(_records())
    return _normalize(rows)


def _csv():
    rows = collect_feedback(_records())
    raw = render_feedback(rows, "csv")
    parsed = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
    assert _normalize(parsed) == _expected() == _manifest()
    assert raw[:3] == b"\xef\xbb\xbf"
    _reject(lambda: render_feedback(rows, "txt"), "FEEDBACK_FORMAT", 422)


def _xlsx():
    rows = collect_feedback(_records())
    raw = render_feedback(rows, "xlsx")
    sheet = load_workbook(io.BytesIO(raw), read_only=True).active
    values = list(sheet.iter_rows(values_only=True))
    parsed = [dict(zip(values[0], row)) for row in values[1:]]
    assert list(values[0]) == list(FEEDBACK_COLUMNS)
    assert _normalize(parsed) == _expected() == _manifest()


def _bulk_feedback_pdf():
    rows = collect_feedback(_records())
    raw = render_feedback(rows, "pdf")
    assert raw.startswith(b"%PDF-")
    marker = raw.split(b"%KHtnFeedback ", 1)
    assert len(marker) == 2
    parsed = json.loads(base64.b64decode(marker[1].split(b"\n", 1)[0]).decode("utf-8"))
    assert _normalize(parsed) == _expected() == _manifest()
    assert b"key-s1" not in raw


def _docx():
    rows = collect_feedback(_records())
    raw = render_feedback(rows, "docx")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        manifest = json.loads(archive.read("khtn/feedback.json").decode("utf-8"))
        document = archive.read("word/document.xml").decode("utf-8")
    assert _normalize(manifest) == _expected() == _manifest()
    assert "eval-s1-r2" in document and "eval-s1-r1" not in document
    assert "key-s1" not in document


def _stale_export():
    rows = collect_feedback(_records())
    identities = {row["student_id"] for row in rows}
    assert identities == {"s1", "s3"}
    parsed_by_format = {fmt: _normalize(parse_feedback(render_feedback(rows, fmt), fmt))
                        for fmt in ("csv", "xlsx", "pdf", "docx")}
    assert set(parsed_by_format) == {"csv", "xlsx", "pdf", "docx"}
    for parsed in parsed_by_format.values():
        assert parsed == _expected()
    draft = [row for row in collect_feedback(_records()) if row["student_id"] == "s4"]
    assert draft == []
    control = collect_feedback(_records())
    assert len(control) == 2


def _key_separation():
    records = _records()
    feedback = collect_feedback(records)
    for row in feedback:
        assert set(row) == set(FEEDBACK_COLUMNS)
        assert "answer_key" not in row and "target" not in row and "benchmark_exemplars" not in row
    keys = answer_key_rows(records)
    assert [row["student_id"] for row in keys] == ["s1", "s3"]
    assert all(row["answer_key"].startswith("key-") for row in keys)
    assert "key-s1" not in json.dumps(feedback)
    for fmt in ("csv", "xlsx", "pdf", "docx"):
        assert b"key-s1" not in render_feedback(feedback, fmt), fmt


CASES: dict[str, Callable[[], None]] = {
    "csv": _csv,
    "xlsx": _xlsx,
    "bulk_feedback_pdf": _bulk_feedback_pdf,
    "docx": _docx,
    "stale_export": _stale_export,
    "key_separation": _key_separation,
}
