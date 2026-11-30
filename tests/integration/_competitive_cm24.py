from __future__ import annotations

import contextlib
from collections.abc import Callable
from decimal import Decimal
from uuid import uuid4

import httpx
import psycopg
from pydantic import SecretStr

from khtn.domain.errors import DomainError
from khtn.domain.scope import Principal
from khtn.library.provider import cost_metrics, usage_report
from scripts.seed_mvc import fixture_id
from tests.integration import conftest
from tests.integration.conftest import login
from tests.integration.test_teacher_library import generation_body, mutate, process, upload

TENANT = fixture_id("school-demo")
CONTROL_TENANT = fixture_id("school-control")
ACTOR = fixture_id("school-demo:teacher-khtn")
CONTROL_ACTOR = fixture_id("school-control:control-teacher")


@contextlib.contextmanager
def _pg():
    generator = conftest.pg_app.__wrapped__()
    value = next(generator)
    try:
        yield value
    finally:
        with contextlib.suppress(StopIteration):
            next(generator)


def _principal(tenant, user):
    return Principal(tenant, user, uuid4(), "unused", "unused", "SYNTHETIC_LOCAL_ONLY")


def _seed_job(dsn, tenant, actor):
    job_id = uuid4()
    with psycopg.connect(dsn) as connection:
        connection.execute(
            "INSERT INTO durable_jobs(tenant_id,id,actor_id,kind,payload,state) "
            "VALUES(%s,%s,%s,'LIBRARY_GENERATE','{}','QUEUED')",
            (tenant, job_id, actor),
        )
    return job_id


def _seed_call(dsn, tenant, actor, job, *, state="REPORTED", attempt=1, error=None,
               input_tokens=100, output_tokens=20, cost="0.000360", elapsed="12.5"):
    call_id = uuid4()
    reported = state == "REPORTED"
    with psycopg.connect(dsn) as connection:
        connection.execute(
            "INSERT INTO library_provider_calls(tenant_id,id,job_id,actor_id,attempt,operation,protocol,"
            "model,request_bytes,request_sha256,state,http_status,error_code,elapsed_ms,finished_at,"
            "input_tokens,output_tokens,estimated_cost) VALUES(%s,%s,%s,%s,%s,'GENERATE','custom','fixture-model',"
            "10,%s,%s,200,%s,%s,CASE WHEN %s THEN clock_timestamp() ELSE NULL END,%s,%s,%s)",
            (tenant, call_id, job, actor, attempt, "a" * 64, state, error, elapsed, reported,
             input_tokens if reported else None, output_tokens if reported else None,
             Decimal(cost) if reported else None),
        )


def _report(app, principal, **kwargs):
    with app.state.db.transaction(principal) as c:
        return usage_report(c, principal, **kwargs)


def _quota_zero_calls():
    with _pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        settings = app.state.settings
        settings.library_provider_url = "https://provider.example.test/generate"
        settings.library_provider_model = "fixture-model"
        settings.library_provider_key = SecretStr("synthetic")
        document = upload(client, "Density is mass divided by volume.").json()
        assert process(app)["state"] == "READY"
        with psycopg.connect(dsn) as c:
            c.execute(
                "INSERT INTO library_policy(tenant_id,external_ai,daily_token_limit) VALUES(%s,true,1) "
                "ON CONFLICT(tenant_id) DO UPDATE SET external_ai=true,daily_token_limit=1",
                (TENANT,),
            )

        calls = []
        original = httpx.Client
        httpx.Client = lambda **kw: original(
            **kw, transport=httpx.MockTransport(lambda request: calls.append(request) or httpx.Response(200, json={}))
        )
        try:
            body = generation_body(document)
            body["settings"]["provider"] = "external"
            denied = mutate(client, "/api/v1/library/generations", body)
            assert denied.status_code == 429, denied.text
            assert denied.json()["error"]["code"] == "TOKEN_QUOTA"
            assert process(app, "LIBRARY_GENERATE") is None
            assert calls == []

            with psycopg.connect(dsn) as c:
                c.execute("UPDATE library_policy SET daily_token_limit=10000000 WHERE tenant_id=%s", (TENANT,))
            assert mutate(client, "/api/v1/library/generations", body).status_code == 202
            allowed = process(app, "LIBRARY_GENERATE")
            assert allowed["state"] in {"BLOCKED", "READY"}, allowed
            assert len(calls) == 1
        finally:
            httpx.Client = original
        report = _report(app, _principal(TENANT, ACTOR))
        assert report["attempts"] == 1 and report["calls"] == 1
        assert report["unknown_usage_calls"] == 1
        assert Decimal(report["attempt_cost"]) == Decimal("0")


