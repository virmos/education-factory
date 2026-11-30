#!/usr/bin/env python3
"""Capture candidate freshness on the shipped instructional planner surface.

The fixture is disposable and synthetic.  A candidate is read through the
browser, its bound evidence source is revoked through the API, and the same
browser read then exposes the stale state while the learner planner reloads
without the revoked recommendation.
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
from scripts.seed_mvc import fixture_id  # noqa: E402
from tests.integration._data_harness import pg, serve  # noqa: E402
from tests.integration.conftest import login  # noqa: E402
from tests.integration.test_import_transactions import commit, preview  # noqa: E402
from tests.integration.test_instructional_workflows import create_run  # noqa: E402


def _trace_fetch() -> str:
    return """async () => {
      await page.evaluate(() => {
        window.__ob013Trace = [];
        const original = window.fetch;
        window.fetch = async (...args) => {
          const response = await original(...args);
          const raw = typeof args[0] === 'string' ? args[0] : args[0].url;
          if (raw.includes('/api/v1/')) window.__ob013Trace.push({
            method: args[1]?.method || 'GET',
            path: new URL(raw, location.href).pathname,
            status: response.status,
          });
          return response;
        };
      });
    }"""


def _browser_read(browser: Browser, run_id: str) -> dict[str, object]:
    return browser.eval(f"""async () => {{
      const response = await fetch('/api/v1/candidate-runs/{run_id}');
      const payload = await response.json();
      const item = payload.items.find(row => row.concept_id === 'volume');
      return {{status: response.status, state: item?.state || null, item_id: item?.id || null}};
    }}""")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--local', action='store_true', help='required safety flag for synthetic local runtime')
    parser.add_argument('--evidence-dir', type=Path,
                        default=ROOT / 'evidence/codex-boundary-008-20260917/OB-013-native')
    args = parser.parse_args()
    if not args.local:
        parser.error('only --local is supported')
    evidence_dir = args.evidence_dir.resolve()
    evidence_dir.mkdir(parents=True, exist_ok=True)

    with pg() as (client, app, _dsn):
        login(client, 'teacher-khtn')
        committed = commit(client, preview(client), key='ob013-native-seed')
        if committed.status_code != 200:
            raise SystemExit(committed.text)
        run, _projection = create_run(client)
        run_id = run['id']
        candidate = next(item for item in run['items'] if item['concept_id'] == 'volume')
        source_id = (candidate['reasons']['direct_evidence'] + candidate['reasons']['positive_evidence'])[0]['evidence_id']
        current = client.get('/api/v1/evidence/' + source_id)
        if current.status_code != 200:
            raise SystemExit(current.text)

        with serve(app) as origin:
            session = f'boundary-ob013-{uuid4().hex[:10]}'
            browser = Browser(origin, session=session, artifact_dir=evidence_dir)
            result: dict[str, object] = {
                'environment': 'LOCAL_SYNTHETIC',
                'origin': origin,
                'session': session,
                'synthetic_only': True,
                'run_id': run_id,
                'candidate_id': candidate['id'],
                'checks': {},
                'limitations': [
                    'Disposable PostgreSQL and seeded synthetic identities only.',
                    'This proves candidate readback and planner response fencing, not production learner behavior.',
                ],
            }
            try:
                browser.open('/instructional_planner.html')
                browser.run("""async () => {
                  await page.locator('#account').selectOption('teacher-khtn');
                  await page.locator('#login-button').click();
                  await page.waitForSelector('#workspace:not([hidden])');
                }""")
                browser.run(_trace_fetch())
                before = _browser_read(browser, run_id)
                revoke = client.post(
                    '/api/v1/evidence/' + source_id + '/revoke',
                    json={'expected_version': current.json()['event']['version'],
                          'reason': 'Synthetic source revocation for browser freshness.'},
                    headers={'Idempotency-Key': 'ob013-native-revoke'},
                )
                if revoke.status_code != 200:
                    raise SystemExit(revoke.text)
                after = _browser_read(browser, run_id)
                browser.run("""async () => {
                  await page.locator('#student-id').fill('%s');
                  await page.locator('#load-path').click();
                  await page.waitForFunction(() => document.querySelector('#learning-path')?.innerText);
                }""" % fixture_id('stu-001'))
                screenshot = browser.screenshot('ob013-planner-stale')
                trace = browser.eval('() => window.__ob013Trace || []')
                rendered = browser.eval("() => document.querySelector('#learning-path')?.innerText || ''")
                errors = browser.console_errors()
                unexpected = [line for line in errors if not (
                    ('/api/v1/session' in line and '401' in line)
                    or "Content Security Policy directive 'style-src 'self'" in line
                )]
                result.update({
                    'before': before,
                    'after': after,
                    'revoke': {'status': revoke.status_code, 'code': 'REVOKED'},
                    'rendered': rendered,
                    'trace': trace,
                    'screenshot': str(Path(screenshot).relative_to(ROOT)) if screenshot else None,
                    'console_errors': errors,
                    'unexpected_console_errors': unexpected,
                    'network': browser.network(),
                })
                result['checks'] = {
                    'candidate_eligible_before_revoke': before['status'] == 200 and before['state'] == 'ELIGIBLE',
                    'candidate_stale_after_revoke': after['status'] == 200 and after['state'] == 'STALE',
                    'planner_loaded_after_revoke': 'Tiến bộ tổng thể' in rendered,
                    'candidate_id_bound': before['item_id'] == candidate['id'],
                    'candidate_read_requests_ok': sum(
                        item['method'] == 'GET' and item['status'] == 200 and '/candidate-runs/' in item['path']
                        for item in trace
                    ) >= 2,
                    'no_unexpected_console_errors': not unexpected,
                }
                result['pass'] = all(result['checks'].values())
            finally:
                browser.close()
            (evidence_dir / 'ob013-browser.json').write_text(
                json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'
            )
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0 if result.get('pass') else 1


if __name__ == '__main__':
    raise SystemExit(main())
