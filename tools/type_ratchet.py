"""Attribute pyright diagnostics to the *functions* a change actually touched.

The gate previously enforced annotations only on newly created files, which left
a hole: editing one function inside a 600-line legacy module added an unannotated
signature with nothing to catch it. Whole-file enforcement is not an option —
the legacy tree reports ~7,400 errors — so this module narrows the question from
"which file" to "which lines moved".

How it works: for each changed Python file, take the added line ranges from
``git diff -U0``, then keep only pyright diagnostics whose start line falls in
one of those ranges. A diagnostic on an untouched line is pre-existing debt and
is ignored; a diagnostic on an added line was introduced by this change.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")

ANNOTATION_RULES = frozenset({
    "reportMissingParameterType",
    "reportUnknownParameterType",
    "reportOptionalMemberAccess",
    "reportOptionalCall",
    "reportOptionalSubscript",
    "reportUnusedCoroutine",
})


def added_ranges(diff_text: str) -> dict[str, list[tuple[int, int]]]:
    """Map file path to the inclusive line ranges this change added.

    ``git diff -U0`` emits hunks with no context, so the ranges are exactly the
    changed lines rather than a window around them.
    """
    ranges: dict[str, list[tuple[int, int]]] = {}
    current = None
    for line in diff_text.splitlines():
        if line.startswith("+++ b/"):
            current = line[len("+++ b/"):].strip()
            ranges.setdefault(current, [])
            continue
        if line.startswith("+++ /dev/null"):
            current = None
            continue
        if current is None:
            continue
        match = HUNK.match(line)
        if not match:
            continue
        start = int(match.group(1))
        count = int(match.group(2)) if match.group(2) is not None else 1
        if count == 0:
            continue
        ranges[current].append((start, start + count - 1))
    return {path: spans for path, spans in ranges.items() if spans}


def in_ranges(line: int, spans: list[tuple[int, int]]) -> bool:
    return any(start <= line <= end for start, end in spans)


def parse_pyright_json(raw: str) -> list[dict[str, Any]]:
    """Extract diagnostics from pyright's ``--outputjson`` payload.

    pyright prints a config warning to stderr but keeps stdout pure JSON, so the
    first ``{`` is a safe anchor when a wrapper has merged the streams.
    """
    start = raw.find("{")
    if start == -1:
        return []
    try:
        payload = json.loads(raw[start:])
    except json.JSONDecodeError:
        return []
    return payload.get("generalDiagnostics") or []


DEF_LINE = re.compile(r"^\s*(?:async\s+)?def\s+\w+")


def signature_lines(text: str) -> list[int]:
    """1-indexed line numbers where a ``def`` statement starts."""
    return [number for number, line in enumerate(text.splitlines(), start=1)
            if DEF_LINE.match(line)]


def enclosing_signature(line: int, signatures: list[int]) -> int | None:
    """The nearest ``def`` line at or above ``line``, within one function body.

    pyright reports a missing return annotation on the ``def`` line, which is
    *unchanged* when a change only edits the body. Attribution that accepts only
    added lines therefore dropped it. A diagnostic is in this change's scope
    when the signature governing it starts at or before the reported line and no
    other signature intervenes.
    """
    candidate = None
    for signature in signatures:
        if signature <= line:
            candidate = signature
        else:
            break
    return candidate


def signature_span(text: str, def_line: int) -> tuple[int, int]:
    """Inclusive line range of one function's signature, ``def`` through ``:``.

    A signature may wrap across lines. ``def f(\\n    a,\\n    b,\\n)`` is one
    declaration spanning four lines, so a change that edits only the wrapped
    parameters would leave the ``def`` line itself untouched and escape added-line
    attribution. Walking to the line that closes the parameter list bounds the
    span without parsing Python.
    """
    lines = text.splitlines()
    if def_line < 1 or def_line > len(lines):
        return def_line, def_line
    depth = 0
    opened = False
    for number in range(def_line, len(lines) + 1):
        line = lines[number - 1]
        for character in line:
            if character in "([{":
                depth += 1
                opened = True
            elif character in ")]}":
                depth -= 1
        if opened and depth <= 0:
            return def_line, number
        if not opened and line.rstrip().endswith(":"):
            return def_line, number
    return def_line, def_line


def attribute(diagnostics: list[dict[str, Any]],
              ranges: dict[str, list[tuple[int, int]]],
              root: Path,
              sources: dict[str, str] | None = None) -> list[str]:
    """Keep annotation diagnostics this change introduced.

    A diagnostic is kept when it lands on an added line **or** on a ``def`` line
    whose *signature span* this change edited. The second rule closes the
    multi-line-signature hole: ``def f(\\n  a,\\n  b,\\n)`` can be edited on the
    wrapped parameter lines while the ``def`` line stays byte-identical.

    A body-only edit is deliberately **not** attributed. That debt pre-existed,
    and failing it would block every edit to legacy code — the exact "no way to
    say yes without lying" problem the ratchet exists to avoid. The documented
    limitation therefore stays: reformatting a signature without changing it is
    re-checked, but editing a body does not retroactively demand annotations.
    """
    sources = sources or {}
    findings = []
    for diagnostic in diagnostics:
        if diagnostic.get("severity") != "error":
            continue
        rule = diagnostic.get("rule")
        if rule is not None and rule not in ANNOTATION_RULES:
            continue
        absolute = Path(diagnostic.get("file", ""))
        try:
            relative = absolute.relative_to(root).as_posix()
        except ValueError:
            continue
        spans = ranges.get(relative)
        if not spans:
            continue
        line = diagnostic["range"]["start"]["line"] + 1
        responsible = in_ranges(line, spans)
        if not responsible and relative in sources:
            text = sources[relative]
            signatures = signature_lines(text)
            signature = enclosing_signature(line, signatures)
            if signature is not None and line == signature:
                start, end = signature_span(text, signature)
                responsible = any(
                    added_start <= end and start <= added_end
                    for added_start, added_end in spans)
        if not responsible:
            continue
        findings.append(f"{relative}:{line}: {diagnostic.get('message', '')}")
    return findings
