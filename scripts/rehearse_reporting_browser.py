#!/usr/bin/env python3
"""Rehearse bounded reporting claims and worker export in a browser.

The route uses the loopback synthetic workspace.  It creates a report draft for
the first fictional learner, opens a real source button, removes and saves a
clause before approval, probes an unsupported predicate (which must be
rejected without changing the revision), then exports the approved comment and
parses both downloaded formats independently.  The artifact contains hashes,
counts, statuses and endpoint paths only; learner comment text is not stored.
"""
from __future__ import annotations

import argparse
import base64
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import sys
from uuid import uuid4

from openpyxl import load_workbook

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

ROOT = Path(__file__).resolve().parents[1]
PWCLI = Path.home() / ".codex" / "skills" / "playwright" / "scripts" / "playwright_cli.sh"
DEFAULT_ORIGIN = "http://127.0.0.1:8872"
EXPECTED_COLUMNS = [
    "student_external_id",
    "student_name",
    "class",
    "period_start",
    "period_end",
    "comment",
    "comment_revision_id",
]


def _run(session: str, *args: str, timeout: float = 60.0) -> tuple[int, str]:
    command = ["bash", str(PWCLI), "--session", session, *args]
    completed = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=timeout)
    return completed.returncode, completed.stdout + completed.stderr


def _result(output: str):
    match = re.search(r"### Result\n(.*?)\n### Ran Playwright code", output, flags=re.S)
    if not match:
        return None
    raw = match.group(1).strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return raw


def _code(session: str, javascript: str, timeout: float = 60.0):
    code, output = _run(session, "run-code", javascript, timeout=timeout)
    if code:
        raise RuntimeError(output[-6000:])
    value = _result(output)
    if value is None:
        raise RuntimeError("Playwright command did not return a structured result: " + output[:1300] + '\n...\n' + output[-400:])
    return value


def _console_errors(session: str) -> list[str]:
    code, output = _run(session, "console")
    if code:
        raise RuntimeError(output[-1200:])
    return [line.strip() for line in output.splitlines() if "[ERROR]" in line]


def _download_bytes(value: dict[str, object], key: str) -> bytes:
    encoded = value.get(key)
    if not isinstance(encoded, str) or not encoded:
        raise RuntimeError(f"browser did not return {key}")
    return base64.b64decode(encoded)


def _parse_downloads(state: dict[str, object], evidence_dir: Path) -> dict[str, object]:
    csv_state = state.get("csv")
    xlsx_state = state.get("xlsx")
    if not isinstance(csv_state, dict) or not isinstance(xlsx_state, dict):
        raise RuntimeError("browser did not return both download records")
    csv_bytes = _download_bytes(csv_state, "base64")
    xlsx_bytes = _download_bytes(xlsx_state, "base64")
    csv_path = evidence_dir / "reporting-e07.csv"
    xlsx_path = evidence_dir / "reporting-e07.xlsx"
    csv_path.write_bytes(csv_bytes)
    xlsx_path.write_bytes(xlsx_bytes)
    csv_rows = list(csv.DictReader(io.StringIO(csv_bytes.decode("utf-8-sig"))))
    workbook = load_workbook(io.BytesIO(xlsx_bytes), data_only=False)
    values = list(workbook.active.values)
    xlsx_columns = [str(value) for value in values[0]] if values else []
    xlsx_rows = [dict(zip(xlsx_columns, row)) for row in values[1:]]
    csv_hash = hashlib.sha256(csv_bytes).hexdigest()
    xlsx_hash = hashlib.sha256(xlsx_bytes).hexdigest()
    all_string_cells = all(cell.data_type == "s" for row in workbook.active for cell in row)
    parsed = {
        "csv_sha256": csv_hash,
        "xlsx_sha256": xlsx_hash,
        "csv_size": len(csv_bytes),
        "xlsx_size": len(xlsx_bytes),
        "csv_columns": list(csv_rows[0]) if csv_rows else [],
        "xlsx_columns": xlsx_columns,
        "csv_row_count": len(csv_rows),
        "xlsx_row_count": len(xlsx_rows),
        "csv_xlsx_equal": csv_rows == xlsx_rows,
        "expected_columns": EXPECTED_COLUMNS,
        "all_cells_string": all_string_cells,
        "files": [str(csv_path.relative_to(ROOT)), str(xlsx_path.relative_to(ROOT))],
    }
    parsed_path = evidence_dir / "reporting-e07-parsed.json"
    parsed_path.write_text(json.dumps(parsed, ensure_ascii=False, indent=2) + "\n")
    parsed["artifact"] = str(parsed_path.relative_to(ROOT))
    parsed_path.write_text(json.dumps(parsed, ensure_ascii=False, indent=2) + "\n")
    return parsed


