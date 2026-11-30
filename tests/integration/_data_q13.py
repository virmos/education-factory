from __future__ import annotations

import contextlib
import json
import time
from collections.abc import Callable
from types import SimpleNamespace
from uuid import UUID

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from scripts.rehearse_accessibility import Browser
from scripts.seed_mvc import fixture_id
from tests.integration._data_harness import artifact_dir, emit, emit_browser, login, pg, serve

FUNCTION = "test_blueprint_journey"

TENANT = fixture_id("school-demo")
CLASS_8A1 = fixture_id("class-8a1")
CONCEPT = "KHTN8.CHEM.MASS_CONSERVATION"
SHORT_CONCEPT = "KHTN8.CHEM.MOLE_CONCEPT"
DUP_CONCEPT = "KHTN8.CHEM.EQUATION_BALANCING"
PIN_CONCEPT = "KHTN8.CHEM.STOICH"
CLONE_CONCEPT = "KHTN8.CHEM.LIMITING_REACTANT"


def _served(app):
    settings = app.state.settings
    view = SimpleNamespace(
        database_url=settings.database_url.get_secret_value(),
        identity_database_url=settings.identity_database_url.get_secret_value(),
        public_origin=settings.public_origin,
    )
    return SimpleNamespace(state=SimpleNamespace(settings=view))


def _row(dsn, sql, params=()):
    with psycopg.connect(dsn, row_factory=dict_row) as connection:
        return connection.execute(sql, params).fetchone()


def _rows(dsn, sql, params=()):
    with psycopg.connect(dsn, row_factory=dict_row) as connection:
        return connection.execute(sql, params).fetchall()


def _trace(entries, response):
    entries.append({"method": response.request.method, "path": response.request.url.path,
                    "status": response.status_code})
    return response


def _retry(call, *args, attempts=8, delay=4.0):
    last = None
    for _ in range(attempts):
        try:
            return call(*args)
        except RuntimeError as exc:
            message = str(exc)
            transient = ("npm error", "ENOTEMPTY", "MODULE_NOT_FOUND", "npx", "playwright-cli",
                         "not found", "node:internal/modules")
            if not any(token in message for token in transient):
                raise
            last = exc
            time.sleep(delay)
    raise last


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


def _create_question(entries, client, body, key):
    response = client.post("/api/v1/questions", json=body, headers={"Idempotency-Key": key})
    _trace(entries, response)
    assert response.status_code == 201, response.text
    return response.json()


def _seed_bank(entries, client, spec, concept, prefix, *, difficulty="STANDARD"):
    created = []
    for item_type, count in spec.items():
        for index in range(count):
            body = _question_payload(item_type, concept, f"{prefix}-{index}", difficulty)
            created.append(_create_question(entries, client, body, f"{prefix}-{item_type}-{index}"))
    return created


def _matrix(concept, counts=(5, 5, 10)):
    return [{"item_type": "MCQ", "concept_id": concept, "count": counts[0]},
            {"item_type": "TRUE_FALSE", "concept_id": concept, "count": counts[1]},
            {"item_type": "SHORT_ANSWER", "concept_id": concept, "count": counts[2]}]


def _create_blueprint(entries, client, concept, key, *, counts=(5, 5, 10), title=None):
    body = {"class_id": str(CLASS_8A1), "title": title or f"Ma trận {key}", "cells": _matrix(concept, counts)}
    response = client.post("/api/v1/assessment-blueprints", json=body, headers={"Idempotency-Key": key})
    _trace(entries, response)
    assert response.status_code == 201, response.text
    return response.json()


def _publish(entries, client, blueprint_id, key, revision=1):
    response = client.post(f"/api/v1/assessment-blueprints/{blueprint_id}/publish",
                           json={"expected_revision": revision}, headers={"Idempotency-Key": key})
    _trace(entries, response)
    return response


def _blueprint_items(dsn, blueprint_id):
    return _rows(dsn, "SELECT question_id,question_revision,rubric_version,content_sha256,cell_index,position "
                      "FROM assessment_blueprint_items WHERE tenant_id=%s AND blueprint_id=%s "
                      "ORDER BY cell_index,position,id", (TENANT, UUID(blueprint_id)))


