"""Short leased transactions; stale workers cannot publish after losing a lease."""

from uuid import uuid4
from psycopg.types.json import Jsonb
from khtn.domain.errors import require

ACTIVE_STATES = {"QUEUED", "RUNNING", "RETRY"}
RESUMABLE_STATES = {"CANCELLED", "FAILED", "BLOCKED"}
MAX_ATTEMPTS = 5


def enqueue(c, actor, class_id, kind, payload):
    job = uuid4()
    c.execute(
        "INSERT INTO durable_jobs(tenant_id,id,actor_id,class_id,kind,payload) VALUES(%s,%s,%s,%s,%s,%s)",
        (actor.tenant_id, job, actor.user_id, class_id, kind, Jsonb(payload)),
    )
    return {"id": str(job), "state": "QUEUED"}


def claim(c, tenant_id, kinds=None, max_attempts=MAX_ATTEMPTS):
    kinds = kinds or ["EXPORT"]
    c.execute(
        """UPDATE durable_jobs SET state='FAILED',error_code='LEASE_EXHAUSTED',lease_token=NULL,lease_until=NULL,updated_at=now()
      WHERE tenant_id=%s AND kind=ANY(%s) AND attempts>=%s
      AND (state='RETRY' OR (state='RUNNING' AND lease_until<now()))""",
        (tenant_id, kinds, max_attempts),
    )
    job = c.execute(
        """SELECT * FROM durable_jobs WHERE tenant_id=%s AND kind=ANY(%s) AND attempts<%s
       AND ((state IN ('QUEUED','RETRY') AND available_at<=now()) OR (state='RUNNING' AND lease_until<now()))
       ORDER BY created_at,id FOR UPDATE SKIP LOCKED LIMIT 1""",
        (tenant_id, kinds, max_attempts),
    ).fetchone()
    if not job:
        return None
    return c.execute(
        """UPDATE durable_jobs SET state='RUNNING',attempts=attempts+1,lease_token=%s,
       lease_until=now()+interval '120 seconds',updated_at=now(),error_code=NULL,
       metrics=metrics || jsonb_build_object('last_claim_at',now(),'queue_wait_ms',extract(epoch FROM (now()-created_at))*1000) WHERE tenant_id=%s AND id=%s RETURNING *""",
        (uuid4(), tenant_id, job["id"]),
    ).fetchone()


def cancel(c, tenant_id, job_id):
    current = c.execute(
        "SELECT * FROM durable_jobs WHERE tenant_id=%s AND id=%s FOR UPDATE", (tenant_id, job_id)
    ).fetchone()
    require(current is not None, "NOT_FOUND", "Không tìm thấy tác vụ.", 404)
    require(current["state"] in ACTIVE_STATES, "JOB_STATE", "Tác vụ đã kết thúc; không thể hủy.", 409)
    return c.execute(
        """UPDATE durable_jobs SET state='CANCELLED',lease_token=NULL,lease_until=NULL,updated_at=now()
       WHERE tenant_id=%s AND id=%s RETURNING *""",
        (tenant_id, job_id),
    ).fetchone()


def restore(c, tenant_id, job_id):
    current = c.execute(
        "SELECT * FROM durable_jobs WHERE tenant_id=%s AND id=%s FOR UPDATE", (tenant_id, job_id)
    ).fetchone()
    require(current is not None, "NOT_FOUND", "Không tìm thấy tác vụ.", 404)
    require(current["state"] in RESUMABLE_STATES, "JOB_STATE",
            "Chỉ có thể khôi phục tác vụ đã hủy hoặc thất bại.", 409)
    return c.execute(
        """UPDATE durable_jobs SET state='QUEUED',attempts=0,error_code=NULL,lease_token=NULL,
       lease_until=NULL,available_at=now(),updated_at=now() WHERE tenant_id=%s AND id=%s RETURNING *""",
        (tenant_id, job_id),
    ).fetchone()


def fence(c, job):
    current = c.execute(
        "SELECT * FROM durable_jobs WHERE tenant_id=%s AND id=%s FOR UPDATE", (job["tenant_id"], job["id"])
    ).fetchone()
    require(
        current
        and current["state"] == "RUNNING"
        and current["lease_token"] == job["lease_token"]
        and c.execute("SELECT %s>now() AS valid", (current["lease_until"],)).fetchone()["valid"],
        "LEASE_LOST",
        "Tác vụ đã được giao lại; kết quả cũ không được công bố.",
        409,
    )
    return current


def finish(c, job, state, error_code=None, result_id=None):
    fence(c, job)
    c.execute(
        """UPDATE durable_jobs SET state=%s,error_code=%s,result_id=%s,lease_until=NULL,lease_token=NULL,
      available_at=now()+(%s * interval '1 second'),updated_at=now() WHERE tenant_id=%s AND id=%s""",
        (state, error_code, result_id, min(2 ** job["attempts"], 60), job["tenant_id"], job["id"]),
    )
