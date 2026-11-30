#!/usr/bin/env python3
"""Rehearse the teacher-facing candidate/check/practice workflow in a browser.

The route uses the loopback synthetic workspace only.  It selects a learner
from the current volume group, walks the rendered candidate dialog through a
reviewed exploratory check, creates a separate targeted-practice check after
teacher support, and records the exit-ticket readback.  Request bodies are
never written; the evidence contains only endpoint/status metadata and
synthetic rendered state.
"""
from __future__ import annotations

import argparse
import hashlib
from html.parser import HTMLParser
import sys
import json
from pathlib import Path
import re
import subprocess
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
PWCLI = Path.home() / ".codex" / "skills" / "playwright" / "scripts" / "playwright_cli.sh"
DEFAULT_ORIGIN = "http://127.0.0.1:8872"
sys.path.insert(0, str(ROOT))


class SheetParser(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.meta, self.parts = {}, []
        self.feed(source)
    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == 'meta':
            self.meta[values.get('name')] = values.get('content')
    def handle_data(self, data):
        self.parts.append(data)



def _run(session: str, *args: str, timeout: float = 60.0) -> tuple[int, str]:
    command = ["bash", str(PWCLI), "--session", session, *args]
    completed = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=timeout)
    return completed.returncode, completed.stdout + completed.stderr


def _result(output: str):
    match = re.search(r"### Result\n(.*?)\n### Ran Playwright code", output, flags=re.S)
    if not match:
        return None
    raw = match.group(1).strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return raw


def _code(session: str, javascript: str, timeout: float = 60.0):
    code, output = _run(session, "run-code", javascript, timeout=timeout)
    if code:
        raise RuntimeError(output[-1200:])
    value = _result(output)
    if value is None:
        raise RuntimeError("Playwright command did not return a structured result")
    return value


