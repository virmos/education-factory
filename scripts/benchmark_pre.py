#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import time
from pathlib import Path

SCHEMA_VERSION = "benchmark-receipt-v1"
BUDGET_VERSION = "performance-v1"
LANE_BUDGETS = {
    "pre_solve": [("p95", 0.95, 5.0)],
    "pre_http_valid": [("p95", 0.95, 200.0), ("p99", 0.99, 400.0)],
    "teacher_card": [("p95", 0.95, 500.0)],
    "profile_list": [("p95", 0.95, 200.0)],
    "diagnostic_graph": [("p95", 0.95, 200.0)],
    "diagnostic_mastery": [("p95", 0.95, 200.0)],
    "mixed_queue": [("p95", 0.95, 10000.0)],
}
LIVE_LANES = {"pre_http_valid"}
DECISION_ORDER = {"PASS": 0, "NOT_MEASURED": 1, "FAIL": 2, "INVALID": 3}


def nearest_rank(samples, quantile):
    ordered = sorted(float(sample) for sample in samples)
    if not ordered:
        return None
    index = max(1, math.ceil(quantile * len(ordered)))
    return ordered[index - 1]


def file_sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_sources(manifest):
    observed = {}
    ok = True
    declared = manifest.get("source_hashes") or {}
    for path, expected in declared.items():
        digest = file_sha256(path)
        observed[path] = digest
        if digest != expected:
            ok = False
    for path in manifest.get("source_files") or []:
        observed.setdefault(path, file_sha256(path))
    return ok, observed


def _lane_budgets(lane):
    budgets = lane.get("budgets")
    if budgets:
        return budgets
    return [{"label": label, "quantile": quantile, "threshold": threshold}
            for label, quantile, threshold in LANE_BUDGETS.get(lane["name"], [])]


def evaluate_lane(lane):
    name = lane["name"]
    kind = lane.get("kind", "deterministic")
    samples = lane.get("samples")
    expected_status = lane.get("expected_status") or []
    requests = lane.get("requests") or []
    hidden = [request for request in requests
              if expected_status and str(request.get("status")) not in expected_status]
    if hidden:
        return {"name": name, "status": "INVALID", "reason": "hidden_failure",
                "failures": [request.get("status") for request in hidden], "quantiles": {}}
    if samples is None:
        if kind in LIVE_LANES or lane.get("status") == "NOT_MEASURED":
            return {"name": name, "status": "NOT_MEASURED", "reason": "no_live_samples", "quantiles": {}}
        if lane.get("status") == "MEASURED":
            return {"name": name, "status": "INVALID", "reason": "missing_samples", "quantiles": {}}
        return {"name": name, "status": "NOT_MEASURED", "reason": "not_executed", "quantiles": {}}
    quantiles, breaches = {}, []
    for budget in _lane_budgets(lane):
        observed = nearest_rank(samples, budget["quantile"])
        label = budget.get("label", "p")
        quantiles[label] = observed
        if observed is None or observed > budget["threshold"]:
            breaches.append({"label": label, "observed": observed, "threshold": budget["threshold"]})
    return {"name": name, "status": "FAIL" if breaches else "PASS",
            "reason": "budget_breach" if breaches else "within_budget",
            "quantiles": quantiles, "breaches": breaches, "sample_count": len(samples)}


class FakeWorker:
    def __init__(self, service_seconds=0.004):
        self.service_seconds = service_seconds

    def run(self, arrivals, clock):
        results = []
        available = 0.0
        for index, arrival in enumerate(arrivals):
            start = max(arrival, available)
            available = start + self.service_seconds
            results.append({"id": index, "arrival": arrival, "start": start,
                            "queue_ms": round((start - arrival) * 1000, 3)})
        return results


def evaluate_manifest(manifest, clock=None):
    clock = clock or time.perf_counter
    source_ok, observed_sources = verify_sources(manifest)
    repetitions = manifest.get("repetitions") or [{"index": 1, "lanes": manifest.get("lanes", [])}]
    evaluated = []
    for repetition in repetitions:
        lanes = {lane["name"]: evaluate_lane(lane) for lane in repetition.get("lanes", [])}
        evaluated.append({"index": repetition.get("index", len(evaluated) + 1), "lanes": lanes})
    statuses = [lane["status"] for repetition in evaluated for lane in repetition["lanes"].values()]
    if not source_ok:
        decision = "INVALID"
    elif any(status == "INVALID" for status in statuses):
        decision = "INVALID"
    elif any(status == "FAIL" for status in statuses):
        decision = "INVALID"
    elif any(status == "NOT_MEASURED" for status in statuses):
        decision = "NOT_MEASURED"
    else:
        decision = "PASS"
    requests = [{"lane": lane["name"], "expected_status": lane.get("expected_status", []), **request}
                for lane in manifest.get("lanes", []) for request in lane.get("requests", [])]
    raw_latency_samples = {lane["name"]: list(lane.get("samples") or [])
                           for lane in manifest.get("lanes", [])}
    receipt = {
        "schema_version": SCHEMA_VERSION,
        "run_id": manifest.get("run_id"),
        "hashes": manifest.get("hashes", {}),
        "observed_source_hashes": observed_sources,
        "environment": manifest.get("environment", {}),
        "workload": manifest.get("workload", {}),
        "scheduled_at": manifest.get("scheduled_at"),
        "started_at": manifest.get("started_at") or clock(),
        "ended_at": clock(),
        "budget_version": manifest.get("budget_version", BUDGET_VERSION),
        "warm_samples": manifest.get("warm_samples", []),
        "cold_samples": manifest.get("cold_samples", []),
        "raw_latency_samples": raw_latency_samples,
        "requests": requests,
        "sql": manifest.get("sql", {"count": 0, "rows": 0, "seconds": 0.0}),
        "metrics": manifest.get("metrics", {}),
        "repetitions": evaluated,
        "lane_status": {name: result["status"] for repetition in evaluated
                        for name, result in repetition["lanes"].items()},
        "decision": decision,
    }
    return receipt


def write_receipt(receipt, output):
    path = Path(output)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    return path


def run_benchmark(manifest_path, output, clock=None):
    manifest = json.loads(Path(manifest_path).read_text())
    receipt = evaluate_manifest(manifest, clock=clock)
    write_receipt(receipt, output)
    return receipt


def main(argv=None):
    parser = argparse.ArgumentParser(description="PRE benchmark receipt builder")
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    receipt = run_benchmark(args.manifest, args.output)
    print(json.dumps({"run_id": receipt["run_id"], "decision": receipt["decision"],
                      "lane_status": receipt["lane_status"]}))
    return 1 if receipt["decision"] in {"FAIL", "INVALID"} else 0


if __name__ == "__main__":
    sys.exit(main())
