"""Committed staging, verified immutable remote copies, and durable deletion repair."""

import base64
import hashlib
from uuid import UUID
import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from psycopg.types.json import Jsonb
from khtn.domain.errors import DomainError, require


def target(c, tenant_id, key, settings):
    if settings is None or settings.library_object_backend == "postgres":
        return None
    return {
        "endpoint": settings.library_s3_endpoint,
        "bucket": settings.library_s3_bucket,
        "region": settings.library_s3_region,
        "key": remote_key(c, tenant_id, key),
    }


def remote_key(c, tenant_id, key):
    instance = c.execute("SELECT instance_id FROM library_recovery_identity WHERE singleton").fetchone()[
        "instance_id"
    ]
    return f"{instance}/{UUID(str(tenant_id))}/{key}"


def client(remote, settings):
    require(
        settings is not None
        and all(remote[k] == getattr(settings, "library_s3_" + k) for k in ("endpoint", "bucket", "region")),
        "STORAGE_CONFIG_MISMATCH",
        "Object store configuration differs from the recorded source location.",
        503,
    )
    return boto3.client(
        "s3",
        endpoint_url=remote["endpoint"] or None,
        region_name=remote["region"],
        aws_access_key_id=settings.library_s3_access_key.get_secret_value(),
        aws_secret_access_key=settings.library_s3_secret_key.get_secret_value(),
        config=Config(
            connect_timeout=3,
            read_timeout=15,
            retries={"total_max_attempts": 1},
            s3={"addressing_style": "path"},
        ),
    )


def failure(exc):
    # SDK errors can contain endpoints or signed request details: expose only a code.
    return DomainError(
        "OBJECT_STORE_UNAVAILABLE", "Original storage is unavailable; retry the operation.", 503
    )


def verify(raw, digest, size):
    require(
        len(raw) == size and hashlib.sha256(raw).hexdigest() == digest,
        "CONTENT_HASH_MISMATCH",
        "Original bytes differ from their recorded source hash.",
        409,
    )
    return raw


def remote_read(remote, settings, digest, size):
    try:
        response = client(remote, settings).get_object(Bucket=remote["bucket"], Key=remote["key"])
        stream = response["Body"]
        try:
            raw = stream.read(size + 1)
        finally:
            stream.close()
        return verify(raw, digest, size)
    except (BotoCoreError, ClientError, OSError) as exc:
        raise failure(exc) from None


def unversioned(s3, remote):
    # Immutable application versions already have distinct keys. A dedicated active
    # bucket must not retain hidden versions after DeleteObject. Backups are separate.
    require(
        s3.get_bucket_versioning(Bucket=remote["bucket"]).get("Status") not in {"Enabled", "Suspended"},
        "OBJECT_BUCKET_VERSIONING",
        "Active originals require an unversioned bucket; configure backup retention separately.",
        503,
    )


def put_verified(remote, settings, raw, digest):
    try:
        s3 = client(remote, settings)
        unversioned(s3, remote)
        try:
            s3.put_object(
                Bucket=remote["bucket"],
                Key=remote["key"],
                Body=raw,
                IfNoneMatch="*",
                ChecksumSHA256=base64.b64encode(bytes.fromhex(digest)).decode(),
                ContentType="application/octet-stream",
                CacheControl="no-store",
            )
        except ClientError as exc:
            if exc.response["ResponseMetadata"]["HTTPStatusCode"] != 412:
                raise
        # Read bytes, never infer content integrity from ETag or user metadata.
        remote_read(remote, settings, digest, len(raw))
    except (BotoCoreError, ClientError, OSError) as exc:
        raise failure(exc) from None


def stage(c, tenant_id, key, raw, settings=None):
    remote = target(c, tenant_id, key, settings)
    c.execute(
        "INSERT INTO library_objects(tenant_id,key,content,remote) VALUES(%s,%s,%s,%s)",
        (tenant_id, key, raw, Jsonb(remote) if remote else None),
    )


