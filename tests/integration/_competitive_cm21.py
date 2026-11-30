from __future__ import annotations

import contextlib
import hashlib
from collections.abc import Callable

import psycopg
from psycopg.rows import dict_row

from khtn.domain.errors import DomainError
from khtn.library.retention import (
    audit_projection,
    authorize_use,
    export_ledger,
    ledger_bytes,
    minimize_prompt,
    replay_ledger,
    validate_rights,
)
from tests.integration import conftest
from tests.integration.conftest import login
from tests.integration.test_teacher_library import change_body, process, upload


@contextlib.contextmanager
def _pg():
    generator = conftest.pg_app.__wrapped__()
    value = next(generator)
    try:
        yield value
    finally:
        with contextlib.suppress(StopIteration):
            next(generator)


def _reject(call, code):
    try:
        call()
    except DomainError as error:
        assert error.code == code, (error.code, code)
        return
    raise AssertionError(f"expected rejection {code}")


def _rights(basis="ORIGINAL_WORK", **overrides):
    record = {
        "source_id": "src-1",
        "source_revision": 2,
        "license_basis": basis,
        "evidence_sha256": "a" * 64,
        "purposes": {"class-instruction": ["internal-school"],
                     "curriculum-planning": ["internal-school"]},
        "valid_until": "2030-01-01T00:00:00+00:00",
    }
    record.update(overrides)
    return record


def _mutate(client, path, body):
    return client.patch(path, json=body, headers={"Idempotency-Key": f"cm21-{body.get('state', 'x')}-patch"})


def _prepare(client, app, text):
    response = upload(client, text)
    assert response.status_code == 202, response.text
    assert process(app)["state"] == "READY"
    return response.json()


def _purpose():
    control = authorize_use(_rights(), "class-instruction", "internal-school")
    assert control["authorized"] is True and control["source_revision"] == 2
    _reject(lambda: authorize_use(_rights("PUBLIC_URL"), "class-instruction", "internal-school"),
            "RIGHTS_LICENSE_REQUIRED")
    _reject(lambda: authorize_use(_rights("AI_APPROVAL"), "class-instruction", "internal-school"),
            "RIGHTS_LICENSE_REQUIRED")
    _reject(lambda: authorize_use(_rights(), "external-export", "internal-school"),
            "PURPOSE_NOT_AUTHORIZED")
    _reject(lambda: authorize_use(_rights(), "class-instruction", "outside-vendor"),
            "PURPOSE_NOT_AUTHORIZED")


def _license_evidence():
    assert validate_rights(_rights())["source_id"] == "src-1"
    _reject(lambda: authorize_use(_rights(evidence_sha256=""), "class-instruction", "internal-school"),
            "RIGHTS_EVIDENCE_REQUIRED")
    _reject(lambda: authorize_use(_rights(evidence_sha256="not-a-hash"), "class-instruction", "internal-school"),
            "RIGHTS_EVIDENCE_REQUIRED")
    _reject(lambda: authorize_use(_rights(source_revision=0), "class-instruction", "internal-school"),
            "RIGHTS_EVIDENCE_REQUIRED")
    _reject(lambda: authorize_use(_rights(license_basis="UNKNOWN_BASIS"), "class-instruction", "internal-school"),
            "RIGHTS_LICENSE_REQUIRED")


def _expiry():
    _reject(lambda: authorize_use(_rights(valid_until="2020-01-01T00:00:00+00:00"),
                                  "class-instruction", "internal-school"),
            "RIGHTS_EXPIRED")
    _reject(lambda: authorize_use(_rights(valid_until=None), "class-instruction", "internal-school"),
            "RIGHTS_EVIDENCE_REQUIRED")
    control = authorize_use(_rights(), "curriculum-planning", "internal-school")
    assert control["purpose"] == "curriculum-planning"


