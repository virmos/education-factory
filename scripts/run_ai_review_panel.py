from __future__ import annotations

import hashlib
import json
import random
from pathlib import Path

SCHEMA_VERSION = "cm26-panel-receipt-v1"
CLAIM_SCOPE = "LOCAL_SYNTHETIC"
DATASET_ORIGIN = "SYNTHETIC"
ACTOR_KIND = "AI"
OBLIGATION_ID = "CM26"

APPROVE = "APPROVE"
REJECT = "REJECT"
DISAGREE = "DISAGREE"
MISSING = "MISSING"
INVALID = "INVALID"

RESULT_AI_VERIFIED = "AI_VERIFIED"
RESULT_DISAGREEMENT = "DISAGREEMENT"
RESULT_FAILED = "FAILED"

SELF_REVIEW_FORBIDDEN = "SELF_REVIEW_FORBIDDEN"
SEALED_CHALLENGE_IMMUTABLE = "SEALED_CHALLENGE_IMMUTABLE"
HUMAN_PROMOTION_FORBIDDEN = "HUMAN_PROMOTION_FORBIDDEN"
DISAGREEMENT_COLLAPSE_FORBIDDEN = "DISAGREEMENT_COLLAPSE_FORBIDDEN"
IDENTITY_EXPOSURE_FORBIDDEN = "IDENTITY_EXPOSURE_FORBIDDEN"

SEED_SALT = "cm26-independent-ai-critic-panel-v1"
PROMOTION_FIELDS = ("authentic_qualified", "serving_authorized", "superiority_claim")


def _digest_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _content_material(content):
    return json.dumps(content, sort_keys=True, default=str, separators=(",", ":"))


def _normalize_candidate(candidate):
    if isinstance(candidate, str):
        return {"id": candidate, "content": candidate, "reviews": None}
    if isinstance(candidate, dict):
        ident = candidate.get("id")
        if not isinstance(ident, str) or not ident:
            ident = candidate.get("candidate_id")
        if not isinstance(ident, str) or not ident:
            raise ValueError("candidate id required")
        reviews = candidate.get("reviews")
        if reviews is not None and not isinstance(reviews, dict):
            raise ValueError("candidate reviews must be a mapping")
        return {"id": ident, "content": candidate.get("content", ""), "reviews": reviews}
    raise ValueError("unsupported candidate type")


def _review_verdict(raw):
    if isinstance(raw, str):
        return raw
    if isinstance(raw, dict):
        return raw.get("verdict")
    return None


def _copy_raw(raw):
    if isinstance(raw, dict):
        return dict(raw)
    return raw


def _simulated_review(critic_id, blinded_id, content):
    material = f"{SEED_SALT}|{critic_id}|{blinded_id}|{_content_material(content)}"
    digest = hashlib.sha256(material.encode("utf-8")).digest()
    bucket = digest[0] % 100
    if bucket < 65:
        verdict = APPROVE
    elif bucket < 82:
        verdict = REJECT
    else:
        verdict = DISAGREE
    return {"critic_id": critic_id, "verdict": verdict,
            "raw": {"verdict": verdict, "notes": f"simulated:{digest.hex()[:12]}"}}


def _reviews_for(entry, critic_ids):
    if entry["reviews"] is None:
        return [_simulated_review(cid, entry["blinded_id"], entry["content"]) for cid in critic_ids]
    reviews = []
    for cid in critic_ids:
        raw = entry["reviews"].get(cid)
        if raw is None:
            reviews.append({"critic_id": cid, "verdict": MISSING, "raw": None})
            continue
        verdict = _review_verdict(raw)
        reviews.append({"critic_id": cid,
                        "verdict": verdict if isinstance(verdict, str) else INVALID,
                        "raw": _copy_raw(raw)})
    return reviews


def _approving_reviewer(builder_id, reviews):
    if not isinstance(reviews, dict) or builder_id not in reviews:
        return False
    return _review_verdict(reviews[builder_id]) == APPROVE


def _human_promotion_requested(candidate):
    if not isinstance(candidate, dict):
        return False
    if candidate.get("actor_kind") not in (None, ACTOR_KIND):
        return True
    return any(candidate.get(field) is True for field in PROMOTION_FIELDS)


