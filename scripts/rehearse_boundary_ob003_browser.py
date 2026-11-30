#!/usr/bin/env python3
"""Capture criterion correction and revision readback on the teacher page.

The fixture is disposable and synthetic.  It creates one two-criterion
submission through the shipped assessment routes, scores it with the shipped
worker, changes the criteria to ``[1, 0]`` through ``teacher_review.html``,
and records the rendered authority state, network trace, screenshot, and
authenticated submission readback.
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
from tests.integration._assessment import create_assignment, create_question, question_body, submit  # noqa: E402
from tests.integration._data_harness import pg, serve  # noqa: E402
from tests.integration.boundary_fixtures import shipped_worker  # noqa: E402
from tests.integration.conftest import login  # noqa: E402


def _question() -> dict:
    body = question_body(max_points=2, title="OB-003 browser correction boundary")
    body["prompt"] = "Nêu định luật bảo toàn khối lượng và áp dụng vào bài toán."
    return body


def _install_trace() -> str:
    return """async () => {
      await page.evaluate(() => {
        window.__ob003Trace = [];
        const original = window.fetch;
        window.fetch = async (...args) => {
          const response = await original(...args);
          const raw = typeof args[0] === 'string' ? args[0] : args[0].url;
          if (raw.includes('/api/v1/')) window.__ob003Trace.push({
            method: args[1]?.method || 'GET',
            path: new URL(raw, location.href).pathname + new URL(raw, location.href).search,
            status: response.status,
          });
          return response;
        };
      });
    }"""


def _browser_journey(origin: str, class_id: str, evaluation_id: str, submission_id: str,
                     evidence_dir: Path) -> dict[str, object]:
    session = f"boundary-ob003-{uuid4().hex[:10]}"
    browser = Browser(origin, session=session, artifact_dir=evidence_dir)
    result: dict[str, object] = {
        "environment": "LOCAL_SYNTHETIC",
        "origin": origin,
        "session": session,
        "synthetic_only": True,
        "checks": {},
        "limitations": [
            "Disposable local PostgreSQL and seeded synthetic identities only.",
            "This proves the teacher correction consumer boundary, not production grading authority.",
        ],
    }
    try:
        browser.open("/teacher_review.html")
        browser.run(_install_trace())
        browser.run(f"""async () => {{
          await page.waitForSelector('#account option[value="teacher-khtn"]', {{state:'attached'}});
          await page.locator('#account').selectOption('teacher-khtn');
          await page.locator('#login-button').click();
          await page.waitForSelector('#workspace:not([hidden])');
          await page.waitForFunction((classId) => document.querySelector('#class-select')?.value === classId,
            {json.dumps(class_id)});
          await page.waitForSelector('[data-evaluation="{evaluation_id}"]');
        }}""")
        initial = browser.eval(f"""() => {{
          const card = document.querySelector('[data-evaluation="{evaluation_id}"]');
          return {{
            id: card?.dataset.evaluation || null,
            text: card?.innerText || '',
            criterionInputs: [...(card?.querySelectorAll('input[data-criterion]') || [])]
              .map(node => ({{label: node.getAttribute('aria-label'), value: node.value}})),
            total: card?.querySelector('input[aria-label="Tổng điểm ghi đè"]')?.value || null,
            authority: card?.querySelector('[data-authority]')?.innerText || '',
          }};
        }}""")
        result["initial"] = initial
        browser.run(f"""async () => {{
          const card = page.locator('[data-evaluation="{evaluation_id}"]');
          await card.locator('input[aria-label="Điểm tiêu chí crit_law"]').fill('1');
          await card.locator('input[aria-label="Điểm tiêu chí crit_apply"]').fill('0');
          await card.locator('input[aria-label="Tổng điểm ghi đè"]').fill('1');
          await card.locator('input[aria-label="Lý do chỉnh điểm"]')
            .fill('Giáo viên đối chiếu phân bổ từng tiêu chí.');
          await card.locator('button[type="submit"]').click();
          await page.waitForFunction((id) => {{
            const node = document.querySelector('[data-evaluation="' + id + '"]');
            return node && node.innerText.includes('GIÁO VIÊN ĐÃ XÁC NHẬN');
          }}, {json.dumps(evaluation_id)});
        }}""")
        after = browser.eval(f"""() => {{
          const card = document.querySelector('[data-evaluation="{evaluation_id}"]');
          return {{
            text: card?.innerText || '',
            authority: card?.querySelector('[data-authority]')?.innerText || '',
            total: card?.querySelector('input[aria-label="Tổng điểm ghi đè"]')?.value || null,
          }};
        }}""")
        result["after"] = after
        api_readback = browser.eval(f"""async () => {{
          const response = await fetch('/api/v1/submissions/{submission_id}');
          const body = await response.json();
          const queueResponse = await fetch('/api/v1/evaluations/review-queue?class_id={class_id}');
          const queue = await queueResponse.json();
          const evaluation = body.evaluation || {{}};
          const queueItem = (queue.items || []).find(item => item.id === '{evaluation_id}') || {{}};
          return {{
            status: response.status,
            queue_status: queueResponse.status,
            state: evaluation.state,
            total_score: evaluation.total_score,
            evidence_revision: queueItem.evidence_revision,
            criteria_scores: (evaluation.criteria_scores || []).map(item => ({{
              criterion_id: item.criterion_id,
              awarded_points: item.awarded_points,
              proposed_ticks: item.proposed_ticks,
              tick_scale: item.tick_scale,
            }})),
          }};
        }}""")
        result["api_readback"] = api_readback
        trace = browser.eval("() => window.__ob003Trace || []")
        result["trace"] = trace
        result["network"] = browser.network()
        screenshot = browser.screenshot("ob003-teacher-review-corrected")
        result["screenshot"] = str(Path(screenshot).relative_to(ROOT)) if screenshot else None
        errors = browser.console_errors()
        result["console_errors"] = errors
        unexpected = [line for line in errors if not (
            ("/api/v1/session" in line and "401" in line)
            or "Content Security Policy directive 'style-src 'self'" in line
        )]
        result["unexpected_console_errors"] = unexpected
        criteria = api_readback["criteria_scores"]
        result["checks"] = {
            "review_row_rendered": initial["id"] == evaluation_id,
            "two_one_point_criteria_rendered": {
                item["label"] for item in initial["criterionInputs"]
            } == {"Điểm tiêu chí crit_law", "Điểm tiêu chí crit_apply"}
            and "/1" in initial["text"],
            "correction_badge_rendered": "GIÁO VIÊN ĐÃ XÁC NHẬN" in after["authority"],
            "mutation_request_ok": any(
                item["method"] == "POST" and item["status"] == 200
                and item["path"].endswith(f"/evaluations/{evaluation_id}/correct")
                for item in trace
            ),
            "followup_queue_read_ok": any(
                item["method"] == "GET" and item["status"] == 200
                and item["path"].startswith("/api/v1/evaluations/review-queue")
                for item in trace
            ),
            "submission_readback_ok": api_readback["status"] == 200
            and api_readback["queue_status"] == 200,
            "total_and_criteria_conserved": api_readback["total_score"] == 1
            and [(row["criterion_id"], row["awarded_points"]) for row in criteria]
            == [("crit_law", 1), ("crit_apply", 0)],
            "effective_revision_advanced": api_readback["state"] == "TEACHER_APPROVED"
            and api_readback["evidence_revision"] == 2,
            "no_unexpected_console_errors": not unexpected,
        }
        result["pass"] = all(result["checks"].values())
    finally:
        browser.close()
    (evidence_dir / "ob003-browser.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", action="store_true", help="required safety flag for synthetic local runtime")
    parser.add_argument(
        "--evidence-dir",
        type=Path,
        default=ROOT / "evidence/codex-boundary-008-20260917/OB-003-native",
    )
    args = parser.parse_args()
    if not args.local:
        parser.error("only --local is supported")
    evidence_dir = args.evidence_dir.resolve()
    evidence_dir.mkdir(parents=True, exist_ok=True)
    with pg() as (client, app, _dsn):
        login(client, "teacher-khtn")
        question = create_question(client, body=_question(), key="ob003-native-browser-question")
        assignment = create_assignment(client, question["id"], key="ob003-native-browser-assignment")
        login(client, "student-stu-001")
        submitted = submit(
            client,
            assignment["id"],
            question["id"],
            "Khối lượng các chất được bảo toàn; áp dụng định luật cho bài toán.",
            key="ob003-native-browser-submit",
        )
        if submitted.status_code != 201:
            raise RuntimeError(submitted.text)
        submission_id = submitted.json()["id"]
        shipped_worker(app, scoring=True)
        login(client, "teacher-khtn")
        detail = client.get(f"/api/v1/submissions/{submission_id}")
        if detail.status_code != 200:
            raise RuntimeError(detail.text)
        evaluation = detail.json()["evaluation"]
        evaluation_id = evaluation["id"]
        seeded_authority = client.post(
            f"/api/v1/evaluations/{evaluation_id}/override",
            json={
                "override_total_score": evaluation["total_score"],
                "criteria_overrides": [
                    {"criterion_id": row["criterion_id"], "awarded_points": row["awarded_points"]}
                    for row in evaluation["criteria_scores"]
                ],
                "reason": "Khởi tạo bằng chứng tổng hợp cho rehearsal.",
            },
            headers={"Idempotency-Key": "ob003-native-browser-seed-authority"},
        )
        if seeded_authority.status_code != 200:
            raise RuntimeError(seeded_authority.text)
        with serve(app) as origin:
            result = _browser_journey(
                origin, assignment["class_id"], evaluation_id, submission_id, evidence_dir
            )
            result["fixture"] = {
                "assignment_id": assignment["id"],
                "question_id": question["id"],
                "submission_id": submission_id,
                "evaluation_id": evaluation_id,
                "seeded_authority_revision": seeded_authority.json().get("evidence_revision"),
                "criteria": ["crit_law", "crit_apply"],
                "scored_via": "shipped_worker --once --scoring",
                "provenance": "boundary-008-original-synthetic-v1",
            }
            (evidence_dir / "ob003-browser.json").write_text(
                json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0 if result.get("pass") else 1


if __name__ == "__main__":
    raise SystemExit(main())
