import copy
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from khtn.application.lesson_provider import build_candidate
from khtn.domain.errors import DomainError
from khtn.domain.execution_spec import (
    compile_execution_spec,
    payload_without_hash,
    spec_sha256,
    validate_execution_spec,
)
from khtn.domain.lesson_contracts import PlanContent, bind_content, parse_plan_content

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / "specs/002-lesson-plan-generator/examples"
RECORD = json.loads((EXAMPLES / "pedagogical-recommendation.json").read_text())
ANNOTATION = json.loads((EXAMPLES / "pre-annotation.json").read_text())
CONCEPT = {
    "concept_id": RECORD["concept_id"],
    "title": "Dung dịch",
    "prerequisites_complete": True,
    "claims": [{"id": "c1", "text": "Dung dịch gồm chất tan và dung môi.", "source_id": "s1",
                "locator": "tr.10", "sha256": "a" * 64, "kind": "FACT"}],
}


def _request(spec):
    payload = spec.model_dump(mode="json") if hasattr(spec, "model_dump") else dict(spec)
    return {"concept_id": RECORD["concept_id"], "curriculum_version": RECORD["curriculum_version"],
            "class_id": RECORD["class_id"], "title": "Dung dịch 8A", "duration_minutes": 45,
            "class_size": 32, "notes": "", "execution_spec": payload}


def test_fallback_spec_compiles_demo_pairs():
    spec = compile_execution_spec(RECORD, "FALLBACK", ANNOTATION)
    assert spec.candidate_id == "B"
    assert spec.grouping.mode == "THINK_PAIR_SHARE"
    assert spec.grouping.group_sizes == [2] * 16
    assert [(item.resource_id, item.scope) for item in spec.resources] == [("demo-kit", "WHOLE_CLASS")]
    assert spec.spec_sha256 == spec_sha256(spec)
    assert spec.observation_mode == "TEACHER_DEMO"


def test_primary_spec_compiles_lab_teams():
    spec = compile_execution_spec(RECORD, "PRIMARY", ANNOTATION)
    assert spec.candidate_id == "A"
    assert spec.grouping.mode == "TEAM"
    assert spec.grouping.group_sizes == [4] * 8
    assert [(item.resource_id, item.scope) for item in spec.resources] == [("student-kit", "PER_GROUP")]
    assert spec.observation_mode == "STUDENT_LAB"


@pytest.mark.parametrize("choice", ["PRIMARY", "FALLBACK"])
def test_compiled_spec_governs_content(choice):
    spec = compile_execution_spec(RECORD, choice, ANNOTATION)
    content = bind_content(build_candidate(_request(spec), CONCEPT), RECORD, choice)
    validate_execution_spec(content, spec.model_dump(mode="json"), RECORD, choice)
    first = next(activity for activity in content.activities if activity.setting == "IN_CLASS")
    assert first.logistics.group_sizes == spec.grouping.group_sizes
    assert first.logistics.mode == spec.grouping.mode
    assert [equipment.name for equipment in first.logistics.equipment] == \
        [item.resource_id for item in spec.resources]


def test_validator_rejects_content_grouping_mismatch():
    spec = compile_execution_spec(RECORD, "FALLBACK", ANNOTATION)
    content = bind_content(build_candidate(_request(spec), CONCEPT), RECORD, "FALLBACK")
    payload = content.model_dump(mode="json")
    payload["activities"][0]["logistics"]["group_sizes"] = [4] * 8
    with pytest.raises(DomainError) as error:
        validate_execution_spec(payload, spec.model_dump(mode="json"), RECORD, "FALLBACK")
    assert error.value.code == "EXECUTION_GROUPING_MISMATCH"


def test_validator_rejects_per_group_lab_kits_for_demo_fallback():
    spec = compile_execution_spec(RECORD, "FALLBACK", ANNOTATION)
    content = bind_content(build_candidate(_request(spec), CONCEPT), RECORD, "FALLBACK")
    payload = content.model_dump(mode="json")
    payload["activities"][0]["logistics"]["equipment"] = [
        {"name": "student-kit", "quantity": 1, "scope": "PER_GROUP", "alternative": None}]
    with pytest.raises(DomainError) as error:
        validate_execution_spec(payload, spec.model_dump(mode="json"), RECORD, "FALLBACK")
    assert error.value.code == "EXECUTION_RESOURCE_MISMATCH"


