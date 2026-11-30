import json
from pathlib import Path

import pytest

from khtn.domain.pedagogy_advisor import rank, recommend

VECTORS = json.loads(
    Path("specs/002-lesson-plan-generator/examples/pre-vectors.json").read_text()
)["vectors"]


@pytest.mark.parametrize("vector", VECTORS, ids=[vector["id"] for vector in VECTORS])
def test_published_design_vectors(vector):
    ranked, pruned = rank(vector["context"], vector["annotation"])
    expected = vector["expected_primary"]
    if expected is None:
        assert ranked == []
    else:
        primary = ranked[0]
        assert primary["candidate_id"] == expected["candidate_id"]
        assert primary["score"] == expected["score"]
        assert [len(group["seats"]) for group in primary["grouping"]["groups"]] == expected["group_sizes"]
    assert sorted(item["candidate_id"] for item in pruned) == sorted(vector["expected_pruned"])


def test_partition_conserves_every_seat():
    from khtn.domain.pedagogy_advisor import partition

    for size in range(1, 61):
        assert sum(partition(size)) == size


def test_no_feasible_vector_returns_unavailable_fallback():
    vector = next(item for item in VECTORS if item["id"] == "no-feasible")
    result = recommend(vector["context"], vector["annotation"])
    assert result["primary"] is None
    assert result["fallback"]["status"] == "UNAVAILABLE"


def test_full_lab_vector_carries_two_reasons_and_fallback():
    vector = next(item for item in VECTORS if item["id"] == "full32-high-concept")
    result = recommend(vector["context"], vector["annotation"])
    assert result["primary"]["candidate_id"] == "A"
    assert len(result["primary"]["reasons"]) == 2
    assert result["fallback"]["status"] == "AVAILABLE"
    assert result["fallback"]["candidate"]["candidate_id"] != "A"
