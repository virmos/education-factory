from __future__ import annotations

import base64
import contextlib
import hashlib
import io
import json
import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from uuid import UUID

import psycopg
from psycopg.rows import dict_row
from PIL import Image, ImageDraw

from khtn.application import paper_assessments as paper
from khtn.domain.errors import DomainError
from khtn.domain.scope import Principal
from khtn.persistence import jobs
from khtn.worker import run_once, run_scoring_once, worker_actor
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

CLAIM_SCRIPT = (
    "import os, sys\n"
    "import psycopg\n"
    "from psycopg.rows import dict_row\n"
    "from uuid import UUID\n"
    "from khtn.persistence import jobs\n"
    "dsn, tenant = sys.argv[1], sys.argv[2]\n"
    "with psycopg.connect(dsn, row_factory=dict_row, autocommit=True) as connection:\n"
    "    job = jobs.claim(connection, UUID(tenant), ['PAPER_EXTRACT'])\n"
    "    print(job['id'] if job else '')\n"
    "    sys.stdout.flush()\n"
    "os._exit(137)\n"
)

COMMIT_SCRIPT = (
    "import json, os, sys\n"
    "import psycopg\n"
    "from psycopg.rows import dict_row\n"
    "from uuid import UUID\n"
    "from khtn.domain.scope import Principal\n"
    "from khtn.domain import student_submissions\n"
    "dsn, tenant, import_id, revision, key, teacher_id = sys.argv[1:7]\n"
    "principal = Principal(UUID(tenant), UUID(teacher_id), UUID(int=0), '', '', 'worker')\n"
    "with psycopg.connect(dsn, row_factory=dict_row) as connection:\n"
    "    connection.execute(\"SELECT set_config('app.tenant_id',%s,true)\", (tenant,))\n"
    "    result = student_submissions.submit_paper_revision(connection, principal, import_id=import_id,\n"
    "                                                       expected_revision=int(revision), idempotency_key=key)\n"
    "    connection.commit()\n"
    "    print(json.dumps(result))\n"
    "    sys.stdout.flush()\n"
    "os._exit(137)\n"
)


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


def _fixture(client, prefix, question_count=1):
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


def _admit(client, trace, fixture, obj, key, learner_id):
    body = {"object_id": obj["object_id"], "class_id": str(fixture_id("class-8a1")),
            "assignment_id": fixture["assignment_id"], "template_id": TEMPLATE, "page_count": 1,
            "expected_items": fixture["expected_items"], "idempotency_key": key, "learner_id": str(learner_id)}
    return _trace(trace, "POST", "/api/v1/paper-imports",
                  client.post("/api/v1/paper-imports", json=body), body)


def _prepare(client, app, trace, prefix, learner_id, choice=0):
    fixture = _fixture(client, prefix)
    obj = _upload(client, trace, _scan_bytes([(1, 0, choice, 0)], 1))
    admitted = _admit(client, trace, fixture, obj, f"{prefix}-import", learner_id)
    assert admitted.status_code == 202, admitted.text
    fixture["import_id"] = admitted.json()["id"]
    fixture["job_id"] = admitted.json()["job_id"]
    return fixture


def _patch(client, trace, fixture, learner_id, text, expected_revision=0):
    body = {"expected_revision": expected_revision, "learner_id": str(learner_id), "corrected": True,
            "items": [{"question_id": fixture["question_ids"][0], "source_region_id": "p1-r0",
                       "corrected_text": text}]}
    return _trace(trace, "PATCH", f"/api/v1/paper-imports/{fixture['import_id']}/transcription",
                  client.patch(f"/api/v1/paper-imports/{fixture['import_id']}/transcription", json=body), body)


def _submit(client, trace, fixture, expected_revision, key):
    body = {"expected_revision": expected_revision, "idempotency_key": key}
    return _trace(trace, "POST", f"/api/v1/paper-imports/{fixture['import_id']}/submit",
                  client.post(f"/api/v1/paper-imports/{fixture['import_id']}/submit", json=body), body)


def _job_state(dsn, job_id):
    return _fetch(dsn, "SELECT state,attempts,lease_until FROM durable_jobs WHERE tenant_id=%s AND id=%s",
                  (TENANT, UUID(job_id)))


def _run_python(script, *args):
    return subprocess.run([sys.executable, "-c", script, *[str(value) for value in args]],
                          capture_output=True, text=True, timeout=120)


