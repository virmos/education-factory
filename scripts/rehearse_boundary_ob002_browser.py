#!/usr/bin/env python3
"""Capture the OB-002 unknown-evidence state on the real planner page.

This is a disposable local rehearsal.  It uses the shipped application,
fixture identities, and the actual browser route; it does not claim a live or
production learner result.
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
from scripts.seed_mvc import fixture_id  # noqa: E402
from tests.integration._assessment import TENANT  # noqa: E402
from tests.integration._data_harness import pg, serve  # noqa: E402


def _seed_missing(dsn: str) -> str:
    concept = 'KHTN8.CHEM.MASS_CONSERVATION'
    learner = fixture_id('stu-001')
    with psycopg.connect(dsn) as connection:
        connection.execute(
            """INSERT INTO student_mastery_states(
                   tenant_id,student_id,concept_id,mastery_score,evidence_band,
                   observed_attempts,successful_attempts,projection_version)
               VALUES(%s,%s,%s,NULL,'UNKNOWN',0,0,'trusted-v2')
               ON CONFLICT (tenant_id,student_id,concept_id) DO UPDATE SET
                   mastery_score=NULL,evidence_band='UNKNOWN',observed_attempts=0,
                   successful_attempts=0,projection_version='trusted-v2'""",
            (TENANT, learner, concept),
        )
    return learner


def rehearse(origin: str, learner: str, evidence_dir: Path) -> dict[str, object]:
    evidence_dir.mkdir(parents=True, exist_ok=True)
    session = f'boundary-ob002-{uuid4().hex[:10]}'
    browser = Browser(origin, session=session, artifact_dir=evidence_dir)
    result: dict[str, object] = {
        'environment': 'LOCAL_SYNTHETIC',
        'origin': origin,
        'session': session,
        'synthetic_only': True,
        'checks': {},
        'limitations': [
            'Disposable PostgreSQL and seeded synthetic identities only.',
            'This proves the planner rendering boundary, not production learner evidence.',
        ],
    }
    try:
        browser.open('/instructional_planner.html')
        browser.run("""async () => {
          await page.locator('#account').selectOption('teacher-khtn');
          await page.locator('#login-button').click();
          await page.waitForSelector('#workspace:not([hidden])');
          await page.evaluate(() => {
            window.__ob002Trace = [];
            const original = window.fetch;
            window.fetch = async (...args) => {
              const response = await original(...args);
              const raw = typeof args[0] === 'string' ? args[0] : args[0].url;
              if (raw.includes('/api/v1/')) window.__ob002Trace.push({
                method: args[1]?.method || 'GET',
                path: new URL(raw, location.href).pathname,
                status: response.status,
              });
              return response;
            };
          });
        }""")
        browser.run(f"""async () => {{
          await page.locator('#student-id').fill('{learner}');
          await page.locator('#load-path').click();
          await page.waitForFunction(() => document.querySelector('#learning-path')?.innerText.includes('Chưa có bằng chứng'));
        }}""")
        rendered = browser.eval("""() => ({
          text: document.querySelector('#learning-path')?.innerText || '',
          overall: document.querySelector('#learning-path p')?.innerText || '',
        })""")
        result['rendered'] = rendered
        trace = browser.eval('() => window.__ob002Trace || []')
        result['trace'] = trace
        screenshot = browser.screenshot('ob002-instructional-planner')
        if screenshot:
            result['screenshot'] = str(Path(screenshot).relative_to(ROOT))
        errors = browser.console_errors()
        result['console_errors'] = errors
        expected = [line for line in errors if (
            ('/api/v1/session' in line and '401' in line)
            or "Content Security Policy directive 'style-src 'self'" in line
        )]
        result['unexpected_console_errors'] = [line for line in errors if line not in expected]
        result['checks'] = {
            'unknown_message_rendered': 'Chưa có bằng chứng' in rendered['text'],
            'zero_progress_not_fabricated': '0%' not in rendered['overall'],
            'learning_path_request_ok': any(
                item['method'] == 'GET' and item['status'] == 200
                and '/analytics/student/' in item['path'] and item['path'].endswith('/learning-path')
                for item in trace
            ),
            'no_unexpected_console_errors': not result['unexpected_console_errors'],
        }
        result['pass'] = all(result['checks'].values())
    finally:
        browser.close()
    output = evidence_dir / 'ob002-browser.json'
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--local', action='store_true', help='required safety flag for synthetic local runtime')
    parser.add_argument('--evidence-dir', type=Path,
                        default=ROOT / 'evidence/codex-boundary-008-20260917/OB-002-native')
    args = parser.parse_args()
    if not args.local:
        parser.error('only --local is supported')
    with pg() as (_client, _app, dsn):
        learner = _seed_missing(dsn)
        with serve(_app) as origin:
            result = rehearse(origin, learner, args.evidence_dir.resolve())
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get('pass') else 1


if __name__ == '__main__':
    raise SystemExit(main())
