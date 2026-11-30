import json
from pathlib import Path
from uuid import UUID, uuid4

from datetime import datetime, timedelta, timezone

import psycopg
from psycopg.rows import dict_row

from khtn.domain import pedagogy_advisor
from tests.integration._lesson import CLASS_8A1, CONCEPT, CURRICULUM_VERSION, create_plan, generate
from tests.integration.conftest import login

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / "specs/002-lesson-plan-generator/examples"
EXPECTED_SHA256 = "c3e51d3064609ea68ffbd97af6626ea6f21168a30370efc5e801f4d9076f6613"


def _example(name):
    return json.loads((EXAMPLES / name).read_text())


def _metadata(profile, record):
    return {
        "id": UUID(record["id"]),
        "class_id": UUID(record["class_id"]),
        "actor_id": UUID(record["actor_id"]),
        "concept_id": record["concept_id"],
        "curriculum_version": record["curriculum_version"],
        "packet_sha256": record["packet_sha256"],
        "profile_id": UUID(profile["id"]),
        "profile_revision": profile["revision"],
        "profile_context_sha256": profile["context_sha256"],
        "overrides": {},
        "created_at": record["created_at"],
        "expires_at": record["expires_at"],
    }


def test_example_replay():
    profile = _example("pre-context.json")
    annotation = _example("pre-annotation.json")
    frozen = _example("pedagogical-recommendation.json")
    record = pedagogy_advisor.recommend_record(profile["context"], annotation, _metadata(profile, frozen))
    assert record == frozen
    assert record["recommendation_sha256"] == EXPECTED_SHA256
    assert [source["field"] for source in record["resolved_context"]["field_sources"]] == \
        list(profile["context"])
    assert record["fallback"]["pruned"] == frozen["fallback"]["pruned"]
    assert record["fallback"]["unavailable_reason"] is None


def test_product_record_matches_reference_ranking(pg_app):
    client, app, dsn = pg_app
    login(client, "admin")
    now = datetime.now(timezone.utc)
    context = _example("pre-context.json")["context"]
    for item in context["inventory"]:
        item["verified_at"] = (now - timedelta(days=2)).isoformat()
    body = {"expected_revision": 0, "valid_from": (now - timedelta(days=1)).isoformat(),
            "valid_until": (now + timedelta(days=10)).isoformat(), "school_template_id": None,
            "school_template_revision": None, "context": context}
    response = client.put(f"/api/v1/classes/{CLASS_8A1}/classroom-profile", json=body,
                          headers={"Idempotency-Key": str(uuid4())})
    assert response.status_code == 201, response.text
    login(client, "teacher-khtn")
    created = client.post("/api/v1/pedagogical-recommendations",
                          json={"class_id": str(CLASS_8A1), "concept_id": CONCEPT,
                                "curriculum_version": CURRICULUM_VERSION},
                          headers={"Idempotency-Key": str(uuid4())})
    assert created.status_code == 201, created.text
    record = created.json()
    frozen = _example("pedagogical-recommendation.json")
    assert record["primary"] == frozen["primary"]
    assert record["ranked_candidates"] == frozen["ranked_candidates"]
    assert record["pruned"] == frozen["pruned"]
    assert record["fallback"]["status"] == frozen["fallback"]["status"]
    assert record["fallback"]["trigger"] == frozen["fallback"]["trigger"]
    assert record["fallback"]["candidate"] == frozen["fallback"]["candidate"]
    assert record["fallback"]["pruned"] == frozen["fallback"]["pruned"]
    fallback_context = record["fallback"]["resolved_context"]["context"]
    assert fallback_context["equipment_tier"] == frozen["fallback"]["resolved_context"]["context"]["equipment_tier"]
    assert [item["count"] for item in fallback_context["inventory"]] == \
        [item["count"] for item in frozen["fallback"]["resolved_context"]["context"]["inventory"]]


def _publish_profile(client):
    now = datetime.now(timezone.utc)
    context = _example("pre-context.json")["context"]
    for item in context["inventory"]:
        item["verified_at"] = (now - timedelta(days=2)).isoformat()
    body = {"expected_revision": 0, "valid_from": (now - timedelta(days=1)).isoformat(),
            "valid_until": (now + timedelta(days=10)).isoformat(), "school_template_id": None,
            "school_template_revision": None, "context": context}
    response = client.put(f"/api/v1/classes/{CLASS_8A1}/classroom-profile", json=body,
                          headers={"Idempotency-Key": str(uuid4())})
    assert response.status_code == 201, response.text
    return response.json()


