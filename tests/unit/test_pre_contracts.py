import copy
import importlib.util
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SPEC = ROOT / "specs" / "002-lesson-plan-generator"
IMPLEMENTED_SELECTORS = (
    "tests/unit/test_pedagogy_advisor.py::test_published_design_vectors",
    "tests/unit/test_classroom_context.py::test_design_vector_hash_is_canonical",
    "tests/integration/test_pedagogical_recommendations.py::test_admin_publishes_and_teacher_recommends_design_vector",
    "tests/integration/test_pedagogical_recommendations.py::test_cross_actor_consume_denied",
    "tests/integration/test_pre_projection.py::test_example_replay",
    "tests/integration/test_pre_projection.py::test_consume_binds_plan",
    "tests/integration/test_pre_schema.py::test_recommendation_binding",
)


def selector_exists(selector):
    path, _, name = selector.partition("::")
    target = ROOT / path
    return target.exists() and bool(re.search(r"def " + re.escape(name) + r"\b", target.read_text()))


def test_selector_existence():
    for selector in IMPLEMENTED_SELECTORS:
        assert selector_exists(selector), selector
    assert not selector_exists("tests/unit/does_not_exist.py::test_absent")
    ledger = json.loads((SPEC / "obligations.json").read_text())["obligations"]
    assert len(ledger) == 101
    for item in ledger:
        assert item["command"][:4] == [".venv/bin/python", "-m", "pytest", "-q"]
        assert "::test_" in item["command"][-1]


def test_pack_validator_runs_without_schema_library():
    result = subprocess.run([sys.executable, str(SPEC / "tools/validate_pack.py")],
                            capture_output=True, text=True, cwd=SPEC)
    assert result.returncode == 0, result.stdout + result.stderr
    assert '"status": "PARTIAL"' in result.stdout or '"status": "PASS"' in result.stdout
    assert '"obligations": 101' in result.stdout


def _load_validator():
    spec = importlib.util.spec_from_file_location("validate_pack_under_test", SPEC / "tools/validate_pack.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_pack_validator_enforces_selectors(tmp_path):
    module = _load_validator()
    document = json.loads((SPEC / "obligations.json").read_text())
    present, missing_files, missing_functions = module.selector_audit(document["obligations"])
    assert present == len(document["obligations"])
    assert not missing_files and not missing_functions
    forged = copy.deepcopy(document)
    forged["obligations"][0]["command"][-1] = "tests/unit/test_pre_contracts.py::test_missing_selector"
    copy_dir = tmp_path / "spec"
    shutil.copytree(SPEC, copy_dir)
    (copy_dir / "obligations.json").write_text(json.dumps(forged, ensure_ascii=False))
    module.ROOT = copy_dir
    module.REPO = ROOT
    with pytest.raises(AssertionError):
        module.main()


def test_independent_oracle_does_not_import_production_helpers():
    source = (ROOT / "tests/unit/pre_oracle.py").read_text()
    assert "khtn" not in source
    assert "pedagogy_advisor" not in source
    assert "execution_spec" not in source


def test_independent_oracle_matches_production_design_vectors():
    from khtn.domain.pedagogy_advisor import rank as production_rank
    from tests.unit import pre_oracle

    vectors = json.loads((SPEC / "examples/pre-vectors.json").read_text())["vectors"]
    for vector in vectors:
        production, production_pruned = production_rank(vector["context"], vector["annotation"])
        oracle, oracle_pruned = pre_oracle.rank(vector["context"], vector["annotation"])
        assert [(item["candidate_id"], item["score"], item["factors"]) for item in production] == \
            [(item["candidate_id"], item["score"], item["factors"]) for item in oracle]
        assert sorted((item["candidate_id"], tuple(item["reason_codes"])) for item in production_pruned) == \
            sorted((item["candidate_id"], tuple(item["reason_codes"])) for item in oracle_pruned)


def test_independent_oracle_removal_is_monotone():
    from tests.unit import pre_oracle

    context = {
        "class_size": 32, "duration_minutes": 45, "room_layout": "MOVABLE_DESKS",
        "seat_blocks": [16, 16], "movement_allowed": True, "equipment_tier": "FULL_LAB_KITS",
        "inventory": [{"resource_id": "student-kit", "count": 20, "unit": "bo",
                       "verified_at": "2026-09-01T00:00:00+00:00"},
                      {"resource_id": "demo-kit", "count": 4, "unit": "bo",
                       "verified_at": "2026-09-01T00:00:00+00:00"}],
        "projector": True, "board": True, "internet": True, "offline_simulation": True,
        "printed_sources": True, "pace": "STANDARD", "learner_variance": "HOMOGENEOUS",
        "prior_knowledge": "NOVICE", "attention": "STANDARD", "noise": "STANDARD",
    }
    annotation = {
        "knowledge_domain": "CONCEPTUAL", "misconception_severity": "HIGH",
        "empirical_misconception": True, "cognitive_load_index": 3,
        "eligible_candidate_ids": ["A", "B", "C", "D", "E", "F"],
        "candidate_resources": [
            {"candidate_id": "A", "requirements": [{"resource_id": "student-kit", "count": 1,
                                                    "basis": "PER_GROUP"}]},
            {"candidate_id": "B", "requirements": [{"resource_id": "demo-kit", "count": 1, "basis": "CLASS"}]},
            {"candidate_id": "C", "requirements": []}, {"candidate_id": "D", "requirements": []},
            {"candidate_id": "E", "requirements": []}, {"candidate_id": "F", "requirements": []}],
        "observation_claim_ids": ["c1"], "simulation_claim_ids": ["c1"], "visual_claim_ids": ["c1"],
        "worked_example_claim_ids": ["c1"], "spoken_claim_ids": ["c1"],
        "jigsaw_segment_ids": ["s1", "s2", "s3"],
    }
    full = set(pre_oracle.feasible_ids(context, annotation))
    assert full
    for candidate in sorted(full):
        reduced = copy.deepcopy(annotation)
        reduced["eligible_candidate_ids"] = [item for item in annotation["eligible_candidate_ids"]
                                             if item != candidate]
        reduced["candidate_resources"] = [item for item in annotation["candidate_resources"]
                                          if item["candidate_id"] != candidate]
        assert set(pre_oracle.feasible_ids(context, reduced)).issubset(full - {candidate})
