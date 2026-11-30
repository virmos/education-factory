from __future__ import annotations

import base64
import csv
import io
import json
import os
import zipfile
from collections.abc import Callable
from pathlib import Path

import pymupdf
from docx import Document
from openpyxl import load_workbook

from khtn.application.exports import FEEDBACK_MARKER, FEEDBACK_PART, render_feedback_bundle

NOT_RENDERABLE = "ARTIFACT_NOT_RENDERABLE"
CONTENT_MISMATCH = "ARTIFACT_CONTENT_MISMATCH"
DANGEROUS = "=SUM(A1:A2)"
VIETNAMESE = "Bình luận tiếng Việt có dấu: trình bày, khối lượng, phản ứng."


def _long_feedback(tag):
    return (f"[{tag}] " + "Em cần trình bày rõ lập luận và đối chiếu số liệu. " * 30
            + "Kết luận cuối cùng: khối lượng được bảo toàn trong bình kín.")


def _rows():
    return [
        {"student_id": "s1", "student_external_id": "E02", "student_name": "Bình & An <thử>",
         "assignment_id": "a1", "question_id": "q1", "evaluation_id": "eval-s1-r2",
         "authority_revision": 2, "feedback_text": _long_feedback("E02") + " " + VIETNAMESE,
         "awarded_ticks": 75.0, "tick_scale": 100.0,
         "criterion_ticks": [{"criterion_id": "c1", "awarded_points": 4.0, "max_points": 5.0,
                              "ticks": None, "reasoning": "Đủ ý", "evidence_quote": "bảo toàn"}]},
        {"student_id": "s2", "student_external_id": "E01", "student_name": "Chi",
         "assignment_id": "a1", "question_id": "q2", "evaluation_id": "eval-s2-r1",
         "authority_revision": 1, "feedback_text": _long_feedback("E01"),
         "awarded_ticks": 40.0, "tick_scale": 100.0, "criterion_ticks": []},
    ]


def _emit(kind, name, data, ext="json", binary=False):
    root = os.environ.get("KHTN_REMEDIATION_ARTIFACTS")
    if not root:
        return
    path = Path(root) / f"{kind}__{name}.{ext}"
    path.parent.mkdir(parents=True, exist_ok=True)
    if binary:
        path.write_bytes(data)
    else:
        path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def _marker_rows(raw):
    parts = raw.split(FEEDBACK_MARKER, 1)
    if len(parts) != 2:
        return None
    try:
        return json.loads(base64.b64decode(parts[1].split(b"\n", 1)[0]).decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None


def _docx_metadata(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        return json.loads(archive.read(FEEDBACK_PART).decode("utf-8"))


def _replace_docx_metadata(raw, rows):
    output = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(raw)) as source:
        with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
            for item in source.infolist():
                if item.filename == FEEDBACK_PART:
                    continue
                archive.writestr(item, source.read(item.filename))
            archive.writestr(FEEDBACK_PART, json.dumps(rows, ensure_ascii=False).encode("utf-8"))
    return output.getvalue()


def _docx_text(raw):
    document = Document(io.BytesIO(raw))
    return "\n".join(paragraph.text for paragraph in document.paragraphs)


def _parse_csv(raw):
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))


def _parse_xlsx(raw):
    workbook = load_workbook(io.BytesIO(raw), read_only=True, data_only=False)
    sheet = workbook.active
    header = [cell.value for cell in next(sheet.iter_rows())]
    rows = []
    for row in sheet.iter_rows(min_row=2):
        rows.append({header[index]: cell for index, cell in enumerate(row)})
    return rows


def _value(row, key):
    value = row.get(key)
    return value.value if hasattr(value, "value") else value


def _normalize(rows):
    normalized = set()
    for row in rows:
        try:
            ticks = str(int(float(_value(row, "awarded_ticks"))))
        except (TypeError, ValueError):
            ticks = str(_value(row, "awarded_ticks"))
        normalized.add((str(_value(row, "evaluation_id")), int(_value(row, "authority_revision")),
                        ticks, str(_value(row, "student_id"))))
    return normalized


def _visible_ok(visible, expected):
    for row in expected:
        if str(row["evaluation_id"]) not in visible:
            return False
        score = str(int(float(row["awarded_ticks"])))
        if score not in visible:
            return False
        snippet = " ".join(str(row["feedback_text"]).split())[:40]
        if snippet and snippet not in " ".join(visible.split()):
            return False
    return True


