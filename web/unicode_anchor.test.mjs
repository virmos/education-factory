import test from "node:test";
import assert from "node:assert/strict";

import {
  codePointSlice,
  codePointToUtf16Index,
  highlightSegments,
  renderHighlightedText,
  utf16RangeForCodePoints,
} from "./unicode_anchor.mjs";

function boundaries(text) {
  const points = Array.from(text);
  return Array.from({ length: points.length + 1 }, (_, index) => codePointToUtf16Index(text, index));
}

test("codepoint map is monotonic and ends at the utf16 length", () => {
  const samples = [
    "plain text",
    "Nước 💧 bay hơi: khối lượng bảo toàn.",
    "Nu\u0301o\u031b\u0301c bay ho\u031b i",
    "dòng một\ndòng hai\r\ndòng ba",
    "công thức $x^2 + y^2 = z^2$",
    "literal <b>markup</b> & ampersand",
  ];
  for (const text of samples) {
    const map = boundaries(text);
    assert.equal(map[0], 0);
    assert.equal(map[map.length - 1], text.length);
    for (let index = 1; index < map.length; index += 1) {
      assert.ok(map[index] >= map[index - 1], `monotonic for ${JSON.stringify(text)}`);
    }
  }
});

test("emoji before an anchor shifts the utf16 boundary", () => {
  const text = "💧 Nước bay hơi";
  const points = Array.from(text);
  const start = points.indexOf("N");
  const end = start + Array.from("Nước").length;
  assert.ok(codePointToUtf16Index(text, start) > start);
  assert.equal(codePointSlice(text, start, end), "Nước");
  const [from, to] = utf16RangeForCodePoints(text, start, end);
  assert.equal(text.slice(from, to), "Nước");
});

test("decomposed Vietnamese accents keep the exact quote", () => {
  const text = "Nu\u0301o\u031b\u0301c bay hơi";
  const quote = "Nu\u0301o\u031b\u0301c";
  const end = Array.from(quote).length;
  assert.equal(codePointSlice(text, 0, end), quote);
});

test("line breaks, escaped math and literal markup stay exact", () => {
  const text = "dòng một\ndòng $x^2$ <b>literal</b>";
  for (const quote of ["dòng một", "$x^2$", "<b>literal</b>"]) {
    const start = Array.from(text).indexOf(Array.from(quote)[0]);
    const end = start + Array.from(quote).length;
    assert.equal(codePointSlice(text, start, end), quote);
  }
});

test("highlight segments preserve text and isolate the quote", () => {
  const text = "💧 Nước bay hơi";
  const start = Array.from(text).indexOf("N");
  const end = start + Array.from("Nước").length;
  const segments = highlightSegments(text, [{ start, end }]);
  assert.equal(segments.map((segment) => segment.text).join(""), text);
  assert.deepEqual(segments.filter((segment) => segment.highlighted).map((segment) => segment.text), ["Nước"]);
});

test("render uses text nodes and never innerHTML", () => {
  const captured = [];
  const doc = {
    createElement(tag) {
      return { tag, textContent: "", append() {} };
    },
  };
  const root = { children: [], append(node) { this.children.push(node); captured.push(node); } };
  const text = "💧 Nước bay hơi";
  const start = Array.from(text).indexOf("N");
  const end = start + Array.from("Nước").length;
  renderHighlightedText(root, text, [{ start, end }], doc);
  const highlighted = captured.filter((node) => node.tag === "mark");
  assert.equal(highlighted.length, 1);
  assert.equal(highlighted[0].textContent, "Nước");
  assert.equal(captured.some((node) => "innerHTML" in node && node.innerHTML), false);
});
