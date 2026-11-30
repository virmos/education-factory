from __future__ import annotations

import contextlib
import json
import time
from collections.abc import Callable
from types import SimpleNamespace
from uuid import UUID

import psycopg
from psycopg.rows import dict_row

from scripts.rehearse_accessibility import Browser
from scripts.seed_mvc import fixture_id
from tests.integration._data_harness import artifact_dir, emit, emit_browser, login, pg, serve

FUNCTION = "test_variant_journey"

TENANT = fixture_id("school-demo")
CLASS_8A1 = fixture_id("class-8a1")
CLASS_8A2 = fixture_id("class-8a2")
OBJECTIVE = "KHTN8.CHEM.MASS_CONSERVATION"
STUDENT_A = fixture_id("stu-001")
STUDENT_FOREIGN = fixture_id("stu-043")
STANDARD_DEFAULT = {"hints": 1, "practice_items": 3, "time_allowance_minutes": 12, "reading": "SOURCE"}


def _served(app):
    settings = app.state.settings
    view = SimpleNamespace(
        database_url=settings.database_url.get_secret_value(),
        identity_database_url=settings.identity_database_url.get_secret_value(),
        public_origin=settings.public_origin,
    )
    return SimpleNamespace(state=SimpleNamespace(settings=view))


def _row(dsn, sql, params=()):
    with psycopg.connect(dsn, row_factory=dict_row) as connection:
        return connection.execute(sql, params).fetchone()


def _rows(dsn, sql, params=()):
    with psycopg.connect(dsn, row_factory=dict_row) as connection:
        return connection.execute(sql, params).fetchall()


def _trace(entries, response):
    entries.append({"method": response.request.method, "path": response.request.url.path,
                    "status": response.status_code})
    return response


def _network_trace(browser):
    entries = []
    for item in browser.network() or []:
        url = item.get("url", "")
        if "/api/v1/" in url:
            entries.append({"method": item.get("method"),
                            "path": "/api/v1/" + url.split("/api/v1/", 1)[1],
                            "status": item.get("status")})
    return entries


def _retry(call, *args, attempts=8, delay=4.0):
    last = None
    for _ in range(attempts):
        try:
            return call(*args)
        except RuntimeError as exc:
            message = str(exc)
            transient = ("npm error", "ENOTEMPTY", "MODULE_NOT_FOUND", "npx", "playwright-cli",
                         "not found", "node:internal/modules")
            if not any(token in message for token in transient):
                raise
            last = exc
            time.sleep(delay)
    raise last


def _grant_mastery(dsn, student_id, score=0.85, attempts=3, band="CORROBORATED"):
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
        connection.commit()


def _question_payload(index=0):
    criterion = {"id": "crit_main", "name": "Tiêu chí minh hoạ", "max_points": 10.0,
                 "description": "Mô tả đủ dài cho tiêu chí chấm điểm mở rộng",
                 "benchmark_exemplars": ["Khối lượng được bảo toàn"], "item_type": "SHORT_ANSWER"}
    return {"concept_id": OBJECTIVE, "title": f"Câu hỏi biến thể {index}",
            "prompt": f"Giải thích định luật bảo toàn khối lượng cho tình huống {index}.",
            "expected_outcome": "Nêu và vận dụng được định luật bảo toàn khối lượng.",
            "difficulty_level": "STANDARD", "rubric": {"criteria": [criterion], "misconceptions": []}}


def _create_question(entries, client, key, index=0):
    response = client.post("/api/v1/questions", json=_question_payload(index),
                           headers={"Idempotency-Key": key})
    _trace(entries, response)
    assert response.status_code == 201, response.text
    return response.json()


def _login_js(subject, ready_selector):
    return """async () => {
      await page.waitForFunction(() => document.querySelectorAll('#account option').length > 1);
      await page.evaluate((value) => { document.querySelector('#account').value = value; }, %s);
      await page.evaluate(() => document.getElementById('login-button').click());
      await page.waitForSelector('#workspace:not([hidden])');
      await page.waitForSelector(%s);
      return true;
    }""" % (json.dumps(subject), json.dumps(ready_selector))


def _teacher_studio(browser):
    _retry(browser.open, "/question_studio.html")
    _retry(browser.install_network)
    _retry(browser.run, _login_js("teacher-khtn", "#variant-card"))


