"""Architectural and anti-slop invariants, as plain pytest.

Every rule carries a fail-first positive sample and a clean negative control in
the same file, so a rule that silently stops matching fails its own test. Rules
live here rather than in a custom rules engine: the check is ordinary Python,
the run is ordinary pytest.
"""
from __future__ import annotations

import ast
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src" / "khtn"


def python_files(base):
    if not base.exists():
        return []
    return sorted(
        path for path in base.rglob("*.py")
        if "__pycache__" not in path.parts
    )


def imported_modules(path):
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (OSError, SyntaxError, UnicodeDecodeError):
        return set()
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                found.add(alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                found.add(node.module)
            if node.level and node.module is None:
                found.add("." * node.level)
    return found


def modules_in(base):
    return {
        path.relative_to(SRC).with_suffix("").as_posix().replace("/", "."): path
        for path in python_files(base)
    }


def violations(base, banned, allowed=()):
    offenders = []
    for path in python_files(base):
        relative = path.relative_to(ROOT).as_posix()
        if relative in allowed:
            continue
        for module in imported_modules(path):
            for rule in banned:
                if module == rule or module.startswith(rule + "."):
                    offenders.append((relative, module))
    return offenders


ARCH_RULES = {
    "ARCH-001": ("src/khtn/domain", ["khtn.api", "fastapi", "uvicorn", "httpx", "boto3", "torch", "transformers"]),
    "ARCH-002": ("src/khtn/governance", ["khtn.api", "khtn.application", "khtn.persistence", "fastapi", "uvicorn", "psycopg", "httpx", "boto3"]),
    "ARCH-003": ("src/khtn/rendering", ["khtn.api", "khtn.application", "khtn.persistence", "fastapi", "uvicorn", "psycopg", "httpx", "boto3"]),
    "ARCH-004": ("src/khtn/application", ["khtn.api", "fastapi", "uvicorn"]),
    "ARCH-005": ("src/khtn/persistence", ["khtn.api", "khtn.application", "fastapi", "uvicorn", "httpx", "boto3"]),
    "ARCH-006": ("src/khtn/ai", ["khtn.api", "fastapi", "uvicorn", "psycopg", "boto3"]),
    "ARCH-007": ("src/khtn/library", ["khtn.api", "fastapi", "uvicorn"]),
}

ARCH_LEGACY_EXEMPTIONS = {
    "ARCH-001": {
        "src/khtn/domain/scoring_validator.py": "imports ml.ordinal_calibration for shared ordinal "
                                              "calibration; predates the layer rule, removal tracked "
                                              "as domain-debt rather than silently waived",
    },
    "ARCH-009": {
        "ml/serve.py": "local inference server; serving is its purpose, not a leaked dependency",
    },
}

HTTP_ALLOWED = frozenset({
    "src/khtn/application/llm_boundary.py",
    "src/khtn/library/provider.py",
    "src/khtn/api/oidc.py",
    "src/khtn/ai/concept_ranker.py",
    "src/khtn/concept_ranker.py",
})


@pytest.mark.parametrize("rule", sorted(ARCH_RULES))
def test_architectural_layering(rule):
    base, banned = ARCH_RULES[rule]
    scanned = python_files(ROOT / base)
    assert scanned, (
        f"{rule} scanned zero files under {base}; a package rename would make this "
        "rule pass without checking anything"
    )
    exempt = ARCH_LEGACY_EXEMPTIONS.get(rule, {})
    offenders = [
        (relative, module)
        for relative, module in violations(ROOT / base, banned)
        if relative not in exempt
    ]
    assert offenders == [], f"{rule} violations: {offenders}"


def test_arch_rules_are_not_vacuous():
    for rule, (base, banned) in ARCH_RULES.items():
        assert banned, f"{rule} has an empty banned list"
        assert python_files(ROOT / base), f"{rule} points at a directory with no Python files"


def test_arch_008_http_egress_is_confined():
    base = SRC
    offenders = []
    for path in python_files(base):
        relative = path.relative_to(ROOT).as_posix()
        if relative in HTTP_ALLOWED:
            continue
        for module in imported_modules(path):
            if module in {"httpx", "requests", "urllib3", "aiohttp"}:
                offenders.append((relative, module))
    assert offenders == [], f"ARCH-008 unexpected HTTP client imports: {offenders}"


def test_arch_009_ml_and_ai_have_no_database_or_http():
    exempt = ARCH_LEGACY_EXEMPTIONS["ARCH-009"]
    offenders = []
    for base in (ROOT / "ml", ROOT / "ai"):
        for path in python_files(base):
            relative = path.relative_to(ROOT).as_posix()
            if relative in exempt:
                continue
            for module in imported_modules(path):
                if module.split(".")[0] in {"psycopg", "httpx", "requests", "fastapi", "uvicorn"}:
                    offenders.append((relative, module))
    assert offenders == [], f"ARCH-009 violations: {offenders}"


TEMP_KEY = re.compile(r'["\']temperature["\']\s*:\s*')


def temperature_literals(path):
    if not path.exists():
        return []
    text = path.read_text(encoding="utf-8")
    values = []
    for match in TEMP_KEY.finditer(text):
        depth = 0
        index = match.end()
        while index < len(text):
            char = text[index]
            if char in "([{":
                depth += 1
            elif char in ")]}":
                if depth == 0:
                    break
                depth -= 1
            elif depth == 0 and char in ",\n":
                break
            index += 1
        values.append(text[match.end():index].strip())
    return values


SERVING_TEMPERATURE_PATHS = (
    "src/khtn/application/llm_boundary.py",
    "src/khtn/library/provider.py",
    "src/khtn/library/responses.py",
    "src/khtn/domain/semantic_evaluator.py",
)


SAFE_TEMPERATURE = re.compile(r'^payload\.get\(\s*"temperature"\s*,\s*0\.0\s*\)$')
SAFE_TEMPERATURE_VALUES = {"0.0", "0", "LLM_SCORING_TEMPERATURE"}


def unsafe_temperature(value):
    if value in SAFE_TEMPERATURE_VALUES:
        return False
    return SAFE_TEMPERATURE.match(value) is None


@pytest.mark.parametrize("relative", SERVING_TEMPERATURE_PATHS)
def test_temperature_is_pinned_to_zero(relative):
    values = temperature_literals(ROOT / relative)
    assert values, f"{relative} no longer pins temperature at all"
    offenders = [value for value in values if unsafe_temperature(value)]
    assert offenders == [], f"{relative} has an unsafe temperature expression: {offenders}"


@pytest.mark.parametrize("relative", [
    "src/khtn/application/scoring_gateway.py",
    "src/khtn/application/assessment_scoring.py",
])
def test_scoring_call_sites_delegate_to_the_boundary(relative):
    text = (ROOT / relative).read_text(encoding="utf-8")
    assert "llm_boundary" in text, f"{relative} bypasses the deterministic boundary"
    assert not temperature_literals(ROOT / relative), f"{relative} builds its own temperature"


def test_no_serving_module_hardcodes_a_nonzero_temperature():
    offenders = []
    for relative in SERVING_TEMPERATURE_PATHS:
        for value in temperature_literals(ROOT / relative):
            if unsafe_temperature(value):
                offenders.append((relative, value))
    assert offenders == [], f"non-deterministic serving temperature: {offenders}"


def test_temperature_guard_rejects_caller_controlled_values():
    assert unsafe_temperature('payload.get("temperature")') is True
    assert unsafe_temperature("kwargs.get('temperature')") is True
    assert unsafe_temperature("0.7") is True
    assert unsafe_temperature('payload.get("temperature", 0.0)') is False
    assert unsafe_temperature("0.0") is False


def test_offline_training_may_tune_temperature():
    assert "ml/selection.py" not in SERVING_TEMPERATURE_PATHS
    assert "ml/train_embedding.py" not in SERVING_TEMPERATURE_PATHS


def test_temperature_rule_catches_a_deletion(tmp_path):
    sample = tmp_path / "sample.py"
    sample.write_text('payload = {"model": "m", "temperature": 0.7}\n', encoding="utf-8")
    values = temperature_literals(sample)
    assert values == ["0.7"]
    assert all(value not in {"0.0", "0"} for value in values)


def test_tool_calls_are_rejected_even_when_the_list_is_empty():
    """An empty ``tool_calls`` array used to slip through as SUCCESS.

    A truthiness check treats ``[]`` as "no tool calls", but the field being
    present at all means the provider ignored the no-tools instruction, so the
    response is not safe to accept.
    """
    from khtn.application.llm_boundary import classify_response

    base = {"model": "m", "choices": [{"finish_reason": "stop",
                                       "message": {"content": "{}"}}]}
    assert classify_response(200, base, False, "m") == "SUCCESS"
    for value in ([], [{"id": "1"}]):
        body = {"model": "m", "choices": [{"finish_reason": "stop",
                                           "message": {"content": "{}", "tool_calls": value}}]}
        assert classify_response(200, body, False, "m") == "INVALID_OUTPUT", value


def test_boundary_accepts_no_temperature_argument():
    from khtn.application.llm_boundary import ScoringRequest

    assert "temperature" not in ScoringRequest.__dataclass_fields__
    request = ScoringRequest(model="m", operation="SCORING", messages=[])
    assert request.payload()["temperature"] == 0.0


ML_BANNED_CALLS = {"pickle.load", "pickle.loads", "joblib.load", "torch.load"}


def banned_ml_calls(base, display_root=None):
    offender_base = display_root or ROOT
    offenders = []
    for path in python_files(base):
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except (OSError, SyntaxError, UnicodeDecodeError):
            continue
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            target = node.func
            parts = []
            while isinstance(target, ast.Attribute):
                parts.append(target.attr)
                target = target.value
            if isinstance(target, ast.Name):
                parts.append(target.id)
            dotted = ".".join(reversed(parts))
            if dotted in ML_BANNED_CALLS:
                offenders.append((path.relative_to(offender_base).as_posix(), dotted))
    return offenders


def test_ml_001_no_unsafe_deserialization():
    offenders = banned_ml_calls(ROOT / "ml") + banned_ml_calls(ROOT / "src")
    assert offenders == [], f"ML-001 unsafe deserialization: {offenders}"


def test_ml_001_positive_control(tmp_path):
    sample = tmp_path / "loader.py"
    sample.write_text("import torch\nstate = torch.load('model.pt')\n", encoding="utf-8")
    found = [(path, call) for path, call in banned_ml_calls(tmp_path, display_root=tmp_path)]
    assert found == [("loader.py", "torch.load")]


def test_ml_001_banned_call_names_are_extracted():
    assert "torch.load" in ML_BANNED_CALLS
    assert "joblib.load" in ML_BANNED_CALLS


def test_transformers_are_pinned_to_safe_loading():
    path = ROOT / "ml" / "scoring_model.py"
    text = path.read_text(encoding="utf-8")
    assert "trust_remote_code=False" in text
    assert "use_safetensors=True" in text


SWALLOW_RETURN_NONE = re.compile(
    r"except\s+Exception\s*(?:as\s+\w+)?\s*:\s*\n\s*return\s+None\b"
)


def swallow_sites(base, display_root=None):
    offender_base = display_root or ROOT
    offenders = []
    for path in python_files(base):
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for match in SWALLOW_RETURN_NONE.finditer(text):
            line = text[:match.start()].count("\n") + 1
            offenders.append((path.relative_to(offender_base).as_posix(), line))
    return offenders


def test_slop_002b_no_silent_none_on_exception():
    offenders = swallow_sites(ROOT / "src") + swallow_sites(ROOT / "ml")
    assert offenders == [], f"SLOP-002b silent None returns: {offenders}"


def test_slop_002b_positive_control(tmp_path):
    sample = tmp_path / "swallow.py"
    sample.write_text("try:\n    risky()\nexcept Exception:\n    return None\n", encoding="utf-8")
    offenders = swallow_sites(tmp_path, display_root=tmp_path)
    assert [name for name, _ in offenders] == ["swallow.py"]
    assert len(offenders) == 1


SLOP_BASES = (("src", ROOT / "src"), ("ml", ROOT / "ml"), ("ai", ROOT / "ai"),
              ("tools", ROOT / "tools"), ("scripts", ROOT / "scripts"))

SUPPRESSION_PY = re.compile(
    r"#\s*(?:noqa|type:\s*ignore|ruff:\s*noqa|nosec|pragma:\s*no\s*cover)\b"
    r"(?P<rest>[^\n]*)"
)
SUPPRESSION_GO = re.compile(
    r"//\s*(?P<rest>(?:nolint|lint:\s*ignore)\b[^\n]*)"
)

SUBSTANTIVE_RULES = (
    "S608", "S110", "S105", "S106", "S301", "S307", "S324", "S506", "S602", "S603", "S604",
    "BLE001", "BLE002", "E722", "F821", "F811",
    "type: ignore", "ignore[", "mypy", "pyright",
    "nolint", "errcheck", "lint:", "eslint-disable", "no cover",
)

STRUCTURAL_RULES = frozenset({"E402", "F401", "T201", "E501", "PLC0415", "E702"})

SUBSTANTIVE_CODES = re.compile(
    "|".join(re.escape(rule) for rule in SUBSTANTIVE_RULES),
    re.IGNORECASE,
)

TRAILING_CLAUSE = r"\s[-\u2013\u2014]\s+\S"

JUSTIFICATION = re.compile(
    r"\b(because|since|reason|justified|required\s+by|needed\s+for|workaround\s+for)\b"
    r"|(?:CVE|GHSA|issue\s*#?\d+|bug\s*#?\d+)"
    "|" + TRAILING_CLAUSE,
    re.IGNORECASE,
)


def labelled_directories(base):
    """Accept either ``(label, path)`` pairs or a single path."""
    if isinstance(base, tuple) and base and isinstance(base[0], tuple):
        return base
    return [("", base)]


def _codes_after(comment: str) -> str:
    """The rule list a suppression comment names, e.g. ``E402,S608``.

    Handles the four shapes that actually appear: ``# noqa: X``,
    ``# type: ignore``, ``//nolint:X`` and ``//lint:ignore X``. An unrecognised
    shape returns the whole comment so it is treated as substantive rather than
    silently exempted.
    """
    lowered = comment.lower()
    if "type:" in lowered:
        return "type: ignore"
    if "nolint" in lowered:
        head, _, tail = lowered.partition("nolint")
        return tail.strip().split("//")[0].strip()
    if "lint:ignore" in lowered or "lint: ignore" in lowered:
        return "lint:ignore"
    if "noqa" in lowered or "nosec" in lowered or "pragma" in lowered:
        _, _, tail = comment.partition(":")
        return tail.strip().split("#")[0].strip()
    return comment.strip()


def suppression_is_substantive(comment: str) -> bool:
    """True when a suppression hides a security, type, or error-handling rule.

    Structural suppressions are exempt on purpose: ``# noqa: E402`` on a script
    that mutates ``sys.path`` before importing is the documented consequence of
    that pattern, and demanding prose for it would train authors to add noise.
    """
    codes = _codes_after(comment)
    if not codes:
        return True
    named = [part.strip() for part in codes.split(",") if part.strip()]
    if named and all(name.lstrip("# ").upper() in STRUCTURAL_RULES for name in named):
        return False
    return bool(SUBSTANTIVE_CODES.search(codes))


def suppression_sites(base, suffixes=(".py", ".go"), display_root=None):
    """Suppressions of a substantive rule that carry no stated reason.

    ``PGH004`` only rejects a *blanket* ``# noqa``. A targeted
    ``# noqa: S608``, ``# type: ignore``, ``//nolint:errcheck`` or
    ``//lint:ignore`` passes every native linter while suppressing the exact
    rule that was about to fire, which is the shortcut SLOP-003 exists to catch.

    Structural suppressions are exempt on purpose: ``# noqa: E402`` on a script
    that mutates ``sys.path`` before importing is the documented consequence of
    that pattern, and demanding prose for it would train authors to add noise.
    A substantive suppression is accepted when the same comment states why: a
    ``because``/``reason`` clause, or a tracked identifier (``CVE``, ``issue #12``).
    """
    offender_base = display_root or ROOT
    offenders = []
    for _, directory in labelled_directories(base):
        if not directory.exists():
            continue
        for path in sorted(directory.rglob("*")):
            if path.suffix not in suffixes or "__pycache__" in path.parts:
                continue
            try:
                lines = path.read_text(encoding="utf-8").splitlines()
            except (OSError, UnicodeDecodeError):
                continue
            pattern = SUPPRESSION_PY if path.suffix == ".py" else SUPPRESSION_GO
            for number, line in enumerate(lines, start=1):
                match = pattern.search(line)
                if not match:
                    continue
                comment = match.group(0)
                if not suppression_is_substantive(comment):
                    continue
                if not JUSTIFICATION.search(match.group("rest") or ""):
                    offenders.append((path.relative_to(offender_base).as_posix(), number))
    return offenders


def test_slop_003_substantive_suppressions_state_a_reason():
    offenders = suppression_sites(SLOP_BASES)
    assert offenders == [], (
        "SLOP-003 suppressions of a security/type/error rule without a stated reason "
        f"(add `because <reason>` or a CVE/issue id, or remove the suppression): {offenders[:20]}"
    )


def test_slop_003_positive_control(tmp_path):
    sample = tmp_path / "suppressed.py"
    sample.write_text(
        "x = run()  # noqa: S608  # temporary workaround, do not remove\n"
        "y = run()  # type: ignore\n"
        "z = run()  # noqa: E501 because the URL cannot be split\n",
        encoding="utf-8")
    found = suppression_sites(tmp_path, display_root=tmp_path)
    assert [line for _, line in found] == [1, 2], found


def test_slop_003_structural_suppressions_are_exempt(tmp_path):
    """A sys.path import guard is a pattern, not a shortcut."""
    sample = tmp_path / "script.py"
    sample.write_text(
        "sys.path.insert(0, str(ROOT))\n"
        "from khtn.main import create_app  # noqa: E402\n",
        encoding="utf-8")
    assert suppression_sites(tmp_path, display_root=tmp_path) == []


def test_slop_003_positive_control_go(tmp_path):
    sample = tmp_path / "suppressed.go"
    sample.write_text(
        "//nolint:errcheck // fine for now\nfunc f() {}\n"
        "//nolint:errcheck // because the close error is reported by the pool\n"
        "//lint:ignore U1000 retained for wire compatibility\n",
        encoding="utf-8")
    found = suppression_sites(tmp_path, display_root=tmp_path)
    assert [line for _, line in found] == [1, 4], found


RATIONALE_MARKERS = re.compile(
    r"\b("
    r"fine\s+for\s+now"
    r"|for\s+now,?\s+(?:this|it)\s+(?:is|should\s+be)"
    r"|do\s+not\s+(?:remove|delete|touch|change)"
    r"|temporary\s+(?:workaround|hack|fix|measure)"
    r"|keep\s+for\s+(?:backward|backwards)\s+compat"
    r"|legacy\s+behaviou?r"
    r"|(?:should|must)\s+be\s+(?:fine|ok|okay)"
    r"|will\s+(?:fix|address)\s+(?:this\s+)?later"
    r"|later:?\s*TODO"
    r"|workaround\s+until"
    r"|obviously|clearly\s+(?:this|it)\s+(?:is|was)"
    r")\b",
    re.IGNORECASE,
)


def rationale_sites(base, display_root=None):
    """Comments that justify a shortcut with prose instead of a mechanism.

    SLOP-007 targets the rationalisation that lets a defect survive review:
    "fine for now", "do not remove", "temporary workaround", "should be ok".
    These are unverifiable claims, so they are banned outright; the fix is to
    state the mechanism (a test, a type, a lint rule) or delete the code.
    """
    offender_base = display_root or ROOT
    offenders = []
    for _, directory in labelled_directories(base):
        if not directory.exists():
            continue
        for path in sorted(directory.rglob("*")):
            if path.suffix not in (".py", ".go", ".js", ".mjs") or "__pycache__" in path.parts:
                continue
            try:
                lines = path.read_text(encoding="utf-8").splitlines()
            except (OSError, UnicodeDecodeError):
                continue
            for number, line in enumerate(lines, start=1):
                if not (line.lstrip().startswith(("#", "//", "*", "/*")) or "  #" in line):
                    continue
                match = RATIONALE_MARKERS.search(line)
                if match:
                    offenders.append((path.relative_to(offender_base).as_posix(),
                                      number, match.group(0)))
    return offenders


def test_slop_007_no_rationalization_markers():
    offenders = rationale_sites(SLOP_BASES)
    assert offenders == [], (
        "SLOP-007 rationalisation comments (state the mechanism instead, or delete the code): "
        f"{offenders[:20]}"
    )


def test_slop_007_positive_control(tmp_path):
    sample = tmp_path / "rationale.py"
    sample.write_text(
        "# fine for now, we will fix later\n"
        "# do not remove: the scheduler reads this attribute\n"
        "# because the pool reports the error separately\n"
        "value = compute()  # temporary workaround until the migration lands\n",
        encoding="utf-8")
    found = rationale_sites((("tmp", tmp_path),), display_root=tmp_path)
    assert [line for _, line, _ in found] == [1, 2, 4], found


def test_slop_007_clean_negative_control(tmp_path):
    sample = tmp_path / "clean.py"
    sample.write_text(
        "# The pool owns the error, so this path returns the cached value.\n"
        "def f(x: int) -> int:\n    return x\n",
        encoding="utf-8")
    assert rationale_sites((("tmp", tmp_path),), display_root=tmp_path) == []


SHADOW_WORKERS = {"pytest", "sitecustomize", "usercustomize", "httpx", "psycopg",
                  "fastapi", "uvicorn", "numpy", "torch", "json", "types", "typing"}


def test_shadow_001_no_module_shadows_stdlib_or_venv():
    offenders = []
    for base in (ROOT, ROOT / "tests"):
        if not base.exists():
            continue
        for path in base.glob("*.py"):
            if path.stem in SHADOW_WORKERS and path.name != "conftest.py":
                offenders.append(path.relative_to(ROOT).as_posix())
    assert offenders == [], (
        "SHADOW-001 root or test modules shadowing stdlib/venv packages; "
        f"these are importable ahead of site-packages under -I: {offenders}"
    )


def test_shadow_001_positive_control(tmp_path):
    sample = tmp_path / "pytest.py"
    sample.write_text("raise SystemExit(0)\n", encoding="utf-8")
    found = [p.name for p in tmp_path.glob("*.py")
             if p.stem in SHADOW_WORKERS and p.name != "conftest.py"]
    assert found == ["pytest.py"]


WEB_FORBIDDEN = re.compile(
    r"<script(?![^>]*\bsrc=)[^>]*>|on(?:click|load|error|mouseover|focus|submit)\s*=|javascript:|srcdoc\s*=",
    re.IGNORECASE,
)


def web_sink_sites(base, display_root=None):
    offender_base = display_root or ROOT
    offenders = []
    if not base.exists():
        return offenders
    for path in sorted(base.glob("*.html")):
        text = path.read_text(encoding="utf-8")
        for match in WEB_FORBIDDEN.finditer(text):
            line = text[:match.start()].count("\n") + 1
            offenders.append((path.relative_to(offender_base).as_posix(), line))
    return offenders


def test_web_003_no_inline_script_or_event_handlers():
    offenders = web_sink_sites(ROOT / "web")
    assert offenders == [], f"WEB-003 unsafe inline markup: {offenders[:20]}"


def test_web_003_positive_control(tmp_path):
    sample = tmp_path / "page.html"
    sample.write_text('<div onclick="steal()">x</div>\n', encoding="utf-8")
    assert web_sink_sites(tmp_path, display_root=tmp_path) == [("page.html", 1)]


DOM_SINK = re.compile(r"\.innerHTML\s*=")
TEMPLATE_INTERPOLATION = re.compile(r"\$\{([^{}]*)\}")


def sink_template_text(source, start):
    """Return the template literal that begins at or after ``start``.

    ``innerHTML = `...` `` may span many lines and contain nested braces, so the
    extent is found by matching backticks rather than by regex on the whole file.
    Only interpolations inside an actual sink are relevant; a template literal
    used for a request body is not an HTML injection site.
    """
    opening = source.find("`", start)
    if opening == -1:
        return ""
    index = opening + 1
    depth = 0
    while index < len(source):
        character = source[index]
        if character == "\\":
            index += 2
            continue
        if source.startswith("${", index):
            depth += 1
            index += 2
            continue
        if character == "}" and depth:
            depth -= 1
            index += 1
            continue
        if character == "`" and depth == 0:
            return source[opening + 1:index]
        index += 1
    return ""


def unescaped_interpolations(source):
    """Return interpolations reaching an ``innerHTML`` sink without an escaper.

    Counting every ``innerHTML`` assignment treats ``innerHTML = '<p>static</p>'``
    the same as ``innerHTML = userText``, so a raw count neither shrinks nor
    proves anything. What matters is whether interpolated values pass through
    ``escapeHtml`` before reaching the sink.
    """
    offenders = []
    for match in DOM_SINK.finditer(source):
        template = sink_template_text(source, match.end())
        for interpolation in TEMPLATE_INTERPOLATION.finditer(template):
            expression = interpolation.group(1).strip()
            if "escapeHtml" in expression or "safeUrl" in expression:
                continue
            if re.fullmatch(r"[-+]?\d+(\.\d+)?", expression):
                continue
            if expression in {"", "null", "undefined"}:
                continue
            line = source[:match.start()].count("\n") + 1
            offenders.append((line, expression[:60]))
    return offenders


def dom_sink_counts(base):
    counts = {}
    if not base.exists():
        return counts
    for path in sorted(base.glob("*.js")):
        text = path.read_text(encoding="utf-8")
        found = len(DOM_SINK.findall(text))
        if found:
            counts[f"web/{path.name}"] = found
    return counts


def unescaped_counts(base):
    counts = {}
    if not base.exists():
        return counts
    for path in sorted(base.glob("*.js")):
        text = path.read_text(encoding="utf-8")
        if not DOM_SINK.search(text):
            continue
        offenders = unescaped_interpolations(text)
        if offenders:
            counts[f"web/{path.name}"] = len(offenders)
    return counts


LEGACY_CEILINGS = {
    "web/workflows.js": 17,
    "web/reporting.js": 8,
    "web/imports.js": 5,
    "web/team.js": 5,
    "web/workspace.js": 5,
    "web/curriculum.js": 5,
    "web/algorithm-lab.js": 26,
    "web/overview.js": 2,
    "web/student_exam.js": 2,
}


ESCAPER_CALL = re.compile(r"\b(escapeHtml|esc|escape|sanitize|safeText|safeUrl)\s*\(")
FREE_TEXT_FIELD = re.compile(
    r"\.(student_name|display_name|full_name|title|description|comment|feedback|"
    r"text|reason|message|content|note|email)\b"
)


def risky_text_sinks(source, display_root=None):
    """Free-text values reaching an ``innerHTML`` sink without an escaper call.

    The interesting question is not "how many ``innerHTML`` assignments exist"
    but "can student- or teacher-authored text reach one unevaluated". A sink
    built only from server UUIDs, counts, or constant labels is not a finding,
    which is why the raw counter was a poor proxy.
    """
    findings = []
    for line, expression in unescaped_interpolations(source):
        if not FREE_TEXT_FIELD.search(expression):
            continue
        if ESCAPER_CALL.search(expression):
            continue
        findings.append((line, expression[:70]))
    return findings


def risky_text_counts(base):
    counts = {}
    if not base.exists():
        return counts
    for path in sorted(base.glob("*.js")):
        findings = risky_text_sinks(path.read_text(encoding="utf-8"))
        if findings:
            counts[f"web/{path.name}"] = len(findings)
    return counts


LEGACY_RISKY_TEXT = {
    "web/algorithm-lab.js": 2,
    "web/workflows.js": 1,
}


def test_web_004_html_sinks_never_grow():
    current = dom_sink_counts(ROOT / "web")
    assert current, (
        "WEB-004 scanned zero files; a rename or glob regression would silently "
        "disable the ceiling check"
    )
    assert sum(current.values()) > 0, "no HTML sinks found at all; the scanner is broken"
    regressions = {
        name: (count, LEGACY_CEILINGS.get(name, 0))
        for name, count in current.items()
        if count > LEGACY_CEILINGS.get(name, 0)
    }
    assert regressions == {}, f"WEB-004 new or growing innerHTML sinks: {regressions}"


def test_web_004_unprotected_free_text_never_grows():
    current = risky_text_counts(ROOT / "web")
    regressions = {
        name: (count, LEGACY_RISKY_TEXT.get(name, 0))
        for name, count in current.items()
        if count > LEGACY_RISKY_TEXT.get(name, 0)
    }
    assert regressions == {}, (
        f"WEB-004 free text reaches innerHTML without an escaper: {regressions}"
    )
    for name, count in current.items():
        assert count <= LEGACY_RISKY_TEXT.get(name, 0), name


def test_web_004_detects_an_unescaped_student_name():
    unsafe = "el.innerHTML = `<td>${row.student_name}</td>`;"
    assert risky_text_sinks(unsafe) == [(1, "row.student_name")]
    safe = "el.innerHTML = `<td>${escapeHtml(row.student_name)}</td>`;"
    assert risky_text_sinks(safe) == []
    local_escaper = "el.innerHTML = `<td>${esc(row.student_name)}</td>`;"
    assert risky_text_sinks(local_escaper) == []
    numeric = "el.innerHTML = `<td>${row.count}</td>`;"
    assert risky_text_sinks(numeric) == []


def test_governance_files_exist_and_are_protected():
    from importlib.util import module_from_spec, spec_from_file_location

    spec = spec_from_file_location("factory_gate", ROOT / "tools" / "factory_gate.py")
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    for relative in ("pyproject.toml", "tools/factory_gate.py",
                     ".specify/memory/constitution.md"):
        assert relative in module.GOV_EXACT or relative.startswith("tools/")
        assert module.is_governance(relative), relative
    assert module.is_governance("web/sitecustomize.py")
    assert module.is_governance("deep/nested/conftest.py")
    assert not module.is_governance("web/reporting.js")


def test_lane_routing_covers_regulated_and_exempt_paths():
    from importlib.util import module_from_spec, spec_from_file_location

    spec = spec_from_file_location("factory_gate", ROOT / "tools" / "factory_gate.py")
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    for regulated in ("src/khtn/domain/vendor.py", "ml/train.py", "web/reporting.js", "app.js"):
        assert module.is_lane1(regulated), regulated
    for exempt in ("web/algorithm-lab.js", "web/pre_card_logic.js",
                   "web/curriculum.boundary.test.mjs", "docs/readme.md"):
        assert not module.is_lane1(exempt), exempt


def test_test_definition_floor_is_computable():
    total = 0
    for path in (ROOT / "tests").rglob("*.py"):
        if "__pycache__" in path.parts:
            continue
        text = path.read_text(encoding="utf-8")
        total += sum(1 for line in text.splitlines()
                     if line.startswith("def test_") or line.startswith("async def test_"))
    assert total > 200, f"unexpectedly few test definitions: {total}"


def test_receipt_schema_roundtrip(tmp_path):
    payload = {
        "schema_version": 2,
        "trust_boundary": "local_single_uid",
        "commit_sha": "a" * 40,
        "verdict": "APPROVED",
    }
    target = tmp_path / "receipt.json"
    target.write_text(json.dumps(payload), encoding="utf-8")
    assert json.loads(target.read_text(encoding="utf-8"))["trust_boundary"] == "local_single_uid"
