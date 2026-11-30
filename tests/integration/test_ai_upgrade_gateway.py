"""HTTP protocol double plus real database; not live-model qualification."""

import json

import httpx
import pytest
import psycopg
from psycopg.types.json import Jsonb

from khtn.application.scoring_gateway import exchange_packet
from khtn.application.scoring_packets import freeze_packet, read_packet
from tests.integration.test_ai_upgrade_receipts import actor, source, POLICY


@pytest.mark.parametrize(
    "case,outcome",
    [
        ("valid", "SUCCESS"),
        ("malformed", "INVALID_OUTPUT"),
        ("refusal", "REFUSED"),
        ("busy", "UNAVAILABLE"),
        ("timeout", "TIMEOUT"),
        ("truncated", "INVALID_OUTPUT"),
    ],
)
def test_failure_matrix(pg_app, case, outcome):
    client, app, dsn = pg_app
    sid, _ = source(client)
    # New-kind authoring is not wired yet: seed the frozen new-policy fixture
    # on the disposable database after the actual HTTP submission event.
    from tests.unit.test_ai_upgrade_proposals import rubric

    with psycopg.connect(dsn) as c:
        c.execute("UPDATE student_submissions SET rubric_snapshot=%s WHERE id=%s", (Jsonb(rubric()), sid))
    settings = app.state.settings.model_copy(
        update={
            "assessment_model_scoring_enabled": True,
            "library_provider_url": "https://fixture.invalid/scoring",
            "library_provider_model": POLICY["model_id"],
            "library_provider_protocol": "custom",
        }
    )
    with app.state.db.transaction(actor()) as c:
        packet = freeze_packet(c, actor(), sid, POLICY)

    def provider(request):
        # Separate connection observes admission before the transport starts.
        with app.state.db.transaction(actor()) as c:
            persisted = read_packet(c, actor(), packet["id"])
            assert persisted["attempts"][0]["outcome"] == "UNKNOWN_EXECUTION"
        payload = json.loads(request.content)
        assert payload["temperature"] == 0
        task = json.loads(payload["messages"][1]["content"])
        assert task["answer"] == packet["packet"]["answer"]
        assert "tenant_id" not in task and "submission_id" not in task
        if case == "timeout":
            raise httpx.ReadTimeout("fixture timeout", request=request)
        message = {"content": json.dumps({"proposals": []})}
        if case == "malformed":
            message["content"] = "{not json"
        if case == "refusal":
            message["refusal"] = "Fixture refusal"
        body = {
            "model": POLICY["model_id"],
            "usage": {"prompt_tokens": 21, "completion_tokens": 8},
            "choices": [{"finish_reason": "length" if case == "truncated" else "stop", "message": message}],
        }
        return httpx.Response(
            429 if case == "busy" else 200, json=body, headers={"x-request-id": "fixture-1"}
        )

    result = exchange_packet(
        app.state.db, actor(), packet["id"], settings, transport=httpx.MockTransport(provider)
    )
    assert result["outcome"] == outcome
    with app.state.db.transaction(actor()) as c:
        stored = read_packet(c, actor(), packet["id"])["attempts"][0]
        assert stored["outcome"] == outcome
        assert stored["input_tokens"] == (None if case == "timeout" else 21)
        assert stored["output_tokens"] == (None if case == "timeout" else 8)
    assert result["semantic_validated"] is False and result["authoritative"] is False