def _student_exam(browser, subject="student-stu-001"):
    _retry(browser.open, "/student_exam.html")
    _retry(browser.install_network)
    _retry(browser.run, _login_js(subject, "#assignment"))


def _choose_variant_class(browser, class_id):
    return _retry(browser.run, """async () => {
      await page.waitForFunction(() => document.querySelectorAll('#variant-class option').length > 0);
      await page.evaluate((value) => {
        const select = document.getElementById('variant-class');
        select.value = value;
        if (select.value !== value) throw new Error('variant class option missing');
        select.dispatchEvent(new Event('change'));
      }, %s);
      await page.waitForTimeout(150);
      return true;
    }""" % json.dumps(str(class_id)))


def _click_preview(browser):
    return _retry(browser.run, """async () => {
      await page.evaluate(() => document.getElementById('variant-preview-button').click());
      await page.waitForFunction(() =>
        document.querySelectorAll('#variant-preview [data-variant-level]').length === 3);
      return await page.evaluate(() => {
        const boxes = [...document.querySelectorAll('#variant-preview [data-variant-level]')];
        return Object.fromEntries(boxes.map((box) => [box.dataset.variantLevel, {
          objective: box.dataset.objectiveText,
          scaffold: box.dataset.scaffoldText,
          hints: Number(box.dataset.hints),
          practice: Number(box.dataset.practiceItems),
          hintTexts: JSON.parse(box.dataset.hintTexts),
          practiceTexts: JSON.parse(box.dataset.practiceTexts),
          time: Number(box.dataset.timeAllowance),
          reading: box.dataset.reading,
        }]));
      });
    }""")


def _click_create(browser, level):
    return _retry(browser.run, """async () => {
      await page.evaluate((value) => { document.getElementById('variant-level').value = value; }, %s);
      await page.evaluate(() => document.getElementById('variant-create').click());
      await page.waitForFunction(() => !document.getElementById('variant-editor').hidden);
      await page.waitForFunction(() =>
        document.querySelectorAll('#variant-learners input[data-learner]').length > 0);
      return await page.evaluate(() => ({
        id: document.getElementById('variant-content').dataset.variantId,
        revision: Number(document.getElementById('variant-content').dataset.variantRevision),
        objective: document.getElementById('variant-content').dataset.objectiveText,
        scaffold: document.getElementById('variant-content').dataset.scaffoldText,
        hints: Number(document.getElementById('variant-content').dataset.hints),
        practice: Number(document.getElementById('variant-content').dataset.practiceItems),
        hintTexts: JSON.parse(document.getElementById('variant-content').dataset.hintTexts),
        practiceTexts: JSON.parse(document.getElementById('variant-content').dataset.practiceTexts),
        time: Number(document.getElementById('variant-content').dataset.timeAllowance),
        reading: document.getElementById('variant-content').dataset.reading,
        learners: [...document.querySelectorAll('#variant-learners input[data-learner]')]
          .map((box) => box.dataset.learner),
        learnerCount: document.querySelectorAll('#variant-learners input[data-learner]').length,
        resetVisible: !document.getElementById('variant-reset').hidden,
      }));
    }""" % json.dumps(level))


def _check_learners(browser, learner_ids):
    return _retry(browser.run, """async () => {
      await page.evaluate((learners) => {
        for (const learner of learners) {
          const box = document.querySelector(`#variant-learners input[data-learner="${learner}"]`);
          if (!box) throw new Error('learner checkbox missing: ' + learner);
          box.checked = true;
          box.dispatchEvent(new Event('change'));
        }
      }, %s);
      return await page.evaluate(() => ({
        checked: [...document.querySelectorAll('#variant-learners input[data-learner]')]
          .filter((box) => box.checked).length,
        selected: Number(document.getElementById('variant-selected').textContent),
      }));
    }""" % json.dumps([str(value) for value in learner_ids]))


