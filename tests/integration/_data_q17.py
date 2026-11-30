from __future__ import annotations

import json
import os
import socket
import sys
from collections.abc import Callable
from uuid import UUID

os.environ.setdefault("npm_config_cache", "/tmp/opencode/khtn-q17-npm-cache")

import psycopg
from psycopg.rows import dict_row

from khtn.application.exports import run_feedback_once
from scripts.rehearse_accessibility import Browser
from scripts.seed_mvc import fixture_id
from tests.integration._assessment import CLASS_8A1, TENANT, create_question, score_now, submit
from tests.integration._data_harness import emit, emit_browser, pg, serve
from tests.integration.conftest import login

FUNCTION = "test_context_authority"
CLASS_8A2 = fixture_id("class-8a2")
TEACHER = fixture_id("school-demo:teacher-khtn")
MATH = fixture_id("school-demo:teacher-math")
CONCEPT = "KHTN8.CHEM.MASS_CONSERVATION"
ANSWER = "Khối lượng các chất phản ứng bằng khối lượng sản phẩm trong bình kín."
STUDENT_A = "student-stu-001"
STUDENT_B = "student-stu-002"
STUDENT_8A2 = "student-stu-043"
DRAFT_TEXT = "Bản nháp riêng của học sinh một"


def _fetch(dsn, sql, params=()):
    with psycopg.connect(dsn, row_factory=dict_row) as connection:
        return connection.execute(sql, params).fetchone()


def _assignment(client, class_id, question_ids, key):
    body = {"class_id": str(class_id), "title": "Q17 kiểm tra quyền", "question_ids": list(question_ids),
            "allow_late_submissions": False}
    response = client.post("/api/v1/assessment/assignments", json=body,
                           headers={"Idempotency-Key": key})
    assert response.status_code == 201, response.text
    return response.json()


def _grade(client, app, prefix, class_id, student, count):
    login(client, "teacher-khtn")
    questions = [create_question(client, key=f"{prefix}-q{index}") for index in range(count)]
    assignment = _assignment(client, class_id, [question["id"] for question in questions], f"{prefix}-a")
    login(client, student)
    receipts = [submit(client, assignment["id"], questions[index]["id"], f"{ANSWER} #{index}",
                       key=f"{prefix}-s{index}") for index in range(count)]
    for _ in range(count + 1):
        if score_now(app) is None:
            break
    login(client, "teacher-khtn")
    submissions, evaluations = [], []
    for receipt in receipts:
        body = receipt.json()
        submissions.append(body["submission_id"])
        detail = client.get(f"/api/v1/submissions/{body['submission_id']}")
        assert detail.status_code == 200, detail.text
        assert detail.json()["evaluation"] is not None, detail.json()
        evaluations.append(detail.json()["evaluation"]["id"])
    return {"class_id": class_id, "assignment_id": assignment["id"],
            "question_ids": [question["id"] for question in questions],
            "submission_ids": submissions, "evaluation_ids": evaluations}


def _approve(client, evaluation_id, key):
    response = client.post(f"/api/v1/evaluations/{evaluation_id}/approve", json={},
                           headers={"Idempotency-Key": key})
    assert response.status_code == 200, response.text
    return response.json()


def _bundle_body(seed, evaluation_id, revision, fmt="csv", audience="STUDENT"):
    return {"class_id": str(seed["class_id"]), "assignment_id": seed["assignment_id"], "format": fmt,
            "audience": audience,
            "selections": [{"evaluation_id": evaluation_id, "authority_revision": revision}]}


def _create_bundle(client, body, key):
    response = client.post("/api/v1/feedback-exports", json=body,
                           headers={"Idempotency-Key": key})
    assert response.status_code == 202, response.text
    return response.json()


def _revoke(dsn, class_id, user_id):
    with psycopg.connect(dsn) as connection:
        connection.execute("UPDATE memberships SET revoked_at=now() WHERE tenant_id=%s AND class_id=%s "
                           "AND user_id=%s", (TENANT, class_id, user_id))
        connection.commit()


def _restore(dsn, class_id, user_id):
    with psycopg.connect(dsn) as connection:
        connection.execute("UPDATE memberships SET revoked_at=NULL WHERE tenant_id=%s AND class_id=%s "
                           "AND user_id=%s", (TENANT, class_id, user_id))
        connection.commit()


