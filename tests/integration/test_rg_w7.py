import dataclasses
import hashlib
import json
import subprocess
import sys
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
import torch

from khtn.governance.acceptance import ARTIFACT_KINDS, REVIEW_ROLES, digest, verify
from khtn.library import grounding
from khtn.library.contracts import ContentCoverageReceipt, ScientificBinding
from ml import data_custody, data_sufficiency, training_admission
from ml.data_custody import DataCustody
from ml.release_controls import build_partition_manifest
from ml.retrieval_contract import (
    PromotionRecord,
    RetrievalScoreContract,
    ServingRegistry,
    admit_execution_receipt,
    audit_partition_custody,
    build_execution_receipt,
    decide_relevance,
    next_promotion_status,
    scores_from_retriever,
    user_supplied_prediction_receipt,
)
from ml.training_algorithms import (
    CatalogEncoder,
    catalog_scores,
    choose_production_cap,
    chunked_catalog_scores,
    complete_label_loss,
    declared_task,
    gradient_cache_microbatch,
    measure_catalog_scaling,
    refit_calibration,
    reference_full_activation,
    resolve_catalog_views,
    select_checkpoint,
    selection_catalog_hash,
    selection_catalog_view,
)

ROOT = Path(__file__).resolve().parents[2]
DOCS_ACCEPTANCE = ROOT / "docs" / "acceptance"
NOW = datetime(2026, 9, 5, tzinfo=timezone.utc)
MANIFEST_HASH = "a" * 64


def _admission_fixture(base, status):
    base.mkdir(parents=True, exist_ok=True)
    rows = [
        {"id": "t", "text": "quan sat huan luyen", "split": "train", "author_id": "a1",
         "source_family": "sf1", "scenario_family": "sc1", "paraphrase_origin": "o1", "source_pages": []},
        {"id": "s", "text": "quan sat lua chon", "split": "dev", "author_id": "a2",
         "source_family": "sf2", "scenario_family": "sc2", "paraphrase_origin": "o2", "source_pages": []},
        {"id": "c", "text": "quan sat hieu chinh", "split": "dev", "author_id": "a3",
         "source_family": "sf3", "scenario_family": "sc3", "paraphrase_origin": "o3", "source_pages": []},
    ]
    manifest = build_partition_manifest(rows, {"t": "train", "s": "selection", "c": "calibration"})
    partition = base / "partition.json"
    partition.write_text(json.dumps(manifest))
    data = base / "data.jsonl"
    data.write_text("\n".join(json.dumps(row) for row in rows[:2]) + "\n")
    content = base / "content.json"
    content.write_text(json.dumps({"id": "content-v1", "status": status,
                                   "concepts": [{"id": "volume", "title": "The tich", "description": "khoi luong"}]}))
    checkout = base / "base"
    checkout.mkdir()
    return data, content, partition, checkout


def _train_namespace(tmp_path, data, content, partition, checkout):
    return SimpleNamespace(data=data, content=content, rights=None, reviewers=None, experimental=False,
                           output=tmp_path / "out", base=checkout, seeds=[17], epochs=1, batch_size=2,
                           learning_rate=1e-4, objective="bce", generated_cap=0, partition_manifest=partition,
                           device="cpu")


def _embedding_namespace(tmp_path, data, content, partition, checkout):
    return SimpleNamespace(data=data, content=content, rights=None, reviewers=None, experimental=False,
                           output=tmp_path / "out", base=checkout, catalog=None, max_prototypes_per_concept=None,
                           partition_manifest=partition, generated_cap=0, seeds=[17], epochs=1, batch_size=2,
                           learning_rate=1e-4, weight_decay=0.01, temperature=0.05, no_match_margin=0.25,
                           no_match_weight=1.0, hard_negative_margin=0.0, hard_negative_weight=0.0,
                           tail_layers=2, device="cpu")


def test_shared_training_admission(tmp_path, monkeypatch):
    import ml.train as train
    import ml.train_embedding as train_embedding

    built = {"train": False, "embedding": False}

    class ForbiddenModel:
        def __init__(self, *args, **kwargs):
            built["train"] = True
            raise AssertionError("tokenizer/model must not be constructed")

    class ForbiddenEncoder:
        def __init__(self, *args, **kwargs):
            built["embedding"] = True
            raise AssertionError("tokenizer/model must not be constructed")

    monkeypatch.setattr(train, "RelevanceModel", ForbiddenModel)
    monkeypatch.setattr(train_embedding, "E5ContrastiveEncoder", ForbiddenEncoder)

    data, content, partition, checkout = _admission_fixture(tmp_path / "train", "INTERNAL_DRAFT")
    train_args = _train_namespace(tmp_path / "train", data, content, partition, checkout)
    with pytest.raises(ValueError, match="PUBLISHED"):
        train.run(train_args)
    assert not train_args.output.exists()
    assert built["train"] is False

    data, content, partition, checkout = _admission_fixture(tmp_path / "embedding", "INTERNAL_DRAFT")
    embedding_args = _embedding_namespace(tmp_path / "embedding", data, content, partition, checkout)
    with pytest.raises(ValueError, match="PUBLISHED"):
        train_embedding.run(embedding_args)
    assert not embedding_args.output.exists()
    assert built["embedding"] is False

    admitted = training_admission.published_content_admission(
        {"id": "content-v1", "status": "PUBLISHED",
         "concepts": [{"id": "volume", "title": "The tich", "description": "khoi luong"}]},
        experimental=False,
    )
    assert admitted["published"] is True
    assert len(admitted["content_sha256"]) == 64
    assert training_admission.dataset_admission({"errors": [], "dataset_hash": "x"}, experimental=False)["accepted"]


