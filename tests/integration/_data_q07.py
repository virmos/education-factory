from __future__ import annotations

import base64
import hashlib
import os
import socket
from collections.abc import Callable
from uuid import UUID

import psycopg
from psycopg.rows import dict_row

from khtn.worker import run_once
from scripts.seed_mvc import fixture_id
from tests.fixtures.paper import build_corpus as corpus
from tests.integration._assessment import CLASS_8A1, TENANT, create_assignment, create_question
from tests.integration._data_harness import emit, login, pg

FUNCTION = "test_scan_robustness"
TEMPLATE = "khtn-omr-a4-v2"
LEARNER = fixture_id("stu-001")
ALIGNMENT_REASONS = {"ALIGNMENT_UNCERTAIN"}
SAFE_REVIEW_REASONS = {"ALIGNMENT_UNCERTAIN", "SYMBOL_UNCERTAIN", "SYMBOL_AMBIGUOUS", "PAGE_MISSING"}


def _fixture(client, prefix, expected_items):
    questions = [create_question(client, key=f"{prefix}-q{index}") for index in range(len(expected_items))]
    assignment = create_assignment(client, questions[0]["id"], key=f"{prefix}-a",
                                   question_ids=[question["id"] for question in questions])
    slots, expected = [], {}
    for question, item in zip(questions, expected_items):
        slots.append({"question_id": question["id"], "page": int(item["page"]), "row": int(item["row"])})
        expected[str(UUID(question["id"]))] = (int(item["page"]), int(item["row"]), item["label"])
    return {"assignment_id": assignment["id"], "expected_items": slots, "expected": expected,
            "question_ids": [question["id"] for question in questions]}


def _upload(client, trace, content, name, media_type="image/tiff"):
    body = {"media_type": media_type, "content_b64": base64.b64encode(content).decode("ascii"),
            "filename": name}
    response = client.post("/api/v1/paper-imports/uploads", json=body)
    trace.append({"method": "POST", "path": "/api/v1/paper-imports/uploads",
                  "request": {"media_type": media_type, "byte_size": len(content),
                              "sha256": hashlib.sha256(content).hexdigest()},
                  "status": response.status_code})
    return response


def _admit(client, trace, fixture, obj, key, learner_id, page_count, expected_items=None):
    body = {"object_id": obj["object_id"], "class_id": str(CLASS_8A1),
            "assignment_id": fixture["assignment_id"], "template_id": TEMPLATE,
            "page_count": page_count, "expected_items": expected_items or fixture["expected_items"],
            "idempotency_key": key, "learner_id": str(learner_id)}
    response = client.post("/api/v1/paper-imports", json=body)
    trace.append({"method": "POST", "path": "/api/v1/paper-imports", "request": body,
                  "status": response.status_code})
    return response


def _detail(client, trace, import_id):
    response = client.get(f"/api/v1/paper-imports/{import_id}")
    trace.append({"method": "GET", "path": f"/api/v1/paper-imports/{import_id}", "status": response.status_code})
    return response


def _job(dsn, job_id):
    with psycopg.connect(dsn, row_factory=dict_row) as connection:
        return connection.execute(
            "SELECT state,attempts,lease_until FROM durable_jobs WHERE tenant_id=%s AND id=%s",
            (TENANT, UUID(str(job_id)))).fetchone()


def _pages(dsn, import_id):
    with psycopg.connect(dsn, row_factory=dict_row) as connection:
        return connection.execute(
            "SELECT page_index,engine,regions,extraction_revision FROM paper_import_pages "
            "WHERE tenant_id=%s AND import_id=%s ORDER BY page_index",
            (TENANT, UUID(str(import_id)))).fetchall()


def _count(dsn, table):
    with psycopg.connect(dsn, row_factory=dict_row) as connection:
        return connection.execute(f"SELECT count(*) AS n FROM {table} WHERE tenant_id=%s",
                                  (TENANT,)).fetchone()["n"]


def _regions(detail):
    by_question = {}
    for page in detail.get("pages", []):
        for region in page.get("regions", []):
            by_question[str(region["question_id"])] = region
    return by_question


def _assert_exact(detail, expected):
    by_question = _regions(detail)
    for question_id, (page, row, label) in expected.items():
        region = by_question.get(question_id)
        assert region is not None, (question_id, list(by_question))
        assert region["page"] == page and region["row"] == row, (question_id, region)
        assert region["raw_text"] == label, (question_id, region["raw_text"], label)


