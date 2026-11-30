from __future__ import annotations

import json
import os
from collections.abc import Callable
from pathlib import Path

from scripts.competitive_evidence import (
    INVENTORY_MISMATCH,
    SCOPE_MIX,
    close_ledger,
    reconcile_final,
    rollback_plan,
    run_validity,
    validate_verifier_provenance,
)
from scripts.verify_competitive_mvc import independent_challenge

ROOT = Path(__file__).resolve().parents[2]
CHALLENGE_COMMAND = [
    ".venv/bin/pytest", "-q", "--no-header", "-p", "no:cacheprovider",
    "tests/integration/test_competitive_remediation.py::test_rm02[artifact_integrity]",
]


def _emit(name: str, payload: dict) -> None:
    directory = os.environ.get("KHTN_REMEDIATION_ARTIFACTS")
    if not directory:
        return
    target = Path(directory)
    target.mkdir(parents=True, exist_ok=True)
    (target / f"cli-envelope__{name}.json").write_text(json.dumps(payload, default=str), encoding="utf-8")


def _exact_sets() -> None:
    required = ["RM01", "RM02", "RM03"]
    control = reconcile_final(selected=required, executed=required, evidenced=required,
                              required=required, external=[])
    assert control["ok"] is True, control
    placeholder = reconcile_final(selected=["CM25", "CM01"], executed=["CM25", "CM01"],
                                  evidenced=["CM25", "CM01"], required=["CM25", "CM01"], external=["CM25"])
    assert placeholder["ok"] is False and placeholder["reason"] == SCOPE_MIX, placeholder
    missing = reconcile_final(selected=["RM01"], executed=["RM01"], evidenced=["RM01"],
                              required=["RM01", "RM02"], external=[])
    assert missing["reason"] == INVENTORY_MISMATCH, missing
    _emit("exact_sets", {"control": control})


def _challenge() -> None:
    receipt = independent_challenge(command=CHALLENGE_COMMAND, cwd=ROOT)
    assert receipt["ok"] is True, receipt
    assert receipt["executed"] is True and receipt["returncode"] == 0, receipt
    provenance = {"executed": True, "verifier_id": receipt["verifier_id"],
                  "command": receipt["command"], "source_sha256": receipt["source_sha256"]}
    accepted = {"actor_id": "remediation-implementer", "verifier_id": receipt["verifier_id"],
                "verifier_provenance": provenance}
    assert validate_verifier_provenance(accepted)["ok"] is True, accepted
    fixed_name = {"actor_id": "remediation-implementer", "verifier_id": "independent-suite"}
    assert validate_verifier_provenance(fixed_name)["reason"] == "VERIFIER_PROVENANCE_INVALID"
    _emit("challenge", {"command": receipt["command"], "returncode": receipt["returncode"],
                        "stdout_sha256": receipt["stdout_sha256"]})


def _stop_restore() -> None:
    plan = rollback_plan(active_artifact="release-2", prior_artifact="release-1",
                         manual_path="manual-review", evidence=["release-2"])
    assert plan["ok"] is True, plan
    assert plan["historical_preserved"] is True and plan["active_artifact"] == "release-1", plan
    unavailable = rollback_plan(active_artifact="release-2", prior_artifact=None,
                                manual_path="manual-review", evidence=[])
    assert unavailable["reason"] == "PRIOR_ARTIFACT_UNAVAILABLE", unavailable
    changed = run_validity(frozen_source_sha="a" * 64, current_source_sha="b" * 64)
    assert changed["reason"] == "SOURCE_CHANGED_NEW_RUN_REQUIRED", changed
    stable = run_validity(frozen_source_sha="a" * 64, current_source_sha="a" * 64,
                          frozen_release="release-1", current_release="release-1")
    assert stable["ok"] is True, stable


def _ledger_final() -> None:
    tasks = [
        {"id": "R006", "verified": True},
        {"id": "R018", "verified": False, "next_action": "complete paper extraction"},
        {"id": "R048", "verified": False, "next_action": "supply genuine external input"},
    ]
    outcome = close_ledger(tasks)
    assert outcome["closed"] == ["R006"], outcome
    assert {row["id"] for row in outcome["open"]} == {"R018", "R048"}, outcome
    assert all(row["next_action"] for row in outcome["open"]), outcome


CASES: dict[str, Callable[[], None]] = {
    "exact_sets": _exact_sets,
    "challenge": _challenge,
    "stop_restore": _stop_restore,
    "ledger_final": _ledger_final,
}

CONTROLS: dict[str, dict] = {
    "RM16.exact_sets": {"executed": True, "rejected_reason": SCOPE_MIX, "nearest_passed": True},
    "RM16.challenge": {"executed": True, "rejected_reason": "VERIFIER_PROVENANCE_INVALID",
                       "nearest_passed": True},
    "RM16.stop_restore": {"executed": True, "rejected_reason": "SOURCE_CHANGED_NEW_RUN_REQUIRED",
                          "nearest_passed": True},
    "RM16.ledger_final": {"executed": True, "rejected_reason": "UNRESOLVED_OPEN", "nearest_passed": True},
}
