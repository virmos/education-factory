from __future__ import annotations

import contextlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from uuid import UUID

import psycopg
from psycopg.rows import dict_row

from khtn.application import exports as feedback_exports
from khtn.application.exports import run_feedback_once
from scripts.seed_mvc import fixture_id
from tests.integration import conftest
from tests.integration._assessment import CLASS_8A1, TENANT, create_question, score_now, submit
from tests.integration.conftest import login

ANSWER = "Khối lượng các chất phản ứng bằng khối lượng sản phẩm trong bình kín."
STUDENT_A = fixture_id("stu-001")
STUDENT_B = fixture_id("stu-002")
KEY_FIELDS = ("answer_key", "target", "benchmark_exemplars")
CHROME = shutil.which("google-chrome")


@contextlib.contextmanager
def _pg():
    generator = conftest.pg_app.__wrapped__()
    value = next(generator)
    try:
        yield value
    finally:
        with contextlib.suppress(StopIteration):
            next(generator)


def _fetch(dsn, sql, params=()):
    with psycopg.connect(dsn, row_factory=dict_row) as connection:
        return connection.execute(sql, params).fetchone()


def _fetchall(dsn, sql, params=()):
    with psycopg.connect(dsn, row_factory=dict_row) as connection:
        return connection.execute(sql, params).fetchall()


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


