#!/usr/bin/env python3
"""Native synthetic browser proof for mixed rubric authoring; no model calls."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests.integration._data_harness import pg, serve  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence-dir', required=True, type=Path)
    args = parser.parse_args()
    out = args.evidence_dir.resolve()
    out.mkdir(parents=True, exist_ok=True)
    session = 'ai-studio-' + uuid4().hex[:10]

    def browser(*cmd):
        result = subprocess.run(['agent-browser', '--session', session, *cmd], cwd=ROOT,
                                capture_output=True, text=True, timeout=40)
        if result.returncode:
            raise RuntimeError(result.stderr or result.stdout)
        return result.stdout.strip()

    def evaluate(js):
        return json.loads(browser('eval', js))

    def activate(selector):
        browser('focus', selector)
        browser('press', 'Enter')

    os.environ['KHTN_ASSESSMENT_PROPOSAL_SCORING_ENABLED'] = 'true'
    with pg() as (_, app, _):
        with serve(app) as origin:
            try:
                browser('open', origin + '/question_studio.html')
                browser('select', '#account', 'teacher-khtn')
                activate('#login button')
                browser('wait', '--text', 'Phương thức')
                evaluate('''window.__trace=[]; const original=window.fetch; window.fetch=async(...args)=>{
                  const r=await original(...args); if(String(args[0]).includes('/questions')) {
                    window.__trace.push({path:String(args[0]),method:args[1]?.method||'GET',
                      body:args[1]?.body?JSON.parse(args[1].body):null,status:r.status,response:await r.clone().json()});
                  } return r; }; true''')
                browser('fill', '[data-field="Tên tiêu chí"]', 'Giải thích và tính khối lượng')
                browser('fill', '[data-field="Mô tả"]', 'Giải thích bảo toàn và tính khối lượng trong bình kín.')
                browser('fill', '[data-field="Mẫu đạt (phân cách |)"]', 'Khối lượng bảo toàn, tổng khối lượng là 20 g.')
                browser('select', '[data-policy-kind]', 'HYBRID_COMPONENTS')
                for index in (1, 2):
                    evaluate("Array.from(document.querySelectorAll('button')).find(b=>b.textContent==='Thêm thành phần').focus(); true")
                    browser('press', 'Enter')
                    prefix = f'[data-component]:nth-child({index}) '
                    browser('fill', prefix + '[data-component-field="points"]', '1')
                    browser('fill', prefix + '[data-component-field="description"]',
                            'Giải thích được bảo toàn khối lượng.' if index == 1 else 'Tính đúng khối lượng 20 g.')
                prefix = '[data-component]:nth-child(2) '
                browser('select', prefix + '[data-component-field="evaluator_kind"]', 'NUMERIC_WITH_UNIT')
                for key, val in {'target_value': '20', 'target_unit': 'g', 'unit_dimension': 'mass',
                                 'abs_tolerance': '0', 'rel_tolerance': '0'}.items():
                    browser('fill', prefix + f'[data-exact-field="{key}"]', val)
                activate('#question-form button[type="submit"]')
                browser('wait', '--text', 'Đã lưu câu hỏi.')
                activate('#questions button')
                browser('wait', '--text', 'tạo phiên bản 2')
                read = evaluate('''({kind:document.querySelector('[data-policy-kind]').value,
                  components:[...document.querySelectorAll('[data-component]')].map(row=>({
                    points:row.querySelector('[data-component-field="points"]').value,
                    kind:row.querySelector('[data-component-field="evaluator_kind"]').value}))})''')
                assert read == {'kind': 'HYBRID_COMPONENTS', 'components': [
                    {'points': '1', 'kind': 'SEMANTIC_RUBRIC'}, {'points': '1', 'kind': 'NUMERIC_WITH_UNIT'}]}, read
                browser('screenshot', '--full', str(out / 'hybrid-editor.png'))
                activate('#question-form button[type="submit"]')
                browser('wait', '--text', 'Đã lưu câu hỏi.')
                activate('#questions button')
                browser('wait', '--text', 'tạo phiên bản 3')
                browser('fill', prefix + '[data-component-field="points"]', '0.5')
                activate('#question-form button[type="submit"]')
                browser('wait', '--text', 'Đề xuất hoặc chính sách chấm chưa hợp lệ')
                trace = evaluate('window.__trace')
                writes = [r for r in trace if r['method'] in ('POST', 'PUT')]
                assert [r['status'] for r in writes] == [201, 200, 422], writes
                for write in writes[:2]:
                    saved = write['response']['criteria'][0]
                    assert saved['score_basis'] == 'COMPONENTS'
                    assert [c['ticks'] for c in saved['components']] == [100, 100]
                    assert saved['components'][1]['unit_dimension'] == 'mass'
                latest = evaluate("(async()=>{const list=await fetch('/api/v1/questions').then(r=>r.json());return list.items[0].rubric_version})()")
                assert latest == 2
                errors = browser('errors')
                assert not errors, errors
                (out / 'readback.json').write_text(json.dumps({'rendered': read, 'trace': trace,
                    'version_after_rejection': latest, 'errors': errors,
                    'console': browser('console'), 'environment': 'ISOLATED_SYNTHETIC'}, ensure_ascii=False, indent=2))
            finally:
                browser('close')
    print('Hybrid create/edit/reject browser assertions passed.')


if __name__ == '__main__':
    main()
