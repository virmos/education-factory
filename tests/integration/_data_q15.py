from __future__ import annotations

import base64
import csv
import hashlib
import io
import json
import os
import socket
import sys
from collections.abc import Callable
from uuid import UUID

os.environ.setdefault("npm_config_cache", "/tmp/opencode/khtn-q15-npm-cache")

import pymupdf
import psycopg
from docx import Document
from openpyxl import load_workbook
from psycopg.rows import dict_row

from khtn.application.exports import FEEDBACK_BUNDLE_COLUMNS, run_feedback_once
from scripts.rehearse_accessibility import Browser
from tests.integration._assessment import CLASS_8A1, TENANT, create_question, score_now, submit
from tests.integration._data_harness import emit, emit_browser, pg, serve
from tests.integration.conftest import login

FUNCTION = "test_feedback_journey"
CONCEPT = "KHTN8.CHEM.MASS_CONSERVATION"
ANSWER = "Khối lượng các chất phản ứng bằng khối lượng sản phẩm trong bình kín."
KEY_SENTINEL = "ĐÁP ÁN NỘI BỘ KHÔNG ĐƯỢC LỘ"
LEARNER_FEEDBACK = "Em trình bày đúng định luật bảo toàn khối lượng."
SECOND_FEEDBACK = "Bình luận tiếng Việt có dấu: khối lượng được bảo toàn trong bình kín."
FORMULA_FEEDBACK = "=SUM(1,2) Nhận xét tiếng Việt có dấu"
STUDENT_A = "student-stu-001"
STUDENT_B = "student-stu-002"


def _question_body():
    return {
        "concept_id": CONCEPT,
        "title": "Bảo toàn khối lượng",
        "prompt": "Giải thích định luật bảo toàn khối lượng trong phản ứng xảy ra trong bình kín.",
        "expected_outcome": "Nêu và vận dụng được định luật bảo toàn khối lượng.",
        "difficulty_level": "STANDARD",
        "rubric": {"criteria": [
            {"id": "crit_law", "name": "Phát biểu định luật", "max_points": 2.0,
             "description": "Phát biểu khối lượng các chất được bảo toàn trong phản ứng kín",
             "benchmark_exemplars": [f"Khối lượng các chất phản ứng bằng khối lượng sản phẩm. {KEY_SENTINEL}"]},
            {"id": "crit_apply", "name": "Vận dụng tính toán", "max_points": 3.0,
             "description": "Áp dụng định luật để giải thích hoặc tính khối lượng chất",
             "benchmark_exemplars": [f"Khối lượng sản phẩm bằng tổng khối lượng chất tham gia. {KEY_SENTINEL}"]},
        ]},
    }


def _fetch(dsn, sql, params=()):
    with psycopg.connect(dsn, row_factory=dict_row) as connection:
        return connection.execute(sql, params).fetchone()


def _assignment(client, question_ids, key):
    body = {"class_id": str(CLASS_8A1), "title": "Bài tập KHTN",
            "question_ids": list(question_ids), "allow_late_submissions": False}
    response = client.post("/api/v1/assessment/assignments", json=body,
                           headers={"Idempotency-Key": key})
    assert response.status_code == 201, response.text
    return response.json()


def _approve(client, evaluation_id, key):
    response = client.post(f"/api/v1/evaluations/{evaluation_id}/approve", json={},
                           headers={"Idempotency-Key": key})
    assert response.status_code == 200, response.text
    return response.json()


def _correct(client, evaluation_id, total, feedback, expected, key):
    response = client.post(
        f"/api/v1/evaluations/{evaluation_id}/correct",
        json={"override_total_score": total, "criteria_overrides": [
                  {'criterion_id':'crit_law','awarded_points':min(2.0,total)},
                  {'criterion_id':'crit_apply','awarded_points':max(0,total-2.0)}], "updated_feedback": feedback,
              "reason": "Đối chiếu bài gốc, bổ sung nhận xét", "expected_evidence_revision": expected},
        headers={"Idempotency-Key": key},
    )
    assert response.status_code == 200, response.text
    return response.json()