def rehearse(origin: str, evidence_dir: Path, *, isolated: bool = False) -> dict[str, object]:
    if not PWCLI.exists():
        raise RuntimeError(f"Playwright wrapper missing: {PWCLI}")
    evidence_dir = evidence_dir.resolve()
    evidence_dir.mkdir(parents=True, exist_ok=True)
    session = f"mvc-e05-{uuid4().hex[:10]}"
    result: dict[str, object] = {
        "environment": "isolated-local-synthetic",
        "origin": origin,
        "session": session,
        "synthetic_only": True,
        "checks": {},
        "limitations": [
            "The curriculum snapshot and learner records are synthetic internal fixtures.",
            "This demonstrates the application state machine and browser readback; it is not curriculum review or A1/A2 evidence.",
        ],
    }
    try:
        code, opened = _run(session, "open", origin)
        if code:
            raise RuntimeError(opened[-1200:])
        state = _code(session, """async () => {
          await page.evaluate(() => {
            const original = window.fetch;
            window.__mvcTrace = [];
            window.fetch = async (input, init) => {
              const raw = typeof input === 'string' ? input : input.url;
              const response = await original(input, init);
              if (raw.includes('/api/v1/')) {
                window.__mvcTrace.push({method: init?.method || 'GET', path: new URL(raw, location.href).pathname, status: response.status});
              }
              return response;
            };
          });
          await page.getByLabel('Tài khoản hư cấu').selectOption('teacher-khtn');
          await page.getByRole('button',{name:'Mở phiên thử nghiệm'}).click();
          await page.waitForSelector('#workspace:not([hidden])');
          await page.waitForTimeout(700);
          const group=await page.evaluate(async()=>{
            const classId=document.querySelector('#class-select').value;
            const attempt=document.querySelector('#assessment-select').value;
            const trend=await fetch('/api/v1/classes/'+classId+'/concept-trends?attempt_id='+attempt).then(r=>r.json());
            const volume=trend.concepts.find(x=>x.concept_id==='volume');
            const learner=trend.roster.find(x=>volume.members.includes(x.id));
            return {classId,attemptId:attempt,memberCount:volume.members.length,learner};
          });
          await page.getByRole('button',{name:'Mở hồ sơ '+group.learner.display_name}).click();
          await page.waitForTimeout(350);
          await page.getByRole('button',{name:'Tìm nội dung cần kiểm tra thêm'}).click();
          await page.waitForSelector('#workflow-dialog[open]');
          await page.waitForTimeout(350);
          const candidate=page.locator('.mvc-candidate').filter({hasText:'Đổi đơn vị thể tích'}).getByRole('button',{name:'Tạo bài kiểm tra ngắn'});
          await candidate.click();
          await page.waitForSelector('#candidate-check-form');
          await page.getByRole('button',{name:'Tạo bản kiểm tra nháp'}).click();
          await page.waitForSelector('#approve-check');
          const draftText=await page.locator('#workflow-body').innerText();
          await page.getByRole('button',{name:'Duyệt bản nháp sau khi đối chiếu'}).click();
          await page.waitForSelector('#administer-check');
          const printPath=await page.locator('[data-worksheet="student"]').getAttribute('data-check-path');
          const materialState=await page.evaluate(async path=>{
            const response=await fetch(path);const data=await response.json();
            return {state:data.state,version:data.version,attendance:data.attendance,template:data.template,content_id:data.content_id,candidate:data.candidate};
          }, printPath);
          const downloads=[];
          for (const audience of ['student','teacher']) {
            const pendingDownload=page.waitForEvent('download');
            const pendingResponse=page.waitForResponse(r=>r.url().includes('/worksheet?') && r.url().includes('audience='+audience));
            await page.locator('[data-worksheet="'+audience+'"]').click();
            const downloaded=await pendingDownload;
            await downloaded.saveAs(WORKSHEET_DESTINATION+'/'+audience+'.html');
            const response=await pendingResponse;
            downloads.push({audience,status:response.status(),hash:response.headers()['x-artifact-sha256'],filename:downloaded.suggestedFilename()});
          }
          const materialAfter=await page.evaluate(async path=>{
            const r=await fetch(path);const d=await r.json();return {state:d.state,version:d.version,attendance:d.attendance};
          },printPath);
          await page.screenshot({path:WORKSHEET_DESTINATION+'/worksheet-controls.png'});
          await page.getByRole('button',{name:'Ghi nhận và mở chấm'}).click();
          await page.waitForSelector('#review-check');
          await page.locator('#review-outcome-0').selectOption('DIFFICULTY');
          await page.locator('#review-outcome-1').selectOption('UNDERSTANDS');
          await page.locator('#review-answer-0').fill('0,25 L');
          await page.locator('#review-answer-1').fill('0,6 L');
          await page.getByRole('button',{name:'Lưu chấm và xem xét'}).click();
          await page.waitForSelector('#support-check');
          const reviewedText=await page.locator('#workflow-body').innerText();
          await page.getByRole('button',{name:'Xác nhận nội dung cần luyện'}).click();
          await page.waitForSelector('#create-targeted-practice');
          const supportedText=await page.locator('#workflow-body').innerText();
          await page.getByRole('button',{name:'Tạo luyện tập bổ sung'}).click();
          await page.waitForSelector('#approve-check');
          const practiceText=await page.locator('#workflow-body').innerText();
          await page.getByRole('button',{name:'Duyệt bản nháp sau khi đối chiếu'}).click();
          await page.waitForSelector('#administer-check');
          await page.getByRole('button',{name:'Ghi nhận và mở chấm'}).click();
          await page.waitForSelector('#review-check');
          await page.locator('#review-outcome-0').selectOption('UNDERSTANDS');
          await page.locator('#review-outcome-1').selectOption('UNDERSTANDS');
          await page.getByRole('button',{name:'Lưu chấm và xem xét'}).click();
          await page.waitForSelector('#exit-check');
          const targetedText=await page.locator('#workflow-body').innerText();
          const hasSupport=await page.locator('#support-check').count();
          await page.getByRole('button',{name:'Ghi bài kiểm tra cuối hoạt động'}).click();
          await page.waitForTimeout(500);
          const exitText=await page.locator('#workflow-body').innerText();
          await page.waitForTimeout(250);
          const trace=await page.evaluate(() => window.__mvcTrace || []);
          return {group,draftText,reviewedText,supportedText,practiceText,targetedText,hasSupport,exitText,trace,printPath,materialState,materialAfter,downloads};
        }""".replace("WORKSHEET_DESTINATION", json.dumps(str(evidence_dir))), timeout=120.0)
        materials = {}
        for audience in ['student', 'teacher']:
            path = evidence_dir / (audience + '.html')
            raw = path.read_bytes()
            parsed = SheetParser(raw.decode('utf-8'))
            expected = next(d for d in state['downloads'] if d['audience'] == audience)
            assert hashlib.sha256(raw).hexdigest() == expected['hash']
            sheet_text = ''.join(parsed.parts)
            template = state['materialState']['template']
            items = [*template['items'], template['follow_up']]
            answers = [item['answer_key'] for item in items]
            assert all(item['prompt'] in sheet_text for item in items)
            assert all(answer in sheet_text for answer in answers) if audience == 'teacher' else all(answer not in sheet_text for answer in answers)
            assert parsed.meta['mvc-template-id'] == template['id']
            materials[audience] = {'sha256': expected['hash'], 'status': expected['status'],
                'meta': parsed.meta, 'file': str(path.relative_to(ROOT)), 'answer_separation': True}
            # Render the actual downloaded bytes in a separate print-media page.
            visual = _code(session, 'async () => { const sheet = await page.context().newPage(); '
                'await sheet.setViewportSize({width:794,height:1123}); await sheet.emulateMedia({media:"print"}); '
                'await sheet.setContent(' + json.dumps(raw.decode('utf-8')) + '); '
                'const layout=await sheet.evaluate(()=>({width:innerWidth,scrollWidth:document.documentElement.scrollWidth,'
                'height:document.documentElement.scrollHeight,questions:document.querySelectorAll("li").length})); '
                'await sheet.screenshot({path:' + json.dumps(str(evidence_dir / (audience + '-print.png'))) + ',fullPage:true}); '
                'await sheet.close(); return layout; }')
            materials[audience]['layout'] = visual
            assert visual['scrollWidth'] <= visual['width'] and visual['questions'] == len(items)
        result['materials'] = materials
        result['material_readback'] = state['materialAfter']
        if isolated:
            negative = _code(session, 'async () => { return await page.evaluate(async ({path,source})=>{'
                'const session=await fetch("/api/v1/session").then(r=>r.json()); '
                'const current=await fetch("/api/v1/evidence/"+source).then(r=>r.json()); '
                'const revoked=await fetch("/api/v1/evidence/"+source+"/revoke",{method:"POST",headers:{'
                '"Content-Type":"application/json","X-CSRF-Token":session.csrf_token,"Idempotency-Key":crypto.randomUUID()},'
                'body:JSON.stringify({expected_version:current.event.version,reason:"Thu hồi nguồn hư cấu để kiểm thử phiếu in."})}); '
                'const check=await fetch(path).then(r=>r.json()); '
                'const denied=await fetch(path+"/worksheet?version="+check.version); '
                'return {revoked:revoked.status,denied:denied.status,error:(await denied.json()).error?.code};},'
                + json.dumps({'path':state['printPath'],'source':state['materialState']['candidate']['reasons']['direct_evidence'][0]['evidence_id']}) + '); }')
            result['stale_download'] = negative
            assert negative == {'revoked':200,'denied':409,'error':'STALE_CHECK'}, negative
        result["learner"] = state.get("group", {}).get("learner")
        result["trace"] = state.get("trace", [])
        result["rendered"] = {key: state.get(key, "") for key in ["draftText", "reviewedText", "supportedText", "practiceText", "targetedText", "exitText"]}
        result["checks"] = {
            "worksheet_pair": all(x['status']==200 and x['answer_separation'] for x in materials.values()),
            "worksheet_content_hash": materials['student']['meta']['mvc-content-sha256'] == materials['teacher']['meta']['mvc-content-sha256'],
            "download_does_not_administer": state['materialAfter']=={'state':'APPROVED','version':2,'attendance':[]},
            "candidate_draft": "Đổi đơn vị thể tích" in state.get("draftText", "") and "volume-check-v1" not in state.get("draftText", ""),
            "reviewed_readback": "Đã ghi kết quả" in state.get("reviewedText", ""),
            "support_boundary": "Tạo luyện tập bổ sung" in state.get("supportedText", ""),
            "targeted_practice": "Bài luyện tập bổ sung" in state.get("practiceText", "") and "volume-practice-v1" not in state.get("practiceText", ""),
            "targeted_exit_only": state.get("hasSupport") == 0 and "Ghi bài kiểm tra cuối hoạt động" in state.get("targetedText", ""),
            "exit_readback": "Chưa kết luận" in state.get("exitText", "") and "Bản ghi được đọc lại từ máy chủ" in state.get("exitText", ""),
            "api_mutations_observed": any(item.get("method") == "POST" and item.get("status") == 200 for item in state.get("trace", [])),
        }
        code, console = _run(session, 'console')
        if code:
            raise RuntimeError(console[-1200:])
        errors = [line.strip() for line in console.splitlines() if '[ERROR]' in line]
        result['console_errors'] = errors
        result['checks']['console_expected_only'] = all(
            ('/api/v1/session' in line and '401' in line)
            or (isolated and '/worksheet?' in line and '409' in line)
            for line in errors)
        result["pass"] = bool(result["checks"]) and all(result["checks"].values())
    finally:
        try:
            _run(session, "close")
        except (OSError, subprocess.SubprocessError):
            pass
    output = evidence_dir / "instructional-e05-browser.json"
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    result["artifact"] = str(output.relative_to(ROOT))
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", action="store_true", help="required safety flag for local synthetic runtime")
    parser.add_argument("--origin", default=DEFAULT_ORIGIN)
    parser.add_argument("--isolated", action="store_true")
    parser.add_argument("--evidence-dir", type=Path, default=ROOT / "evidence/codex-mvc-20260905-implementation-01")
    args = parser.parse_args()
    if not args.local:
        parser.error("only --local is supported; shared and production runtimes are refused")
    try:
        if args.isolated:
            from scripts.rehearse_handoff_isolated import isolated_runtime, _config
            with isolated_runtime(_config()) as (origin, database):
                result = rehearse(origin, args.evidence_dir, isolated=True)
            result['isolated_database_dropped'] = True
            (args.evidence_dir / 'instructional-e05-browser.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
        else:
            result = rehearse(args.origin, args.evidence_dir)
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        print(json.dumps({"pass": False, "error_type": type(exc).__name__, "error": str(exc)}))
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("pass") else 1


if __name__ == "__main__":
    raise SystemExit(main())
