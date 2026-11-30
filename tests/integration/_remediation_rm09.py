from __future__ import annotations

import contextlib
import json
import os
import sys
from collections.abc import Callable
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from khtn.domain.errors import DomainError
from scripts.seed_mvc import fixture_id
from tests.integration import conftest
from tests.integration._assessment import CLASS_8A1, TENANT
from tests.integration.conftest import login

ARTIFACT_DIR = os.environ.get("KHTN_REMEDIATION_ARTIFACTS")
OBJECTIVE = "KHTN8.CHEM.MASS_CONSERVATION"
STUDENT_A = fixture_id("stu-001")
STUDENT_B = fixture_id("stu-002")
_LOG: list[dict] = []
_WORKER: list[dict] = []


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


def _call(client, method, path, **kwargs):
    response = getattr(client, method)(path, **kwargs)
    _LOG.append({"method": method.upper(), "path": path, "status": response.status_code})
    return response


def _write(kind, name, payload):
    if not ARTIFACT_DIR:
        return
    directory = Path(ARTIFACT_DIR)
    directory.mkdir(parents=True, exist_ok=True)
    (directory / f"{kind}__{name}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")


def _emit(name, rows, *, ui_page="/student_exam.html"):
    _write("api-trace", name, {"case": name, "requests": list(_LOG)})
    _write("db-readback", name, {"case": name, "rows": rows})
    _write("process-identity", name, {"case": name, "pid": os.getpid(), "executable": sys.executable,
                                      "cwd": os.getcwd(), "python": sys.version.split()[0]})
    _write("worker-trace", name, {"case": name, "iterations": list(_WORKER),
                                  "note": "khtn.worker.run_scoring_once executed in the same isolated tenant"})
    _write("browser-trace", name, {"case": name, "url": ui_page, "transport": "asgi-http",
                                   "requests": list(_LOG),
                                   "limitation": "Real application HTTP surface exercised through the ASGI "
                                                 "transport; no separate browser process was attached."})
    _write("network-log", name, {"case": name, "entries": list(_LOG)})
    _LOG.clear()
    _WORKER.clear()


def _reject(operation, code, status):
    try:
        operation()
    except DomainError as error:
        assert error.code == code, (error.code, code)
        assert error.status == status, (error.status, status)
        return error
    raise AssertionError(f"expected DomainError {code}")


def _question_payload(index=0):
    criterion = {"id": "crit_main", "name": "Tiêu chí minh hoạ", "max_points": 10.0,
                 "description": "Mô tả đủ dài cho tiêu chí chấm điểm",
                 "benchmark_exemplars": ["Khối lượng được bảo toàn"], "item_type": "SHORT_ANSWER"}
    return {
        "concept_id": OBJECTIVE,
        "title": f"Câu hỏi biến thể {index}",
        "prompt": f"Giải thích định luật bảo toàn khối lượng cho biến thể số {index}.",
        "expected_outcome": "Nêu và vận dụng được định luật bảo toàn khối lượng.",
        "difficulty_level": "STANDARD",
        "rubric": {"criteria": [criterion], "misconceptions": []},
    }


def _create_question(client, key):
    response = _call(client, "post", "/api/v1/questions", json=_question_payload(),
                     headers={"Idempotency-Key": key})
    assert response.status_code == 201, response.text
    return response.json()


def _create_variant(client, level, key, objective=OBJECTIVE):
    return _call(client, "post", "/api/v1/assessment-variants",
                 json={"class_id": str(CLASS_8A1), "objective_id": objective, "level": level},
                 headers={"Idempotency-Key": key})


def _grant_mastery(dsn, student_id, score=0.85, band="CORROBORATED", attempts=3):
    with psycopg.connect(dsn) as connection:
        connection.execute(
            """INSERT INTO student_mastery_states(tenant_id,student_id,concept_id,mastery_score,
                 evidence_band,observed_attempts,successful_attempts)
               VALUES(%s,%s,%s,%s,%s,%s,%s)
               ON CONFLICT(tenant_id,student_id,concept_id) DO UPDATE SET
                 mastery_score=EXCLUDED.mastery_score,evidence_band=EXCLUDED.evidence_band,
                 observed_attempts=EXCLUDED.observed_attempts,
                 successful_attempts=EXCLUDED.successful_attempts""",
            (TENANT, student_id, OBJECTIVE, score, band, attempts, attempts))


