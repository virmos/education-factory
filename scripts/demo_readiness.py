#!/usr/bin/env python3
"""Check that the local synthetic MVC build is ready for a truthful demo.

This is a smoke/readiness check, not an acceptance verifier. It authenticates
only the local synthetic teacher fixture, performs read-only scoped calls, and
checks fixture hashes/static surface. It never contacts an external vendor,
uses real learner data, or turns synthetic state into an outcome claim.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from http.cookiejar import CookieJar
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, Request, build_opener

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ORIGIN = "http://127.0.0.1:8872"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class LocalClient:
    def __init__(self, origin: str):
        self.origin = origin.rstrip("/")
        self.cookies = CookieJar()
        self.opener = build_opener(HTTPCookieProcessor(self.cookies))
        self.csrf = None
        self.calls: list[dict] = []

    def call(self, method: str, path: str, body: dict | None = None) -> tuple[int, dict | str]:
        data = None
        headers = {"Accept": "application/json"}
        if body is not None:
            data = json.dumps(body, ensure_ascii=False).encode()
            headers.update({"Content-Type": "application/json", "Origin": self.origin})
            if self.csrf:
                headers["X-CSRF-Token"] = self.csrf
        request = Request(self.origin + path, data=data, headers=headers, method=method)
        try:
            with self.opener.open(request, timeout=8) as response:
                raw = response.read()
                status = response.status
        except HTTPError as exc:
            raw = exc.read()
            status = exc.code
        except URLError as exc:
            raise RuntimeError(f"{method} {path}: {exc.reason}") from exc
        try:
            parsed = json.loads(raw.decode())
        except (UnicodeDecodeError, json.JSONDecodeError):
            parsed = raw.decode(errors="replace")
        self.calls.append({"method": method, "path": path, "status": status})
        return status, parsed


def check(name: str, ok: bool, detail: str, checks: list[dict]) -> None:
    checks.append({"name": name, "status": "PASS" if ok else "FAIL", "detail": detail})


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", default=DEFAULT_ORIGIN)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    checks: list[dict] = []
    result = {
        "status": "BLOCKED",
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "environment": "isolated-local-synthetic",
        "origin": args.origin,
        "synthetic_only": True,
        "checks": checks,
        "calls": [],
        "external_requirements": {f"A{i}": "BLOCKED_EXTERNAL_EVIDENCE" for i in range(1, 7)},
        "limitations": [
            "Readiness does not prove A1-A6 and does not authorize real learner processing.",
            "The local receiver is a synthetic adapter; no external vendor is contacted.",
        ],
    }
    try:
        manifest_path = ROOT / "demo/mvc-v1/manifest.json"
        manifest = json.loads(manifest_path.read_text())
        check("fixture_manifest", manifest.get("synthetic") is True and manifest.get("version") == "mvc-v1",
              "mvc-v1 manifest is marked synthetic", checks)
        file_hashes = manifest.get("files", {})
        for filename, expected in file_hashes.items():
            path = ROOT / "demo/mvc-v1" / filename
            actual = sha256(path) if path.is_file() else None
            check(f"fixture_hash:{filename}", actual == expected,
                  "sha256 matches manifest" if actual == expected else "missing or checksum mismatch", checks)

        imports_js = (ROOT / "web/imports.js").read_text()
        check("canonical_import_surface", imports_js.count("id = 'imports-workspace'") == 1 and
              imports_js.count("id='imports-workspace'") == 0 and imports_js.count("id=\"imports-workspace\"") == 0,
              "one dynamically-created imports workspace is present", checks)
        check("import_contract_ids", all(imports_js.count(f"#{selector}") >= 1 for selector in
              ["import-form", "import-attempt", "import-file", "import-preview-button", "import-preview"]),
              "canonical import controls are present", checks)
        check("import_preview_pagination", "PREVIEW_PAGE_SIZE" in imports_js and
              "import-preview-prev" in imports_js and "import-preview-next" in imports_js,
              "large previews use bounded pages with keyboard-accessible controls", checks)

        client = LocalClient(args.origin)
        status, health = client.call("GET", "/api/v1/health")
        check("health", status == 200 and isinstance(health, dict) and health.get("status") == "ok" and health.get("synthetic") is True,
              "synthetic API health is OK" if status == 200 else f"HTTP {status}", checks)
        status, methods = client.call("GET", "/api/v1/auth/methods")
        check("synthetic_auth", status == 200 and methods.get("synthetic") is True and "teacher-khtn" in methods.get("subjects", []),
              "local teacher fixture is available" if status == 200 else f"HTTP {status}", checks)
        status, login = client.call("POST", "/api/v1/auth/demo", {"subject": "teacher-khtn"})
        client.csrf = login.get("csrf_token") if isinstance(login, dict) else None
        check("teacher_login", status == 200 and bool(client.csrf),
              "synthetic teacher session established; token omitted" if status == 200 else f"HTTP {status}", checks)
        status, session = client.call("GET", "/api/v1/session")
        classes = session.get("classes", []) if isinstance(session, dict) else []
        demo_class = next((row for row in classes if row.get("legacy_id") == "class-8a1"), None)
        check("scoped_session", status == 200 and bool(demo_class) and session.get("tenant", {}).get("synthetic") is True,
              "teacher sees only an explicitly synthetic assigned class" if status == 200 else f"HTTP {status}", checks)
        if not demo_class:
            raise RuntimeError("class-8a1 is not available to the local teacher fixture")
        class_id = demo_class["id"]
        status, attempts = client.call("GET", f"/api/v1/classes/{class_id}/attempts")
        attempt = (attempts.get("items") or [None])[0] if isinstance(attempts, dict) else None
        check("attempt_read", status == 200 and bool(attempt) and attempts.get("can_import") is True,
              "assessment attempt and teacher import capability are visible" if status == 200 else f"HTTP {status}", checks)
        status, students = client.call("GET", f"/api/v1/classes/{class_id}/students?{urlencode({'limit': 100})}")
        expected = manifest.get("expected", {}).get("q3_observed")
        check("roster_read", status == 200 and students.get("total") == expected,
              f"scoped roster has {students.get('total')} learners" if status == 200 else f"HTTP {status}", checks)
        status, content = client.call("GET", "/api/v1/content")
        check("content_read", status == 200 and bool(content.get("items")),
              "versioned content snapshot is available" if status == 200 else f"HTTP {status}", checks)
        if attempt:
            status, trends = client.call("GET", f"/api/v1/classes/{class_id}/concept-trends?{urlencode({'attempt_id': attempt['id']})}")
            expected_difficulty = manifest.get("expected", {}).get("q3_difficulty")
            q3 = next((row for row in trends.get("concepts", []) if row.get("question_id") == "q3"), None) if isinstance(trends, dict) else None
            # The local database is intentionally persistent. Earlier demo
            # corrections may change the starting counts, so readiness checks
            # projection shape and bounded denominators rather than requiring a
            # reset to the manifest's pristine values.
            trend_ok = bool(q3 and isinstance(q3.get("difficulty"), int)
                            and isinstance(q3.get("observed"), int)
                            and 0 <= q3["difficulty"] <= q3["observed"])
            detail = (f"q3 difficulty={q3.get('difficulty')}, observed={q3.get('observed')}"
                      f" (manifest initial difficulty={expected_difficulty})" if q3 else "q3 projection missing")
            check("trend_projection", status == 200 and trend_ok, detail if status == 200 else f"HTTP {status}", checks)
            status, metrics = client.call("GET", f"/api/v1/evaluation/metrics?{urlencode({'class_id': class_id})}")
            metrics_ok = (isinstance(metrics, dict) and isinstance(metrics.get("totals"), dict)
                          and isinstance(metrics.get("by_event"), list))
            check("metrics_read", status == 200 and metrics_ok,
                  "content-free session metrics are available" if status == 200 else f"HTTP {status}", checks)
        result["class_id"] = class_id
        result["attempt_id"] = attempt.get("id") if attempt else None
        result["calls"] = client.calls
    except (OSError, ValueError, KeyError, RuntimeError, TypeError, AttributeError) as exc:
        result["error"] = str(exc)
    result["status"] = "READY_FOR_SYNTHETIC_DEMO" if "error" not in result and checks and all(c["status"] == "PASS" for c in checks) else "BLOCKED"
    # No session token or CSRF value is ever serialized.
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["status"] == "READY_FOR_SYNTHETIC_DEMO" else 1


if __name__ == "__main__":
    raise SystemExit(main())
