const HTML_ESCAPES = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };

export function escapeHtml(value) {
  return String(value ?? '').replace(/[&<>"']/g, character => HTML_ESCAPES[character]);
}

const SAFE_TAGS = new Set([
  'a', 'b', 'br', 'button', 'code', 'div', 'em', 'h1', 'h2', 'h3', 'h4', 'hr',
  'i', 'label', 'li', 'ol', 'option', 'p', 'section', 'select', 'small', 'span',
  'strong', 'table', 'tbody', 'td', 'tfoot', 'th', 'thead', 'tr', 'ul',
]);

const SAFE_ATTRIBUTES = new Set([
  'aria-label', 'aria-hidden', 'aria-live', 'aria-expanded', 'aria-controls',
  'class', 'colspan', 'data-id', 'data-student', 'disabled', 'for', 'href',
  'id', 'name', 'role', 'rowspan', 'selected', 'title', 'type', 'value',
]);

const DANGEROUS_ATTRIBUTES = new Set([
  'onabort', 'onblur', 'onchange', 'onclick', 'onerror', 'onfocus', 'oninput',
  'onkeydown', 'onkeyup', 'onload', 'onmousedown', 'onmouseover', 'onmouseup',
  'onsubmit', 'srcdoc', 'style',
]);

const SAFE_URL_PROTOCOLS = ['https:', 'http:', 'mailto:'];

export function safeUrl(value) {
  const raw = String(value ?? '').trim();
  if (!raw) return '';
  if (raw.startsWith('#')) return raw;
  let parsed;
  try {
    parsed = new URL(raw, 'https://placeholder.invalid');
  } catch {
    return '';
  }
  if (!SAFE_URL_PROTOCOLS.includes(parsed.protocol)) return '';
  if (raw.includes('\n') || raw.includes('\r') || raw.includes('\t')) return '';
  return raw;
}

export function text(value) {
  return document.createTextNode(String(value ?? ''));
}

export function el(tag, attributes = {}, children = []) {
  if (!SAFE_TAGS.has(tag)) {
    throw new Error(`dom_safe: refusing to create <${tag}>; add it to SAFE_TAGS after review`);
  }
  const node = document.createElement(tag);
  for (const [name, raw] of Object.entries(attributes || {})) {
    if (DANGEROUS_ATTRIBUTES.has(name) || name.startsWith('on')) {
      throw new Error(`dom_safe: refusing attribute ${name}`);
    }
    if (!SAFE_ATTRIBUTES.has(name)) {
      throw new Error(`dom_safe: attribute ${name} is not allowlisted; widen SAFE_ATTRIBUTES after review`);
    }
    if (raw === null || raw === undefined || raw === false) continue;
    node.setAttribute(name, name === 'href' ? safeUrl(raw) : String(raw));
  }
  for (const child of [].concat(children)) {
    if (child === null || child === undefined || child === false) continue;
    node.append(typeof child === 'string' ? document.createTextNode(child) : child);
  }
  return node;
}

export function renderHighlightedText(container, value, ranges = []) {
  const source = String(value ?? '');
  const ordered = [...ranges]
    .filter(range => Number.isInteger(range.start) && Number.isInteger(range.end))
    .filter(range => range.start >= 0 && range.end <= source.length && range.start < range.end)
    .sort((left, right) => left.start - right.start);
  const nodes = [];
  let cursor = 0;
  for (const range of ordered) {
    if (range.start < cursor) continue;
    if (range.start > cursor) nodes.push(document.createTextNode(source.slice(cursor, range.start)));
    const mark = document.createElement('mark');
    mark.append(document.createTextNode(source.slice(range.start, range.end)));
    nodes.push(mark);
    cursor = range.end;
  }
  if (cursor < source.length) nodes.push(document.createTextNode(source.slice(cursor)));
  container.replaceChildren(...nodes);
  return container;
}
