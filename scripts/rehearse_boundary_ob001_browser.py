#!/usr/bin/env python3
"""Capture criterion concept mapping save/reload on the real authoring page.

The rehearsal uses a disposable local database and the shipped question studio
route.  It seeds one integrated question with chemistry and pressure criterion
mappings, edits it through ``question_studio.html``, reloads the persisted
version, and records both the rendered selectors and authenticated API
readback.  The result is synthetic evidence for OB-001 only.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from uuid import uuid4

import psycopg

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.rehearse_accessibility import Browser  # noqa: E402
from tests.integration._assessment import TENANT, create_question, question_body  # noqa: E402
from tests.integration._data_harness import pg, serve  # noqa: E402
from tests.integration.conftest import login  # noqa: E402


CHEMISTRY = "KHTN8.CHEM.MASS_CONSERVATION"
PRESSURE = "KHTN8.PHYS.PRESSURE"


def _question() -> dict:
    body = question_body(max_points=2, title="OB-001 native integrated mapping")
    body["prompt"] = "Đánh giá đồng thời bảo toàn khối lượng và áp suất."
    for criterion, concept in zip(body["rubric"]["criteria"], [CHEMISTRY, PRESSURE]):
        criterion.update(concept_id=concept, mapping_version=1, skill_id=criterion["id"])
    return body


def _trace_fetch() -> str:
    return """async () => {
      await page.evaluate(() => {
        window.__ob001Trace = [];
        const original = window.fetch;
        window.fetch = async (...args) => {
          const response = await original(...args);
          const raw = typeof args[0] === 'string' ? args[0] : args[0].url;
          if (raw.includes('/api/v1/')) window.__ob001Trace.push({
            method: args[1]?.method || 'GET',
            path: new URL(raw, location.href).pathname,
            status: response.status,
          });
          return response;
        };
      });
    }"""


def _browser_journey(origin: str, question_id: str, title: str, evidence_dir: Path) -> dict[str, object]:
    session = f"boundary-ob001-{uuid4().hex[:10]}"
    browser = Browser(origin, session=session, artifact_dir=evidence_dir)
    result: dict[str, object] = {
        "environment": "LOCAL_SYNTHETIC",
        "origin": origin,
        "session": session,
        "synthetic_only": True,
        "checks": {},
        "limitations": [
            "Disposable local PostgreSQL and seeded synthetic identities only.",
            "This proves the authoring consumer boundary, not production curriculum approval.",
        ],
    }
    try:
        browser.open("/question_studio.html")
        browser.run(_trace_fetch())
        browser.run("""async () => {
          await page.waitForSelector('#account option[value="teacher-khtn"]', {state:'attached'});
          await page.locator('#account').selectOption('teacher-khtn');
          await page.locator('#login-button').click();
          await page.waitForSelector('#workspace:not([hidden])');
          await page.waitForSelector('#questions tr');
        }""")
        row = browser.eval("""() => {
          const rows = [...document.querySelectorAll('#questions tr')];
          const item = rows.find(node => node.innerText.includes(%s));
          return item ? {text: item.innerText, hasEdit: !!item.querySelector('button')} : null;
        }""" % json.dumps(title))
        if not row or not row["hasEdit"]:
            raise AssertionError(f"seeded question row not found: {row}")
        browser.run("""async () => {
          const row = page.locator('#questions tr').filter({hasText: %s});
          await row.getByRole('button', {name:'Sửa → phiên bản mới'}).click();
          await page.waitForFunction(() => document.getElementById('form-title')?.textContent.includes('tạo phiên bản 2'));
        }""" % json.dumps(title))
        initial = browser.eval("""() => ({
          formTitle: document.getElementById('form-title')?.textContent || '',
          concepts: [...document.querySelectorAll('#criteria .criterion select[data-field="Khái niệm tiêu chí"]')].map(node => node.value),
          versions: [...document.querySelectorAll('#criteria .criterion input[data-field="Phiên bản ánh xạ"]')].map(node => node.value),
        })""")
        browser.run("""async () => {
          await page.locator('#prompt').fill('Đánh giá đồng thời bảo toàn khối lượng và áp suất. [OB-001 browser edit]');
          await page.locator('#question-form button[type="submit"]').click();
          await page.waitForFunction(() => document.getElementById('notice')?.textContent.includes('Đã lưu câu hỏi'));
          await page.waitForFunction((title) => [...document.querySelectorAll('#questions tr')]
            .some(node => node.innerText.includes(title) && node.innerText.includes('v2')), %s);
        }""" % json.dumps(title))
        browser.run("""async () => {
          const row = page.locator('#questions tr').filter({hasText: %s});
          await row.getByRole('button', {name:'Sửa → phiên bản mới'}).click();
          await page.waitForFunction(() => document.getElementById('form-title')?.textContent.includes('tạo phiên bản 3'));
          await page.locator('#criteria .criterion').first().scrollIntoViewIfNeeded();
        }""" % json.dumps(title))
        reloaded = browser.eval("""() => ({
          formTitle: document.getElementById('form-title')?.textContent || '',
          prompt: document.getElementById('prompt')?.value || '',
          concepts: [...document.querySelectorAll('#criteria .criterion select[data-field="Khái niệm tiêu chí"]')].map(node => node.value),
          versions: [...document.querySelectorAll('#criteria .criterion input[data-field="Phiên bản ánh xạ"]')].map(node => node.value),
        })""")
        api_readback = browser.eval("""async () => {
          const response = await fetch(%s);
          const body = await response.json();
          return {status: response.status, rubric_version: body.rubric_version,
            concepts: (body.criteria || []).map(item => item.concept_id),
            mapping_versions: (body.criteria || []).map(item => item.mapping_version),
            reviewed: (body.criteria || []).map(item => Boolean(item.mapping_reviewed_by)),
          };
        }""" % json.dumps(f"/api/v1/questions/{question_id}"))
        screenshot = browser.screenshot("ob001-question-studio-reloaded")
        trace = browser.eval("() => window.__ob001Trace || []")
        result["initial"] = initial
        result["reloaded"] = reloaded
        result["api_readback"] = api_readback
        result["trace"] = trace
        result["screenshot"] = str(Path(screenshot).relative_to(ROOT)) if screenshot else None
        errors = browser.console_errors()
        result["console_errors"] = errors
        unexpected = [line for line in errors if not (
            ("/api/v1/session" in line and "401" in line)
            or "Content Security Policy directive 'style-src 'self'" in line
        )]
        result["unexpected_console_errors"] = unexpected
        result["checks"] = {
            "initial_mappings_rendered": initial["concepts"] == [CHEMISTRY, PRESSURE],
            "initial_versions_rendered": initial["versions"] == ["1", "1"],
            "save_version_rendered": "tạo phiên bản 3" in reloaded["formTitle"],
            "reloaded_mappings_rendered": reloaded["concepts"] == [CHEMISTRY, PRESSURE],
            "reloaded_versions_rendered": reloaded["versions"] == ["1", "1"],
            "prompt_edit_persisted": "OB-001 browser edit" in reloaded["prompt"],
            "api_readback_ok": api_readback["status"] == 200
            and api_readback["rubric_version"] == 2
            and api_readback["concepts"] == [CHEMISTRY, PRESSURE]
            and api_readback["mapping_versions"] == [1, 1]
            and all(api_readback["reviewed"]),
            "mutation_request_ok": any(item["method"] == "PUT" and item["status"] == 200 for item in trace),
            "followup_read_ok": any(item["method"] == "GET" and item["status"] == 200
                                     and item["path"].endswith(f"/questions/{question_id}") for item in trace),
            "no_unexpected_console_errors": not unexpected,
        }
        result["pass"] = all(result["checks"].values())
    finally:
        browser.close()
    (evidence_dir / "ob001-browser.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", action="store_true", help="required safety flag for synthetic local runtime")
    parser.add_argument(
        "--evidence-dir",
        type=Path,
        default=ROOT / "evidence/codex-boundary-008-20260917/OB-001-native",
    )
    args = parser.parse_args()
    if not args.local:
        parser.error("only --local is supported")
    evidence_dir = args.evidence_dir.resolve()
    evidence_dir.mkdir(parents=True, exist_ok=True)
    with pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        with psycopg.connect(dsn) as connection:
            connection.execute(
                "INSERT INTO curriculum_concepts VALUES(%s,%s,%s,%s,8) ON CONFLICT DO NOTHING",
                (TENANT, PRESSURE, "Pressure", "Physics"),
            )
        question = create_question(client, body=_question(), key="ob001-native-browser-question")
        with serve(app) as origin:
            result = _browser_journey(origin, question["id"], question["title"], evidence_dir)
            result["fixture"] = {
                "question_id": question["id"],
                "concepts": [CHEMISTRY, PRESSURE],
                "persisted_version": 2,
                "provenance": "boundary-008-original-synthetic-v1",
            }
            (evidence_dir / "ob001-browser.json").write_text(
                json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0 if result.get("pass") else 1


if __name__ == "__main__":
    raise SystemExit(main())
