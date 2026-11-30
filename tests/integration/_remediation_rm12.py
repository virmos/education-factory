from __future__ import annotations

import contextlib
import json
from collections.abc import Callable
from uuid import UUID

import psycopg
from fastapi.testclient import TestClient

from khtn.config import Settings
from khtn.main import create_app
from scripts.rehearse_accessibility import (
    Browser,
    WORKSPACE_READY_JS,
    clear_rigid_mutant,
    inject_rigid_mutant,
)
from scripts.rehearse_handoff_isolated import _config, _dsn, isolated_runtime
from tests.integration._assessment import (
    CLASS_8A1,
    TENANT,
    create_assignment,
    create_question,
    score_now,
    submit,
)
from tests.integration.conftest import login

REQUIRED = ["class-select", "search", "previous", "next"]
SERVED_PAGES = [
    ("/question_studio.html", "teacher-khtn", "#concept"),
    ("/teacher_review.html", "teacher-khtn", "#class-select"),
    ("/instructional_planner.html", "teacher-khtn", "#class-select"),
    ("/student_exam.html", "student-stu-001", "#assignment"),
]
ZOOM_PAGES = SERVED_PAGES[:2]
PENDING_STATES = {"MODEL_DRAFT", "PENDING_REVIEW", "FLAGGED"}
ANSWER = "Khối lượng các chất phản ứng bằng khối lượng sản phẩm trong bình kín."
DRAFT_A = "Bản nháp riêng của học sinh A trong trình soạn bài làm."
SUCCESS_WORDS = ("thành công", "đã lưu", "Đã nộp")


@contextlib.contextmanager
def _runtime():
    with isolated_runtime(_config(), import_results=False) as runtime:
        yield runtime


@contextlib.contextmanager
def _api(database):
    config = _config()
    settings = Settings(mode="synthetic", database_url=_dsn(config, database, "khtn_runtime"),
                        identity_database_url=_dsn(config, database, "khtn_identity"),
                        public_origin="http://127.0.0.1:8872")
    app = create_app(settings)
    with TestClient(app, base_url=settings.public_origin, raise_server_exceptions=False) as client:
        yield client, app


def _js(template, **values):
    text = template
    for key, value in values.items():
        text = text.replace("__" + key.upper() + "__", json.dumps(str(value)))
    return text


def _required_ok(geometry, ids):
    if geometry["overflow"]:
        return False
    for key in ids:
        item = geometry["controls"].get(key)
        if not item or not item["visible"] or item["width"] <= 0 or item["height"] <= 0:
            return False
        if item["left"] < 0 or item["right"] > geometry["scrollWidth"]:
            return False
    return True


def _assessment_login(browser, subject, selector):
    browser.run("""async () => {
      await page.waitForFunction(() => document.querySelectorAll('#account option').length > 1);
      await page.evaluate((value) => { document.querySelector('#account').value = value; }, %s);
      await page.evaluate(() => document.getElementById('login-button').click());
      await page.waitForSelector('#workspace:not([hidden])');
      await page.waitForSelector(%s);
      return true;
    }""" % (json.dumps(subject), json.dumps(selector)))


def _page_geometry(browser, selector):
    return browser.eval("""(() => {
      const node = document.querySelector(%s);
      const rect = node ? node.getBoundingClientRect() : null;
      return {overflow: document.documentElement.scrollWidth > document.documentElement.clientWidth,
        scrollWidth: document.documentElement.scrollWidth, clientWidth: document.documentElement.clientWidth,
        control: node ? {visible: !node.hidden && rect.width > 0 && rect.height > 0,
          width: rect.width, height: rect.height} : null};
    })()""" % json.dumps(selector))


def _slug(path):
    return path.strip("/").replace(".html", "").replace("/", "_")


