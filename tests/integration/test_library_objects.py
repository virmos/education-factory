"""Actual object-service handoff, retries, isolation and deletion repair."""

import hashlib
import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
import pytest
from scripts.library_object_fixture import object_fixture
from scripts.seed_mvc import fixture_id
from khtn.library import objects
from khtn.domain.errors import DomainError
from .conftest import login
from .test_teacher_library import upload, process, mutate, change_body


def test_remote_handoff_rollback_hash_failures_and_durable_deletion(pg_app, monkeypatch):
    client, app, dsn = pg_app
    login(client)
    with object_fixture() as fixture:
        settings = app.state.settings
        for name, value in fixture["environment"].items():
            field = name.removeprefix("KHTN_").lower()
            from pydantic import SecretStr

            setattr(
                settings, field, SecretStr(value) if field.endswith(("access_key", "secret_key")) else value
            )
        original = b"Density is the mass divided by the volume of a material."
        d = upload(client, original.decode()).json()
        control = upload(client, "A plant uses sunlight to produce its food.").json()
        path = "/api/v1/library/documents/" + d["id"]
        download = path + "/versions/" + d["version_id"] + "/download"
        s3, bucket = fixture["client"], fixture["bucket"]
        with psycopg.connect(dsn, row_factory=dict_row) as c:
            staged = c.execute("SELECT * FROM library_objects ORDER BY key").fetchall()
            assert len(staged) == 2 and all(r["content"] and r["remote"] for r in staged)
        assert s3.list_objects_v2(Bucket=bucket).get("KeyCount", 0) == 0
        assert client.get(download).content == original
        assert process(app)["state"] == "READY"
        assert process(app)["state"] == "READY"
        with psycopg.connect(dsn, row_factory=dict_row) as c:
            row = c.execute(
                "SELECT o.* FROM library_objects o JOIN library_versions v ON v.tenant_id=o.tenant_id AND v.object_key=o.key WHERE v.id=%s",
                (d["version_id"],),
            ).fetchone()
            assert row["content"] is None
        key = row["remote"]["key"]
        assert client.get(download).content == original
        assert s3.get_object(Bucket=bucket, Key=key)["Body"].read() == original
        login(client, "teacher-math")
        assert client.get(download).status_code == 404
        login(client, "control-teacher")
        assert client.get(download).status_code == 404
        login(client)
        with psycopg.connect(dsn) as c:
            c.execute(
                "UPDATE library_objects SET remote=jsonb_set(remote,'{key}',to_jsonb(%s::text)) WHERE key=%s",
                ("foreign-school/foreign-version", row["key"]),
            )
        assert client.get(download).json()["error"]["code"] == "OBJECT_SCOPE_MISMATCH"
        with psycopg.connect(dsn) as c:
            c.execute(
                "UPDATE library_objects SET remote=jsonb_set(remote,'{key}',to_jsonb(%s::text)) WHERE key=%s",
                (key, row["key"]),
            )
        # A remote corruption must fail on actual bytes, not an ETag/header claim.
        s3.put_object(Bucket=bucket, Key=key, Body=b"wrong original")
        bad = client.get(download)
        assert bad.status_code == 409 and bad.json()["error"]["code"] == "CONTENT_HASH_MISMATCH"
        s3.put_object(Bucket=bucket, Key=key, Body=original)
        # Deliberately change configured bucket: recorded location must not be rebound.
        settings.library_s3_bucket = "other-bucket"
        assert client.get(download).status_code == 503
        settings.library_s3_bucket = bucket
        # A successful PUT followed by lost acknowledgement must retain staging.
        pending = upload(client, "Density has units of mass per volume.").json()
        real_put = objects.put_verified

        def uncertain(*args):
            real_put(*args)
            raise DomainError("OBJECT_STORE_UNAVAILABLE", "Injected lost acknowledgment.", 503)

        monkeypatch.setattr(objects, "put_verified", uncertain)
        assert process(app)["state"] == "RETRY"
        with psycopg.connect(dsn) as c:
            assert c.execute(
                "SELECT content IS NOT NULL FROM library_objects o JOIN library_versions v ON v.tenant_id=o.tenant_id AND v.object_key=o.key WHERE v.id=%s",
                (pending["version_id"],),
            ).fetchone()[0]
            c.execute("UPDATE durable_jobs SET available_at=now() WHERE state='RETRY'")
        monkeypatch.setattr(objects, "put_verified", real_put)
        assert process(app)["state"] == "READY"  # conditional PUT412 + exact GET is safe retry
        # Delete commits while remote store rejects cleanup. Intent remains retryable.
        mutate(client, path, change_body(client.get(path).json(), state="DELETED"), "patch")
        assert client.get(download).status_code == 404
        settings.library_s3_bucket = "other-bucket"
        cleanup = objects.cleanup_once(app.state.db, settings, fixture_id("school-demo"))
        assert cleanup["state"] == "PENDING" and cleanup["error_code"] == "STORAGE_CONFIG_MISMATCH"
        assert s3.get_object(Bucket=bucket, Key=key)["Body"].read() == original
        settings.library_s3_bucket = bucket
        with psycopg.connect(dsn) as c:
            c.execute("UPDATE library_object_cleanup SET next_check=now()")
        assert objects.cleanup_once(app.state.db, settings, fixture_id("school-demo"))["state"] == "DONE"
        from botocore.exceptions import ClientError

        with pytest.raises(ClientError):
            s3.head_object(Bucket=bucket, Key=key)
        # Late completion of an uncertain upload is caught by persistent recheck.
        s3.put_object(Bucket=bucket, Key=key, Body=original)
        with psycopg.connect(dsn) as c:
            c.execute("UPDATE library_object_cleanup SET next_check=now()")
        assert objects.cleanup_once(app.state.db, settings, fixture_id("school-demo"))["state"] == "DONE"
        with pytest.raises(ClientError):
            s3.head_object(Bucket=bucket, Key=key)
        control_path = (
            "/api/v1/library/documents/" + control["id"] + "/versions/" + control["version_id"] + "/download"
        )
        assert client.get(control_path).content == b"A plant uses sunlight to produce its food."
        # Active bucket versioning cannot silently retain hidden deleted originals.
        s3.put_bucket_versioning(Bucket=bucket, VersioningConfiguration={"Status": "Enabled"})
        with pytest.raises(DomainError) as caught:
            objects.put_verified(row["remote"], settings, original, hashlib.sha256(original).hexdigest())
        assert caught.value.code == "OBJECT_BUCKET_VERSIONING"


