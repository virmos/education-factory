import base64
import copy
import json
import re
import subprocess
import threading
import zipfile
import io
from pathlib import Path
from uuid import UUID, uuid4

import psycopg
from psycopg.rows import dict_row

from khtn.domain import lesson_planner
from khtn.domain.errors import DomainError
from khtn.domain.scope import Principal
from scripts.seed_mvc import fixture_id
from datetime import datetime, timedelta, timezone

from tests.integration._lesson import (
    CLASS_8A1,
    CONCEPT,
    CURRICULUM_VERSION,
    TENANT,
    approved_checks,
    create_plan,
    generate,
    plan_body,
)
from tests.integration.conftest import login

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / "specs/002-lesson-plan-generator/examples"
CONTEXT = json.loads((EXAMPLES / "pre-context.json").read_text())["context"]
VECTORS = json.loads((EXAMPLES / "pre-vectors.json").read_text())["vectors"]
LOGIC_MODULE = ROOT / "web/pre_card_logic.js"


def _profile_body(context=None, valid_days=(1, 10)):
    now = datetime.now(timezone.utc)
    body_context = copy.deepcopy(context or CONTEXT)
    for item in body_context["inventory"]:
        item["verified_at"] = (now - timedelta(days=2)).isoformat()
    return {
        "expected_revision": 0,
        "valid_from": (now - timedelta(days=valid_days[0])).isoformat(),
        "valid_until": (now + timedelta(days=valid_days[1])).isoformat(),
        "school_template_id": None,
        "school_template_revision": None,
        "context": body_context,
    }


def _publish(client, context=None, key=None, expected_revision=0, valid_days=(1, 10)):
    body = _profile_body(context, valid_days)
    body["expected_revision"] = expected_revision
    response = client.put(f"/api/v1/classes/{CLASS_8A1}/classroom-profile", json=body,
                          headers={"Idempotency-Key": key or str(uuid4())})
    assert response.status_code == 201, response.text
    return response.json()


def _recommend(client, key=None, overrides=None):
    body = {"class_id": str(CLASS_8A1), "concept_id": CONCEPT, "curriculum_version": CURRICULUM_VERSION}
    if overrides is not None:
        body["overrides"] = overrides
    return client.post("/api/v2/pedagogical-recommendations", json=body,
                       headers={"Idempotency-Key": key or str(uuid4())})


def _selection(record, choice="PRIMARY"):
    return {"recommendation_id": record["id"], "recommendation_sha256": record["recommendation_sha256"],
            "choice": choice}


def _bound_plan(client, record, choice="PRIMARY", key=None, **overrides):
    body = plan_body(**overrides)
    body["selection"] = _selection(record, choice)
    return client.post("/api/v2/lesson-plans", json=body, headers={"Idempotency-Key": key or str(uuid4())})


def _export(client, plan_id, revision, fmt, key=None):
    return client.post(f"/api/v1/lesson-plans/{plan_id}/exports", json={"revision": revision, "format": fmt},
                       headers={"Idempotency-Key": key or str(uuid4())})


def _run_export(app):
    from khtn.application.lesson_worker import run_export_once

    return run_export_once(app.state.db, app.state.settings, TENANT)


def _principal(subject):
    return Principal(TENANT, fixture_id(f"school-demo:{subject}"), fixture_id(f"account:{subject}"),
                     "unused", "unused", "SYNTHETIC_LOCAL_ONLY")