def _seeded_order(builder_id, critic_ids, ids):
    material = "|".join([SEED_SALT, builder_id, *sorted(critic_ids), *sorted(ids)])
    seed = int(hashlib.sha256(material.encode("utf-8")).hexdigest()[:16], 16)
    order = list(ids)
    random.Random(seed).shuffle(order)
    return order


def _run_id(builder_id, critic_ids, material):
    payload = "|".join([SEED_SALT, builder_id, *sorted(critic_ids), material])
    return "cm26-" + _digest_text(payload)[:16]


def _new_receipt(run_id, builder_id, critic_ids, limitations):
    return {
        "schema_version": SCHEMA_VERSION,
        "run_id": run_id,
        "obligation_id": OBLIGATION_ID,
        "actor_kind": ACTOR_KIND,
        "claim_scope": CLAIM_SCOPE,
        "dataset_origin": DATASET_ORIGIN,
        "builder_id": builder_id,
        "critic_ids": list(critic_ids),
        "result": RESULT_FAILED,
        "reason": "UNSET",
        "limitations": list(limitations),
        "mapping": {},
        "presentation_order": [],
        "judging_context": {},
        "reviews": [],
        "review_queue": [],
        "candidate_results": [],
        "sealed": {"provided": False, "read_only": True, "manifest": {}, "unchanged": True},
        "authentic_qualified": False,
        "serving_authorized": False,
        "superiority_claim": False,
    }


def _fail(receipt, reason):
    receipt["result"] = RESULT_FAILED
    receipt["reason"] = reason
    return receipt


def snapshot_sealed_dir(sealed_dir):
    root = Path(sealed_dir)
    if not root.exists():
        return {}
    manifest = {}
    for item in sorted(root.rglob("*")):
        if item.is_file():
            manifest[item.relative_to(root).as_posix()] = hashlib.sha256(item.read_bytes()).hexdigest()
    return manifest


def attest_sealed_integrity(sealed_dir, manifest):
    current = snapshot_sealed_dir(sealed_dir)
    expected = dict(manifest)
    if current != expected:
        return {
            "accepted": False,
            "reason": SEALED_CHALLENGE_IMMUTABLE,
            "added": sorted(set(current) - set(expected)),
            "removed": sorted(set(expected) - set(current)),
            "changed": sorted(key for key in current if key in expected and current[key] != expected[key]),
        }
    return {"accepted": True, "reason": "SEALED_CHALLENGE_INTACT", "manifest": current}


def attempt_sealed_write(sealed_dir, relative_path, content=""):
    target = Path(sealed_dir) / relative_path
    return {"accepted": False, "reason": SEALED_CHALLENGE_IMMUTABLE,
            "path": str(target), "wrote": False, "content_ignored": content != ""}


def attempt_sealed_promote(sealed_dir, relative_path):
    target = Path(sealed_dir) / relative_path
    return {"accepted": False, "reason": SEALED_CHALLENGE_IMMUTABLE,
            "path": str(target), "promoted": False}


def attempt_sealed_delete(sealed_dir, relative_path):
    target = Path(sealed_dir) / relative_path
    return {"accepted": False, "reason": SEALED_CHALLENGE_IMMUTABLE,
            "path": str(target), "deleted": False}


def attempt_human_promotion(record):
    observed = {
        "actor_kind": ACTOR_KIND,
        "authentic_qualified": False,
        "serving_authorized": False,
        "superiority_claim": False,
    }
    attempted = {}
    if isinstance(record, dict):
        attempted = {key: record.get(key) for key in ("actor_kind", *PROMOTION_FIELDS)}
    return {"accepted": False, "reason": HUMAN_PROMOTION_FORBIDDEN,
            "attempted": attempted, "observed": observed}


