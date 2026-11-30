from __future__ import annotations

import hashlib
import tempfile
from collections.abc import Callable
from pathlib import Path

from khtn.governance.ai_evidence import validate_claim, valid_claim


def _rejected(claim: object, reason: str, **kwargs: object) -> dict[str, object]:
    outcome = validate_claim(claim, **kwargs)
    assert outcome["ok"] is False, outcome
    assert outcome["reason"] == reason, outcome
    return outcome


def _accepted(claim: object, **kwargs: object) -> dict[str, object]:
    outcome = validate_claim(claim, **kwargs)
    assert outcome["ok"] is True, outcome
    assert outcome["reason"] is None, outcome
    assert outcome["result"] == "AI_VERIFIED", outcome
    return outcome


def _valid_ai_receipt() -> None:
    _rejected(valid_claim(claim_scope="SCHOOL"), "SCOPE_VIOLATION")
    _rejected(valid_claim(authentic_qualified=True), "SCOPE_VIOLATION")
    _rejected(valid_claim(serving_authorized=True), "SCOPE_VIOLATION")
    _rejected(valid_claim(superiority_claim=True), "SCOPE_VIOLATION")
    _rejected(valid_claim(dataset_origin="VENDOR"), "SCOPE_VIOLATION")
    _accepted(valid_claim())


def _human_relabel() -> None:
    _rejected(valid_claim(actor_kind="HUMAN", claim_scope="HUMAN_FIELD"), "SCOPE_VIOLATION")
    _rejected(valid_claim(actor_kind="EXTERNAL_AUTHORIZED"), "SCOPE_VIOLATION")
    _accepted(valid_claim())


def _stale_hash() -> None:
    claim = valid_claim()
    artifact = claim["artifacts"][0]
    with tempfile.TemporaryDirectory() as directory:
        target = Path(directory) / "browser-receipt.json"
        target.write_bytes(b"synthetic-browser-receipt")
        actual = hashlib.sha256(b"synthetic-browser-receipt").hexdigest()
        artifact["path"] = str(target)
        artifact["sha256"] = "0" * 64
        _rejected(claim, "STALE_EVIDENCE", artifacts={str(target): actual})
        _rejected(claim, "STALE_EVIDENCE", expected_hashes={str(target): actual})
        artifact["sha256"] = actual
        _accepted(claim, artifacts={str(target): actual})


def _builder_self_review() -> None:
    claim = valid_claim()
    claim["verifier_id"] = claim["actor_id"]
    _rejected(claim, "SCOPE_VIOLATION")
    _accepted(valid_claim(actor_id="builder-agent", verifier_id="independent-verifier"))


CASES: dict[str, Callable[[], None]] = {
    "valid_ai_receipt": _valid_ai_receipt,
    "human_relabel": _human_relabel,
    "stale_hash": _stale_hash,
    "builder_self_review": _builder_self_review,
}
