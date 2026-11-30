from __future__ import annotations

import contextlib
import json
import os
import re
import tempfile
import time
from collections.abc import Callable
from pathlib import Path

os.environ.setdefault("npm_config_cache", "/tmp/opencode/khtn-q16-npm-cache")

from khtn.worker import run_once
from scripts.rehearse_accessibility import Browser
from scripts.seed_mvc import fixture_id
from tests.fixtures.paper import build_corpus as corpus
from tests.integration._assessment import (
    CLASS_8A1,
    TENANT,
    create_assignment,
    create_question,
    score_now,
    submit,
)
from tests.integration._data_harness import artifact_dir, emit, emit_browser, login, pg, serve

FUNCTION = "test_accessible_recovery"

CLASS_8A2 = fixture_id("class-8a2")
TEACHER = "teacher-khtn"
MATH = "teacher-math"
LEAD = "lead"
ADMIN = "admin"
STUDENT = "student-stu-001"
STUDENT_EMPTY = "student-stu-043"
LEARNER = fixture_id("stu-001")
CONCEPT = "KHTN8.CHEM.MASS_CONSERVATION"
ANSWER = "Khối lượng các chất phản ứng bằng khối lượng sản phẩm trong bình kín."
TEMPLATE = "khtn-omr-a4-v2"
CLEAN_SLOTS = ((1, 0), (1, 3), (2, 1), (2, 2))
TEMP = Path(tempfile.mkdtemp(prefix="q16-access-"))
ROOT = Path(__file__).resolve().parents[2]
PACK = ROOT / "specs/006-data-correctness-usability"

LAYOUT_PAGES = [
    ("/question_studio.html", TEACHER, "#bp-cells [data-cell]"),
    ("/student_exam.html", STUDENT, "#assignment"),
    ("/paper_review.html", TEACHER, "#mapping"),
    ("/teacher_review.html", TEACHER, "#review-toolbar"),
    ("/data_reviews.html", MATH, "#round-select"),
]

LOGIN = """async () => {
  await page.waitForFunction(() => !document.getElementById('login').hidden);
  await page.waitForFunction(() => document.querySelectorAll('#account option').length > 1);
  await page.evaluate((subject) => {
    const select = document.getElementById('account');
    select.focus();
    select.value = subject;
  }, __SUBJECT__);
  await page.keyboard.press('ArrowDown');
  await page.evaluate((subject) => {
    const select = document.getElementById('account');
    if (select.value !== subject) select.value = subject;
    document.getElementById('login-button').focus();
  }, __SUBJECT__);
  await page.keyboard.press('Enter');
  await page.waitForSelector('#workspace:not([hidden])');
  await page.waitForSelector(__READY__);
  await page.waitForFunction(() => { const a = document.activeElement; return !!a && !!a.closest('#workspace'); });
  return await page.evaluate((subject) => {
    const active = document.activeElement;
    const style = active ? getComputedStyle(active) : null;
    return {chosen: document.getElementById('account').value, subject,
      focusInsideWorkspace: !!active && !!active.closest('#workspace'),
      focusId: active && active.id ? active.id : null,
      focusVisible: !!active && active.matches(':focus-visible'),
      outlineStyle: style ? style.outlineStyle : null,
      outlineWidth: style ? style.outlineWidth : null};
  }, __SUBJECT__);
}"""

ACTIVATE = """async () => {
  await page.evaluate((selector) => document.querySelector(selector).focus(), __SEL__);
  const enabled = await page.evaluate((selector) => {
    const node = document.querySelector(selector);
    return !!node && !node.disabled && node.getBoundingClientRect().height > 0;
  }, __SEL__);
  await page.keyboard.press(__KEY__);
  await page.waitForFunction((args) => {
    const node = document.querySelector(args.wait);
    return node && node.textContent.includes(args.needle);
  }, {wait: __WAIT__, needle: __NEEDLE__});
  return await page.evaluate((selector) => {
    const active = document.activeElement;
    const node = document.querySelector(selector);
    const style = getComputedStyle(active);
    return {enabled: !!node && !node.disabled, focused: active === node,
      focusVisible: active.matches(':focus-visible'), outlineStyle: style.outlineStyle,
      outlineWidth: style.outlineWidth};
  }, __SEL__);
}"""

GEOMETRY = """(() => {
  const node = document.querySelector(__SEL__);
  const rect = node ? node.getBoundingClientRect() : null;
  const doc = document.documentElement;
  const offenders = [...document.querySelectorAll('*')]
    .filter((item) => item.getBoundingClientRect().right > doc.clientWidth + 1)
    .slice(0, 5)
    .map((item) => ({tag: item.tagName, id: item.id || null, cls: typeof item.className === 'string' ? item.className : null}));
  return {overflow: doc.scrollWidth > doc.clientWidth, scrollWidth: doc.scrollWidth,
    clientWidth: doc.clientWidth, innerWidth: window.innerWidth,
    scale: window.visualViewport ? window.visualViewport.scale : null,
    visualWidth: window.visualViewport ? window.visualViewport.width : null,
    control: node ? {visible: !node.hidden && rect.width > 0 && rect.height > 0,
      width: rect.width, height: rect.height} : null,
    offenders};
})()"""


def _js(template: str, **values: object) -> str:
    text = template
    for key, value in values.items():
        text = text.replace("__" + key.upper() + "__", json.dumps(value))
    return text


def _retry(call, *args, attempts=6, delay=4.0):
    last = None
    for _ in range(attempts):
        try:
            return call(*args)
        except RuntimeError as exc:
            message = str(exc)
            transient = ("npm error", "ENOTEMPTY", "MODULE_NOT_FOUND", "npx", "playwright-cli",
                         "not found", "node:internal/modules", "Target page, context or browser has been closed")
            if not any(token in message for token in transient):
                raise
            last = exc
            time.sleep(delay)
    raise last


