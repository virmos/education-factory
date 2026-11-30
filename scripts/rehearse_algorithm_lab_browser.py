"""Browser gauntlet for measured retrieval, source confirmation, graph and CAP experiments."""
import argparse
import json
from pathlib import Path
import subprocess
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]


def rehearse(output):
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    session = 'algorithms-' + uuid4().hex[:10]
    result = {'environment':'isolated-local-synthetic-browser', 'checks':{}}
    def run(*args):
        if args[0] == 'click':
            run('scrollintoview', args[1])
        p = subprocess.run(['agent-browser','--session',session,'--json',*args], cwd=ROOT,
                           capture_output=True,text=True,timeout=45)
        if p.returncode:
            raise RuntimeError(p.stdout[-1500:]+p.stderr[-500:])
        data = json.loads(p.stdout)
        if not data['success']:
            raise RuntimeError(str(data.get('error')))
        return data.get('data',{})
    def js(source):
        return run('eval',source).get('result')
    try:
        run('open','http://127.0.0.1:8872')
        run('wait','--fn','!document.querySelector("#algorithm-lab-link").hidden')
        run('snapshot','-i')
        run('click','#algorithm-lab-link')
        run('wait','--fn','!document.querySelector("#measured").hidden')
        run('set','viewport','1440','1000')
        run('snapshot','-i')
        report = js("(async()=>{const r=await fetch('/api/v1/demo/algorithm-report');window.labReport=await r.json();return {status:r.status,recorded_at:labReport.recorded_at,sources:labReport.sources,btree:labReport.btree.parity,bm25:labReport.bm25.map(x=>x.parity)};})()")
        result['readback'] = report
        result['checks']['teacher_learning_story'] = js("document.querySelectorAll('.learning-story article').length===4 && document.querySelector('.learning-story').innerText.includes('học sâu') && document.querySelector('.hero').innerText.includes('Giáo viên quyết định')")
        result['checks']['measured_api_readback'] = report['status']==200 and report['btree'] and all(report['bm25'])
        result['checks']['disagreement_blocks_automatic_excerpt'] = js("document.querySelector('#retrieval-result').innerText.includes('CHƯA ĐỒNG THUẬN')&&!document.querySelector('.citation')")
        run('select','#source-choice','pressure')
        run('click','#confirm-source')
        run('wait','--fn','!!document.querySelector(".citation")')
        result['checks']['confirmed_exact_source'] = js("document.querySelector('.citation').innerText===labReport.corpus.documents.find(d=>d.id==='pressure').text && document.querySelector('#grounded-answer').innerText.includes('[pressure]')")
        run('screenshot',str(output/'retrieval-confirmed.png'))
        run('select','#source-choice','area')
        result['checks']['changing_source_clears_confirmation'] = js("!document.querySelector('.citation')")
        run('select','#query','density')
        result['checks']['query_change_clears_confirmation'] = js("!document.querySelector('.citation') && document.querySelector('#source-choice').value==='density'")
        run('select','#query','unknown')
        result['checks']['unknown_abstains'] = js("!document.querySelector('#confirm-source')&&!document.querySelector('.citation')&&document.querySelector('#retrieval-result').innerText.includes('Không có nguồn phù hợp')")
        run('select','#query','buoyancy')
        result['checks']['positive_control_restores'] = js("!!document.querySelector('#confirm-source')&&document.querySelector('.rank-table tbody tr').innerText.includes('Lực đẩy')")
        run('scrollintoview','#indexing')
        run('screenshot',str(output/'performance.png'))
        result['checks']['metric_parity'] = js("document.querySelector('#btree-result').innerText.includes((labReport.btree.scan.median_ms/labReport.btree.indexed.median_ms).toLocaleString('vi-VN',{minimumFractionDigits:1,maximumFractionDigits:1}))")
        run('select','#graph-target','density')
        result['checks']['graph_path_readback'] = js("document.querySelectorAll('.path-list li').length===Object.keys(labReport.retrieval.find(r=>r.id==='density').paths).length && document.querySelector('.path-list').innerText.includes('Thể tích')")
        result['checks']['graph_edges_do_not_cross_unrelated_nodes'] = js("[...document.querySelectorAll('.graph-map .edge')].every(edge=>{const n=edge.getTotalLength();return Array.from({length:199},(_,i)=>edge.getPointAtLength(n*(i+1)/200)).every(p=>[...document.querySelectorAll('.graph-map .node')].every(node=>{const r=node.getBBox();return !(p.x>r.x+2&&p.x<r.x+r.width-2&&p.y>r.y+2&&p.y<r.y+r.height-2);}));})")
        run('scrollintoview','#graph')
        run('screenshot',str(output/'graph.png'))
        js("window.capRequests=[];(()=>{const f=window.fetch;window.fetch=(...a)=>{capRequests.push(String(a[0]));return f(...a);};})();true")
        run('click','#read')
        result['checks']['connected_reads_match'] = js("[...document.querySelectorAll('[data-policy]')].every(x=>x.dataset.result==='AVAILABLE'&&x.dataset.version==='1')")
        run('click','#partition')
        run('click','#read')
        result['checks']['cp_requires_confirmation_even_without_write'] = js("document.querySelector('[data-policy=CP]').dataset.result==='UNAVAILABLE'&&!document.querySelector('[data-policy=AP]').classList.contains('stale')")
        run('click','#write')
        run('click','#read')
        result['checks']['cp_rejects_isolated_read'] = js("document.querySelector('[data-policy=CP]').dataset.result==='UNAVAILABLE'&&document.querySelectorAll('.replica')[0].dataset.version==='2'&&document.querySelectorAll('.replica')[1].dataset.version==='1'")
        result['checks']['ap_exposes_stale_read'] = js("document.querySelector('[data-policy=AP]').dataset.result==='AVAILABLE'&&document.querySelector('[data-policy=AP]').classList.contains('stale')&&document.querySelector('[data-policy=AP]').dataset.version==='1'")
        result['checks']['teacher_scenario_visible'] = js("document.querySelectorAll('.replica strong')[0].innerText==='Đã làm được trong lần này'&&document.querySelectorAll('.replica strong')[1].innerText==='Cần luyện thêm'&&document.querySelector('#cap-state').innerText.includes('không tự biết')")
        js("document.querySelector('#consistency').scrollIntoView({block:'start',behavior:'instant'});true")
        run('screenshot',str(output/'cap-partition.png'))
        run('click','#write')
        run('click','#read')
        result['checks']['same_label_still_old_version'] = js("[...document.querySelectorAll('.replica strong')].every(x=>x.innerText==='Cần luyện thêm')&&document.querySelector('[data-policy=AP]').classList.contains('stale')")
        run('click','#heal')
        run('click','#read')
        result['checks']['healing_converges'] = js("[...document.querySelectorAll('[data-policy]')].every(x=>x.dataset.result==='AVAILABLE'&&x.dataset.version==='3'&&!x.classList.contains('stale'))")
        result['cap_history'] = js("JSON.parse(document.querySelector('#cap-history').textContent)")
        run('click','#reset')
        result['checks']['reset_restores_initial'] = js("[...document.querySelectorAll('.replica')].every(x=>x.dataset.version==='1')&&[...document.querySelectorAll('[data-policy]')].every(x=>x.dataset.result==='IDLE')")
        result['checks']['simulation_does_not_call_server'] = js('window.capRequests.length===0')
        run('set','viewport','390','844')
        result['checks']['mobile_no_overflow'] = js('document.documentElement.scrollWidth<=innerWidth')
        run('scrollintoview','#retrieval')
        run('screenshot',str(output/'mobile.png'))
        run('set','viewport','1440','1000')
        run('scrollintoview','h1')
        run('screenshot',str(output/'observatory-desktop.png'))
        result['network'] = run('network','requests')
        result['console'] = run('console')
        result['errors'] = run('errors')
        result['checks']['no_browser_errors'] = not result['errors'].get('errors')
        # Deliberately fail the measurement read. The live UI must not retain
        # plausible measurements without their backing report.
        js("window.labOriginalFetch=window.fetch;window.fetch=(...args)=>{if(String(args[0]).includes('/api/v1/demo/algorithm-report')){window.labInjectedFailure=true;return Promise.resolve(new Response('{}',{status:503}));}return window.labOriginalFetch(...args);};true")
        run('click','#report-refresh')
        run('wait','--fn',"document.querySelector('#load-status').innerText !== 'Đang tải kết quả đo…'")
        result['checks']['failed_report_hides_measurements'] = js("window.labInjectedFailure===true&&document.querySelector('#measured').hidden&&!document.querySelector('#load-status').hidden")
        js('window.fetch=window.labOriginalFetch;true')
        run('click','#report-refresh')
        run('wait','--fn','!document.querySelector("#measured").hidden')
        result['checks']['report_recovers_after_failure'] = js('!document.querySelector("#report-refresh").disabled')
        result['pass'] = all(result['checks'].values())
    finally:
        run('close')
        (output/'algorithm-lab.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
    return result


if __name__ == '__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--local',action='store_true',required=True)
    p.add_argument('--evidence-dir',type=Path,required=True)
    args=p.parse_args()
    result=rehearse(args.evidence_dir)
    print(json.dumps(result,ensure_ascii=False,indent=2))
    raise SystemExit(0 if result['pass'] else 1)