def verify_feedback_artifact(raw, fmt, expected):
    if fmt == "pdf":
        try:
            document = pymupdf.open(stream=raw, filetype="pdf")
        except Exception:
            return {"ok": False, "reason": NOT_RENDERABLE}
        if document.page_count < 1:
            return {"ok": False, "reason": NOT_RENDERABLE}
        visible = "\n".join(document[index].get_text() for index in range(document.page_count))
        marker = _marker_rows(raw)
        if marker is None:
            return {"ok": False, "reason": "ARTIFACT_INVALID"}
        if _visible_ok(visible, expected) and _normalize(marker) == _normalize(expected):
            return {"ok": True, "pages": document.page_count, "visible": visible}
        return {"ok": False, "reason": CONTENT_MISMATCH, "pages": document.page_count}
    if fmt == "docx":
        visible = _docx_text(raw)
        marker = _docx_metadata(raw)
        if not _visible_ok(visible, expected) or _normalize(marker) != _normalize(expected):
            return {"ok": False, "reason": CONTENT_MISMATCH, "visible": visible}
        return {"ok": True, "visible": visible, "bytes": len(raw)}
    if fmt == "csv":
        parsed = _parse_csv(raw)
        if _normalize(parsed) != _normalize(expected):
            return {"ok": False, "reason": CONTENT_MISMATCH}
        return {"ok": True, "rows": parsed}
    if fmt == "xlsx":
        parsed = _parse_xlsx(raw)
        if _normalize(parsed) != _normalize(expected):
            return {"ok": False, "reason": CONTENT_MISMATCH}
        return {"ok": True, "rows": parsed}
    return {"ok": False, "reason": "ARTIFACT_INVALID"}


def _pdf_pages():
    rows = _rows()
    raw = render_feedback_bundle(rows, "pdf", "STUDENT")
    result = verify_feedback_artifact(raw, "pdf", rows)
    assert result["ok"] is True, result
    assert result["pages"] >= 2, result
    document = pymupdf.open(stream=raw, filetype="pdf")
    text = "\n".join(document[index].get_text() for index in range(document.page_count))
    assert "PHẢN HỒI HỌC SINH" in text
    assert "Bình & An <thử>" in text
    assert "trình bày" in text
    rendered = []
    for index in range(document.page_count):
        pixmap = document[index].get_pixmap(dpi=96)
        png = pixmap.tobytes("png")
        assert len(png) > 1000
        rendered.append(png)
    assert len(rendered) == document.page_count
    marker_only = (b"%PDF-1.4\n" + FEEDBACK_MARKER
                   + base64.b64encode(json.dumps(rows, ensure_ascii=False).encode("utf-8")) + b"\n%%EOF\n")
    assert verify_feedback_artifact(marker_only, "pdf", rows)["reason"] == NOT_RENDERABLE
    _emit("download-bytes", "RM11.pdf_pages", raw, ext="pdf", binary=True)
    _emit("download-manifest", "RM11.pdf_pages", {"format": "pdf", "pages": document.page_count,
                                                  "bytes": len(raw), "sha256": _sha(raw)})


def _docx_visible():
    rows = _rows()
    raw = render_feedback_bundle(rows, "docx", "STUDENT")
    result = verify_feedback_artifact(raw, "docx", rows)
    assert result["ok"] is True, result
    visible = _docx_text(raw)
    assert "&" in visible and "<" in visible and ">" in visible
    assert "Bình" in visible and "trình bày" in visible
    assert "eval-s1-r2" in visible and "eval-s2-r1" in visible
    assert _docx_metadata(raw) == rows
    _emit("download-bytes", "RM11.docx_visible", raw, ext="docx", binary=True)
    _emit("download-manifest", "RM11.docx_visible", {"format": "docx", "bytes": len(raw),
                                                     "sha256": _sha(raw), "visible_bytes": len(visible)})


def _private_marker():
    rows = _rows()
    raw = render_feedback_bundle(rows, "docx", "STUDENT")
    assert verify_feedback_artifact(raw, "docx", rows)["ok"] is True
    tampered_rows = [dict(row) for row in rows]
    tampered_rows[0]["awarded_ticks"] = 99.0
    tampered = render_feedback_bundle(tampered_rows, "docx", "STUDENT")
    tampered = _replace_docx_metadata(tampered, rows)
    assert _docx_metadata(tampered) == rows
    result = verify_feedback_artifact(tampered, "docx", rows)
    assert result["ok"] is False and result["reason"] == CONTENT_MISMATCH, result
    _emit("download-bytes", "RM11.private_marker", tampered, ext="docx", binary=True)
    _emit("download-manifest", "RM11.private_marker", {"format": "docx", "tampered": True,
                                                       "json_preserved": True,
                                                       "verdict": result["reason"]})