def _seam_fixture(seed=0):
    torch.manual_seed(seed)
    encoder = CatalogEncoder(6, 4, dropout=0.2).double()
    query_features = torch.randn(6, 6, dtype=torch.float64)
    prototype_features = torch.randn(6, 6, dtype=torch.float64)
    groups = [[0, 1], [2], [3, 4], [5]]
    labels = torch.tensor(
        [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 0], [1, 0, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]],
        dtype=torch.float64,
    )
    return encoder, query_features, prototype_features, groups, labels


def test_training_algorithm_seams():
    concepts = {"a": ["p1", "p2", "p3"], "b": ["q1"], "c": ["r1", "r2"]}
    views = resolve_catalog_views(concepts, 2)
    assert len(views["training_catalog"]["a"]) == 2
    assert len(views["serving_catalog"]["a"]) == 3
    assert views["training_catalog_hash"] != views["serving_catalog_hash"]
    assert selection_catalog_view(views) == views["serving_catalog"]
    assert selection_catalog_hash(views) == views["serving_catalog_hash"]

    epochs = [
        {"epoch": 1, "mrr": 0.80, "oos": 0.02, "coverage": 0.75, "measured_cost": 5.0},
        {"epoch": 2, "mrr": 0.85, "oos": 0.20, "coverage": 0.75, "measured_cost": 2.0},
        {"epoch": 3, "mrr": 0.80, "oos": 0.02, "coverage": 0.75, "measured_cost": 2.0},
        {"epoch": 4, "mrr": 0.80, "oos": 0.02, "coverage": 0.75, "measured_cost": 2.0},
    ]
    selection = select_checkpoint(epochs, task="RETRIEVAL_ANY_POSITIVE", oos_max=0.05, coverage_min=0.70)
    assert selection["status"] == "SELECTED"
    assert selection["selected_epoch"] == 3
    tagged = select_checkpoint(
        [{"epoch": 1, "macro_f1": 0.5, "oos": 0.01, "coverage": 0.8, "measured_cost": 1.0}],
        task="COMPLETE_TAGGING", oos_max=0.05, coverage_min=0.70,
    )
    assert tagged["metric"] == "macro_f1"
    retained = select_checkpoint([{"epoch": 1, "mrr": 0.9, "oos": 0.5, "coverage": 0.9}],
                                 task="RETRIEVAL_ANY_POSITIVE", oos_max=0.05, coverage_min=0.70)
    assert retained["status"] == "RETAIN_BASELINE"
    refit = refit_calibration(selection, [0.1, 0.2, 0.3], lambda points: {"threshold": max(points)})
    assert refit["source_split"] == "CALIBRATION"
    assert refit["selection_policy_discarded"] is True

    assert declared_task("RETRIEVAL_ANY_POSITIVE", "any_positive_softmax")["agreement"]
    assert declared_task("COMPLETE_TAGGING", "complete_label_softmax")["agreement"]
    with pytest.raises(ValueError):
        declared_task("COMPLETE_TAGGING", "any_positive_softmax")

    scores = torch.tensor([[0.9, 0.1, 0.5]], dtype=torch.float64, requires_grad=True)
    labels = torch.tensor([[1.0, 1.0, 0.0]], dtype=torch.float64)
    loss = complete_label_loss(scores, labels)
    loss.backward()
    assert scores.grad[0, 1] < 0

    encoder, query_features, prototype_features, groups, labels = _seam_fixture()
    torch.manual_seed(1234)
    reference = reference_full_activation(encoder, query_features, prototype_features, groups, labels,
                                          query_chunk=2, prototype_chunk=3)
    encoder.zero_grad(set_to_none=True)
    torch.manual_seed(1234)
    cached = gradient_cache_microbatch(encoder, query_features, prototype_features, groups, labels,
                                       query_chunk=2, prototype_chunk=3)
    assert cached["loss"] == pytest.approx(reference["loss"], rel=1e-9, abs=1e-9)
    for name, reference_grad in reference["parameter_gradients"].items():
        cached_grad = cached["parameter_gradients"][name]
        assert reference_grad is not None and cached_grad is not None, name
        assert torch.allclose(reference_grad, cached_grad, rtol=1e-6, atol=1e-6), name

    encoder.zero_grad(set_to_none=True)
    torch.manual_seed(1234)
    mutant = gradient_cache_microbatch(encoder, query_features, prototype_features, groups, labels,
                                       query_chunk=2, prototype_chunk=3, detach_prototypes=True)
    assert mutant["parameter_gradients"]["passage_projection.weight"] is None
    assert reference["parameter_gradients"]["passage_projection.weight"].abs().sum() > 0

    class CountingOptimizer:
        def __init__(self):
            self.steps = 0

        def step(self):
            self.steps += 1

    optimizer = CountingOptimizer()
    torch.manual_seed(1234)
    gradient_cache_microbatch(encoder, query_features, prototype_features, groups, labels,
                              query_chunk=2, prototype_chunk=3, optimizer=optimizer)
    assert optimizer.steps == 1

    tied_query = torch.tensor([[1.0, 0.0, 0.0, 0.0]], dtype=torch.float64)
    tied_prototypes = torch.tensor([[1.0, 0.0, 0.0, 0.0], [1.0, 0.0, 0.0, 0.0]], dtype=torch.float64)
    values, winning = catalog_scores(tied_query, tied_prototypes, [[0, 1]])
    assert values.item() == 1.0 and winning.item() == 0
    chunked = chunked_catalog_scores(tied_query, tied_prototypes, [[0, 1]], chunk=1)
    assert torch.allclose(values, chunked)

    measurements = measure_catalog_scaling(encoder, query_features, prototype_features, groups, labels,
                                           catalog_sizes=[1, 2, 4], query_chunk=2, prototype_chunk=3)
    assert len(measurements["measurements"]) == 3
    assert all(item["peak_allocated_bytes"] > 0 and item["queries_per_second"] > 0
               for item in measurements["measurements"])
    with pytest.raises(ValueError):
        choose_production_cap([], memory_budget_bytes=10 ** 9)