def _emit_worker(name, app, dsn, job_id=None):
    lease = _fetch(dsn, "SELECT kind,state,attempts,lease_until FROM durable_jobs "
                        "WHERE tenant_id=%s AND id=%s", (TENANT, UUID(str(job_id)))) if job_id else None
    emit("worker-trace", name, {"function": "khtn.application.exports.run_feedback_once",
                                "job_id": str(job_id) if job_id else None,
                                "job_state": lease["state"] if lease else None,
                                "attempts": lease["attempts"] if lease else None})
    emit("process-identity", name, {"pid": os.getpid(), "host": socket.gethostname(),
                                    "python": sys.version.split()[0],
                                    "build_version": app.state.settings.build_version,
                                    "deployment_id": app.state.settings.deployment_id,
                                    "tenant_id": str(TENANT)})
    emit("lease-event", name, {"job_id": str(job_id) if job_id else None,
                               "job_state": lease["state"] if lease else None,
                               "attempts": lease["attempts"] if lease else None,
                               "lease_until": str(lease["lease_until"]) if lease else None})


def _login_teacher_js(subject="teacher-khtn"):
    return """async () => {
      await page.waitForFunction(() => document.querySelectorAll('#account option').length > 1);
      await page.evaluate((value) => { document.querySelector('#account').value = value; }, %s);
      await page.evaluate(() => document.getElementById('login-button').click());
      await page.waitForSelector('#workspace:not([hidden])');
      await page.waitForSelector('#queue .card, #queue p');
      return true;
    }""" % json.dumps(subject)


def _student_login_js(subject):
    return """async () => {
      await page.waitForFunction(() => document.querySelectorAll('#account option').length > 1);
      await page.evaluate((value) => { document.querySelector('#account').value = value; }, %s);
      await page.evaluate(() => document.getElementById('login-button').click());
      await page.waitForSelector('#workspace:not([hidden])');
      await page.waitForFunction(() => document.querySelectorAll('#assignment option').length > 0);
      return true;
    }""" % json.dumps(subject)


def _logout_js():
    return """async () => {
      await page.evaluate(() => {
        [...document.querySelectorAll('#identity button')]
          .find((node) => node.textContent === 'Đăng xuất').click();
      });
      await page.waitForSelector('#login:not([hidden])');
      return true;
    }"""


def _select_assignment_js(assignment_id):
    return """async () => {
      await page.evaluate((value) => {
        const select = document.getElementById('assignment');
        select.value = value;
        select.dispatchEvent(new Event('change'));
      }, %s);
      await page.waitForSelector('[data-question] textarea');
      return true;
    }""" % json.dumps(str(assignment_id))


def _text_value_js(question_id):
    return """() => document.querySelector('[data-question="%s"] textarea').value""" % question_id


def _type_draft_js(question_id, text):
    return """async () => {
      await page.evaluate((payload) => {
        const area = document.querySelector(`[data-question="${payload.id}"] textarea`);
        area.value = payload.text;
        area.dispatchEvent(new Event('input'));
      }, %s);
      return true;
    }""" % json.dumps({"id": question_id, "text": text})


def _save_draft_js(question_id):
    return """async () => {
      await page.evaluate((id) => {
        const card = document.querySelector(`[data-question="${id}"]`);
        [...card.querySelectorAll('button')].find((node) => node.textContent === 'Lưu nháp ngay').click();
      }, %s);
      await page.waitForFunction(() => document.getElementById('save-state').textContent.includes('Đã lưu nháp'));
      return await page.evaluate(() => ({state: document.getElementById('save-state').textContent}));
    }""" % json.dumps(question_id)


