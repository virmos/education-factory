import copy
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID, uuid4

import psycopg
import pytest
from psycopg.types.json import Jsonb

from khtn.application import pedagogical_recommendations
from scripts.seed_mvc import fixture_id
from tests.integration._lesson import CLASS_8A1, CONCEPT, CURRICULUM_VERSION, create_plan, generate
from tests.integration.conftest import login

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / "specs/002-lesson-plan-generator/examples"
CONTEXT = json.loads((EXAMPLES / "pre-context.json").read_text())["context"]
NO_FEASIBLE = next(item for item in json.loads((EXAMPLES / "pre-vectors.json").read_text())["vectors"]
                   if item["id"] == "no-feasible")
RECOMMENDATION_FIELDS = {"schema_version", "id", "class_id", "actor_id", "concept_id", "curriculum_version",
                         "packet_sha256", "annotation_sha256", "policy_version", "policy_sha256", "weights",
                         "resolved_context", "primary", "ranked_candidates", "pruned", "fallback",
                         "created_at", "expires_at", "recommendation_sha256"}
TRIGGERS = {"STUDENT_KITS_UNAVAILABLE", "PRIMARY_RESOURCE_UNAVAILABLE", "ALTERNATIVE_METHOD"}


def _body(**overrides):
    now = datetime.now(timezone.utc)
    context = copy.deepcopy(CONTEXT)
    for item in context["inventory"]:
        item["verified_at"] = (now - timedelta(days=2)).isoformat()
    body = {"expected_revision": 0, "valid_from": (now - timedelta(days=1)).isoformat(),
            "valid_until": (now + timedelta(days=10)).isoformat(), "school_template_id": None,
            "school_template_revision": None, "context": context}
    body.update(overrides)
    return body


def _publish(client, body):
    return client.put(f"/api/v1/classes/{CLASS_8A1}/classroom-profile", json=body,
                      headers={"Idempotency-Key": str(uuid4())})


def _recommend(client, **overrides):
    body = {"class_id": str(CLASS_8A1), "concept_id": CONCEPT, "curriculum_version": CURRICULUM_VERSION}
    body.update(overrides)
    return client.post("/api/v1/pedagogical-recommendations", json=body,
                       headers={"Idempotency-Key": str(uuid4())})


def test_successful_recommendation_is_contract_valid(pg_app):
    client, app, dsn = pg_app
    login(client, "admin")
    assert _publish(client, _body()).status_code == 201
    login(client, "teacher-khtn")
    response = _recommend(client)
    assert response.status_code == 201, response.text
    record = response.json()
    assert set(record) == RECOMMENDATION_FIELDS
    assert record["schema_version"] == "pedagogical-recommendation-v1"
    assert len(record["primary"]["reasons"]) == 2
    assert record["primary"]["candidate_id"] == record["ranked_candidates"][0]["candidate_id"]
    assert record["fallback"]["trigger"] in TRIGGERS
    assert record["fallback"]["candidate"] is not None
    assert record["fallback"]["unavailable_reason"] is None
    assert record["fallback"]["resolved_context"]["profile_id"] == record["resolved_context"]["profile_id"]
    assert [source["field"] for source in record["resolved_context"]["field_sources"]] == \
        ["class_size", "duration_minutes", "room_layout", "seat_blocks", "movement_allowed", "equipment_tier",
         "inventory", "projector", "board", "internet", "offline_simulation", "printed_sources", "pace",
         "learner_variance", "prior_knowledge", "attention", "noise"]


def test_no_feasible_returns_422_and_stores_nothing(pg_app, monkeypatch):
    client, app, dsn = pg_app
    login(client, "admin")
    context = copy.deepcopy(NO_FEASIBLE["context"])
    now = datetime.now(timezone.utc)
    for item in context["inventory"]:
        item["verified_at"] = (now - timedelta(days=2)).isoformat()
    assert _publish(client, _body(context=context)).status_code == 201
    concept = {"concept_id": CONCEPT, "curriculum_version": CURRICULUM_VERSION,
               "_packet_sha256": "a" * 64, "annotation": NO_FEASIBLE["annotation"]}
    monkeypatch.setattr(pedagogical_recommendations, "load_concept", lambda *args, **kwargs: concept)
    login(client, "teacher-khtn")
    response = _recommend(client)
    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "NO_FEASIBLE_STRATEGY"
    with psycopg.connect(dsn) as c:
        count = c.execute("SELECT count(*) FROM pedagogical_recommendations").fetchone()[0]
    assert count == 0


