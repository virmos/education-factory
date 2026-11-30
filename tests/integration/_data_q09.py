from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import socket
import sys
import time
from collections.abc import Callable
from types import SimpleNamespace
from uuid import UUID

import fitz
import psycopg
from docx import Document
from openpyxl import load_workbook
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from khtn.application.exports import FEEDBACK_BUNDLE_COLUMNS, run_feedback_once
from khtn.domain import aggregate_snapshot as agg
from khtn.domain.scope import Principal
from scripts.rehearse_accessibility import Browser
from scripts.seed_mvc import fixture_id
from tests.integration._assessment import (
    CLASS_8A1,
    TENANT,
    create_question,
    score_now,
    submit,
)
from tests.integration.conftest import login
from tests.integration._data_harness import emit, emit_browser, pg, serve

FUNCTION = "test_revision_parity"
CONCEPT = "KHTN8.CHEM.MASS_CONSERVATION"
OTHER_CONCEPT = "KHTN8.CHEM.MOLE_CONCEPT"
ANSWER = "Khối lượng các chất phản ứng bằng khối lượng sản phẩm trong bình kín."
STUDENT_A = fixture_id("stu-001")
STUDENT_B = fixture_id("stu-002")
FORMULA_FEEDBACK = "=SUM(1,2) Nhận xét đã sửa"
PLAIN_FEEDBACK = "Nhận xét gốc trước khi sửa"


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
             "benchmark_exemplars": ["Khối lượng các chất phản ứng bằng khối lượng sản phẩm"]},
            {"id": "crit_apply", "name": "Vận dụng tính toán", "max_points": 3.0,
             "description": "Áp dụng định luật để giải thích hoặc tính khối lượng chất",
             "benchmark_exemplars": ["Khối lượng sản phẩm bằng tổng khối lượng chất tham gia"]},
        ]},
    }


def _assignment(client, question_ids, key):
    body = {"class_id": str(CLASS_8A1), "title": "Bài tập KHTN",
            "question_ids": list(question_ids), "allow_late_submissions": False}
    response = client.post("/api/v1/assessment/assignments", json=body,
                           headers={"Idempotency-Key": key})
    assert response.status_code == 201, response.text
    return response.json()


def _fetch(dsn, sql, params=()):
    with psycopg.connect(dsn, row_factory=dict_row) as connection:
        return connection.execute(sql, params).fetchone()


def _fetchall(dsn, sql, params=()):
    with psycopg.connect(dsn, row_factory=dict_row) as connection:
        return connection.execute(sql, params).fetchall()


def _principal(dsn, subject):
    row = _fetch(dsn, "SELECT tenant_id,user_id,id FROM accounts WHERE issuer='local-synthetic' "
                      "AND subject=%s", (subject,))
    return Principal(row["tenant_id"], row["user_id"], row["id"], "", "", "SYNTHETIC_LOCAL_ONLY")


def _served(app):
    settings = app.state.settings
    view = SimpleNamespace(
        database_url=settings.database_url.get_secret_value(),
        identity_database_url=settings.identity_database_url.get_secret_value(),
        public_origin=settings.public_origin,
    )
    return SimpleNamespace(state=SimpleNamespace(settings=view))


def _correct(client, evaluation_id, total, law, apply_points, feedback, expected, key):
    response = client.post(
        f"/api/v1/evaluations/{evaluation_id}/correct",
        json={"override_total_score": total,
              "criteria_overrides": [{"criterion_id": "crit_law", "awarded_points": law},
                                     {"criterion_id": "crit_apply", "awarded_points": apply_points}],
              "updated_feedback": feedback,
              "reason": "Đối chiếu bài gốc, nhập nhầm điểm tiêu chí",
              "expected_evidence_revision": expected},
        headers={"Idempotency-Key": key},
    )
    assert response.status_code == 200, response.text
    return response.json()


