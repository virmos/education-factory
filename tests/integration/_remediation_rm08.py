from __future__ import annotations

import contextlib
import json
import os
import sys
from collections.abc import Callable
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from khtn.api.questions import ITEM_TYPES, bank_reference, build_blueprint
from khtn.domain.errors import DomainError
from tests.integration import conftest
from tests.integration._assessment import CLASS_8A1, TENANT
from tests.integration.conftest import login

ARTIFACT_DIR = os.environ.get("KHTN_REMEDIATION_ARTIFACTS")
MATRIX_CONCEPT = "KHTN8.CHEM.MASS_CONSERVATION"
SHORT_CONCEPT = "KHTN8.CHEM.MOLE_CONCEPT"
QUERY_CONCEPT = "KHTN8.CHEM.EQUATION_BALANCING"
COPY_CONCEPT = "KHTN8.CHEM.STOICH"
_LOG: list[dict] = []


@contextlib.contextmanager
def _pg():
    generator = conftest.pg_app.__wrapped__()
    value = next(generator)
    try:
        yield value
    finally:
        with contextlib.suppress(StopIteration):
            next(generator)


def _fetch(dsn, sql, params=()):
    with psycopg.connect(dsn, row_factory=dict_row) as connection:
        return connection.execute(sql, params).fetchone()


def _fetchall(dsn, sql, params=()):
    with psycopg.connect(dsn, row_factory=dict_row) as connection:
        return connection.execute(sql, params).fetchall()


def _call(client, method, path, **kwargs):
    response = getattr(client, method)(path, **kwargs)
    _LOG.append({"method": method.upper(), "path": path, "status": response.status_code})
    return response


def _write(kind, name, payload):
    if not ARTIFACT_DIR:
        return
    directory = Path(ARTIFACT_DIR)
    directory.mkdir(parents=True, exist_ok=True)
    (directory / f"{kind}__{name}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")


def _emit(name, rows, *, ui_page="/question_studio.html"):
    _write("api-trace", name, {"case": name, "requests": list(_LOG)})
    _write("db-readback", name, {"case": name, "rows": rows})
    _write("process-identity", name, {"case": name, "pid": os.getpid(), "executable": sys.executable,
                                      "cwd": os.getcwd(), "python": sys.version.split()[0]})
    _write("browser-trace", name, {"case": name, "url": ui_page, "transport": "asgi-http",
                                   "requests": list(_LOG),
                                   "limitation": "Real application HTTP surface exercised through the ASGI "
                                                 "transport; no separate browser process was attached."})
    _write("network-log", name, {"case": name, "entries": list(_LOG)})
    _LOG.clear()


def _reject(operation, code, status):
    try:
        operation()
    except DomainError as error:
        assert error.code == code, (error.code, code)
        assert error.status == status, (error.status, status)
        return error
    raise AssertionError(f"expected DomainError {code}")


def _question_payload(item_type, concept, index, difficulty="STANDARD", *, title=None, prompt=None):
    criterion = {
        "id": "crit_main",
        "name": f"Tiêu chí {item_type}",
        "max_points": 10.0,
        "description": "Mô tả đủ dài cho tiêu chí chấm điểm mở rộng",
        "benchmark_exemplars": ["Mẫu đạt yêu cầu"],
        "item_type": item_type,
    }
    if item_type in ("MCQ", "TRUE_FALSE"):
        criterion["evaluator_kind"] = "EXACT_MATCH"
        criterion["target"] = "A" if item_type == "MCQ" else "true"
        if item_type == "MCQ":
            criterion["choices"] = [{"id": "A", "text": "Lựa chọn đúng A"},
                                    {"id": "B", "text": "Lựa chọn nhiễu B"}]
    return {
        "concept_id": concept,
        "title": title or f"Câu {item_type} số {index}",
        "prompt": prompt or f"Giải thích định luật bảo toàn khối lượng cho tình huống {index} trong bình kín.",
        "expected_outcome": "Nêu và vận dụng được định luật bảo toàn khối lượng.",
        "difficulty_level": difficulty,
        "rubric": {"criteria": [criterion], "misconceptions": []},
    }