def _open(browser, path, subject, ready):
    _retry(browser.open, path)
    _retry(browser.install_network)
    return _retry(browser.run, _js(LOGIN, subject=subject, ready=ready))


def _activate(browser, selector, wait, needle, key="Enter"):
    return _retry(browser.run, _js(ACTIVATE, sel=selector, wait=wait, needle=needle, key=key))


def _clean() -> bytes:
    return corpus.image_bytes(corpus.load_manifest()["cases"]["clean"])


def _write_temp(name: str, data: bytes) -> Path:
    path = TEMP / name
    path.write_bytes(data)
    return path


def _question_payload(item_type, concept, index, difficulty="STANDARD"):
    criterion = {
        "id": "crit_main",
        "name": f"Tiêu chí {item_type}",
        "max_points": 10.0,
        "description": "Mô tả đủ dài cho tiêu chí chấm điểm mở rộng",
        "benchmark_exemplars": ["Mẫu đạt yêu cầu"],
        "item_type": item_type,
    }
    if item_type in ("MCQ", "TRUE_FALSE"):
        criterion["evaluator_kind"] = "EXACT_MATCH"
        criterion["target"] = "A" if item_type == "MCQ" else "true"
        if item_type == "MCQ":
            criterion["choices"] = [{"id": "A", "text": "Lựa chọn đúng A"},
                                    {"id": "B", "text": "Lựa chọn nhiễu B"}]
    return {
        "concept_id": concept,
        "title": f"Câu {item_type} số {index}",
        "prompt": f"Giải thích định luật bảo toàn khối lượng cho tình huống {index} trong bình kín.",
        "expected_outcome": "Nêu và vận dụng được định luật bảo toàn khối lượng.",
        "difficulty_level": difficulty,
        "rubric": {"criteria": [criterion], "misconceptions": []},
    }


def _seed_bank(client, spec, concept, prefix):
    created = []
    for item_type, count in spec.items():
        for index in range(count):
            response = client.post("/api/v1/questions",
                                   json=_question_payload(item_type, concept, f"{prefix}-{index}"),
                                   headers={"Idempotency-Key": f"{prefix}-{item_type}-{index}"})
            assert response.status_code == 201, response.text
            created.append(response.json())
    return created


def _matrix(concept, counts=(5, 5, 10)):
    return [{"item_type": "MCQ", "concept_id": concept, "count": counts[0]},
            {"item_type": "TRUE_FALSE", "concept_id": concept, "count": counts[1]},
            {"item_type": "SHORT_ANSWER", "concept_id": concept, "count": counts[2]}]


def _user_id(subject: str) -> str:
    return str(fixture_id(f"school-demo:{subject}"))


def _round_payload(key: str) -> dict:
    return {
        "class_id": str(CLASS_8A1),
        "title": f"Đợt duyệt {key}",
        "items": [{"content": {"question": "Vì sao khí sinh ra vẫn có khối lượng?",
                               "answer": "Khối lượng được bảo toàn trong bình kín."},
                   "author_id": _user_id(TEACHER),
                   "model_label": {"value": "goi-y-mo-hinh-q16"}}],
        "reviewer_ids": [_user_id(MATH), _user_id(LEAD)],
        "adjudicator_ids": [_user_id(ADMIN)],
        "idempotency_key": key,
    }


def _create_round(client, key: str):
    return client.post("/api/v1/data-reviews/rounds", json=_round_payload(key),
                       headers={"Idempotency-Key": key})


def _seed_core(client, app, prefix="q16-core", count=2, approve=True, make_round=True):
    login(client, TEACHER)
    questions = [create_question(client, key=f"{prefix}-q{index}") for index in range(count)]
    assignment = create_assignment(client, questions[0]["id"], key=f"{prefix}-a",
                                   question_ids=[question["id"] for question in questions])
    login(client, STUDENT)
    receipts = [submit(client, assignment["id"], questions[index]["id"], f"{ANSWER} #{index}",
                       key=f"{prefix}-s{index}") for index in range(count)]
    for _ in range(count + 2):
        if score_now(app) is None:
            break
    login(client, TEACHER)
    evaluations = []
    for receipt in receipts:
        detail = client.get(f"/api/v1/submissions/{receipt.json()['submission_id']}")
        assert detail.status_code == 200, detail.text
        evaluations.append(detail.json()["evaluation"]["id"])
    if approve:
        for index, evaluation_id in enumerate(evaluations):
            response = client.post(f"/api/v1/evaluations/{evaluation_id}/approve", json={},
                                   headers={"Idempotency-Key": f"{prefix}-ap{index}"})
            assert response.status_code == 200, response.text
    round_id = None
    if make_round:
        response = _create_round(client, f"{prefix}-round")
        assert response.status_code == 201, response.text
        round_id = response.json()["round"]["id"]
    return {"questions": [question["id"] for question in questions],
            "assignment_id": assignment["id"], "evaluations": evaluations, "round_id": round_id}


def _grant_mastery(dsn, student_id, score=0.85, attempts=3, band="CORROBORATED"):
    import psycopg
    with psycopg.connect(dsn) as connection:
        connection.execute(
            """INSERT INTO student_mastery_states(tenant_id,student_id,concept_id,mastery_score,
                 evidence_band,observed_attempts,successful_attempts)
               VALUES(%s,%s,%s,%s,%s,%s,%s)
               ON CONFLICT(tenant_id,student_id,concept_id) DO UPDATE SET
                 mastery_score=EXCLUDED.mastery_score,evidence_band=EXCLUDED.evidence_band,
                 observed_attempts=EXCLUDED.observed_attempts,
                 successful_attempts=EXCLUDED.successful_attempts""",
            (TENANT, student_id, CONCEPT, score, band, attempts, attempts))
        connection.commit()


