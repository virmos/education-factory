"""Admit independently reviewed curriculum labels without granting data rights.

The ontology is a vocabulary contract, not an observation corpus.  This
command verifies that every requested concept has exact source evidence and a
review bound to the immutable draft row.  Train/dev review needs one active
curriculum reviewer; sealed use needs two independent reviewers and an
adjudication when their decisions or scores differ.  A successful result
still does not authorize model training or redistribution: observation rights
and reviewer contracts are checked separately by ``admit_reviewed_corpus``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path


REVIEW_FIELDS = (
    "id",
    "concept_id",
    "official_unit_id",
    "title",
    "draft_description",
    "curriculum_pages",
    "evidence_status",
    "source_rights_status",
    "review_questions",
)
REVIEW_DIMENSIONS = ("scope", "wording", "boundary", "assessment")
REVIEW_DECISIONS = {"approve", "reject", "revise"}
ALLOWED_SOURCE_RIGHTS = {"REFERENCE_ONLY", "AUTHORIZED"}


def _sha256(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _canonical(value) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def review_content_hash(row: dict) -> str:
    """Hash only immutable draft fields so a reviewer cannot be rebound silently."""
    return _sha256(_canonical({field: row.get(field) for field in REVIEW_FIELDS}))


def _file_hash(path: Path) -> str:
    return _sha256(path.read_bytes())


def _read_jsonl(path: Path) -> list[dict]:
    rows = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            value = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid review JSON at line {line_number}: {exc.msg}") from exc
        if not isinstance(value, dict):
            raise ValueError(f"Review row {line_number} must be an object")
        rows.append(value)
    return rows


def _registry(document: dict) -> dict:
    if isinstance(document.get("reviewers"), dict):
        return document["reviewers"]
    if isinstance(document, dict):
        return document
    raise ValueError("Reviewer registry must be an object")


def _aware_datetime(value, code, errors):
    if not isinstance(value, str):
        errors.append({"code": code, "detail": "reviewed_at must be an ISO timestamp"})
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        errors.append({"code": code, "detail": "reviewed_at must be an ISO timestamp"})
        return None
    if parsed.tzinfo is None:
        errors.append({"code": code, "detail": "reviewed_at must include a timezone"})
        return None
    return parsed


def _validate_evidence(review, expected_pages, source_hash, row_id, errors):
    evidence = review.get("evidence")
    if not isinstance(evidence, list) or not evidence:
        errors.append({"id": row_id, "code": "REVIEW_EVIDENCE_REQUIRED"})
        return
    for item in evidence:
        if not isinstance(item, dict):
            errors.append({"id": row_id, "code": "REVIEW_EVIDENCE_INVALID"})
            continue
        if not isinstance(item.get("source_id"), str) or not item["source_id"].strip():
            errors.append({"id": row_id, "code": "REVIEW_SOURCE_ID_REQUIRED"})
        if item.get("source_sha256") != source_hash:
            errors.append({"id": row_id, "code": "REVIEW_SOURCE_HASH_MISMATCH"})
        if type(item.get("page")) is not int or item["page"] not in expected_pages:
            errors.append({"id": row_id, "code": "REVIEW_PAGE_OUTSIDE_CONCEPT"})
        if not isinstance(item.get("span_sha256"), str) or not re.fullmatch(r"[a-f0-9]{64}", item["span_sha256"]):
            errors.append({"id": row_id, "code": "REVIEW_SPAN_HASH_REQUIRED"})


def _validate_review(review, *, role, row, reviewers, source_hash, errors, now):
    row_id = row["id"]
    if not isinstance(review, dict):
        errors.append({"id": row_id, "code": f"{role.upper()}_REQUIRED"})
        return None
    reviewer_id = review.get("reviewer_id")
    authority = reviewers.get(reviewer_id, {})
    if not authority.get("active") or not authority.get("curriculum_reviewer"):
        errors.append({"id": row_id, "code": "REVIEWER_NOT_AUTHORIZED", "reviewer_id": reviewer_id})
    if role == "adjudication" and not authority.get("adjudicator"):
        errors.append({"id": row_id, "code": "ADJUDICATOR_NOT_AUTHORIZED", "reviewer_id": reviewer_id})
    if review.get("content_hash") != review_content_hash(row):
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
    _validate_evidence(review, row["curriculum_pages"], source_hash, row_id, errors)
    reviewed_at = _aware_datetime(review.get("reviewed_at"), "REVIEW_TIMESTAMP_INVALID", errors)
    if reviewed_at is not None and reviewed_at > now:
        errors.append({"id": row_id, "code": "REVIEW_IN_FUTURE"})
    return review


def _required_ids(ontology, scope):
    concepts = ontology.get("concepts", [])
    if scope == "new":
        concepts = [item for item in concepts if item.get("label_role") == "new_curriculum_candidate"]
    return [item["id"] for item in concepts]


def admit(args):
    ontology = json.loads(args.draft_ontology.read_text(encoding="utf-8"))
    reviewers = _registry(json.loads(args.reviewers.read_text(encoding="utf-8")))
    rows = _read_jsonl(args.review_batch)
    errors = []
    if ontology.get("status") != "DRAFT_PENDING_SUBJECT_REVIEW":
        errors.append({"code": "ONTOLOGY_NOT_PENDING_REVIEW"})
    concepts = {item.get("id"): item for item in ontology.get("concepts", []) if isinstance(item, dict)}
    expected_ids = _required_ids(ontology, args.scope)
    seen = {}
    for row in rows:
        row_id = row.get("id")
        concept_id = row.get("concept_id")
        if concept_id in seen:
            errors.append({"id": row_id, "code": "DUPLICATE_CONCEPT_REVIEW"})
        seen[concept_id] = row_id
        concept = concepts.get(concept_id)
        if concept is None:
            errors.append({"id": row_id, "code": "UNKNOWN_CONCEPT"})
            continue
        for field, expected in {
            "official_unit_id": concept.get("official_unit_id"),
            "title": concept.get("title"),
            "draft_description": concept.get("description"),
            "curriculum_pages": concept.get("official_printed_pages"),
        }.items():
            if row.get(field) != expected:
                errors.append({"id": row_id, "code": "DRAFT_FIELD_MISMATCH", "field": field})
        if row.get("evidence_status") != "EXACT_PASSAGE_REVIEWED":
            errors.append({"id": row_id, "code": "EXACT_EVIDENCE_NOT_RECORDED"})
        if row.get("source_rights_status") not in ALLOWED_SOURCE_RIGHTS:
            errors.append({"id": row_id, "code": "SOURCE_RIGHTS_STATUS_INVALID"})
        review_1 = _validate_review(
            row.get("review_1"), role="review_1", row=row, reviewers=reviewers,
            source_hash=ontology.get("curriculum_reference", {}).get("pdf_sha256"),
            errors=errors, now=args.now,
        )
        review_2 = row.get("review_2")
        if args.mode == "full":
            review_2 = _validate_review(
                review_2, role="review_2", row=row, reviewers=reviewers,
                source_hash=ontology.get("curriculum_reference", {}).get("pdf_sha256"),
                errors=errors, now=args.now,
            )
        elif review_2 is not None:
            review_2 = _validate_review(
                review_2, role="review_2", row=row, reviewers=reviewers,
                source_hash=ontology.get("curriculum_reference", {}).get("pdf_sha256"),
                errors=errors, now=args.now,
            )
        if review_1 and review_2 and review_1.get("reviewer_id") == review_2.get("reviewer_id"):
            errors.append({"id": row_id, "code": "REVIEWERS_NOT_INDEPENDENT"})
        if review_1 and review_2 and (
            review_1.get("decision") != "approve"
            or review_2.get("decision") != "approve"
            or review_1.get("decision") != review_2.get("decision")
            or review_1.get("scores") != review_2.get("scores")
        ):
            adjudication = _validate_review(
                row.get("adjudication"), role="adjudication", row=row, reviewers=reviewers,
                source_hash=ontology.get("curriculum_reference", {}).get("pdf_sha256"),
                errors=errors, now=args.now,
            )
            if not adjudication or adjudication.get("decision") != "approve":
                errors.append({"id": row_id, "code": "UNRESOLVED_REVIEW_DISAGREEMENT"})
        elif review_1 and review_1.get("decision") != "approve":
            errors.append({"id": row_id, "code": "REVIEW_NOT_APPROVED"})
        elif row.get("adjudication") is not None:
            _validate_review(
                row["adjudication"], role="adjudication", row=row, reviewers=reviewers,
                source_hash=ontology.get("curriculum_reference", {}).get("pdf_sha256"),
                errors=errors, now=args.now,
            )
    missing = sorted(set(expected_ids) - set(seen))
    errors.extend({"concept_id": concept_id, "code": "CONCEPT_REVIEW_MISSING"} for concept_id in missing)
    if args.mode == "full":
        # A sealed vocabulary must have a second independent approval for every row.
        errors.extend(
            {"concept_id": concept_id, "code": "SEALED_REVIEW_MISSING"}
            for concept_id, row_id in ((cid, seen.get(cid)) for cid in expected_ids)
            if row_id is not None
            and next((row for row in rows if row.get("id") == row_id), {}).get("review_2") is None
        )
    row_error_ids = {error.get("id") for error in errors if error.get("id") is not None}
    submitted = sorted(set(expected_ids) & set(seen))
    reviewed = sorted(
        row.get("concept_id") for row in rows
        if row.get("concept_id") in expected_ids and row.get("id") not in row_error_ids
    )
    report = {
        "schema_version": 1,
        "id": "khtn8-curriculum-ontology-admission-v1",
        "status": "REVIEWED_FOR_SEALED_USE" if args.mode == "full" and not errors else (
            "REVIEWED_FOR_TRAIN_DEV" if args.mode == "train-dev" and not errors else "REJECTED"
        ),
        "admitted": not errors,
        "ontology_review_complete": not errors,
        "training_authorized": False,
        "promotion_allowed": False,
        "mode": args.mode,
        "scope": args.scope,
        "ontology_id": ontology.get("id"),
        "ontology_sha256": _file_hash(args.draft_ontology),
        "review_batch_sha256": _file_hash(args.review_batch),
        "reviewers_sha256": _file_hash(args.reviewers),
        "required_concepts": expected_ids,
        "submitted_concepts": submitted,
        "reviewed_concepts": reviewed,
        "missing_concepts": missing,
        "errors": errors,
        "reviewer_policy": {
            "train_dev": "one active curriculum reviewer with exact evidence",
            "sealed": "two independent active curriculum reviewers; adjudication on disagreement",
        },
        "limitations": [
            "Ontology review does not grant observation training rights or authorize redistribution.",
            "Descriptions remain bounded curriculum vocabulary; learner labels need separate reviewed observations.",
            "The sealed status applies to the vocabulary review only; sealed observations remain custodian-held.",
        ],
    }
    if args.output.exists():
        raise FileExistsError(f"Refusing to overwrite ontology admission report: {args.output}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"admitted": report["admitted"], "errors": len(errors), "output": str(args.output)}))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--draft-ontology", type=Path, required=True)
    parser.add_argument("--review-batch", type=Path, required=True)
    parser.add_argument("--reviewers", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--mode", choices=["train-dev", "full"], default="train-dev")
    parser.add_argument("--scope", choices=["new", "all"], default="all")
    parser.add_argument("--now", type=lambda value: datetime.fromisoformat(value.replace("Z", "+00:00")),
                        default=datetime.now(timezone.utc))
    args = parser.parse_args()
    report = admit(args)
    if not report["admitted"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
