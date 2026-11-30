"""Admit a reviewed corpus without releasing custodian-held labels.

This is the handoff between data review and the training/evaluation runners.
It performs the same provenance, rights, reviewer and family-isolation checks
used by the model code, applies the curriculum protocol's size gates, and can
write only a train/dev training view plus a label-free sealed manifest.  It
never invents rights or reviewers and refuses to overwrite an existing output.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from khtn.ai.relevance_model import file_hash
from khtn.governance.acceptance import digest
from ml.data_contract import validate_dataset


FULL_SPLITS = ("train", "dev", "sealed_test", "challenge")
TRAINING_SPLITS = ("train", "dev")


def _read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _mapping(document, key: str):
    """Accept either the direct registry or a named registry wrapper."""
    if isinstance(document, dict) and isinstance(document.get(key), dict):
        return document[key]
    if not isinstance(document, dict):
        raise ValueError(f"{key} registry must be an object")
    return document


def _write_once(path: Path, value):
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite admission artifact: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _write_jsonl_once(path: Path, rows):
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite training input: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")


def _protocol_gates(protocol, mode):
    if mode == "train-dev":
        return {
            "required_splits": list(TRAINING_SPLITS),
            "minimum_observations": {
                split: protocol["required_splits"][split]["minimum_observations"]
                for split in TRAINING_SPLITS
            },
        }
    required = protocol["required_splits"]
    return {
        "required_splits": list(FULL_SPLITS),
        "minimum_observations": {
            "train": required["train"]["minimum_observations"],
            "dev": required["dev"]["minimum_observations"],
            "sealed_test_in_scope": required["sealed_test"]["minimum_in_scope"],
            "sealed_test_oos": required["sealed_test"]["minimum_oos"],
            "challenge": required["challenge"]["minimum_observations"],
        },
    }


def _sealed_manifest(records, dataset_hash, protocol_hash):
    rows = []
    for record in records:
        label_bytes = json.dumps(record.labels, sort_keys=True, separators=(",", ":")).encode()
        rows.append({
            "id": record.id,
            "split": record.split,
            "review_hash": record.review_hash(),
            "label_commitment_sha256": hashlib.sha256(label_bytes).hexdigest(),
        })
    sealed_rows_hashes = {
        split: digest([record.model_dump(mode="json") for record in records
                       if split == "all" or record.split == split])
        for split in (*("sealed_test", "challenge"), "all")
    }
    return {
        "schema_version": 1,
        "status": "CUSTODIAN_WITHHELD_LABELS",
        "purpose": "Authorize a sealed evaluation without exposing observation text or labels to training or model selection.",
        "dataset_hash": dataset_hash,
        "protocol_sha256": protocol_hash,
        "rows": rows,
        "sealed_rows_hashes": sealed_rows_hashes,
        "label_fields_included": False,
        "text_fields_included": False,
    }


def admit(args):
    data = [
        json.loads(line)
        for line in args.data.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    content = _read_json(args.content)
    protocol = _read_json(args.protocol)
    rights = _mapping(_read_json(args.rights), "rights")
    reviewers = _mapping(_read_json(args.reviewers), "reviewers")
    if protocol.get("status") != "READY_FOR_REVIEWED_DATA_NOT_EXECUTABLE_YET":
        raise ValueError("Unexpected training protocol status")
    if content.get("status") != "PUBLISHED":
        content_error = "CONTENT_NOT_PUBLISHED"
    else:
        content_error = None
    if args.now:
        now = datetime.fromisoformat(args.now)
    else:
        now = datetime.now(timezone.utc)
    if now.tzinfo is None:
        raise ValueError("--now must include a timezone")
    model_frozen_at = datetime.fromisoformat(args.model_frozen_at) if args.model_frozen_at else None
    if model_frozen_at is not None and model_frozen_at.tzinfo is None:
        raise ValueError("--model-frozen-at must include a timezone")
    gates = _protocol_gates(protocol, args.mode)
    allowed_splits = set(gates["required_splits"])
    unexpected_splits = sorted(
        {row.get("split") for row in data if row.get("split") not in allowed_splits},
        key=lambda value: str(value),
    )
    report, records = validate_dataset(
        data,
        {item["id"]: item["title"] + ". " + item["description"] for item in content["concepts"]},
        content["id"],
        rights,
        reviewers,
        now=now,
        model_frozen_at=model_frozen_at,
        required_splits=tuple(gates["required_splits"]),
    )
    errors = list(report["errors"])
    for split in unexpected_splits:
        errors.append({"split": split, "code": "UNEXPECTED_SPLIT_FOR_ADMISSION"})
    if not args.train_dev_output:
        errors.append({"id": None, "code": "TRAIN_DEV_HANDOFF_REQUIRED"})
    if args.mode == "full" and not args.sealed_manifest_output:
        errors.append({"id": None, "code": "SEALED_MANIFEST_REQUIRED"})
    if content_error:
        errors.append({"id": None, "code": content_error})
    if args.mode == "train-dev" and any(row.get("split") in {"test", "sealed_test", "challenge"} for row in data):
        errors.append({"id": None, "code": "SEALED_ROWS_IN_TRAINING_HANDOFF"})
    split_counts = Counter(record.split for record in records)
    in_scope_by_split = Counter(
        record.split for record in records if any(record.labels.values())
    )
    oos_by_split = Counter(
        record.split for record in records if not any(record.labels.values())
    )
    minimums = gates["minimum_observations"]
    for split in TRAINING_SPLITS:
        if split_counts[split] < minimums[split]:
            errors.append({"split": split, "code": "MINIMUM_SPLIT_SIZE", "minimum": minimums[split], "actual": split_counts[split]})
    if args.mode == "full":
        if in_scope_by_split["sealed_test"] < minimums["sealed_test_in_scope"]:
            errors.append({"split": "sealed_test", "code": "MINIMUM_IN_SCOPE_SIZE", "minimum": minimums["sealed_test_in_scope"], "actual": in_scope_by_split["sealed_test"]})
        if oos_by_split["sealed_test"] < minimums["sealed_test_oos"]:
            errors.append({"split": "sealed_test", "code": "MINIMUM_OOS_SIZE", "minimum": minimums["sealed_test_oos"], "actual": oos_by_split["sealed_test"]})
        if split_counts["challenge"] < minimums["challenge"]:
            errors.append({"split": "challenge", "code": "MINIMUM_SPLIT_SIZE", "minimum": minimums["challenge"], "actual": split_counts["challenge"]})
        for record in records:
            if record.split in {"sealed_test", "challenge"} and record.generated:
                errors.append({"id": record.id, "code": "GENERATED_SEALED_OR_CHALLENGE"})
    report.update({
        "admission_mode": args.mode,
        "protocol_id": protocol["id"],
        "protocol_sha256": file_hash(args.protocol),
        "content_id": content["id"],
        "content_sha256": file_hash(args.content),
        "rights_sha256": file_hash(args.rights),
        "reviewers_sha256": file_hash(args.reviewers),
        "required_splits": list(gates["required_splits"]),
        "minimums": minimums,
        "split_counts": dict(split_counts),
        "in_scope_counts": dict(in_scope_by_split),
        "oos_counts": dict(oos_by_split),
        "errors": errors,
        "valid": not errors,
        "acceptance_eligible": not errors and report["acceptance_eligible"] and not content_error,
        "admitted": not errors and not content_error,
    })
    if errors or content_error:
        _write_once(args.output, report)
        print(json.dumps({"admitted": False, "errors": len(errors), "output": str(args.output)}))
        return report
    if args.train_dev_output:
        train_rows = [record.model_dump(mode="json") for record in records if record.split in TRAINING_SPLITS]
        _write_jsonl_once(args.train_dev_output, train_rows)
        report["train_dev_output"] = str(args.train_dev_output)
    if args.sealed_manifest_output:
        sealed = [record for record in records if record.split in {"sealed_test", "challenge"}]
        _write_once(args.sealed_manifest_output, _sealed_manifest(records=sealed, dataset_hash=report["dataset_hash"], protocol_hash=report["protocol_sha256"]))
        report["sealed_manifest_output"] = str(args.sealed_manifest_output)
    _write_once(args.output, report)
    print(json.dumps({"admitted": True, "errors": 0, "mode": args.mode, "split_counts": dict(split_counts)}))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--content", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--rights", type=Path, required=True)
    parser.add_argument("--reviewers", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--train-dev-output", type=Path)
    parser.add_argument("--sealed-manifest-output", type=Path)
    parser.add_argument("--mode", choices=["train-dev", "full"], default="full")
    parser.add_argument("--now")
    parser.add_argument("--model-frozen-at")
    args = parser.parse_args()
    report = admit(args)
    if not report["admitted"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
