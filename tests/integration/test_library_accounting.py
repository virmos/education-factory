"""Provider billing survives rejected output, retry, cancellation and source deletion."""

import httpx
import psycopg
from pydantic import SecretStr
from scripts.seed_mvc import fixture_id
from .conftest import login
from .test_teacher_library import upload, process, mutate, generation_body


def test_rejected_provider_output_preserves_reported_usage(pg_app, monkeypatch):
    client, app, dsn = pg_app
    login(client)
    doc = upload(client).json()
    process(app)
    app.state.settings.library_provider_url = "https://provider.example.test/generate"
    app.state.settings.library_provider_key = SecretStr("synthetic-key")
    app.state.settings.library_provider_model = "configured-model"
    with psycopg.connect(dsn) as c:
        c.execute(
            "INSERT INTO library_policy(tenant_id,external_ai,daily_token_limit) VALUES(%s,true,10000000)",
            (fixture_id("school-demo"),),
        )
    real_client = httpx.Client
    monkeypatch.setattr(
        httpx,
        "Client",
        lambda **kw: real_client(
            **kw,
            transport=httpx.MockTransport(
                lambda request: httpx.Response(
                    200,
                    json={
                        "candidates": [],
                        "gap": None,
                        "input_tokens": 120,
                        "output_tokens": 30,
                        "model_version": "unexpected-model",
                    },
                )
            ),
        ),
    )
    body = generation_body(doc)
    body["settings"]["provider"] = "external"
    assert mutate(client, "/api/v1/library/generations", body).status_code == 202
    assert process(app, "LIBRARY_GENERATE")["error_code"] == "PROVIDER_MODEL_MISMATCH"
    usage = client.get("/api/v1/library/usage").json()["provider_accounting"]
    assert usage["reported_input_tokens"] == 120 and usage["reported_output_tokens"] == 30
    assert usage["calls"] == 1 and usage["unknown_usage_calls"] == 0
    assert usage["unpriced_calls"] == 1


def test_retry_unknown_usage_native_refusal_prices_and_cancelled_call(pg_app, monkeypatch):
    from decimal import Decimal
    import pytest
    from psycopg.rows import dict_row
    from khtn.config import ProviderRates
    from .test_teacher_library import change_body

    client, app, dsn = pg_app
    login(client)
    doc = upload(client).json()
    process(app)
    settings = app.state.settings
    settings.library_provider_url = "https://provider.example.test/responses"
    settings.library_provider_key = SecretStr("synthetic-key")
    settings.library_provider_model = "configured-model"
    settings.library_provider_protocol = "openai_responses"
    settings.library_provider_rates = {
        "configured-model": ProviderRates(
            input_per_million="2", output_per_million="4", currency="USD", version="synthetic-rates-v1"
        )
    }
    with psycopg.connect(dsn) as c:
        c.execute(
            "INSERT INTO library_policy(tenant_id,external_ai,daily_token_limit) VALUES(%s,true,10000000)",
            (fixture_id("school-demo"),),
        )
    mode = ["timeout"]
    job_id = [None]

    def handler(request):
        if mode[0] == "timeout":
            raise httpx.ReadTimeout("injected unknown usage", request=request)
        if mode[0] == "cancel":
            assert mutate(client, "/api/v1/library/jobs/" + job_id[0] + "/cancel", {}).status_code == 200
            return httpx.Response(
                200,
                json={
                    "model": "configured-model",
                    "status": "completed",
                    "usage": {"input_tokens": 50, "output_tokens": 10},
                    "output": [
                        {
                            "type": "message",
                            "role": "assistant",
                            "status": "completed",
                            "content": [
                                {
                                    "type": "output_text",
                                    "text": '{"candidates":[],"gap":"NO_SUPPORTED_MATCH"}',
                                }
                            ],
                        }
                    ],
                },
            )
        return httpx.Response(
            200,
            json={
                "model": "configured-model",
                "status": "completed",
                "usage": {"input_tokens": 120, "output_tokens": 30},
                "output": [
                    {
                        "type": "message",
                        "role": "assistant",
                        "status": "completed",
                        "content": [{"type": "refusal", "refusal": "synthetic refusal"}],
                    }
                ],
            },
        )

    real = httpx.Client
    monkeypatch.setattr(httpx, "Client", lambda **kw: real(**kw, transport=httpx.MockTransport(handler)))
    body = generation_body(doc)
    body["settings"]["provider"] = "external"
    assert mutate(client, "/api/v1/library/generations", body).status_code == 202
    assert process(app, "LIBRARY_GENERATE")["state"] == "RETRY"
    first = client.get("/api/v1/library/usage").json()["provider_accounting"]
    assert first["calls"] == 1 and first["unknown_usage_calls"] == 1 and not first["complete_estimate"]
    with psycopg.connect(dsn) as c:
        c.execute("UPDATE durable_jobs SET available_at=now() WHERE state='RETRY'")
    mode[0] = "refusal"
    assert process(app, "LIBRARY_GENERATE")["error_code"] == "PROVIDER_REFUSAL"
    second = client.get("/api/v1/library/usage").json()["provider_accounting"]
    assert second["calls"] == 2 and second["unknown_usage_calls"] == 1
    assert second["reported_input_tokens"] == 120 and second["reported_output_tokens"] == 30
    assert Decimal(second["costs"][0]["estimated_cost"]) == Decimal(".00036")
    settings.library_provider_rates = {}  # Historical estimates retain dispatched rate snapshot.
    assert client.get("/api/v1/library/usage").json()["provider_accounting"] == second
    with psycopg.connect(dsn, row_factory=dict_row) as c:
        rows = c.execute(
            "SELECT attempt,state,error_code FROM library_provider_calls ORDER BY started_at"
        ).fetchall()
        assert rows == [
            {"attempt": 1, "state": "UNKNOWN", "error_code": "PROVIDER_UNAVAILABLE"},
            {"attempt": 2, "state": "REPORTED", "error_code": "PROVIDER_REFUSAL"},
        ]
        with pytest.raises(psycopg.Error):
            with c.transaction():
                c.execute("UPDATE library_provider_calls SET input_tokens=0")
    # Cancellation after dispatch prevents publication but never erases returned usage.
    mode[0] = "cancel"
    job_id[0] = mutate(client, "/api/v1/library/generations", body).json()["id"]
    assert process(app, "LIBRARY_GENERATE")["state"] == "LEASE_LOST"
    third = client.get("/api/v1/library/usage").json()["provider_accounting"]
    assert (
        third["calls"] == 3
        and third["reported_input_tokens"] == 170
        and third["reported_output_tokens"] == 40
    )
    path = "/api/v1/library/documents/" + doc["id"]
    mutate(client, path, change_body(client.get(path).json(), state="DELETED"), "patch")
    assert client.get("/api/v1/library/usage").json()["provider_accounting"] == third
    login(client, "admin")
    assert client.get("/api/v1/library/usage").json()["provider_accounting"] == third
    login(client, "teacher-math")
    assert client.get("/api/v1/library/usage").json()["provider_accounting"]["calls"] == 0
    login(client, "control-teacher")
    assert client.get("/api/v1/library/usage").json()["provider_accounting"]["calls"] == 0
