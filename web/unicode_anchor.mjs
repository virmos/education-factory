export function codePointToUtf16Index(text, codePointIndex) {
  const points = Array.from(text || "");
  const requested = Number(codePointIndex);
  const clamped = Number.isFinite(requested) ? Math.max(0, Math.min(Math.trunc(requested), points.length)) : 0;
  let index = 0;
  for (let position = 0; position < clamped; position += 1) index += points[position].length;
  return index;
}

export function utf16RangeForCodePoints(text, start, end) {
  const from = codePointToUtf16Index(text, start);
  const to = codePointToUtf16Index(text, end);
  return [Math.min(from, to), Math.max(from, to)];
}

export function codePointSlice(text, start, end) {
  const [from, to] = utf16RangeForCodePoints(text, start, end);
  return (text || "").slice(from, to);
}

export function normalizeAnchors(anchors) {
  return (anchors || [])
    .filter((anchor) => anchor
      && Number.isInteger(anchor.start)
      && Number.isInteger(anchor.end)
      && anchor.end > anchor.start
      && anchor.start >= 0)
    .slice()
    .sort((left, right) => left.start - right.start || left.end - right.end);
}

export function highlightSegments(text, anchors) {
  const value = text || "";
  const segments = [];
  let cursor = 0;
  for (const anchor of normalizeAnchors(anchors)) {
    const [from, to] = utf16RangeForCodePoints(value, anchor.start, anchor.end);
    if (from < cursor) continue;
    if (from > cursor) segments.push({ text: value.slice(cursor, from), highlighted: false });
    segments.push({ text: value.slice(from, to), highlighted: true });
    cursor = to;
  }
  if (cursor < value.length) segments.push({ text: value.slice(cursor), highlighted: false });
  return segments;
}

export function renderHighlightedText(root, text, anchors, doc = globalThis.document) {
  const segments = highlightSegments(text, anchors);
  for (const segment of segments) {
    const node = doc.createElement(segment.highlighted ? "mark" : "span");
    node.textContent = segment.text;
    root.append(node);
  }
  return segments;
}