def _deletion():
    with _pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        source = _prepare(client, app, "Nguồn sẽ xóa khỏi thư viện.")
        control = _prepare(client, app, "Nguồn đối chứng giữ nguyên nội dung.")
        source_path = "/api/v1/library/documents/" + source["id"]
        control_path = "/api/v1/library/documents/" + control["id"]
        with psycopg.connect(dsn, row_factory=dict_row) as c:
            before = {
                "passages": c.execute("SELECT count(*) AS n FROM library_passages WHERE version_id=%s",
                                      (control["version_id"],)).fetchone()["n"],
                "objects": c.execute("SELECT count(*) AS n FROM library_objects WHERE key IN "
                                     "(SELECT object_key FROM library_versions WHERE id=%s)",
                                     (control["version_id"],)).fetchone()["n"],
            }

        login(client, "teacher-khtn")
        detail = client.get(source_path).json()
        login(client, "teacher-math")
        assert client.get(source_path).status_code == 404
        assert _mutate(client, source_path, change_body(detail, state="DELETED")).status_code == 404

        login(client, "teacher-khtn")
        assert _mutate(client, source_path, change_body(detail, state="DELETED")).status_code == 200
        assert client.get(source_path).status_code == 404

        with psycopg.connect(dsn, row_factory=dict_row) as c:
            assert c.execute("SELECT count(*) AS n FROM library_passages WHERE version_id=%s",
                             (source["version_id"],)).fetchone()["n"] == 0
            assert c.execute("SELECT count(*) AS n FROM library_objects WHERE key IN "
                             "(SELECT object_key FROM library_versions WHERE id=%s)",
                             (source["version_id"],)).fetchone()["n"] == 0
            assert c.execute("SELECT state FROM library_versions WHERE id=%s",
                             (source["version_id"],)).fetchone()["state"] == "DELETED"
            audit = c.execute("SELECT tenant_id,document_id,deleted_at FROM library_deletions "
                              "WHERE document_id=%s", (source["id"],)).fetchall()
            assert len(audit) == 1
            assert audit_projection([dict(row) for row in audit])[0].keys() == \
                {"tenant_id", "document_id", "deleted_at"}

            assert c.execute("SELECT count(*) AS n FROM library_passages WHERE version_id=%s",
                             (control["version_id"],)).fetchone()["n"] == before["passages"]
            assert c.execute("SELECT count(*) AS n FROM library_objects WHERE key IN "
                             "(SELECT object_key FROM library_versions WHERE id=%s)",
                             (control["version_id"],)).fetchone()["n"] == before["objects"]
            assert c.execute("SELECT state FROM library_documents WHERE id=%s",
                             (control["id"],)).fetchone()["state"] == "ACTIVE"
        assert client.get(control_path).status_code == 200


def _restore_deletion():
    with _pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        source = _prepare(client, app, "Nguồn xóa và phục hồi có kiểm soát.")
        control = _prepare(client, app, "Nguồn đối chứng không được đổi byte gốc.")
        source_path = "/api/v1/library/documents/" + source["id"]
        detail = client.get(source_path).json()
        assert _mutate(client, source_path, change_body(detail, state="DELETED")).status_code == 200
        with psycopg.connect(dsn, row_factory=dict_row) as c:
            control_version = c.execute("SELECT sha256,state FROM library_versions WHERE id=%s",
                                        (control["version_id"],)).fetchone()
            ledger = export_ledger(c)
            assert len(ledger["events"]) == 1
            raw = ledger_bytes(ledger)
            receipt = replay_ledger(c, raw, hashlib.sha256(raw).hexdigest(), ledger["head_event_id"])
            assert receipt["replayed_documents"] == 1
            assert c.execute("SELECT state FROM library_documents WHERE id=%s",
                             (source["id"],)).fetchone()["state"] == "DELETED"
            assert c.execute("SELECT sha256,state FROM library_versions WHERE id=%s",
                             (control["version_id"],)).fetchone() == control_version
            assert len(export_ledger(c)["events"]) == 1
        with psycopg.connect(dsn, row_factory=dict_row) as c:
            _reject(lambda: replay_ledger(c, raw, "0" * 64, ledger["head_event_id"]),
                    "LEDGER_HASH_MISMATCH")


def _prompt_data_minimization():
    control = minimize_prompt({"operation": "GENERATE", "excerpt": "Khối lượng bảo toàn.",
                               "topic": "Density", "level": "8"})
    assert set(control) == {"operation", "excerpt", "topic", "level"}
    _reject(lambda: minimize_prompt({"operation": "GENERATE", "student_name": "An"}),
            "PROMPT_DATA_NOT_MINIMIZED")
    _reject(lambda: minimize_prompt({"operation": "GENERATE", "answer_text": "bài làm của trẻ"}),
            "PROMPT_DATA_NOT_MINIMIZED")
    _reject(lambda: minimize_prompt({"operation": "GENERATE", "unbounded_field": "x"}),
            "PROMPT_FIELD_UNKNOWN")


CASES: dict[str, Callable[[], None]] = {
    "purpose": _purpose,
    "license_evidence": _license_evidence,
    "deletion": _deletion,
    "expiry": _expiry,
    "restore_deletion": _restore_deletion,
    "prompt_data_minimization": _prompt_data_minimization,
}
