import hashlib
from uuid import uuid4
import pytest
from khtn.config import local_settings
from khtn.domain.errors import DomainError
from khtn.library import grounding, provider, semantic
from khtn.library.contracts import GenerationSettings


def fixture():
    text = "Density is mass divided by volume."
    p = {
        "id": uuid4(),
        "version_id": uuid4(),
        "document_id": uuid4(),
        "document_revision": 1,
        "location": {"paragraph": 1},
        "text": text,
        "sha256": hashlib.sha256(text.encode()).hexdigest(),
    }
    settings = GenerationSettings(topic="Density", level="8", language="en", count=1, provider="external")
    candidate = grounding.generate([p], settings)[0][0]
    candidate["content"].update(question="How can density be calculated?", answer="Divide mass by volume.")
    verdict = {
        "candidate_index": 0,
        "question_supported": True,
        "answer_supported": True,
        "explanation_supported": True,
        "settings_match": True,
        "rationale": "Supported by the formula.",
        "evidence": [{"passage_id": str(p["id"]), "excerpt": text}],
    }
    return p, settings, candidate, verdict


def review(monkeypatch, response):
    settings = local_settings()
    settings.library_provider_model = "fixture-model"
    calls = []

    def exchange(config, payload):
        calls.append(payload)
        assert payload["operation"] == "VERIFY" and "tools" not in payload
        assert payload["candidates"][0]["candidate_index"] == 0
        return {
            "verdicts": response,
            "model_version": "fixture-model",
            "input_tokens": 10,
            "output_tokens": 20,
        }

    monkeypatch.setattr(provider, "exchange", exchange)
    return settings, calls


def test_semantic_verdict_cannot_survive_material_content_source_or_setting_change(monkeypatch):
    p, g, c, v = fixture()
    settings, calls = review(monkeypatch, [v])
    verdicts, usage = provider.verify_external(settings, [c], [p], g)
    valid = verdicts[0]
    assert usage == {"input_tokens": 10, "output_tokens": 20} and len(calls) == 1
    assert semantic.validate_saved(c["content"], c["citations"], [p], g.model_dump(), valid)["supported"]
    changed = {**c["content"], "answer": "Multiply mass and volume."}
    assert not semantic.validate_saved(changed, c["citations"], [p], g.model_dump(), valid)["supported"]
    assert not semantic.validate_saved(
        c["content"], c["citations"], [p], {**g.model_dump(), "language": "vi"}, valid
    )["supported"]
    forged = [{**c["citations"][0], "location": {"pdf_page": 999}}]
    assert not semantic.validate_saved(c["content"], forged, [p], g.model_dump(), valid)["supported"]


@pytest.mark.parametrize(
    "change,code",
    [
        ("missing", "VERIFIER_COVERAGE"),
        ("duplicate", "VERIFIER_COVERAGE"),
        ("invented", "VERIFIER_EVIDENCE"),
        ("empty", "VERIFIER_EVIDENCE"),
        ("string-bool", "PROVIDER_INVALID_OUTPUT"),
    ],
)
def test_verifier_missing_or_fabricated_evidence_cannot_authorize(monkeypatch, change, code):
    p, g, c, v = fixture()
    response = [v]
    if change == "missing":
        response = []
    if change == "duplicate":
        response = [v, v]
    if change == "invented":
        v["evidence"][0]["excerpt"] = "Density is volume divided by mass."
    if change == "empty":
        v["evidence"] = []
    if change == "string-bool":
        v["answer_supported"] = "true"
    settings, _ = review(monkeypatch, response)
    with pytest.raises(DomainError) as error:
        provider.verify_external(settings, [c], [p], g)
    assert error.value.code == code


def test_one_failed_support_dimension_abstains(monkeypatch):
    p, g, c, v = fixture()
    v["answer_supported"] = False
    settings, _ = review(monkeypatch, [v])
    verdicts, _ = provider.verify_external(settings, [c], [p], g)
    assert not verdicts[0]["supported"] and verdicts[0]["reason"] == "NO_SUPPORTED_MATCH"


def test_format_structure_is_not_delegated_to_model_judgment():
    _, g, c, _ = fixture()
    mc = g.model_copy(update={"format": "MULTIPLE_CHOICE"})
    assert not semantic.format_valid(c["content"], mc)
    content = {**c["content"], "choices": [c["content"]["answer"], "Multiply mass and volume."]}
    assert semantic.format_valid(content, mc)
    assert not semantic.format_valid({**content, "answer": "C"}, mc)
    tf = g.model_copy(update={"format": "TRUE_FALSE"})
    assert not semantic.format_valid(c["content"], tf)
    assert semantic.format_valid({**c["content"], "answer": "True"}, tf)
