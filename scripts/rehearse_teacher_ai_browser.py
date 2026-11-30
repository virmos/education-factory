"""Owned local model/app processes: actual teacher inference, outage and recovery."""

import argparse
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]


def _rehearse(output, checkpoint, database):
    output.mkdir(parents=True, exist_ok=True)
    result = {"checks": {}, "environment": "isolated-local-synthetic", "promotion_allowed": False}
    processes = []
    logs = []
    session = "teacher-ai-" + uuid4().hex[:8]

    def available_port():
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            return s.getsockname()[1]

    app_port = available_port()
    model_port = available_port()
    while app_port == model_port:
        model_port = available_port()
    origin = f"http://127.0.0.1:{app_port}"
    env = {
        **os.environ,
        "PYTHONPATH": str(ROOT) + ":" + str(ROOT / "src"),
        "OMP_NUM_THREADS": "2",
        "MKL_NUM_THREADS": "2",
    }
    deployment = json.loads((ROOT / ".local/inference/deployment.json").read_text())
    if checkpoint is not None:
        from khtn.ai.relevance_model import checkpoint_hash
        manifest = json.loads((checkpoint / "manifest.json").read_text())
        identity = checkpoint_hash(checkpoint)[0]
        if identity != manifest["checkpoint_sha256"] or manifest["status"] != "EXPERIMENTAL_NOT_PROMOTED":
            raise ValueError("Expected an intact experimental checkpoint")
        deployment = {"checkpoint": str(checkpoint.resolve()), "checkpoint_sha256": identity,
                      "model_version": identity[:16], "catalog_id": manifest.get("catalog_id"),
                      "catalog_sha256": manifest.get("catalog_sha256")}
    from scripts.rehearse_handoff_isolated import _config, _dsn
    env["TEACHER_TEST_DATABASE"] = _dsn(_config(), database, "khtn_runtime")
    env["TEACHER_TEST_IDENTITY_DATABASE"] = _dsn(_config(), database, "khtn_identity")
    result["checkpoint_sha256"] = deployment["checkpoint_sha256"]

    def start(argv, port, name):
        log = (output / name).open("w")
        logs.append(log)
        p = subprocess.Popen(argv, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
        processes.append(p)
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            if p.poll() is not None:
                raise RuntimeError(f"{name} exited before readiness")
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                    return p
            except OSError:
                time.sleep(0.1)
        raise RuntimeError(f"{name} readiness timeout")

    model_args = [
        sys.executable,
        "-m",
        "ml.serve",
        "--checkpoint",
        deployment["checkpoint"],
        "--experimental",
        "--token-file",
        str(ROOT / ".local/inference/token"),
        "--port",
        str(model_port),
    ]

    def browser(*args):
        if args[0] == "click":
            browser("scrollintoview", args[1])
        p = subprocess.run(
            ["agent-browser", "--session", session, "--json", *args],
            capture_output=True,
            text=True,
            timeout=60,
        )
        r = json.loads(p.stdout)
        if p.returncode or not r["success"]:
            raise RuntimeError(p.stdout)
        return r.get("data", {})

    def js(code):
        return browser("eval", code).get("result")

    def suggest():
        count = js("window.teacherTrace.length")
        browser("click", "#suggest-concepts")
        browser(
            "wait",
            "--fn",
            f'window.teacherTrace.length>{count} && !document.querySelector("#suggest-concepts").disabled',
        )
        return js("window.teacherTrace.at(-1)")

    try:
        model = start(model_args, model_port, "model.log")
        code = f"import os;from pydantic import SecretStr;from khtn.config import local_settings;from khtn.main import create_app;import uvicorn;s=local_settings(True);s.database_url=SecretStr(os.environ['TEACHER_TEST_DATABASE']);s.identity_database_url=SecretStr(os.environ['TEACHER_TEST_IDENTITY_DATABASE']);s.model_version={deployment['model_version']!r};s.model_checkpoint_hash={deployment['checkpoint_sha256']!r};s.model_catalog_id={deployment.get('catalog_id')!r};s.model_catalog_hash={deployment.get('catalog_sha256')!r};s.public_origin={origin!r};s.ranker_url='http://127.0.0.1:{model_port}';uvicorn.run(create_app(s),host='127.0.0.1',port={app_port},access_log=False)"
        start([sys.executable, "-c", code], app_port, "app.log")
        browser("open", origin)
        browser("wait", "--fn", '!!document.querySelector("#account option[value=teacher-khtn]")')
        browser("select", "#account", "teacher-khtn")
        browser("click", "#login-form button")
        browser("wait", "--fn", '!!document.querySelector("#capture-evidence")')
        js(
            "window.teacherTrace=[];(()=>{const f=window.fetch;window.fetch=async(...a)=>{const r=await f(...a);if(String(a[0]).endsWith('/suggestions'))window.teacherTrace.push({url:String(a[0]),status:r.status,body:await r.clone().json()});return r;};})();true"
        )
        browser("click", "#capture-evidence")
        browser("wait", "--fn", 'document.querySelector("#capture-student").options.length>1')
        browser(
            "select", "#capture-student", js('document.querySelector("#capture-student").options[1].value')
        )
        browser(
            "fill",
            "#capture-text",
            "Em đổi 250 cm³ sang lít nhưng chưa giải thích được vì sao phải chia cho 1000.",
        )
        browser("click", "#capture-form button")
        browser("wait", "--fn", '!!document.querySelector("#suggest-concepts")')
        healthy = suggest()
        result["healthy"] = healthy
        result["checks"]["actual_trained_model"] = (
            healthy["status"] == 200
            and healthy["body"]["mode"] == "EXPERIMENTAL_TRAINED"
            and healthy["body"]["checkpoint_sha256"] == deployment["checkpoint_sha256"]
        )
        result["checks"]["teacher_still_decides"] = js(
            "document.querySelector('#review-direction').value==='' && !document.querySelector('#review-confirm').checked"
        )
        if healthy["body"]["items"]:
            browser("select", "#review-concept", "volume")
            browser("select", "#review-task", "0")
            browser("click", "[data-suggested-concept]")
            result["checks"]["ai_choice_clears_task_context"] = js(
                "document.querySelector('#review-task').value==='' && document.querySelector('#review-family').value==='' && document.querySelector('#review-rubric').value===''"
            )
        else:
            result["checks"]["explicit_abstention"] = js(
                "document.querySelector('#concept-suggestions').innerText.includes('chưa đủ chắc chắn')"
            )
        browser("screenshot", str(output.resolve() / "trained-suggestions.png"))
        model.terminate()
        model.wait(timeout=20)
        failed = suggest()
        result["outage"] = failed
        result["checks"]["real_outage_manual_fallback"] = (
            failed["body"]["mode"] == "MANUAL"
            and failed["body"]["reason"] == "MODEL_TIMEOUT_OR_INVALID"
            and not failed["body"]["items"]
        )
        result["checks"]["old_suggestions_removed"] = js(
            "!document.querySelector('[data-suggested-concept]') && document.querySelector('#concept-suggestions').innerText.includes('thủ công')"
        )
        browser("screenshot", str(output.resolve() / "model-unavailable.png"))
        start(model_args, model_port, "model-recovery.log")
        recovered = suggest()
        result["recovery"] = recovered
        result["checks"]["same_model_recovers"] = (
            recovered["body"]["mode"] == "EXPERIMENTAL_TRAINED"
            and recovered["body"]["checkpoint_sha256"] == deployment["checkpoint_sha256"]
        )
        result["checks"]["observation_not_approved"] = js(
            "document.querySelector('#workflow-title').innerText.includes('Chờ xác nhận') && !document.querySelector('#review-confirm').checked"
        )
        browser("click", "#workflow-close")
        browser("click", "#capture-evidence")
        browser("wait", "--fn", 'document.querySelector("#capture-student").options.length>1')
        browser("select", "#capture-student", js('document.querySelector("#capture-student").options[1].value'))
        browser("fill", "#capture-text", "Chưa có bài làm để biết học sinh thực hiện nội dung nào.")
        browser("click", "#capture-form button")
        browser("wait", "--fn", '!!document.querySelector("#suggest-concepts")')
        absent = suggest()
        result["absent_work"] = absent
        result["checks"]["absent_work_abstains"] = (
            absent["status"] == 200 and absent["body"]["reason"] == "SCOPE_INSUFFICIENT_EVIDENCE"
            and not absent["body"]["items"]
        )
        result["checks"]["absent_work_explained_without_outage_claim"] = js(
            "document.querySelector('#concept-suggestions').innerText.includes('Hãy bổ sung câu trả lời') && !document.querySelector('#concept-suggestions').innerText.includes('mô hình chưa sẵn sàng') && !document.querySelector('[data-suggested-concept]')"
        )
        result["checks"]["absent_work_still_unapproved"] = js(
            "!document.querySelector('#review-confirm').checked && document.querySelector('#review-direction').value===''"
        )
        browser("screenshot", str(output.resolve() / "absent-work.png"))
        result["errors"] = browser("errors")
        result["console"] = browser("console")
        result["checks"]["no_page_errors"] = not result["errors"].get("errors")
        result["pass"] = all(result["checks"].values())
    finally:
        try:
            browser("close")
        finally:
            for p in reversed(processes):
                if p.poll() is None:
                    p.terminate()
                    p.wait(timeout=20)
            for log in logs:
                log.close()
            (output / "teacher-ai.json").write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result


def rehearse(output, checkpoint=None):
    from scripts.rehearse_handoff_isolated import isolated_runtime, _config
    with isolated_runtime(_config(), import_results=False) as (_, database):
        result = _rehearse(output, checkpoint, database)
    result["disposable_database_dropped"] = True
    (output / "teacher-ai.json").write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--local", action="store_true", required=True)
    p.add_argument("--evidence-dir", type=Path, required=True)
    p.add_argument("--checkpoint", type=Path)
    a = p.parse_args()
    r = rehearse(a.evidence_dir, a.checkpoint)
    print(r["checks"])
    raise SystemExit(0 if r["pass"] else 1)
