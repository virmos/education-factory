"""Content-free durable receipts for every dispatched model call, including failures."""

from contextlib import contextmanager
from contextvars import ContextVar
from decimal import Decimal
import hashlib
import json
import time
from uuid import uuid4
from psycopg.types.json import Jsonb
from khtn.persistence import jobs

CURRENT = ContextVar("library_provider_accounting", default=None)


@contextmanager
def session(db, actor, job):
    token = CURRENT.set((db, actor, job))
    try:
        yield
    finally:
        CURRENT.reset(token)


def begin(settings, payload):
    context = CURRENT.get()
    if context is None:
        return None  # Standalone adapter tests; runtime workers always bind a session.
    db, actor, job = context
    raw = json.dumps(payload, ensure_ascii=False).encode()
    call_id = uuid4()
    model = payload["model"]
    price = settings.library_provider_rates.get(model)
    rates = price.model_dump(mode="json") if price else None
    operation = payload.get("operation")
    if settings.library_provider_protocol == "openai_responses":
        operation = json.loads(payload["input"][0]["content"][0]["text"])["operation"]
    with db.transaction(actor) as c:
        jobs.fence(c, job)
        decision = c.execute(
            "SELECT admit_library_provider(%s,%s,%s,%s) AS decision",
            (settings.library_provider_pool, job["id"], job["lease_token"], call_id),
        ).fetchone()["decision"]
        if decision["allowed"]:
            c.execute(
                "INSERT INTO library_provider_calls(tenant_id,id,job_id,actor_id,attempt,operation,protocol,model,request_bytes,request_sha256,rates) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                (
                    actor.tenant_id,
                    call_id,
                    job["id"],
                    actor.user_id,
                    job["attempts"],
                    operation,
                    settings.library_provider_protocol,
                    model,
                    len(raw),
                    hashlib.sha256(raw).hexdigest(),
                    Jsonb(rates) if rates else None,
                ),
            )
    if not decision["allowed"]:
        from khtn.library.admission import CapacityWait
        from khtn.domain.errors import DomainError

        if decision["retry_after"]:
            raise CapacityWait(decision["code"], decision["retry_after"])
        raise DomainError(decision["code"], "Không thể cấp hạn mức AI; kiểm tra cấu hình hoặc tác vụ.", 409)
    return {
        "context": context,
        "id": call_id,
        "model": model,
        "protocol": settings.library_provider_protocol,
        "rates": rates,
        "started": time.monotonic(),
    }


def finish(receipt, decoded, status, error_code, response_bytes):
    if receipt is None:
        return
    native = receipt["protocol"] == "openai_responses"
    reported_model = None
    usage = None
    if isinstance(decoded, dict):
        reported_model = decoded.get("model" if native else "model_version")
        usage = decoded.get("usage") if native else decoded
    known = isinstance(usage, dict) and all(
        type(usage.get(k)) is int and 0 <= usage[k] <= 1000000000 for k in ("input_tokens", "output_tokens")
    )
    input_tokens, output_tokens = (usage["input_tokens"], usage["output_tokens"]) if known else (None, None)
    if not isinstance(reported_model, str) or len(reported_model) > 200:
        reported_model = None
    cost = None
    rates = receipt["rates"]
    if known and rates and reported_model == receipt["model"]:
        cost = (
            Decimal(input_tokens) * Decimal(rates["input_per_million"])
            + Decimal(output_tokens) * Decimal(rates["output_per_million"])
        ) / Decimal(1000000)
    db, actor, job = receipt["context"]
    # Deliberately independent of publication/lease: work may be cancelled or its
    # sources revoked while the provider is processing, but its usage still occurred.
    with db.transaction(actor) as c:
        # Serialise the aggregate projection with another late/overlapping receipt.
        c.execute(
            "SELECT id FROM durable_jobs WHERE tenant_id=%s AND id=%s FOR UPDATE",
            (actor.tenant_id, job["id"]),
        )
        updated = c.execute(
            "UPDATE library_provider_calls SET state=%s,finished_at=clock_timestamp(),http_status=%s,error_code=%s,response_bytes=%s,elapsed_ms=%s,reported_model=%s,input_tokens=%s,output_tokens=%s,estimated_cost=%s WHERE tenant_id=%s AND id=%s AND state='DISPATCHED' RETURNING id",
            (
                "REPORTED" if known else "UNKNOWN",
                status,
                error_code,
                response_bytes,
                round((time.monotonic() - receipt["started"]) * 1000, 2),
                reported_model,
                input_tokens,
                output_tokens,
                cost,
                actor.tenant_id,
                receipt["id"],
            ),
        ).fetchone()
        if updated:
            c.execute("SELECT release_library_provider(%s)", (receipt["id"],))
            totals = c.execute(
                "SELECT COALESCE(sum(input_tokens),0)::bigint AS input_tokens,COALESCE(sum(output_tokens),0)::bigint AS output_tokens,count(*) FILTER(WHERE state!='REPORTED') AS unknown_usage_calls FROM library_provider_calls WHERE tenant_id=%s AND job_id=%s",
                (actor.tenant_id, job["id"]),
            ).fetchone()
            c.execute(
                "UPDATE durable_jobs SET metrics=metrics || %s WHERE tenant_id=%s AND id=%s",
                (Jsonb(totals), actor.tenant_id, job["id"]),
            )


def summary(c, actor, own):
    scope = " AND actor_id=%s" if own else ""
    params = (actor.tenant_id, actor.user_id) if own else (actor.tenant_id,)
    where = (
        "tenant_id=%s AND started_at>=(date_trunc('day',now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC')" + scope
    )
    totals = c.execute(
        "SELECT count(*) AS calls,COALESCE(sum(input_tokens),0)::bigint AS reported_input_tokens,COALESCE(sum(output_tokens),0)::bigint AS reported_output_tokens,count(*) FILTER(WHERE state!='REPORTED') AS unknown_usage_calls,count(*) FILTER(WHERE estimated_cost IS NULL) AS unpriced_calls FROM library_provider_calls WHERE "
        + where,
        params,
    ).fetchone()
    costs = c.execute(
        "SELECT rates->>'currency' AS currency,rates->>'version' AS rate_version,model,count(*) AS priced_calls,sum(estimated_cost) AS estimated_cost FROM library_provider_calls WHERE "
        + where
        + " AND estimated_cost IS NOT NULL GROUP BY rates->>'currency',rates->>'version',model ORDER BY 1,2,3",
        params,
    ).fetchall()
    for cost in costs:
        cost["estimated_cost"] = str(cost["estimated_cost"])
    return {
        **totals,
        "costs": costs,
        "complete_estimate": totals["unpriced_calls"] == 0,
        "basis": "Provider-reported usage; configured uncached token-rate estimate, not invoice reconciliation. Unknown calls are not zero cost.",
    }