def read(c, tenant_id, version, settings, *, promote=False):
    row = c.execute(
        "SELECT content,remote FROM library_objects WHERE tenant_id=%s AND key=%s"
        + (" FOR UPDATE" if promote else ""),
        (tenant_id, version["object_key"]),
    ).fetchone()
    require(row, "NOT_FOUND", "Original is no longer available.", 404)
    if row["remote"]:
        require(
            row["remote"].get("key") == remote_key(c, tenant_id, version["object_key"]),
            "OBJECT_SCOPE_MISMATCH",
            "Remote object does not match its school and immutable version.",
            409,
        )
    if row["content"] is not None:
        raw = verify(bytes(row["content"]), version["sha256"], version["byte_size"])
        if promote and row["remote"]:
            # The intent is already committed by upload. Holding its row lock means
            # delete either queues cleanup after this handoff or wins before it.
            put_verified(row["remote"], settings, raw, version["sha256"])
            c.execute(
                "UPDATE library_objects SET content=NULL WHERE tenant_id=%s AND key=%s",
                (tenant_id, version["object_key"]),
            )
        return raw
    return remote_read(row["remote"], settings, version["sha256"], version["byte_size"])


def remove(c, tenant_id, document_id):
    rows = c.execute(
        "SELECT key,remote FROM library_objects WHERE tenant_id=%s AND key IN "
        "(SELECT object_key FROM library_versions WHERE tenant_id=%s AND document_id=%s) FOR UPDATE",
        (tenant_id, tenant_id, document_id),
    ).fetchall()
    for row in rows:
        if row["remote"]:
            # Include staged intents: a timed-out PUT may have succeeded remotely.
            c.execute(
                "INSERT INTO library_object_cleanup(tenant_id,key,remote) VALUES(%s,%s,%s) ON CONFLICT DO NOTHING",
                (tenant_id, row["key"], Jsonb(row["remote"])),
            )
    c.execute(
        "DELETE FROM library_objects WHERE tenant_id=%s AND key IN "
        "(SELECT object_key FROM library_versions WHERE tenant_id=%s AND document_id=%s)",
        (tenant_id, tenant_id, document_id),
    )


def cleanup_once(db, settings, tenant):
    from khtn.library.worker import worker_actor

    with db.transaction(worker_actor(tenant)) as c:
        row = c.execute(
            "SELECT * FROM library_object_cleanup WHERE tenant_id=%s AND state!='FAILED' AND next_check<=now() "
            "ORDER BY (state='PENDING') DESC,next_check,key FOR UPDATE SKIP LOCKED LIMIT 1",
            (tenant,),
        ).fetchone()
        if not row:
            return None
        try:
            remote = row["remote"]
            require(
                remote.get("key") == remote_key(c, tenant, row["key"]),
                "OBJECT_SCOPE_MISMATCH",
                "Cleanup target differs from its recorded school and version.",
                409,
            )
            s3 = client(remote, settings)
            unversioned(s3, remote)
            s3.delete_object(Bucket=remote["bucket"], Key=remote["key"])
            try:
                s3.head_object(Bucket=remote["bucket"], Key=remote["key"])
            except ClientError as exc:
                if exc.response["ResponseMetadata"]["HTTPStatusCode"] != 404:
                    raise
            else:
                raise DomainError("OBJECT_DELETE_NOT_VISIBLE", "Remote original still exists.", 503)
            # Recheck daily to remove a late completion of an uncertain in-flight PUT.
            # Keep the content-free cleanup intent for the lifetime of its tombstone.
            c.execute(
                "UPDATE library_object_cleanup SET state='DONE',attempts=0,error_code=NULL,checked_at=now(),next_check=now()+interval '1 day' WHERE tenant_id=%s AND key=%s",
                (tenant, row["key"]),
            )
            return {"state": "DONE", "key": row["key"]}
        except (DomainError, BotoCoreError, ClientError, OSError) as exc:
            attempt = row["attempts"] + 1
            code = exc.code if isinstance(exc, DomainError) else "OBJECT_STORE_UNAVAILABLE"
            state = "FAILED" if attempt >= 5 else "PENDING"
            c.execute(
                "UPDATE library_object_cleanup SET state=%s,attempts=%s,error_code=%s,checked_at=now(),next_check=now()+%s*interval '1 second' WHERE tenant_id=%s AND key=%s",
                (state, attempt, code, min(3600, 30 * 2**attempt), tenant, row["key"]),
            )
            return {"state": state, "error_code": code, "attempts": attempt}
