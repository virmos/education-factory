"""Stored protocol response → immutable criterion projection, no grade writes."""

import json

import psycopg
import pytest
from psycopg.types.json import Jsonb

from khtn.application.scoring_packets import freeze_packet, start_attempt, finish_attempt
from khtn.application.scoring_validation import validate_attempt
from tests.integration.test_ai_upgrade_receipts import actor, source, POLICY
from tests.unit.test_ai_upgrade_proposals import rubric, proposed


def test_persisted_projection_replays_without_model(pg_app, tmp_path):
    client, app, dsn = pg_app
    sid, _ = source(client)
    policy = rubric()
    # Native new-kind authoring is still pending; seed only the frozen rubric
    # in the disposable database after the real HTTP submission.
    policy["criteria"] = [policy["criteria"][0], policy["criteria"][-1]]
    with psycopg.connect(dsn) as c:
        c.execute("UPDATE student_submissions SET rubric_snapshot=%s WHERE id=%s", (Jsonb(policy), sid))
    with app.state.db.transaction(actor()) as c:
        packet = freeze_packet(c, actor(), sid, POLICY)
        attempt = start_attempt(c, actor(), packet["id"], "a" * 64)
        finish_attempt(
            c,
            actor(),
            attempt["id"],
            outcome="SUCCESS",
            response={"choices": [{"message": {"content": json.dumps({"proposals": [proposed()]})}}]},
        )
    with app.state.db.transaction(actor()) as c:
        result = validate_attempt(c, actor(), attempt["id"])
        assert result["composition"]["known_ticks"] == 100
        assert result["composition"]["total_ticks"] is None
        assert result["composition"]["state"] == "INCOMPLETE"
        assert result["composition"]["criteria"][-1]["status"] == "HUMAN_REQUIRED"
    with app.state.db.transaction(actor()) as c:
        replay = validate_attempt(c, actor(), attempt["id"])
        assert replay == result
        assert c.execute("SELECT count(*) AS n FROM ai_scoring_validations").fetchone()["n"] == 1
        assert (
            c.execute(
                "SELECT count(*) AS n FROM student_evaluations WHERE submission_id=%s", (sid,)
            ).fetchone()["n"]
            == 0
        )
        assert c.execute("SELECT count(*) AS n FROM ai_scoring_attempts").fetchone()["n"] == 1
    (tmp_path / "validation.json").write_text(json.dumps(result, indent=2, ensure_ascii=False))


@pytest.mark.parametrize("outcome,invalid", [("SUCCESS", True), ("REFUSED", False)])
def test_rejected_proposal_preserves_exact_sibling(pg_app, outcome, invalid):
    client, app, dsn = pg_app
    sid, _ = source(client)
    policy = rubric(False)
    policy["criteria"] = [
        policy["criteria"][0],
        {
            "id": "numeric",
            "evaluator_kind": "NUMERIC_WITH_UNIT",
            "maximum_ticks": 100,
            "target_value": 16,
            "target_unit": "g",
            "target": "16 g",
        },
    ]
    with psycopg.connect(dsn) as c:
        c.execute(
            "UPDATE student_submissions SET rubric_snapshot=%s,answer_text=%s WHERE id=%s",
            (Jsonb(policy), "16 g", sid),
        )
    p = proposed()
    p["score_level_id"] = "invented" if invalid else "full"
    with app.state.db.transaction(actor()) as c:
        packet = freeze_packet(c, actor(), sid, POLICY)
        attempt = start_attempt(c, actor(), packet["id"], "a" * 64)
        finish_attempt(
            c,
            actor(),
            attempt["id"],
            outcome=outcome,
            response={"choices": [{"message": {"content": json.dumps({"proposals": [p]})}}]},
            input_tokens=10,
        )
        result = validate_attempt(c, actor(), attempt["id"])
        assert [row["proposed_ticks"] for row in result["composition"]["criteria"]] == [None, 100]
        assert result["composition"]["total_ticks"] is None
        assert result["composition"]["known_ticks"] == 100
        assert result["composition"]["authoritative"] is False
