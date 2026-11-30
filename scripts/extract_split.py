"""Materialize one split from a JSONL file without changing its records."""

import argparse
import hashlib
import json
from pathlib import Path


def main(args):
    rows = [
        json.loads(line)
        for line in args.input.read_text().splitlines()
        if line.strip()
    ]
    selected = [row for row in rows if row.get("split") == args.split]
    if not selected:
        raise ValueError(f"No rows for split {args.split}")
    if any(row.get("split") != args.split for row in selected):
        raise ValueError("Split extraction changed a record")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as handle:
        handle.write("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in selected))
    result = {
        "input": str(args.input),
        "input_sha256": hashlib.sha256(args.input.read_bytes()).hexdigest(),
        "output": str(args.output),
        "output_sha256": hashlib.sha256(args.output.read_bytes()).hexdigest(),
        "split": args.split,
        "rows": len(selected),
        "read_only_projection": True,
    }
    if args.manifest:
        args.manifest.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--split", required=True)
    parser.add_argument("--manifest", type=Path)
    main(parser.parse_args())
