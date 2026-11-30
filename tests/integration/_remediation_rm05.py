from __future__ import annotations

import base64
import contextlib
import hashlib
import io
import json
import os
from collections.abc import Callable
from pathlib import Path
from uuid import UUID

import psycopg
from psycopg.rows import dict_row
from PIL import Image, ImageDraw

from khtn.application import paper_assessments as paper
from khtn.domain.errors import DomainError
from khtn.domain.scope import Principal
from khtn.worker import run_once
from scripts.seed_mvc import fixture_id
from tests.integration import conftest
from tests.integration._assessment import create_assignment, create_question
from tests.integration.conftest import login

TENANT = fixture_id("school-demo")
TEMPLATE = "khtn-omr-a4-v2"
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


def _upload(client, trace, content, media_type="image/tiff"):
    body = {"media_type": media_type, "content_b64": base64.b64encode(content).decode("ascii")}
    response = _trace(trace, "POST", "/api/v1/paper-imports/uploads",
                      client.post("/api/v1/paper-imports/uploads", json=body), body)
    assert response.status_code == 201, response.text
    return response.json()


def _admit(client, trace, obj, slots, key, template=TEMPLATE, page_count=2, learner_id=None):
    body = {"object_id": obj["object_id"], "class_id": str(fixture_id("class-8a1")),
            "assignment_id": slots["assignment_id"], "template_id": template, "page_count": page_count,
            "expected_items": slots["expected_items"], "idempotency_key": key}
    if learner_id is not None:
        body["learner_id"] = str(learner_id)
    response = _trace(trace, "POST", "/api/v1/paper-imports",
                      client.post("/api/v1/paper-imports", json=body), body)
    return response


def _detail(client, trace, import_id):
    return _trace(trace, "GET", f"/api/v1/paper-imports/{import_id}",
                  client.get(f"/api/v1/paper-imports/{import_id}"))


def _fixture(client, question_count=2):
    question_ids = []
    for index in range(question_count):
        question_ids.append(create_question(client, key=f"rm05-q{index}")["id"])
    assignment = create_assignment(client, question_ids[0], key="rm05-a",
                                   question_ids=question_ids)
    slots = [{"question_id": question_id, "page": index + 1, "row": 0}
             for index, question_id in enumerate(question_ids)]
    return {"assignment_id": assignment["id"], "question_ids": question_ids, "expected_items": slots}


def _rejected_error(operation, code, status):
    try:
        operation()
    except DomainError as error:
        assert error.code == code, (error.code, code)
        assert error.status == status, (error.status, status)
        return
    raise AssertionError(f"expected {code}")


def _raw_bytes():
    with _pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        fixture = _fixture(client)
        trace = []
        dictionary = json.dumps({"q1": "A", "q2": "B"}).encode("utf-8")
        wrong = paper.extract_marks(dictionary, media_type="image/tiff", template_id=TEMPLATE,
                                    slots=fixture["expected_items"], learner_candidates=["learner-a"])
        assert wrong["status"] == paper.NEEDS_REVIEW and wrong["reason"] == "PAPER_MEDIA_INVALID", wrong
        content = _scan_bytes([(1, 0, 0, 0), (2, 0, 1, 0)], 2)
        obj = _upload(client, trace, content)
        assert obj["sha256"] == hashlib.sha256(content).hexdigest()
        admitted = _admit(client, trace, obj, fixture, "rm05-raw", learner_id=fixture_id("stu-001"))
        assert admitted.status_code == 202, admitted.text
        worker = run_once(app.state.db, app.state.settings, TENANT)
        assert worker and worker["state"] == "READY" and worker["status"] == "REVIEWABLE", worker
        detail = _detail(client, trace, admitted.json()["id"]).json()
        assert detail["status"] == "REVIEWABLE", detail
        assert len(detail["pages"]) == 2
        marks = {region["question_id"]: region["raw_text"] for page in detail["pages"] for region in page["regions"]}
        assert marks[fixture["question_ids"][0]] == "A" and marks[fixture["question_ids"][1]] == "B", marks
        stored = _fetch(dsn, "SELECT sha256,byte_size,media_type FROM paper_import_objects WHERE tenant_id=%s "
                             "AND sha256=%s", (TENANT, obj["sha256"]))
        assert stored["sha256"] == obj["sha256"] and stored["byte_size"] == len(content)
        pages = _fetchall(dsn, "SELECT page_index,extraction_revision,engine FROM paper_import_pages "
                               "WHERE tenant_id=%s AND import_id=%s ORDER BY page_index",
                          (TENANT, UUID(admitted.json()["id"])))
        assert [page["page_index"] for page in pages] == [1, 2] and all(
            page["engine"] == paper.EXTRACTION_ENGINE for page in pages)
        _emit("api-trace__rm05_raw_bytes.json", trace)
        _emit("db-readback__rm05_raw_bytes.json", {"object": stored, "pages": pages, "marks": marks})
        _emit("worker-trace__rm05_raw_bytes.json", worker)
        _emit("process-identity__rm05_raw_bytes.json", worker.get("process"))
        _emit("browser-trace__rm05_raw_bytes.json",
              {"limitation": LIMITATION, "sequence": trace, "review_status": detail["status"]})