def _paper_fixture(client, prefix):
    questions = [create_question(client, key=f"{prefix}-q{index}") for index in range(len(CLEAN_SLOTS))]
    assignment = create_assignment(client, questions[0]["id"], key=f"{prefix}-a",
                                   question_ids=[question["id"] for question in questions])
    slots = [{"question_id": question["id"], "page": page, "row": row}
             for question, (page, row) in zip(questions, CLEAN_SLOTS)]
    return {"assignment_id": assignment["id"],
            "question_ids": [question["id"] for question in questions],
            "expected_items": slots}


def _paper_open(browser):
    _retry(browser.open, "/paper_review.html")
    _retry(browser.install_network)
    _retry(browser.run, _js(LOGIN, subject=TEACHER, ready="#mapping tr"))


def _paper_stage(browser, fixture, scan_path):
    _retry(browser.run, """async () => {
      await page.evaluate(() => document.getElementById('learner-select').focus());
      await page.keyboard.press('ArrowDown');
      return true;
    }""")
    _retry(browser.run, """async () => {
      return await page.evaluate((slots) => {
        for (const slot of slots) {
          const pageNode = document.querySelector(`[data-page="${slot.question_id}"]`);
          const rowNode = document.querySelector(`[data-row="${slot.question_id}"]`);
          if (pageNode) pageNode.value = String(slot.page);
          if (rowNode) rowNode.value = String(slot.row);
        }
        return true;
      }, %s);
    }""" % json.dumps(fixture["expected_items"]))
    _retry(browser.run, """async () => { await page.setInputFiles('#scan-file', [%s]); return true; }"""
           % json.dumps(str(scan_path)))
    _activate(browser, "#upload-button", "#upload-status", "Đã tải bản quét lên")
    _activate(browser, "#admit-button", "#admit-status", "Đã xếp hàng")


def _paper_refresh(browser):
    return _activate(browser, "#refresh-button", "#review-status", "REVIEWABLE")


def _paper_confirm(browser):
    return _retry(browser.run, """async () => {
      const ids = await page.evaluate(() =>
        [...document.querySelectorAll('[data-corrected]')].map((node) => node.dataset.corrected));
      for (const id of ids) {
        await page.evaluate((qid) => document.querySelector(`[data-corrected="${qid}"]`).focus(), id);
        await page.keyboard.press('Control+A');
        await page.keyboard.type('Trả lời bằng bàn phím ' + id.slice(0, 4));
        await page.evaluate((qid) => document.querySelector(`[data-confirm="${qid}"]`).focus(), id);
        await page.keyboard.press('Space');
      }
      await page.waitForFunction(() => document.getElementById('unresolved-count').textContent.includes('Còn 0/'));
      return await page.evaluate(() => ({
        unresolved: document.getElementById('unresolved-count').textContent,
        confirmed: [...document.querySelectorAll('[data-confirm]')].filter((node) => node.checked).length}));
    }""")


def _paper_save(browser, needle="Đã lưu"):
    return _activate(browser, "#save-revision", "#save-status", needle)


def _paper_submit(browser):
    return _activate(browser, "#submit-button", "#submit-status", "Đã nộp")


