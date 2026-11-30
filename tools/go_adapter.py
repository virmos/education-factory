from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

from language_adapter import AdapterResult

NAME = "go"

MINIMUM_GO = (1, 21)

GO_CONTROL_BASENAMES = frozenset({
    "go.mod",
    "go.sum",
    "go.work",
    "go.work.sum",
    "Makefile",
    "GNUmakefile",
    "golangci.yml",
    "golangci.yaml",
    "staticcheck.conf",
    "tools.go",
})

GO_EXTENSIONS = (".go",)

GO_TEST_FUNCTION = re.compile(r"^func\s+(Test|Fuzz)(\w*)\s*\(", re.MULTILINE)
GO_SKIP_SITE = re.compile(r"\.\s*Skip(?:Now|f)?\s*\(|testing\.Short\s*\(\s*\)")

IGNORED_DIRECTORIES = frozenset({
    "vendor",
    "node_modules",
    ".git",
    ".agent-factory",
    ".local",
    "materials",
    "kindergarten-reporting",
})


def is_go_test_name(suffix: str) -> bool:
    """Mirror the rule the toolchain enforces, measured on go1.27.4.

    ``go vet`` rejects a name whose first character after ``Test`` is a
    lowercase letter (``Testlower`` is a build error), while ``Test`` alone and
    ``Test_x`` are both listed as tests. ``TestMain`` is the harness hook rather
    than a case. Counting with a rule that differs from the toolchain's lets the
    static floor disagree with the run that actually executed.
    """
    if suffix == "Main":
        return False
    if suffix and suffix[0].islower():
        return False
    return True


def count_tests_in(source: str) -> int:
    return sum(1 for prefix, suffix in GO_TEST_FUNCTION.findall(source)
               if is_go_test_name(suffix))


def skip_sites_in(source: str) -> int:
    return len(GO_SKIP_SITE.findall(source))


def module_root_of(repo: Path, relative: str) -> str | None:
    current = (Path(repo) / relative).parent
    while True:
        if (current / "go.mod").exists():
            return current.relative_to(repo).as_posix() or "."
        if current == Path(repo) or current.parent == current:
            return None
        current = current.parent


def module_roots(repo: Path, paths: list[str]) -> list[str]:
    roots = set()
    for relative in paths:
        found = module_root_of(repo, relative)
        if found is not None:
            roots.add(found)
    return sorted(roots)


def discovers_go(paths: list[str]) -> bool:
    return any(path.endswith(".go") for path in paths) or any(
        Path(path).name in GO_CONTROL_BASENAMES for path in paths)


class Toolchain:
    def __init__(self, go: str, version: tuple[int, int], text: str) -> None:
        self.go = go
        self.version = version
        self.text = text

    @property
    def bin_dir(self) -> str:
        return str(Path(self.go).parent)

    def report(self) -> dict[str, Any]:
        return {"path": self.go, "version": self.text, "minimum": ".".join(map(str, MINIMUM_GO))}


def find_go(repo: Path) -> str | None:
    found = shutil.which("go")
    if found:
        return found
    candidates = [
        Path(os.environ.get("HOME", "/nonexistent")) / "toolchains" / "go" / "bin" / "go",
        Path("/usr/local/go/bin/go"),
        Path(repo) / ".go" / "bin" / "go",
    ]
    for candidate in candidates:
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)
    return None


def parse_version(text: str) -> tuple[int, int] | None:
    match = re.search(r"go(\d+)\.(\d+)", text)
    if not match:
        return None
    return int(match.group(1)), int(match.group(2))


def discover(repo: Path) -> Toolchain | None:
    go = find_go(repo)
    if go is None:
        return None
    completed = subprocess.run([go, "version"], capture_output=True, text=True, timeout=60)
    text = completed.stdout.strip()
    version = parse_version(text)
    if completed.returncode != 0 or version is None:
        return None
    return Toolchain(go, version, text)


