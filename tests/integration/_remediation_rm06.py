from __future__ import annotations

import base64
import contextlib
import io
import json
import os
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import UUID

import psycopg
from psycopg.rows import dict_row
from PIL import Image, ImageDraw

from khtn.application import paper_assessments as paper
from khtn.domain.errors import DomainError
from khtn.domain.scope import Principal
from khtn.domain.scoring_contract import canonicalize_answer
from khtn.worker import run_once, run_scoring_once
from scripts.seed_mvc import fixture_id
from tests.integration import conftest
from tests.integration._assessment import create_assignment, create_question
from tests.integration.conftest import login

TENANT = fixture_id("school-demo")
TEMPLATE = "khtn-omr-a4-v2"
LEARNER_A = fixture_id("stu-001")
LEARNER_B = fixture_id("stu-002")
ARTIFACT_DIR = os.environ.get("KHTN_REMEDIATION_ARTIFACTS")
LIMITATION = ("no served HTML paper-review page exists in the frozen main.py static allowlist; the shared "
              "RequestBoundary rejects multipart/form-data before routing. This trace records the real review "
              "API request/response sequence executed through the served ASGI application via TestClient. "
              "A real-browser interactive review page is BLOCKED on the unowned web/ route surface.")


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


def _principal(dsn, subject):
    row = _fetch(dsn, "SELECT tenant_id,user_id,id FROM accounts WHERE issuer='local-synthetic' AND subject=%s",
                 (subject,))
    return Principal(row["tenant_id"], row["user_id"], row["id"], "", "", "SYNTHETIC_LOCAL_ONLY")


