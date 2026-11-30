from __future__ import annotations

import contextlib
from collections.abc import Callable
from uuid import uuid4

import psycopg
from psycopg.types.json import Jsonb

from khtn.domain.errors import DomainError
from khtn.domain.scope import Principal
from khtn.governance.authorization import authorize_processing
from scripts.seed_mvc import fixture_id
from scripts.verify_acceptance import (
    AUTHENTIC_EXTERNAL_EVIDENCE_REQUIRED,
    BLOCKED_EXTERNAL,
    DELEGATED_EXTERNAL,
    external_gate,
    load_intake,
    local_preparation,
)
from tests.integration import conftest


@contextlib.contextmanager
def _pg():
    generator = conftest.pg_app.__wrapped__()
    value = next(generator)
    try:
        yield value
    finally:
        with contextlib.suppress(StopIteration):
            next(generator)


def _actor():
    return Principal(fixture_id("school-demo"), fixture_id("school-demo:teacher-khtn"), uuid4(), "", "", "fixture")


def _production(app):
    return app.state.settings.model_copy(update={"mode": "production"})


def _non_synthetic(dsn, actor):
    with psycopg.connect(dsn) as connection:
        connection.execute("UPDATE tenants SET synthetic=false WHERE id=%s", (actor.tenant_id,))


def _authorize(app, actor, settings, purpose="school-instruction", class_id=None):
    class_id = fixture_id("class-8a1") if class_id is None else class_id
    with app.state.db.transaction(actor) as cursor:
        return authorize_processing(cursor, actor, settings, purpose, class_id)


def _reject(call, code):
    try:
        call()
    except DomainError as error:
        assert error.code == code, (error.code, code)
        return
    raise AssertionError(f"expected rejection {code}")


def _insert_gate(dsn, actor, settings, *, purpose="school-instruction", class_id=None, deployment=None,
                 expired=False):
    gate_id = uuid4()
    window = "now() - interval '2h', now() - interval '1h'" if expired else \
        "now() - interval '1h', now() + interval '1h'"
    values = (actor.tenant_id, gate_id, deployment or settings.deployment_id, settings.build_version,
              settings.config_version, settings.model_version, settings.content_version, settings.region,
              [purpose], ["internal-school"], [class_id or fixture_id("class-8a1")],
              Jsonb(["FICTIONAL-TEST-ONLY"]), Jsonb(["FICTIONAL-TEST-ONLY"]))
    with psycopg.connect(dsn) as connection:
        connection.execute(
            "INSERT INTO authorization_gates(tenant_id,id,status,deployment,build_version,config_version,"
            "model_version,content_version,region,purposes,recipients,cohort_class_ids,effective_at,"
            "expires_at,evidence_refs,reviewer_decisions) VALUES(%s,%s,'AUTHORIZED',%s,%s,%s,%s,%s,%s,%s,"
            "%s,%s," + window + ",%s,%s)", values)
    return gate_id


def _ai_packet_control():
    packet = local_preparation("A5")
    assert packet["prepared_by"] == "AI", packet
    assert packet["claim_scope"] == "LOCAL_SYNTHETIC", packet
    assert packet["external_verdict"] == BLOCKED_EXTERNAL, packet
    blocked = external_gate("A5", packet)
    assert blocked["result"] == BLOCKED_EXTERNAL, blocked
    assert blocked["reason"] == AUTHENTIC_EXTERNAL_EVIDENCE_REQUIRED, blocked
    genuine = {"actor_kind": "HUMAN", "claim_scope": "SCHOOL", "current_authorization": True,
               "authentic_qualified": False, "serving_authorized": False, "superiority_claim": False}
    assert external_gate("A5", genuine)["result"] == DELEGATED_EXTERNAL, genuine


def _missing_approval():
    intake = load_intake("A5")
    assert intake["local_ai_preparation"]["signed"] is False, intake
    assert intake["local_ai_preparation"]["approved"] is False, intake
    assert intake["external_acceptance"]["verdict"] == BLOCKED_EXTERNAL, intake
    _ai_packet_control()
    with _pg() as (_client, app, dsn):
        actor = _actor()
        settings = _production(app)
        _non_synthetic(dsn, actor)
        _reject(lambda: _authorize(app, actor, settings), "OPERATING_AUTHORIZATION_REQUIRED")
        gate_id = _insert_gate(dsn, actor, settings)
        control = _authorize(app, actor, settings)
        assert control["mode"] == "AUTHORIZED", control
        assert control["authorization_id"] == str(gate_id), control


def _expired_approval():
    with _pg() as (_client, app, dsn):
        actor = _actor()
        settings = _production(app)
        _non_synthetic(dsn, actor)
        _insert_gate(dsn, actor, settings, expired=True)
        _reject(lambda: _authorize(app, actor, settings), "OPERATING_AUTHORIZATION_REQUIRED")
        _insert_gate(dsn, actor, settings)
        control = _authorize(app, actor, settings)
        assert control["mode"] == "AUTHORIZED", control


def _purpose_change():
    with _pg() as (_client, app, dsn):
        actor = _actor()
        settings = _production(app)
        _non_synthetic(dsn, actor)
        _insert_gate(dsn, actor, settings, purpose="school-instruction")
        _reject(lambda: _authorize(app, actor, settings, purpose="model-training"),
                "OPERATING_AUTHORIZATION_REQUIRED")
        control = _authorize(app, actor, settings, purpose="school-instruction")
        assert control["mode"] == "AUTHORIZED", control


def _actual_scope():
    with _pg() as (_client, app, dsn):
        actor = _actor()
        settings = _production(app)
        _non_synthetic(dsn, actor)
        _insert_gate(dsn, actor, settings, class_id=fixture_id("class-8a1"))
        _reject(lambda: _authorize(app, actor, settings, class_id=fixture_id("class-8a2")),
                "OPERATING_AUTHORIZATION_REQUIRED")
        _reject(lambda: _authorize(app, actor, settings.model_copy(update={"build_version": "changed"})),
                "OPERATING_AUTHORIZATION_REQUIRED")
        _reject(lambda: _authorize(app, actor, settings.model_copy(update={"region": "changed"})),
                "OPERATING_AUTHORIZATION_REQUIRED")
        control = _authorize(app, actor, settings, class_id=fixture_id("class-8a1"))
        assert control["mode"] == "AUTHORIZED", control
        assert control["authorization_id"], control


CASES: dict[str, Callable[[], None]] = {
    "missing_approval": _missing_approval,
    "expired_approval": _expired_approval,
    "purpose_change": _purpose_change,
    "actual_scope": _actual_scope,
}
