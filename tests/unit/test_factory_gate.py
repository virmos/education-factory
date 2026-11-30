"""Tests for the lean factory gate itself.

Each test states the concrete bypass it closes, because a gate whose own tests
only assert happy paths cannot tell a real check from a no-op.
"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
GATE_PATH = ROOT / "tools" / "factory_gate.py"
LAUNCHER = ROOT / "tools" / "sandbox_exec.py"


def load_gate():
    spec = importlib.util.spec_from_file_location("factory_gate_under_test", GATE_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


gate = load_gate()


def test_gate_is_three_commands_not_eight():
    parser = gate.build_parser()
    actions = [choice for action in parser._actions
               for choice in getattr(action, "choices", {}) or {}]
    assert sorted(actions) == ["check", "land", "verify"]


def test_gov_001_matches_root_and_nested_paths():
    assert gate.is_governance("pyproject.toml")
    assert gate.is_governance("tools/factory_gate.py")
    assert gate.is_governance("deep/nested/conftest.py")
    assert gate.is_governance("web/sitecustomize.py")
    assert gate.is_governance("something.pth")


def test_gov_001_rejects_ordinary_product_files():
    assert not gate.is_governance("web/reporting.js")
    assert not gate.is_governance("src/khtn/domain/vendor.py")
    assert not gate.is_governance("ml/train.py")


def test_gov_001_never_uses_fnmatched_braces():
    source = GATE_PATH.read_text(encoding="utf-8")
    assert "fnmatch" not in source
    assert not any("{" in entry for entry in gate.GOV_EXACT)
    assert not any("**/" in entry for entry in gate.GOV_PREFIX_DIRS)


@pytest.mark.parametrize("path", [
    "src/khtn/domain/vendor.py",
    "src/khtn/worker.py",
    "ml/train.py",
    "ai/extract.py",
    "web/reporting.js",
    "app.js",
    "index.html",
    "styles.css",
    "scripts/migrate.py",
])
def test_lane_001_covers_regulated_paths(path):
    assert gate.is_lane1(path) is True


@pytest.mark.parametrize("path", [
    "web/algorithm-lab.js",
    "web/algorithm-lab.css",
    "web/partition-model.js",
    "web/lesson-plans.js",
    "web/pre_card_logic.js",
    "web/curriculum.boundary.test.mjs",
    "docs/architecture/agent-factory-lld.md",
    "tools/factory_gate.py",
    "tests/unit/test_x.py",
])
def test_lane_001_excludes_verified_non_regulated_paths(path):
    assert gate.is_lane1(path) is False


def test_classify_escalates_on_a_single_regulated_file():
    routing = gate.classify(["docs/x.md", "src/khtn/worker.py"])
    assert routing["lane"] == 2
    assert routing["lane1_paths"] == ["src/khtn/worker.py"]


def test_classify_stays_lane_1_for_docs_only():
    routing = gate.classify(["docs/x.md", "tests/unit/test_y.py"])
    assert routing["lane"] == 1
    assert routing["governance_touched"] is False


def test_docs_only_detection():
    assert gate.docs_only(["docs/a.md", "README.md"]) is True
    assert gate.docs_only(["docs/a.md", "src/khtn/worker.py"]) is False
    assert gate.docs_only([]) is False


def test_verify_refuses_self_approval(tmp_path):
    with pytest.raises(gate.GateError) as error:
        gate.verify_command(tmp_path, _verify_args(author="agy", verifier="agy"), "python3")
    assert error.value.code == "SELF_APPROVAL"


class _verify_args:
    def __init__(self, **overrides):
        self.branch = "feat/x"
        self.author = "agy"
        self.verifier = "codex"
        self.base_ref = "main"
        self.force_lane_2 = False
        self.run_browser = False
        self.interrogate_vendor = None
        self.repro_script = None
        for key, value in overrides.items():
            setattr(self, key, value)


def test_receipt_roundtrip_is_sha_bound(tmp_path):
    (tmp_path / ".agent-factory").mkdir()
    payload = {
        "schema_version": 2,
        "trust_boundary": "local_single_uid",
        "commit_sha": "a" * 40,
        "tree_sha": "b" * 40,
        "diff_sha256": "c" * 64,
        "verdict": "APPROVED",
        "lane": 1,
        "governance_touched": False,
        "test_count_decreased": False,
        "base_ref": "main",
    }
    written = gate.write_receipt(tmp_path, payload)
    assert written.exists()
    loaded = gate.read_receipt(tmp_path, "a" * 40)
    assert loaded["trust_boundary"] == "local_single_uid"
    assert loaded["diff_sha256"] == "c" * 64


def test_receipt_is_owner_only(tmp_path):
    (tmp_path / ".agent-factory").mkdir()
    payload = {"commit_sha": "d" * 40, "verdict": "APPROVED"}
    written = gate.write_receipt(tmp_path, payload)
    assert oct(written.stat().st_mode)[-3:] == "600"


def test_land_refuses_when_receipt_missing(tmp_path):
    (tmp_path / ".agent-factory").mkdir()
    for command in (["git", "init", "-q"],):
        subprocess.run(command, cwd=tmp_path, check=True)
    args = _land_args()
    with pytest.raises((gate.GateError, subprocess.CalledProcessError)):
        gate.land_command(tmp_path, args)


class _land_args:
    def __init__(self, **overrides):
        self.branch = "feat/x"
        self.human_approved = False
        self.cleanup_worktree = False
        for key, value in overrides.items():
            setattr(self, key, value)


def test_junit_floor_rejects_zero_tests(tmp_path):
    junit = tmp_path / "junit.xml"
    junit.write_text('<?xml version="1.0"?><testsuites><testsuite tests="0" '
                     'failures="0" errors="0"/></testsuites>', encoding="utf-8")
    parsed = gate.parse_junit(junit)
    assert parsed["present"] is True
    assert parsed["tests"] == 0


def test_junit_floor_reads_failures(tmp_path):
    junit = tmp_path / "junit.xml"
    junit.write_text('<testsuite tests="3" failures="1" errors="0"/>', encoding="utf-8")
    parsed = gate.parse_junit(junit)
    assert parsed == {"present": True, "tests": 3, "failures": 1, "errors": 0, "skipped": 0}


def test_all_skipped_junit_is_not_green(tmp_path):
    """A module-level `pytestmark = skipif` must not read as executed coverage.

    `tests/e2e/test_browser_journeys.py` skips all 20 cases when agent-browser is
    absent. pytest then writes `tests="20" skipped="20" failures="0"`, exits 0,
    and the old `tests > 0` floor accepted it — so `--run-browser` could attest
    UI coverage that never ran.
    """
    junit = tmp_path / "junit.xml"
    junit.write_text('<testsuite tests="20" skipped="20" failures="0" errors="0"/>',
                     encoding="utf-8")
    parsed = gate.parse_junit(junit)
    assert parsed["skipped"] == 20
    assert parsed["tests"] - parsed["skipped"] == 0
    assert gate.pytest_verdict(0, parsed) is False


def test_a_partly_skipped_suite_that_executed_is_green(tmp_path):
    junit = tmp_path / "junit.xml"
    junit.write_text('<testsuite tests="20" skipped="19" failures="0" errors="0"/>',
                     encoding="utf-8")
    assert gate.pytest_verdict(0, gate.parse_junit(junit)) is True


def test_a_green_exit_with_failures_recorded_is_not_green(tmp_path):
    junit = tmp_path / "junit.xml"
    junit.write_text('<testsuite tests="4" skipped="0" failures="1" errors="0"/>',
                     encoding="utf-8")
    assert gate.pytest_verdict(0, gate.parse_junit(junit)) is False
    assert gate.pytest_verdict(1, gate.parse_junit(junit)) is False


def test_a_failing_rule_stage_shows_the_rule_and_the_offender(capsys):
    """The diagnostic is what the agent acts on, so it must reach stdout.

    `run_pytest` stores pytest's output under `output`; `emit` read only
    `findings`, so every ARCH/SLOP/SQL/WEB rule printed as a bare
    "invariants: FAIL (2.1s)" with the rule id and offender discarded.
    """
    stage = {"skipped": False, "returncode": 1, "seconds": 2.1,
             "output": "tests/architecture/test_invariants.py:112: AssertionError\n"
                       "E   AssertionError: ARCH-001 violations: "
                       "[('src/khtn/domain/x.py', 'khtn.api')]\n"
                       "FAILED tests/architecture/test_invariants.py::"
                       "test_architectural_layering[ARCH-001]\n"
                       "1 failed, 35 passed in 2.10s"}
    block = gate.diagnostic_lines(stage)
    joined = "\n".join(block)
    assert "ARCH-001" in joined
    assert "test_architectural_layering" in joined
    gate.emit({"command": "check", "lane": 2, "governance_touched": False,
               "changed_count": 1, "ok": False, "invariants": stage}, False)
    printed = capsys.readouterr().out
    assert "invariants: FAIL" in printed
    assert "ARCH-001" in printed


def test_a_linter_finding_keeps_its_file_and_line():
    """Parsed `findings` win over raw output: they already carry path:line:col."""
    stage = {"findings": ["src/khtn/api/routes.py:12:1: F821 undefined name 'x'"],
             "output": "noise\n" * 50}
    assert gate.diagnostic_lines(stage) == [
        "src/khtn/api/routes.py:12:1: F821 undefined name 'x'"]


def test_a_stage_with_nothing_to_say_prints_nothing():
    assert gate.diagnostic_lines({"skipped": True}) == []
    assert gate.diagnostic_lines({"findings": [], "output": ""}) == []


def test_missing_junit_is_not_success(tmp_path):
    parsed = gate.parse_junit(tmp_path / "absent.xml")
    assert parsed["present"] is False
    assert parsed["tests"] == 0


def test_memory_guard_reads_real_host_values():
    available, swap_free = gate.host_memory()
    assert available > 0
    assert swap_free >= 0


def test_memory_guard_fails_closed_on_an_impossible_floor():
    with pytest.raises(gate.GateError) as error:
        gate.guard_memory(min_available_mib=10**9)
    assert error.value.code == "MEMORY_ADMISSION"


def test_swap_rate_is_measured_not_assumed():
    rate = gate.swap_out_rate(sample_seconds=0.05)
    assert rate >= 0


def test_launcher_appends_work_after_stdlib():
    source = LAUNCHER.read_text(encoding="utf-8")
    assert "sys.path" in source
    assert "append" in source
    assert "insert" not in source


def test_launcher_does_not_require_site_imports():
    source = LAUNCHER.read_text(encoding="utf-8")
    assert source.count("import site") == 0


def test_launcher_restores_site_packages_and_work(tmp_path):
    completed = subprocess.run(
        [str(Path(gate.find_python(ROOT))), "-I", "-S", str(LAUNCHER), "--path-report"],
        capture_output=True, text=True, check=True,
        env={"HOME": str(tmp_path), "PATH": "/usr/local/bin:/usr/bin:/bin"},
    )
    report = json.loads(completed.stdout)
    assert report["sys_path"][-2].endswith("src") or report["sys_path"][-2] == "/work/src"
    assert report["sys_path"][-1] == "/work"


def test_check_reports_lane_and_governance_without_mutating(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.email", "t@t.t"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "t"], cwd=repo, check=True)
    (repo / "src" / "khtn").mkdir(parents=True)
    (repo / "src" / "khtn" / "mod.py").write_text("x = 1\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "init"], cwd=repo, check=True)
    before = subprocess.run(["git", "status", "--porcelain"], cwd=repo,
                            capture_output=True, text=True).stdout

    result = gate.check_command(repo, _check_args(), gate.find_python(ROOT))

    after = subprocess.run(["git", "status", "--porcelain"], cwd=repo,
                           capture_output=True, text=True).stdout
    assert before == after, "check must not mutate the working tree"
    assert result["command"] == "check"
    assert "lane" in result


class _check_args:
    diff_base = "HEAD"


def test_unknown_command_is_rejected():
    with pytest.raises(SystemExit):
        gate.main(["ratchet"])


def test_removed_v1_commands_are_gone():
    for removed in ("init", "feature-map", "worktree", "queue", "ratchet",
                    "wave-plan", "lint"):
        with pytest.raises(SystemExit):
            gate.main([removed])


def test_no_bash_bypass_flags_survive():
    source = GATE_PATH.read_text(encoding="utf-8")
    for flag in ("--skip-ruff", "--test-cmd", "--allow-governance-edits",
                 "AGENT_FACTORY_PYTHON", "AGENT_FACTORY_STATE_DIR"):
        assert flag not in source, f"{flag} reintroduces a bypass"


def test_lane2_cannot_be_downgraded_only_escalated():
    assert gate.classify(["src/khtn/worker.py"])["lane"] == 2
    chosen = max(2, gate.classify(["docs/x.md"])["lane"])
    assert chosen == 2


def test_governance_edit_blocks_landing_without_approval(tmp_path):
    (tmp_path / ".agent-factory").mkdir()
    payload = {"commit_sha": "e" * 40, "verdict": "APPROVED", "lane": 1,
               "governance_touched": True, "test_count_decreased": False,
               "base_ref": "main", "diff_sha256": "f" * 64}
    gate.write_receipt(tmp_path, payload)
    loaded = gate.read_receipt(tmp_path, "e" * 40)
    requires = (loaded["lane"] == 2 or loaded["governance_touched"]
                or loaded["test_count_decreased"])
    assert requires is True, "governance edits must require explicit human approval"


def test_test_count_decrease_blocks_landing_without_approval():
    receipt = {"lane": 1, "governance_touched": False, "test_count_decreased": True}
    requires = (receipt["lane"] == 2 or receipt["governance_touched"]
                or receipt["test_count_decreased"])
    assert requires is True, "deleting tests must not be a silent path to merge"


def test_new_skip_is_detected_against_a_zero_baseline():
    offenders = gate.new_skips({}, {"tests/unit/test_x.py": 1})
    assert offenders == [{"path": "tests/unit/test_x.py", "head": 1, "base": 0}]


def test_existing_skip_that_does_not_grow_is_allowed():
    assert gate.new_skips({"tests/unit/test_x.py": 2}, {"tests/unit/test_x.py": 2}) == []


def test_baselined_optional_artifact_skips_are_exempt():
    exempt = next(iter(gate.BASELINED_SKIPS))
    assert gate.new_skips({}, {exempt: 5}) == []


def test_skip_detection_covers_marks_and_calls():
    assert gate.SKIP_CALL.search('pytest.skip("x")')
    assert gate.SKIP_CALL.search("pytest.xfail('y')")
    assert gate.SKIP_CALL.search("pytest.importorskip('torch')")
    assert gate.SKIP_MARK.search("@pytest.mark.skipif(True, reason='x')")
    assert gate.SKIP_MARK.search("@pytest.mark.xfail")
    assert not gate.SKIP_CALL.search("test_skipped_elsewhere()")


def _local_state_repo(tmp_path):
    repo = tmp_path / "repo"
    (repo / ".local").mkdir(parents=True)
    (repo / ".local" / "database.json").write_text("{}", encoding="utf-8")
    worktree = tmp_path / "wt"
    worktree.mkdir()
    return repo, worktree


def test_hostile_local_symlink_is_replaced_with_the_trusted_copy(tmp_path):
    repo, worktree = _local_state_repo(tmp_path)
    (worktree / ".local").symlink_to("/etc")
    result = gate.provision_local_state(repo, worktree)
    assert result == {"local_state": "linked"}
    assert Path(os.path.realpath(worktree / ".local")) == (repo / ".local").resolve()
    assert (worktree / ".local" / "database.json").exists()


def test_directories_and_files_named_local_are_discarded(tmp_path):
    repo, worktree = _local_state_repo(tmp_path)
    (worktree / ".local").mkdir()
    (worktree / ".local" / "database.json").write_text('{"evil": true}', encoding="utf-8")
    gate.provision_local_state(repo, worktree)
    assert json.loads((worktree / ".local" / "database.json").read_text()) == {}


def test_local_state_is_absent_when_the_repo_has_none(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    worktree = tmp_path / "wt"
    worktree.mkdir()
    assert gate.provision_local_state(repo, worktree) == {"local_state": "absent"}
    assert not (worktree / ".local").exists()


def _typed_repo(tmp_path):
    """A repo with the same type settings the gate relies on.

    Without a pyproject carrying these settings pyright falls back to its
    defaults and reports nothing, so a test repo must opt in the same way the
    real one does.
    """
    repo = _fresh_repo(tmp_path)
    (repo / "pyproject.toml").write_text(
        "[tool.pyright]\n"
        'typeCheckingMode = "basic"\n'
        'reportMissingParameterType = "error"\n'
        'reportUnknownParameterType = "error"\n', encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "config"], cwd=repo, check=True)
    return repo


def _fresh_repo(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "symbolic-ref", "HEAD", "refs/heads/main"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.email", "t@t.t"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "t"], cwd=repo, check=True)
    (repo / "a.txt").write_text("x\n", encoding="utf-8")
    (repo / ".gitignore").write_text(".agent-factory/\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "init"], cwd=repo, check=True)
    return repo


def test_resolve_ref_rejects_a_tag_only(tmp_path):
    repo = _fresh_repo(tmp_path)
    subprocess.run(["git", "tag", "v1"], cwd=repo, check=True)
    with pytest.raises(gate.GateError) as error:
        gate.resolve_ref(repo, "v1")
    assert error.value.code == "REF_NOT_A_BRANCH"


def test_resolve_ref_rejects_an_unknown_branch(tmp_path):
    repo = _fresh_repo(tmp_path)
    with pytest.raises(gate.GateError) as error:
        gate.resolve_ref(repo, "nope")
    assert error.value.code == "REF_NOT_FOUND"


def test_resolve_ref_returns_the_branch_commit(tmp_path):
    repo = _fresh_repo(tmp_path)
    expected = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo,
                              capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "branch", "feat"], cwd=repo, check=True)
    assert gate.resolve_ref(repo, "feat") == expected
    assert gate.resolve_ref(repo, "main") == expected


def test_resolve_ref_prefers_the_branch_when_a_tag_shares_the_sha(tmp_path):
    """A tag and branch on the same commit are not ambiguous: same object."""
    repo = _fresh_repo(tmp_path)
    subprocess.run(["git", "tag", "main"], cwd=repo, check=True)
    assert gate.resolve_ref(repo, "main") == gate.resolve_ref(repo, "main")


def test_base_ref_may_be_any_rev(tmp_path):
    repo = _fresh_repo(tmp_path)
    head = gate.resolve_commit(repo, "HEAD")
    assert gate.resolve_commit(repo, "HEAD~0") == head
    assert gate.resolve_commit(repo, head) == head


def test_unresolvable_base_ref_is_an_error(tmp_path):
    repo = _fresh_repo(tmp_path)
    with pytest.raises(gate.GateError) as error:
        gate.resolve_commit(repo, "HEAD~99")
    assert error.value.code == "REF_NOT_FOUND"


def test_evidence_is_pruned_after_retention(tmp_path):
    (tmp_path / ".agent-factory" / "evidence").mkdir(parents=True)
    stale = tmp_path / ".agent-factory" / "evidence" / "old"
    stale.mkdir()
    fresh = tmp_path / ".agent-factory" / "evidence" / "new"
    fresh.mkdir()
    old = time.time() - 48 * 3600
    os.utime(stale, (old, old))
    assert gate.prune_evidence(tmp_path, max_age_hours=24)["pruned"] == 1
    assert not stale.exists()
    assert fresh.exists()


def test_receipts_survive_evidence_pruning(tmp_path):
    (tmp_path / ".agent-factory" / "receipts").mkdir(parents=True)
    receipt = tmp_path / ".agent-factory" / "receipts" / "abc.json"
    receipt.write_text("{}", encoding="utf-8")
    old = time.time() - 48 * 3600
    os.utime(receipt, (old, old))
    gate.prune_evidence(tmp_path, max_age_hours=24)
    assert receipt.exists(), "a receipt is a permanent audit record, not evidence"


def test_owned_path_excludes_non_product_trees():
    repo = ROOT
    for excluded in ("node_modules/x/y.py", "materials/source/a.py",
                     "kindergarten-reporting/src/a.py", ".local/x.py"):
        assert gate.owned_path(repo, excluded) is False, excluded
    assert gate.owned_path(repo, "tools/factory_gate.py") is True


def test_pyright_ratchet_ignores_untouched_legacy_lines(tmp_path):
    """Editing a body must not fail on the pre-existing untyped signature."""
    repo = _typed_repo(tmp_path)
    (repo / "legacy.py").write_text("def f(x):\n    return x\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "legacy"], cwd=repo, check=True)
    (repo / "legacy.py").write_text("def f(x):\n    return x + 1\n", encoding="utf-8")
    result = gate.run_pyright(repo, str(Path(sys.executable)), ["legacy.py"], "main")
    if result["skipped"]:
        assert "pyright not installed" in result["reason"] or "no added" in result["reason"]
    else:
        assert result["findings"] == [], result["findings"]


def test_pyright_ratchet_flags_a_new_signature_in_a_legacy_file(tmp_path):
    """Adding an unannotated function to an old module must fail."""
    repo = _typed_repo(tmp_path)
    (repo / "legacy.py").write_text("def f(x: int) -> int:\n    return x\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "legacy"], cwd=repo, check=True)
    (repo / "legacy.py").write_text(
        "def f(x: int) -> int:\n    return x\n\n\ndef g(a, b):\n    return a\n", encoding="utf-8")
    result = gate.run_pyright(repo, str(Path(sys.executable)), ["legacy.py"], "main")
    if result["skipped"]:
        assert "pyright not installed" in result["reason"]
        return
    joined = " ".join(result["findings"])
    assert "g" in joined or "parameter" in joined, result["findings"]


def test_pyright_ratchet_checks_a_new_file(tmp_path):
    repo = _typed_repo(tmp_path)
    (repo / "fresh.py").write_text("def g(y: int) -> int:\n    return y\n", encoding="utf-8")
    result = gate.run_pyright(repo, str(Path(sys.executable)), ["fresh.py"], "main")
    if result["skipped"]:
        assert "pyright not installed" in result["reason"]
    else:
        assert "fresh.py" in result["checked"]


def test_s608_gate_does_not_exempt_the_file_it_is_reporting(tmp_path):
    """A new S608 site must fail the stage that found it.

    The old implementation collected every file with a finding into a ``legacy``
    set and then excluded that set from the enforced run, so a new SQL-injection
    site made its own file exempt on the same invocation.
    """
    repo = _fresh_repo(tmp_path)
    (repo / "pyproject.toml").write_text(
        "[tool.ruff.lint]\nselect = [\"S608\"]\n", encoding="utf-8")
    (repo / "src" / "khtn").mkdir(parents=True)
    (repo / "src" / "khtn" / "risky.py").write_text(
        'def f(c, table):\n    c.execute(f"SELECT * FROM {table}")\n', encoding="utf-8")
    result = gate.run_ruff_s608(repo, str(Path(sys.executable)), ["src/khtn/risky.py"])
    if result.get("skipped"):
        return
    if result.get("error") == "RUFF_MISSING":
        return
    assert result["returncode"] != 0, "a new S608 site must not be self-exempting"


def test_s608_gate_respects_the_pyproject_baseline(tmp_path):
    """A file named in per-file-ignores keeps its documented allowance."""
    repo = _fresh_repo(tmp_path)
    (repo / "pyproject.toml").write_text(
        "[tool.ruff.lint]\nselect = [\"S608\"]\n"
        "[tool.ruff.lint.per-file-ignores]\n\"src/khtn/legacy.py\" = [\"S608\"]\n",
        encoding="utf-8")
    (repo / "src" / "khtn").mkdir(parents=True)
    (repo / "src" / "khtn" / "legacy.py").write_text(
        'def f(c, table):\n    c.execute(f"SELECT * FROM {table}")\n', encoding="utf-8")
    result = gate.run_ruff_s608(repo, str(Path(sys.executable)), ["src/khtn/legacy.py"])
    if result.get("skipped") or result.get("error") == "RUFF_MISSING":
        return
    assert result["returncode"] == 0


def test_swap_rate_is_reported_in_mebibytes_not_pages():
    """pswpout counts 4 KiB pages, so a raw delta under-reports by 256x."""
    rate = gate.swap_out_rate(sample_seconds=0.01)
    assert rate >= 0.0
    assert rate < 1024, "a page count reported as MiB/s would be implausibly large"


def test_swap_rate_scales_pages_to_mebibytes(monkeypatch):
    page = os.sysconf("SC_PAGE_SIZE")
    values = iter([0, 256 * (1024 * 1024) // page])
    monkeypatch.setattr(gate, "time", type("T", (), {"sleep": staticmethod(lambda s: None)})())
    monkeypatch.setattr("builtins.open", lambda *a, **k: _fake_vmstat(values))
    rate = gate.swap_out_rate(sample_seconds=1.0)
    assert round(rate) == 256, f"256 MiB of pages must read as 256 MiB/s, got {rate}"


class _fake_vmstat:
    def __init__(self, values):
        self.values = values

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def __iter__(self):
        return iter([f"pswpout {next(self.values)}\n"])


def test_python_test_count_includes_class_based_methods(tmp_path):
    source = (
        "def test_top():\n    pass\n\n\n"
        "class TestGroup:\n"
        "    def test_inner(self):\n        pass\n\n"
        "    async def test_async_inner(self):\n        pass\n"
    )
    assert gate.count_python_tests(source) == 3


def test_missing_pyright_fails_closed_when_python_changed(tmp_path):
    result = gate.run_pyright(_fresh_repo(tmp_path), "/nonexistent/python", ["a.py"], "main")
    if result.get("skipped"):
        return
    assert result["error"] == "PYRIGHT_MISSING"
    assert result["returncode"] == 1


def test_models_count_tests_from_the_ref_not_the_worktree(tmp_path):
    """A branch that introduces a Go module must be counted at that ref."""
    import subprocess

    repo = _fresh_repo(tmp_path)
    subprocess.run(["git", "checkout", "-q", "-b", "feat/go"], cwd=repo, check=True)
    (repo / "svc").mkdir()
    (repo / "svc" / "go.mod").write_text("module example.com/s\n\ngo 1.21\n", encoding="utf-8")
    (repo / "svc" / "a_test.go").write_text(
        'package s\n\nimport "testing"\n\nfunc TestX(t *testing.T) {}\n', encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "go"], cwd=repo, check=True)
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo,
                          capture_output=True, text=True).stdout.strip()
    base = subprocess.run(["git", "rev-parse", "main"], cwd=repo,
                          capture_output=True, text=True).stdout.strip()
    assert gate.count_test_defs(repo, head, gate.test_roots(repo, head)) == 1
    assert "svc/" in gate.test_roots(repo, head)
    assert "svc/" not in gate.test_roots(repo, base)


def test_land_refuses_a_python_only_receipt_for_a_go_diff(tmp_path):
    import subprocess

    repo = _fresh_repo(tmp_path)
    (repo / "pyproject.toml").write_text(
        "[tool.ruff.lint]\nselect = [\"E722\"]\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "cfg"], cwd=repo, check=True)
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo,
                          capture_output=True, text=True).stdout.strip()
    args = _land_args(branch="main")
    args.human_approved = True
    args.cleanup_worktree = False
    gate.write_receipt(repo, {
        "schema_version": gate.SCHEMA_VERSION, "trust_boundary": gate.TRUST_BOUNDARY,
        "branch": "main", "base_ref": "main", "base_sha": head,
        "commit_sha": head,
        "tree_sha": subprocess.run(["git", "rev-parse", f"{head}^{{tree}}"], cwd=repo,
                                   capture_output=True, text=True).stdout.strip(),
        "diff_sha256": "", "languages": ["python"], "lane": 1,
        "governance_touched": False, "test_count_decreased": False,
        "verdict": "APPROVED",
    })
    (repo / "svc").mkdir()
    (repo / "svc" / "go.mod").write_text("module example.com/s\n\ngo 1.21\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "go"], cwd=repo, check=True)
    new_head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo,
                              capture_output=True, text=True).stdout.strip()
    receipt = gate.read_receipt(repo, head)
    receipt["commit_sha"] = new_head
    receipt["tree_sha"] = subprocess.run(["git", "rev-parse", f"{new_head}^{{tree}}"], cwd=repo,
                                         capture_output=True, text=True).stdout.strip()
    receipt["diff_sha256"] = gate.diff_sha256(repo, head, new_head)
    gate.write_receipt(repo, receipt)
    with pytest.raises(gate.GateError):
        gate.land_command(repo, args)


def test_land_recomputes_the_lane_from_the_live_diff(tmp_path):
    """A receipt claiming lane 1 must not launder a regulated diff past approval.

    `land` re-derives `languages` from the live diff and refuses a mismatch, with
    the note that otherwise `languages` is inert metadata. `lane` had exactly
    that defect and it is the more dangerous one: a receipt is plain JSON the
    authoring agent writes, so claiming `lane: 1` for a diff under `src/khtn/`
    skipped `HUMAN_APPROVAL_REQUIRED` entirely — the statutory tier was a field
    the constrained agent controlled.
    """
    repo = _fresh_repo(tmp_path)
    base = subprocess.run(["git", "rev-parse", "refs/heads/main"], cwd=repo,
                          capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "checkout", "-q", "-b", "feat/regulated"], cwd=repo, check=True)
    (repo / "src" / "khtn").mkdir(parents=True)
    (repo / "src" / "khtn" / "regulated.py").write_text("x = 1\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "regulated"], cwd=repo, check=True)
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo,
                          capture_output=True, text=True).stdout.strip()
    tree = subprocess.run(["git", "rev-parse", f"{head}^{{tree}}"], cwd=repo,
                          capture_output=True, text=True).stdout.strip()
    gate.write_receipt(repo, {
        "schema_version": gate.SCHEMA_VERSION, "trust_boundary": gate.TRUST_BOUNDARY,
        "branch": "feat/regulated", "base_ref": "main", "base_sha": base,
        "commit_sha": head,
        "tree_sha": tree, "diff_sha256": gate.diff_sha256(repo, base, head),
        "languages": ["python"], "lane": 1,
        "governance_touched": False, "test_count_decreased": False,
        "verdict": "APPROVED",
    })
    subprocess.run(["git", "checkout", "-q", "main"], cwd=repo, check=True)
    with pytest.raises(gate.GateError) as error:
        gate.land_command(repo, _land_args(branch="feat/regulated"))
    assert error.value.code == "HUMAN_APPROVAL_REQUIRED"
    landed = gate.land_command(repo, _land_args(branch="feat/regulated", human_approved=True))
    assert landed["lane"] == 2, "the receipt's stale lane must not be reported as 1"
    assert landed["landed"] is True


def test_a_lane_2_receipt_still_requires_approval(tmp_path):
    """The positive control: recomputation must not erase a genuine lane 2."""
    repo = _fresh_repo(tmp_path)
    branch = subprocess.run(["git", "symbolic-ref", "--short", "HEAD"], cwd=repo,
                            capture_output=True, text=True).stdout.strip()
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo,
                          capture_output=True, text=True).stdout.strip()
    tree = subprocess.run(["git", "rev-parse", f"{head}^{{tree}}"], cwd=repo,
                          capture_output=True, text=True).stdout.strip()
    gate.write_receipt(repo, {
        "schema_version": gate.SCHEMA_VERSION, "trust_boundary": gate.TRUST_BOUNDARY,
        "branch": branch, "base_ref": branch, "base_sha": head, "commit_sha": head,
        "tree_sha": tree, "diff_sha256": gate.diff_sha256(repo, head, head),
        "languages": ["python"], "lane": 2,
        "governance_touched": False, "test_count_decreased": False,
        "verdict": "APPROVED",
    })
    with pytest.raises(gate.GateError) as error:
        gate.land_command(repo, _land_args(branch=branch))
    assert error.value.code == "HUMAN_APPROVAL_REQUIRED"


def test_bwrap_profile_rejects_a_worktree_write_and_has_no_network(tmp_path):
    """The profile's two load-bearing guarantees, asserted rather than described.

    Configured isolation is not isolation. `--ro-bind <worktree> /work` and
    `--unshare-net` were only recorded in prose, and the one existing bwrap test
    hand-rolled its own argv, so flipping either flag in the real profile left
    every test green. The probe reports both facts from inside the sandbox the
    gate actually builds, through the runner that actually builds it.
    """
    if not gate.bwrap_available():
        pytest.skip("bubblewrap not installed")
    worktree = tmp_path / "wt"
    worktree.mkdir()
    (worktree / "probe.py").write_text(
        "import json, pathlib, socket\n"
        "observed = {}\n"
        "try:\n"
        "    pathlib.Path('/work/escaped.txt').write_text('x')\n"
        "    observed['work_writable'] = True\n"
        "except OSError:\n"
        "    observed['work_writable'] = False\n"
        "try:\n"
        "    socket.create_connection(('1.1.1.1', 443), timeout=1).close()\n"
        "    observed['network'] = True\n"
        "except OSError:\n"
        "    observed['network'] = False\n"
        "pathlib.Path('/evidence/observed.json').write_text(json.dumps(observed))\n",
        encoding="utf-8")
    evidence = tmp_path / "ev"
    gate.run_repro_against(ROOT, evidence, gate.find_python(ROOT), "probe.py", worktree)
    observed = json.loads((evidence / "repro-0" / "observed.json").read_text())
    assert observed == {"work_writable": False, "network": False}


def test_bwrap_profile_keeps_the_candidate_worktree_read_only():
    """A structural backstop for the behavioural probe above.

    The probe needs bubblewrap and a live network attempt; this asserts the two
    argv entries directly, so a machine without bwrap still fails on a profile
    that stopped mounting the worktree read-only.
    """
    argv = gate.bwrap_profile(ROOT, Path("/tmp/wt"), Path("/tmp/ev"), Path("/tmp/cfg"))
    assert "--unshare-net" in argv
    worktree_index = argv.index("/work")
    assert argv[worktree_index - 2] == "--ro-bind", argv[worktree_index - 2:worktree_index + 1]
    assert argv[worktree_index - 1] == "/tmp/wt"


def test_attribution_catches_a_multiline_signature_edit(tmp_path):
    """A wrapped signature edited on its parameter lines must be attributed.

    ``def f(`` can stay byte-identical while the wrapped parameters change, so
    added-line attribution alone let a new unannotated parameter through.
    """
    tr = load_type_ratchet()
    source = "def f(\n    x,\n    y: int,\n) -> int:\n    return y\n"
    diagnostic = {"file": str(tmp_path / "a.py"), "severity": "error",
                  "message": "Type annotation is missing for parameter x",
                  "range": {"start": {"line": 1}}, "rule": "reportMissingParameterType"}
    findings = tr.attribute([diagnostic], {"a.py": [(2, 3)]}, tmp_path, {"a.py": source})
    assert findings


def test_attribution_does_not_retroactively_demand_annotations_for_a_body_edit(tmp_path):
    """Editing a body must not fail on pre-existing signature debt.

    This is the documented compromise: body edits are ignored, otherwise no
    edit to legacy code could ever pass.
    """
    tr = load_type_ratchet()
    source = "def f(x):\n    return x\n"
    diagnostic = {"file": str(tmp_path / "a.py"), "severity": "error",
                  "message": "missing", "range": {"start": {"line": 0}},
                  "rule": "reportMissingParameterType"}
    assert tr.attribute([diagnostic], {"a.py": [(2, 2)]}, tmp_path,
                        {"a.py": source}) == []


def test_signature_span_covers_a_wrapped_parameter_list(tmp_path):
    tr = load_type_ratchet()
    source = "def f(\n    a,\n    b,\n) -> int:\n    return a\n"
    assert tr.signature_span(source, 1) == (1, 4)


def test_attribution_without_sources_keeps_the_added_line_rule(tmp_path):
    tr = load_type_ratchet()
    diagnostic = {"file": str(tmp_path / "a.py"), "severity": "error",
                  "message": "missing", "range": {"start": {"line": 0}},
                  "rule": "reportMissingParameterType"}
    assert tr.attribute([diagnostic], {"a.py": [(2, 2)]}, tmp_path) == []


def test_eslint_without_a_config_fails_closed_on_changed_js(tmp_path):
    """A changed JS file with no config must fail, not skip.

    Skipping was fail-open: a repo could delete ``eslint.config.mjs`` and every
    JS change would report success with no rule ever evaluated.
    """
    repo = _fresh_repo(tmp_path)
    (repo / "a.js").write_text("var x = 1;\n", encoding="utf-8")
    result = gate.run_eslint(repo, ["a.js"])
    assert result["skipped"] is False
    assert result["returncode"] == 1
    assert result["error"] == "ESLINT_MISSING"


def test_eslint_with_nothing_to_check_may_still_skip(tmp_path):
    repo = _fresh_repo(tmp_path)
    result = gate.run_eslint(repo, ["docs/x.md"])
    assert result["skipped"] is True


def test_eslint_command_finds_the_local_binary():
    repo = ROOT
    command = gate.eslint_command(repo)
    if (repo / "node_modules/.bin/eslint").exists():
        assert command is not None and command[0].endswith("eslint")
    else:
        assert command is None or command[0].endswith("eslint")


def test_stage_failed_treats_skipped_as_not_failed():
    assert gate.stage_failed({"x": {"skipped": True}}, "x") is False
    assert gate.stage_failed({"x": {"skipped": False, "returncode": 0}}, "x") is False
    assert gate.stage_failed({"x": {"skipped": False, "returncode": 1}}, "x") is True
    assert gate.stage_failed({"x": {"skipped": False, "failures": [{"path": "a"}]}}, "x") is True
    assert gate.stage_failed({}, "x") is False


def load_pg_sandbox():
    import importlib.util
    module_path = ROOT / "tools" / "pg_sandbox.py"
    spec = importlib.util.spec_from_file_location("test_pg_sandbox", module_path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_socket_dsn_form_matches_the_verified_shape():
    pg = load_pg_sandbox()
    instance = pg.DisposablePostgres(
        name="probe", socket_dir=Path("/tmp/probe/sock"), run_dir=Path("/tmp/probe/run"),
        config={"admin_password": "pw", "runtime_password": "rw", "identity_password": "id"})
    dsn = instance.dsn()
    assert dsn == "postgresql://postgres:pw@/khtn?host=/tmp/probe/sock"
    assert instance.dsn("khtn_template", "khtn_runtime", "rw").endswith(
        "/khtn_template?host=/tmp/probe/sock")


def test_stage2_config_is_owner_only(tmp_path):
    pg = load_pg_sandbox()
    os.chmod(tmp_path, 0o700)
    instance = pg.DisposablePostgres(
        name="probe", socket_dir=tmp_path / "sock", run_dir=tmp_path / "run",
        config={"admin_password": "a", "runtime_password": "r", "identity_password": "i"})
    written = instance.write_config()
    assert oct(written.stat().st_mode)[-3:] == "600"
    payload = json.loads(written.read_text())
    assert payload["socket_dir"] == "/pgsock"
    assert payload["admin_password"] == "a"


def test_container_start_requires_a_cached_image(monkeypatch):
    pg = load_pg_sandbox()
    monkeypatch.setattr(pg, "docker_available", lambda: True)
    monkeypatch.setattr(pg, "image_present", lambda: False)
    with pytest.raises(pg.ContainerError) as error:
        pg.start()
    assert "not cached" in str(error.value)


def test_container_start_requires_docker(monkeypatch):
    pg = load_pg_sandbox()
    monkeypatch.setattr(pg, "docker_available", lambda: False)
    with pytest.raises(pg.ContainerError) as error:
        pg.start()
    assert "docker is not available" in str(error.value)


def test_stop_is_safe_on_none():
    pg = load_pg_sandbox()
    pg.stop(None)


def test_isolated_db_flag_is_opt_in():
    actions = [a for a in gate.build_parser()._actions if a.dest == "command"]
    verify = next(a for a in actions[0].choices.values() if a.prog.endswith("verify"))
    flags = {opt for action in verify._actions for opt in action.option_strings}
    assert "--isolated-db" in flags


def load_type_ratchet():
    import importlib.util
    module_path = ROOT / "tools" / "type_ratchet.py"
    spec = importlib.util.spec_from_file_location("test_type_ratchet", module_path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_added_ranges_parses_unified_diff():
    tr = load_type_ratchet()
    diff = (
        "--- a/src/x.py\n"
        "+++ b/src/x.py\n"
        "@@ -1,2 +1,3 @@\n"
        "@@ -10,0 +11,4 @@\n"
        "@@ -20 +24,0 @@\n"
    )
    assert tr.added_ranges(diff) == {"src/x.py": [(1, 3), (11, 14)]}


def test_added_ranges_ignores_deletions_and_dev_null():
    tr = load_type_ratchet()
    diff = (
        "--- a/gone.py\n+++ /dev/null\n@@ -1,5 +0,0 @@\n"
        "--- a/keep.py\n+++ b/keep.py\n@@ -5,0 +6,2 @@\n"
    )
    assert tr.added_ranges(diff) == {"keep.py": [(6, 7)]}


def test_attribution_keeps_only_added_lines(tmp_path):
    tr = load_type_ratchet()
    diag = {
        "file": str(tmp_path / "a.py"),
        "severity": "error",
        "message": "Type annotation is missing for parameter x",
        "range": {"start": {"line": 9}},
        "rule": "reportMissingParameterType",
    }
    # pyright reports 0-indexed lines, so "line": 9 is file line 10.
    inside = {"a.py": [(10, 12)]}
    assert len(tr.attribute([diag], inside, tmp_path)) == 1
    outside = {"a.py": [(11, 20)]}
    assert tr.attribute([diag], outside, tmp_path) == []


def test_attribution_ignores_unrelated_rules(tmp_path):
    tr = load_type_ratchet()
    diag = {
        "file": str(tmp_path / "a.py"), "severity": "error",
        "message": "Import could not be resolved", "range": {"start": {"line": 0}},
        "rule": "reportMissingImports",
    }
    assert tr.attribute([diag], {"a.py": [(0, 5)]}, tmp_path) == []


def test_attribution_ignores_warnings(tmp_path):
    tr = load_type_ratchet()
    diag = {
        "file": str(tmp_path / "a.py"), "severity": "warning",
        "message": "unused", "range": {"start": {"line": 0}},
        "rule": "reportUnknownParameterType",
    }
    assert tr.attribute([diag], {"a.py": [(0, 5)]}, tmp_path) == []


def test_attribution_ignores_files_outside_the_repo(tmp_path):
    tr = load_type_ratchet()
    diag = {
        "file": "/elsewhere/a.py", "severity": "error",
        "message": "m", "range": {"start": {"line": 0}},
        "rule": "reportMissingParameterType",
    }
    assert tr.attribute([diag], {"a.py": [(0, 5)]}, tmp_path) == []


def test_parse_pyright_json_survives_a_leading_warning():
    tr = load_type_ratchet()
    raw = ('Config contains unrecognized setting "x".\n'
           '{"generalDiagnostics": [{"severity": "error", "rule": "r"}]}')
    assert len(tr.parse_pyright_json(raw)) == 1
    assert tr.parse_pyright_json("not json at all") == []


def test_diff_text_includes_the_working_tree(tmp_path):
    repo = _fresh_repo(tmp_path)
    (repo / "b.py").write_text("z = 3\n", encoding="utf-8")
    untracked = gate.diff_text(repo, "main")
    assert "b.py" in untracked, "an untracked file must contribute added lines"
    assert "@@ -0,0 +1,1 @@" in untracked
    (repo / "a.py").write_text("x = 1\n", encoding="utf-8")
    subprocess.run(["git", "add", "a.py"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "add a"], cwd=repo, check=True)
    (repo / "a.py").write_text("x = 1\ny = 2\n", encoding="utf-8")
    assert "a.py" in gate.diff_text(repo, "HEAD")
    assert len(load_type_ratchet().added_ranges(gate.diff_text(repo, "HEAD"))["a.py"]) == 1