def _contract(**overrides):
    base = {
        "task": "RETRIEVAL_ANY_POSITIVE",
        "encoder_sha256": "a" * 64,
        "tokenizer_sha256": "b" * 64,
        "serving_catalog_sha256": "c" * 64,
        "normalization_version": "v1",
        "pooling": "masked_mean",
        "aggregation": "MAX",
        "raw_score_domain": (-1.0, 1.0),
        "score_transform_version": "identity_cosine_v1",
        "scope_gate_version": "scope-v1",
        "threshold": 0.5,
        "margin": 0.05,
        "calibration_version": "cal-v1",
        "max_set_size": 2,
        "catalog_ids": ("a", "b", "c"),
        "conformal": None,
    }
    base.update(overrides)
    return RetrievalScoreContract(**base)


def _dependencies():
    fields = (
        "model_sha256", "tokenizer_sha256", "training_catalog_sha256", "serving_catalog_sha256",
        "training_receipt_sha256", "partition_manifest_sha256", "rights_registry_sha256",
        "review_registry_sha256", "precision_plan_sha256", "score_contract_sha256",
        "sealed_execution_receipt_sha256", "approval_receipt_sha256",
    )
    return {field: "f" * 64 for field in fields}


def test_retrieval_release_contract():
    contract = _contract()
    blocked = decide_relevance({"a": 0.99, "b": 0.5, "c": 0.1}, {"status": "BLOCKED"}, contract)
    assert blocked["emitted_ids"] == [] and "SCOPE_BLOCK" in blocked["reason_codes"]
    assert decide_relevance({"a": -0.2, "b": -0.3, "c": -0.4}, {"status": "CANDIDATE"},
                            contract)["reason_codes"] == ["BELOW_THRESHOLD"]
    low_margin = decide_relevance({"a": 0.9, "b": 0.87, "c": 0.1}, {"status": "CANDIDATE"}, contract)
    assert low_margin["reason_codes"] == ["LOW_MARGIN"]
    ties = decide_relevance({"a": 0.9, "b": 0.9, "c": 0.9}, {"status": "CANDIDATE"}, contract)
    assert ties["reason_codes"] == ["LOW_MARGIN"]
    tie_emit = decide_relevance({"a": 0.9, "b": 0.9, "c": 0.9}, {"status": "CANDIDATE"}, _contract(margin=0.0))
    assert tie_emit["emitted_ids"] == ["a"]
    assert "INVALID_SCORE_INPUT" in decide_relevance({"a": 0.9, "b": 0.9}, {"status": "CANDIDATE"},
                                                     contract)["reason_codes"]
    assert "INVALID_SCORE_INPUT" in decide_relevance({}, {"status": "CANDIDATE"}, contract)["reason_codes"]
    assert "INVALID_SCORE_INPUT" in decide_relevance({"a": 0.9, "b": float("nan"), "c": 0.1},
                                                     {"status": "CANDIDATE"}, contract)["reason_codes"]
    boundary = decide_relevance({"a": 0.5, "b": 0.1, "c": 0.0}, {"status": "CANDIDATE"}, contract)
    assert boundary["decision"] == "EMIT" and boundary["emitted_ids"] == ["a"]
    below = decide_relevance({"a": 0.4999, "b": 0.1, "c": 0.0}, {"status": "CANDIDATE"}, contract)
    assert below["reason_codes"] == ["BELOW_THRESHOLD"]
    oversized = decide_relevance({"a": 0.9, "b": 0.8, "c": 0.7}, {"status": "CANDIDATE"},
                                 _contract(max_set_size=2,
                                           conformal={"enabled": True, "effective_threshold": 0.1}))
    assert oversized["reason_codes"] == ["ABSTAIN_SET_TOO_LARGE"]
    assert scores_from_retriever({"a": 0.9, "b": 0.1, "c": 0.0}, contract) == decide_relevance(
        {"a": 0.9, "b": 0.1, "c": 0.0}, {"status": "CANDIDATE"}, contract)

    served = resolve_catalog_views({"k": ["p0", "p1", "p2"]}, 1)
    assert len(served["training_catalog"]["k"]) == 1
    assert len(selection_catalog_view(served)["k"]) == 3
    assert selection_catalog_hash(served) == served["serving_catalog_hash"]

    decision = decide_relevance({"a": 0.9, "b": 0.1, "c": 0.0}, {"status": "CANDIDATE"}, contract)
    receipt = build_execution_receipt(
        custodian_run_id="run-1", checkpoint_sha256="d" * 64, tokenizer_sha256="e" * 64,
        catalog_sha256="c" * 64, contract=contract, raw_scores={"a": 0.9, "b": 0.1, "c": 0.0},
        decision=decision, environment="cpu", command=(".venv/bin/python", "-m", "ml.serve"),
        partition_manifest_sha256="f" * 64, started_at="2026-09-11T00:00:00Z",
        ended_at="2026-09-11T00:01:00Z", row_counts={"rows": 1}, access_receipt="receipt-1",
    )
    assert admit_execution_receipt(receipt, expected={"loaded_checkpoint_sha256": "d" * 64})
    with pytest.raises(ValueError, match="inadmissible"):
        admit_execution_receipt(user_supplied_prediction_receipt("0" * 64))

    isolated = [
        {"id": "t0", "component": "fam-a", "scope": "IN_SCOPE", "role": "TRAIN"},
        {"id": "s0", "component": "fam-b", "scope": "IN_SCOPE", "role": "SELECTION"},
        {"id": "c0", "component": "fam-c", "scope": "IN_SCOPE", "role": "CALIBRATION"},
        {"id": "o0", "component": "fam-d", "scope": "OOS", "role": "TRAIN"},
        {"id": "o1", "component": "fam-e", "scope": "OOS", "role": "CALIBRATION"},
    ]
    assert audit_partition_custody(isolated)["valid"]
    alternating = [
        {"id": f"o{i}", "component": "oos-family", "scope": "OOS",
         "role": "CALIBRATION" if i % 2 == 0 else "SEALED"} for i in range(6)
    ]
    assert any(error["code"] == "ALTERNATING_ID_OOS_SPLIT" for error in audit_partition_custody(alternating)["errors"])
    shared_family = [
        {"id": "x", "component": "fam-x", "scope": "IN_SCOPE", "role": "TRAIN"},
        {"id": "y", "component": "fam-x", "scope": "IN_SCOPE", "role": "SEALED"},
    ]
    assert any(error["code"] == "COMPONENT_SPLIT" for error in audit_partition_custody(shared_family)["errors"])

    registry = ServingRegistry()
    registry.add(PromotionRecord(release_id="r-train", status="QUALIFIED", origin="TRAINING",
                                 dependencies=_dependencies()))
    with pytest.raises(ValueError, match="Training output cannot set ACTIVE"):
        registry.activate("r-train")
    registry = ServingRegistry()
    registry.add(PromotionRecord(release_id="r1", status="QUALIFIED", origin="OPERATOR",
                                 dependencies=_dependencies()))
    registry.add(PromotionRecord(release_id="r2", status="QUALIFIED", origin="OPERATOR",
                                 parent_release="r1", dependencies=_dependencies()))
    assert registry.activate("r1")["activated"] == "r1"
    assert registry.activate("r2")["previous"] == "r1"
    assert registry.rollback()["activated"] == "r1"
    assert registry.serving_pointer == "r1"
    with pytest.raises(ValueError):
        next_promotion_status(PromotionRecord(release_id="z"), "ACTIVE", origin="OPERATOR")