def _delayed_class_js(hold_class, target_class, target_text):
    return """async () => {
      const HOLD = %s, TARGET = %s, TEXT = %s;
      await page.evaluate(() => { window.__q17Held = false; window.__q17Release = false; });
      await page.route('**/evaluations/review-queue**', async (route) => {
        if (route.request().url().includes(HOLD)) {
          await page.evaluate(() => { window.__q17Held = true; });
          while (!(await page.evaluate(() => window.__q17Release === true))) {
            await page.waitForTimeout(50);
          }
        }
        await route.continue();
      });
      const setClass = (value) => page.evaluate((chosen) => {
        const select = document.getElementById('class-select');
        select.value = chosen;
        select.dispatchEvent(new Event('change'));
      }, value);
      await setClass(HOLD);
      await page.waitForFunction(() => window.__q17Held === true);
      await setClass(TARGET);
      await page.waitForFunction((text) => {
        const info = document.getElementById('review-page-info');
        return info && info.textContent.includes(text);
      }, TEXT);
      const snapshot = () => page.evaluate(() => ({
        info: document.getElementById('review-page-info').textContent,
        cards: [...document.querySelectorAll('#queue .card')].map((card) => card.dataset.evaluation),
        selected: document.getElementById('class-select').value,
      }));
      const before = await snapshot();
      await page.evaluate(() => { window.__q17Release = true; });
      await page.waitForTimeout(800);
      const after = await snapshot();
      await page.unroute('**/evaluations/review-queue**');
      return {before, after};
    }""" % (json.dumps(str(hold_class)), json.dumps(str(target_class)), json.dumps(target_text))


def _foreign_read():
    with pg() as (client, app, dsn):
        _grade(client, app, "q17-fr", CLASS_8A1, STUDENT_A, 2)
        login(client, "teacher-math")
        foreign_class = client.get("/api/v1/evaluations/review-queue",
                                   params={"class_id": str(CLASS_8A2)})
        assert foreign_class.status_code == 403, foreign_class.text
        assert foreign_class.json()["error"]["code"] == "ROLE_REVOKED", foreign_class.text
        login(client, "unassigned")
        no_scope = client.get("/api/v1/evaluations/review-queue",
                              params={"class_id": str(CLASS_8A1)})
        assert no_scope.status_code == 403, no_scope.text
        login(client, "teacher-khtn")
        _revoke(dsn, CLASS_8A1, TEACHER)
        revoked = client.get("/api/v1/evaluations/review-queue",
                             params={"class_id": str(CLASS_8A1)})
        assert revoked.status_code == 403, revoked.text
        assert revoked.json()["error"]["code"] == "ROLE_REVOKED", revoked.text
        _restore(dsn, CLASS_8A1, TEACHER)
        control = client.get("/api/v1/evaluations/review-queue",
                             params={"class_id": str(CLASS_8A1)})
        assert control.status_code == 200, control.text
        assert control.json()["total"] == 2, control.text
        membership = _fetch(dsn, "SELECT revoked_at FROM memberships WHERE tenant_id=%s "
                                 "AND class_id=%s AND user_id=%s", (TENANT, CLASS_8A1, TEACHER))
        emit("api-trace", "foreign_read",
             [{"path": "/api/v1/evaluations/review-queue", "actor": "teacher-math", "class": "8a2",
               "status": 403},
              {"path": "/api/v1/evaluations/review-queue", "actor": "unassigned", "class": "8a1",
               "status": 403},
              {"path": "/api/v1/evaluations/review-queue", "actor": "teacher-khtn", "class": "8a1",
               "revoked": True, "status": 403},
              {"path": "/api/v1/evaluations/review-queue", "actor": "teacher-khtn", "class": "8a1",
               "control": True, "status": 200, "total": control.json()["total"]}])
        emit("db-readback", "foreign_read",
             {"control_total": control.json()["total"],
              "membership_restored": membership is not None and membership["revoked_at"] is None})


