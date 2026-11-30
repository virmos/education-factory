"""Persisted HTTP submissions → immutable scoped packet and attempt receipts."""

from uuid import UUID
from concurrent.futures import ThreadPoolExecutor
import json

import psycopg
import pytest

from khtn.application.scoring_packets import freeze_packet, read_packet, start_attempt, finish_attempt
from khtn.domain.errors import DomainError
from khtn.domain.scope import Principal
from scripts.seed_mvc import fixture_id
from tests.integration._assessment import create_question, create_assignment, question_body, submit, TENANT
from tests.integration.conftest import login

POLICY = {
    "model_id": "synthetic-protocol-fixture",
    "model_version": "1",
    "prompt_version": "criterion-request-v1",
    "policy_version": "criterion-policy-v1",
    "schema_version": "criterion-proposal-v1",
    "temperature": 0.0,
}


def actor(subject="teacher-khtn", tenant="school-demo"):
    return Principal(
        fixture_id(tenant),
        fixture_id(f"{tenant}:{subject}"),
        fixture_id(f"account:{subject}"),
        "",
        "",
        "local-synthetic",
    )


def source(client):
    login(client)
    q = create_question(client)
    assignment = create_assignment(client, q["id"])
    login(client, "student-stu-001")
    response = submit(client, assignment["id"], q["id"], "Khối lượng được bảo toàn trong bình kín.")
    assert response.status_code == 201, response.text
    return response.json()["submission_id"], q


def test_provenance(pg_app, tmp_path):
    client, app, dsn = pg_app
    sid, question = source(client)
    with app.state.db.transaction(actor()) as c:
        first = freeze_packet(c, actor(), sid, POLICY)
        same = freeze_packet(c, actor(), sid, POLICY)
        assert same["id"] == first["id"]
        assert same["packet_sha256"] == first["packet_sha256"]
        different = freeze_packet(c, actor(), sid, dict(POLICY, model_version="2"))
        assert different["id"] != first["id"]
        assert different["packet_sha256"] != first["packet_sha256"]
        assert first["packet"]["submission_id"] == sid
        assert first["packet"]["question"]["title"] == question["title"]
        assert first["packet"]["execution_policy"] == POLICY
        attempt = start_attempt(c, actor(), first["id"], "a" * 64)
    # Separate transaction models the crash/lost-response boundary after admission.
    with app.state.db.transaction(actor()) as c:
        pending = read_packet(c, actor(), first["id"])
        assert pending["attempts"][0]["outcome"] == "UNKNOWN_EXECUTION"
        assert pending["attempts"][0]["input_tokens"] is None
        finish_attempt(
            c,
            actor(),
            attempt["id"],
            outcome="INVALID_OUTPUT",
            response={"broken": True},
            provider_request_id="fixture-request",
            input_tokens=30,
            output_tokens=7,
        )
    with app.state.db.transaction(actor()) as c:
        stored = read_packet(c, actor(), first["id"])
        assert stored["packet"] == first["packet"]
        result = stored["attempts"][0]
        assert result["outcome"] == "INVALID_OUTPUT"
        assert (result["input_tokens"], result["output_tokens"]) == (30, 7)
        assert result["response"] == {"broken": True}
        assert result["provider_request_id"] == "fixture-request"
        (tmp_path / "persisted-packet-readback.json").write_text(
            json.dumps(stored, indent=2, ensure_ascii=False)
        )
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            with c.transaction():
                c.execute(
                    "UPDATE ai_scoring_packets SET packet=%s WHERE tenant_id=%s AND id=%s",
                    ("{}", TENANT, first["id"]),
                )
        with pytest.raises(DomainError) as conflict:
            finish_attempt(c, actor(), attempt["id"], outcome="SUCCESS", response={})
        assert conflict.value.code == "ATTEMPT_RESULT_CONFLICT"


def test_scope_and_current_permission(pg_app):
    client, app, dsn = pg_app
    sid, _ = source(client)
    with app.state.db.transaction(actor()) as c:
        packet = freeze_packet(c, actor(), sid, POLICY)
        admitted = start_attempt(c, actor(), packet["id"], "b" * 64)
    for denied in (actor("unassigned"), actor("control-teacher", "school-control")):
        with app.state.db.transaction(denied) as c:
            with pytest.raises(DomainError):
                read_packet(c, denied, packet["id"])
            if denied.tenant_id != TENANT:
                assert c.execute("SELECT count(*) AS n FROM ai_scoring_packets").fetchone()["n"] == 0
    with psycopg.connect(dsn) as c:
        c.execute(
            "UPDATE memberships SET revoked_at=now() WHERE tenant_id=%s AND user_id=%s",
            (TENANT, actor().user_id),
        )
    with app.state.db.transaction(actor()) as c:
        with pytest.raises(DomainError):
            start_attempt(c, actor(), packet["id"], "a" * 64)
        assert c.execute("SELECT count(*) AS n FROM ai_scoring_attempts").fetchone()["n"] == 1
        finish_attempt(c, actor(), admitted["id"], outcome="REFUSED", response={}, input_tokens=9)
        with pytest.raises(DomainError):
            read_packet(c, actor(), packet["id"])
        assert (
            c.execute(
                "SELECT input_tokens FROM ai_scoring_attempt_results WHERE attempt_id=%s", (admitted["id"],)
            ).fetchone()["input_tokens"]
            == 9
        )


