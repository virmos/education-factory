from __future__ import annotations

import copy
import hashlib
import json
import tempfile
from collections.abc import Callable
from pathlib import Path

import pytest

from ml.data_custody import (
    EXPOSED_HOLDOUT_REUSED,
    EXPOSURE_EXPOSED,
    EXPOSURE_UNTOUCHED,
    build_dataset_exposure_inventory,
    exposure_admission_errors,
    inventory_gaps,
    validate_scoring_data,
)
from scripts import build_scoring_evaluation as build
from scripts.build_scoring_evaluation import (
    build_split_receipt,
    seal_split_admission,
    validate_split_custody,
    verify_split_binding,
)
from tests.integration._data_harness import emit

FUNCTION = "test_dataset_inventory"
RUBRIC_REVISION = "a" * 64
V5_TEST_RELATIVE = ".local/scoring-data/scoring-synth-v5/test.jsonl"


def _row(record_id, *, question, answer, split, family):
    return {"id": record_id, "source_record_id": record_id, "split": split,
            "question_family": family, "rubric_family": f"rubric-{family}",
            "source_template_family": f"template-{family}",
            "label_provenance": "SYNTHETIC_ORACLE",
            "content": {"question": question, "answer": answer}}


def _write_corpus(root, rows, *, allowed_purposes=("evaluation", "training"),
                  origin="SYNTHETIC", authentic=False):
    content = {row["source_record_id"]: row["content"] for row in rows}
    source_path = root / "source.json"
    source_path.write_text(json.dumps(content), encoding="utf-8")
    digest = hashlib.sha256(source_path.read_bytes()).hexdigest()
    prepared = []
    for row in rows:
        record = copy.deepcopy(row)
        record.setdefault("source_id", "s1")
        record.setdefault("source_sha256", digest)
        record.setdefault("origin", origin)
        record.setdefault("authentic", authentic)
        record.setdefault("allowed_purposes", list(allowed_purposes))
        record.setdefault("rubric_revision", RUBRIC_REVISION)
        prepared.append(record)
    sources = {"s1": {"source_id": "s1", "path": "source.json", "sha256": digest,
                      "origin": origin, "authentic": authentic,
                      "rights_status": "AUTHORIZED", "allowed_purposes": list(allowed_purposes)}}
    return prepared, sources


def _canonical_digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=False).encode()).hexdigest()


def _v5_test_rows():
    path = Path(__file__).resolve().parents[2] / V5_TEST_RELATIVE
    if not path.is_file():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
        if len(rows) == 3:
            break
    return rows


def _origin_purpose():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        rows, sources = _write_corpus(root, [
            _row("r1", question="What is velocity?", answer="distance divided by time",
                 split="development", family="velocity"),
            _row("r2", question="Which gas does photosynthesis produce?", answer="oxygen",
                 split="confirmation", family="photosynthesis"),
        ])
        assert validate_scoring_data(rows, sources, root, purpose="evaluation") == []
        inventory = build_dataset_exposure_inventory(rows, prior_exposed={})
        assert inventory_gaps(inventory) == [], inventory_gaps(inventory)
        assert inventory["exposed_count"] == 0, inventory
        assert inventory["untouched_count"] == 2, inventory
        for record in inventory["records"]:
            assert record["exposure"] == EXPOSURE_UNTOUCHED, record
            assert record["origin"] == "SYNTHETIC", record
            assert record["allowed_purposes"] == ["evaluation", "training"], record
            assert record["question_family"] and record["rubric_family"], record
            assert len(record["rubric_revision"]) == 64, record
            assert len(record["content_sha256"]) == 64, record
        emit("cli-envelope", "origin_purpose",
             {"records": inventory["records"], "admissible": True})


def _family_leak():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        rows, _ = _write_corpus(root, [
            _row("r1", question="What is velocity?", answer="distance divided by time",
                 split="development", family="velocity"),
            _row("r2", question="Which gas does photosynthesis produce?", answer="oxygen",
                 split="confirmation", family="photosynthesis"),
        ])
        families = {"s1:r1": "lineage-velocity", "s1:r2": "lineage-photosynthesis"}
        assert validate_split_custody(rows, source_families=families) == []
        overlap = copy.deepcopy(rows)
        overlap[1]["question_family"] = overlap[0]["question_family"]
        errors = validate_split_custody(overlap, source_families=families)
        assert any(item["reason"] == "SPLIT_FAMILY_OVERLAP"
                   and item.get("field") == "question_family" for item in errors), errors
        shared = {"s1:r1": "lineage-shared", "s1:r2": "lineage-shared"}
        canonical = validate_split_custody(copy.deepcopy(rows), source_families=shared)
        assert any(item["reason"] == "SPLIT_FAMILY_OVERLAP"
                   and item.get("field") == "canonical_family" for item in canonical), canonical
        unbound = validate_split_custody(copy.deepcopy(rows),
                                         source_families={"s1:r1": "lineage"})
        assert any(item["reason"] == "SOURCE_FAMILY_UNBOUND"
                   and item["exit_code"] == 4 for item in unbound), unbound
        emit("cli-envelope", "family_leak",
             {"overlap": errors, "canonical": canonical, "unbound": unbound})


