"""Admit a reviewed retrieval-prototype catalog without promoting a model.

Prototype text changes the model's retrieval vocabulary and can materially
change teacher-facing suggestions.  This command therefore binds every
external excerpt to the exact catalog text, source revision and source-register
entry, then requires two independent curriculum reviews plus an explicit legal
rights record for retrieval-catalog use.  It emits a report only; model
training, deployment and promotion remain separate acceptance gates.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path


REVIEW_DIMENSIONS = ("factual_accuracy", "curriculum_alignment", "retrieval_suitability")
REVIEW_DECISIONS = {"approve", "reject", "revise"}


def _sha256(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _canonical(value) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _file_hash(path: Path) -> str:
    return _sha256(path.read_bytes())


def _registry(document, key):
    if not isinstance(document, dict):
        raise ValueError(f"{key} registry must be an object")
    if isinstance(document.get(key), dict):
        return document[key]
    return document


def _aware(value, row_id, errors):
    if not isinstance(value, str):
        errors.append({"id": row_id, "code": "REVIEW_TIMESTAMP_INVALID"})
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        errors.append({"id": row_id, "code": "REVIEW_TIMESTAMP_INVALID"})
        return None
    if parsed.tzinfo is None:
        errors.append({"id": row_id, "code": "REVIEW_TIMESTAMP_INVALID"})
        return None
    return parsed


def prototype_identity(catalog_id, concept_id, prototype_index, prototype):
    """Return the immutable identity reviewers sign, without reviewer fields."""
    return {
        "catalog_id": catalog_id,
        "concept_id": concept_id,
        "prototype_index": prototype_index,
        "text_sha256": _sha256(prototype["text"].encode("utf-8")),
        "source_id": prototype["source_id"],
        "revision_content_sha256": prototype["revision_content_sha256"],
    }


def prototype_content_hash(catalog_id, concept_id, prototype_index, prototype):
    return _sha256(_canonical(prototype_identity(catalog_id, concept_id, prototype_index, prototype)))


def _validate_review(review, *, role, row_id, expected_hash, source_id, revision_hash,
                     reviewers, now, errors):
    if not isinstance(review, dict):
        errors.append({"id": row_id, "code": f"{role.upper()}_REQUIRED"})
        return None
    reviewer_id = review.get("reviewer_id")
    authority = reviewers.get(reviewer_id, {})
    if not authority.get("active") or not authority.get("curriculum_reviewer"):
        errors.append({"id": row_id, "code": "REVIEWER_NOT_AUTHORIZED", "reviewer_id": reviewer_id})
    if review.get("content_hash") != expected_hash:
        errors.append({"id": row_id, "code": "REVIEW_CONTENT_HASH_MISMATCH"})
    decision = review.get("decision")
    if decision not in REVIEW_DECISIONS:
        errors.append({"id": row_id, "code": "REVIEW_DECISION_INVALID"})
    scores = review.get("scores")
    if not isinstance(scores, dict) or set(scores) != set(REVIEW_DIMENSIONS):
        errors.append({"id": row_id, "code": "REVIEW_SCORES_INVALID"})
    elif any(scores[dimension] not in {"pass", "revise", "fail"} for dimension in REVIEW_DIMENSIONS):
        errors.append({"id": row_id, "code": "REVIEW_SCORES_INVALID"})
    if decision == "approve" and isinstance(scores, dict) and any(
        scores.get(dimension) != "pass" for dimension in REVIEW_DIMENSIONS
    ):
        errors.append({"id": row_id, "code": "APPROVAL_REQUIRES_PASS_SCORES"})
    evidence = review.get("evidence")
    if not isinstance(evidence, list) or not evidence:
        errors.append({"id": row_id, "code": "REVIEW_EVIDENCE_REQUIRED"})
    else:
        for item in evidence:
            if not isinstance(item, dict) or item.get("source_id") != source_id:
                errors.append({"id": row_id, "code": "REVIEW_SOURCE_MISMATCH"})
                continue
            if item.get("revision_content_sha256") != revision_hash:
                errors.append({"id": row_id, "code": "REVIEW_REVISION_MISMATCH"})
            if not isinstance(item.get("span_sha256"), str) or not re.fullmatch(
                r"[a-f0-9]{64}", item["span_sha256"]
            ):
                errors.append({"id": row_id, "code": "REVIEW_SPAN_HASH_REQUIRED"})
    reviewed_at = _aware(review.get("reviewed_at"), row_id, errors)
    if reviewed_at is not None and reviewed_at > now:
        errors.append({"id": row_id, "code": "REVIEW_IN_FUTURE"})
    return review


def _rights_error(rights, source_id, revision_hash):
    record = rights.get(source_id)
    if not isinstance(record, dict):
        return "RIGHTS_MISSING"
    if record.get("status") != "AUTHORIZED":
        return "RIGHTS_NOT_AUTHORIZED"
    purposes = record.get("purposes")
    if not isinstance(purposes, list) or not {"retrieval-catalog", "model-serving"} <= set(purposes):
        return "RIGHTS_PURPOSE_MISSING"
    if not isinstance(record.get("evidence_sha256"), str) or not re.fullmatch(
        r"[a-f0-9]{64}", record["evidence_sha256"]
    ):
        return "RIGHTS_EVIDENCE_REQUIRED"
    revisions = record.get("revision_content_sha256s")
    if revisions is None:
        revisions = [record.get("revision_content_sha256")]
    if not isinstance(revisions, list):
        return "RIGHTS_REVISION_NOT_COVERED"
    if revision_hash not in revisions:
        return "RIGHTS_REVISION_NOT_COVERED"
    return None


def admit(args):
    catalog = json.loads(args.catalog.read_text(encoding="utf-8"))
    source_register = json.loads(args.source_register.read_text(encoding="utf-8"))
    reviewers = _registry(json.loads(args.reviewers.read_text(encoding="utf-8")), "reviewers")
    rights = _registry(json.loads(args.rights.read_text(encoding="utf-8")), "rights")
    reviews = [
        json.loads(line) for line in args.review_batch.read_text(encoding="utf-8").splitlines() if line.strip()
    ]
    errors = []
    if not str(catalog.get("status", "")).startswith("EXPERIMENTAL_"):
        errors.append({"code": "CATALOG_NOT_EXPERIMENTAL"})
    if catalog.get("promotion_allowed") is not False:
        errors.append({"code": "CATALOG_PROMOTION_FLAG_INVALID"})
    if catalog.get("source_register_id") != source_register.get("id"):
        errors.append({"code": "SOURCE_REGISTER_ID_MISMATCH"})
    if catalog.get("source_register_sha256") != _file_hash(args.source_register):
        errors.append({"code": "SOURCE_REGISTER_HASH_MISMATCH"})
    source_by_id = {source.get("id"): source for source in source_register.get("sources", [])}
    expected = []
    for concept_id, concept in sorted(catalog.get("prototypes", {}).items()):
        for prototype_index, prototype in enumerate(concept.get("external_prototypes", [])):
            row_id = f"{concept_id}:{prototype_index}"
            identity = prototype_identity(catalog["id"], concept_id, prototype_index, prototype)
            expected.append((row_id, identity, prototype))
    review_by_key = {}
    for review in reviews:
        key = f"{review.get('concept_id')}:{review.get('prototype_index')}"
        if key in review_by_key:
            errors.append({"id": review.get("id"), "code": "DUPLICATE_PROTOTYPE_REVIEW"})
        review_by_key[key] = review
    expected_row_ids = {row_id for row_id, _, _ in expected}
    for key, review in review_by_key.items():
        if key not in expected_row_ids:
            errors.append({"id": review.get("id"), "code": "REVIEW_TARGET_UNKNOWN"})
    for row_id, identity, prototype in expected:
        source_id = identity["source_id"]
        source = source_by_id.get(source_id)
        if source is None:
            errors.append({"id": row_id, "code": "SOURCE_NOT_REGISTERED"})
        else:
            if source.get("revision_content_sha256") != identity["revision_content_sha256"]:
                errors.append({"id": row_id, "code": "SOURCE_REVISION_HASH_MISMATCH"})
            rights_error = _rights_error(rights, source_id, identity["revision_content_sha256"])
            if rights_error:
                errors.append({"id": row_id, "code": rights_error, "source_id": source_id})
        review = review_by_key.get(row_id)
        if review is None:
            errors.append({"id": row_id, "code": "REVIEW_1_REQUIRED"})
            errors.append({"id": row_id, "code": "REVIEW_2_REQUIRED"})
            continue
        if review.get("catalog_id") != catalog["id"] or review.get("text_sha256") != identity["text_sha256"]:
            errors.append({"id": row_id, "code": "REVIEW_IDENTITY_MISMATCH"})
        review_1 = _validate_review(
            review.get("review_1"), role="review_1", row_id=row_id,
            expected_hash=prototype_content_hash(catalog["id"], identity["concept_id"], identity["prototype_index"], prototype),
            source_id=source_id, revision_hash=identity["revision_content_sha256"], reviewers=reviewers,
            now=args.now, errors=errors,
        )
        review_2 = _validate_review(
            review.get("review_2"), role="review_2", row_id=row_id,
            expected_hash=prototype_content_hash(catalog["id"], identity["concept_id"], identity["prototype_index"], prototype),
            source_id=source_id, revision_hash=identity["revision_content_sha256"], reviewers=reviewers,
            now=args.now, errors=errors,
        )
        if review_1 and review_2:
            if review_1.get("reviewer_id") == review_2.get("reviewer_id"):
                errors.append({"id": row_id, "code": "REVIEWERS_NOT_INDEPENDENT"})
            if review_1.get("decision") != "approve" or review_2.get("decision") != "approve":
                errors.append({"id": row_id, "code": "REVIEW_NOT_APPROVED"})
            if review_1.get("scores") != review_2.get("scores"):
                errors.append({"id": row_id, "code": "REVIEW_SCORE_DISAGREEMENT"})
        if not prototype.get("reviewed"):
            errors.append({"id": row_id, "code": "CATALOG_MARKED_UNREVIEWED"})
    missing = sorted({row_id for row_id, _, _ in expected} - set(review_by_key))
    errors.extend({"id": row_id, "code": "PROTOTYPE_REVIEW_MISSING"} for row_id in missing)
    row_error_ids = {error.get("id") for error in errors if error.get("id") is not None}
    reviewed = sorted(row_id for row_id, _, _ in expected if row_id not in row_error_ids)
    report = {
        "schema_version": 1,
        "id": "khtn8-prototype-catalog-admission-v1",
        "status": "ADMITTED_REVIEWED_CATALOG" if not errors else "REJECTED",
        "admitted": not errors,
        "promotion_allowed": False,
        "catalog_id": catalog.get("id"),
        "catalog_sha256": _file_hash(args.catalog),
        "source_register_id": source_register.get("id"),
        "source_register_sha256": _file_hash(args.source_register),
        "review_batch_sha256": _file_hash(args.review_batch),
        "reviewers_sha256": _file_hash(args.reviewers),
        "rights_sha256": _file_hash(args.rights),
        "prototype_count": len(expected),
        "submitted_review_count": len(review_by_key),
        "reviewed_prototype_count": len(reviewed),
        "errors": errors,
        "review_policy": "two independent active curriculum reviewers per excerpt; preserve disagreement rather than silently accepting",
        "rights_policy": "each source revision must have explicit AUTHORIZED retrieval-catalog and model-serving purposes",
        "limitations": [
            "Catalog admission does not authorize learner observations, model promotion or redistribution beyond the rights record.",
            "A reviewed excerpt is retrieval vocabulary evidence, not a curriculum label or learner correctness annotation.",
        ],
    }
    if args.output.exists():
        raise FileExistsError(f"Refusing to overwrite prototype admission report: {args.output}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"admitted": report["admitted"], "errors": len(errors), "prototypes": len(expected)}))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--source-register", type=Path, required=True)
    parser.add_argument("--review-batch", type=Path, required=True)
    parser.add_argument("--reviewers", type=Path, required=True)
    parser.add_argument("--rights", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--now", type=lambda value: datetime.fromisoformat(value.replace("Z", "+00:00")),
                        default=datetime.now(timezone.utc))
    args = parser.parse_args()
    report = admit(args)
    if not report["admitted"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