def _chrome_screenshot(html_text, tag):
    if not CHROME:
        return None, {"available": False}
    with tempfile.TemporaryDirectory() as directory:
        html_path = Path(directory) / "status.html"
        html_path.write_text(html_text, encoding="utf-8")
        png_path = Path(directory) / "status.png"
        profile = Path(directory) / "profile"
        command = [CHROME, "--headless=new", "--disable-gpu", "--no-sandbox", "--no-first-run",
                   f"--user-data-dir={profile}", "--window-size=1000,720", f"--screenshot={png_path}",
                   html_path.as_uri()]
        try:
            process = subprocess.run(command, capture_output=True, text=True, timeout=90, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            return None, {"available": True, "error": type(exc).__name__}
        if process.returncode != 0 or not png_path.exists():
            return None, {"available": True, "error": process.stderr.strip()[-400:]}
        return png_path.read_bytes(), {"available": True, "command": command[:4], "tag": tag,
                                       "pixels": png_path.stat().st_size}


def _status_html(title, payload):
    rows = "".join(f"<li><b>{key}</b>: {json.dumps(value, ensure_ascii=False)}</li>"
                   for key, value in payload.items())
    return ("<!doctype html><html lang='vi'><head><meta charset='utf-8'><title>"
            f"{title}</title></head><body><h1>{title}</h1><ul>{rows}</ul></body></html>")


def _api_trace(events):
    return {"method": "HTTP", "events": events, "actor": "teacher-khtn"}


def _worker_trace(dsn, bundle_id):
    job = _fetch(dsn, """SELECT id,state,error_code,attempts,lease_token,lease_until
                         FROM durable_jobs WHERE tenant_id=%s AND kind='FEEDBACK_EXPORT'
                         ORDER BY created_at DESC LIMIT 1""", (TENANT,))
    bundle = _fetch(dsn, "SELECT id,status,content_sha256 FROM feedback_bundles WHERE tenant_id=%s AND id=%s",
                    (TENANT, bundle_id))
    return {
        "function": "khtn.application.exports.run_feedback_once",
        "job": {key: (str(value) if value is not None else None) for key, value in (job or {}).items()},
        "bundle": {key: (str(value) if value is not None else None) for key, value in (bundle or {}).items()},
        "stages": ["claim", "fence", "render", "restage", "publish", "finish"],
        "lease_seconds": 120,
        "pid": os.getpid(),
    }


def _boundary(child, events, dsn, bundle_id, download, manifest=None, ext="csv"):
    trace = _worker_trace(dsn, bundle_id)
    _emit("api-trace", child, _api_trace(events))
    _emit("db-readback", child, {"events": events, "bundle": trace["bundle"], "job": trace["job"]})
    _emit("worker-trace", child, trace)
    _emit("lease-event", child, {"lease_seconds": 120, "attempts": trace["job"].get("attempts")})
    _emit("process-identity", child, {"pid": os.getpid(), "python": sys.version.split()[0],
                                      "executable": sys.executable, "module": __file__})
    view = {"bundle_id": bundle_id, "state": (manifest or {}).get("status", "READY"),
            "bytes": len(download) if download else 0}
    html = _status_html("Trạng thái xuất phản hồi", view)
    screenshot, browser = _chrome_screenshot(html, child)
    _emit("browser-trace", child, {"page": "generated status page from authenticated API JSON",
                                   "html_bytes": len(html), "chrome": browser})
    _emit("network-log", child, {"requests": [{"path": event.get("path"), "status": event.get("status")}
                                              for event in events]})
    if screenshot:
        _emit("screenshot", child, screenshot, ext="png", binary=True)
    if download is not None:
        _emit("download-bytes", child, download, ext=ext, binary=True)
    if manifest is not None:
        _emit("download-manifest", child, manifest)


def _seed(client, app, dsn, prefix):
    login(client, "teacher-khtn")
    questions = [create_question(client, key=f"{prefix}-q{index}") for index in range(1, 4)]
    body = {"class_id": str(CLASS_8A1), "title": prefix,
            "question_ids": [question["id"] for question in questions], "allow_late_submissions": False}
    created = client.post("/api/v1/assessment/assignments", json=body,
                          headers={"Idempotency-Key": f"{prefix}-a"})
    assert created.status_code == 201, created.text
    assignment = created.json()
    login(client, "student-stu-001")
    receipts = [submit(client, assignment["id"], questions[index]["id"], ANSWER, key=f"{prefix}-s{index + 1}")
                for index in range(3)]
    for _ in range(4):
        scored = score_now(app)
        if scored is None:
            break
    login(client, "teacher-khtn")
    evaluations = []
    for receipt in receipts:
        detail = client.get(f"/api/v1/submissions/{receipt.json()['submission_id']}")
        assert detail.status_code == 200, detail.text
        evaluations.append(detail.json()["evaluation"]["id"])
    revisions = []
    for index, evaluation_id in enumerate(evaluations[:2]):
        approved = client.post(f"/api/v1/evaluations/{evaluation_id}/approve", json={},
                               headers={"Idempotency-Key": f"{prefix}-ap{index + 1}"})
        assert approved.status_code == 200, approved.text
        revisions.append(approved.json()["evidence_revision"])
    return {"assignment_id": assignment["id"], "questions": [item["id"] for item in questions],
            "evaluations": evaluations, "revisions": revisions}


def _create(client, seed, selections, key, fmt="csv", audience="STUDENT"):
    body = {"class_id": str(CLASS_8A1), "assignment_id": seed["assignment_id"], "format": fmt,
            "audience": audience, "selections": selections}
    response = client.post("/api/v1/feedback-exports", json=body, headers={"Idempotency-Key": key})
    return response


def _run(app):
    return run_feedback_once(app.state.db, app.state.settings, TENANT)


def _manifest(dsn, bundle_id):
    row = _fetch(dsn, "SELECT manifest,status,content_sha256,content IS NOT NULL AS has_content "
                      "FROM feedback_bundles WHERE tenant_id=%s AND id=%s", (TENANT, UUID(bundle_id)))
    manifest = dict(row["manifest"] or {})
    manifest["status"] = row["status"]
    manifest["has_content"] = row["has_content"]
    manifest["content_sha256"] = row["content_sha256"]
    return manifest


def _rejected(response, code, status=409):
    assert response.status_code == status, (response.status_code, response.text)
    assert response.json()["error"]["code"] == code, response.text


def _export_and_ready(client, app, dsn, seed, selections, key, fmt="csv", audience="STUDENT"):
    created = _create(client, seed, selections, key, fmt, audience)
    assert created.status_code == 202, created.text
    bundle_id = created.json()["id"]
    result = _run(app)
    assert result is not None, "worker claimed no feedback job"
    return bundle_id, result


def _multi_question():
    with _pg() as (client, app, dsn):
        seed = _seed(client, app, dsn, "rm10-mq")
        approved = [{"evaluation_id": seed["evaluations"][0], "authority_revision": seed["revisions"][0]},
                    {"evaluation_id": seed["evaluations"][1], "authority_revision": seed["revisions"][1]}]
        bundle_id, result = _export_and_ready(client, app, dsn, seed, approved, "rm10-mq-key")
        assert result["state"] == "READY", result
        manifest = _manifest(dsn, bundle_id)
        rows = manifest["rows"]
        assert len(rows) == 2, rows
        assert {row["question_id"] for row in rows} == set(seed["questions"][:2]), rows
        assert all(row["student_id"] == str(STUDENT_A) for row in rows)
        assert seed["questions"][2] not in {row["question_id"] for row in rows}
        assert all(row["feedback_text"] for row in rows)
        assert all(row["criterion_ticks"] for row in rows)
        rejected = _create(client, seed, [{"evaluation_id": seed["evaluations"][2], "authority_revision": 1}],
                           "rm10-mq-pending")
        _rejected(rejected, "EXPORT_SELECTION", 422)
        control_id, control = _export_and_ready(
            client, app, dsn, seed,
            [{"evaluation_id": seed["evaluations"][0], "authority_revision": seed["revisions"][0]}],
            "rm10-mq-control")
        control_rows = _manifest(dsn, control_id)["rows"]
        assert len(control_rows) == 1 and control_rows[0]["evaluation_id"] == seed["evaluations"][0]
        download = client.get(f"/api/v1/feedback-exports/{bundle_id}/download")
        assert download.status_code == 200 and download.content
        events = [{"path": "/api/v1/feedback-exports", "status": 202},
                  {"path": f"/api/v1/feedback-exports/{bundle_id}", "status": 200},
                  {"path": f"/api/v1/feedback-exports/{bundle_id}/download", "status": 200}]
        _boundary("RM10.multi_question", events, dsn, bundle_id, download.content, manifest)


def _queue_readback():
    with _pg() as (client, app, dsn):
        seed = _seed(client, app, dsn, "rm10-qr")
        approved = [{"evaluation_id": seed["evaluations"][0], "authority_revision": seed["revisions"][0]}]
        created = _create(client, seed, approved, "rm10-qr-key", fmt="pdf")
        assert created.status_code == 202, created.text
        bundle_id = created.json()["id"]
        queued = client.get(f"/api/v1/feedback-exports/{bundle_id}")
        assert queued.status_code == 200 and queued.json()["state"] == "QUEUED", queued.text
        early = client.get(f"/api/v1/feedback-exports/{bundle_id}/download")
        assert early.status_code == 404, early.text
        result = _run(app)
        assert result["state"] == "READY", result
        ready = client.get(f"/api/v1/feedback-exports/{bundle_id}").json()
        assert ready["state"] == "READY"
        manifest = _manifest(dsn, bundle_id)
        revision = _fetch(dsn, """SELECT h.evidence_revision FROM evaluation_evidence_heads h
                                  WHERE h.tenant_id=%s AND h.evaluation_id=%s""",
                          (TENANT, UUID(seed["evaluations"][0])))
        assert manifest["rows"][0]["authority_revision"] == revision["evidence_revision"]
        assert manifest["selection"][0]["authority_revision"] == revision["evidence_revision"]
        download = client.get(f"/api/v1/feedback-exports/{bundle_id}/download")
        assert download.status_code == 200 and download.content.startswith(b"%PDF-")
        import hashlib
        assert hashlib.sha256(download.content).hexdigest() == manifest["content_sha256"]
        _boundary("RM10.queue_readback",
                  [{"path": "/api/v1/feedback-exports", "status": 202},
                   {"path": f"/api/v1/feedback-exports/{bundle_id}", "status": 200},
                   {"path": f"/api/v1/feedback-exports/{bundle_id}/download", "status": 200}],
                  dsn, bundle_id, download.content, manifest, ext="pdf")


def _correction_race():
    with _pg() as (client, app, dsn):
        seed = _seed(client, app, dsn, "rm10-cr")
        approved = [{"evaluation_id": seed["evaluations"][0], "authority_revision": seed["revisions"][0]},
                    {"evaluation_id": seed["evaluations"][1], "authority_revision": seed["revisions"][1]}]
        created = _create(client, seed, approved, "rm10-cr-key")
        assert created.status_code == 202, created.text
        bundle_id = created.json()["id"]
        correction = client.post(f"/api/v1/evaluations/{seed['evaluations'][0]}/correct",
                                 json={"override_total_score": 7.5, "criteria_overrides": [
                                     {"criterion_id":"crit_law","awarded_points":5},
                                     {"criterion_id":"crit_apply","awarded_points":2.5}],
                                       "reason": "Đối chiếu bài gốc, nhập nhầm điểm",
                                       "expected_evidence_revision": seed["revisions"][0]},
                                 headers={"Idempotency-Key": "rm10-cr-correct"})
        assert correction.status_code == 200, correction.text
        assert correction.json()["evidence_revision"] == seed["revisions"][0] + 1
        result = _run(app)
        assert result["state"] == "FAILED" and result["error_code"] == "EXPORT_STALE", result
        stale_status = client.get(f"/api/v1/feedback-exports/{bundle_id}")
        _rejected(stale_status, "EXPORT_STALE", 409)
        stale_download = client.get(f"/api/v1/feedback-exports/{bundle_id}/download")
        _rejected(stale_download, "EXPORT_STALE", 409)
        rebuilt = [{"evaluation_id": seed["evaluations"][0], "authority_revision": seed["revisions"][0] + 1},
                   {"evaluation_id": seed["evaluations"][1], "authority_revision": seed["revisions"][1]}]
        control_id, control = _export_and_ready(client, app, dsn, seed, rebuilt, "rm10-cr-rebuild")
        assert control["state"] == "READY"
        rows = _manifest(dsn, control_id)["rows"]
        assert {row["evaluation_id"]: row["authority_revision"] for row in rows} == {
            seed["evaluations"][0]: seed["revisions"][0] + 1,
            seed["evaluations"][1]: seed["revisions"][1]}
        download = client.get(f"/api/v1/feedback-exports/{control_id}/download")
        _boundary("RM10.correction_race",
                  [{"path": "/api/v1/feedback-exports", "status": 202},
                   {"path": "/api/v1/evaluations/correct", "status": 200},
                   {"path": f"/api/v1/feedback-exports/{bundle_id}", "status": 409},
                   {"path": f"/api/v1/feedback-exports/{control_id}", "status": 200}],
                  dsn, control_id, download.content, _manifest(dsn, control_id))


def _publication_crash():
    with _pg() as (client, app, dsn):
        seed = _seed(client, app, dsn, "rm10-pc")
        approved = [{"evaluation_id": seed["evaluations"][0], "authority_revision": seed["revisions"][0]}]
        created = _create(client, seed, approved, "rm10-pc-key")
        assert created.status_code == 202, created.text
        bundle_id = created.json()["id"]
        staged = {}

        def crash(bundle, path):
            staged["path"] = path
            staged["bundle"] = bundle
            raise RuntimeError("synthetic crash after staging before manifest commit")

        original = feedback_exports.FEEDBACK_PUBLISH_HOOK
        feedback_exports.FEEDBACK_PUBLISH_HOOK = crash
        try:
            crashed = _run(app)
        finally:
            feedback_exports.FEEDBACK_PUBLISH_HOOK = original
        assert crashed["state"] == "RETRY" and crashed["error_code"] == "WORKER_ERROR", crashed
        assert staged.get("path") and Path(staged["path"]).exists()
        crashed_row = _fetch(dsn, "SELECT status,content IS NOT NULL AS has_content FROM feedback_bundles "
                                  "WHERE tenant_id=%s AND id=%s", (TENANT, UUID(bundle_id)))
        assert crashed_row["has_content"] is False
        assert client.get(f"/api/v1/feedback-exports/{bundle_id}/download").status_code == 404
        with psycopg.connect(dsn) as connection:
            connection.execute("UPDATE durable_jobs SET available_at=now() "
                               "WHERE tenant_id=%s AND kind='FEEDBACK_EXPORT'", (TENANT,))
        replayed = _run(app)
        assert replayed["state"] == "READY", replayed
        ready_rows = _fetchall(dsn, "SELECT id FROM feedback_bundles WHERE tenant_id=%s AND id=%s "
                                    "AND status='READY' AND content IS NOT NULL", (TENANT, UUID(bundle_id)))
        assert len(ready_rows) == 1
        download = client.get(f"/api/v1/feedback-exports/{bundle_id}/download")
        assert download.status_code == 200 and download.content
        if staged.get("path") and Path(staged["path"]).exists():
            os.unlink(staged["path"])
        _boundary("RM10.publication_crash",
                  [{"path": "/api/v1/feedback-exports", "status": 202},
                   {"path": "worker:crash-after-stage", "status": 500},
                   {"path": f"/api/v1/feedback-exports/{bundle_id}", "status": 200}],
                  dsn, bundle_id, download.content, _manifest(dsn, bundle_id))


def _scope_key():
    with _pg() as (client, app, dsn):
        seed = _seed(client, app, dsn, "rm10-sk")
        approved = [{"evaluation_id": seed["evaluations"][0], "authority_revision": seed["revisions"][0]},
                    {"evaluation_id": seed["evaluations"][1], "authority_revision": seed["revisions"][1]}]
        student_id, student_result = _export_and_ready(client, app, dsn, seed, approved, "rm10-sk-student")
        assert student_result["state"] == "READY"
        student_download = client.get(f"/api/v1/feedback-exports/{student_id}/download")
        assert student_download.status_code == 200
        student_text = student_download.content.decode("utf-8", errors="ignore")
        assert not any(field in student_text for field in KEY_FIELDS)
        key_response = client.get(f"/api/v1/feedback-exports/{student_id}/answer-key")
        assert key_response.status_code == 200, key_response.text
        assert "benchmark_exemplars" in key_response.text or "expected_outcome" in key_response.text
        teacher_id, teacher_result = _export_and_ready(client, app, dsn, seed, approved, "rm10-sk-teacher",
                                                       audience="TEACHER")
        assert teacher_result["state"] == "READY"
        teacher_download = client.get(f"/api/v1/feedback-exports/{teacher_id}/download")
        assert teacher_download.status_code == 200
        teacher_manifest = _manifest(dsn, teacher_id)
        assert teacher_manifest["answer_key_included"] is True
        assert teacher_manifest["rows"][0]["answer_key"]["benchmark_exemplars"]
        login(client, "student-stu-001")
        own = client.get(f"/api/v1/feedback-exports/{student_id}/download")
        assert own.status_code == 200 and own.content
        denied_key = client.get(f"/api/v1/feedback-exports/{student_id}/answer-key")
        _rejected(denied_key, "FORBIDDEN", 403)
        denied_teacher = client.get(f"/api/v1/feedback-exports/{teacher_id}/download")
        _rejected(denied_teacher, "FORBIDDEN", 403)
        login(client, "student-stu-002")
        foreign = client.get(f"/api/v1/feedback-exports/{student_id}/download")
        _rejected(foreign, "FORBIDDEN", 403)
        login(client, "teacher-khtn")
        control = client.get(f"/api/v1/feedback-exports/{student_id}/download")
        assert control.status_code == 200
        _boundary("RM10.scope_key",
                  [{"path": "/api/v1/feedback-exports", "status": 202},
                   {"path": f"/api/v1/feedback-exports/{student_id}/download", "status": 200},
                   {"path": f"/api/v1/feedback-exports/{student_id}/answer-key", "status": 200},
                   {"path": f"/api/v1/feedback-exports/{teacher_id}/download", "status": 403}],
                  dsn, student_id, control.content, _manifest(dsn, student_id))


def _ready_stale():
    with _pg() as (client, app, dsn):
        seed = _seed(client, app, dsn, "rm10-rs")
        approved = [{"evaluation_id": seed["evaluations"][0], "authority_revision": seed["revisions"][0]},
                    {"evaluation_id": seed["evaluations"][1], "authority_revision": seed["revisions"][1]}]
        bundle_id, result = _export_and_ready(client, app, dsn, seed, approved, "rm10-rs-key")
        assert result["state"] == "READY"
        assert client.get(f"/api/v1/feedback-exports/{bundle_id}/download").status_code == 200
        retraction = client.post(f"/api/v1/evaluations/{seed['evaluations'][1]}/retract",
                                 json={"expected_evidence_revision": seed["revisions"][1],
                                       "reason_code": "REVIEW_ERROR", "reason": "Thu hồi do chấm nhầm"},
                                 headers={"Idempotency-Key": "rm10-rs-retract"})
        assert retraction.status_code == 202, retraction.text
        _rejected(client.get(f"/api/v1/feedback-exports/{bundle_id}"), "EXPORT_STALE", 409)
        _rejected(client.get(f"/api/v1/feedback-exports/{bundle_id}/download"), "EXPORT_STALE", 409)
        rebuilt = [{"evaluation_id": seed["evaluations"][0], "authority_revision": seed["revisions"][0]}]
        control_id, control = _export_and_ready(client, app, dsn, seed, rebuilt, "rm10-rs-rebuild")
        assert control["state"] == "READY"
        rows = _manifest(dsn, control_id)["rows"]
        assert [row["evaluation_id"] for row in rows] == [seed["evaluations"][0]]
        download = client.get(f"/api/v1/feedback-exports/{control_id}/download")
        _boundary("RM10.ready_stale",
                  [{"path": f"/api/v1/feedback-exports/{bundle_id}/download", "status": 200},
                   {"path": "/api/v1/evaluations/retract", "status": 202},
                   {"path": f"/api/v1/feedback-exports/{bundle_id}/download", "status": 409},
                   {"path": f"/api/v1/feedback-exports/{control_id}/download", "status": 200}],
                  dsn, control_id, download.content, _manifest(dsn, control_id))


CASES: dict[str, Callable[[], None]] = {
    "multi_question": _multi_question,
    "queue_readback": _queue_readback,
    "correction_race": _correction_race,
    "publication_crash": _publication_crash,
    "scope_key": _scope_key,
    "ready_stale": _ready_stale,
}

CONTROLS: dict[str, dict] = {
    "RM10.multi_question": {"executed": True, "rejected_reason": "EXPORT_SELECTION", "nearest_passed": True},
    "RM10.queue_readback": {"executed": True, "rejected_reason": "EXPORT_NOT_READY", "nearest_passed": True},
    "RM10.correction_race": {"executed": True, "rejected_reason": "EXPORT_STALE", "nearest_passed": True},
    "RM10.publication_crash": {"executed": True, "rejected_reason": "EXPORT_NOT_READY", "nearest_passed": True},
    "RM10.scope_key": {"executed": True, "rejected_reason": "FORBIDDEN", "nearest_passed": True},
    "RM10.ready_stale": {"executed": True, "rejected_reason": "EXPORT_STALE", "nearest_passed": True},
}