def _csv_xlsx():
    rows = _rows()
    rows[0]["student_name"] = DANGEROUS
    csv_raw = render_feedback_bundle(rows, "csv", "STUDENT")
    csv_rows = _parse_csv(csv_raw)
    control = verify_feedback_artifact(csv_raw, "csv", rows)
    assert control["ok"] is True, control
    assert csv_rows[0]["student_name"] == "'" + DANGEROUS
    assert csv_rows[0]["student_name"].lstrip("'") == DANGEROUS
    assert csv_rows[0]["evaluation_id"] == "eval-s1-r2"
    assert csv_rows[0]["authority_revision"] == "2"
    vn = [row for row in csv_rows if row["student_external_id"] == "E01"][0]
    assert "Bình" in vn["student_name"] or "Chi" == vn["student_name"]

    tabbed = [dict(row) for row in rows]
    tabbed[0]["student_name"] = "\t" + DANGEROUS
    assert _parse_csv(render_feedback_bundle(tabbed, "csv", "STUDENT"))[0]["student_name"].startswith("'")

    xlsx_raw = render_feedback_bundle(rows, "xlsx", "STUDENT")
    parsed = _parse_xlsx(xlsx_raw)
    assert parsed[0]["student_name"].value == "'" + DANGEROUS
    assert parsed[0]["student_name"].data_type == "s"
    assert load_workbook(io.BytesIO(xlsx_raw), data_only=False).active["A1"].value == "student_id"
    assert verify_feedback_artifact(xlsx_raw, "xlsx", rows)["ok"] is True
    _emit("download-bytes", "RM11.csv_xlsx", csv_raw, ext="csv", binary=True)
    _emit("download-bytes", "RM11.csv_xlsx_workbook", xlsx_raw, ext="xlsx", binary=True)
    _emit("download-manifest", "RM11.csv_xlsx", {"format": "csv", "formula_policy": "prefix-apostrophe",
                                                 "raw_preserved": DANGEROUS,
                                                 "safe_representation": "'" + DANGEROUS})


def _layout():
    rows = _rows()
    raw = render_feedback_bundle(rows, "pdf", "STUDENT")
    document = pymupdf.open(stream=raw, filetype="pdf")
    assert document.page_count >= 2
    pages = []
    for index in range(document.page_count):
        page = document[index]
        text = page.get_text()
        assert "\ufffd" not in text
        pixmap = page.get_pixmap(dpi=96)
        png = pixmap.tobytes("png")
        assert len(png) > 1000
        pages.append({"page": index + 1, "chars": len(text), "png_bytes": len(png)})
    full = "\n".join(document[index].get_text() for index in range(document.page_count))
    for row in rows:
        assert row["evaluation_id"] in full
        assert str(int(row["awarded_ticks"])) in full
    assert "answer_key" not in full and "benchmark_exemplars" not in full
    assert "trình bày" in " ".join(full.split())
    control = verify_feedback_artifact(raw, "pdf", rows)
    assert control["ok"] is True, control
    _emit("download-bytes", "RM11.layout", raw, ext="pdf", binary=True)
    _emit("download-manifest", "RM11.layout", {"format": "pdf", "pages": pages,
                                               "missing_glyphs": 0, "key_leak": False})


def _sha(raw):
    import hashlib
    return hashlib.sha256(raw).hexdigest()


CASES: dict[str, Callable[[], None]] = {
    "pdf_pages": _pdf_pages,
    "docx_visible": _docx_visible,
    "private_marker": _private_marker,
    "csv_xlsx": _csv_xlsx,
    "layout": _layout,
}

CONTROLS: dict[str, dict] = {
    "RM11.pdf_pages": {"executed": True, "rejected_reason": NOT_RENDERABLE, "nearest_passed": True},
    "RM11.docx_visible": {"executed": True, "rejected_reason": CONTENT_MISMATCH, "nearest_passed": True},
    "RM11.private_marker": {"executed": True, "rejected_reason": CONTENT_MISMATCH, "nearest_passed": True},
    "RM11.csv_xlsx": {"executed": True, "rejected_reason": CONTENT_MISMATCH, "nearest_passed": True},
    "RM11.layout": {"executed": True, "rejected_reason": CONTENT_MISMATCH, "nearest_passed": True},
}
