import copy
import hashlib
import json
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID, uuid4

import psycopg
import pytest
from psycopg.types.json import Jsonb

from khtn.application import pedagogical_recommendations
from khtn.domain.errors import DomainError
from khtn.domain.lesson_contracts import canonical_bytes
from khtn.domain.scope import Principal
from scripts.seed_mvc import fixture_id
from tests.integration._lesson import CLASS_8A1, CONCEPT, CURRICULUM_VERSION
from tests.integration.conftest import login

ROOT = Path(__file__).resolve().parents[2]
CONTEXT = json.loads(
    (ROOT / "specs/002-lesson-plan-generator/examples/pre-context.json").read_text()
)["context"]
VECTORS = json.loads(
    (ROOT / "specs/002-lesson-plan-generator/examples/pre-vectors.json").read_text()
)["vectors"]
CLASS_8A2 = fixture_id("class-8a2")
CLASS_CONTROL = fixture_id("class-control")


def _body(**overrides):
    now = datetime.now(timezone.utc)
    context = copy.deepcopy(CONTEXT)
    for item in context["inventory"]:
        item["verified_at"] = (now - timedelta(days=2)).isoformat()
    body = {
        "expected_revision": 0,
        "valid_from": (now - timedelta(days=1)).isoformat(),
        "valid_until": (now + timedelta(days=10)).isoformat(),
        "school_template_id": None,
        "school_template_revision": None,
        "context": context,
    }
    body.update(overrides)
    return body


def _publish(client, class_id=CLASS_8A1, key=None, **overrides):
    response = client.put(f"/api/v1/classes/{class_id}/classroom-profile", json=_body(**overrides),
                          headers={"Idempotency-Key": key or str(uuid4())})
    assert response.status_code == 201, response.text
    return response.json()


def _recommend(client, key=None, **overrides):
    body = {"class_id": str(CLASS_8A1), "concept_id": CONCEPT, "curriculum_version": CURRICULUM_VERSION}
    body.update(overrides)
    return client.post("/api/v1/pedagogical-recommendations", json=body,
                       headers={"Idempotency-Key": key or str(uuid4())})


def _consume(client, recommendation_id, key=None, **body):
    return client.post(f"/api/v1/pedagogical-recommendations/{recommendation_id}/consume", json=body,
                       headers={"Idempotency-Key": key or str(uuid4())})


def _principal(subject="teacher-khtn"):
    return Principal(fixture_id("school-demo"), fixture_id(f"school-demo:{subject}"),
                     fixture_id(f"account:{subject}"), "unused", "unused", "SYNTHETIC_LOCAL_ONLY")


def _assert_sha(record):
    signed = {key: value for key, value in record.items()
              if key not in ("id", "created_at", "expires_at", "recommendation_sha256")}
    assert hashlib.sha256(canonical_bytes(signed)).hexdigest() == record["recommendation_sha256"]