def _exposed_resplit():
    prior_rows = _v5_test_rows()
    prior_label = "scoring-synth-v5:test"
    prior = {prior_label: prior_rows} if prior_rows else {}
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        source_row = prior_rows[0] if prior_rows else {
            "id": "syn-test-prior", "split": "test",
            "answer": "tốc độ phản ứng tăng khi nhiệt độ",
            "criterion_target": "tốc độ phản ứng tăng khi nhiệt độ"}
        prior = prior or {prior_label: [source_row]}
        candidate = _row("fresh-0001", question="Giải thích tốc độ phản ứng",
                         answer=source_row["answer"], split="confirmation",
                         family="lineage-renamed")
        candidate["content"]["criterion_target"] = source_row["criterion_target"]
        rows, sources = _write_corpus(root, [candidate])
        inventory = build_dataset_exposure_inventory(rows, prior_exposed=prior)
        record = inventory["records"][0]
        assert record["exposure"] == EXPOSURE_EXPOSED, record
        assert record["split"] == "confirmation", record
        assert record["exposed_sources"] == [prior_label], record
        assert inventory["exposed_count"] == 1, inventory
        direct = exposure_admission_errors(inventory)
        assert direct == [{"reason": EXPOSED_HOLDOUT_REUSED, "row_id": "fresh-0001",
                           "exit_code": 2, "exposed_sources": [prior_label]}], direct
        assert validate_scoring_data(rows, sources, root, purpose="evaluation") == []
        errors = validate_scoring_data(rows, sources, root, purpose="evaluation",
                                       prior_exposed=prior)
        assert any(item["reason"] == EXPOSED_HOLDOUT_REUSED
                   and item["row_id"] == "fresh-0001" for item in errors), errors
        untouched = _row("fresh-0002", question="A genuinely new untouched question",
                         answer="a genuinely new untouched answer",
                         split="confirmation", family="lineage-brand-new")
        reset, reset_sources = _write_corpus(root, [untouched])
        control = validate_scoring_data(reset, reset_sources, root, purpose="evaluation",
                                        prior_exposed=prior)
        assert control == [], control
        renamed_inventory = build_dataset_exposure_inventory(
            [{**rows[0], "split": "development"}], prior_exposed=prior)
        assert renamed_inventory["records"][0]["exposure"] == EXPOSURE_EXPOSED, renamed_inventory
        emit("cli-envelope", "exposed_resplit",
             {"record": record, "admission_errors": errors, "control": control,
              "prior_source": prior_label, "real_v5_rows": len(prior_rows)})