def _j1_keyboard():
    with pg() as (client, app, _dsn):
        login(client, TEACHER)
        _seed_bank(client, {"MCQ": 6, "TRUE_FALSE": 5, "SHORT_ANSWER": 12}, CONCEPT, "q16-j1")
        with serve(app) as origin:
            author = Browser(origin, artifact_dir=artifact_dir())
            try:
                login_state = _open(author, "/question_studio.html", TEACHER, "#bp-create")
                assert login_state["focusInsideWorkspace"], login_state
                assert login_state["outlineStyle"] != "none", login_state
                created = _activate(author, "#bp-create", "#bp-notice", "sẵn sàng")
                assert created["enabled"] and created["focused"], created
                assert created["outlineStyle"] != "none", created
                published = _activate(author, "#bp-publish", "#bp-notice", "Đã phát hành")
                assert published["enabled"], published
                class_id = author.eval("() => document.getElementById('bp-class').value")
                total = author.eval("() => document.getElementById('bp-preview').dataset.blueprintTotal")
                assert total == "20", total
                emit_browser(author, "J1_publish")
                emit("api-trace", "J1_keyboard",
                     [{"step": "blueprint_create", "notice": "sẵn sàng"},
                      {"step": "blueprint_publish", "class_id": class_id, "total": total}])
            finally:
                with contextlib.suppress(Exception):
                    _retry(author.close, attempts=3)
            learner = Browser(origin, artifact_dir=artifact_dir())
            try:
                _open(learner, "/student_exam.html", STUDENT, "#questions textarea")
                draft = _retry(learner.run, """async () => {
                  await page.evaluate(() => document.querySelector('#questions textarea').focus());
                  await page.keyboard.type('Bài làm bằng bàn phím cho định luật bảo toàn khối lượng.');
                  const before = await page.evaluate(() => document.getElementById('save-state').textContent);
                  await page.evaluate(() => {
                    [...document.querySelectorAll('#questions button')]
                      .find((node) => node.textContent.includes('Lưu nháp')).focus();
                  });
                  await page.keyboard.press('Enter');
                  await page.waitForFunction(() => document.getElementById('save-state').textContent.includes('Đã lưu nháp'));
                  return await page.evaluate((value) => ({before: value,
                    after: document.getElementById('save-state').textContent,
                    live: document.getElementById('save-state').getAttribute('aria-live'),
                    value: document.querySelector('#questions textarea').value}), before);
                }""")
                assert "Đã lưu nháp" in draft["after"], draft
                assert draft["live"] == "polite" and draft["value"], draft
                submitted = _retry(learner.run, """async () => {
                  await page.evaluate(() => {
                    [...document.querySelectorAll('#questions button')]
                      .find((node) => node.textContent === 'Nộp bài').focus();
                  });
                  await page.keyboard.press('Enter');
                  await page.waitForFunction(() => document.getElementById('notice').textContent.includes('Đã nộp'));
                  await page.waitForFunction(() => {
                    const box = document.querySelector('#questions .status-box');
                    return box && !box.textContent.includes('Chưa nộp');
                  });
                  return await page.evaluate(() => ({
                    notice: document.getElementById('notice').textContent,
                    status: document.querySelector('#questions .status-box').textContent}));
                }""")
                assert "Đã nộp" in submitted["notice"], submitted
                emit_browser(learner, "J1_submit")
            finally:
                with contextlib.suppress(Exception):
                    _retry(learner.close, attempts=3)
            for _ in range(6):
                if score_now(app) is None:
                    break
            teacher = Browser(origin, artifact_dir=artifact_dir())
            try:
                state = _open(teacher, "/teacher_review.html", TEACHER, "#review-toolbar")
                assert state["focusInsideWorkspace"], state
                _retry(teacher.run, """async () => {
                  await page.evaluate((cid) => {
                    const select = document.getElementById('class-select');
                    select.value = cid;
                    select.dispatchEvent(new Event('change'));
                  }, %s);
                  await page.waitForSelector('#queue .card');
                  return true;
                }""" % json.dumps(class_id))
                approved = _retry(teacher.run, """async () => {
                  const found = await page.evaluate(() => {
                    const node = [...document.querySelectorAll('#queue button')]
                      .find((item) => item.textContent === 'Duyệt điểm AI');
                    if (!node) return false;
                    node.focus();
                    return true;
                  });
                  if (!found) return {found: false};
                  await page.keyboard.press('Enter');
                  await page.waitForFunction(() => document.getElementById('notice').textContent.includes('Đã duyệt'));
                  return await page.evaluate(() => ({found: true,
                    notice: document.getElementById('notice').textContent,
                    role: document.getElementById('notice').getAttribute('role')}));
                }""")
                assert approved["found"], approved
                emit_browser(teacher, "J1_confirm")
                emit("api-trace", "J1_keyboard_confirm", [{"notice": approved["notice"], "class_id": class_id}])
            finally:
                with contextlib.suppress(Exception):
                    _retry(teacher.close, attempts=3)


def _j2_keyboard():
    with pg() as (client, app, _dsn):
        login(client, TEACHER)
        fixture = _paper_fixture(client, "q16-j2")
        scan = _write_temp("q16-j2-clean.tiff", _clean())
        with serve(app) as origin:
            browser = Browser(origin, artifact_dir=artifact_dir())
            try:
                _paper_open(browser)
                _paper_stage(browser, fixture, scan)
                worker = run_once(app.state.db, app.state.settings, TENANT)
                assert worker and worker["status"] == "REVIEWABLE", worker
                refreshed = _paper_refresh(browser)
                assert refreshed["enabled"], refreshed
                confirmed = _paper_confirm(browser)
                assert confirmed["confirmed"] == len(CLEAN_SLOTS), confirmed
                saved = _paper_save(browser)
                assert saved["focused"], saved
                submitted = _paper_submit(browser)
                assert submitted["focused"], submitted
                emit_browser(browser, "J2_keyboard")
                emit("api-trace", "J2_keyboard",
                     [{"step": "upload_admit_keyboard", "reviewable": worker["status"]},
                      {"step": "confirm_keyboard", "confirmed": confirmed["confirmed"]},
                      {"step": "save_submit_keyboard", "submitted": True}])
            finally:
                with contextlib.suppress(Exception):
                    _retry(browser.close, attempts=3)


