from __future__ import annotations

import copy
from collections.abc import Callable

from khtn.api.questions import ITEM_TYPES, bank_reference, build_blueprint
from khtn.domain.errors import DomainError


def _reject(callback, code, status):
    try:
        callback()
    except DomainError as error:
        assert error.code == code, (error.code, code)
        assert error.status == status, (error.status, status)
        return error
    raise AssertionError(f"expected DomainError {code}")


def _item(item_id, item_type, *, concept="KHTN8.CHEM.MASS_CONSERVATION", revision=1,
          status="ACTIVE", fingerprint=None):
    return {"id": item_id, "revision": revision, "concept_id": concept, "item_type": item_type,
            "status": status, "prompt": f"Câu hỏi {item_id}", "content_sha256": fingerprint or f"hash:{item_id}"}


def _bank():
    bank = []
    for index in range(6):
        bank.append(_item(f"mcq-{index}", "MCQ"))
    for index in range(5):
        bank.append(_item(f"tf-{index}", "TRUE_FALSE", revision=2))
    for index in range(12):
        bank.append(_item(f"short-{index}", "SHORT_ANSWER"))
    return bank


def _matrix():
    return [{"item_type": "MCQ", "concept_id": "KHTN8.CHEM.MASS_CONSERVATION", "count": 5},
            {"item_type": "TRUE_FALSE", "concept_id": "KHTN8.CHEM.MASS_CONSERVATION", "count": 5},
            {"item_type": "SHORT_ANSWER", "concept_id": "KHTN8.CHEM.MASS_CONSERVATION", "count": 10}]


def _cell_counts(blueprint):
    counts = {}
    for item in blueprint["items"]:
        counts[item["cell_index"]] = counts.get(item["cell_index"], 0) + 1
    return [counts.get(index, 0) for index in range(len(blueprint["cells"]))]


def _matrix_counts():
    blueprint = build_blueprint(_bank(), _matrix())
    assert blueprint["status"] == "READY"
    assert blueprint["missing"] == []
    assert blueprint["total"] == 20
    assert _cell_counts(blueprint) == [5, 5, 10]
    assert [cell["count"] for cell in blueprint["cells"]] == [5, 5, 10]
    zero = _matrix()
    zero[0]["count"] = 0
    _reject(lambda: build_blueprint(_bank(), zero), "BLUEPRINT_COUNT", 422)
    unknown = _matrix()
    unknown[0]["item_type"] = "ESSAY"
    _reject(lambda: build_blueprint(_bank(), unknown), "BLUEPRINT_TYPE", 422)
    assert build_blueprint(_bank(), _matrix())["status"] == "READY"


def _mixed_types():
    blueprint = build_blueprint(_bank(), _matrix())
    by_cell = {cell["cell_index"]: cell["item_type"] for cell in blueprint["cells"]}
    for item in blueprint["items"]:
        assert item["item_type"] == by_cell[item["cell_index"]]
    assert {item["item_type"] for item in blueprint["items"]} == set(ITEM_TYPES)
    missing_type = _matrix() + [{"item_type": "MCQ", "concept_id": "KHTN8.CHEM.MOLE_CONCEPT", "count": 2}]
    result = build_blueprint(_bank(), missing_type)
    assert result["status"] == "INCOMPLETE"
    assert [item for item in result["items"] if item["cell_index"] == 3] == []
    assert [entry["missing"] for entry in result["missing"]] == [2]


def _deduplication():
    bank = _bank()
    duplicate_id = bank[0]["id"]
    bank.insert(1, _item(duplicate_id, "MCQ"))
    bank.insert(2, _item("mcq-twin", "MCQ", fingerprint=bank[0]["content_sha256"]))
    blueprint = build_blueprint(bank, _matrix())
    assert blueprint["status"] == "READY"
    mcq = [item["question_id"] for item in blueprint["items"] if item["cell_index"] == 0]
    assert len(mcq) == len(set(mcq)) == 5
    fingerprints = [item["content_sha256"] for item in blueprint["items"]]
    assert len(fingerprints) == len(set(fingerprints)) == 20
    repeat = build_blueprint(bank, _matrix())
    assert repeat == blueprint


def _insufficient_bank():
    bank = [item for item in _bank() if item["item_type"] != "SHORT_ANSWER"]
    bank.append(_item("short-only", "SHORT_ANSWER"))
    blueprint = build_blueprint(bank, _matrix())
    assert blueprint["status"] == "INCOMPLETE"
    assert blueprint["missing"] == [{"cell_index": 2, "item_type": "SHORT_ANSWER",
                                     "concept_id": "KHTN8.CHEM.MASS_CONSERVATION", "missing": 9}]
    assert _cell_counts(blueprint) == [5, 5, 1]
    assert all(item["item_type"] != "MCQ" or item["cell_index"] == 0 for item in blueprint["items"])
    control = build_blueprint(_bank(), _matrix())
    assert control["status"] == "READY" and control["missing"] == [] and control["total"] == 20


def _bank_copy():
    bank = _bank()
    snapshot = copy.deepcopy(bank)
    blueprint = build_blueprint(bank, _matrix())
    assert bank == snapshot
    source = {item["id"]: item for item in bank}
    for item in blueprint["items"]:
        assert set(item) == {"question_id", "revision", "concept_id", "item_type", "content_sha256",
                             "cell_index"}
        original = source[item["question_id"]]
        assert item["revision"] == original["revision"]
        assert item["content_sha256"] == original["content_sha256"]
        assert item["concept_id"] == original["concept_id"]
    blueprint["items"][0]["revision"] = 999
    assert source[blueprint["items"][0]["question_id"]]["revision"] in {1, 2}
    reference = bank_reference(source["mcq-0"])
    assert reference["question_id"] == "mcq-0" and reference["revision"] == 1
    assert "prompt" not in reference and "status" not in reference


CASES: dict[str, Callable[[], None]] = {
    "matrix_counts": _matrix_counts,
    "mixed_types": _mixed_types,
    "deduplication": _deduplication,
    "insufficient_bank": _insufficient_bank,
    "bank_copy": _bank_copy,
}