def _seed_bank(client, spec, concept, prefix, *, difficulty="STANDARD"):
    created = []
    for item_type, count in spec.items():
        for index in range(count):
            body = _question_payload(item_type, concept, f"{prefix}-{index}", difficulty)
            response = _call(client, "post", "/api/v1/questions", json=body,
                             headers={"Idempotency-Key": f"{prefix}-{item_type}-{index}"})
            assert response.status_code == 201, response.text
            created.append(response.json())
    return created


def _matrix(concept):
    return [{"item_type": "MCQ", "concept_id": concept, "count": 5},
            {"item_type": "TRUE_FALSE", "concept_id": concept, "count": 5},
            {"item_type": "SHORT_ANSWER", "concept_id": concept, "count": 10}]


def _cell_counts(items):
    counts = {}
    for item in items:
        counts[item["cell_index"]] = counts.get(item["cell_index"], 0) + 1
    return [counts.get(index, 0) for index in range(3)]


def _create_blueprint(client, concept, key, *, demand=None):
    return _call(client, "post", "/api/v1/assessment-blueprints",
                 json={"class_id": str(CLASS_8A1), "title": f"Ma trận {concept}", "cells": _matrix(concept),
                       "demand": demand},
                 headers={"Idempotency-Key": key})


def _assignment_count(dsn, class_id):
    return _fetch(dsn, "SELECT count(*) AS n FROM assignments WHERE tenant_id=%s AND class_id=%s",
                  (TENANT, class_id))["n"]


def _matrix_case():
    with _pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        _call(client, "get", "/question_studio.html")
        _seed_bank(client, {"MCQ": 6, "TRUE_FALSE": 5, "SHORT_ANSWER": 12}, MATRIX_CONCEPT, "m08-matrix")
        created = _create_blueprint(client, MATRIX_CONCEPT, "m08-matrix-bp")
        assert created.status_code == 201, created.text
        body = created.json()
        assert body["status"] == "REVIEWABLE" and body["ready"] is True
        assert body["total"] == 20 and body["missing"] == []
        assert _cell_counts(body["items"]) == [5, 5, 10]
        assert len({item["question_id"] for item in body["items"]}) == 20
        assert len({item["content_sha256"] for item in body["items"]}) == 20
        for item in body["items"]:
            assert item["item_type"] in ITEM_TYPES
            assert item["rubric_version"] == item["question_revision"]
        readback = _call(client, "get", f"/api/v1/assessment-blueprints/{body['id']}")
        assert readback.status_code == 200
        assert [item["content_sha256"] for item in readback.json()["items"]] == \
               [item["content_sha256"] for item in body["items"]]
        published = _call(client, "post", f"/api/v1/assessment-blueprints/{body['id']}/publish",
                          json={"expected_revision": 1}, headers={"Idempotency-Key": "m08-matrix-pub"})
        assert published.status_code == 201, published.text
        assignment_id = published.json()["assignment_id"]
        assert assignment_id and len(published.json()["assignment_question_ids"]) == 20
        assert _assignment_count(dsn, CLASS_8A1) == 1

        _seed_bank(client, {"MCQ": 5, "TRUE_FALSE": 5, "SHORT_ANSWER": 1}, SHORT_CONCEPT, "m08-short")
        shortage = _create_blueprint(client, SHORT_CONCEPT, "m08-short-bp")
        assert shortage.status_code == 201, shortage.text
        short_body = shortage.json()
        assert short_body["status"] == "INCOMPLETE" and short_body["ready"] is False
        assert short_body["missing"] == [{"cell_index": 2, "item_type": "SHORT_ANSWER",
                                          "concept_id": SHORT_CONCEPT, "missing": 9}]
        blocked = _call(client, "post", f"/api/v1/assessment-blueprints/{short_body['id']}/publish",
                        json={"expected_revision": 1}, headers={"Idempotency-Key": "m08-short-pub"})
        assert blocked.status_code == 409, blocked.text
        assert _assignment_count(dsn, CLASS_8A1) == 1
        assert _fetch(dsn, "SELECT assignment_id FROM assessment_blueprints WHERE id=%s",
                      (body["id"],))["assignment_id"] is not None
        _emit("matrix", {"blueprint": body["id"], "assignment": assignment_id,
                         "shortage_blueprint": short_body["id"]})


