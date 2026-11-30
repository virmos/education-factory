"""Evaluate frozen predictions against custodian-held labels exactly once.

The model process produces predictions without seeing this input.  A custodian
then binds those predictions to an admitted, label-free sealed manifest and a
development-frozen policy.  This command verifies every binding and emits
metrics only; it never fits a threshold, changes a policy, or writes raw text
or labels to the result.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from khtn.ai.relevance_model import file_hash
from khtn.governance.acceptance import digest
from ml.data_contract import Observation
from ml.metrics import promotion_metrics, summarize
from ml.selection import apply_conformal_policy
from ml.release_controls import claim_evaluation


SEALED_SPLITS = ("sealed_test", "challenge")
REQUIRED_BASELINES = ("lexical", "unadapted_encoder")


def _read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _read_records(path: Path):
    records = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            records.append(Observation.model_validate(json.loads(line)))
    if not records:
        raise ValueError("Sealed evaluation data is empty")
    return records


def _label_commitment(record: Observation) -> str:
    labels = json.dumps(record.labels, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(labels).hexdigest()


def _records_hash(records: list[Observation]) -> str:
    return digest([record.model_dump(mode="json") for record in records])


def _manifest_rows(manifest: dict, records: list[Observation], split: str):
    if manifest.get("status") != "CUSTODIAN_WITHHELD_LABELS":
        raise ValueError("Sealed manifest is not a custodian-held label manifest")
    if manifest.get("label_fields_included") is not False or manifest.get("text_fields_included") is not False:
        raise ValueError("Sealed manifest must omit labels and text")
    rows = manifest.get("rows")
    if not isinstance(rows, list) or not rows:
        raise ValueError("Sealed manifest rows are required")
    required_fields = {"id", "split", "review_hash", "label_commitment_sha256"}
    if any(set(row) != required_fields for row in rows):
        raise ValueError("Sealed manifest contains fields outside its label-free contract")
    if len({row["id"] for row in rows}) != len(rows):
        raise ValueError("Sealed manifest IDs must be distinct")
    selected_manifest = rows if split == "all" else [row for row in rows if row["split"] == split]
    if not selected_manifest:
        raise ValueError(f"Sealed manifest has no rows for {split}")
    records_by_id = {record.id: record for record in records}
    selected = []
    for item in selected_manifest:
        record = records_by_id.get(item["id"])
        if record is None or record.split != item["split"] or record.split not in SEALED_SPLITS:
            raise ValueError("Sealed manifest does not match custodian data")
        if _label_commitment(record) != item["label_commitment_sha256"]:
            raise ValueError(f"Label commitment mismatch for {record.id}")
        if record.review_hash() != item["review_hash"]:
            raise ValueError(f"Review commitment mismatch for {record.id}")
        selected.append(record)
    selected_ids = {record.id for record in selected}
    if selected_ids != {item["id"] for item in selected_manifest}:
        raise ValueError("Sealed manifest/data IDs do not match")
    hashes = manifest.get("sealed_rows_hashes", {})
    expected_hash = hashes.get(split)
    if expected_hash is None:
        raise ValueError("Sealed manifest is missing the selected split hash")
    if _records_hash(selected) != expected_hash:
        raise ValueError("Sealed record hash does not match the manifest")
    return selected


def _verify_prediction_scores(predictions: dict, rows: list[Observation]):
    if not isinstance(predictions, dict) or not predictions:
        raise ValueError("Frozen predictions must contain at least one candidate")
    ids = {row.id for row in rows}
    concepts = set(rows[0].labels)
    for candidate, scores_by_id in predictions.items():
        if not isinstance(scores_by_id, dict) or set(scores_by_id) != ids:
            raise ValueError(f"Prediction IDs do not match sealed rows for {candidate}")
        for row in rows:
            scores = scores_by_id[row.id]
            if not isinstance(scores, dict) or set(scores) != concepts:
                raise ValueError(f"Prediction vocabulary mismatch for {candidate}")
            if any(type(value) not in {int, float} or not math.isfinite(value) for value in scores.values()):
                raise ValueError(f"Nonfinite prediction for {candidate}")


def _conformal_summary(rows, predictions, policy):
    if not isinstance(policy, dict):
        raise ValueError("Conformal policy must be an object")
    full_hits = bounded_hits = bounded_emissions = false_suggestions = 0
    singleton_hits = singleton_emissions = 0
    in_scope = oos = 0
    by_observation = {}
    for row in rows:
        scores = predictions[row.id]
        result = apply_conformal_policy(scores, policy)
        relevant = {concept for concept, label in row.labels.items() if label}
        emitted = result["status"] == "SET"
        full_set = bool(result["prediction_set"])
        hit = bool(relevant & set(result["prediction_set"]))
        if relevant:
            in_scope += 1
            full_hits += hit
            bounded_hits += int(emitted and hit)
            bounded_emissions += int(emitted)
            singleton_emissions += int(emitted and result["set_size"] == 1)
            singleton_hits += int(emitted and result["set_size"] == 1 and hit)
        else:
            oos += 1
            false_suggestions += int(emitted)
        by_observation[row.id] = {
            "set_status": result["status"],
            "set_size": result["set_size"],
            "full_set_hit": hit if full_set else False,
            "bounded_set_hit": int(emitted and hit),
        }
    return {
        "full_set_coverage": {"numerator": full_hits, "denominator": in_scope,
                              "estimate": full_hits / in_scope if in_scope else None},
        "bounded_set_coverage": {"numerator": bounded_hits, "denominator": in_scope,
                                 "estimate": bounded_hits / in_scope if in_scope else None},
        "bounded_coverage": {"numerator": bounded_emissions, "denominator": in_scope,
                              "estimate": bounded_emissions / in_scope if in_scope else None},
        "oos_false_suggestion": {"numerator": false_suggestions, "denominator": oos,
                                  "estimate": false_suggestions / oos if oos else None},
        "singleton_accuracy": {"numerator": singleton_hits, "denominator": singleton_emissions,
                                "estimate": singleton_hits / singleton_emissions if singleton_emissions else None},
        "max_set_size": policy["max_set_size"],
        "by_observation": by_observation,
    }


def evaluate(args):
    manifest = _read_json(args.manifest)
    admission = _read_json(args.admission_report)
    if admission.get("admitted") is not True or admission.get("acceptance_eligible") is not True:
        raise ValueError("Admission report is not accepted")
    records = _read_records(args.data)
    rows = _manifest_rows(manifest, records, args.split)
    policy = _read_json(args.policy)
    protocol = _read_json(args.protocol)
    predictions_document = _read_json(args.predictions)
    if (protocol.get("status") != "SEALED_CONFIRMATORY"
            or protocol.get("selection_locked") is not True
            or protocol.get("promotion_allowed") is not False):
        raise ValueError("Confirmatory protocol must be frozen and selection-locked")
    split = args.split
    if protocol.get("split") != split:
        raise ValueError("Protocol split does not match evaluation request")
    bindings = {
        "manifest_sha256": file_hash(args.manifest),
        "admission_report_sha256": file_hash(args.admission_report),
        "policy_sha256": file_hash(args.policy),
        "predictions_sha256": file_hash(args.predictions),
    }
    for field, actual in bindings.items():
        if protocol.get(field) != actual:
            raise ValueError(f"Frozen protocol {field} mismatch")
    if manifest.get("protocol_sha256") != admission.get("protocol_sha256"):
        raise ValueError("Sealed manifest and admission protocol mismatch")
    if manifest.get("dataset_hash") != admission.get("dataset_hash"):
        raise ValueError("Sealed manifest and admission dataset mismatch")
    if predictions_document.get("status") != "FROZEN_MODEL_PREDICTIONS":
        raise ValueError("Prediction artifact is not frozen")
    if predictions_document.get("checkpoint_sha256") != protocol.get("checkpoint_sha256"):
        raise ValueError("Prediction checkpoint is not bound to the protocol")
    predictions = predictions_document.get("predictions")
    _verify_prediction_scores(predictions, rows)
    if set(REQUIRED_BASELINES) - set(predictions):
        raise ValueError("Prescribed lexical and unadapted baselines are required")
    if (policy.get("status") != "FROZEN_DEV_POLICY"
            or policy.get("selection_split") != "dev"
            or policy.get("promotion_allowed") is not False):
        raise ValueError("Policy must be frozen from development only")
    if policy.get("checkpoint_sha256") != protocol.get("checkpoint_sha256"):
        raise ValueError("Policy checkpoint is not bound to the protocol")
    thresholds = policy.get("thresholds")
    if not isinstance(thresholds, dict) or set(thresholds) != set(predictions):
        raise ValueError("Frozen score policy must specify every candidate")
    conformal = policy.get("conformal", {})
    if not isinstance(conformal, dict) or set(conformal) not in (set(), set(predictions)):
        raise ValueError("Frozen conformal policy must specify every candidate or none")
    for candidate, threshold in thresholds.items():
        if threshold is not None and (type(threshold) not in {int, float} or not math.isfinite(threshold)):
            raise ValueError(f"Invalid frozen threshold for {candidate}")
    if args.output.exists():
        raise FileExistsError(f"Refusing to overwrite sealed evaluation: {args.output}")
    ledger = getattr(args, 'ledger', None) or args.manifest.parent / 'sealed-consumption.sqlite3'
    claim_evaluation(ledger, [record.review_hash() for record in rows], file_hash(args.protocol))
    metrics = {}
    for candidate, scores_by_id in predictions.items():
        raw = summarize([record.model_dump(mode="json") for record in rows], scores_by_id, -1e9)
        threshold = thresholds[candidate]
        selected = summarize([record.model_dump(mode="json") for record in rows], scores_by_id, threshold) if threshold is not None else None
        candidate_result = {"raw": raw, "selected": selected}
        if conformal:
            candidate_result["conformal"] = _conformal_summary(rows, scores_by_id, conformal[candidate])
        metrics[candidate] = candidate_result
    trained = metrics.get("trained", {}).get("selected")
    baselines = {name: metrics[name]["selected"] for name in REQUIRED_BASELINES if metrics[name]["selected"] is not None}
    promotion = None
    if trained is not None and set(baselines) == set(REQUIRED_BASELINES):
        promotion = promotion_metrics(trained, baselines, eligible_evidence=False)
    result = {
        "status": "SEALED_CONFIRMATORY",
        "independent_held_out": True,
        "selection_locked": True,
        "promotion_allowed": False,
        "split": split,
        "observations": len(rows),
        "split_counts": dict(Counter(record.split for record in rows)),
        "checkpoint_sha256": protocol["checkpoint_sha256"],
        "protocol_sha256": file_hash(args.protocol),
        "manifest_sha256": bindings["manifest_sha256"],
        "admission_report_sha256": bindings["admission_report_sha256"],
        "policy_sha256": bindings["policy_sha256"],
        "predictions_sha256": bindings["predictions_sha256"],
        "metrics": metrics,
        "promotion": promotion,
        "finished_at": datetime.now(timezone.utc).isoformat(),
        "raw_fields_included": False,
        "consumption_ledger": str(ledger),
        "consumption_rule": "Atomic row commitments, independent of output filename; custodian ACLs required",
    }
    if args.output.exists():
        raise FileExistsError(f"Refusing to overwrite sealed evaluation: {args.output}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({"status": result["status"], "split": split, "observations": len(rows),
                      "candidates": sorted(metrics), "promotion": bool(promotion and promotion["promotable"])}))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ["data", "manifest", "admission-report", "predictions", "policy", "protocol", "output"]:
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--split", choices=["sealed_test", "challenge", "all"], required=True)
    parser.add_argument("--ledger", type=Path, help="Custodian-owned stable ledger; protect from deletion or replacement")
    result = evaluate(parser.parse_args())
    if result["status"] != "SEALED_CONFIRMATORY":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
