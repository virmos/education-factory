#!/usr/bin/env python3
"""Verify browser task lifecycle telemetry on the local synthetic workspace.

The route intentionally opens the candidate review and closes it before a
decision. It proves that a real browser abandonment is timed, privacy-safe and
followed by a second start after the first clock is cleared. It records only
event metadata and endpoint status; learner text is never persisted here.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]


def rehearse(origin: str, output: Path) -> dict:
    output = output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    session = "timing-" + uuid4().hex[:10]

    def run(*args):
        if args[0] == "click":
            run("scrollintoview", args[1])
        result = subprocess.run(
            ["agent-browser", "--session", session, "--json", *(str(arg) for arg in args)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=45,
        )
        if result.returncode:
            raise RuntimeError(result.stdout[-1500:] + result.stderr[-500:])
        payload = json.loads(result.stdout)
        if not payload.get("success"):
            raise RuntimeError(str(payload.get("error")))
        return payload.get("data") or {}

    def js(source):
        return run("eval", source).get("result")

    result = {
        "environment": "isolated-local-synthetic-browser",
        "origin": origin,
        "session": session,
        "checks": {},
        "limitations": [
            "The browser session and telemetry are fictional local fixtures.",
            "Timed events are operational evidence only; they are not a teacher study or savings claim.",
        ],
    }
    try:
        run("open", origin)
        js(
            """(() => { window.taskTrace=[]; const original=window.fetch;
              window.fetch=async(...args)=>{const response=await original(...args);
                const url=new URL(args[0],location.href);
                if(url.pathname==='/api/v1/telemetry/events'){let body={};try{body=JSON.parse(args[1]?.body||'{}')}catch{}
                  window.taskTrace.push({body,status:response.status});}
                return response;}; return true;})()"""
        )
        run("select", "#account", "teacher-khtn")
        run("click", "#login-form button")
        run("wait", '--fn', 'document.querySelector("#workspace:not([hidden])")')
        run("wait", 500)

        # Use the actual delegated roster handler, then the teacher-facing
        # candidate action. The first run is deliberately abandoned by close.
        js("document.querySelector('#roster [data-student]').click(); true")
        run("wait", '--fn', 'document.querySelector("#student-dialog").open')
        js("document.querySelector('#open-candidate-run').click(); true")
        run("wait", '--fn', 'document.querySelector("#workflow-dialog").open')
        run("wait", 350)
        run("click", "#workflow-close")
        run("wait", 350)

        # Reopen the same path. If the old clock survived the close, the
        # second TASK_STARTED would be suppressed by the idempotence guard.
        js("document.querySelector('#roster [data-student]').click(); true")
        run("wait", '--fn', 'document.querySelector("#student-dialog").open')
        js("document.querySelector('#open-candidate-run').click(); true")
        run("wait", '--fn', 'document.querySelector("#workflow-dialog").open')
        run("wait", 350)
        events = js("window.taskTrace")
        starts = [
            item for item in events
            if item.get("status") == 200
            and item.get("body", {}).get("event_type") == "TASK_STARTED"
            and item.get("body", {}).get("scenario") == "candidate-review-v1"
        ]
        abandons = [
            item for item in events
            if item.get("status") == 200
            and item.get("body", {}).get("event_type") == "TASK_ABANDONED"
            and item.get("body", {}).get("scenario") == "candidate-review-v1"
        ]
        timed_abandons = [
            item for item in abandons
            if isinstance(item.get("body", {}).get("active_ms"), int)
            and isinstance(item.get("body", {}).get("elapsed_ms"), int)
            and item["body"]["active_ms"] >= 0
            and item["body"]["elapsed_ms"] >= item["body"]["active_ms"]
        ]
        result["events"] = [
            {
                "event_type": item.get("body", {}).get("event_type"),
                "scenario": item.get("body", {}).get("scenario"),
                "outcome": item.get("body", {}).get("outcome"),
                "active_ms": item.get("body", {}).get("active_ms"),
                "elapsed_ms": item.get("body", {}).get("elapsed_ms"),
                "status": item.get("status"),
            }
            for item in events
            if item.get("body", {}).get("scenario") == "candidate-review-v1"
        ]
        result["checks"] = {
            "abandonment_recorded": bool(abandons) and abandons[0]["body"].get("outcome") == "ABANDONED",
            "abandonment_timed": bool(timed_abandons),
            "second_start_after_close": len(starts) >= 2,
            "privacy_safe_payload": all(
                not any(token in json.dumps(item.get("body", {}), ensure_ascii=False).lower()
                        for token in ("name", "text", "student", "learner", "email", "phone"))
                for item in events
            ),
        }
        run("click", "#workflow-close")
        result["console"] = run("console")
        result["errors"] = run("errors")
        result["checks"]["console_expected_only"] = all(
            "401 (Unauthorized)" in line
            for line in result["console"].get("messages", [])
            if "[ERROR]" in line
        )
        result["pass"] = bool(result["checks"]) and all(result["checks"].values())
    finally:
        try:
            run("close")
        except (OSError, subprocess.SubprocessError):
            pass
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--local", action="store_true", required=True)
    parser.add_argument("--origin", default="http://127.0.0.1:8872")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--evidence-dir", type=Path)
    args = parser.parse_args()
    if not args.local:
        parser.error("only --local is supported")
    if bool(args.output) == bool(args.evidence_dir):
        parser.error("provide exactly one of --output or --evidence-dir")
    destination = args.output or args.evidence_dir / "task-timing.json"
    value = rehearse(args.origin, destination)
    print(json.dumps(value, ensure_ascii=False, indent=2))
    raise SystemExit(0 if value.get("pass") else 1)