def _missing_metadata():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        rows, sources = _write_corpus(root, [
            _row("r1", question="What is velocity?", answer="distance divided by time",
                 split="development", family="velocity")])
        assert validate_scoring_data(rows, sources, root, purpose="evaluation") == []
        missing_identity = copy.deepcopy(rows)
        del missing_identity[0]["label_provenance"]
        identity_errors = validate_scoring_data(missing_identity, sources, root,
                                                purpose="evaluation")
        assert identity_errors == [{"reason": "DATA_IDENTITY_INVALID", "row_id": "r1",
                                    "exit_code": 2}], identity_errors
        missing_rights = copy.deepcopy(sources)
        del missing_rights["s1"]["rights_status"]
        provenance_errors = validate_scoring_data(rows, missing_rights, root,
                                                  purpose="evaluation")
        assert provenance_errors == [{"reason": "DATA_PROVENANCE_INVALID", "row_id": "r1",
                                      "exit_code": 2}], provenance_errors
        unauthorized = copy.deepcopy(sources)
        unauthorized["s1"]["allowed_purposes"] = ["training"]
        purpose_errors = validate_scoring_data(rows, unauthorized, root, purpose="evaluation")
        assert purpose_errors == [{"reason": "PURPOSE_UNAUTHORIZED", "row_id": "r1",
                                   "exit_code": 2}], purpose_errors
        unbound = validate_split_custody(copy.deepcopy(rows), source_families={})
        assert any(item["reason"] == "SOURCE_FAMILY_UNBOUND" for item in unbound), unbound

        first = ("Explain how the velocity of a moving object can be calculated "
                 "from its distance and time.")
        second = ("Explain how the velocity of a moving object can be calculated "
                  "using its distance and time.")
        near = [_row("r1", question=first, answer="v = s / t", split="development",
                     family="velocity"),
                _row("r2", question=second, answer="v = s / t", split="confirmation",
                     family="photosynthesis")]
        near, _ = _write_corpus(root, near)
        near[0]["author_id"] = "fixture-human"
        near[1]["author_id"] = "fixture-human"
        families = {"s1:r1": "lineage-velocity", "s1:r2": "lineage-photosynthesis"}
        revision = "split-registry-3"
        review = {"row_ids": ["r1", "r2"],
                  "row_sha256": {row["id"]: _canonical_digest(row) for row in near},
                  "reviewer_id": "fixture-human", "decision": "DISTINCT_FAMILIES",
                  "rationale": "LOCAL_SYNTHETIC_FIXTURE", "registry_revision": revision}
        reviewers = {"revision": revision, "scope": ["split_custody"], "reviewers": {
            "fixture-human": {"person_id": "p1", "kind": "HUMAN", "subject_qualified": True,
                              "active": True, "independent": True},
            "other-human": {"person_id": "p2", "kind": "HUMAN", "subject_qualified": True,
                            "active": True, "independent": True}}}
        author_errors = validate_split_custody(copy.deepcopy(near), [review], reviewers, families)
        assert any(item["reason"] == "REVIEWER_AUTHOR_CONFLICT" for item in author_errors), \
            author_errors

        receipt_rows, _ = _write_corpus(root, [
            _row("c1", question="What is velocity?", answer="distance divided by time",
                 split="development", family="velocity"),
            _row("c2", question="Which gas does photosynthesis produce?", answer="oxygen",
                 split="confirmation", family="photosynthesis")])
        split_families = {"s1:c1": "lineage-velocity", "s1:c2": "lineage-photosynthesis"}
        receipt = build_split_receipt(receipt_rows, split_families)
        admission = seal_split_admission(receipt, "b" * 64, sealed_at="2026-09-13T00:00:00Z")
        receipt_path = root / "split-receipt.json"
        receipt_path.write_text(json.dumps(receipt), encoding="utf-8")
        corpus_path = root / "corpus.jsonl"
        corpus_path.write_text("\n".join(json.dumps(row) for row in receipt_rows) + "\n",
                               encoding="utf-8")
        assert verify_split_binding(receipt_path, corpus_path, admission)
        altered = copy.deepcopy(receipt_rows)
        altered[1]["content"]["question"] = "changed after sealing"
        corpus_path.write_text("\n".join(json.dumps(row) for row in altered) + "\n",
                               encoding="utf-8")
        with pytest.raises(build._Reject) as failure:
            verify_split_binding(receipt_path, corpus_path, admission)
        assert failure.value.reason == "SPLIT_CORPUS_CHANGED", failure.value.reason
        emit("cli-envelope", "missing_metadata",
             {"identity": identity_errors, "provenance": provenance_errors,
              "purpose": purpose_errors, "unbound": unbound, "author": author_errors,
              "corpus_changed": failure.value.reason})


def _new_family_seal():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        rows, _ = _write_corpus(root, [
            _row("n1", question="A brand new untouched photosynthesis question",
                 answer="oxygen", split="development", family="brand-new"),
            _row("n2", question="A brand new untouched respiration question",
                 answer="carbon dioxide", split="confirmation", family="brand-new-two")])
        families = {"s1:n1": "lineage-brand-new", "s1:n2": "lineage-brand-new-two"}
        assert validate_split_custody(rows, source_families=families) == []
        inventory = build_dataset_exposure_inventory(rows, prior_exposed={
            "scoring-synth-v5:test": [{"id": "other", "split": "test",
                                       "answer": "unrelated", "criterion_target": "unrelated"}]})
        assert exposure_admission_errors(inventory) == [], inventory
        assert inventory["untouched_count"] == 2, inventory
        receipt = build_split_receipt(rows, families)
        admission = seal_split_admission(receipt, "c" * 64, sealed_at="2026-09-13T00:00:00Z")
        assert admission["status"] == "SEALED", admission
        assert admission["serving_authorized"] is False, admission
        assert admission["split_receipt_sha256"] == build._canonical_digest(receipt), admission
        assert set(receipt) == {"s1:n1", "s1:n2"}, receipt
        receipt_path = root / "seal-receipt.json"
        receipt_path.write_text(json.dumps(receipt), encoding="utf-8")
        corpus_path = root / "seal-corpus.jsonl"
        corpus_path.write_text("\n".join(json.dumps(row) for row in rows) + "\n",
                               encoding="utf-8")
        assert verify_split_binding(receipt_path, corpus_path, admission)
        emit("cli-envelope", "new_family_seal",
             {"admission": {key: admission[key] for key in
                            ("status", "split_receipt_sha256", "serving_authorized")},
              "families": sorted(receipt)})


CASES: dict[str, Callable[[], None]] = {
    "origin_purpose": _origin_purpose,
    "family_leak": _family_leak,
    "exposed_resplit": _exposed_resplit,
    "missing_metadata": _missing_metadata,
    "new_family_seal": _new_family_seal,
}
