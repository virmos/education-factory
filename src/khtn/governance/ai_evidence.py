from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

SCHEMA_PATH = (
    Path(__file__).resolve().parents[3]
    / "specs"
    / "005-competitive-mvc"
    / "contracts"
    / "ai-claim.schema.json"
)

ALLOWED_ACTOR_KIND = "AI"
ALLOWED_SCOPES = frozenset({"LOCAL_SYNTHETIC", "NAMED_TEST"})
ALLOWED_ORIGINS = frozenset({"SYNTHETIC", "RIGHTS_EVIDENCED"})
ALLOWED_RESULTS = frozenset(
    {
        "PLANNED",
        "RUNNING",
        "AI_VERIFIED",
        "FAILED",
        "BLOCKED",
        "INCONCLUSIVE",
        "STALE",
        "EXPIRED",
    }
)
SCOPE_FLAGS = ("authentic_qualified", "serving_authorized", "superiority_claim")
HASH_FIELDS = (
    "source_manifest_sha256",
    "input_sha256",
    "protocol_sha256",
    "prompt_sha256",
)
TIMESTAMP_FIELDS = ("started_at", "finished_at", "expires_at")
SCOPE_VIOLATION = "SCOPE_VIOLATION"
STALE_EVIDENCE = "STALE_EVIDENCE"
SCHEMA_INVALID = "SCHEMA_INVALID"
CLAIM_INVALID = "CLAIM_INVALID"
HEX_DIGITS = frozenset("0123456789abcdef")


@lru_cache(maxsize=1)
def _schema() -> dict[str, Any]:
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _validator() -> Draft202012Validator:
    return Draft202012Validator(_schema())


def _reject(reason: str) -> dict[str, Any]:
    return {"ok": False, "reason": reason, "result": None}


def _accept(claim: Mapping[str, Any]) -> dict[str, Any]:
    return {"ok": True, "reason": None, "result": claim.get("result")}


def _is_sha256(value: object) -> bool:
    return isinstance(value, str) and len(value) == 64 and all(char in HEX_DIGITS for char in value)