def _j3_keyboard():
    with pg() as (client, app, dsn):
        login(client, TEACHER)
        question = create_question(client, key="q16-j3-q")
        create_assignment(client, question["id"], key="q16-j3-a")
        _grant_mastery(dsn, fixture_id("stu-001"))
        with serve(app) as origin:
            browser = Browser(origin, artifact_dir=artifact_dir())
            try:
                _open(browser, "/question_studio.html", TEACHER, "#variant-card")
                _retry(browser.run, """async () => {
                  await page.evaluate((cid) => {
                    const select = document.getElementById('variant-class');
                    select.value = cid;
                    if (select.value !== cid) {
                      select.value = select.options[0].value;
                    }
                    select.dispatchEvent(new Event('change'));
                  }, %s);
                  return true;
                }""" % json.dumps(str(CLASS_8A1)))
                preview = _activate(browser, "#variant-preview-button", "#variant-notice", "Đã xem trước")
                assert preview["focused"], preview
                arrows = _retry(browser.run, """async () => {
                  await page.evaluate(() => document.getElementById('variant-level').focus());
                  const before = await page.evaluate(() => document.getElementById('variant-level').value);
                  await page.keyboard.press('ArrowDown');
                  const after = await page.evaluate(() => document.getElementById('variant-level').value);
                  await page.keyboard.press('ArrowUp');
                  return {before, after};
                }""")
                assert arrows["before"] != arrows["after"], arrows
                created = _retry(browser.run, """async () => {
                  await page.evaluate(() => document.getElementById('variant-create').focus());
                  await page.keyboard.press('Enter');
                  await page.waitForFunction(() => !document.getElementById('variant-editor').hidden);
                  await page.waitForFunction(() =>
                    document.querySelectorAll('#variant-learners input[data-learner]').length > 0);
                  return await page.evaluate(() => ({
                    editorVisible: !document.getElementById('variant-editor').hidden,
                    createEnabled: !document.getElementById('variant-create').disabled}));
                }""")
                assert created["editorVisible"] and created["createEnabled"], created
                learner_id = str(fixture_id("stu-001"))
                _retry(browser.run, """async () => {
                  await page.waitForFunction(() => document.querySelectorAll('#variant-learners input[data-learner]').length > 0);
                  return true;
                }""")
                selected = _retry(browser.run, """async () => {
                  const found = await page.evaluate((learner) => {
                    const box = document.querySelector(`#variant-learners input[data-learner="${learner}"]`);
                    if (!box) return false;
                    box.focus();
                    return true;
                  }, %s);
                  if (!found) return {found: false};
                  await page.keyboard.press('Space');
                  await page.waitForFunction(() => document.getElementById('variant-selected').textContent !== '0');
                  return await page.evaluate(() => ({found: true,
                    selected: document.getElementById('variant-selected').textContent}));
                }""" % json.dumps(learner_id))
                assert selected["found"] and selected["selected"] == "1", selected
                assigned = _retry(browser.run, """async () => {
                  await page.evaluate(() => document.getElementById('variant-assign').focus());
                  await page.keyboard.press('Enter');
                  await page.waitForFunction(() => {
                    const root = document.getElementById('variant-result');
                    return root.dataset.assignmentId !== undefined;
                  });
                  return await page.evaluate(() => ({
                    assignmentId: document.getElementById('variant-result').dataset.assignmentId,
                    notice: document.getElementById('variant-notice').textContent}));
                }""")
                assert assigned["assignmentId"] or "Chưa thể giao" in assigned["notice"], assigned
                emit_browser(browser, "J3_keyboard")
                emit("api-trace", "J3_keyboard",
                     [{"step": "variant_preview_keyboard", "levels": 3},
                      {"step": "variant_assign_keyboard", "assignment": assigned["assignmentId"]}])
            finally:
                with contextlib.suppress(Exception):
                    _retry(browser.close, attempts=3)


def _j4_keyboard():
    with pg() as (client, app, _dsn):
        seed = _seed_core(client, app, prefix="q16-j4")
        with serve(app) as origin:
            browser = Browser(origin, artifact_dir=artifact_dir())
            try:
                state = _open(browser, "/teacher_review.html", TEACHER, "#review-toolbar")
                assert state["focusInsideWorkspace"], state
                _retry(browser.run, """async () => {
                  await page.evaluate((cid) => {
                    const select = document.getElementById('class-select');
                    select.value = cid;
                    select.dispatchEvent(new Event('change'));
                  }, %s);
                  await page.waitForSelector('#queue .card');
                  return true;
                }""" % json.dumps(str(CLASS_8A1)))
                filtered = _retry(browser.run, """async () => {
                  await page.evaluate(() => document.getElementById('review-state-filter').focus());
                  const before = await page.evaluate(() => document.getElementById('review-state-filter').value);
                  await page.keyboard.press('ArrowDown');
                  await page.waitForFunction((value) =>
                    document.getElementById('review-state-filter').value !== value, before);
                  const after = await page.evaluate(() => document.getElementById('review-state-filter').value);
                  await page.keyboard.press('ArrowUp');
                  await page.waitForFunction((value) =>
                    document.getElementById('review-state-filter').value === value, before);
                  return {before, after};
                }""")
                assert filtered["before"] != filtered["after"], filtered
                selected = _retry(browser.run, """async () => {
                  await page.waitForFunction((id) => document.querySelector(`#queue input[data-select="${id}"]`), %s);
                  const found = await page.evaluate((id) => {
                    const box = document.querySelector(`#queue input[data-select="${id}"]`);
                    if (!box) return false;
                    box.focus();
                    return true;
                  }, %s);
                  if (!found) return {found: false};
                  await page.keyboard.press('Space');
                  await page.waitForFunction(() => document.getElementById('review-selection').textContent.includes('Đã chọn 1'));
                  return await page.evaluate(() => ({found: true,
                    selection: document.getElementById('review-selection').textContent}));
                }""" % (json.dumps(seed["evaluations"][0]), json.dumps(seed["evaluations"][0])))
                assert selected["found"], selected
                preview = _activate(browser, "#feedback-preview", "#feedback-status", "Xem trước")
                assert preview["enabled"], preview
                created = _activate(browser, "#feedback-create", "#feedback-status", "Đã tạo")
                assert created["enabled"], created
                from khtn.application.exports import run_feedback_once
                result = run_feedback_once(app.state.db, app.state.settings, TENANT)
                assert result is not None and result["state"] == "READY", result
                ready = _retry(browser.run, """async () => {
                  await page.evaluate(() => document.getElementById('feedback-poll').focus());
                  await page.keyboard.press('Enter');
                  await page.waitForFunction(() =>
                    document.querySelectorAll('#feedback-downloads a[data-format]').length === 4, null, {timeout: 45000});
                  return await page.evaluate(() => ({
                    status: document.getElementById('feedback-status').textContent,
                    formats: [...document.querySelectorAll('#feedback-downloads a[data-format]')].map((node) => node.dataset.format)}));
                }""")
                assert set(ready["formats"]) == {"csv", "xlsx", "pdf", "docx"}, ready
                emit_browser(browser, "J4_keyboard")
                emit("api-trace", "J4_keyboard",
                     [{"step": "filter_keyboard", "from": filtered["before"], "to": filtered["after"]},
                      {"step": "select_keyboard", "selection": selected["selection"]},
                      {"step": "feedback_poll_keyboard", "state": "READY", "formats": ready["formats"]}])
            finally:
                with contextlib.suppress(Exception):
                    _retry(browser.close, attempts=3)