def _run_node(script):
    result = subprocess.run(["node", "-e", script], cwd=str(ROOT), capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def _card_view(tmp_path, record):
    payload = tmp_path / "record.json"
    payload.write_text(json.dumps(record, ensure_ascii=False))
    script = (
        "const fs=require('fs');"
        f"const L=require({json.dumps(str(LOGIC_MODULE))});"
        f"const rec=JSON.parse(fs.readFileSync({json.dumps(str(payload))},'utf8'));"
        "process.stdout.write(JSON.stringify(L.cardView(rec)));"
    )
    return _run_node(script)


def _epoch_probe():
    script = (
        f"const L=require({json.dumps(str(LOGIC_MODULE))});"
        "const c=L.createController({class_id:'A'});"
        "const out={};"
        "const t1=c.begin('1');c.bump({profile_revision:2});"
        "out.stale_success=c.commitSuccess(t1,{primary:{score:1}}).reason;"
        "out.stale_error=c.commitError(t1,'ERROR').reason;"
        "out.stale_loading=c.commitLoading(t1).reason;"
        "const a1=c.begin('a1');out.aba_epoch_before=c.epoch;c.bump({class_id:'B'});const b=c.begin('b');c.bump({class_id:'A'});"
        "const a2=c.begin('a2');"
        "out.aba_first=c.commitSuccess(a1,{primary:{score:1}}).reason;"
        "out.aba_second=c.commitSuccess(b,{primary:{score:1}}).reason;"
        "out.aba_committed=c.commitSuccess(a2,{primary:{score:1}}).committed;"
        "out.aba_epoch=c.epoch;"
        "const c2=L.createController({class_id:'A'});"
        "const t3=c2.begin('3');c2.commitSuccess(t3,{primary:{score:1}});c2.logout();"
        "out.logout_clears=c2.card===null&&c2.review.revision===null;"
        "out.logout_stale=c2.commitSuccess(t3,{primary:{score:1}}).reason;"
        "process.stdout.write(JSON.stringify(out));"
    )
    return _run_node(script)


def _rebalanced(content):
    updated = copy.deepcopy(content)
    targets = {"ENGAGE": 5, "EXPLORE": 15, "EXPLAIN": 9, "ELABORATE": 9, "EVALUATE": 7}
    for activity in updated["activities"]:
        if activity["setting"] == "IN_CLASS":
            activity["duration_minutes"] = targets[activity["stage"]]
    return updated


def test_pre_card(pg_app, tmp_path):
    client, app, dsn = pg_app
    login(client, "admin")
    _publish(client)
    login(client, "teacher-khtn")
    created = _recommend(client)
    assert created.status_code == 200, created.text
    record = created.json()
    assert record["primary"]["candidate_id"] == "A"
    assert len(record["primary"]["reasons"]) >= 2
    assert record["pruned"] and record["pruned"][0]["candidate_id"] == "F"
    assert record["fallback"]["status"] == "AVAILABLE"
    fallback_context = record["fallback"]["resolved_context"]["context"]
    assert fallback_context["equipment_tier"] != record["resolved_context"]["context"]["equipment_tier"]
    assert record["fallback"]["candidate"]["grouping"]["groups"]

    view = _card_view(tmp_path, record)
    assert view["recommendation_id"] == record["id"]
    assert view["default_score"] == record["primary"]["score"]
    assert view["primary"]["score"] == record["primary"]["score"]
    assert len(view["primary"]["first_two_reasons"]) == 2
    assert view["pruned"] == record["pruned"]
    assert view["plan_b"]["available"] is True
    assert view["plan_b"]["inventory"] == fallback_context["inventory"]
    assert view["plan_b"]["grouping"] == record["fallback"]["candidate"]["grouping"]
    assert view["utility_label"] == "utility"
    assert "confidence" not in json.dumps(view, ensure_ascii=False).lower()

    overridden = _recommend(client, overrides={"equipment_tier": "NO_EQUIPMENT_DIGITAL_ONLY"})
    assert overridden.status_code == 200, overridden.text
    record2 = overridden.json()
    assert record2["id"] != record["id"]
    assert record2["resolved_context"]["overrides"] == {"equipment_tier": "NO_EQUIPMENT_DIGITAL_ONLY"}
    view2 = _card_view(tmp_path, record2)
    assert view2["chips"] == [{"field": "equipment_tier", "value": "NO_EQUIPMENT_DIGITAL_ONLY",
                               "clear_action": "CLEAR_OVERRIDE"}]

    bound = _bound_plan(client, record, "PRIMARY", "w2-pre-card")
    assert bound.status_code == 202, bound.text
    plan_id = bound.json()["id"]
    assert bound.json()["recommendation_id"] == record["id"]
    assert generate(app)["state"] == "READY"
    detail = client.get(f"/api/v1/lesson-plans/{plan_id}").json()
    metadata = detail["content"]["recommendation_metadata"]
    assert metadata["selection"]["recommendation_id"] == record["id"]
    assert metadata["selection"]["recommendation_sha256"] == record["recommendation_sha256"]
    assert metadata["selection"]["choice"] == "PRIMARY"
    assert detail["content"]["schema_version"] == "lesson-content-v2"
    assert detail["initial_recommendation"]["recommendation_sha256"] == record["recommendation_sha256"]
    with psycopg.connect(dsn, row_factory=dict_row) as c:
        jobs = c.execute("SELECT id FROM durable_jobs WHERE kind='LESSON_GENERATE'").fetchall()
        assert len(jobs) == 1
        frozen = c.execute("SELECT frozen_input FROM lesson_job_inputs WHERE job_id=%s",
                           (jobs[0]["id"],)).fetchone()
    assert frozen["frozen_input"]["recommendation"]["recommendation_id"] == record["id"]
    assert frozen["frozen_input"]["recommendation"]["choice"] == "PRIMARY"
    assert frozen["frozen_input"]["recommendation"]["recommendation_sha256"] == record["recommendation_sha256"]

    login(client, "admin")
    offline = next(item["context"] for item in VECTORS if item["id"] == "offline-no-representations")
    _publish(client, context=offline, expected_revision=1)
    login(client, "teacher-khtn")
    unavailable = _recommend(client)
    assert unavailable.status_code == 200, unavailable.text
    record3 = unavailable.json()
    assert record3["primary"]["candidate_id"] == "E"
    assert record3["fallback"]["status"] == "UNAVAILABLE"
    forced = _bound_plan(client, record3, "FALLBACK", "w2-pre-card-fallback")
    assert forced.status_code == 422, forced.text
    assert forced.json()["error"]["code"] == "FALLBACK_UNAVAILABLE"
    view3 = _card_view(tmp_path, record3)
    assert view3["plan_b"]["available"] is False
    assert view3["plan_b"]["control"]["disabled"] is True
    assert view3["plan_b"]["control"]["explanation"]

    source = (ROOT / "web/lesson-plans.js").read_text()
    assert "pre_card_logic" in source
    assert "PreCard.createController" in source
    assert "clearOverride" in source
    assert "initReview" in source
    assert "toggleCheck" in source
    assert "reviewPayload" in source
    assert "controller.capture" in source
    assert "controller.matches" in source
    assert "/projection" in source
    assert "confidence" not in source.lower()
    asset = client.get("/pre_card_logic.js")
    assert asset.status_code == 200 and "createController" in asset.text


def test_context_epoch(pg_app, tmp_path):
    client, app, dsn = pg_app
    probe = _epoch_probe()
    assert probe["stale_success"] == "STALE"
    assert probe["stale_error"] == "STALE"
    assert probe["stale_loading"] == "STALE"
    assert probe["aba_first"] == "STALE"
    assert probe["aba_second"] == "STALE"
    assert probe["aba_committed"] is True
    assert probe["aba_epoch"] - probe["aba_epoch_before"] == 2
    assert probe["logout_clears"] is True
    assert probe["logout_stale"] == "STALE"

    login(client, "admin")
    _publish(client)
    login(client, "teacher-khtn")
    record = _recommend(client).json()
    login(client, "admin")
    _publish(client, expected_revision=1)
    login(client, "teacher-khtn")
    stale = _bound_plan(client, record, "PRIMARY", "w2-epoch-stale")
    assert stale.status_code == 409, stale.text
    assert stale.json()["error"]["code"] == "RECOMMENDATION_STALE"

    record2 = _recommend(client).json()
    with psycopg.connect(dsn) as c, c.transaction():
        c.execute("SET LOCAL session_replication_role='replica'")
        c.execute("""UPDATE pedagogical_recommendations SET created_at=now()-interval '901 seconds',
                     expires_at=now()-interval '1 second' WHERE id=%s""", (UUID(record2["id"]),))
    expired = _bound_plan(client, record2, "PRIMARY", "w2-epoch-expired")
    assert expired.status_code == 409, expired.text
    assert expired.json()["error"]["code"] == "RECOMMENDATION_STALE"

    record3 = _recommend(client).json()
    with psycopg.connect(dsn) as c, c.transaction():
        c.execute("UPDATE memberships SET revoked_at=now() WHERE tenant_id=%s AND user_id=%s AND class_id=%s",
                  (TENANT, fixture_id("school-demo:teacher-khtn"), CLASS_8A1))
    denied = _bound_plan(client, record3, "PRIMARY", "w2-epoch-denied")
    assert denied.status_code in {403, 404}, denied.text
    with psycopg.connect(dsn) as c, c.transaction():
        c.execute("UPDATE memberships SET revoked_at=NULL WHERE tenant_id=%s AND user_id=%s AND class_id=%s",
                  (TENANT, fixture_id("school-demo:teacher-khtn"), CLASS_8A1))

    record4 = _recommend(client).json()
    created = create_plan(client, key="w2-epoch-plan")
    assert generate(app)["state"] == "READY"
    detail = client.get(f"/api/v1/lesson-plans/{created['id']}").json()
    edited = client.put(f"/api/v1/lesson-plans/{created['id']}",
                        json={"expected_revision": 1, "content": _rebalanced(detail["content"])},
                        headers={"Idempotency-Key": "w2-epoch-edit"})
    assert edited.status_code == 200 and edited.json()["revision"] == 2
    with psycopg.connect(dsn) as c:
        before = c.execute("SELECT count(*) FROM durable_jobs WHERE kind='LESSON_GENERATE'").fetchone()[0]
    switched = client.post(f"/api/v2/lesson-plans/{created['id']}/switch-strategy",
                           json={"expected_revision": 1, "selection": _selection(record4, "PRIMARY")},
                           headers={"Idempotency-Key": "w2-epoch-switch"})
    assert switched.status_code == 409, switched.text
    assert switched.json()["error"]["code"] == "VERSION_CONFLICT"
    with psycopg.connect(dsn) as c:
        after = c.execute("SELECT count(*) FROM durable_jobs WHERE kind='LESSON_GENERATE'").fetchone()[0]
        original = c.execute("SELECT state FROM durable_jobs WHERE id=%s", (created["job_id"],)).fetchone()[0]
    assert after == before
    assert original == "READY"


def test_review_checkboxes(pg_app):
    client, app, dsn = pg_app
    login(client, "teacher-khtn")
    created = create_plan(client, key="w2-review")
    assert generate(app)["state"] == "READY"
    plan_id = created["id"]
    detail = client.get(f"/api/v1/lesson-plans/{plan_id}").json()
    checks = approved_checks()

    self_review = client.post(f"/api/v2/lesson-plans/{plan_id}/review",
                              json={"expected_revision": 1, "content_sha256": detail["content_sha256"],
                                    "checks": checks},
                              headers={"Idempotency-Key": "w2-review-self"})
    assert self_review.status_code == 403, self_review.text
    assert self_review.json()["error"]["code"] == "INDEPENDENT_REVIEW_REQUIRED"

    login(client, "lead")
    incomplete = dict(checks)
    incomplete.pop("safety")
    missing = client.post(f"/api/v2/lesson-plans/{plan_id}/review",
                          json={"expected_revision": 1, "content_sha256": detail["content_sha256"],
                                "checks": incomplete},
                          headers={"Idempotency-Key": "w2-review-missing"})
    assert missing.status_code == 422 and missing.json()["error"]["code"] == "REVIEW_CHECKS_INCOMPLETE"
    falsified = dict(checks)
    falsified["pedagogy"] = False
    rejected = client.post(f"/api/v2/lesson-plans/{plan_id}/review",
                           json={"expected_revision": 1, "content_sha256": detail["content_sha256"],
                                 "checks": falsified},
                           headers={"Idempotency-Key": "w2-review-false"})
    assert rejected.status_code == 422 and rejected.json()["error"]["code"] == "REVIEW_CHECKS_INCOMPLETE"
    absent = client.post(f"/api/v2/lesson-plans/{plan_id}/review",
                         json={"expected_revision": 1, "content_sha256": detail["content_sha256"]},
                         headers={"Idempotency-Key": "w2-review-absent"})
    assert absent.status_code == 422 and absent.json()["error"]["code"] == "REVIEW_CHECKS_INCOMPLETE"
    forged = client.post(f"/api/v2/lesson-plans/{plan_id}/review",
                         json={"expected_revision": 1, "content_sha256": detail["content_sha256"],
                               "checks": checks, "reviewer_id": str(fixture_id("school-demo:admin"))},
                         headers={"Idempotency-Key": "w2-review-forged"})
    assert forged.status_code == 422
    stale_hash = client.post(f"/api/v2/lesson-plans/{plan_id}/review",
                             json={"expected_revision": 1, "content_sha256": "f" * 64, "checks": checks},
                             headers={"Idempotency-Key": "w2-review-stale-hash"})
    assert stale_hash.status_code == 409 and stale_hash.json()["error"]["code"] == "REVIEW_REVISION_STALE"
    stale_revision = client.post(f"/api/v2/lesson-plans/{plan_id}/review",
                                 json={"expected_revision": 9, "content_sha256": detail["content_sha256"],
                                       "checks": checks},
                                 headers={"Idempotency-Key": "w2-review-stale-rev"})
    assert stale_revision.status_code == 409 and stale_revision.json()["error"]["code"] == "REVIEW_REVISION_STALE"

    approved = client.post(f"/api/v2/lesson-plans/{plan_id}/review",
                           json={"expected_revision": 1, "content_sha256": detail["content_sha256"],
                                 "checks": checks},
                           headers={"Idempotency-Key": "w2-review-ok"})
    assert approved.status_code == 200, approved.text
    body = approved.json()
    assert body["schema_version"] == "lesson-review-v2"
    assert body["plan_id"] == plan_id and body["revision"] == 1
    assert body["content_sha256"] == detail["content_sha256"]
    assert body["state"] == "APPROVED" and body["review_id"]
    assert body["reviewer_id"] == str(fixture_id("school-demo:lead"))
    assert client.get(f"/api/v1/lesson-plans/{plan_id}").json()["status"] == "APPROVED"
    with psycopg.connect(dsn, row_factory=dict_row) as c:
        row = c.execute("SELECT * FROM lesson_plan_reviews WHERE plan_id=%s AND revision=1",
                        (plan_id,)).fetchone()
    assert str(row["reviewer_id"]) == str(fixture_id("school-demo:lead"))
    assert row["content_sha256"] == detail["content_sha256"]
    assert row["checks"] == checks and row["created_at"] is not None

    login(client, "teacher-khtn")
    with psycopg.connect(dsn) as c, c.transaction():
        c.execute("UPDATE lesson_plans SET status='DRAFT',updated_at=now() WHERE id=%s AND current_revision=1",
                  (plan_id,))
    edited = client.put(f"/api/v1/lesson-plans/{plan_id}",
                        json={"expected_revision": 1, "content": _rebalanced(detail["content"])},
                        headers={"Idempotency-Key": "w2-review-edit"})
    assert edited.status_code == 200 and edited.json()["revision"] == 2
    login(client, "lead")
    with psycopg.connect(dsn) as c:
        before = c.execute("SELECT count(*) FROM lesson_plan_reviews WHERE plan_id=%s", (plan_id,)).fetchone()[0]
    unseen = client.post(f"/api/v2/lesson-plans/{plan_id}/review",
                         json={"expected_revision": 1, "content_sha256": detail["content_sha256"],
                               "checks": checks},
                         headers={"Idempotency-Key": "w2-review-unseen"})
    assert unseen.status_code == 409 and unseen.json()["error"]["code"] == "REVIEW_REVISION_STALE"
    with psycopg.connect(dsn) as c:
        after = c.execute("SELECT count(*) FROM lesson_plan_reviews WHERE plan_id=%s", (plan_id,)).fetchone()[0]
    assert after == before == 1
    history = client.get(f"/api/v1/lesson-plans/{plan_id}").json()["reviews"]
    assert any(item["revision"] == 1 and item["decision"] == "APPROVE" for item in history)
    detail2 = client.get(f"/api/v1/lesson-plans/{plan_id}").json()
    revised = client.post(f"/api/v2/lesson-plans/{plan_id}/review",
                          json={"expected_revision": 2, "content_sha256": detail2["content_sha256"],
                                "checks": checks},
                          headers={"Idempotency-Key": "w2-review-rev2"})
    assert revised.status_code == 200 and revised.json()["revision"] == 2

    login(client, "teacher-khtn")
    race = create_plan(client, key="w2-review-race")
    assert generate(app)["state"] == "READY"
    detail3 = client.get(f"/api/v1/lesson-plans/{race['id']}").json()
    actor = _principal("lead")
    barrier = threading.Barrier(2)
    results = []

    def worker():
        with app.state.db.transaction(actor) as c:
            barrier.wait()
            try:
                results.append(lesson_planner.review_v2(c, actor, UUID(race["id"]), {
                    "expected_revision": 1, "content_sha256": detail3["content_sha256"], "checks": checks}))
            except DomainError as error:
                results.append(error.code)

    threads = [threading.Thread(target=worker) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sum(1 for item in results if isinstance(item, dict)) == 1
    assert results.count("REVIEW_REVISION_STALE") == 1


def test_projection_consumers(pg_app, monkeypatch):
    client, app, dsn = pg_app
    login(client, "admin")
    _publish(client)
    login(client, "teacher-khtn")
    record = _recommend(client).json()
    bound = _bound_plan(client, record, "PRIMARY", "w2-projection")
    assert bound.status_code == 202, bound.text
    plan_id = bound.json()["id"]
    assert generate(app)["state"] == "READY"

    readback = client.get(f"/api/v2/lesson-plans/{plan_id}/projection")
    assert readback.status_code == 200, readback.text
    payload = readback.json()
    assert payload["schema_version"] == "lesson-projection-v2"
    projection = payload["projection"]
    assert set(projection["cv_groups"]) == {"CV1", "CV2", "CV3", "CV4"}
    grouped = [activity_id for group in projection["cv_groups"].values()
               for activity_id in group["activity_ids"]]
    assert sorted(grouped) == sorted(projection["activity_ids"])
    assert len(grouped) == len(set(grouped))
    assert projection["timing"]["total_in_class"] == projection["duration_minutes"]
    assert projection["materials"]
    assert len(projection["activity_ids"]) == len(projection["activities"])
    assert projection["sources"]["kind"] == "PRE"
    assert projection["sources"]["recommendation_id"] == record["id"]
    assert projection["pre_appendix"]["reasons"]

    docx_receipt = _export(client, plan_id, 1, "DOCX", "w2-export-docx")
    assert docx_receipt.status_code == 202, docx_receipt.text
    assert docx_receipt.json()["schema_version"] == "lesson-export-v2"
    assert docx_receipt.json()["projection_sha256"] == payload["projection_sha256"]
    assert docx_receipt.json()["artifact_sha256"] is None
    assert _run_export(app)["state"] == "READY"
    docx_job = docx_receipt.json()["job_id"]
    with psycopg.connect(dsn, row_factory=dict_row) as c:
        docx_manifest = c.execute("SELECT * FROM lesson_export_manifests WHERE job_id=%s",
                                  (docx_job,)).fetchone()
    assert docx_manifest["projection"]["projection_sha256"] == payload["projection_sha256"]
    docx = client.get(f"/api/v1/lesson-plans/{plan_id}/exports/{docx_manifest['id']}/download")
    assert docx.status_code == 200 and docx.content[:2] == b"PK"
    assert docx.headers["x-artifact-sha256"] == docx_manifest["artifact_sha256"]
    with zipfile.ZipFile(io.BytesIO(docx.content)) as archive:
        document = archive.read("word/document.xml").decode()
        docx_projection = json.loads(archive.read("khtn/projection.json"))
    assert "PHỤ LỤC THỰC HIỆN" in document and "PHỤ LỤC PRE" in document
    assert docx_projection == projection

    pdf_receipt = _export(client, plan_id, 1, "PDF", "w2-export-pdf")
    assert pdf_receipt.status_code == 202, pdf_receipt.text
    assert pdf_receipt.json()["format"] == "PDF"
    assert pdf_receipt.json()["projection_sha256"] == payload["projection_sha256"]
    assert _run_export(app)["state"] == "READY"
    pdf_job = pdf_receipt.json()["job_id"]
    with psycopg.connect(dsn, row_factory=dict_row) as c:
        pdf_manifest = c.execute("SELECT * FROM lesson_export_manifests WHERE job_id=%s", (pdf_job,)).fetchone()
    pdf = client.get(f"/api/v1/lesson-plans/{plan_id}/exports/{pdf_manifest['id']}/download")
    assert pdf.status_code == 200 and pdf.content[:5] == b"%PDF-"
    assert pdf.headers["content-type"] == "application/pdf"
    match = re.search(rb"%KHtnProjection ([A-Za-z0-9+/=]+)", pdf.content)
    assert match is not None
    pdf_projection = json.loads(base64.b64decode(match.group(1)))
    assert pdf_projection == projection == docx_projection
    for key in ("activity_ids", "cv_groups", "timing", "materials", "sources", "pre_appendix"):
        assert docx_projection[key] == pdf_projection[key]
    for docx_activity, pdf_activity in zip(docx_projection["activities"], pdf_projection["activities"]):
        assert docx_activity["id"] == pdf_activity["id"]
        assert [tier["tier"] for tier in docx_activity["tiers"]] == [tier["tier"] for tier in pdf_activity["tiers"]]

    docx_bytes = docx.content
    switched = client.post(f"/api/v2/lesson-plans/{plan_id}/switch-strategy",
                           json={"expected_revision": 1, "selection": _selection(record, "FALLBACK")},
                           headers={"Idempotency-Key": "w2-projection-switch"})
    assert switched.status_code == 202, switched.text
    assert generate(app)["state"] == "READY"
    assert client.get(f"/api/v1/lesson-plans/{plan_id}").json()["current_revision"] == 2
    again = client.get(f"/api/v1/lesson-plans/{plan_id}/exports/{docx_manifest['id']}/download")
    assert again.content == docx_bytes

    failed_receipt = _export(client, plan_id, 2, "PDF", "w2-export-pdf-fail")
    assert failed_receipt.status_code == 202, failed_receipt.text
    failed_job = failed_receipt.json()["job_id"]
    from khtn.rendering import lesson_plan as lesson_plan_module

    def unavailable_converter(projection):
        raise RuntimeError("converter unavailable")

    monkeypatch.setattr(lesson_plan_module, "render_pdf", unavailable_converter)
    result = _run_export(app)
    assert result["state"] == "FAILED"
    assert result["error_code"] == "LESSON_CONVERT_FAILED"
    with psycopg.connect(dsn) as c:
        manifest = c.execute("SELECT count(*) FROM lesson_export_manifests WHERE job_id=%s",
                             (failed_job,)).fetchone()[0]
    assert manifest == 0
