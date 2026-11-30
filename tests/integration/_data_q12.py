from __future__ import annotations

import base64
import contextlib
import json
import os
import socket
import tempfile
import time
from collections.abc import Callable
from pathlib import Path
from uuid import UUID

import psycopg
from psycopg.rows import dict_row

from khtn.worker import run_once, run_scoring_once
from scripts.rehearse_accessibility import Browser
from scripts.seed_mvc import fixture_id
from tests.fixtures.paper import build_corpus as corpus
from tests.integration._assessment import CLASS_8A1, TENANT, create_assignment, create_question
from tests.integration._data_harness import artifact_dir, emit, emit_browser, login, pg, serve

FUNCTION = "test_paper_journey"
TEMPLATE = "khtn-omr-a4-v2"
LEARNER = fixture_id("stu-001")
CLEAN_SLOTS = ((1, 0), (1, 3), (2, 1), (2, 2))
TEMP = Path(tempfile.mkdtemp(prefix="q12-paper-"))
os.environ.setdefault("npm_config_cache", str(Path(__file__).resolve().parents[2] / ".local" / "npm-cache"))

REFRESH_JS = """async () => {
  await page.evaluate(() => document.getElementById('refresh-button').click());
  await page.waitForFunction(() => !document.getElementById('review').hidden
    && document.getElementById('review-status').textContent.includes('REVIEWABLE'));
  return await page.evaluate(() => document.getElementById('review-status').textContent);
}"""

SAVE_JS = """async () => {
  await page.evaluate(() => document.getElementById('save-revision').click());
  await page.waitForFunction(() => document.getElementById('save-status').textContent.includes('Đã lưu'));
  return await page.evaluate(() => document.getElementById('save-status').textContent);
}"""

SUBMIT_JS = """async () => {
  await page.evaluate(() => document.getElementById('submit-button').click());
  await page.waitForFunction(() => document.getElementById('submit-status').textContent.includes('Đã nộp'));
  return await page.evaluate(() => document.getElementById('submit-status').textContent);
}"""


def _clean() -> bytes:
    return corpus.image_bytes(corpus.load_manifest()["cases"]["clean"])


def _write_temp(name: str, data: bytes) -> Path:
    path = TEMP / name
    path.write_bytes(data)
    return path


def _fixture(client, prefix: str) -> dict:
    questions = [create_question(client, key=f"{prefix}-q{index}") for index in range(len(CLEAN_SLOTS))]
    assignment = create_assignment(client, questions[0]["id"], key=f"{prefix}-a",
                                   question_ids=[question["id"] for question in questions])
    slots = [{"question_id": question["id"], "page": page, "row": row}
             for question, (page, row) in zip(questions, CLEAN_SLOTS)]
    return {"assignment_id": assignment["id"],
            "question_ids": [question["id"] for question in questions],
            "expected_items": slots}


def _trace(trace, method, path, response, request_body=None):
    try:
        body = response.json()
    except ValueError:
        body = None
    trace.append({"method": method, "path": path, "status": response.status_code, "request": request_body,
                  "response": body})
    return response


def _upload(client, trace, content, name, media_type="image/tiff"):
    body = {"media_type": media_type, "content_b64": base64.b64encode(content).decode("ascii"),
            "filename": name}
    response = _trace(trace, "POST", "/api/v1/paper-imports/uploads",
                      client.post("/api/v1/paper-imports/uploads", json=body), body)
    return response


def _admit(client, trace, fixture, obj, key, learner_id, *, class_id=CLASS_8A1, template_id=TEMPLATE):
    body = {"object_id": obj["object_id"], "class_id": str(class_id),
            "assignment_id": fixture["assignment_id"], "template_id": template_id,
            "page_count": 2, "learner_id": str(learner_id),
            "expected_items": fixture["expected_items"], "idempotency_key": key}
    response = _trace(trace, "POST", "/api/v1/paper-imports",
                      client.post("/api/v1/paper-imports", json=body), body)
    return response


def _detail(client, trace, import_id):
    return _trace(trace, "GET", f"/api/v1/paper-imports/{import_id}",
                  client.get(f"/api/v1/paper-imports/{import_id}"))