def _pinned_digest_map(items):
    return {str(item["question_id"]): item["content_sha256"] for item in items}


def _login_js(subject, ready_selector):
    return """async () => {
      await page.waitForFunction(() => document.querySelectorAll('#account option').length > 1);
      await page.evaluate((value) => { document.querySelector('#account').value = value; }, %s);
      await page.evaluate(() => document.getElementById('login-button').click());
      await page.waitForSelector('#workspace:not([hidden])');
      await page.waitForSelector(%s);
      return true;
    }""" % (json.dumps(subject), json.dumps(ready_selector))


def _mix_5_5_10():
    entries: list[dict] = []
    with pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        _seed_bank(entries, client, {"MCQ": 6, "TRUE_FALSE": 5, "SHORT_ANSWER": 12}, CONCEPT, "q13-mix")
        with serve(_served(app)) as origin:
            browser = Browser(origin, artifact_dir=artifact_dir())
            try:
                _retry(browser.open, "/question_studio.html")
                _retry(browser.install_network)
                _retry(browser.run, _login_js("teacher-khtn", "#bp-cells [data-cell]"))
                distribution = _retry(browser.run, """async () => {
                  await page.evaluate((value) => {
                    const select = document.querySelector('#bp-class');
                    select.value = value;
                    if (select.value !== value) throw new Error('class option missing');
                  }, %s);
                  return await page.evaluate(() => ({
                    total: document.getElementById('bp-total').textContent,
                    cells: [...document.querySelectorAll('#bp-cells [data-cell]')].map((node) => ({
                      type: node.querySelector('[data-field="item_type"]').value,
                      count: Number(node.querySelector('[data-field="count"]').value),
                    })),
                  }));
                }""" % json.dumps(str(CLASS_8A1)))
                assert distribution["total"] == "20", distribution
                assert distribution["cells"] == [{"type": "MCQ", "count": 5},
                                                 {"type": "TRUE_FALSE", "count": 5},
                                                 {"type": "SHORT_ANSWER", "count": 10}], distribution
                created = _retry(browser.run, """async () => {
                  await page.evaluate(() => document.getElementById('bp-create').click());
                  await page.waitForFunction(() =>
                    document.getElementById('bp-notice').textContent.includes('sẵn sàng'));
                  return await page.evaluate(() => {
                    const rows = [...document.querySelectorAll('#bp-preview [data-blueprint-item]')];
                    return {
                      notice: document.getElementById('bp-notice').textContent,
                      total: document.getElementById('bp-preview').dataset.blueprintTotal,
                      status: document.getElementById('bp-preview').dataset.blueprintStatus,
                      blueprintId: document.getElementById('bp-preview').dataset.blueprintId,
                      ids: rows.map((node) => node.dataset.blueprintItem),
                      cells: rows.map((node) => Number(node.dataset.cellIndex)),
                    };
                  });
                }""")
                assert created["status"] == "REVIEWABLE", created
                assert created["total"] == "20", created
                assert len(created["ids"]) == 20 and len(set(created["ids"])) == 20, created
                assert [created["cells"].count(index) for index in range(3)] == [5, 5, 10], created
                published = _retry(browser.run, """async () => {
                  await page.evaluate(() => document.getElementById('bp-publish').click());
                  await page.waitForFunction(() =>
                    document.getElementById('bp-notice').textContent.includes('Đã phát hành'));
                  return await page.evaluate(() => ({
                    notice: document.getElementById('bp-notice').textContent,
                    total: document.getElementById('bp-preview').dataset.blueprintTotal,
                  }));
                }""")
                assert published["total"] == "20", published
                _retry(emit_browser, browser, "mix_5_5_10")
            finally:
                with contextlib.suppress(Exception):
                    _retry(browser.close, attempts=3)
        assignments = _rows(dsn, "SELECT id,question_ids FROM assignments WHERE tenant_id=%s AND class_id=%s",
                            (TENANT, CLASS_8A1))
        assert len(assignments) == 1, assignments
        assigned_ids = [str(value) for value in assignments[0]["question_ids"]]
        assert len(assigned_ids) == 20 and len(set(assigned_ids)) == 20, assigned_ids
        assert assigned_ids == created["ids"], (assigned_ids, created["ids"])
        stored = _row(dsn, "SELECT status,assignment_id FROM assessment_blueprints WHERE tenant_id=%s AND id=%s",
                      (TENANT, UUID(created["blueprintId"])))
        assert stored["status"] == "PUBLISHED" and str(stored["assignment_id"]) == str(assignments[0]["id"]), stored
        items = _blueprint_items(dsn, created["blueprintId"])
        assert len(items) == 20 and len({str(row["question_id"]) for row in items}) == 20, items
        emit("api-trace", "mix_5_5_10", entries)
        emit("db-readback", "mix_5_5_10",
             {"blueprint_id": created["blueprintId"], "status": stored["status"],
              "assignment_id": str(assignments[0]["id"]), "assignment_items": len(assigned_ids),
              "unique_assignment_items": len(set(assigned_ids)),
              "cell_counts": [5, 5, 10], "preview_ids": created["ids"]})