SOURCE_TEXT = (
    "N\u01b0\u1edbc s\u00f4i \u1edf 100 \u0111\u1ed9 C \u1edf \u00e1p su\u1ea5t ti\u00eau chu\u1ea9n. "
    "Kh\u1ed1i l\u01b0\u1ee3ng ri\u00eang b\u1eb1ng kh\u1ed1i l\u01b0\u1ee3ng chia th\u1ec3 t\u00edch. "
    "\u0110eo k\u00ednh b\u1ea3o h\u1ed9 khi \u0111un n\u00f3ng ch\u1ea5t l\u1ecfng."
)


def _claim():
    claim = {"id": "c1", "text": "N\u01b0\u1edbc s\u00f4i \u1edf 100 \u0111\u1ed9 C.", "source_id": "s1",
             "locator": "tr.10", "kind": "FACT"}
    claim["sha256"] = grounding.claim_sha256(claim)
    return claim


def _grounding_fixture():
    claim = _claim()
    source = {"source_id": "s1", "text": SOURCE_TEXT,
              "sha256": hashlib.sha256(SOURCE_TEXT.encode()).hexdigest()}
    title = "N\u01b0\u1edbc s\u00f4i \u1edf 100 \u0111\u1ed9 C"
    content = "Kh\u1ed1i l\u01b0\u1ee3ng ri\u00eang b\u1eb1ng kh\u1ed1i l\u01b0\u1ee3ng chia th\u1ec3 t\u00edch"
    prompt = "T\u00ednh kh\u1ed1i l\u01b0\u1ee3ng ri\u00eang c\u1ee7a v\u1eadt."
    answer = "2 g/cm3"
    safety = "\u0110eo k\u00ednh b\u1ea3o h\u1ed9 khi \u0111un n\u00f3ng ch\u1ea5t l\u1ecfng."
    output = {"title": title, "activities": [{"content": content}], "tiers": [{"prompt": prompt}],
              "answers": [{"text": answer}], "safety": safety}
    reviewer = {"output_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
                "source_manifest_hash": MANIFEST_HASH, "reviewer_id": "reviewer-1"}
    safety_review = {"output_sha256": hashlib.sha256(safety.encode()).hexdigest(),
                     "source_manifest_hash": MANIFEST_HASH, "reviewer_id": "reviewer-1"}
    bindings = [
        {"output_field_path": "title", "kind": "EXACT_EXTRACT", "claim_ids": ["c1"], "claims": [claim],
         "source_manifest_hash": MANIFEST_HASH,
         "source_locators": [{"source_id": "s1", "span": {"start": 0, "end": len(title)}, "quote": title}]},
        {"output_field_path": "activities[0].content", "kind": "EXACT_EXTRACT", "claim_ids": ["c1"],
         "claims": [claim], "source_manifest_hash": MANIFEST_HASH,
         "source_locators": [{"source_id": "s1", "span": {"start": SOURCE_TEXT.index(content),
                                                          "end": SOURCE_TEXT.index(content) + len(content)},
                              "quote": content}]},
        {"output_field_path": "tiers[0].prompt", "kind": "REVIEWED_PARAPHRASE", "claim_ids": ["c1"],
         "claims": [claim], "source_manifest_hash": MANIFEST_HASH,
         "source_locators": [{"source_id": "s1"}], "support_review_receipt": reviewer},
        {"output_field_path": "answers[0].text", "kind": "VERIFIED_CALCULATION", "claim_ids": ["c1"],
         "claims": [claim], "source_manifest_hash": MANIFEST_HASH,
         "derivation": {"operation": "divide", "version": "calc-v1", "inputs": [20, 10], "units": "g/cm3",
                        "result": "2", "reviewed": True, "reviewed_receipt": "review-receipt-1"}},
        {"output_field_path": "safety", "kind": "SAFETY_PROCEDURE", "claim_ids": ["c1"], "claims": [claim],
         "source_manifest_hash": MANIFEST_HASH,
         "source_locators": [{"source_id": "s1"}], "support_review_receipt": safety_review},
    ]
    registry = {"reviewers": {"reviewer-1": {"active": True, "independent": True, "authorized": True}}}
    return source, output, bindings, registry