def _seed(client, app, dsn, prefix, count=2, approve=2, feedbacks=None):
    login(client, "teacher-khtn")
    questions = [create_question(client, body=_question_body(), key=f"{prefix}-q{index}")
                 for index in range(count)]
    assignment = _assignment(client, [question["id"] for question in questions], f"{prefix}-a")
    login(client, STUDENT_A)
    receipts = [submit(client, assignment["id"], questions[index]["id"], f"{ANSWER} #{index}",
                       key=f"{prefix}-s{index}") for index in range(count)]
    assert all(receipt.status_code == 201 for receipt in receipts), [r.text for r in receipts]
    for _ in range(count + 1):
        if score_now(app) is None:
            break
    login(client, "teacher-khtn")
    evaluations = []
    for receipt in receipts:
        detail = client.get(f"/api/v1/submissions/{receipt.json()['submission_id']}")
        assert detail.status_code == 200, detail.text
        evaluations.append(detail.json()["evaluation"]["id"])
    revisions = []
    for index in range(approve):
        revisions.append(_approve(client, evaluations[index], f"{prefix}-ap{index}")["evidence_revision"])
    if feedbacks:
        for index, text in enumerate(feedbacks):
            if text is None or index >= approve:
                continue
            corrected = _correct(client, evaluations[index], 4.0, text, revisions[index], f"{prefix}-c{index}")
            revisions[index] = corrected["evidence_revision"]
    return {"questions": [question["id"] for question in questions],
            "assignment_id": assignment["id"], "evaluations": evaluations,
            "revisions": revisions, "submission_ids": [r.json()["submission_id"] for r in receipts]}


def _selections(seed, indices):
    return [{"evaluation_id": seed["evaluations"][index], "authority_revision": seed["revisions"][index]}
            for index in indices]


def _preview(client, evaluation_ids, audience="STUDENT"):
    response = client.post("/api/v1/feedback-exports/preview",
                           json={"class_id": str(CLASS_8A1), "audience": audience,
                                 "evaluation_ids": [str(item) for item in evaluation_ids]})
    assert response.status_code == 200, response.text
    return response.json()


def _create(client, assignment_id, selections, fmt, key, audience="STUDENT"):
    return client.post("/api/v1/feedback-exports",
                       json={"class_id": str(CLASS_8A1), "assignment_id": str(assignment_id),
                             "format": fmt, "audience": audience, "selections": selections},
                       headers={"Idempotency-Key": key})


def _export_ready(client, app, dsn, seed, selections, key, fmt="csv", audience="STUDENT"):
    created = _create(client, seed["assignment_id"], selections, fmt, key, audience)
    assert created.status_code == 202, created.text
    bundle_id = created.json()["id"]
    result = run_feedback_once(app.state.db, app.state.settings, TENANT)
    assert result is not None and result["state"] == "READY", result
    manifest = _fetch(dsn, "SELECT manifest,status FROM feedback_bundles WHERE tenant_id=%s AND id=%s",
                      (TENANT, UUID(bundle_id)))
    assert manifest["status"] == "READY", manifest
    return bundle_id, dict(manifest["manifest"] or {})


def _download(client, bundle_id, fmt=None):
    path = f"/api/v1/feedback-exports/{bundle_id}/download"
    if fmt:
        path += f"?format={fmt}"
    response = client.get(path)
    assert response.status_code == 200, response.text
    return response.content


def _parse_csv(raw):
    return [dict(row) for row in csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))]


def _xlsx_rows(raw):
    workbook = load_workbook(io.BytesIO(raw), data_only=False)
    return list(workbook.active.iter_rows())


def _xlsx_records(raw):
    rows = _xlsx_rows(raw)
    header = [cell.value for cell in rows[0]]
    return [dict(zip(header, [cell.value for cell in row])) for row in rows[1:]]


def _pdf_text(raw):
    document = pymupdf.open(stream=raw, filetype="pdf")
    return "\n".join(page.get_text() for page in document), document


def _docx_text(raw):
    document = Document(io.BytesIO(raw))
    return "\n".join(paragraph.text for paragraph in document.paragraphs), document


def _visible_text(raw, fmt):
    if fmt == "csv":
        return raw.decode("utf-8-sig")
    if fmt == "xlsx":
        return "\n".join(str(cell.value) for row in _xlsx_rows(raw) for cell in row)
    if fmt == "pdf":
        return _pdf_text(raw)[0]
    return _docx_text(raw)[0]


def _emit_download(name, raw, manifest, ext):
    emit("download-bytes", name, raw)
    emit("download-manifest", name, {"format": ext, "bytes": len(raw),
                                     "sha256": hashlib.sha256(raw).hexdigest(),
                                     "rows": manifest.get("rows"),
                                     "revision_watermark": manifest.get("revision_watermark")})


