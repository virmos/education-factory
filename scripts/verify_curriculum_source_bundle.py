"""Verify the source-backed curriculum diagnostic handoff without granting rights.

This report is intentionally narrower than source admission.  It checks that
the acquisition manifests are internally consistent, that every candidate
source is still marked review-pending, and that the derived diagnostic passes
the experimental data contract.  Legal and subject review remain separate
inputs and are never inferred from a public license notice.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(args):
    wikimedia = json.loads(args.wikimedia.read_text(encoding="utf-8"))
    voer = json.loads(args.voer.read_text(encoding="utf-8"))
    register = json.loads(args.register.read_text(encoding="utf-8"))
    dataset = json.loads(args.dataset_manifest.read_text(encoding="utf-8"))
    validation = json.loads(args.validation.read_text(encoding="utf-8"))

    errors = []
    if wikimedia.get("status") != "CANDIDATE_ONLY_NO_TRAINING_AUTHORIZATION":
        errors.append("WIKIMEDIA_STATUS_NOT_CANDIDATE_ONLY")
    if wikimedia.get("pages") and any(not page.get("revision_content_sha256") for page in wikimedia["pages"]):
        errors.append("WIKIMEDIA_REVISION_HASH_MISSING")
    # `training_eligible_candidate` means a page was selected for review; the
    # bundle-level candidate status is the authorization boundary.
    if voer.get("errors"):
        errors.append("VOER_FETCH_ERRORS")
    if not voer.get("pages") or any(not page.get("license_notice_found") for page in voer["pages"]):
        errors.append("VOER_LICENSE_NOTICE_MISSING")
    if any(page.get("training_status") != "CANDIDATE_PENDING_PAGE_EXCEPTION_AND_SUBJECT_REVIEW" for page in voer.get("pages", [])):
        errors.append("VOER_STATUS_NOT_REVIEW_PENDING")
    if register.get("status") != "CANDIDATE_REVIEW_PENDING":
        errors.append("REGISTER_STATUS_NOT_REVIEW_PENDING")
    if register.get("training_eligible_source_count") != 36:
        errors.append("REGISTER_TRAINING_COUNT_CHANGED")
    if dataset.get("rows") != 1200 or dataset.get("concept_count") != 43:
        errors.append("DATASET_SIZE_OR_CONCEPT_COUNT_MISMATCH")
    if dataset.get("source_page_split_overlap"):
        errors.append("DATASET_SOURCE_PAGE_SPLIT_OVERLAP")
    if dataset.get("teacher_review_count") != 0 or dataset.get("authentic_observation_count") != 0:
        errors.append("DATASET_REVIEW_OR_AUTHENTIC_COUNT_NONZERO")
    if not validation.get("valid") or validation.get("errors"):
        errors.append("EXPERIMENTAL_VALIDATION_FAILED")

    report = {
        "schema_version": 1,
        "status": "VERIFIED_DIAGNOSTIC_ONLY_REVIEW_PENDING" if not errors else "REJECTED_SOURCE_HANDOFF_INCONSISTENT",
        "errors": errors,
        "wikimedia": {
            "requested_title_count": len(wikimedia.get("requested_titles", [])),
            "retrieved_page_count": len(wikimedia.get("pages", [])),
            "missing_title_count": len(wikimedia.get("missing_titles", [])),
            "missing_titles": wikimedia.get("missing_titles", []),
            "sha256": sha(args.wikimedia),
            "rights_status": wikimedia.get("status"),
        },
        "voer": {
            "page_count": len(voer.get("pages", [])),
            "fetch_error_count": len(voer.get("errors", [])),
            "license_notice_count": sum(bool(page.get("license_notice_found")) for page in voer.get("pages", [])),
            "sha256": sha(args.voer),
            "rights_status": "CANDIDATE_DEFAULT_NOTICE_PENDING_PAGE_EXCEPTION_AND_LEGAL_REVIEW",
        },
        "candidate_register": {
            "source_count": register.get("source_count"),
            "training_eligible_source_count": register.get("training_eligible_source_count"),
            "sha256": sha(args.register),
            "status": register.get("status"),
        },
        "diagnostic_dataset": {
            "rows": dataset.get("rows"),
            "split_counts": dataset.get("split_counts"),
            "concept_count": dataset.get("concept_count"),
            "source_derived_rows": dataset.get("source_derived_rows"),
            "synthetic_oos_rows": dataset.get("synthetic_oos_rows"),
            "validation_errors": len(validation.get("errors", [])),
            "validation_sha256": sha(args.validation),
            "manifest_sha256": sha(args.dataset_manifest),
            "rights_status": dataset.get("rights_status"),
            "admission": dataset.get("admission"),
        },
        "limitations": [
            "Candidate public-license metadata is not an authorization record.",
            "All derived rows are generated and have zero teacher review and zero authentic observations.",
            "The report verifies integrity only; it cannot make a training or promotion decision positive.",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "errors": errors, "rows": dataset.get("rows")}, ensure_ascii=False))
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wikimedia", type=Path, required=True)
    parser.add_argument("--voer", type=Path, required=True)
    parser.add_argument("--register", type=Path, required=True)
    parser.add_argument("--dataset-manifest", type=Path, required=True)
    parser.add_argument("--validation", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    verify(parser.parse_args())