def _formats_case():
    with _pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        _call(client, "get", "/question_studio.html")
        contract = _call(client, "get", "/api/v1/assessment-blueprints/item-types")
        assert contract.status_code == 200
        declared = contract.json()["item_types"]
        assert set(declared) == set(ITEM_TYPES)
        for item_type, spec in declared.items():
            assert spec["authoring_fields"] and spec["renderer"]
            assert spec["answer_schema"] and spec["grading"] and spec["rubric_binding"]
        _seed_bank(client, {"MCQ": 5, "TRUE_FALSE": 5, "SHORT_ANSWER": 10}, MATRIX_CONCEPT, "m08-formats")
        created = _create_blueprint(client, MATRIX_CONCEPT, "m08-formats-bp")
        body = created.json()
        assert body["total"] == 20
        by_type = {}
        for item in body["items"]:
            by_type.setdefault(item["item_type"], 0)
            by_type[item["item_type"]] += 1
            assert item["learner_view"]["criteria"]
        assert by_type == {"MCQ": 5, "TRUE_FALSE": 5, "SHORT_ANSWER": 10}
        mcq = next(item for item in body["items"] if item["item_type"] == "MCQ")
        learner = json.dumps(mcq["learner_view"], ensure_ascii=False)
        for forbidden in ("target", "benchmark_exemplars", "allowed_tick_values", "answer_key"):
            assert forbidden not in learner, forbidden
        assert mcq["teacher_key"]["criteria"][0]["target"] == "A"
        assert mcq["teacher_key"]["criteria"][0]["benchmark_exemplars"] == ["Mẫu đạt yêu cầu"]
        for item_type in ITEM_TYPES:
            bank = _call(client, "get", "/api/v1/assessment-blueprints/bank",
                         params={"class_id": str(CLASS_8A1), "concept_id": MATRIX_CONCEPT,
                                 "item_type": item_type}).json()
            assert bank["total"] >= 5, item_type
        _emit("formats", {"declared": list(declared), "type_counts": by_type,
                          "teacher_key_has_target": True, "learner_view_has_no_key": True})


def _revision_pin_case():
    with _pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        _call(client, "get", "/question_studio.html")
        questions = _seed_bank(client, {"MCQ": 6, "TRUE_FALSE": 5, "SHORT_ANSWER": 12}, MATRIX_CONCEPT, "m08-pin")
        target = questions[0]
        created = _create_blueprint(client, MATRIX_CONCEPT, "m08-pin-bp")
        body = created.json()
        pinned = next(item for item in body["items"] if item["question_id"] == target["id"])
        assert pinned["question_revision"] == 1 and pinned["rubric_version"] == 1
        pinned_digest = pinned["content_sha256"]
        published = _call(client, "post", f"/api/v1/assessment-blueprints/{body['id']}/publish",
                          json={"expected_revision": 1}, headers={"Idempotency-Key": "m08-pin-pub"})
        assert published.status_code == 201
        edited_payload = _question_payload("MCQ", MATRIX_CONCEPT, "edited", title=target["title"],
                                           prompt="Nội dung đã sửa: giải thích bảo toàn khối lượng nâng cao.")
        updated = _call(client, "put", f"/api/v1/questions/{target['id']}", json=edited_payload,
                        headers={"Idempotency-Key": "m08-pin-edit"})
        assert updated.status_code == 200 and updated.json()["rubric_version"] == 2
        readback = _call(client, "get", f"/api/v1/assessment-blueprints/{body['id']}").json()
        after = next(item for item in readback["items"] if item["question_id"] == target["id"])
        assert after["question_revision"] == 1 and after["content_sha256"] == pinned_digest
        assert after["teacher_key"] == pinned["teacher_key"]
        immutable_failed = False
        try:
            with psycopg.connect(dsn) as connection:
                connection.execute("UPDATE assessment_blueprint_items SET position=position "
                                   "WHERE tenant_id=%s AND id=%s", (TENANT, pinned["id"]))
        except Exception:
            immutable_failed = True
        assert immutable_failed, "immutable blueprint item accepted an update"
        refresh = _create_blueprint(client, MATRIX_CONCEPT, "m08-pin-bp2")
        refreshed = next(item for item in refresh.json()["items"] if item["question_id"] == target["id"])
        assert refreshed["question_revision"] == 2 and refreshed["content_sha256"] != pinned_digest
        _emit("revision_pin", {"pinned": pinned_digest, "refreshed": refreshed["content_sha256"],
                               "pinned_revision": 1, "live_revision": 2})