def _shortfall():
    entries: list[dict] = []
    with pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        _seed_bank(entries, client, {"MCQ": 5, "TRUE_FALSE": 5, "SHORT_ANSWER": 1}, SHORT_CONCEPT, "q13-short")
        created = _create_blueprint(entries, client, SHORT_CONCEPT, "q13-short-bp")
        assert created["status"] == "INCOMPLETE" and created["ready"] is False, created
        assert created["total"] == 11, created
        assert created["missing"] == [{"cell_index": 2, "item_type": "SHORT_ANSWER",
                                       "concept_id": SHORT_CONCEPT, "missing": 9}], created
        blocked = _publish(entries, client, created["id"], "q13-short-pub")
        assert blocked.status_code == 409, blocked.text
        assert blocked.json()["error"]["code"] == "BLUEPRINT_STATE", blocked.text
        stored = _row(dsn, "SELECT status,assignment_id FROM assessment_blueprints WHERE tenant_id=%s AND id=%s",
                      (TENANT, UUID(created["id"])))
        assert stored["status"] == "INCOMPLETE" and stored["assignment_id"] is None, stored
        assignments = _rows(dsn, "SELECT id FROM assignments WHERE tenant_id=%s AND class_id=%s",
                            (TENANT, CLASS_8A1))
        assert assignments == [], assignments
        items = _blueprint_items(dsn, created["id"])
        assert len(items) == 11, items
        assert len({str(row["question_id"]) for row in items}) == 11, items
        assert len({row["content_sha256"] for row in items}) == 11, items
        assert all(row["question_revision"] == 1 for row in items), items
        emit("api-trace", "shortfall", entries)
        emit("db-readback", "shortfall",
             {"blueprint_id": created["id"], "status": stored["status"], "missing": created["missing"],
              "item_rows": len(items), "unique_items": len({str(row["question_id"]) for row in items}),
              "unique_content": len({row["content_sha256"] for row in items}), "assignments": 0})


