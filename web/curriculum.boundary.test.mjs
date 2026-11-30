import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

function harness() {
  const body = {innerHTML: ''};
  const pending = [];
  const context = vm.createContext({document: {getElementById: () => body}});
  const source = fs.readFileSync(new URL('./curriculum.js', import.meta.url), 'utf8')
    .replace(/^import .*;$/m, '').replaceAll('export ', '');
  vm.runInContext(source, context);
  context.api = () => new Promise((resolve, reject) => pending.push({resolve, reject}));
  vm.runInContext('ctx = {api, escapeHtml: x => x}; renderCurriculumView = (root, content) => {root.innerHTML = content.marker;};', context);
  return {body, pending, context, refresh: id => context.refreshCurriculum(id)};
}

test('a late class response cannot overwrite current class content', async () => {
  const h = harness();
  const first = h.refresh('class-A');
  const second = h.refresh('class-B');
  h.pending[1].resolve({items: [{payload: {marker: 'B'}}]});
  await second;
  h.pending[0].resolve({items: [{payload: {marker: 'A'}}]});
  await first;
  assert.equal(h.body.innerHTML, 'B');
});

test('logout clears content and ignores both late errors and successful responses', async () => {
  for (const error of [false, true]) {
    const h = harness();
    const request = h.refresh('class-A');
    h.context.clearCurriculum();
    const cleared = h.body.innerHTML;
    if (error) h.pending[0].reject(new Error('old scope failure'));
    else h.pending[0].resolve({items: [{payload: {marker: 'private old class'}}]});
    await request;
    assert.equal(h.body.innerHTML, cleared);
  }
});