def _setup_corrected(client, app, dsn, prefix):
    login(client, "teacher-khtn")
    question = create_question(client, body=_question_body(), key=f"{prefix}-q")
    assignment = _assignment(client, [question["id"]], f"{prefix}-a")
    login(client, "student-stu-001")
    receipt = submit(client, assignment["id"], question["id"], ANSWER, key=f"{prefix}-s")
    assert receipt.status_code == 201, receipt.text
    submission_id = receipt.json()["submission_id"]
    worker_result = score_now(app)
    assert worker_result["state"] == "SCORED", worker_result
    login(client, "teacher-khtn")
    evaluation_id = client.get(f"/api/v1/submissions/{submission_id}").json()["evaluation"]["id"]
    approved = client.post(f"/api/v1/evaluations/{evaluation_id}/approve", json={},
                           headers={"Idempotency-Key": f"{prefix}-approve"})
    assert approved.status_code == 200, approved.text
    approved_revision = approved.json()["evidence_revision"]
    baseline = _correct(client, evaluation_id, 3.5, 1.5, 2.0, PLAIN_FEEDBACK,
                        approved_revision, f"{prefix}-baseline")
    baseline_revision = baseline["evidence_revision"]
    corrected = _correct(client, evaluation_id, 4.0, 1.5, 2.5, FORMULA_FEEDBACK,
                         baseline_revision, f"{prefix}-correct")
    assert corrected["evidence_revision"] == baseline_revision + 1, corrected
    assert corrected["total_score"] == 4.0, corrected
    return {
        "question_id": question["id"], "assignment_id": assignment["id"],
        "submission_id": submission_id, "evaluation_id": evaluation_id,
        "approved_revision": approved_revision, "baseline_revision": baseline_revision,
        "revision": corrected["evidence_revision"], "worker": worker_result,
    }


def _emit_worker(name, app, dsn, submission_id):
    intent = _fetch(dsn, "SELECT status,attempts,lease_until FROM outbox_scoring_intents "
                         "WHERE tenant_id=%s AND submission_id=%s", (TENANT, UUID(submission_id)))
    emit("worker-trace", name, {"function": "khtn.worker.run_scoring_once", "submission_id": submission_id,
                                "intent_status": intent["status"], "attempts": intent["attempts"]})
    emit("process-identity", name, {"pid": os.getpid(), "host": socket.gethostname(),
                                    "python": sys.version.split()[0],
                                    "build_version": app.state.settings.build_version,
                                    "deployment_id": app.state.settings.deployment_id,
                                    "tenant_id": str(TENANT)})
    emit("lease-event", name, {"intent_status": intent["status"], "attempts": intent["attempts"],
                               "lease_until": str(intent["lease_until"])})


def _create_bundle(client, assignment_id, selections, fmt, key):
    body = {"class_id": str(CLASS_8A1), "assignment_id": assignment_id, "format": fmt,
            "audience": "STUDENT", "selections": selections}
    response = client.post("/api/v1/feedback-exports", json=body, headers={"Idempotency-Key": key})
    assert response.status_code == 202, response.text
    return response.json()


def _ready_bundle(client, app, dsn, assignment_id, selections, fmt, key):
    created = _create_bundle(client, assignment_id, selections, fmt, key)
    bundle_id = created["id"]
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


def _emit_download(name, raw, manifest, ext):
    emit("download-bytes", name, raw)
    emit("download-manifest", name, {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                                     "ext": ext, "rows": manifest.get("rows"),
                                     "revision_watermark": manifest.get("revision_watermark")})


def _teacher_correction():
    with pg() as (client, app, dsn):
        seed = _setup_corrected(client, app, dsn, "q09-tc")
        row = _fetch(dsn, "SELECT total_score,max_score,criteria_scores,state FROM student_evaluations "
                          "WHERE tenant_id=%s AND id=%s", (TENANT, UUID(seed["evaluation_id"])))
        assert float(row["total_score"]) == 4.0, row
        assert float(row["max_score"]) == 5.0, row
        assert [item["awarded_points"] for item in row["criteria_scores"]] == [1.5, 2.5], row
        assert row["state"] == "TEACHER_APPROVED", row
        head = _fetch(dsn, "SELECT evidence_revision FROM evaluation_evidence_heads WHERE tenant_id=%s "
                           "AND evaluation_id=%s", (TENANT, UUID(seed["evaluation_id"])))
        assert head["evidence_revision"] == seed["revision"] == 3, head
        eligible = _fetch(dsn, """SELECT h.evidence_revision, e.total_score FROM student_evaluations e
                                  JOIN evaluation_evidence_heads h ON h.tenant_id=e.tenant_id AND h.evaluation_id=e.id
                                  WHERE e.tenant_id=%s AND e.id=%s""",
                          (TENANT, UUID(seed["evaluation_id"])))
        assert eligible["evidence_revision"] == 3 and float(eligible["total_score"]) == 4.0, eligible
        emit("api-trace", "teacher_correction",
             [{"path": "/api/v1/evaluations/approve", "status": 200, "revision": seed["approved_revision"]},
              {"path": "/api/v1/evaluations/correct", "status": 200, "revision": seed["baseline_revision"]},
              {"path": "/api/v1/evaluations/correct", "status": 200, "revision": seed["revision"]}])
        emit("db-readback", "teacher_correction",
             {"total_score": float(row["total_score"]), "max_score": float(row["max_score"]),
              "criteria": [{"criterion_id": item["criterion_id"], "awarded_points": item["awarded_points"]}
                           for item in row["criteria_scores"]], "evidence_revision": head["evidence_revision"]})
        _emit_worker("teacher_correction", app, dsn, seed["submission_id"])