def _click_assign(browser, learner_ids):
    return _retry(browser.run, """async () => {
      await page.evaluate((learners) => {
        for (const learner of learners) {
          const box = document.querySelector(`#variant-learners input[data-learner="${learner}"]`);
          if (!box) throw new Error('learner checkbox missing: ' + learner);
          box.checked = true;
          box.dispatchEvent(new Event('change'));
        }
      }, %s);
      await page.evaluate(() => document.getElementById('variant-assign').click());
      await page.waitForFunction(() => {
        const root = document.getElementById('variant-result');
        const notice = document.getElementById('variant-notice');
        return root.dataset.assignmentId !== undefined &&
          (root.dataset.assignmentId !== '' || notice.textContent.includes('Chưa thể giao'));
      });
      return await page.evaluate(() => ({
        assignmentId: document.getElementById('variant-result').dataset.assignmentId,
        assigned: Number(document.getElementById('variant-result').dataset.assigned),
        needCheck: Number(document.getElementById('variant-result').dataset.needCheck),
        selected: Number(document.getElementById('variant-selected').textContent),
      }));
    }""" % json.dumps([str(value) for value in learner_ids]))


def _apply_accommodations(browser, hints, practice, minutes, reading, started_revision):
    return _retry(browser.run, """async () => {
      await page.evaluate((values) => {
        document.getElementById('variant-hints').value = values.hints;
        document.getElementById('variant-practice').value = values.practice;
        document.getElementById('variant-time').value = values.minutes;
        document.getElementById('variant-reading').value = values.reading;
        document.getElementById('variant-apply').click();
      }, %s);
      await page.waitForFunction((revision) =>
        Number(document.getElementById('variant-content').dataset.variantRevision) > revision, %s);
      return await page.evaluate(() => ({
        revision: Number(document.getElementById('variant-content').dataset.variantRevision),
        hints: Number(document.getElementById('variant-content').dataset.hints),
        practice: Number(document.getElementById('variant-content').dataset.practiceItems),
        time: Number(document.getElementById('variant-content').dataset.timeAllowance),
        reading: document.getElementById('variant-content').dataset.reading,
      }));
    }""" % (json.dumps({"hints": hints, "practice": practice, "minutes": minutes, "reading": reading}),
            json.dumps(started_revision)))


def _click_reset_accommodation(browser, started_revision):
    return _retry(browser.run, """async () => {
      await page.evaluate(() => document.getElementById('variant-reset').click());
      await page.waitForFunction((revision) =>
        Number(document.getElementById('variant-content').dataset.variantRevision) > revision, %s);
      return await page.evaluate(() => ({
        revision: Number(document.getElementById('variant-content').dataset.variantRevision),
        hints: Number(document.getElementById('variant-content').dataset.hints),
        practice: Number(document.getElementById('variant-content').dataset.practiceItems),
        time: Number(document.getElementById('variant-content').dataset.timeAllowance),
        reading: document.getElementById('variant-content').dataset.reading,
        resetVisible: !document.getElementById('variant-reset').hidden,
        editorVisible: !document.getElementById('variant-editor').hidden,
      }));
    }""" % json.dumps(started_revision))


def _variant_reset_state(browser):
    return browser.eval("""() => ({
      editorHidden: document.getElementById('variant-editor').hidden,
      actionsHidden: document.getElementById('variant-actions').hidden,
      selected: document.getElementById('variant-selected').textContent,
      checked: [...document.querySelectorAll('#variant-learners input[data-learner]')]
        .filter((box) => box.checked).length,
      learnerCount: document.querySelectorAll('#variant-learners input[data-learner]').length,
      previewBoxes: document.querySelectorAll('#variant-preview [data-variant-level]').length,
      result: document.getElementById('variant-result').textContent,
    })""")


def _choose_student_assignment(browser, assignment_id):
    return _retry(browser.run, """async () => {
      await page.waitForFunction(() => document.querySelectorAll('#assignment option').length > 0);
      await page.waitForFunction(() => document.querySelectorAll('#questions [data-question]').length > 0);
      await page.evaluate((value) => {
        const select = document.getElementById('assignment');
        select.value = value;
        if (select.value !== value) throw new Error('assignment option missing');
        select.dispatchEvent(new Event('change'));
      }, %s);
      return true;
    }""" % json.dumps(str(assignment_id)))


