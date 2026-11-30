"""Freeze an explicit checkpoint/data/threshold protocol before scoring."""

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from khtn.ai.relevance_model import checkpoint_hash, file_hash


def main(args):
    checkpoint_sha256 = args.checkpoint_hash or checkpoint_hash(args.checkpoint)[0]
    protocol = {
        "id": args.id,
        "frozen_at": args.frozen_at or datetime.now(timezone.utc).isoformat(),
        "model_checkpoint_sha256": checkpoint_sha256,
        "dataset_sha256": file_hash(args.data),
        "thresholds": {"trained": args.trained_threshold, "lexical": args.lexical_threshold, "unadapted_encoder": args.unadapted_threshold},
        "evaluation_kind": "EXPERIMENTAL_TRAINING_DIAGNOSTIC",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(protocol, indent=2) + "\n")
    print(json.dumps(protocol))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--id", required=True)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--checkpoint", type=Path)
    parser.add_argument("--checkpoint-hash")
    parser.add_argument("--frozen-at")
    parser.add_argument("--trained-threshold", type=float, default=0.5)
    parser.add_argument("--lexical-threshold", type=float, default=0.15)
    parser.add_argument("--unadapted-threshold", type=float, default=0.5)
    args = parser.parse_args()
    if bool(args.checkpoint) == bool(args.checkpoint_hash):
        raise SystemExit("provide exactly one of --checkpoint or --checkpoint-hash")
    main(args)
