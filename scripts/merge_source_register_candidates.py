"""Merge source metadata into a review-pending candidate register."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def merge(args):
    base = json.loads(args.base.read_text(encoding="utf-8"))
    gap = json.loads(args.gap.read_text(encoding="utf-8"))
    voer = json.loads(args.voer.read_text(encoding="utf-8"))
    sources = {source["id"]: dict(source) for source in base.get("sources", [])}
    for page in gap.get("pages", []):
        source_id = page["id"]
        sources[source_id] = {
            "id": source_id,
            "publisher": "Wikimedia Foundation / Vietnamese Wikipedia",
            "title": page["title"],
            "url": page["url"],
            "retrieved_at_utc": gap.get("created_at_utc"),
            "license": page.get("license"),
            "license_url": page.get("license_url"),
            "revision": page.get("revision"),
            "revision_content_sha256": page.get("revision_content_sha256") or page.get("content_sha256"),
            "raw_bundle": {"path": str(args.gap), "sha256": _sha(args.gap)},
            "coverage": "curriculum-gap topic candidate; subject review required",
            "training_eligible": False,
            "redistribution": "PENDING_SUBJECT_AND_LEGAL_REVIEW",
        }
    for page in voer.get("pages", []):
        source_id = page["id"]
        sources[source_id] = {
            "id": source_id,
            "publisher": page.get("publisher", "Vietnam Open Educational Resources (VOER)"),
            "title": page["title"],
            "url": page["url"],
            "retrieved_at_utc": page.get("retrieved_at_utc"),
            "license": page.get("license"),
            "license_url": page.get("license_url"),
            "raw_bundle": {"path": str(args.voer), "sha256": _sha(args.voer)},
            "text_path": page.get("text_path"),
            "text_sha256": page.get("text_sha256"),
            "coverage": "open-source topic candidate; subject review required",
            "training_eligible": False,
            "redistribution": "PENDING_PAGE_EXCEPTION_AND_LEGAL_REVIEW",
        }
    result = {
        "schema_version": 1,
        "id": args.id,
        "status": "CANDIDATE_REVIEW_PENDING",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "purpose": "Candidate source register for curriculum-complete diagnostic corpus construction.",
        "rights_policy": "A recorded open-license notice is a provenance basis; it does not grant curriculum review, training authorization, or model redistribution until the rights and review registries explicitly clear the source revision.",
        "base_register": {"path": str(args.base), "sha256": _sha(args.base), "id": base.get("id")},
        "candidate_bundles": [
            {"path": str(args.gap), "sha256": _sha(args.gap), "id": gap.get("id")},
            {"path": str(args.voer), "sha256": _sha(args.voer), "id": voer.get("id")},
        ],
        "sources": sorted(sources.values(), key=lambda source: source["id"]),
        "source_count": len(sources),
        "training_eligible_source_count": sum(bool(source.get("training_eligible")) for source in sources.values()),
        "limitations": [
            "The 13 curriculum-gap labels remain draft candidates and require exact curriculum evidence and subject review.",
            "Candidate source pages are reference evidence; they are not teacher observations or learner labels.",
            "No source in the merged candidate bundles is promoted by this command.",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"id": result["id"], "sources": len(sources), "training_eligible": result["training_eligible_source_count"]}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--gap", type=Path, required=True)
    parser.add_argument("--voer", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--id", default="khtn8-source-register-candidate-v2-20260906")
    merge(parser.parse_args())
