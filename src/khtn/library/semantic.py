"""Server-owned model assessment, bound to exact content/settings and source evidence.

A model assessment is probabilistic. It never replaces exact citation integrity
or teacher approval, and cannot be copied to a material edit.
"""

import hashlib
import json
from khtn.library import grounding
from khtn.library.contracts import GenerationSettings

PROMPT_VERSION = "selected-sources-general-v1"
VERIFIER_VERSION = "source-support-review-v1"


def fingerprint(content, citations, settings):
    if hasattr(settings, "model_dump"):
        settings = settings.model_dump()
    settings = {k: settings[k] for k in GenerationSettings.model_fields if k in settings}
    return hashlib.sha256(
        json.dumps(
            [content, citations, settings], sort_keys=True, ensure_ascii=False, separators=(",", ":")
        ).encode()
    ).hexdigest()


def bind_verdict(candidate, settings, verdict):
    return {
        **verdict,
        "verifier_version": VERIFIER_VERSION,
        "evidence_sha256": fingerprint(candidate["content"], candidate["citations"], settings),
        "scope": "Model-assessed source support; exact citations checked separately. Teacher review required.",
    }


def validate_saved(content, citations, passages, settings, stored):
    integrity = grounding.validate_citations(citations, passages)
    if not integrity["supported"]:
        return integrity
    if stored.get("verifier_version") == VERIFIER_VERSION and stored.get("evidence_sha256") == fingerprint(
        content, citations, settings
    ):
        return stored
    if settings.get("provider") == "external":
        if stored.get("supported") is False:
            return stored
        return {
            "supported": False,
            "reason": "SEMANTIC_REVALIDATION_REQUIRED",
            "verifier_version": VERIFIER_VERSION,
        }
    return grounding.validate(content, citations, passages)


def format_valid(content, settings):
    choices = content.get("choices", [])
    if settings.format == "MULTIPLE_CHOICE":
        return 2 <= len(choices) <= 6 and len(set(choices)) == len(choices) and content["answer"] in choices
    if settings.format == "TRUE_FALSE":
        answers = {"đúng", "sai"} if settings.language == "vi" else {"true", "false"}
        return not choices and content["answer"].strip().lower() in answers
    return not choices
