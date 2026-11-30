"""Vietnamese result correction and untouched-row control in a disposable workspace."""

import argparse
import json
from pathlib import Path
import subprocess
from uuid import uuid4
from scripts.rehearse_handoff_isolated import isolated_runtime, _config


def rehearse(origin, output):
    output.mkdir(parents=True, exist_ok=True)
    session = "result-language-" + uuid4().hex[:8]
    result = {"checks": {}, "environment": "disposable-local-synthetic"}

    def run(*args):
        if args[0] == "click":
            run("scrollintoview", args[1])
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
        return run("eval", code).get("result")

    try:
        run("open", origin)
        run("wait", "--fn", '!!document.querySelector("#account option[value=teacher-khtn]")')
        run("select", "#account", "teacher-khtn")
        run("click", "#login-form button")
        run("wait", "--fn", '!!document.querySelector("[data-group-concept=volume]")')
        js(
            "window.resultTrace=[];(()=>{const f=window.fetch;window.fetch=async(...a)=>{const r=await f(...a);if(String(a[0]).includes('/results/'))window.resultTrace.push({url:String(a[0]),status:r.status,method:a[1]?.method||'GET',body:await r.clone().json()});return r;};})();true"
        )
        run("click", "[data-group-concept=volume]")
        control = js("document.querySelectorAll('[data-source]')[1].dataset.source")
        result["control_before"] = js(
            f"fetch('/api/v1/evidence/{control}').then(r=>r.json()).then(r=>r.current)"
        )
        run("click", "[data-source]")
        run("wait", "--fn", '!!document.querySelector("#open-result-correction")')
        run("click", "#workflow-body details summary")
        result.setdefault("source_texts", []).append(js("document.querySelector('#workflow-body').innerText"))
        run("screenshot", str(output.resolve() / f"source-{len(result['source_texts'])}.png"))
        run("click", "#open-result-correction")
        run("wait", "--fn", '!!document.querySelector("#result-outcome")')
        result["before"] = js("window.resultTrace.at(-1).body")
        result["checks"]["vietnamese_option_labels"] = js(
            "Array.from(document.querySelector('#result-outcome').options).every(o=>!['UNDERSTOOD','DIFFICULTY','NEEDS_REVIEW'].some(code=>o.text.includes(code)))"
        )
        run("screenshot", str(output.resolve() / "correction.png"))
        assert result["checks"]["vietnamese_option_labels"], "Machine outcome codes still visible"
        run("select", "#result-outcome", "UNDERSTOOD")
        run("fill", "#result-answer", "0,25")
        run("select", "#result-unit", "L")
        run("fill", "#result-reason", "Đối chiếu bài gốc: em đã đổi đúng đơn vị.")
        run("check", "#result-confirm")
        run("click", "#result-correction-form button[type=submit]")
        run("wait", "--fn", "window.resultTrace.some(r=>r.method==='POST' && r.status===200)")
        run("wait", "--fn", '!!document.querySelector("#open-result-correction")')
        run("click", "#workflow-body details summary")
        result.setdefault("source_texts", []).append(js("document.querySelector('#workflow-body').innerText"))
        run("screenshot", str(output.resolve() / f"source-{len(result['source_texts'])}.png"))
        run("click", "#open-result-correction")
        run("wait", "--fn", '!!document.querySelector("#result-outcome")')
        result["after"] = js("window.resultTrace.filter(r=>r.method==='GET').at(-1).body")
        p = result["after"]["current"]["payload"]
        result["checks"]["exact_saved_result"] = (
            p["outcome_code"] == "UNDERSTOOD" and p["recorded_answer"] == "0,25" and p["recorded_unit"] == "L"
        )
        run("click", "#workflow-body details summary")
        result["checks"]["history_translated"] = js(
            "!['UNDERSTOOD','DIFFICULTY','NEEDS_REVIEW'].some(code=>document.querySelector('#workflow-body details').innerText.includes(code))"
        )
        result["checks"]["history_preserved"] = any(
            h["id"] == result["before"]["current"]["id"]
            and h["payload"] == result["before"]["current"]["payload"]
            for h in result["after"]["history"]
        )
        result["control_after"] = js(
            f"fetch('/api/v1/evidence/{control}').then(r=>r.json()).then(r=>r.current)"
        )
        result["checks"]["other_student_unchanged"] = result["control_after"] == result["control_before"]
        run("screenshot", str(output.resolve() / "corrected-history.png"))
        result["trace"] = js("window.resultTrace")
        result["errors"] = run("errors")
        result["console"] = run("console")
        result["checks"]["no_page_errors"] = not result["errors"].get("errors")
        result["checks"]["source_labels_translated"] = all(not any(code in text for code in ["q3 ·", "UNDERSTOOD", "DIFFICULTY"]) for text in result["source_texts"])
        result["pass"] = all(result["checks"].values())
    finally:
        run("close")
        (output / "result-language.json").write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--local", action="store_true", required=True)
    p.add_argument("--evidence-dir", type=Path, required=True)
    a = p.parse_args()
    with isolated_runtime(_config()) as (origin, database):
        r = rehearse(origin, a.evidence_dir)
    print(r["checks"])
    raise SystemExit(0 if r["pass"] else 1)
