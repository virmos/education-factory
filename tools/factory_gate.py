#!/usr/bin/env python3
"""Lean local agent factory: three commands, no custom linter framework.

``check``  fast host checks (native linters, node, invariant pytest, lane report)
``verify`` isolated verification in a detached worktree under ``python -I -S``
``land``   serial ``K=1`` fast-forward merge guarded by a SHA-bound receipt

Threat model is ``local_single_uid``: this blocks accidental slips and agent
shortcuts on one workstation. A hostile same-UID attacker is out of scope and
is answered by remote CI and branch protection.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

_PACKAGE_DIR = Path(__file__).resolve().parent
if str(_PACKAGE_DIR) not in sys.path:
    sys.path.append(str(_PACKAGE_DIR))

import adapters
import go_adapter

SCHEMA_VERSION = 3
TRUST_BOUNDARY = "local_single_uid"
STATE_DIRNAME = ".agent-factory"
RECEIPT_DIRNAME = "receipts"

LANE1_EXCLUDED_PREFIXES = (
    "web/algorithm-lab.",
    "web/partition-model.js",
    "web/lesson-plans.",
    "web/pre_card_logic.js",
)

LANE1_EXCLUDED_SUFFIXES = ("web/algorithm-lab.js", "web/algorithm-lab.css",
                           "web/algorithm-lab.html", "web/lesson-plans.js",
                           "web/lesson-plans.css", "web/lesson-plans.html")

LANE1_EXACT = (
    "app.js",
    "index.html",
    "styles.css",
    "scripts/migrate.py",
)

LANE1_PREFIXES = (
    "src/khtn/",
    "ml/",
    "ai/",
    "web/",
)

GOV_EXACT = frozenset({
    "AGENTS.md",
    "pyproject.toml",
    "uv.lock",
    ".specify/memory/constitution.md",
    ".specify/scripts/bash/factory-gate.sh",
    ".specify/factory/agent-browser.json",
    "scripts/migrate.py",
    "scripts/dev_database.py",
    "scripts/seed_mvc.py",
    "src/khtn/application/llm_boundary.py",
    "src/khtn/persistence/db.py",
    "tests/integration/_data_harness.py",
    "tests/architecture/test_invariants.py",
    "tests/architecture/test_ledger.py",
    "tests/integration/test_schema_governance.py",
    "tests/unit/test_factory_gate.py",
    "tools/pg_sandbox.py",
    "tools/type_ratchet.py",
    "tests/e2e/test_browser_journeys.py",
    "web/dom_safe.mjs",
    "eslint.config.mjs",
    "package.json",
    "tools/go_adapter.py",
    "tools/factory_gate.py",
})

GOV_PREFIX_DIRS = (
    "tools/",
    "tests/formal/",
    "tests/e2e/",
    ".specify/factory/verify-khtn/",
    ".specify/factory/verify-formal/",
    ".agents/skills/",
    ".github/",
)

GOV_BASENAMES = frozenset({
    "agent-browser.json",
    "conftest.py",
    "pyproject.toml",
    "ruff.toml",
    ".ruff.toml",
    "pyrightconfig.json",
    "pytest.ini",
    ".pytest.ini",
    "tox.ini",
    "setup.cfg",
    "package.json",
    "package-lock.json",
    "eslint.config.mjs",
    "eslint.config.js",
    "eslint.config.cjs",
    ".eslintrc",
    ".eslintrc.json",
    ".eslintrc.cjs",
    ".eslintrc.yml",
    ".eslintrc.yaml",
    ".eslintignore",
    "sitecustomize.py",
    "usercustomize.py",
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

GOV_SUFFIXES = (".pth",)

NATIVE_RUFF_SELECT = "E722,S110,PGH004,T100,F821,S608"
T201_SCOPED_DIRS = ("src/khtn/", "tools/")
T201_IGNORED_FILES = frozenset({
    "src/khtn/worker.py",
    "src/khtn/library/worker.py",
    "src/khtn/library/extraction.py",
    "tools/factory_gate.py",
})

DOCS_ONLY_SUFFIXES = (".md", ".rst", ".txt")


class GateError(RuntimeError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def run(cmd: list[str], cwd: Path | str | None = None, env: dict[str, str] | None = None,
        check: bool = False, timeout: int = 600
        ) -> tuple[subprocess.CompletedProcess[str], float]:
    started = time.perf_counter()
    completed = subprocess.run(
        cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout,
    )
    elapsed = round(time.perf_counter() - started, 1)
    if check and completed.returncode != 0:
        raise GateError("COMMAND_FAILED",
                        f"{' '.join(map(str, cmd))} exited {completed.returncode}: "
                        f"{completed.stdout[-2000:]}{completed.stderr[-2000:]}")
    return completed, elapsed


def resolve_ref(repo: Path, name: str) -> str:
    """Resolve a branch name to exactly one commit, refusing ambiguity.

    Git accepts a bare name that matches both a branch and a tag, prints a
    warning, and picks one. Verification and landing must not disagree about
    which object was attested, so the ambiguity is an error here.
    """
    candidates = git(repo, "for-each-ref", "--format=%(refname)", f"refs/*/{name}",
                     check=False).splitlines()
    branches = [c for c in candidates if c.startswith("refs/heads/")]
    tags = [c for c in candidates if c.startswith("refs/tags/")]
    if tags and not branches:
        raise GateError("REF_NOT_A_BRANCH", f"{name} is a tag, not a branch")
    if len(branches) > 1:
        raise GateError("AMBIGUOUS_REF", f"{name} matches several branches: {branches}")
    if not branches:
        raise GateError("REF_NOT_FOUND", f"no branch named {name}")
    return git(repo, "rev-parse", f"refs/heads/{name}^{{commit}}")


def resolve_commit(repo: Path, rev: str) -> str:
    """Resolve any rev (branch, tag, SHA, ``HEAD~1``) to one commit.

    Only the *branch under verification* must be a real branch, because the
    receipt is re-checked against it later. A base ref may legitimately be a tag
    or an ancestor expression, so it just has to resolve to exactly one commit.
    """
    resolved = git(repo, "rev-parse", "--verify", f"{rev}^{{commit}}", check=False)
    if not resolved:
        raise GateError("REF_NOT_FOUND", f"cannot resolve {rev} to a commit")
    return resolved


def git(repo: Path, *args: str, check: bool = True) -> str:
    completed, _ = run(["git", *args], cwd=repo, check=check)
    return completed.stdout.strip()


def repo_root_of(path: Path) -> Path:
    return Path(git(path, "rev-parse", "--show-toplevel"))


def changed_paths(repo: Path, base: str) -> list[str]:
    tracked = git(repo, "diff", "--name-only", f"{base}...HEAD", check=False)
    dirty = git(repo, "diff", "--name-only", "HEAD", check=False)
    untracked = git(repo, "ls-files", "--others", "--exclude-standard", check=False)
    merged = []
    for block in (tracked, dirty, untracked):
        for line in block.splitlines():
            line = line.strip()
            if line and line not in merged:
                merged.append(line)
    return merged


def is_regulated(path: str) -> bool:
    """True when a path is governed by LANE-001 and therefore needs Lane 2.

    The predicate answers "is this a *regulated* path", which escalates to
    Lane 2. The older name ``is_lane1`` read as the opposite and invited an
    inverted ``lane = 1 if is_lane1 else 2``. ``is_lane1`` is kept as an alias
    so existing callers and tests keep working, but new code should use this.
    """
    if path in LANE1_EXACT:
        return True
    if path in LANE1_EXCLUDED_SUFFIXES:
        return False
    if path.endswith(".test.mjs"):
        return False
    if any(path.startswith(prefix) for prefix in LANE1_EXCLUDED_PREFIXES):
        return False
    return any(path.startswith(prefix) for prefix in LANE1_PREFIXES)


is_lane1 = is_regulated


def is_governance(path: str) -> bool:
    if path in GOV_EXACT:
        return True
    if any(path.startswith(prefix) for prefix in GOV_PREFIX_DIRS):
        return True
    name = Path(path).name
    if name in GOV_BASENAMES:
        return True
    return any(path.endswith(suffix) for suffix in GOV_SUFFIXES)


def classify(paths: list[str]) -> dict[str, object]:
    regulated = [p for p in paths if is_regulated(p)]
    governance = [p for p in paths if is_governance(p)]
    lane = 2 if regulated else 1
    return {"lane": lane, "lane1_paths": regulated, "regulated_paths": regulated,
            "governance_paths": governance, "governance_touched": bool(governance)}


def docs_only(paths: list[str]) -> bool:
    return bool(paths) and all(
        Path(p).suffix.lower() in DOCS_ONLY_SUFFIXES or p.startswith("docs/")
        for p in paths
    )


def state_dir(repo: Path) -> Path:
    path = Path(repo) / STATE_DIRNAME
    path.mkdir(parents=True, exist_ok=True)
    return path


def receipt_path(repo: Path, commit_sha: str) -> Path:
    directory = state_dir(repo) / RECEIPT_DIRNAME
    directory.mkdir(parents=True, exist_ok=True)
    return directory / f"{commit_sha}.json"


def write_receipt(repo: Path, payload: dict[str, object]) -> Path:
    commit_sha = str(payload["commit_sha"])
    target = receipt_path(repo, commit_sha)
    temporary = target.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.chmod(temporary, 0o600)
    temporary.replace(target)
    return target


def read_receipt(repo: Path, commit_sha: str) -> dict[str, object] | None:
    target = receipt_path(repo, commit_sha)
    if not target.exists():
        return None
    return json.loads(target.read_text(encoding="utf-8"))


def diff_sha256(repo: Path, base: str, head: str) -> str:
    patch = git(repo, "diff", f"{base}...{head}", check=False)
    return hashlib.sha256(patch.encode()).hexdigest()


TEST_DEF = re.compile(r"^\s*(?:async\s+)?def\s+test_\w*\s*\(", re.MULTILINE)


def count_python_tests(source: str) -> int:
    """Count pytest test functions, including class-based ones.

    A prefix check on ``line.startswith("def test_")`` silently ignored every
    ``class TestX:`` method because those lines are indented. An agent could
    therefore move tests into classes and delete them with the floor never
    moving. Matching on ``^\\s*(async )?def test_`` is indentation-agnostic.
    """
    return len(TEST_DEF.findall(source))


def count_test_defs(repo: Path, ref: str, roots: tuple[str, ...] = ("tests/",)) -> int:
    """Count test functions a ref declares, per language.

    The floor must not be Python-only: a Go diff that deletes every test would
    otherwise leave the count unchanged, and ``land`` would never see the drop.
    """
    total = 0
    for root in roots:
        listing = git(repo, "ls-tree", "-r", "--name-only", ref, "--", root, check=False)
        for relative in listing.splitlines():
            if relative.endswith(".py"):
                total += count_python_tests(git(repo, "show", f"{ref}:{relative}", check=False))
            elif relative.endswith("_test.go"):
                blob = git(repo, "show", f"{ref}:{relative}", check=False)
                total += go_adapter.GoAdapter().count_tests(blob)
    return total


def test_roots(repo: Path, ref: str = "HEAD") -> tuple[str, ...]:
    """Every tree whose test functions the count floor covers, read at ``ref``.

    Scanning the host working tree missed a branch that *introduces* a Go
    module: the module did not exist on disk at ``main``, so ``verify`` counted
    zero Go tests on the branch and the floor could never move. Reading the ref
    makes the count describe the commit being attested.
    """
    return adapters.scanner_roots(repo, ref)


def host_memory() -> tuple[int, int]:
    values = {}
    with open("/proc/meminfo", encoding="utf-8") as handle:
        for line in handle:
            key, _, rest = line.partition(":")
            values[key.strip()] = int(rest.split()[0])
    return values.get("MemAvailable", 0) // 1024, values.get("SwapFree", 0) // 1024


def swap_out_rate(sample_seconds: float = 2.0) -> float:
    """Host swap-out throughput in MiB/s.

    ``/proc/vmstat`` reports ``pswpout`` as a count of 4 KiB pages, not bytes
    and not mebibytes. Comparing the raw delta against the ``16`` MiB/s
    throttle compared pages to MiB, making the threshold 256x too sensitive
    (it would fire at ~64 KiB/s). The page size is read from the kernel rather
    than assumed to stay correct on a 64 KiB-page host.
    """
    page_size = os.sysconf("SC_PAGE_SIZE")

    def read_pswpout() -> int:
        with open("/proc/vmstat", encoding="utf-8") as handle:
            for line in handle:
                if line.startswith("pswpout "):
                    return int(line.split()[1])
        return 0

    first = read_pswpout()
    time.sleep(sample_seconds)
    second = read_pswpout()
    pages = second - first
    return (pages * page_size) / sample_seconds / (1024 * 1024)


def guard_memory(min_available_mib: int = 3072, throttle_below_mib: int = 5120,
                 throttle_swap_mib: int = 16) -> dict[str, object]:
    """Admit a run only when the host can absorb it.

    Linux leaves cold pages in swap, so a static ``SwapFree`` floor would
    permanently throttle an idle workstation. Admission uses live
    ``MemAvailable`` plus the measured swap-out rate, and a throttled (not
    fatal) condition is reported so the caller can decide.
    """
    available, swap_free = host_memory()
    if available < min_available_mib:
        raise GateError("MEMORY_ADMISSION", f"MemAvailable {available} MiB below {min_available_mib} MiB floor")
    rate = swap_out_rate() if available < throttle_below_mib else 0.0
    throttled = available < throttle_below_mib or rate > throttle_swap_mib
    return {"mem_available_mib": available, "swap_free_mib": swap_free,
            "swap_out_mib_per_s": round(rate, 3), "throttled": throttled}


def ruff_command(repo: Path, python: str) -> list[str]:
    candidate = Path(python).parent / "ruff"
    if candidate.exists():
        return [str(candidate)]
    found = shutil.which("ruff")
    if found:
        return [found]
    raise GateError("RUFF_MISSING", "ruff is not installed in the active environment")


def run_ruff(repo: Path, python: str, paths: list[str], select: str) -> dict[str, object]:
    paths = [p for p in paths if owned_path(repo, p)]
    if not paths:
        return {"skipped": True, "findings": []}
    completed, elapsed = run(
        [*ruff_command(repo, python), "check", "--no-cache", "--output-format=concise",
         "--select", select, *paths],
        cwd=repo, check=False,
    )
    findings = [line for line in completed.stdout.splitlines() if line.strip()]
    return {"skipped": False, "returncode": completed.returncode,
            "findings": findings, "seconds": elapsed}


def run_ruff_t201(repo: Path, python: str, paths: list[str]) -> dict[str, object]:
    scoped = [p for p in paths
              if p.endswith(".py")
              and any(p.startswith(prefix) for prefix in T201_SCOPED_DIRS)
              and p not in T201_IGNORED_FILES]
    return run_ruff(repo, python, scoped, "T201")


def run_ruff_s608(repo: Path, python: str, paths: list[str]) -> dict[str, object]:
    """S608 on changed files, baselined by the trusted pyproject per-file-ignores.

    The previous implementation ran ruff per file, collected every file that
    produced a finding into a ``legacy`` set, and then *excluded* that set from
    the enforced run. That made the gate a no-op for exactly the files it was
    meant to catch: a new SQL-injection site made its own file exempt on the
    same invocation.

    The baseline already exists as data (``[tool.ruff.lint.per-file-ignores]``
    in the trusted ``pyproject.toml``), and ruff applies it automatically, so
    the honest implementation is a plain run with no exemption loop. A file
    listed there keeps its allowance; any other changed file must be clean.
    """
    candidates = [p for p in paths
                  if p.endswith(".py")
                  and (p.startswith("src/khtn/") or p.startswith("scripts/"))]
    if not candidates:
        return {"skipped": True, "findings": []}
    return run_ruff(repo, python, candidates, "S608")


def run_pytest(repo: Path, python: str, targets: list[str],
               extra: tuple[str, ...] = (),
               environment: dict[str, str] | None = None) -> dict[str, object]:
    if not targets:
        return {"skipped": True, "reason": "no pytest targets"}
    completed, elapsed = run([python, "-m", "pytest", "-q", *extra, *targets],
                             cwd=repo, env=environment, check=False, timeout=1800)
    return {"skipped": False, "returncode": completed.returncode,
            "output": (completed.stdout + completed.stderr)[-4000:], "seconds": elapsed}


def missing_tool_stage(tool: str, reason: str) -> dict[str, object]:
    """A stage that cannot run because its tool is absent must fail closed.

    ``skipped: True`` meant a missing pyright, eslint, or node reported success.
    Ruff and Go already fail closed (``RUFF_MISSING``, ``GO_TOOLCHAIN_MISSING``),
    so returning a failing stage here makes the policy uniform: absence of a
    verifier can never read as a pass.
    """
    return {"skipped": False, "returncode": 1, "error": f"{tool.upper()}_MISSING",
            "findings": [f"{tool}: {reason}"]}


BWRAP = "bwrap"


BWRAP_PROBE = (
    "bwrap", "--unshare-all", "--die-with-parent",
    "--ro-bind", "/usr", "/usr",
    "--ro-bind", "/lib", "/lib",
    "--ro-bind", "/lib64", "/lib64",
    "--proc", "/proc",
    "--dev", "/dev",
    "--tmpfs", "/tmp",
    "/usr/bin/true",
)

BWRAP_PROBE_CACHE: dict[str, bool] = {}


def bwrap_available() -> bool:
    """Whether a namespaced sandbox can actually start on this host.

    ``shutil.which`` only proves the binary exists. Inside an unprivileged
    container (a GitHub Actions runner, for one) ``bwrap --unshare-all`` aborts
    with "Failed RTM_NEWADDR: Operation not permitted", so a presence check
    reports a sandbox that cannot exist. The probe is the honest question, and
    it binds the same roots the real profile does because an unbound path makes
    the exec fail for a reason unrelated to namespaces.
    """
    if "value" in BWRAP_PROBE_CACHE:
        return BWRAP_PROBE_CACHE["value"]
    binary = shutil.which(BWRAP)
    available = False
    if binary is not None:
        completed, _ = run([binary, *BWRAP_PROBE[1:]], check=False, timeout=30)
        available = completed.returncode == 0
    BWRAP_PROBE_CACHE["value"] = available
    return available


def venv_root(repo: Path, python: str) -> Path:
    """The toolchain root to mount at ``/opt/venv``.

    A repository may not carry its own ``.venv`` (a scratch repo, a CI checkout,
    or a repo that relies on a shared interpreter). Mounting a non-existent path
    makes bwrap abort with "Can't find source path" before any test runs, so the
    root is derived from whichever interpreter was actually selected.
    """
    local = Path(repo) / ".venv"
    if local.exists():
        return local
    interpreter = Path(python).resolve()
    return interpreter.parent.parent


def sandbox_interpreter(venv: Path, python: str) -> str:
    """Path of the interpreter *inside* the sandbox.

    ``venv_root`` may resolve to a real virtualenv (``<repo>/.venv``) or to a
    system prefix when no venv exists. Hardcoding ``/opt/venv/bin/python``
    assumed the first and failed with ``execvp: No such file or directory`` on
    the second, so the relative path is computed from the interpreter actually
    selected and mounted.
    """
    interpreter = Path(python).resolve()
    try:
        relative = interpreter.relative_to(venv.resolve())
    except ValueError:
        relative = Path("bin") / interpreter.name
    return f"/opt/venv/{relative.as_posix()}"


def bwrap_profile(repo: Path, worktree: Path, evidence: Path, config_dir: Path,
                  venv: Path | None = None,
                  extra_ro_binds: tuple[tuple[str, str], ...] = (),
                  extra_rw_binds: tuple[tuple[str, str], ...] = ()) -> list[str]:
    """Verification sandbox: no network, no host home, read-only candidate tree.

    Two live-verified details shape this list. ``bubblewrap 0.4.0`` rejects
    ``--clearenv`` (added in 0.5.0), so the environment is built in Python and
    passed via ``env=`` instead. And ``/lib64`` plus the four ``/etc`` files are
    required for the interpreter and for cgo, so a missing bind aborts before any
    test runs rather than silently degrading isolation.

    ``/work`` is mounted read-only and the candidate tree is a *detached
    checkout*, so a test that writes into its own source tree fails inside the
    sandbox. Evidence is the only writable mount.
    """
    argv = [
        BWRAP,
        "--unshare-net", "--unshare-pid", "--unshare-ipc", "--unshare-uts",
        "--new-session", "--die-with-parent", "--cap-drop", "ALL",
        "--ro-bind", "/usr", "/usr",
        "--ro-bind", "/lib", "/lib",
        "--ro-bind", "/lib64", "/lib64",
        "--symlink", "usr/bin", "/bin",
        "--symlink", "usr/sbin", "/sbin",
        "--ro-bind", "/etc/ssl", "/etc/ssl",
        "--ro-bind", "/etc/ld.so.cache", "/etc/ld.so.cache",
        "--ro-bind", "/etc/nsswitch.conf", "/etc/nsswitch.conf",
        "--ro-bind", "/etc/hosts", "/etc/hosts",
        "--proc", "/proc",
        "--dev", "/dev",
        "--tmpfs", "/tmp",
        "--tmpfs", "/home/sandbox",
        "--ro-bind", str(venv or venv_root(repo, sys.executable)), "/opt/venv",
        "--ro-bind", str(Path(repo) / "tools" / "sandbox_exec.py"),
        "/opt/factory-bin/sandbox_exec.py",
        "--ro-bind", str(config_dir), "/etc/factory-cfg",
        "--ro-bind", str(worktree), "/work",
        "--bind", str(evidence), "/evidence",
    ]
    for source, target in extra_ro_binds:
        argv.extend(["--ro-bind", source, target])
    for source, target in extra_rw_binds:
        argv.extend(["--bind", source, target])
    argv.extend(["--chdir", "/work"])
    return argv


def sandbox_site_packages(venv: Path) -> str:
    """Site-packages path inside the sandbox, from the mounted root itself.

    ``sys.version_info`` describes the interpreter running the gate, which is not
    necessarily the one that will run the tests (a scratch repo has no venv, so
    the system interpreter is mounted). Reading the ``lib/pythonX.Y`` directory
    that actually exists keeps the two in agreement.
    """
    lib = Path(venv) / "lib"
    if lib.is_dir():
        candidates = sorted(p for p in lib.iterdir()
                            if p.name.startswith("python") and (p / "site-packages").is_dir())
        if candidates:
            return f"/opt/venv/lib/{candidates[-1].name}/site-packages"
    version = f"python{sys.version_info.major}.{sys.version_info.minor}"
    return f"/opt/venv/lib/{version}/site-packages"


def sandbox_environment(repo: Path, venv: Path, python: str) -> dict[str, str]:
    """Environment for a sandboxed run.

    ``HOME`` is the tmpfs mount, never the developer's real home, so nothing
    reads ``~/.config`` or a key file. ``FACTORY_WORK``/``FACTORY_EVIDENCE`` use
    the in-sandbox paths, not the host paths they were mounted from.
    """
    return {
        "HOME": "/home/sandbox",
        "PATH": "/opt/venv/bin:/usr/bin:/bin",
        "PYTHONDONTWRITEBYTECODE": "1",
        "FACTORY_SITE_PACKAGES": sandbox_site_packages(venv),
        "FACTORY_WORK": "/work",
        "FACTORY_EVIDENCE": "/evidence",
        "FACTORY_PYTEST_CONFIG": "/etc/factory-cfg/pyproject.toml",
        "TMPDIR": "/tmp",
        "OMP_NUM_THREADS": "2",
        "TORCH_NUM_THREADS": "2",
        "OPENBLAS_NUM_THREADS": "2",
    }


def run_sandboxed(repo: Path, worktree: Path, evidence: Path, python: str,
                  targets: list[str], timeout: int = 1800,
                  extra_ro_binds: tuple[tuple[str, str], ...] = (),
                  extra_rw_binds: tuple[tuple[str, str], ...] = (),
                  extra_env: dict[str, str] | None = None,
                  ) -> tuple[subprocess.CompletedProcess[str], float, dict[str, object]]:
    """Run pytest for ``targets`` inside bwrap, falling back to a bare run.

    The fallback is reported explicitly as ``sandbox: "none"`` in the receipt.
    Silently running unsandboxed while the design claims isolation is the failure
    mode this function exists to remove.

    ``extra_ro_binds`` and ``extra_env`` exist for the disposable database. A
    sandbox with ``--unshare-net`` cannot open a TCP connection, so an
    ``--isolated-db`` verify has to reach Postgres over a Unix socket bind. The
    caller used to pass a ``KHTN_SANDBOX_PG_CONFIG`` value in an environment
    dict that this function replaced with its own, so the flag provisioned a
    container and then ran the suite against the developer's cluster.
    """
    venv = venv_root(repo, python)
    config_dir = state_dir(repo) / "factory-cfg"
    config_dir.mkdir(parents=True, exist_ok=True)
    trusted = Path(repo) / "pyproject.toml"
    if trusted.exists():
        shutil.copyfile(trusted, config_dir / "pyproject.toml")
    evidence.mkdir(parents=True, exist_ok=True)
    extra_env = dict(extra_env or {})
    if not bwrap_available():
        environment = {
            "HOME": os.environ.get("HOME", "/tmp"),
            "PATH": f"{Path(python).parent}:/usr/local/bin:/usr/bin:/bin",
            "PYTHONDONTWRITEBYTECODE": "1",
            "FACTORY_SITE_PACKAGES": str(venv / "lib"
                                         / f"python{sys.version_info.major}.{sys.version_info.minor}"
                                         / "site-packages"),
            "FACTORY_WORK": str(worktree),
            "FACTORY_EVIDENCE": str(evidence),
            "FACTORY_PYTEST_CONFIG": str(trusted),
            **extra_env,
        }
        completed, elapsed = run([python, "-I", "-S",
                                  str(Path(repo) / "tools" / "sandbox_exec.py"), *targets],
                                 cwd=worktree, env=environment, check=False, timeout=timeout)
        return completed, elapsed, {"sandbox": "none", "reason": "bwrap not installed"}
    argv = bwrap_profile(repo, worktree, evidence, config_dir, venv=venv,
                         extra_ro_binds=extra_ro_binds,
                         extra_rw_binds=extra_rw_binds)
    argv.extend([sandbox_interpreter(venv, python), "-I", "-S",
                 "/opt/factory-bin/sandbox_exec.py", *targets])
    environment = sandbox_environment(repo, venv, python)
    environment.update(extra_env)
    completed, elapsed = run(argv, cwd=worktree, env=environment,
                             check=False, timeout=timeout)
    return completed, elapsed, {"sandbox": "bwrap", "network": "none",
                                "worktree": "read-only"}


REPRO_ATTEMPTS = 2


def run_repro_against(repo: Path, evidence: Path, python: str, script_rel: str,
                      tree: Path, attempts: int = REPRO_ATTEMPTS) -> dict[str, object]:
    """Run one reproduction script ``attempts`` times inside the sandbox.

    Differential verification needs the same script run twice on two trees, so
    the runner stays deliberately dumb: it reports the exit codes and lets the
    caller decide. Running it once per side would accept a flaky script.
    """
    outcomes = []
    for index in range(attempts):
        venv = venv_root(repo, python)
        config_dir = state_dir(repo) / "factory-cfg"
        config_dir.mkdir(parents=True, exist_ok=True)
        attempt_evidence = evidence / f"repro-{index}"
        attempt_evidence.mkdir(parents=True, exist_ok=True)
        if bwrap_available():
            argv = bwrap_profile(repo, tree, attempt_evidence, config_dir, venv=venv)
            argv.extend([sandbox_interpreter(venv, python), "-I", "-S",
                         "/opt/factory-bin/sandbox_exec.py", "--repro",
                         f"/work/{script_rel}"])
            completed, _ = run(argv, cwd=tree,
                               env=sandbox_environment(repo, venv, python),
                               check=False, timeout=120)
        else:
            completed, _ = run([python, "-I", "-S",
                                str(Path(repo) / "tools" / "sandbox_exec.py"), "--repro",
                                str(Path(tree) / script_rel)],
                               cwd=tree, check=False, timeout=120)
        outcomes.append(completed.returncode)
    return {"returncodes": outcomes,
            "all_failed": all(code != 0 for code in outcomes),
            "all_passed": all(code == 0 for code in outcomes),
            "attempts": attempts}


STATIC_STAGES = ("ruff", "ruff_t201", "ruff_s608", "pyright", "eslint", "node", "node_tests")


def run_static_stages(repo: Path, paths: list[str], python: str, diff_base: str) -> dict[str, object]:
    """Static analysis stages, shared by ``check`` and ``verify``.

    ``verify`` previously ran only pytest, so a branch could fail Ruff, pyright,
    or ESLint and still receive an APPROVED receipt. Running the same function
    in both places is what makes the attested commit the commit that was linted.
    """
    return {
        "ruff": run_ruff(repo, python, [p for p in paths if p.endswith(".py")], NATIVE_RUFF_SELECT),
        "ruff_t201": run_ruff_t201(repo, python, paths),
        "ruff_s608": run_ruff_s608(repo, python, paths),
        "pyright": run_pyright(repo, python, paths, diff_base),
        "eslint": run_eslint(repo, paths),
        "node": run_node_checks(repo),
        "node_tests": run_node_tests(repo),
    }


def governance_environment(repo: Path, base: str) -> dict[str, str]:
    """Expose the attested base ref so SQL immutability compares history.

    Without this the governance suite guesses a base, and on a laptop with a
    stale ``main`` it could compare against the wrong commit.
    """
    environment = dict(os.environ)
    environment["KHTN_GOVERNANCE_BASE_REF"] = base
    return environment


def check_command(repo: Path, args: argparse.Namespace, python: str) -> dict[str, object]:
    paths = changed_paths(repo, args.diff_base)
    routing = classify(paths)
    result = {
        "command": "check",
        "diff_base": args.diff_base,
        "changed_count": len(paths),
        "paths": paths,
        **routing,
        "docs_only": docs_only(paths),
    }
    result.update(run_static_stages(repo, paths, python, args.diff_base))
    base = resolve_commit(repo, args.diff_base)
    invariants = Path(repo) / "tests" / "architecture" / "test_invariants.py"
    result["invariants"] = run_pytest(repo, python, [str(invariants)] if invariants.exists() else [])
    schema = Path(repo) / "tests" / "integration" / "test_schema_governance.py"
    result["schema"] = run_pytest(repo, python, [str(schema)] if schema.exists() else [],
                                  environment=governance_environment(repo, base))
    result["go"] = go_adapter.check(repo, paths, state_dir(repo))
    result["ok"] = assess_check(result)
    return result


def stage_failed(result: dict[str, object], key: str, field: str = "returncode") -> bool:
    """True when a stage ran and did not succeed.

    A skipped stage has no return code, so it is never a failure; treating a
    missing key as success here would quietly turn an unrunnable check green.
    """
    block = result.get(key)
    if not isinstance(block, dict):
        return False
    if block.get("skipped") is not False:
        return False
    if block.get("failures"):
        return True
    value = block.get(field)
    return isinstance(value, int) and value != 0


def assess_check(result: dict[str, object]) -> bool:
    for key in ("ruff", "ruff_t201", "ruff_s608", "pyright", "eslint", "node",
                "node_tests", "invariants", "schema", "go"):
        if stage_failed(result, key):
            return False
    return True


def parse_junit(path: Path) -> dict[str, object]:
    import xml.etree.ElementTree as ElementTree

    if not path.exists():
        return {"present": False, "tests": 0, "failures": 0, "errors": 0, "skipped": 0}
    root = ElementTree.parse(path).getroot()
    suites = [root] if root.tag == "testsuite" else root.findall("testsuite")
    tests = failures = errors = skipped = 0
    for suite in suites:
        tests += int(suite.get("tests", 0))
        failures += int(suite.get("failures", 0))
        errors += int(suite.get("errors", 0))
        skipped += int(suite.get("skipped", 0))
    return {"present": True, "tests": tests, "failures": failures, "errors": errors,
            "skipped": skipped}


def pytest_verdict(returncode: int, junit: dict[str, object]) -> bool:
    """A green run needs executed tests, not merely declared ones.

    ``tests > 0`` alone was satisfied by a module-level ``pytestmark = skipif``:
    pytest writes ``tests="20" skipped="20"``, the return code is 0, and the
    receipt attested UI coverage that never ran. Requiring at least one test to
    have actually executed is what separates "the suite passed" from "the suite
    declined to run".
    """
    tests = int(junit.get("tests") or 0)
    skipped = int(junit.get("skipped") or 0)
    return (
        returncode == 0
        and bool(junit.get("present"))
        and tests - skipped > 0
        and int(junit.get("failures") or 0) == 0
        and int(junit.get("errors") or 0) == 0
    )


def find_python(repo: Path) -> str:
    candidate = Path(repo) / ".venv" / "bin" / "python"
    if candidate.exists():
        return str(candidate)
    return sys.executable


EXCLUDED_PREFIXES = ("node_modules/", ".local/", ".agent-factory/", "materials/",
                     "kindergarten-reporting/", "specs/")


def owned_path(repo: Path, path: str) -> bool:
    """Only check paths this repository actually owns.

    ``changed_paths`` includes untracked files anywhere in the tree, including
    vendor and material directories outside the product. Feeding those to
    pyright or eslint yields findings the author cannot act on and can fail a
    check for code nobody touched in this change.
    """
    if path.startswith(EXCLUDED_PREFIXES):
        return False
    return (Path(repo) / path).exists()


def pyright_command(repo: Path, python: str) -> list[str] | None:
    candidate = Path(python).parent / "pyright"
    if candidate.exists():
        return [str(candidate), "--pythonpath", python]
    return None


def diff_text(repo: Path, base: str, head: str = "HEAD") -> str:
    """Diff of the committed range *plus* the working tree.

    ``check`` runs against a developer's machine, where the interesting lines are
    usually still uncommitted. Comparing only ``base...HEAD`` would report "no
    changed lines" for the very edits the check exists to catch.
    """
    committed = git(repo, "diff", "-U0", base, head, check=False)
    working = git(repo, "diff", "-U0", head, check=False)
    untracked = git(repo, "ls-files", "--others", "--exclude-standard", check=False)
    synthetic = []
    for relative in untracked.splitlines():
        path = repo / relative
        if not relative.endswith(".py") or not path.exists():
            continue
        try:
            count = len(path.read_text(encoding="utf-8").splitlines())
        except (OSError, UnicodeDecodeError):
            continue
        synthetic.append(f"--- /dev/null\n+++ b/{relative}\n@@ -0,0 +1,{count} @@\n")
    return "\n".join([committed, working, *synthetic])


def load_type_ratchet():
    """Import ``type_ratchet`` by path; ``-I`` removes the repo root from sys.path."""
    import importlib.util
    import sys as _sys

    module_path = Path(__file__).resolve().parent / "type_ratchet.py"
    if not module_path.exists():
        raise GateError("TYPE_RATCHET_MISSING", f"{module_path} is missing")
    spec = importlib.util.spec_from_file_location("factory_type_ratchet", module_path)
    if spec is None or spec.loader is None:
        raise GateError("TYPE_RATCHET_MISSING", f"cannot load {module_path}")
    module = importlib.util.module_from_spec(spec)
    _sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def run_pyright(repo: Path, python: str, paths: list[str],
                base: str = "main") -> dict[str, object]:
    """Annotation enforcement on the lines this change actually added.

    A whole-tree run reports ~7,400 errors because 94.5% of legacy callees are
    untyped, so file-level enforcement leaves no way to say "yes" without
    lying. Instead the diagnostics are attributed to added line ranges: typing
    debt on untouched lines is ignored, and an unannotated signature written by
    this change fails — even in a 600-line legacy module.
    """
    command = pyright_command(repo, python)
    if command is None:
        if any(p.endswith(".py") for p in paths):
            return missing_tool_stage("pyright", "changed Python files cannot be type-checked")
        return {"skipped": True, "reason": "pyright not installed"}
    candidates = [p for p in paths if p.endswith(".py") and owned_path(repo, p)]
    if not candidates:
        return {"skipped": True, "reason": "no changed Python files"}
    ratchet = load_type_ratchet()
    spans = ratchet.added_ranges(diff_text(repo, base))
    # Only files with added lines can introduce a finding, which keeps the
    # pyright invocation small on an otherwise large change.
    targets = [p for p in candidates if p in spans]
    if not targets:
        return {"skipped": True, "reason": "no added Python lines"}
    # The diagnostics this ratchet enforces are opt-in settings that live in the
    # trusted pyproject, not pyright's defaults. Running without --project
    # silently reports zero diagnostics, which would make every change pass.
    config = repo / "pyproject.toml"
    if not config.exists():
        return missing_tool_stage(
            "pyright", "no pyproject.toml, so the required type settings are unavailable")
    invocation = [*command, "--project", str(config)]
    completed, elapsed = run([*invocation, "--outputjson", *targets],
                             cwd=repo, check=False, timeout=900)
    diagnostics = ratchet.parse_pyright_json(completed.stdout)
    sources = {}
    for relative in targets:
        try:
            sources[relative] = (repo / relative).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
    findings = ratchet.attribute(diagnostics, spans, repo, sources)
    return {"skipped": False, "returncode": 1 if findings else 0,
            "findings": findings[:40], "seconds": elapsed,
            "checked": targets,
            "diagnostics_seen": len(diagnostics),
            "added_ranges": sum(len(v) for v in spans.values())}


def eslint_command(repo: Path) -> list[str] | None:
    local = repo / "node_modules" / ".bin" / "eslint"
    if local.exists():
        return [str(local)]
    found = shutil.which("eslint")
    return [found] if found else None


def run_eslint(repo: Path, paths: list[str]) -> dict[str, object]:
    """Security rules on frontend files: eval, script URLs, ==, console.

    ``KHTN_ESLINT_BASE_PATH`` exists so one config resolves correctly from the
    repo root during a host check and from /work inside bwrap.
    """
    command = eslint_command(repo)
    targets = [p for p in paths
               if p.endswith((".js", ".mjs", ".cjs")) and owned_path(repo, p)]
    if command is None:
        if targets:
            return missing_tool_stage("eslint", "changed JS files cannot be linted")
        return {"skipped": True, "reason": "eslint not installed"}
    config = repo / "eslint.config.mjs"
    if not config.exists():
        if targets:
            return missing_tool_stage("eslint", "no eslint config to enforce the JS rules")
        return {"skipped": True, "reason": "no eslint config"}
    if not targets:
        return {"skipped": True, "reason": "no changed JS files"}
    environment = dict(os.environ)
    environment.setdefault("KHTN_ESLINT_BASE_PATH", str(repo))
    completed, elapsed = run(
        [*command, "--no-config-lookup", "--config", str(config), *targets],
        cwd=repo, env=environment, check=False, timeout=300)
    findings = [line.strip() for line in (completed.stdout + completed.stderr).splitlines()
                if "error" in line and "problem" not in line]
    return {"skipped": False, "returncode": completed.returncode,
            "findings": findings[:40], "seconds": elapsed, "checked": targets}


def run_node_checks(repo: Path) -> dict[str, object]:
    node = shutil.which("node")
    has_js = any(repo.glob("app.js")) or any(repo.glob("web/*.js")) or any(repo.glob("web/*.mjs"))
    if not node:
        if has_js:
            return missing_tool_stage("node", "JS syntax cannot be checked")
        return {"skipped": True, "reason": "node not installed", "failures": []}
    failures = []
    checked = []
    for pattern in ("app.js", "web/*.js", "web/*.mjs"):
        for path in sorted(repo.glob(pattern)):
            if path.name.endswith(".test.mjs"):
                continue
            completed, _ = run([node, "--check", str(path)], cwd=repo, check=False)
            checked.append(str(path.relative_to(repo)))
            if completed.returncode != 0:
                failures.append({"path": str(path.relative_to(repo)),
                                 "stderr": completed.stderr[-1000:]})
    return {"skipped": False, "checked": checked, "failures": failures}


def run_node_tests(repo: Path) -> dict[str, object]:
    node = shutil.which("node")
    candidates = [str(p) for p in sorted(repo.glob("web/*.test.mjs"))]
    if not node:
        if candidates:
            return missing_tool_stage("node", "declared node tests cannot run")
        return {"skipped": True, "reason": "node not installed"}
    targets = list(candidates)
    node_dir = Path(repo) / "tests" / "node"
    if node_dir.exists():
        targets.append(str(node_dir))
    if not targets:
        return {"skipped": True, "reason": "no node test files"}
    completed, elapsed = run([node, "--test", *targets], cwd=repo, check=False, timeout=300)
    summary = [line for line in (completed.stdout + completed.stderr).splitlines()
               if line.strip().startswith("#") or "tests" in line.lower()][-8:]
    return {"skipped": False, "returncode": completed.returncode,
            "summary": summary, "seconds": elapsed}




def prune_evidence(repo: Path, max_age_hours: int = 24) -> dict[str, object]:
    """Delete evidence directories older than the retention window.

    Evidence holds JUnit XML and server logs, not receipts. Receipts are kept
    per commit SHA forever; evidence would otherwise grow without bound on every
    verify run.
    """
    root = state_dir(repo) / "evidence"
    if not root.exists():
        return {"pruned": 0}
    cutoff = time.time() - max_age_hours * 3600
    pruned = 0
    for entry in root.iterdir():
        try:
            if entry.is_dir() and entry.stat().st_mtime < cutoff:
                shutil.rmtree(entry, ignore_errors=True)
                pruned += 1
        except OSError:
            continue
    return {"pruned": pruned, "retention_hours": max_age_hours}


def provision_local_state(repo: Path, worktree: Path) -> dict[str, object]:
    """Expose trusted, gitignored runtime configuration to the checked-out tree.

    ``local_settings()`` and the integration harness both read
    ``.local/database.json``, which is deliberately untracked. Without it a
    detached worktree fails with ``FileNotFoundError`` before any product code
    runs, which looks like a regression but is a missing prerequisite.

    The worktree is candidate-controlled: a commit can contain a ``.local``
    symlink (``git add -f`` beats the ignore rule) pointing anywhere on the
    host. Anything already at that path is therefore discarded and replaced with
    a link to the trusted repository copy, so verified tests never read
    attacker-chosen configuration.
    """
    source = Path(repo).resolve() / ".local"
    target = Path(worktree) / ".local"
    if not source.exists():
        return {"local_state": "absent"}
    if target.is_symlink():
        if Path(os.path.realpath(target)) == source:
            return {"local_state": "linked"}
        target.unlink()
    elif target.exists():
        shutil.rmtree(target) if target.is_dir() else target.unlink()
    target.symlink_to(source, target_is_directory=True)
    return {"local_state": "linked"}


SKIP_CALL = re.compile(r"\bpytest\.(skip|xfail|importorskip)\s*\(")
SKIP_MARK = re.compile(r"@pytest\.mark\.(skip|skipif|xfail)\b")

BASELINED_SKIPS = frozenset({
    "tests/integration/test_rg_scoring_model.py",
    "tests/integration/test_scoring_evaluation.py",
})


def skip_sites(text: str, language: str) -> int:
    """Count skip sites a source file declares, using that language's idiom.

    Go has no marks and no ``pytest.skip``: the escapes are ``t.Skip``,
    ``t.Skipf``, ``t.SkipNow`` and a ``testing.Short()`` guard that quietly
    removes a test from the default run. Counting them with the Python regex
    would report zero and make a Go skip invisible.
    """
    if language == "go":
        return go_adapter.GoAdapter().count_skips(text)
    return len(SKIP_CALL.findall(text)) + len(SKIP_MARK.findall(text))


def scanner_roots(repo: Path, ref: str = "HEAD") -> tuple[str, ...]:
    """Directories whose test files the skip scan covers, read at ``ref``.

    Python tests live under ``tests/``; Go tests sit beside the code they test,
    so each ``go.mod`` directory becomes a root too. Reading ``ref`` rather than
    the working tree means a branch that adds a Go module is scanned in full.
    """
    return adapters.scanner_roots(repo, ref)


def skip_counts(repo: Path, ref: str) -> dict[str, int]:
    """Count skip sites per test file at a ref.

    A ref may be a commit SHA (verified path, uses ``git show``) or a working
    tree path (``check`` path, reads the file directly).
    """
    counts = {}
    for root in scanner_roots(repo, ref):
        listing = git(repo, "ls-tree", "-r", "--name-only", ref, "--", root, check=False)
        for relative in listing.splitlines():
            if relative.endswith(".py"):
                language = "python"
            elif relative.endswith("_test.go"):
                language = "go"
            else:
                continue
            text = git(repo, "show", f"{ref}:{relative}", check=False)
            if not text:
                continue
            total = skip_sites(text, language)
            if total:
                counts[relative] = total
    return counts


def skip_counts_worktree(repo: Path) -> dict[str, int]:
    """Skip sites across the working tree, for the host ``check`` path.

    Uses ``relative_to`` rather than indexing ``path.parts`` by the repo's own
    part count, which silently misclassified every file when the repo path had a
    trailing separator.
    """
    root = Path(repo).resolve()
    counts = {}
    for path in root.rglob("*"):
        if "__pycache__" in path.parts:
            continue
        if any(part in go_adapter.IGNORED_DIRECTORIES for part in path.parts):
            continue
        if path.name.endswith("_test.go"):
            language = "go"
        elif path.suffix == ".py":
            try:
                top = path.relative_to(root).parts[0]
            except ValueError:
                continue
            if top != "tests":
                continue
            language = "python"
        else:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        total = skip_sites(text, language)
        if total:
            counts[path.relative_to(root).as_posix()] = total
    return counts


def new_skips(base_counts: dict[str, int], head_counts: dict[str, int]) -> list[dict[str, object]]:
    """Files whose skip sites grew beyond their baselined allowance."""
    offenders = []
    for relative, head in head_counts.items():
        if relative in BASELINED_SKIPS:
            continue
        allowed = base_counts.get(relative, 0)
        if head > allowed:
            offenders.append({"path": relative, "head": head, "base": allowed})
    return offenders


def create_worktree(repo: Path, commit_sha: str, worktree_path: Path) -> Path:
    if worktree_path.exists():
        subprocess.run(["git", "worktree", "remove", "--force", str(worktree_path)],
                       cwd=repo, capture_output=True, text=True)
    git(repo, "worktree", "add", "--detach", str(worktree_path), commit_sha)
    return worktree_path


def remove_worktree(repo: Path, worktree_path: Path) -> None:
    subprocess.run(["git", "worktree", "remove", "--force", str(worktree_path)],
                   cwd=repo, capture_output=True, text=True)
    subprocess.run(["git", "worktree", "prune"], cwd=repo, capture_output=True, text=True)


def load_pg_sandbox():
    """Import ``pg_sandbox`` by path.

    The gate can run under ``python -I``, which removes the repo root from
    ``sys.path``, so a normal ``from tools import pg_sandbox`` is not reliable.
    """
    import importlib.util

    module_path = Path(__file__).resolve().parent / "pg_sandbox.py"
    if not module_path.exists():
        raise GateError("ISOLATED_DB_UNAVAILABLE", f"{module_path} is missing")
    spec = importlib.util.spec_from_file_location("factory_pg_sandbox", module_path)
    if spec is None or spec.loader is None:
        raise GateError("ISOLATED_DB_UNAVAILABLE", f"cannot load {module_path}")
    module = importlib.util.module_from_spec(spec)
    import sys as _sys

    _sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def assess_go(paths: list[str], stages: dict[str, object]) -> dict[str, object]:
    """Decide whether the Go stage is satisfied, driven by need not by presence.

    A Go stage that raised before recording a verdict leaves no key at all. A
    presence-driven check ("is the recorded stage non-skipped and failing?")
    reads that absence as approval and would let a crash approve a Go diff that
    nobody compiled. The requirement is derived from the diff itself.
    """
    required = adapters.requires_any(paths)
    stage = stages.get("go")
    recorded = isinstance(stage, dict) and stage.get("skipped") is False
    ok = not required or (recorded and not stage_failed(stages, "go"))
    return {"required": required, "ok": ok, "recorded": recorded,
            "ran": required and recorded}


def verify_command(repo: Path, args: argparse.Namespace, python: str) -> dict[str, object]:
    if args.author == args.verifier:
        raise GateError("SELF_APPROVAL", "author and verifier must differ")
    guard = guard_memory()
    commit_sha = resolve_ref(repo, args.branch)
    base_sha = resolve_commit(repo, args.base_ref)
    paths = git(repo, "diff", "--name-only", f"{base_sha}...{commit_sha}").splitlines()
    routing = classify(paths)
    lane = 2 if routing["lane"] == 2 or args.force_lane_2 else routing["lane"]
    head_tests = count_test_defs(repo, commit_sha, test_roots(repo, commit_sha))
    base_tests = count_test_defs(repo, base_sha, test_roots(repo, base_sha))
    test_count_decreased = head_tests < base_tests
    skip_offenders = new_skips(skip_counts(repo, base_sha), skip_counts(repo, commit_sha))
    verify_id = f"{commit_sha[:12]}-{int(time.time())}"
    worktree = state_dir(repo) / "worktrees" / verify_id
    evidence = state_dir(repo) / "evidence" / verify_id
    prune_evidence(repo)
    evidence.mkdir(parents=True, exist_ok=True)
    environment = {
        "HOME": os.environ.get("HOME", "/tmp"),
        "PATH": f"{Path(python).parent}:/usr/local/bin:/usr/bin:/bin",
        "PYTHONDONTWRITEBYTECODE": "1",
        "FACTORY_SITE_PACKAGES": str(Path(python).parent.parent / "lib" / "python3.12" / "site-packages"),
        "FACTORY_WORK": str(worktree),
        "FACTORY_EVIDENCE": str(evidence),
        "KHTN_GOVERNANCE_BASE_REF": base_sha,
        "OMP_NUM_THREADS": "2",
        "TORCH_NUM_THREADS": "2",
        "OPENBLAS_NUM_THREADS": "2",
    }
    stages = {}
    sandbox = None
    repro_ok = True
    repro_verified = 0
    sandbox_ro_binds: tuple[tuple[str, str], ...] = ()
    sandbox_rw_binds: tuple[tuple[str, str], ...] = ()
    sandbox_env: dict[str, str] = {}
    try:
        if args.isolated_db:
            pg_sandbox = load_pg_sandbox()
            try:
                sandbox = pg_sandbox.start(repo=repo)
            except pg_sandbox.ContainerError as error:
                raise GateError("ISOLATED_DB_UNAVAILABLE", str(error)) from error
            stages["isolated_db"] = {"container": sandbox.name,
                                     "image": pg_sandbox.IMAGE,
                                     "ready": True}
            # The container publishes no TCP port on purpose, so the only path to
            # it is its Unix socket. That socket has to be mounted into the
            # sandbox and the config named at the in-sandbox path, or the suite
            # silently falls back to the developer's cluster.
            socket_dir = str(sandbox.socket_dir.resolve())
            # Read-write is required: connecting to a Unix socket needs write
            # permission on the socket node, and a read-only bind denies it.
            sandbox_ro_binds = ()
            sandbox_rw_binds = ((socket_dir, "/pgsock"),)
            sandbox_env["KHTN_SANDBOX_PG_CONFIG"] = "/etc/factory-cfg/pg-stage2.json"
            stages["isolated_db"]["socket"] = "/pgsock"
        create_worktree(repo, commit_sha, worktree)
        stages["local_state"] = provision_local_state(repo, worktree)
        stages["go"] = go_adapter.check(worktree, paths, state_dir(repo), hermetic=True)
        config = worktree / "pyproject.toml"
        if not config.exists():
            config = Path(repo) / "pyproject.toml"
        if config.exists():
            environment["FACTORY_PYTEST_CONFIG"] = str(config)
        if not (Path(repo) / "tools" / "sandbox_exec.py").exists():
            raise GateError("LAUNCHER_MISSING",
                            f"{Path(repo) / 'tools' / 'sandbox_exec.py'} is required to verify")
        static = run_static_stages(worktree, paths, python, base_sha)
        stages["static"] = static
        targets = ["tests/architecture"] if (worktree / "tests" / "architecture").exists() else []
        # Every test tree the repo has, not just the first one found: the earlier
        # `targets or ["tests/unit"]` meant that whenever tests/architecture
        # existed, unit and integration (including SQL governance) never ran and
        # a branch could break 1,400+ tests and still be APPROVED.
        if not docs_only(paths):
            for suite in ("tests/unit", "tests/integration"):
                if (worktree / suite).exists():
                    targets = [*targets, suite]
        # Concurrency proof belongs in verification, not only in the host check:
        # a lease/fencing change can pass every static rule and still be wrong.
        formal = worktree / "tests" / "formal"
        if formal.exists() and any(f.suffix == ".py" for f in formal.iterdir()):
            targets = [*targets, "tests/formal"]
        journeys = worktree / "tests" / "e2e"
        touches_ui = any(p.endswith((".js", ".mjs", ".html", ".css")) or p == "app.js"
                         for p in paths)
        if (args.run_browser and journeys.exists() and touches_ui
                and any(f.suffix == ".py" for f in journeys.iterdir())):
            targets = [*targets, "tests/e2e"]
        if targets:
            if sandbox is not None:
                config_dir = state_dir(repo) / "factory-cfg"
                config_dir.mkdir(parents=True, exist_ok=True)
                staged = json.loads(sandbox.stage2_config.read_text(encoding="utf-8"))
                staged["socket_dir"] = "/pgsock"
                staged["host"] = "/pgsock"
                (config_dir / "pg-stage2.json").write_text(json.dumps(staged), encoding="utf-8")
            completed, elapsed, isolation = run_sandboxed(
                repo, worktree, evidence, python, targets,
                extra_ro_binds=sandbox_ro_binds, extra_rw_binds=sandbox_rw_binds,
                extra_env=sandbox_env)
            junit = parse_junit(evidence / "junit.xml")
            stages["pytest"] = {
                "returncode": completed.returncode,
                "seconds": elapsed,
                "junit": junit,
                "isolation": isolation,
                "tail": (completed.stdout + completed.stderr)[-2000:],
            }
        else:
            stages["pytest"] = {"skipped": True, "reason": "docs-only diff"}
        if args.repro_script:
            script = Path(args.repro_script)
            if not script.exists():
                raise GateError("REPRO_SCRIPT_MISSING", f"{script} does not exist")
            script_rel = script.resolve().relative_to(Path(repo).resolve()).as_posix()
            head_run = run_repro_against(repo, evidence, python, script_rel, worktree)
            base_tree = state_dir(repo) / "worktrees" / f"{verify_id}-base"
            try:
                create_worktree(repo, base_sha, base_tree)
                base_run = run_repro_against(repo, evidence, python, script_rel, base_tree)
            finally:
                remove_worktree(repo, base_tree)
            confirmed = head_run["all_failed"] and base_run["all_passed"]
            stages["repro"] = {"script": script_rel,
                               "head": head_run, "base": base_run,
                               "confirmed": confirmed}
            repro_ok = not confirmed
            repro_verified = 1 if confirmed else 0
        else:
            repro_ok = True
    finally:
        remove_worktree(repo, worktree)
        if sandbox is not None:
            load_pg_sandbox().stop(sandbox)
            stages["isolated_db"]["stopped"] = True

    pytest_stage = stages["pytest"]
    pytest_ok = True
    if not pytest_stage.get("skipped"):
        pytest_ok = pytest_verdict(int(pytest_stage["returncode"]), pytest_stage["junit"])
    skip_ok = not skip_offenders
    go = assess_go(paths, stages)
    static_failures = [name for name in STATIC_STAGES
                       if stage_failed(stages.get("static") or {}, name)]
    static_ok = not static_failures
    verdict = ("APPROVED" if (pytest_ok and skip_ok and go["ok"] and static_ok and repro_ok)
               else "VERIFIED_BLOCKING")
    languages = []
    if not stages["pytest"].get("skipped"):
        languages.append("python")
    if go["ran"]:
        languages.append("go")
    go_stage = stages.get("go") or {}
    payload = {
        "schema_version": SCHEMA_VERSION,
        "trust_boundary": TRUST_BOUNDARY,
        "branch": args.branch,
        "base_ref": args.base_ref,
        "base_sha": base_sha,
        "commit_sha": commit_sha,
        "tree_sha": git(repo, "rev-parse", f"{commit_sha}^{{tree}}"),
        "diff_sha256": diff_sha256(repo, base_sha, commit_sha),
        "languages": languages,
        "adapters": {"python": "pytest+junit", "go": go_stage.get("toolchain")},
        "interrogate_vendor": args.interrogate_vendor,
        "interrogate_repros_verified": repro_verified,
        "static_failures": static_failures,
        "author_agent_id": args.author,
        "verifier_agent_id": args.verifier,
        "lane": lane,
        "governance_touched": routing["governance_touched"],
        "governance_paths": routing["governance_paths"],
        "test_count_head": head_tests,
        "test_count_base": base_tests,
        "test_count_decreased": test_count_decreased,
        "new_skips": skip_offenders,
        "stages": stages,
        "guard": guard,
        "verify_id": verify_id,
        "verdict": verdict,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    write_receipt(repo, payload)
    return payload


def lock_path(repo: Path) -> Path:
    path = state_dir(repo) / "merge.lock"
    return path


def land_command(repo: Path, args: argparse.Namespace) -> dict[str, object]:
    import fcntl

    lock = lock_path(repo)
    handle = open(lock, "w")
    try:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        head_sha = resolve_ref(repo, args.branch)
        receipt = read_receipt(repo, head_sha)
        if receipt is None:
            raise GateError("RECEIPT_MISSING", f"no receipt for {head_sha}")
        if receipt["verdict"] != "APPROVED":
            raise GateError("RECEIPT_NOT_APPROVED", f"receipt verdict is {receipt['verdict']}")
        if receipt["tree_sha"] != git(repo, "rev-parse", f"{head_sha}^{{tree}}"):
            raise GateError("RECEIPT_STALE", "tree changed since verification")
        live_diff = diff_sha256(repo, str(receipt["base_sha"]), head_sha)
        if live_diff != receipt["diff_sha256"]:
            raise GateError("RECEIPT_STALE", "diff changed since verification")
        # The receipt attests base...head. Landing fast-forwards onto `main`, so
        # unless the attested base *is* main's tip, the verified delta is not the
        # delta being landed. `verify --base-ref HEAD~1` on a multi-commit branch
        # would otherwise attest only the last commit.
        main_sha = git(repo, "rev-parse", "refs/heads/main")
        if str(receipt["base_sha"]) != main_sha:
            raise GateError(
                "RECEIPT_BASE_DIVERGED",
                f"receipt was verified against {str(receipt['base_sha'])[:12]}, "
                f"but main is {main_sha[:12]}; rebase and re-verify")
        # A Python-only receipt must not authorize a diff that also changed Go.
        # Without this, `languages` in the receipt was inert metadata.
        diff_paths = git(repo, "diff", "--name-only",
                         f"{receipt['base_sha']}...{head_sha}", check=False).splitlines()
        needs_adapters = adapters.requires_any(diff_paths)
        recorded_value = receipt.get("languages")
        recorded_languages = list(recorded_value) if isinstance(recorded_value, list) else []
        if needs_adapters and "go" not in recorded_languages:
            raise GateError(
                "RECEIPT_ADAPTER_MISMATCH",
                f"diff touches Go but the receipt covers {recorded_languages or ['none']}")
        # `lane` is the statutory tier, and a receipt is plain JSON the authoring
        # agent writes. Trusting it meant a receipt claiming lane 1 landed a
        # diff under `src/khtn/` with no --human-approved at all. The live diff
        # is the only input the agent cannot rewrite, so recompute and take the
        # maximum: a receipt may escalate the tier, never lower it.
        live_lane = classify(diff_paths)["lane"]
        effective_lane = max(int(receipt["lane"]), live_lane)
        if git(repo, "rev-parse", "--abbrev-ref", "HEAD") != "main":
            raise GateError("NOT_ON_MAIN", "landing must run with main checked out")
        if git(repo, "status", "--porcelain"):
            raise GateError("DIRTY_TREE", "working tree must be clean to land")
        requires_approval = (effective_lane == 2 or receipt["governance_touched"]
                             or receipt["test_count_decreased"])
        if requires_approval and not args.human_approved:
            raise GateError("HUMAN_APPROVAL_REQUIRED",
                            "lane 2, governance, or test-count decrease requires --human-approved")
        git(repo, "merge", "--ff-only", head_sha)
        if args.cleanup_worktree:
            subprocess.run(["git", "worktree", "prune"], cwd=repo,
                           capture_output=True, text=True)
        return {"command": "land", "commit_sha": head_sha, "landed": True,
                "lane": effective_lane, "human_approved": bool(args.human_approved)}
    finally:
        try:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        finally:
            handle.close()


PYTEST_FAILURE = re.compile(r"^(FAILED|ERROR)\s+(\S+)")
PYTEST_MESSAGE = re.compile(r"^E\s+(?:AssertionError:\s*)?(\S.*)$")


def diagnostic_lines(block: dict[str, object], limit: int = 10) -> list[str]:
    """The lines a stage wants a reader to see, in the most specific form it has.

    ``run_pytest`` stores pytest's own output under ``output`` while the linters
    store parsed lines under ``findings``. Reading only ``findings`` printed a
    stage name and a duration for every rule in ``tests/architecture`` and
    ``tests/schema_governance`` — the rule id, the offender and the assertion
    message were all in the result and never shown, so an agent got "invariants:
    FAIL" with nothing to act on.

    For pytest output the useful pair is the failing test id *and* its assertion
    message: the id names the rule, the message names the offending file and
    module. The message is preferred over pytest's own ``assert [...] == []``
    echo, which restates the diff without naming the violation.
    """
    findings = block.get("findings") or []
    if findings:
        return [str(line) for line in findings[:limit]]
    output = block.get("output")
    if not isinstance(output, str):
        return []
    titled = [line.strip() for line in output.splitlines()
              if PYTEST_FAILURE.match(line.strip())]
    messages = []
    for line in output.splitlines():
        match = PYTEST_MESSAGE.match(line.strip())
        if not match:
            continue
        text = match.group(1)
        if text.startswith("assert ") or text.startswith("Left contains"):
            continue
        messages.append(text)
    picked = [*titled[:limit], *messages[:limit]]
    if picked:
        return picked[:limit]
    return [line for line in output.splitlines() if line.strip()][-limit:]


def emit(result: dict[str, object], as_json: bool) -> None:
    if as_json or result.get("error"):
        print(json.dumps(result, indent=2, sort_keys=True))
        return
    command = result.get("command")
    if command == "check":
        print(f"lane={result['lane']} governance_touched={result['governance_touched']} "
              f"changed={result['changed_count']} ok={result['ok']}")
        for key in ("ruff", "ruff_t201", "ruff_s608", "pyright", "eslint", "node",
                    "node_tests", "invariants", "schema", "go"):
            block = result.get(key)
            if not isinstance(block, dict):
                continue
            if block.get("skipped"):
                print(f"  {key}: skipped ({block.get('reason', 'nothing to check')})")
                continue
            bad = stage_failed(result, key)
            print(f"  {key}: {'FAIL' if bad else 'ok'} ({block.get('seconds', '?')}s)")
            for line in diagnostic_lines(block):
                print(f"    {line}")
            failures = block.get("failures") or []
            for failure in failures[:5]:
                if isinstance(failure, dict):
                    print(f"    {failure.get('path')}")
    elif command == "verify":
        print(f"verdict={result.get('verdict')} lane={result.get('lane')} "
              f"commit={str(result.get('commit_sha'))[:12]} "
              f"receipt=.agent-factory/receipts/{result.get('commit_sha')}.json")
        stages = result.get("stages") or {}
        static = stages.get("static") if isinstance(stages, dict) else None
        if isinstance(static, dict):
            for key in STATIC_STAGES:
                if stage_failed(static, key):
                    print(f"  static/{key}: FAIL")
                    for line in diagnostic_lines(static[key]):
                        print(f"    {line}")
        stage = stages.get("pytest") if isinstance(stages, dict) else None
        if not isinstance(stage, dict):
            print("  pytest: no stage recorded")
        elif stage.get("skipped"):
            print(f"  pytest: skipped ({stage.get('reason')})")
        else:
            junit = stage.get("junit") or {}
            print(f"  pytest: rc={stage.get('returncode')} tests={junit.get('tests')} "
                  f"failures={junit.get('failures')} errors={junit.get('errors')} "
                  f"skipped={junit.get('skipped')}")
            for line in diagnostic_lines(stage):
                print(f"    {line}")
        print(f"  test defs: head={result.get('test_count_head')} "
              f"base={result.get('test_count_base')} "
              f"decreased={result.get('test_count_decreased')}")
        if result.get("new_skips"):
            print(f"  new skips: {len(result['new_skips'])}")
    elif command == "land":
        print(f"landed {str(result.get('commit_sha'))[:12]} lane={result.get('lane')}")
    else:
        print(json.dumps(result, indent=2, sort_keys=True))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="factory-gate", description=__doc__)
    parser.add_argument("--repo-root", default=None)
    parser.add_argument("--json", action="store_true")
    subparsers = parser.add_subparsers(dest="command", required=True)

    check = subparsers.add_parser("check", help="fast host checks and lane report")
    check.add_argument("--diff-base", default="main")

    verify = subparsers.add_parser("verify", help="isolated verification producing a receipt")
    verify.add_argument("--branch", required=True)
    verify.add_argument("--author", required=True)
    verify.add_argument("--verifier", required=True)
    verify.add_argument("--base-ref", default="main")
    verify.add_argument("--force-lane-2", action="store_true")
    verify.add_argument("--run-browser", action="store_true")
    verify.add_argument("--interrogate-vendor", default=None)
    verify.add_argument("--repro-script", default=None)
    verify.add_argument("--isolated-db", action="store_true",
                        help="start a disposable PostgreSQL instead of using the dev cluster")

    land = subparsers.add_parser("land", help="serial K=1 fast-forward landing")
    land.add_argument("--branch", required=True)
    land.add_argument("--human-approved", action="store_true")
    land.add_argument("--cleanup-worktree", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.json is False and "--json" in (argv or sys.argv[1:]):
        args.json = True
    repo = Path(args.repo_root) if args.repo_root else repo_root_of(Path.cwd())
    python = find_python(repo)
    try:
        if args.command == "check":
            result = check_command(repo, args, python)
        elif args.command == "verify":
            result = verify_command(repo, args, python)
        else:
            result = land_command(repo, args)
    except GateError as error:
        payload = {"command": args.command, "error": error.code, "message": str(error), "ok": False}
        emit(payload, args.json)
        return 2
    emit(result, args.json)
    if args.command == "check":
        return 0 if result["ok"] else 1
    if args.command == "verify":
        return 0 if result["verdict"] == "APPROVED" else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