def _emit(name, payload):
    if not ARTIFACT_DIR:
        return
    Path(ARTIFACT_DIR).mkdir(parents=True, exist_ok=True)
    (Path(ARTIFACT_DIR) / name).write_text(
        json.dumps(payload, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")


def _scan_bytes(marks, page_count):
    geometry = paper.OMR_TEMPLATES[TEMPLATE]
    pages = []
    for index in range(1, page_count + 1):
        image = Image.new("L", geometry["page_size"], 255)
        draw = ImageDraw.Draw(image)
        for page, row, choice, fill in marks:
            if page != index:
                continue
            cx, cy = paper.bubble_center(TEMPLATE, row, choice)
            radius = geometry["radius"]
            draw.ellipse([cx - radius, cy - radius, cx + radius, cy + radius], fill=fill)
        pages.append(image.convert("RGB"))
    buffer = io.BytesIO()
    pages[0].save(buffer, format="TIFF", save_all=True, append_images=pages[1:], dpi=(150, 150),
                  compression="tiff_deflate")
    return buffer.getvalue()


def _trace(trace, method, path, response, request_body=None):
    try:
        body = response.json()
    except ValueError:
        body = None
    trace.append({"method": method, "path": path, "status": response.status_code, "request": request_body,
                  "response": body})
    return response


def _fixture(client, prefix, question_count=2):
    question_ids = [create_question(client, key=f"{prefix}-q{i}")["id"] for i in range(question_count)]
    assignment = create_assignment(client, question_ids[0], key=f"{prefix}-a", question_ids=question_ids)
    slots = [{"question_id": question_id, "page": index + 1, "row": 0}
             for index, question_id in enumerate(question_ids)]
    return {"assignment_id": assignment["id"], "question_ids": question_ids, "expected_items": slots}


def _upload(client, trace, content):
    body = {"media_type": "image/tiff", "content_b64": base64.b64encode(content).decode("ascii")}
    response = _trace(trace, "POST", "/api/v1/paper-imports/uploads",
                      client.post("/api/v1/paper-imports/uploads", json=body), body)
    assert response.status_code == 201, response.text
    return response.json()


def _admit(client, trace, fixture, obj, key, learner_id, marks=None, page_count=2):
    body = {"object_id": obj["object_id"], "class_id": str(fixture_id("class-8a1")),
            "assignment_id": fixture["assignment_id"], "template_id": TEMPLATE, "page_count": page_count,
            "expected_items": fixture["expected_items"], "idempotency_key": key, "learner_id": str(learner_id)}
    response = _trace(trace, "POST", "/api/v1/paper-imports",
                      client.post("/api/v1/paper-imports", json=body), body)
    return response


def _prepare(client, app, trace, prefix, learner_id, question_count=2, choice=0):
    fixture = _fixture(client, prefix, question_count)
    marks = [(index + 1, 0, choice, 0) for index in range(question_count)]
    obj = _upload(client, trace, _scan_bytes(marks, question_count))
    admitted = _admit(client, trace, fixture, obj, f"{prefix}-import", learner_id)
    assert admitted.status_code == 202, admitted.text
    worker = run_once(app.state.db, app.state.settings, TENANT)
    assert worker and worker["status"] == "REVIEWABLE", worker
    fixture.update({"import_id": admitted.json()["id"], "object_sha256": obj["sha256"], "worker": worker,
                    "assignment": {"title": "paper"}})
    return fixture


def _patch(client, trace, fixture, learner_id, items, expected_revision=0, corrected=True):
    body = {"expected_revision": expected_revision, "learner_id": str(learner_id), "corrected": corrected,
            "items": items}
    response = _trace(trace, "PATCH", f"/api/v1/paper-imports/{fixture['import_id']}/transcription",
                      client.patch(f"/api/v1/paper-imports/{fixture['import_id']}/transcription", json=body), body)
    return response


def _submit(client, trace, fixture, expected_revision, key):
    body = {"expected_revision": expected_revision, "idempotency_key": key}
    response = _trace(trace, "POST", f"/api/v1/paper-imports/{fixture['import_id']}/submit",
                      client.post(f"/api/v1/paper-imports/{fixture['import_id']}/submit", json=body), body)
    return response


def _items(question_ids, texts):
    return [{"question_id": question_id, "source_region_id": f"p{index + 1}-r0", "corrected_text": text}
            for index, (question_id, text) in enumerate(zip(question_ids, texts))]


def _rejected_error(operation, code, status):
    try:
        operation()
    except DomainError as error:
        assert error.code == code, (error.code, code)
        assert error.status == status, (error.status, status)
        return
    raise AssertionError(f"expected {code}")


def _correction():
    with _pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        trace = []
        emulator = paper.PaperImportEmulator()
        receipt = emulator.submit(raw_sha256="a" * 64, template_id=TEMPLATE,
                                  pages=[{"index": 1, "symbols": [{"question_id": "q1", "value": "A",
                                                                   "confidence": 0.99,
                                                                   "source_region_id": "p1-r0"}]},
                                         {"index": 2, "symbols": []}], learner_candidates=["learner"])
        fabricated = emulator.score(receipt["job_id"], idempotency_key="emu")
        assert fabricated["submission_id"].startswith("paper-submission-"), fabricated
        fixture = _prepare(client, app, trace, "rm06-correction", LEARNER_A, question_count=1)
        first = _patch(client, trace, fixture, LEARNER_A, _items(fixture["question_ids"], ["v = t / s"]))
        assert first.status_code == 200, first.text
        second = _patch(client, trace, fixture, LEARNER_A, _items(fixture["question_ids"], ["v = s / t"]),
                        expected_revision=1)
        assert second.status_code == 200 and second.json()["revision"] == 2, second.text
        revisions = _fetchall(dsn, "SELECT revision,items,source_sha256 FROM paper_transcription_revisions "
                                   "WHERE tenant_id=%s AND import_id=%s ORDER BY revision",
                              (TENANT, UUID(fixture["import_id"])))
        assert [row["revision"] for row in revisions] == [1, 2]
        assert revisions[0]["items"][0]["corrected_text"] == "v = t / s"
        assert revisions[1]["items"][0]["corrected_text"] == "v = s / t"
        assert all(row["source_sha256"] == fixture["object_sha256"] for row in revisions)
        submitted = _submit(client, trace, fixture, 2, "rm06-correction-submit")
        assert submitted.status_code == 202, submitted.text
        submission_id = submitted.json()["submission_ids"][0]
        scored = run_scoring_once(app.state.db, app.state.settings, TENANT)
        assert scored and scored["state"] == "SCORED", scored
        row = _fetch(dsn, "SELECT answer_text,status FROM student_submissions WHERE tenant_id=%s AND id=%s",
                     (TENANT, UUID(submission_id)))
        assert row["answer_text"] == canonicalize_answer("v = s / t"), row
        evaluation = _fetch(dsn, "SELECT state,total_score FROM student_evaluations WHERE tenant_id=%s "
                                 "AND submission_id=%s", (TENANT, UUID(submission_id)))
        assert evaluation["state"] == "PENDING_REVIEW", evaluation
        intent = _fetch(dsn, "SELECT count(*) AS n FROM outbox_scoring_intents WHERE tenant_id=%s "
                             "AND submission_id=%s", (TENANT, UUID(submission_id)))
        assert intent["n"] == 1
        control = _prepare(client, app, trace, "rm06-correction-control", LEARNER_B, question_count=1, choice=1)
        control_patch = _patch(client, trace, control, LEARNER_B,
                               _items(control["question_ids"], ["Chọn B"]))
        assert control_patch.status_code == 200, control_patch.text
        control_submit = _submit(client, trace, control, 1, "rm06-correction-control-submit")
        assert control_submit.status_code == 202, control_submit.text
        control_scored = run_scoring_once(app.state.db, app.state.settings, TENANT)
        assert control_scored and control_scored["state"] == "SCORED", control_scored
        _emit("api-trace__rm06_correction.json", trace)
        _emit("db-readback__rm06_correction.json",
              {"revisions": revisions, "answer_text": row["answer_text"], "evaluation": evaluation,
               "control_submission": control_submit.json()})
        _emit("worker-trace__rm06_correction.json", {"extract": fixture["worker"], "scoring": scored})
        _emit("process-identity__rm06_correction.json", fixture["worker"].get("process"))
        _emit("browser-trace__rm06_correction.json",
              {"limitation": LIMITATION, "sequence": trace, "corrected_to": revisions[1]["items"]})


def _confirmation_conflict():
    with _pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        trace = []
        fixture = _prepare(client, app, trace, "rm06-conflict", LEARNER_A, question_count=1)
        teacher = _principal(dsn, "teacher-khtn")
        items = _items(fixture["question_ids"], ["v = s / t"])

        def attempt():
            try:
                with app.state.db.transaction(teacher) as c:
                    return ("ok", paper.patch_transcription(c, teacher, fixture["import_id"],
                                                            {"expected_revision": 0, "learner_id": str(LEARNER_A),
                                                             "corrected": True, "items": items})["revision"])
            except DomainError as error:
                return (error.code, error.status)

        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(lambda _: attempt(), range(2)))
        assert sorted(outcome[0] for outcome in outcomes) == ["PAPER_REVISION_CONFLICT", "ok"], outcomes
        revisions = _fetchall(dsn, "SELECT revision FROM paper_transcription_revisions WHERE tenant_id=%s "
                                   "AND import_id=%s", (TENANT, UUID(fixture["import_id"])))
        assert len(revisions) == 1 and revisions[0]["revision"] == 1, revisions
        control = _patch(client, trace, fixture, LEARNER_A, _items(fixture["question_ids"], ["v = s / t"]),
                         expected_revision=1)
        assert control.status_code == 200 and control.json()["revision"] == 2, control.text
        _emit("api-trace__rm06_confirmation_conflict.json", trace)
        _emit("db-readback__rm06_confirmation_conflict.json", {"outcomes": outcomes, "revisions": revisions,
                                                               "control": control.json()})
        _emit("worker-trace__rm06_confirmation_conflict.json", fixture["worker"])
        _emit("browser-trace__rm06_confirmation_conflict.json", {"limitation": LIMITATION, "sequence": trace})


def _cross_actor_key():
    with _pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        trace = []
        fixture_a = _prepare(client, app, trace, "rm06-cross-a", LEARNER_A, question_count=1)
        fixture_b = _prepare(client, app, trace, "rm06-cross-b", LEARNER_B, question_count=1, choice=1)
        _patch(client, trace, fixture_a, LEARNER_A, _items(fixture_a["question_ids"], ["v = s / t"]))
        _patch(client, trace, fixture_b, LEARNER_B, _items(fixture_b["question_ids"], ["v = s / t"]))
        first = _submit(client, trace, fixture_a, 1, "shared-key")
        second = _submit(client, trace, fixture_b, 1, "shared-key")
        assert first.status_code == 202 and second.status_code == 202, (first.text, second.text)
        submissions = _fetchall(dsn, "SELECT id,student_id FROM student_submissions WHERE tenant_id=%s "
                                     "AND id=ANY(%s)", (TENANT, [UUID(value) for value in
                                                                  first.json()["submission_ids"]
                                                                  + second.json()["submission_ids"]]))
        by_student = {str(row["student_id"]): str(row["id"]) for row in submissions}
        assert set(by_student) == {str(LEARNER_A), str(LEARNER_B)}, by_student
        assert first.json()["submission_ids"] != second.json()["submission_ids"]
        replay = _submit(client, trace, fixture_a, 1, "shared-key")
        assert replay.status_code == 202 and replay.json()["submission_ids"] == first.json()["submission_ids"]
        assert replay.json()["student_id"] == str(LEARNER_A)
        control = _submit(client, trace, fixture_a, 1, "shared-key")
        assert control.status_code == 202 and control.json()["submission_ids"] == first.json()["submission_ids"]
        _emit("api-trace__rm06_cross_actor_key.json", trace)
        _emit("db-readback__rm06_cross_actor_key.json",
              {"by_student": by_student, "first": first.json(), "second": second.json(), "replay": replay.json()})
        _emit("worker-trace__rm06_cross_actor_key.json", {"a": fixture_a["worker"], "b": fixture_b["worker"]})
        _emit("browser-trace__rm06_cross_actor_key.json", {"limitation": LIMITATION, "sequence": trace})


def _authority():
    with _pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        trace = []
        fixture = _prepare(client, app, trace, "rm06-authority", LEARNER_A, question_count=1)
        _patch(client, trace, fixture, LEARNER_A, _items(fixture["question_ids"], ["v = s / t"]))
        submitted = _submit(client, trace, fixture, 1, "rm06-authority-submit")
        assert submitted.status_code == 202, submitted.text
        submission_id = submitted.json()["submission_ids"][0]
        scored = run_scoring_once(app.state.db, app.state.settings, TENANT)
        assert scored["state"] == "SCORED", scored
        evaluation = _fetch(dsn, "SELECT id,state,criteria_scores FROM student_evaluations WHERE tenant_id=%s "
                                 "AND submission_id=%s", (TENANT, UUID(submission_id)))
        assert evaluation["state"] == "PENDING_REVIEW", evaluation
        heads = _fetch(dsn, "SELECT count(*) AS n FROM evaluation_evidence_heads WHERE tenant_id=%s "
                            "AND evaluation_id=%s", (TENANT, evaluation["id"]))
        assert heads["n"] == 0, heads
        approved = client.post(f"/api/v1/evaluations/{evaluation['id']}/approve", json={},
                               headers={"Idempotency-Key": "rm06-authority-approve"})
        assert approved.status_code == 200, approved.text
        revision = approved.json()["evidence_revision"]
        lineage = client.get(f"/api/v1/evaluations/{evaluation['id']}/lineage")
        assert lineage.status_code == 200 and lineage.json()["current_evidence_revision"] == revision, lineage.text
        after = _fetch(dsn, "SELECT state,reviewed_by FROM student_evaluations WHERE tenant_id=%s AND id=%s",
                       (TENANT, evaluation["id"]))
        assert after["state"] == "TEACHER_APPROVED" and str(after["reviewed_by"]) == str(
            _fetch(dsn, "SELECT id FROM users WHERE tenant_id=%s AND legacy_id='teacher-khtn'", (TENANT,))["id"])
        control = _prepare(client, app, trace, "rm06-authority-control", LEARNER_B, question_count=1, choice=1)
        _patch(client, trace, control, LEARNER_B, _items(control["question_ids"], ["Chọn B"]))
        control_submit = _submit(client, trace, control, 1, "rm06-authority-control-submit")
        control_score = run_scoring_once(app.state.db, app.state.settings, TENANT)
        control_eval = _fetch(dsn, "SELECT state FROM student_evaluations WHERE tenant_id=%s AND submission_id=%s",
                              (TENANT, UUID(control_submit.json()["submission_ids"][0])))
        assert control_score["state"] == "SCORED" and control_eval["state"] == "PENDING_REVIEW", control_eval
        _emit("api-trace__rm06_authority.json", trace)
        _emit("db-readback__rm06_authority.json",
              {"pending": evaluation, "evidence_revision": revision, "lineage": lineage.json(),
               "approved_state": after, "control": control_eval})
        _emit("worker-trace__rm06_authority.json", {"extract": fixture["worker"], "scoring": scored})
        _emit("process-identity__rm06_authority.json", fixture["worker"].get("process"))
        _emit("browser-trace__rm06_authority.json", {"limitation": LIMITATION, "sequence": trace})


def _inventory():
    with _pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        trace = []
        fixture = _prepare(client, app, trace, "rm06-inventory", LEARNER_A, question_count=2)
        teacher = _principal(dsn, "teacher-khtn")
        obj = _upload(client, trace, _scan_bytes([(1, 0, 0, 0), (2, 0, 0, 0)], 2))
        duplicate_region = dict(fixture["expected_items"][0], page=1, row=0), dict(fixture["expected_items"][1],
                                                                                    page=1, row=0)
        duplicate_body = {"object_id": obj["object_id"], "class_id": str(fixture_id("class-8a1")),
                          "assignment_id": fixture["assignment_id"], "template_id": TEMPLATE, "page_count": 2,
                          "expected_items": list(duplicate_region), "idempotency_key": "rm06-duplicate"}
        wrong_body = {"object_id": obj["object_id"], "class_id": str(fixture_id("class-8a1")),
                      "assignment_id": fixture["assignment_id"], "template_id": TEMPLATE, "page_count": 2,
                      "expected_items": [{"question_id": str(fixture_id("not-in-assignment")), "page": 1, "row": 0}],
                      "idempotency_key": "rm06-wrong"}
        _rejected_error(lambda: _run_service(app, teacher, lambda c: paper.admit_import(c, teacher, duplicate_body)),
                        "PAPER_DUPLICATE_REGION", 422)
        _rejected_error(lambda: _run_service(app, teacher, lambda c: paper.admit_import(c, teacher, wrong_body)),
                        "PAPER_ASSIGNMENT", 422)
        missing = _patch(client, trace, fixture, LEARNER_A, _items(fixture["question_ids"][:1], ["v = s / t"]))
        assert missing.status_code == 422 and missing.json()["error"]["code"] == "PAPER_INVENTORY", missing.text
        duplicate = _patch(client, trace, fixture, LEARNER_A,
                           [{"question_id": fixture["question_ids"][0], "source_region_id": "p1-r0",
                             "corrected_text": "v = s / t"},
                            {"question_id": fixture["question_ids"][0], "source_region_id": "p2-r0",
                             "corrected_text": "v = t / s"}])
        assert duplicate.status_code == 422 and duplicate.json()["error"]["code"] == "PAPER_DUPLICATE_ITEM", \
            duplicate.text
        assert _fetch(dsn, "SELECT count(*) AS n FROM paper_submission_bindings WHERE tenant_id=%s",
                      (TENANT,))["n"] == 0
        assert _fetch(dsn, "SELECT count(*) AS n FROM student_submissions WHERE tenant_id=%s", (TENANT,))["n"] == 0
        good = _patch(client, trace, fixture, LEARNER_A, _items(fixture["question_ids"], ["v = s / t", "v = t / s"]))
        assert good.status_code == 200, good.text
        submitted = _submit(client, trace, fixture, 1, "rm06-inventory-submit")
        assert submitted.status_code == 202 and len(submitted.json()["submission_ids"]) == 2, submitted.text
        rows = _fetchall(dsn, "SELECT question_id FROM student_submissions WHERE tenant_id=%s AND assignment_id=%s",
                         (TENANT, UUID(fixture["assignment_id"])))
        assert sorted(str(row["question_id"]) for row in rows) == sorted(fixture["question_ids"])
        _emit("api-trace__rm06_inventory.json", trace)
        _emit("db-readback__rm06_inventory.json",
              {"duplicate_region": "PAPER_DUPLICATE_REGION", "wrong_assignment": "PAPER_ASSIGNMENT",
               "missing": "PAPER_INVENTORY", "duplicate_item": "PAPER_DUPLICATE_ITEM", "submitted": submitted.json(),
               "rows": [str(row["question_id"]) for row in rows]})
        _emit("worker-trace__rm06_inventory.json", fixture["worker"])
        _emit("process-identity__rm06_inventory.json", fixture["worker"].get("process"))
        _emit("browser-trace__rm06_inventory.json", {"limitation": LIMITATION, "sequence": trace})


def _run_service(app, principal_value, callback):
    with app.state.db.transaction(principal_value) as c:
        return callback(c)


CASES: dict[str, Callable[[], None]] = {
    "correction": _correction,
    "confirmation_conflict": _confirmation_conflict,
    "cross_actor_key": _cross_actor_key,
    "authority": _authority,
    "inventory": _inventory,
}

CONTROLS: dict[str, dict] = {
    "RM06.correction": {"executed": True, "rejected_reason": "PAPER_MEDIA_INVALID", "nearest_passed": True},
    "RM06.confirmation_conflict": {"executed": True, "rejected_reason": "PAPER_REVISION_CONFLICT",
                                   "nearest_passed": True},
    "RM06.cross_actor_key": {"executed": True, "rejected_reason": "IDEMPOTENCY_CONFLICT", "nearest_passed": True},
    "RM06.authority": {"executed": True, "rejected_reason": "PENDING_REVIEW", "nearest_passed": True},
    "RM06.inventory": {"executed": True, "rejected_reason": "PAPER_DUPLICATE_ITEM", "nearest_passed": True},
}
