"""Live local neural inference from novel text, exact source selection and stale-result rejection."""

import argparse
import json
from pathlib import Path
import subprocess
from uuid import uuid4


def rehearse(output):
    output.mkdir(parents=True, exist_ok=True)
    session = "live-ai-" + uuid4().hex[:8]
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
        run("wait", "--fn", '!document.querySelector("#workspace").hidden')
        run("open", "http://127.0.0.1:8872/algorithm-lab.html")
        run("wait", "--fn", '!document.querySelector("#measured").hidden')
        js(
            "window.liveTrace=[];const f=window.fetch;window.fetch=async(...a)=>{const r=await f(...a);if(String(a[0]).includes('/demo/retrieve'))window.liveTrace.push({status:r.status,body:await r.clone().json()});return r;};true"
        )
        js(
            "window.savedReportFetch=window.fetch;window.reportFailure=true;window.reportFaults=[];window.fetch=async(...a)=>{if(window.reportFailure && String(a[0]).includes('/demo/algorithm-report')){window.reportFaults.push({url:String(a[0]),status:503,injected:true});return new Response('{}',{status:503});}return window.savedReportFetch(...a);};true"
        )
        run("click", "#report-refresh")
        run("wait", "--fn", "!document.querySelector('#report-refresh').disabled")
        result["checks"]["live_available_without_report"] = js(
            "document.querySelector('#live-query').getClientRects().length>0 && document.querySelector('#measured').hidden"
        )
        run("screenshot", str(output.resolve() / "report-unavailable.png"))
        assert result["checks"]["live_available_without_report"], (
            "Report failure hides independent live inference"
        )
        query = "Một vật có khối lượng 500 gam và thể tích 250 cm³. Cần ôn cách tính khối lượng riêng."
        run("fill", "#live-query", query)
        run("click", "#live-submit")
        run("wait", "--fn", '!!document.querySelector("[data-live-source]")')
        result["checks"]["live_model"] = js(
            "liveTrace.length===1 && liveTrace[0].body.mode==='LIVE_EXPERIMENTAL' && liveTrace[0].body.model_sha256.length===64 && liveTrace[0].body.items[0].id==='density' && liveTrace[0].body.answer===null"
        )
        run("click", '[data-live-source="0"]')
        result["checks"]["exact_quote"] = js(
            "document.querySelector('#live-confirmed .citation').innerText===liveTrace[0].body.items[0].text"
        )
        for mode in ['lexical', 'neural', 'combined']:
            run('click', f'[data-live-mode="{mode}"]')
            result['checks']['ranking_'+mode] = js(f"JSON.stringify([...document.querySelectorAll('.live-candidates [data-document]')].map(x=>x.dataset.document))===JSON.stringify(liveTrace[0].body.rankings.{mode}.slice(0,3)) && !document.querySelector('#live-confirmed .citation')")
            run('click', '[data-live-source="0"]')
            result['checks']['quote_'+mode] = js(f"document.querySelector('#live-confirmed .citation').innerText===liveTrace[0].body.candidates.find(x=>x.id===liveTrace[0].body.rankings.{mode}[0]).text")
        result['checks']['switch_without_new_inference'] = js('liveTrace.length===1')
        result['checks']['rrf_uses_ranks_not_raw_scores'] = js("liveTrace[0].body.candidates.every(x=>Math.abs(x.fusion-(1/(61+liveTrace[0].body.candidates.filter(y=>y.lexical>x.lexical).length)+1/(61+liveTrace[0].body.candidates.filter(y=>y.cosine>x.cosine).length)))<1e-12)")
        run("screenshot", str(output.resolve() / "live-answer.png"))
        result['checks']['real_embedding_map'] = js("liveTrace[0].body.embedding_map.dimensions===384 && liveTrace[0].body.embedding_map.method==='PCA_CORPUS_ONLY' && liveTrace[0].body.embedding_map.documents.length===liveTrace[0].body.candidates.length && liveTrace[0].body.embedding_map.variance_retained>0 && liveTrace[0].body.embedding_map.variance_retained<=1 && document.querySelectorAll('[data-map-point]').length===7")
        run('click', '[data-map-source="volume"]')
        result['checks']['map_selection_clears_quote'] = js("!document.querySelector('#live-confirmed .citation') && document.querySelector('[data-map-source=volume]').getAttribute('aria-pressed')==='true'")
        run('click', '#map-confirm')
        result['checks']['map_exact_source'] = js("document.querySelector('#live-confirmed .citation').innerText===liveTrace[0].body.candidates.find(x=>x.id==='volume').text && liveTrace.length===1")
        run('set','viewport','1280','900')
        js("document.querySelector('.semantic-map').scrollIntoView({block:'start',behavior:'instant'});true")
        run('screenshot', str(output.resolve()/'semantic-map.png'))
        run('set','viewport','390','844')
        run('focus','[data-map-source=density]')
        run('press','Enter')
        result['checks']['map_keyboard_selection'] = js("document.querySelector('[data-map-source=density]').getAttribute('aria-pressed')==='true' && document.querySelector('#map-source-preview h4').innerText===liveTrace[0].body.candidates.find(x=>x.id==='density').title")
        result['checks']['map_mobile_fits'] = js("document.querySelector('.semantic-map').getBoundingClientRect().right<=innerWidth && document.documentElement.scrollWidth<=innerWidth")
        js("document.querySelector('.semantic-map').scrollIntoView({block:'start',behavior:'instant'});true")
        run('screenshot', str(output.resolve()/'semantic-map-mobile.png'))
        run('set','viewport','1280','900')
        run("click", "#live-abstain")
        result["checks"]["teacher_rejects"] = js(
            "!document.querySelector('#live-confirmed .citation')&&document.querySelector('#live-confirmed').innerText.includes('không dùng')"
        )
        run("fill", "#live-query", "Khi diện tích tiếp xúc giảm thì áp suất thay đổi ra sao?")
        result["checks"]["edit_clears_result"] = js("document.querySelector('#live-result').innerText==='' ")
        js(
            "(()=>{const f=window.fetch;window.fetch=async(...a)=>{const r=await f(...a);if(String(a[0]).includes('/demo/retrieve')){window.heldLive=true;await new Promise(resolve=>window.releaseLive=resolve);}return r;};})();true"
        )
        run("click", "#live-submit")
        run("wait", "--fn", "window.heldLive===true")
        run("fill", "#live-query", "Câu hỏi mới chưa gửi cho mô hình")
        js("window.releaseLive();true")
        run("wait", "--fn", '!document.querySelector("#live-submit").disabled')
        result["checks"]["old_answer_rejected"] = js("document.querySelector('#live-result').innerText==='' ")
        js("window.reportFailure=false;true")
        run("click", "#report-refresh")
        run("wait", "--fn", "!document.querySelector('#measured').hidden")
        result["checks"]["report_recovers"] = js(
            "document.querySelector('#btree-result').innerText.includes('20') && document.querySelector('#live-query').value==='Câu hỏi mới chưa gửi cho mô hình'"
        )
        result["report_faults"] = js("window.reportFaults")
        result["trace"] = js("window.liveTrace")
        result["errors"] = run("errors")
        result["console"] = run("console")
        result["checks"]["no_page_errors"] = not result["errors"].get("errors")
        result["pass"] = all(result["checks"].values())
    finally:
        run("close")
        (output / "live-ai.json").write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--local", action="store_true", required=True)
    p.add_argument("--evidence-dir", type=Path, required=True)
    args = p.parse_args()
    r = rehearse(args.evidence_dir)
    print(json.dumps(r["checks"]))
    raise SystemExit(0 if r["pass"] else 1)
