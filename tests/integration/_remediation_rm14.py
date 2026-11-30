from __future__ import annotations

from collections.abc import Callable

from scripts.audit_inherited_scope import (
    audit_children,
    audit_model_transport,
    audit_ops,
    audit_runtime,
    detect_scope_shrink,
    load_parent_catalog,
    register_escape,
)


def _inventory() -> None:
    catalog = load_parent_catalog()
    assert catalog["parent_count"] == 34, catalog
    assert catalog["child_count"] == 203, catalog
    all_children = sorted(child for children in catalog["parents"].values() for child in children)
    evidence = {child: {"profile_ok": True, "fresh": True} for child in all_children}
    audit = audit_children(catalog, evidence=evidence)
    assert audit["ok"] is True, audit
    assert audit["complete"] is True, audit
    assert audit["audited"] == all_children, audit
    sampled = detect_scope_shrink(all_children, all_children[:5])
    assert sampled["ok"] is False and sampled["reason"] == "SCOPE_SHRINK", sampled
    assert sampled["missing"], sampled
    control = detect_scope_shrink(all_children, audit["audited"])
    assert control["ok"] is True, control


def _runtime() -> None:
    helper = {"attempts_per_path": 2, "clauses": (1,), "criteria": (1,), "concurrency": (1,),
              "cold_starts": 2, "costs_finite": True}
    outcome = audit_runtime("CM03.runtime", helper)
    assert outcome["ok"] is False and outcome["reason"] == "ATTEMPTS_BELOW_FROZEN", outcome
    control = {"attempts_per_path": 1000, "clauses": (1, 4, 16, 64), "criteria": (1, 4, 8),
               "concurrency": (1, 4, 8), "cold_starts": 30, "costs_finite": True}
    assert audit_runtime("CM03.runtime", control)["ok"] is True, control


def _model_transport() -> None:
    mocked = {"fixture_authorized": True, "actual_invocation": False, "model_identity": "synthetic"}
    outcome = audit_model_transport(mocked)
    assert outcome["ok"] is False and outcome["reason"] == "FIXTURE_AUTHORITY_NOT_REAL", outcome
    control = {"fixture_authorized": False, "actual_invocation": True,
               "model_identity": "deterministic-scoring-v1"}
    assert audit_model_transport(control)["ok"] is True, control


def _ops() -> None:
    fake = [{"delivered": True, "actual_channel": False}]
    outcome = audit_ops(fake)
    assert outcome["ok"] is False and outcome["reason"] == "DICTIONARY_DELIVERY_NOT_REAL", outcome
    control = [{"delivered": True, "actual_channel": True},
               {"restored": True, "prior_artifact_available": True}]
    assert audit_ops(control)["ok"] is True, control


def _escapes() -> None:
    gaps: dict = {}
    incomplete = register_escape(gaps, "CM27.new", {"evaluator_task": "", "implementation_task": "",
                                                    "verification_task": ""})
    assert incomplete["ok"] is False and incomplete["reason"] == "INCOMPLETE_EIV_MAPPING", incomplete
    complete = register_escape(gaps, "CM27.new", {"evaluator_task": "R900", "implementation_task": "R899",
                                                  "verification_task": "R898", "reason": "new gap"})
    assert complete["ok"] is True and "CM27.new" in gaps, complete
    assert detect_scope_shrink(["CM01.a", "CM27.new"], ["CM01.a", "CM27.new"])["ok"] is True


CASES: dict[str, Callable[[], None]] = {
    "inventory": _inventory,
    "runtime": _runtime,
    "model_transport": _model_transport,
    "ops": _ops,
    "escapes": _escapes,
}

CONTROLS: dict[str, dict] = {
    "RM14.inventory": {"executed": True, "rejected_reason": "SCOPE_SHRINK", "nearest_passed": True},
    "RM14.runtime": {"executed": True, "rejected_reason": "ATTEMPTS_BELOW_FROZEN", "nearest_passed": True},
    "RM14.model_transport": {"executed": True, "rejected_reason": "FIXTURE_AUTHORITY_NOT_REAL",
                             "nearest_passed": True},
    "RM14.ops": {"executed": True, "rejected_reason": "DICTIONARY_DELIVERY_NOT_REAL",
                 "nearest_passed": True},
    "RM14.escapes": {"executed": True, "rejected_reason": "INCOMPLETE_EIV_MAPPING", "nearest_passed": True},
}
