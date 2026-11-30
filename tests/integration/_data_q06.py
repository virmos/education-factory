from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path

from scripts.build_scoring_evaluation import (
    AGREEMENT_MINIMUM_PAIRS,
    agreement_report,
    chance_adjusted_weighted_agreement,
    exact_agreement,
    normalized_error,
    validate_human_annotation,
    weighted_agreement,
)
from tests.integration._data_harness import emit

FUNCTION = "test_label_agreement"
ROOT = Path(__file__).resolve().parents[2]


def _pair(left, right, maximum=100, minimum=0, slice_name="all"):
    return {"left": left, "right": right, "maximum": maximum, "minimum": minimum,
            "slice": slice_name}


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=False).encode()).hexdigest()


def _rating_digest(reviewer_id, row_sha, rubric_revision, ticks):
    return _digest({"reviewer_id": reviewer_id, "row_sha256": row_sha,
                    "rubric_revision": rubric_revision, "ticks": ticks})


def _exact_agreement():
    pairs = [_pair(0, 0), _pair(50, 50), _pair(100, 50), _pair(0, 100)]
    metric = exact_agreement(pairs)
    assert metric["value"] == 0.5, metric
    assert metric["numerator"] == 2 and metric["denominator"] == 4, metric

    constant = [_pair(100, 100) for _ in range(AGREEMENT_MINIMUM_PAIRS)]
    constant_exact = exact_agreement(constant)
    constant_error = normalized_error(constant)
    assert constant_exact["value"] == 1.0, constant_exact
    assert constant_error["value"] == 0.0, constant_error

    report = agreement_report(pairs)
    assert report["schema_version"] == "scoring-agreement-metrics-v1", report
    assert report["agreement_basis"] == "pre_adjudication_initial_ratings", report
    assert report["adjudication_used"] is False, report
    assert report["source"] == "independent_labels", report
    assert report["denominator"] == 4, report
    assert report["exact_agreement"]["value"] == 0.5, report
    emit("cli-envelope", "exact_agreement",
         {"metric": metric, "constant_exact": constant_exact, "constant_error": constant_error,
          "denominator": report["denominator"]})


def _weighted_agreement():
    pairs = [_pair(0, 0), _pair(100, 100), _pair(0, 50), _pair(50, 100)]
    metric = weighted_agreement(pairs)
    assert metric["name"] == "ordinal_weighted_agreement", metric
    assert metric["value"] == 0.75, metric
    assert metric["numerator"] == 3 and metric["denominator"] == 4, metric
    error = normalized_error(pairs)
    assert error["value"] == 0.25, error
    assert weighted_agreement(pairs)["value"] == 1.0 - normalized_error(pairs)["value"], metric

    report = agreement_report(pairs)
    assert report["weighting"] == "linear_ordinal_distance", report
    assert report["ordinal_weighted_agreement"]["value"] == 0.75, report
    emit("cli-envelope", "weighted_agreement",
         {"metric": metric, "error": error, "weighting": report["weighting"]})


def _normalized_error():
    pairs = [_pair(0, 0), _pair(50, 50), _pair(100, 50), _pair(0, 100)]
    metric = normalized_error(pairs)
    assert metric["name"] == "normalized_absolute_difference", metric
    assert metric["value"] == 0.375, metric
    assert metric["numerator"] == 1.5 and metric["denominator"] == 4, metric

    constant = [_pair(50, 50) for _ in range(AGREEMENT_MINIMUM_PAIRS)]
    assert normalized_error(constant)["value"] == 0.0, normalized_error(constant)
    assert weighted_agreement(constant)["value"] == 1.0, weighted_agreement(constant)

    sliced = [_pair(0, 0, slice_name="low"), _pair(100, 100, slice_name="low"),
              _pair(0, 100, slice_name="high"), _pair(50, 50, slice_name="high")]
    report = agreement_report(sliced)
    assert report["denominator"] == 4, report
    assert report["per_slice"]["low"]["denominator"] == 2, report
    assert report["per_slice"]["high"]["denominator"] == 2, report
    assert report["per_slice"]["low"]["normalized_absolute_difference"]["value"] == 0.0, report
    assert report["per_slice"]["high"]["normalized_absolute_difference"]["value"] == 0.5, report
    assert report["per_slice"]["low"]["precision"] == "INSUFFICIENT", report
    emit("cli-envelope", "normalized_error",
         {"metric": metric, "constant": normalized_error(constant),
          "slice_denominators": {name: value["denominator"]
                                 for name, value in report["per_slice"].items()}})


