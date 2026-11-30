#!/usr/bin/env python3
"""Launcher executed as ``python -I -S sandbox_exec.py`` inside the bwrap sandbox.

``-S`` skips ``site.py``, so no ``.pth`` file from the host venv runs and no host
path leaks into candidate code. That also removes both ``site-packages`` and the
editable-install path from ``sys.path``, so this script rebuilds them explicitly
before handing control to pytest, the app server, or a reproduction script.
"""
from __future__ import annotations

import importlib.metadata
import json
import os
import sys
from pathlib import Path
from typing import Literal

SITE_PACKAGES = Path(os.environ.get("FACTORY_SITE_PACKAGES", "/opt/venv/lib/python3.12/site-packages"))
WORK = Path(os.environ.get("FACTORY_WORK", "/work"))
EVIDENCE = Path(os.environ.get("FACTORY_EVIDENCE", "/evidence"))
CACHE_DIR = "/tmp"


def rebuild_path() -> None:
    for entry in (str(SITE_PACKAGES), str(WORK / "src"), str(WORK)):
        if entry not in sys.path:
            sys.path.append(entry)


def load_pytest_plugins() -> None:
    for entry_point in importlib.metadata.entry_points(group="pytest11"):
        try:
            entry_point.load()
        except Exception as exc:
            sys.stderr.write(f"sandbox_exec: plugin {entry_point.name} failed to load: {exc}\n")


def run_pytest(args: list[str]) -> int:
    import pytest

    load_pytest_plugins()
    evidence = EVIDENCE
    evidence.mkdir(parents=True, exist_ok=True)
    config = os.environ.get("FACTORY_PYTEST_CONFIG")
    default = [
        "--rootdir", str(WORK),
        "-o", "pythonpath=",
        "-p", "no:cacheprovider",
        "-o", f"cache_dir={CACHE_DIR}/pytest_cache",
        "-o", f"tmp_path_retention_count=0",
        f"--junit-xml={evidence / 'junit.xml'}",
        "-q",
    ]
    if config:
        default = ["-c", config] + default
    return pytest.main(default + list(args))


def run_serve(args: list[str]) -> int:
    import uvicorn
    from pydantic import SecretStr

    from khtn.config import Settings
    from khtn.main import create_app

    port = int(args[0]) if args else 8000
    database_url = os.environ.get("KHTN_DATABASE_URL")
    identity_url = os.environ.get("KHTN_IDENTITY_DATABASE_URL")
    if not database_url or not identity_url:
        sys.stderr.write("sandbox_exec: --serve requires KHTN_DATABASE_URL and "
                         "KHTN_IDENTITY_DATABASE_URL; refusing to start without an "
                         "explicit runtime DSN\n")
        return 2
    mode: Literal["synthetic", "production"] = (
        "production" if os.environ.get("KHTN_MODE") == "production" else "synthetic")
    settings = Settings(
        mode=mode,
        database_url=SecretStr(database_url),
        identity_database_url=SecretStr(identity_url),
    )
    log_path = EVIDENCE / "server.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log = open(log_path, "w", buffering=1)
    sys.stdout = log
    sys.stderr = log
    uvicorn.run(create_app(settings), host="127.0.0.1", port=port,
                proxy_headers=False, access_log=False)
    return 0


def run_repro(args: list[str]) -> int:
    if not args:
        sys.stderr.write("sandbox_exec: --repro requires a script path\n")
        return 2
    script = Path(args[0])
    source = script.read_text(encoding="utf-8")
    namespace = {"__name__": "__main__", "__file__": str(script)}
    try:
        exec(compile(source, str(script), "exec"), namespace)
    except SystemExit as exc:
        return int(exc.code or 0)
    except Exception:
        import traceback

        traceback.print_exc()
        return 1
    return 0


def main(argv: list[str]) -> int:
    rebuild_path()
    if not sys.path or str(SITE_PACKAGES) not in sys.path:
        sys.stderr.write("sandbox_exec: site-packages could not be restored\n")
        return 3
    mode, rest = (argv[0], argv[1:]) if argv else ("pytest", [])
    if mode == "--serve":
        return run_serve(rest)
    if mode == "--repro":
        return run_repro(rest)
    if mode == "--path-report":
        json.dump({"sys_path": sys.path, "site_packages": str(SITE_PACKAGES)},
                  sys.stdout, indent=2)
        return 0
    return run_pytest(argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
