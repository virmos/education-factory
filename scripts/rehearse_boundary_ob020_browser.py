#!/usr/bin/env python3
"""Capture current revision and export readback on the shipped teacher page."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.rehearse_accessibility import Browser  # noqa: E402
from tests.integration._assessment import CLASS_8A1  # noqa: E402
from tests.integration._data_harness import pg, serve  # noqa: E402
from tests.integration._data_q15 import _create, _download, _seed, _selections, _visible_text  # noqa: E402
from tests.integration.conftest import login  # noqa: E402
from khtn.application.exports import run_feedback_once  # noqa: E402


def _trace_fetch() -> str:
    return """async () => {
      await page.evaluate(() => {
        window.__ob020Trace = [];
        const original = window.fetch;
        window.fetch = async (...args) => {
          const response = await original(...args);
          const raw = typeof args[0] === 'string' ? args[0] : args[0].url;
          if (raw.includes('/api/v1/')) window.__ob020Trace.push({
            method: args[1]?.method || 'GET',
            path: new URL(raw, location.href).pathname + new URL(raw, location.href).search,
            status: response.status,
          });
          return response;
        };
      });
    }"""


def _read(browser: Browser, evaluation_id: str, bundle_id: str) -> dict[str, object]:
    payload = json.dumps({
        'class_id': str(CLASS_8A1),
        'evaluation_id': evaluation_id,
        'bundle_id': bundle_id,
    })
    return browser.eval(f"""async () => {{
      const ids = {payload};
      const queue = await fetch('/api/v1/evaluations/review-queue?class_id=' + ids.class_id + '&limit=50');
      const bundle = await fetch('/api/v1/feedback-exports/' + ids.bundle_id);
      const queueData = await queue.json();
      const bundleData = await bundle.json();
      const row = queueData.items.find(item => item.id === ids.evaluation_id);
      return {{queue_status: queue.status, bundle_status: bundle.status,
        queue_revision: row?.evidence_revision || null, bundle_state: bundleData.state || null,
        rendered_card: Boolean(document.querySelector(`[data-evaluation="${{ids.evaluation_id}}"]`))}};
    }}""")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--local', action='store_true', help='required safety flag for synthetic local runtime')
    parser.add_argument('--evidence-dir', type=Path,
                        default=ROOT / 'evidence/codex-boundary-008-20260917/OB-020-native')
    args = parser.parse_args()
    if not args.local:
        parser.error('only --local is supported')
    evidence_dir = args.evidence_dir.resolve()
    evidence_dir.mkdir(parents=True, exist_ok=True)

    with pg() as (client, app, _dsn):
        login(client, 'teacher-khtn')
        seed = _seed(client, app, _dsn, 'ob020-native-browser', count=1, approve=1,
                     feedbacks=['Bản nhận xét hiện hành sau khi rà soát.'])
        created = _create(client, seed['assignment_id'], _selections(seed, [0]), 'csv',
                          'ob020-native-browser-export')
        if created.status_code != 202:
            raise SystemExit(created.text)
        bundle_id = created.json()['id']
        worker = run_feedback_once(app.state.db, app.state.settings,
                                   __import__('tests.integration._assessment', fromlist=['TENANT']).TENANT)
        if not worker or worker.get('state') != 'READY':
            raise SystemExit(json.dumps(worker, default=str))
        raw = _download(client, bundle_id, 'csv')
        (evidence_dir / 'feedback.csv').write_bytes(raw)
        visible = _visible_text(raw, 'csv')

        with serve(app) as origin:
            session = f'boundary-ob020-{uuid4().hex[:10]}'
            browser = Browser(origin, session=session, artifact_dir=evidence_dir)
            result: dict[str, object] = {
                'environment': 'LOCAL_SYNTHETIC',
                'origin': origin,
                'session': session,
                'synthetic_only': True,
                'fixture': {'evaluation_id': seed['evaluations'][0], 'bundle_id': bundle_id,
                            'provenance': 'boundary-008-original-synthetic-v1'},
                'checks': {},
                'limitations': ['Disposable PostgreSQL and seeded synthetic identities only.',
                                'This proves teacher review and export readback on the shipped surface, not production use.'],
            }
            try:
                browser.open('/teacher_review.html')
                browser.run("""async () => {
                  await page.waitForSelector('#account option[value="teacher-khtn"]', {state:'attached'});
                  await page.locator('#account').selectOption('teacher-khtn');
                  await page.locator('#login-button').click();
                  await page.waitForSelector('#workspace:not([hidden])');
                  await page.waitForSelector('#queue .card');
                }""")
                browser.run(_trace_fetch())
                readback = _read(browser, seed['evaluations'][0], bundle_id)
                rendered = browser.eval("() => document.querySelector('#queue')?.innerText || ''")
                screenshot = browser.screenshot('ob020-teacher-review-current')
                trace = browser.eval('() => window.__ob020Trace || []')
                errors = browser.console_errors()
                unexpected = [line for line in errors if not (
                    ('/api/v1/session' in line and '401' in line)
                    or "Content Security Policy directive 'style-src 'self'" in line
                )]
                result.update({
                    'readback': readback,
                    'rendered_contains_current': seed['evaluations'][0] in rendered,
                    'visible_csv_contains_feedback': 'Bản nhận xét hiện hành' in visible,
                    'trace': trace,
                    'network': browser.network(),
                    'console_errors': errors,
                    'unexpected_console_errors': unexpected,
                    'screenshot': str(Path(screenshot).relative_to(ROOT)) if screenshot else None,
                })
                result['checks'] = {
                    'queue_current_revision': readback['queue_status'] == 200 and readback['queue_revision'] == 2,
                    'export_ready': readback['bundle_status'] == 200 and readback['bundle_state'] == 'READY',
                    'teacher_card_rendered': readback['rendered_card'],
                    'csv_current_feedback': result['visible_csv_contains_feedback'],
                    'no_unexpected_console_errors': not unexpected,
                }
                result['pass'] = all(result['checks'].values())
            finally:
                browser.close()
            (evidence_dir / 'ob020-browser.json').write_text(
                json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'
            )
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0 if result.get('pass') else 1


if __name__ == '__main__':
    raise SystemExit(main())
