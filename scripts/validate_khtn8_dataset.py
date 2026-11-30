"""Run the full KHTN-8 provenance, split, and near-duplicate data gate."""

import argparse
import json
from pathlib import Path

from ml.data_contract import expand_pairs, validate_dataset


def main(args):
    rows = [json.loads(line) for line in args.data.read_text().splitlines() if line.strip()]
    content = json.loads(args.content.read_text())
    concepts = {item["id"]: item["title"] + ". " + item["description"] for item in content["concepts"]}
    required_splits = ("train", "dev") if args.development_only else ("train", "dev", "test")
    if args.development_only and any(row.get("split") not in set(required_splits) for row in rows):
        raise ValueError("Development-only validation accepts train/dev records only")
    report, records = validate_dataset(
        rows,
        concepts,
        content["id"],
        {},
        {},
        experimental=args.experimental,
        required_splits=required_splits,
    )
    train_pairs = expand_pairs(records, concepts, "train")
    report.update({
        "data_path": str(args.data),
        "content_path": str(args.content),
        "train_pairs": len(train_pairs),
        "train_positive_pairs": sum(pair["label"] for pair in train_pairs),
        "downstream_fields_present": all(
            all(key in row for key in ["evidence_ids", "plausible_hypotheses", "diagnostic_check", "practice_plan", "acceptable_conclusion", "uncertainty"])
            for row in rows
        ),
        "required_splits": list(required_splits),
    })
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"valid": report["valid"], "acceptance_eligible": report["acceptance_eligible"], "record_count": report["record_count"], "split_counts": report["split_counts"], "errors": len(report["errors"]), "train_pairs": len(train_pairs)}, ensure_ascii=False))
    if not report["valid"]:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--content", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--experimental", action="store_true")
    parser.add_argument(
        "--development-only",
        action="store_true",
        help="Require only train/dev records for a development adaptation file",
    )
    main(parser.parse_args())
