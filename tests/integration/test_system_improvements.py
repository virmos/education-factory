import copy
import io
import json
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

import psycopg

from tests.integration._lesson import CLASS_8A1, create_plan, generate
from tests.integration.conftest import login
from tests.integration.test_lesson_export import _run_export
from tests.integration.test_pre_projection import _consume, _publish_profile, _recommend

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / "specs/002-lesson-plan-generator/examples"


def _custom_context(**overrides):
    context = json.loads((EXAMPLES / "pre-context.json").read_text())["context"]
    now = datetime.now(timezone.utc)
    for item in context["inventory"]:
        item["verified_at"] = (now - timedelta(days=2)).isoformat()
    context.update(overrides)
    return context


def _publish_custom(client, context):
    now = datetime.now(timezone.utc)
    body = {"expected_revision": 0, "valid_from": (now - timedelta(days=1)).isoformat(),
            "valid_until": (now + timedelta(days=10)).isoformat(), "school_template_id": None,
            "school_template_revision": None, "context": context}
    response = client.put(f"/api/v1/classes/{CLASS_8A1}/classroom-profile", json=body,
                          headers={"Idempotency-Key": str(uuid4())})
    assert response.status_code == 201, response.text
    return response.json()


def _prepare_custom(pg_app, key, **overrides):
    client, app, dsn = pg_app
    login(client, "admin")
    _publish_custom(client, _custom_context(**overrides))
    login(client, "teacher-khtn")
    plan = create_plan(client, key=key, class_size=overrides["class_size"],
                       duration_minutes=overrides["duration_minutes"])
    assert generate(app)["state"] == "READY"
    record = _recommend(client)
    return client, app, dsn, plan, record


def _prepare(pg_app, key):
    client, app, dsn = pg_app
    login(client, "admin")
    _publish_profile(client)
    login(client, "teacher-khtn")
    plan = create_plan(client, key=key)
    assert generate(app)["state"] == "READY"
    record = _recommend(client)
    return client, app, dsn, plan, record


def test_fallback_b_governs_activities_and_docx(pg_app):
    client, app, dsn, plan, record = _prepare(pg_app, "improve-fallback")
    candidate = record["fallback"]["candidate"]
    assert candidate["candidate_id"] == "B"
    response = _consume(client, record["id"], plan_id=plan["id"], choice="FALLBACK")
    assert response.status_code == 202, response.text
    assert generate(app)["state"] == "READY"
    detail = client.get(f"/api/v1/lesson-plans/{plan['id']}").json()
    content = detail["content"]
    in_class = [activity for activity in content["activities"] if activity["setting"] == "IN_CLASS"]
    expected_sizes = [len(group["seats"]) for group in candidate["grouping"]["groups"]]
    assert expected_sizes == [2] * 16
    for activity in in_class:
        assert activity["logistics"]["group_sizes"] == expected_sizes
        assert activity["logistics"]["mode"] == "THINK_PAIR_SHARE"
        assert sum(activity["logistics"]["group_sizes"]) == 32
        assert not any(item["scope"] == "PER_GROUP" for item in activity["logistics"]["equipment"])
    assert sum(activity["duration_minutes"] for activity in in_class) == 45
    assert content["schema_version"] == "lesson-content-v2"
    assert content["recommendation_metadata"]["candidate_id"] == "B"

    queued = client.post(f"/api/v1/lesson-plans/{plan['id']}/exports",
                         json={"revision": detail["current_revision"], "format": "DOCX"},
                         headers={"Idempotency-Key": "improve-export-b"})
    assert queued.status_code == 202, queued.text
    assert _run_export(app)["state"] == "READY"
    with psycopg.connect(dsn) as c:
        manifest, projection = c.execute(
            "SELECT id,projection FROM lesson_export_manifests WHERE job_id=%s",
            (queued.json()["job_id"],)).fetchone()
    assert projection["recommendation"]["strategy"] == candidate["strategy"]
    assert projection["recommendation"]["primary_reason"] == candidate["reasons"][0]["text_vi"]
    artifact = client.get(f"/api/v1/lesson-plans/{plan['id']}/exports/{manifest}/download")
    assert artifact.status_code == 200, artifact.text
    with zipfile.ZipFile(io.BytesIO(artifact.content)) as archive:
        document = archive.read("word/document.xml").decode()
    assert candidate["strategy"] in document
    assert candidate["reasons"][0]["text_vi"] in document


