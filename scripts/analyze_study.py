#!/usr/bin/env python3
"""Analyze a frozen A2 or A6 dataset; never promotes synthetic fixtures."""
import argparse
import json
from pathlib import Path

from khtn.evaluation.studies import analyze_instructional, analyze_teacher_time


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kind", choices=["instructional", "teacher-time"], required=True)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--require-authorized", action="store_true")
    args = parser.parse_args()
    payload = json.loads(args.input.read_text(encoding="utf-8"))
    result = analyze_instructional(payload) if args.kind == "instructional" else analyze_teacher_time(payload)
    if args.require_authorized and not result["eligible_for_acceptance"]:
        raise SystemExit("input is not marked AUTHORIZED_REAL_STUDY; result is descriptive only")
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
