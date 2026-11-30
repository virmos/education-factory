#!/usr/bin/env python3
"""Rehearse the visible manual fallback at the inference boundary.

The local synthetic runtime deliberately has no acceptance-ready model
deployment.  This route creates a fictional observation through the real
teacher UI, asks for concept suggestions, and verifies that the UI labels the
manual fallback and keeps teacher confirmation as the authority.  It records
endpoint/status metadata and rendered labels only.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import subprocess
from uuid import uuid4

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
        raise RuntimeError(output[-4000:])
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
    session = f"mvc-e10-{uuid4().hex[:10]}"
    result: dict[str, object] = {
        "environment": "isolated-local-synthetic",
        "origin": origin,
        "session": session,
        "synthetic_only": True,
        "checks": {},
        "limitations": [
            "The observation and learner are fictional local fixtures.",
            "The local model deployment is intentionally unavailable; this proves a safe visible fallback only and cannot close A1/E14.",
        ],
    }
    try:
        code, opened = _run(session, "open", origin)
        if code:
            raise RuntimeError(opened[-1200:])
        state = _code(
            session,
            """async () => {
              await page.evaluate(() => {
                const original = window.fetch;
                window.__mvcTrace = [];
                window.fetch = async (input, init) => {
                  const raw = typeof input === 'string' ? input : input.url;
                  const response = await original(input, init);
                  if (raw.includes('/api/v1/')) window.__mvcTrace.push({method:init?.method || 'GET',path:new URL(raw,location.href).pathname,status:response.status});
                  return response;
                };
              });
              await page.getByLabel('Tài khoản hư cấu').selectOption('teacher-khtn');
              await page.getByRole('button',{name:'Mở phiên thử nghiệm'}).click();
              await page.waitForSelector('#workspace:not([hidden])');
              await page.waitForTimeout(500);
              await page.getByRole('button',{name:'Ghi nhận quan sát'}).click();
              await page.waitForSelector('#workflow-dialog[open] #capture-form');
              const student = await page.locator('#capture-student option').nth(1).getAttribute('value');
              await page.locator('#capture-student').selectOption(student);
              await page.locator('#capture-text').fill('Đổi đơn vị thể tích trong bài tập minh họa.');
              await page.getByRole('button',{name:'Lưu để xem xét sau'}).click();
              await page.waitForSelector('#workflow-dialog[open] #suggest-concepts');
              await page.getByRole('button',{name:'Gợi ý khái niệm để đối chiếu'}).click();
              await page.waitForSelector('#concept-suggestions');
              await page.waitForTimeout(350);
              const rendered = await page.evaluate(() => ({
                body: document.querySelector('#concept-suggestions')?.innerText || '',
                detail: document.querySelector('#workflow-body')?.innerText || '',
              }));
              return {rendered,trace:await page.evaluate(() => window.__mvcTrace || [])};
            }""",
            timeout=120.0,
        )
        errors = _console_errors(session)
        result["rendered"] = state["rendered"]
        result["trace"] = state["trace"]
        result["console_errors"] = errors
        result["checks"] = {
            "manual_label_visible": "Chọn khái niệm thủ công" in state["rendered"]["body"],
            "authority_label_visible": "không xác nhận kết quả học tập" in state["rendered"]["body"],
            "no_suggestions_returned": "Không có" in state["rendered"]["body"] or "Chọn khái niệm thủ công" in state["rendered"]["body"],
            "suggestions_read_observed": any(item.get("path", "").endswith("/suggestions") and item.get("status") == 200 for item in state["trace"]),
            "console_expected_only": not [line for line in errors if not ("/api/v1/session" in line and "401" in line)],
        }
        result["pass"] = bool(result["checks"]) and all(result["checks"].values())
    finally:
        try:
            _run(session, "close")
        except (OSError, subprocess.SubprocessError):
            pass
    output = evidence_dir / "inference-e10-fallback-browser.json"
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