def _assert_served_pages(origin, pages):
    facts = {}
    for path, subject, selector in pages:
        with Browser(origin) as browser:
            browser.open(path)
            _assessment_login(browser, subject, selector)
            measured = _page_geometry(browser, selector)
            facts[path] = measured
            assert not measured["overflow"], (path, measured)
            assert measured["control"] and measured["control"]["visible"], (path, measured)
            browser.screenshot(f"rm12_served_{_slug(path)}")
    return facts


def _assert_zoom_pages(origin, pages):
    facts = {}
    for path, subject, selector in pages:
        with Browser(origin) as browser:
            browser.open(path)
            _assessment_login(browser, subject, selector)
            measured = browser.set_zoom(2)
            generic = _page_geometry(browser, selector)
            facts[path] = {"scale": measured["visualViewportScale"], "page": generic}
            assert measured["visualViewportScale"] == 2, (path, measured)
            assert not generic["overflow"], (path, generic)
            assert generic["control"] and generic["control"]["visible"], (path, generic)
            browser.screenshot(f"rm12_zoom_{_slug(path)}")
            browser.reset_zoom()
    return facts


def _assert_screenshot(browser, name):
    shot = browser.screenshot(name)
    assert shot is not None and shot.exists() and shot.stat().st_size > 1000, shot
    browser.emit("screenshot-manifest", name, {"path": str(shot), "bytes": shot.stat().st_size})


def _mobile():
    with _runtime() as (origin, _database):
        with Browser(origin) as browser:
            browser.login_workspace()
            browser.resize(390, 844)
            browser.run(WORKSPACE_READY_JS)
            control = browser.geometry(REQUIRED)
            assert control["scrollWidth"] <= control["clientWidth"], control
            assert _required_ok(control, REQUIRED), control
            assert control["controls"]["class-select"]["label"] == "Lớp được phân công", control
            assert control["controls"]["search"]["label"] == "Tìm học sinh theo tên hoặc mã", control
            mutant = inject_rigid_mutant(browser)
            assert mutant["detected"] is True, mutant
            assert mutant["overflow"] is True, mutant
            clear_rigid_mutant(browser)
            restored = browser.geometry(REQUIRED)
            assert _required_ok(restored, REQUIRED), restored
            _assert_screenshot(browser, "rm12_mobile")
            pages = _assert_served_pages(origin, SERVED_PAGES)
            browser.emit("browser-trace", "rm12_mobile",
                         {"control": control, "mutant": mutant, "restored": restored, "served_pages": pages})
            browser.emit("network-log", "rm12_mobile", browser.network())


def _zoom():
    with _runtime() as (origin, _database):
        with Browser(origin) as browser:
            browser.login_workspace()
            browser.resize(1280, 900)
            browser.run(WORKSPACE_READY_JS)
            baseline = browser.geometry(REQUIRED)
            assert baseline["visualViewportScale"] == 1 and _required_ok(baseline, REQUIRED), baseline
            zoomed = browser.set_zoom(2)
            assert zoomed["visualViewportScale"] == 2, zoomed
            assert abs(zoomed["visualViewportWidth"] - zoomed["clientWidth"] / 2) <= 2, zoomed
            assert not zoomed["overflow"], zoomed
            for key in REQUIRED:
                item = zoomed["controls"][key]
                assert item and item["visible"] and item["width"] > 0 and item["height"] > 0, (key, zoomed)
                assert item["left"] >= 0 and item["right"] <= zoomed["scrollWidth"], (key, item)
            live = browser.eval("() => { const node = document.getElementById('status'); "
                                "return {present: !!node, role: node && node.getAttribute('role'), "
                                "live: node && node.getAttribute('aria-live')}; }")
            assert live == {"present": True, "role": "status", "live": "polite"}, live
            _assert_screenshot(browser, "rm12_zoom")
            browser.reset_zoom()
            zoom_pages = _assert_zoom_pages(origin, ZOOM_PAGES)
            browser.emit("browser-trace", "rm12_zoom",
                         {"baseline": baseline, "zoomed": zoomed, "live_region": live, "zoom_pages": zoom_pages})
            browser.emit("network-log", "rm12_zoom", browser.network())


