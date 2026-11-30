#!/usr/bin/env python3
"""Rehearse learner identity and class-scope boundaries in a browser.

The route is limited to the loopback synthetic workspace.  It opens two
fictional learner profiles in sequence, reloads the second profile from the
URL, and probes a foreign class/student through the same browser session.
Only endpoint/status metadata and rendered identity fields are written to the
evidence artifact; no session token or learner observation text is recorded.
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
        raise RuntimeError(output[-1600:])
    value = _result(output)
    if value is None:
        raise RuntimeError("Playwright command did not return a structured result")
    return value


def _console_errors(session: str) -> list[str]:
    code, output = _run(session, "console")
    if code:
        raise RuntimeError(output[-1200:])
    return [line.strip() for line in output.splitlines() if "[ERROR]" in line]


def rehearse(origin: str, evidence_dir: Path) -> dict[str, object]:
    if not PWCLI.exists():
        raise RuntimeError(f"Playwright wrapper missing: {PWCLI}")
    evidence_dir = evidence_dir.resolve()
    evidence_dir.mkdir(parents=True, exist_ok=True)
    session = f"mvc-scope-{uuid4().hex[:10]}"
    control_class = str(fixture_id("class-control"))
    control_student = str(fixture_id("ctrl-1"))
    result: dict[str, object] = {
        "environment": "isolated-local-synthetic",
        "origin": origin,
        "session": session,
        "synthetic_only": True,
        "checks": {},
        "limitations": [
            "Learner names, classes and identity provider are fictional local fixtures.",
            "The browser route demonstrates local scope and UI readback; it is not a production identity or A4 assessment.",
        ],
    }
    try:
        code, opened = _run(session, "open", origin)
        if code:
            raise RuntimeError(opened[-1200:])
        state = _code(session, f"""async () => {{
          await page.evaluate(() => {{
            const original = window.fetch;
            window.__mvcTrace = [];
            window.fetch = async (input, init) => {{
              const raw = typeof input === 'string' ? input : input.url;
              const response = await original(input, init);
              if (raw.includes('/api/v1/')) {{
                window.__mvcTrace.push({{method: init?.method || 'GET', path: new URL(raw, location.href).pathname, status: response.status}});
              }}
              return response;
            }};
          }});
          await page.getByLabel('Tài khoản hư cấu').selectOption('teacher-khtn');
          await page.getByRole('button', {{name:'Mở phiên thử nghiệm'}}).click();
          await page.waitForSelector('#workspace:not([hidden])');
          await page.waitForTimeout(500);
          const ids = await page.evaluate(async () => {{
            const classId = document.querySelector('#class-select').value;
            const roster = await fetch('/api/v1/classes/' + classId + '/students?offset=0').then(r => r.json());
            const minh = roster.items.find(s => s.external_id === '8A1-001');
            const an = roster.items.find(s => s.external_id === '8A1-002');
            return {{classId, minh, an}};
          }});
          await page.getByRole('button', {{name:'Mở hồ sơ Minh Nguyễn'}}).click();
          await page.waitForSelector('#student-dialog[open]');
          await page.waitForTimeout(250);
          const minh = await page.evaluate(() => ({{
            title: document.querySelector('#student-title')?.textContent || '',
            detail: document.querySelector('#student-detail')?.innerText || '',
          }}));
          await page.getByRole('button', {{name:'Đóng hồ sơ'}}).click();
          await page.getByRole('button', {{name:'Mở hồ sơ An Trần'}}).click();
          await page.waitForSelector('#student-dialog[open]');
          await page.waitForTimeout(250);
          const an = await page.evaluate(() => ({{
            title: document.querySelector('#student-title')?.textContent || '',
            detail: document.querySelector('#student-detail')?.innerText || '',
          }}));
          const foreign = await page.evaluate(async (ids) => {{
            const classResponse = await fetch('/api/v1/classes/{control_class}/students');
            const studentResponse = await fetch('/api/v1/classes/' + ids.classId + '/students/{control_student}');
            return {{classStatus: classResponse.status, studentStatus: studentResponse.status}};
          }}, ids);
          const preReloadTrace = await page.evaluate(() => window.__mvcTrace || []);
          await page.goto('{origin}/?class=' + ids.classId + '&student=' + ids.an.id);
          await page.waitForSelector('#student-dialog[open]');
          await page.waitForTimeout(300);
          const reloaded = await page.evaluate(() => ({{
            title: document.querySelector('#student-title')?.textContent || '',
            detail: document.querySelector('#student-detail')?.innerText || '',
          }}));
          return {{ids, minh, an, foreign, reloaded, trace:preReloadTrace}};
        }}""", timeout=120.0)
        result["learner_ids"] = {"minh": state["ids"]["minh"], "an": state["ids"]["an"]}
        result["rendered"] = {key: state[key] for key in ["minh", "an", "reloaded"]}
        result["foreign_probe"] = state["foreign"]
        result["trace"] = state["trace"]
        result["checks"] = {
            "minh_identity": state["minh"]["title"] == "Minh Nguyễn" and "8A1-001" in state["minh"]["detail"],
            "an_identity": state["an"]["title"] == "An Trần" and "8A1-002" in state["an"]["detail"] and "Minh Nguyễn" not in state["an"]["detail"],
            "refresh_preserves_an": state["reloaded"]["title"] == "An Trần" and "8A1-002" in state["reloaded"]["detail"],
            "foreign_class_denied": state["foreign"]["classStatus"] == 404,
            "foreign_student_denied": state["foreign"]["studentStatus"] == 404,
            "authoritative_reads_observed": any(item.get("method") == "GET" and item.get("path", "").endswith("/students") and item.get("status") == 200 for item in state["trace"]),
        }
        errors = _console_errors(session)
        unexpected = [line for line in errors if not ("/api/v1/session" in line and "401" in line)]
        result["console_errors"] = errors
        result["checks"]["console_expected_only"] = not unexpected
        code, screenshot = _run(session, "screenshot")
        if code:
            raise RuntimeError(screenshot[-1200:])
        match = re.search(r"(\.playwright-cli/[^)\s]+\.png)", screenshot)
        if match:
            source = ROOT / match.group(1)
            destination = evidence_dir / "scope-e03-rehearsal.png"
            if source.exists():
                shutil.copyfile(source, destination)
                result["screenshot"] = str(destination.relative_to(ROOT))
        result["pass"] = bool(result["checks"]) and all(result["checks"].values())
    finally:
        try:
            _run(session, "close")
        except (OSError, subprocess.SubprocessError):
            pass
    output = evidence_dir / "scope-e03-rehearsal.json"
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
