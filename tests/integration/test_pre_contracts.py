import copy
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID, uuid4

from scripts.seed_mvc import fixture_id
from tests.integration._lesson import CLASS_8A1, CONCEPT, CURRICULUM_VERSION, create_plan, generate
from tests.integration.conftest import login

ROOT = Path(__file__).resolve().parents[2]
CONTEXT = json.loads(
    (ROOT / "specs/002-lesson-plan-generator/examples/pre-context.json").read_text()
)["context"]
RECOMMENDATION_FIELDS = {"schema_version", "id", "class_id", "actor_id", "concept_id", "curriculum_version",
                         "packet_sha256", "annotation_sha256", "policy_version", "policy_sha256", "weights",
                         "resolved_context", "primary", "ranked_candidates", "pruned", "fallback",
                         "created_at", "expires_at", "recommendation_sha256"}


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


def _recommend(client):
    return client.post("/api/v1/pedagogical-recommendations",
                       json={"class_id": str(CLASS_8A1), "concept_id": CONCEPT,
                             "curriculum_version": CURRICULUM_VERSION},
                       headers={"Idempotency-Key": str(uuid4())})


def _switch(client, plan_id, record, expected_revision, choice, key=None):
    return client.post(f"/api/v2/lesson-plans/{plan_id}/switch-strategy",
                       json={"expected_revision": expected_revision,
                             "selection": {"recommendation_id": record["id"],
                                           "recommendation_sha256": record["recommendation_sha256"],
                                           "choice": choice}},
                       headers={"Idempotency-Key": key or str(uuid4())})


def test_v2_switch_contract(pg_app):
    client, app, dsn = pg_app
    login(client, "admin")
    assert _publish(client, _body()).status_code == 201
    login(client, "teacher-khtn")
    plan = create_plan(client, key="switch-contract-plan")
    assert generate(app)["state"] == "READY"
    record = _recommend(client).json()
    response = _switch(client, plan["id"], record, 1, "PRIMARY", key="switch-contract")
    assert response.status_code == 202, response.text
    receipt = response.json()
    assert set(receipt) == {"id", "plan_id", "state", "created_at"}
    assert receipt["state"] == "QUEUED"
    assert receipt["plan_id"] == plan["id"]
    UUID(receipt["id"])
    datetime.fromisoformat(receipt["created_at"].replace("Z", "+00:00"))
    replay = _switch(client, plan["id"], record, 1, "PRIMARY", key="switch-contract")
    assert replay.status_code == 202
    assert replay.json() == receipt
    forged_hash = copy.deepcopy(record)
    forged_hash["recommendation_sha256"] = "a" * 64
    mismatch = _switch(client, plan["id"], forged_hash, 1, "PRIMARY")
    assert mismatch.status_code == 409, mismatch.text
    assert mismatch.json()["error"]["code"] == "RECOMMENDATION_STALE"
    wrong_revision = _switch(client, plan["id"], record, 5, "PRIMARY")
    assert wrong_revision.status_code == 409
    assert wrong_revision.json()["error"]["code"] == "VERSION_CONFLICT"


def test_v2_switch_stale_card(pg_app):
    client, app, dsn = pg_app
    login(client, "admin")
    assert _publish(client, _body()).status_code == 201
    login(client, "teacher-khtn")
    plan = create_plan(client, key="switch-stale-plan")
    assert generate(app)["state"] == "READY"
    record = _recommend(client).json()
    login(client, "admin")
    updated = client.put(f"/api/v1/classes/{CLASS_8A1}/classroom-profile",
                         json=_body(expected_revision=1),
                         headers={"Idempotency-Key": str(uuid4())})
    assert updated.status_code == 201, updated.text
    login(client, "teacher-khtn")
    stale = _switch(client, plan["id"], record, 1, "PRIMARY")
    assert stale.status_code == 409
    assert stale.json()["error"]["code"] == "RECOMMENDATION_STALE"


def test_v2_contract_matrix(pg_app):
    client, app, dsn = pg_app
    login(client, "admin")
    profile = _publish(client, _body()).json()
    login(client, "teacher-khtn")
    concept_only = client.post("/api/v2/pedagogical-recommendations", json={"concept_id": CONCEPT},
                               headers={"Idempotency-Key": str(uuid4())})
    assert concept_only.status_code == 200, concept_only.text
    assert set(concept_only.json()) == RECOMMENDATION_FIELDS
    pinned = client.post("/api/v2/pedagogical-recommendations",
                         json={"concept_id": CONCEPT, "profile_id": profile["id"],
                               "profile_revision": profile["revision"]},
                         headers={"Idempotency-Key": str(uuid4())})
    assert pinned.status_code == 200, pinned.text
    assert pinned.json()["resolved_context"]["profile_id"] == profile["id"]
    assert client.get(f"/api/v2/pedagogical-recommendations/{concept_only.json()['id']}").status_code == 200
    login(client, "admin")
    listed = client.get("/api/v2/classroom-profiles", params={"class_id": str(CLASS_8A1)})
    assert listed.status_code == 200 and listed.json()["total"] == 1
    missing_class = client.put(f"/api/v2/classroom-profiles/{profile['id']}",
                               json=_body(expected_revision=1),
                               headers={"Idempotency-Key": str(uuid4())})
    assert missing_class.status_code == 422
    updated = client.put(f"/api/v2/classroom-profiles/{profile['id']}",
                         json=_body(expected_revision=1, class_id=str(CLASS_8A1)),
                         headers={"Idempotency-Key": str(uuid4())})
    assert updated.status_code == 200 and updated.json()["revision"] == 2
    wrong_class = client.put(f"/api/v2/classroom-profiles/{profile['id']}",
                             json=_body(expected_revision=2, class_id=str(fixture_id("class-8a2"))),
                             headers={"Idempotency-Key": str(uuid4())})
    assert wrong_class.status_code == 422