def _keyboard():
    with _runtime() as (origin, _database):
        with Browser(origin) as browser:
            browser.login_workspace()
            browser.resize(1280, 900)
            browser.run(WORKSPACE_READY_JS)
            enabled = browser.eval("() => ['class-select','search','previous','next']"
                                   ".filter(id => { const node = document.getElementById(id); return node && !node.disabled; })")
            seen = browser.run("""async () => {
              await page.evaluate(() => document.getElementById('class-select').focus());
              const visited = ['class-select'];
              for (let index = 0; index < 120; index++) {
                await page.keyboard.press('Tab');
                const id = await page.evaluate(() => document.activeElement.id || '');
                if (id) visited.push(id);
                if (%s.every(key => visited.includes(key))) break;
              }
              return visited;
            }""" % json.dumps(enabled))
            assert enabled, enabled
            for key in enabled:
                assert key in seen, (key, enabled, seen)
            labels = browser.eval("() => ({cls: document.getElementById('class-select').labels[0].textContent.trim(), "
                                  "search: document.getElementById('search').labels[0].textContent.trim()})")
            assert labels["cls"] == "Lớp được phân công" and labels["search"] == "Tìm học sinh theo tên hoặc mã", labels
            task = browser.run("""async () => {
              await page.evaluate(() => document.querySelector('button[data-student]').focus());
              const trigger = await page.evaluate(() => document.activeElement.getAttribute('aria-label'));
              await page.keyboard.press('Enter');
              await page.waitForTimeout(250);
              const open = await page.evaluate(() => ({open: document.getElementById('student-dialog').open,
                inside: !!document.activeElement.closest('dialog')}));
              await page.keyboard.press('Escape');
              await page.waitForTimeout(120);
              const closed = await page.evaluate(() => ({open: document.getElementById('student-dialog').open}));
              return {trigger, open, closed};
            }""")
            assert task["trigger"].startswith("Mở hồ sơ"), task
            assert task["open"]["open"] and task["open"]["inside"], task
            assert not task["closed"]["open"], task
            browser.eval("() => { document.getElementById('search').disabled = true; return true; }")
            missing = browser.run("""async () => {
              await page.evaluate(() => document.getElementById('class-select').focus());
              const visited = [];
              for (let index = 0; index < 40; index++) {
                await page.keyboard.press('Tab');
                const id = await page.evaluate(() => document.activeElement.id || '');
                if (id) visited.push(id);
              }
              return visited;
            }""")
            assert "search" not in missing, missing
            browser.eval("() => { document.getElementById('search').disabled = false; return true; }")
            restored = browser.run("""async () => {
              await page.evaluate(() => document.getElementById('class-select').focus());
              const visited = [];
              for (let index = 0; index < 40; index++) {
                await page.keyboard.press('Tab');
                const id = await page.evaluate(() => document.activeElement.id || '');
                if (id) visited.push(id);
                if (visited.includes('search')) break;
              }
              return visited;
            }""")
            assert "search" in restored, restored
            browser.resize(390, 844)
            _assert_screenshot(browser, "rm12_keyboard")
            browser.emit("browser-trace", "rm12_keyboard",
                         {"tab_sequence": seen, "labels": labels, "task": task, "mutant_missing": missing})
            browser.emit("network-log", "rm12_keyboard", browser.network())
            browser.emit("console-log", "rm12_keyboard", browser.console_errors())