def environment(toolchain: Toolchain, cache_dir: Path, hermetic: bool) -> dict[str, str]:
    """A Go environment that cannot silently fetch a different toolchain.

    ``GOTOOLCHAIN=local`` is the single most important setting: with the default
    ``auto``, a ``go.mod`` naming a newer release makes the go command download a
    toolchain mid-verification, which both breaks under ``--unshare-net`` and
    means the attested build did not use the pinned compiler. ``GOPROXY=off`` is
    set only for verification, so the attested run cannot consult the network;
    the host ``check`` keeps the developer's proxy because adding a dependency
    legitimately needs a fetch on a workstation.
    """
    env = dict(os.environ)
    env["PATH"] = f"{toolchain.bin_dir}:{env.get('PATH', '/usr/bin:/bin')}"
    env["GOCACHE"] = str(cache_dir)
    env["GOTOOLCHAIN"] = "local"
    env["GOFLAGS"] = ""
    if hermetic:
        env["GOPROXY"] = "off"
    return env


def cache_dir(state_dir: Path) -> Path:
    path = Path(state_dir) / "gocache"
    path.mkdir(parents=True, exist_ok=True)
    return path


def run(cmd: list[str], cwd: Path, env: dict[str, str], timeout: int = 1800
        ) -> tuple[subprocess.CompletedProcess[str], float]:
    started = time.perf_counter()
    completed = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout)
    return completed, round(time.perf_counter() - started, 1)


def parse_test_json(raw: str) -> dict[str, Any]:
    """Turn ``go test -json`` events into per-test outcomes.

    Four shapes matter for integrity:

    * A build failure emits ``Action=fail`` with ``FailedBuild`` set and no
      per-test events at all.
    * A ``TestMain`` that exits before running anything emits a package-level
      ``pass`` and *zero* per-test events.
    * A subtest is reported with a ``/`` in its name (``TestA/case1``). Counting
      those as top-level tests would let one table-driven test inflate the
      observed count and mask a top-level test that never ran, so subtests are
      tallied separately and excluded from the top-level comparison.
    * Output must be parsed in full. The caller stores a truncated tail for
      humans, but truncating before parsing drops early JSON lines on any suite
      larger than the tail, producing false ``GO_TEST_COUNT_MISMATCH`` failures.
    """
    tests: dict[str, str] = {}
    subtests: dict[str, str] = {}
    packages: dict[str, str] = {}
    build_failures: list[str] = []
    for line in raw.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get("FailedBuild"):
            build_failures.append(str(event.get("ImportPath") or event.get("Package") or ""))
            continue
        action = event.get("Action")
        if action not in ("pass", "fail", "skip"):
            continue
        name = event.get("Test")
        package = str(event.get("Package") or "")
        if name:
            bucket = subtests if "/" in name else tests
            bucket[f"{package}.{name}"] = action
        else:
            packages[package] = action
    counts = {"pass": 0, "fail": 0, "skip": 0}
    for action in tests.values():
        counts[action] += 1
    sub_counts = {"pass": 0, "fail": 0, "skip": 0}
    for action in subtests.values():
        sub_counts[action] += 1
    return {
        "tests": len(tests),
        "passed": counts["pass"],
        "failed": counts["fail"],
        "skipped": counts["skip"],
        "subtests": len(subtests),
        "subtests_skipped": sub_counts["skip"],
        "packages": packages,
        "failed_packages": sorted(p for p, a in packages.items() if a == "fail"),
        "build_failures": sorted(set(build_failures)),
        "failed_tests": sorted(t for t, a in tests.items() if a == "fail"),
        "failed_subtests": sorted(t for t, a in subtests.items() if a == "fail"),
    }