def _assert_safe(detail, expected):
    if detail["status"] == "REVIEWABLE":
        _assert_exact(detail, expected)
        return
    assert detail["status"] == "NEEDS_REVIEW", detail["status"]
    by_question = _regions(detail)
    for question_id, (page, row, label) in expected.items():
        region = by_question.get(question_id)
        if region is not None and region.get("raw_text"):
            assert region["raw_text"] == label, (question_id, region["raw_text"], label)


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


def _spec(name):
    return corpus.load_manifest()["cases"][name]


def _independent_clean():
    spec = _spec("clean")
    with pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        trace = []
        fixture = _fixture(client, "q07-clean", spec["expected_items"])
        obj = _upload(client, trace, corpus.image_bytes(spec), spec["file"])
        assert obj.status_code == 201, obj.text
        admitted = _admit(client, trace, fixture, obj.json(), "q07-clean", LEARNER, spec["page_count"])
        assert admitted.status_code == 202, admitted.text
        worker = run_once(app.state.db, app.state.settings, TENANT)
        assert worker and worker["state"] == "READY" and worker["status"] == "REVIEWABLE", worker
        detail = _detail(client, trace, admitted.json()["id"]).json()
        assert detail["status"] == "REVIEWABLE" and detail["failure_reason"] is None, detail
        _assert_exact(detail, fixture["expected"])
        assert detail["learner_id"] == str(LEARNER), detail["learner_id"]
        _evidence("independent_clean", app, dsn, detail, worker, admitted.json()["job_id"], trace,
                  {"outcome": "EXACT", "template": TEMPLATE})


def _transformed(name):
    spec = _spec(name)
    with pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        trace = []
        fixture = _fixture(client, f"q07-{name}", spec["expected_items"])
        obj = _upload(client, trace, corpus.image_bytes(spec), spec["file"])
        assert obj.status_code == 201, obj.text
        admitted = _admit(client, trace, fixture, obj.json(), f"q07-{name}", LEARNER, spec["page_count"])
        assert admitted.status_code == 202, admitted.text
        worker = run_once(app.state.db, app.state.settings, TENANT)
        assert worker and worker["state"] == "READY", worker
        detail = _detail(client, trace, admitted.json()["id"]).json()
        _assert_safe(detail, fixture["expected"])
        if detail["status"] == "REVIEWABLE":
            assert worker["status"] == "REVIEWABLE", worker
        else:
            assert worker["status"] == "NEEDS_REVIEW", worker
            assert detail["failure_reason"] in ALIGNMENT_REASONS, detail["failure_reason"]
        assert _count(dsn, "paper_submission_bindings") == 0
        _evidence(name, app, dsn, detail, worker, admitted.json()["job_id"], trace,
                  {"outcome": "SAFE", "transform": spec["transform"]})


def _rotation():
    _transformed("rotation")


def _translation():
    _transformed("translation")


def _scale_crop():
    _transformed("scale_crop")


def _contrast_erasure():
    with pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        trace = []
        results = {}
        for name in ("contrast", "erasure"):
            spec = _spec(name)
            fixture = _fixture(client, f"q07-{name}", spec["expected_items"])
            obj = _upload(client, trace, corpus.image_bytes(spec), spec["file"])
            assert obj.status_code == 201, obj.text
            admitted = _admit(client, trace, fixture, obj.json(), f"q07-{name}", LEARNER, spec["page_count"])
            assert admitted.status_code == 202, admitted.text
            worker = run_once(app.state.db, app.state.settings, TENANT)
            assert worker and worker["status"] == "NEEDS_REVIEW", worker
            detail = _detail(client, trace, admitted.json()["id"]).json()
            assert detail["status"] == "NEEDS_REVIEW", detail
            assert detail["failure_reason"] == "SYMBOL_UNCERTAIN", detail["failure_reason"]
            _assert_safe(detail, fixture["expected"])
            results[name] = {"status": detail["status"], "reason": detail["failure_reason"]}
        clean = _spec("clean")
        control = _fixture(client, "q07-contrast-control", clean["expected_items"])
        control_obj = _upload(client, trace, corpus.image_bytes(clean), clean["file"])
        control_admit = _admit(client, trace, control, control_obj.json(), "q07-contrast-control",
                               LEARNER, clean["page_count"])
        control_worker = run_once(app.state.db, app.state.settings, TENANT)
        assert control_worker and control_worker["status"] == "REVIEWABLE", control_worker
        control_detail = _detail(client, trace, control_admit.json()["id"]).json()
        _assert_exact(control_detail, control["expected"])
        assert _count(dsn, "paper_submission_bindings") == 0
        _evidence("contrast_erasure", app, dsn, control_detail, control_worker,
                  control_admit.json()["job_id"], trace,
                  {"degraded": results, "nearest_control": control_detail["status"]})