def _focus():
    with _runtime() as (origin, _database):
        with Browser(origin) as browser:
            browser.login_workspace()
            browser.resize(1280, 900)
            browser.run(WORKSPACE_READY_JS)
            opened = browser.run("""async () => {
              await page.evaluate(() => document.querySelector('button[data-student]').focus());
              const trigger = await page.evaluate(() => document.activeElement.getAttribute('aria-label'));
              await page.keyboard.press('Enter');
              await page.waitForTimeout(250);
              const snap = () => page.evaluate(() => ({id: document.activeElement.id,
                label: document.activeElement.getAttribute('aria-label'),
                inside: !!document.activeElement.closest('dialog'),
                open: document.getElementById('student-dialog').open}));
              const initial = await snap();
              const forward = [];
              for (let index = 0; index < 6; index++) { await page.keyboard.press('Tab'); forward.push(await snap()); }
              const backward = [];
              for (let index = 0; index < 6; index++) { await page.keyboard.press('Shift+Tab'); backward.push(await snap()); }
              await page.keyboard.press('Escape');
              await page.waitForTimeout(150);
              const closed = await snap();
              return {trigger, initial, forward, backward, closed};
            }""")
            assert opened["trigger"].startswith("Mở hồ sơ"), opened
            assert opened["initial"]["id"] == "close-dialog" and opened["initial"]["inside"], opened
            assert all(item["inside"] and item["open"] for item in opened["forward"]), opened
            assert all(item["inside"] and item["open"] for item in opened["backward"]), opened
            assert not opened["closed"]["open"] and not opened["closed"]["inside"], opened
            assert opened["closed"]["label"] == opened["trigger"], opened
            mutation = browser.run("""async () => {
              await page.evaluate(() => document.querySelector('button[data-student]').focus());
              await page.keyboard.press('Enter');
              await page.waitForTimeout(250);
              await page.evaluate(() => { const node = document.getElementById('close-dialog');
                node.replaceWith(node.cloneNode(true)); });
              await page.evaluate(() => document.getElementById('close-dialog').focus());
              await page.keyboard.press('Enter');
              await page.waitForTimeout(150);
              const open = await page.evaluate(() => document.getElementById('student-dialog').open);
              if (open) { await page.evaluate(() => document.getElementById('student-dialog').close());
                await page.waitForTimeout(150); }
              return {open};
            }""")
            assert mutation["open"] is True, mutation
            browser.reload()
            browser.run(WORKSPACE_READY_JS)
            control = browser.run("""async () => {
              await page.evaluate(() => document.querySelector('button[data-student]').focus());
              await page.keyboard.press('Enter');
              await page.waitForTimeout(250);
              await page.evaluate(() => document.getElementById('close-dialog').focus());
              await page.keyboard.press('Enter');
              await page.waitForTimeout(150);
              return await page.evaluate(() => ({open: document.getElementById('student-dialog').open,
                label: document.activeElement.getAttribute('aria-label')}));
            }""")
            assert control["open"] is False and control["label"].startswith("Mở hồ sơ"), control
            _assert_screenshot(browser, "rm12_focus")
            browser.emit("browser-trace", "rm12_focus",
                         {"opened": opened, "disconnected_handler": mutation, "close_control": control})
            browser.emit("network-log", "rm12_focus", browser.network())