def _rows(dsn, sql, params=()):
    with psycopg.connect(dsn, row_factory=dict_row) as connection:
        return connection.execute(sql, params).fetchall()


def _count(dsn, table):
    return _rows(dsn, f"SELECT count(*) AS n FROM {table} WHERE tenant_id=%s", (TENANT,))[0]["n"]


def _job(dsn, job_id):
    return _rows(dsn, "SELECT state,attempts,lease_until FROM durable_jobs WHERE tenant_id=%s AND id=%s",
                 (TENANT, UUID(str(job_id))))[0]


def _pages(dsn, import_id):
    return _rows(dsn, "SELECT page_index,engine,regions,extraction_revision FROM paper_import_pages "
                      "WHERE tenant_id=%s AND import_id=%s ORDER BY page_index", (TENANT, UUID(str(import_id))))


def _latest_import(dsn):
    row = _rows(dsn, "SELECT id FROM paper_imports WHERE tenant_id=%s ORDER BY created_at DESC,id DESC LIMIT 1",
                (TENANT,))[0]
    return str(row["id"])


def _latest_job(dsn):
    row = _rows(dsn, "SELECT id FROM durable_jobs WHERE tenant_id=%s AND kind='PAPER_EXTRACT' "
                     "ORDER BY created_at DESC,id DESC LIMIT 1", (TENANT,))[0]
    return str(row["id"])


def _evidence(name, app, dsn, detail, worker, job_id, trace, extra=None):
    lease = _job(dsn, job_id) if job_id else None
    emit("api-trace", name, trace)
    emit("db-readback", name, {"import": detail, "pages": _pages(dsn, detail["id"]), "job": lease,
                               "extra": extra or {}})
    emit("worker-trace", name, worker)
    emit("process-identity", name, {"pid": os.getpid(), "host": socket.gethostname(),
                                    "worker": (worker or {}).get("process"),
                                    "build_version": app.state.settings.build_version,
                                    "deployment_id": app.state.settings.deployment_id,
                                    "tenant_id": str(TENANT)})
    emit("lease-event", name, {"job_id": str(job_id) if job_id else None,
                               "state": lease["state"] if lease else None,
                               "attempts": lease["attempts"] if lease else None,
                               "lease_until": str(lease["lease_until"]) if lease else None})


def _retry(call, *args, attempts=8, delay=5.0):
    last = None
    for _ in range(attempts):
        try:
            return call(*args)
        except RuntimeError as exc:
            message = str(exc)
            transient = ("npm error", "ENOTEMPTY", "MODULE_NOT_FOUND", "npx", "playwright-cli.js",
                         "playwright-cli: not found", "not found", "sh: 1",
                         "node:internal/modules", "Target page, context or browser has been closed")
            if not any(token in message for token in transient):
                raise
            last = exc
            time.sleep(delay)
    raise last


def _browser_login(browser, subject="teacher-khtn"):
    browser.run("""async () => {
      const ready = await page.evaluate(() => {
        const workspace = document.getElementById('workspace');
        return !workspace.hidden && document.querySelectorAll('#class-select option').length > 0;
      });
      if (ready) return true;
      await page.waitForFunction(() => !document.getElementById('login').hidden);
      await page.waitForFunction(() => document.querySelectorAll('#account option').length > 1);
      await page.evaluate((value) => { document.querySelector('#account').value = value; }, %s);
      await page.evaluate(() => document.getElementById('login-button').click());
      await page.waitForSelector('#workspace:not([hidden])');
      await page.waitForFunction(() => document.querySelectorAll('#class-select option').length > 0);
      return true;
    }""" % json.dumps(subject))


def _open_review(browser, subject="teacher-khtn"):
    last = None
    for _ in range(4):
        try:
            _retry(browser.open, "/paper_review.html")
            _retry(browser.install_network)
            _retry(_browser_login, browser, subject)
            _retry(browser.run, """async () => {
              await page.waitForFunction(() => document.querySelectorAll('#assignment-select option').length > 0);
              await page.waitForFunction(() => document.querySelectorAll('#learner-select option').length > 1);
              return true;
            }""")
            return
        except RuntimeError as exc:
            last = exc
            time.sleep(4)
    raise last


