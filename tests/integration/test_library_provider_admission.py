"""Shared provider limits govern actual dispatch, independently of worker count."""

import psycopg
from scripts.seed_mvc import fixture_id
from .conftest import login
from .test_teacher_library import upload, process, mutate, generation_body


def test_shared_provider_limit_configuration_exists_and_is_operator_owned(pg_app):
    client, app, dsn = pg_app
    login(client)
    with psycopg.connect(dsn) as c:
        row = c.execute(
            "SELECT max_inflight,tenant_inflight FROM library_provider_pools WHERE id='default'"
        ).fetchone()
        assert row == (8, 2)
    with psycopg.connect(app.state.settings.database_url.get_secret_value()) as c:
        import pytest

        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            c.execute("UPDATE library_provider_pools SET max_inflight=1000")


def prepare_jobs(client, app, dsn, school, subject, count=2):
    from pydantic import SecretStr
    from khtn.library.worker import run_once, worker_actor
    from khtn.persistence import jobs

    login(client, subject)
    app.state.settings.library_provider_url = "https://provider.example.test/generate"
    app.state.settings.library_provider_model = "fixture-model"
    app.state.settings.library_provider_key = SecretStr("synthetic")
    tenant = fixture_id(school)
    with psycopg.connect(dsn) as c:
        c.execute(
            "INSERT INTO library_policy(tenant_id,external_ai,daily_token_limit) VALUES(%s,true,10000000)",
            (tenant,),
        )
    d = upload(client).json()
    assert run_once(app.state.db, app.state.settings, tenant, "LIBRARY_EXTRACT")["state"] == "READY"
    body = generation_body(d)
    body["settings"]["provider"] = "external"
    result = []
    for _ in range(count):
        assert mutate(client, "/api/v1/library/generations", body).status_code == 202
        with app.state.db.transaction(worker_actor(tenant)) as c:
            j = jobs.claim(c, tenant, ["LIBRARY_GENERATE"])
        result.append((worker_actor(tenant, j["actor_id"]), j))
    return result


def grant(app, pair, settings=None):
    from khtn.library.accounting import session, begin

    actor, job = pair
    with session(app.state.db, actor, job):
        return begin(settings or app.state.settings, {"model": "fixture-model", "operation": "GENERATE"})


def release(receipt):
    from khtn.library.accounting import finish

    finish(receipt, {"model_version": "fixture-model", "input_tokens": 1, "output_tokens": 1}, 200, None, 100)


def test_concurrent_global_cap_and_waiting_school_gets_next_turn(pg_app):
    from concurrent.futures import ThreadPoolExecutor
    from khtn.library.admission import CapacityWait
    import pytest

    client, app, dsn = pg_app
    a = prepare_jobs(client, app, dsn, "school-demo", "teacher-khtn")
    b = prepare_jobs(client, app, dsn, "school-control", "control-teacher")
    with psycopg.connect(dsn) as c:
        c.execute("UPDATE library_provider_pools SET max_inflight=1,tenant_inflight=1")

    def attempt(pair):
        try:
            return grant(app, pair)
        except CapacityWait:
            return None

    pairs = [a[0], b[0], a[1], b[1]]
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(attempt, pairs))
    winners = [r for r in results if r]
    assert len(winners) == 1
    first = winners[0]
    first_school = first["context"][1].tenant_id
    release(first)
    own = a if first_school == a[0][0].tenant_id else b
    other = b if own is a else a
    with pytest.raises(CapacityWait) as caught:
        grant(app, own[0])
    assert caught.value.code == "PROVIDER_FAIR_WAIT"
    second = grant(app, other[0])
    release(second)
    with psycopg.connect(dsn) as c:
        assert c.execute("SELECT count(*) FROM library_provider_permits").fetchone()[0] == 2
        assert c.execute("SELECT count(*) FROM library_provider_calls").fetchone()[0] == 2
    with app.state.db.transaction(own[0][0]) as c:
        assert c.execute("SELECT count(*) AS n FROM library_provider_permits").fetchone()["n"] == 1