def test_replacement_versions_are_all_handed_off_and_cleaned(pg_app):
    """Deleting a replaced document must scrub every immutable remote version."""

    client, app, _dsn = pg_app
    login(client)
    with object_fixture() as fixture:
        settings = app.state.settings
        for name, value in fixture["environment"].items():
            field = name.removeprefix("KHTN_").lower()
            from pydantic import SecretStr

            setattr(
                settings,
                field,
                SecretStr(value) if field.endswith(("access_key", "secret_key")) else value,
            )

        first = upload(client, "Density is mass divided by volume.").json()
        assert process(app)["state"] == "READY"
        path = "/api/v1/library/documents/" + first["id"]
        detail = client.get(path).json()
        second = upload(
            client,
            "Density is a measurable physical property of matter.",
            replace_document_id=first["id"],
            expected_revision=detail["document"]["revision"],
        )
        assert second.status_code == 202, second.text
        assert process(app)["state"] == "READY"

        with psycopg.connect(_dsn, row_factory=dict_row) as c:
            versions = c.execute(
                "SELECT v.number,v.object_key,o.remote,o.content FROM library_versions v "
                "JOIN library_objects o ON o.tenant_id=v.tenant_id AND o.key=v.object_key "
                "WHERE v.document_id=%s ORDER BY v.number",
                (first["id"],),
            ).fetchall()
        assert len(versions) == 2
        assert [row["number"] for row in versions] == [1, 2]
        assert len({row["object_key"] for row in versions}) == 2
        assert all(row["remote"] and row["content"] is None for row in versions)
        assert fixture["client"].list_objects_v2(Bucket=fixture["bucket"])["KeyCount"] == 2

        deleted = mutate(client, path, change_body(client.get(path).json(), state="DELETED"), "patch")
        assert deleted.status_code == 200, deleted.text
        assert client.get(path).status_code == 404
        tenant = fixture_id("school-demo")
        for _ in range(3):
            result = objects.cleanup_once(app.state.db, settings, tenant)
            if result is None:
                break
        with psycopg.connect(_dsn, row_factory=dict_row) as c:
            cleanup = c.execute(
                "SELECT key,state FROM library_object_cleanup WHERE tenant_id=%s ORDER BY key",
                (tenant,),
            ).fetchall()
        assert len(cleanup) == 2 and all(row["state"] == "DONE" for row in cleanup)
        assert fixture["client"].list_objects_v2(Bucket=fixture["bucket"])["KeyCount"] == 0