def _student_login_js(subject):
    return """async () => {
      await page.waitForFunction(() => document.querySelectorAll('#account option').length > 1);
      await page.evaluate((value) => { document.querySelector('#account').value = value; }, %s);
      await page.evaluate(() => document.getElementById('login-button').click());
      await page.waitForSelector('#workspace:not([hidden])');
      return true;
    }""" % json.dumps(subject)


def _open_retry(browser, path, attempts=6, delay=3.0):
    last = None
    for _ in range(attempts):
        try:
            browser.open(path)
            return
        except RuntimeError as error:
            last = error
            time.sleep(delay)
    raise last


def _learner_readback():
    with pg() as (client, app, dsn):
        seed = _setup_corrected(client, app, dsn, "q09-lr")
        login(client, "student-stu-001")
        status = client.get(f"/api/v1/submissions/{seed['submission_id']}")
        assert status.status_code == 200, status.text
        evaluation = status.json()["evaluation"]
        assert evaluation["total_score"] == 4.0 and evaluation["max_score"] == 5.0, evaluation
        assert evaluation["state"] == "TEACHER_APPROVED", evaluation
        with serve(_served(app)) as origin:
            browser = Browser(origin)
            try:
                _open_retry(browser, "/student_exam.html")
                browser.install_network()
                browser.run(_student_login_js("student-stu-001"))
                fetched = browser.run("""async () => {
                  return await page.evaluate(async (sid) => {
                    const response = await fetch('/api/v1/submissions/' + sid);
                    return {status: response.status, body: await response.json()};
                  }, %s);
                }""" % json.dumps(seed["submission_id"]))
                assert fetched["status"] == 200, fetched
                assert fetched["body"]["evaluation"]["total_score"] == 4.0, fetched
                emit_browser(browser, "learner_readback")
            finally:
                browser.close()
        emit("api-trace", "learner_readback",
             [{"path": f"/api/v1/submissions/{seed['submission_id']}", "status": 200,
               "total_score": evaluation["total_score"]}])
        emit("db-readback", "learner_readback",
             {"evaluation": {"total_score": evaluation["total_score"], "max_score": evaluation["max_score"],
                             "state": evaluation["state"], "revision": seed["revision"]}})
        _emit_worker("learner_readback", app, dsn, seed["submission_id"])


def _aggregate():
    with pg() as (client, app, dsn):
        seed = _setup_corrected(client, app, dsn, "q09-ag")
        actor = _principal(dsn, "teacher-khtn")
        with app.state.db.transaction(actor) as connection:
            rows = agg._evidence_rows(connection, TENANT, CLASS_8A1, [CONCEPT])
            snapshot = agg.build_snapshot(connection, actor, CLASS_8A1, [CONCEPT], use_cache=False)
        approved = [row for row in rows if row["state"] == "TEACHER_APPROVED"]
        assert len(approved) == 1, rows
        assert float(approved[0]["total_score"]) == 4.0 and float(approved[0]["max_score"]) == 5.0, approved
        statistics = agg._statistics(approved)
        assert statistics["mean_score_ratio"] == "0.8", statistics
        assert statistics["grading_derived_count"] == 1, statistics
        item = snapshot["per_concept"][0]
        assert item["eligible_count"] == 1 and item["concept_binding"] == "PINNED", item
        assert snapshot["state"] == "UNKNOWN" and "LOW_COVERAGE" in snapshot["reason_codes"], snapshot
        emit("api-trace", "aggregate",
             [{"path": "/api/v1/analytics/class/{class}/aggregate-snapshot", "status": 200,
               "eligible_count": item["eligible_count"], "mean_score_ratio": statistics["mean_score_ratio"]}])
        emit("db-readback", "aggregate",
             {"mean_score_ratio": statistics["mean_score_ratio"], "eligible_count": item["eligible_count"],
              "concept_binding": item["concept_binding"], "evidence_revision": seed["revision"],
              "rows": [{"id": str(row["id"]), "state": row["state"], "total_score": float(row["total_score"])}
                       for row in rows]})
        _emit_worker("aggregate", app, dsn, seed["submission_id"])