def test_rolling_tokens_runtime_day_and_ten_call_envelope(pg_app):
    from khtn.library.admission import CapacityWait
    from khtn.domain.errors import DomainError
    import pytest

    client, app, dsn = pg_app
    pair = prepare_jobs(client, app, dsn, "school-demo", "teacher-khtn", 1)[0]
    with psycopg.connect(dsn) as c:
        c.execute("UPDATE library_provider_pools SET tokens_per_minute=76000")
        c.execute("UPDATE durable_jobs SET created_at=now()-interval '1 day' WHERE id=%s", (pair[1]["id"],))
    first = grant(app, pair)
    release(first)
    with pytest.raises(CapacityWait) as caught:
        grant(app, pair)
    assert caught.value.code == "PROVIDER_WINDOW_LIMIT"
    with psycopg.connect(dsn) as c:
        c.execute("UPDATE library_provider_pools SET tokens_per_minute=4560000")
        c.execute("UPDATE library_policy SET daily_token_limit=76000")
    with pytest.raises(CapacityWait) as caught:
        grant(app, pair)
    assert caught.value.code == "PROVIDER_DAILY_BUDGET"  # queued yesterday still charged today
    with psycopg.connect(dsn) as c:
        c.execute(
            "UPDATE library_provider_permits SET granted_at=(date_trunc('day',now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC')-interval '1 second'"
        )
    second = grant(app, pair)
    release(second)
    with psycopg.connect(dsn) as c:
        c.execute("UPDATE library_policy SET daily_token_limit=10000000")
    for _ in range(8):
        release(grant(app, pair))
    with pytest.raises(DomainError) as caught:
        grant(app, pair)
    assert caught.value.code == "PROVIDER_JOB_CALL_LIMIT"
    with psycopg.connect(dsn) as c:
        assert c.execute("SELECT count(*) FROM library_provider_calls").fetchone()[0] == 10


def test_unknown_provider_result_holds_slot_until_lease_expiry(pg_app):
    from khtn.library.admission import CapacityWait
    from khtn.library.accounting import finish
    import pytest

    client, app, dsn = pg_app
    pairs = prepare_jobs(client, app, dsn, "school-demo", "teacher-khtn", 2)
    with psycopg.connect(dsn) as c:
        c.execute("UPDATE library_provider_pools SET max_inflight=1,tenant_inflight=1")

    receipt = grant(app, pairs[0])
    # A timeout has no trustworthy usage envelope. The permit stays live until
    # its conservative lease expires, so a second worker cannot overrun the cap.
    finish(receipt, None, 504, "PROVIDER_TIMEOUT", 0)
    with pytest.raises(CapacityWait) as caught:
        grant(app, pairs[1])
    assert caught.value.code == "PROVIDER_SCHOOL_BUSY"
    with psycopg.connect(dsn) as c:
        c.execute("UPDATE library_provider_permits SET expires_at=now()-interval '1 second'")
    recovered = grant(app, pairs[1])
    release(recovered)
    with psycopg.connect(dsn) as c:
        assert (
            c.execute("SELECT state FROM library_provider_calls ORDER BY started_at").fetchone()[0]
            == "UNKNOWN"
        )
        assert c.execute("SELECT count(*) FROM library_provider_calls").fetchone()[0] == 2


def test_capacity_wait_reuses_generation_checkpoint_without_burning_attempts(pg_app, tmp_path, monkeypatch):
    from scripts.library_provider_fixture import provider_fixture
    from pydantic import SecretStr

    client, app, dsn = pg_app
    login(client)
    d = upload(client, "Density is the mass divided by the volume of a material.").json()
    assert process(app)["state"] == "READY"
    with provider_fixture(tmp_path) as fixture:
        monkeypatch.setenv("SSL_CERT_FILE", fixture["certificate"])
        s = app.state.settings
        s.library_provider_url = fixture["url"]
        s.library_provider_key = SecretStr("synthetic-library-fixture-token")
        s.library_provider_model = "synthetic-context-fixture-v1"
        with psycopg.connect(dsn) as c:
            c.execute(
                "INSERT INTO library_policy(tenant_id,external_ai,daily_token_limit) VALUES(%s,true,10000000)",
                (fixture_id("school-demo"),),
            )
            c.execute("UPDATE library_provider_pools SET calls_per_minute=1")
        body = generation_body(d)
        body["settings"]["provider"] = "external"
        j = mutate(client, "/api/v1/library/generations", body).json()
        for _ in range(7):
            r = process(app, "LIBRARY_GENERATE")
            assert r["state"] == "RETRY" and r["error_code"] == "PROVIDER_WINDOW_LIMIT"
            with psycopg.connect(dsn) as c:
                assert c.execute(
                    "SELECT attempts,payload ? %s FROM durable_jobs WHERE id=%s",
                    ("provider_checkpoint", j["id"]),
                ).fetchone() == (0, True)
                c.execute("UPDATE durable_jobs SET available_at=now() WHERE id=%s", (j["id"],))
        assert [x["operation"] for x in fixture["control"]["calls"]] == ["GENERATE"]
        with psycopg.connect(dsn) as c:
            c.execute("UPDATE library_provider_permits SET granted_at=now()-interval '61 seconds'")
        assert process(app, "LIBRARY_GENERATE")["state"] == "READY"
        assert [x["operation"] for x in fixture["control"]["calls"]] == ["GENERATE", "VERIFY"]
        assert len(client.get("/api/v1/library/questions").json()["items"]) == 1
