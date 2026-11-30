"""Teacher names -> exact comparison context -> authoritative source readback."""

import argparse
import json
from pathlib import Path
import subprocess
from uuid import uuid4


def rehearse(output):
    output.mkdir(parents=True, exist_ok=True)
    session = "review-form-" + uuid4().hex[:8]
    result = {"checks": {}, "environment": "isolated-local-synthetic"}

    def run(*args):
        if args[0] == "click":
            run("scrollintoview", args[1])
        p = subprocess.run(
            ["agent-browser", "--session", session, "--json", *args],
            capture_output=True,
            text=True,
            timeout=60,
        )
        data = json.loads(p.stdout)
        if p.returncode or not data["success"]:
            raise RuntimeError(p.stdout)
        return data.get("data", {})

    def js(code):
        return run("eval", code).get("result")

    try:
        run("open", "http://127.0.0.1:8872")
        run("wait", "--fn", '!!document.querySelector("#account option[value=teacher-khtn]")')
        run("select", "#account", "teacher-khtn")
        run("click", "#login-form button")
        run("wait", "--fn", '!!document.querySelector("#capture-evidence")')
        js(
            "window.reviewTrace=[];(()=>{const f=window.fetch;window.fetch=async(...a)=>{const r=await f(...a);if(String(a[0]).includes('/evidence'))window.reviewTrace.push({url:String(a[0]),status:r.status,method:a[1]?.method||'GET',body:await r.clone().json()});return r;};})();true"
        )
        result["initial_assessment_labels"] = js("document.querySelector('#assessment-select').innerText")
        run("click", "#capture-evidence")
        run("wait", "--fn", 'document.querySelector("#capture-student").options.length>1')
        student = js('document.querySelector("#capture-student").options[1].value')
        run("select", "#capture-student", student)
        run(
            "fill",
            "#capture-text",
            "Ghi chép thử nghiệm giao diện: em đổi 250 cm³ sang lít và trình bày phép chia.",
        )
        run("click", "#capture-form button")
        run("wait", "--fn", '!!document.querySelector("#review-concept")')
        run("screenshot", str(output.resolve() / "review-form.png"))
        result["checks"]["named_task_selector"] = js('!!document.querySelector("#review-task")')
        assert result["checks"]["named_task_selector"], "Teacher must still enter raw comparison identifiers"
        run("select", "#review-concept", "volume")
        result["checks"]["no_silent_default"] = js(
            '!document.querySelector("#review-task").value && !document.querySelector("#review-family").value'
        )
        run("select", "#review-task", "0")
        result["checks"]["exact_source_pair"] = js(
            'document.querySelector("#review-family").value==="volume-basic" && document.querySelector("#review-rubric").value==="volume-v1" && document.querySelector("#review-task-preview").innerText.includes("0,25")'
        )
        run("select", "#review-concept", "chemistry")
        result["checks"]["concept_change_clears_pair"] = js(
            '!document.querySelector("#review-task").value && !document.querySelector("#review-family").value && !document.querySelector("#review-rubric").value'
        )
        run("select", "#review-concept", "volume")
        run("select", "#review-task", "0")
        run("select", "#review-direction", "UNDERSTANDS")
        run("fill", "#review-conditions", "Tự làm, không có gợi ý")
        run("check", "#review-confirm")
        run("screenshot", str(output.resolve() / "selected-task.png"))
        run("click", "#review-form button[type=submit]")
        run(
            "wait",
            "--fn",
            'window.reviewTrace.some(x=>x.method==="POST" && x.url.endsWith("/approve") && x.status===200)',
        )
        run("wait", "--fn", 'document.querySelector("#workflow-title").innerText.includes("Đã xác nhận")')
        result["readback"] = js(
            'window.reviewTrace.filter(x=>x.method==="GET" && x.body.current?.status==="APPROVED").at(-1)?.body'
        )
        a = result["readback"]["current"]["assertions"][0]
        result["checks"]["saved_exact_context"] = (
            a["task_family"] == "volume-basic"
            and a["rubric_version"] == "volume-v1"
            and a["concept_id"] == "volume"
            and a["conditions"] == "Tự làm, không có gợi ý"
        )
        result["checks"]["confirmed_starts_at_top"] = js(
            "document.querySelector('#workflow-dialog').scrollTop===0"
        )
        run("screenshot", str(output.resolve() / "approved.png"))
        result["checks"]["confirmed_view_not_another_form"] = js(
            "document.querySelector('#review-form').hidden && !!document.querySelector('#edit-observation')"
        )
        assert result["checks"]["confirmed_view_not_another_form"], (
            "Approval immediately exposes a blank correction form"
        )
        js("window.postsBeforeCancel=window.reviewTrace.filter(x=>x.method==='POST').length;true")
        run("click", "#edit-observation")
        run("fill", "#review-text", "Bản nháp chưa lưu")
        run("click", "#cancel-observation-edit")
        result["checks"]["cancel_discards_without_write"] = js(
            "document.querySelector('#review-form').hidden && window.reviewTrace.filter(x=>x.method==='POST').length===window.postsBeforeCancel"
        )
        run("click", "#edit-observation")
        result["checks"]["reopen_restores_saved_text"] = js(
            "!document.querySelector('#review-form').hidden && document.querySelector('#review-text').value.includes('250 cm³') && !document.querySelector('#review-text').value.includes('Bản nháp')"
        )
        # Correction must retain the old comparison pair only by explicit choice.
        run("select", "#review-concept", "volume")
        run("select", "#review-task", "0")
        run("select", "#review-direction", "UNDERSTANDS")
        run("fill", "#review-reason", "Đọc lại ghi chép và bổ sung điều kiện thực hiện.")
        run("fill", "#review-conditions", "Tự làm, có kiểm tra lại đơn vị")
        run("check", "#review-confirm")
        run("click", "#review-form button[type=submit]")
        run(
            "wait",
            "--fn",
            "window.reviewTrace.some(x=>x.method==='GET' && x.body.current?.assertions?.[0]?.conditions==='Tự làm, có kiểm tra lại đơn vị')",
        )
        preserved = js(
            "window.reviewTrace.filter(x=>x.method==='GET' && x.body.current?.assertions?.[0]?.conditions==='Tự làm, có kiểm tra lại đơn vị').at(-1).body"
        )
        result["checks"]["correction_keeps_pair"] = (
            preserved["current"]["assertions"][0]["task_family"] == "volume-basic"
            and preserved["current"]["assertions"][0]["rubric_version"] == "volume-v1"
        )
        run("click", "#edit-observation")
        run("select", "#review-concept", "volume")
        run("select", "#review-task", "custom")
        run("fill", "#review-family", "Bài tự soạn đổi thể tích chai")
        run("fill", "#review-rubric", "Tiêu chí đổi đơn vị tháng 9")
        run("fill", "#review-reason", "Đối chiếu lại: ghi chép thuộc bài tự soạn.")
        run("select", "#review-direction", "UNDERSTANDS")
        run("fill", "#review-conditions", "Tự làm, không có gợi ý")
        run("check", "#review-confirm")
        run("click", "#review-form button[type=submit]")
        run(
            "wait",
            "--fn",
            "window.reviewTrace.some(x=>x.method==='GET' && x.body.current?.assertions?.[0]?.task_family==='Bài tự soạn đổi thể tích chai')",
        )
        custom = js(
            "window.reviewTrace.filter(x=>x.method==='GET' && x.body.current?.assertions?.[0]?.task_family==='Bài tự soạn đổi thể tích chai').at(-1).body"
        )
        result["checks"]["custom_pair_roundtrip"] = (
            custom["current"]["assertions"][0]["rubric_version"] == "Tiêu chí đổi đơn vị tháng 9"
        )
        result["checks"]["old_revision_preserved"] = any(
            a.get("task_family") == "volume-basic"
            for x in custom["revisions"]
            for a in x.get("assertions", [])
        )
        result["custom_readback"] = custom
        run("screenshot", str(output.resolve() / "custom-corrected.png"))
        result["checks"]["assessment_name_vietnamese"] = js(
            "!document.querySelector('#assessment-select').innerText.includes('mvc-assessment') && document.querySelector('#assessment-select').innerText.includes('Bài đánh giá')"
        )
        result["checks"]["paired_assessment_labels"] = js(
            "Array.from(document.querySelector('#assessment-select').options).every(o=>Array.from(document.querySelector('#import-attempt').options).some(i=>i.value===o.value && i.text===o.text))"
        )
        result["trace"] = js("window.reviewTrace")
        result["errors"] = run("errors")
        result["console"] = run("console")
        result["checks"]["no_page_errors"] = not result["errors"].get("errors")
        result["pass"] = all(result["checks"].values())
    finally:
        run("close")
        (output / "review-form.json").write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--local", required=True, action="store_true")
    p.add_argument("--evidence-dir", required=True, type=Path)
    a = p.parse_args()
    r = rehearse(a.evidence_dir)
    print(r["checks"])
    raise SystemExit(0 if r["pass"] else 1)