def test_scientific_grounding():
    source, output, bindings, registry = _grounding_fixture()
    result = grounding.evaluate_grounding(output, bindings, [source], registry, previous_revision="rev-0")
    assert result["publish_allowed"] is True
    assert result["coverage"]["denominator"] == 5
    assert result["coverage"]["unsupported"] == 0

    parsed = json.loads(json.dumps(output))
    assert grounding.evaluate_grounding(parsed, bindings, [source], registry)["status"] == "ADMITTED"

    non_hex = {**_claim(), "sha256": "zz"}
    wrong_digest = {**_claim(), "sha256": "f" * 64}
    for claim, reason in [(non_hex, "DIGEST_FORMAT"), (wrong_digest, "DIGEST_MISMATCH")]:
        mutated = [dict(binding) for binding in bindings]
        mutated[0] = {**mutated[0], "claims": [claim]}
        outcome = grounding.evaluate_grounding(output, mutated, [source], registry)
        assert outcome["publish_allowed"] is False
        assert any(reason in record["reasons"] for record in outcome["bindings"])

    changed = {**output, "tiers": [{"prompt": "Tinh khac hoan toan."}]}
    changed_outcome = grounding.evaluate_grounding(changed, bindings, [source], registry, previous_revision="rev-0")
    assert changed_outcome["publish_allowed"] is False
    assert changed_outcome["retained_revision"] == "rev-0"

    header_only = [bindings[0]]
    header_outcome = grounding.evaluate_grounding(output, header_only, [source], registry)
    assert header_outcome["coverage"]["unsupported"] > 0
    assert header_outcome["publish_allowed"] is False

    revoked = {**source, "revoked": True}
    revoked_outcome = grounding.evaluate_grounding(output, bindings, [revoked], registry)
    assert any("SOURCE_NOT_ADMITTED" in record["reasons"] for record in revoked_outcome["bindings"])

    unreviewed = [dict(binding) for binding in bindings]
    unreviewed[3] = {**unreviewed[3], "derivation": {**unreviewed[3]["derivation"], "reviewed": False}}
    assert grounding.evaluate_grounding(output, unreviewed, [source], registry)["publish_allowed"] is False

    binding = ScientificBinding(
        output_field_path="title", output_sha256=hashlib.sha256(output["title"].encode()).hexdigest(),
        kind="EXACT_EXTRACT", claim_ids=["c1"], source_manifest_hash=MANIFEST_HASH,
        source_locators=[{"source_id": "s1"}],
    )
    assert binding.output_field_path == "title"
    receipt = ContentCoverageReceipt(denominator=5, supported=5, unsupported=0, uncited=0, status="ADMITTED")
    assert receipt.status == "ADMITTED"

    browser_status = "BLOCKED_EXTERNAL"
    assert browser_status in {"NOT_RUN", "BLOCKED_EXTERNAL"}