@pytest.mark.parametrize("value", [True, 1.0, "1"])
def test_expected_revision_rejects_non_integers(pg_app, value):
    client, app, dsn = pg_app
    login(client, "admin")
    response = _publish(client, _body(expected_revision=value))
    assert response.status_code == 422, response.text


def test_context_scalar_types_are_strict(pg_app):
    client, app, dsn = pg_app
    login(client, "admin")
    context = _body()["context"]
    context["class_size"] = "32"
    assert _publish(client, _body(context=context)).status_code == 422
    context = _body()["context"]
    context["duration_minutes"] = 45.0
    assert _publish(client, _body(context=context)).status_code == 422
    context = _body()["context"]
    context["projector"] = "true"
    assert _publish(client, _body(context=context)).status_code == 422


def test_v2_aliases_exact_status_codes(pg_app):
    client, app, dsn = pg_app
    login(client, "admin")
    created = client.put(f"/api/v2/classes/{CLASS_8A1}/classroom-profile", json=_body(),
                         headers={"Idempotency-Key": str(uuid4())})
    assert created.status_code == 201, created.text
    login(client, "teacher-khtn")
    assert client.get(f"/api/v2/classes/{CLASS_8A1}/classroom-profile").status_code == 200
    recommendation = client.post(
        "/api/v2/pedagogical-recommendations",
        json={"class_id": str(CLASS_8A1), "concept_id": CONCEPT, "curriculum_version": CURRICULUM_VERSION},
        headers={"Idempotency-Key": str(uuid4())})
    assert recommendation.status_code == 200, recommendation.text
    record_id = recommendation.json()["id"]
    assert client.get(f"/api/v2/pedagogical-recommendations/{record_id}").status_code == 200
    consumed = client.post(f"/api/v2/pedagogical-recommendations/{record_id}/consume", json={},
                           headers={"Idempotency-Key": str(uuid4())})
    assert consumed.status_code == 200
    assert consumed.json()["status"] == "CONSUMED"