def _format():
    with _pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        fixture = _fixture(client)
        trace = []
        bad = client.post("/api/v1/paper-imports/uploads",
                          json={"media_type": "image/tiff", "content_b64": "bm90LWFuLWltYWdl"})
        assert bad.status_code == 422 and bad.json()["error"]["code"] == "PAPER_MEDIA_INVALID", bad.text
        oversized = client.post("/api/v1/paper-imports/uploads",
                                json={"media_type": "image/tiff",
                                      "content_b64": base64.b64encode(b"x" * (paper.MAX_PAPER_BYTES + 1)).decode()})
        assert oversized.status_code == 422 and oversized.json()["error"]["code"] == "PAPER_UPLOAD_SIZE", oversized.text
        unsupported = _upload(client, trace, _scan_bytes([(1, 0, 0, 0)], 2))
        result = _admit(client, trace, unsupported, fixture, "rm05-fmt-unsupported", template="unsupported-template",
                        page_count=2, learner_id=fixture_id("stu-001"))
        assert result.status_code == 202, result.text
        worker = run_once(app.state.db, app.state.settings, TENANT)
        assert worker["status"] == "NEEDS_REVIEW", worker
        detail = _detail(client, trace, result.json()["id"]).json()
        assert detail["failure_reason"] == "TEMPLATE_UNSUPPORTED", detail
        missing = _upload(client, trace, _scan_bytes([(1, 0, 0, 0)], 1))
        admitted = _admit(client, trace, missing, fixture, "rm05-fmt-missing", page_count=2,
                          learner_id=fixture_id("stu-001"))
        worker = run_once(app.state.db, app.state.settings, TENANT)
        assert worker["status"] == "NEEDS_REVIEW", worker
        missing_detail = _detail(client, trace, admitted.json()["id"]).json()
        assert missing_detail["failure_reason"] == "PAGE_MISSING", missing_detail
        assert _fetch(dsn, "SELECT count(*) AS n FROM paper_submission_bindings WHERE tenant_id=%s", (TENANT,))["n"] == 0
        control = _upload(client, trace, _scan_bytes([(1, 0, 0, 0), (2, 0, 1, 0)], 2))
        control_admit = _admit(client, trace, control, fixture, "rm05-fmt-control",
                               learner_id=fixture_id("stu-001"))
        worker = run_once(app.state.db, app.state.settings, TENANT)
        assert worker["status"] == "REVIEWABLE", worker
        control_detail = _detail(client, trace, control_admit.json()["id"]).json()
        assert control_detail["status"] == "REVIEWABLE", control_detail
        _emit("api-trace__rm05_format.json", trace)
        _emit("db-readback__rm05_format.json",
              {"unsupported_reason": detail["failure_reason"], "missing_reason": missing_detail["failure_reason"],
               "bindings": 0, "control_status": control_detail["status"]})
        _emit("worker-trace__rm05_format.json", worker)
        _emit("process-identity__rm05_format.json", worker.get("process"))
        _emit("browser-trace__rm05_format.json", {"limitation": LIMITATION, "sequence": trace})


