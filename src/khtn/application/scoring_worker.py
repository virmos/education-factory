"""Durable proposal drafts on the existing queue, with no grade publication."""

from uuid import UUID

from khtn.application.scoring_gateway import exchange_packet
from khtn.application.scoring_packets import _authorized_packet, read_packet
from khtn.application.scoring_validation import validate_attempt
from khtn.domain.errors import DomainError, require
from khtn.domain.scope import Principal
from khtn.domain.scoring_proposals import routing_plan
from khtn.persistence import jobs


def _actor(tenant, user=UUID(int=0)):
    return Principal(tenant, user, UUID(int=0), "", "", "worker")


def _deadline(c, tenant_id, packet_id):
    row = c.execute(
        """SELECT clock_timestamp()<created_at+interval '120 seconds' AS valid
        FROM ai_scoring_packets WHERE tenant_id=%s AND id=%s""",
        (tenant_id, packet_id),
    ).fetchone()
    require(
        row is not None and row["valid"], "SCORING_DEADLINE_EXCEEDED", "Tác vụ chấm đã hết thời hạn.", 409
    )


def enqueue_proposal(c, actor, packet_id):
    record = _authorized_packet(c, actor, packet_id, "instruct")
    routing_plan(record["packet"]["rubric"])
    c.execute(
        "SELECT pg_advisory_xact_lock(hashtextextended(%s, 9012))",
        (str(actor.tenant_id) + ":" + str(record["id"]) + ":" + str(actor.user_id),),
    )
    existing = c.execute(
        """SELECT j.id,j.state FROM ai_scoring_job_inputs i
        JOIN durable_jobs j ON j.tenant_id=i.tenant_id AND j.id=i.job_id
        WHERE i.tenant_id=%s AND i.packet_id=%s AND i.actor_id=%s""",
        (actor.tenant_id, record["id"], actor.user_id),
    ).fetchone()
    if existing:
        return {"id": str(existing["id"]), "state": existing["state"]}
    job = jobs.enqueue(
        c, actor, UUID(record["packet"]["class_id"]), "SCORING_PROPOSAL", {"packet_id": str(record["id"])}
    )
    c.execute(
        "INSERT INTO ai_scoring_job_inputs(tenant_id,job_id,packet_id,actor_id) VALUES(%s,%s,%s,%s)",
        (actor.tenant_id, UUID(job["id"]), record["id"], actor.user_id),
    )
    return job


def run_proposal_once(db, settings, tenant_id, *, transport=None):
    with db.transaction(_actor(tenant_id)) as c:
        job = jobs.claim(c, tenant_id, ["SCORING_PROPOSAL"])
    if not job:
        return None
    actor = _actor(tenant_id, job["actor_id"])
    try:
        with db.transaction(actor) as c:
            jobs.fence(c, job)
            binding = c.execute(
                "SELECT * FROM ai_scoring_job_inputs WHERE tenant_id=%s AND job_id=%s", (tenant_id, job["id"])
            ).fetchone()
            require(
                binding is not None and binding["actor_id"] == actor.user_id,
                "SCORING_JOB_INPUT_MISSING",
                "Thiếu gói dữ liệu tác vụ.",
                409,
            )
            record = read_packet(c, actor, binding["packet_id"])
            _deadline(c, tenant_id, binding["packet_id"])
            attempts = record["attempts"]
            # A committed provider response survives an interrupted worker. An
            # unknown execution is settled for review, not silently repeated.
            if attempts:
                attempt_id = attempts[-1]["id"]
                require(
                    attempts[-1]["response_sha256"] is not None,
                    "SCORING_EXECUTION_UNKNOWN",
                    "Chưa xác định được kết quả lượt chấm.",
                    409,
                )
            else:
                attempt_id = None
        if attempt_id is None:
            response = exchange_packet(
                db, actor, binding["packet_id"], settings, transport=transport, job=job
            )
            attempt_id = response["attempt_id"]
        with db.transaction(actor) as c:
            jobs.fence(c, job)
            _deadline(c, tenant_id, binding["packet_id"])
            result = validate_attempt(c, actor, attempt_id)
            jobs.finish(c, job, "READY", result_id=UUID(attempt_id))
        return {
            "id": str(job["id"]),
            "state": "READY",
            "proposal_state": result["composition"]["state"],
            "attempt_id": attempt_id,
        }
    except Exception as exc:
        code = exc.code if isinstance(exc, DomainError) else "SCORING_WORKER_ERROR"
        if code == "LEASE_LOST":
            return {"id": str(job["id"]), "state": "LEASE_LOST"}
        state = "BLOCKED" if isinstance(exc, DomainError) else "RETRY" if job["attempts"] < 5 else "FAILED"
        try:
            with db.transaction(actor) as c:
                jobs.finish(c, job, state, error_code=code)
        except DomainError as fence_error:
            if fence_error.code != "LEASE_LOST":
                raise
            return {"id": str(job["id"]), "state": "LEASE_LOST"}
        return {"id": str(job["id"]), "state": state, "error_code": code}
