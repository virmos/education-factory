import pytest
from pydantic import ValidationError

from khtn.domain.lesson_contracts import PlanContent, Tier, content_hash
from khtn.application.lesson_provider import build_candidate as build

CONCEPT = {"concept_id": "solution", "title": "Dung dịch", "prerequisites_complete": True,
           "claims": [{"id": "c1", "text": "Dung dịch gồm chất tan và dung môi.", "source_id": "s1",
                       "locator": "tr.10", "sha256": "a" * 64, "kind": "FACT"}]}


def _request():
    return {"concept_id": "solution", "curriculum_version": "v1", "class_id": "x", "title": "Dung dịch 8A",
            "duration_minutes": 45, "class_size": 32, "pattern": "FIVE_E", "notes": ""}


def test_tier1_requires_hint():
    with pytest.raises(ValidationError):
        Tier(tier=1, demand="NHAN_BIET", prompt="câu hỏi", hints=[], expected_evidence="sản phẩm")
    valid = Tier(tier=1, demand="NHAN_BIET", prompt="câu hỏi", hints=["gợi ý"], expected_evidence="sản phẩm")
    assert valid.hints == ["gợi ý"]


def test_extra_fields_forbidden():
    content = build(_request(), CONCEPT).model_dump(mode="json")
    content["unexpected"] = True
    with pytest.raises(ValidationError):
        PlanContent.model_validate(content)


def test_duration_is_closed_enum():
    content = build(_request(), CONCEPT).model_dump(mode="json")
    content["duration_minutes"] = 46
    with pytest.raises(ValidationError):
        PlanContent.model_validate(content)


def test_content_hash_is_stable_and_normalized():
    content = build(_request(), CONCEPT)
    assert content_hash(content) == content_hash(content.model_dump(mode="json"))
    assert len(content_hash(content)) == 64