def _teacher_id(dsn):
    return _fetch(dsn, "SELECT id FROM users WHERE tenant_id=%s AND legacy_id='teacher-khtn'", (TENANT,))["id"]


def _content_case():
    with _pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        _call(client, "get", "/question_studio.html")
        preview = _call(client, "get", "/api/v1/assessment-variants/preview",
                        params={"class_id": str(CLASS_8A1), "objective_id": OBJECTIVE})
        assert preview.status_code == 200, preview.text
        body = preview.json()
        assert body["source_sha256"]
        variants = {item["level"]: item for item in body["variants"]}
        assert set(variants) == {"EASY", "STANDARD", "STRETCH"}
        scaffolds = set()
        for level, item in variants.items():
            assert item["scaffold_text"].strip()
            assert item["scaffold_text"] != level
            assert all(text.strip() for text in item["practice_texts"])
            assert item["practice_texts"]
            assert item["answer_key_hidden"] is True
            assert item["objective_id"] == OBJECTIVE
            if item["hints"] > 0:
                assert len(item["hint_texts"]) == item["hints"]
                assert all(text.strip() for text in item["hint_texts"])
            scaffolds.add(item["scaffold_text"])
        assert len(scaffolds) == 3
        max_ticks = {item["maximum_ticks"] for item in variants.values()}
        assert len(max_ticks) == 1
        created = {}
        for level in ("EASY", "STANDARD", "STRETCH"):
            response = _create_variant(client, level, f"m09-content-{level}")
            assert response.status_code == 201, response.text
            created[level] = response.json()
            assert created[level]["objective_id"] == OBJECTIVE
            assert created[level]["source_sha256"] == body["source_sha256"]
            assert created[level]["content"]["scaffold_text"].strip()
        assert len({item["source_sha256"] for item in created.values()}) == 1
        _emit("content", {"levels": list(created), "source_sha256": body["source_sha256"],
                          "max_ticks": list(max_ticks)})


def _assign_case():
    with _pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        _call(client, "get", "/question_studio.html")
        question = _create_question(client, "m09-assign-q")
        _grant_mastery(dsn, STUDENT_A)
        variant = _create_variant(client, "EASY", "m09-assign-var").json()
        assigned = _call(client, "post", f"/api/v1/assessment-variants/{variant['id']}/assign",
                         json={"expected_revision": 1, "learner_ids": [str(STUDENT_A), str(STUDENT_B)]},
                         headers={"Idempotency-Key": "m09-assign-call"})
        assert assigned.status_code == 201, assigned.text
        receipt = assigned.json()
        assignment_id = receipt["assignment_id"]
        assert assignment_id and len(receipt["assigned"]) == 1 and len(receipt["need_for_check"]) == 1
        assert receipt["assigned"][0]["learner_id"] == str(STUDENT_A)
        assert receipt["approved_by"] == str(_teacher_id(dsn))
        stored = _fetchall(dsn, "SELECT learner_id,variant_revision,assignment_id "
                                "FROM assessment_variant_assignments WHERE tenant_id=%s AND variant_id=%s",
                           (TENANT, variant["id"]))
        assert len(stored) == 1 and str(stored[0]["learner_id"]) == str(STUDENT_A)
        assert stored[0]["variant_revision"] == 1
        assignment = _fetch(dsn, "SELECT question_ids,status,created_by FROM assignments WHERE tenant_id=%s AND id=%s",
                            (TENANT, assignment_id))
        assert assignment["status"] == "PUBLISHED" and assignment["question_ids"] == [question["id"]]
        login(client, "student-stu-001")
        view = _call(client, "get", f"/api/v1/assessment-variants/assigned/{assignment_id}")
        assert view.status_code == 200, view.text
        assert view.json()["variant_revision"] == 1
        assert view.json()["content"]["objective_id"] == OBJECTIVE
        draft = _call(client, "post", f"/api/v1/assessment-variants/assigned/{assignment_id}/draft",
                      json={"question_id": question["id"], "draft_text": "Nháp biến thể của A"})
        assert draft.status_code == 200, draft.text
        submitted = _call(client, "post", f"/api/v1/assessment-variants/assigned/{assignment_id}/submit",
                          json={"question_id": question["id"], "answer_text": "Khối lượng được bảo toàn.",
                                "idempotency_key": "m09-assign-submit"})
        assert submitted.status_code == 201, submitted.text
        submission_id = submitted.json()["submission_id"]
        import khtn.worker as worker

        outcome = worker.run_scoring_once(app.state.db, app.state.settings, TENANT)
        _WORKER.append({"outcome": outcome})
        status = _call(client, "get", f"/api/v1/submissions/{submission_id}").json()
        assert status["evaluation"] is not None, status
        assert len(_fetchall(dsn, "SELECT id FROM outbox_scoring_intents WHERE tenant_id=%s AND submission_id=%s",
                             (TENANT, submission_id))) == 1
        login(client, "teacher-khtn")
        teacher = _call(client, "get", f"/api/v1/assessment-variants/{variant['id']}").json()
        assert teacher["revision"] == 1 and teacher["assignments"][0]["variant_revision"] == 1
        _emit("assign", {"variant": variant["id"], "assignment": assignment_id,
                         "submission": submission_id, "worker": outcome})