def test_immutable_packet_and_cascade_retention(pg_app):
    client, app, dsn = pg_app
    sid, _ = source(client)
    with app.state.db.transaction(actor()) as c:
        packet = freeze_packet(c, actor(), sid, POLICY)
        attempt = start_attempt(c, actor(), packet["id"], "a" * 64)
        finish_attempt(c, actor(), attempt["id"], outcome="REFUSED", response={}, input_tokens=None)
    with psycopg.connect(dsn) as c:
        with pytest.raises(psycopg.errors.CheckViolation):
            with c.transaction():
                c.execute(
                    "UPDATE ai_scoring_packets SET packet=%s WHERE tenant_id=%s AND id=%s",
                    ("{}", TENANT, packet["id"]),
                )
        c.execute("DELETE FROM ai_scoring_packets WHERE tenant_id=%s AND id=%s", (TENANT, packet["id"]))
        assert (
            c.execute(
                "SELECT count(*) FROM ai_scoring_attempts WHERE id=%s", (UUID(attempt["id"]),)
            ).fetchone()[0]
            == 0
        )

        assert (
            c.execute(
                "SELECT count(*) FROM ai_scoring_attempt_results WHERE attempt_id=%s", (UUID(attempt["id"]),)
            ).fetchone()[0]
            == 0
        )


def test_concurrent_identical_result_replay(pg_app):
    client, app, dsn = pg_app
    sid, _ = source(client)
    with app.state.db.transaction(actor()) as c:
        packet = freeze_packet(c, actor(), sid, POLICY)
        attempt = start_attempt(c, actor(), packet["id"], "a" * 64)

    def complete():
        with app.state.db.transaction(actor()) as c:
            return finish_attempt(
                c,
                actor(),
                attempt["id"],
                outcome="SUCCESS",
                response={"proposals": []},
                input_tokens=8,
                output_tokens=2,
            )

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(complete), pool.submit(complete)]
        results = [future.result() for future in futures]
    assert sorted(result["replayed"] for result in results) == [False, True]
    with app.state.db.transaction(actor()) as c:
        assert c.execute("SELECT count(*) AS n FROM ai_scoring_attempt_results").fetchone()["n"] == 1


def test_new_rubric_is_not_withdrawal_but_changed_frozen_answer_is_stale(pg_app):
    client, app, dsn = pg_app
    sid, question = source(client)
    with app.state.db.transaction(actor()) as c:
        packet = freeze_packet(c, actor(), sid, POLICY)
    login(client)
    body = question_body(title="Tiêu chí mới cho lượt làm sau")
    body["rubric"]["criteria"][0]["description"] = "Mô tả tiêu chí mới dành cho lượt làm sau"
    changed = client.put(
        "/api/v1/questions/" + question["id"], json=body, headers={"Idempotency-Key": "new-rubric"}
    )
    assert changed.status_code == 200, changed.text
    with app.state.db.transaction(actor()) as c:
        assert freeze_packet(c, actor(), sid, POLICY)["id"] == packet["id"]
        assert read_packet(c, actor(), packet["id"])["packet"]["question"]["title"] == question["title"]
    with psycopg.connect(dsn) as c:
        c.execute(
            "UPDATE student_submissions SET answer_text=%s WHERE tenant_id=%s AND id=%s",
            ("Bài làm đã bị thay đổi ngoài luồng.", TENANT, sid),
        )
    with app.state.db.transaction(actor()) as c:
        with pytest.raises(DomainError) as stale:
            start_attempt(c, actor(), packet["id"], "a" * 64)
        assert stale.value.code == "SCORING_PACKET_STALE"


def test_attempt_budget_is_serialized_and_unknown_attempts_count(pg_app):
    client, app, dsn = pg_app
    sid, _ = source(client)
    with app.state.db.transaction(actor()) as c:
        packet = freeze_packet(c, actor(), sid, POLICY)

    def admit():
        try:
            with app.state.db.transaction(actor()) as c:
                return start_attempt(c, actor(), packet["id"], "a" * 64)["outcome"]
        except DomainError as exc:
            return exc.code

    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(lambda _: admit(), range(3)))
    assert sorted(results) == ["SCORING_ATTEMPT_BUDGET", "UNKNOWN_EXECUTION", "UNKNOWN_EXECUTION"]
    with app.state.db.transaction(actor()) as c:
        assert len(read_packet(c, actor(), packet["id"])["attempts"]) == 2


def test_expired_packet_cannot_start_attempt(pg_app):
    client, app, dsn = pg_app
    sid, _ = source(client)
    with app.state.db.transaction(actor()) as c:
        packet = freeze_packet(c, actor(), sid, POLICY)
    # Insert an already-expired immutable packet in the disposable database.
    # Different model identity gives this control its own valid content digest.
    from uuid import uuid4
    from psycopg.types.json import Jsonb
    from khtn.application.scoring_packets import _digest
    import copy

    expired_id = uuid4()
    expired = copy.deepcopy(packet["packet"])
    expired["execution_policy"]["model_version"] = "expired-control"
    with psycopg.connect(dsn) as c:
        c.execute(
            """INSERT INTO ai_scoring_packets(tenant_id,id,submission_id,created_by,packet_sha256,packet,created_at)
            VALUES(%s,%s,%s,%s,%s,%s,clock_timestamp()-interval '121 seconds')""",
            (TENANT, expired_id, sid, actor().user_id, _digest(expired), Jsonb(expired)),
        )
    with app.state.db.transaction(actor()) as c:
        with pytest.raises(DomainError) as deadline:
            start_attempt(c, actor(), expired_id, "a" * 64)
        assert deadline.value.code == "SCORING_DEADLINE_EXCEEDED"
        assert (
            c.execute(
                "SELECT count(*) AS n FROM ai_scoring_attempts WHERE packet_id=%s", (expired_id,)
            ).fetchone()["n"]
            == 0
        )
        control = start_attempt(c, actor(), packet["id"], "a" * 64)
        assert 0 < control["timeout_seconds"] <= 30
