from khtn.evaluation.studies import analyze_instructional, analyze_teacher_time
import pytest


def timing_control():
    return {
        "data_kind": "AUTHORIZED_REAL_STUDY", "protocol_version": "synthetic-negative-control",
        "reduction_threshold": 0.3, "quality_floor": 0.8,
        "rows": [dict(teacher_id=t, task_id="complete", condition=c, active_ms=ms, quality_score=.9)
                 for t in ["t1", "t2"] for c, ms in [("MANUAL", 1000), ("APP", 500)]],
    }


@pytest.mark.parametrize("status", ["FAILED", "ABANDONED"])
def test_incomplete_work_prevents_savings_claim_even_with_successful_pairs(status):
    payload = timing_control()
    assert analyze_teacher_time(payload)["criterion_met"] is True
    payload["rows"] += [dict(teacher_id="t1", task_id=f"failed-{i}", condition="APP",
                            status=status, active_ms=100000, quality_score=0) for i in range(100)]
    result = analyze_teacher_time(payload)
    assert result["criterion_met"] is False
    assert result["analysis_status"] == "INCOMPLETE_WORKFLOW_ACCOUNTING"
    assert result["excluded_active_ms"]["APP"] == 10000000


def test_unmatched_work_prevents_savings_claim():
    payload = timing_control()
    payload["rows"].append(dict(teacher_id="t1", task_id="unmatched", condition="APP",
                                active_ms=100000, quality_score=.9))
    assert analyze_teacher_time(payload)["criterion_met"] is False


def test_duplicate_failed_observation_is_rejected():
    payload = timing_control()
    row = dict(teacher_id="t1", task_id="failure", condition="APP", status="FAILED")
    payload["rows"] += [row, row]
    with pytest.raises(ValueError, match="duplicate"):
        analyze_teacher_time(payload)


def test_instructional_analysis_retains_attrition_and_never_accepts_fixture():
    result = analyze_instructional({
        "data_kind": "TEST_FIXTURE", "protocol_version": "test-v1",
        "primary_outcome": "delayed_transfer", "meaningful_effect": 0.2,
        "rows": [
            {"participant_id": "i1", "cluster_id": "c1", "arm": "INTERVENTION", "complete": True, "primary_outcome": 0.8},
            {"participant_id": "c1", "cluster_id": "c2", "arm": "CONTROL", "complete": True, "primary_outcome": 0.5},
            {"participant_id": "i2", "cluster_id": "c1", "arm": "INTERVENTION", "complete": False},
        ],
    })
    assert result["denominator"] == 2 and result["attrition"] == {"INTERVENTION": 1}
    assert result["estimate"] == 0.30000000000000004
    assert result["eligible_for_acceptance"] is False and result["criterion_met"] is False


def test_teacher_time_pairs_by_teacher_and_task_and_keeps_failed_rows():
    result = analyze_teacher_time({
        "data_kind": "TEST_FIXTURE", "protocol_version": "test-v1",
        "reduction_threshold": 0.3, "quality_floor": 0.8,
        "rows": [
            {"teacher_id": "t1", "task_id": "a", "condition": "MANUAL", "active_ms": 1000, "quality_score": 0.9},
            {"teacher_id": "t1", "task_id": "a", "condition": "APP", "active_ms": 500, "quality_score": 0.9},
            {"teacher_id": "t1", "task_id": "b", "condition": "MANUAL", "active_ms": 900, "quality_score": 0.8},
            {"teacher_id": "t1", "task_id": "b", "condition": "APP", "active_ms": 800, "quality_score": 0.8},
            {"teacher_id": "t2", "task_id": "a", "condition": "MANUAL", "active_ms": 1000, "quality_score": 0.8},
            {"teacher_id": "t2", "task_id": "a", "condition": "APP", "active_ms": 700, "quality_score": 0.8},
            {"teacher_id": "t2", "task_id": "orphan", "condition": "APP", "active_ms": 600, "quality_score": 0.8},
            {"teacher_id": "t2", "task_id": "failed", "condition": "MANUAL", "active_ms": 1000, "quality_score": 0.8, "status": "ABANDONED"},
        ],
    })
    assert result["paired_tasks"] == 3 and result["teacher_denominator"] == 2
    assert result["excluded"]["unmatched_pair"] == 1 and result["excluded"]["ABANDONED"] == 1
    assert result["eligible_for_acceptance"] is False and result["criterion_met"] is False
