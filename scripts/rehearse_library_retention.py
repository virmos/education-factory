"""Owned PostgreSQL backup + post-backup deletion + isolated restore/replay proof."""

import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from uuid import uuid4

import httpx
import psycopg
from psycopg.rows import dict_row
from fastapi.testclient import TestClient
from khtn.config import Settings
from khtn.main import create_app
from khtn.domain.errors import DomainError
from khtn.library.retention import ledger_bytes, replay_ledger
from scripts.library_retention import load_checkpoint
from scripts.migrate import migrate
from scripts.seed_mvc import fixture_id
from scripts.rehearse_handoff_isolated import isolated_runtime, _config, _dsn
from scripts.rehearse_recovery import CONTAINER, _run, _create_database, _drop_database

ROOT = Path(__file__).resolve().parents[1]


def login(client):
    response = client.post("/api/v1/auth/demo", json={"subject": "teacher-khtn"})
    assert response.status_code == 200
    client.headers["X-CSRF-Token"] = response.json()["csrf_token"]


def mutate(client, path, body, method="post"):
    response = getattr(client, method)(path, json=body, headers={"Idempotency-Key": str(uuid4())})
    assert response.status_code in (200, 202), response.text
    return response.json()


def rehearse(output, object_store=None):
    output.mkdir(parents=True, exist_ok=True)
    evidence_path = output / "retention.json"
    if evidence_path.exists():
        raise RuntimeError("Refusing to overwrite prior evidence")
    config = _config()
    probe = subprocess.run(["docker", "inspect", CONTAINER], capture_output=True, timeout=30, check=True)
    assert (
        json.loads(probe.stdout)[0]["Config"]["Labels"].get("khtn.purpose")
        == "isolated-synthetic-development"
    )
    result = {"environment": "isolated-local-synthetic", "checks": {}, "real_provider": False}
    source = b"Density is the mass divided by the volume of a material."
    control = b"A plant uses sunlight to produce its food."
    with (
        isolated_runtime(config, import_results=False) as (origin, database),
        tempfile.TemporaryDirectory(prefix="library-restore-") as temporary,
    ):
        env = {
            **os.environ,
            "KHTN_MODE": "synthetic",
            "KHTN_DATABASE_URL": _dsn(config, database, "khtn_runtime"),
            "KHTN_IDENTITY_DATABASE_URL": _dsn(config, database, "khtn_identity"),
            "KHTN_PUBLIC_ORIGIN": origin,
        }
        worker_results = []

        def worker(kind, worker_env=None):
            process = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "khtn.library.worker",
                    "--tenant",
                    str(fixture_id("school-demo")),
                    "--kind",
                    kind,
                    "--once",
                ],
                env=worker_env or env,
                capture_output=True,
                text=True,
                timeout=60,
                check=True,
            )
            record = json.loads(process.stdout.strip().splitlines()[-1])
            worker_results.append(record)
            return record

        with httpx.Client(base_url=origin, headers={"Origin": origin}) as client:
            login(client)
            documents = []
            for title, raw in [("Delete after backup", source), ("Retained control", control)]:
                documents.append(
                    mutate(
                        client,
                        "/api/v1/library/documents",
                        {
                            "title": title,
                            "filename": "notes.txt",
                            "content_base64": base64.b64encode(raw).decode(),
                        },
                    )
                )
                assert worker("extract")["state"] == "READY"
            deleted, retained = documents
            mutate(
                client,
                "/api/v1/library/generations",
                {
                    "selections": [{"document_id": deleted["id"], "version_id": deleted["version_id"]}],
                    "settings": {"topic": "Density", "level": "8", "language": "en", "count": 1},
                },
            )
            question_id = worker("generate")["question_ids"][0]
            qpath = "/api/v1/library/questions/" + question_id
            dpath = "/api/v1/library/documents/" + deleted["id"]
            download = dpath + "/versions/" + deleted["version_id"] + "/download"
            control_download = (
                "/api/v1/library/documents/"
                + retained["id"]
                + "/versions/"
                + retained["version_id"]
                + "/download"
            )
            before_question = client.get(qpath).json()
            assert (
                before_question["validation"]["supported"]
                and before_question["citations"][0]["excerpt"] == source.decode()
            )
            object_snapshot = []
            if object_store:
                s3, bucket = object_store["client"], object_store["bucket"]
                for entry in s3.list_objects_v2(Bucket=bucket).get("Contents", []):
                    raw = s3.get_object(Bucket=bucket, Key=entry["Key"])["Body"].read()
                    digest = hashlib.sha256(raw).hexdigest()
                    snapshot_path = Path(temporary) / (digest + ".original")
                    snapshot_path.write_bytes(raw)
                    os.chmod(snapshot_path, 0o600)
                    object_snapshot.append({"key": entry["Key"], "path": snapshot_path, "sha256": digest})
                assert len(object_snapshot) == 2
            dump_path = Path(temporary) / "before-delete.dump"
            with dump_path.open("wb") as dump:
                _run(
                    [
                        "docker",
                        "exec",
                        CONTAINER,
                        "pg_dump",
                        "--format=custom",
                        "--no-owner",
                        "-U",
                        "postgres",
                        "-d",
                        database,
                    ],
                    "pg_dump",
                    stdout=dump,
                )
            result["dump_sha256"] = hashlib.sha256(dump_path.read_bytes()).hexdigest()
            d = client.get(dpath).json()["document"]
            mutate(
                client,
                dpath,
                {
                    "expected_revision": d["revision"],
                    "title": d["title"],
                    "metadata": d["metadata"],
                    "visibility": d["visibility"],
                    "shared_with": d["shared_with"],
                    "state": "DELETED",
                },
                "patch",
            )
            assert client.get(dpath).status_code == 404 and client.get(download).status_code == 404
            assert client.get(control_download).content == control
            if object_store:
                assert worker("cleanup")["state"] == "DONE"
                remaining = s3.list_objects_v2(Bucket=bucket).get("Contents", [])
                assert len(remaining) == 1
                result["checks"]["source_remote_cleanup_before_restore_control_preserved"] = True
            checkpoint_dir = Path(temporary) / "journal-checkpoint"
            checkpoint_dir.mkdir(mode=0o700)
            export_result = subprocess.run(
                [
                    sys.executable,
                    "scripts/library_retention.py",
                    "--dsn-env",
                    "KHTN_RETENTION_EXPORT_DSN",
                    "--publish-dir",
                    str(checkpoint_dir),
                ],
                env={**os.environ, "KHTN_RETENTION_EXPORT_DSN": _dsn(config, database)},
                capture_output=True,
                text=True,
                timeout=60,
                check=True,
            )
            raw_ledger, checkpoint_manifest = load_checkpoint(checkpoint_dir)
            export_summary = json.loads(export_result.stdout)
            assert export_summary["ledger_sha256"] == hashlib.sha256(raw_ledger).hexdigest()
            ledger_export = checkpoint_dir / checkpoint_manifest["ledger_file"]
            assert ledger_export.stat().st_mode & 0o777 == 0o600
            assert (checkpoint_dir / "latest.json").stat().st_mode & 0o777 == 0o600
            ledger_hash = hashlib.sha256(raw_ledger).hexdigest()
            ledger_document = json.loads(raw_ledger)
            ledger_head = ledger_document["head_event_id"]
            assert export_summary["head_event_id"] == ledger_head
            assert ledger_document["event_count"] == len(ledger_document["events"]) == 1
            assert (
                checkpoint_manifest["ledger_sha256"] == ledger_hash
                and checkpoint_manifest["head_event_id"] == ledger_head
                and checkpoint_manifest["event_count"] == 1
            )
            freshness_result = subprocess.run(
                [
                    sys.executable,
                    "scripts/library_retention.py",
                    "--dsn-env",
                    "KHTN_RETENTION_EXPORT_DSN",
                    "--verify-dir",
                    str(checkpoint_dir),
                ],
                env={**os.environ, "KHTN_RETENTION_EXPORT_DSN": _dsn(config, database)},
                capture_output=True,
                text=True,
                timeout=60,
                check=True,
            )
            freshness = json.loads(freshness_result.stdout)
            assert freshness["status"] == "FRESH", freshness
            assert freshness["current_head_event_id"] == ledger_head
            result["checks"]["checkpoint_freshness_readback"] = True
            result["checks"]["atomic_external_checkpoint_manifest_verified"] = True
            result["checks"]["live_delete_original_unavailable_control_unchanged"] = True

        restored = "khtn_library_restore_" + uuid4().hex[:16]
        recovery_start = time.perf_counter()
        _create_database(config, restored)
        try:
            # Preserve ACLs for every migrated module. migrate() repairs only
            # core grants; a --no-acl restore silently loses library permissions.
            with dump_path.open("rb") as dump:
                _run(
                    [
                        "docker",
                        "exec",
                        "-i",
                        CONTAINER,
                        "pg_restore",
                        "--exit-on-error",
                        "--no-owner",
                        "-U",
                        "postgres",
                        "--dbname",
                        restored,
                    ],
                    "pg_restore",
                    stdin=dump,
                )
            result["migrations"] = migrate(_dsn(config, restored), config)
            if object_store:
                # Restore the copied pre-deletion object snapshot as well as metadata.
                # Target remains off traffic until ledger replay and remote cleanup.
                for entry in object_snapshot:
                    raw = entry["path"].read_bytes()
                    assert hashlib.sha256(raw).hexdigest() == entry["sha256"]
                    s3.put_object(Bucket=bucket, Key=entry["key"], Body=raw)
                result["object_snapshot"] = {
                    "originals": len(object_snapshot),
                    "hashes": [e["sha256"] for e in object_snapshot],
                    "copied_and_restored": True,
                    "independent_durability_qualified": False,
                }
            settings = Settings(
                mode="synthetic",
                database_url=_dsn(config, restored, "khtn_runtime"),
                identity_database_url=_dsn(config, restored, "khtn_identity"),
            )
            # Baseline is an in-process scoped runtime against an off-traffic target.
            # No network listener is ever opened on an unreplayed restore.
            with TestClient(create_app(settings), base_url=settings.public_origin) as restored_client:
                restored_client.headers["Origin"] = settings.public_origin
                login(restored_client)
                assert restored_client.get(download).content == source
                assert restored_client.get(qpath).json()["content"] == before_question["content"]
                result["baseline"] = {
                    "older_backup_resurrects_deleted_source": True,
                    "source_sha256": hashlib.sha256(source).hexdigest(),
                    "question_content_equal_to_predelete": True,
                    "target_off_traffic": True,
                }
                # Persist the actual negative baseline before any replay step.
                (output / "baseline.json").write_text(json.dumps(result["baseline"], indent=2) + "\n")
                for invalid_raw, expected_hash, code in [
                    (raw_ledger, "0" * 64, "LEDGER_HASH_MISMATCH"),
                    (
                        ledger_bytes({**json.loads(raw_ledger), "instance_id": str(uuid4())}),
                        None,
                        "LEDGER_INSTANCE_MISMATCH",
                    ),
                ]:
                    try:
                        with psycopg.connect(_dsn(config, restored), row_factory=dict_row) as c:
                            replay_ledger(
                                c,
                                invalid_raw,
                                expected_hash or hashlib.sha256(invalid_raw).hexdigest(),
                                ledger_head,
                            )
                    except DomainError as exc:
                        assert exc.code == code
                    else:
                        raise AssertionError("Untrusted deletion ledger accepted")
                    assert restored_client.get(download).content == source
                    assert restored_client.get(control_download).content == control
                result["checks"]["wrong_hash_and_wrong_installation_rejected_without_mutation"] = True
                # Exercise the operator CLI against the isolated restored target.
                replay_env = {**os.environ, "KHTN_RETENTION_REPLAY_DSN": _dsn(config, restored)}
                for repeat in range(2):
                    replay = subprocess.run(
                        [
                            sys.executable,
                            "scripts/library_retention.py",
                            "--dsn-env",
                            "KHTN_RETENTION_REPLAY_DSN",
                            "--replay-checkpoint",
                            str(checkpoint_dir),
                        ],
                        env=replay_env,
                        capture_output=True,
                        text=True,
                        timeout=60,
                        check=True,
                    )
                    assert json.loads(replay.stdout)["replayed_documents"] == 1
                    if object_store and repeat == 0:
                        restored_env = {
                            **env,
                            "KHTN_DATABASE_URL": _dsn(config, restored, "khtn_runtime"),
                            "KHTN_IDENTITY_DATABASE_URL": _dsn(config, restored, "khtn_identity"),
                        }
                        assert worker("cleanup", restored_env)["state"] == "DONE"
                        remaining = s3.list_objects_v2(Bucket=bucket).get("Contents", [])
                        assert len(remaining) == 1
                        assert s3.get_object(Bucket=bucket, Key=remaining[0]["Key"])["Body"].read() == control
                        result["checks"][
                            "replayed_remote_delete_worker_scrubs_restored_copy_preserves_control"
                        ] = True
                    assert restored_client.get(dpath).status_code == 404
                    assert restored_client.get(download).status_code == 404
                    assert restored_client.get(control_download).content == control
                    q = restored_client.get(qpath).json()
                    assert q["content"] == {} and q["citations"] == [] and q["state"] == "STALE"
                    assert not q["validation"]["supported"]
                result["checks"][
                    "operator_replay_repeatable_original_404_question_scrubbed_control_hash_equal"
                ] = True
                result["restored_api"] = {
                    "document_status": 404,
                    "download_status": 404,
                    "question": q,
                    "control_sha256": hashlib.sha256(control).hexdigest(),
                }
            with psycopg.connect(_dsn(config, restored), row_factory=dict_row) as c:
                counts = {}
                for name, sql, params in [
                    (
                        "deleted_originals",
                        "SELECT count(*) n FROM library_objects WHERE key IN (SELECT object_key FROM library_versions WHERE document_id=%s)",
                        (deleted["id"],),
                    ),
                    (
                        "deleted_passages",
                        "SELECT count(*) n FROM library_passages WHERE version_id=%s",
                        (deleted["version_id"],),
                    ),
                    (
                        "deleted_question_revisions",
                        "SELECT count(*) n FROM library_question_revisions WHERE question_id=%s",
                        (question_id,),
                    ),
                    (
                        "source_bearing_jobs",
                        "SELECT count(*) n FROM durable_jobs WHERE kind LIKE 'LIBRARY_%%' AND (payload->>'document_id'=%s OR payload->'selections' @> %s::jsonb)",
                        (deleted["id"], json.dumps([{"document_id": deleted["id"]}])),
                    ),
                    ("deletion_events", "SELECT count(*) n FROM library_deletions", ()),
                    (
                        "control_passages",
                        "SELECT count(*) n FROM library_passages WHERE version_id=%s",
                        (retained["version_id"],),
                    ),
                ]:
                    counts[name] = c.execute(sql, params).fetchone()["n"]
                assert counts == {
                    "deleted_originals": 0,
                    "deleted_passages": 0,
                    "deleted_question_revisions": 0,
                    "source_bearing_jobs": 0,
                    "deletion_events": 1,
                    "control_passages": 1,
                }, counts
                result["parsed_storage"] = counts
                result["checks"]["all_source_storage_paths_scrubbed_control_preserved"] = True
            result["measured_recovery_seconds"] = round(time.perf_counter() - recovery_start, 3)
            result["deletions_lost_against_exported_checkpoint"] = 0
            result["measurement_scope"] = (
                "Two TXT sources, one local-extractive question, no hosted RPO/RTO claim; latest checkpoint exported synchronously after deletion"
            )
        finally:
            _drop_database(config, restored)
        result["worker_results"] = worker_results
        result["ledger_sha256"] = ledger_hash
    result["owned_databases_dropped"] = True
    result["pass"] = all(result["checks"].values())
    result["limitations"] = [
        "Synthetic local PostgreSQL rehearsal only",
        "Latest ledger and trusted head must survive outside backup failure domain",
        "No hosted storage retention or real provider qualification",
    ]
    evidence_path.write_text(json.dumps(result, indent=2, default=str) + "\n")
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--local", action="store_true", required=True)
    p.add_argument("--evidence-dir", type=Path, required=True)
    p.add_argument("--s3-fixture", action="store_true")
    args = p.parse_args()
    from contextlib import nullcontext
    from scripts.library_object_fixture import object_fixture

    with object_fixture() if args.s3_fixture else nullcontext(None) as object_store:
        if object_store:
            os.environ.update(object_store["environment"])
        print(json.dumps(rehearse(args.evidence_dir, object_store), indent=2, default=str))