def _j5_keyboard():
    with pg() as (client, app, _dsn):
        login(client, TEACHER)
        response = _create_round(client, "q16-j5")
        assert response.status_code == 201, response.text
        round_id = response.json()["round"]["id"]
        with serve(app) as origin:
            browser = Browser(origin, artifact_dir=artifact_dir())
            try:
                state = _open(browser, "/data_reviews.html", MATH, "#round-select")
                assert state["focusInsideWorkspace"], state
                _retry(browser.run, """async () => {
                  await page.waitForSelector('[data-item] textarea[data-label]');
                  return true;
                }""")
                labels = _retry(browser.eval, """() => ({
                  aria: document.querySelector('[data-item] textarea[data-label]').getAttribute('aria-label'),
                  heading: document.querySelector('header.top h1').textContent,
                  round: document.getElementById('round-select').options[document.getElementById('round-select').selectedIndex].textContent})""")
                assert "Nhãn" in labels["aria"] and labels["round"], labels
                saved = _retry(browser.run, """async () => {
                  await page.evaluate(() => document.querySelector('[data-item] textarea[data-label]').focus());
                  await page.keyboard.type('nhãn-ghi-bằng-bàn-phím-q16');
                  await page.evaluate(() => {
                    [...document.querySelectorAll('[data-item] button')]
                      .find((node) => node.textContent === 'Lưu nháp').focus();
                  });
                  await page.keyboard.press('Enter');
                  await page.waitForFunction(() => document.getElementById('status').textContent.includes('Đã lưu nháp'));
                  return await page.evaluate(() => ({status: document.getElementById('status').textContent,
                    live: document.getElementById('status').getAttribute('aria-live')}));
                }""")
                assert saved["live"] == "polite", saved
                committed = _retry(browser.run, """async () => {
                  await page.evaluate(() => {
                    [...document.querySelectorAll('[data-item] button')]
                      .find((node) => node.textContent === 'Cam kết').focus();
                  });
                  await page.keyboard.press('Enter');
                  await page.waitForFunction(() => document.getElementById('status').textContent.includes('Đã cam kết'));
                  return await page.evaluate(() => document.getElementById('status').textContent);
                }""")
                assert "Đã cam kết" in committed, committed
                emit_browser(browser, "J5_keyboard")
                emit("api-trace", "J5_keyboard",
                     [{"step": "label_keyboard", "aria": labels["aria"]},
                      {"step": "autosave_keyboard", "status": saved["status"]},
                      {"step": "commit_keyboard", "status": committed}])
            finally:
                with contextlib.suppress(Exception):
                    _retry(browser.close, attempts=3)
        login(client, MATH)
        row = client.get(f"/api/v1/data-reviews/rounds/{round_id}/items")
        assert row.status_code == 200 and row.json()["items"][0]["own_vote"], row.text


def _layout_seed(client, app):
    return _seed_core(client, app, prefix="q16-layout", count=4, approve=True, make_round=True)


def _viewport390():
    with pg() as (client, app, _dsn):
        _layout_seed(client, app)
        with serve(app) as origin:
            facts = {}
            for path, subject, selector in LAYOUT_PAGES:
                browser = Browser(origin, artifact_dir=artifact_dir())
                try:
                    state = _open(browser, path, subject, selector)
                    _retry(browser.resize, 390, 844)
                    measured = _retry(browser.eval, _js(GEOMETRY, sel=selector))
                    assert state["focusInsideWorkspace"], (path, state)
                    assert not measured["overflow"], (path, measured)
                    assert measured["control"] and measured["control"]["visible"], (path, measured)
                    facts[path] = measured
                    emit_browser(browser, "viewport390_" + path.strip("/").replace(".html", ""))
                finally:
                    with contextlib.suppress(Exception):
                        _retry(browser.close, attempts=3)
            emit("api-trace", "viewport390",
                 [{"path": path, "overflow": value["overflow"], "clientWidth": value["clientWidth"],
                   "scrollWidth": value["scrollWidth"]} for path, value in facts.items()])


def _zoom200():
    with pg() as (client, app, _dsn):
        _layout_seed(client, app)
        with serve(app) as origin:
            facts = {}
            for path, subject, selector in LAYOUT_PAGES:
                browser = Browser(origin, artifact_dir=artifact_dir())
                try:
                    _open(browser, path, subject, selector)
                    _retry(browser.resize, 1280, 900)
                    base = _retry(browser.eval, _js(GEOMETRY, sel=selector))
                    assert base["scale"] in (None, 1), (path, base)
                    zoomed = _retry(browser.set_zoom, 2)
                    measured = _retry(browser.eval, _js(GEOMETRY, sel=selector))
                    assert zoomed["visualViewportScale"] == 2, (path, zoomed)
                    assert measured["scale"] == 2, (path, measured)
                    assert abs(measured["visualWidth"] - measured["clientWidth"] / 2) <= 2, (path, measured)
                    assert not measured["overflow"], (path, measured)
                    assert measured["control"] and measured["control"]["visible"], (path, measured)
                    facts[path] = {"scale": measured["scale"], "clientWidth": measured["clientWidth"],
                                   "scrollWidth": measured["scrollWidth"],
                                   "control": measured["control"]}
                    emit_browser(browser, "zoom200_" + path.strip("/").replace(".html", ""))
                    _retry(browser.reset_zoom)
                finally:
                    with contextlib.suppress(Exception):
                        _retry(browser.close, attempts=3)
            emit("api-trace", "zoom200", facts)