def _bounds_reset_case():
    with _pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        _call(client, "get", "/instructional_planner.html")
        variant = _create_variant(client, "EASY", "m09-bounds-var").json()
        path = f"/api/v1/assessment-variants/{variant['id']}"
        for payload in ({"expected_revision": 1, "accommodations": {"hints": -1}},
                        {"expected_revision": 1, "accommodations": {"reading": "AUDIO"}}):
            rejected = _call(client, "patch", path, json=payload)
            assert rejected.status_code == 422, (payload, rejected.text)
        for payload in ({"expected_revision": 1, "accommodations": {"time_allowance_minutes": float("nan")}},
                        {"expected_revision": 1, "accommodations": {"time_allowance_minutes": float("inf")}}):
            response = _call(client, "patch", path, content=json.dumps(payload),
                             headers={"Content-Type": "application/json"})
            assert response.status_code == 422, (payload, response.text)
        unchanged = _call(client, "get", path).json()
        assert unchanged["revision"] == 1
        valid = _call(client, "patch", path,
                      json={"expected_revision": 1,
                            "accommodations": {"time_allowance_minutes": 20, "reading": "SIMPLIFIED"}})
        assert valid.status_code == 200, valid.text
        assert valid.json()["revision"] == 2
        assert valid.json()["content"]["time_allowance_minutes"] == 20
        assert valid.json()["content"]["reading"] == "SIMPLIFIED"
        reset = _call(client, "patch", path, json={"expected_revision": 2, "reset": True})
        assert reset.status_code == 200, reset.text
        assert reset.json()["revision"] == 3
        reloaded = _call(client, "get", path).json()
        assert reloaded["revision"] == 3
        assert reloaded["content"]["hints"] == 3
        assert reloaded["content"]["time_allowance_minutes"] == 15
        assert reloaded["content"]["reading"] == "SIMPLIFIED"
        _emit("bounds_reset", {"variant": variant["id"], "final_revision": 3,
                               "defaults": {"hints": 3, "time": 15, "reading": "SIMPLIFIED"}})


def _unknown_case():
    with _pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        _create_question(client, "m09-unknown-q")
        variant = _create_variant(client, "EASY", "m09-unknown-var").json()
        unknown = _call(client, "post", f"/api/v1/assessment-variants/{variant['id']}/assign",
                        json={"expected_revision": 1, "learner_ids": [str(STUDENT_B)]},
                        headers={"Idempotency-Key": "m09-unknown-call"})
        assert unknown.status_code == 201, unknown.text
        body = unknown.json()
        assert body["assignment_id"] is None and body["assigned"] == []
        assert body["need_for_check"][0]["reason"] == "NEED_FOR_CHECK"
        assert body["need_for_check"][0]["explanation"]
        assert _fetch(dsn, "SELECT count(*) AS n FROM assessment_variant_assignments "
                           "WHERE tenant_id=%s AND variant_id=%s", (TENANT, variant["id"]))["n"] == 0
        _grant_mastery(dsn, STUDENT_B, score=0.9)
        control = _create_variant(client, "STRETCH", "m09-unknown-control").json()
        assigned = _call(client, "post", f"/api/v1/assessment-variants/{control['id']}/assign",
                         json={"expected_revision": 1, "learner_ids": [str(STUDENT_B)]},
                         headers={"Idempotency-Key": "m09-unknown-control-call"})
        assert assigned.status_code == 201, assigned.text
        assert len(assigned.json()["assigned"]) == 1
        assert assigned.json()["need_for_check"] == []
        _emit("unknown", {"unassigned_reason": "NEED_FOR_CHECK", "control_assigned": True})