def _student_variant_view(browser, assignment_id):
    return _retry(browser.run, """async () => {
      await page.waitForFunction((value) => {
        const panel = document.getElementById('variant-panel');
        return !panel.hidden && panel.dataset.assignmentId === value;
      }, %s);
      return await page.evaluate(() => ({
        assignmentId: document.getElementById('variant-panel').dataset.assignmentId,
        variantId: document.getElementById('variant-panel').dataset.variantId,
        revision: Number(document.getElementById('variant-panel').dataset.variantRevision),
        objective: document.getElementById('variant-panel').dataset.objectiveText,
        scaffold: document.getElementById('variant-panel').dataset.scaffoldText,
      }));
    }""" % json.dumps(str(assignment_id)))


def _preview_delivery():
    entries: list[dict] = []
    with pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        _create_question(entries, client, "q14-pd-q")
        _grant_mastery(dsn, STUDENT_A)
        with serve(_served(app)) as origin:
            teacher = Browser(origin, artifact_dir=artifact_dir())
            teacher_api = []
            try:
                _teacher_studio(teacher)
                _choose_variant_class(teacher, CLASS_8A1)
                preview = _click_preview(teacher)
                assert set(preview) == {"EASY", "STANDARD", "STRETCH"}, preview
                created = _click_create(teacher, "EASY")
                assert created["scaffold"] == preview["EASY"]["scaffold"], (created, preview["EASY"])
                assert created["objective"] == preview["EASY"]["objective"], (created, preview["EASY"])
                assert created["hintTexts"] == preview["EASY"]["hintTexts"], (created, preview["EASY"])
                assert created["practiceTexts"] == preview["EASY"]["practiceTexts"], (created, preview["EASY"])
                assert created["learnerCount"] == 42, created
                assert created["resetVisible"] is True, created
                assigned = _click_assign(teacher, [STUDENT_A])
                assert assigned["assigned"] == 1, assigned
                assert assigned["assignmentId"], assigned
                teacher_api = _network_trace(teacher)
                _retry(emit_browser, teacher, "preview_delivery_teacher")
            finally:
                with contextlib.suppress(Exception):
                    _retry(teacher.close, attempts=3)
            student = Browser(origin, artifact_dir=artifact_dir())
            student_api = []
            try:
                _student_exam(student, "student-stu-001")
                _choose_student_assignment(student, assigned["assignmentId"])
                delivered = _student_variant_view(student, assigned["assignmentId"])
                assert delivered["scaffold"] == preview["EASY"]["scaffold"], (delivered, preview["EASY"])
                assert delivered["objective"] == preview["EASY"]["objective"], (delivered, preview["EASY"])
                assert delivered["variantId"] == created["id"], (delivered, created)
                student_api = _network_trace(student)
                _retry(emit_browser, student, "preview_delivery_student")
            finally:
                with contextlib.suppress(Exception):
                    _retry(student.close, attempts=3)
        stored = _row(dsn, "SELECT v.level,v.status,a.learner_id,a.assignment_id "
                           "FROM assessment_variants v JOIN assessment_variant_assignments a "
                           "ON a.tenant_id=v.tenant_id AND a.variant_id=v.id "
                           "WHERE v.tenant_id=%s AND v.id=%s", (TENANT, UUID(created["id"])))
        assert stored is not None and stored["status"] == "PUBLISHED", stored
        assert str(stored["learner_id"]) == str(STUDENT_A), stored
        emit("api-trace", "preview_delivery", entries + teacher_api + student_api)
        emit("db-readback", "preview_delivery",
             {"variant_id": created["id"], "level": stored["level"], "status": stored["status"],
              "assignment_id": str(stored["assignment_id"]), "learner_id": str(stored["learner_id"]),
              "preview_scaffold": preview["EASY"]["scaffold"], "delivered_scaffold": delivered["scaffold"],
              "match": preview["EASY"]["scaffold"] == delivered["scaffold"]})


