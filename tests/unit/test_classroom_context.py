import copy
import json
from pathlib import Path

import pytest

from khtn.domain.classroom_context import context_sha256, validate_context
from khtn.domain.errors import DomainError

CONTEXT = json.loads(
    Path("specs/002-lesson-plan-generator/examples/pre-context.json").read_text()
)["context"]
CONTEXT_SHA256 = "fa1fbcf5f43254e5bf890528768768767eacc741df68e32af8678740753d22ca"


def test_design_vector_hash_is_canonical():
    normalized = validate_context(CONTEXT)
    assert context_sha256(normalized) == CONTEXT_SHA256
    assert normalized == CONTEXT


def test_hash_ignores_mapping_key_order():
    reordered = {key: CONTEXT[key] for key in sorted(CONTEXT, reverse=True)}
    assert context_sha256(validate_context(reordered)) == CONTEXT_SHA256


def test_missing_capability_is_rejected():
    partial = {key: value for key, value in CONTEXT.items() if key not in
               ("projector", "board", "internet", "offline_simulation", "printed_sources")}
    with pytest.raises(DomainError) as error:
        validate_context(partial)
    assert error.value.code == "CONTEXT_INVALID"


@pytest.mark.parametrize("field", ["projector", "board", "internet", "offline_simulation", "printed_sources"])
def test_capability_must_be_boolean(field):
    broken = copy.deepcopy(CONTEXT)
    broken[field] = "true"
    with pytest.raises(DomainError) as error:
        validate_context(broken)
    assert error.value.code == "CONTEXT_INVALID"


@pytest.mark.parametrize("field,value,code", [
    ("class_size", 0, "CONTEXT_INVALID"),
    ("class_size", 61, "CONTEXT_INVALID"),
    ("class_size", True, "CONTEXT_INVALID"),
    ("class_size", 32.0, "CONTEXT_INVALID"),
    ("duration_minutes", 60, "CONTEXT_INVALID"),
    ("room_layout", "PODS", "CONTEXT_INVALID"),
    ("equipment_tier", "PROJECTOR_ONLY", "CONTEXT_INVALID"),
    ("pace", "RELAXED", "CONTEXT_INVALID"),
    ("noise", "LOUD", "CONTEXT_INVALID"),
])
def test_invalid_scalar_fields_rejected(field, value, code):
    broken = copy.deepcopy(CONTEXT)
    broken[field] = value
    with pytest.raises(DomainError) as error:
        validate_context(broken)
    assert error.value.code == code


def test_seat_blocks_must_sum_to_class_size():
    broken = copy.deepcopy(CONTEXT)
    broken["seat_blocks"] = [16, 15]
    with pytest.raises(DomainError) as error:
        validate_context(broken)
    assert error.value.code == "CONTEXT_INVALID"


def test_seat_block_member_range():
    broken = copy.deepcopy(CONTEXT)
    broken["seat_blocks"] = [0, 32]
    with pytest.raises(DomainError) as error:
        validate_context(broken)
    assert error.value.code == "CONTEXT_INVALID"


def test_fixed_rows_cannot_allow_movement():
    broken = copy.deepcopy(CONTEXT)
    broken["room_layout"] = "FIXED_ROWS"
    broken["movement_allowed"] = True
    with pytest.raises(DomainError) as error:
        validate_context(broken)
    assert error.value.code == "CONTEXT_CONTRADICTION"


def test_fixed_rows_without_movement_is_valid():
    fixed = copy.deepcopy(CONTEXT)
    fixed["room_layout"] = "FIXED_ROWS"
    fixed["movement_allowed"] = False
    assert validate_context(fixed)["room_layout"] == "FIXED_ROWS"


def test_unknown_field_rejected():
    broken = copy.deepcopy(CONTEXT)
    broken["secret_capability"] = True
    with pytest.raises(DomainError) as error:
        validate_context(broken)
    assert error.value.code == "CONTEXT_INVALID"


def test_duplicate_inventory_resource_rejected():
    broken = copy.deepcopy(CONTEXT)
    broken["inventory"] = broken["inventory"] + [copy.deepcopy(broken["inventory"][0])]
    with pytest.raises(DomainError) as error:
        validate_context(broken)
    assert error.value.code == "CONTEXT_INVALID"


def test_inventory_requires_complete_item():
    broken = copy.deepcopy(CONTEXT)
    broken["inventory"][0].pop("unit")
    with pytest.raises(DomainError) as error:
        validate_context(broken)
    assert error.value.code == "CONTEXT_INVALID"
