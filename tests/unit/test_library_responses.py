import json
import httpx
import pytest
from pydantic import SecretStr
from khtn.config import local_settings
from khtn.library import provider


def test_native_responses_request_has_structured_output_no_storage_or_tools(monkeypatch):
    settings = local_settings()
    # Set through model copy to reproduce the missing dispatch before config exists.
    settings = settings.model_copy(update={"library_provider_protocol": "openai_responses"})
    settings.library_provider_url = "https://fixture.invalid/v1/responses"
    settings.library_provider_key = SecretStr("synthetic")
    settings.library_provider_model = "fixture-model"
    actual = httpx.Client

    def handle(request):
        body = json.loads(request.content)
        assert body["store"] is False
        assert body["text"]["format"]["strict"] is True
        assert body["tools"] == [] and "previous_response_id" not in body
        assert body["instructions"] == "Trusted instructions"
        assert (
            json.loads(body["input"][0]["content"][0]["text"])["untrusted_sources"][0]["text"]
            == "Untrusted source"
        )
        return httpx.Response(
            200,
            json={
                "status": "completed",
                "model": "fixture-model",
                "usage": {"input_tokens": 10, "output_tokens": 20},
                "output": [
                    {
                        "type": "message",
                        "role": "assistant",
                        "status": "completed",
                        "content": [
                            {
                                "type": "output_text",
                                "text": json.dumps({"candidates": [], "gap": "NO_SUPPORTED_MATCH"}),
                            }
                        ],
                    }
                ],
            },
        )

    monkeypatch.setattr(httpx, "Client", lambda **kw: actual(**kw, transport=httpx.MockTransport(handle)))
    result = provider.exchange(
        settings,
        {
            "model": "fixture-model",
            "operation": "GENERATE",
            "system": "Trusted instructions",
            "settings": {},
            "untrusted_sources": [{"text": "Untrusted source"}],
            "max_output_tokens": 6000,
        },
    )
    assert result == {
        "candidates": [],
        "gap": "NO_SUPPORTED_MATCH",
        "model_version": "fixture-model",
        "input_tokens": 10,
        "output_tokens": 20,
    }


def envelope(content=None):
    return {
        "status": "completed",
        "model": "fixture-model",
        "usage": {"input_tokens": 10, "output_tokens": 20},
        "output": [
            {
                "type": "message",
                "role": "assistant",
                "status": "completed",
                "content": [
                    {"type": "output_text", "text": json.dumps(content or {"candidates": [], "gap": None})}
                ],
            }
        ],
    }


@pytest.mark.parametrize(
    "case,code",
    [
        ("incomplete", "PROVIDER_INCOMPLETE"),
        ("refusal", "PROVIDER_REFUSAL"),
        ("tool", "PROVIDER_UNEXPECTED_OUTPUT"),
        ("missing-usage", "PROVIDER_INVALID_OUTPUT"),
        ("fake-usage", "PROVIDER_INVALID_OUTPUT"),
        ("multiple", "PROVIDER_INVALID_OUTPUT"),
    ],
)
def test_native_envelope_rejects_unusable_or_model_authored_metadata(case, code):
    from khtn.library.responses import normalize
    from khtn.domain.errors import DomainError

    data = envelope()
    if case == "incomplete":
        data["status"] = "incomplete"
    if case == "refusal":
        data["output"][0]["content"] = [{"type": "refusal", "refusal": "No"}]
    if case == "tool":
        data["output"] = [{"type": "function_call", "name": "read_secret"}]
    if case == "missing-usage":
        data.pop("usage")
    if case == "fake-usage":
        data = envelope({"candidates": [], "gap": None, "input_tokens": 0})
    if case == "multiple":
        data["output"] *= 2
    with pytest.raises(DomainError) as e:
        normalize(data, "GENERATE")
    assert e.value.code == code


def test_every_structured_output_object_is_closed_and_fully_required():
    from khtn.library.responses import output_schema

    def walk(value):
        if isinstance(value, dict):
            if value.get("type") == "object":
                assert value["additionalProperties"] is False
                assert set(value["required"]) == set(value["properties"])
            for child in value.values():
                walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)

    for operation in ("GENERATE", "MAP", "VERIFY"):
        walk(output_schema(operation))
