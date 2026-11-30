from __future__ import annotations

from collections.abc import Callable

from khtn.application import vendor
from khtn.domain.errors import DomainError

TENANT = "synthetic-tenant-05"
ASSIGNMENT = "ext-assignment-1"
STUDENT = "ext-student-07"
QUESTION = "ext-question-1"
VALID_FROM = "2026-01-01T00:00:00+07:00"


def _reject(callback, code, status):
    try:
        callback()
    except DomainError as error:
        assert error.code == code, (error.code, code)
        assert error.status == status, (error.status, status)
        return
    raise AssertionError(f"expected DomainError {code}")


def _simulator():
    simulator = vendor.LmsSimulator()
    simulator.load_roster([{"external_id": STUDENT, "display_name": "Nguyen Van A"}])
    simulator.bind_mapping(entity_type="STUDENT", internal_id="local-student-07",
                           external_id=STUDENT, valid_from=VALID_FROM)
    simulator.bind_mapping(entity_type="QUESTION", internal_id="local-question-1",
                           external_id=QUESTION, valid_from=VALID_FROM)
    return simulator


def _publish(simulator, revision, score, digest, key, simulate_timeout=False):
    return simulator.publish_grade(tenant_id=TENANT, assignment_external_id=ASSIGNMENT,
                                   learner_external_id=STUDENT, revision=revision, score=score,
                                   payload_digest=digest, idempotency_key=key,
                                   simulate_timeout=simulate_timeout)


def _read(simulator, revision):
    return simulator.read_grade(tenant_id=TENANT, assignment_external_id=ASSIGNMENT,
                                learner_external_id=STUDENT, revision=revision)


def _roster_mapping():
    simulator = _simulator()
    mapping = simulator.mapping("STUDENT", "local-student-07")
    assert mapping["external_id"] == STUDENT
    assert mapping["valid_from"] == VALID_FROM
    assert simulator.resolve("STUDENT", "local-student-07") == STUDENT
    _reject(lambda: simulator.resolve("STUDENT", "local-student-99"), "VENDOR_MAPPING", 404)
    _reject(lambda: simulator.resolve_by_name("Nguyen Van A"), "VENDOR_MAPPING", 422)
    assert simulator.reverse("STUDENT", STUDENT) == "local-student-07"


def _grade_publish():
    simulator = _simulator()
    receipt = _publish(simulator, 1, 8.5, "digest-1", "publish-1")
    assert receipt["destination_kind"] == vendor.SIMULATOR
    assert receipt["claim_scope"] == vendor.LOCAL_SYNTHETIC
    assert receipt["authentic_qualified"] is False and receipt["serving_authorized"] is False
    assert receipt["revision"] == 1 and receipt["score"] == 8.5
    fetched = _read(simulator, 1)
    assert fetched["score"] == receipt["score"]
    assert fetched["destination_grade_id"] == receipt["destination_grade_id"]
    assert vendor.verify_receipt(fetched) == fetched


def _timeout_after_commit():
    simulator = _simulator()
    try:
        _publish(simulator, 1, 7.0, "digest-1", "publish-1", simulate_timeout=True)
        raise AssertionError("expected DestinationTimeout")
    except vendor.DestinationTimeout as error:
        assert error.args
    assert simulator.write_count() == 1
    reconciled = simulator.reconcile_grade(tenant_id=TENANT, assignment_external_id=ASSIGNMENT,
                                           learner_external_id=STUDENT, revision=1,
                                           payload_digest="digest-1")
    assert reconciled["reconciled"] is True and reconciled["score"] == 7.0
    assert simulator.write_count() == 1
    replay = _publish(simulator, 1, 7.0, "digest-1", "publish-1")
    assert replay["replayed"] is True
    assert replay["destination_grade_id"] == reconciled["destination_grade_id"]
    assert simulator.write_count() == 1
    assert _read(simulator, 1)["score"] == 7.0


def _revision_sync():
    simulator = _simulator()
    first = _publish(simulator, 1, 6.0, "digest-1", "publish-1")
    same = _publish(simulator, 1, 6.0, "digest-1", "publish-1")
    assert same["replayed"] is True
    assert same["destination_grade_id"] == first["destination_grade_id"]
    _reject(lambda: _publish(simulator, 1, 6.5, "digest-other", "publish-other"),
            "VENDOR_IDEMPOTENCY", 409)
    second = _publish(simulator, 2, 9.0, "digest-2", "publish-2")
    assert second["revision"] == 2 and second["score"] == 9.0 and second["replayed"] is False
    _reject(lambda: _publish(simulator, 1, 5.0, "digest-0", "publish-0"),
            "VENDOR_REVISION_STALE", 409)
    fetched = _read(simulator, 2)
    assert fetched["score"] == 9.0 and vendor.verify_receipt(fetched)["revision"] == 2


