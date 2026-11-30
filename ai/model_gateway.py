"""Provider-neutral boundary for optional model assistance.

P0 does not call a generative model for learner decisions. This adapter exists
so a future approved model can rank a short candidate list or improve wording
without owning evidence, policy, or approval state.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(frozen=True)
class ModelContract:
    model_version: str
    prompt_version: str
    schema_version: str
    training_status: str


class ModelGateway(Protocol):
    contract: ModelContract

    def draft(self, approved_evidence_bundle: dict[str, Any]) -> dict[str, Any]:
        """Return typed claims only; never return authoritative evidence."""


class P0BoundedDraftingGateway:
    """Deterministic fallback used by the demo and local synthetic tests.

    It is intentionally not represented as a trained AI model. The gateway
    renders only facts already present in typed claims supplied by the service.
    """

    contract = ModelContract(
        model_version="bounded-template-v1",
        prompt_version="not-applicable",
        schema_version="typed-claims-v1",
        training_status="not-trained-by-design-p0",
    )

    def draft(self, approved_evidence_bundle: dict[str, Any]) -> dict[str, Any]:
        claims = approved_evidence_bundle.get("claims", [])
        evidence_ids = sorted({evidence_id for claim in claims for evidence_id in claim.get("evidence_ids", [])})
        return {
            "claims": claims,
            "evidence_ids": evidence_ids,
            "model_contract": self.contract.__dict__,
            "teacher_review_required": True,
        }


def provider_requirements() -> dict[str, Any]:
    """Checklist for replacing the P0 fallback with a genuinely evaluated model."""
    return {
        "must_have": [
            "lawfully collected, representative Vietnamese education examples",
            "two-teacher labels plus inter-rater agreement",
            "held-out golden set with no student-data leakage",
            "term recall, grounding, abstention, latency, and correction-time results",
            "versioned model/prompt/schema and rollback record",
        ],
        "promotion_rule": "No provider is promoted until the release gates in plan.md pass on a frozen golden set.",
        "fallback": "Keep P0BoundedDraftingGateway and manual entry enabled when a model is unavailable or below threshold.",
    }
