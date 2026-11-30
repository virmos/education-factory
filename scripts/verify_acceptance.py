#!/usr/bin/env python3
"""Check the six mandatory records; missing evidence always returns nonzero."""
import argparse
import json
from pathlib import Path
from khtn.governance.acceptance import verify

BLOCKED_EXTERNAL = "BLOCKED_EXTERNAL"
DELEGATED_EXTERNAL = "DELEGATED_EXTERNAL"
AUTHENTIC_EXTERNAL_EVIDENCE_REQUIRED = "AUTHENTIC_EXTERNAL_EVIDENCE_REQUIRED"
FABRICATED_EXTERNAL_EVIDENCE_FORBIDDEN = "FABRICATED_EXTERNAL_EVIDENCE_FORBIDDEN"
REJECTED = "REJECTED"
EXTERNAL_ACTOR_KINDS = {"HUMAN", "EXTERNAL_AUTHORIZED"}
EXTERNAL_CLAIM_SCOPES = {"HUMAN_FIELD", "VENDOR", "SCHOOL", "PRODUCTION"}
PROMOTION_FIELDS = ("authentic_qualified", "serving_authorized", "superiority_claim")
ROOT = Path(__file__).resolve().parents[1]
REQUIRED_EXTERNAL_INPUTS = {
    "A1": ("rights_qualified", "human_reviewed", "deployed_inference"),
    "A3": ("authorized_interface", "actual_destination_receipt"),
    "A4": ("exact_deployment", "independent_assessment", "cleared_retest"),
    "A5": ("current_authorization",),
}
OBLIGATION_IDS = {"A1": "CM28", "A3": "CM30", "A4": "CM31", "A5": "CM32"}
INTAKE_PATHS = {
    "A3": ROOT / "integrations/vendor-intake.json",
    "A4": ROOT / "docs/implementation/deployment-security-intake.json",
    "A5": ROOT / "docs/implementation/legal-operational-intake.json",
}


def load_intake(requirement: str) -> dict:
    return json.loads(INTAKE_PATHS[requirement].read_text())


def local_preparation(requirement: str) -> dict:
    packet = {
        "obligation_id": OBLIGATION_IDS[requirement],
        "requirement": requirement,
        "prepared_by": "AI",
        "claim_scope": "LOCAL_SYNTHETIC",
        "dataset_origin": "SYNTHETIC",
        "authentic_qualified": False,
        "serving_authorized": False,
        "superiority_claim": False,
        "external_verdict": BLOCKED_EXTERNAL,
        "missing_external": list(REQUIRED_EXTERNAL_INPUTS[requirement]),
    }
    for name in REQUIRED_EXTERNAL_INPUTS[requirement]:
        packet[name] = False
    if requirement == "A1":
        packet.update({
            "rights_grant_invented": False,
            "dataset_and_model_dossier": {
                "dataset_origin": "SYNTHETIC",
                "held_out_improvement": "SYNTHETIC_ONLY",
                "execution_mode": "SYNTHETIC_REPLAY",
            },
        })
    if requirement in INTAKE_PATHS:
        intake = load_intake(requirement)
        packet["intake_path"] = str(INTAKE_PATHS[requirement].relative_to(ROOT))
        packet["intake_status"] = intake.get("status")
        packet["intake_preparation"] = intake.get("local_ai_preparation", {})
    return packet


def external_gate(requirement: str, packet: dict) -> dict:
    required = REQUIRED_EXTERNAL_INPUTS[requirement]
    actor = packet.get("actor_kind")
    scope = packet.get("claim_scope")
    claims_authentic = packet.get("status") == "ACCEPTED" or any(
        packet.get(field) is True for field in PROMOTION_FIELDS)
    verdict = {
        "obligation_id": OBLIGATION_IDS[requirement],
        "requirement": requirement,
        "authentic_qualified": False,
        "serving_authorized": False,
        "superiority_claim": False,
    }
    if claims_authentic and (actor not in EXTERNAL_ACTOR_KINDS or scope == "LOCAL_SYNTHETIC"):
        return {**verdict, "result": REJECTED, "reason": FABRICATED_EXTERNAL_EVIDENCE_FORBIDDEN,
                "missing": list(required)}
    missing = [name for name in required if packet.get(name) is not True]
    if actor not in EXTERNAL_ACTOR_KINDS or scope not in EXTERNAL_CLAIM_SCOPES or missing:
        return {**verdict, "result": BLOCKED_EXTERNAL, "reason": AUTHENTIC_EXTERNAL_EVIDENCE_REQUIRED,
                "missing": missing or list(required)}
    return {**verdict, "result": DELEGATED_EXTERNAL, "reason": "EXTERNAL_EVIDENCE_PRESENT", "missing": []}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--release", type=Path, required=True)
    parser.add_argument("--reviewers", type=Path, required=True)
    parser.add_argument("--artifact-root", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = verify(*(json.loads(p.read_text()) for p in [args.manifest, args.release, args.reviewers]), args.artifact_root)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        result = {"accepted": False, "errors": [f"Invalid dossier: {exc}"]}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["accepted"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