def _annotation_documents(directory, adjudication_tick):
    root = Path(directory)
    allowed = {"c1": [0, 100]}
    content = {"question": "q", "answer": "a", "allowed_ticks": allowed}
    (root / "source.json").write_text(json.dumps({"r1": content}), encoding="utf-8")
    source_sha = hashlib.sha256((root / "source.json").read_bytes()).hexdigest()
    row = {"id": "r1", "source_id": "s1", "source_record_id": "r1", "source_sha256": source_sha,
           "content": content, "origin": "AUTHENTIC", "authentic": True, "author_id": "author-1",
           "allowed_purposes": ["evaluation"], "question_family": "velocity",
           "rubric_family": "velocity-rubric", "source_template_family": "velocity-template",
           "rubric_revision": "a" * 64, "split": "development",
           "label_provenance": "SYNTHETIC_ORACLE"}
    rows = [row]
    revision = "registry-q06"
    reviewers = {"revision": revision, "scope": ["human_annotation"], "reviewers": {
        "a": {"person_id": "p1", "kind": "HUMAN", "subject_qualified": True,
              "active": True, "independent": True},
        "b": {"person_id": "p2", "kind": "HUMAN", "subject_qualified": True,
              "active": True, "independent": True},
        "judge": {"person_id": "p3", "kind": "HUMAN", "subject_qualified": True,
                  "active": True, "independent": True}}}
    row_sha = _digest(row)
    reviews = []
    for reviewer_id, tick in (("a", 0), ("b", 100)):
        ticks = {"c1": tick}
        reviews.append({"reviewer_id": reviewer_id, "row_sha256": row_sha,
                        "rubric_revision": row["rubric_revision"], "registry_revision": revision,
                        "ticks": ticks, "blind_commit_at": "2026-09-01T00:00:00Z",
                        "model_reveal_at": "2026-09-02T00:00:00Z",
                        "blind_commit_receipt": f"commit-{reviewer_id}",
                        "model_reveal_receipt": f"reveal-{reviewer_id}",
                        "rating_sha256": _rating_digest(reviewer_id, row_sha,
                                                        row["rubric_revision"], ticks)})
    judge = {"reviewer_id": "judge", "row_sha256": row_sha,
             "rubric_revision": row["rubric_revision"], "registry_revision": revision,
             "ticks": {"c1": adjudication_tick}, "reason": "LOCAL_SYNTHETIC_FIXTURE",
             "reviewed_at": "2026-09-03T00:00:00Z"}
    annotations = {"r1": {"reviews": reviews, "adjudication": judge, "allowed_ticks": allowed}}
    events = {}
    for review in reviews:
        for kind, sequence in (("COMMIT", 1), ("REVEAL", 2)):
            events[f"{kind.lower()}-{review['reviewer_id']}"] = {
                "event_type": kind, "reviewer_id": review["reviewer_id"],
                "row_sha256": review["row_sha256"], "rubric_revision": review["rubric_revision"],
                "rating_sha256": review["rating_sha256"], "registry_revision": revision,
                "sequence": sequence}
    sources = {"s1": {"source_id": "s1", "path": "source.json", "sha256": source_sha,
                      "origin": "AUTHENTIC", "authentic": True, "rights_status": "AUTHORIZED",
                      "allowed_purposes": ["evaluation"]}}
    return root, rows, annotations, reviewers, events, sources