def _membership():
    entries: list[dict] = []
    with pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        _create_question(entries, client, "q14-mem-q")
        _grant_mastery(dsn, STUDENT_A)
        with serve(_served(app)) as origin:
            teacher = Browser(origin, artifact_dir=artifact_dir())
            teacher_api = []
            try:
                _teacher_studio(teacher)
                _choose_variant_class(teacher, CLASS_8A1)
                _click_preview(teacher)
                created = _click_create(teacher, "EASY")
                labels = teacher.eval(
                    "() => [...document.querySelectorAll('#variant-learners label')].map((node) => node.textContent)")
                assert created["learnerCount"] == 42, created
                assert all("8A2-" not in text for text in labels), labels
                assert any("8A1-001" in text for text in labels), labels
                teacher_api = _network_trace(teacher)
                _retry(emit_browser, teacher, "membership_teacher")
            finally:
                with contextlib.suppress(Exception):
                    _retry(teacher.close, attempts=3)
        foreign = _trace(entries, client.post(
            f"/api/v1/assessment-variants/{created['id']}/assign",
            json={"expected_revision": 1, "learner_ids": [str(STUDENT_FOREIGN)]},
            headers={"Idempotency-Key": "q14-mem-foreign"}))
        assert foreign.status_code == 403, foreign.text
        assert foreign.json()["error"]["code"] == "FORBIDDEN", foreign.text
        assert _row(dsn, "SELECT count(*) AS n FROM assessment_variant_assignments "
                         "WHERE tenant_id=%s AND variant_id=%s", (TENANT, UUID(created["id"])))["n"] == 0
        allowed = _trace(entries, client.post(
            f"/api/v1/assessment-variants/{created['id']}/assign",
            json={"expected_revision": 1, "learner_ids": [str(STUDENT_A)]},
            headers={"Idempotency-Key": "q14-mem-member"}))
        assert allowed.status_code == 201, allowed.text
        assignment_id = allowed.json()["assignment_id"]
        assert assignment_id and len(allowed.json()["assigned"]) == 1, allowed.text
        login(client, "student-stu-001")
        own = _trace(entries, client.get(f"/api/v1/assessment-variants/assigned/{assignment_id}"))
        assert own.status_code == 200, own.text
        assert own.json()["content"]["objective_id"] == OBJECTIVE, own.text
        login(client, "student-stu-043")
        foreign_view = _trace(entries, client.get(f"/api/v1/assessment-variants/assigned/{assignment_id}"))
        assert foreign_view.status_code == 403, foreign_view.text
        assert _row(dsn, "SELECT count(*) AS n FROM assessment_variant_assignments "
                         "WHERE tenant_id=%s AND learner_id=%s", (TENANT, STUDENT_FOREIGN))["n"] == 0
        emit("api-trace", "membership", entries + teacher_api)
        emit("db-readback", "membership",
             {"variant_id": created["id"], "foreign_status": foreign.status_code,
              "member_status": allowed.status_code, "own_view": own.status_code,
              "foreign_view": foreign_view.status_code, "assignment_id": assignment_id,
              "class_learner_count": created["learnerCount"]})