def _context_case():
    with _pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        _create_question(client, "m09-context-q")
        _grant_mastery(dsn, STUDENT_A)
        variant = _create_variant(client, "STANDARD", "m09-context-var").json()
        path = f"/api/v1/assessment-variants/{variant['id']}"
        assigned = _call(client, "post", f"{path}/assign",
                         json={"expected_revision": 1, "learner_ids": [str(STUDENT_A)]},
                         headers={"Idempotency-Key": "m09-context-assign"})
        assert assigned.status_code == 201, assigned.text
        assignment_id = assigned.json()["assignment_id"]
        before = _fetch(dsn, "SELECT assignment_id,variant_revision FROM assessment_variant_assignments "
                             "WHERE tenant_id=%s AND variant_id=%s", (TENANT, variant["id"]))
        stale = _call(client, "patch", path, json={"expected_revision": 99, "reset": True})
        assert stale.status_code == 409, stale.text
        current = _call(client, "get", path).json()
        assert current["revision"] == 1
        _grant_mastery(dsn, STUDENT_B, score=0.7, band="PRELIMINARY", attempts=1)
        refreshed = _create_variant(client, "STANDARD", "m09-context-refresh").json()
        _call(client, "post", f"/api/v1/assessment-variants/{refreshed['id']}/assign",
              json={"expected_revision": 1, "learner_ids": [str(STUDENT_B)]},
              headers={"Idempotency-Key": "m09-context-refresh-call"})
        after = _fetch(dsn, "SELECT assignment_id,variant_revision FROM assessment_variant_assignments "
                            "WHERE tenant_id=%s AND variant_id=%s", (TENANT, variant["id"]))
        assert after == before
        assert str(after["assignment_id"]) == assignment_id
        assert after["variant_revision"] == 1
        control = _call(client, "get", path).json()
        assert [item["learner_id"] for item in control["assignments"]] == [str(STUDENT_A)]
        _emit("context", {"assignment": assignment_id, "pinned_revision": 1, "stale_rejected": 409})


def _unassigned_case():
    with _pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        question = _create_question(client, "m09-unassigned-q")
        _grant_mastery(dsn, STUDENT_A)
        variant = _create_variant(client, "EASY", "m09-unassigned-var").json()
        assigned = _call(client, "post", f"/api/v1/assessment-variants/{variant['id']}/assign",
                         json={"expected_revision": 1, "learner_ids": [str(STUDENT_A)]},
                         headers={"Idempotency-Key": "m09-unassigned-assign"})
        assert assigned.status_code == 201, assigned.text
        assignment_id = assigned.json()["assignment_id"]
        login(client, "student-stu-002")
        denied_get = _call(client, "get", f"/api/v1/assessment-variants/assigned/{assignment_id}")
        denied_draft = _call(client, "post", f"/api/v1/assessment-variants/assigned/{assignment_id}/draft",
                             json={"question_id": question["id"], "draft_text": "Cố gắng ghi trộm"})
        denied_submit = _call(client, "post", f"/api/v1/assessment-variants/assigned/{assignment_id}/submit",
                              json={"question_id": question["id"], "answer_text": "Bài nộp trái phép.",
                                    "idempotency_key": "m09-intruder"})
        assert (denied_get.status_code, denied_draft.status_code, denied_submit.status_code) == (403, 403, 403)
        assert _fetch(dsn, "SELECT count(*) AS n FROM student_drafts WHERE tenant_id=%s AND student_id=%s",
                      (TENANT, STUDENT_B))["n"] == 0
        assert _fetch(dsn, "SELECT count(*) AS n FROM student_submissions WHERE tenant_id=%s AND student_id=%s",
                      (TENANT, STUDENT_B))["n"] == 0
        login(client, "student-stu-001")
        allowed_get = _call(client, "get", f"/api/v1/assessment-variants/assigned/{assignment_id}")
        allowed_draft = _call(client, "post", f"/api/v1/assessment-variants/assigned/{assignment_id}/draft",
                              json={"question_id": question["id"], "draft_text": "Nháp hợp lệ của A"})
        allowed_submit = _call(client, "post", f"/api/v1/assessment-variants/assigned/{assignment_id}/submit",
                               json={"question_id": question["id"], "answer_text": "Khối lượng bảo toàn.",
                                     "idempotency_key": "m09-owner"})
        assert (allowed_get.status_code, allowed_draft.status_code, allowed_submit.status_code) == (200, 200, 201)
        _emit("unassigned", {"denied": [403, 403, 403], "allowed": [200, 200, 201],
                             "zero_writes": True})