def _no_duplicates():
    entries: list[dict] = []
    with pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        for index in range(5):
            _create_question(entries, client, _question_payload("MCQ", DUP_CONCEPT, f"dup-{index}"),
                             f"q13-dup-mcq-{index}")
        _create_question(entries, client, _question_payload("MCQ", DUP_CONCEPT, "dup-0"), "q13-dup-mcq-copy")
        for index in range(5):
            _create_question(entries, client, _question_payload("TRUE_FALSE", DUP_CONCEPT, f"dup-{index}"),
                             f"q13-dup-tf-{index}")
        _create_question(entries, client, _question_payload("TRUE_FALSE", DUP_CONCEPT, "dup-0"), "q13-dup-tf-copy")
        for index in range(10):
            _create_question(entries, client, _question_payload("SHORT_ANSWER", DUP_CONCEPT, f"dup-{index}"),
                             f"q13-dup-sa-{index}")
        complete = _create_blueprint(entries, client, DUP_CONCEPT, "q13-dup-complete")
        assert complete["status"] == "REVIEWABLE", complete
        assert complete["total"] == 20, complete
        assert len({item["question_id"] for item in complete["items"]}) == 20, complete
        assert len({item["content_sha256"] for item in complete["items"]}) == 20, complete
        assert [sum(1 for item in complete["items"] if item["cell_index"] == index) for index in range(3)] == [5, 5, 10]
        short = _create_blueprint(entries, client, DUP_CONCEPT, "q13-dup-short", counts=(6, 5, 10))
        assert short["status"] == "INCOMPLETE", short
        assert short["total"] == 20, short
        assert short["missing"] == [{"cell_index": 0, "item_type": "MCQ", "concept_id": DUP_CONCEPT,
                                     "missing": 1}], short
        assert len({item["question_id"] for item in short["items"]}) == 20, short
        assert len({item["content_sha256"] for item in short["items"]}) == 20, short
        stored = _blueprint_items(dsn, complete["id"])
        assert len({str(row["question_id"]) for row in stored}) == 20, stored
        assert len({row["content_sha256"] for row in stored}) == 20, stored
        emit("api-trace", "no_duplicates", entries)
        emit("db-readback", "no_duplicates",
             {"complete_id": complete["id"], "unique_questions": 20, "unique_content": 20,
              "shortfall_missing": short["missing"]})


def _pinned_versions():
    entries: list[dict] = []
    with pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        _seed_bank(entries, client, {"MCQ": 5, "TRUE_FALSE": 5, "SHORT_ANSWER": 10}, PIN_CONCEPT, "q13-pin")
        created = _create_blueprint(entries, client, PIN_CONCEPT, "q13-pin-bp")
        assert created["status"] == "REVIEWABLE" and created["total"] == 20, created
        target = created["items"][0]
        assert target["question_revision"] == 1 and target["rubric_version"] == 1, target
        pinned_digest = target["content_sha256"]
        readback = client.get(f"/api/v1/assessment-blueprints/{created['id']}")
        _trace(entries, readback)
        assert readback.status_code == 200, readback.text
        assert _pinned_digest_map(readback.json()["items"]) == _pinned_digest_map(created["items"])
        edited = _question_payload("MCQ", PIN_CONCEPT, "edited", title=target.get("title"),
                                   prompt="Nội dung đã sửa: giải thích bảo toàn khối lượng nâng cao.")
        updated = client.put(f"/api/v1/questions/{target['question_id']}", json=edited,
                             headers={"Idempotency-Key": "q13-pin-edit"})
        _trace(entries, updated)
        assert updated.status_code == 200 and updated.json()["rubric_version"] == 2, updated.text
        stale = _publish(entries, client, created["id"], "q13-pin-stale-pub")
        assert stale.status_code == 409, stale.text
        assert stale.json()["error"]["code"] == "BLUEPRINT_STALE", stale.text
        pinned_readback = client.get(f"/api/v1/assessment-blueprints/{created['id']}")
        _trace(entries, pinned_readback)
        after = next(item for item in pinned_readback.json()["items"]
                     if item["question_id"] == target["question_id"])
        assert after["question_revision"] == 1 and after["content_sha256"] == pinned_digest, after
        refreshed = _create_blueprint(entries, client, PIN_CONCEPT, "q13-pin-refresh")
        refreshed_item = next(item for item in refreshed["items"]
                              if item["question_id"] == target["question_id"])
        assert refreshed_item["question_revision"] == 2, refreshed_item
        assert refreshed_item["content_sha256"] != pinned_digest, refreshed_item
        published = _publish(entries, client, refreshed["id"], "q13-pin-refresh-pub")
        assert published.status_code == 201, published.text
        assignment_ids = published.json()["assignment_question_ids"]
        assert len(assignment_ids) == 20 and len(set(assignment_ids)) == 20, assignment_ids
        assert set(assignment_ids) == {item["question_id"] for item in refreshed["items"]}, assignment_ids
        stored = _blueprint_items(dsn, created["id"])
        assert {str(row["question_id"]): row["question_revision"] for row in stored}[target["question_id"]] == 1
        emit("api-trace", "pinned_versions", entries)
        emit("db-readback", "pinned_versions",
             {"blueprint_id": created["id"], "pinned_revision": 1, "pinned_digest": pinned_digest,
              "stale_blocked": True, "refreshed_revision": 2,
              "refreshed_digest": refreshed_item["content_sha256"],
              "assignment_items": len(assignment_ids)})


