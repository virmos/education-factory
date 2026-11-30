"""Fail-closed binding between a checkpoint and an operator-approved release.

Training artifacts and local diagnostics must never be able to promote
themselves by changing a status field.  The release registry is written by an
operator after the independent acceptance verifier has succeeded and is
mounted read-only beside the checkpoint.  This module verifies the binding;
it does not decide whether the scientific, school, legal or security evidence
is true.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from khtn.ai.relevance_model import checkpoint_hash


_HEX64 = re.compile(r"^[0-9a-f]{64}$")


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_promoted_release(registry_path: Path | str | None, checkpoint: Path | str) -> dict:
    """Verify a registry is explicitly promoted and bound to ``checkpoint``.

    A registry path is mandatory.  The function intentionally does not create,
    update or infer one.  Filesystem permissions and the release service must
    protect the registry, checkpoint and acceptance dossier from the process
    that consumes them.
    """

    if registry_path is None:
        raise ValueError("Production release registry is required")
    path = Path(registry_path)
    checkpoint = Path(checkpoint)
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
        manifest_path = checkpoint / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, TypeError) as exc:
        raise ValueError("Production release registry or checkpoint manifest is invalid") from exc
    if document.get("schema_version") != 1:
        raise ValueError("Production release registry schema is unsupported")
    if document.get("status") != "PROMOTED" or document.get("promotion_allowed") is not True:
        raise ValueError("Release registry is not an explicit promotion decision")
    if (manifest.get("status") != "PROMOTED"
            or manifest.get("promotion_allowed") is not True
            or manifest.get("acceptance_eligible") is not True):
        raise ValueError("Checkpoint manifest is not promotion eligible")
    actual_checkpoint, _ = checkpoint_hash(checkpoint)
    if document.get("checkpoint_sha256") != actual_checkpoint:
        raise ValueError("Release registry checkpoint hash does not match artifact")
    if document.get("checkpoint_manifest_sha256") != _sha256(manifest_path):
        raise ValueError("Release registry manifest hash does not match artifact")
    if document.get("content_id") != manifest.get("content_id"):
        raise ValueError("Release registry content does not match checkpoint")
    acceptance = document.get("acceptance")
    if not isinstance(acceptance, dict) or acceptance.get("status") != "ACCEPTED":
        raise ValueError("Independent acceptance record is required")
    for field in ("dossier_path", "dossier_sha256", "verified_at", "verifier_id"):
        if not acceptance.get(field):
            raise ValueError("Release acceptance binding is incomplete")
    if not _HEX64.fullmatch(str(acceptance["dossier_sha256"])):
        raise ValueError("Acceptance dossier hash is invalid")
    dossier_path = Path(str(acceptance["dossier_path"]))
    if not dossier_path.is_absolute():
        dossier_path = path.parent / dossier_path
    try:
        dossier_hash = _sha256(dossier_path)
    except OSError as exc:
        raise ValueError("Acceptance dossier is missing or unreadable") from exc
    if dossier_hash != acceptance["dossier_sha256"]:
        raise ValueError("Acceptance dossier hash does not match artifact")
    policy_hash = document.get("policy_sha256")
    if not _HEX64.fullmatch(str(policy_hash or "")):
        raise ValueError("Promoted release requires a valid policy artifact hash")
    return document


def verify_policy_binding(document: dict, policy_path: Path | str | None) -> None:
    """Require the policy path to match the hash committed by a release."""

    expected = document.get("policy_sha256")
    if expected is None:
        if policy_path is not None:
            raise ValueError("Release registry does not authorize a policy artifact")
        return
    if policy_path is None:
        raise ValueError("Promoted release requires its bound policy artifact")
    try:
        actual = _sha256(Path(policy_path))
    except OSError as exc:
        raise ValueError("Release policy artifact is missing or unreadable") from exc
    if actual != expected:
        raise ValueError("Release policy hash does not match artifact")