def integrity(parsed: dict[str, Any], static_tests: int) -> list[str]:
    """Reasons a Go test run cannot be trusted, in fail-closed order.

    ``static_tests > parsed["tests"]`` is the check that catches a ``TestMain``
    which exits before ``m.Run()``: the toolchain reports success, the JSON shows
    no test events, and only the source count reveals tests that never ran.
    """
    reasons = []
    if parsed["build_failures"]:
        reasons.append("GO_BUILD_FAILED")
    if parsed["failed"] or parsed.get("failed_subtests"):
        reasons.append("GO_TEST_FAILED")
    if parsed["failed_packages"]:
        reasons.append("GO_PACKAGE_FAILED")
    if parsed["tests"] == 0:
        reasons.append("GO_NO_TESTS_RAN")
    if static_tests > parsed["tests"]:
        reasons.append("GO_TEST_COUNT_MISMATCH")
    return reasons


def format_stage(repo: Path, toolchain: Toolchain, env: dict[str, str], paths: list[str]
                 ) -> dict[str, Any]:
    targets = [p for p in paths if p.endswith(".go") and (Path(repo) / p).exists()]
    if not targets:
        return {"skipped": True, "reason": "no changed Go files"}
    gofmt = str(Path(toolchain.go).parent / "gofmt")
    if not Path(gofmt).exists():
        gofmt = "gofmt"
    completed, elapsed = run([gofmt, "-l", *targets], repo, env, timeout=120)
    findings = [line.strip() for line in completed.stdout.splitlines() if line.strip()]
    return {"skipped": False, "returncode": 1 if findings else 0,
            "findings": findings, "seconds": elapsed, "checked": targets}


def module_stage(root: str, subcommand: list[str], repo: Path, env: dict[str, str],
                 timeout: int = 1800) -> dict[str, Any]:
    """Run one go command in a module, returning full and truncated output.

    ``full`` is what the JSON parser reads; ``output`` is the human-facing tail.
    Truncating before parsing dropped early event lines on any suite larger than
    the tail, which surfaced as a false ``GO_TEST_COUNT_MISMATCH`` rather than as
    the parser bug it was.
    """
    directory = Path(repo) / root
    completed, elapsed = run(subcommand, directory, env, timeout=timeout)
    combined = completed.stdout + completed.stderr
    return {"returncode": completed.returncode, "seconds": elapsed,
            "full": combined, "output": combined[-4000:]}


