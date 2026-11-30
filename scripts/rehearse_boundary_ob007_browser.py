#!/usr/bin/env python3
"""Capture the OB-007 MCQ choice round trip on the real student page.

This is a disposable local rehearsal.  It creates one synthetic MCQ through
the shipped API, uses the real ``student_exam.html`` controls to select and
submit ``A``, runs the shipped scoring worker, then reloads the same page and
reads the scored state back from the rendered status box.  The receipt is
limited to the local synthetic fixture and records the browser requests,
worker output, screenshot, and the public API readback.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.rehearse_accessibility import Browser  # noqa: E402
from tests.integration._assessment import create_assignment, create_question, question_body  # noqa: E402
from tests.integration._data_harness import pg, serve  # noqa: E402
from tests.integration.boundary_fixtures import shipped_worker  # noqa: E402
from tests.integration.conftest import login  # noqa: E402


def _question() -> dict:
    body = question_body(max_points=1, title="OB-007 browser choice round trip")
    body["prompt"] = "Chọn khối lượng sản phẩm đúng trong thí nghiệm."
    body["rubric"]["criteria"] = [{
        "id": "crit_choice",
        "name": "Chọn đáp án",
        "max_points": 1,
        "description": "Chọn phương án đúng trong danh sách.",
        "benchmark_exemplars": ["A"],
        "item_type": "MCQ",
        "evaluator_kind": "EXACT_MATCH",
        "target": "A",
        "choices": [{"id": "A", "text": "16 g"}, {"id": "B", "text": "160 g"}],
    }]
    return body


def _trace_fetch() -> str:
    return """async () => {
      await page.evaluate(() => {
        window.__ob007Trace = [];
        const original = window.fetch;
        window.fetch = async (...args) => {
          const response = await original(...args);
          const raw = typeof args[0] === 'string' ? args[0] : args[0].url;
          if (raw.includes('/api/v1/')) window.__ob007Trace.push({
            method: args[1]?.method || 'GET',
            path: new URL(raw, location.href).pathname + new URL(raw, location.href).search,
            status: response.status,
          });
          return response;
        };
      });
    }"""


def _render_and_submit(browser: Browser, assignment_id: str) -> dict[str, object]:
    browser.open("/student_exam.html")
    browser.run("""async () => {
      await page.waitForSelector('#account option[value="student-stu-001"]', {state:'attached'});
      await page.locator('#account').selectOption('student-stu-001');
      await page.locator('#login-button').click();
      await page.waitForSelector('#workspace:not([hidden])');
      await page.waitForFunction((id) => document.querySelector('#assignment')?.value === id, %s);
      await page.waitForSelector('#questions [data-question]');
    }""" % json.dumps(assignment_id))
    browser.run(_trace_fetch())
    initial = browser.eval("""() => {
      const card = document.querySelector('#questions [data-question]');
      return {
        assignment: document.querySelector('#assignment')?.value || null,
        question: card?.dataset.question || null,
        radioIds: [...(card?.querySelectorAll('input[type=radio]') || [])].map(node => node.value),
        visibleText: card?.innerText || '',
        hasAnswerKey: /rubric|target|đáp án đúng/i.test(card?.innerText || ''),
      };
    }""")
    browser.run("""async () => {
      const card = page.locator('#questions [data-question]').first();
      await card.locator('input[type="radio"][value="A"]').check();
      await card.getByRole('button', {name:'Lưu nháp ngay'}).click();
      await page.waitForFunction(() => document.getElementById('save-state')?.textContent.includes('Đã lưu nháp'));
      await card.getByRole('button', {name:'Nộp bài'}).click();
      await page.waitForFunction(() => document.getElementById('notice')?.textContent.includes('Đã nộp'));
      await page.waitForFunction(() => {
        const box = document.querySelector('#questions .status-box');
        return box && !box.textContent.includes('Chưa nộp');
      });
    }""")
    after = browser.eval("""() => ({
      answer: document.querySelector('#questions input[type=radio][value="A"]')?.checked ? 'A' : null,
      saveState: document.getElementById('save-state')?.textContent || '',
      notice: document.getElementById('notice')?.textContent || '',
      status: document.querySelector('#questions .status-box')?.innerText || '',
      submitDisabled: !!document.querySelector('#questions button[data-action="submit"]')?.disabled,
    })""")
    screenshot = browser.screenshot("ob007-student-exam-submitted")
    return {
        "initial": initial,
        "after_submit": after,
        "screenshot": str(Path(screenshot).relative_to(ROOT)) if screenshot else None,
        "trace": browser.eval("() => window.__ob007Trace || []"),
    }


def _reload_and_read(browser: Browser, assignment_id: str, screenshot_name: str) -> dict[str, object]:
    browser.open("/student_exam.html")
    browser.run(_trace_fetch())
    browser.run("""async () => {
      await page.waitForSelector('#account option[value="student-stu-001"]', {state:'attached'});
      await page.locator('#account').selectOption('student-stu-001');
      await page.locator('#login-button').click();
      await page.waitForSelector('#workspace:not([hidden])');
      await page.waitForFunction((id) => document.querySelector('#assignment')?.value === id, %s);
      await page.waitForSelector('#questions [data-question]');
    }""" % json.dumps(assignment_id))
    browser.run("""async () => {
      await page.waitForFunction(() => document.querySelector('#questions .status-box')?.textContent.includes('Đã chấm'));
    }""")
    state = browser.eval("""() => ({
      assignment: document.querySelector('#assignment')?.value || null,
      status: document.querySelector('#questions .status-box')?.innerText || '',
      questionCount: document.querySelectorAll('#questions [data-question]').length,
    })""")
    screenshot = browser.screenshot(screenshot_name)
    return {
        "state": state,
        "screenshot": str(Path(screenshot).relative_to(ROOT)) if screenshot else None,
        "trace": browser.eval("() => window.__ob007Trace || []"),
        "network": browser.network(),
    }


def _run_fixture(origin: str, evidence_dir: Path, assignment_id: str, app) -> dict[str, object]:
    session = f"boundary-ob007-{uuid4().hex[:10]}"
    result: dict[str, object] = {
        "environment": "LOCAL_SYNTHETIC",
        "origin": origin,
        "session": session,
        "synthetic_only": True,
        "checks": {},
        "limitations": [
            "Disposable local PostgreSQL and seeded synthetic identities only.",
            "This proves the student assessment browser boundary, not production learner behavior.",
        ],
    }
    browser = Browser(origin, session=session, artifact_dir=evidence_dir)
    try:
        browser_phase = _render_and_submit(browser, assignment_id)
        result["browser_phase"] = browser_phase
        result["checks"]["assignment_rendered"] = browser_phase["initial"]["assignment"] == assignment_id
        result["checks"]["published_choices_rendered"] = browser_phase["initial"]["radioIds"] == ["A", "B"]
        result["checks"]["answer_key_hidden"] = not browser_phase["initial"]["hasAnswerKey"]
        result["checks"]["choice_selected"] = browser_phase["after_submit"]["answer"] == "A"
        result["checks"]["submit_notice_rendered"] = "Đã nộp" in browser_phase["after_submit"]["notice"]
        result["checks"]["submit_button_disabled"] = browser_phase["after_submit"]["submitDisabled"]
        result["checks"]["submit_request_ok"] = any(
            item["method"] == "POST" and item["status"] == 201 and item["path"].endswith("/submit")
            for item in browser_phase["trace"]
        )
    finally:
        browser.close()

    worker_output = shipped_worker(app, scoring=True)
    result["worker"] = {"output": worker_output, "scored": True}

    final_session = f"boundary-ob007-final-{uuid4().hex[:10]}"
    final_browser = Browser(origin, session=final_session, artifact_dir=evidence_dir)
    try:
        final = _reload_and_read(final_browser, assignment_id, "ob007-student-exam-scored")
        result["final_browser"] = final
        result["checks"]["scored_state_rendered"] = "Đã chấm" in final["state"]["status"]
        result["checks"]["scored_answer_readback"] = "Trích dẫn: A" in final["state"]["status"]
        result["checks"]["scored_points_readback"] = "Điểm: 1/1" in final["state"]["status"]
        result["checks"]["followup_assignment_read_ok"] = final["state"]["questionCount"] == 1
        result["checks"]["no_unexpected_console_errors"] = not [
            line for line in final_browser.console_errors()
            if not (
                ("/api/v1/session" in line and "401" in line)
                or "Content Security Policy directive 'style-src 'self'" in line
                or ("/api/v1/assessment-variants/assigned/" in line and "403" in line)
            )
        ]
        result["console_errors"] = final_browser.console_errors()
    finally:
        final_browser.close()
    result["pass"] = all(result["checks"].values())
    (evidence_dir / "ob007-browser.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", action="store_true", help="required safety flag for synthetic local runtime")
    parser.add_argument(
        "--evidence-dir",
        type=Path,
        default=ROOT / "evidence/codex-boundary-008-20260917/OB-007-native",
    )
    args = parser.parse_args()
    if not args.local:
        parser.error("only --local is supported")
    evidence_dir = args.evidence_dir.resolve()
    evidence_dir.mkdir(parents=True, exist_ok=True)
    with pg() as (client, app, _dsn):
        login(client, "teacher-khtn")
        question = create_question(client, body=_question(), key="ob007-native-browser-question")
        assignment = create_assignment(client, question["id"], key="ob007-native-browser-assignment")
        with serve(app) as origin:
            result = _run_fixture(origin, evidence_dir, assignment["id"], app)
            result["fixture"] = {
                "assignment_id": assignment["id"],
                "question_id": question["id"],
                "choice_ids": ["A", "B"],
                "scored_via": "shipped_worker --once --scoring",
                "provenance": "boundary-008-original-synthetic-v1",
            }
            (evidence_dir / "ob007-browser.json").write_text(
                json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0 if result.get("pass") else 1


if __name__ == "__main__":
    raise SystemExit(main())