def test_existing_original_migration_and_failed_cleanup_repair(pg_app):
    from pydantic import SecretStr
    from scripts.library_object_admin import operate
    from khtn.config import Settings

    client, app, dsn = pg_app
    login(client)
    original = "Density is the mass divided by the volume of a material."
    doc = upload(client, original).json()
    assert process(app)["state"] == "READY"
    tenant = fixture_id("school-demo")
    with object_fixture() as fixture:
        updates = {k.removeprefix("KHTN_").lower(): v for k, v in fixture["environment"].items()}
        settings = Settings(**{**app.state.settings.model_dump(), **updates})
        assert operate(dsn, settings, tenant, "status")["originals"] == {"total": 1, "staged": 1, "remote": 0}
        assert operate(dsn, settings, tenant, "stage")["processed"] == 1
        # Stage is an independently committed, durable intent; restart can transfer.
        with psycopg.connect(dsn) as c:
            assert c.execute(
                "SELECT content IS NOT NULL AND remote IS NOT NULL FROM library_objects"
            ).fetchone()[0]
        assert operate(dsn, settings, tenant, "transfer")["processed"] == 1
        assert operate(dsn, settings, tenant, "transfer")["processed"] == 0
        assert operate(dsn, settings, tenant, "status")["originals"] == {"total": 1, "staged": 0, "remote": 1}
        for field in updates:
            setattr(app.state.settings, field, getattr(settings, field))
        path = "/api/v1/library/documents/" + doc["id"]
        assert client.get(path + "/versions/" + doc["version_id"] + "/download").content == original.encode()
        mutate(client, path, change_body(client.get(path).json(), state="DELETED"), "patch")
        settings.library_s3_secret_key = SecretStr("intentionally-invalid")
        for attempt in range(1, 6):
            with psycopg.connect(dsn) as c:
                c.execute("UPDATE library_object_cleanup SET next_check=now()")
            r = objects.cleanup_once(app.state.db, settings, tenant)
            assert r["attempts"] == attempt
        assert r["state"] == "FAILED"
        assert objects.cleanup_once(app.state.db, settings, tenant) is None
        assert operate(dsn, settings, tenant, "status")["cleanup"][0]["state"] == "FAILED"
        settings.library_s3_secret_key = SecretStr(updates["library_s3_secret_key"])
        assert operate(dsn, settings, tenant, "retry-cleanup")["processed"] == 1
        assert objects.cleanup_once(app.state.db, settings, tenant)["state"] == "DONE"
        assert fixture["client"].list_objects_v2(Bucket=fixture["bucket"]).get("KeyCount", 0) == 0


def test_cleanup_prioritizes_pending_delete_over_done_recheck(pg_app, monkeypatch):
    """A fresh deletion intent must run before a routine tombstone recheck."""

    _client, app, dsn = pg_app
    tenant = fixture_id("school-demo")
    with psycopg.connect(dsn, row_factory=dict_row) as c:
        instance = c.execute("SELECT instance_id FROM library_recovery_identity WHERE singleton").fetchone()[
            "instance_id"
        ]
        c.execute("DELETE FROM library_object_cleanup WHERE tenant_id=%s", (tenant,))
        for key, state in (("a-routine-recheck", "DONE"), ("z-new-delete", "PENDING")):
            c.execute(
                "INSERT INTO library_object_cleanup(tenant_id,key,remote,state,next_check) VALUES(%s,%s,%s,%s,now())",
                (
                    tenant,
                    key,
                    Jsonb(
                        {
                            "endpoint": "http://object-store.invalid",
                            "bucket": "library",
                            "region": "us-east-1",
                            "key": f"{instance}/{tenant}/{key}",
                        }
                    ),
                    state,
                ),
            )

    from botocore.exceptions import ClientError

    class GoneObjectStore:
        def get_bucket_versioning(self, **_kwargs):
            return {}

        def delete_object(self, **_kwargs):
            return {}

        def head_object(self, **_kwargs):
            raise ClientError(
                {"Error": {"Code": "404"}, "ResponseMetadata": {"HTTPStatusCode": 404}},
                "HeadObject",
            )

    monkeypatch.setattr(objects, "client", lambda _remote, _settings: GoneObjectStore())
    result = objects.cleanup_once(app.state.db, app.state.settings, tenant)
    assert result == {"state": "DONE", "key": "z-new-delete"}


def test_daily_generation_quota_uses_utc_boundary(pg_app):
    """Daily generation accounting must not move with a database session timezone."""

    _client, app, dsn = pg_app
    from uuid import UUID
    from khtn.domain.scope import Principal
    from khtn.library import service

    tenant = fixture_id("school-demo")
    actor = Principal(tenant, fixture_id("school-demo:teacher-khtn"), UUID(int=0), "", "", "test")
    with psycopg.connect(dsn) as c:
        c.execute(
            "INSERT INTO library_policy(tenant_id,daily_generation_limit) VALUES(%s,1) "
            "ON CONFLICT (tenant_id) DO UPDATE SET daily_generation_limit=1",
            (tenant,),
        )
        c.execute(
            "INSERT INTO durable_jobs(tenant_id,id,actor_id,class_id,kind,payload,state,created_at) "
            "VALUES(%s,gen_random_uuid(),%s,NULL,'LIBRARY_GENERATE','{}','READY',"
            "(date_trunc('day',now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC')-interval '1 second')",
            (tenant, actor.user_id),
        )
    with app.state.db.transaction(actor) as c:
        c.execute("SET LOCAL TIME ZONE 'Pacific/Kiritimati'")
        assert service.quota(c, actor, "LIBRARY_GENERATE")["daily_generation_limit"] == 1