def _csv_case():
    with pg() as (client, app, dsn):
        seed = _setup_corrected(client, app, dsn, "q09-csv")
        selections = [{"evaluation_id": seed["evaluation_id"], "authority_revision": seed["revision"]}]
        bundle_id, manifest = _ready_bundle(client, app, dsn, seed["assignment_id"], selections, "csv", "q09-csv-b")
        raw = _download(client, bundle_id)
        rows = list(csv.reader(io.StringIO(raw.decode("utf-8-sig"))))
        assert rows[0] == list(FEEDBACK_BUNDLE_COLUMNS), rows[0]
        assert len(rows) == 2, rows
        record = dict(zip(rows[0], rows[1]))
        assert record["authority_revision"] == str(seed["revision"]) == "3", record
        assert record["awarded_ticks"] == "4.0" and record["tick_scale"] == "5.0", record
        assert record["feedback_text"] == "'" + FORMULA_FEEDBACK, record
        assert record["feedback_text"].startswith("'="), record
        assert manifest["rows"][0]["feedback_text"] == FORMULA_FEEDBACK, manifest["rows"][0]
        emit("api-trace", "csv",
             [{"path": "/api/v1/feedback-exports", "status": 202},
              {"path": f"/api/v1/feedback-exports/{bundle_id}/download", "status": 200, "bytes": len(raw)}])
        emit("db-readback", "csv", {"columns": list(FEEDBACK_BUNDLE_COLUMNS), "row": record})
        _emit_download("csv", raw, manifest, "csv")


def _xlsx_case():
    with pg() as (client, app, dsn):
        seed = _setup_corrected(client, app, dsn, "q09-xlsx")
        selections = [{"evaluation_id": seed["evaluation_id"], "authority_revision": seed["revision"]}]
        bundle_id, manifest = _ready_bundle(client, app, dsn, seed["assignment_id"], selections, "xlsx",
                                            "q09-xlsx-b")
        raw = _download(client, bundle_id)
        workbook = load_workbook(io.BytesIO(raw), read_only=False)
        sheet = workbook.active
        rows = list(sheet.iter_rows())
        header = [cell.value for cell in rows[0]]
        assert header == list(FEEDBACK_BUNDLE_COLUMNS), header
        assert len(rows) == 2, rows
        record = dict(zip(header, [cell.value for cell in rows[1]]))
        assert record["authority_revision"] == str(seed["revision"]) == "3", record
        assert record["awarded_ticks"] == "4.0" and record["tick_scale"] == "5.0", record
        assert record["feedback_text"] == "'" + FORMULA_FEEDBACK, record
        for cell in rows[1]:
            assert cell.data_type == "s", (cell.coordinate, cell.data_type)
            assert cell.number_format == "@", (cell.coordinate, cell.number_format)
        emit("api-trace", "xlsx",
             [{"path": "/api/v1/feedback-exports", "status": 202},
              {"path": f"/api/v1/feedback-exports/{bundle_id}/download", "status": 200, "bytes": len(raw)}])
        emit("db-readback", "xlsx", {"cell_types": [cell.data_type for cell in rows[1]],
                                     "number_formats": [cell.number_format for cell in rows[1]],
                                     "row": {key: str(value) for key, value in record.items()}})
        _emit_download("xlsx", raw, manifest, "xlsx")