def _reset_accommodation():
    entries: list[dict] = []
    with pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        _create_question(entries, client, "q14-reset-q")
        _grant_mastery(dsn, STUDENT_A)
        with serve(_served(app)) as origin:
            teacher = Browser(origin, artifact_dir=artifact_dir())
            teacher_api = []
            try:
                _teacher_studio(teacher)
                _choose_variant_class(teacher, CLASS_8A1)
                _click_preview(teacher)
                created = _click_create(teacher, "STANDARD")
                assert created["resetVisible"] is True, created
                assert created["hints"] == STANDARD_DEFAULT["hints"], created
                changed = _apply_accommodations(teacher, 2, 5, 30, "SIMPLIFIED", created["revision"])
                assert (changed["hints"], changed["practice"], changed["time"],
                        changed["reading"]) == (2, 5, 30, "SIMPLIFIED"), changed
                reset = _click_reset_accommodation(teacher, changed["revision"])
                assert reset["revision"] == changed["revision"] + 1, reset
                assert (reset["hints"], reset["practice"], reset["time"], reset["reading"]) == (
                    STANDARD_DEFAULT["hints"], STANDARD_DEFAULT["practice_items"],
                    STANDARD_DEFAULT["time_allowance_minutes"], STANDARD_DEFAULT["reading"]), reset
                assert reset["resetVisible"] is True and reset["editorVisible"] is True, reset
                assigned = _click_assign(teacher, [STUDENT_A])
                assert assigned["assigned"] == 1, assigned
                teacher_api = _network_trace(teacher)
                _retry(emit_browser, teacher, "reset_accommodation_teacher")
            finally:
                with contextlib.suppress(Exception):
                    _retry(teacher.close, attempts=3)
        login(client, "student-stu-001")
        view = _trace(entries, client.get(
            f"/api/v1/assessment-variants/assigned/{assigned['assignmentId']}"))
        assert view.status_code == 200, view.text
        content = view.json()["content"]
        assert content["hints"] == STANDARD_DEFAULT["hints"], content
        assert content["practice_items"] == STANDARD_DEFAULT["practice_items"], content
        assert content["time_allowance_minutes"] == STANDARD_DEFAULT["time_allowance_minutes"], content
        assert content["reading"] == STANDARD_DEFAULT["reading"], content
        stored = _row(dsn, "SELECT v.revision,v.status,v.content FROM assessment_variants v "
                           "WHERE v.tenant_id=%s AND v.id=%s", (TENANT, UUID(created["id"])))
        assert stored["revision"] == reset["revision"], stored
        assert stored["content"]["reading"] == "SOURCE", stored["content"]
        assert stored["content"]["hints"] == STANDARD_DEFAULT["hints"], stored["content"]
        emit("api-trace", "reset_accommodation", entries + teacher_api)
        emit("db-readback", "reset_accommodation",
             {"variant_id": created["id"], "final_revision": stored["revision"],
              "reset_visible_before_assign": created["resetVisible"],
              "changed": {"hints": changed["hints"], "practice": changed["practice"],
                          "time": changed["time"], "reading": changed["reading"]},
              "reset": {"hints": reset["hints"], "practice": reset["practice"],
                        "time": reset["time"], "reading": reset["reading"]},
              "delivered": {"hints": content["hints"], "practice": content["practice_items"],
                            "time": content["time_allowance_minutes"], "reading": content["reading"]}})


def _class_switch():
    entries: list[dict] = []
    with pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        _create_question(entries, client, "q14-cs-q")
        _grant_mastery(dsn, STUDENT_A)
        _grant_mastery(dsn, STUDENT_FOREIGN, score=0.9)
        with serve(_served(app)) as origin:
            teacher = Browser(origin, artifact_dir=artifact_dir())
            teacher_api = []
            try:
                _teacher_studio(teacher)
                _choose_variant_class(teacher, CLASS_8A1)
                _click_preview(teacher)
                first = _click_create(teacher, "EASY")
                selected = _check_learners(teacher, [STUDENT_A])
                assert selected["checked"] == 1 and selected["selected"] == 1, selected
                _choose_variant_class(teacher, CLASS_8A2)
                state = _variant_reset_state(teacher)
                assert state["editorHidden"] is True and state["actionsHidden"] is True, state
                assert state["selected"] == "0" and state["checked"] == 0, state
                assert state["learnerCount"] == 0 and state["previewBoxes"] == 0, state
                assert state["result"] == "", state
                _click_preview(teacher)
                second = _click_create(teacher, "EASY")
                assert second["id"] != first["id"], (second, first)
                assert all(str(STUDENT_A) not in learner for learner in second["learners"]), second
                assigned = _click_assign(teacher, [STUDENT_FOREIGN])
                assert assigned["assigned"] == 1, assigned
                teacher_api = _network_trace(teacher)
                _retry(emit_browser, teacher, "class_switch_teacher")
            finally:
                with contextlib.suppress(Exception):
                    _retry(teacher.close, attempts=3)
        wrong = _trace(entries, client.post(
            f"/api/v1/assessment-variants/{second['id']}/assign",
            json={"expected_revision": 1, "learner_ids": [str(STUDENT_A)]},
            headers={"Idempotency-Key": "q14-cs-wrong"}))
        assert wrong.status_code == 403, wrong.text
        assert wrong.json()["error"]["code"] == "FORBIDDEN", wrong.text
        login(client, "student-stu-043")
        own = _trace(entries, client.get(f"/api/v1/assessment-variants/assigned/{assigned['assignmentId']}"))
        assert own.status_code == 200, own.text
        login(client, "student-stu-001")
        cross = _trace(entries, client.get(f"/api/v1/assessment-variants/assigned/{assigned['assignmentId']}"))
        assert cross.status_code == 403, cross.text
        assert _row(dsn, "SELECT count(*) AS n FROM assessment_variant_assignments "
                         "WHERE tenant_id=%s AND variant_id=%s", (TENANT, UUID(first["id"])))["n"] == 0
        stored = _row(dsn, "SELECT a.class_id FROM assignments a WHERE a.tenant_id=%s AND a.id=%s",
                      (TENANT, UUID(assigned["assignmentId"])))
        assert str(stored["class_id"]) == str(CLASS_8A2), stored
        emit("api-trace", "class_switch", entries + teacher_api)
        emit("db-readback", "class_switch",
             {"first_variant": first["id"], "second_variant": second["id"],
              "reset_after_switch": {"editor_hidden": state["editorHidden"],
                                     "actions_hidden": state["actionsHidden"],
                                     "selected": state["selected"], "checked": state["checked"],
                                     "learner_count": state["learnerCount"],
                                     "preview_boxes": state["previewBoxes"]},
              "wrong_class_status": wrong.status_code, "cross_student_status": cross.status_code,
              "assignment_id": assigned["assignmentId"], "assignment_class": str(stored["class_id"]),
              "first_variant_assignments": 0})