def _set_mapping_js(slots):
    return """async () => {
      return await page.evaluate((slots) => {
        for (const slot of slots) {
          const pageNode = document.querySelector(`[data-page="${slot.question_id}"]`);
          const rowNode = document.querySelector(`[data-row="${slot.question_id}"]`);
          if (pageNode) pageNode.value = String(slot.page);
          if (rowNode) rowNode.value = String(slot.row);
        }
        return true;
      }, %s);
    }""" % json.dumps(slots)


def _set_file_js(path):
    return """async () => { await page.setInputFiles('#scan-file', [%s]); return true; }""" \
        % json.dumps(str(path))


def _select_learner_js(index=1):
    return """async () => {
      return await page.evaluate((index) => {
        const select = document.getElementById('learner-select');
        select.value = select.options[index].value;
        select.dispatchEvent(new Event('change'));
        return select.value;
      }, %d);
    }""" % index


def _fill_js(pairs):
    return """async () => {
      return await page.evaluate((entries) => {
        for (const [questionId, text] of Object.entries(entries)) {
          const input = document.querySelector(`[data-corrected="${questionId}"]`);
          if (input) { input.value = text; input.dispatchEvent(new Event('input')); }
          const box = document.querySelector(`[data-confirm="${questionId}"]`);
          if (box) { box.checked = true; box.dispatchEvent(new Event('change')); }
        }
        return true;
      }, %s);
    }""" % json.dumps(pairs)


def _upload_once_js(path, needle):
    return """async () => {
      await page.setInputFiles('#scan-file', [%s]);
      await page.evaluate(() => document.getElementById('upload-button').click());
      await page.waitForFunction((expected) => document.getElementById('upload-status').textContent.includes(expected), %s);
      return await page.evaluate(() => ({status: document.getElementById('upload-status').textContent,
              guidance: document.getElementById('upload-guidance').textContent,
              meta: document.getElementById('upload-meta').textContent}));
    }""" % (json.dumps(str(path)), json.dumps(needle))


def _drive_to_review(browser, fixture, scan_path):
    _open_review(browser)
    _retry(browser.run, _select_learner_js(1))
    _retry(browser.run, _set_mapping_js(fixture["expected_items"]))
    _retry(browser.run, _set_file_js(scan_path))
    _retry(browser.run, """async () => {
      await page.evaluate(() => document.getElementById('upload-button').click());
      await page.waitForFunction(() => document.getElementById('upload-status').textContent.includes('Đã tải bản quét lên'));
      return true;
    }""")
    _retry(browser.run, """async () => {
      await page.evaluate(() => document.getElementById('admit-button').click());
      await page.waitForFunction(() => document.getElementById('admit-status').textContent.includes('Đã xếp hàng'));
      return true;
    }""")


def _pairs(fixture):
    return {fixture["question_ids"][index]: f"Trả lời cho câu {index + 1}" for index in range(4)}


def _upload_crop():
    with pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        trace = []
        fixture = _fixture(client, "q12-upload")
        obj = _upload(client, trace, _clean(), "clean.tiff")
        assert obj.status_code == 201, obj.text
        admitted = _admit(client, trace, fixture, obj.json(), "q12-upload", LEARNER)
        assert admitted.status_code == 202, admitted.text
        worker = run_once(app.state.db, app.state.settings, TENANT)
        assert worker and worker["status"] == "REVIEWABLE", worker
        detail = _detail(client, trace, admitted.json()["id"]).json()
        assert detail["status"] == "REVIEWABLE" and detail["failure_reason"] is None, detail
        regions = {str(region["question_id"]): region for page in detail["pages"] for region in page["regions"]}
        assert set(page["page_index"] for page in detail["pages"]) == {1, 2}
        for slot in fixture["expected_items"]:
            region = regions[str(UUID(slot["question_id"]))]
            assert region["page"] == slot["page"] and region["row"] == slot["row"], region
            assert len(region["bbox"]) == 4 and region["raw_text"] in "ABCDE", region
        assert detail["transcription"] is None
        page_png = client.get(f"/api/v1/paper-imports/{detail['id']}/pages/1/image")
        assert page_png.status_code == 200 and page_png.content[:8] == b"\x89PNG\r\n\x1a\n", page_png.status_code
        crop = client.get(f"/api/v1/paper-imports/{detail['id']}/regions/{fixture['question_ids'][0]}/crop")
        assert crop.status_code == 200 and crop.content[:8] == b"\x89PNG\r\n\x1a\n", crop.status_code
        _evidence("upload_crop", app, dsn, detail, worker, admitted.json()["job_id"], trace,
                  {"pages": 2, "regions": len(regions), "raw_text": [region["raw_text"] for region in regions.values()]})