def test_validator_rejects_tampered_spec_hash():
    spec = compile_execution_spec(RECORD, "PRIMARY", ANNOTATION)
    tampered = spec.model_dump(mode="json")
    tampered["grouping"]["group_sizes"] = [2] * 16
    content = bind_content(build_candidate(_request(spec), CONCEPT), RECORD, "PRIMARY")
    with pytest.raises(DomainError) as error:
        validate_execution_spec(content, tampered, RECORD, "PRIMARY")
    assert error.value.code == "EXECUTION_SPEC_INVALID"


def test_validator_rejects_binding_mismatch():
    spec = compile_execution_spec(RECORD, "PRIMARY", ANNOTATION)
    content = bind_content(build_candidate(_request(spec), CONCEPT), RECORD, "PRIMARY")
    payload = content.model_dump(mode="json")
    payload["recommendation_metadata"]["candidate_id"] = "E"
    with pytest.raises(DomainError) as error:
        validate_execution_spec(payload, spec.model_dump(mode="json"), RECORD, "PRIMARY")
    assert error.value.code == "EXECUTION_BINDING_MISMATCH"


def test_spec_compilation_is_deterministic_and_hash_bound():
    first = compile_execution_spec(RECORD, "FALLBACK", ANNOTATION)
    second = compile_execution_spec(copy.deepcopy(RECORD), "FALLBACK", ANNOTATION)
    assert first.model_dump(mode="json") == second.model_dump(mode="json")
    assert spec_sha256(first) == spec_sha256(second)
    assert "spec_sha256" not in payload_without_hash(first)


def test_validator_not_anchored_to_recommended_grouping():
    spec = compile_execution_spec(RECORD, "PRIMARY", ANNOTATION).model_dump(mode="json")
    assert spec["grouping"]["group_sizes"] == [4] * 8
    spec["grouping"]["mode"] = "THINK_PAIR_SHARE"
    spec["grouping"]["group_sizes"] = [2] * 16
    spec["spec_sha256"] = spec_sha256(spec)
    content = bind_content(build_candidate(_request(spec), CONCEPT), RECORD, "PRIMARY")
    assert content.activities[0].logistics.group_sizes == [2] * 16
    with pytest.raises(DomainError) as error:
        validate_execution_spec(content, spec, RECORD, "PRIMARY", ANNOTATION)
    assert error.value.code == "EXECUTION_GROUPING_MISMATCH"


def test_observation_patterns_and_transition_are_consumed():
    spec = compile_execution_spec(RECORD, "FALLBACK", ANNOTATION)
    content = bind_content(build_candidate(_request(spec), CONCEPT), RECORD, "FALLBACK")
    first = next(activity for activity in content.activities if activity.setting == "IN_CLASS")
    assert first.logistics.transition_minutes == spec.grouping.transition_minutes
    assert first.logistics.visual_cue == spec.grouping.visual_cue
    assert first.logistics.audible_cue == spec.grouping.audible_cue
    assert spec.observation_mode in first.content
    assert all(pattern in first.pedagogy.rationale for pattern in spec.activity_patterns)
    assert spec.grouping.layout in first.pedagogy.rationale
    assert spec.grouping.individual_accountability in first.pedagogy.rationale
    validate_execution_spec(content, spec.model_dump(mode="json"), RECORD, "FALLBACK", ANNOTATION)


def test_v2_content_fails_plancontent_reparse():
    spec = compile_execution_spec(RECORD, "FALLBACK", ANNOTATION)
    content = bind_content(build_candidate(_request(spec), CONCEPT), RECORD, "FALLBACK")
    payload = content.model_dump(mode="json")
    assert payload["schema_version"] == "lesson-content-v2"
    with pytest.raises(ValidationError):
        PlanContent.model_validate(payload)
    parsed = parse_plan_content(payload)
    assert parsed.schema_version == "lesson-content-v2"
    assert parsed.recommendation_metadata.candidate_id == "B"
