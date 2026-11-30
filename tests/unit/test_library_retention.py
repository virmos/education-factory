"""Atomic external deletion-checkpoint publication and readback."""

import json
from pathlib import Path
import sys
from uuid import uuid4

import pytest

from khtn.library.retention import ledger_bytes
from scripts import library_retention
from scripts.library_retention import checkpoint_exit_code, checkpoint_status, load_checkpoint, publish_checkpoint


def sample_ledger():
    return {
        "format": "khtn-library-deletions-v2",
        "instance_id": str(uuid4()),
        "exported_at": "2026-09-07T00:00:00+00:00",
        "head_event_id": 7,
        "event_count": 1,
        "events": [
            {
                "event_id": 7,
                "tenant_id": str(uuid4()),
                "document_id": str(uuid4()),
                "deleted_at": "2026-09-06T23:59:59+00:00",
            }
        ],
    }


def test_publish_checkpoint_is_atomic_private_and_idempotent(tmp_path: Path):
    ledger = sample_ledger()
    first = publish_checkpoint(tmp_path, ledger)
    raw, manifest = load_checkpoint(tmp_path)

    assert raw == ledger_bytes(ledger)
    assert manifest["ledger_sha256"] == first["ledger_sha256"]
    assert manifest["head_event_id"] == 7
    assert manifest["event_count"] == 1
    assert Path(first["ledger_path"]).stat().st_mode & 0o777 == 0o600
    assert (tmp_path / "latest.json").stat().st_mode & 0o777 == 0o600

    second = publish_checkpoint(tmp_path, ledger)
    assert second["ledger_file"] == first["ledger_file"]
    assert load_checkpoint(tmp_path)[0] == raw
    assert len(list(tmp_path.glob("deletions-*.json"))) == 1


def test_load_checkpoint_rejects_tampering_and_path_escape(tmp_path: Path):
    ledger = sample_ledger()
    published = publish_checkpoint(tmp_path, ledger)
    ledger_path = Path(published["ledger_path"])
    tampered = {**ledger, "event_count": 2}
    ledger_path.write_bytes(json.dumps(tampered).encode())
    with pytest.raises(ValueError, match="hash"):
        load_checkpoint(tmp_path)

    manifest_path = tmp_path / "latest.json"
    manifest = json.loads(manifest_path.read_text())
    manifest["ledger_file"] = "../outside.json"
    manifest_path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="path"):
        load_checkpoint(tmp_path)


def test_checkpoint_status_distinguishes_fresh_stale_behind_and_instance_mismatch():
    manifest = {
        "instance_id": "installation-a",
        "head_event_id": 7,
        "event_count": 3,
        "ledger_sha256": "a" * 64,
        "published_at": "2026-09-07T00:00:00+00:00",
    }

    def current(instance="installation-a", head=7, count=3):
        return {"instance_id": instance, "head_event_id": head, "event_count": count}

    assert checkpoint_status(manifest, current())["status"] == "FRESH"
    assert checkpoint_status(manifest, current(head=8, count=4))["status"] == "STALE"
    assert checkpoint_status(manifest, current(head=6, count=2))["status"] == "DATABASE_BEHIND"
    assert checkpoint_status(manifest, current(instance="installation-b"))["status"] == "INSTANCE_MISMATCH"
    assert checkpoint_status(manifest, current(head=8, count=2))["status"] == "INCONSISTENT"


def test_checkpoint_exit_code_is_strict_only_when_requested_by_scheduler():
    assert checkpoint_exit_code("FRESH") == 0
    for status in ("STALE", "DATABASE_BEHIND", "INCONSISTENT", "INSTANCE_MISMATCH", "UNKNOWN"):
        assert checkpoint_exit_code(status) == 2


def test_verify_cli_can_fail_a_scheduler_run_on_nonfresh_checkpoint(tmp_path: Path, monkeypatch):
    class Connection:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

    monkeypatch.setenv("RETENTION_DSN", "postgresql://unused")
    monkeypatch.setattr(library_retention.psycopg, "connect", lambda *args, **kwargs: Connection())
    monkeypatch.setattr(
        library_retention,
        "verify_checkpoint",
        lambda _connection, _directory: {"status": "STALE", "current_head_event_id": 8},
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "library_retention.py",
            "--dsn-env",
            "RETENTION_DSN",
            "--verify-dir",
            str(tmp_path),
            "--fail-on-nonfresh",
        ],
    )
    assert library_retention.main() == 2