def _foreign_mutation():
    with pg() as (client, app, dsn):
        seed = _grade(client, app, "q17-fm", CLASS_8A1, STUDENT_A, 2)
        target = seed["evaluation_ids"][0]
        login(client, "teacher-math")
        foreign_class = client.post("/api/v1/evaluations/batch-approve",
                                    json={"class_id": str(CLASS_8A2), "evaluation_ids": [target]})
        assert foreign_class.status_code == 403, foreign_class.text
        login(client, "teacher-khtn")
        _revoke(dsn, CLASS_8A1, TEACHER)
        revoked_batch = client.post("/api/v1/evaluations/batch-approve",
                                    json={"class_id": str(CLASS_8A1), "evaluation_ids": [target]})
        assert revoked_batch.status_code == 403, revoked_batch.text
        revoked_single = client.post(
            f"/api/v1/evaluations/{target}/override",
            json={"override_total_score": 4.0, "reason": "Kiểm tra hàng rào quyền ghi",
                  "criteria_overrides": []},
            headers={"Idempotency-Key": "q17-fm-override"})
        assert revoked_single.status_code == 403, revoked_single.text
        assert revoked_single.json()["error"]["code"] == "ROLE_REVOKED", revoked_single.text
        _restore(dsn, CLASS_8A1, TEACHER)
        control = client.post("/api/v1/evaluations/batch-approve",
                              json={"class_id": str(CLASS_8A1), "evaluation_ids": [target]})
        assert control.status_code == 200, control.text
        assert control.json()["approved"] == 1, control.text
        state = _fetch(dsn, "SELECT state FROM student_evaluations WHERE tenant_id=%s AND id=%s",
                       (TENANT, UUID(target)))
        emit("api-trace", "foreign_mutation",
             [{"path": "/api/v1/evaluations/batch-approve", "actor": "teacher-math", "class": "8a2",
               "status": 403},
              {"path": "/api/v1/evaluations/batch-approve", "actor": "teacher-khtn", "revoked": True,
               "status": 403},
              {"path": "/api/v1/evaluations/{id}/override", "actor": "teacher-khtn", "revoked": True,
               "status": 403},
              {"path": "/api/v1/evaluations/batch-approve", "actor": "teacher-khtn", "control": True,
               "status": 200, "approved": control.json()["approved"]}])
        emit("db-readback", "foreign_mutation",
             {"approved": control.json()["approved"], "target_state": state["state"]})


def _foreign_download():
    with pg() as (client, app, dsn):
        seed = _grade(client, app, "q17-fd", CLASS_8A1, STUDENT_A, 1)
        approved = _approve(client, seed["evaluation_ids"][0], "q17-fd-approve")
        created = _create_bundle(client, _bundle_body(seed, seed["evaluation_ids"][0],
                                                      approved["evidence_revision"]), "q17-fd-bundle")
        result = run_feedback_once(app.state.db, app.state.settings, TENANT)
        assert result is not None and result["state"] == "READY", result
        control = client.get(f"/api/v1/feedback-exports/{created['id']}/download")
        assert control.status_code == 200, control.text
        login(client, STUDENT_B)
        foreign_student = client.get(f"/api/v1/feedback-exports/{created['id']}/download")
        assert foreign_student.status_code == 403, foreign_student.text
        login(client, "teacher-khtn")
        _revoke(dsn, CLASS_8A1, TEACHER)
        revoked = client.get(f"/api/v1/feedback-exports/{created['id']}/download")
        assert revoked.status_code == 403, revoked.text
        assert revoked.json()["error"]["code"] == "ROLE_REVOKED", revoked.text
        _restore(dsn, CLASS_8A1, TEACHER)
        emit("api-trace", "foreign_download",
             [{"path": "/api/v1/feedback-exports", "actor": "teacher-khtn", "status": 202},
              {"path": f"/api/v1/feedback-exports/{created['id']}/download", "actor": "teacher-khtn",
               "control": True, "status": 200, "bytes": len(control.content)},
              {"path": f"/api/v1/feedback-exports/{created['id']}/download", "actor": "student-stu-002",
               "foreign": True, "status": 403},
              {"path": f"/api/v1/feedback-exports/{created['id']}/download", "actor": "teacher-khtn",
               "revoked": True, "status": 403}])
        emit("db-readback", "foreign_download",
             {"bundle_state": result["state"], "control_bytes": len(control.content),
              "foreign_denied": foreign_student.status_code, "revoked_denied": revoked.status_code})
        _emit_worker("foreign_download", app, dsn, created["job_id"])