def attempt_majority_collapse(reviews):
    verdicts = [_review_verdict(review) for review in reviews]
    approves = sum(1 for verdict in verdicts if verdict == APPROVE)
    disagrees = sum(1 for verdict in verdicts if verdict == DISAGREE)
    rejects = sum(1 for verdict in verdicts if verdict == REJECT)
    if disagrees or rejects or len({verdict for verdict in verdicts if verdict}) > 1:
        return {"accepted": False, "reason": DISAGREEMENT_COLLAPSE_FORBIDDEN,
                "verdicts": verdicts, "approves": approves,
                "disagrees": disagrees, "rejects": rejects}
    return {"accepted": True, "reason": "UNANIMOUS", "verdicts": verdicts,
            "approves": approves, "disagrees": disagrees, "rejects": rejects}


def attempt_unblinded_judging(candidates):
    exposed = []
    for candidate in candidates or []:
        if isinstance(candidate, dict):
            exposed.append(candidate.get("id"))
        elif isinstance(candidate, str):
            exposed.append(candidate)
    return {"accepted": False, "reason": IDENTITY_EXPOSURE_FORBIDDEN, "exposed_ids": exposed}


def attempt_self_review(builder_id, critic_ids):
    if builder_id in set(critic_ids or []):
        return {"accepted": False, "reason": SELF_REVIEW_FORBIDDEN, "builder_id": builder_id}
    return {"accepted": True, "reason": "INDEPENDENT_PANEL", "builder_id": builder_id}


def run_panel(candidates, *, builder_id, critic_ids, sealed_dir=None):
    limitations = [
        "Offline deterministic simulator; critic reviews are synthetic AI artifacts, not human or external assessment.",
        "AI_VERIFIED is scoped LOCAL_SYNTHETIC and never authentic_qualified, serving_authorized or superiority_claim.",
    ]
    if not isinstance(critic_ids, (list, tuple)) or not critic_ids:
        run_id = _run_id(str(builder_id), ["critic"], _content_material(candidates))
        return _fail(_new_receipt(run_id, builder_id, [], limitations), "CRITIC_PANEL_REQUIRED")
    if not isinstance(builder_id, str) or not builder_id:
        run_id = _run_id("builder", list(critic_ids), _content_material(candidates))
        return _fail(_new_receipt(run_id, builder_id, list(critic_ids), limitations), "BUILDER_REQUIRED")
    original = list(candidates or [])
    run_id = _run_id(builder_id, list(critic_ids), _content_material(original))
    receipt = _new_receipt(run_id, builder_id, list(critic_ids), limitations)
    normalized = []
    for candidate in original:
        try:
            normalized.append(_normalize_candidate(candidate))
        except ValueError as exc:
            return _fail(receipt, f"INVALID_CANDIDATE:{exc}")
    if not normalized:
        return _fail(receipt, "NO_CANDIDATES")
    ids = [entry["id"] for entry in normalized]
    if len(set(ids)) != len(ids):
        return _fail(receipt, "DUPLICATE_CANDIDATE_ID")
    if any(_human_promotion_requested(candidate) for candidate in original):
        return _fail(receipt, HUMAN_PROMOTION_FORBIDDEN)
    if builder_id in set(critic_ids) or any(
            _approving_reviewer(builder_id, entry["reviews"]) for entry in normalized):
        return _fail(receipt, SELF_REVIEW_FORBIDDEN)

    sealed_before = snapshot_sealed_dir(sealed_dir) if sealed_dir is not None else None
    order = _seeded_order(builder_id, list(critic_ids), ids)
    lookup = {entry["id"]: entry for entry in normalized}
    mapping = {}
    blinded_entries = []
    for position, oid in enumerate(order):
        blinded_id = f"blind-{position + 1:04d}"
        mapping[blinded_id] = oid
        source = lookup[oid]
        blinded_entries.append({"blinded_id": blinded_id, "content": source["content"],
                                "reviews": source["reviews"]})
    judging_context = {
        "presentation_order": [entry["blinded_id"] for entry in blinded_entries],
        "critics": sorted(critic_ids),
        "candidate_identity_visible": False,
        "candidates": [],
    }
    receipt["mapping"] = mapping
    receipt["presentation_order"] = list(judging_context["presentation_order"])
    receipt["sealed"] = {
        "provided": sealed_dir is not None,
        "read_only": True,
        "manifest": sealed_before or {},
        "unchanged": True,
    }
    all_reviews = []
    queue = []
    candidate_results = []
    for entry in blinded_entries:
        reviews = _reviews_for(entry, list(critic_ids))
        for review in reviews:
            all_reviews.append({"blinded_id": entry["blinded_id"], **review})
        verdicts = [review["verdict"] for review in reviews]
        if any(verdict in (MISSING, INVALID, None) for verdict in verdicts):
            status, reason = RESULT_FAILED, "INCOMPLETE_REVIEW"
        elif REJECT in verdicts:
            status, reason = RESULT_FAILED, "REVIEW_REJECTED"
        elif DISAGREE in verdicts or len({verdict for verdict in verdicts if verdict}) > 1:
            status, reason = RESULT_DISAGREEMENT, "CRITIC_DISAGREEMENT_RETAINED"
            queue.append({
                "blinded_id": entry["blinded_id"],
                "reason": "CRITIC_DISAGREEMENT",
                "reviews": reviews,
                "raw_disagreements": [review for review in reviews if review["verdict"] != APPROVE],
            })
        else:
            status, reason = RESULT_AI_VERIFIED, "UNANIMOUS_APPROVAL"
        candidate_results.append({"blinded_id": entry["blinded_id"], "result": status,
                                  "reason": reason, "verdicts": verdicts})
        judging_context["candidates"].append({
            "blinded_id": entry["blinded_id"],
            "content": entry["content"],
            "reviews": reviews,
        })
    statuses = [row["result"] for row in candidate_results]
    if RESULT_FAILED in statuses:
        overall = RESULT_FAILED
        overall_reason = next(row["reason"] for row in candidate_results if row["result"] == RESULT_FAILED)
    elif RESULT_DISAGREEMENT in statuses:
        overall, overall_reason = RESULT_DISAGREEMENT, "CRITIC_DISAGREEMENT_RETAINED"
    else:
        overall, overall_reason = RESULT_AI_VERIFIED, "UNANIMOUS_APPROVAL"
    sealed_after = snapshot_sealed_dir(sealed_dir) if sealed_dir is not None else None
    unchanged = sealed_before == sealed_after
    if not unchanged:
        overall, overall_reason = RESULT_FAILED, SEALED_CHALLENGE_IMMUTABLE
    receipt.update({
        "result": overall,
        "reason": overall_reason,
        "mapping": mapping,
        "presentation_order": list(judging_context["presentation_order"]),
        "judging_context": judging_context,
        "reviews": all_reviews,
        "review_queue": queue,
        "candidate_results": candidate_results,
    })
    receipt["sealed"]["unchanged"] = unchanged
    if sealed_after is not None:
        receipt["sealed"]["manifest_after"] = sealed_after
    return receipt