def test_primary_a_governs_team_activities(pg_app):
    client, app, dsn, plan, record = _prepare(pg_app, "improve-primary")
    candidate = record["primary"]
    assert candidate["candidate_id"] == "A"
    response = _consume(client, record["id"], plan_id=plan["id"], choice="PRIMARY")
    assert response.status_code == 202, response.text
    assert generate(app)["state"] == "READY"
    content = client.get(f"/api/v1/lesson-plans/{plan['id']}").json()["content"]
    in_class = [activity for activity in content["activities"] if activity["setting"] == "IN_CLASS"]
    assert [len(group["seats"]) for group in candidate["grouping"]["groups"]] == [4] * 8
    for activity in in_class:
        assert activity["logistics"]["group_sizes"] == [4] * 8
        assert activity["logistics"]["mode"] == "TEAM"
    assert any(item["scope"] == "PER_GROUP" for item in in_class[0]["logistics"]["equipment"])


def test_five_e_90_selected_but_cannot_generate(pg_app):
    client, app, dsn, plan, record = _prepare_custom(
        pg_app, "improve-fivee90", class_size=30, seat_blocks=[30], duration_minutes=90, pace="STANDARD")
    primary = record["primary"]
    assert primary["candidate_id"] == "A"
    assert primary["framework"] == "FIVE_E"
    response = _consume(client, record["id"], plan_id=plan["id"], choice="PRIMARY")
    assert response.status_code == 202, response.text
    result = generate(app)
    assert result["state"] == "READY", result
    content = client.get(f"/api/v1/lesson-plans/{plan['id']}").json()["content"]
    in_class = [activity for activity in content["activities"] if activity["setting"] == "IN_CLASS"]
    assert {activity["pedagogy"]["pattern"] for activity in in_class} == {"FIVE_E"}
    assert sum(activity["duration_minutes"] for activity in in_class) == 90
    assert {activity["period"] for activity in in_class} == {1, 2}
    for period in (1, 2):
        assert sum(activity["duration_minutes"] for activity in in_class
                   if activity["period"] == period) == 45


def test_gagne_45_selected_but_cannot_generate(pg_app):
    client, app, dsn, plan, record = _prepare_custom(
        pg_app, "improve-gagne45", class_size=30, seat_blocks=[30], duration_minutes=45, pace="NEEDS_SUPPORT")
    primary = record["primary"]
    assert primary["candidate_id"] == "D"
    assert primary["framework"] == "GAGNE"
    response = _consume(client, record["id"], plan_id=plan["id"], choice="PRIMARY")
    assert response.status_code == 202, response.text
    result = generate(app)
    assert result["state"] == "READY", result
    content = client.get(f"/api/v1/lesson-plans/{plan['id']}").json()["content"]
    in_class = [activity for activity in content["activities"] if activity["setting"] == "IN_CLASS"]
    assert {activity["pedagogy"]["pattern"] for activity in in_class} == {"GAGNE"}
    assert sum(activity["duration_minutes"] for activity in in_class) == 45
    assert {activity["period"] for activity in in_class} == {1}


def test_v2_edit_via_api_probe(pg_app):
    client, app, dsn, plan, record = _prepare(pg_app, "improve-edit")
    assert _consume(client, record["id"], plan_id=plan["id"], choice="FALLBACK").status_code == 202
    assert generate(app)["state"] == "READY"
    detail = client.get(f"/api/v1/lesson-plans/{plan['id']}").json()
    assert detail["content"]["schema_version"] == "lesson-content-v2"

    unmodified = client.put(f"/api/v1/lesson-plans/{plan['id']}",
                            json={"expected_revision": detail["current_revision"], "content": detail["content"]},
                            headers={"Idempotency-Key": "edit-v2-noop"})
    assert unmodified.status_code == 200, unmodified.text
    assert unmodified.json()["no_op"] is True

    edited = copy.deepcopy(detail["content"])
    edited["title"] = "Dung dịch 8A (sửa)"
    updated = client.put(f"/api/v1/lesson-plans/{plan['id']}",
                         json={"expected_revision": detail["current_revision"], "content": edited},
                         headers={"Idempotency-Key": "edit-v2-title"})
    assert updated.status_code == 200, updated.text
    assert updated.json()["no_op"] is False
    assert updated.json()["revision"] == detail["current_revision"] + 1

    deviation = copy.deepcopy(edited)
    deviation["activities"][0]["logistics"]["mode"] = "TEAM"
    deviation["activities"][0]["logistics"]["group_sizes"] = [4] * 8
    rejected = client.put(f"/api/v1/lesson-plans/{plan['id']}",
                          json={"expected_revision": updated.json()["revision"], "content": deviation},
                          headers={"Idempotency-Key": "edit-v2-deviation"})
    assert rejected.status_code == 422, rejected.text
    assert rejected.json()["error"]["code"] == "EXECUTION_GROUPING_MISMATCH"