def check(repo: Path, paths: list[str], state_dir: Path, hermetic: bool = False,
          race: bool = False) -> dict[str, Any]:
    """Run the Go toolchain stages over the modules this change touches.

    A missing toolchain on a Go diff is a failure, never a skip: a skipped stage
    would let an unaware host report success for Go code it never compiled.
    """
    started = time.perf_counter()
    if not discovers_go(paths):
        return {"skipped": True, "reason": "no Go changes"}
    toolchain = discover(repo)
    if toolchain is None:
        return {"skipped": False, "returncode": 1, "error": "GO_TOOLCHAIN_MISSING",
                "findings": ["go: toolchain not found on PATH, $HOME/toolchains/go, "
                             "/usr/local/go, or .go/bin"],
                "seconds": round(time.perf_counter() - started, 1)}
    if toolchain.version < MINIMUM_GO:
        return {"skipped": False, "returncode": 1, "error": "GO_TOOLCHAIN_OLD",
                "findings": [f"go: {toolchain.text} is older than the required "
                             f"{'.'.join(map(str, MINIMUM_GO))}"],
                "seconds": round(time.perf_counter() - started, 1)}
    roots = module_roots(repo, paths)
    if not roots:
        return {"skipped": False, "returncode": 1, "error": "GO_MODULE_MISSING",
                "findings": ["go: changed .go files are not inside a directory with go.mod"],
                "seconds": round(time.perf_counter() - started, 1)}
    env = environment(toolchain, cache_dir(state_dir), hermetic)
    stages: dict[str, Any] = {"format": format_stage(repo, toolchain, env, paths)}
    vet_blocks, build_blocks, test_blocks = [], [], []
    integrity_reasons: list[str] = []
    for root in roots:
        vet_blocks.append({"root": root, **module_stage(root, [toolchain.go, "vet", "./..."],
                                                        repo, env, timeout=900)})
        vet_blocks[-1].pop("full", None)
        build_blocks.append({"root": root, **module_stage(root, [toolchain.go, "build", "./..."],
                                                          repo, env, timeout=900)})
        build_blocks[-1].pop("full", None)
        command = [toolchain.go, "test", "-count=1", "-json", "./..."]
        test_blocks.append({"root": root, **module_stage(root, command, repo, env)})
        parsed = parse_test_json(test_blocks[-1].pop("full"))
        test_blocks[-1]["parsed"] = parsed
        static_tests = count_tests(repo / root)
        test_blocks[-1]["static_tests"] = static_tests
        integrity_reasons.extend(f"{root}:{reason}" for reason in integrity(parsed, static_tests))
        if race:
            race_command = [toolchain.go, "test", "-race", "-count=1", "./..."]
            test_blocks[-1]["race"] = module_stage(root, race_command, repo, env)
    stages["vet"] = {"modules": vet_blocks,
                     "returncode": 0 if all(b["returncode"] == 0 for b in vet_blocks) else 1}
    stages["build"] = {"modules": build_blocks,
                       "returncode": 0 if all(b["returncode"] == 0 for b in build_blocks) else 1}
    stages["test"] = {"modules": test_blocks,
                      "returncode": 0 if all(b["returncode"] == 0 for b in test_blocks) else 1}
    findings = list(stages["format"].get("findings") or [])
    for name in ("vet", "build", "test"):
        if stages[name]["returncode"] != 0:
            findings.append(f"{name}: failed")
    for reason in integrity_reasons:
        findings.append(f"integrity: {reason}")
    failed = (bool(findings) or stages["format"]["returncode"] != 0
              or any(stages[n]["returncode"] != 0 for n in ("vet", "build", "test")))
    return {"skipped": False, "returncode": 1 if failed else 0, "findings": findings[:40],
            "stages": stages, "modules": roots, "toolchain": toolchain.report(),
            "integrity_reasons": sorted(set(integrity_reasons)),
            "seconds": round(time.perf_counter() - started, 1)}


def count_tests(root: Path) -> int:
    total = 0
    for path in root.rglob("*_test.go"):
        if any(part in IGNORED_DIRECTORIES for part in path.parts):
            continue
        try:
            total += count_tests_in(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError):
            continue
    return total


class GoAdapter:
    """The ``go`` implementation of :class:`language_adapter.LanguageAdapter`."""

    name = NAME

    def detects(self, paths: list[str]) -> bool:
        return discovers_go(paths)

    def verify(self, repo: Path, paths: list[str], state_dir: Path,
               hermetic: bool = False) -> AdapterResult:
        report = check(repo, paths, state_dir, hermetic=hermetic)
        return AdapterResult(
            skipped=bool(report.get("skipped")),
            returncode=int(report.get("returncode") or 0),
            findings=list(report.get("findings") or []),
            error=report.get("error"),
            seconds=float(report.get("seconds") or 0.0),
            detail={"modules": report.get("modules"),
                    "toolchain": report.get("toolchain"),
                    "integrity_reasons": report.get("integrity_reasons"),
                    "stages": report.get("stages")},
        )

    def count_tests(self, source: str) -> int:
        return count_tests_in(source)

    def count_skips(self, source: str) -> int:
        return skip_sites_in(source)

    def scanner_roots(self, repo: Path, ref: str) -> tuple[str, ...]:
        listing = subprocess.run(["git", "ls-tree", "-r", "--name-only", ref, "--"],
                                 cwd=repo, capture_output=True, text=True)
        roots = []
        for relative in (listing.stdout or "").splitlines():
            if Path(relative).name != "go.mod":
                continue
            if any(part in IGNORED_DIRECTORIES for part in Path(relative).parts):
                continue
            parent = Path(relative).parent.as_posix()
            roots.append("." if parent == "." else f"{parent}/")
        return tuple(dict.fromkeys(roots))

    def control_files(self) -> frozenset[str]:
        return GO_CONTROL_BASENAMES