def _clone_control():
    entries: list[dict] = []
    with pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        _seed_bank(entries, client, {"MCQ": 5, "TRUE_FALSE": 5, "SHORT_ANSWER": 10}, CLONE_CONCEPT, "q13-clone")
        original = _create_blueprint(entries, client, CLONE_CONCEPT, "q13-clone-bp")
        assert original["total"] == 20, original
        clone_response = client.post(f"/api/v1/assessment-blueprints/{original['id']}/clone", json={},
                                     headers={"Idempotency-Key": "q13-clone-clone"})
        _trace(entries, clone_response)
        assert clone_response.status_code == 201, clone_response.text
        clone = clone_response.json()
        assert clone["id"] != original["id"] and clone["revision"] == 1, clone
        assert [item["question_id"] for item in clone["items"]] == \
               [item["question_id"] for item in original["items"]], clone
        assert clone["content_digest"] == original["content_digest"], clone
        original_rows = _blueprint_items(dsn, original["id"])
        clone_rows = _blueprint_items(dsn, clone["id"])
        assert len(original_rows) == len(clone_rows) == 20, (original_rows, clone_rows)
        assert len({row["question_id"] for row in clone_rows}) == 20, clone_rows
        with psycopg.connect(dsn) as connection:
            edited_cells = _matrix(CLONE_CONCEPT, (5, 5, 10)) + [{"item_type": "MCQ", "concept_id": CLONE_CONCEPT,
                                                                  "count": 1}]
            connection.execute("UPDATE assessment_blueprints SET cells=%s,title=%s,updated_at=now() "
                               "WHERE tenant_id=%s AND id=%s",
                               (Jsonb(edited_cells), "Bản sao đã chỉnh", TENANT, UUID(clone["id"])))
            connection.commit()
        clone_readback = client.get(f"/api/v1/assessment-blueprints/{clone['id']}")
        _trace(entries, clone_readback)
        original_readback = client.get(f"/api/v1/assessment-blueprints/{original['id']}")
        _trace(entries, original_readback)
        assert clone_readback.json()["title"] == "Bản sao đã chỉnh", clone_readback.json()
        assert len(clone_readback.json()["cells"]) == 4, clone_readback.json()
        assert original_readback.json()["title"] == original["title"], original_readback.json()
        assert original_readback.json()["cells"] == original["cells"], original_readback.json()
        publish_original = _publish(entries, client, original["id"], "q13-clone-pub-original")
        publish_clone = _publish(entries, client, clone["id"], "q13-clone-pub-clone")
        assert publish_original.status_code == 201, publish_original.text
        assert publish_clone.status_code == 201, publish_clone.text
        assert publish_original.json()["assignment_id"] != publish_clone.json()["assignment_id"]
        target = original["items"][0]["question_id"]
        edited = _question_payload("MCQ", CLONE_CONCEPT, "edited",
                                   prompt="Nội dung đã sửa cho bản sao độc lập.")
        updated = client.put(f"/api/v1/questions/{target}", json=edited,
                             headers={"Idempotency-Key": "q13-clone-edit"})
        _trace(entries, updated)
        assert updated.status_code == 200, updated.text
        pinned_original = client.get(f"/api/v1/assessment-blueprints/{original['id']}").json()
        pinned_clone = client.get(f"/api/v1/assessment-blueprints/{clone['id']}").json()
        assert _pinned_digest_map(pinned_original["items"]) == _pinned_digest_map(original["items"])
        assert _pinned_digest_map(pinned_clone["items"]) == _pinned_digest_map(clone["items"])
        assert _pinned_digest_map(pinned_original["items"]) == _pinned_digest_map(pinned_clone["items"])
        refreshed = _create_blueprint(entries, client, CLONE_CONCEPT, "q13-clone-refresh")
        refreshed_item = next(item for item in refreshed["items"] if item["question_id"] == target)
        assert refreshed_item["question_revision"] == 2, refreshed_item
        blueprint_count = _row(dsn, "SELECT count(*) AS n FROM assessment_blueprints "
                                    "WHERE tenant_id=%s AND id=ANY(%s)",
                               (TENANT, [UUID(original["id"]), UUID(clone["id"])]))["n"]
        assert blueprint_count == 2, blueprint_count
        emit("api-trace", "clone_control", entries)
        emit("db-readback", "clone_control",
             {"original_id": original["id"], "clone_id": clone["id"],
              "original_assignment": publish_original.json()["assignment_id"],
              "clone_assignment": publish_clone.json()["assignment_id"],
              "original_cells": len(original["cells"]), "clone_cells_after_edit": len(edited_cells),
              "pinned_rows": [len(original_rows), len(clone_rows)]})