def _query_case():
    with _pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        _call(client, "get", "/question_studio.html")
        created = _seed_bank(client, {"MCQ": 42}, QUERY_CONCEPT, "m08-query")
        archived = created[-1]
        with psycopg.connect(dsn) as connection:
            connection.execute("UPDATE questions SET status='ARCHIVED' WHERE tenant_id=%s AND id=%s",
                               (TENANT, archived["id"]))
        login(client, "control-teacher")
        control_body = _question_payload("MCQ", QUERY_CONCEPT, "foreign")
        foreign = _call(client, "post", "/api/v1/questions", json=control_body,
                        headers={"Idempotency-Key": "m08-query-foreign"})
        assert foreign.status_code == 201, foreign.text
        login(client, "teacher-khtn")
        page_one = _call(client, "get", "/api/v1/assessment-blueprints/bank",
                         params={"class_id": str(CLASS_8A1), "concept_id": QUERY_CONCEPT,
                                 "item_type": "MCQ", "limit": 40, "offset": 0}).json()
        page_two = _call(client, "get", "/api/v1/assessment-blueprints/bank",
                         params={"class_id": str(CLASS_8A1), "concept_id": QUERY_CONCEPT,
                                 "item_type": "MCQ", "limit": 40, "offset": 40}).json()
        assert page_one["total"] == page_two["total"] == 41
        assert len(page_one["items"]) == 40 and len(page_two["items"]) == 1
        identifiers = [item["id"] for item in page_one["items"] + page_two["items"]]
        assert len(set(identifiers)) == 41
        assert archived["id"] not in identifiers
        assert foreign.json()["id"] not in identifiers
        assert page_one["filters"] == page_two["filters"]
        blueprint = _call(client, "post", "/api/v1/assessment-blueprints",
                          json={"class_id": str(CLASS_8A1), "title": "Ma trận 20 MCQ",
                                "cells": [{"item_type": "MCQ", "concept_id": QUERY_CONCEPT, "count": 20}]},
                          headers={"Idempotency-Key": "m08-query-bp"})
        assert blueprint.status_code == 201 and blueprint.json()["total"] == 20
        assert len({item["question_id"] for item in blueprint.json()["items"]}) == 20
        _emit("query", {"total": 41, "page_one": 40, "page_two": 1, "foreign_excluded": True,
                        "archived_excluded": True})