def test_recommendation_binding(pg_app):
    client, app, dsn = pg_app
    login(client, "admin")
    assert _publish(client, _body()).status_code == 201
    login(client, "teacher-khtn")
    plan = create_plan(client, key="pre-binding-plan")
    assert generate(app)["state"] == "READY"
    record = _recommend(client).json()
    primary = client.post(f"/api/v2/lesson-plans/{plan['id']}/switch-strategy",
                          json={"expected_revision": 1, "selection": {
                              "recommendation_id": record["id"],
                              "recommendation_sha256": record["recommendation_sha256"],
                              "choice": "PRIMARY"}},
                          headers={"Idempotency-Key": str(uuid4())})
    assert primary.status_code == 202, primary.text
    assert generate(app)["state"] == "READY"
    fallback = client.post(f"/api/v2/lesson-plans/{plan['id']}/switch-strategy",
                           json={"expected_revision": 2, "selection": {
                               "recommendation_id": record["id"],
                               "recommendation_sha256": record["recommendation_sha256"],
                               "choice": "FALLBACK"}},
                           headers={"Idempotency-Key": str(uuid4())})
    assert fallback.status_code == 202, fallback.text
    assert generate(app)["state"] == "READY"
    with psycopg.connect(dsn, row_factory=psycopg.rows.dict_row) as c:
        revisions = c.execute(
            """SELECT revision,recommendation_id,content FROM lesson_plan_revisions
               WHERE plan_id=%s ORDER BY revision""", (plan["id"],)).fetchall()
    assert len(revisions) == 3
    by_revision = {row["revision"]: row for row in revisions}
    assert by_revision[1]["recommendation_id"] is None
    assert by_revision[1]["content"]["schema_version"] == "lesson-content-v1"
    assert str(by_revision[2]["recommendation_id"]) == record["id"]
    assert by_revision[2]["content"]["recommendation_metadata"]["selection"]["choice"] == "PRIMARY"
    assert str(by_revision[3]["recommendation_id"]) == record["id"]
    assert by_revision[3]["content"]["recommendation_metadata"]["selection"]["choice"] == "FALLBACK"
    assert by_revision[3]["content"]["recommendation_metadata"]["candidate_id"] == \
        record["fallback"]["candidate"]["candidate_id"]
    forged = copy.deepcopy(by_revision[2]["content"])
    forged["recommendation_metadata"]["candidate_id"] = "E"
    with psycopg.connect(dsn) as c:
        with pytest.raises(psycopg.errors.RaiseException) as error:
            c.execute(
                """INSERT INTO lesson_plan_revisions(tenant_id,plan_id,revision,curriculum_version,concept_id,
                     content,content_sha256,created_by,recommendation_id)
                   VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                (fixture_id("school-demo"), plan["id"], 99, forged["curriculum_version"], forged["concept_id"],
                 Jsonb(forged), "a" * 64, fixture_id("school-demo:teacher-khtn"), UUID(record["id"])))
        c.rollback()
    assert "RECOMMENDATION_BINDING_MISMATCH" in str(error.value)


def test_inventory_and_valid_from_freshness(pg_app):
    client, app, dsn = pg_app
    login(client, "admin")
    now = datetime.now(timezone.utc)
    stale_inventory = _body()["context"]
    stale_inventory["inventory"][0]["verified_at"] = (now - timedelta(days=31)).isoformat()
    response = _publish(client, _body(context=stale_inventory))
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INVENTORY_VERIFICATION"
    old_valid_from = _publish(client, _body(valid_from=(now - timedelta(days=31)).isoformat()))
    assert old_valid_from.status_code == 422
    assert old_valid_from.json()["error"]["code"] == "INVALID_REQUEST"


def test_v2_profile_routes(pg_app):
    client, app, dsn = pg_app
    login(client, "admin")
    created = _publish(client, _body()).json()
    assert created["revision"] == 1
    listed = client.get("/api/v2/classroom-profiles")
    assert listed.status_code == 200
    assert listed.json()["total"] == 1
    assert listed.json()["items"][0]["class_id"] == str(CLASS_8A1)
    filtered = client.get("/api/v2/classroom-profiles", params={"class_id": str(CLASS_8A1)})
    assert filtered.status_code == 200 and filtered.json()["total"] == 1
    empty = client.get("/api/v2/classroom-profiles", params={"class_id": str(fixture_id("class-8a2"))})
    assert empty.status_code == 200 and empty.json()["total"] == 0
    updated = client.put(f"/api/v2/classroom-profiles/{created['id']}",
                         json=_body(expected_revision=1, class_id=str(CLASS_8A1)),
                         headers={"Idempotency-Key": str(uuid4())})
    assert updated.status_code == 200, updated.text
    assert updated.json()["revision"] == 2
    revoked = client.post(f"/api/v2/classroom-profiles/{created['id']}/revoke", json={},
                          headers={"Idempotency-Key": str(uuid4())})
    assert revoked.status_code == 200
    assert revoked.json()["status"] == "REVOKED"


def test_v2_concept_only_recommendation(pg_app):
    client, app, dsn = pg_app
    login(client, "admin")
    assert _publish(client, _body()).status_code == 201
    login(client, "teacher-khtn")
    response = client.post("/api/v2/pedagogical-recommendations", json={"concept_id": CONCEPT},
                           headers={"Idempotency-Key": str(uuid4())})
    assert response.status_code == 200, response.text
    assert response.json()["concept_id"] == CONCEPT
    assert response.json()["curriculum_version"] == CURRICULUM_VERSION
