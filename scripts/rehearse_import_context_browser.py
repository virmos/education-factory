"""Hold actual mutation responses across class changes in an owned disposable runtime."""

import argparse
import json
from pathlib import Path
from uuid import uuid4
from scripts.rehearse_handoff_isolated import isolated_runtime, _config
from scripts.rehearse_reporting_browser import _run, _code, _console_errors

ROOT = Path(__file__).resolve().parents[1]


def rehearse(origin, output):
    output.mkdir(parents=True, exist_ok=True)
    session = "import-context-" + uuid4().hex[:8]
    try:
        status, text = _run(session, "open", origin)
        if status:
            raise RuntimeError(text[-1000:])
        result = _code(
            session,
            r"""async()=>{
          await page.getByLabel('Tài khoản hư cấu').selectOption('teacher-khtn');
          await page.getByRole('button',{name:'Mở phiên thử nghiệm'}).click();
          await page.waitForFunction(()=>document.querySelector('#import-attempt')?.value);
          const original=await page.locator('#class-select').inputValue();
          const other=await page.locator('#class-select option').evaluateAll((xs,current)=>xs.find(x=>x.value&&x.value!==current)?.value,original);
          if(!other)throw Error('Second authorized class is required');
          const attempt=await page.locator('#import-attempt').inputValue();
          const read=async(cl)=>page.evaluate(async cl=>{
            const attempts=await fetch(`/api/v1/classes/${cl}/attempts`).then(r=>r.json());
            const data=await fetch(`/api/v1/classes/${cl}/concept-trends?attempt_id=${attempts.items[0].id}`).then(r=>r.json());
            return data.concepts.map(c=>({question:c.question_id,observed:c.observed,difficulty:c.difficulty}));
          },cl);
          const otherBefore=await read(other);
          await page.evaluate(()=>{
            window.importTrace=[];window.importEvents=[];window.holdPath=null;window.held=false;window.released=false;
            document.addEventListener('evidence-changed',e=>window.importEvents.push(e.detail.classId));
            const fetch=window.fetch;
            window.fetch=async(...args)=>{
              const response=await fetch(...args);
              if(String(args[0]).includes('/imports/results/previews')){
                window.importTrace.push({url:String(args[0]),status:response.status,body:await response.clone().json()});
                if(window.holdPath&&String(args[0]).endsWith(window.holdPath)){
                  window.held=true;await new Promise(resolve=>window.releaseImport=resolve);window.released=true;
                }
              }
              return response;
            };
          });
          const switchClass=async cl=>{
            await page.locator('#class-select').selectOption(cl);
            await page.waitForFunction(({cl,old})=>document.querySelector('#class-select').value===cl&&document.querySelector('#import-attempt').value&&((cl===old.original)=== (document.querySelector('#import-attempt').value===old.attempt)),{cl,old:{original,attempt}});
          };
          await page.locator('#import-file').setInputFiles('demo/mvc-v1/results-vietnamese-invalid.csv');
          await page.locator('#import-preview-button').click();await page.waitForSelector('[data-import-value]');
          await page.locator('[data-import-value]').fill('L');await page.locator('[data-import-reason]').fill('Sửa đơn vị từ bài gốc.');
          await page.evaluate(()=>{window.holdPath='/revisions';window.pendingImportButton=document.querySelector('#import-correct');});await page.locator('#import-correct').click();
          await page.waitForFunction(()=>window.held);
          await switchClass(other);
          await page.evaluate(()=>window.releaseImport());await page.waitForFunction(()=>window.released);
          await page.waitForFunction(()=>!window.pendingImportButton.disabled);
          const correctionHidden=await page.locator('.mvc-import-summary').count()===0;
          await page.locator('#imports-workspace').scrollIntoViewIfNeeded();
          await page.screenshot({path:__CORRECTION_IMAGE__});
          await switchClass(original);
          await page.locator('#import-file').setInputFiles('demo/mvc-v1/results-vietnamese-valid.csv');
          await page.locator('#import-preview-button').click();await page.waitForSelector('#import-confirm');
          await page.locator('#import-confirm').check();
          await page.evaluate(()=>{window.holdPath='/commit';window.pendingImportButton=document.querySelector('#import-commit');window.held=false;window.released=false;window.importEvents=[];});
          await page.locator('#import-commit').click();await page.waitForFunction(()=>window.held);
          await switchClass(other);
          await page.evaluate(()=>window.releaseImport());await page.waitForFunction(()=>window.released);
          await page.waitForFunction(()=>!window.pendingImportButton.disabled);
          const commitHidden=await page.locator('.mvc-import-summary').count()===0 && !(await page.locator('#import-message').innerText()).includes('164');
          const events=await page.evaluate(()=>window.importEvents);
          const originalAfter=await read(original);const otherAfter=await read(other);
          await page.locator('#imports-workspace').scrollIntoViewIfNeeded();
          await page.screenshot({path:__COMMIT_IMAGE__});
          return {checks:{old_correction_hidden:correctionHidden,old_commit_hidden:commitHidden,completion_targets_original_class:events.length===1&&events[0]===original,other_class_unchanged:JSON.stringify(otherBefore)===JSON.stringify(otherAfter),original_commit_persisted:originalAfter.some(x=>x.question==='q3'&&x.observed===42&&x.difficulty===11)},original,other,events,originalAfter,otherBefore,otherAfter,trace:await page.evaluate(()=>window.importTrace)};
        }""".replace(
                "__CORRECTION_IMAGE__", json.dumps(str(output.resolve() / "late-correction.png"))
            ).replace("__COMMIT_IMAGE__", json.dumps(str(output.resolve() / "late-commit.png"))),
            timeout=120,
        )
        result["console_errors"] = _console_errors(session)
        result["checks"]["no_unexpected_errors"] = all(
            "/api/v1/session" in e and "401" in e for e in result["console_errors"]
        )
        result["pass"] = all(result["checks"].values())
        (output / "import-context.json").write_text(json.dumps(result, ensure_ascii=False, indent=2))
        return result
    finally:
        _run(session, "close")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--local", action="store_true", required=True)
    p.add_argument("--evidence-dir", type=Path, required=True)
    a = p.parse_args()
    with isolated_runtime(_config(), import_results=False) as (origin, database):
        r = rehearse(origin, a.evidence_dir)
    print(r["checks"])
    raise SystemExit(0 if r["pass"] else 1)