def _revoke_inflight():
    with pg() as (client, app, dsn):
        seed = _grade(client, app, "q17-ri", CLASS_8A1, STUDENT_A, 1)
        approved = _approve(client, seed["evaluation_ids"][0], "q17-ri-approve")
        body = _bundle_body(seed, seed["evaluation_ids"][0], approved["evidence_revision"])
        created = _create_bundle(client, body, "q17-ri-bundle")
        _revoke(dsn, CLASS_8A1, TEACHER)
        blocked = run_feedback_once(app.state.db, app.state.settings, TENANT)
        assert blocked is not None, blocked
        assert blocked["state"] == "BLOCKED" and blocked["error_code"] == "NOT_FOUND", blocked
        row = _fetch(dsn, "SELECT status,content IS NOT NULL AS has_content,content_sha256 "
                          "FROM feedback_bundles WHERE tenant_id=%s AND id=%s",
                     (TENANT, UUID(created["id"])))
        assert row["status"] != "READY" and row["has_content"] is False, row
        leaked = client.get(f"/api/v1/feedback-exports/{created['id']}/download")
        assert leaked.status_code == 403, leaked.text
        _restore(dsn, CLASS_8A1, TEACHER)
        control_created = _create_bundle(client, body, "q17-ri-control")
        control = run_feedback_once(app.state.db, app.state.settings, TENANT)
        assert control is not None and control["state"] == "READY", control
        control_download = client.get(f"/api/v1/feedback-exports/{control_created['id']}/download")
        assert control_download.status_code == 200, control_download.text
        emit("api-trace", "revoke_inflight",
             [{"path": "/api/v1/feedback-exports", "actor": "teacher-khtn", "status": 202},
              {"path": f"/api/v1/feedback-exports/{created['id']}/download", "revoked": True,
               "status": 403},
              {"path": "/api/v1/feedback-exports", "actor": "teacher-khtn", "control": True,
               "status": 202},
              {"path": f"/api/v1/feedback-exports/{control_created['id']}/download", "status": 200}])
        emit("db-readback", "revoke_inflight",
             {"blocked_state": blocked["state"], "blocked_code": blocked["error_code"],
              "published": row["has_content"], "bundle_status": row["status"],
              "control_state": control["state"]})
        _emit_worker("revoke_inflight", app, dsn, created["job_id"])


def _delayed_class_response():
    with pg() as (client, app, dsn):
        seed_a = _grade(client, app, "q17-dc-a", CLASS_8A1, STUDENT_A, 3)
        seed_b = _grade(client, app, "q17-dc-b", CLASS_8A2, STUDENT_8A2, 2)
        ids_a, ids_b = set(seed_a["evaluation_ids"]), set(seed_b["evaluation_ids"])
        with serve(app) as origin:
            browser = Browser(origin)
            try:
                browser.open("/teacher_review.html")
                browser.run(_login_teacher_js())
                browser.install_network()
                state = browser.run(_delayed_class_js(CLASS_8A1, CLASS_8A2, "2 kết quả"))
                assert set(state["before"]["cards"]) == ids_b, state
                assert "2 kết quả" in state["before"]["info"], state
                assert state["before"]["selected"] == str(CLASS_8A2), state
                assert set(state["after"]["cards"]) == ids_b, state
                assert not (set(state["after"]["cards"]) & ids_a), state
                assert state["after"] == state["before"], state
                emit_browser(browser, "delayed_class_response")
            finally:
                browser.close()
        emit("api-trace", "delayed_class_response",
             [{"path": "/api/v1/evaluations/review-queue", "class": "8a1", "held": True},
              {"path": "/api/v1/evaluations/review-queue", "class": "8a2", "status": 200, "total": 2},
              {"path": "/api/v1/evaluations/review-queue", "class": "8a1", "late": True,
               "applied": False}])
        emit("db-readback", "delayed_class_response",
             {"class_a_total": len(ids_a), "class_b_total": len(ids_b),
              "rendered_after": sorted(state["after"]["cards"]), "selected_after": state["after"]["selected"]})


def _cross_actor_draft():
    with pg() as (client, app, dsn):
        seed = _grade(client, app, "q17-cd", CLASS_8A1, STUDENT_A, 1)
        assignment_id, question_id = seed["assignment_id"], seed["question_ids"][0]
        with serve(app) as origin:
            browser = Browser(origin)
            try:
                browser.open("/student_exam.html")
                browser.install_network()
                browser.run(_student_login_js(STUDENT_A))
                browser.run(_select_assignment_js(assignment_id))
                browser.run(_type_draft_js(question_id, DRAFT_TEXT))
                saved = browser.run(_save_draft_js(question_id))
                assert "Đã lưu nháp" in saved["state"], saved
                browser.run(_logout_js())
                browser.run(_student_login_js(STUDENT_B))
                browser.run(_select_assignment_js(assignment_id))
                foreign_value = browser.eval(_text_value_js(question_id))
                assert foreign_value == "", foreign_value
                browser.run(_logout_js())
                browser.run(_student_login_js(STUDENT_A))
                browser.run(_select_assignment_js(assignment_id))
                restored = browser.eval(_text_value_js(question_id))
                assert restored == DRAFT_TEXT, restored
                emit_browser(browser, "cross_actor_draft")
            finally:
                browser.close()
        login(client, STUDENT_B)
        foreign_draft = client.get(f"/api/v1/assignments/{assignment_id}/draft",
                                   params={"question_id": question_id}).json()
        assert foreign_draft.get("draft_text", "") == "", foreign_draft
        login(client, STUDENT_A)
        own_draft = client.get(f"/api/v1/assignments/{assignment_id}/draft",
                               params={"question_id": question_id}).json()
        assert own_draft["draft_text"] == DRAFT_TEXT, own_draft
        emit("api-trace", "cross_actor_draft",
             [{"path": "/assignments/{id}/draft", "actor": "student-stu-001", "status": 200},
              {"path": "/assignments/{id}/draft", "actor": "student-stu-002", "status": 200,
               "draft": foreign_draft.get("draft_text", "")},
              {"path": "/assignments/{id}/draft", "actor": "student-stu-001", "restored": True,
               "status": 200}])
        emit("db-readback", "cross_actor_draft",
             {"foreign_len": len(foreign_draft.get("draft_text", "")),
              "own_len": len(own_draft["draft_text"]),
              "own_character_count": own_draft["character_count"]})