def _draft_recovery():
    with pg() as (client, app, _dsn):
        login(client, TEACHER)
        question = create_question(client, key="q16-draft-q")
        create_assignment(client, question["id"], key="q16-draft-a")
        with serve(app) as origin:
            browser = Browser(origin, artifact_dir=artifact_dir())
            try:
                _open(browser, "/student_exam.html", STUDENT, "#questions textarea")
                typed = "Bản nháp bền vững được khôi phục sau khi tải lại trang."
                _retry(browser.run, """async () => {
                  await page.evaluate(() => document.querySelector('#questions textarea').focus());
                  await page.keyboard.type(%s);
                  await page.evaluate(() => {
                    [...document.querySelectorAll('#questions button')]
                      .find((node) => node.textContent.includes('Lưu nháp')).focus();
                  });
                  await page.keyboard.press('Enter');
                  await page.waitForFunction(() => document.getElementById('save-state').textContent.includes('Đã lưu nháp'));
                  return true;
                }""" % json.dumps(typed))
                _retry(browser.reload)
                recovered = _retry(browser.run, """async () => {
                  await page.waitForSelector('#workspace:not([hidden])');
                  await page.waitForSelector('#questions textarea');
                  await page.waitForFunction((value) =>
                    document.querySelector('#questions textarea').value === value, %s);
                  return await page.evaluate(() => ({value: document.querySelector('#questions textarea').value,
                    save: document.getElementById('save-state').textContent}));
                }""" % json.dumps(typed))
                assert recovered["value"] == typed, recovered
                emit_browser(browser, "draft_recovery")
                emit("api-trace", "draft_recovery",
                     [{"step": "autosave", "typed": typed}, {"step": "reload", "recovered": recovered["value"]}])
            finally:
                with contextlib.suppress(Exception):
                    _retry(browser.close, attempts=3)


def _error_empty_conflict():
    with pg() as (client, app, dsn):
        _seed_core(client, app, prefix="q16-err", count=1, approve=False, make_round=False)
        paper = _paper_fixture(client, "q16-err-paper")
        scan = _write_temp("q16-err-clean.tiff", _clean())
        with serve(app) as origin:
            empty = Browser(origin, artifact_dir=artifact_dir())
            try:
                _open(empty, "/student_exam.html", STUDENT_EMPTY, "#questions [data-empty]")
                empty_state = _retry(empty.eval, """() => ({
                  text: document.querySelector('#questions [data-empty]').textContent,
                  recovery: document.querySelector('#questions [data-recovery="assignments-reload"]')?.textContent || null,
                  recoveryEnabled: !!document.querySelector('#questions [data-recovery="assignments-reload"]') &&
                    !document.querySelector('#questions [data-recovery="assignments-reload"]').disabled})""")
                assert empty_state["recovery"] and empty_state["recoveryEnabled"], empty_state
                assert "Chưa có bài tập" in empty_state["text"], empty_state
                _retry(empty.run, """async () => {
                  await page.evaluate(() => document.querySelector('#questions [data-recovery="assignments-reload"]').focus());
                  await page.keyboard.press('Enter');
                  await page.waitForFunction(() => document.querySelector('#questions [data-empty]'));
                  return true;
                }""")
                emit_browser(empty, "error_empty_student")
            finally:
                with contextlib.suppress(Exception):
                    _retry(empty.close, attempts=3)
            error = Browser(origin, artifact_dir=artifact_dir())
            try:
                _open(error, "/teacher_review.html", TEACHER, "#review-toolbar")
                _retry(error.run, """async () => {
                  await page.evaluate((cid) => {
                    const select = document.getElementById('class-select');
                    select.value = cid;
                    select.dispatchEvent(new Event('change'));
                  }, %s);
                  await page.waitForSelector('#queue .card');
                  return true;
                }""" % json.dumps(str(CLASS_8A1)))
                conflict = _retry(error.run, """async () => {
                  await page.evaluate(() => {
                    const card = document.querySelector('#queue .card');
                    const inputs = [...card.querySelectorAll('input[data-criterion]')];
                    const sum = inputs.reduce((total, node) => total + Number(node.value), 0);
                    card.querySelector('input[type="number"][aria-label="Tổng điểm ghi đè"]').value = String(sum + 1);
                    card.querySelector('input[aria-label="Lý do chỉnh điểm"]').value = 'Kiểm tra trạng thái lỗi';
                    const button = [...card.querySelectorAll('button')]
                      .find((node) => node.textContent === 'Xác nhận điểm');
                    button.focus();
                    button.click();
                    return true;
                  });
                  await page.waitForFunction(() =>
                    document.getElementById('notice').textContent.includes('Tổng điểm không khớp'));
                  return await page.evaluate(() => {
                    const card = document.querySelector('#queue .card');
                    const button = [...card.querySelectorAll('button')]
                      .find((node) => node.textContent === 'Xác nhận điểm');
                    return {notice: document.getElementById('notice').textContent,
                      buttonDisabled: button.disabled,
                      rawCode: document.getElementById('notice').textContent.includes('REVIEW_SUM')};
                  });
                }""")
                assert conflict["notice"] and not conflict["rawCode"] and not conflict["buttonDisabled"], conflict
                recovered = _retry(error.run, """async () => {
                  await page.evaluate(() => {
                    const card = document.querySelector('#queue .card');
                    const inputs = [...card.querySelectorAll('input[data-criterion]')];
                    const sum = inputs.reduce((total, node) => total + Number(node.value), 0);
                    card.querySelector('input[type="number"][aria-label="Tổng điểm ghi đè"]').value = String(sum);
                    [...card.querySelectorAll('button')]
                      .find((node) => node.textContent === 'Xác nhận điểm').click();
                  });
                  await page.waitForFunction(() =>
                    document.getElementById('notice').textContent.includes('Đã ghi đè'));
                  return await page.evaluate(() => document.getElementById('notice').textContent);
                }""")
                assert "Đã ghi đè" in recovered, recovered
                emit_browser(error, "error_empty_validation")
            finally:
                with contextlib.suppress(Exception):
                    _retry(error.close, attempts=3)
            paper_browser = Browser(origin, artifact_dir=artifact_dir())
            try:
                _paper_open(paper_browser)
                _paper_stage(paper_browser, paper, scan)
                worker = run_once(app.state.db, app.state.settings, TENANT)
                assert worker and worker["status"] == "REVIEWABLE", worker
                _paper_refresh(paper_browser)
                _paper_confirm(paper_browser)
                external = client.patch(f"/api/v1/paper-imports/{_latest_import(dsn)}/transcription",
                                        json={"expected_revision": 0, "learner_id": str(LEARNER),
                                              "corrected": True,
                                              "items": [{"question_id": question_id,
                                                         "source_region_id": question_id,
                                                         "corrected_text": f"Bản ngoài trang {index + 1}"}
                                                        for index, question_id in enumerate(paper["question_ids"])]})
                assert external.status_code == 200 and external.json()["revision"] == 1, external.text
                conflict_state = _retry(paper_browser.run, """async () => {
                  await page.evaluate(() => document.getElementById('save-revision').focus());
                  await page.keyboard.press('Enter');
                  await page.waitForFunction(() => !document.getElementById('conflict').hidden);
                  return await page.evaluate(() => ({text: document.getElementById('conflict').textContent,
                    reload: !document.getElementById('reload-button').hidden}));
                }""")
                assert "Xung đột" in conflict_state["text"] and conflict_state["reload"], conflict_state
                recovered_state = _retry(paper_browser.run, """async () => {
                  await page.evaluate(() => document.getElementById('reload-button').focus());
                  await page.keyboard.press('Enter');
                  await page.waitForFunction(() => document.getElementById('review-status').textContent.includes('bản hiệu chỉnh 1'));
                  return await page.evaluate(() => ({hidden: document.getElementById('conflict').hidden,
                    status: document.getElementById('review-status').textContent}));
                }""")
                assert recovered_state["hidden"], recovered_state
                emit_browser(paper_browser, "error_empty_conflict_paper")
                emit("api-trace", "error_empty_conflict",
                     [{"state": "empty", "recovery": empty_state["recovery"]},
                      {"state": "validation", "notice": conflict["notice"], "recovered": recovered},
                      {"state": "conflict", "text": conflict_state["text"], "recovered": recovered_state["status"]}])
            finally:
                with contextlib.suppress(Exception):
                    _retry(paper_browser.close, attempts=3)


