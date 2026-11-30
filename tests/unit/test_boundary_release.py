import json
from pathlib import Path

import pytest


def _repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    (repo / "specs/008-system-boundary-remediation").mkdir(parents=True)
    (repo / "src").mkdir()
    (repo / "src/example.py").write_text("VERSION = 1\n", encoding="utf-8")
    (repo / "specs/008-system-boundary-remediation/scenario-variants.json").write_text(
        json.dumps([{"id": "OB-022-failure", "obligation": "OB-022"}]), encoding="utf-8"
    )
    return repo


def _rollout(**overrides):
    value = {
        "forward_migration_rehearsed": True,
        "backward_compatibility_rehearsed": True,
        "diagnostics_disabled_on_rollback": True,
        "graph_imports_paused_on_rollback": True,
        "graph_guard_preserved": True,
        "audit_preserved": True,
        "pending_worker_compatible": True,
        "open_attempt_preserved": True,
    }
    value.update(overrides)
    return value


def test_manifest_builder_binds_current_inventory_and_children(tmp_path):
    from scripts.boundary_release import build_release_manifest, write_release_manifest
    repo = _repo(tmp_path)
    manifest = build_release_manifest(
        repo,
        run_id="codex-test",
        environment="LOCAL_SYNTHETIC",
        postgres_version="PostgreSQL 16",
        runtime_role="khtn_runtime",
        transaction_isolation="serializable",
        fixture_provenance="disposable synthetic fixture",
        rollout_rehearsal=_rollout(),
    )
    assert manifest["children"] == ["OB-022-failure"]
    assert manifest["source_hashes"]
    output = tmp_path / "evidence/release-manifest.json"
    write_release_manifest(output, manifest)
    assert json.loads(output.read_text())["run_id"] == "codex-test"
    with pytest.raises(FileExistsError):
        write_release_manifest(output, manifest)


def test_source_inventory_excludes_generated_caches(tmp_path):
    from scripts.qualify_boundary import source_inventory
    repo = _repo(tmp_path)
    cache = repo / "scripts/.mypy_cache/3.12"
    cache.mkdir(parents=True)
    (cache / "generated.json").write_text("{}", encoding="utf-8")
    assert "scripts/.mypy_cache/3.12/generated.json" not in source_inventory(repo)


def test_rollout_decision_fails_closed_without_rehearsal(tmp_path, monkeypatch):
    from scripts import boundary_release
    repo = _repo(tmp_path)
    evidence = tmp_path / "evidence"
    evidence.mkdir()
    manifest = boundary_release.build_release_manifest(
        repo,
        run_id="codex-test",
        environment="LOCAL_SYNTHETIC",
        postgres_version="PostgreSQL 16",
        runtime_role="khtn_runtime",
        transaction_isolation="serializable",
        fixture_provenance="disposable synthetic fixture",
        rollout_rehearsal=_rollout(graph_guard_preserved=False),
    )
    (evidence / "release-manifest.json").write_text(json.dumps(manifest))
    monkeypatch.setattr(boundary_release, "qualify", lambda repo, evidence: {
        "qualified": True,
        "run_id": "codex-test",
        "scope": "LOCAL_SYNTHETIC",
        "errors": [],
    })
    decision = boundary_release.rollout_decision(repo, evidence)
    assert decision["decision"] == "DISABLED"
    assert "graph_guard_preserved" in decision["reasons"]


def test_rollout_decision_requires_recorded_environment(tmp_path, monkeypatch):
    from scripts import boundary_release
    repo = _repo(tmp_path)
    evidence = tmp_path / "evidence"
    evidence.mkdir()
    manifest = boundary_release.build_release_manifest(
        repo,
        run_id="codex-test",
        environment="LOCAL_SYNTHETIC",
        postgres_version="PostgreSQL 16",
        runtime_role="khtn_runtime",
        transaction_isolation="serializable",
        fixture_provenance="disposable synthetic fixture",
        rollout_rehearsal=_rollout(),
    )
    (evidence / "release-manifest.json").write_text(json.dumps(manifest))
    monkeypatch.setattr(boundary_release, "qualify", lambda repo, evidence: {
        "qualified": True,
        "run_id": "codex-test",
        "scope": "LOCAL_SYNTHETIC",
        "errors": [],
    })
    decision = boundary_release.rollout_decision(repo, evidence, environment="SHARED_RUNTIME")
    assert decision["decision"] == "DISABLED"
    assert "environment_mismatch" in decision["reasons"]
