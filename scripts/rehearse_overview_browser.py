#!/usr/bin/env python3
"""Local briefing gauntlet: exact projection, source drilldown, delayed read and logout."""
import argparse
import json
from pathlib import Path
import subprocess
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]


def rehearse(output):
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    session = 'briefing-' + uuid4().hex[:10]

    def run(*args):
        if args[0] == 'click':
            run('scrollintoview', args[1])
        p = subprocess.run(['agent-browser', '--session', session, '--json', *args],
                           cwd=ROOT, capture_output=True, text=True, timeout=45)
        if p.returncode:
            raise RuntimeError(p.stdout[-1500:] + p.stderr[-500:])
        result = json.loads(p.stdout)
        if not result['success']:
            raise RuntimeError(str(result.get('error')))
        return result.get('data', {})

    def js(source):
        return run('eval', source).get('result')

    result = {'environment': 'isolated-local-synthetic-browser', 'checks': {}}
    try:
        run('open', 'http://127.0.0.1:8872')
        run('snapshot', '-i')
        js('''(() => {window.briefingTrace=[]; const original=window.fetch;
          window.fetch=async(...args)=>{const r=await original(...args);
          const path=new URL(args[0],location.href).pathname;
          if(path.startsWith('/api/v1/'))window.briefingTrace.push({path,status:r.status,method:args[1]?.method||'GET'});
          return r;}; return true;})()''')
        run('select', '#account', 'teacher-khtn')
        run('click', '#login-form button')
        run('wait', '--fn', '!!document.querySelector("#overview-open-priority")')
        run('snapshot', '-i')
        state = js('''(async()=>{const cl=document.querySelector('#class-select').value;
          const attempt=document.querySelector('#assessment-select').value;
          const r=await fetch(`/api/v1/classes/${cl}/concept-trends?attempt_id=${attempt}`);
          const d=await r.json();const q=[...d.concepts].sort((a,b)=>b.difficulty-a.difficulty)[0];
          const stats=[...document.querySelectorAll('.overview-stats strong')].map(x=>x.innerText);
          return {stats,union:d.distinct_difficulty_union,roster:d.roster.length,
            missing:d.concepts.reduce((n,c)=>n+c.eligible-c.observed,0),q,
            text:document.querySelector('#assessment-overview').innerText};})()''')
        result['projection'] = {k: v for k, v in state.items() if k != 'q'}
        result['checks']['exact_projection'] = (
            int(state['stats'][0]) == state['roster'] and
            int(state['stats'][1].split()[0]) == state['union'] and
            int(state['stats'][3].split()[0]) == state['missing'])
        run('screenshot', str(output / 'briefing-desktop.png'))
        run('click', '#presentation-toggle')
        run('wait', '--fn', 'document.body.classList.contains("presentation-mode")')
        run('screenshot', str(output / 'briefing-presentation.png'))
        result['checks']['presentation_mode_focus'] = js("document.body.classList.contains('presentation-mode') && getComputedStyle(document.querySelector('#evaluation-workspace')).display === 'none' && !document.querySelector('#presentation-banner').hidden")
        run('click', '#presentation-toggle')
        run('wait', '--fn', '!document.body.classList.contains("presentation-mode")')
        result['checks']['presentation_mode_restores'] = js("!document.body.classList.contains('presentation-mode') && document.querySelector('#presentation-banner').hidden && document.querySelector('#presentation-toggle').getAttribute('aria-pressed') === 'false'")
        run('click', '#overview-open-priority')
        run('wait', '--fn', 'document.querySelector("#workflow-dialog").open')
        run('snapshot', '-i')
        group = js('''({title:document.querySelector('#workflow-title').innerText,
          sources:document.querySelectorAll('#workflow-body [data-source]').length})''')
        result['checks']['priority_drilldown'] = state['q']['title'] in group['title'] and group['sources'] == state['q']['difficulty']
        run('click', '#workflow-body [data-source]')
        run('wait', '--fn', '!!document.querySelector("#evidence-controls")')
        result['checks']['authoritative_source'] = js("window.briefingTrace.some(r=>r.method==='GET' && /\\/evidence\\/[a-f0-9-]+$/.test(r.path) && r.status===200)")
        result['checks']['source_to_learner_available'] = js("!!document.querySelector('#open-source-student')")
        if result['checks']['source_to_learner_available']:
            run('click', '#open-source-student')
            run('wait', '--fn', 'document.querySelector("#student-dialog").open')
            result['checks']['source_to_learner'] = js("document.querySelector('#student-title').innerText.length > 0 && !document.querySelector('#workflow-dialog').open")
            run('click', '#close-dialog')
        else:
            result['checks']['source_to_learner'] = False
            run('click', '#workflow-close')
        # Hold an earlier response for the same class/attempt, then allow a
        # newer read. A scope-equality check alone cannot reject this stale read.
        js('''(() => {const original=window.fetch;let held=false;
          window.fetch=async(...args)=>{const r=await original(...args);
            if(!held && String(args[0]).includes('/concept-trends?')){held=true;
              const data=await r.clone().json();data.distinct_difficulty_union=999;
              window.briefingHeld=true;await new Promise(resolve=>window.releaseBriefing=resolve);
              return new Response(JSON.stringify(data),{status:200,headers:{'Content-Type':'application/json'}});}
            return r;};return true;})()''')
        run('select', '#assessment-select', js("document.querySelector('#assessment-select').value"))
        # Some browsers do not fire change when selecting the same value.
        js("document.querySelector('#assessment-select').dispatchEvent(new Event('change',{bubbles:true})); true")
        run('wait', '--fn', 'window.briefingHeld===true')
        js("document.querySelector('#assessment-select').dispatchEvent(new Event('change',{bubbles:true})); true")
        run('wait', '--fn', 'document.querySelector("#assessment-overview").getAttribute("aria-busy")==="false"')
        js("window.releaseBriefing(); true")
        run('wait', '150')
        result['checks']['late_same_scope_response_rejected'] = js("!document.querySelector('#assessment-overview').innerText.includes('999')")
        run('select', '#class-select', js("document.querySelector('#class-select').options[1].value"))
        run('wait', '--fn', 'document.querySelector(".overview-heading h2")?.innerText.includes("8A2")')
        result['checks']['class_switch'] = js("!document.querySelector('#assessment-overview').innerText.includes('Lớp 8A1')")
        run('click', '#logout')
        run('wait', '--fn', 'document.querySelector("#workspace").hidden')
        result['checks']['logout_clears_briefing'] = js("!document.querySelector('#assessment-overview').innerText.includes('8A2')")
        result['trace'] = js('window.briefingTrace')
        result['console'] = run('console')
        result['errors'] = run('errors')
        result['pass'] = all(result['checks'].values())
    finally:
        run('close')
        (output / 'overview.json').write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--local', action='store_true', required=True)
    parser.add_argument('--evidence-dir', type=Path, required=True)
    args = parser.parse_args()
    result = rehearse(args.evidence_dir)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(0 if result['pass'] else 1)