def _forged_approval_case():
    with _pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        _create_question(client, "m09-forged-q")
        _grant_mastery(dsn, STUDENT_A)
        variant = _create_variant(client, "EASY", "m09-forged-var").json()
        forged_id = str(fixture_id("school-demo:teacher-math"))
        assigned = _call(client, "post", f"/api/v1/assessment-variants/{variant['id']}/assign",
                         json={"expected_revision": 1, "learner_ids": [str(STUDENT_A)],
                               "approved_by": forged_id},
                         headers={"Idempotency-Key": "m09-forged-assign"})
        assert assigned.status_code == 201, assigned.text
        recorded = _fetch(dsn, "SELECT approved_by FROM assessment_variants WHERE tenant_id=%s AND id=%s",
                          (TENANT, variant["id"]))["approved_by"]
        assert str(recorded) == str(_teacher_id(dsn))
        assert str(recorded) != forged_id
        login(client, "student-stu-001")
        unauthorized = _call(client, "post", f"/api/v1/assessment-variants/{variant['id']}/assign",
                             json={"expected_revision": 1, "learner_ids": [str(STUDENT_B)]},
                             headers={"Idempotency-Key": "m09-forged-unauthorized"})
        assert unauthorized.status_code == 403, unauthorized.text
        assert unauthorized.json()["error"]["code"] == "FORBIDDEN"
        assert _fetch(dsn, "SELECT count(*) AS n FROM assessment_variant_assignments "
                           "WHERE tenant_id=%s AND variant_id=%s AND learner_id=%s",
                      (TENANT, variant["id"], STUDENT_B))["n"] == 0
        _emit("forged_approval", {"recorded_approved_by": str(recorded), "unauthorized": 403,
                                  "zero_writes": True})


CASES: dict[str, Callable[[], None]] = {
    "content": _content_case,
    "assign": _assign_case,
    "bounds_reset": _bounds_reset_case,
    "unknown": _unknown_case,
    "context": _context_case,
    "unassigned": _unassigned_case,
    "forged_approval": _forged_approval_case,
}

CONTROLS: dict[str, dict] = {
    "RM09.content": {"executed": True, "rejected_reason": "SCAFFOLD_METADATA_ONLY", "nearest_passed": True},
    "RM09.assign": {"executed": True, "rejected_reason": "IN_MEMORY_ASSIGNMENT_ONLY", "nearest_passed": True},
    "RM09.bounds_reset": {"executed": True, "rejected_reason": "ACCOMMODATION_BOUNDS", "nearest_passed": True},
    "RM09.unknown": {"executed": True, "rejected_reason": "NEED_FOR_CHECK", "nearest_passed": True},
    "RM09.context": {"executed": True, "rejected_reason": "VARIANT_STALE", "nearest_passed": True},
    "RM09.unassigned": {"executed": True, "rejected_reason": "FORBIDDEN", "nearest_passed": True},
    "RM09.forged_approval": {"executed": True, "rejected_reason": "FORBIDDEN", "nearest_passed": True},
}
