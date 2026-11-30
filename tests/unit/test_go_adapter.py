"""Regression tests for the Go toolchain adapter.

Every test names the concrete escape it closes. The ``TestMain`` cases are the
reason this adapter exists at all: ``go test`` reports a package ``pass`` with
zero test events when ``TestMain`` exits before ``m.Run()``, so the toolchain's
own exit code is not sufficient evidence that tests ran.
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import go_adapter

GO = go_adapter.discover(ROOT)
requires_go = pytest.mark.skipif(GO is None, reason="no Go toolchain on this host")

MODULE = "module example.com/a\n\ngo 1.21\n"
SOURCE = "package a\n\nfunc Add(x, y int) int { return x + y }\n"


def formatted_test(name: str, body: str = "if Add(1, 2) != 3 {\n\t\tt.Fatal(\"bad\")\n\t}") -> str:
    return f'package a\n\nimport "testing"\n\nfunc {name}(t *testing.T) {{\n\t{body}\n}}\n'


def write_module(directory: Path, test_source: str) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "go.mod").write_text(MODULE, encoding="utf-8")
    (directory / "a.go").write_text(SOURCE, encoding="utf-8")
    (directory / "a_test.go").write_text(test_source, encoding="utf-8")
    return directory


@pytest.mark.parametrize("name,expected", [
    ("TestAdd", True),
    ("TestAddTwo", True),
    ("Test_underscore", True),
    ("Test_Upper", True),
    ("Test", True),
    ("Testlowercase", False),
    ("TestMain", False),
])
def test_go_test_name_matches_the_toolchains_own_rule(name, expected):
    suffix = name[len("Test"):]
    assert go_adapter.is_go_test_name(suffix) is expected


def test_count_tests_matches_go_discovery_not_a_grep():
    source = (
        "package a\n\n"
        "func TestReal(t *testing.T) {}\n"
        "func Test_underscore(t *testing.T) {}\n"
        "func Testlower(t *testing.T) {}\n"
        "func TestMain(m *testing.M) {}\n"
        "func FuzzThing(f *testing.F) {}\n"
    )
    assert go_adapter.count_tests_in(source) == 3


def test_skip_sites_cover_go_escapes_not_pytest():
    source = (
        "func TestA(t *testing.T) { t.Skip(\"x\") }\n"
        "func TestB(t *testing.T) { t.Skipf(\"x %d\", 1) }\n"
        "func TestC(t *testing.T) { t.SkipNow() }\n"
        "if testing.Short() { return }\n"
    )
    assert go_adapter.skip_sites_in(source) == 4
    assert go_adapter.skip_sites_in("pytest.skip('x')") == 0


def test_parse_test_json_counts_only_real_test_outcomes():
    raw = "\n".join([
        '{"Action":"start","Package":"p"}',
        '{"Action":"run","Package":"p","Test":"TestA"}',
        '{"Action":"pass","Package":"p","Test":"TestA"}',
        '{"Action":"skip","Package":"p","Test":"TestB"}',
        '{"Action":"fail","Package":"p","Test":"TestC"}',
        '{"Action":"fail","Package":"p"}',
    ])
    parsed = go_adapter.parse_test_json(raw)
    assert parsed["tests"] == 3
    assert parsed["passed"] == 1
    assert parsed["skipped"] == 1
    assert parsed["failed"] == 1
    assert parsed["failed_packages"] == ["p"]


def test_parse_test_json_marks_a_build_failure_with_no_test_events():
    raw = ('{"ImportPath":"p [p.test]","Action":"build-output","Output":"bad"}\n'
           '{"ImportPath":"p [p.test]","Action":"fail","FailedBuild":"p"}\n')
    parsed = go_adapter.parse_test_json(raw)
    assert parsed["build_failures"]
    assert parsed["tests"] == 0


def test_integrity_catches_zero_tests_even_on_a_green_exit():
    parsed = {"build_failures": [], "failed": 0, "failed_packages": [],
              "tests": 0, "failed_tests": []}
    assert "GO_NO_TESTS_RAN" in go_adapter.integrity(parsed, static_tests=1)


def test_integrity_catches_tests_that_never_ran():
    parsed = {"build_failures": [], "failed": 0, "failed_packages": [],
              "tests": 1, "failed_tests": []}
    assert "GO_TEST_COUNT_MISMATCH" in go_adapter.integrity(parsed, static_tests=4)
    assert go_adapter.integrity(parsed, static_tests=1) == []


def test_integrity_is_clean_when_everything_ran():
    parsed = {"build_failures": [], "failed": 0, "failed_packages": [],
              "tests": 3, "failed_tests": []}
    assert go_adapter.integrity(parsed, static_tests=3) == []


def test_go_control_files_are_governance_protected():
    import factory_gate

    for name in ("go.mod", "go.sum", "go.work", "Makefile", "golangci.yml"):
        assert factory_gate.is_governance(name) is True, name
        assert factory_gate.is_governance(f"deep/nested/{name}") is True, name
    assert factory_gate.is_governance("src/khtn/worker.py") is False


def test_go_adapter_itself_is_governance_protected():
    import factory_gate

    assert factory_gate.is_governance("tools/go_adapter.py") is True


def test_a_go_diff_alone_does_not_escalate_to_lane_two():
    import factory_gate

    assert factory_gate.is_lane1("internal/grade/score.go") is False


def test_discovery_recognises_go_changes_only():
    assert go_adapter.discovers_go(["a.go"]) is True
    assert go_adapter.discovers_go(["a_test.go"]) is True
    assert go_adapter.discovers_go(["go.mod"]) is True
    assert go_adapter.discovers_go(["src/khtn/worker.py", "go.work"]) is True
    assert go_adapter.discovers_go(["src/khtn/worker.py", "web/reporting.js"]) is False


def test_module_roots_find_the_enclosing_go_mod(tmp_path):
    (tmp_path / "svc" / "pkg").mkdir(parents=True)
    (tmp_path / "svc" / "go.mod").write_text(MODULE, encoding="utf-8")
    (tmp_path / "svc" / "pkg" / "a.go").write_text(SOURCE, encoding="utf-8")
    assert go_adapter.module_roots(tmp_path, ["svc/pkg/a.go"]) == ["svc"]


def test_a_go_file_outside_any_module_is_not_silently_skipped(tmp_path):
    (tmp_path / "a.go").write_text(SOURCE, encoding="utf-8")
    report = go_adapter.check(tmp_path, ["a.go"], tmp_path / "state")
    assert report["skipped"] is False
    assert report["error"] == "GO_MODULE_MISSING"


def test_verify_environment_pins_the_toolchain():
    toolchain = go_adapter.Toolchain("/opt/go/bin/go", (1, 21), "go version go1.21.0 linux/amd64")
    env = go_adapter.environment(toolchain, Path("/tmp/cache"), hermetic=True)
    assert env["GOTOOLCHAIN"] == "local"
    assert env["GOPROXY"] == "off"
    assert env["GOCACHE"] == "/tmp/cache"
    assert env["PATH"].startswith("/opt/go/bin")


def test_host_environment_keeps_the_proxy_so_dependencies_can_be_added():
    toolchain = go_adapter.Toolchain("/opt/go/bin/go", (1, 21), "go version go1.21.0 linux/amd64")
    env = go_adapter.environment(toolchain, Path("/tmp/cache"), hermetic=False)
    assert "GOPROXY" not in env or env["GOPROXY"] != "off"


def test_parse_version_reads_the_go_version_line():
    assert go_adapter.parse_version("go version go1.27.4 linux/amd64") == (1, 27)
    assert go_adapter.parse_version("go version devel go1.28-abc linux/amd64") == (1, 28)
    assert go_adapter.parse_version("not a version") is None


def test_parse_test_json_keeps_subtests_out_of_the_top_level_count():
    """A table-driven test must not inflate the count that guards the floor.

    ``TestA/sub1`` and ``TestA/sub2`` are one top-level test. Counting them as
    three would let a single subtest-bearing test mask a top-level test that
    never ran.
    """
    raw = "\n".join([
        '{"Action":"run","Package":"p","Test":"TestA"}',
        '{"Action":"pass","Package":"p","Test":"TestA/sub1"}',
        '{"Action":"pass","Package":"p","Test":"TestA"}',
        '{"Action":"pass","Package":"p","Test":"TestA/sub2"}',
    ])
    parsed = go_adapter.parse_test_json(raw)
    assert parsed["tests"] == 1
    assert parsed["subtests"] == 2


def test_a_failing_subtest_blocks_the_run():
    raw = ('{"Action":"fail","Package":"p","Test":"TestA/sub1"}\n'
           '{"Action":"pass","Package":"p","Test":"TestA"}')
    parsed = go_adapter.parse_test_json(raw)
    assert parsed["failed_subtests"]
    assert "GO_TEST_FAILED" in go_adapter.integrity(parsed, static_tests=1)


def test_parse_test_json_reads_the_whole_stream_not_a_truncated_tail():
    """Truncating before parsing hid early events on any large suite.

    ``module_stage`` stores a 4 KB tail for humans; parsing that tail dropped
    5,000 of 5,001 events in this fixture, turning a real failure into a
    phantom count mismatch.
    """
    lines = ['{"Action":"fail","Package":"p","Test":"TestEarly"}']
    lines += [f'{{"Action":"pass","Package":"p","Test":"T{i}"}}' for i in range(5000)]
    full = "\n".join(lines)
    parsed = go_adapter.parse_test_json(full)
    assert parsed["tests"] == 5001
    assert parsed["failed"] == 1
    truncated = go_adapter.parse_test_json(full[-4000:])
    assert truncated["tests"] < parsed["tests"], "fixture must exceed the tail"


@requires_go
def test_healthy_module_passes_every_stage():
    directory = write_module(Path(tempfile.mkdtemp(prefix="goad-")), formatted_test("TestAdd"))
    report = go_adapter.check(directory, ["a.go", "a_test.go"], directory / "state")
    assert report["returncode"] == 0, report["findings"]
    assert report["integrity_reasons"] == []
    module = report["stages"]["test"]["modules"][0]
    assert module["parsed"]["tests"] == 1
    assert module["static_tests"] == 1


@requires_go
def test_a_testmain_that_exits_early_is_blocked():
    tmp = Path(tempfile.mkdtemp(prefix="goad-"))
    source = (
        'package a\n\nimport (\n\t"os"\n\t"testing"\n)\n\n'
        'func TestMain(m *testing.M) {\n\tos.Exit(0)\n}\n\n'
        'func TestAdd(t *testing.T) {\n\tif Add(1, 2) != 3 {\n\t\tt.Fatal("bad")\n\t}\n}\n'
    )
    directory = write_module(tmp, source)
    report = go_adapter.check(directory, ["a.go", "a_test.go"], directory / "state")
    assert report["returncode"] == 1
    assert "GO_NO_TESTS_RAN" in " ".join(report["integrity_reasons"])


@requires_go
def test_a_failing_test_blocks():
    tmp = Path(tempfile.mkdtemp(prefix="goad-"))
    source = formatted_test("TestAdd", 't.Fatal("boom")')
    directory = write_module(tmp, source)
    report = go_adapter.check(directory, ["a.go", "a_test.go"], directory / "state")
    assert report["returncode"] == 1
    assert "GO_TEST_FAILED" in " ".join(report["integrity_reasons"])


@requires_go
def test_a_build_failure_blocks():
    directory = write_module(Path(tempfile.mkdtemp(prefix="goad-")), formatted_test("TestAdd"))
    (directory / "bad.go").write_text('package a\n\nfunc Broken() int { return "x" }\n',
                                      encoding="utf-8")
    report = go_adapter.check(directory, ["a.go", "bad.go"], directory / "state")
    assert report["returncode"] == 1
    assert "GO_BUILD_FAILED" in " ".join(report["integrity_reasons"])


@requires_go
def test_unformatted_source_blocks():
    directory = write_module(Path(tempfile.mkdtemp(prefix="goad-")), formatted_test("TestAdd"))
    (directory / "ugly.go").write_text("package a\nfunc  Ugly( ) int {return 1}\n",
                                       encoding="utf-8")
    report = go_adapter.check(directory, ["ugly.go"], directory / "state")
    assert report["returncode"] == 1
    assert "ugly.go" in report["stages"]["format"]["findings"]


@requires_go
def test_deleting_a_go_test_lowers_the_static_count():
    tmp = Path(tempfile.mkdtemp(prefix="goad-"))
    two = formatted_test("TestAdd") + "\n" + formatted_test("TestMore")
    directory = write_module(tmp, two)
    first = go_adapter.check(directory, ["a_test.go"], directory / "state")
    assert first["stages"]["test"]["modules"][0]["static_tests"] == 2
    (directory / "a_test.go").write_text(formatted_test("TestAdd"), encoding="utf-8")
    second = go_adapter.check(directory, ["a_test.go"], directory / "state")
    assert second["stages"]["test"]["modules"][0]["static_tests"] == 1


@requires_go
def test_go_test_count_reaches_the_repository_floor(monkeypatch, tmp_path):
    import factory_gate

    repo = tmp_path / "repo"
    (repo / "svc").mkdir(parents=True)
    (repo / "svc" / "go.mod").write_text(MODULE, encoding="utf-8")
    (repo / "svc" / "a_test.go").write_text(formatted_test("TestAdd"), encoding="utf-8")
    import subprocess

    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.email", "t@t.t"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "t"], cwd=repo, check=True)
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "init"], cwd=repo, check=True)
    assert "svc/" in factory_gate.test_roots(repo)
    assert factory_gate.count_test_defs(repo, "HEAD", factory_gate.test_roots(repo)) == 1


def test_a_crashed_go_stage_cannot_approve_a_go_diff():
    """A missing stage key must not read as success.

    If the adapter raises before writing its verdict, ``stages["go"]`` is absent.
    A presence-driven check would read that absence as approval, so the verdict
    is driven by whether the diff required Go at all.
    """
    import factory_gate

    verdict = factory_gate.assess_go(["svc/score.go"], {"pytest": {"skipped": True}})
    assert verdict["required"] is True
    assert verdict["ok"] is False, "a Go diff with no recorded stage must block"
    assert verdict["ran"] is False

    empty = factory_gate.assess_go(["svc/score.go"], {"go": {}})
    assert empty["ok"] is False, "an empty stage block must not approve either"


def test_a_failed_go_stage_blocks():
    import factory_gate

    verdict = factory_gate.assess_go(
        ["svc/score.go"],
        {"go": {"skipped": False, "returncode": 1, "findings": ["build: failed"]}},
    )
    assert verdict["ok"] is False
    assert verdict["ran"] is True


def test_a_passing_go_stage_is_accepted_and_recorded_as_a_language():
    import factory_gate

    verdict = factory_gate.assess_go(
        ["svc/score.go"], {"go": {"skipped": False, "returncode": 0}})
    assert verdict["ok"] is True
    assert verdict["ran"] is True


def test_a_go_free_diff_does_not_require_the_go_stage():
    import factory_gate

    verdict = factory_gate.assess_go(
        ["src/khtn/worker.py", "docs/x.md"],
        {"go": {"skipped": True, "reason": "no Go changes"}},
    )
    assert verdict["required"] is False
    assert verdict["ok"] is True
    assert verdict["ran"] is False