def _own_student_control():
    entries: list[dict] = []
    with pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        question = _create_question(entries, client, "q14-own-q")
        _grant_mastery(dsn, STUDENT_A)
        control = _trace(entries, client.post(
            "/api/v1/assessment/assignments",
            json={"class_id": str(CLASS_8A1), "title": "Bài tập chuẩn đối chứng",
                  "question_ids": [question["id"]], "allow_late_submissions": False},
            headers={"Idempotency-Key": "q14-own-control"}))
        assert control.status_code == 201, control.text
        control_id = control.json()["id"]
        with serve(_served(app)) as origin:
            teacher = Browser(origin, artifact_dir=artifact_dir())
            try:
                _teacher_studio(teacher)
                _choose_variant_class(teacher, CLASS_8A1)
                _click_preview(teacher)
                created = _click_create(teacher, "STANDARD")
                assigned = _click_assign(teacher, [STUDENT_A])
                assert assigned["assigned"] == 1, assigned
            finally:
                with contextlib.suppress(Exception):
                    _retry(teacher.close, attempts=3)
            student = Browser(origin, artifact_dir=artifact_dir())
            student_api = []
            try:
                _student_exam(student, "student-stu-001")
                _choose_student_assignment(student, assigned["assignmentId"])
                variant_view = _student_variant_view(student, assigned["assignmentId"])
                assert variant_view["scaffold"] == created["scaffold"], (variant_view, created)
                _choose_student_assignment(student, control_id)
                control_state = _retry(student.run, """async () => {
                  await page.waitForFunction((value) => {
                    const panel = document.getElementById('variant-panel');
                    return document.getElementById('assignment').value === value && panel.hidden;
                  }, %s);
                  await page.waitForFunction(() =>
                    document.querySelectorAll('#questions [data-question]').length === 1);
                  return await page.evaluate(() => ({
                    panelHidden: document.getElementById('variant-panel').hidden,
                    questions: document.querySelectorAll('#questions [data-question]').length,
                    prompt: document.querySelector('#questions [data-question] p').textContent,
                  }));
                }""" % json.dumps(str(control_id)))
                assert control_state["panelHidden"] is True, control_state
                assert control_state["questions"] == 1, control_state
                assert "bảo toàn khối lượng" in control_state["prompt"], control_state
                student_api = _network_trace(student)
                _retry(emit_browser, student, "own_student_control_student")
            finally:
                with contextlib.suppress(Exception):
                    _retry(student.close, attempts=3)
        emit("api-trace", "own_student_control", entries + student_api)
        emit("db-readback", "own_student_control",
             {"variant_id": created["id"], "variant_assignment": assigned["assignmentId"],
              "control_assignment": control_id, "variant_scaffold": variant_view["scaffold"],
              "control_questions": control_state["questions"],
              "panel_hidden_on_control": control_state["panelHidden"]})


CASES: dict[str, Callable[[], None]] = {
    "preview_delivery": _preview_delivery,
    "membership": _membership,
    "reset_accommodation": _reset_accommodation,
    "class_switch": _class_switch,
    "own_student_control": _own_student_control,
}