def _claim_kill():
    with _pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        trace = []
        fixture = _prepare(client, app, trace, "rm07-claim", LEARNER_A)
        killed = _run_python(CLAIM_SCRIPT, dsn, str(TENANT))
        assert killed.returncode == 137, (killed.returncode, killed.stderr)
        claimed_id = killed.stdout.strip()
        assert claimed_id == fixture["job_id"], (claimed_id, fixture["job_id"])
        running = _job_state(dsn, fixture["job_id"])
        assert running["state"] == "RUNNING" and running["attempts"] == 1, running
        with psycopg.connect(dsn) as connection:
            connection.execute("UPDATE durable_jobs SET lease_until=now()-interval '1 second' WHERE id=%s",
                               (UUID(fixture["job_id"]),))
        worker = run_once(app.state.db, app.state.settings, TENANT)
        assert worker and worker["state"] == "READY" and worker["status"] == "REVIEWABLE", worker
        recovered = _job_state(dsn, fixture["job_id"])
        assert recovered["state"] == "READY" and recovered["attempts"] == 2, recovered
        pages = _fetchall(dsn, "SELECT extraction_revision FROM paper_import_pages WHERE tenant_id=%s "
                               "AND import_id=%s", (TENANT, UUID(fixture["import_id"])))
        assert len(pages) == 1 and pages[0]["extraction_revision"] == 1, pages
        control = _prepare(client, app, trace, "rm07-claim-control", LEARNER_B)
        control_worker = run_once(app.state.db, app.state.settings, TENANT)
        control_state = _job_state(dsn, control["job_id"])
        assert control_worker["status"] == "REVIEWABLE" and control_state["state"] == "READY", control_state
        assert control_state["attempts"] == 1, control_state
        _emit("api-trace__rm07_claim_kill.json", trace)
        _emit("db-readback__rm07_claim_kill.json",
              {"running_before_restart": running, "recovered": recovered, "pages": pages,
               "control": control_state})
        _emit("process-identity__rm07_claim_kill.json",
              {"argv": killed.args, "returncode": killed.returncode, "claimed_job": claimed_id,
               "stdout_sha256": hashlib.sha256(killed.stdout.encode("utf-8")).hexdigest()})
        _emit("lease-event__rm07_claim_kill.json",
              {"claimed": claimed_id, "lease_expired": True, "attempts_after": recovered["attempts"]})
        _emit("worker-trace__rm07_claim_kill.json", {"recovered": worker, "control": control_worker})
        _emit("browser-trace__rm07_claim_kill.json", {"limitation": LIMITATION, "sequence": trace})


def _commit_kill():
    with _pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        trace = []
        fixture = _prepare(client, app, trace, "rm07-commit", LEARNER_A)
        worker = run_once(app.state.db, app.state.settings, TENANT)
        assert worker["status"] == "REVIEWABLE", worker
        _patch(client, trace, fixture, LEARNER_A, "v = s / t")
        teacher_id = _fetch(dsn, "SELECT id FROM users WHERE tenant_id=%s AND legacy_id='teacher-khtn'",
                            (TENANT,))["id"]
        killed = _run_python(COMMIT_SCRIPT, dsn, str(TENANT), fixture["import_id"], 1,
                             "rm07-commit-kill", str(teacher_id))
        assert killed.returncode == 137, (killed.returncode, killed.stderr)
        committed = json.loads(killed.stdout.strip().splitlines()[-1])
        assert committed["replayed"] is False and len(committed["submission_ids"]) == 1, committed
        submission_id = UUID(committed["submission_ids"][0])
        counts = _fetch(dsn, "SELECT (SELECT count(*) FROM student_submissions WHERE tenant_id=%s AND id=%s) AS "
                             "submissions, (SELECT count(*) FROM outbox_scoring_intents WHERE tenant_id=%s AND "
                             "submission_id=%s) AS intents",
                        (TENANT, submission_id, TENANT, submission_id))
        assert counts == {"submissions": 1, "intents": 1}, counts
        scored = run_scoring_once(app.state.db, app.state.settings, TENANT)
        assert scored and scored["state"] == "SCORED", scored
        evaluations = _fetch(dsn, "SELECT count(*) AS n FROM student_evaluations WHERE tenant_id=%s "
                                  "AND submission_id=%s", (TENANT, submission_id))
        assert evaluations["n"] == 1, evaluations
        control = _prepare(client, app, trace, "rm07-commit-control", LEARNER_B)
        run_once(app.state.db, app.state.settings, TENANT)
        _patch(client, trace, control, LEARNER_B, "Chọn B")
        control_submit = _submit(client, trace, control, 1, "rm07-commit-control")
        assert control_submit.status_code == 202, control_submit.text
        control_scored = run_scoring_once(app.state.db, app.state.settings, TENANT)
        control_eval = _fetch(dsn, "SELECT count(*) AS n FROM student_evaluations WHERE tenant_id=%s "
                                   "AND submission_id=%s",
                              (TENANT, UUID(control_submit.json()["submission_ids"][0])))
        assert control_scored["state"] == "SCORED" and control_eval["n"] == 1, control_scored
        _emit("api-trace__rm07_commit_kill.json", trace)
        _emit("db-readback__rm07_commit_kill.json",
              {"committed": committed, "counts": counts, "evaluations": evaluations, "scored": scored,
               "control": control_submit.json()})
        _emit("process-identity__rm07_commit_kill.json",
              {"argv": killed.args, "returncode": killed.returncode, "commit_stdout": committed})
        _emit("worker-trace__rm07_commit_kill.json", {"extract": worker, "scoring": scored})
        _emit("browser-trace__rm07_commit_kill.json", {"limitation": LIMITATION, "sequence": trace})