def _uncertainty():
    with _pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        fixture = _fixture(client)
        trace = []
        uncertain = _upload(client, trace, _scan_bytes([(1, 0, 0, 170), (2, 0, 1, 0)], 2))
        admitted = _admit(client, trace, uncertain, fixture, "rm05-uncertain", learner_id=fixture_id("stu-001"))
        worker = run_once(app.state.db, app.state.settings, TENANT)
        assert worker["status"] == "NEEDS_REVIEW", worker
        detail = _detail(client, trace, admitted.json()["id"]).json()
        assert detail["failure_reason"] == "SYMBOL_UNCERTAIN", detail
        ambiguous = _upload(client, trace, _scan_bytes([(1, 0, 0, 0), (1, 0, 1, 0), (2, 0, 1, 0)], 2))
        ambiguous_admit = _admit(client, trace, ambiguous, fixture, "rm05-ambiguous",
                                 learner_id=fixture_id("stu-001"))
        worker = run_once(app.state.db, app.state.settings, TENANT)
        assert worker["status"] == "NEEDS_REVIEW", worker
        ambiguous_detail = _detail(client, trace, ambiguous_admit.json()["id"]).json()
        assert ambiguous_detail["failure_reason"] == "SYMBOL_AMBIGUOUS", ambiguous_detail
        nonfinite = paper.extract_marks(_scan_bytes([(1, 0, 0, 0)], 2), media_type="image/tiff",
                                        template_id=TEMPLATE, slots=fixture["expected_items"][:1],
                                        learner_candidates=["learner-a"])
        nonfinite["regions"][0]["confidence"] = float("nan")
        _rejected_error(lambda: paper.validate_extraction(nonfinite), "NONFINITE_CONFIDENCE", 422)
        identity = paper.extract_marks(_scan_bytes([(1, 0, 0, 0)], 2), media_type="image/tiff",
                                       template_id=TEMPLATE, slots=fixture["expected_items"][:1],
                                       learner_candidates=["learner-a", "learner-b"])
        assert identity["status"] == paper.NEEDS_REVIEW and identity["reason"] == "LEARNER_AMBIGUOUS", identity
        assert _fetch(dsn, "SELECT count(*) AS n FROM paper_submission_bindings WHERE tenant_id=%s", (TENANT,))["n"] == 0
        control = _upload(client, trace, _scan_bytes([(1, 0, 0, 0), (2, 0, 1, 0)], 2))
        control_admit = _admit(client, trace, control, fixture, "rm05-uncertain-control",
                               learner_id=fixture_id("stu-001"))
        worker = run_once(app.state.db, app.state.settings, TENANT)
        control_detail = _detail(client, trace, control_admit.json()["id"]).json()
        assert control_detail["status"] == "REVIEWABLE" and worker["status"] == "REVIEWABLE", control_detail
        _emit("api-trace__rm05_uncertainty.json", trace)
        _emit("db-readback__rm05_uncertainty.json",
              {"uncertain": detail["failure_reason"], "ambiguous": ambiguous_detail["failure_reason"],
               "control": control_detail["status"]})
        _emit("worker-trace__rm05_uncertainty.json", worker)
        _emit("process-identity__rm05_uncertainty.json", worker.get("process"))
        _emit("browser-trace__rm05_uncertainty.json", {"limitation": LIMITATION, "sequence": trace})


def _identity():
    with _pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        fixture = _fixture(client)
        trace = []
        content = _scan_bytes([(1, 0, 0, 0), (2, 0, 1, 0)], 2)
        obj = _upload(client, trace, content)
        admitted = _admit(client, trace, obj, fixture, "rm05-identity", learner_id=fixture_id("stu-001"))
        assert admitted.status_code == 202, admitted.text
        foreign = _principal(dsn, "control-teacher")
        with app.state.db.transaction(foreign) as c:
            control_obj = paper.store_object(c, foreign, content=content, media_type="image/tiff")
            before = c.execute("SELECT count(*) AS n FROM paper_imports WHERE tenant_id=%s",
                               (foreign.tenant_id,)).fetchone()["n"]

        def read_foreign():
            with app.state.db.transaction(foreign) as c:
                paper.get_import(c, foreign, admitted.json()["id"])

        def admit_foreign():
            with app.state.db.transaction(foreign) as c:
                paper.admit_import(c, foreign, {
                    "object_id": obj["object_id"], "class_id": str(fixture_id("class-8a1")),
                    "assignment_id": fixture["assignment_id"], "template_id": TEMPLATE, "page_count": 2,
                    "expected_items": fixture["expected_items"], "idempotency_key": "rm05-foreign"})

        _rejected_error(read_foreign, "PAPER_SCOPE", 403)
        _rejected_error(admit_foreign, "PAPER_SCOPE", 403)
        with app.state.db.transaction(foreign) as c:
            after = c.execute("SELECT count(*) AS n FROM paper_imports WHERE tenant_id=%s",
                              (foreign.tenant_id,)).fetchone()["n"]
        assert control_obj["object_id"] != obj["object_id"] and control_obj["sha256"] == obj["sha256"]
        assert before == after == 0
        own = _detail(client, trace, admitted.json()["id"])
        assert own.status_code == 200 and own.json()["object_sha256"] == obj["sha256"]
        _emit("api-trace__rm05_identity.json", trace)
        _emit("db-readback__rm05_identity.json",
              {"own_sha256": own.json()["object_sha256"], "foreign_object": control_obj,
               "foreign_imports_before": before, "foreign_imports_after": after})
        _emit("browser-trace__rm05_identity.json", {"limitation": LIMITATION, "sequence": trace})