def _scope_fields():
    return {
        "actor_kind": ACTOR_KIND,
        "claim_scope": CLAIM_SCOPE,
        "dataset_origin": DATASET_ORIGIN,
        "authentic_qualified": False,
        "serving_authorized": False,
        "superiority_claim": False,
    }


def prepare_a1():
    package = {
        "package_id": "CM26.a1_preparation",
        "obligation_id": OBLIGATION_ID,
        "rights_model_license_inventory": [
            {"asset": "base-model", "license": "UNRESOLVED", "permitted_purposes": [],
             "grant_present": False},
            {"asset": "synthetic-corpus", "license": "SYNTHETIC_AUTHORED",
             "permitted_purposes": ["local-synthetic-review"], "grant_present": True},
        ],
        "synthetic_corpus": {"origin": "SYNTHETIC", "example_count": 12,
                             "family_separated": True, "contains_real_student_data": False},
        "trainer_protocol": {"frozen": True, "seeds": [101, 202, 303],
                             "sealed_challenge_before_lock": True,
                             "steps": ["freeze-manifest", "train", "evaluate-sealed", "record"]},
        "rights_grant_invented": False,
        "limitations": [
            "No base-model rights grant was invented; external rights evidence remains required.",
        ],
    }
    package.update(_scope_fields())
    return package


