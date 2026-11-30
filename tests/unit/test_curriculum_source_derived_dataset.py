import json
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from ml.data_contract import validate_dataset


ROOT = Path(__file__).resolve().parents[2]

ONTOLOGY = ROOT / ".local/ml-data/khtn8-curriculum-ontology-v2-draft-20260906.json"
CANDIDATE_REGISTER = ROOT / ".local/ml-data/khtn8-source-register-candidate-v2-20260906.json"

requires_local_ml_data = pytest.mark.skipif(
    not (ONTOLOGY.exists() and CANDIDATE_REGISTER.exists()),
    reason="gitignored .local/ml-data ontology fixtures are absent; supply them to run this builder test",
)


@requires_local_ml_data
def test_curriculum_source_derived_builder_is_split_safe_and_fail_closed(tmp_path):
    from scripts.build_curriculum_source_derived_dataset import build

    ontology = ONTOLOGY
    candidate_register = CANDIDATE_REGISTER
    base_register = ROOT / "ml/source_register_v1.json"
    output = tmp_path / "dataset.jsonl"
    manifest = tmp_path / "manifest.json"
    content_output = tmp_path / "content.json"
    build(SimpleNamespace(
        ontology=ontology,
        base_register=base_register,
        candidate_register=candidate_register,
        output=output,
        manifest=manifest,
        content_output=content_output,
    ))

    rows = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]
    content = json.loads(content_output.read_text(encoding="utf-8"))
    concepts = {item["id"]: item["title"] + ". " + item["description"] for item in content["concepts"]}
    report, records = validate_dataset(
        rows,
        concepts,
        content["id"],
        {},
        {},
        experimental=True,
        now=datetime(2026, 9, 6, tzinfo=timezone.utc),
    )
    assert report["valid"]
    assert not report["acceptance_eligible"]
    assert len(records) == 1200
    assert report["split_counts"] == {"train": 616, "test": 378, "dev": 206}
    assert report["source_page_split_overlap"] == []
    assert report["origin_counts"] == {"source-derived": 901, "synthetic": 299}
    assert len({row["id"] for row in rows}) == 1200
    assert len({concept_id for row in rows for concept_id, label in row["labels"].items() if label}) == 43

    # A copied row moved to another split must fail the same gate that protects
    # the real benchmark.  Changing only provenance fields cannot hide lexical
    # leakage from the validator.
    clone = dict(rows[0])
    clone.update({
        "id": "cross-split-copy",
        "split": "dev",
        "author_id": "independent-looking-author",
        "source_family": "independent-looking-source",
        "scenario_family": "independent-looking-scenario",
        "paraphrase_origin": "independent-looking-origin",
        "source_pages": [],
    })
    copied_report, _ = validate_dataset(
        rows + [clone],
        concepts,
        content["id"],
        {},
        {},
        experimental=True,
        now=datetime(2026, 9, 6, tzinfo=timezone.utc),
    )
    codes = {error["code"] for error in copied_report["errors"]}
    assert "NEAR_DUPLICATE_ACROSS_SPLITS" in codes
