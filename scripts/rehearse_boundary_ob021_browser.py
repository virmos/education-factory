#!/usr/bin/env python3
"""Capture scoped graph readback and malformed-input rejection in the browser."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.rehearse_accessibility import Browser  # noqa: E402
from tests.integration._data_harness import pg, serve  # noqa: E402
from tests.integration.conftest import login  # noqa: E402


def _trace_fetch() -> str:
    return """async () => {
      await page.evaluate(() => {
        window.__ob021Trace = [];
        const original = window.fetch;
        window.fetch = async (...args) => {
          const response = await original(...args);
          const raw = typeof args[0] === 'string' ? args[0] : args[0].url;
          if (raw.includes('/api/v1/')) window.__ob021Trace.push({
            method: args[1]?.method || 'GET',
            path: new URL(raw, location.href).pathname + new URL(raw, location.href).search,
            status: response.status,
          });
          return response;
        };
      });
    }"""


def _read_and_reject(browser: Browser, first: str, second: str) -> dict[str, object]:
    payload = json.dumps({'first': first, 'second': second})
    return browser.eval(f"""async () => {{
      const ids = {payload};
      const session = await fetch('/api/v1/session').then(r => r.json());
      const graph = await fetch('/api/v1/curriculum-graph');
      const view = await graph.json();
      const rejected = await fetch('/api/v1/curriculum-graph', {{
        method: 'PUT',
        headers: {{'Content-Type': 'application/json', 'X-CSRF-Token': session.csrf_token,
                  'Idempotency-Key': 'ob021-browser-malformed'}},
        body: JSON.stringify({{expected_revision: view.revision,
          edges: [[ids.first, "OB021'; DROP TABLE curriculum_concepts;--"]],
          source_ref: {{fixture: 'ob021-browser-injection'}}}}),
      }});
      const rejectedData = await rejected.json();
      return {{graph_status: graph.status, graph_nodes: view.nodes.length,
        rejected_status: rejected.status, rejected_code: rejectedData.error?.code || null,
        graph_revision: view.revision}};
    }}""")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--local', action='store_true', help='required safety flag for synthetic local runtime')
    parser.add_argument('--evidence-dir', type=Path,
                        default=ROOT / 'evidence/codex-boundary-008-20260917/OB-021-native')
    args = parser.parse_args()
    if not args.local:
        parser.error('only --local is supported')
    evidence_dir = args.evidence_dir.resolve()
    evidence_dir.mkdir(parents=True, exist_ok=True)

    with pg() as (client, app, _dsn):
        login(client, 'teacher-khtn')
        before = client.get('/api/v1/curriculum-graph')
        if before.status_code != 200:
            raise SystemExit(before.text)
        first, second = before.json()['nodes'][:2]
        with serve(app) as origin:
            session = f'boundary-ob021-{uuid4().hex[:10]}'
            browser = Browser(origin, session=session, artifact_dir=evidence_dir)
            result: dict[str, object] = {
                'environment': 'LOCAL_SYNTHETIC',
                'origin': origin,
                'session': session,
                'synthetic_only': True,
                'fixture': {'provenance': 'boundary-008-original-synthetic-v1',
                            'graph_nodes': [first, second]},
                'checks': {},
                'limitations': ['Disposable PostgreSQL and seeded synthetic identities only.',
                                'This proves the browser graph consumer and API input fence, not production use.'],
            }
            try:
                browser.open('/')
                browser.run("""async () => {
                  await page.waitForSelector('#account option[value="teacher-khtn"]', {state:'attached'});
                  await page.locator('#account').selectOption('teacher-khtn');
                  await page.locator('#login-form button[type="submit"]').click();
                  await page.waitForSelector('#workspace:not([hidden])');
                  await page.waitForSelector('#curriculum-workspace #curriculum-body');
                }""")
                browser.run(_trace_fetch())
                readback = _read_and_reject(browser, first, second)
                browser.run("""async () => {
                  await page.locator('#curriculum-workspace').scrollIntoViewIfNeeded();
                  return true;
                }""")
                rendered = browser.eval("() => document.querySelector('#curriculum-body')?.innerText || ''")
                screenshot = browser.screenshot('ob021-curriculum-scoped-input')
                trace = browser.eval('() => window.__ob021Trace || []')
                errors = browser.console_errors()
                unexpected = [line for line in errors if not (
                    ('/api/v1/session' in line and '401' in line)
                    or ('/api/v1/curriculum-graph' in line and '422' in line)
                    or "Content Security Policy directive 'style-src 'self'" in line
                )]
                result.update({
                    'readback': readback,
                    'rendered_curriculum': bool(rendered),
                    'trace': trace,
                    'network': browser.network(),
                    'console_errors': errors,
                    'unexpected_console_errors': unexpected,
                    'screenshot': str(Path(screenshot).relative_to(ROOT)) if screenshot else None,
                })
                result['checks'] = {
                    'graph_read_ok': readback['graph_status'] == 200 and readback['graph_nodes'] >= 2,
                    'malformed_input_rejected': readback['rejected_status'] == 422
                    and readback['rejected_code'] == 'GRAPH_ENDPOINT_INVALID',
                    'curriculum_rendered': result['rendered_curriculum'],
                    'no_unexpected_console_errors': not unexpected,
                }
                result['pass'] = all(result['checks'].values())
            finally:
                browser.close()
            (evidence_dir / 'ob021-browser.json').write_text(
                json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'
            )
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0 if result.get('pass') else 1


if __name__ == '__main__':
    raise SystemExit(main())
