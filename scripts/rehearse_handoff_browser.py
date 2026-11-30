#!/usr/bin/env python3
"""Rehearse the scoped teacher handoff workflow in a browser.

The route is limited to the loopback synthetic workspace.  A fictional KHTN
teacher creates a class-scoped assignment from the rendered trend group, a
fictional Math teacher accepts and returns one status for every snapshotted
member, and the requester reads the completed task back.  An unassigned
fixture is then denied the same task.  The artifact contains status/count/audit
metadata only; it never records session values, request bodies or learner
observation text.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from uuid import uuid4

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.seed_mvc import fixture_id

ROOT = Path(__file__).resolve().parents[1]
PWCLI = Path.home() / ".codex" / "skills" / "playwright" / "scripts" / "playwright_cli.sh"
DEFAULT_ORIGIN = "http://127.0.0.1:8872"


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
        raise RuntimeError(output[-1800:])
    value = _result(output)
    if value is None:
        raise RuntimeError("Playwright command did not return a structured result")
    return value


def _console_errors(session: str) -> list[str]:
    code, output = _run(session, "console")
    if code:
        raise RuntimeError(output[-1200:])
    return [line.strip() for line in output.splitlines() if "[ERROR]" in line]


def _config() -> dict:
    path = ROOT / ".local" / "database.json"
    if not path.exists():
        raise RuntimeError("local database configuration is missing")
    return json.loads(path.read_text())


def _audit(config: dict, task_id: str, database: str = "khtn") -> dict[str, object]:
    dsn = (
        f"postgresql://postgres:{config['admin_password']}@127.0.0.1:"
        f"{config['port']}/{database}"
    )
    with psycopg.connect(dsn) as connection:
        rows = connection.execute(
            "SELECT action,outcome FROM audit_events WHERE target_id=%s ORDER BY created_at,id",
            (task_id,),
        ).fetchall()
    actions = [str(row[0]).split(":", 1)[0] for row in rows]
    outcomes = [str(row[1]) for row in rows]
    return {
        "actions": actions,
        "success_count": sum(outcome == "SUCCESS" for outcome in outcomes),
        "outcome_values": sorted(set(outcomes)),
    }


def rehearse(origin: str, evidence_dir: Path, audit_config: dict | None = None, audit_database: str = "khtn") -> dict[str, object]:
    if not PWCLI.exists():
        raise RuntimeError(f"Playwright wrapper missing: {PWCLI}")
    evidence_dir = evidence_dir.resolve()
    evidence_dir.mkdir(parents=True, exist_ok=True)
    session = f"mvc-handoff-{uuid4().hex[:10]}"
    teacher_math_id = str(fixture_id("school-demo:teacher-math"))
    result: dict[str, object] = {
        "environment": "isolated-local-synthetic",
        "origin": origin,
        "session": session,
        "synthetic_only": True,
        "checks": {},
        "limitations": [
            "School, teachers, classes and learner records are fictional local fixtures.",
            "The browser handoff proves local scope/state/readback only; it is not an external school coordination or A3/A4 authorization.",
        ],
    }
    try:
        code, opened = _run(session, "open", origin)
        if code:
            raise RuntimeError(opened[-1200:])
        created = _code(
            session,
            """async () => {
              await page.evaluate(() => {
                const original = window.fetch;
                window.__mvcTrace = [];
                window.fetch = async (input, init) => {
                  const raw = typeof input === 'string' ? input : input.url;
                  const response = await original(input, init);
                  if (raw.includes('/api/v1/')) {
                    window.__mvcTrace.push({method: init?.method || 'GET', path: new URL(raw, location.href).pathname, status: response.status});
                  }
                  return response;
                };
              });
              async function login(subject) {
                await page.getByLabel('Tài khoản hư cấu').selectOption(subject);
                await page.getByRole('button',{name:'Mở phiên thử nghiệm'}).click();
                await page.waitForSelector('#workspace:not([hidden])');
                await page.waitForTimeout(450);
              }
              async function logout() {
                await page.evaluate(() => document.querySelectorAll('dialog[open]').forEach(dialog => dialog.close()));
                await page.getByRole('button',{name:'Đăng xuất'}).click();
                await page.waitForSelector('#login-panel:not([hidden])');
              }
              await login('teacher-khtn');
              const classId = await page.locator('#class-select').inputValue();
              await page.locator('[data-group-concept="volume"]').click();
              await page.waitForSelector('#workflow-dialog[open]');
              await page.getByRole('button',{name:'Chọn nhóm giao kiểm tra lại'}).click();
              await page.waitForSelector('#assign-form');
              const memberCount = await page.locator('#assign-form [name="member"]').count();
              await page.locator('#assign-person').selectOption('""" + teacher_math_id + """');
              const due = new Date(Date.now() + 86400000);
              const pad = value => String(value).padStart(2,'0');
              const dueText = `${due.getFullYear()}-${pad(due.getMonth()+1)}-${pad(due.getDate())}T${pad(due.getHours())}:${pad(due.getMinutes())}`;
              await page.locator('#assign-purpose').fill('Đối chiếu nhóm thể tích trong phiên kiểm tra lại.');
              await page.locator('#assign-due').fill(dueText);
              await page.getByRole('button',{name:'Giao nhóm trong ứng dụng'}).click();
              await page.waitForFunction(() => document.querySelector('#team-body')?.innerText.includes('Chờ phản hồi'));
              const createdTask = await page.evaluate(async classId => {
                const response = await fetch('/api/v1/assignments?class_id=' + classId);
                const data = await response.json();
                return data.items[0];
              }, classId);
              const createdBody = await page.evaluate(() => document.querySelector('#team-body')?.innerText || '');

              await logout();
              await login('teacher-math');
              await page.locator(`button[data-team-task="${createdTask.id}"]`).click();
              await page.waitForFunction(() => document.querySelector('#team-body')?.innerText.includes('Chờ phản hồi'));
              const assigneeOpen = await page.evaluate(() => document.querySelector('#team-body')?.innerText || '');
              await page.getByRole('button',{name:'Nhận phân công'}).click();
              await page.waitForFunction(() => document.querySelector('#team-body')?.innerText.includes('Đã nhận'));
              const accepted = await page.evaluate(() => document.querySelector('#team-body')?.innerText || '');
              await page.getByRole('button',{name:'Ghi trạng thái từng thành viên'}).click();
              await page.waitForSelector('#complete-form');
              const statusCount = await page.locator('select[id^="member-status-"]').count();
              for (let i = 0; i < statusCount; i++) {
                await page.locator('select[id^="member-status-"]').nth(i).selectOption('ABSENT');
              }
              await page.getByRole('button',{name:'Trả đủ trạng thái của nhóm'}).click();
              await page.waitForFunction(() => document.querySelector('#team-body')?.innerText.includes('Đã trả kết quả'));
              const assigneeCompleted = await page.evaluate(() => document.querySelector('#team-body')?.innerText || '');
              const assigneeDetail = await page.evaluate(async id => {
                const response = await fetch('/api/v1/assignments/' + id);
                const data = await response.json();
                return {status: response.status, state: data.state, version: data.version, members: data.member_snapshot.length,
                  contribution_count: data.contributions.length,
                  contribution_statuses: [...new Set(data.contributions.map(item => item.status))]};
              }, createdTask.id);

              await logout();
              await login('teacher-khtn');
              await page.locator(`button[data-team-task="${createdTask.id}"]`).click();
              await page.waitForFunction(() => document.querySelector('#team-body')?.innerText.includes('Đã trả kết quả'));
              const requester = await page.evaluate(async id => {
                const response = await fetch('/api/v1/assignments/' + id);
                const data = await response.json();
                return {status: response.status, state: data.state, version: data.version, members: data.member_snapshot.length,
                  contribution_count: data.contributions.length,
                  contribution_statuses: [...new Set(data.contributions.map(item => item.status))]};
              }, createdTask.id);
              const requesterBody = await page.evaluate(() => document.querySelector('#team-body')?.innerText || '');
              return {classId, task: {id: createdTask.id, state: createdTask.state, version: createdTask.version},
                memberCount, createdBody, assigneeOpen, accepted, assigneeCompleted,
                assigneeDetail, requester, requesterBody, trace: await page.evaluate(() => window.__mvcTrace || [])};
            }""",
            timeout=180.0,
        )
        code, screenshot = _run(session, "screenshot", timeout=60.0)
        if code:
            raise RuntimeError(screenshot[-1200:])
        match = re.search(r"(\.playwright-cli/[^)\s]+\.png)", screenshot)
        if match:
            source = ROOT / match.group(1)
            destination = evidence_dir / "handoff-e04-rehearsal.png"
            if source.exists():
                shutil.copyfile(source, destination)
                result["screenshot"] = str(destination.relative_to(ROOT))

        denied = _code(
            session,
            """async () => {
              await page.evaluate(() => document.querySelectorAll('dialog[open]').forEach(dialog => dialog.close()));
              await page.getByRole('button',{name:'Đăng xuất'}).click();
              await page.waitForSelector('#login-panel:not([hidden])');
              await page.getByLabel('Tài khoản hư cấu').selectOption('unassigned');
              await page.getByRole('button',{name:'Mở phiên thử nghiệm'}).click();
              await page.waitForSelector('#workspace:not([hidden])');
              const probe = await page.evaluate(async id => {
                const response = await fetch('/api/v1/assignments/' + id);
                return {status: response.status};
              }, '"""
            + created["task"]["id"]
            + """');
              return {status: probe.status, trace: await page.evaluate(() => window.__mvcTrace || [])};
            }""",
            timeout=120.0,
        )
        result["task"] = created["task"]
        result["member_count"] = created["memberCount"]
        result["created_state"] = created["task"]["state"]
        result["assignee_readback"] = created["assigneeDetail"]
        result["requester_readback"] = created["requester"]
        result["denied_probe"] = {"status": denied["status"]}
        result["trace"] = denied["trace"]
        result["audit"] = _audit(audit_config or _config(), created["task"]["id"], audit_database)
        trace = result["trace"]
        audit = result["audit"]
        requester = created["requester"]
        result["checks"] = {
            "assignment_created": created["task"]["state"] == "OPEN" and created["memberCount"] > 0,
            "assignee_opened": "Chờ phản hồi" in created["assigneeOpen"],
            "accepted_readback": created["assigneeDetail"]["state"] == "COMPLETED" and created["assigneeDetail"]["version"] == 3,
            "every_member_returned": created["assigneeDetail"]["members"] == created["assigneeDetail"]["contribution_count"] == created["memberCount"],
            "absence_status_preserved": created["assigneeDetail"]["contribution_statuses"] == ["ABSENT"],
            "requester_readback": requester["status"] == 200 and requester["state"] == "COMPLETED" and requester["members"] == created["memberCount"],
            "unassigned_denied": denied["status"] == 404,
            "audit_successes": audit["success_count"] >= 3 and {"ASSIGNMENT_CREATE", "ASSIGNMENT_ACCEPT", "ASSIGNMENT_COMPLETE"} <= set(audit["actions"]),
            "mutation_and_read_trace": any(item.get("method") == "POST" and item.get("path", "").endswith("/assignments") and item.get("status") == 200 for item in trace)
                and any(item.get("method") == "GET" and item.get("path", "").endswith(created["task"]["id"]) and item.get("status") == 200 for item in trace),
        }
        errors = _console_errors(session)
        denied_path = f"/api/v1/assignments/{created['task']['id']}"
        unexpected = [
            line
            for line in errors
            if not (("/api/v1/session" in line and "401" in line) or (denied_path in line and "404" in line))
        ]
        result["console_errors"] = errors
        result["checks"]["console_expected_only"] = not unexpected
        result["pass"] = bool(result["checks"]) and all(result["checks"].values())
    finally:
        try:
            _run(session, "close")
        except (OSError, subprocess.SubprocessError):
            pass
    output = evidence_dir / "handoff-e04-rehearsal.json"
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
    except (OSError, RuntimeError, subprocess.SubprocessError, psycopg.Error) as exc:
        print(json.dumps({"pass": False, "error_type": type(exc).__name__, "error": str(exc)}))
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("pass") else 1


if __name__ == "__main__":
    raise SystemExit(main())