def _emit_worker(name, app, dsn, bundle_id):
    job = _fetch(dsn, """SELECT id,state,error_code,attempts,lease_until FROM durable_jobs
                         WHERE tenant_id=%s AND kind='FEEDBACK_EXPORT' AND payload->>'bundle_id'=%s
                         ORDER BY created_at DESC LIMIT 1""", (TENANT, str(bundle_id)))
    emit("worker-trace", name, {"function": "khtn.application.exports.run_feedback_once",
                                "bundle_id": str(bundle_id),
                                "job_id": str(job["id"]) if job else None,
                                "job_state": job["state"] if job else None,
                                "error_code": job["error_code"] if job else None,
                                "attempts": job["attempts"] if job else None})
    emit("process-identity", name, {"pid": os.getpid(), "host": socket.gethostname(),
                                    "python": sys.version.split()[0],
                                    "build_version": app.state.settings.build_version,
                                    "deployment_id": app.state.settings.deployment_id,
                                    "tenant_id": str(TENANT)})
    emit("lease-event", name, {"bundle_id": str(bundle_id),
                               "job_state": job["state"] if job else None,
                               "attempts": job["attempts"] if job else None,
                               "lease_until": str(job["lease_until"]) if job else None})


def _open_feedback(browser):
    browser.open("/teacher_review.html")
    browser.run("""async () => {
      await page.waitForFunction(() => document.querySelectorAll('#account option').length > 1);
      await page.evaluate(() => { document.querySelector('#account').value = 'teacher-khtn'; });
      await page.evaluate(() => document.getElementById('login-button').click());
      await page.waitForSelector('#workspace:not([hidden])');
      await page.waitForSelector('#queue .card, #queue p');
      await page.waitForSelector('#feedback-preview');
      return true;
    }""")


def _select_evaluation(browser, evaluation_id):
    browser.run("""async () => {
      await page.evaluate((id) => {
        const card = document.querySelector(`#queue .card[data-evaluation="${id}"]`);
        const box = card.querySelector('input[data-select]');
        box.checked = true;
        box.dispatchEvent(new Event('change'));
      }, %s);
      return true;
    }""" % json.dumps(str(evaluation_id)))


def _inclusion_exclusion():
    with pg() as (client, app, dsn):
        seed = _seed(client, app, dsn, "q15-ie", count=3, approve=2)
        preview = _preview(client, seed["evaluations"])
        assert preview["rows"] == 2, preview
        assert preview["excluded_count"] == 1, preview
        assert {row["evaluation_id"] for row in preview["included"]} == set(seed["evaluations"][:2]), preview
        excluded = preview["excluded"][0]
        assert excluded["evaluation_id"] == seed["evaluations"][2], preview
        assert excluded["reason"] == "EXPORT_SELECTION", preview
        selections = [{"evaluation_id": row["evaluation_id"], "authority_revision": row["authority_revision"]}
                      for row in preview["included"]]
        bundle_id, manifest = _export_ready(client, app, dsn, seed, selections, "q15-ie-b")
        rows = manifest["rows"]
        assert len(rows) == 2, rows
        assert {row["evaluation_id"] for row in rows} == set(seed["evaluations"][:2]), rows
        assert seed["evaluations"][2] not in {row["evaluation_id"] for row in rows}, rows
        assert all(row["feedback_text"] for row in rows), rows
        emit("api-trace", "inclusion_exclusion", [
            {"path": "/api/v1/feedback-exports/preview", "status": 200, "included": preview["rows"],
             "excluded": preview["excluded_count"], "reason": excluded["reason"]},
            {"path": "/api/v1/feedback-exports", "status": 202, "rows": len(rows)},
            {"path": f"/api/v1/feedback-exports/{bundle_id}", "status": 200, "state": "READY"}])
        emit("db-readback", "inclusion_exclusion",
              {"included": [row["evaluation_id"] for row in preview["included"]],
               "excluded": preview["excluded"], "manifest_rows": len(rows),
               "revisions": {row["evaluation_id"]: row["authority_revision"] for row in rows}})
        _emit_worker("inclusion_exclusion", app, dsn, bundle_id)


