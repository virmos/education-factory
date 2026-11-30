from __future__ import annotations

import json
from pathlib import Path

from .errors import require

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_PROTOCOL_PATH = ROOT / "specs/003-system-correctness-performance/scoring-research-protocol.json"
PROTOCOL_SCHEMA = "scoring-research-protocol-v1"
MACHINE_VERIFICATION_STATE = "AUTHORIZED_MACHINE_VERIFICATION"
MACHINE_VERIFICATION_AMENDMENT = (
    "specs/003-system-correctness-performance/scope-amendment-20260912-model-assisted-scoring.md"
)

EXPOSED_CORPORA = {
    "scoring_benchmark_v1": {"cases": 74, "sha256": "a207e426ceafeee2201b284737e50cff84730937dd1fdeb04faca7a80301a4a6"},
    "scoring_benchmark_holdout_v1": {"cases": 58, "sha256": "00b1d69022d0a2434116cd5f99cb13ccf93d80eceff16697bb69d9e6aa7bb6a8"},
    "scoring_benchmark_holdout_v2": {"cases": 53, "sha256": "10a1d8f380b6b3b6574152d1d9073188957254272b61dd32e8841581e66aca53"},
    "scoring_benchmark_holdout_v3": {"cases": 63, "sha256": "00502a407c3cf636eef027e512ef96ff036f02a6d26a0425f2376f3b61e49cc5"},
}


def is_exposed_corpus(corpus_id):
    return str(corpus_id) in EXPOSED_CORPORA


def assert_holdout_eligible(corpus_id):
    require(not is_exposed_corpus(corpus_id), "SCORING_HOLDOUT_EXPOSED",
            "Kho ngữ liệu đã công bố không thể dùng làm holdout mới.", 409,
            [{"field": "corpus_id", "code": "exposed"}])
    return True


def load_protocol(path=None):
    source = Path(path) if path is not None else DEFAULT_PROTOCOL_PATH
    return json.loads(source.read_text(encoding="utf-8"))


def agent_consensus_is_human_irr():
    return False


def machine_verification_authorization(protocol):
    if not isinstance(protocol, dict):
        return {}
    block = protocol.get("machine_verification")
    return block if isinstance(block, dict) else {}


def machine_verification_authorized(protocol):
    block = machine_verification_authorization(protocol)
    if block.get("state") != MACHINE_VERIFICATION_STATE:
        return False
    if block.get("authorized") is not True:
        return False
    if not block.get("authorization_receipt"):
        return False
    if not block.get("data_authorization") or not block.get("compute_authorization"):
        return False
    if block.get("runtime_dispatch") != "DEFAULT_OFF":
        return False
    if protocol.get("runtime_grading_enabled") is not False:
        return False
    return True


def require_machine_verification_authorization(protocol):
    require(machine_verification_authorized(protocol), "SCORING_MACHINE_VERIFICATION_UNAUTHORIZED",
            "Chưa được phép chấm điểm ngữ nghĩa ngoại tuyến có kiểm chứng máy.", 403)
    return True


def dispatch_allowed(protocol):
    if not isinstance(protocol, dict):
        return False
    if protocol.get("schema_version") != PROTOCOL_SCHEMA:
        return False
    if protocol.get("runtime_grading_enabled") is not False:
        return False
    authorization = protocol.get("authorization") or {}
    if authorization.get("authorized") is not True:
        return False
    if not authorization.get("authorization_receipt"):
        return False
    if not authorization.get("data_authorization") or not authorization.get("compute_authorization"):
        return False
    if protocol.get("human_irr") is None or protocol.get("uncertainty") is None:
        return False
    corpus = protocol.get("corpus") or {}
    if corpus.get("rights_cleared") is not True:
        return False
    return True


def require_dispatch_authorization(protocol):
    require(dispatch_allowed(protocol), "SCORING_RESEARCH_UNAUTHORIZED",
            "Chưa được phép chạy nghiên cứu chấm điểm ngữ nghĩa ngoại tuyến.", 403)
    return True