def _pdf_case():
    with pg() as (client, app, dsn):
        seed = _setup_corrected(client, app, dsn, "q09-pdf")
        selections = [{"evaluation_id": seed["evaluation_id"], "authority_revision": seed["revision"]}]
        bundle_id, manifest = _ready_bundle(client, app, dsn, seed["assignment_id"], selections, "pdf", "q09-pdf-b")
        raw = _download(client, bundle_id)
        assert raw.startswith(b"%PDF-"), raw[:8]
        assert b"%KHtnFeedback " in raw, "producer metadata present but not used as oracle"
        document = fitz.open(stream=raw, filetype="pdf")
        text = "\n".join(page.get_text() for page in document)
        assert "Minh Nguyễn" in text, text
        assert "4.0/5.0" in text, text
        assert FORMULA_FEEDBACK in text, text
        assert f"revision={seed['revision']}" in text, text
        emit("api-trace", "pdf",
             [{"path": "/api/v1/feedback-exports", "status": 202},
              {"path": f"/api/v1/feedback-exports/{bundle_id}/download", "status": 200, "bytes": len(raw)}])
        emit("db-readback", "pdf", {"visible_text": text, "revision": seed["revision"]})
        _emit_download("pdf", raw, manifest, "pdf")


def _docx_case():
    with pg() as (client, app, dsn):
        seed = _setup_corrected(client, app, dsn, "q09-docx")
        selections = [{"evaluation_id": seed["evaluation_id"], "authority_revision": seed["revision"]}]
        bundle_id, manifest = _ready_bundle(client, app, dsn, seed["assignment_id"], selections, "docx",
                                            "q09-docx-b")
        raw = _download(client, bundle_id)
        document = Document(io.BytesIO(raw))
        paragraphs = [paragraph.text for paragraph in document.paragraphs]
        text = "\n".join(paragraphs)
        assert "Minh Nguyễn" in text, paragraphs
        assert "4.0/5.0" in text, paragraphs
        assert FORMULA_FEEDBACK in text, paragraphs
        assert f"revision={seed['revision']}" in text, paragraphs
        emit("api-trace", "docx",
             [{"path": "/api/v1/feedback-exports", "status": 202},
              {"path": f"/api/v1/feedback-exports/{bundle_id}/download", "status": 200, "bytes": len(raw)}])
        emit("db-readback", "docx", {"paragraphs": paragraphs, "revision": seed["revision"]})
        _emit_download("docx", raw, manifest, "docx")


def _retraction():
    with pg() as (client, app, dsn):
        seed = _setup_corrected(client, app, dsn, "q09-ret")
        selections = [{"evaluation_id": seed["evaluation_id"], "authority_revision": seed["revision"]}]
        bundle_id, _manifest = _ready_bundle(client, app, dsn, seed["assignment_id"], selections, "csv",
                                             "q09-ret-b")
        assert _download(client, bundle_id)
        retraction = client.post(
            f"/api/v1/evaluations/{seed['evaluation_id']}/retract",
            json={"expected_evidence_revision": seed["revision"], "reason_code": "REVIEW_ERROR",
                  "reason": "Thu hồi do chấm nhầm để kiểm chứng tính nhất quán."},
            headers={"Idempotency-Key": "q09-ret-retract"})
        assert retraction.status_code == 202, retraction.text
        stale_status = client.get(f"/api/v1/feedback-exports/{bundle_id}")
        assert stale_status.status_code == 409, stale_status.text
        assert stale_status.json()["error"]["code"] == "EXPORT_STALE", stale_status.text
        stale_download = client.get(f"/api/v1/feedback-exports/{bundle_id}/download")
        assert stale_download.status_code == 409, stale_download.text
        rebuilt = client.post("/api/v1/feedback-exports",
                              json={"class_id": str(CLASS_8A1), "assignment_id": seed["assignment_id"],
                                    "format": "csv", "audience": "STUDENT", "selections": selections},
                              headers={"Idempotency-Key": "q09-ret-rebuild"})
        assert rebuilt.status_code == 409, rebuilt.text
        assert rebuilt.json()["error"]["code"] == "EXPORT_STALE", rebuilt.text
        actor = _principal(dsn, "teacher-khtn")
        with app.state.db.transaction(actor) as connection:
            rows = agg._evidence_rows(connection, TENANT, CLASS_8A1, [CONCEPT])
        approved = [row for row in rows if row["state"] == "TEACHER_APPROVED"]
        assert approved == [], rows
        assert agg._statistics(approved)["mean_score_ratio"] is None
        state = _fetch(dsn, "SELECT state FROM student_evaluations WHERE tenant_id=%s AND id=%s",
                       (TENANT, UUID(seed["evaluation_id"])))
        assert state["state"] == "RETRACTED", state
        emit("api-trace", "retraction",
             [{"path": f"/api/v1/feedback-exports/{bundle_id}/download", "status": 200},
              {"path": "/api/v1/evaluations/retract", "status": 202},
              {"path": f"/api/v1/feedback-exports/{bundle_id}/download", "status": 409, "code": "EXPORT_STALE"},
              {"path": "/api/v1/feedback-exports", "status": 409, "code": "EXPORT_STALE"}])
        emit("db-readback", "retraction",
             {"evaluation_state": state["state"], "eligible_approved_rows": len(approved),
              "aggregate_mean_score_ratio": agg._statistics(approved)["mean_score_ratio"]})
        _emit_worker("retraction", app, dsn, seed["submission_id"])