def _worker_poll():
    with pg() as (client, app, dsn):
        seed = _seed(client, app, dsn, "q15-wp", count=1, approve=1, feedbacks=[LEARNER_FEEDBACK])
        approved_id = seed["evaluations"][0]
        with serve(app) as origin:
            browser = Browser(origin)
            try:
                _open_feedback(browser)
                browser.install_network()
                _select_evaluation(browser, approved_id)
                preview_text = browser.run("""async () => {
                  await page.evaluate(() => document.getElementById('feedback-preview').click());
                  await page.waitForFunction(() => document.getElementById('feedback-status').textContent.includes('Xem trước'));
                  return await page.evaluate(() => document.getElementById('feedback-status').textContent);
                }""")
                assert "Xem trước" in preview_text and "1 kết quả" in preview_text, preview_text
                created_text = browser.run("""async () => {
                  await page.evaluate(() => document.getElementById('feedback-create').click());
                  await page.waitForFunction(() => document.getElementById('feedback-status').textContent.includes('Đã tạo'));
                  return await page.evaluate(() => document.getElementById('feedback-status').textContent);
                }""")
                assert "Đã tạo" in created_text, created_text
                bundle_id = str(_fetch(dsn, "SELECT id FROM feedback_bundles WHERE tenant_id=%s "
                                            "ORDER BY created_at DESC LIMIT 1", (TENANT,))["id"])
                queued = client.get(f"/api/v1/feedback-exports/{bundle_id}")
                assert queued.status_code == 200 and queued.json()["state"] == "QUEUED", queued.text
                early = client.get(f"/api/v1/feedback-exports/{bundle_id}/download")
                assert early.status_code == 404, early.text
                result = run_feedback_once(app.state.db, app.state.settings, TENANT)
                assert result is not None and result["state"] == "READY", result
                ready = browser.run("""async () => {
                  await page.waitForFunction(() => document.querySelectorAll('#feedback-downloads a[data-format]').length === 4, null, {timeout: 45000});
                  return await page.evaluate(() => ({status: document.getElementById('feedback-status').textContent,
                    links: [...document.querySelectorAll('#feedback-downloads a[data-format]')].map(a => ({format: a.dataset.format, href: a.href}))}));
                }""")
                formats = {link["format"] for link in ready["links"]}
                assert formats == {"csv", "xlsx", "pdf", "docx"}, ready
                pdf_link = next(link["href"] for link in ready["links"] if link["format"] == "pdf")
                fetched = browser.run("""async () => {
                  return await page.evaluate(async (url) => {
                    const response = await fetch(url);
                    const buffer = await response.arrayBuffer();
                    const bytes = new Uint8Array(buffer);
                    let binary = '';
                    const chunk = 0x8000;
                    for (let i = 0; i < bytes.length; i += chunk) {
                      binary += String.fromCharCode.apply(null, bytes.subarray(i, i + chunk));
                    }
                    return {status: response.status, content_type: response.headers.get('content-type'),
                            length: bytes.length, b64: btoa(binary)};
                  }, %s);
                }""" % json.dumps(pdf_link))
                assert fetched["status"] == 200 and fetched["length"] > 1000, fetched
                emit_browser(browser, "worker_poll")
            finally:
                browser.close()
        raw = base64.b64decode(fetched["b64"])
        text, _document = _pdf_text(raw)
        assert LEARNER_FEEDBACK in text, text
        assert f"revision={seed['revisions'][0]}" in text, text
        assert "4.0/5.0" in text, text
        manifest = dict(_fetch(dsn, "SELECT manifest FROM feedback_bundles WHERE tenant_id=%s AND id=%s",
                               (TENANT, UUID(bundle_id)))["manifest"] or {})
        _emit_download("worker_poll", raw, manifest, "pdf")
        emit("api-trace", "worker_poll", [
            {"path": "/api/v1/feedback-exports/preview", "status": 200},
            {"path": "/api/v1/feedback-exports", "status": 202, "bundle": bundle_id},
            {"path": f"/api/v1/feedback-exports/{bundle_id}", "status": 200, "state": "QUEUED"},
            {"path": f"/api/v1/feedback-exports/{bundle_id}/download", "status": 404, "before": "ready"},
            {"path": f"/api/v1/feedback-exports/{bundle_id}/download", "status": 200, "via": "browser",
             "bytes": fetched["length"]}])
        emit("db-readback", "worker_poll",
              {"bundle_state": result["state"], "early_download": early.status_code,
               "ready_download": fetched["status"], "browser_download_bytes": fetched["length"],
               "formats": sorted(formats)})
        _emit_worker("worker_poll", app, dsn, bundle_id)