def _retry_cost():
    with _pg() as (_client, app, dsn):
        job = _seed_job(dsn, TENANT, ACTOR)
        _seed_call(dsn, TENANT, ACTOR, job, state="UNKNOWN", attempt=1, error="PROVIDER_UNAVAILABLE")
        _seed_call(dsn, TENANT, ACTOR, job, attempt=2)
        report = _report(app, _principal(TENANT, ACTOR), approved_outputs=1)
        assert report["attempts"] == 2
        assert report["unknown_usage_calls"] == 1
        assert report["reported_input_tokens"] == 100 and report["reported_output_tokens"] == 20
        assert Decimal(report["attempt_cost"]) == Decimal("0.000360")
        assert Decimal(report["cost_per_attempt"]) == Decimal("0.000180")
        assert Decimal(report["cost_per_approved_output"]) == Decimal("0.000360")
        assert report["complete_denominators"] is True


def _invalid_cost():
    with _pg() as (_client, app, dsn):
        job = _seed_job(dsn, TENANT, ACTOR)
        _seed_call(dsn, TENANT, ACTOR, job, state="UNKNOWN", attempt=1, error="PROVIDER_INVALID_OUTPUT")
        report = _report(app, _principal(TENANT, ACTOR), approved_outputs=0)
        assert report["attempts"] == 1
        assert report["unknown_usage_calls"] == 1
        assert report["unpriced_calls"] == 1
        assert report["complete_estimate"] is False
        try:
            cost_metrics(attempts=1, approved_outputs=2, total_cost="1")
        except DomainError as error:
            assert error.code == "USAGE_APPROVED_EXCEEDS_ATTEMPTS"
        else:
            raise AssertionError("approved outputs above attempts must be rejected")


def _zero_approved():
    with _pg() as (_client, app, dsn):
        job = _seed_job(dsn, TENANT, ACTOR)
        _seed_call(dsn, TENANT, ACTOR, job)
        report = _report(app, _principal(TENANT, ACTOR), approved_outputs=0)
        assert report["attempts"] == 1
        assert report["approved_output_denominator"] == 0
        assert report["cost_per_approved_output"] is None
        assert report["complete_denominators"] is False
        assert Decimal(report["attempt_cost"]) == Decimal("0.000360")
        control = _report(app, _principal(TENANT, ACTOR), approved_outputs=1)
        assert Decimal(control["cost_per_approved_output"]) == Decimal("0.000360")


def _tenant_fairness():
    with _pg() as (_client, app, dsn):
        job = _seed_job(dsn, TENANT, ACTOR)
        _seed_call(dsn, TENANT, ACTOR, job)
        control_job = _seed_job(dsn, CONTROL_TENANT, CONTROL_ACTOR)
        _seed_call(dsn, CONTROL_TENANT, CONTROL_ACTOR, control_job, cost="0.000900",
                   input_tokens=500, output_tokens=50)
        demo = _report(app, _principal(TENANT, ACTOR), approved_outputs=1)
        assert demo["attempts"] == 1
        assert demo["reported_input_tokens"] == 100 and demo["reported_output_tokens"] == 20
        assert Decimal(demo["attempt_cost"]) == Decimal("0.000360")
        control = _report(app, _principal(CONTROL_TENANT, CONTROL_ACTOR), approved_outputs=1)
        assert control["attempts"] == 1
        assert control["reported_input_tokens"] == 500 and control["reported_output_tokens"] == 50
        assert Decimal(control["attempt_cost"]) == Decimal("0.000900")
        assert Decimal(control["attempt_cost"]) != Decimal(demo["attempt_cost"])


def _ai_workflow_timing():
    with _pg() as (_client, app, dsn):
        job = _seed_job(dsn, TENANT, ACTOR)
        _seed_call(dsn, TENANT, ACTOR, job, attempt=1, elapsed="12.5", cost="0.000180")
        _seed_call(dsn, TENANT, ACTOR, job, attempt=2, elapsed="7.5", cost="0.000180")
        report = _report(app, _principal(TENANT, ACTOR), approved_outputs=1)
        timing = report["attempt_timing"]
        assert timing["observed_by"] == "AGENT_SYNTHETIC"
        assert timing["counts_toward_teacher_time"] is False
        assert timing["total_elapsed_ms"] == "20.0"
        assert timing["first_started_at"] is not None and timing["last_finished_at"] is not None
        assert report["attempts"] == 2 and report["attempt_denominator"] == 2
        assert Decimal(report["attempt_cost"]) == Decimal("0.000360")


CASES: dict[str, Callable[[], None]] = {
    "quota_zero_calls": _quota_zero_calls,
    "retry_cost": _retry_cost,
    "invalid_cost": _invalid_cost,
    "zero_approved": _zero_approved,
    "tenant_fairness": _tenant_fairness,
    "ai_workflow_timing": _ai_workflow_timing,
}
