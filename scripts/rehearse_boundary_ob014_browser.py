#!/usr/bin/env python3
"""Capture assignment availability on the shipped student exam surface.

The rehearsal uses one disposable synthetic assignment.  The browser first
reads it before its start time (questions are withheld), then the assignment
is opened and rendered through ``student_exam.html``.  The attempt deadline is
subsequently expired in the isolated database and browser-originated draft and
submit requests are checked for the explicit availability error.  A repeated
accepted idempotency key is also read back after expiry to prove the retry
exception.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

import psycopg

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.rehearse_accessibility import Browser  # noqa: E402
from tests.integration._assessment import create_assignment, create_question, submit  # noqa: E402
from tests.integration._data_harness import pg, serve  # noqa: E402
from tests.integration.conftest import login  # noqa: E402


def _trace_fetch() -> str:
    return """async () => {
      await page.evaluate(() => {
        window.__ob014Trace = [];
        const original = window.fetch;
        window.fetch = async (...args) => {
          const response = await original(...args);
          const raw = typeof args[0] === 'string' ? args[0] : args[0].url;
          if (raw.includes('/api/v1/')) window.__ob014Trace.push({
            method: args[1]?.method || 'GET',
            path: new URL(raw, location.href).pathname + new URL(raw, location.href).search,
            status: response.status,
          });
          return response;
        };
      });
    }"""


def _browser_fetch(browser: Browser, path: str, *, method: str = 'GET', body: dict | None = None,
                   csrf: str | None = None, key: str | None = None) -> dict[str, object]:
    payload = {
        'path': path,
        'method': method,
        'body': body,
        'csrf': csrf,
        'key': key,
    }
    script = """async () => {
      const input = %s;
      const session = input.csrf ? {csrf_token: input.csrf} : await fetch('/api/v1/session').then(r => r.json());
      const headers = {};
      if (input.body !== null) {
        headers['Content-Type'] = 'application/json';
        headers['X-CSRF-Token'] = session.csrf_token;
        headers['Idempotency-Key'] = input.key || crypto.randomUUID();
      }
      const response = await fetch('/api/v1' + input.path, {
        method: input.method,
        headers,
        body: input.body === null ? undefined : JSON.stringify(input.body),
      });
      const data = await response.json().catch(() => ({}));
      return {status: response.status, data};
    }""" % json.dumps(payload)
    return browser.eval(script)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--local', action='store_true', help='required safety flag for synthetic local runtime')
    parser.add_argument('--evidence-dir', type=Path,
                        default=ROOT / 'evidence/codex-boundary-008-20260917/OB-014-native')
    args = parser.parse_args()
    if not args.local:
        parser.error('only --local is supported')
    evidence_dir = args.evidence_dir.resolve()
    evidence_dir.mkdir(parents=True, exist_ok=True)

    with pg() as (client, app, dsn):
        login(client, 'teacher-khtn')
        question = create_question(client, key='ob014-native-browser-question')
        now = datetime.now(timezone.utc)
        assignment = create_assignment(
            client,
            question['id'],
            key='ob014-native-browser-assignment',
            # Leave enough margin for the browser login and first read to
            # exercise the pre-start branch deterministically.
            start_at=(now + timedelta(seconds=30)).isoformat(),
            due_date=(now + timedelta(hours=1)).isoformat(),
            time_limit_minutes=1,
        )
        assignment_id = assignment['id']
        question_id = question['id']
        with serve(app) as origin:
            session = f'boundary-ob014-{uuid4().hex[:10]}'
            browser = Browser(origin, session=session, artifact_dir=evidence_dir)
            result: dict[str, object] = {
                'environment': 'LOCAL_SYNTHETIC',
                'origin': origin,
                'session': session,
                'synthetic_only': True,
                'fixture': {
                    'assignment_id': assignment_id,
                    'question_id': question_id,
                    'provenance': 'boundary-008-original-synthetic-v1',
                },
                'checks': {},
                'limitations': [
                    'Disposable PostgreSQL and seeded synthetic identities only.',
                    'This proves the shipped student page and API availability fence, not production learner behavior.',
                ],
            }
            try:
                browser.open('/student_exam.html')
                browser.run("""async () => {
                  await page.waitForSelector('#account option[value="student-stu-001"]', {state:'attached'});
                  await page.locator('#account').selectOption('student-stu-001');
                  await page.locator('#login-button').click();
                  await page.waitForSelector('#workspace:not([hidden])');
                }""")
                browser.run(_trace_fetch())
                before = _browser_fetch(browser, '/student/assignments/' + assignment_id)
                before_render = browser.eval("""() => ({
                  assignment: document.querySelector('#assignment')?.value || null,
                  questionCount: document.querySelectorAll('#questions [data-question]').length,
                  empty: document.querySelector('#questions [data-empty]')?.textContent || '',
                })""")

                # Move the synthetic assignment into its start window, then
                # reload the real page so its shipped consumer renders it.
                with psycopg.connect(dsn) as connection:
                    connection.execute('UPDATE assignments SET start_at=clock_timestamp()-interval \'1 millisecond\' '
                                       'WHERE id=%s', (assignment_id,))
                browser.open('/student_exam.html')
                browser.run("""async () => {
                  await page.waitForSelector('#account option[value="student-stu-001"]', {state:'attached'});
                  await page.locator('#account').selectOption('student-stu-001');
                  await page.locator('#login-button').click();
                  await page.waitForSelector('#workspace:not([hidden])');
                  await page.waitForFunction((id) => document.querySelector('#assignment')?.value === id, %s);
                  await page.waitForSelector('#questions [data-question]');
                }""" % json.dumps(assignment_id))
                browser.run(_trace_fetch())
                opened_render = browser.eval("""() => ({
                  assignment: document.querySelector('#assignment')?.value || null,
                  questionCount: document.querySelectorAll('#questions [data-question]').length,
                  timer: document.querySelector('#attempt-time')?.textContent || '',
                })""")
                attempt_row = None
                with psycopg.connect(dsn) as connection:
                    attempt_row = connection.execute(
                        'SELECT started_at,deadline FROM assignment_attempts WHERE assignment_id=%s',
                        (assignment_id,),
                    ).fetchone()
                    connection.execute("UPDATE assignment_attempts SET deadline=clock_timestamp()-interval '1 millisecond' "
                                       'WHERE assignment_id=%s', (assignment_id,))

                # Exercise the same browser-originated endpoints used by
                # student_exam.js.  The session token is obtained on-page.
                csrf = browser.eval("""async () => (await fetch('/api/v1/session')).json().then(x => x.csrf_token)""")
                draft = _browser_fetch(
                    browser,
                    '/assignments/' + assignment_id + '/draft',
                    method='POST',
                    body={'question_id': question_id, 'draft_text': 'late browser draft'},
                    csrf=csrf,
                    key='ob014-browser-draft',
                )
                late_submit = _browser_fetch(
                    browser,
                    '/assignments/' + assignment_id + '/submit',
                    method='POST',
                    body={'question_id': question_id, 'answer_text': 'late browser answer',
                          'idempotency_key': 'ob014-browser-submit', 'response_duration_seconds': 1},
                    csrf=csrf,
                    key='ob014-browser-submit',
                )

                # Prove the idempotency exception using the test client to
                # create an accepted answer on a second assignment, then let
                # the browser retry that exact payload after expiry.
                login(client, 'teacher-khtn')
                retry_question = create_question(client, key='ob014-native-browser-retry-question')
                retry_assignment = create_assignment(client, retry_question['id'], key='ob014-native-browser-retry-assignment',
                                                      time_limit_minutes=1)
                login(client, 'student-stu-001')
                accepted = submit(client, retry_assignment['id'], retry_question['id'], 'accepted browser answer',
                                  key='ob014-browser-retry')
                if accepted.status_code != 201:
                    raise SystemExit(accepted.text)
                with psycopg.connect(dsn) as connection:
                    connection.execute("UPDATE assignment_attempts SET deadline=clock_timestamp()-interval '1 millisecond' "
                                       'WHERE assignment_id=%s', (retry_assignment['id'],))
                retry = _browser_fetch(
                    browser,
                    '/assignments/' + retry_assignment['id'] + '/submit',
                    method='POST',
                    body={'question_id': retry_question['id'], 'answer_text': 'accepted browser answer',
                          'idempotency_key': 'ob014-browser-retry', 'response_duration_seconds': 1},
                    csrf=csrf,
                    key='ob014-browser-retry',
                )
                screenshot = browser.screenshot('ob014-student-exam-availability')
                trace = browser.eval('() => window.__ob014Trace || []')
                errors = browser.console_errors()
                unexpected = [line for line in errors if not (
                    ('/api/v1/session' in line and '401' in line)
                    or "Content Security Policy directive 'style-src 'self'" in line
                    or '/api/v1/assessment-variants/assigned/' in line and '403' in line
                    or '/api/v1/assignments/' + assignment_id + '/draft' in line and '409' in line
                    or '/api/v1/assignments/' + assignment_id + '/submit' in line and '409' in line
                )]
                result.update({
                    'before_detail': before,
                    'before_render': before_render,
                    'opened_render': opened_render,
                    'attempt': {'started_at': str(attempt_row[0]), 'deadline': str(attempt_row[1])},
                    'draft_after_expiry': draft,
                    'submit_after_expiry': late_submit,
                    'accepted_before_retry': {'status': accepted.status_code},
                    'accepted_retry_after_expiry': retry,
                    'trace': trace,
                    'screenshot': str(Path(screenshot).relative_to(ROOT)) if screenshot else None,
                    'console_errors': errors,
                    'unexpected_console_errors': unexpected,
                    'network': browser.network(),
                })
                result['checks'] = {
                    'before_start_withholds_questions': before['status'] == 409 and
                    before['data'].get('error', {}).get('code') == 'ASSIGNMENT_NOT_STARTED' and
                    before_render['questionCount'] == 0,
                    'opened_page_renders_question': opened_render['assignment'] == assignment_id and
                    opened_render['questionCount'] == 1,
                    'attempt_started_once': attempt_row is not None,
                    'draft_expired': draft['status'] == 409 and
                    draft['data'].get('error', {}).get('code') == 'ASSIGNMENT_EXPIRED',
                    'submit_expired': late_submit['status'] == 409 and
                    late_submit['data'].get('error', {}).get('code') == 'ASSIGNMENT_EXPIRED',
                    'accepted_retry_replayed': accepted.status_code == 201 and
                    retry['status'] == 200 and retry['data'].get('replayed') is True,
                    'browser_requests_recorded': any(
                        item['method'] == 'POST' and item['status'] == 409 and '/draft' in item['path']
                        for item in trace
                    ) and any(
                        item['method'] == 'POST' and item['status'] == 409 and '/submit' in item['path']
                        for item in trace
                    ),
                    'no_unexpected_console_errors': not unexpected,
                }
                result['pass'] = all(result['checks'].values())
            finally:
                browser.close()
            (evidence_dir / 'ob014-browser.json').write_text(
                json.dumps(result, ensure_ascii=False, indent=2, default=str) + '\n', encoding='utf-8'
            )
            print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
            return 0 if result.get('pass') else 1


if __name__ == '__main__':
    raise SystemExit(main())
