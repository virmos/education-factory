"""Operator export/replay with an atomic, externally stored checkpoint option."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile
from datetime import datetime, timezone
import stat
import psycopg
from psycopg.rows import dict_row
from khtn.library.retention import export_ledger, ledger_bytes, replay_ledger

CHECKPOINT_FORMAT = "khtn-library-deletion-checkpoint-v1"


def _atomic_write(path: Path, raw: bytes):
    """Write a private file and make its rename durable before returning."""

    if not path.parent.is_dir():
        raise ValueError(f"checkpoint directory does not exist: {path.parent}")
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "wb") as output:
            output.write(raw)
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary, path)
        directory_fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    except BaseException:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass
        raise


def publish_checkpoint(directory: Path, ledger: dict):
    """Publish a complete v2 ledger and atomically advance ``latest.json``.

    The directory is supplied by the operator and should live outside the
    database backup failure domain. The manifest contains only content hashes,
    counts and the trusted monotonic head; it contains no source content.
    """

    directory = Path(directory)
    if not directory.is_dir():
        raise ValueError(f"checkpoint directory does not exist: {directory}")
    if ledger.get("format") != "khtn-library-deletions-v2":
        raise ValueError("checkpoint publication requires a v2 deletion ledger")
    raw = ledger_bytes(ledger)
    parsed = json.loads(raw)
    digest = hashlib.sha256(raw).hexdigest()
    head = parsed["head_event_id"]
    filename = f"deletions-{head:020d}-{digest[:16]}.json"
    ledger_path = directory / filename
    if ledger_path.exists() and ledger_path.read_bytes() != raw:
        raise ValueError("checkpoint filename collision has different content")
    if not ledger_path.exists() or stat.S_IMODE(ledger_path.stat().st_mode) != 0o600:
        _atomic_write(ledger_path, raw)
    manifest = {
        "format": CHECKPOINT_FORMAT,
        "ledger_file": filename,
        "ledger_sha256": digest,
        "head_event_id": head,
        "event_count": parsed["event_count"],
        "instance_id": parsed["instance_id"],
        "exported_at": parsed["exported_at"],
        "published_at": datetime.now(timezone.utc).isoformat(),
    }
    _atomic_write(directory / "latest.json", (json.dumps(manifest, sort_keys=True) + "\n").encode())
    return {
        **manifest,
        "ledger_path": str(ledger_path),
        "manifest_path": str(directory / "latest.json"),
    }


def load_checkpoint(directory: Path):
    """Read and validate the externally published latest checkpoint."""

    directory = Path(directory)
    manifest_path = directory / "latest.json"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeDecodeError) as exc:
        raise ValueError("checkpoint manifest is unavailable or malformed") from exc
    required = {
        "format",
        "ledger_file",
        "ledger_sha256",
        "head_event_id",
        "event_count",
        "instance_id",
        "exported_at",
        "published_at",
    }
    if not isinstance(manifest, dict) or set(manifest) != required:
        raise ValueError("checkpoint manifest shape is invalid")
    filename = manifest["ledger_file"]
    if not isinstance(filename, str) or Path(filename).name != filename or filename == "latest.json":
        raise ValueError("checkpoint manifest ledger path is invalid")
    if manifest["format"] != CHECKPOINT_FORMAT:
        raise ValueError("checkpoint manifest format is unsupported")
    if (
        not isinstance(manifest["ledger_sha256"], str)
        or len(manifest["ledger_sha256"]) != 64
        or any(char not in "0123456789abcdef" for char in manifest["ledger_sha256"])
        or type(manifest["head_event_id"]) is not int
        or manifest["head_event_id"] < 0
        or type(manifest["event_count"]) is not int
        or manifest["event_count"] < 0
    ):
        raise ValueError("checkpoint manifest values are invalid")
    ledger_path = directory / filename
    try:
        raw = ledger_path.read_bytes()
        ledger = json.loads(raw)
    except (OSError, ValueError, UnicodeDecodeError) as exc:
        raise ValueError("checkpoint ledger is unavailable or malformed") from exc
    if hashlib.sha256(raw).hexdigest() != manifest["ledger_sha256"]:
        raise ValueError("checkpoint ledger hash does not match latest manifest")
    if (
        stat.S_IMODE(manifest_path.stat().st_mode) != 0o600
        or stat.S_IMODE(ledger_path.stat().st_mode) != 0o600
    ):
        raise ValueError("checkpoint files must be mode 0600")
    if (
        not isinstance(ledger, dict)
        or ledger.get("format") != "khtn-library-deletions-v2"
        or ledger.get("head_event_id") != manifest["head_event_id"]
        or ledger.get("event_count") != manifest["event_count"]
        or ledger.get("instance_id") != manifest["instance_id"]
        or not isinstance(ledger.get("events"), list)
        or len(ledger.get("events", [])) != manifest["event_count"]
    ):
        raise ValueError("checkpoint ledger does not match latest manifest")
    return raw, manifest


def checkpoint_status(manifest: dict, current: dict):
    """Compare a published checkpoint with a current all-tenant export."""

    if current["instance_id"] != manifest["instance_id"]:
        status = "INSTANCE_MISMATCH"
    elif current["head_event_id"] == manifest["head_event_id"] and current["event_count"] == manifest["event_count"]:
        status = "FRESH"
    elif current["head_event_id"] >= manifest["head_event_id"] and current["event_count"] >= manifest["event_count"]:
        status = "STALE"
    elif current["head_event_id"] <= manifest["head_event_id"] and current["event_count"] <= manifest["event_count"]:
        status = "DATABASE_BEHIND"
    else:
        status = "INCONSISTENT"
    return {
        "status": status,
        "instance_id": current["instance_id"],
        "checkpoint_head_event_id": manifest["head_event_id"],
        "current_head_event_id": current["head_event_id"],
        "checkpoint_event_count": manifest["event_count"],
        "current_event_count": current["event_count"],
        "checkpoint_ledger_sha256": manifest["ledger_sha256"],
        "checkpoint_published_at": manifest["published_at"],
    }


def checkpoint_exit_code(status: str) -> int:
    """Return the scheduler result for a read-only freshness status."""

    return 0 if status == "FRESH" else 2


def verify_checkpoint(c, directory: Path):
    """Return freshness status for the current operator-visible deletion head."""

    _raw, manifest = load_checkpoint(directory)
    current = export_ledger(c)
    return checkpoint_status(manifest, current)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dsn-env", required=True)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--export", type=Path)
    group.add_argument("--publish-dir", type=Path)
    group.add_argument("--verify-dir", type=Path)
    group.add_argument("--replay", type=Path)
    group.add_argument("--replay-checkpoint", type=Path)
    parser.add_argument(
        "--expected-sha256", help="Trusted latest ledger checkpoint from outside the restored backup"
    )
    parser.add_argument(
        "--expected-head-event-id",
        type=int,
        help="Trusted latest monotonic deletion event id from outside the restored backup",
    )
    parser.add_argument(
        "--fail-on-nonfresh",
        action="store_true",
        help="With --verify-dir, exit 2 when the published checkpoint is not FRESH",
    )
    args = parser.parse_args()
    if args.replay and not args.expected_sha256:
        parser.error("--replay requires --expected-sha256 from the trusted current ledger head")
    if args.replay and args.expected_head_event_id is None:
        parser.error("--replay requires --expected-head-event-id from the trusted current ledger head")
    if args.replay_checkpoint and (args.expected_sha256 or args.expected_head_event_id is not None):
        parser.error("--replay-checkpoint reads its trusted hash and head from latest.json")
    if args.fail_on_nonfresh and not args.verify_dir:
        parser.error("--fail-on-nonfresh requires --verify-dir")
    with psycopg.connect(os.environ[args.dsn_env], row_factory=dict_row) as c:
        if args.publish_dir:
            result = publish_checkpoint(args.publish_dir, export_ledger(c))
            print(
                json.dumps(
                    {
                        "ledger_sha256": result["ledger_sha256"],
                        "events": result["event_count"],
                        "head_event_id": result["head_event_id"],
                        "ledger_file": result["ledger_file"],
                        "manifest": result["manifest_path"],
                    }
                )
            )
        elif args.verify_dir:
            result = verify_checkpoint(c, args.verify_dir)
            print(json.dumps(result))
            return checkpoint_exit_code(result["status"]) if args.fail_on_nonfresh else 0
        elif args.export:
            raw = ledger_bytes(export_ledger(c))
            fd = os.open(args.export, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "wb") as output:
                output.write(raw)
            ledger = json.loads(raw)
            print(
                json.dumps(
                    {
                        "ledger_sha256": hashlib.sha256(raw).hexdigest(),
                        "events": len(ledger["events"]),
                        "head_event_id": ledger.get("head_event_id"),
                    }
                )
            )
        elif args.replay_checkpoint:
            raw, trusted = load_checkpoint(args.replay_checkpoint)
            print(json.dumps(replay_ledger(c, raw, trusted["ledger_sha256"], trusted["head_event_id"])))
        else:
            print(
                json.dumps(
                    replay_ledger(
                        c, args.replay.read_bytes(), args.expected_sha256, args.expected_head_event_id
                    )
                )
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