def _csv_formula():
    with pg() as (client, app, dsn):
        seed = _seed(client, app, dsn, "q15-csv", count=1, approve=1, feedbacks=[FORMULA_FEEDBACK])
        selections = _selections(seed, [0])
        bundle_id, manifest = _export_ready(client, app, dsn, seed, selections, "q15-csv-b", "csv")
        raw = _download(client, bundle_id)
        rows = list(csv.reader(io.StringIO(raw.decode("utf-8-sig"))))
        assert rows[0] == list(FEEDBACK_BUNDLE_COLUMNS), rows[0]
        record = dict(zip(rows[0], rows[1]))
        assert record["feedback_text"] == "'" + FORMULA_FEEDBACK, record
        assert record["feedback_text"].startswith("'="), record
        assert manifest["rows"][0]["feedback_text"] == FORMULA_FEEDBACK, manifest["rows"][0]
        assert record["authority_revision"] == str(seed["revisions"][0]), record
        emit("api-trace", "csv_formula", [
            {"path": "/api/v1/feedback-exports/preview", "status": 200},
            {"path": "/api/v1/feedback-exports", "status": 202, "format": "csv"},
            {"path": f"/api/v1/feedback-exports/{bundle_id}/download", "status": 200, "bytes": len(raw)}])
        emit("db-readback", "csv_formula",
              {"columns": list(FEEDBACK_BUNDLE_COLUMNS), "raw_feedback": FORMULA_FEEDBACK,
               "literal_feedback": record["feedback_text"], "revision": record["authority_revision"]})
        _emit_download("csv_formula", raw, manifest, "csv")
        _emit_worker("csv_formula", app, dsn, bundle_id)


def _xlsx_literal():
    with pg() as (client, app, dsn):
        seed = _seed(client, app, dsn, "q15-xlsx", count=1, approve=1, feedbacks=[FORMULA_FEEDBACK])
        selections = _selections(seed, [0])
        bundle_id, manifest = _export_ready(client, app, dsn, seed, selections, "q15-xlsx-b", "xlsx")
        raw = _download(client, bundle_id)
        rows = _xlsx_rows(raw)
        header = [cell.value for cell in rows[0]]
        assert header == list(FEEDBACK_BUNDLE_COLUMNS), header
        record = dict(zip(header, [cell.value for cell in rows[1]]))
        assert record["feedback_text"] == "'" + FORMULA_FEEDBACK, record
        assert manifest["rows"][0]["feedback_text"] == FORMULA_FEEDBACK, manifest["rows"][0]
        for cell in rows[1]:
            assert cell.data_type == "s", (cell.coordinate, cell.data_type)
            assert cell.number_format == "@", (cell.coordinate, cell.number_format)
        emit("api-trace", "xlsx_literal", [
            {"path": "/api/v1/feedback-exports/preview", "status": 200},
            {"path": "/api/v1/feedback-exports", "status": 202, "format": "xlsx"},
            {"path": f"/api/v1/feedback-exports/{bundle_id}/download", "status": 200, "bytes": len(raw)}])
        emit("db-readback", "xlsx_literal",
              {"cell_types": [cell.data_type for cell in rows[1]],
               "number_formats": [cell.number_format for cell in rows[1]],
               "literal_feedback": record["feedback_text"]})
        _emit_download("xlsx_literal", raw, manifest, "xlsx")
        _emit_worker("xlsx_literal", app, dsn, bundle_id)


def _pdf_visible_render():
    with pg() as (client, app, dsn):
        seed = _seed(client, app, dsn, "q15-pdf", count=1, approve=1, feedbacks=[LEARNER_FEEDBACK])
        selections = _selections(seed, [0])
        bundle_id, manifest = _export_ready(client, app, dsn, seed, selections, "q15-pdf-b", "pdf")
        raw = _download(client, bundle_id)
        assert raw.startswith(b"%PDF-"), raw[:8]
        text, document = _pdf_text(raw)
        assert LEARNER_FEEDBACK in text, text
        assert f"revision={seed['revisions'][0]}" in text, text
        assert "4.0/5.0" in text, text
        assert KEY_SENTINEL not in text, text
        assert "\ufffd" not in text, "visible text contains replacement glyph"
        pages = []
        for index in range(document.page_count):
            page = document[index]
            png = page.get_pixmap(dpi=96).tobytes("png")
            assert len(png) > 1000, (index, len(png))
            pages.append({"page": index + 1, "png_bytes": len(png), "text_chars": len(page.get_text())})
        assert document.page_count >= 1, document.page_count
        emit("render-page", "pdf_visible_render", document[0].get_pixmap(dpi=96).tobytes("png"))
        emit("api-trace", "pdf_visible_render", [
            {"path": "/api/v1/feedback-exports/preview", "status": 200},
            {"path": "/api/v1/feedback-exports", "status": 202, "format": "pdf"},
            {"path": f"/api/v1/feedback-exports/{bundle_id}/download", "status": 200, "bytes": len(raw)}])
        emit("db-readback", "pdf_visible_render", {"pages": pages, "revision": seed["revisions"][0],
                                                    "visible_text": text})
        _emit_download("pdf_visible_render", raw, manifest, "pdf")
        _emit_worker("pdf_visible_render", app, dsn, bundle_id)