def _resolve_learner():
    with pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        trace = []
        fixture = _fixture(client, "q12-resolve")
        obj = _upload(client, trace, _clean(), "clean.tiff")
        assert obj.status_code == 201, obj.text
        other_class = fixture_id("class-8a2")
        outsiders = client.get(f"/api/v1/classes/{other_class}/students?limit=1")
        assert outsiders.status_code == 200, outsiders.text
        outsider = outsiders.json()["items"][0]["id"]
        mismatch = _admit(client, trace, fixture, obj.json(), "q12-resolve-outsider", outsider)
        assert mismatch.status_code == 403, mismatch.text
        assert mismatch.json()["error"]["code"] == "FORBIDDEN", mismatch.text
        login(client, "teacher-math")
        denied = _admit(client, trace, fixture, obj.json(), "q12-resolve-denied", LEARNER, class_id=other_class)
        assert denied.status_code == 404, denied.text
        assert denied.json()["error"]["code"] == "NOT_FOUND", denied.text
        hidden = client.get(f"/api/v1/classes/{other_class}/students")
        assert hidden.status_code == 404, hidden.text
        login(client, "teacher-khtn")
        admitted = _admit(client, trace, fixture, obj.json(), "q12-resolve-ok", LEARNER)
        assert admitted.status_code == 202, admitted.text
        worker = run_once(app.state.db, app.state.settings, TENANT)
        assert worker and worker["status"] == "REVIEWABLE", worker
        detail = _detail(client, trace, admitted.json()["id"]).json()
        assert detail["learner_id"] == str(LEARNER), detail["learner_id"]
        allowed = client.get(f"/api/v1/classes/{CLASS_8A1}/students?limit=100")
        assert allowed.status_code == 200 and len(allowed.json()["items"]) >= 1, allowed.text
        _evidence("resolve_learner", app, dsn, detail, worker, admitted.json()["job_id"], trace,
                  {"outsider": "FORBIDDEN", "foreign_class": "NOT_FOUND", "learners": len(allowed.json()["items"])})