def _fixture_boundary():
    simulator = _simulator()
    receipt = _publish(simulator, 1, 8.0, "digest-1", "publish-1")
    assert vendor.verify_receipt(receipt)["destination_kind"] == vendor.SIMULATOR
    _reject(lambda: vendor.verify_receipt({**receipt, "destination_kind": vendor.VENDOR}),
            "VENDOR_RECEIPT_UNAVAILABLE", 403)
    _reject(lambda: vendor.verify_receipt({**receipt, "claim_scope": "HUMAN_FIELD"}),
            "SCOPE_VIOLATION", 403)
    _reject(lambda: vendor.verify_receipt({**receipt, "serving_authorized": True}),
            "VENDOR_RECEIPT_UNAVAILABLE", 403)
    assert _read(simulator, 1)["score"] == receipt["score"]


def _native_assignment_import():
    simulator = _simulator()
    native = {"external_id": ASSIGNMENT, "external_revision": 3, "local_revision": 1,
              "rubric": {"criteria": ["crit-source"]}}
    imported = simulator.import_assignment(native)
    assert imported["external_revision"] == 3 and imported["local_revision"] == 1
    assert imported["rubric"] == {"criteria": ["crit-source"]}
    assert imported["destination_kind"] == vendor.SIMULATOR
    assert simulator.import_assignment(native)["replayed"] is True
    _reject(lambda: simulator.import_assignment({**native, "external_revision": 4}),
            "VENDOR_REVISION_CONFLICT", 409)
    _reject(lambda: simulator.import_assignment({"external_id": ASSIGNMENT}),
            "VENDOR_NATIVE_ASSIGNMENT", 422)
    limited = vendor.LmsSimulator(capabilities={"grade_write"})
    _reject(lambda: limited.import_assignment(native), "VENDOR_CAPABILITY", 403)
    assert simulator.import_assignment(native)["external_revision"] == 3


def _native_submission_import():
    simulator = _simulator()
    native = {"format": "NATIVE", "learner_external_id": STUDENT, "assignment_external_id": ASSIGNMENT,
              "question_external_id": QUESTION, "source_text": "v = s / t"}
    imported = simulator.import_submission(native)
    assert imported["status"] == vendor.IMPORTED
    assert imported["learner_id"] == "local-student-07"
    assert imported["question_id"] == "local-question-1"
    assert imported["source_text"] == "v = s / t"
    assert imported["destination_kind"] == vendor.SIMULATOR
    _reject(lambda: simulator.import_submission({**native, "learner_external_id": "ext-student-99"}),
            "VENDOR_MAPPING", 404)
    _reject(lambda: simulator.import_submission({**native, "source_text": ""}),
            "VENDOR_NATIVE_SUBMISSION", 422)
    assert simulator.import_submission(native)["source_text"] == "v = s / t"


def _unsupported_external_tool():
    simulator = _simulator()
    external = {"format": "LTI_EXTERNAL_TOOL", "learner_external_id": STUDENT,
                "assignment_external_id": ASSIGNMENT, "question_external_id": QUESTION, "source_text": ""}
    result = simulator.import_submission(external)
    assert result["status"] == vendor.UNSUPPORTED_SUBMISSION
    assert result["reason"] == "EXTERNAL_TOOL_UNSUPPORTED"
    assert result["grade_writes"] == 0
    assert simulator.write_count() == 0
    assert result["destination_kind"] == vendor.SIMULATOR
    control = simulator.import_submission({"format": "NATIVE", "learner_external_id": STUDENT,
                                           "assignment_external_id": ASSIGNMENT,
                                           "question_external_id": QUESTION, "source_text": "v = s / t"})
    assert control["status"] == vendor.IMPORTED and simulator.write_count() == 0


CASES: dict[str, Callable[[], None]] = {
    "roster_mapping": _roster_mapping,
    "grade_publish": _grade_publish,
    "timeout_after_commit": _timeout_after_commit,
    "revision_sync": _revision_sync,
    "fixture_boundary": _fixture_boundary,
    "native_assignment_import": _native_assignment_import,
    "native_submission_import": _native_submission_import,
    "unsupported_external_tool": _unsupported_external_tool,
}
