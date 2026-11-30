from __future__ import annotations

import base64
import contextlib
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import urlopen

from tests.integration import conftest
from tests.integration.conftest import login

ROOT = Path(__file__).resolve().parents[2]
ARTIFACT_ENV = "KHTN_DATA_ARTIFACTS"
ARTIFACT_SUFFIX = "__"


def artifact_dir() -> Path | None:
    raw = os.environ.get(ARTIFACT_ENV)
    return Path(raw) if raw else None


def emit(kind: str, name: str, payload, *, native: bool = True) -> Path | None:
    base = artifact_dir()
    if base is None:
        return None
    base.mkdir(parents=True, exist_ok=True)
    if isinstance(payload, (bytes, bytearray)):
        encoding, data = "base64", base64.b64encode(bytes(payload)).decode("ascii")
    else:
        encoding, data = "text", payload
    envelope = {"type": kind, "name": name, "native": bool(native),
                "encoding": encoding, "payload": data}
    path = base / f"{kind}{ARTIFACT_SUFFIX}{name}.json"
    path.write_text(json.dumps(envelope, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
    return path


@contextlib.contextmanager
def pg():
    config = _template_config()
    generator = conftest.pg_app.__wrapped__(config)
    value = next(generator)
    try:
        yield value
    finally:
        with contextlib.suppress(StopIteration):
            next(generator)


def _template_config():
    sandbox = os.environ.get("KHTN_SANDBOX_PG_CONFIG")
    if sandbox and Path(sandbox).exists():
        return conftest._sandbox_config(json.loads(Path(sandbox).read_text()))
    path = ROOT / ".local" / "database.json"
    if not path.exists():
        raise RuntimeError("PostgreSQL prerequisite missing: run scripts/dev_database.py")
    config = json.loads(path.read_text())
    if not conftest._template_ready(config):
        conftest.build_template(config)
    return config


@contextlib.contextmanager
def serve(app):
    settings = app.state.settings

    def _dsn(value):
        return value.get_secret_value() if hasattr(value, "get_secret_value") else str(value)

    database_url = _dsn(settings.database_url)
    identity_url = _dsn(settings.identity_database_url)
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    origin = f"http://127.0.0.1:{port}"
    code = ("from khtn.config import Settings; from khtn.main import create_app; import uvicorn; "
            f"s=Settings(mode='synthetic', database_url={database_url!r}, "
            f"identity_database_url={identity_url!r}, public_origin={origin!r}); "
            f"uvicorn.run(create_app(s), host='127.0.0.1', port={port}, proxy_headers=False, "
            "access_log=False)")
    environment = dict(os.environ, KHTN_MODE="synthetic", KHTN_DATABASE_URL=database_url,
                       KHTN_IDENTITY_DATABASE_URL=identity_url, KHTN_PUBLIC_ORIGIN=origin)
    log_path = Path(os.environ.get("HARNESS_SERVER_LOG", ROOT / ".local" / "harness-server.log"))
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_handle = open(log_path, "w", buffering=1)
    process = subprocess.Popen([sys.executable, "-c", code], cwd=ROOT, env=environment,
                               stdout=log_handle, stderr=subprocess.STDOUT)
    try:
        ready = False
        for _ in range(80):
            if process.poll() is not None:
                log_handle.flush()
                tail = log_path.read_text(errors="replace")[-4000:]
                raise RuntimeError(f"served app exited with {process.returncode}: {tail}")
            try:
                with urlopen(f"{origin}/api/v1/health", timeout=1) as response:
                    if response.status == 200:
                        ready = True
                        break
            except OSError:
                pass
            time.sleep(0.25)
        if not ready:
            log_handle.flush()
            tail = log_path.read_text(errors="replace")[-4000:]
            raise RuntimeError(f"served app did not become ready; log at {log_path}:\n{tail}")
        yield origin
    finally:
        process.terminate()
        try:
            process.wait(timeout=8)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
        log_handle.close()


def emit_browser(browser, name: str) -> dict:
    trace = {
        "url": browser.eval("() => location.href"),
        "title": browser.eval("() => document.title"),
        "screenshot_present": True,
    }
    emit("browser-trace", name, trace)
    emit("network-log", name, browser.network())
    emit("console-log", f"{name}-errors", browser.console_errors())
    shot = browser.screenshot(name)
    if shot is not None and Path(shot).is_file():
        emit("screenshot", name, Path(shot).read_bytes())
    return trace


__all__ = ["ARTIFACT_ENV", "ARTIFACT_SUFFIX", "artifact_dir", "emit", "emit_browser",
           "login", "pg", "serve"]

