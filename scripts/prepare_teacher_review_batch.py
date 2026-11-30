"""Prepare a label-blind teacher review handoff from candidate observations.

This command is intentionally a handoff, not an admission step.  It selects a
small, deterministic set of source-derived rows, exposes the observation text
and provenance needed for a subject reviewer, and withholds proposed labels,
model scores and learner conclusions.  A manifest commits to the withheld
labels so a later custodian can bind completed reviews without trusting a
rewritten packet.  Candidate source-register rights are reported as metadata;
they are never upgraded to authorization here.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path


PACKET_FIELDS = {
    "packet_row_id",
    "observation_id",
    "text",
    "content_id",
    "proposed_split",
    "source_evidence",
    "review_questions",
    "review_1",
    "review_2",
    "adjudication",
}


def _sha_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _file_hash(path: Path) -> str:
    return _sha_bytes(path.read_bytes())


def _canonical(value) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _label_commitment(row: dict) -> str:
    """Commit to the candidate label without putting it in the packet."""
    return _sha_bytes(_canonical({"id": row["id"], "labels": row["labels"], "no_match": row["no_match"]}))


def _read_jsonl(path: Path) -> list[dict]:
    rows = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        value = json.loads(line)
        if not isinstance(value, dict):
            raise ValueError(f"row {line_number} must be an object")
        rows.append(value)
    if not rows:
        raise ValueError("candidate data is empty")
    return rows


def _source_record(source_register: dict, source_id: str) -> dict:
    for source in source_register.get("sources", []):
        if source.get("id") == source_id:
            return source
    raise ValueError(f"source page is missing from the candidate register: {source_id}")


def _source_evidence(row: dict, source_register: dict) -> list[dict]:
    evidence = []
    for source_id in row.get("source_pages", []):
        source = _source_record(source_register, source_id)
        revision = source.get("revision") or {}
        evidence.append({
            "source_id": source_id,
            "title": source.get("title"),
            "url": source.get("url"),
            "license": source.get("license"),
            "license_url": source.get("license_url"),
            "revision_content_sha256": source.get("revision_content_sha256"),
            "revision_id": revision.get("revid"),
            "training_eligible_in_candidate_register": source.get("training_eligible"),
            "redistribution_status": source.get("redistribution"),
            "rights_status": "CANDIDATE_METADATA_ONLY",
        })
    if not evidence:
        raise ValueError(f"source-derived row has no source page: {row.get('id')}")
    return evidence


def _select(rows: list[dict], new_concepts: set[str], per_concept: int) -> list[dict]:
    if per_concept < 1:
        raise ValueError("--per-concept must be positive")
    candidates = [
        row for row in rows
        if row.get("data_origin") == "source-derived"
        and row.get("generated") is True
        and row.get("split") in {"train", "dev"}
        and any(row.get("labels", {}).get(concept_id) == 1 for concept_id in new_concepts)
    ]
    by_concept_split: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for row in candidates:
        concept_id = next(concept for concept in sorted(new_concepts) if row["labels"].get(concept) == 1)
        by_concept_split[(concept_id, row["split"])].append(row)
    selected = []
    for concept_id in sorted(new_concepts):
        # Prefer one train and one dev item when both exist, then fill in
        # deterministic ID order.  This preserves the proposed split while
        # keeping the reviewer blind to the withheld label.
        train_rows = sorted(by_concept_split[(concept_id, "train")], key=lambda row: row["id"])
        dev_rows = sorted(by_concept_split[(concept_id, "dev")], key=lambda row: row["id"])
        ordered = []
        if train_rows:
            ordered.append(train_rows.pop(0))
        if dev_rows:
            ordered.append(dev_rows.pop(0))
        ordered.extend(train_rows)
        ordered.extend(dev_rows)
        selected.extend(ordered[:per_concept])
    if not selected:
        raise ValueError("no source-derived train/dev rows matched the requested new concepts")
    return selected


def prepare(args):
    rows = _read_jsonl(args.data)
    content = json.loads(args.content.read_text(encoding="utf-8"))
    ontology = json.loads(args.ontology.read_text(encoding="utf-8"))
    source_register = json.loads(args.source_register.read_text(encoding="utf-8"))
    if source_register.get("status") != "CANDIDATE_REVIEW_PENDING":
        raise ValueError("source register must remain a candidate review register")
    if content.get("status") != "DRAFT_PENDING_SUBJECT_REVIEW":
        raise ValueError("content must remain pending subject review")
    if ontology.get("status") != "DRAFT_PENDING_SUBJECT_REVIEW":
        raise ValueError("ontology must remain pending subject review")
    concepts = {concept["id"]: concept for concept in ontology.get("concepts", [])}
    new_concepts = {
        concept_id for concept_id, concept in concepts.items()
        if concept.get("label_role") == "new_curriculum_candidate"
    }
    selected = _select(rows, new_concepts, args.per_concept)
    content_concepts = {concept["id"] for concept in content.get("concepts", [])}
    if content_concepts != set(concepts):
        raise ValueError("ontology and content vocabularies differ")
    concept_options = [
        {
            "id": concept["id"],
            "title": concept.get("title", ""),
            "description": concept.get("description", ""),
        }
        for concept in sorted(content.get("concepts", []), key=lambda item: item["id"])
    ]

    packet_rows = []
    manifest_rows = []
    for index, row in enumerate(selected):
        evidence = _source_evidence(row, source_register)
        packet_row_id = f"{args.packet_id}:{index:04d}"
        packet_rows.append({
            "packet_row_id": packet_row_id,
            "observation_id": row["id"],
            "text": row["text"],
            "content_id": row["content_version"],
            "proposed_split": row["split"],
            "concept_options": concept_options,
            "source_evidence": evidence,
            "review_questions": [
                "Which curriculum concept or concepts, if any, are directly supported by the text?",
                "Does the source evidence entail the scientific claim, or is it only topic similarity?",
                "Is the wording suitable for Grade 8 KHTN and free of unsupported learner diagnosis?",
                "Should this observation be retained, revised, or rejected for the proposed split?",
            ],
            "review_1": None,
            "review_2": None,
            "adjudication": None,
        })
        manifest_rows.append({
            "packet_row_id": packet_row_id,
            "observation_id": row["id"],
            "label_commitment_sha256": _label_commitment(row),
            "source_family": row.get("source_family"),
            "scenario_family": row.get("scenario_family"),
        })

    packet = {
        "schema_version": 1,
        "id": args.packet_id,
        "status": "PENDING_HUMAN_REVIEW",
        "training_authorized": False,
        "promotion_allowed": False,
        "label_fields_included": False,
        "model_scores_included": False,
        "learner_conclusions_included": False,
        "source_register_status": source_register["status"],
        "rows": packet_rows,
        "review_contract": {
            "train_dev": "one active curriculum reviewer per row; preserve exact evidence and decision",
            "sealed_or_challenge": "two independent reviewers plus adjudication; this packet contains no sealed rows",
            "rights": "candidate source metadata is not training or redistribution authorization",
        },
    }
    manifest = {
        "schema_version": 1,
        "id": f"{args.packet_id}-manifest",
        "status": "CUSTODIAN_WITHHELD_LABEL_COMMITMENTS",
        "packet_id": args.packet_id,
        "packet_sha256": _sha_bytes(json.dumps(packet, ensure_ascii=False, indent=2).encode("utf-8") + b"\n"),
        "data_sha256": _file_hash(args.data),
        "content_sha256": _file_hash(args.content),
        "ontology_sha256": _file_hash(args.ontology),
        "source_register_sha256": _file_hash(args.source_register),
        "selection": {
            "new_concept_count": len(new_concepts),
            "new_concepts": sorted(new_concepts),
            "per_concept": args.per_concept,
            "splits": ["train", "dev"],
            "source_derived_only": True,
            "deterministic_order": "concept_id then train then dev then observation_id",
        },
        "rows": manifest_rows,
        "counts": {
            "rows": len(packet_rows),
            "by_proposed_split": dict(Counter(row["proposed_split"] for row in packet_rows)),
        },
        "limitations": [
            "Rows are generated source-derived candidates, not authentic teacher observations.",
            "No row is admitted for training or sealed evaluation by this handoff.",
            "A reviewer must record exact source passage evidence and a curriculum decision before admission is considered.",
        ],
    }
    if args.output.exists() or args.manifest.exists():
        raise FileExistsError("refusing to overwrite a teacher review packet or manifest")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text("\n".join(json.dumps(row, ensure_ascii=False, separators=(",", ":")) for row in packet_rows) + "\n", encoding="utf-8")
    # Bind the manifest to the exact bytes written above, not to a reconstructed
    # object whose formatting could drift.
    manifest["packet_sha256"] = _file_hash(args.output)
    args.manifest.parent.mkdir(parents=True, exist_ok=True)
    args.manifest.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": packet["status"], "rows": len(packet_rows), "manifest": str(args.manifest)}))
    return packet, manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--content", type=Path, required=True)
    parser.add_argument("--ontology", type=Path, required=True)
    parser.add_argument("--source-register", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--packet-id", default="khtn8-teacher-review-batch-v1-20260906")
    parser.add_argument("--per-concept", type=int, default=2)
    prepare(parser.parse_args())


if __name__ == "__main__":
    main()
