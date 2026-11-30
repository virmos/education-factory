import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
function harness() {
  function element(tag, text = '') { return {tag, text, children: [], style: {}, listeners: {}, value: '',
    append(...children) { this.children.push(...children); },
    replaceChildren(...children) { this.children = children; },
    addEventListener(name, callback) { this.listeners[name] = callback; }}; }
  const nodes = new Map();
  const $ = id => { if (!nodes.has(id)) nodes.set(id, element('div')); return nodes.get(id); };
  $('#class-select').value = 'class-A';
  const pending = [];
  const ctx = vm.createContext({$, el: element, guarded: fn => fn, vnd: n => String(Number(n)),
    api: () => new Promise((resolve, reject) => pending.push({resolve,reject}))});
  vm.runInContext(fs.readFileSync(new URL('./instructional_planner.js', import.meta.url), 'utf8')
    .replace(/^import .*;$/m, '').replace('await boot(ready);', ''), ctx);
  const text = n => [n.text, ...n.children.map(text)].join(' ');
  return {ctx, $, pending, text};
}
test('missing class evidence is visibly unknown, with observed score control', async () => {
  const h = harness(); const p = h.ctx.refresh();
  h.pending[0].resolve({concept_mastery_summary: [
    {concept_name:'Unknown', average_mastery:null, struggling_student_count:0},
    {concept_name:'Observed', average_mastery:.5, struggling_student_count:0}],
    top_deficiencies:[], recommended_instructional_actions:[]});
  await p;
  assert.match(h.text(h.$('#heatmap')), /Chưa có bằng chứng/);
  assert.match(h.text(h.$('#heatmap')), /0.5/);
});
test('missing overall progress is not displayed as zero percent', async () => {
  const h = harness(); h.$('#student-id').value = 'student-A';
  const p = h.$('#load-path').listeners.click();
  h.pending[0].resolve({overall_progress:null, diagnosed_gaps:[], recommended_questions:[]});
  await p;
  assert.match(h.text(h.$('#learning-path')), /Chưa có bằng chứng/);
  assert.doesNotMatch(h.text(h.$('#learning-path')), /0%/);
});