def _negative_css():
    with _runtime() as (origin, _database):
        with Browser(origin) as browser:
            browser.login_workspace()
            browser.resize(390, 844)
            browser.run(WORKSPACE_READY_JS)
            rigid = inject_rigid_mutant(browser)
            assert rigid["detected"] is True, rigid
            clear_rigid_mutant(browser)
            control = browser.geometry(REQUIRED)
            assert _required_ok(control, REQUIRED), control
            browser.eval("() => { document.getElementById('search').setAttribute('tabindex', '-1'); return true; }")
            removed = browser.run("""async () => {
              await page.evaluate(() => document.getElementById('class-select').focus());
              const visited = [];
              for (let index = 0; index < 40; index++) {
                await page.keyboard.press('Tab');
                const id = await page.evaluate(() => document.activeElement.id || '');
                if (id) visited.push(id);
              }
              return visited;
            }""")
            assert "search" not in removed, removed
            browser.eval("() => { document.getElementById('search').removeAttribute('tabindex'); return true; }")
            browser.eval("() => { const node = document.getElementById('close-dialog'); "
                         "node.replaceWith(node.cloneNode(true)); return true; }")
            disconnected = browser.run("""async () => {
              await page.evaluate(() => document.querySelector('button[data-student]').focus());
              await page.keyboard.press('Enter');
              await page.waitForTimeout(250);
              await page.evaluate(() => document.getElementById('close-dialog').focus());
              await page.keyboard.press('Enter');
              await page.waitForTimeout(150);
              const open = await page.evaluate(() => document.getElementById('student-dialog').open);
              if (open) { await page.evaluate(() => document.getElementById('student-dialog').close());
                await page.waitForTimeout(150); }
              return {open};
            }""")
            assert disconnected["open"] is True, disconnected
            browser.reload()
            browser.run(WORKSPACE_READY_JS)
            browser.resize(390, 844)
            restored = browser.geometry(REQUIRED)
            assert _required_ok(restored, REQUIRED), restored
            _assert_screenshot(browser, "rm12_negative_css")
            browser.emit("browser-trace", "rm12_negative_css",
                         {"rigid": rigid, "removed_tab_target": removed, "disconnected": disconnected,
                          "control": restored})
            browser.emit("network-log", "rm12_negative_css", browser.network())


