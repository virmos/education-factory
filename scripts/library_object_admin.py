"""Bounded operator migration/status/cleanup repair; DSN and credentials stay in environment."""

import argparse
import json
import os
from uuid import UUID
import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from khtn.config import Settings
from khtn.library import objects
from khtn.library.retention import require_operator


def operate(dsn, settings, tenant, action, limit=25):
    if not 1 <= limit <= 100:
        raise ValueError("Batch limit must be 1..100")
    result = {"action": action, "processed": 0}
    with psycopg.connect(dsn, row_factory=dict_row) as c:
        require_operator(c)
        if action == "status":
            result["originals"] = c.execute(
                "SELECT count(*) AS total,count(*) FILTER(WHERE content IS NOT NULL) AS staged,count(*) FILTER(WHERE content IS NULL) AS remote FROM library_objects WHERE tenant_id=%s",
                (tenant,),
            ).fetchone()
            result["cleanup"] = c.execute(
                "SELECT state,count(*) AS objects,min(created_at) AS oldest FROM library_object_cleanup WHERE tenant_id=%s GROUP BY state",
                (tenant,),
            ).fetchall()
            return result
        if action == "retry-cleanup":
            result["processed"] = c.execute(
                "UPDATE library_object_cleanup SET state='PENDING',attempts=0,next_check=now(),error_code=NULL WHERE tenant_id=%s AND key IN (SELECT key FROM library_object_cleanup WHERE tenant_id=%s AND state='FAILED' ORDER BY next_check LIMIT %s) RETURNING key",
                (tenant, tenant, limit),
            ).rowcount
            return result
        if action == "stage":
            if settings.library_object_backend != "s3":
                raise ValueError("Staging remote migration requires configured s3 backend")
            rows = c.execute(
                "SELECT key FROM library_objects WHERE tenant_id=%s AND remote IS NULL ORDER BY key FOR UPDATE SKIP LOCKED LIMIT %s",
                (tenant, limit),
            ).fetchall()
            for row in rows:
                c.execute(
                    "UPDATE library_objects SET remote=%s WHERE tenant_id=%s AND key=%s",
                    (Jsonb(objects.target(c, tenant, row["key"], settings)), tenant, row["key"]),
                )
            result["processed"] = len(rows)
            return result
        ids = c.execute(
            "SELECT v.document_id,v.id FROM library_versions v JOIN library_objects o ON o.tenant_id=v.tenant_id AND o.key=v.object_key WHERE v.tenant_id=%s AND o.remote IS NOT NULL AND o.content IS NOT NULL AND v.state!='DELETED' ORDER BY v.document_id,v.id LIMIT %s",
            (tenant, limit),
        ).fetchall()
    # Stage intents must commit in an earlier action. Each transfer commits alone;
    # any failed transfer retains its staging bytes and retryable intent.
    for row in ids:
        with psycopg.connect(dsn, row_factory=dict_row) as c:
            doc = c.execute(
                "SELECT state FROM library_documents WHERE tenant_id=%s AND id=%s FOR UPDATE",
                (tenant, row["document_id"]),
            ).fetchone()
            if not doc or doc["state"] == "DELETED":
                continue
            version = c.execute(
                "SELECT * FROM library_versions WHERE tenant_id=%s AND id=%s", (tenant, row["id"])
            ).fetchone()
            objects.read(c, tenant, version, settings, promote=True)
            result["processed"] += 1
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dsn-env", required=True)
    p.add_argument("--tenant", type=UUID, required=True)
    p.add_argument("--action", choices=["status", "stage", "transfer", "retry-cleanup"], required=True)
    p.add_argument("--limit", type=int, default=25)
    a = p.parse_args()
    print(json.dumps(operate(os.environ[a.dsn_env], Settings(), a.tenant, a.action, a.limit), default=str))
