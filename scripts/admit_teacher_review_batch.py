"""Validate a completed teacher review packet and prepare train/dev rows.

The review packet builder deliberately withholds candidate labels.  This
command is the custodian boundary after a reviewer returns a copy of that
packet: it binds the packet to the original observation and source metadata,
checks exact passage evidence and reviewer authority, turns the selected
concepts into labels, and then runs the normal rights/provenance validator.

``review-only`` is useful before rights are finalized.  ``admit`` is fail
closed: it writes a training handoff only when the content is published, the
rights registry authorizes model training, the rows are non-generated, and all
ordinary dataset checks pass.  Neither mode permits sealed rows or model
promotion.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from khtn.ai.relevance_model import file_hash
from ml.data_contract import Observation, validate_dataset


PACKET_FIELDS = {
    "packet_row_id",
    "observation_id",
    "text",
    "content_id",
    "proposed_split",
    "concept_options",
    "source_evidence",
    "review_questions",
    "review_1",
    "review_2",
    "adjudication",
}
REVIEW_DECISIONS = {"approve", "reject", "revise"}
HEX64 = re.compile(r"^[a-f0-9]{64}$")


def _sha(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _canonical(value) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _packet_row_hash(row: dict) -> str:
    immutable = {field: row.get(field) for field in sorted(PACKET_FIELDS - {"review_1", "review_2", "adjudication"})}
    return _sha(_canonical(immutable))


def _candidate_label_commitment(row: dict) -> str:
    return _sha(_canonical({"id": row["id"], "labels": row["labels"], "no_match": row["no_match"]}))


def _aware(value, *, row_id: str, errors: list[dict]):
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


def _registry(document: dict, key: str) -> dict:
    if not isinstance(document, dict):
        raise ValueError(f"{key} registry must be an object")
    value = document.get(key)
    return value if isinstance(value, dict) else document


def _read_jsonl(path: Path) -> list[dict]:
    rows = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        value = json.loads(line)
        if not isinstance(value, dict):
            raise ValueError(f"row {number} must be an object")
        rows.append(value)
    if not rows:
        raise ValueError("review packet is empty")
    return rows


def _source_evidence(row: dict, review: dict, *, row_id: str, errors: list[dict]):
    sources = {item.get("source_id"): item for item in row.get("source_evidence", [])}
    evidence = review.get("evidence") if isinstance(review, dict) else None
    if not isinstance(evidence, list) or not evidence:
        errors.append({"id": row_id, "code": "REVIEW_EVIDENCE_REQUIRED"})
        return
    for item in evidence:
        if not isinstance(item, dict) or item.get("source_id") not in sources:
            errors.append({"id": row_id, "code": "REVIEW_SOURCE_MISMATCH"})
            continue
        source = sources[item["source_id"]]
        if item.get("revision_content_sha256") != source.get("revision_content_sha256"):
            errors.append({"id": row_id, "code": "REVIEW_REVISION_MISMATCH"})
        span = item.get("span_sha256")
        if not isinstance(span, str) or not HEX64.fullmatch(span):
            errors.append({"id": row_id, "code": "REVIEW_SPAN_HASH_REQUIRED"})


def _reviewer(review: dict | None, *, role: str, row: dict, reviewers: dict, now: datetime,
              expected_concepts: set[str], errors: list[dict]):
    row_id = row["packet_row_id"]
    if review is None:
        if role == "review_1":
            errors.append({"id": row_id, "code": "REVIEW_1_REQUIRED"})
        return None
    if not isinstance(review, dict):
        errors.append({"id": row_id, "code": "REVIEW_OBJECT_INVALID", "role": role})
        return None
    reviewer_id = review.get("reviewer_id")
    authority = reviewers.get(reviewer_id, {})
    if not authority.get("active") or not authority.get("curriculum_reviewer"):
        errors.append({"id": row_id, "code": "REVIEWER_NOT_AUTHORIZED", "reviewer_id": reviewer_id})
    if review.get("packet_row_hash") != _packet_row_hash(row):
        errors.append({"id": row_id, "code": "REVIEW_PACKET_HASH_MISMATCH", "role": role})
    decision = review.get("decision")
    if decision not in REVIEW_DECISIONS:
        errors.append({"id": row_id, "code": "REVIEW_DECISION_INVALID", "role": role})
    selected = review.get("selected_concept_ids")
    if not isinstance(selected, list) or len(selected) != len(set(selected)) or not set(selected) <= expected_concepts:
        errors.append({"id": row_id, "code": "SELECTED_CONCEPTS_INVALID", "role": role})
    elif decision == "approve" and not selected:
        errors.append({"id": row_id, "code": "APPROVAL_REQUIRES_CONCEPT", "role": role})
    _source_evidence(row, review, row_id=row_id, errors=errors)
    reviewed_at = _aware(review.get("reviewed_at"), row_id=row_id, errors=errors)
    if reviewed_at is not None and reviewed_at > now:
        errors.append({"id": row_id, "code": "REVIEW_IN_FUTURE", "role": role})
    return review


def _same_decision(first: dict, second: dict) -> bool:
    return (
        first.get("decision") == second.get("decision")
        and first.get("selected_concept_ids") == second.get("selected_concept_ids")
    )


def _observation(candidate: dict, packet_row: dict, review: dict, content_id: str) -> Observation:
    selected = list(review.get("selected_concept_ids", []))
    labels = {concept["id"]: int(concept["id"] in selected) for concept in packet_row["concept_options"]}
    record = dict(candidate)
    record.update({
        "text": packet_row["text"],
        "content_version": content_id,
        "labels": labels,
        "ambiguous": len(selected) > 1,
        "no_match": not selected,
        "split": packet_row["proposed_split"],
        "reviews": [],
        "adjudication": None,
    })
    observation = Observation.model_validate(record)
    observation_hash = observation.review_hash()
    converted = []
    for item in (review,):
        converted.append({
            "reviewer_id": item["reviewer_id"],
            "decision": "agree" if item["decision"] == "approve" else "disagree",
            "content_hash": observation_hash,
        })
    record["reviews"] = converted
    return Observation.model_validate(record)


def validate_packet(args):
    packet = _read_jsonl(args.packet)
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    content = json.loads(args.content.read_text(encoding="utf-8"))
    protocol = json.loads(args.protocol.read_text(encoding="utf-8"))
    reviewers = _registry(json.loads(args.reviewers.read_text(encoding="utf-8")), "reviewers")
    candidate_rows = _read_jsonl(args.candidate_data)
    candidate_by_id = {row.get("id"): row for row in candidate_rows}
    errors: list[dict] = []
    if manifest.get("status") != "CUSTODIAN_WITHHELD_LABEL_COMMITMENTS":
        errors.append({"code": "MANIFEST_STATUS_INVALID"})
    if manifest.get("packet_sha256") != file_hash(args.packet):
        errors.append({"code": "PACKET_HASH_MISMATCH"})
    if manifest.get("data_sha256") != file_hash(args.candidate_data):
        errors.append({"code": "CANDIDATE_DATA_HASH_MISMATCH"})
    if content.get("status") not in {"DRAFT_PENDING_SUBJECT_REVIEW", "PUBLISHED"}:
        errors.append({"code": "CONTENT_STATUS_INVALID"})
    content_options = content.get("concepts", [])
    concept_ids = {item.get("id") for item in content_options}
    rows_by_packet_id = {row.get("packet_row_id"): row for row in packet}
    manifest_rows = {row.get("packet_row_id"): row for row in manifest.get("rows", [])}
    if len(rows_by_packet_id) != len(packet):
        errors.append({"code": "DUPLICATE_PACKET_ROW"})
    for unexpected in sorted(set(manifest_rows) - set(rows_by_packet_id)):
        errors.append({"id": unexpected, "code": "UNEXPECTED_MANIFEST_ROW"})
    now = args.now or datetime.now(timezone.utc)
    output_records = []
    reviewed = 0
    for packet_row in packet:
        row_id = packet_row.get("packet_row_id")
        if set(packet_row) != PACKET_FIELDS:
            errors.append({"id": row_id, "code": "PACKET_FIELDS_INVALID"})
            continue
        manifest_row = manifest_rows.get(row_id)
        candidate_id = packet_row.get("observation_id")
        candidate = candidate_by_id.get(candidate_id)
        if manifest_row is None:
            errors.append({"id": row_id, "code": "MANIFEST_ROW_MISSING"})
        if candidate is None:
            errors.append({"id": row_id, "code": "CANDIDATE_ROW_MISSING"})
            continue
        if manifest_row is not None:
            if manifest_row.get("observation_id") != candidate_id:
                errors.append({"id": row_id, "code": "MANIFEST_CANDIDATE_MISMATCH"})
            if manifest_row.get("source_family") != candidate.get("source_family"):
                errors.append({"id": row_id, "code": "MANIFEST_SOURCE_FAMILY_MISMATCH"})
            if manifest_row.get("scenario_family") != candidate.get("scenario_family"):
                errors.append({"id": row_id, "code": "MANIFEST_SCENARIO_FAMILY_MISMATCH"})
            expected_commitment = _candidate_label_commitment(candidate)
            if manifest_row.get("label_commitment_sha256") != expected_commitment:
                errors.append({"id": row_id, "code": "CANDIDATE_LABEL_COMMITMENT_MISMATCH"})
        if candidate.get("text") != packet_row.get("text") or candidate.get("split") != packet_row.get("proposed_split"):
            errors.append({"id": row_id, "code": "CANDIDATE_PACKET_MISMATCH"})
        options = packet_row.get("concept_options")
        if not isinstance(options, list) or {item.get("id") for item in options} != concept_ids:
            errors.append({"id": row_id, "code": "CONCEPT_OPTIONS_MISMATCH"})
            continue
        first = _reviewer(packet_row.get("review_1"), role="review_1", row=packet_row,
                          reviewers=reviewers, now=now, expected_concepts=concept_ids, errors=errors)
        second = _reviewer(packet_row.get("review_2"), role="review_2", row=packet_row,
                           reviewers=reviewers, now=now, expected_concepts=concept_ids, errors=errors)
        adjudication = packet_row.get("adjudication")
        if second is not None and first is not None:
            if first.get("reviewer_id") == second.get("reviewer_id"):
                errors.append({"id": row_id, "code": "REVIEWERS_NOT_INDEPENDENT"})
            if not _same_decision(first, second):
                if not isinstance(adjudication, dict):
                    errors.append({"id": row_id, "code": "UNRESOLVED_REVIEW_DISAGREEMENT"})
                else:
                    adjudicator = reviewers.get(adjudication.get("reviewer_id"), {})
                    if not adjudicator.get("active") or not adjudicator.get("adjudicator"):
                        errors.append({"id": row_id, "code": "ADJUDICATOR_NOT_AUTHORIZED"})
                    if adjudication.get("packet_row_hash") != _packet_row_hash(packet_row):
                        errors.append({"id": row_id, "code": "ADJUDICATION_PACKET_HASH_MISMATCH"})
                    if adjudication.get("decision") != "approve":
                        errors.append({"id": row_id, "code": "ADJUDICATION_NOT_APPROVED"})
                    _source_evidence(packet_row, adjudication, row_id=row_id, errors=errors)
                    first = adjudication
            elif adjudication is not None:
                errors.append({"id": row_id, "code": "UNEXPECTED_ADJUDICATION"})
        elif adjudication is not None:
            errors.append({"id": row_id, "code": "ADJUDICATION_WITHOUT_TWO_REVIEWS"})
        if first is None or first.get("decision") != "approve":
            continue
        reviewed += 1
        try:
            output_records.append(_observation(candidate, packet_row, first, content["id"]))
        except Exception as exc:  # pydantic gives useful validation details
            errors.append({"id": row_id, "code": "OBSERVATION_INVALID", "detail": str(exc)})

    if args.mode == "admit":
        if content.get("status") != "PUBLISHED":
            errors.append({"code": "CONTENT_NOT_PUBLISHED"})
        if any(record.generated for record in output_records):
            errors.append({"code": "GENERATED_ROWS_NOT_ADMISSIBLE"})
        if protocol.get("status") != "READY_FOR_REVIEWED_DATA_NOT_EXECUTABLE_YET":
            errors.append({"code": "PROTOCOL_STATUS_INVALID"})
        rights = _registry(json.loads(args.rights.read_text(encoding="utf-8")), "rights")
        raw = [record.model_dump(mode="json") for record in output_records]
        report, _ = validate_dataset(raw, {item["id"]: item["title"] + ". " + item["description"] for item in content_options},
                                     content["id"], rights, reviewers, now=now,
                                     required_splits=("train", "dev"), generated_cap=0)
        errors.extend(report["errors"])
    else:
        report = {
            "valid": not errors,
            "acceptance_eligible": False,
            "record_count": len(output_records),
            "errors": [],
        }
    report.update({
        "schema_version": 1,
        "id": "khtn8-teacher-review-admission-v1",
        "status": "ADMITTED_REVIEWED_TRAIN_DEV" if args.mode == "admit" and not errors else (
            "REVIEWED_PENDING_ADMISSION" if args.mode == "review-only" and not errors else "REJECTED"
        ),
        "admitted": args.mode == "admit" and not errors,
        "training_authorized": args.mode == "admit" and not errors,
        "promotion_allowed": False,
        "mode": args.mode,
        "packet_sha256": file_hash(args.packet),
        "manifest_sha256": file_hash(args.manifest),
        "candidate_data_sha256": file_hash(args.candidate_data),
        "content_sha256": file_hash(args.content),
        "protocol_sha256": file_hash(args.protocol),
        "reviewers_sha256": file_hash(args.reviewers),
        "reviewed_rows": reviewed,
        "split_counts": dict(Counter(record.split for record in output_records)),
        "errors": errors,
        "limitations": [
            "Review-only output proves a completed review handoff but does not authorize training.",
            "Admission never creates sealed test or challenge rows and never permits model promotion.",
            "Candidate label commitments are retained for audit; reviewer-selected labels are authoritative only after all gates pass.",
        ],
    })
    if args.output.exists():
        raise FileExistsError(f"refusing to overwrite admission report: {args.output}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if report["admitted"]:
        if not args.train_dev_output:
            raise ValueError("--train-dev-output is required for admission")
        if args.train_dev_output.exists():
            raise FileExistsError(f"refusing to overwrite train/dev handoff: {args.train_dev_output}")
        args.train_dev_output.parent.mkdir(parents=True, exist_ok=True)
        args.train_dev_output.write_text("\n".join(json.dumps(record.model_dump(mode="json"), ensure_ascii=False, separators=(",", ":")) for record in output_records) + "\n", encoding="utf-8")
        report["train_dev_output"] = str(args.train_dev_output)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "admitted": report["admitted"], "reviewed_rows": reviewed, "errors": len(errors)}))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packet", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--candidate-data", type=Path, required=True)
    parser.add_argument("--content", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--reviewers", type=Path, required=True)
    parser.add_argument("--rights", type=Path, required=False)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--train-dev-output", type=Path)
    parser.add_argument("--mode", choices=["review-only", "admit"], default="review-only")
    parser.add_argument("--now", type=lambda value: datetime.fromisoformat(value.replace("Z", "+00:00")))
    args = parser.parse_args()
    if args.mode == "admit" and args.rights is None:
        parser.error("--rights is required for --mode admit")
    report = validate_packet(args)
    if report["status"] == "REJECTED":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