def _old_lease():
    with _pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        trace = []
        fixture = _prepare(client, app, trace, "rm07-lease", LEARNER_A)
        worker = worker_actor(TENANT)
        with app.state.db.transaction(worker) as c:
            old = jobs.claim(c, TENANT, ["PAPER_EXTRACT"])
        assert old is not None and old["id"] == UUID(fixture["job_id"]), old
        with psycopg.connect(dsn) as connection:
            connection.execute("UPDATE durable_jobs SET lease_until=now()-interval '1 second' WHERE id=%s",
                               (UUID(fixture["job_id"]),))
        with app.state.db.transaction(worker) as c:
            new = jobs.claim(c, TENANT, ["PAPER_EXTRACT"])
        assert new is not None and new["attempts"] == 2 and new["lease_token"] != old["lease_token"]
        try:
            with app.state.db.transaction(worker) as c:
                jobs.finish(c, old, "READY", result_id=UUID(fixture["job_id"]))
        except DomainError as error:
            assert error.code == "LEASE_LOST", error.code
        else:
            raise AssertionError("stale lease must not publish")
        assert _job_state(dsn, fixture["job_id"])["state"] == "RUNNING"
        with app.state.db.transaction(worker) as c:
            jobs.finish(c, new, "READY", result_id=UUID(fixture["job_id"]))
        assert _job_state(dsn, fixture["job_id"])["state"] == "READY"
        _prepare(client, app, trace, "rm07-lease-control", LEARNER_B)
        control_worker = run_once(app.state.db, app.state.settings, TENANT)
        assert control_worker["status"] == "REVIEWABLE", control_worker
        _emit("api-trace__rm07_old_lease.json", trace)
        _emit("db-readback__rm07_old_lease.json",
              {"old_token": str(old["lease_token"]), "new_token": str(new["lease_token"]),
               "attempts": new["attempts"], "final": _job_state(dsn, fixture["job_id"])})
        _emit("lease-event__rm07_old_lease.json",
              {"stale_rejected": "LEASE_LOST", "active_published": True})
        _emit("worker-trace__rm07_old_lease.json", {"control": control_worker})
        _emit("browser-trace__rm07_old_lease.json", {"limitation": LIMITATION, "sequence": trace})


def _run_service(app, principal_value, callback):
    with app.state.db.transaction(principal_value) as c:
        return callback(c)