def _file_digest(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _digest_of(value: object) -> str | None:
    if isinstance(value, bytes):
        return hashlib.sha256(value).hexdigest()
    if isinstance(value, (str, Path)):
        text = str(value)
        if _is_sha256(text):
            return text
        path = Path(text)
        if path.is_file():
            return _file_digest(path)
    return None


def _observed_hashes(artifacts: object) -> dict[str, str]:
    if artifacts is None:
        return {}
    if isinstance(artifacts, Mapping):
        observed: dict[str, str] = {}
        for path, value in artifacts.items():
            digest = _digest_of(value)
            if digest is not None:
                observed[str(path)] = digest
        return observed
    if isinstance(artifacts, (str, Path)):
        root = Path(artifacts)
        if root.is_dir():
            return {path.name: _file_digest(path) for path in sorted(root.rglob("*")) if path.is_file()}
        return {}
    if isinstance(artifacts, Sequence):
        observed = {}
        for item in artifacts:
            if isinstance(item, Mapping) and isinstance(item.get("path"), str) and isinstance(item.get("sha256"), str):
                observed[item["path"]] = item["sha256"]
        return observed
    return {}


def _claim_artifacts(claim: Mapping[str, Any]) -> list[dict[str, str]]:
    raw = claim.get("artifacts")
    if not isinstance(raw, Sequence) or isinstance(raw, (str, bytes)):
        return []
    found: list[dict[str, str]] = []
    for item in raw:
        if isinstance(item, Mapping) and isinstance(item.get("path"), str) and isinstance(item.get("sha256"), str):
            found.append({"path": item["path"], "sha256": item["sha256"]})
    return found


def _scope_violation(claim: Mapping[str, Any]) -> bool:
    if "actor_kind" in claim and claim["actor_kind"] != ALLOWED_ACTOR_KIND:
        return True
    if "claim_scope" in claim and claim["claim_scope"] not in ALLOWED_SCOPES:
        return True
    if "dataset_origin" in claim and claim["dataset_origin"] not in ALLOWED_ORIGINS:
        return True
    for flag in SCOPE_FLAGS:
        if flag in claim and claim[flag] is not False:
            return True
    actor_id = claim.get("actor_id")
    verifier_id = claim.get("verifier_id")
    if isinstance(actor_id, str) and isinstance(verifier_id, str) and actor_id == verifier_id:
        return True
    return False


def _instant(value: object) -> datetime:
    parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("timezone required")
    return parsed.astimezone(timezone.utc)


def _timestamps_valid(claim: Mapping[str, Any]) -> bool:
    try:
        started = _instant(claim["started_at"])
        finished = _instant(claim["finished_at"])
        expires = _instant(claim["expires_at"])
    except (KeyError, TypeError, ValueError):
        return False
    now = datetime.now(timezone.utc)
    return started <= finished <= now < expires


def _ai_verified_valid(claim: Mapping[str, Any]) -> bool:
    if claim.get("exit_code") != 0:
        return False
    if not _claim_artifacts(claim):
        return False
    if not claim.get("expected") or not claim.get("observed"):
        return False
    if any(field not in claim for field in HASH_FIELDS):
        return False
    actor_id = claim.get("actor_id")
    verifier_id = claim.get("verifier_id")
    return bool(actor_id) and bool(verifier_id) and actor_id != verifier_id


def _hash_mismatch(
    claim: Mapping[str, Any],
    artifacts: object,
    expected_hashes: Mapping[str, str] | None,
) -> bool:
    claimed = {artifact["path"]: artifact["sha256"] for artifact in _claim_artifacts(claim)}
    for path, observed in _observed_hashes(artifacts).items():
        if path in claimed and claimed[path] != observed:
            return True
    if expected_hashes:
        for key, expected in expected_hashes.items():
            if key in HASH_FIELDS:
                if claim.get(key) != expected:
                    return True
            elif key in claimed and claimed[key] != expected:
                return True
    return False


def _semantic_violation(
    claim: Mapping[str, Any],
    artifacts: object,
    expected_hashes: Mapping[str, str] | None,
) -> str | None:
    if _hash_mismatch(claim, artifacts, expected_hashes):
        return STALE_EVIDENCE
    if any(field in claim for field in TIMESTAMP_FIELDS) and not _timestamps_valid(claim):
        return CLAIM_INVALID
    if claim.get("result") == "AI_VERIFIED" and not _ai_verified_valid(claim):
        return CLAIM_INVALID
    return None


def validate_claim(
    claim: object,
    *,
    artifacts: object = None,
    expected_hashes: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    if not isinstance(claim, Mapping):
        return _reject(SCHEMA_INVALID)
    if "result" in claim and claim["result"] not in ALLOWED_RESULTS:
        return _reject(SCHEMA_INVALID)
    if _scope_violation(claim):
        return _reject(SCOPE_VIOLATION)
    if not _validator().is_valid(claim):
        return _reject(SCHEMA_INVALID)
    reason = _semantic_violation(claim, artifacts, expected_hashes)
    if reason is not None:
        return _reject(reason)
    return _accept(claim)


def _hex(label: str) -> str:
    return hashlib.sha256(label.encode("utf-8")).hexdigest()


def valid_claim(**overrides: Any) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    claim: dict[str, Any] = {
        "schema_version": "competitive-ai-claim-v1",
        "run_id": "cm01-synthetic-run",
        "obligation_id": "CM01",
        "child_id": "CM01.valid_ai_receipt",
        "actor_kind": "AI",
        "actor_id": "synthetic-browser-operator",
        "verifier_id": "independent-scope-verifier",
        "claim_scope": "LOCAL_SYNTHETIC",
        "dataset_origin": "SYNTHETIC",
        "result": "AI_VERIFIED",
        "artifacts": [
            {
                "path": "tests/fixtures/competitive/browser-receipt.json",
                "sha256": _hex("browser-receipt"),
                "type": "browser_receipt",
            }
        ],
        "authentic_qualified": False,
        "serving_authorized": False,
        "superiority_claim": False,
        "source_manifest_sha256": _hex("source-manifest"),
        "input_sha256": _hex("input"),
        "protocol_sha256": _hex("protocol"),
        "prompt_sha256": _hex("prompt"),
        "model_identity": "synthetic-browser-model",
        "environment": "synthetic-local",
        "negative_control": "unscoped-school-acceptance",
        "nearest_control": "identical-artifact-correct-synthetic-scope",
        "started_at": (now - timedelta(seconds=2)).isoformat(),
        "finished_at": (now - timedelta(seconds=1)).isoformat(),
        "expires_at": (now + timedelta(days=1)).isoformat(),
        "command": ["python", "scripts/synthetic_browser_check.py"],
        "exit_code": 0,
        "expected": {"rendered": True},
        "observed": {"rendered": True},
        "limitations": ["synthetic fixture only"],
    }
    claim.update(overrides)
    return claim
