#!/usr/bin/env python3
"""Run the OB-010 teacher-review path in a disposable local browser.

The fixture is synthetic and local.  It creates one wrong and one correct
submission through the public application routes, scores them with the shipped
worker, then uses the actual teacher review page to mark the wrong criterion as
having no available citation.  The resulting browser receipt includes the
rendered review message, screenshot, request statuses, and authoritative API
readback.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.rehearse_accessibility import Browser  # noqa: E402
from tests.integration._assessment import create_assignment, create_question, question_body, submit  # noqa: E402
from tests.integration._data_harness import pg, serve  # noqa: E402
from tests.integration.boundary_fixtures import shipped_worker  # noqa: E402
from tests.integration.conftest import login  # noqa: E402


def _question():
    body = question_body(max_points=2)
    body.update(
        title="Grounded score browser boundary",
        prompt="Tính khối lượng sản phẩm và nêu bảo toàn.",
        expected_outcome="Tính đúng khối lượng và nêu định luật.",
    )
    body["rubric"] = {
        "criteria": [
            {
                "id": "crit_product",
                "name": "Khối lượng sản phẩm",
                "description": "Khối lượng sản phẩm cần đúng giá trị và đơn vị.",
                "benchmark_exemplars": ["product 16 g."],
                "target": "product",
                "max_points": 1.0,
                "evaluator_kind": "NUMERIC_WITH_UNIT",
                "target_value": 16,
                "target_unit": "g",
                "target_quantity": "product",
                "unit_dimension": "mass",
                "abs_tolerance": "0",
                "rel_tolerance": "0",
            },
            {
                "id": "crit_chemistry",
                "name": "Bảo toàn khối lượng",
                "description": "Khối lượng các chất được bảo toàn trong phản ứng kín.",
                "benchmark_exemplars": ["Khối lượng các chất được bảo toàn."],
                "target": "Khối lượng các chất được bảo toàn trong phản ứng kín.",
                "max_points": 1.0,
            },
        ],
        "misconceptions": [],
    }
    return body


def _browser_journey(origin: str, evidence_dir: Path) -> dict:
    session = f"boundary-ob010-{uuid4().hex[:10]}"
    browser = Browser(origin, session=session, artifact_dir=evidence_dir)
    trace: dict[str, object] = {
        "environment": "LOCAL_SYNTHETIC",
        "origin": origin,
        "session": session,
        "synthetic_only": True,
        "checks": {},
        "limitations": [
            "Disposable local PostgreSQL and synthetic seeded identities only.",
            "This verifies the browser consumer and rendering boundary; it is not production qualification.",
        ],
    }
    try:
        browser.open("/teacher_review.html")
        browser.run("""async () => {
          await page.waitForSelector('#account option[value="teacher-khtn"]', {state:'attached'});
          await page.locator('#account').selectOption('teacher-khtn');
          await page.locator('#login-button').click();
          await page.waitForSelector('#workspace:not([hidden])');
          await page.waitForSelector('[data-evaluation]');
          await page.waitForTimeout(200);
          await page.evaluate(() => {
            window.__ob010Trace = [];
            const original = window.fetch;
            window.fetch = async (...args) => {
              const response = await original(...args);
              const raw = typeof args[0] === 'string' ? args[0] : args[0].url;
              if (raw.includes('/api/v1/')) {
                window.__ob010Trace.push({
                  method: args[1]?.method || 'GET',
                  path: new URL(raw, location.href).pathname,
                  status: response.status,
                });
              }
              return response;
            };
          });
        }""")
        initial = browser.eval("""() => ({
          body: document.querySelector('#queue').innerText,
          cards: [...document.querySelectorAll('[data-evaluation]')].map(node => ({
            id: node.dataset.evaluation,
            text: node.innerText,
          })),
        })""")
        trace["initial"] = initial
        cards = initial["cards"]
        if len(cards) < 2:
            raise AssertionError(f"expected wrong and control review rows, got {len(cards)}")
        wrong = next(card for card in cards if "160 g" in card["text"])
        control = next(card for card in cards if "16 g" in card["text"])
        trace["checks"]["initial_grounded_quote"] = "product 0.5 × 32 = 160 g." in wrong["text"]
        trace["checks"]["control_row_present"] = "2/2" in control["text"]

        browser.run(f"""async () => {{
          const card = page.locator('[data-evaluation="{wrong['id']}"]');
          await card.locator('select').nth(0).selectOption('UNAVAILABLE');
          await card.locator('textarea[aria-label^="Giải thích mới"]').nth(0)
            .fill('Không tìm thấy trích dẫn đủ rõ trong bài làm; giáo viên cần đối chiếu bản gốc.');
          await card.locator('input[aria-label="Lý do chỉnh điểm"]')
            .fill('Giáo viên đối chiếu bài làm và ghi nhận thiếu minh chứng.');
          await card.locator('button[type="submit"]').click();
          await page.waitForFunction((id) => !document.querySelector('[data-evaluation="' + id + '"]')
            || document.querySelector('[data-evaluation="' + id + '"]').innerText.includes('Chưa có trích dẫn minh chứng; cần giáo viên xem xét.'), '{wrong['id']}');
        }}""")
        after = browser.eval(f"""() => {{
          const card = document.querySelector('[data-evaluation="{wrong['id']}"]');
          return {{
            text: card?.innerText || '',
            emptyQuoteMessage: card?.innerText.includes('Chưa có trích dẫn minh chứng; cần giáo viên xem xét.') || false,
            visibleCitation: [...(card?.querySelectorAll('p') || [])].map(node => node.innerText)
              .filter(text => text.startsWith('Trích dẫn: ')),
          }};
        }}""")
        trace["after"] = after
        trace["checks"]["empty_quote_review_state"] = bool(after["emptyQuoteMessage"])
        trace["checks"]["bounded_citation_not_fabricated"] = all(
            text != "Trích dẫn: " for text in after["visibleCitation"]
        )
        browser.run(f"""async () => {{
          await page.evaluate((id) => document.querySelector('[data-evaluation="' + id + '"]')
            ?.scrollIntoView({{block:'start', inline:'nearest'}}), '{wrong['id']}');
          await page.waitForTimeout(100);
        }}""")
        screenshot = browser.screenshot("ob010-teacher-review")
        if screenshot:
            trace["screenshot"] = str(Path(screenshot).relative_to(ROOT))
        trace["network"] = browser.network()
        trace["trace"] = browser.eval("() => window.__ob010Trace || []")
        trace["console_errors"] = browser.console_errors()
        expected_console_errors = [
            line for line in trace["console_errors"]
            if "/api/v1/session" in line and "401" in line
            or "Content Security Policy directive 'style-src 'self'" in line
        ]
        unexpected_console_errors = [
            line for line in trace["console_errors"] if line not in expected_console_errors
        ]
        trace["expected_console_errors"] = expected_console_errors
        trace["unexpected_console_errors"] = unexpected_console_errors
        trace["checks"]["mutation_request_ok"] = any(
            item["method"] == "POST" and item["status"] == 200
            and item["path"].endswith(f"/evaluations/{wrong['id']}/override")
            for item in trace["trace"]
        )
        trace["checks"]["followup_readback_ok"] = any(
            item["method"] == "GET" and item["status"] == 200
            and item["path"].endswith("/evaluations/review-queue")
            for item in trace["trace"]
        )
        trace["checks"]["no_unexpected_console_errors"] = not unexpected_console_errors
        trace["pass"] = all(trace["checks"].values())
    finally:
        browser.close()
    (evidence_dir / "ob010-native-browser.json").write_text(
        json.dumps(trace, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return trace


def main() -> int:
    evidence_dir = Path(
        os.environ.get(
            "KHTN_BOUNDARY_BROWSER_EVIDENCE",
            "evidence/codex-boundary-008-20260917/OB-010-native",
        )
    ).resolve()
    evidence_dir.mkdir(parents=True, exist_ok=True)
    with pg() as (client, app, _dsn):
        login(client, "teacher-khtn")
        question = create_question(client, body=_question(), key="ob010-native-question")
        assignment = create_assignment(client, question["id"], key="ob010-native-assignment")
        login(client, "student-stu-001")
        wrong = submit(
            client,
            assignment["id"],
            question["id"],
            "🧪 product 0.5 × 32 = 160 g.",
            key="ob010-native-wrong",
        )
        if wrong.status_code != 201:
            raise RuntimeError(wrong.text)
        login(client, "student-stu-002")
        control = submit(
            client,
            assignment["id"],
            question["id"],
            "product 16 g. Khối lượng các chất được bảo toàn.",
            key="ob010-native-control",
        )
        if control.status_code != 201:
            raise RuntimeError(control.text)
        shipped_worker(app, scoring=True)
        shipped_worker(app, scoring=True)
        login(client, "teacher-khtn")
        queue = client.get(f"/api/v1/evaluations/review-queue?class_id={assignment['class_id']}")
        if queue.status_code != 200:
            raise RuntimeError(queue.text)
        items = queue.json()["items"]
        wrong_id = wrong.json()["id"]
        detail = next(item for item in items if item["submission_id"] == wrong_id)
        if detail["criteria_scores"][0]["evidence_quote"] != "product 0.5 × 32 = 160 g.":
            raise AssertionError(detail)
        with serve(app) as origin:
            result = _browser_journey(origin, evidence_dir)
            result["fixture"] = {
                "assignment_id": assignment["id"],
                "question_id": question["id"],
                "wrong_submission_id": wrong_id,
                "control_submission_id": control.json()["id"],
                "scored_via": "shipped_worker --once --scoring (twice)",
                "provenance": "boundary-008-original-synthetic-v1",
            }
            (evidence_dir / "ob010-native-browser.json").write_text(
                json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0 if result.get("pass") else 1


if __name__ == "__main__":
    raise SystemExit(main())