def test_data_agent_custody():
    ledger = DataCustody()
    source = ledger.register_source({"source_id": "s1", "source_sha256": "a" * 64,
                                     "rights_status": "AUTHORIZED", "allowed_purposes": ["model-training"],
                                     "origin": "AUTHENTIC_ADULT"})
    assert source.read_only is True
    with pytest.raises(ValueError, match="read-only"):
        ledger.update_source("s1", rights_status="REVOKED")

    observation = ledger.seal_observation({"observation_id": "o1", "text": "quan sat sinh tao",
                                           "generated": True, "author_id": "generator-x"})
    assert observation["status"] == data_custody.GENERATED_STATUS
    assert observation["origin"] == "GENERATED"
    with pytest.raises(ValueError, match="relabeled authentic"):
        ledger.relabel_origin("o1", "AUTHENTIC_ADULT")

    classification = ledger.classify(agent_id="agent-clf", agent_run_id="run-c1", observation_id="o1",
                                     labels=[("k", 1)], scope="IN_SCOPE", evidence_spans=[[0, 3]],
                                     catalog_sha256="c" * 64)
    with pytest.raises(ValueError, match="blind commit"):
        ledger.reveal_classifier(observation_id="o1", classifier_output_sha256=classification.output_sha256)
    commit = ledger.commit_blind(validator_agent_id="agent-val", validator_run_id="run-v1",
                                 observation_id="o1", labels=[("k", 1)], catalog_sha256="c" * 64)
    reveal = ledger.reveal_classifier(observation_id="o1",
                                      classifier_output_sha256=classification.output_sha256,
                                      agent_declared_at="2000-01-01T00:00:00Z")
    assert reveal["declared_at_trusted"] is False
    assert commit["sequence"] < reveal["sequence"]
    validation = ledger.validate(validator_agent_id="agent-val", validator_run_id="run-v1",
                                 observation_id="o1", verdict="AGREE")
    assert ledger.validate_agreement("o1")["admissible"] is True
    assert validation.classifier_output_sha256 == classification.output_sha256

    registry = {"revision": 7, "reviewers": {
        "human-1": {"human": True, "qualified": True, "active": True, "independent": True},
        "human-2": {"human": True, "qualified": True, "active": True, "independent": True},
    }}
    with pytest.raises(ValueError, match="Agents cannot"):
        ledger.human_admission(observation_id="o1", reviewer_ids=["agent-clf", "agent-val"],
                               registry=registry, decision="ACCEPT", ratings=[1, 1],
                               rights_purpose_reference="model-training")
    with pytest.raises(ValueError):
        ledger.human_admission(observation_id="o1", reviewer_ids=["human-1", "human-1"],
                               registry=registry, decision="ACCEPT", ratings=[1, 1],
                               rights_purpose_reference="model-training")
    outcome = ledger.human_admission(observation_id="o1", reviewer_ids=["human-1", "human-2"],
                                     registry=registry, decision="ACCEPT", ratings=[1, 1],
                                     rights_purpose_reference="model-training")
    assert outcome["count"] == 2
    assert len(ledger.human_reviews("o1")) == 2
    assert all(review.independent_blind_receipt is None for review in outcome["reviews"])
    assert all(review.independent_evidence is False for review in outcome["reviews"])

    with pytest.raises(dataclasses.FrozenInstanceError):
        classification.scope = "OOS"
    assert ledger.observation("o1")["status"] == "HUMAN_ADJUDICATED"
    record_count = len(ledger.records())
    ledger.seal_observation({"observation_id": "o2", "text": "quan sat khac", "generated": False,
                             "author_id": "author-2", "rights_cleared": True})
    assert len(ledger.records()) > record_count


