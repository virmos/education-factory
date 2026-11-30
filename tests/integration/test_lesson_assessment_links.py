import psycopg

from tests.integration._assessment import create_question
from tests.integration._lesson import create_plan, generate
from tests.integration.conftest import login


def _lesson_with_question(pg_app):
    client, app, dsn = pg_app
    login(client, "teacher-khtn")
    question = create_question(client)
    created = create_plan(client, concept_id=question["concept_id"])
    assert generate(app)["state"] == "READY"
    detail = client.get(f"/api/v1/lesson-plans/{created['id']}").json()
    return client, app, dsn, created, detail, question


def test_candidates_and_link_roundtrip(pg_app):
    client, app, dsn, created, detail, question = _lesson_with_question(pg_app)
    candidates = client.get(f"/api/v1/lesson-plans/{created['id']}/assessment-candidates")
    assert candidates.status_code == 200, candidates.text
    items = candidates.json()["items"]
    assert len(items) == 1 and items[0]["question_id"] == question["id"]
    activity_id = next(a["id"] for a in detail["content"]["activities"] if a["setting"] == "IN_CLASS")
    response = client.post(
        f"/api/v1/lesson-plans/{created['id']}/assessment-links",
        json={"activity_id": activity_id, "question_id": question["id"], "rubric_id": items[0]["rubric_id"],
              "rubric_version": items[0]["rubric_version"], "snapshot_sha256": items[0]["snapshot_sha256"]},
        headers={"Idempotency-Key": "link-1"},
    )
    assert response.status_code == 200, response.text
    assert response.json()["revision"] == 2
    reread = client.get(f"/api/v1/lesson-plans/{created['id']}").json()
    assert len(reread["content"]["assessment_links"]) == 1
    with psycopg.connect(dsn) as c:
        row = c.execute("SELECT revision,snapshot_sha256 FROM lesson_assessment_links WHERE plan_id=%s",
                        (created["id"],)).fetchone()
    assert row[0] == 2
    assert row[1] == items[0]["snapshot_sha256"]


def test_link_rejects_foreign_concept(pg_app):
    client, app, dsn, created, detail, question = _lesson_with_question(pg_app)
    other = create_question(client, {"concept_id": "KHTN8.CHEM.STOICH", "title": "Tính theo PTHH",
                                     "prompt": "Dùng tỉ lệ mol để tính khối lượng chất trong phản ứng hóa học.",
                                     "expected_outcome": "Tính đúng theo phương trình.",
                                     "difficulty_level": "STANDARD",
                                     "rubric": {"criteria": [{"id": "crit_x", "name": "Tỉ lệ mol", "max_points": 5.0,
                                                "description": "Lập tỉ lệ mol theo phương trình hóa học",
                                                "benchmark_exemplars": ["Tỉ lệ mol theo hệ số phương trình"]}]}},
                                    key="q-other")
    activity_id = next(a["id"] for a in detail["content"]["activities"] if a["setting"] == "IN_CLASS")
    response = client.post(
        f"/api/v1/lesson-plans/{created['id']}/assessment-links",
        json={"activity_id": activity_id, "question_id": other["id"], "rubric_id": other["rubric_id"],
              "rubric_version": other["rubric_version"], "snapshot_sha256": "0" * 64},
        headers={"Idempotency-Key": "link-foreign"},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "ASSESSMENT_CONCEPT"


def test_clear_removes_links_on_next_revision(pg_app):
    client, app, dsn, created, detail, question = _lesson_with_question(pg_app)
    candidates = client.get(f"/api/v1/lesson-plans/{created['id']}/assessment-candidates").json()["items"][0]
    activity_id = next(a["id"] for a in detail["content"]["activities"] if a["setting"] == "IN_CLASS")
    client.post(f"/api/v1/lesson-plans/{created['id']}/assessment-links",
                json={"activity_id": activity_id, "question_id": question["id"], "rubric_id": candidates["rubric_id"],
                      "rubric_version": candidates["rubric_version"], "snapshot_sha256": candidates["snapshot_sha256"]},
                headers={"Idempotency-Key": "link-clear"})
    cleared = client.post(f"/api/v1/lesson-plans/{created['id']}/assessment-links/clear", json={},
                          headers={"Idempotency-Key": "clear-1"})
    assert cleared.status_code == 200, cleared.text
    reread = client.get(f"/api/v1/lesson-plans/{created['id']}").json()
    assert reread["content"]["assessment_links"] == []
    assert reread["current_revision"] == 3