def _double_blank():
    with pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        trace = []
        results = {}
        for name, reason in (("double", "SYMBOL_AMBIGUOUS"), ("blank", "SYMBOL_UNCERTAIN")):
            spec = _spec(name)
            fixture = _fixture(client, f"q07-{name}", spec["expected_items"])
            obj = _upload(client, trace, corpus.image_bytes(spec), spec["file"])
            admitted = _admit(client, trace, fixture, obj.json(), f"q07-{name}", LEARNER, spec["page_count"])
            assert admitted.status_code == 202, admitted.text
            worker = run_once(app.state.db, app.state.settings, TENANT)
            assert worker and worker["status"] == "NEEDS_REVIEW", worker
            detail = _detail(client, trace, admitted.json()["id"]).json()
            assert detail["status"] == "NEEDS_REVIEW" and detail["failure_reason"] == reason, detail
            _assert_safe(detail, fixture["expected"])
            results[name] = detail["failure_reason"]
        assert _count(dsn, "paper_submission_bindings") == 0
        assert _count(dsn, "student_submissions") == 0
        _evidence("double_blank", app, dsn, detail, worker, admitted.json()["job_id"], trace,
                  {"double": results["double"], "blank": results["blank"]})


def _missing_duplicate_page():
    with pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        trace = []
        missing = _spec("missing_page")
        missing_fixture = _fixture(client, "q07-missing", missing["expected_items"])
        missing_obj = _upload(client, trace, corpus.image_bytes(missing), missing["file"])
        missing_admit = _admit(client, trace, missing_fixture, missing_obj.json(), "q07-missing",
                               LEARNER, missing["page_count"])
        assert missing_admit.status_code == 202, missing_admit.text
        missing_worker = run_once(app.state.db, app.state.settings, TENANT)
        assert missing_worker and missing_worker["status"] == "NEEDS_REVIEW", missing_worker
        missing_detail = _detail(client, trace, missing_admit.json()["id"]).json()
        assert missing_detail["failure_reason"] == "PAGE_MISSING", missing_detail

        clean = _spec("clean")
        duplicate_fixture = _fixture(client, "q07-duplicate", clean["expected_items"])
        content = corpus.image_bytes(clean)
        first_obj = _upload(client, trace, content, clean["file"])
        second_obj = _upload(client, trace, content, clean["file"])
        assert first_obj.json()["object_id"] == second_obj.json()["object_id"]
        assert first_obj.json()["sha256"] == second_obj.json()["sha256"] == hashlib.sha256(content).hexdigest()
        first_admit = _admit(client, trace, duplicate_fixture, first_obj.json(), "q07-duplicate",
                             LEARNER, clean["page_count"])
        replay_admit = _admit(client, trace, duplicate_fixture, second_obj.json(), "q07-duplicate",
                              LEARNER, clean["page_count"])
        assert first_admit.status_code == 202 and replay_admit.status_code == 202
        assert replay_admit.json()["id"] == first_admit.json()["id"]
        assert replay_admit.json().get("job_id") == first_admit.json().get("job_id")
        duplicate_worker = run_once(app.state.db, app.state.settings, TENANT)
        assert duplicate_worker and duplicate_worker["status"] == "REVIEWABLE", duplicate_worker
        assert run_once(app.state.db, app.state.settings, TENANT) is None
        duplicate_detail = _detail(client, trace, first_admit.json()["id"]).json()
        assert len(duplicate_detail["pages"]) == clean["page_count"]
        assert _count(dsn, "paper_imports") == 2
        assert _count(dsn, "paper_submission_bindings") == 0
        assert _count(dsn, "student_submissions") == 0

        duplicate_region = [
            {"question_id": duplicate_fixture["question_ids"][0], "page": 1, "row": 0},
            {"question_id": duplicate_fixture["question_ids"][1], "page": 1, "row": 0},
        ]
        region_admit = _admit(client, trace, duplicate_fixture, first_obj.json(), "q07-duplicate-region",
                              LEARNER, clean["page_count"], expected_items=duplicate_region)
        assert region_admit.status_code == 422, region_admit.text
        assert region_admit.json()["error"]["code"] == "PAPER_DUPLICATE_REGION", region_admit.text
        _evidence("missing_duplicate_page", app, dsn, duplicate_detail, duplicate_worker,
                  first_admit.json()["job_id"], trace,
                  {"missing": missing_detail["failure_reason"], "duplicate": "REPLAYED_SINGLE_IMPORT",
                   "duplicate_region": "PAPER_DUPLICATE_REGION"})