def test_admin_publishes_and_teacher_recommends_design_vector(pg_app):
    client, app, dsn = pg_app
    login(client, "admin")
    profile = _publish(client)
    assert profile["status"] == "VERIFIED" and profile["revision"] == 1
    assert profile["context_sha256"] == hashlib.sha256(canonical_bytes(profile["context"])).hexdigest()
    login(client, "teacher-khtn")
    response = _recommend(client)
    assert response.status_code == 201, response.text
    record = response.json()
    vector = next(item for item in VECTORS if item["id"] == "full32-high-concept")
    assert record["primary"]["candidate_id"] == vector["expected_primary"]["candidate_id"]
    assert record["primary"]["score"] == vector["expected_primary"]["score"]
    assert [len(group["seats"]) for group in record["primary"]["grouping"]["groups"]] == \
        vector["expected_primary"]["group_sizes"]
    assert sorted(item["candidate_id"] for item in record["pruned"]) == \
        sorted(vector["expected_pruned"])
    assert record["resolved_context"]["context_sha256"] == profile["context_sha256"]
    assert record["resolved_context"]["profile_revision"] == 1
    _assert_sha(record)
    fetched = client.get(f"/api/v1/pedagogical-recommendations/{record['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["recommendation_sha256"] == record["recommendation_sha256"]


def test_recommendation_row_matches_reported_sha(pg_app):
    client, app, dsn = pg_app
    login(client, "admin")
    _publish(client)
    login(client, "teacher-khtn")
    record = _recommend(client).json()
    with psycopg.connect(dsn, row_factory=psycopg.rows.dict_row) as c:
        row = c.execute("SELECT * FROM pedagogical_recommendations WHERE id=%s", (UUID(record["id"]),)).fetchone()
    assert row["recommendation_sha256"] == record["recommendation_sha256"]
    assert row["context_sha256"] == record["resolved_context"]["context_sha256"]
    assert row["recommendation"]["recommendation_sha256"] == record["recommendation_sha256"]
    assert row["recommendation"]["fallback"]["pruned"] == record["fallback"]["pruned"]
    assert str(row["profile_revision"]) == str(record["resolved_context"]["profile_revision"])


def test_lost_response_replay_returns_same_profile(pg_app):
    client, app, dsn = pg_app
    login(client, "admin")
    body = _body()
    first = client.put(f"/api/v1/classes/{CLASS_8A1}/classroom-profile", json=body,
                       headers={"Idempotency-Key": "profile-replay"})
    assert first.status_code == 201
    replay = client.put(f"/api/v1/classes/{CLASS_8A1}/classroom-profile", json=body,
                        headers={"Idempotency-Key": "profile-replay"})
    assert replay.status_code == 201
    assert replay.json() == first.json()


def test_lost_response_replay_returns_same_recommendation(pg_app):
    client, app, dsn = pg_app
    login(client, "admin")
    _publish(client)
    login(client, "teacher-khtn")
    body = {"class_id": str(CLASS_8A1), "concept_id": CONCEPT, "curriculum_version": CURRICULUM_VERSION}
    first = client.post("/api/v1/pedagogical-recommendations", json=body, headers={"Idempotency-Key": "rec-replay"})
    assert first.status_code == 201
    replay = client.post("/api/v1/pedagogical-recommendations", json=body, headers={"Idempotency-Key": "rec-replay"})
    assert replay.status_code == 201
    assert replay.json()["id"] == first.json()["id"]
    assert replay.json()["recommendation_sha256"] == first.json()["recommendation_sha256"]


def test_teacher_cannot_publish_profile(pg_app):
    client, app, dsn = pg_app
    login(client, "teacher-khtn")
    denied = client.put(f"/api/v1/classes/{CLASS_8A1}/classroom-profile", json=_body(),
                        headers={"Idempotency-Key": str(uuid4())})
    assert denied.status_code == 403


def test_admin_without_class_membership_denied(pg_app):
    client, app, dsn = pg_app
    login(client, "admin")
    denied = client.put(f"/api/v1/classes/{CLASS_8A2}/classroom-profile", json=_body(),
                        headers={"Idempotency-Key": str(uuid4())})
    assert denied.status_code == 403


def test_lead_with_membership_action_can_publish(pg_app):
    client, app, dsn = pg_app
    login(client, "lead")
    assert _publish(client)["status"] == "VERIFIED"


def test_foreign_class_publish_denied(pg_app):
    client, app, dsn = pg_app
    login(client, "admin")
    denied = client.put(f"/api/v1/classes/{CLASS_CONTROL}/classroom-profile", json=_body(),
                        headers={"Idempotency-Key": str(uuid4())})
    assert denied.status_code == 403


def test_read_only_teacher_cannot_recommend(pg_app):
    client, app, dsn = pg_app
    login(client, "admin")
    _publish(client)
    login(client, "teacher-math")
    response = _recommend(client)
    assert response.status_code == 403, response.text


def test_recommend_requires_verified_profile(pg_app):
    client, app, dsn = pg_app
    login(client, "teacher-khtn")
    missing = _recommend(client)
    assert missing.status_code == 409
    assert missing.json()["error"]["code"] == "PROFILE_REQUIRED"


def test_override_cannot_escalate_capability(pg_app):
    client, app, dsn = pg_app
    login(client, "admin")
    context = _body()["context"]
    context["equipment_tier"] = "TEACHER_DEMO_ONLY"
    _publish(client, context=context)
    login(client, "teacher-khtn")
    response = _recommend(client, overrides={"equipment_tier": "FULL_LAB_KITS"})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "CONTEXT_OVERRIDE_ESCALATION"


def test_context_override_restricts_primary(pg_app):
    client, app, dsn = pg_app
    login(client, "admin")
    _publish(client)
    login(client, "teacher-khtn")
    response = _recommend(client, overrides={"equipment_tier": "NO_EQUIPMENT_DIGITAL_ONLY"})
    assert response.status_code == 201, response.text
    assert response.json()["resolved_context"]["overrides"] == {"equipment_tier": "NO_EQUIPMENT_DIGITAL_ONLY"}
    assert response.json()["primary"]["candidate_id"] != "A"


def test_revoke_endpoint_blocks_consume(pg_app):
    client, app, dsn = pg_app
    login(client, "admin")
    _publish(client)
    _publish(client, key=str(uuid4()), expected_revision=1)
    login(client, "admin")
    revoked = client.post(f"/api/v1/classes/{CLASS_8A1}/classroom-profile/revoke", json={},
                          headers={"Idempotency-Key": str(uuid4())})
    assert revoked.status_code == 200
    assert revoked.json()["status"] == "REVOKED"
    login(client, "teacher-khtn")
    assert _recommend(client).status_code == 409


def test_newer_head_stales_old_card_consume(pg_app):
    client, app, dsn = pg_app
    login(client, "admin")
    _publish(client)
    login(client, "teacher-khtn")
    record = _recommend(client).json()
    assert _consume(client, record["id"]).status_code == 200
    login(client, "admin")
    _publish(client, expected_revision=1)
    login(client, "teacher-khtn")
    stale = _consume(client, record["id"])
    assert stale.status_code == 409
    assert stale.json()["error"]["code"] == "RECOMMENDATION_STALE"


def test_consume_replay_returns_same_receipt(pg_app):
    client, app, dsn = pg_app
    login(client, "admin")
    _publish(client)
    login(client, "teacher-khtn")
    record = _recommend(client).json()
    first = _consume(client, record["id"], key="consume-replay")
    assert first.status_code == 200
    replay = _consume(client, record["id"], key="consume-replay")
    assert replay.status_code == 200
    assert replay.json() == first.json()


def test_cross_actor_consume_denied(pg_app):
    client, app, dsn = pg_app
    login(client, "admin")
    _publish(client)
    login(client, "teacher-khtn")
    record = _recommend(client).json()
    login(client, "teacher-math")
    denied = _consume(client, record["id"])
    assert denied.status_code == 403


def test_concurrent_profile_create_has_one_winner(pg_app):
    client, app, dsn = pg_app
    login(client, "admin")
    actor = _principal("admin")
    barrier = threading.Barrier(2)
    results = []

    def worker():
        with app.state.db.transaction(actor) as c:
            barrier.wait()
            try:
                results.append(pedagogical_recommendations.publish_profile(c, actor, CLASS_8A1, _body(), 0))
            except DomainError as error:
                results.append(error.code)

    threads = [threading.Thread(target=worker) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sum(1 for item in results if isinstance(item, dict)) == 1
    assert results.count("VERSION_CONFLICT") == 1
    with psycopg.connect(dsn) as c:
        count = c.execute("SELECT count(*) FROM classroom_profiles WHERE class_id=%s", (CLASS_8A1,)).fetchone()[0]
    assert count == 1


def test_lesson_plan_projects_initial_recommendation(pg_app):
    client, app, dsn = pg_app
    login(client, "admin")
    _publish(client)
    login(client, "teacher-khtn")
    record = _recommend(client).json()
    plan_id = uuid4()
    with psycopg.connect(dsn) as c:
        c.execute(
            """INSERT INTO lesson_plans(tenant_id,id,class_id,owner_id,status,current_revision,
                 initial_recommendation_id,initial_context,initial_strategy)
               VALUES(%s,%s,%s,%s,'GENERATING',NULL,%s,%s,%s)""",
            (fixture_id("school-demo"), plan_id, CLASS_8A1, fixture_id("school-demo:teacher-khtn"),
             UUID(record["id"]), Jsonb(record["resolved_context"]), record["primary"]["strategy"]))
        c.commit()
    detail = client.get(f"/api/v1/lesson-plans/{plan_id}").json()
    assert detail["initial_recommendation"]["recommendation_sha256"] == record["recommendation_sha256"]
    assert detail["initial_recommendation"]["primary"]["candidate_id"] == record["primary"]["candidate_id"]


def test_recommendation_read_scope(pg_app):
    client, app, dsn = pg_app
    login(client, "admin")
    _publish(client)
    login(client, "teacher-khtn")
    record = _recommend(client).json()
    login(client, "teacher-math")
    denied = client.get(f"/api/v1/pedagogical-recommendations/{record['id']}")
    assert denied.status_code == 403
    login(client, "lead")
    allowed = client.get(f"/api/v1/pedagogical-recommendations/{record['id']}")
    assert allowed.status_code == 200
    assert allowed.json()["recommendation_sha256"] == record["recommendation_sha256"]


def test_internal_draft_packet_denied_outside_synthetic(pg_app):
    client, app, dsn = pg_app
    login(client, "admin")
    _publish(client)
    login(client, "teacher-khtn")
    record = _recommend(client).json()
    actor = _principal()
    with app.state.db.transaction(actor) as c:
        with pytest.raises(DomainError) as error:
            pedagogical_recommendations.consume(c, actor, UUID(record["id"]), synthetic=False)
    assert error.value.code == "RECOMMENDATION_STALE"
