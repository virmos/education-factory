#!/usr/bin/env python3
"""Fresh 164-row browser import in a disposable local database; no user DB writes."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import subprocess
import sys
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.rehearse_handoff_isolated import isolated_runtime, _config
from scripts.rehearse_reporting_browser import _run, _code, _console_errors

ROOT = Path(__file__).resolve().parents[1]


def rehearse(origin: str, destination: Path):
    session = 'mvc-import-' + uuid4().hex[:10]
    destination.mkdir(parents=True, exist_ok=True)
    try:
        code, opened = _run(session, 'open', origin)
        if code:
            raise RuntimeError(opened[-800:])
        _run(session, 'snapshot')
        result = _code(session, r'''async () => {
          const trace=[];
          const previews=[];
          page.on('response', async response => {
            if (!response.url().includes('/api/v1/')) return;
            const url={pathname:'/api/v1/' + response.url().split('/api/v1/')[1].split('?')[0]};
            trace.push({method:response.request().method(),path:url.pathname,status:response.status()});
            if (url.pathname.includes('/imports/results/previews') && response.status()===200) {
              const b=await response.json();
              previews.push({id:b.id,version:b.version,state:b.state,valid:b.valid,invalid:b.invalid,
                created:b.created,replayed:b.replayed});
            }
          });
          await page.getByLabel('Tài khoản hư cấu').selectOption('teacher-khtn');
          await page.getByRole('button',{name:'Mở phiên thử nghiệm'}).click();
          await page.waitForSelector('#roster tr');
          await page.waitForFunction(()=>document.querySelector('#import-attempt')?.value);
          const classId=await page.locator('#class-select').inputValue();
          const attempt=await page.locator('#import-attempt').inputValue();
          const read=async()=>page.evaluate(async({classId,attempt})=>{
            const a=await fetch(`/api/v1/classes/${classId}/concept-trends?attempt_id=${attempt}`);
            const trends=await a.json();
            const b=await fetch(`/api/v1/classes/${classId}/students?limit=100`);
            return {status:a.status,concepts:trends.concepts.map(c=>({question:c.question_id,observed:c.observed,difficulty:c.difficulty})),roster:(await b.json()).total};
          },{classId,attempt});
          const before=await read();
          await page.waitForSelector('#assessment-overview[aria-busy="false"]');
          const overviewBefore=await page.locator('#assessment-overview').innerText();
          const templateWait=page.waitForEvent('download');
          await page.locator('#import-template').click();
          const template=await templateWait;
          await template.saveAs(__TEMPLATE_DEST__);
          const templateName=template.suggestedFilename();
          await page.locator('#imports-workspace details summary').click();
          const codeGuide=await page.locator('#import-code-guide').innerText();
          await page.screenshot({path:__GUIDE_DEST__,fullPage:false});
          const emptyFileLabel=await page.locator('#import-file-name').innerText();
          const pickerText=await page.locator('.teacher-file-picker').innerText();
          await page.locator('#import-file').setInputFiles('demo/mvc-v1/results-vietnamese-invalid.csv');
          const selectedFileLabel=await page.locator('#import-file-name').innerText();
          await page.locator('#import-preview-button').click();
          await page.waitForSelector('[data-import-value]');
          const invalid={text:await page.locator('#import-preview').innerText(),rows:await page.locator('#import-preview tbody tr').count(),commit:await page.locator('#import-commit').count()};
          const afterInvalid=await read();
          await page.locator('[data-import-value]').fill('L');
          await page.locator('[data-import-reason]').fill('Đối chiếu đơn vị trên phiếu chấm hư cấu');
          await page.locator('#import-preview-next').click();
          const preserved=await page.locator('[data-import-value]').inputValue()==='L';
          await page.locator('#import-correct').click();
          await page.waitForSelector('#import-confirm');
          await page.locator('#import-commit').click();
          await page.waitForFunction(()=>document.querySelector('#status').textContent.includes('Cần xác nhận'));
          const afterUnconfirmed=await read();
          await page.locator('#import-confirm').check();
          await page.locator('#import-commit').click();
          await page.waitForFunction(()=>document.querySelector('#import-message').textContent.includes('Đã nhập 164'));
          const createdText=await page.locator('#import-message').innerText();
          const after=await read();
          let overviewRefreshed=true;
          try {await page.waitForFunction(()=>document.querySelector('#assessment-overview')?.innerText.includes('164 / 168'),null,{timeout:4000});}
          catch (_) {overviewRefreshed=false;}
          const overviewAfter=await page.locator('#assessment-overview').innerText();
          const overviewCounts=await page.locator('.overview-bar strong').allTextContents();
          await page.locator('#assessment-overview').scrollIntoViewIfNeeded();
          await page.screenshot({path:__OVERVIEW_DEST__,fullPage:false});
          const id=previews.find(p=>p.created===164)?.id;
          const committed=await page.evaluate(async id=>{
            const r=await fetch(`/api/v1/imports/results/previews/${id}`);const b=await r.json();
            return {status:r.status,id:b.id,state:b.state,version:b.version};
          },id);
          await page.locator('#import-file').setInputFiles('demo/mvc-v1/results-valid.csv');
          await page.locator('#import-preview-button').click();
          await page.waitForSelector('#import-confirm');
          await page.locator('#import-confirm').check();
          await page.locator('#import-commit').click();
          await page.waitForFunction(()=>document.querySelector('#import-message').textContent.includes('lần lặp lại: 164'));
          const replayText=await page.locator('#import-message').innerText();
          const replay=await read();
          await page.locator('#import-file').evaluate(async input=>{
            const source=await input.files[0].text();
            const transfer=new DataTransfer();
            transfer.items.add(new File([source],'<b data-filename-probe>fixture.csv',{type:'text/csv'}));
            input.files=transfer.files;
            input.dispatchEvent(new Event('change',{bubbles:true}));
          });
          await page.locator('#import-preview-button').click();
          await page.waitForFunction(()=>document.querySelector('.mvc-import-summary strong')?.textContent.includes('fixture'));
          const filenameLiteral=await page.locator('.mvc-import-summary strong').innerText();
          const filenameInjected=await page.locator('[data-filename-probe]').count();
          await page.locator('#imports-workspace').scrollIntoViewIfNeeded();
          return {emptyFileLabel,pickerText,selectedFileLabel,filenameLabel:await page.locator('#import-file-name').innerText(),overviewBefore,overviewAfter,overviewCounts,overviewRefreshed,codeGuide,templateName,before,afterInvalid,afterUnconfirmed,invalid,preserved,createdText,after,committed,replayText,replay,previews,trace,filenameLiteral,filenameInjected};
        }'''.replace('__OVERVIEW_DEST__',json.dumps(str(destination.resolve()/'overview-after-import.png'))).replace('__TEMPLATE_DEST__',json.dumps(str(destination.resolve()/'downloaded-template.csv'))).replace('__GUIDE_DEST__',json.dumps(str(destination.resolve()/'code-guide.png'))), timeout=90)
        # The CLI yields when the native chooser opens; complete it in a separate command.
        code, chooser = _run(session, 'run-code', "async () => {await page.locator('#import-file').focus();await page.locator('#import-file').press('Space');}")
        if code or '[File chooser]' not in chooser:
            raise RuntimeError('Keyboard did not open native file chooser: '+chooser[:1000])
        code, uploaded = _run(session, 'upload', 'demo/mvc-v1/results-vietnamese-invalid.csv')
        if code:
            raise RuntimeError(uploaded[:1000])
        result['keyboard_selected_name'] = _code(session, "async () => await page.locator('#import-file-name').innerText()")
        errors = _console_errors(session)
        from khtn.domain.imports import VI_HEADERS
        template_rows=list(csv.reader((destination/'downloaded-template.csv').read_text(encoding='utf-8-sig').splitlines()))
        checks = {
            'keyboard_file_picker_vietnamese': result['keyboard_selected_name']=='results-vietnamese-invalid.csv' and result['emptyFileLabel']=='Chưa chọn tệp' and result['pickerText']=='Chọn tệp CSV' and result['selectedFileLabel']=='results-vietnamese-invalid.csv' and result['filenameLabel']==result['filenameLiteral'],
            'overview_plain_vietnamese': not any(x in result['overviewAfter'] for x in ['q3','ĐƯỜNG MINH CHỨNG','nguồn đã đọc','độ phủ']) and 'Cách sử dụng kết quả' in result['overviewAfter'],
            'overview_fresh_after_commit': result['overviewRefreshed'] and result['overviewCounts']==['3 / 42','0 / 42','11 / 42','0 / 38'] and '0 / 168' in result['overviewBefore'],
            'question_code_guide': 'q3' in result['codeGuide'] and 'volume' in result['codeGuide'] and 'Câu 3' in result['codeGuide'],
            'downloaded_vietnamese_template': template_rows==[VI_HEADERS] and result['templateName']=='mau-ket-qua-tieng-viet.csv',
            'invalid_164_rows': '163 hợp lệ · 1 lỗi' in result['invalid']['text'],
            'filename_is_text': result['filenameInjected'] == 0 and result['filenameLiteral'] == '<b data-filename-probe>fixture.csv',
            'bounded_preview': result['invalid']['rows'] == 40,
            'invalid_cannot_commit': result['invalid']['commit'] == 0,
            'preview_does_not_write': result['before'] == result['afterInvalid'] == result['afterUnconfirmed'],
            'correction_survives_pager': result['preserved'],
            'created_164': any(p.get('created') == 164 and p.get('replayed') == 0 for p in result['previews']),
            'committed_readback': result['committed']['state'] == 'COMMITTED' and result['committed']['status'] == 200,
            'replay_164': any(p.get('created') == 0 and p.get('replayed') == 164 for p in result['previews']),
            'no_replay_inflation': result['after'] == result['replay'],
            'unaffected_roster': result['before']['roster'] == result['after']['roster'] == 42,
            'q3_oracle': any(c == {'question':'q3','observed':42,'difficulty':11} for c in result['after']['concepts']),
            'console_expected_only': all('/api/v1/session' in e and '401' in e for e in errors),
        }
        screenshot = destination.resolve() / 'import-e01.png'
        _code(session, 'async () => {await page.screenshot({path:' + json.dumps(str(screenshot)) + ',fullPage:false});return true;}')
        result.update(checks=checks, console_errors=errors, synthetic_only=True,
                      screenshot=str(screenshot.relative_to(ROOT)))
        result['pass'] = all(checks.values())
        return result
    finally:
        _run(session, 'close')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--local', action='store_true', required=True)
    parser.add_argument('--evidence-dir', type=Path, required=True)
    args = parser.parse_args()
    try:
        with isolated_runtime(_config(), import_results=False) as (origin, database):
            result = rehearse(origin, args.evidence_dir)
        result['isolated_database_dropped'] = True
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        result = {'pass': False, 'error_type': type(exc).__name__, 'error': str(exc)[-1500:]}
    args.evidence_dir.mkdir(parents=True, exist_ok=True)
    (args.evidence_dir / 'import-e01.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return 0 if result['pass'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
