import pytest

from khtn.application.lesson_provider import build_candidate, partition
from khtn.domain.errors import DomainError
from khtn.domain.pedagogy_engine import rebalance, validate_content

CONCEPT = {"concept_id": "solution", "title": "Dung dịch", "prerequisites_complete": True,
           "claims": [{"id": "c1", "text": "Dung dịch gồm chất tan và dung môi.", "source_id": "s1",
                       "locator": "tr.10", "sha256": "a" * 64, "kind": "FACT"}]}


def request(duration=45, size=32, pattern="FIVE_E"):
    return {"concept_id": "solution", "curriculum_version": "v1", "class_id": "x", "title": "Dung dịch 8A",
            "duration_minutes": duration, "class_size": size, "pattern": pattern, "notes": ""}


@pytest.mark.parametrize("size", [1, 2, 5, 30, 32, 60])
def test_partition_conserves_seats(size):
    _, sizes = partition(size)
    assert sum(sizes) == size
    assert all(2 <= value <= 4 for value in sizes) if size > 2 else True


@pytest.mark.parametrize("size", [1, 2, 5, 30, 32, 60])
def test_valid_five_e_candidate(size):
    content = build_candidate(request(size=size), CONCEPT)
    assert validate_content(content, CONCEPT) is not None
    in_class = [a for a in content.activities if a.setting == "IN_CLASS"]
    assert sum(a.duration_minutes for a in in_class) == 45
    assert [a.duration_minutes for a in in_class] == [5, 12, 10, 10, 8]


def test_valid_ninety_minute_gagne_candidate():
    content = build_candidate(request(duration=90, size=30, pattern="GAGNE"), CONCEPT)
    validate_content(content, CONCEPT)
    periods = {1: 0, 2: 0}
    for activity in content.activities:
        if activity.setting == "IN_CLASS":
            periods[activity.period] += activity.duration_minutes
    assert periods == {1: 45, 2: 45}


def test_time_total_must_match():
    content = build_candidate(request(), CONCEPT)
    activities = [a.model_copy(update={"duration_minutes": a.duration_minutes + 1, "duration_locked": True})
                  if a.setting == "IN_CLASS" and a.order == 1 else a for a in content.activities]
    broken = content.model_copy(update={"activities": activities})
    with pytest.raises(DomainError) as error:
        validate_content(broken, CONCEPT)
    assert error.value.code == "LESSON_TIME_TOTAL"


def test_each_activity_requires_three_tiers():
    content = build_candidate(request(), CONCEPT)
    activities = []
    for activity in content.activities:
        if activity.order == 1:
            activity = activity.model_copy(update={"tiers": activity.tiers[:2]})
        activities.append(activity)
    with pytest.raises(DomainError) as error:
        validate_content(content.model_copy(update={"activities": activities}), CONCEPT)
    assert error.value.code == "LESSON_TIERS"


def test_group_partition_must_equal_class_size():
    content = build_candidate(request(size=32), CONCEPT)
    activities = []
    for activity in content.activities:
        if activity.setting == "IN_CLASS" and activity.order == 1:
            logistics = activity.logistics.model_copy(update={"group_sizes": [4, 4]})
            activity = activity.model_copy(update={"logistics": logistics})
        activities.append(activity)
    with pytest.raises(DomainError) as error:
        validate_content(content.model_copy(update={"activities": activities}), CONCEPT)
    assert error.value.code == "LESSON_GROUPS"


def test_outside_class_activity_has_no_period():
    content = build_candidate(request(), CONCEPT)
    activities = [a.model_copy(update={"period": 1}) if a.setting == "OUTSIDE_CLASS" else a
                  for a in content.activities]
    with pytest.raises(DomainError) as error:
        validate_content(content.model_copy(update={"activities": activities}), CONCEPT)
    assert error.value.code == "LESSON_PERIOD"


def test_five_e_stage_coverage_required():
    content = build_candidate(request(), CONCEPT)
    activities = [a.model_copy(update={"pedagogy": a.pedagogy.model_copy(update={"stages": ["EXPLORE"]})})
                  if a.order == 1 else a for a in content.activities]
    with pytest.raises(DomainError) as error:
        validate_content(content.model_copy(update={"activities": activities}), CONCEPT)
    assert error.value.code == "LESSON_FIVE_E"


def test_rebalance_locked_activity():
    content = build_candidate(request(), CONCEPT)
    activities = [a.model_copy(update={"duration_locked": True}) if a.order == 2 else a for a in content.activities]
    proposal = dict(rebalance(activities, 45))
    assert sum(proposal.values()) == 45 - 12