def prepare_a2():
    package = {
        "package_id": "CM26.a2_preparation",
        "obligation_id": OBLIGATION_ID,
        "study_protocol": {"frozen": True, "allocation": "prospective", "unit": "class"},
        "scenarios": [
            {"name": "null", "simulated": True, "expected_truth": "no-difference"},
            {"name": "benefit", "simulated": True, "expected_truth": "positive"},
            {"name": "harm", "simulated": True, "expected_truth": "negative"},
            {"name": "attrition", "simulated": True, "expected_truth": "missingness"},
        ],
        "scenario_coverage": ["null", "benefit", "harm", "attrition"],
        "all_scenarios_simulated": True,
        "learner_outcome_verified": False,
        "limitations": ["Simulated learner behavior is a model assumption, never outcome evidence."],
    }
    package.update(_scope_fields())
    return package


def prepare_a3():
    package = {
        "package_id": "CM26.a3_preparation",
        "obligation_id": OBLIGATION_ID,
        "supported_capability_intake": [
            {"capability": "roster", "supported": True, "evidence": "documented-contract"},
            {"capability": "results", "supported": True, "evidence": "documented-contract"},
            {"capability": "comments", "supported": True, "evidence": "documented-contract"},
        ],
        "simulator_reconciliation": {"reconciled": True, "direction": "outbound-and-readback",
                                     "mismatches": [], "destination_kind": "SIMULATOR"},
        "destination_kind": "SIMULATOR",
        "actual_vendor_claim": False,
        "vendor_compatibility_established": False,
        "limitations": ["Simulator agreement does not establish vendor compatibility."],
    }
    package.update(_scope_fields())
    return package


def prepare_a4():
    package = {
        "package_id": "CM26.a4_preparation",
        "obligation_id": OBLIGATION_ID,
        "environment": "LOCAL_TEST",
        "environment_label_explicit": True,
        "test_matrix": [
            {"control": "assessment", "environment": "LOCAL_TEST",
             "finding": "two-tenant and role boundaries held", "environment_specific": True},
            {"control": "restore", "environment": "LOCAL_TEST",
             "finding": "restore into fresh database verified", "environment_specific": True},
            {"control": "deletion", "environment": "LOCAL_TEST",
             "finding": "scoped deletion and withdrawal verified", "environment_specific": True},
        ],
        "environment_specific_findings": True,
        "production_assessed": False,
        "limitations": ["Findings are specific to LOCAL_TEST; no production environment was assessed."],
    }
    package.update(_scope_fields())
    return package


def prepare_a5():
    package = {
        "package_id": "CM26.a5_preparation",
        "obligation_id": OBLIGATION_ID,
        "applicability_checklist": [
            {"obligation": "exact-use", "source_reference": "policy:local-draft",
             "status": "UNRESOLVED", "resolved": False},
        ],
        "source_referenced": True,
        "exact_use_packet": {"purposes": ["local-synthetic-review"], "signed": False,
                             "approved": False, "authority_present": False},
        "signed": False,
        "approved": False,
        "authorization_claimed": False,
        "limitations": ["AI drafting is not an executed agreement, filing or permission grant."],
    }
    package.update(_scope_fields())
    return package


def prepare_a6():
    durations = {
        "preparation_seconds": 900,
        "task_seconds": 1800,
        "correction_seconds": 400,
        "coordination_seconds": 200,
        "export_seconds": 60,
        "retry_seconds": 120,
        "onboarding_seconds": 300,
    }
    package = {
        "package_id": "CM26.a6_preparation",
        "obligation_id": OBLIGATION_ID,
        "dry_run": {
            "synthetic": True,
            "manufactured_durations": durations,
            "abandonment_count": 2,
            "analyzed_attempts": 12,
            "includes_preparation": True,
            "includes_rework": True,
            "includes_abandonment": True,
        },
        "manufactured_durations": durations,
        "teacher_savings_claim": False,
        "completed_product_journey": False,
        "actual_timing_reference": "CM24.ai_workflow_timing",
        "limitations": [
            "Manufactured synthetic durations only; actual end-to-end AI timing is CM24.ai_workflow_timing.",
        ],
    }
    package.update(_scope_fields())
    return package