def _ordinary_student_read():
    entries: list[dict] = []
    with pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        _seed_bank(entries, client, {"MCQ": 6, "TRUE_FALSE": 5, "SHORT_ANSWER": 12}, CONCEPT, "q13-read")
        created = _create_blueprint(entries, client, CONCEPT, "q13-read-bp")
        published = _publish(entries, client, created["id"], "q13-read-pub")
        assert published.status_code == 201, published.text
        assignment_id = published.json()["assignment_id"]
        pinned = published.json()["assignment_question_ids"]
        assert len(pinned) == 20 and len(set(pinned)) == 20, pinned
        login(client, "student-stu-001")
        assignment = client.get(f"/api/v1/student/assignments/{assignment_id}")
        _trace(entries, assignment)
        assert assignment.status_code == 200, assignment.text
        body = assignment.json()
        assert [str(value) for value in body["question_ids"]] == [str(value) for value in pinned], body
        assert len(body["questions"]) == 20, body
        assert len({question["id"] for question in body["questions"]}) == 20, body
        with serve(_served(app)) as origin:
            browser = Browser(origin, artifact_dir=artifact_dir())
            try:
                _retry(browser.open, "/student_exam.html")
                _retry(browser.install_network)
                _retry(browser.run, _login_js("student-stu-001", "#assignment"))
                readback = _retry(browser.run, """async () => {
                  await page.waitForFunction(() =>
                    document.querySelectorAll('#assignment option').length > 0);
                  await page.waitForFunction(() =>
                    document.querySelectorAll('#questions [data-question]').length === 20);
                  return await page.evaluate(() => ({
                    option: document.querySelector('#assignment option').textContent,
                    count: document.querySelectorAll('#questions [data-question]').length,
                    ids: [...document.querySelectorAll('#questions [data-question]')]
                      .map((node) => node.dataset.question),
                  }));
                }""")
                assert readback["count"] == 20, readback
                assert len(set(readback["ids"])) == 20, readback
                assert set(readback["ids"]) == set(pinned), (readback, pinned)
                assert "20 câu" in readback["option"], readback
                _retry(emit_browser, browser, "ordinary_student_read")
            finally:
                with contextlib.suppress(Exception):
                    _retry(browser.close, attempts=3)
        stored = _blueprint_items(dsn, created["id"])
        emit("api-trace", "ordinary_student_read", entries)
        emit("db-readback", "ordinary_student_read",
             {"blueprint_id": created["id"], "assignment_id": assignment_id,
              "pinned_items": len(stored), "learner_items": readback["count"],
              "learner_ids": readback["ids"]})


CASES: dict[str, Callable[[], None]] = {
    "mix_5_5_10": _mix_5_5_10,
    "shortfall": _shortfall,
    "no_duplicates": _no_duplicates,
    "pinned_versions": _pinned_versions,
    "clone_control": _clone_control,
    "ordinary_student_read": _ordinary_student_read,
}
