"""Build a provenance-linked retrieval catalog from the draft concept register.

The register is a curriculum-topic draft, not an official curriculum approval.
Every field is retained as metadata so a reviewer can remove or rewrite it
without silently changing the model input.
"""

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


def main(args):
    content = json.loads(args.content.read_text())
    register = json.loads(args.register.read_text())
    content_ids = {item["id"] for item in content["concepts"]}
    register_ids = {item["id"] for item in register["concepts"]}
    if content_ids != register_ids:
        raise ValueError("Content and register concept IDs differ")
    prototypes = {}
    for item in register["concepts"]:
        fields = [
            item["title"],
            item["description"],
            "Năng lực quan sát: " + item["anchor"],
            "Cách kiểm tra: " + item["method"],
            "Lỗi thường gặp cần phân biệt: " + item["misconception"],
        ]
        prototypes[item["id"]] = {
            "text": "; ".join(fields),
            "fields": fields,
            "title": item["title"],
            "alignment": item["alignment"],
            "source_page_assignments": item["source_page_assignments"],
        }
    result = {
        "id": args.id,
        "status": "DRAFT_RETRIEVAL_CATALOG_PENDING_SUBJECT_REVIEW",
        "content_id": content["id"],
        "content_sha256": hashlib.sha256(args.content.read_bytes()).hexdigest(),
        "register_sha256": hashlib.sha256(args.register.read_bytes()).hexdigest(),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "fields_used": ["title", "description", "anchor", "method", "misconception"],
        "prototypes": prototypes,
        "reviewed": False,
        "limitations": [
            "The concepts and alignment are draft and have not received subject-review approval.",
            "Prototypes improve retrieval vocabulary only; they do not establish evidence entailment.",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    print(json.dumps({"id": args.id, "concepts": len(prototypes), "status": result["status"]}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--content", type=Path, required=True)
    parser.add_argument("--register", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--id", required=True)
    main(parser.parse_args())