def _pre_adjudication():
    with tempfile.TemporaryDirectory() as directory:
        root, rows, annotation, reviewers, events, sources = _annotation_documents(directory, 0)
        errors, agreement = validate_human_annotation(rows, annotation, reviewers, events)
        assert errors == [], errors
        assert agreement["exact_agreement_rate"] == 0.0, agreement
        first = agreement["independent_agreement"]
        assert first["agreement_basis"] == "pre_adjudication_initial_ratings", first
        assert first["adjudication_used"] is False, first
        assert first["exact_agreement"]["value"] == 0.0, first
        assert first["normalized_absolute_difference"]["value"] == 1.0, first

        _, rows_alt, annotation_alt, reviewers_alt, events_alt, _ = _annotation_documents(directory, 100)
        alt_errors, alternate = validate_human_annotation(rows_alt, annotation_alt,
                                                          reviewers_alt, events_alt)
        assert alt_errors == [], alt_errors
        assert alternate["independent_agreement"] == first, alternate

        for name, document in (("rows", rows), ("sources", sources),
                               ("annotations", annotation), ("reviewers", reviewers),
                               ("events", events)):
            (root / f"{name}.json").write_text(json.dumps(document), encoding="utf-8")
        command = [sys.executable, str(ROOT / "scripts/build_scoring_evaluation.py"),
                   "--rows", str(root / "rows.json"), "--sources", str(root / "sources.json"),
                   "--repo-root", str(root), "--check", "annotation",
                   "--annotations", str(root / "annotations.json"),
                   "--reviewers", str(root / "reviewers.json"),
                   "--authority-events", str(root / "events.json"),
                   "--output", str(root / "verdict.json")]
        process = subprocess.run(command, capture_output=True, text=True, cwd=ROOT)
        assert process.returncode == 0, process.stdout + process.stderr
        verdict = json.loads((root / "verdict.json").read_text(encoding="utf-8"))
        exposed = verdict["agreement"]["independent_agreement"]
        assert exposed["adjudication_used"] is False, exposed
        assert exposed["exact_agreement"]["value"] == 0.0, exposed
        assert exposed["chance_adjusted_weighted_agreement"]["value"] is None, exposed
        emit("cli-envelope", "pre_adjudication",
             {"errors": errors, "initial": first, "alternate_adjudication": alternate,
              "cli_exact": exposed["exact_agreement"],
              "cli_chance": exposed["chance_adjusted_weighted_agreement"]})


def _sparse_undefined():
    sparse = [_pair(0, 0), _pair(100, 100)]
    sparse_metric = chance_adjusted_weighted_agreement(sparse)
    assert sparse_metric["value"] is None, sparse_metric
    assert sparse_metric["undefined_reason"] == "INSUFFICIENT_PRECISION", sparse_metric
    assert sparse_metric["denominator"] == 2, sparse_metric
    assert exact_agreement(sparse)["value"] == 1.0, exact_agreement(sparse)

    constant = [_pair(100, 100) for _ in range(AGREEMENT_MINIMUM_PAIRS)]
    constant_metric = chance_adjusted_weighted_agreement(constant)
    assert constant_metric["value"] is None, constant_metric
    assert constant_metric["undefined_reason"] == "ZERO_EXPECTED_AGREEMENT_DENOMINATOR", constant_metric
    assert exact_agreement(constant)["value"] == 1.0, exact_agreement(constant)
    assert weighted_agreement(constant)["value"] == 1.0, weighted_agreement(constant)
    assert normalized_error(constant)["value"] == 0.0, normalized_error(constant)

    report = agreement_report(sparse)
    assert report["precision"] == "INSUFFICIENT", report
    assert report["chance_adjusted_weighted_agreement"]["undefined_reason"] == "INSUFFICIENT_PRECISION", report
    assert report["per_slice"]["all"]["precision"] == "INSUFFICIENT", report
    emit("cli-envelope", "sparse_undefined",
         {"sparse": sparse_metric, "constant": constant_metric,
          "exact": exact_agreement(constant), "weighted": weighted_agreement(constant),
          "normalized": normalized_error(constant), "precision": report["precision"]})


def _independent_control():
    pairs = [_pair(0, 0), _pair(0, 0), _pair(50, 50), _pair(0, 50)]
    report = agreement_report(pairs)
    assert report["precision"] == "SUFFICIENT", report
    assert report["exact_agreement"]["value"] == 0.75, report
    assert report["ordinal_weighted_agreement"]["value"] == 0.875, report
    assert report["normalized_absolute_difference"]["value"] == 0.125, report
    chance = report["chance_adjusted_weighted_agreement"]
    assert chance["value"] == 0.5, chance
    assert chance["undefined_reason"] is None, chance
    assert chance["observed_agreement"] == 0.875, chance
    assert chance["expected_agreement"] == 0.75, chance
    emit("cli-envelope", "independent_control",
         {"report": report, "chance": chance})


CASES: dict[str, Callable[[], None]] = {
    "exact_agreement": _exact_agreement,
    "weighted_agreement": _weighted_agreement,
    "normalized_error": _normalized_error,
    "pre_adjudication": _pre_adjudication,
    "sparse_undefined": _sparse_undefined,
    "independent_control": _independent_control,
}
