from __future__ import annotations

import contextlib
from collections.abc import Callable

import psycopg

from khtn.domain.errors import DomainError
from khtn.domain.scope import Principal
from scripts.seed_mvc import fixture_id
from tests.integration import conftest

TENANT = fixture_id("school-demo")
CONTROL_TENANT = fixture_id("school-control")
CLASS_8A1 = fixture_id("class-8a1")
CLASS_8A2 = fixture_id("class-8a2")


@contextlib.contextmanager
def _pg():
    generator = conftest.pg_app.__wrapped__()
    value = next(generator)
    try:
        yield value
    finally:
        with contextlib.suppress(StopIteration):
            next(generator)


def _principal(subject, tenant="school-demo"):
    return Principal(fixture_id(tenant), fixture_id(f"{tenant}:{subject}"),
                     fixture_id(f"account:{subject}"), "unused", "unused", "SYNTHETIC_LOCAL_ONLY")


def _reject(call, code):
    try:
        call()
    except DomainError as error:
        assert error.code == code, (error.code, code)
        return
    raise AssertionError(f"expected rejection {code}")


def _authorize(app, actor, class_id, operation, action=None):
    from khtn.governance.authorization import authorize_operation

    with app.state.db.transaction(actor) as c:
        return authorize_operation(c, actor, class_id, operation, action)


def _list():
    with _pg() as (_client, app, _dsn):
        actor = _principal("unassigned")
        _reject(lambda: _authorize(app, actor, CLASS_8A1, "list"), "NOT_FOUND")
        control = _authorize(app, _principal("teacher-khtn"), CLASS_8A1, "list")
        assert control["operation"] == "list" and control["action"] == "read"
        assert control["tenant_id"] == str(TENANT)


def _detail():
    with _pg() as (_client, app, _dsn):
        _reject(lambda: _authorize(app, _principal("control-teacher", "school-control"),
                                   CLASS_8A1, "detail"), "NOT_FOUND")
        _reject(lambda: _authorize(app, _principal("teacher-math"), CLASS_8A2, "detail"), "NOT_FOUND")
        control = _authorize(app, _principal("teacher-khtn"), CLASS_8A2, "detail")
        assert control["action"] == "read"
        assert str(CLASS_8A2) == control["class_id"]


def _mutate():
    with _pg() as (_client, app, _dsn):
        _reject(lambda: _authorize(app, _principal("lead"), CLASS_8A1, "mutate"), "NOT_FOUND")
        control = _authorize(app, _principal("teacher-khtn"), CLASS_8A1, "mutate")
        assert control["action"] == "assign"
        assert isinstance(control["membership_version"], int)
        _reject(lambda: _authorize(app, _principal("teacher-khtn"), CLASS_8A1, "bogus"),
                "OPERATION_UNKNOWN")


def _poll():
    with _pg() as (_client, app, _dsn):
        _reject(lambda: _authorize(app, _principal("admin"), CLASS_8A1, "poll"), "NOT_FOUND")
        control = _authorize(app, _principal("teacher-khtn"), CLASS_8A1, "poll")
        assert control["action"] == "read"


def _export():
    with _pg() as (_client, app, _dsn):
        _reject(lambda: _authorize(app, _principal("lead"), CLASS_8A1, "export"), "NOT_FOUND")
        _reject(lambda: _authorize(app, _principal("teacher-math"), CLASS_8A2, "export"), "NOT_FOUND")
        control = _authorize(app, _principal("teacher-khtn"), CLASS_8A2, "export")
        assert control["action"] == "export"
        math = _authorize(app, _principal("teacher-math"), CLASS_8A1, "export")
        assert math["action"] == "export"


def _revoked_role():
    from khtn.governance.authorization import fence_pending_write

    with _pg() as (_client, app, dsn):
        actor = _principal("teacher-math")
        receipt = _authorize(app, actor, CLASS_8A1, "mutate")
        with app.state.db.transaction(actor) as c:
            assert fence_pending_write(c, actor, CLASS_8A1, receipt)["fenced"] is True
        with psycopg.connect(dsn) as connection:
            connection.execute(
                "UPDATE memberships SET revoked_at=now() WHERE tenant_id=%s AND class_id=%s AND user_id=%s",
                (TENANT, CLASS_8A1, actor.user_id),
            )
        with app.state.db.transaction(actor) as c:
            _reject(lambda: fence_pending_write(c, actor, CLASS_8A1, receipt), "ROLE_REVOKED")
        _reject(lambda: _authorize(app, actor, CLASS_8A1, "export"), "NOT_FOUND")
        control = _authorize(app, _principal("teacher-khtn"), CLASS_8A1, "mutate")
        assert control["action"] == "assign"


CASES: dict[str, Callable[[], None]] = {
    "list": _list,
    "detail": _detail,
    "mutate": _mutate,
    "poll": _poll,
    "export": _export,
    "revoked_role": _revoked_role,
}
