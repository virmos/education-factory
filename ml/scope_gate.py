"""ML-facing import of the packaged scope gate implementation."""

from khtn.ai.scope_gate import (
    SCOPE_STATUSES,
    allowed_for_ranking,
    classify_scope,
    scope_decisions,
)

__all__ = ["SCOPE_STATUSES", "allowed_for_ranking", "classify_scope", "scope_decisions"]