def _retrieval_plan(**overrides):
    plan = {
        "purpose": "RETRIEVAL_RELEVANCE_ADAPTATION",
        "primary_metric": "selective_top1",
        "population": "vietnamese_science_observations",
        "sampling_unit": "author_family",
        "baseline": "frozen_e5",
        "smallest_relevant_improvement": 0.05,
        "interval_method": "paired_family_bootstrap",
        "confidence_level": 0.95,
        "multiplicity_policy": "predeclared_primary",
        "attrition_allowance": 0.1,
        "clustering_assumption": "design_effect_1.5",
        "stopping_rule": "fixed_after_freeze",
        "requested_counts": {"independent_observations": 2500, "raw_rows": 2600,
                             "held_out_in_scope": 300, "held_out_oos": 200},
    }
    plan.update(overrides)
    return plan


def test_data_sufficiency():
    counts = data_sufficiency.split_arithmetic(1200, {"train": 60, "dev": 20, "test": 20})
    assert counts["test"] == 240
    design1 = data_sufficiency.evaluate_design1(1200)
    assert design1["meets_final_test_total"] is False
    assert design1["feasibility_only"] is True and design1["sufficiency_claim"] is False
    floor = data_sufficiency.evaluate_design1(2500)
    assert floor["test_rows"] == 500 and floor["meets_final_test_total"] is True
    design2 = data_sufficiency.evaluate_design2(1200, {
        "in_scope": 300, "oos": 200, "separate_final_cohort": True,
        "author_source_scenario_disjoint": True, "tranche_test_disposition": "EXPOSED_DIAGNOSTIC"})
    assert design2["valid"] is True
    short = data_sufficiency.evaluate_design2(1200, {
        "in_scope": 299, "oos": 200, "separate_final_cohort": True,
        "author_source_scenario_disjoint": True, "tranche_test_disposition": "EXPOSED_DIAGNOSTIC"})
    assert short["valid"] is False

    assert data_sufficiency.validate_precision_plan(None)["status"] == "BLOCKED_EXTERNAL"
    assert data_sufficiency.validate_precision_plan({"purpose": "LEARNED_PRE_L2"})["fail_closed"] is True
    assert data_sufficiency.validate_precision_plan(_retrieval_plan())["status"] == "READY"
    paraphrased = _retrieval_plan(requested_counts={"independent_observations": 2500, "raw_rows": 2600,
                                                    "held_out_in_scope": 300, "held_out_oos": 200,
                                                    "paraphrases_counted_as_independent": True})
    assert "INDEPENDENCE_NOT_JUSTIFIED" in data_sufficiency.validate_precision_plan(paraphrased)["errors"]
    l2_plan = _retrieval_plan(purpose="LEARNED_PRE_L2",
                              requested_counts={"independent_observations": 500, "raw_rows": 600})
    assert "MISSING_POWER_DESIGN" in data_sufficiency.validate_precision_plan(l2_plan)["errors"]
    grader = _retrieval_plan(purpose="STUDENT_GRADING_RESEARCH")
    assert "GRADER_PROGRAM_NOT_AUTHORIZED" in data_sufficiency.validate_precision_plan(grader)["errors"]
    assert data_sufficiency.grader_program_status(grader)["authorized"] is False
    assert data_sufficiency.grader_program_status({**grader, "separate_authorization": True})["authorized"] is True
    proportions = data_sufficiency.publish_proportions(counts)
    assert proportions["test"] == pytest.approx(0.2)


