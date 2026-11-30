from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass, field, replace

DECISION_VERSION = "retrieval-decide-v1"
RECEIPT_VERSION = "score-execution-receipt-v1"
PROMOTION_VERSION = "promotion-record-v1"
PARTITION_VERSION = "partition-custody-v1"
SCORE_TASKS = ("RETRIEVAL_ANY_POSITIVE", "COMPLETE_TAGGING")
AGGREGATIONS = ("MAX", "MEAN")
TRANSFORMS = {
    "identity_cosine_v1": lambda value: value,
    "cosine_to_unit_v1": lambda value: (value + 1.0) / 2.0,
}
HEX64 = re.compile(r"^[0-9a-f]{64}$")
PROMOTION_STATUSES = ("CANDIDATE", "QUALIFIED", "ACTIVE", "SUSPENDED", "REVOKED", "ROLLED_BACK")
PROMOTION_TRANSITIONS = {
    "CANDIDATE": {"QUALIFIED", "REVOKED"},
    "QUALIFIED": {"ACTIVE", "SUSPENDED", "REVOKED"},
    "ACTIVE": {"SUSPENDED", "REVOKED", "ROLLED_BACK"},
    "SUSPENDED": {"ACTIVE", "REVOKED", "ROLLED_BACK"},
    "ROLLED_BACK": {"ACTIVE", "REVOKED"},
    "REVOKED": set(),
}
ADMISSIBLE_PREVIOUS = {"ACTIVE", "SUSPENDED", "ROLLED_BACK"}