def _correct_confirm_submit():
    with pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        trace = []
        fixture = _fixture(client, "q12-confirm")
        scan = _write_temp("q12-confirm-clean.tiff", _clean())
        with serve(app) as origin:
            browser = Browser(origin, artifact_dir=artifact_dir())
            try:
                _drive_to_review(browser, fixture, scan)
                worker = run_once(app.state.db, app.state.settings, TENANT)
                assert worker and worker["status"] == "REVIEWABLE", worker
                import_id = _latest_import(dsn)
                job_id = _latest_job(dsn)
                _retry(browser.run, REFRESH_JS)
                state = _retry(browser.run, """async () => {
                  await page.waitForFunction(() => [...document.querySelectorAll('#raw-pages img,#transcription img[data-crop]')].every(i => i.complete && i.naturalWidth > 0));
                  return await page.evaluate(() => ({unresolved: document.getElementById('unresolved-count').textContent,
                          raw: document.querySelectorAll('#raw-pages img').length,
                          crops: document.querySelectorAll('#transcription img[data-crop]').length,
                          rawText: document.querySelector('#transcription article p').textContent,
                          learner: document.getElementById('learner-select').value}));
                }""")
                assert state["raw"] == 2 and state["crops"] == 4, state
                assert "Còn 4/4" in state["unresolved"], state
                assert "Bản trích xuất thô" in state["rawText"], state
                assert state["learner"], state

                cleared = _retry(browser.run, """async () => {
                  await page.evaluate(() => {
                    document.getElementById('learner-select').value = '';
                    document.getElementById('submit-button').click();
                  });
                  await page.waitForFunction(() => document.getElementById('submit-status').textContent.length > 0);
                  return await page.evaluate(() => document.getElementById('submit-status').textContent);
                }""")
                assert "Cần xác nhận học sinh" in cleared, cleared
                _retry(browser.run, _select_learner_js(1))
                blocked = _retry(browser.run, """async () => {
                  await page.evaluate(() => document.getElementById('submit-button').click());
                  await page.waitForFunction(() => document.getElementById('submit-status').textContent.includes('chưa được đối chiếu'));
                  return await page.evaluate(() => document.getElementById('submit-status').textContent);
                }""")
                assert "chưa được đối chiếu" in blocked, blocked
                assert _count(dsn, "paper_submission_bindings") == 0

                _retry(browser.run, _fill_js(_pairs(fixture)))
                saved = _retry(browser.run, SAVE_JS)
                assert "Đã lưu" in saved, saved
                submitted = _retry(browser.run, SUBMIT_JS)
                assert "Đã nộp 4 bài" in submitted, submitted
                _retry(emit_browser, browser, "correct_confirm_submit")
            finally:
                with contextlib.suppress(Exception):
                    _retry(browser.close, attempts=3)
        detail = _detail(client, trace, import_id).json()
        assert detail["status"] == "REVIEWABLE" and detail["review_revision"] == 1, detail
        assert detail["transcription"]["corrected"] is True
        assert _count(dsn, "paper_submission_bindings") == 4
        _evidence("correct_confirm_submit", app, dsn, detail, worker, job_id, trace,
                  {"bindings": 4, "guards": ["learner", "unchecked"], "revision": detail["review_revision"]})


def _revision_conflict():
    with pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        trace = []
        fixture = _fixture(client, "q12-conflict")
        scan = _write_temp("q12-conflict-clean.tiff", _clean())
        with serve(app) as origin:
            browser = Browser(origin, artifact_dir=artifact_dir())
            try:
                _drive_to_review(browser, fixture, scan)
                worker = run_once(app.state.db, app.state.settings, TENANT)
                assert worker and worker["status"] == "REVIEWABLE", worker
                import_id = _latest_import(dsn)
                job_id = _latest_job(dsn)
                _retry(browser.run, REFRESH_JS)
                external = _trace(trace, "PATCH", f"/api/v1/paper-imports/{import_id}/transcription",
                                  client.patch(f"/api/v1/paper-imports/{import_id}/transcription",
                                               json={"expected_revision": 0, "learner_id": str(LEARNER),
                                                     "corrected": True,
                                                     "items": [{"question_id": question_id,
                                                                "source_region_id": question_id,
                                                                "corrected_text": f"Bản ngoài trang {index + 1}"}
                                                               for index, question_id in
                                                               enumerate(fixture["question_ids"])]}))
                assert external.status_code == 200 and external.json()["revision"] == 1, external.text
                _retry(browser.run, _fill_js(_pairs(fixture)))
                conflict = _retry(browser.run, """async () => {
                  await page.evaluate(() => document.getElementById('save-revision').click());
                  await page.waitForFunction(() => !document.getElementById('conflict').hidden);
                  return await page.evaluate(() => ({text: document.getElementById('conflict').textContent,
                          reload: !document.getElementById('reload-button').hidden}));
                }""")
                assert "Xung đột bản hiệu chỉnh" in conflict["text"], conflict
                assert conflict["reload"] is True, conflict
                recovered = _retry(browser.run, """async () => {
                  await page.evaluate(() => document.getElementById('reload-button').click());
                  await page.waitForFunction(() => document.getElementById('review-status').textContent.includes('bản hiệu chỉnh 1'));
                  return await page.evaluate(() => ({hidden: document.getElementById('conflict').hidden,
                          status: document.getElementById('review-status').textContent}));
                }""")
                assert recovered["hidden"] is True, recovered
                _retry(browser.run, _fill_js(_pairs(fixture)))
                saved = _retry(browser.run, """async () => {
                  await page.evaluate(() => document.getElementById('save-revision').click());
                  await page.waitForFunction(() => document.getElementById('save-status').textContent.includes('Đã lưu bản hiệu chỉnh số 2'));
                  return await page.evaluate(() => document.getElementById('save-status').textContent);
                }""")
                assert "số 2" in saved, saved
                _retry(emit_browser, browser, "revision_conflict")
            finally:
                with contextlib.suppress(Exception):
                    _retry(browser.close, attempts=3)
        revisions = _rows(dsn, "SELECT revision FROM paper_transcription_revisions WHERE tenant_id=%s "
                               "AND import_id=%s ORDER BY revision", (TENANT, UUID(import_id)))
        assert [row["revision"] for row in revisions] == [1, 2], revisions
        detail = _detail(client, trace, import_id).json()
        _evidence("revision_conflict", app, dsn, detail, worker, job_id, trace,
                  {"conflict": "PAPER_REVISION_CONFLICT", "revisions": [1, 2], "recovery": "RELOAD_AND_RESAVE"})