def _context_states():
    with _runtime() as (origin, database):
        with Browser(origin) as browser:
            browser.login_workspace()
            browser.resize(1280, 900)
            browser.run(WORKSPACE_READY_JS)
            browser.install_network()
            switch = browser.run("""async () => {
              const ids = await page.evaluate(() => [...document.querySelectorAll('#class-select option')].map(option => option.value));
              const a = ids[0], b = ids[1];
              await page.evaluate((value) => { const node = document.getElementById('class-select');
                node.value = value; node.dispatchEvent(new Event('change')); }, b);
              await page.waitForTimeout(400);
              const bFirst = await page.evaluate(() => document.querySelector('#roster tr td')?.textContent || null);
              await page.route('**/api/v1/classes/*/students*', async route => {
                if (route.request().url().includes(a)) { await page.waitForTimeout(700); }
                await route.continue();
              });
              await page.evaluate((value) => { const node = document.getElementById('class-select');
                node.value = value; node.dispatchEvent(new Event('change')); }, a);
              await page.waitForTimeout(120);
              const pending = await page.evaluate(() => document.querySelector('#roster-summary').textContent);
              await page.evaluate((value) => { const node = document.getElementById('class-select');
                node.value = value; node.dispatchEvent(new Event('change')); }, b);
              await page.waitForTimeout(1200);
              const result = await page.evaluate(() => ({value: document.getElementById('class-select').value,
                summary: document.querySelector('#roster-summary').textContent,
                first: document.querySelector('#roster tr td')?.textContent || null}));
              await page.unroute('**/api/v1/classes/*/students*');
              return {a, b, bFirst, pending, ...result};
            }""")
            assert switch["value"] == switch["b"], switch
            assert switch["first"] == switch["bFirst"], switch
            assert switch["pending"] and "Đang tải" in switch["pending"], switch
            error = browser.run("""async () => {
              const ids = await page.evaluate(() => [...document.querySelectorAll('#class-select option')].map(option => option.value));
              const b = ids[1];
              await page.route('**/api/v1/classes/*/students*', route => route.abort());
              await page.evaluate((value) => { const node = document.getElementById('class-select');
                node.value = value; node.dispatchEvent(new Event('change')); }, b);
              await page.waitForTimeout(600);
              const status = await page.evaluate(() => ({text: document.querySelector('#status').textContent,
                role: document.querySelector('#status').getAttribute('role')}));
              await page.unroute('**/api/v1/classes/*/students*');
              const authoritative = await page.evaluate(async () => {
                const response = await fetch('/api/v1/session');
                const body = await response.json();
                return {status: response.status, classes: body.classes.map(entry => entry.id)};
              });
              const value = await page.evaluate(() => document.getElementById('class-select').value);
              return {status, authoritative, value};
            }""")
            assert error["status"]["text"], error
            assert not any(word in error["status"]["text"] for word in SUCCESS_WORDS), error
            assert error["authoritative"]["status"] == 200 and error["authoritative"]["classes"], error
            assert error["value"] == switch["b"], error

        with _api(database) as (client, app):
            login(client, "teacher-khtn")
            draft_question = create_question(client, key="rm12-ctx-draft-q")
            draft_assignment = create_assignment(client, draft_question["id"], key="rm12-ctx-draft-a")
            pending_question = create_question(client, key="rm12-ctx-pending-q")
            pending_assignment = create_assignment(client, pending_question["id"], key="rm12-ctx-pending-a")
            approved_question = create_question(client, key="rm12-ctx-approved-q")
            approved_assignment = create_assignment(client, approved_question["id"], key="rm12-ctx-approved-a")
            login(client, "student-stu-002")
            pending_receipt = submit(client, pending_assignment["id"], pending_question["id"], ANSWER,
                                     key="rm12-ctx-pending-submit")
            assert pending_receipt.status_code == 201, pending_receipt.text
            login(client, "student-stu-003")
            approved_receipt = submit(client, approved_assignment["id"], approved_question["id"], ANSWER,
                                      key="rm12-ctx-approved-submit")
            assert approved_receipt.status_code == 201, approved_receipt.text
            assert score_now(app) is not None
            assert score_now(app) is not None
            login(client, "teacher-khtn")
            pending_eval = client.get(f"/api/v1/submissions/{pending_receipt.json()['submission_id']}").json()["evaluation"]
            approved_eval = client.get(f"/api/v1/submissions/{approved_receipt.json()['submission_id']}").json()["evaluation"]
            approved = client.post(f"/api/v1/evaluations/{approved_eval['id']}/approve", json={},
                                   headers={"Idempotency-Key": "rm12-ctx-approve"})
            assert approved.status_code == 200, approved.text

        with psycopg.connect(_dsn(_config(), database)) as connection:
            connection.execute("UPDATE student_evaluations SET confidence_score=0.95, "
                               "detected_misconceptions='[]'::jsonb WHERE tenant_id=%s AND id=%s",
                               (TENANT, UUID(approved_eval["id"])))
            connection.execute("UPDATE student_submissions SET anomaly_flags='[]'::jsonb WHERE tenant_id=%s AND id=%s",
                               (TENANT, UUID(approved_receipt.json()["submission_id"])))
            connection.commit()

        with Browser(origin) as browser:
            browser.open("/teacher_review.html")
            browser.run("""async () => {
              await page.waitForFunction(() => document.querySelectorAll('#account option').length > 1);
              await page.evaluate(() => { document.querySelector('#account').value = 'teacher-khtn'; });
              await page.evaluate(() => document.getElementById('login-button').click());
              await page.waitForSelector('#workspace:not([hidden])');
              await page.waitForSelector('#queue .card, #queue p');
              return true;
            }""")
            browser.reload()
            browser.run("""async () => {
              await page.waitForSelector('#workspace:not([hidden])');
              await page.waitForSelector('#queue .card, #queue p');
              await page.waitForTimeout(400);
              return true;
            }""")
            authoritative = browser.run("""async () => {
              const classId = await page.evaluate(() => document.querySelector('#class-select').value);
              return await page.evaluate(async (cid) => {
                const response = await fetch('/api/v1/evaluations/review-queue?class_id=' + cid);
                return await response.json();
              }, classId);
            }""")
            dom = browser.eval("() => Object.fromEntries([...document.querySelectorAll('#queue .card')].map(card => "
                               "[card.dataset.evaluation, card.querySelector('[data-authority]').dataset.authority]))")
            authoritative_by_id = {item["id"]: item["state"] for item in authoritative["items"]}
            assert authoritative_by_id.get(pending_eval["id"]) in PENDING_STATES, authoritative_by_id
            expected_pending = ("MODEL_DRAFT_PENDING"
                                if authoritative_by_id.get(pending_eval["id"]) == "MODEL_DRAFT" else "PENDING_REVIEW")
            assert dom.get(pending_eval["id"]) == expected_pending, dom
            assert authoritative_by_id.get(approved_eval["id"]) == "TEACHER_APPROVED", authoritative_by_id
            assert dom.get(approved_eval["id"]) == "TEACHER_CONFIRMED", dom
            readback = browser.run("""async () => {
              const classId = await page.evaluate(() => document.querySelector('#class-select').value);
              return await page.evaluate(async (cid) => {
                const response = await fetch('/api/v1/evaluations/review-queue?class_id=' + cid + '&state=TEACHER_APPROVED');
                return await response.json();
              }, classId);
            }""")
            assert approved_eval["id"] in [item["id"] for item in readback["items"]], readback
            _assert_screenshot(browser, "rm12_context_states_teacher")
            browser.emit("browser-trace", "rm12_context_states_teacher",
                         {"switch": switch, "error": error, "dom": dom, "authoritative": authoritative_by_id})
            browser.emit("network-log", "rm12_context_states_teacher", browser.network())

        with _api(database) as (client, _app):
            login(client, "teacher-khtn")
            retract = client.post(f"/api/v1/evaluations/{approved_eval['id']}/retract",
                                  json={"expected_evidence_revision": 1, "reason_code": "REVIEW_ERROR",
                                        "reason": "Thu hồi do chấm nhầm để kiểm chứng trạng thái."},
                                  headers={"Idempotency-Key": "rm12-ctx-retract"})
            assert retract.status_code == 202, retract.text
            filtered_response = client.get(f"/api/v1/evaluations/review-queue?class_id={CLASS_8A1}"
                                           "&state=TEACHER_APPROVED")
            assert filtered_response.status_code == 200, filtered_response.text
            filtered = filtered_response.json()
            assert approved_eval["id"] not in [item["id"] for item in filtered["items"]], filtered
            retracted_state = client.get(
                f"/api/v1/submissions/{approved_receipt.json()['submission_id']}").json()["evaluation"]["state"]
            assert retracted_state == "RETRACTED", retracted_state

        with Browser(origin) as browser:
            browser.open("/student_exam.html")
            options = browser.run("""async () => {
              await page.waitForFunction(() => document.querySelectorAll('#account option').length > 1);
              await page.evaluate(() => { document.querySelector('#account').value = 'student-stu-001'; });
              await page.evaluate(() => document.getElementById('login-button').click());
              await page.waitForSelector('#workspace:not([hidden])');
              await page.waitForFunction(() => document.querySelectorAll('#assignment option').length > 0);
              return await page.evaluate(() => [...document.querySelectorAll('#assignment option')].map(o => o.value));
            }""")
            assert str(draft_assignment["id"]) in options, options
            saved = browser.run(_js("""async () => {
                  await page.evaluate((id) => { const select = document.getElementById('assignment');
                    select.value = id; select.dispatchEvent(new Event('change')); }, __ASSIGNMENT__);
                  await page.waitForSelector('[data-question=__QUESTION__] textarea');
                  await page.evaluate((text) => { const area = document.querySelector('[data-question=__QUESTION__] textarea');
                    area.value = text; area.dispatchEvent(new Event('input')); }, __DRAFT__);
                  await page.evaluate(() => { const save = [...document.querySelectorAll('[data-question=__QUESTION__] button')]
                    .find(node => node.textContent === 'Lưu nháp ngay'); save.click(); });
                  await page.waitForTimeout(800);
                  return await page.evaluate(() => ({state: document.querySelector('#save-state').textContent,
                    notice: document.querySelector('#notice').textContent}));
                }""", assignment=draft_assignment["id"], question=draft_question["id"], draft=DRAFT_A))
            assert "Đã lưu nháp" in saved["state"], saved
            foreign = browser.run(_js("""async () => {
              await page.evaluate(() => { [...document.querySelectorAll('#identity button')]
                .find(node => node.textContent === 'Đăng xuất').click(); });
              await page.waitForSelector('#login:not([hidden])');
              await page.waitForFunction(() => document.querySelectorAll('#account option').length > 1);
              await page.evaluate(() => { document.querySelector('#account').value = 'student-stu-002'; });
              await page.evaluate(() => document.getElementById('login-button').click());
              await page.waitForSelector('#workspace:not([hidden])');
              await page.waitForFunction(() => document.querySelectorAll('#assignment option').length > 0);
              await page.evaluate((id) => { const pick = document.getElementById('assignment');
                pick.value = id; pick.dispatchEvent(new Event('change')); }, __ASSIGNMENT__);
              await page.waitForSelector('[data-question=__QUESTION__] textarea');
              return await page.evaluate(() => document.querySelector('[data-question=__QUESTION__] textarea').value);
            }""", assignment=draft_assignment["id"], question=draft_question["id"]))
            assert foreign == "", foreign
            restored = browser.run(_js("""async () => {
              await page.evaluate(() => { [...document.querySelectorAll('#identity button')]
                .find(node => node.textContent === 'Đăng xuất').click(); });
              await page.waitForSelector('#login:not([hidden])');
              await page.waitForFunction(() => document.querySelectorAll('#account option').length > 1);
              await page.evaluate(() => { document.querySelector('#account').value = 'student-stu-001'; });
              await page.evaluate(() => document.getElementById('login-button').click());
              await page.waitForSelector('#workspace:not([hidden])');
              await page.waitForFunction(() => document.querySelectorAll('#assignment option').length > 0);
              await page.evaluate((id) => { const pick = document.getElementById('assignment');
                pick.value = id; pick.dispatchEvent(new Event('change')); }, __ASSIGNMENT__);
              await page.waitForSelector('[data-question=__QUESTION__] textarea');
              return await page.evaluate(() => document.querySelector('[data-question=__QUESTION__] textarea').value);
            }""", assignment=draft_assignment["id"], question=draft_question["id"]))
            assert restored == DRAFT_A, restored
            _assert_screenshot(browser, "rm12_context_states_drafts")
            browser.emit("browser-trace", "rm12_context_states_drafts",
                         {"saved": saved, "foreign_draft": foreign, "restored_draft": restored,
                          "retracted_state": retracted_state,
                          "approved_after_retract": [item["id"] for item in filtered["items"]]})
            browser.emit("network-log", "rm12_context_states_drafts", browser.network())


CASES: dict[str, Callable[[], None]] = {
    "mobile": _mobile,
    "zoom": _zoom,
    "keyboard": _keyboard,
    "focus": _focus,
    "negative_css": _negative_css,
    "context_states": _context_states,
}

CONTROLS: dict[str, dict] = {
    "RM12.mobile": {"executed": True, "rejected_reason": "HORIZONTAL_OVERFLOW", "nearest_passed": True},
    "RM12.zoom": {"executed": True, "rejected_reason": "ZOOM_CONTROL_CLIPPED", "nearest_passed": True},
    "RM12.keyboard": {"executed": True, "rejected_reason": "UNREACHABLE_CONTROL", "nearest_passed": True},
    "RM12.focus": {"executed": True, "rejected_reason": "FOCUS_TRAP_ESCAPE", "nearest_passed": True},
    "RM12.negative_css": {"executed": True, "rejected_reason": "MUTANT_NOT_DETECTED", "nearest_passed": True},
    "RM12.context_states": {"executed": True, "rejected_reason": "LATE_RESPONSE_APPLIED", "nearest_passed": True},
}
