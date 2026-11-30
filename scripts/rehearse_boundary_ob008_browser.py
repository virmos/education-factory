#!/usr/bin/env python3
"""Capture frozen publication readback on the real student assessment page.

This is a disposable local rehearsal.  It publishes a synthetic MCQ, reads the
old prompt through ``student_exam.html``, edits the question through the
shipped API, then reads both the old assignment and a new publication from the
same browser surface.  The old assignment must retain its original prompt.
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
from tests.integration.conftest import login  # noqa: E402


def _question() -> dict:
    body = question_body(max_points=1, title="OB-008 browser frozen publication")
    body["prompt"] = "Phiên bản câu hỏi trước khi xuất bản — OB-008 browser"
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
        window.__ob008Trace = [];
        const original = window.fetch;
        window.fetch = async (...args) => {
          const response = await original(...args);
          const raw = typeof args[0] === 'string' ? args[0] : args[0].url;
          if (raw.includes('/api/v1/')) window.__ob008Trace.push({
            method: args[1]?.method || 'GET',
            path: new URL(raw, location.href).pathname + new URL(raw, location.href).search,
            status: response.status,
          });
          return response;
        };
      });
    }"""


def _select_assignment(browser: Browser, assignment_id: str) -> dict[str, object]:
    browser.run("""async () => {
      await page.waitForFunction((value) => [...document.querySelectorAll('#assignment option')]
        .some(option => option.value === value), %s);
      await page.locator('#assignment').selectOption(%s);
      await page.waitForFunction(() => document.querySelector('#questions [data-question]'));
    }""" % (json.dumps(assignment_id), json.dumps(assignment_id)))
    return browser.eval("""() => {
      const card = document.querySelector('#questions [data-question]');
      return {
        assignment: document.querySelector('#assignment')?.value || null,
        question: card?.dataset.question || null,
        text: card?.innerText || '',
        prompt: card?.querySelector('p')?.textContent || '',
        choices: [...(card?.querySelectorAll('input[type=radio]') || [])].map(node => node.value),
      };
    }""")


def _journey(origin: str, old_assignment: str, new_assignment: str, question_id: str,
             evidence_dir: Path, client, updated_body: dict) -> dict[str, object]:
    session = f"boundary-ob008-{uuid4().hex[:10]}"
    browser = Browser(origin, session=session, artifact_dir=evidence_dir)
    result: dict[str, object] = {
        "environment": "LOCAL_SYNTHETIC",
        "origin": origin,
        "session": session,
        "synthetic_only": True,
        "checks": {},
        "limitations": [
            "Disposable local PostgreSQL and seeded synthetic identities only.",
            "This proves the student assessment browser consumer, not production learner behavior.",
        ],
    }
    try:
        browser.open("/student_exam.html")
        browser.run("""async () => {
          await page.waitForSelector('#account option[value="student-stu-001"]', {state:'attached'});
          await page.locator('#account').selectOption('student-stu-001');
          await page.locator('#login-button').click();
          await page.waitForSelector('#workspace:not([hidden])');
        }""")
        browser.run(_trace_fetch())
        before = _select_assignment(browser, old_assignment)
        before_screenshot = browser.screenshot("ob008-student-frozen-before-edit")

        login(client, "teacher-khtn")
        response = client.put(f"/api/v1/questions/{question_id}", json=updated_body,
                              headers={"Idempotency-Key": "ob008-native-browser-update"})
        if response.status_code != 200:
            raise AssertionError(response.text)

        old_after = _select_assignment(browser, old_assignment)
        new_after = _select_assignment(browser, new_assignment)
        after_screenshot = browser.screenshot("ob008-student-frozen-after-edit")
        trace = browser.eval("() => window.__ob008Trace || []")
        result["before"] = before
        result["old_after_edit"] = old_after
        result["new_after_edit"] = new_after
        result["api_update"] = {"status": response.status_code}
        result["trace"] = trace
        result["screenshots"] = [
            str(Path(before_screenshot).relative_to(ROOT)) if before_screenshot else None,
            str(Path(after_screenshot).relative_to(ROOT)) if after_screenshot else None,
        ]
        errors = browser.console_errors()
        result["console_errors"] = errors
        unexpected = [line for line in errors if not (
            ("/api/v1/session" in line and "401" in line)
            or "Content Security Policy directive 'style-src 'self'" in line
            or ("/api/v1/assessment-variants/assigned/" in line and "403" in line)
        )]
        result["unexpected_console_errors"] = unexpected
        result["network"] = browser.network()
        result["checks"] = {
            "old_assignment_rendered": before["assignment"] == old_assignment,
            "old_prompt_initial": "Phiên bản câu hỏi trước khi xuất bản" in before["prompt"],
            "old_prompt_frozen_after_edit": old_after["prompt"] == before["prompt"],
            "new_publication_prompt": new_after["prompt"] == updated_body["prompt"],
            "old_question_identity": old_after["question"] == question_id,
            "new_question_identity": new_after["question"] == question_id,
            "choice_projection_stable": before["choices"] == old_after["choices"] == ["A", "B"],
            "api_update_ok": response.status_code == 200,
            "assignment_reads_ok": sum(item["method"] == "GET" and item["status"] == 200
                                       and "/student/assignments/" in item["path"] for item in trace) >= 3,
            "no_unexpected_console_errors": not unexpected,
        }
        result["pass"] = all(result["checks"].values())
    finally:
        browser.close()
    (evidence_dir / "ob008-browser.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", action="store_true", help="required safety flag for synthetic local runtime")
    parser.add_argument("--evidence-dir", type=Path,
                        default=ROOT / "evidence/codex-boundary-008-20260917/OB-008-native")
    args = parser.parse_args()
    if not args.local:
        parser.error("only --local is supported")
    evidence_dir = args.evidence_dir.resolve()
    evidence_dir.mkdir(parents=True, exist_ok=True)
    with pg() as (client, app, _dsn):
        login(client, "teacher-khtn")
        body = _question()
        question = create_question(client, body=body, key="ob008-native-browser-question")
        old = create_assignment(client, question["id"], key="ob008-native-browser-old")
        updated = dict(body)
        updated["title"] = body["title"] + " v2"
        updated["prompt"] = "Phiên bản câu hỏi mới sau khi xuất bản — OB-008 browser"
        updated["rubric"] = {**body["rubric"], "criteria": [
            {**body["rubric"]["criteria"][0], "target": "B"},
        ]}
        login(client, "teacher-khtn")
        update = client.put(f"/api/v1/questions/{question['id']}", json=updated,
                            headers={"Idempotency-Key": "ob008-native-browser-seed-update"})
        if update.status_code != 200:
            raise SystemExit(update.text)
        new = create_assignment(client, question["id"], key="ob008-native-browser-new")
        with serve(app) as origin:
            result = _journey(origin, old["id"], new["id"], question["id"], evidence_dir, client, updated)
            result["fixture"] = {
                "old_assignment_id": old["id"],
                "new_assignment_id": new["id"],
                "question_id": question["id"],
                "provenance": "boundary-008-original-synthetic-v1",
            }
            (evidence_dir / "ob008-browser.json").write_text(
                json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0 if result.get("pass") else 1


if __name__ == "__main__":
    raise SystemExit(main())