def _unsupported_format():
    with pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        trace = []
        unsupported_media = _upload(client, trace, b"GIF89a", "unsupported.gif", media_type="image/gif")
        assert unsupported_media.status_code == 422, unsupported_media.text
        assert unsupported_media.json()["error"]["code"] == "PAPER_MEDIA_TYPE", unsupported_media.text
        not_an_image = _upload(client, trace, b"not-an-image", "broken.png", media_type="image/png")
        assert not_an_image.status_code == 422, not_an_image.text
        assert not_an_image.json()["error"]["code"] == "PAPER_MEDIA_INVALID", not_an_image.text

        clean = _spec("clean")
        fixture = _fixture(client, "q07-unsupported", clean["expected_items"])
        obj = _upload(client, trace, corpus.image_bytes(clean), clean["file"])
        body = {"object_id": obj.json()["object_id"], "class_id": str(CLASS_8A1),
                "assignment_id": fixture["assignment_id"], "template_id": "khtn-omr-a4-unsupported",
                "page_count": clean["page_count"], "expected_items": fixture["expected_items"],
                "idempotency_key": "q07-unsupported", "learner_id": str(LEARNER)}
        admitted = client.post("/api/v1/paper-imports", json=body)
        trace.append({"method": "POST", "path": "/api/v1/paper-imports", "request": body,
                      "status": admitted.status_code})
        assert admitted.status_code == 202, admitted.text
        worker = run_once(app.state.db, app.state.settings, TENANT)
        assert worker and worker["status"] == "NEEDS_REVIEW", worker
        detail = _detail(client, trace, admitted.json()["id"]).json()
        assert detail["status"] == "NEEDS_REVIEW", detail
        assert detail["failure_reason"] == "TEMPLATE_UNSUPPORTED", detail
        assert _count(dsn, "paper_submission_bindings") == 0
        assert _count(dsn, "student_submissions") == 0
        _evidence("unsupported_format", app, dsn, detail, worker, admitted.json()["job_id"], trace,
                  {"unsupported_media": "PAPER_MEDIA_TYPE", "invalid_media": "PAPER_MEDIA_INVALID",
                   "unsupported_template": detail["failure_reason"]})


def _identity_mapping():
    spec = _spec("clean")
    with pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        trace = []
        fixture = _fixture(client, "q07-identity", spec["expected_items"])
        content = corpus.image_bytes(spec)
        obj = _upload(client, trace, content, spec["file"])
        admitted = _admit(client, trace, fixture, obj.json(), "q07-identity", LEARNER, spec["page_count"])
        assert admitted.status_code == 202, admitted.text
        worker = run_once(app.state.db, app.state.settings, TENANT)
        assert worker and worker["status"] == "REVIEWABLE", worker
        detail = _detail(client, trace, admitted.json()["id"]).json()
        assert detail["status"] == "REVIEWABLE", detail
        assert detail["learner_id"] == str(LEARNER), detail["learner_id"]
        assert detail["object_sha256"] == obj.json()["sha256"] == hashlib.sha256(content).hexdigest()
        assert detail["assignment_id"] == fixture["assignment_id"]
        _assert_exact(detail, fixture["expected"])
        by_question = _regions(detail)
        pages = {page["page_index"]: page for page in detail["pages"]}
        for question_id, item in zip(fixture["question_ids"], spec["expected_items"]):
            region = by_question[str(UUID(question_id))]
            assert region["page"] == item["page"] and region["row"] == item["row"]
            assert region in pages[item["page"]]["regions"]
        with psycopg.connect(dsn, row_factory=dict_row) as connection:
            row = connection.execute(
                "SELECT learner_id,expected_items,page_count,status FROM paper_imports "
                "WHERE tenant_id=%s AND id=%s", (TENANT, UUID(detail["id"]))).fetchone()
        assert str(row["learner_id"]) == str(LEARNER), row
        assert row["status"] == "REVIEWABLE"
        assert len(row["expected_items"]) == len(spec["expected_items"])
        _evidence("identity_mapping", app, dsn, detail, worker, admitted.json()["job_id"], trace,
                  {"learner_id": str(LEARNER), "items": len(spec["expected_items"]),
                   "pages": spec["page_count"]})


CASES: dict[str, Callable[[], None]] = {
    "independent_clean": _independent_clean,
    "rotation": _rotation,
    "translation": _translation,
    "scale_crop": _scale_crop,
    "contrast_erasure": _contrast_erasure,
    "double_blank": _double_blank,
    "missing_duplicate_page": _missing_duplicate_page,
    "unsupported_format": _unsupported_format,
    "identity_mapping": _identity_mapping,
}
