from __future__ import annotations

import tempfile
from collections.abc import Callable
from pathlib import Path

from scripts.competitive_evidence import (
    CHILD_EXECUTION_FAILED,
    CHILD_IDENTITY_MISMATCH,
    CHILD_MISSING,
    CHILD_SKIPPED,
    JUNIT_INVALID,
    PROCESS_EXIT_NONZERO,
    STALE_RUN_ARTIFACT,
    classify_child,
    classify_suites,
    parse_junit,
)

MODULE = "tests.integration.test_competitive_remediation"


def _node(child: str) -> str:
    return f"tests/integration/test_competitive_remediation.py::test_rm03[{child}]"


def _suite(body: str, *, tests: int, failures: int = 0, errors: int = 0, skipped: int = 0,
           nonce: str | None = None) -> str:
    nonce_attr = f' nonce="{nonce}"' if nonce else ""
    return (f'<testsuites{nonce_attr}><testsuite name="pytest" tests="{tests}" failures="{failures}" '
            f'errors="{errors}" skipped="{skipped}">{body}</testsuite></testsuites>')


def _case(child: str, inner: str = "") -> str:
    return f'<testcase classname="{MODULE}" name="test_rm03[{child}]">{inner}</testcase>'


def _write(path: Path, content: str) -> Path:
    path.write_text(content, encoding="utf-8")
    return path


def _nonzero_exit() -> None:
    with tempfile.TemporaryDirectory() as directory:
        report = _write(Path(directory) / "r.xml", _suite(_case("nonzero_exit"), tests=1))
        parsed = parse_junit(report)
        outcome = classify_child(process_exit=1, junit=parsed, expected_nodeid=_node("nonzero_exit"))
        assert outcome["ok"] is False and outcome["reason"] == PROCESS_EXIT_NONZERO, outcome
        assert outcome["exit_code"] == 3, outcome
        control = classify_child(process_exit=0, junit=parsed, expected_nodeid=_node("nonzero_exit"))
        assert control["ok"] is True, control


def _wrong_node() -> None:
    with tempfile.TemporaryDirectory() as directory:
        report = _write(Path(directory) / "r.xml", _suite(_case("other_child"), tests=1))
        parsed = parse_junit(report)
        outcome = classify_child(process_exit=0, junit=parsed, expected_nodeid=_node("wrong_node"))
        assert outcome["ok"] is False and outcome["reason"] == CHILD_IDENTITY_MISMATCH, outcome
        control = classify_child(process_exit=0, junit=parsed, expected_nodeid=_node("other_child"))
        assert control["ok"] is True, control


def _multi_suite() -> None:
    with tempfile.TemporaryDirectory() as directory:
        first = _suite(_case("first"), tests=1)
        second = _suite(_case("second", '<failure message="boom"/>'), tests=1, failures=1)
        report = _write(Path(directory) / "r.xml",
                        f'<testsuites>{first.removeprefix("<testsuites>").removesuffix("</testsuites>")}'
                        f'{second.removeprefix("<testsuites>").removesuffix("</testsuites>")}</testsuites>')
        parsed = parse_junit(report)
        assert parsed["totals"]["failures"] == 1, parsed
        assert len(parsed["testcases"]) == 2, parsed
        outcome = classify_suites(process_exit=0, junit=parsed,
                                  expected_nodeids=[_node("first"), _node("second")])
        assert outcome["ok"] is False and outcome["reason"] == CHILD_EXECUTION_FAILED, outcome
        healthy = _write(Path(directory) / "ok.xml",
                         _suite(_case("first") + _case("second"), tests=2))
        control = classify_suites(process_exit=0, junit=parse_junit(healthy),
                                  expected_nodeids=[_node("first"), _node("second")])
        assert control["ok"] is True, control


def _stale_xml() -> None:
    with tempfile.TemporaryDirectory() as directory:
        report = _write(Path(directory) / "r.xml", _suite(_case("stale_xml"), tests=1, nonce="nonce-old"))
        outcome = parse_junit(report, run_nonce="nonce-new")
        assert outcome["ok"] is False and outcome["reason"] == STALE_RUN_ARTIFACT, outcome
        control = parse_junit(report, run_nonce="nonce-old")
        assert control["ok"] is True, control


def _zero_skip() -> None:
    with tempfile.TemporaryDirectory() as directory:
        empty = _write(Path(directory) / "empty.xml", _suite("", tests=0))
        missing = classify_child(process_exit=0, junit=parse_junit(empty), expected_nodeid=_node("zero_skip"))
        assert missing["ok"] is False and missing["reason"] == CHILD_MISSING, missing
        assert missing["exit_code"] == 4, missing
        skipped = _write(Path(directory) / "skip.xml",
                         _suite(_case("zero_skip", "<skipped/>"), tests=1, skipped=1))
        outcome = classify_child(process_exit=0, junit=parse_junit(skipped), expected_nodeid=_node("zero_skip"))
        assert outcome["ok"] is False and outcome["reason"] == CHILD_SKIPPED, outcome
        assert outcome["exit_code"] == 3, outcome


def _junit_outcomes() -> None:
    with tempfile.TemporaryDirectory() as directory:
        malformed = _write(Path(directory) / "bad.xml", "<testsuite tests='1'")
        assert parse_junit(malformed)["reason"] == JUNIT_INVALID
        truncated = _write(Path(directory) / "trunc.xml", "<testsuites><testsuite tests='1'>")
        assert parse_junit(truncated)["reason"] == JUNIT_INVALID
        xfail = _write(Path(directory) / "xfail.xml",
                       _suite(_case("junit_outcomes", '<skipped type="pytest.xfail"/>'), tests=1, skipped=1))
        skipped = classify_child(process_exit=0, junit=parse_junit(xfail), expected_nodeid=_node("junit_outcomes"))
        assert skipped["reason"] == CHILD_SKIPPED, skipped
        xpass = _write(Path(directory) / "xpass.xml",
                       _suite(_case("junit_outcomes", '<failure type="pytest.xpass" message="xpassed"/>'),
                              tests=1, failures=1))
        failed = classify_child(process_exit=0, junit=parse_junit(xpass), expected_nodeid=_node("junit_outcomes"))
        assert failed["reason"] == CHILD_EXECUTION_FAILED, failed
        teardown = _write(Path(directory) / "teardown.xml",
                          _suite(_case("junit_outcomes", '<error message="teardown failed"/>'),
                                 tests=1, errors=1))
        torn = classify_child(process_exit=0, junit=parse_junit(teardown), expected_nodeid=_node("junit_outcomes"))
        assert torn["reason"] == CHILD_EXECUTION_FAILED, torn
        control = _write(Path(directory) / "pass.xml", _suite(_case("junit_outcomes"), tests=1))
        assert classify_child(process_exit=0, junit=parse_junit(control),
                              expected_nodeid=_node("junit_outcomes"))["ok"] is True


CASES: dict[str, Callable[[], None]] = {
    "nonzero_exit": _nonzero_exit,
    "wrong_node": _wrong_node,
    "multi_suite": _multi_suite,
    "stale_xml": _stale_xml,
    "zero_skip": _zero_skip,
    "junit_outcomes": _junit_outcomes,
}