def _legacy_empty_snapshot():
    with pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        question = create_question(client, body=_question_body(), key="q09-legacy-q")
        assignment = _assignment(client, [question["id"]], "q09-legacy-a")
        rubric_id = _fetch(dsn, "SELECT id FROM question_rubrics WHERE tenant_id=%s AND question_id=%s "
                                "ORDER BY version DESC LIMIT 1", (TENANT, UUID(question["id"])))["id"]
        submission_id, evaluation_id = fixture_id("q09-legacy-sub"), fixture_id("q09-legacy-eval")
        teacher = _principal(dsn, "teacher-khtn")
        with psycopg.connect(dsn) as connection:
            connection.execute(
                """INSERT INTO student_submissions(tenant_id,id,assignment_id,student_id,question_id,rubric_id,
                     answer_text,question_snapshot,rubric_snapshot,idempotency_key,status)
                   VALUES(%s,%s,%s,%s,%s,%s,'ok',%s,%s,%s,'SCORED')""",
                (TENANT, submission_id, assignment["id"], STUDENT_B, question["id"], rubric_id,
                 Jsonb({}), Jsonb({}), "q09-legacy"))
            connection.execute(
                """INSERT INTO student_evaluations(tenant_id,id,submission_id,total_score,max_score,criteria_scores,
                     feedback_text,confidence_score,state,reviewed_by,reviewed_at)
                   VALUES(%s,%s,%s,8,10,%s,'ok',0.9,'TEACHER_APPROVED',%s,now()-interval '1 hour')""",
                (TENANT, evaluation_id, submission_id, Jsonb([]), teacher.user_id))
            connection.commit()
        with app.state.db.transaction(teacher) as connection:
            legacy = agg.build_snapshot(connection, teacher, CLASS_8A1, [CONCEPT], use_cache=False)
            missing = agg.build_snapshot(connection, teacher, CLASS_8A1, [OTHER_CONCEPT], use_cache=False)
        legacy_item = legacy["per_concept"][0]
        missing_item = missing["per_concept"][0]
        assert legacy_item["concept_binding"] == "LEGACY_UNBOUND", legacy_item
        assert legacy_item["legacy_unbound_count"] == 1 and legacy_item["pinned_count"] == 0, legacy_item
        assert CONCEPT in legacy["legacy_unbound_concepts"], legacy["legacy_unbound_concepts"]
        assert missing_item["concept_binding"] is None, missing_item
        assert missing_item["eligible_count"] == 0, missing_item
        assert OTHER_CONCEPT not in legacy["legacy_unbound_concepts"], legacy["legacy_unbound_concepts"]
        emit("api-trace", "legacy_empty_snapshot",
             [{"path": "/api/v1/analytics/class/{class}/aggregate-snapshot", "status": 200,
               "legacy_binding": legacy_item["concept_binding"], "missing_binding": missing_item["concept_binding"]}])
        emit("db-readback", "legacy_empty_snapshot",
             {"legacy": legacy_item, "missing": missing_item,
              "legacy_unbound_concepts": legacy["legacy_unbound_concepts"]})