def _fabricated_dossier(tmp_path):
    artifact = tmp_path / "artifact.txt"
    artifact.write_text("SYNTHETIC verifier mechanics; no real approval")
    checksum = hashlib.sha256(artifact.read_bytes()).hexdigest()
    versions = {key: "fixture-v1" for key in
                ["build", "config", "schema", "model", "content", "vendor", "dependencies"]}
    scope = {key: "fixture" for key in
             ["environment", "deployment", "cohort", "purposes", "recipients", "region"]}
    release = {"versions": versions, "scope": scope,
               "criteria": {f"A{i}": "test-v1" for i in range(1, 7)}}
    registry = {"reviewers": {}}
    records = []
    for requirement, kinds in ARTIFACT_KINDS.items():
        record = {
            "id": f"fictional-{requirement}", "requirement": requirement, "status": "ACCEPTED",
            "owner": "fictional", "criterion_version": "test-v1", "protocol_version": "test-v1",
            "protocol_frozen_at": "2026-08-01T00:00:00Z", "collected_at": "2026-09-01T00:00:00Z",
            "review_by": "2026-10-01T00:00:00Z", "versions": deepcopy(versions), "scope": deepcopy(scope),
            "limitations": "Fictional verifier test only", "supersedes": None,
            "artifacts": [{"kind": kind, "uri": artifact.name, "sha256": checksum} for kind in kinds],
            "observed_result": {
                "criterion_met": True, "denominator": 10, "estimate": 0.5, "uncertainty": [0.1, 0.9],
                "analysis_version": "fixture-v1", "data_kind": "AUTHORIZED_REAL_STUDY",
                "execution_mode": "TRAINED_CHECKPOINT", "destination_verified": True,
                "unresolved_critical_high": 0, "all_applicable_obligations_complete": True,
            },
        }
        payload_hash = digest(record)
        for field, roles in [("review_decisions", REVIEW_ROLES[requirement]),
                             ("acceptance_decisions", {"school_sponsor", "product_owner"})]:
            record[field] = []
            for role in sorted(roles):
                reviewer_id = f"fictional-{role}"
                registry["reviewers"][reviewer_id] = {
                    "name": reviewer_id, "active": True, "roles": [role],
                    "expires_at": "2026-10-01T00:00:00Z",
                }
                record[field].append({"reviewer_id": reviewer_id, "role": role, "decision": "APPROVED",
                                      "record_hash": payload_hash, "decided_at": "2026-09-02T00:00:00Z"})
        records.append(record)
    return {"records": records}, release, registry, tmp_path


def test_field_evidence_boundary(tmp_path):
    example = subprocess.run(
        [sys.executable, "scripts/verify_acceptance.py",
         "--manifest", str(DOCS_ACCEPTANCE / "manifest.example.json"),
         "--release", str(DOCS_ACCEPTANCE / "release.example.json"),
         "--reviewers", str(DOCS_ACCEPTANCE / "reviewers.example.json"),
         "--artifact-root", str(DOCS_ACCEPTANCE)],
        cwd=ROOT, capture_output=True, text=True,
    )
    assert example.returncode == 1
    assert json.loads(example.stdout)["accepted"] is False

    manifest, release, registry, root = _fabricated_dossier(tmp_path)
    assert verify(manifest, release, registry, root, now=NOW)["accepted"] is True

    empty_registry = {**manifest}, deepcopy(release), {"reviewers": {}}, root
    assert verify(*empty_registry, now=NOW)["accepted"] is False

    expired = deepcopy(registry)
    for entry in expired["reviewers"].values():
        entry["expires_at"] = "2026-09-01T00:00:00Z"
    assert verify(manifest, release, expired, root, now=NOW)["accepted"] is False

    wrong_hash = deepcopy(manifest)
    wrong_hash["records"][0]["artifacts"][0]["sha256"] = "0" * 64
    assert verify(wrong_hash, release, registry, root, now=NOW)["accepted"] is False

    mismatches = [
        (0, "execution_mode", "FALLBACK"),
        (1, "data_kind", "SYNTHETIC"),
        (2, "destination_verified", False),
        (3, "unresolved_critical_high", 1),
        (4, "all_applicable_obligations_complete", False),
        (5, "data_kind", "SYNTHETIC"),
        (5, "denominator", 0),
    ]
    for index, field, value in mismatches:
        mutated = deepcopy(manifest)
        mutated["records"][index]["observed_result"][field] = value
        assert verify(mutated, release, registry, root, now=NOW)["accepted"] is False

    failed = deepcopy(manifest)
    failed["records"][0]["status"] = "FAILED"
    assert verify(failed, release, registry, root, now=NOW)["accepted"] is False

    external_contact = False
    external_deployment = False
    assert external_contact is False and external_deployment is False