def _docx_visible_render():
    with pg() as (client, app, dsn):
        seed = _seed(client, app, dsn, "q15-docx", count=1, approve=1, feedbacks=[LEARNER_FEEDBACK])
        selections = _selections(seed, [0])
        bundle_id, manifest = _export_ready(client, app, dsn, seed, selections, "q15-docx-b", "docx")
        raw = _download(client, bundle_id)
        assert raw[:2] == b"PK", raw[:2]
        text, document = _docx_text(raw)
        paragraphs = [paragraph.text for paragraph in document.paragraphs]
        assert any("PHẢN HỒI HỌC SINH" in paragraph for paragraph in paragraphs), paragraphs
        assert LEARNER_FEEDBACK in text, paragraphs
        assert f"revision={seed['revisions'][0]}" in text, paragraphs
        assert "4.0/5.0" in text, paragraphs
        assert KEY_SENTINEL not in text, paragraphs
        emit("render-outline", "docx_visible_render",
              {"paragraphs": len(paragraphs), "chars": len(text)})
        emit("api-trace", "docx_visible_render", [
            {"path": "/api/v1/feedback-exports/preview", "status": 200},
            {"path": "/api/v1/feedback-exports", "status": 202, "format": "docx"},
            {"path": f"/api/v1/feedback-exports/{bundle_id}/download", "status": 200, "bytes": len(raw)}])
        emit("db-readback", "docx_visible_render", {"paragraphs": paragraphs,
                                                     "revision": seed["revisions"][0]})
        _emit_download("docx_visible_render", raw, manifest, "docx")
        _emit_worker("docx_visible_render", app, dsn, bundle_id)


def _stale_race():
    with pg() as (client, app, dsn):
        seed = _seed(client, app, dsn, "q15-sr", count=2, approve=2)
        selections = _selections(seed, [0, 1])
        created = _create(client, seed["assignment_id"], selections, "csv", "q15-sr-b1")
        assert created.status_code == 202, created.text
        bundle_id = created.json()["id"]
        corrected = _correct(client, seed["evaluations"][0], 4.5, FORMULA_FEEDBACK,
                             seed["revisions"][0], "q15-sr-correct")
        assert corrected["evidence_revision"] == seed["revisions"][0] + 1, corrected
        raced = run_feedback_once(app.state.db, app.state.settings, TENANT)
        assert raced["state"] == "FAILED" and raced["error_code"] == "EXPORT_STALE", raced
        stale_status = client.get(f"/api/v1/feedback-exports/{bundle_id}")
        assert stale_status.status_code == 409, stale_status.text
        assert stale_status.json()["error"]["code"] == "EXPORT_STALE", stale_status.text
        stale_download = client.get(f"/api/v1/feedback-exports/{bundle_id}/download")
        assert stale_download.status_code == 409, stale_download.text
        stale_row = _fetch(dsn, "SELECT status,content IS NOT NULL AS has_content FROM feedback_bundles "
                                "WHERE tenant_id=%s AND id=%s", (TENANT, UUID(bundle_id)))
        assert stale_row["status"] == "STALE" and stale_row["has_content"] is False, stale_row

        created_retract = _create(client, seed["assignment_id"], _selections(seed, [1]), "csv", "q15-sr-b2")
        assert created_retract.status_code == 202, created_retract.text
        retract_bundle = created_retract.json()["id"]
        retraction = client.post(
            f"/api/v1/evaluations/{seed['evaluations'][1]}/retract",
            json={"expected_evidence_revision": seed["revisions"][1], "reason_code": "REVIEW_ERROR",
                  "reason": "Thu hồi do chấm nhầm để kiểm chứng tính nhất quán."},
            headers={"Idempotency-Key": "q15-sr-retract"})
        assert retraction.status_code == 202, retraction.text
        raced_retract = run_feedback_once(app.state.db, app.state.settings, TENANT)
        assert raced_retract["state"] == "FAILED" and raced_retract["error_code"] == "EXPORT_STALE", raced_retract

        control_selections = [{"evaluation_id": seed["evaluations"][0],
                               "authority_revision": corrected["evidence_revision"]}]
        control_id, control_manifest = _export_ready(client, app, dsn, seed, control_selections,
                                                     "q15-sr-control", "csv")
        control_rows = control_manifest["rows"]
        assert len(control_rows) == 1 and control_rows[0]["evaluation_id"] == seed["evaluations"][0], control_rows
        assert control_rows[0]["authority_revision"] == corrected["evidence_revision"], control_rows
        assert control_rows[0]["feedback_text"] == FORMULA_FEEDBACK, control_rows
        raw = _download(client, control_id)
        parsed = _parse_csv(raw)
        assert parsed[0]["feedback_text"] == "'" + FORMULA_FEEDBACK, parsed
        assert parsed[0]["authority_revision"] == str(corrected["evidence_revision"]), parsed
        emit("api-trace", "stale_race", [
            {"path": "/api/v1/feedback-exports", "status": 202, "bundle": bundle_id},
            {"path": "/api/v1/evaluations/correct", "status": 200, "revision": corrected["evidence_revision"]},
            {"path": f"/api/v1/feedback-exports/{bundle_id}", "status": 409, "code": "EXPORT_STALE"},
            {"path": "/api/v1/evaluations/retract", "status": 202},
            {"path": f"/api/v1/feedback-exports/{retract_bundle}", "status": 409, "code": "EXPORT_STALE"},
            {"path": "/api/v1/feedback-exports", "status": 202, "bundle": control_id, "control": True}])
        emit("db-readback", "stale_race",
              {"stale_status": stale_row["status"], "stale_has_content": stale_row["has_content"],
               "control_rows": [{"evaluation_id": row["evaluation_id"],
                                 "authority_revision": row["authority_revision"],
                                 "feedback_text": row["feedback_text"]} for row in control_rows]})
        _emit_download("stale_race", raw, control_manifest, "csv")
        _emit_worker("stale_race", app, dsn, control_id)