def _unchanged_control():
    with pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        question_a = create_question(client, body=_question_body(), key="q09-uc-qa")
        question_b = create_question(client, body=_question_body(), key="q09-uc-qb")
        assignment = _assignment(client, [question_a["id"], question_b["id"]], "q09-uc-a")
        login(client, "student-stu-001")
        receipt_a = submit(client, assignment["id"], question_a["id"], ANSWER, key="q09-uc-sa")
        assert receipt_a.status_code == 201, receipt_a.text
        login(client, "student-stu-002")
        receipt_b = submit(client, assignment["id"], question_b["id"], ANSWER, key="q09-uc-sb")
        assert receipt_b.status_code == 201, receipt_b.text
        for _ in range(2):
            result = score_now(app)
            if result is None:
                break
        login(client, "teacher-khtn")
        evaluation_a = client.get(f"/api/v1/submissions/{receipt_a.json()['submission_id']}").json()["evaluation"]["id"]
        evaluation_b = client.get(f"/api/v1/submissions/{receipt_b.json()['submission_id']}").json()["evaluation"]["id"]
        approved_a = client.post(f"/api/v1/evaluations/{evaluation_a}/approve", json={},
                                 headers={"Idempotency-Key": "q09-uc-appa"}).json()
        approved_b = client.post(f"/api/v1/evaluations/{evaluation_b}/approve", json={},
                                 headers={"Idempotency-Key": "q09-uc-appb"}).json()
        control = _correct(client, evaluation_b, 2.5, 1.0, 1.5, "Nhận xét học sinh đối chứng",
                           approved_b["evidence_revision"], "q09-uc-cb")
        corrected_a = _correct(client, evaluation_a, 4.0, 1.5, 2.5, FORMULA_FEEDBACK,
                               approved_a["evidence_revision"], "q09-uc-ca")
        control_after = _fetch(dsn, "SELECT total_score,criteria_scores,state FROM student_evaluations "
                                    "WHERE tenant_id=%s AND id=%s", (TENANT, UUID(evaluation_b)))
        assert float(control_after["total_score"]) == 2.5, control_after
        assert [item["awarded_points"] for item in control_after["criteria_scores"]] == [1.0, 1.5], control_after
        head_b = _fetch(dsn, "SELECT evidence_revision FROM evaluation_evidence_heads WHERE tenant_id=%s "
                             "AND evaluation_id=%s", (TENANT, UUID(evaluation_b)))
        assert head_b["evidence_revision"] == control["evidence_revision"], head_b
        selections = [{"evaluation_id": evaluation_a, "authority_revision": corrected_a["evidence_revision"]},
                      {"evaluation_id": evaluation_b, "authority_revision": control["evidence_revision"]}]
        bundle_id, manifest = _ready_bundle(client, app, dsn, assignment["id"], selections, "csv", "q09-uc-b")
        raw = _download(client, bundle_id)
        records = {row["evaluation_id"]: row for row in manifest["rows"]}
        assert float(records[evaluation_a]["awarded_ticks"]) == 4.0, records
        assert float(records[evaluation_b]["awarded_ticks"]) == 2.5, records
        assert records[evaluation_b]["authority_revision"] == control["evidence_revision"], records
        assert evaluation_b in raw.decode("utf-8-sig"), "authorized download includes control row"
        emit("api-trace", "unchanged_control",
             [{"path": "/api/v1/evaluations/correct", "status": 200, "target": "learner-A"},
              {"path": f"/api/v1/feedback-exports/{bundle_id}/download", "status": 200, "target": "both"}])
        emit("db-readback", "unchanged_control",
             {"control_total_score": float(control_after["total_score"]),
              "control_criteria": [item["awarded_points"] for item in control_after["criteria_scores"]],
              "control_revision": head_b["evidence_revision"], "rows": len(manifest["rows"])})
        _emit_worker("unchanged_control", app, dsn, receipt_b.json()["submission_id"])
        _emit_download("unchanged_control", raw, manifest, "csv")


CASES: dict[str, Callable[[], None]] = {
    "teacher_correction": _teacher_correction,
    "learner_readback": _learner_readback,
    "aggregate": _aggregate,
    "csv": _csv_case,
    "xlsx": _xlsx_case,
    "pdf": _pdf_case,
    "docx": _docx_case,
    "retraction": _retraction,
    "legacy_empty_snapshot": _legacy_empty_snapshot,
    "unchanged_control": _unchanged_control,
}
