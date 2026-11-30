#!/usr/bin/env python3
"""Run routed checks without silently treating unimplemented checks as green."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]

# Rehearsals must never fall back to a historical shared evidence directory.
DIRECTORY_REHEARSALS = {
    'rehearse_reporting_isolated.py',
    'rehearse_library_browser.py',
    'rehearse_library_retention.py',
    'benchmark_teacher_library.py',
    'rehearse_import_context_browser.py',
    'rehearse_result_language_browser.py',
    'rehearse_teacher_ai_browser.py',
    'rehearse_review_form_browser.py',
    'rehearse_live_ai_browser.py',
    'rehearse_algorithm_lab_browser.py',
    'rehearse_overview_browser.py',
    'rehearse_accessibility.py', 'rehearse_handoff_browser.py', 'rehearse_import_browser.py',
    'rehearse_handoff_isolated.py', 'rehearse_inference_fallback_browser.py',
    'rehearse_instructional_browser.py', 'rehearse_reporting_browser.py',
    'rehearse_scope_browser.py', 'rehearse_task_timing_browser.py', 'rehearse_trends_browser.py',
}
FILE_REHEARSALS = {
    'diagnose_ranker_fit.py',
    'benchmark_algorithm_lab.py',
    'rehearse_import_matrix.py', 'rehearse_recovery.py', 'rehearse_restart_boundary.py',
}


def artifact_command(args: list[str], destination: Path) -> list[str]:
    script = Path(args[1]).name if len(args) > 1 else ''
    option = ('--evidence-dir' if script in DIRECTORY_REHEARSALS else
              '--output' if script in FILE_REHEARSALS else None)
    if not option:
        return args
    if option in args or any(a.startswith(option + '=') for a in args):
        raise ValueError('Routed artifact destinations are owned by the current run')
    destination.mkdir(parents=True)
    return args + [option, str(destination if option == '--evidence-dir' else destination / 'result.json')]


def source_manifest() -> dict[str, str]:
    files = [ROOT / p for p in ['feature_list.json', 'pyproject.toml', 'uv.lock', 'styles.css', 'app.js']]
    # Include the ML package in the source fingerprint.  Retrieval/model
    # changes must invalidate a harness run just like API and UI changes.
    for directory in ['src', 'web', 'scripts', 'tests', 'ml', 'demo/mvc-v1', 'demo/algorithms']:
        files.extend(p for p in (ROOT / directory).rglob('*')
                     if p.is_file() and '__pycache__' not in p.parts and p.suffix != '.pyc')
    return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(files) if p.is_file()}


def run(mode: str, selected: list[str], run_id: str, environment: str,
        acceptance_inputs: dict | None = None) -> dict:
    if not run_id or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_" for c in run_id):
        raise ValueError("run ID must contain only letters, numbers, dash and underscore")
    out = ROOT / "evidence" / run_id
    # Never overwrite historical evidence under a reused run ID.
    out.mkdir(exist_ok=False)
    routes = json.loads((ROOT / "feature_list.json").read_text())["features"]
    all_ids = {r["id"] for r in routes}
    if set(selected) - all_ids:
        raise ValueError("unknown requested scenario")
    if mode == "acceptance" and selected:
        raise ValueError("acceptance cannot select a subset of mandatory checks")
    routes = [r for r in routes if not selected or r["id"] in selected]
    manifest = source_manifest()
    started = datetime.now(timezone.utc).isoformat()
    checks = []
    for route in routes:
        check = {"id": route["id"], "status": "NOT_RUN", "commands": [], "artifacts": []}
        if not route.get("commands"):
            check.update(status="BLOCKED", reason="No executable route yet; specification is not verification")
        else:
            ok = True
            for index, command in enumerate(route["commands"]):
                if not isinstance(command, list) or not all(isinstance(v, str) for v in command):
                    raise ValueError("commands must be argv arrays; shell expansion is forbidden")
                args = [sys.executable if c == "$PYTHON" else c for c in command]
                artifact_dir = out / f"{route['id']}-{index}-artifacts"
                args = artifact_command(args, artifact_dir)
                log_path = out / f"{route['id']}-{index}.log"
                try:
                    result = subprocess.run(args, cwd=ROOT, capture_output=True, timeout=600)
                    log_path.write_bytes(result.stdout + result.stderr)
                    code = result.returncode
                except (OSError, subprocess.TimeoutExpired) as exc:
                    log_path.write_text(f"Runner failure: {type(exc).__name__}\n")
                    code = 125
                check["commands"].append({"argv": command, "executed_argv": args, "exit_code": code, "output": str(log_path.relative_to(ROOT)),
                                           "sha256": hashlib.sha256(log_path.read_bytes()).hexdigest()})
                if artifact_dir.exists():
                    check["artifacts"].extend({
                        "path": str(p.relative_to(ROOT)),
                        "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
                    } for p in sorted(artifact_dir.rglob('*')) if p.is_file())
                ok = ok and code == 0
            check["status"] = "VERIFIED" if ok else "FAILED"
            # API/unit success cannot close a browser/field scenario by itself.
            if ok and route.get("implementation_status") != "IMPLEMENTED":
                check.update(status="BLOCKED", reason="Partial route; remaining mandatory surfaces not implemented")
        checks.append(check)
    source_unchanged = manifest == source_manifest()
    result = {"source_manifest": manifest, "source_unchanged": source_unchanged,
              "codex_harness_run_id": run_id, "mode": mode, "environment": environment,
              "started_at": started, "ended_at": datetime.now(timezone.utc).isoformat(),
              "routing_sha256": hashlib.sha256((ROOT / 'feature_list.json').read_bytes()).hexdigest(),
              "checks": checks, "technical_success": source_unchanged and bool(checks) and all(c["status"] == "VERIFIED" for c in checks),
              "mvc_acceptance": "UNMET", "acceptance_note": "Use verify_acceptance with current reviewed A1–A6 dossier as well as all technical routes."}
    if mode == "acceptance":
        if not acceptance_inputs or not all(acceptance_inputs.values()):
            result["acceptance_note"] = "Final dossier inputs have not been configured; acceptance blocked."
        else:
            from khtn.governance.acceptance import verify
            acceptance = verify(*(json.loads(acceptance_inputs[k].read_text())
                                  for k in ["manifest", "release", "reviewers"]),
                                acceptance_inputs["artifact_root"])
            result["acceptance_check"] = acceptance
            if acceptance["accepted"] and result["technical_success"]:
                result["mvc_acceptance"] = "ACCEPTED"
            result["acceptance_note"] = "All technical scenarios and all six reviewed evidence records are conjunctive."
    (out / "checks.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["local", "acceptance"], default="local")
    parser.add_argument("--scenario", action="append", default=[])
    parser.add_argument("--environment", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--release", type=Path)
    parser.add_argument("--reviewers", type=Path)
    parser.add_argument("--artifact-root", type=Path)
    args = parser.parse_args()
    try:
        result = run(args.mode, args.scenario, args.run_id, args.environment,
                     {k: getattr(args, k) for k in ["manifest", "release", "reviewers", "artifact_root"]})
    except (OSError, ValueError, KeyError) as exc:
        print(json.dumps({"technical_success": False, "error": str(exc)}))
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    success = result["mvc_acceptance"] == "ACCEPTED" if args.mode == "acceptance" else result["technical_success"]
    return 0 if success else 1


if __name__ == "__main__":
    raise SystemExit(main())
