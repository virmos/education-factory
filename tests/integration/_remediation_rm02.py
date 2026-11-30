from __future__ import annotations

import hashlib
import tempfile
from collections.abc import Callable
from pathlib import Path

from scripts.competitive_evidence import (
    ARTIFACT_HASH_MISMATCH,
    ARTIFACT_INVALID,
    ARTIFACT_MISSING,
    BOUNDARY_EVIDENCE_MISSING,
    CONTROL_NOT_EXECUTED,
    CORRELATION_MISMATCH,
    VERIFIER_PROVENANCE_INVALID,
    evaluate_boundary,
    validate_artifact,
    validate_artifact_inventory,
    validate_control_execution,
    validate_correlation,
    validate_verifier_provenance,
)

RUN_ID = "run-rm02"
TENANT = "tenant-synthetic"


def _helper_only() -> None:
    log_only = {"artifacts": [{"type": "pytest-log", "path": "log.txt"}]}
    for profile in ("API_DB+WORKER+BROWSER", "DOWNLOAD+INDEPENDENT_PARSE+RENDER", "WORKER"):
        outcome = evaluate_boundary(profile, log_only)
        assert outcome["ok"] is False, (profile, outcome)
        assert outcome["reason"] == BOUNDARY_EVIDENCE_MISSING, (profile, outcome)
    control = evaluate_boundary("COMPONENT", log_only)
    assert control["ok"] is True, control


def _foreign_artifact() -> None:
    expected = {"run_id": RUN_ID, "tenant_id": TENANT, "learner_id": "learner-A"}
    foreign = {"run_id": "other-run", "tenant_id": TENANT, "learner_id": "learner-A"}
    outcome = validate_correlation(foreign, expected)
    assert outcome["ok"] is False and outcome["reason"] == CORRELATION_MISMATCH, outcome
    same_run = dict(expected)
    assert validate_correlation(same_run, expected)["ok"] is True


def _absent_bytes() -> None:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        missing = root / "absent.png"
        descriptor = {"path": str(missing), "sha256": hashlib.sha256(b"declared").hexdigest()}
        outcome = validate_artifact(missing, run_root=root, expected_sha256=descriptor["sha256"])
        assert outcome["ok"] is False and outcome["reason"] == ARTIFACT_MISSING, outcome
        present = root / "present.bin"
        present.write_bytes(b"declared")
        control = validate_artifact(present, run_root=root, expected_sha256=descriptor["sha256"])
        assert control["ok"] is True, control


def _self_review() -> None:
    claimed = {"actor_id": "builder-agent", "verifier_id": "independent-suite",
               "verifier_provenance": {"executed": False, "verifier_id": "independent-suite"}}
    outcome = validate_verifier_provenance(claimed)
    assert outcome["ok"] is False and outcome["reason"] == VERIFIER_PROVENANCE_INVALID, outcome
    missing = {"actor_id": "builder-agent", "verifier_id": "independent-suite"}
    assert validate_verifier_provenance(missing)["reason"] == VERIFIER_PROVENANCE_INVALID
    separate = {"actor_id": "builder-agent", "verifier_id": "independent-suite",
                "verifier_provenance": {"executed": True, "verifier_id": "independent-suite",
                                        "command": [".venv/bin/python", "scripts/verify_competitive_mvc.py"],
                                        "source_sha256": "c" * 64}}
    assert validate_verifier_provenance(separate)["ok"] is True, separate


def _artifact_integrity() -> None:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory) / "run"
        root.mkdir()
        good = root / "trace.json"
        good.write_text('{"ok": true}', encoding="utf-8")
        digest = hashlib.sha256(good.read_bytes()).hexdigest()
        assert validate_artifact(good, run_root=root, expected_sha256=digest, parse="json")["ok"] is True
        tampered = validate_artifact(good, run_root=root, expected_sha256="0" * 64)
        assert tampered["reason"] == ARTIFACT_HASH_MISMATCH, tampered
        good.write_text("not-json", encoding="utf-8")
        invalid = validate_artifact(good, run_root=root, parse="json")
        assert invalid["reason"] == ARTIFACT_INVALID, invalid
        good.write_text("%PDF-1.4 no page tree", encoding="utf-8")
        bad_pdf = validate_artifact(good, run_root=root, parse="pdf")
        assert bad_pdf["reason"] == ARTIFACT_INVALID, bad_pdf
        outside = Path(directory) / "outside.txt"
        outside.write_text("secret", encoding="utf-8")
        link = root / "escape.txt"
        link.symlink_to(outside)
        escaped = validate_artifact(link, run_root=root)
        assert escaped["reason"] == ARTIFACT_INVALID, escaped
        traversal = validate_artifact(root / ".." / "outside.txt", run_root=root)
        assert traversal["reason"] == ARTIFACT_INVALID, traversal
        duplicate = validate_artifact_inventory(
            [{"path": str(good)}, {"path": str(root / "." / "trace.json")}], run_root=root)
        assert duplicate["reason"] == ARTIFACT_INVALID, duplicate
        oversized = root / "big.bin"
        oversized.write_bytes(b"x" * 2048)
        limited = validate_artifact(oversized, run_root=root, max_bytes=1024)
        assert limited["reason"] == ARTIFACT_INVALID, limited
        control = validate_artifact_inventory([{"path": str(good)}], run_root=root)
        assert control["ok"] is True, control


def _control_execution() -> None:
    text_only = {"control": {"executed": False, "description": "mutation described in prose"}}
    outcome = validate_control_execution(text_only)
    assert outcome["ok"] is False and outcome["reason"] == CONTROL_NOT_EXECUTED, outcome
    no_provenance = {"actor_id": "builder", "verifier_id": "verifier"}
    assert validate_verifier_provenance(no_provenance)["reason"] == VERIFIER_PROVENANCE_INVALID
    full = {"actor_id": "builder", "verifier_id": "verifier",
            "control": {"executed": True, "rejected_reason": "BOUNDARY_EVIDENCE_MISSING",
                        "nearest_passed": True},
            "verifier_provenance": {"executed": True, "verifier_id": "verifier",
                                    "command": [".venv/bin/python", "scripts/verify_competitive_mvc.py"],
                                    "source_sha256": "d" * 64}}
    assert validate_control_execution(full)["ok"] is True, full
    assert validate_verifier_provenance(full)["ok"] is True, full


CASES: dict[str, Callable[[], None]] = {
    "helper_only": _helper_only,
    "foreign_artifact": _foreign_artifact,
    "absent_bytes": _absent_bytes,
    "self_review": _self_review,
    "artifact_integrity": _artifact_integrity,
    "control_execution": _control_execution,
}
