#!/usr/bin/env python3
"""Rehearse bounded class trend projection and source drill-down in a browser.

This command uses only the loopback synthetic workspace.  It validates the
server-provided distinct learner sets, the empty second-class projection, and
the rendered q3 group/source dialog.  The artifact contains counts, IDs and
endpoint/status metadata only; it never records learner observation text.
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
    session = f"mvc-trends-{uuid4().hex[:10]}"
    result: dict[str, object] = {
        "environment": "isolated-local-synthetic",
        "origin": origin,
        "session": session,
        "synthetic_only": True,
        "checks": {},
        "limitations": [
            "Class, assessment and learner records are fictional local fixtures.",
            "The route proves bounded projection and UI readback only; it is not a field or curriculum outcome.",
        ],
    }
    try:
        code, opened = _run(session, "open", origin)
        if code:
            raise RuntimeError(opened[-1200:])
        state = _code(session, """async () => {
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
          await page.getByLabel('Tài khoản hư cấu').selectOption('teacher-khtn');
          await page.getByRole('button',{name:'Mở phiên thử nghiệm'}).click();
          await page.waitForSelector('#workspace:not([hidden])');
          await page.waitForTimeout(600);
          const classData = await page.evaluate(async () => {
            const classes = [...document.querySelector('#class-select').options].map(option => ({id: option.value, name: option.textContent}));
            const current = document.querySelector('#class-select').value;
            const attempt = document.querySelector('#assessment-select').value;
            const projections = [];
            for (const item of classes) {
              const attempts = await fetch('/api/v1/classes/' + item.id + '/attempts').then(response => response.json());
              const selected = attempts.items.find(entry => entry.id === attempt) || attempts.items[0];
              const trend = selected ? await fetch('/api/v1/classes/' + item.id + '/concept-trends?attempt_id=' + selected.id).then(response => response.json()) : null;
              projections.push({classInfo: item, attemptId: selected?.id || null, trend});
            }
            return {current, attempt, projections};
          });
          const volume = classData.projections.find(item => item.classInfo.id === classData.current)?.trend?.concepts.find(item => item.concept_id === 'volume');
          const rosterIds = new Set((classData.projections.find(item => item.classInfo.id === classData.current)?.trend?.roster || []).map(item => item.id));
          const bounded = (classData.projections.find(item => item.classInfo.id === classData.current)?.trend?.concepts || []).map(item => ({
            question_id: item.question_id,
            eligible: item.eligible,
            observed: item.observed,
            difficulty: item.difficulty,
            missing: item.missing,
            result_count: item.result_count,
            unique_members: new Set(item.members).size,
            member_count: item.members.length,
            members_in_roster: item.members.every(id => rosterIds.has(id)),
          }));
          await page.locator('[data-group-concept="volume"]').click();
          await page.waitForSelector('#workflow-dialog[open]');
          await page.waitForTimeout(250);
          const group = await page.evaluate(() => ({
            title: document.querySelector('#workflow-title')?.textContent || '',
            text: document.querySelector('#workflow-body')?.innerText || '',
            sourceButtons: document.querySelectorAll('#workflow-body [data-source]').length,
            assignmentButton: [...document.querySelectorAll('#workflow-body button')].some(button => button.textContent.includes('Chọn nhóm giao kiểm tra lại')),
          }));
          const second = classData.projections.find(item => item.classInfo.id !== classData.current)?.trend;
          const trace = await page.evaluate(() => window.__mvcTrace || []);
          return {classData, volume, volumeMemberCount: volume?.members?.length || 0, bounded, group, second, trace};
        }""", timeout=120.0)
        result["projections"] = [
            {
                "class": item["classInfo"],
                "attempt_id": item["attemptId"],
                "concepts": [
                    {key: value for key, value in concept.items() if key != "cells"}
                    | {
                        "member_count": len(concept.get("members", [])),
                        "unique_members": len(set(concept.get("members", []))),
                    }
                    for concept in (item.get("trend") or {}).get("concepts", [])
                ],
            }
            for item in state["classData"]["projections"]
        ]
        result["group"] = state["group"]
        result["trace"] = state["trace"]
        second = next((item for item in state["classData"]["projections"] if item["classInfo"]["id"] != state["classData"]["current"]), None)
        bounded_ok = bool(state["bounded"]) and all(
            item["difficulty"] <= item["observed"] <= item["eligible"]
            and item["missing"] == item["eligible"] - item["observed"]
            and item["unique_members"] == item["member_count"]
            and item["members_in_roster"]
            and item["difficulty"] == item["member_count"]
            and item["result_count"] >= item["observed"]
            for item in state["bounded"]
        )
        result["checks"] = {
            "bounded_distinct_projection": bounded_ok,
            "volume_group_readback": state["group"]["title"].startswith("Nhóm cần kiểm tra") and state["group"]["sourceButtons"] == state["volumeMemberCount"],
            "group_assignment_boundary": state["group"]["assignmentButton"] is True,
            "second_class_zero_observations": bool(second and second.get("trend") and all(item["observed"] == 0 and item["difficulty"] == 0 and item["result_count"] == 0 for item in second["trend"]["concepts"])),
            "missing_is_explicit": any(item["missing"] > 0 for item in state["bounded"]),
            "authoritative_trend_reads": any(item.get("path", "").endswith("/concept-trends") and item.get("status") == 200 for item in state["trace"]),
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
            destination = evidence_dir / "trends-e02-rehearsal.png"
            if source.exists():
                shutil.copyfile(source, destination)
                result["screenshot"] = str(destination.relative_to(ROOT))
        result["pass"] = bool(result["checks"]) and all(result["checks"].values())
    finally:
        try:
            _run(session, "close")
        except (OSError, subprocess.SubprocessError):
            pass
    output = evidence_dir / "trends-e02-rehearsal.json"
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
