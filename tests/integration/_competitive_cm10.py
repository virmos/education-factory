from __future__ import annotations

from collections.abc import Callable

from khtn.domain.errors import DomainError
from khtn.domain.evaluation_review import edit_feedback, learner_feedback, review_batch
from khtn.domain.scoring_contract import answer_sha256


def _submission(student, answer):
    return {"id": f"sub-{student}", "student_id": f"student-{student}", "answer_text": answer}


def _evaluation(submission, quote):
    return {"total_score": 1.0, "feedback_text": "Nhận xét cho bài làm",
            "criteria_scores": [{"criterion_id": "crit_1", "awarded_points": 1.0, "max_points": 1.0,
                                 "reasoning": "Trích đúng bài làm", "evidence_quote": quote,
                                 "evidence_anchor": {"answer_sha256": answer_sha256(submission["answer_text"])}}]}


def _rejected(callback, code):
    try:
        callback()
    except DomainError as error:
        assert error.status == 422, error.status
        assert error.code == code, error.code
        return error
    raise AssertionError(f"expected DomainError {code}")


def _decisions(entries):
    return [{"evaluation_id": key, "approved": approved, "reason": reason,
             "result": {"total_score": score}} for key, approved, reason, score in entries]


def _learner_binding():
    learner_a = _submission("a", "Khối lượng được bảo toàn trong bình kín")
    learner_b = _submission("b", "Phản ứng xảy ra khi có chất xúc tác")
    evaluation_a = _evaluation(learner_a, "Khối lượng được bảo toàn")
    evaluation_b = _evaluation(learner_b, "chất xúc tác")
    bound_a = learner_feedback(learner_a, evaluation_a)
    bound_b = learner_feedback(learner_b, evaluation_b)
    assert bound_a["student_id"] == "student-a"
    assert bound_b["student_id"] == "student-b"
    assert bound_a["criteria"][0]["evidence_quote"] in learner_a["answer_text"]
    assert bound_b["criteria"][0]["evidence_quote"] in learner_b["answer_text"]
    _rejected(lambda: learner_feedback(learner_a, evaluation_b), "FEEDBACK_BINDING")


def _batch_partial():
    requested = ["eval-1", "eval-2", "eval-3"]
    decisions = _decisions([("eval-1", True, None, 1.0), ("eval-2", False, "REVIEW_STATE", None),
                            ("eval-3", True, None, 2.0)])
    outcome = review_batch(requested, decisions)
    assert outcome["state"] == "PARTIAL"
    assert outcome["approved_ids"] == ["eval-1", "eval-3"]
    assert outcome["rejected"] == [{"id": "eval-2", "reason": "REVIEW_STATE"}]
    assert [item["id"] for item in outcome["items"]] == requested
    assert all(item["state"] in {"APPROVED", "REJECTED"} for item in outcome["items"])
    _rejected(lambda: review_batch(requested, decisions[:2]), "BATCH_REVIEW")
    _rejected(lambda: review_batch(requested, decisions + [{"evaluation_id": "eval-9", "approved": False}]),
              "BATCH_REVIEW")
    control = review_batch(requested, _decisions([(key, True, None, 1.0) for key in requested]))
    assert control["state"] == "READY"
    assert control["approved_ids"] == requested
    assert control["rejected"] == []


def _feedback_edit():
    row = {"feedback_text": "Nhận xét cũ"}
    assert edit_feedback(row, {}) == "Nhận xét cũ"
    assert edit_feedback(row, {"updated_feedback": "Nhận xét mới"}) == "Nhận xét mới"
    assert row["feedback_text"] == "Nhận xét cũ"
    _rejected(lambda: edit_feedback(row, {"updated_feedback": "x" * 5001}), "REVIEW_FEEDBACK")
    _rejected(lambda: edit_feedback(row, {"updated_feedback": 7}), "REVIEW_FEEDBACK")
    learner = _submission("a", "Khối lượng được bảo toàn")
    bound = learner_feedback(learner, _evaluation(learner, "Khối lượng được bảo toàn"))
    assert bound["submission_id"] == "sub-a"
    assert bound["criteria"][0]["evidence_quote"] in learner["answer_text"]


def _bulk_readback():
    requested = ["eval-1", "eval-2", "eval-3", "eval-4"]
    decisions = _decisions([("eval-1", True, None, 1.0), ("eval-2", False, "REVIEW_VALUE", None),
                            ("eval-3", False, "REVIEW_STATE", None), ("eval-4", True, None, 1.5)])
    outcome = review_batch(requested, decisions)
    readback = {item["id"]: item for item in outcome["items"]}
    assert sorted(readback) == sorted(requested)
    assert [item["state"] for item in outcome["items"]].count("REJECTED") == len(outcome["rejected"])
    assert outcome["approved_ids"] == ["eval-1", "eval-4"]
    assert outcome["state"] != "READY"
    _rejected(lambda: review_batch(requested, decisions[:-1]), "BATCH_REVIEW")
    control = review_batch(requested, _decisions([(key, True, None, 1.0) for key in requested]))
    assert control["state"] == "READY"
    assert control["approved_ids"] == requested
    assert sorted(item["id"] for item in control["items"]) == sorted(requested)


CASES: dict[str, Callable[[], None]] = {
    "learner_binding": _learner_binding,
    "batch_partial": _batch_partial,
    "feedback_edit": _feedback_edit,
    "bulk_readback": _bulk_readback,
}