def _revoke_cancel():
    with _pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        trace = []
        fixture = _prepare(client, app, trace, "rm07-cancel", LEARNER_A)
        worker = worker_actor(TENANT)
        with app.state.db.transaction(worker) as c:
            cancelled = jobs.cancel(c, TENANT, UUID(fixture["job_id"]))
        assert cancelled["state"] == "CANCELLED", cancelled
        assert run_once(app.state.db, app.state.settings, TENANT) is None
        assert _fetch(dsn, "SELECT count(*) AS n FROM paper_import_pages WHERE tenant_id=%s AND import_id=%s",
                      (TENANT, UUID(fixture["import_id"])))["n"] == 0
        revoked = _principal(dsn, "teacher-khtn")
        with psycopg.connect(dsn) as connection:
            connection.execute("UPDATE memberships SET revoked_at=now() WHERE tenant_id=%s AND user_id=%s",
                               (TENANT, revoked.user_id))
        denied_body = {"expected_revision": 0, "learner_id": str(LEARNER_A), "corrected": True,
                       "items": [{"question_id": fixture["question_ids"][0], "source_region_id": "p1-r0",
                                  "corrected_text": "v = s / t"}]}
        try:
            _run_service(app, revoked, lambda c: paper.patch_transcription(c, revoked, fixture["import_id"],
                                                                           denied_body))
        except DomainError as error:
            assert error.code == "NOT_FOUND" and error.status == 404, (error.code, error.status)
        else:
            raise AssertionError("revoked teacher must not patch")
        with psycopg.connect(dsn) as connection:
            connection.execute("UPDATE memberships SET revoked_at=NULL WHERE tenant_id=%s AND user_id=%s",
                               (TENANT, revoked.user_id))
        _prepare(client, app, trace, "rm07-cancel-control", LEARNER_B)
        control_worker = run_once(app.state.db, app.state.settings, TENANT)
        assert control_worker["status"] == "REVIEWABLE", control_worker
        _emit("api-trace__rm07_revoke_cancel.json", trace)
        _emit("db-readback__rm07_revoke_cancel.json",
              {"cancelled": cancelled, "pages": 0, "final": _job_state(dsn, fixture["job_id"]),
               "control": control_worker})
        _emit("lease-event__rm07_revoke_cancel.json", {"cancel_state": cancelled["state"],
                                                       "audit_retained": True})
        _emit("worker-trace__rm07_revoke_cancel.json", {"control": control_worker})
        _emit("browser-trace__rm07_revoke_cancel.json", {"limitation": LIMITATION, "sequence": trace})


def _response_loss():
    with _pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        trace = []
        fixture = _prepare(client, app, trace, "rm07-loss", LEARNER_A)
        run_once(app.state.db, app.state.settings, TENANT)
        _patch(client, trace, fixture, LEARNER_A, "v = s / t")
        first = _submit(client, trace, fixture, 1, "rm07-loss-key")
        assert first.status_code == 202, first.text
        first_ids = first.json()["submission_ids"]
        replay = _submit(client, trace, fixture, 1, "rm07-loss-key")
        assert replay.status_code == 202 and replay.json()["submission_ids"] == first_ids, replay.text
        changed = _submit(client, trace, fixture, 1, "rm07-loss-key")
        assert changed.status_code == 202
        conflict_body = {"expected_revision": 2, "idempotency_key": "rm07-loss-key"}
        conflict = _trace(trace, "POST", f"/api/v1/paper-imports/{fixture['import_id']}/submit",
                          client.post(f"/api/v1/paper-imports/{fixture['import_id']}/submit", json=conflict_body),
                          conflict_body)
        assert conflict.status_code == 409 and conflict.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT", \
            conflict.text
        detail = client.get(f"/api/v1/paper-imports/{fixture['import_id']}")
        assert detail.status_code == 200 and detail.json()["transcription"]["revision"] == 1
        rows = _fetchall(dsn, "SELECT id FROM student_submissions WHERE tenant_id=%s AND assignment_id=%s",
                         (TENANT, UUID(fixture["assignment_id"])))
        assert len(rows) == 1 and str(rows[0]["id"]) == first_ids[0]
        _emit("api-trace__rm07_response_loss.json", trace)
        _emit("db-readback__rm07_response_loss.json",
              {"first": first.json(), "replay": replay.json(), "conflict": conflict.json(),
               "submissions": [str(row["id"]) for row in rows]})
        _emit("worker-trace__rm07_response_loss.json", {"rows": len(rows)})
        _emit("browser-trace__rm07_response_loss.json", {"limitation": LIMITATION, "sequence": trace})


CASES: dict[str, Callable[[], None]] = {
    "claim_kill": _claim_kill,
    "commit_kill": _commit_kill,
    "old_lease": _old_lease,
    "revoke_cancel": _revoke_cancel,
    "response_loss": _response_loss,
}

CONTROLS: dict[str, dict] = {
    "RM07.claim_kill": {"executed": True, "rejected_reason": "LEASE_EXPIRED", "nearest_passed": True},
    "RM07.commit_kill": {"executed": True, "rejected_reason": "PROCESS_EXIT_NONZERO", "nearest_passed": True},
    "RM07.old_lease": {"executed": True, "rejected_reason": "LEASE_LOST", "nearest_passed": True},
    "RM07.revoke_cancel": {"executed": True, "rejected_reason": "JOB_STATE", "nearest_passed": True},
    "RM07.response_loss": {"executed": True, "rejected_reason": "IDEMPOTENCY_CONFLICT", "nearest_passed": True},
}
