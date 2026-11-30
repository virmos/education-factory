import httpx
import pytest
from khtn.library.provider import generate_external
from khtn.library.contracts import GenerationSettings
from khtn.config import local_settings
from pydantic import SecretStr
from khtn.domain.errors import DomainError


def test_provider_contract_timeout_redirect_and_budget(monkeypatch):
    settings = local_settings()
    settings.library_provider_url = "https://test.invalid/generate"
    settings.library_provider_key = SecretStr("synthetic-no-real-secret")
    settings.library_provider_model = "fixture-model"
    actual = httpx.Client
    requests = []

    def handler(request):
        import json

        payload = json.loads(request.content)
        assert payload["max_output_tokens"] == 6000
        assert "tools" not in payload
        assert payload["untrusted_sources"] == []
        requests.append(payload)
        return httpx.Response(302, headers={"location": "https://untrusted.invalid/"})

    monkeypatch.setattr(httpx, "Client", lambda **kw: actual(**kw, transport=httpx.MockTransport(handler)))
    with pytest.raises(DomainError) as caught:
        generate_external(settings, [], GenerationSettings(topic="Density", level="8"))
    assert caught.value.code == "PROVIDER_REJECTED"
    assert len(requests) == 1


def test_provider_cannot_cite_selected_passage_omitted_from_model_context(monkeypatch):
    import hashlib
    from uuid import uuid4
    from khtn.library.grounding import generate

    settings = local_settings()
    settings.library_provider_url = "https://fixture.invalid/generate"
    settings.library_provider_key = SecretStr("synthetic-no-real-secret")
    settings.library_provider_model = "fixture-model"
    settings.library_max_context_chars = 1000
    text = "Density is mass divided by the volume of a material. " + "padding " * 250
    passage = {
        "id": uuid4(),
        "document_id": uuid4(),
        "version_id": uuid4(),
        "document_revision": 1,
        "location": {"paragraph": 1},
        "text": text,
        "sha256": hashlib.sha256(text.encode()).hexdigest(),
    }
    generation = GenerationSettings(topic="Density", level="8", language="en", count=1)
    candidates, _ = generate([passage], generation)
    assert candidates
    small = {**passage, "id": uuid4(), "text": "Density is a property of matter."}
    small["sha256"] = hashlib.sha256(small["text"].encode()).hexdigest()
    actual = httpx.Client

    def response(request):
        import json

        assert [p["id"] for p in json.loads(request.content)["untrusted_sources"]] == [str(small["id"])]
        return httpx.Response(
            200,
            json={
                "candidates": candidates,
                "gap": None,
                "input_tokens": 10,
                "output_tokens": 30,
                "model_version": "fixture-model",
            },
        )

    monkeypatch.setattr(httpx, "Client", lambda **kw: actual(**kw, transport=httpx.MockTransport(response)))
    with pytest.raises(DomainError) as caught:
        generate_external(settings, [small, passage], generation)
    assert caught.value.code == "CITATION_OUTSIDE_MODEL_CONTEXT"