def _unsupported_oversize():
    with pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        trace = []
        _fixture(client, "q12-size")
        clean = _write_temp("q12-size-clean.tiff", _clean())
        unsupported = _write_temp("q12-size.gif", b"GIF89a" + b"\x00" * 128)
        oversized = _write_temp("q12-size-big.tiff", b"\x00" * (4 * 1024 * 1024 + 4096))
        with serve(app) as origin:
            browser = Browser(origin, artifact_dir=artifact_dir())
            try:
                _open_review(browser)
                unsupported_state = _retry(browser.run, _upload_once_js(unsupported, "PAPER_MEDIA_TYPE"))
                assert "PAPER_MEDIA_TYPE" in unsupported_state["status"], unsupported_state
                assert "chưa được hỗ trợ" in unsupported_state["guidance"], unsupported_state
                oversize_state = _retry(browser.run, _upload_once_js(oversized, "PAPER_UPLOAD_SIZE"))
                assert "PAPER_UPLOAD_SIZE" in oversize_state["status"], oversize_state
                assert "4 MiB" in oversize_state["guidance"], oversize_state
                recovered = _retry(browser.run, _upload_once_js(clean, "Đã tải bản quét lên"))
                assert "sha256" in recovered["meta"] and recovered["guidance"] == "", recovered
                _retry(emit_browser, browser, "unsupported_oversize")
            finally:
                with contextlib.suppress(Exception):
                    _retry(browser.close, attempts=3)
        invalid = _upload(client, trace, b"not-an-image", "broken.png", media_type="image/png")
        assert invalid.status_code == 422 and invalid.json()["error"]["code"] == "PAPER_MEDIA_INVALID", invalid.text
        import_id = _latest_import(dsn) if _count(dsn, "paper_imports") else None
        assert import_id is None
        emit("api-trace", "unsupported_oversize", trace)
        emit("db-readback", "unsupported_oversize",
             {"unsupported": "PAPER_MEDIA_TYPE", "oversize": "PAPER_UPLOAD_SIZE",
              "invalid_media": "PAPER_MEDIA_INVALID", "recovered": True, "imports": 0})


def _retry_recovery():
    with pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        trace = []
        fixture = _fixture(client, "q12-retry")
        obj = _upload(client, trace, _clean(), "clean.tiff")
        assert obj.status_code == 201, obj.text
        admitted = _admit(client, trace, fixture, obj.json(), "q12-retry", LEARNER)
        assert admitted.status_code == 202, admitted.text
        job_id, import_id = admitted.json()["job_id"], admitted.json()["id"]
        with psycopg.connect(dsn) as connection:
            connection.execute("""CREATE FUNCTION q12_fail_pages() RETURNS trigger LANGUAGE plpgsql AS $$
              BEGIN RAISE EXCEPTION 'synthetic extract fault'; END $$""")
            connection.execute("CREATE TRIGGER q12_fail_pages BEFORE INSERT ON paper_import_pages "
                               "FOR EACH ROW EXECUTE FUNCTION q12_fail_pages()")
            connection.commit()
        failed = run_once(app.state.db, app.state.settings, TENANT)
        assert failed and failed["state"] == "RETRY", failed
        assert _count(dsn, "paper_import_pages") == 0
        with psycopg.connect(dsn) as connection:
            connection.execute("DROP TRIGGER q12_fail_pages ON paper_import_pages")
            connection.execute("UPDATE durable_jobs SET available_at=now() WHERE tenant_id=%s AND id=%s",
                               (TENANT, UUID(job_id)))
            connection.commit()
        recovered = run_once(app.state.db, app.state.settings, TENANT)
        assert recovered and recovered["status"] == "REVIEWABLE", recovered
        replay = _admit(client, trace, fixture, obj.json(), "q12-retry", LEARNER)
        assert replay.status_code == 202 and replay.json()["id"] == import_id, replay.text
        assert replay.json()["job_id"] == job_id, replay.json()
        detail = _detail(client, trace, import_id).json()
        assert detail["status"] == "REVIEWABLE", detail
        assert _count(dsn, "paper_imports") == 1 and _count(dsn, "paper_import_pages") == 2
        _evidence("retry_recovery", app, dsn, detail, recovered, job_id, trace,
                  {"failed_state": failed["state"], "recovered_status": recovered["status"],
                   "replayed_identity": replay.json()["id"] == import_id, "imports": 1})