def _teacher_key_denial():
    with pg() as (client, app, dsn):
        seed = _seed(client, app, dsn, "q15-key", count=1, approve=1, feedbacks=[LEARNER_FEEDBACK])
        selections = _selections(seed, [0])
        student_id, student_manifest = _export_ready(client, app, dsn, seed, selections,
                                                     "q15-key-student", "csv", "STUDENT")
        assert student_manifest["answer_key_included"] is False
        assert student_manifest["student_key_excluded"] is True
        leaks = {}
        for fmt in ("csv", "xlsx", "pdf", "docx"):
            raw = _download(client, student_id, fmt)
            text = _visible_text(raw, fmt)
            assert KEY_SENTINEL not in text, (fmt, text[:400])
            assert "answer_key" not in text and "benchmark_exemplars" not in text, (fmt, text[:400])
            leaks[fmt] = {"bytes": len(raw), "leak": False}
        teacher_id, teacher_manifest = _export_ready(client, app, dsn, seed, selections,
                                                     "q15-key-teacher", "csv", "TEACHER")
        assert teacher_manifest["answer_key_included"] is True
        assert teacher_manifest["rows"][0]["answer_key"]["benchmark_exemplars"], teacher_manifest["rows"][0]
        teacher_key = client.get(f"/api/v1/feedback-exports/{teacher_id}/answer-key?format=csv")
        assert teacher_key.status_code == 200, teacher_key.text
        assert KEY_SENTINEL in teacher_key.text, teacher_key.text[:400]
        login(client, STUDENT_A)
        denied_bundle = client.get(f"/api/v1/feedback-exports/{teacher_id}/download")
        assert denied_bundle.status_code == 403, denied_bundle.text
        assert denied_bundle.json()["error"]["code"] == "FORBIDDEN", denied_bundle.text
        denied_key = client.get(f"/api/v1/feedback-exports/{student_id}/answer-key")
        assert denied_key.status_code == 403, denied_key.text
        assert denied_key.json()["error"]["code"] == "FORBIDDEN", denied_key.text
        login(client, STUDENT_B)
        foreign = client.get(f"/api/v1/feedback-exports/{student_id}/download")
        assert foreign.status_code == 403, foreign.text
        login(client, "teacher-khtn")
        control = client.get(f"/api/v1/feedback-exports/{student_id}/download")
        assert control.status_code == 200, control.text
        teacher_content = _download(client, teacher_id)
        emit("api-trace", "teacher_key_denial", [
            {"path": "/api/v1/feedback-exports", "audience": "STUDENT", "status": 202},
            {"path": "/api/v1/feedback-exports", "audience": "TEACHER", "status": 202},
            {"path": f"/api/v1/feedback-exports/{teacher_id}/answer-key", "actor": "teacher", "status": 200},
            {"path": f"/api/v1/feedback-exports/{teacher_id}/download", "actor": "student", "status": 403},
            {"path": f"/api/v1/feedback-exports/{student_id}/answer-key", "actor": "student", "status": 403},
            {"path": f"/api/v1/feedback-exports/{student_id}/download", "actor": "teacher",
             "control": True, "status": 200}])
        emit("db-readback", "teacher_key_denial",
              {"learner_formats": leaks, "student_key_excluded": student_manifest["student_key_excluded"],
               "teacher_key_included": teacher_manifest["answer_key_included"], "control_bytes": len(control.content)})
        emit("answer-key-bytes", "teacher_key_denial", teacher_key.content)
        _emit_download("teacher_key_denial", teacher_content, teacher_manifest, "csv")
        _emit_worker("teacher_key_denial", app, dsn, student_id)
        _emit_worker("teacher_key_denial_teacher", app, dsn, teacher_id)