def _canonical(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()


def _sha256(value) -> str:
    if isinstance(value, (dict, list, tuple)):
        return hashlib.sha256(_canonical(value)).hexdigest()
    return hashlib.sha256(str(value).encode()).hexdigest()


def _finite(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(float(value))


@dataclass(frozen=True)
class RetrievalScoreContract:
    task: str
    encoder_sha256: str
    tokenizer_sha256: str
    serving_catalog_sha256: str
    normalization_version: str
    pooling: str
    aggregation: str
    raw_score_domain: tuple
    score_transform_version: str
    scope_gate_version: str
    threshold: float
    margin: float
    calibration_version: str
    max_set_size: int
    catalog_ids: tuple = ()
    conformal: dict | None = None
    tie_policy: str = "concept_id_ascending"

    def validate(self):
        if self.task not in SCORE_TASKS:
            raise ValueError("Unsupported retrieval task")
        if self.aggregation not in AGGREGATIONS:
            raise ValueError("Unsupported prototype aggregation")
        if self.score_transform_version not in TRANSFORMS:
            raise ValueError("Unsupported score transform")
        for digest in (self.encoder_sha256, self.tokenizer_sha256, self.serving_catalog_sha256):
            if not isinstance(digest, str) or not HEX64.fullmatch(digest):
                raise ValueError("Contract digests must be lowercase hex64")
        if not _finite(self.threshold) or not _finite(self.margin):
            raise ValueError("Finite threshold and margin required")
        if not isinstance(self.max_set_size, int) or self.max_set_size < 1:
            raise ValueError("Positive integer max set size required")
        if self.tie_policy != "concept_id_ascending":
            raise ValueError("Unsupported tie policy")
        return self

    @property
    def transform(self):
        return TRANSFORMS[self.score_transform_version]

    def sha256(self):
        return _sha256(self.as_dict())

    def as_dict(self):
        return {
            "task": self.task,
            "encoder_sha256": self.encoder_sha256,
            "tokenizer_sha256": self.tokenizer_sha256,
            "serving_catalog_sha256": self.serving_catalog_sha256,
            "normalization_version": self.normalization_version,
            "pooling": self.pooling,
            "aggregation": self.aggregation,
            "raw_score_domain": list(self.raw_score_domain),
            "score_transform_version": self.score_transform_version,
            "scope_gate_version": self.scope_gate_version,
            "threshold": self.threshold,
            "margin": self.margin,
            "calibration_version": self.calibration_version,
            "max_set_size": self.max_set_size,
            "catalog_ids": list(self.catalog_ids),
            "conformal": self.conformal,
            "tie_policy": self.tie_policy,
        }


def _abstain(reasons, contract, *, ranking=None, scope_block=False):
    return {
        "version": DECISION_VERSION,
        "decision": "ABSTAIN",
        "emitted_ids": [],
        "reason_codes": list(reasons),
        "contract_sha256": contract.sha256(),
        "raw_ranking": [] if ranking is None else [concept for concept, _ in ranking],
        "scope_block": scope_block,
    }


def decide_relevance(raw_scores, scope_decision, contract):
    contract.validate()
    catalog = set(contract.catalog_ids)
    if not catalog or not isinstance(raw_scores, dict) or set(raw_scores) != catalog:
        return _abstain(["INVALID_SCORE_INPUT"], contract)
    if any(not _finite(value) for value in raw_scores.values()):
        return _abstain(["INVALID_SCORE_INPUT"], contract)
    if not isinstance(scope_decision, dict) or "status" not in scope_decision:
        return _abstain(["INVALID_SCOPE_DECISION"], contract)
    transformed = {}
    for concept_id, value in raw_scores.items():
        if contract.raw_score_domain[0] <= value <= contract.raw_score_domain[1]:
            transformed[concept_id] = float(contract.transform(value))
        else:
            transformed[concept_id] = float(contract.transform(value))
    ranking = sorted(transformed.items(), key=lambda item: (-item[1], item[0]))
    if scope_decision["status"] == "BLOCKED":
        return _abstain(["SCOPE_BLOCK"], contract, ranking=ranking, scope_block=True)
    if scope_decision["status"] != "CANDIDATE":
        return _abstain(["INVALID_SCOPE_DECISION"], contract, ranking=ranking)
    top_score = ranking[0][1]
    if top_score < contract.threshold:
        return _abstain(["BELOW_THRESHOLD"], contract, ranking=ranking)
    if len(ranking) > 1 and (top_score - ranking[1][1]) < contract.margin:
        return _abstain(["LOW_MARGIN"], contract, ranking=ranking)
    if contract.conformal and contract.conformal.get("enabled"):
        effective = contract.conformal.get("effective_threshold")
        if not _finite(effective):
            return _abstain(["INVALID_CONFORMAL_POLICY"], contract, ranking=ranking)
        prediction_set = [concept for concept, score in ranking if score >= effective]
        if not prediction_set:
            return _abstain(["ABSTAIN_EMPTY_SET"], contract, ranking=ranking)
        if len(prediction_set) > contract.max_set_size:
            return _abstain(["ABSTAIN_SET_TOO_LARGE"], contract, ranking=ranking)
        return {
            "version": DECISION_VERSION,
            "decision": "EMIT",
            "emitted_ids": prediction_set,
            "reason_codes": ["CONFORMAL_SET"],
            "contract_sha256": contract.sha256(),
            "raw_ranking": [concept for concept, _ in ranking],
            "scope_block": False,
        }
    return {
        "version": DECISION_VERSION,
        "decision": "EMIT",
        "emitted_ids": [ranking[0][0]],
        "reason_codes": ["THRESHOLD_AND_MARGIN"],
        "contract_sha256": contract.sha256(),
        "raw_ranking": [concept for concept, _ in ranking],
        "scope_block": False,
    }


def scores_from_retriever(raw_scores, contract):
    return decide_relevance(raw_scores, {"status": "CANDIDATE"}, contract)


@dataclass(frozen=True)
class ScoreExecutionReceipt:
    custodian_run_id: str
    loaded_checkpoint_sha256: str
    loaded_tokenizer_sha256: str
    loaded_catalog_sha256: str
    contract_sha256: str
    environment: str
    command: tuple
    partition_manifest_sha256: str
    raw_score_output_sha256: str
    emitted_decision_sha256: str
    started_at: str
    ended_at: str
    row_counts: dict
    access_receipt: str
    executed: bool = True
    version: str = RECEIPT_VERSION

    def as_dict(self):
        return {
            "version": self.version,
            "custodian_run_id": self.custodian_run_id,
            "loaded_checkpoint_sha256": self.loaded_checkpoint_sha256,
            "loaded_tokenizer_sha256": self.loaded_tokenizer_sha256,
            "loaded_catalog_sha256": self.loaded_catalog_sha256,
            "contract_sha256": self.contract_sha256,
            "environment": self.environment,
            "command": list(self.command),
            "partition_manifest_sha256": self.partition_manifest_sha256,
            "raw_score_output_sha256": self.raw_score_output_sha256,
            "emitted_decision_sha256": self.emitted_decision_sha256,
            "started_at": self.started_at,
            "ended_at": self.ended_at,
            "row_counts": self.row_counts,
            "access_receipt": self.access_receipt,
            "executed": self.executed,
        }


def build_execution_receipt(*, custodian_run_id, checkpoint_sha256, tokenizer_sha256, catalog_sha256,
                            contract, raw_scores, decision, environment, command, partition_manifest_sha256,
                            started_at, ended_at, row_counts, access_receipt):
    for digest in (checkpoint_sha256, tokenizer_sha256, catalog_sha256, partition_manifest_sha256, access_receipt):
        if not isinstance(digest, str) or not digest:
            raise ValueError("Actual execution artifacts require nonempty hashes/receipts")
    return ScoreExecutionReceipt(
        custodian_run_id=custodian_run_id,
        loaded_checkpoint_sha256=checkpoint_sha256,
        loaded_tokenizer_sha256=tokenizer_sha256,
        loaded_catalog_sha256=catalog_sha256,
        contract_sha256=contract.sha256(),
        environment=environment,
        command=tuple(command),
        partition_manifest_sha256=partition_manifest_sha256,
        raw_score_output_sha256=_sha256(raw_scores),
        emitted_decision_sha256=_sha256(decision),
        started_at=started_at,
        ended_at=ended_at,
        row_counts=dict(row_counts),
        access_receipt=access_receipt,
    )


def user_supplied_prediction_receipt(prediction_sha256):
    return ScoreExecutionReceipt(
        custodian_run_id="",
        loaded_checkpoint_sha256="",
        loaded_tokenizer_sha256="",
        loaded_catalog_sha256="",
        contract_sha256="",
        environment="",
        command=(),
        partition_manifest_sha256="",
        raw_score_output_sha256=prediction_sha256,
        emitted_decision_sha256="",
        started_at="",
        ended_at="",
        row_counts={},
        access_receipt="",
        executed=False,
    )


def admit_execution_receipt(receipt, *, expected=None):
    if receipt.executed is not True:
        raise ValueError("prediction hash without actual checkpoint execution is inadmissible")
    for field_name in ("custodian_run_id", "loaded_checkpoint_sha256", "loaded_tokenizer_sha256",
                       "loaded_catalog_sha256", "contract_sha256", "raw_score_output_sha256",
                       "emitted_decision_sha256", "access_receipt", "partition_manifest_sha256"):
        value = getattr(receipt, field_name)
        if not isinstance(value, str) or not value:
            raise ValueError("Execution receipt is incomplete")
    if expected is not None:
        for field_name, value in expected.items():
            if getattr(receipt, field_name) != value:
                raise ValueError("Execution receipt does not bind the expected artifact")
    return receipt


def _numeric_suffix(value):
    match = re.search(r"(\d+)$", str(value))
    return int(match.group(1)) if match else None


def audit_partition_custody(assignments):
    errors = []
    components = {}
    for item in assignments:
        components.setdefault(item["component"], set()).add(item["role"])
    for component, roles in components.items():
        if len(roles) > 1:
            errors.append({"code": "COMPONENT_SPLIT", "component": component, "roles": sorted(roles)})
    out_of_scope = [item for item in assignments if item.get("scope") == "OOS" and _numeric_suffix(item["id"]) is not None]
    by_role = {}
    for item in out_of_scope:
        by_role.setdefault(item["role"], set()).add(_numeric_suffix(item["id"]))
    roles = sorted(by_role)
    oos_components = {item["component"] for item in out_of_scope}
    if len(roles) == 2 and len(oos_components) == 1:
        first, second = roles
        numbers = {number for numbers in by_role.values() for number in numbers}
        alternates = all(
            (number in by_role[first]) != (number in by_role[second]) for number in numbers
        )
        if alternates and len(by_role[first]) and len(by_role[second]):
            errors.append({"code": "ALTERNATING_ID_OOS_SPLIT", "roles": roles})
    return {
        "version": PARTITION_VERSION,
        "valid": not errors,
        "errors": errors,
        "component_count": len(components),
    }


def component_isolated_partition(records):
    assignments = []
    for record in records:
        assignments.append(
            {
                "id": record["id"],
                "component": record.get("component") or record.get("source_family"),
                "scope": record.get("scope"),
                "role": record["role"],
            }
        )
    return audit_partition_custody(assignments)


def next_promotion_status(record, new_status, *, origin="OPERATOR"):
    status = record.status
    if new_status not in PROMOTION_STATUSES:
        raise ValueError("Unknown promotion status")
    if new_status not in PROMOTION_TRANSITIONS[status]:
        raise ValueError("Illegal promotion status transition")
    if new_status == "ACTIVE" and origin == "TRAINING":
        raise ValueError("Training output cannot set ACTIVE")
    return replace(record, status=new_status)


def _dependencies_bound(record):
    required = (
        "model_sha256", "tokenizer_sha256", "training_catalog_sha256", "serving_catalog_sha256",
        "training_receipt_sha256", "partition_manifest_sha256", "rights_registry_sha256",
        "review_registry_sha256", "precision_plan_sha256", "score_contract_sha256",
        "sealed_execution_receipt_sha256", "approval_receipt_sha256",
    )
    return all(isinstance(record.get(field), str) and record.get(field) for field in required)


@dataclass
class PromotionRecord:
    release_id: str
    status: str = "CANDIDATE"
    origin: str = "TRAINING"
    parent_release: str | None = None
    dependencies: dict = field(default_factory=dict)

    def as_dict(self):
        return {
            "version": PROMOTION_VERSION,
            "release_id": self.release_id,
            "status": self.status,
            "origin": self.origin,
            "parent_release": self.parent_release,
            "dependencies": dict(self.dependencies),
        }


class ServingRegistry:
    def __init__(self):
        self.records = {}
        self.serving_pointer = None

    def add(self, record):
        self.records[record.release_id] = record
        return record

    def activate(self, release_id):
        record = self.records.get(release_id)
        if record is None:
            raise ValueError("Release is not registered")
        if record.status != "QUALIFIED":
            raise ValueError("Only a QUALIFIED release can be activated")
        if record.origin == "TRAINING":
            raise ValueError("Training output cannot set ACTIVE")
        if not _dependencies_bound(record.dependencies):
            raise ValueError("Release dependencies are incomplete")
        previous = self.serving_pointer
        self.serving_pointer = release_id
        record.status = "ACTIVE"
        return {"activated": release_id, "previous": previous}

    def rollback(self):
        current = self.records.get(self.serving_pointer)
        if current is None or not current.parent_release:
            raise ValueError("No previous release to roll back to")
        previous = self.records.get(current.parent_release)
        if previous is None or previous.status not in ADMISSIBLE_PREVIOUS:
            raise ValueError("Previous release is not admissible for rollback")
        self.serving_pointer = previous.release_id
        previous.status = "ACTIVE"
        current.status = "ROLLED_BACK"
        return {"activated": previous.release_id, "rolled_back": current.release_id}
