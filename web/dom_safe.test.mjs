import test from 'node:test';
import assert from 'node:assert/strict';
import { escapeHtml, safeUrl } from './dom_safe.mjs';

test('escapeHtml neutralises the five HTML metacharacters', () => {
  assert.equal(escapeHtml(`<img src=x onerror="alert(1)">`),
    '&lt;img src=x onerror=&quot;alert(1)&quot;&gt;');
  assert.equal(escapeHtml(`a & b's`), 'a &amp; b&#39;s');
  assert.equal(escapeHtml(null), '');
  assert.equal(escapeHtml(undefined), '');
});

test('safeUrl allows ordinary and relative links', () => {
  assert.equal(safeUrl('https://example.invalid/a'), 'https://example.invalid/a');
  assert.equal(safeUrl('http://example.invalid/'), 'http://example.invalid/');
  assert.equal(safeUrl('mailto:teacher@example.invalid'), 'mailto:teacher@example.invalid');
  assert.equal(safeUrl('/api/v1/health'), '/api/v1/health');
  assert.equal(safeUrl('#section'), '#section');
});

test('safeUrl refuses executable and smuggling schemes', () => {
  assert.equal(safeUrl('javascript:alert(1)'), '');
  assert.equal(safeUrl(' JaVaScRiPt:alert(1)'), '');
  assert.equal(safeUrl('data:text/html;base64,PHNjcmlwdD4='), '');
  assert.equal(safeUrl('vbscript:msgbox(1)'), '');
  assert.equal(safeUrl('file:///etc/passwd'), '');
  assert.equal(safeUrl('https://example.invalid/\njavascript:alert(1)'), '');
  assert.equal(safeUrl(''), '');
  assert.equal(safeUrl(null), '');
});
