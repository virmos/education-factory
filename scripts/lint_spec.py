#!/usr/bin/env python3.12
"""Thin launcher for the external spec-lint engine bundle.

This file contains no validation logic. It resolves the configured external
harness bundle from an explicit argument, the environment, feature_list.json or
the workspace default, then invokes the engine without a shell and preserves its
stdout, stderr and exit code.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ENGINE_MODULE = "spec_lint"
DEFAULT_HARNESS_SUFFIX = "scripts/harness"
MARKERS = (".specify", "feature_list.json")


def find_repo_root(explicit: str | None) -> Path:
    if explicit:
        return Path(explicit).expanduser().resolve()
    current = Path.cwd().resolve()
    for candidate in (current, *current.parents):
        if any((candidate / marker).exists() for marker in MARKERS):
            return candidate
    return current


def harness_from_feature_list(repo_root: Path) -> str | None:
    feature_list = repo_root / "feature_list.json"
    if not feature_list.is_file():
        return None
    try:
        data = json.loads(feature_list.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    docs = data.get("harnessDocs")
    if isinstance(docs, dict) and isinstance(docs.get("harnessSourceRoot"), str):
        return docs["harnessSourceRoot"]
    return None


def resolve_harness_root(repo_root: Path, explicit: str | None) -> Path | None:
    if explicit:
        resolved = Path(explicit).expanduser().resolve()
        if (resolved / "validators" / ENGINE_MODULE / "__main__.py").is_file():
            return resolved
        return None
    candidates: list[Path] = []
    env = os.environ.get("WEB_SERVER_HARNESS_ROOT") or os.environ.get("REASONIX_HARNESS_ROOT")
    if env:
        candidates.append(Path(env).expanduser())
    configured = harness_from_feature_list(repo_root)
    if configured:
        candidates.append(Path(configured).expanduser())
    candidates.append(repo_root / DEFAULT_HARNESS_SUFFIX)
    candidates.append(Path("~/.config/reasonix/workspaces/web-server/scripts/harness").expanduser())
    for candidate in candidates:
        resolved = candidate.resolve()
        if (resolved / "validators" / ENGINE_MODULE / "__main__.py").is_file():
            return resolved
    return None


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--harness-root", default=None)
    parser.add_argument("--repo-root", default=None)
    known, _ = parser.parse_known_args(argv)
    repo_root = find_repo_root(known.repo_root)
    harness_root = resolve_harness_root(repo_root, known.harness_root)
    if harness_root is None:
        sys.stderr.write(
            "spec-lint engine bundle not found. Configure feature_list.json.harnessDocs.harnessSourceRoot "
            "or set WEB_SERVER_HARNESS_ROOT to the external harness workspace.\n"
        )
        return 2
    validators_dir = harness_root / "validators"
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(
        [str(validators_dir), *([env["PYTHONPATH"]] if env.get("PYTHONPATH") else [])]
    )
    command = [sys.executable, "-m", ENGINE_MODULE, *argv]
    try:
        completed = subprocess.run(command, cwd=str(repo_root), env=env, check=False)
    except OSError as exc:
        sys.stderr.write(f"failed to launch spec-lint engine: {exc}\n")
        return 2
    return completed.returncode


if __name__ == "__main__":
    raise SystemExit(main())