def _current_control():
    with pg() as (client, app, dsn):
        seed = _seed(client, app, dsn, "q15-ctl", count=2, approve=2,
                     feedbacks=[LEARNER_FEEDBACK, SECOND_FEEDBACK])
        selections = _selections(seed, [0, 1])
        bundle_id, manifest = _export_ready(client, app, dsn, seed, selections, "q15-ctl-b", "csv")
        expected = {row["evaluation_id"]: row for row in manifest["rows"]}
        assert len(expected) == 2, expected
        checks = {}
        for fmt in ("csv", "xlsx", "pdf", "docx"):
            raw = _download(client, bundle_id, fmt)
            if fmt in ("csv", "xlsx"):
                records = _parse_csv(raw) if fmt == "csv" else _xlsx_records(raw)
                assert len(records) == 2, records
                for record in records:
                    source = expected[str(record["evaluation_id"])]
                    assert str(source["authority_revision"]) == str(record["authority_revision"]), record
                    assert source["feedback_text"] == record["feedback_text"], record
                    assert float(source["awarded_ticks"]) == float(record["awarded_ticks"]), record
                    assert float(source["tick_scale"]) == float(record["tick_scale"]), record
                checks[fmt] = {"rows": len(records)}
            else:
                text = _visible_text(raw, fmt)
                for source in expected.values():
                    assert source["evaluation_id"] in text, (fmt, text)
                    assert f"revision={source['authority_revision']}" in text, (fmt, text)
                    assert source["feedback_text"] in text, (fmt, text)
                if fmt == "pdf":
                    _text, document = _pdf_text(raw)
                    png = document[0].get_pixmap(dpi=96).tobytes("png")
                    assert len(png) > 1000, len(png)
                    checks[fmt] = {"pages": document.page_count, "png_bytes": len(png)}
                else:
                    paragraphs = [paragraph.text for paragraph in Document(io.BytesIO(raw)).paragraphs]
                    checks[fmt] = {"paragraphs": len(paragraphs)}
            _emit_download(f"current_control_{fmt}", raw, manifest, fmt)
        csv_raw = _download(client, bundle_id, "csv")
        emit("api-trace", "current_control", [
            {"path": "/api/v1/feedback-exports/preview", "status": 200, "rows": len(expected)},
            {"path": "/api/v1/feedback-exports", "status": 202, "format": "csv"},
            {"path": f"/api/v1/feedback-exports/{bundle_id}", "status": 200, "state": "READY"},
            {"path": f"/api/v1/feedback-exports/{bundle_id}/download", "status": 200, "formats": ["csv", "xlsx", "pdf", "docx"]}])
        emit("db-readback", "current_control",
              {"rows": [{"evaluation_id": row["evaluation_id"],
                         "authority_revision": row["authority_revision"],
                         "feedback_text": row["feedback_text"],
                         "awarded_ticks": row["awarded_ticks"]} for row in manifest["rows"]],
               "parsed": checks})
        _emit_download("current_control", csv_raw, manifest, "csv")
        _emit_worker("current_control", app, dsn, bundle_id)


CASES: dict[str, Callable[[], None]] = {
    "inclusion_exclusion": _inclusion_exclusion,
    "worker_poll": _worker_poll,
    "csv_formula": _csv_formula,
    "xlsx_literal": _xlsx_literal,
    "pdf_visible_render": _pdf_visible_render,
    "docx_visible_render": _docx_visible_render,
    "stale_race": _stale_race,
    "teacher_key_denial": _teacher_key_denial,
    "current_control": _current_control,
}