def _recommend(client):
    response = client.post("/api/v1/pedagogical-recommendations",
                           json={"class_id": str(CLASS_8A1), "concept_id": CONCEPT,
                                 "curriculum_version": CURRICULUM_VERSION},
                           headers={"Idempotency-Key": str(uuid4())})
    assert response.status_code == 201, response.text
    return response.json()


def _consume(client, recommendation_id, key=None, **body):
    return client.post(f"/api/v2/pedagogical-recommendations/{recommendation_id}/consume", json=body,
                       headers={"Idempotency-Key": key or str(uuid4())})


def _generated_plan(client, app, key):
    created = create_plan(client, key=key)
    assert generate(app)["state"] == "READY"
    return created


def test_consume_binds_plan(pg_app):
    client, app, dsn = pg_app
    login(client, "admin")
    _publish_profile(client)
    login(client, "teacher-khtn")
    plan = _generated_plan(client, app, "pre-bind-plan")
    record = _recommend(client)
    consumed = _consume(client, record["id"], plan_id=str(plan["id"]), choice="PRIMARY")
    assert consumed.status_code == 202, consumed.text
    receipt = consumed.json()
    assert receipt["recommendation_id"] == record["id"]
    assert receipt["choice"] == "PRIMARY"
    assert receipt["state"] == "QUEUED"
    assert generate(app)["state"] == "READY"
    detail = client.get(f"/api/v1/lesson-plans/{plan['id']}").json()
    assert detail["content"]["schema_version"] == "lesson-content-v2"
    metadata = detail["content"]["recommendation_metadata"]
    assert metadata["schema_version"] == "pre-selection-v1"
    assert metadata["selection"]["recommendation_id"] == record["id"]
    assert metadata["selection"]["recommendation_sha256"] == record["recommendation_sha256"]
    assert metadata["selection"]["choice"] == "PRIMARY"
    assert metadata["candidate_id"] == record["primary"]["candidate_id"]
    assert metadata["strategy"] == record["primary"]["strategy"]
    assert metadata["recommendation_record"] == record
    with psycopg.connect(dsn, row_factory=dict_row) as c:
        revision = c.execute(
            """SELECT recommendation_id,content FROM lesson_plan_revisions
               WHERE plan_id=%s ORDER BY revision DESC LIMIT 1""", (plan["id"],)).fetchone()
    assert str(revision["recommendation_id"]) == record["id"]
    assert revision["content"]["recommendation_metadata"]["recommendation_record"] == record


def test_consume_replay_returns_same_job(pg_app):
    client, app, dsn = pg_app
    login(client, "admin")
    _publish_profile(client)
    login(client, "teacher-khtn")
    plan = _generated_plan(client, app, "pre-replay-plan")
    record = _recommend(client)
    first = _consume(client, record["id"], key="consume-bind", plan_id=str(plan["id"]), choice="PRIMARY")
    assert first.status_code == 202
    replay = _consume(client, record["id"], key="consume-bind", plan_id=str(plan["id"]), choice="PRIMARY")
    assert replay.status_code == 202
    assert replay.json() == first.json()


def test_switch_stale_creates_no_job(pg_app):
    client, app, dsn = pg_app
    login(client, "admin")
    _publish_profile(client)
    login(client, "teacher-khtn")
    plan = _generated_plan(client, app, "pre-stale-plan")
    record = _recommend(client)
    login(client, "admin")
    now = datetime.now(timezone.utc)
    updated = client.put(f"/api/v1/classes/{CLASS_8A1}/classroom-profile",
                         json={"expected_revision": 1, "valid_from": (now - timedelta(days=1)).isoformat(),
                               "valid_until": (now + timedelta(days=10)).isoformat(),
                               "school_template_id": None, "school_template_revision": None,
                               "context": _example("pre-context.json")["context"]},
                         headers={"Idempotency-Key": str(uuid4())})
    assert updated.status_code == 201, updated.text
    login(client, "teacher-khtn")
    with psycopg.connect(dsn) as c:
        before = c.execute("SELECT count(*) FROM durable_jobs WHERE kind='LESSON_GENERATE'").fetchone()[0]
    stale = client.post(f"/api/v2/lesson-plans/{plan['id']}/switch-strategy",
                        json={"expected_revision": 1, "selection": {
                            "recommendation_id": record["id"],
                            "recommendation_sha256": record["recommendation_sha256"],
                            "choice": "PRIMARY"}},
                        headers={"Idempotency-Key": str(uuid4())})
    assert stale.status_code == 409, stale.text
    assert stale.json()["error"]["code"] == "RECOMMENDATION_STALE"
    with psycopg.connect(dsn) as c:
        after = c.execute("SELECT count(*) FROM durable_jobs WHERE kind='LESSON_GENERATE'").fetchone()[0]
    assert after == before
