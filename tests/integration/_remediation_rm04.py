from __future__ import annotations

import tempfile
from collections.abc import Callable
from pathlib import Path

from scripts.competitive_evidence import (
    ARTIFACT_INVALID,
    INSTALLED_DEPENDENCY_MISMATCH,
    MANIFEST_CHANGED_DURING_RUN,
    MANIFEST_INPUT_MISSING,
    RUNTIME_BUILD_MISMATCH,
    UNDECLARED_RUNTIME_INPUT,
    build_manifest,
    compare_installed_dependency,
    compare_runtime_build,
    validate_artifact,
    validate_artifact_inventory,
    validate_manifest,
)


def _touch(root: Path, relative: str, content: str = "content") -> Path:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def _case_module() -> None:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        loader = _touch(root, "tests/integration/test_competitive_remediation.py", "loader")
        case = _touch(root, "tests/integration/_competitive_cm12.py", "v1")
        declared = build_manifest([loader], root=root)
        observed = build_manifest([loader, case], root=root)
        outcome = validate_manifest(declared, observed,
                                    required_paths=["tests/integration/_competitive_cm12.py"])
        assert outcome["ok"] is False and outcome["reason"] == MANIFEST_INPUT_MISSING, outcome
        control = validate_manifest(build_manifest([loader, case], root=root),
                                    build_manifest([loader, case], root=root),
                                    required_paths=["tests/integration/_competitive_cm12.py"])
        assert control["ok"] is True, control


def _browser_module() -> None:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        js = _touch(root, "web/workspace.js", "js")
        mjs = _touch(root, "web/workspace.mjs", "mjs")
        html = _touch(root, "web/index.html", "html")
        css = _touch(root, "web/workspace.css", "css")
        declared = build_manifest([js], root=root)
        observed = build_manifest([js, mjs, html, css], root=root)
        required = ["web/workspace.mjs", "web/index.html", "web/workspace.css"]
        outcome = validate_manifest(declared, observed, required_paths=required)
        assert outcome["ok"] is False and outcome["reason"] == MANIFEST_INPUT_MISSING, outcome
        control = validate_manifest(build_manifest([js, mjs, html, css], root=root),
                                    build_manifest([js, mjs, html, css], root=root), required_paths=required)
        assert control["ok"] is True, control


def _fixture_model() -> None:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        fixture = _touch(root, "tests/fixtures/model.json", "v1")
        declared = build_manifest([fixture], root=root)
        fixture.write_text("v2", encoding="utf-8")
        observed = build_manifest([fixture], root=root)
        outcome = validate_manifest(declared, observed, required_paths=["tests/fixtures/model.json"])
        assert outcome["ok"] is False and outcome["reason"] == MANIFEST_CHANGED_DURING_RUN, outcome
        control = validate_manifest(declared, declared, required_paths=["tests/fixtures/model.json"])
        assert control["ok"] is True, control


def _dynamic_addition() -> None:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        declared_path = _touch(root, "tests/integration/_competitive_cm01.py", "one")
        dynamic = _touch(root, "tests/integration/_competitive_cm99.py", "injected")
        declared = build_manifest([declared_path], root=root)
        observed = build_manifest([declared_path, dynamic], root=root)
        outcome = validate_manifest(declared, observed)
        assert outcome["ok"] is False and outcome["reason"] == UNDECLARED_RUNTIME_INPUT, outcome
        control = validate_manifest(observed, observed)
        assert control["ok"] is True, control


def _mid_run() -> None:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        source = _touch(root, "src/khtn/worker.py", "stable")
        manifest = build_manifest([source], root=root)
        events = [{"path": "src/khtn/worker.py", "stage": "before-publication"}]
        outcome = validate_manifest(manifest, manifest, mutation_events=events)
        assert outcome["ok"] is False and outcome["reason"] == MANIFEST_CHANGED_DURING_RUN, outcome
        control = validate_manifest(manifest, manifest, mutation_events=[])
        assert control["ok"] is True, control


def _path_alias() -> None:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory) / "run"
        root.mkdir()
        outside = Path(directory) / "outside.py"
        outside.write_text("hidden change", encoding="utf-8")
        alias = root / "alias.py"
        alias.symlink_to(outside)
        escaped = validate_artifact(alias, run_root=root)
        assert escaped["ok"] is False and escaped["reason"] == ARTIFACT_INVALID, escaped
        real = root / "real.py"
        real.write_text("canonical", encoding="utf-8")
        duplicate = validate_artifact_inventory([{"path": str(real)}, {"path": str(root / "." / "real.py")}],
                                                run_root=root)
        assert duplicate["reason"] == ARTIFACT_INVALID, duplicate
        control = validate_artifact_inventory([{"path": str(real)}], run_root=root)
        assert control["ok"] is True, control


def _installed_dependency() -> None:
    locked = {"pytest": "8.4.2", "jsonschema": "4.25.1"}
    outcome = compare_installed_dependency(locked, {"pytest": "8.0.0"})
    assert outcome["ok"] is False and outcome["reason"] == INSTALLED_DEPENDENCY_MISMATCH, outcome
    control = compare_installed_dependency(locked, {"pytest": "8.4.2", "jsonschema": "4.25.1"})
    assert control["ok"] is True, control


def _runtime_build() -> None:
    expected = {"api": "a" * 64, "worker": "b" * 64, "browser": "c" * 64}
    stale = compare_runtime_build(expected, {"browser": "d" * 64})
    assert stale["ok"] is False and stale["reason"] == RUNTIME_BUILD_MISMATCH, stale
    control = compare_runtime_build(expected, {"api": "a" * 64, "worker": "b" * 64, "browser": "c" * 64})
    assert control["ok"] is True, control


def _restore_attack() -> None:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        source = _touch(root, "src/khtn/application/exports.py", "stable")
        sealed = build_manifest([source], root=root)
        attack = [{"path": "src/kthn/application/exports.py", "action": "mutate_then_restore"}]
        outcome = validate_manifest(sealed, sealed, mutation_events=attack, sealed=True)
        assert outcome["ok"] is False and outcome["reason"] == MANIFEST_CHANGED_DURING_RUN, outcome
        control = validate_manifest(sealed, sealed, mutation_events=[], sealed=True)
        assert control["ok"] is True, control


CASES: dict[str, Callable[[], None]] = {
    "case_module": _case_module,
    "browser_module": _browser_module,
    "fixture_model": _fixture_model,
    "dynamic_addition": _dynamic_addition,
    "mid_run": _mid_run,
    "path_alias": _path_alias,
    "installed_dependency": _installed_dependency,
    "runtime_build": _runtime_build,
    "restore_attack": _restore_attack,
}