def _authorized_control():
    with pg() as (client, app, dsn):
        seed = _grade(client, app, "q17-ac", CLASS_8A1, STUDENT_A, 2)
        queue = client.get("/api/v1/evaluations/review-queue",
                           params={"class_id": str(CLASS_8A1)})
        assert queue.status_code == 200, queue.text
        assert queue.json()["total"] == 2, queue.text
        approved = _approve(client, seed["evaluation_ids"][0], "q17-ac-approve")
        created = _create_bundle(client, _bundle_body(seed, seed["evaluation_ids"][0],
                                                      approved["evidence_revision"]), "q17-ac-bundle")
        result = run_feedback_once(app.state.db, app.state.settings, TENANT)
        assert result is not None and result["state"] == "READY", result
        download = client.get(f"/api/v1/feedback-exports/{created['id']}/download")
        assert download.status_code == 200, download.text
        login(client, STUDENT_A)
        saved = client.post(f"/api/v1/assignments/{seed['assignment_id']}/draft",
                            json={"question_id": seed["question_ids"][0], "draft_text": DRAFT_TEXT})
        assert saved.status_code == 200, saved.text
        own = client.get(f"/api/v1/assignments/{seed['assignment_id']}/draft",
                         params={"question_id": seed["question_ids"][0]}).json()
        assert own["draft_text"] == DRAFT_TEXT, own
        login(client, "teacher-khtn")
        with serve(app) as origin:
            browser = Browser(origin)
            try:
                browser.open("/teacher_review.html")
                browser.install_network()
                browser.run(_login_teacher_js())
                state = browser.eval("""() => ({info: document.getElementById('review-page-info').textContent,
                  cards: [...document.querySelectorAll('#queue .card')].map((card) => card.dataset.evaluation)})""")
                assert "2 kết quả" in state["info"], state
                assert set(state["cards"]) == set(seed["evaluation_ids"]), state
                emit_browser(browser, "authorized_control")
            finally:
                browser.close()
        emit("api-trace", "authorized_control",
             [{"path": "/api/v1/evaluations/review-queue", "class": "8a1", "status": 200,
               "total": queue.json()["total"]},
              {"path": "/api/v1/evaluations/{id}/approve", "status": 200,
               "revision": approved["evidence_revision"]},
              {"path": "/api/v1/feedback-exports/{id}/download", "status": 200,
               "bytes": len(download.content)},
              {"path": "/assignments/{id}/draft", "actor": "student-stu-001", "status": 200}])
        emit("db-readback", "authorized_control",
             {"queue_total": queue.json()["total"], "bundle_state": result["state"],
              "download_bytes": len(download.content), "own_draft_len": len(own["draft_text"])})
        _emit_worker("authorized_control", app, dsn, created["job_id"])


CASES: dict[str, Callable[[], None]] = {
    "foreign_read": _foreign_read,
    "foreign_mutation": _foreign_mutation,
    "foreign_download": _foreign_download,
    "revoke_inflight": _revoke_inflight,
    "delayed_class_response": _delayed_class_response,
    "cross_actor_draft": _cross_actor_draft,
    "authorized_control": _authorized_control,
}