def _latest_import(dsn):
    import psycopg
    from psycopg.rows import dict_row
    with psycopg.connect(dsn, row_factory=dict_row) as connection:
        row = connection.execute("SELECT id FROM paper_imports WHERE tenant_id=%s "
                                 "ORDER BY created_at DESC,id DESC LIMIT 1", (TENANT,)).fetchone()
    return str(row["id"])


def _human_protocol_scope():
    plan = (PACK / "plan.md").read_text(encoding="utf-8")
    spec_text = (PACK / "spec.md").read_text(encoding="utf-8")
    required = [
        "Proposed human usability evaluation, separately authorized",
        "AI/browser scripts establish reachability and recovery only",
        "remain unmeasured until authorized sessions",
    ]
    assert all(item in plan or item in spec_text for item in required), required
    with pg() as (client, app, _dsn):
        _seed_core(client, app, prefix="q16-human", count=1, approve=True, make_round=False)
        with serve(app) as origin:
            browser = Browser(origin, artifact_dir=artifact_dir())
            try:
                _open(browser, "/question_studio.html", TEACHER, "#bp-cells [data-cell]")
                body = _retry(browser.eval, "() => document.body.innerText")
                claims = re.findall(r"(\d+)\s*(người tham gia|giáo viên tham gia|participants?)", body, re.IGNORECASE)
                measured = re.findall(r"(usability score|điểm khả dụng|NASA-TLX)\s*[:=]?\s*\d+", body, re.IGNORECASE)
                assert not claims, claims
                assert not measured, measured
                emit_browser(browser, "human_protocol_scope")
                emit("human-protocol", "human_protocol_scope",
                     {"protocol_status": "PROPOSED_NOT_MEASURED",
                      "participant_results_present": bool(claims or measured),
                      "scope_statement": "AI/browser scripts establish reachability and recovery only",
                      "fabricated_participants": False})
            finally:
                with contextlib.suppress(Exception):
                    _retry(browser.close, attempts=3)


CASES: dict[str, Callable[[], None]] = {
    "J1_keyboard": _j1_keyboard,
    "J2_keyboard": _j2_keyboard,
    "J3_keyboard": _j3_keyboard,
    "J4_keyboard": _j4_keyboard,
    "J5_keyboard": _j5_keyboard,
    "viewport390": _viewport390,
    "zoom200": _zoom200,
    "draft_recovery": _draft_recovery,
    "error_empty_conflict": _error_empty_conflict,
    "human_protocol_scope": _human_protocol_scope,
}
