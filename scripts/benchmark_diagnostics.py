#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from scripts.benchmark_pre import evaluate_manifest, write_receipt, LANE_BUDGETS

DIAGNOSTIC_LANES = {"profile_list", "diagnostic_graph", "diagnostic_mastery"}
DIAGNOSTIC_BUDGETS = {name: LANE_BUDGETS[name] for name in DIAGNOSTIC_LANES}


def run_diagnostics(manifest_path, output):
    manifest = json.loads(Path(manifest_path).read_text())
    names = {lane["name"] for lane in manifest.get("lanes", [])}
    unknown = sorted(names - set(LANE_BUDGETS))
    if unknown:
        receipt = {"schema_version": "benchmark-receipt-v1", "run_id": manifest.get("run_id"),
                   "decision": "INVALID", "reason": "unknown_lane", "lanes": unknown,
                   "budget_version": manifest.get("budget_version", "performance-v1")}
        write_receipt(receipt, output)
        return receipt
    receipt = evaluate_manifest(manifest)
    write_receipt(receipt, output)
    return receipt


def main(argv=None):
    parser = argparse.ArgumentParser(description="Diagnostic-lane benchmark runner")
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    receipt = run_diagnostics(args.manifest, args.output)
    print(json.dumps({"run_id": receipt["run_id"], "decision": receipt["decision"],
                      "lane_status": receipt.get("lane_status", {})}))
    return 1 if receipt["decision"] in {"FAIL", "INVALID"} else 0


if __name__ == "__main__":
    sys.exit(main())