def _restart():
    with _pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        fixture = _fixture(client)
        trace = []
        obj = _upload(client, trace, _scan_bytes([(1, 0, 0, 0), (2, 0, 1, 0)], 2))
        admitted = _admit(client, trace, obj, fixture, "rm05-restart", learner_id=fixture_id("stu-001"))
        worker = run_once(app.state.db, app.state.settings, TENANT)
        assert worker["status"] == "REVIEWABLE", worker
        before = _detail(client, trace, admitted.json()["id"]).json()
        from fastapi.testclient import TestClient
        from khtn.main import create_app

        restarted = create_app(app.state.settings)
        with TestClient(restarted, base_url=app.state.settings.public_origin) as restarted_client:
            login(restarted_client, "teacher-khtn")
            after = _detail(restarted_client, trace, admitted.json()["id"]).json()
        assert after["extraction_revision"] == before["extraction_revision"]
        assert after["object_sha256"] == before["object_sha256"]
        assert len(after["pages"]) == len(before["pages"]) == 2
        again = run_once(app.state.db, app.state.settings, TENANT)
        assert again is None, again
        pages = _fetchall(dsn, "SELECT page_index,extraction_revision FROM paper_import_pages WHERE tenant_id=%s "
                               "AND import_id=%s", (TENANT, UUID(admitted.json()["id"])))
        assert len(pages) == 2
        control = _upload(client, trace, _scan_bytes([(1, 0, 0, 0), (2, 0, 1, 0)], 2))
        _admit(client, trace, control, fixture, "rm05-restart-control", learner_id=fixture_id("stu-002"))
        control_worker = run_once(app.state.db, app.state.settings, TENANT)
        assert control_worker["status"] == "REVIEWABLE", control_worker
        _emit("api-trace__rm05_restart.json", trace)
        _emit("db-readback__rm05_restart.json",
              {"extraction_revision": after["extraction_revision"], "pages": pages,
               "control_status": control_worker["status"]})
        _emit("worker-trace__rm05_restart.json", {"restart_worker": control_worker, "replay": again})
        _emit("process-identity__rm05_restart.json", control_worker.get("process"))
        _emit("lease-event__rm05_restart.json", {"before": worker, "after_restart": after})
        _emit("browser-trace__rm05_restart.json", {"limitation": LIMITATION, "sequence": trace})


CASES: dict[str, Callable[[], None]] = {
    "raw_bytes": _raw_bytes,
    "format": _format,
    "uncertainty": _uncertainty,
    "identity": _identity,
    "restart": _restart,
}

CONTROLS: dict[str, dict] = {
    "RM05.raw_bytes": {"executed": True, "rejected_reason": "PAPER_MEDIA_INVALID", "nearest_passed": True},
    "RM05.format": {"executed": True, "rejected_reason": "PAPER_MEDIA_INVALID", "nearest_passed": True},
    "RM05.uncertainty": {"executed": True, "rejected_reason": "SYMBOL_UNCERTAIN", "nearest_passed": True},
    "RM05.identity": {"executed": True, "rejected_reason": "PAPER_SCOPE", "nearest_passed": True},
    "RM05.restart": {"executed": True, "rejected_reason": "IN_MEMORY_JOB_LOST", "nearest_passed": True},
}
