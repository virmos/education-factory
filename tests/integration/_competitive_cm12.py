from __future__ import annotations

from collections.abc import Callable

from khtn.application import paper_assessments as paper
from khtn.domain.errors import DomainError

RAW = "a" * 64
OTHER = "b" * 64
TEMPLATE = "khtn-omr-a4-v2"
LEARNER = "synthetic-learner-07"


def _symbol(question_id, value, confidence=0.99):
    return {"question_id": question_id, "value": value, "confidence": confidence,
            "source_region_id": f"page1-{question_id}"}


def _pages(first, second=None, missing=None):
    pages = [{"index": 1, "symbols": list(first)}]
    if second is not None:
        pages.append({"index": 2, "symbols": list(second)})
    return [page for page in pages if page["index"] != missing]


def _reject(callback, code, status):
    try:
        callback()
    except DomainError as error:
        assert error.code == code, (error.code, code)
        assert error.status == status, (error.status, status)
        return
    raise AssertionError(f"expected DomainError {code}")


def _control(emulator):
    receipt = emulator.submit(raw_sha256=RAW, template_id=TEMPLATE,
                              pages=_pages([_symbol("q1", "A")], [_symbol("q2", "B")]),
                              learner_candidates=[LEARNER])
    assert receipt["status"] == paper.READY, receipt
    assert receipt["reason"] is None
    assert receipt["learner_id"] == LEARNER
    assert receipt["items"]["q1"]["value"] == "A"
    assert receipt["items"]["q2"]["value"] == "B"
    assert receipt["items"]["q2"]["source_region_id"] == "page1-q2"
    assert receipt["raw_sha256"] == RAW
    return receipt


def _omr_template():
    emulator = paper.PaperImportEmulator()
    wrong = emulator.submit(raw_sha256=RAW, template_id="unsupported-template",
                            pages=_pages([_symbol("q1", "A")], [_symbol("q2", "B")]),
                            learner_candidates=[LEARNER])
    assert wrong["status"] == paper.NEEDS_REVIEW, wrong
    assert wrong["reason"] == "TEMPLATE_UNSUPPORTED", wrong
    assert wrong["learner_id"] is None and wrong["items"] == {}
    _control(paper.PaperImportEmulator())


def _ocr_symbol():
    emulator = paper.PaperImportEmulator()
    wrong = emulator.submit(raw_sha256=RAW, template_id=TEMPLATE,
                            pages=_pages([_symbol("q1", "A", 0.4)], [_symbol("q2", "B")]),
                            learner_candidates=[LEARNER])
    assert wrong["status"] == paper.NEEDS_REVIEW, wrong
    assert wrong["reason"] == "SYMBOL_UNCERTAIN", wrong
    assert wrong["items"] == {}
    _control(paper.PaperImportEmulator())


def _missing_page():
    emulator = paper.PaperImportEmulator()
    wrong = emulator.submit(raw_sha256=RAW, template_id=TEMPLATE,
                            pages=_pages([_symbol("q1", "A")], [_symbol("q2", "B")], missing=2),
                            learner_candidates=[LEARNER])
    assert wrong["status"] == paper.NEEDS_REVIEW, wrong
    assert wrong["reason"] == "PAGE_MISSING", wrong
    _control(paper.PaperImportEmulator())


def _duplicate_scan():
    emulator = paper.PaperImportEmulator()
    first = _control(emulator)
    assert emulator.job_count() == 1
    duplicate = emulator.submit(raw_sha256=RAW, template_id=TEMPLATE,
                                pages=_pages([_symbol("q1", "A")], [_symbol("q2", "B")]),
                                learner_candidates=[LEARNER])
    assert duplicate["replayed"] is True, duplicate
    assert duplicate["job_id"] == first["job_id"]
    assert emulator.job_count() == 1
    distinct = emulator.submit(raw_sha256=OTHER, template_id=TEMPLATE,
                               pages=_pages([_symbol("q1", "A")], [_symbol("q2", "B")]),
                               learner_candidates=[LEARNER])
    assert distinct["replayed"] is False
    assert distinct["job_id"] != first["job_id"]
    assert emulator.job_count() == 2


def _identity_ambiguous():
    emulator = paper.PaperImportEmulator()
    wrong = emulator.submit(raw_sha256=RAW, template_id=TEMPLATE,
                            pages=_pages([_symbol("q1", "A")], [_symbol("q2", "B")]),
                            learner_candidates=[LEARNER, "synthetic-learner-08"])
    assert wrong["status"] == paper.NEEDS_REVIEW, wrong
    assert wrong["reason"] == "LEARNER_AMBIGUOUS", wrong
    assert wrong["learner_id"] is None
    _control(paper.PaperImportEmulator())


def _corrected_transcript():
    emulator = paper.PaperImportEmulator()
    review = emulator.submit(raw_sha256=RAW, template_id=TEMPLATE,
                             pages=_pages([_symbol("q1", "A", 0.3)], [_symbol("q2", "B")]),
                             learner_candidates=[LEARNER])
    assert review["status"] == paper.NEEDS_REVIEW and review["reason"] == "SYMBOL_UNCERTAIN"
    _reject(lambda: emulator.score(review["job_id"], idempotency_key="paper-example-2"),
            "PAPER_REVIEW_REQUIRED", 422)
    rerun = emulator.submit(raw_sha256=RAW, template_id=TEMPLATE, pages=[],
                            learner_candidates=[LEARNER])
    assert rerun["job_id"] == review["job_id"] and rerun["replayed"] is True
    corrected_items = {"q1": {"question_id": "q1", "value": "A", "source_region_id": "page1-r3"}}
    _reject(lambda: emulator.confirm(review["job_id"], expected_revision=5, learner_id=LEARNER,
                                     items=corrected_items), "PAPER_REVISION_CONFLICT", 409)
    confirmed = emulator.confirm(review["job_id"], expected_revision=1, learner_id=LEARNER,
                                 items=corrected_items)
    assert confirmed["revision"] == 2 and confirmed["status"] == paper.READY
    assert confirmed["raw_sha256"] == RAW and confirmed["original_raw_sha256"] == RAW
    assert confirmed["corrected"] is True
    assert confirmed["items"]["q1"]["source_region_id"] == "page1-r3"
    first = emulator.score(confirmed["job_id"], idempotency_key="paper-example-2")
    assert first["status"] == paper.SUBMITTED and first["raw_sha256"] == RAW
    replay = emulator.score(confirmed["job_id"], idempotency_key="paper-example-2")
    assert replay["submission_id"] == first["submission_id"] and replay["replayed"] is True
    assert len(emulator.submissions()) == 1
    _control(paper.PaperImportEmulator())


CASES: dict[str, Callable[[], None]] = {
    "omr_template": _omr_template,
    "ocr_symbol": _ocr_symbol,
    "missing_page": _missing_page,
    "duplicate_scan": _duplicate_scan,
    "identity_ambiguous": _identity_ambiguous,
    "corrected_transcript": _corrected_transcript,
}