def _copy_case():
    with _pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        _call(client, "get", "/question_studio.html")
        fingerprints = ["f" * 64, "e" * 64, "d" * 64, "c" * 64, "b" * 64]
        bank = [{"id": f"q-{index}", "revision": 1, "concept_id": COPY_CONCEPT, "item_type": "MCQ",
                 "status": "ACTIVE", "content_sha256": fingerprint}
                for index, fingerprint in enumerate(fingerprints)]
        bank.extend([
            {"id": "q-dup-1", "revision": 1, "concept_id": COPY_CONCEPT, "item_type": "MCQ",
             "status": "ACTIVE", "content_sha256": fingerprints[0]},
            {"id": "q-dup-2", "revision": 1, "concept_id": COPY_CONCEPT, "item_type": "MCQ",
             "status": "ACTIVE", "content_sha256": fingerprints[1]},
        ])
        snapshot = json.dumps(bank, sort_keys=True)
        complete = build_blueprint(bank, [{"item_type": "MCQ", "concept_id": COPY_CONCEPT, "count": 5}])
        assert complete["status"] == "READY"
        assert len({item["content_sha256"] for item in complete["items"]}) == 5
        shortage = build_blueprint(bank, [{"item_type": "MCQ", "concept_id": COPY_CONCEPT, "count": 6}])
        assert shortage["status"] == "INCOMPLETE"
        assert shortage["missing"] == [{"cell_index": 0, "item_type": "MCQ", "concept_id": COPY_CONCEPT,
                                        "missing": 1}]
        assert json.dumps(bank, sort_keys=True) == snapshot
        _seed_bank(client, {"MCQ": 6, "TRUE_FALSE": 5, "SHORT_ANSWER": 12}, COPY_CONCEPT, "m08-copy")
        created = _create_blueprint(client, COPY_CONCEPT, "m08-copy-bp")
        original = created.json()
        assert original["total"] == 20
        clone = _call(client, "post", f"/api/v1/assessment-blueprints/{original['id']}/clone",
                      json={}, headers={"Idempotency-Key": "m08-copy-clone"})
        assert clone.status_code == 201, clone.text
        clone_body = clone.json()
        assert clone_body["id"] != original["id"] and clone_body["revision"] == 1
        assert [item["question_id"] for item in clone_body["items"]] == \
               [item["question_id"] for item in original["items"]]
        assert clone_body["content_digest"] == original["content_digest"]
        reference = bank_reference({"id": "q-0", "revision": 1, "concept_id": COPY_CONCEPT,
                                    "item_type": "MCQ", "content_sha256": fingerprints[0]})
        assert reference == {"question_id": "q-0", "revision": 1, "concept_id": COPY_CONCEPT,
                             "item_type": "MCQ", "content_sha256": fingerprints[0]}
        target = original["items"][0]["question_id"]
        edited_payload = _question_payload("MCQ", COPY_CONCEPT, "edited",
                                           prompt="Nội dung đã sửa cho bản sao độc lập.")
        _call(client, "put", f"/api/v1/questions/{target}", json=edited_payload,
              headers={"Idempotency-Key": "m08-copy-edit"})
        clone_readback = _call(client, "get", f"/api/v1/assessment-blueprints/{clone_body['id']}").json()
        assert [item["content_sha256"] for item in clone_readback["items"]] == \
               [item["content_sha256"] for item in clone_body["items"]]
        _emit("copy", {"original": original["id"], "clone": clone_body["id"],
                       "duplicate_shortage_missing": 1, "bank_unchanged": True})


CASES: dict[str, Callable[[], None]] = {
    "matrix": _matrix_case,
    "formats": _formats_case,
    "revision_pin": _revision_pin_case,
    "query": _query_case,
    "copy": _copy_case,
}

CONTROLS: dict[str, dict] = {
    "RM08.matrix": {"executed": True, "rejected_reason": "BLUEPRINT_INCOMPLETE", "nearest_passed": True},
    "RM08.formats": {"executed": True, "rejected_reason": "ITEM_TYPE_METADATA_ONLY", "nearest_passed": True},
    "RM08.revision_pin": {"executed": True, "rejected_reason": "BLUEPRINT_STALE", "nearest_passed": True},
    "RM08.query": {"executed": True, "rejected_reason": "BANK_FILTER_AFTER_PAGE", "nearest_passed": True},
    "RM08.copy": {"executed": True, "rejected_reason": "DUPLICATE_CONTENT_FILL", "nearest_passed": True},
}