def _scored_readback():
    with pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        trace = []
        fixture = _fixture(client, "q12-score")
        scan = _write_temp("q12-score-clean.tiff", _clean())
        with serve(app) as origin:
            browser = Browser(origin, artifact_dir=artifact_dir())
            try:
                _drive_to_review(browser, fixture, scan)
                worker = run_once(app.state.db, app.state.settings, TENANT)
                assert worker and worker["status"] == "REVIEWABLE", worker
                import_id = _latest_import(dsn)
                job_id = _latest_job(dsn)
                _retry(browser.run, REFRESH_JS)
                _retry(browser.run, _fill_js(_pairs(fixture)))
                _retry(browser.run, SAVE_JS)
                submitted = _retry(browser.run, SUBMIT_JS)
                assert "Đã nộp 4 bài" in submitted, submitted
                scored = 0
                for _ in range(8):
                    outcome = run_scoring_once(app.state.db, app.state.settings, TENANT)
                    if outcome is None:
                        break
                    scored += 1
                assert scored == 4, scored
                result = _retry(browser.run, """async () => {
                  await page.evaluate(() => document.getElementById('check-result').click());
                  await page.waitForFunction(() => document.getElementById('result').innerText.includes('Kết quả đã chấm'));
                  await page.waitForFunction(() => !document.getElementById('result').innerText.includes('chờ chấm'));
                  return await page.evaluate(() => document.getElementById('result').innerText);
                }""")
                assert "Kết quả đã chấm" in result, result
                _retry(emit_browser, browser, "scored_readback")
            finally:
                with contextlib.suppress(Exception):
                    _retry(browser.close, attempts=3)
        detail = _detail(client, trace, import_id).json()
        evaluations = _rows(dsn, "SELECT e.total_score,e.max_score,e.state FROM student_evaluations e "
                                 "JOIN student_submissions s ON s.tenant_id=e.tenant_id AND s.id=e.submission_id "
                                 "WHERE e.tenant_id=%s AND s.assignment_id=%s",
                            (TENANT, UUID(fixture["assignment_id"])))
        assert len(evaluations) == 4 and all(row["state"] for row in evaluations), evaluations
        readback = _trace(trace, "GET", f"/api/v1/paper-imports/{import_id}/results",
                          client.get(f"/api/v1/paper-imports/{import_id}/results")).json()
        assert len(readback["submissions"]) == 4
        assert all(item["evaluation_id"] and item["state"] for item in readback["submissions"]), readback
        _evidence("scored_readback", app, dsn, detail, worker, job_id, trace,
                  {"revision": detail["review_revision"],
                   "scores": [{"total": row["total_score"], "max": row["max_score"], "state": row["state"]}
                              for row in evaluations]})


CASES: dict[str, Callable[[], None]] = {
    "upload_crop": _upload_crop,
    "resolve_learner": _resolve_learner,
    "correct_confirm_submit": _correct_confirm_submit,
    "revision_conflict": _revision_conflict,
    "unsupported_oversize": _unsupported_oversize,
    "retry_recovery": _retry_recovery,
    "scored_readback": _scored_readback,
}