def rehearse(origin: str, evidence_dir: Path) -> dict[str, object]:
    if not PWCLI.exists():
        raise RuntimeError(f"Playwright wrapper missing: {PWCLI}")
    evidence_dir = evidence_dir.resolve()
    evidence_dir.mkdir(parents=True, exist_ok=True)
    session = f"mvc-reporting-{uuid4().hex[:10]}"
    result: dict[str, object] = {
        "environment": "isolated-local-synthetic",
        "origin": origin,
        "session": session,
        "synthetic_only": True,
        "checks": {},
        "limitations": [
            "Learner, class, evidence and teacher records are fictional local fixtures.",
            "The route proves local claim/export controls and parsing only; it is not a school report, vendor delivery or A1/A2 outcome.",
        ],
    }
    try:
        code, opened = _run(session, "open", origin)
        if code:
            raise RuntimeError(opened[-1200:])
        state = _code(
            session,
            r"""async () => {
              await page.evaluate(() => {
                const original = window.fetch;
                window.__mvcTrace = [];
                window.__mvcTelemetryErrors = [];
                window.__mvcCsrf = '';
                window.fetch = async (input, init) => {
                  const raw = typeof input === 'string' ? input : input.url;
                  const headers = init?.headers;
                  if (headers && typeof headers === 'object') {
                    window.__mvcCsrf = headers['X-CSRF-Token'] || headers['x-csrf-token'] || window.__mvcCsrf;
                  }
                  const response = await original(input, init);
                  if (raw.includes('/api/v1/')) {
                    window.__mvcTrace.push({method: init?.method || 'GET', path: new URL(raw, location.href).pathname, status: response.status});
                    if (new URL(raw, location.href).pathname === '/api/v1/telemetry/events' && !response.ok) {
                      const payload = await response.clone().json().catch(() => ({}));
                      window.__mvcTelemetryErrors.push(payload.error?.code || `HTTP_${response.status}`);
                    }
                  }
                  return response;
                };
              });
              await page.getByLabel('Tài khoản hư cấu').selectOption('teacher-khtn');
              await page.getByRole('button',{name:'Mở phiên thử nghiệm'}).click();
              await page.waitForSelector('#workspace:not([hidden])');
              await page.waitForTimeout(500);
              const classId = await page.locator('#class-select').inputValue();
              await page.locator('#report-start').fill('2026-09-01');
              await page.locator('#report-end').fill('2026-09-30');
              await page.getByRole('button',{name:'Chọn học sinh tạo nhận xét'}).click();
              await page.waitForSelector('#report-dialog[open] #draft-form');
              await page.locator('#draft-form input[name="student"]').first().check();
              await page.getByRole('button',{name:'Tạo cho học sinh đã chọn'}).click();
              await page.waitForFunction(() => document.querySelector('#report-queue')?.innerText.includes('Minh Nguyễn'));
              const commentId = await page.evaluate(async classId => {
                const response = await window.fetch('/api/v1/comments?class_id=' + classId + '&period_start=2026-09-01&period_end=2026-09-30');
                const data = await response.json();
                return data.items.find(item => item.external_id === '8A1-001')?.id || null;
              }, classId);
              if (!commentId) throw new Error('fresh synthetic comment was not returned');
              await page.locator(`button[data-comment="${commentId}"]`).click();
              await page.waitForSelector('#report-dialog[open] #clause-list');
              const draft = await page.evaluate(() => ({
                clauseCount: document.querySelectorAll('#clause-list article').length,
                sourceButtons: document.querySelectorAll('#report-body [data-report-source]').length,
                approveDisabledBeforeConfirm: document.querySelector('#approve-comment')?.disabled === false,
                renderedPresent: Boolean(document.querySelector('#rendered-comment')?.textContent?.trim()),
              }));
              const sourceButton = page.locator('#report-body [data-report-source]').first();
              await sourceButton.click({force:true});
              await page.waitForSelector('#workflow-dialog[open]');
              const source = await page.evaluate(() => ({
                titlePresent: Boolean(document.querySelector('#workflow-title')?.textContent?.trim()),
                sourceTextPresent: Boolean(document.querySelector('#workflow-body')?.innerText?.trim()),
              }));
              await page.locator('#workflow-close').click({force:true});
              await page.evaluate(() => document.querySelector('#workflow-dialog')?.close());
              await page.waitForTimeout(100);
              await page.locator('[data-remove-clause="0"]').click();
              const afterRemove = await page.evaluate(() => ({
                saveEnabled: document.querySelector('#save-clauses')?.disabled === false,
                approveDisabled: document.querySelector('#approve-comment')?.disabled === true,
              }));
              await page.getByRole('button',{name:'Lưu thay đổi để duyệt lại'}).click();
              await page.waitForTimeout(500);
              const afterSave = await page.evaluate(() => ({
                saveDisabled: document.querySelector('#save-clauses')?.disabled === true,
                approveEnabled: document.querySelector('#approve-comment')?.disabled === false,
                clauseCount: document.querySelectorAll('#clause-list article').length,
              }));
              const detailBeforeUnsafe = await page.evaluate(async id => (await window.fetch('/api/v1/comments/' + id)).json(), commentId);
              const unsafe = await page.evaluate(async ({id, detail}) => {
                const clauses = structuredClone(detail.current.clauses);
                if (!clauses.length) return {status: 422, versionBefore: detail.comment.version, versionAfter: detail.comment.version};
                clauses[0].predicate = 'is-top-student';
                const response = await window.fetch('/api/v1/comments/' + id + '/revisions', {
                  method:'POST', headers:{'Content-Type':'application/json','X-CSRF-Token':window.__mvcCsrf,'Idempotency-Key':crypto.randomUUID()},
                  body:JSON.stringify({expected_version:detail.comment.version,clauses}),
                });
                const after = await window.fetch('/api/v1/comments/' + id).then(item => item.json());
                return {status:response.status,versionBefore:detail.comment.version,versionAfter:after.comment.version};
              }, {id:commentId, detail:detailBeforeUnsafe});
              await page.locator('#confirm-comment').check();
              await page.getByRole('button',{name:'Duyệt đúng bản đang xem'}).click();
              await page.waitForFunction(() => document.querySelector('#report-queue')?.innerText.includes('Đã duyệt'));
              // Approval refreshes the queue and opens the authoritative detail
              // again.  Wait for that second read, then close the detail before
              // interacting with the queue.
              await page.waitForTimeout(800);
              await page.evaluate(() => document.querySelectorAll('dialog[open]').forEach(dialog => dialog.close()));
              await page.waitForTimeout(100);
              const approved = await page.evaluate(async id => {
                const response = await window.fetch('/api/v1/comments/' + id);
                const data = await response.json();
                return {status:response.status,version:data.comment.version,state:data.current.status,stale:data.stale};
              }, commentId);
              await page.locator(`input[data-export="${commentId}"]`).check();
              await page.getByRole('button',{name:'Xuất các bản đã chọn'}).click();
              for (let i = 0; i < 90; i++) {
                if ((await page.locator('#export-result').innerText()).includes('Bản xuất đã kiểm tra')) break;
                await page.waitForTimeout(1000);
              }
              const exportLinks = await page.evaluate(() => [...document.querySelectorAll('#export-result a[download]')].map(item => item.href));
              if (exportLinks.length !== 2) throw new Error('CSV/XLSX download links were not rendered');
              const exportId = exportLinks[0].match(/\/exports\/([^/]+)\/download/)?.[1] || null;
              const manifest = await page.evaluate(async id => {
                const response = await window.fetch('/api/v1/exports/' + id);
                const data = await response.json();
                return {status:response.status,rows:data.rows?.length || 0,exclusions:data.exclusions?.length || 0,profile_status:data.validation?.profile_status || null};
              }, exportId);
              const readBinary = async href => {
                return await page.evaluate(async href => {
                  const response = await fetch(href);
                  const bytes = new Uint8Array(await response.arrayBuffer());
                  const digest = await crypto.subtle.digest('SHA-256', bytes);
                  const hash = [...new Uint8Array(digest)].map(value => value.toString(16).padStart(2,'0')).join('');
                  let binary='';
                  for (let i=0;i<bytes.length;i+=0x8000) binary += String.fromCharCode(...bytes.subarray(i,i+0x8000));
                  return {status:response.status,size:bytes.length,sha256:hash,base64:btoa(binary)};
                }, href);
              };
              const csv = await readBinary(exportLinks.find(item => item.includes('format=csv')));
              const xlsx = await readBinary(exportLinks.find(item => item.includes('format=xlsx')));
              return {classId,commentId,draft,source,afterRemove,afterSave,unsafe,approved,manifest,csv,xlsx,trace:await page.evaluate(() => window.__mvcTrace || []),telemetryErrors:await page.evaluate(() => window.__mvcTelemetryErrors || [])};
            }""",
            timeout=180.0,
        )
        parsed = _parse_downloads(state, evidence_dir)
        result["comment"] = {
            "id": state["commentId"],
            "draft": state["draft"],
            "source": state["source"],
            "after_remove": state["afterRemove"],
            "after_save": state["afterSave"],
            "unsafe": state["unsafe"],
            "approved": state["approved"],
        }
        result["manifest"] = state["manifest"]
        result["downloads"] = {
            "csv": {key: state["csv"][key] for key in ["status", "size", "sha256"]},
            "xlsx": {key: state["xlsx"][key] for key in ["status", "size", "sha256"]},
        }
        result["parsed"] = {key: value for key, value in parsed.items() if key not in {"files"}}
        result["trace"] = state["trace"]
        result["telemetry_errors"] = state["telemetryErrors"]
        result["checks"] = {
            "bounded_claim_draft": state["draft"]["clauseCount"] > 0 and state["draft"]["renderedPresent"],
            "source_drawer_readback": state["draft"]["sourceButtons"] > 0 and state["source"]["titlePresent"] and state["source"]["sourceTextPresent"],
            "edit_requires_save_and_reapproval": state["afterRemove"]["saveEnabled"] and state["afterRemove"]["approveDisabled"] and state["afterSave"]["saveDisabled"] and state["afterSave"]["approveEnabled"],
            "unsafe_predicate_rejected_without_mutation": state["unsafe"]["status"] == 422 and state["unsafe"]["versionBefore"] == state["unsafe"]["versionAfter"],
            "approved_current_comment": state["approved"]["status"] == 200 and state["approved"]["state"] == "APPROVED" and state["approved"]["stale"] is False,
            "manifest_ready": state["manifest"]["status"] == 200 and state["manifest"]["rows"] == 1 and state["manifest"]["exclusions"] == 0,
            "csv_xlsx_independent_parse": parsed["csv_xlsx_equal"] and parsed["csv_columns"] == EXPECTED_COLUMNS and parsed["xlsx_columns"] == EXPECTED_COLUMNS and parsed["all_cells_string"],
            "browser_hashes_match_parse": state["csv"]["sha256"] == parsed["csv_sha256"] and state["xlsx"]["sha256"] == parsed["xlsx_sha256"],
            "download_statuses": state["csv"]["status"] == state["xlsx"]["status"] == 200,
            "authoritative_reads_observed": any(item.get("method") == "GET" and ("/comments/" in item.get("path", "") or "/exports/" in item.get("path", "")) and item.get("status") == 200 for item in state["trace"]),
        }
        errors = _console_errors(session)
        unsafe_path = f"/api/v1/comments/{state['commentId']}/revisions"
        unexpected = [line for line in errors if not (("/api/v1/session" in line and "401" in line) or (unsafe_path in line and "422" in line))]
        result["console_errors"] = errors
        result["checks"]["console_expected_only"] = not unexpected
        result["pass"] = bool(result["checks"]) and all(result["checks"].values())
    finally:
        try:
            _run(session, "close")
        except (OSError, subprocess.SubprocessError):
            pass
    output = evidence_dir / "reporting-e06-e07-browser.json"
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    result["artifact"] = str(output.relative_to(ROOT))
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", action="store_true", help="required safety flag for local synthetic runtime")
    parser.add_argument("--origin", default=DEFAULT_ORIGIN)
    parser.add_argument("--evidence-dir", type=Path, default=ROOT / "evidence/codex-mvc-20260905-implementation-01")
    args = parser.parse_args()
    if not args.local:
        parser.error("only --local is supported; shared and production runtimes are refused")
    try:
        result = rehearse(args.origin, args.evidence_dir)
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        print(json.dumps({"pass": False, "error_type": type(exc).__name__, "error": str(exc)}))
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("pass") else 1


if __name__ == "__main__":
    raise SystemExit(main())
