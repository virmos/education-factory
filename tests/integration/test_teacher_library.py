"""Teacher-library runtime contracts; every test uses a disposable school database."""

import base64
from uuid import uuid4
from .conftest import login


def upload(client, text="Density is mass divided by volume.", **extra):
    return client.post(
        "/api/v1/library/documents",
        json={
            "title": "Physics notes",
            "filename": "physics.txt",
            "content_base64": base64.b64encode(text.encode()).decode(),
            **extra,
        },
        headers={"Idempotency-Key": str(uuid4())},
    )


def test_private_upload_is_queued_and_absent_from_other_accounts(pg_app):
    client, app, _ = pg_app
    login(client)
    response = upload(client)
    assert response.status_code == 202, response.text
    document = response.json()
    assert document["state"] == "QUEUED"
    assert client.get("/api/v1/library/documents").json()["items"][0]["id"] == document["id"]
    login(client, "teacher-math")
    assert client.get("/api/v1/library/documents").json()["items"] == []
    assert client.get("/api/v1/library/documents/" + document["id"]).status_code == 404


def process(app, kind="LIBRARY_EXTRACT"):
    from khtn.library.worker import run_once
    from scripts.seed_mvc import fixture_id

    return run_once(app.state.db, app.state.settings, fixture_id("school-demo"), kind)


def test_worker_extracts_exact_anchor_and_rejects_duplicate(pg_app):
    client, app, _ = pg_app
    login(client)
    text = "Density is mass divided by volume.\n\nA solid retains its shape."
    r = upload(client, text)
    assert r.status_code == 202, r.text
    result = process(app)
    assert result and result["state"] == "READY", result
    detail = client.get("/api/v1/library/documents/" + r.json()["id"]).json()
    assert detail["passages"][0]["text"] == text.split("\n\n")[0]
    assert detail["passages"][0]["location"]["paragraph"] == 1
    assert detail["version"]["page_count"] is None
    assert upload(client, text).status_code == 409
    other = upload(client, "An unrelated control source describes a plant.")
    assert other.status_code == 202


def test_empty_document_visible_error_and_retry(pg_app):
    client, app, _ = pg_app
    login(client)
    r = upload(client, "  ")
    assert r.status_code == 202
    result = process(app)
    assert result["error_code"] == "EMPTY_DOCUMENT", result
    detail = client.get("/api/v1/library/documents/" + r.json()["id"]).json()
    assert detail["passages"] == []
    assert detail["version"]["state"] == "BLOCKED"
    assert (
        client.post(
            "/api/v1/library/documents/" + r.json()["id"] + "/retry",
            json={},
            headers={"Idempotency-Key": str(uuid4())},
        ).status_code
        == 202
    )


def generation_body(document, topic="Density"):
    return {
        "selections": [{"document_id": document["id"], "version_id": document["version_id"]}],
        "settings": {"topic": topic, "level": "8", "language": "en", "count": 1},
    }


def mutate(client, path, body, method="post"):
    return getattr(client, method)(path, json=body, headers={"Idempotency-Key": str(uuid4())})


def test_grounded_generation_mapping_review_edits_and_abstention(pg_app):
    client, app, _ = pg_app
    login(client)
    d = upload(client, "Density is the mass divided by the volume of a material.").json()
    assert process(app)["state"] == "READY"
    body = generation_body(d)
    response = mutate(client, "/api/v1/library/generations", body)
    assert response.status_code == 202, response.text
    done = process(app, "LIBRARY_GENERATE")
    assert done["emitted_count"] == 1, done
    qid = done["question_ids"][0]
    path = "/api/v1/library/questions/" + qid
    q = client.get(path).json()
    assert q["state"] == "DRAFT" and q["validation"]["supported"]
    assert (
        mutate(client, path + "/decision", {"expected_revision": 1, "decision": "APPROVE"}).status_code == 409
    )
    assert (
        mutate(client, path + "/decision", {"expected_revision": 1, "decision": "ACCEPT"}).status_code == 200
    )
    assert (
        mutate(client, path + "/decision", {"expected_revision": 2, "decision": "APPROVE"}).status_code == 200
    )
    assert client.get(path).json()["state"] == "APPROVED"
    mapping = {
        **body,
        "existing_question": q["content"]["question"],
        "existing_answer": q["content"]["answer"],
    }
    assert mutate(client, "/api/v1/library/generations", mapping).status_code == 202
    assert process(app, "LIBRARY_MAP")["emitted_count"] == 1
    edited = {**q["content"], "answer": "a completely unrelated answer"}
    result = mutate(client, path, {"expected_revision": 3, "content": edited}, "patch")
    assert result.status_code == 200, result.text
    assert result.json()["state"] == "DRAFT" and not result.json()["validation"]["supported"]
    assert (
        mutate(client, path + "/decision", {"expected_revision": 4, "decision": "ACCEPT"}).status_code == 409
    )
    assert (
        mutate(client, "/api/v1/library/generations", generation_body(d, "photosynthesis")).status_code == 202
    )
    assert process(app, "LIBRARY_GENERATE")["abstained"]
    mapping["existing_answer"] = "fabricated"
    assert mutate(client, "/api/v1/library/generations", mapping).status_code == 202
    assert process(app, "LIBRARY_MAP")["gap"] == "NO_SUPPORTED_MATCH"


def test_queued_source_replacement_and_cross_school_isolation(pg_app):
    client, app, _ = pg_app
    login(client)
    d = upload(client, "Density is the mass divided by the volume of a material.").json()
    process(app)
    job = mutate(client, "/api/v1/library/generations", generation_body(d)).json()
    replaced = upload(
        client,
        "Density is a measurable physical property of matter.",
        replace_document_id=d["id"],
        expected_revision=1,
    )
    assert replaced.status_code == 202, replaced.text
    assert process(app, "LIBRARY_GENERATE")["error_code"] == "SOURCE_UNAVAILABLE"
    login(client, "control-teacher")
    assert client.get("/api/v1/library/documents").json()["items"] == []
    assert client.get("/api/v1/library/documents/" + d["id"]).status_code == 404
    assert client.get("/api/v1/library/jobs/" + job["id"]).status_code == 404


def test_document_edit_invalidates_linked_question_once(pg_app):
    client, app, _ = pg_app
    login(client)
    d = upload(client, "Density is the mass divided by the volume of a material.").json()
    assert process(app)["state"] == "READY"
    generation = mutate(client, "/api/v1/library/generations", generation_body(d))
    assert generation.status_code == 202, generation.text
    done = process(app, "LIBRARY_GENERATE")
    assert done["emitted_count"] == 1, done
    question_id = done["question_ids"][0]
    question_path = "/api/v1/library/questions/" + question_id
    before = client.get(question_path).json()
    assert before["revision"] == 1

    document_path = "/api/v1/library/documents/" + d["id"]
    detail = client.get(document_path).json()
    changed = mutate(client, document_path, change_body(detail, title="Renamed physics notes"), "patch")
    assert changed.status_code == 200, changed.text

    after = client.get(question_path).json()
    assert after["state"] == "STALE"
    assert after["revision"] == 2


def change_body(detail, **changes):
    d = detail["document"]
    return {
        "expected_revision": d["revision"],
        "title": d["title"],
        "metadata": d["metadata"],
        "visibility": d["visibility"],
        "shared_with": d["shared_with"],
        "state": d["state"],
        **changes,
    }


def test_sharing_revocation_queued_and_result_read_and_delete_purge(pg_app):
    client, app, dsn = pg_app
    from scripts.seed_mvc import fixture_id
    import psycopg

    login(client)
    d = upload(client, "Density is the mass divided by the volume of a material.").json()
    process(app)
    path = "/api/v1/library/documents/" + d["id"]
    detail = client.get(path).json()
    assert (
        mutate(
            client,
            path,
            change_body(
                detail, visibility="TEACHERS", shared_with=[str(fixture_id("school-demo:teacher-math"))]
            ),
            "patch",
        ).status_code
        == 200
    )
    login(client, "teacher-math")
    assert client.get(path).status_code == 200
    job = mutate(client, "/api/v1/library/generations", generation_body(d)).json()
    generated = process(app, "LIBRARY_GENERATE")
    assert generated["emitted_count"] == 1, generated
    qpath = "/api/v1/library/questions/" + generated["question_ids"][0]
    assert client.get(qpath).status_code == 200
    assert mutate(client, "/api/v1/library/generations", generation_body(d)).status_code == 202
    login(client)
    detail = client.get(path).json()
    assert (
        mutate(client, path, change_body(detail, visibility="PRIVATE", shared_with=[]), "patch").status_code
        == 200
    )
    assert process(app, "LIBRARY_GENERATE")["error_code"] == "NOT_FOUND"
    login(client, "teacher-math")
    assert client.get(qpath).status_code == 404
    assert client.get("/api/v1/library/jobs/" + job["id"]).status_code == 404
    assert client.get("/api/v1/library/questions").json()["items"] == []
    login(client)
    detail = client.get(path).json()
    assert mutate(client, path, change_body(detail, state="DELETED"), "patch").status_code == 200
    assert client.get(path).status_code == 404
    with psycopg.connect(dsn) as c:
        assert c.execute("SELECT count(*) FROM library_objects").fetchone()[0] == 0
        assert c.execute("SELECT count(*) FROM library_passages").fetchone()[0] == 0
        assert c.execute("SELECT content,citations FROM library_questions").fetchone() == ({}, [])
        assert c.execute("SELECT count(*) FROM library_question_revisions").fetchone()[0] == 0


def test_cancel_retry_worker_failure_and_policy_denial(pg_app, monkeypatch):
    client, app, dsn = pg_app
    import psycopg
    from khtn.library import worker

    login(client)
    d = upload(client).json()
    assert mutate(client, "/api/v1/library/jobs/" + d["job_id"] + "/cancel", {}).status_code == 200
    detail = client.get("/api/v1/library/documents/" + d["id"]).json()
    assert detail["version"]["state"] == "CANCELLED"
    assert mutate(client, "/api/v1/library/documents/" + d["id"] + "/retry", {}).status_code == 202
    original = worker.extract_isolated

    def fail(*args):
        raise RuntimeError("injected transient parser failure")

    monkeypatch.setattr(worker, "extract_isolated", fail)
    result = process(app)
    assert result["state"] == "RETRY"
    monkeypatch.setattr(worker, "extract_isolated", original)
    with psycopg.connect(dsn) as c:
        c.execute("UPDATE durable_jobs SET available_at=now() WHERE state='RETRY'")
    assert process(app)["state"] == "READY"
    body = generation_body(d)
    body["settings"]["provider"] = "external"
    response = mutate(client, "/api/v1/library/generations", body)
    assert response.status_code == 403, response.text


def test_permissions_rechecked_after_extraction_and_lease_fence(pg_app, monkeypatch):
    client, app, dsn = pg_app
    import psycopg
    from khtn.library import worker
    from scripts.seed_mvc import fixture_id

    login(client)
    assert upload(client).status_code == 202
    original = worker.extract_isolated

    def revoke(raw, extension):
        output = original(raw, extension)
        with psycopg.connect(dsn) as c:
            c.execute("UPDATE users SET active=false WHERE id=%s", (fixture_id("school-demo:teacher-khtn"),))
        return output

    monkeypatch.setattr(worker, "extract_isolated", revoke)
    assert process(app)["error_code"] == "SESSION_REVOKED"
    with psycopg.connect(dsn) as c:
        assert c.execute("SELECT count(*) FROM library_passages").fetchone()[0] == 0


def test_pdf_pages_scanned_and_malformed_and_docx_runtime(pg_app):
    from scripts.library_fixtures import text_pdf, notes_docx

    client, app, _ = pg_app
    login(client)
    for filename, raw, expected in [
        ("source.pdf", text_pdf(2), "READY"),
        ("scan.pdf", text_pdf(scanned=True), "OCR_REQUIRED"),
        ("broken.pdf", b"%PDF-1.4 malformed", "MALFORMED_OR_ENCRYPTED_PDF"),
        ("notes.docx", notes_docx(), "READY"),
    ]:
        response = mutate(
            client,
            "/api/v1/library/documents",
            {"title": filename, "filename": filename, "content_base64": base64.b64encode(raw).decode()},
        )
        assert response.status_code == 202, response.text
        result = process(app)
        assert result.get("error_code", result["state"]) == expected, result
        detail = client.get("/api/v1/library/documents/" + response.json()["id"]).json()
        if filename == "source.pdf":
            assert detail["version"]["page_count"] == 2
            assert detail["passages"][1]["location"]["pdf_page"] == 2
            assert detail["passages"][1]["location"]["printed_page"] is None
        if expected != "READY":
            assert detail["passages"] == []


def test_external_provider_failure_retries_and_wrong_citation_rejected(pg_app, monkeypatch):
    import psycopg
    from pydantic import SecretStr
    from scripts.seed_mvc import fixture_id
    from khtn.domain.errors import DomainError
    from khtn.library import provider

    client, app, dsn = pg_app
    login(client)
    d = upload(client).json()
    process(app)
    with psycopg.connect(dsn) as c:
        c.execute(
            "INSERT INTO library_policy(tenant_id,external_ai) VALUES(%s,true)", (fixture_id("school-demo"),)
        )
    app.state.settings.library_provider_url = "https://synthetic.invalid/generate"
    app.state.settings.library_provider_key = SecretStr("synthetic-test-secret-not-real")
    app.state.settings.library_provider_model = "test-model-v1"
    body = generation_body(d)
    body["settings"]["provider"] = "external"

    def offline(*args):
        raise DomainError("PROVIDER_UNAVAILABLE", "Injected outage", 503)

    monkeypatch.setattr(provider, "generate_external", offline)
    job = mutate(client, "/api/v1/library/generations", body)
    assert job.status_code == 202, job.text
    assert process(app, "LIBRARY_GENERATE")["state"] == "RETRY"
    with psycopg.connect(dsn) as c:
        c.execute("UPDATE durable_jobs SET available_at=now() WHERE state='RETRY'")

    def wrong(*args):
        return (
            [
                {
                    "content": {
                        "question": "Complete the sentence: Density is ____.",
                        "answer": "invented",
                        "explanation": "invented",
                    },
                    "citations": [
                        {
                            "passage_id": str(uuid4()),
                            "version_id": d["version_id"],
                            "document_id": d["id"],
                            "excerpt": "invented",
                        }
                    ],
                }
            ],
            None,
            {"input_tokens": 100, "output_tokens": 50},
        )

    monkeypatch.setattr(provider, "generate_external", wrong)
    result = process(app, "LIBRARY_GENERATE")
    assert result["abstained"] and result["gap"] == "CITATION_NOT_FOUND"
    assert client.get("/api/v1/library/questions").json()["items"] == []


def test_source_identity_is_immutable_and_preview_pagination(pg_app):
    import psycopg
    import pytest

    client, app, dsn = pg_app
    login(client)
    d = upload(
        client, "\n\n".join(f"Density is mass divided by volume. Paragraph {i}." for i in range(230))
    ).json()
    process(app)
    path = "/api/v1/library/documents/" + d["id"]
    first = client.get(path).json()
    second = client.get(path + "?offset=200").json()
    assert len(first["passages"]) == 200 and first["next_offset"] == 200
    assert len(second["passages"]) == 30 and second["next_offset"] is None
    cite = second["passages"][-1]["id"]
    assert any(p["id"] == cite for p in client.get(path + "?passage_id=" + cite).json()["passages"])
    with psycopg.connect(dsn) as c:
        with pytest.raises(psycopg.errors.RaiseException):
            c.execute("UPDATE library_versions SET sha256=%s WHERE id=%s", ("0" * 64, d["version_id"]))


def test_indexed_search_filters_selected_passages_and_denies_foreign_private_sources(pg_app):
    client, app, _ = pg_app
    login(client)
    d = upload(client, "Density is mass divided by volume.\n\nDensity helps compare materials.").json()
    process(app)
    detail = client.get("/api/v1/library/documents/" + d["id"]).json()
    body = generation_body(d)
    body["selections"][0]["passage_ids"] = [detail["passages"][1]["id"]]
    found = client.post("/api/v1/library/search", json=body)
    assert found.status_code == 200, found.text
    assert [p["id"] for p in found.json()["items"]] == [detail["passages"][1]["id"]]
    assert found.json()["support_verified"] is False
    body["settings"]["topic"] = "photosynthesis"
    assert client.post("/api/v1/library/search", json=body).json()["items"] == []
    for user in ["teacher-math", "control-teacher"]:
        login(client, user)
        assert client.post("/api/v1/library/search", json=body).status_code == 404


def test_stored_validation_cannot_authorize_fabricated_citation_location(pg_app):
    import psycopg
    from psycopg.types.json import Jsonb

    client, app, dsn = pg_app
    login(client)
    document = upload(client).json()
    assert process(app)["state"] == "READY"
    assert mutate(client, "/api/v1/library/generations", generation_body(document)).status_code == 202
    generated = process(app, "LIBRARY_GENERATE")
    path = "/api/v1/library/questions/" + generated["question_ids"][0]
    original = client.get(path).json()
    assert original["validation"]["supported"]
    original_citations = original["citations"]
    damaged = [{**c, "location": {"pdf_page": 999}} for c in original_citations]
    # Simulate a historical draft accepted by the old verifier, leaving its
    # stored 'supported' result untouched. Current read must reject it.
    with psycopg.connect(dsn) as connection:
        connection.execute(
            "UPDATE library_questions SET citations=%s WHERE id=%s", (Jsonb(damaged), original["id"])
        )
    response = client.get(path)
    assert response.status_code == 409, response.text
    assert response.json()["error"]["code"] == "SOURCE_UNAVAILABLE"
    assert client.get("/api/v1/library/questions").json()["items"] == []
    # Nearest control: same row/settings/content with its real citation.
    with psycopg.connect(dsn) as connection:
        connection.execute(
            "UPDATE library_questions SET citations=%s WHERE id=%s",
            (Jsonb(original_citations), original["id"]),
        )
    restored = client.get(path)
    assert restored.status_code == 200, restored.text
    assert restored.json()["validation"]["supported"]


def test_rolling_teacher_admission_limit_preserves_reads_and_other_teacher(pg_app, monkeypatch):
    from khtn.library import service

    client, app, _ = pg_app
    original_policy = service.policy
    monkeypatch.setattr(
        service,
        "policy",
        lambda c, actor: {
            **original_policy(c, actor),
            "teacher_ingestion_per_minute": 1,
            "school_ingestion_per_minute": 10,
        },
    )
    login(client)
    first = upload(client, "Density first accepted source.")
    assert first.status_code == 202
    second = upload(client, "Density second burst source.")
    assert second.status_code == 429, second.text
    assert second.json()["error"]["code"] == "TEACHER_RATE_LIMIT"
    assert client.get("/api/v1/library/documents/" + first.json()["id"]).status_code == 200
    assert client.get("/api/v1/library/usage").json()["admission"]["items"] == [
        {"workload": "ingestion", "accepted_jobs": 1}
    ]
    login(client, "teacher-math")
    assert client.get("/api/v1/library/usage").json()["admission"]["items"] == []
    assert upload(client, "Independent teacher admission control.").status_code == 202


def test_usage_exposes_queue_wait_percentile_after_worker_claim(pg_app):
    client, app, _ = pg_app
    login(client)
    document = upload(client, "Density queue wait telemetry source.").json()
    assert process(app)["state"] == "READY"
    usage = client.get("/api/v1/library/usage")
    assert usage.status_code == 200, usage.text
    rows = [
        row
        for row in usage.json()["items"]
        if row["kind"] == "LIBRARY_EXTRACT" and row["state"] == "READY"
    ]
    assert rows and rows[0]["queue_wait_p95_ms"] is not None
    assert rows[0]["queue_wait_p95_ms"] >= 0
    assert rows[0]["processing_p95_ms"] is not None
    job = client.get("/api/v1/library/jobs/" + document["job_id"])
    assert job.status_code == 200, job.text
    assert job.json()["metrics"]["queue_wait_ms"] >= 0
    assert job.json()["metrics"]["processing_ms"] >= 0
    assert client.get("/api/v1/library/documents/" + document["id"]).status_code == 200


def test_school_burst_serialization_idempotency_and_window_recovery(pg_app):
    import psycopg
    from concurrent.futures import ThreadPoolExecutor
    from scripts.seed_mvc import fixture_id

    client, app, dsn = pg_app
    login(client)
    with psycopg.connect(dsn) as c:
        c.execute(
            "INSERT INTO library_policy(tenant_id,school_ingestion_per_minute,teacher_ingestion_per_minute) VALUES(%s,3,30)",
            (fixture_id("school-demo"),),
        )
    with ThreadPoolExecutor(max_workers=8) as pool:
        responses = list(pool.map(lambda i: upload(client, f"Burst source {i}."), range(8)))
    assert sum(r.status_code == 202 for r in responses) == 3
    rejected = [r for r in responses if r.status_code != 202]
    assert len(rejected) == 5
    assert all(r.status_code == 429 and r.json()["error"]["code"] == "SCHOOL_RATE_LIMIT" for r in rejected)
    assert all(r.headers["retry-after"] == "60" and r.json()["error"]["retryable"] for r in rejected)
    assert len(client.get("/api/v1/library/documents").json()["items"]) == 3
    login(client, "control-teacher")
    assert upload(client, "Independent school control.").status_code == 202
    login(client)
    # Deterministic expiry; no minute-long sleep or wall-clock flakiness.
    with psycopg.connect(dsn) as c:
        c.execute(
            "UPDATE durable_jobs SET created_at=now()-interval '61 seconds' WHERE tenant_id=%s",
            (fixture_id("school-demo"),),
        )
    body = {
        "title": "After window",
        "filename": "after.txt",
        "content_base64": base64.b64encode(b"Recovered admission source.").decode(),
    }
    key = str(uuid4())
    first = client.post("/api/v1/library/documents", json=body, headers={"Idempotency-Key": key})
    replay = client.post("/api/v1/library/documents", json=body, headers={"Idempotency-Key": key})
    assert first.status_code == replay.status_code == 202
    assert first.json() == replay.json()
    with psycopg.connect(dsn) as c:
        assert (
            c.execute(
                "SELECT count(*) FROM durable_jobs WHERE tenant_id=%s AND created_at>now()-interval '60 seconds'",
                (fixture_id("school-demo"),),
            ).fetchone()[0]
            == 1
        )


def test_generation_mapping_share_rate_window_and_cancel_does_not_refund(pg_app):
    import psycopg
    from scripts.seed_mvc import fixture_id

    client, app, dsn = pg_app
    login(client)
    d = upload(client).json()
    assert process(app)["state"] == "READY"
    with psycopg.connect(dsn) as c:
        c.execute(
            "INSERT INTO library_policy(tenant_id,teacher_generation_per_minute) VALUES(%s,1)",
            (fixture_id("school-demo"),),
        )
    body = generation_body(d)
    queued = mutate(client, "/api/v1/library/generations", body)
    assert queued.status_code == 202
    assert mutate(client, "/api/v1/library/jobs/" + queued.json()["id"] + "/cancel", {}).status_code == 200
    mapping = {**body, "existing_question": "What is density?", "existing_answer": "Mass divided by volume."}
    denied = mutate(client, "/api/v1/library/generations", mapping)
    assert denied.status_code == 429 and denied.json()["error"]["code"] == "TEACHER_RATE_LIMIT"
    # Ingestion uses a separate window and remains available.
    assert upload(client, "A separate permitted upload.").status_code == 202


def test_operator_admission_limits_must_allow_eventual_retry(pg_app):
    import psycopg
    import pytest
    from scripts.seed_mvc import fixture_id

    _, _, dsn = pg_app
    with psycopg.connect(dsn) as c:
        with pytest.raises(psycopg.errors.CheckViolation):
            with c.transaction():
                c.execute(
                    "INSERT INTO library_policy(tenant_id,school_generation_per_minute) VALUES(%s,0)",
                    (fixture_id("school-demo"),),
                )


def test_external_general_question_requires_separate_support_verification(pg_app, monkeypatch):
    import psycopg
    from pydantic import SecretStr
    from scripts.seed_mvc import fixture_id
    from khtn.library import grounding, provider

    client, app, dsn = pg_app
    login(client)
    d = upload(client).json()
    assert process(app)["state"] == "READY"
    with psycopg.connect(dsn) as c:
        c.execute(
            "INSERT INTO library_policy(tenant_id,external_ai,daily_token_limit) VALUES(%s,true,10000000)",
            (fixture_id("school-demo"),),
        )
    app.state.settings.library_provider_url = "https://synthetic.invalid/generate"
    app.state.settings.library_provider_key = SecretStr("synthetic")
    app.state.settings.library_provider_model = "fixture-model"
    calls = []

    def generate(settings, passages, generation, **kwargs):
        candidate = grounding.generate(passages, generation)[0][0]
        candidate["content"] = {
            "question": "How can density be calculated?",
            "answer": "Divide mass by volume.",
            "explanation": "Density is mass divided by volume.",
            "choices": [],
            "additions": "AI-authored paraphrase.",
        }
        return [candidate], None, {"input_tokens": 10, "output_tokens": 10}

    def verify(settings, candidates, passages, generation):
        candidate = candidates[0]
        from khtn.library.semantic import bind_verdict

        calls.append(candidate["content"])
        return [
            bind_verdict(
                candidate,
                generation,
                {
                    "supported": candidate["content"]["answer"] == "Divide mass by volume.",
                    "reason": "MODEL_SUPPORTED"
                    if candidate["content"]["answer"] == "Divide mass by volume."
                    else "NO_SUPPORTED_MATCH",
                    "verifier_model": "fixture-verifier",
                },
            )
        ], {"input_tokens": 10, "output_tokens": 10}

    monkeypatch.setattr(provider, "generate_external", generate)
    monkeypatch.setattr(provider, "verify_external", verify, raising=False)
    body = generation_body(d)
    body["settings"]["provider"] = "external"
    assert mutate(client, "/api/v1/library/generations", body).status_code == 202
    result = process(app, "LIBRARY_GENERATE")
    assert result["emitted_count"] == 1, result
    assert len(calls) == 1
    q = client.get("/api/v1/library/questions/" + result["question_ids"][0]).json()
    assert q["content"]["question"] == "How can density be calculated?"
    assert q["validation"]["supported"] and q["state"] == "DRAFT"
    path = "/api/v1/library/questions/" + q["id"]
    assert (
        mutate(client, path + "/decision", {"expected_revision": 1, "decision": "ACCEPT"}).status_code == 200
    )
    assert (
        mutate(client, path + "/decision", {"expected_revision": 2, "decision": "APPROVE"}).status_code == 200
    )
    edited = {**q["content"], "additions": "Teacher-authored follow-up."}
    response = mutate(client, path, {"expected_revision": 3, "content": edited}, "patch")
    assert response.status_code == 200, response.text
    assert response.json().get("revalidation_job_id"), response.text
    assert not client.get(path).json()["validation"]["supported"]
    assert process(app, "LIBRARY_MAP")["state"] == "READY"
    reviewed = client.get(path).json()
    with psycopg.connect(dsn, row_factory=psycopg.rows.dict_row) as c:
        raw = c.execute("SELECT * FROM library_questions WHERE id=%s", (q["id"],)).fetchone()
    from khtn.library.semantic import fingerprint

    assert reviewed["validation"]["supported"], {
        "stored": raw["validation"],
        "actual": fingerprint(raw["content"], raw["citations"], raw["settings"]),
        "calls": calls,
    }
    assert reviewed["state"] == "DRAFT" and reviewed["mapping_decision"] == "PENDING"

    # Material wrong answer invalidates approval immediately and fails async review.
    wrong = {**edited, "answer": "Multiply mass and volume."}
    response = mutate(client, path, {"expected_revision": 4, "content": wrong}, "patch")
    assert response.json().get("revalidation_job_id"), response.text
    assert (
        mutate(client, path + "/decision", {"expected_revision": 5, "decision": "ACCEPT"}).status_code == 409
    )
    assert process(app, "LIBRARY_MAP")["state"] == "READY"
    assert not client.get(path).json()["validation"]["supported"]
    # A later edit fences out an earlier queued verification result.
    a = mutate(client, path, {"expected_revision": 5, "content": edited}, "patch")
    b = mutate(client, path, {"expected_revision": 6, "content": wrong}, "patch")
    assert a.json().get("revalidation_job_id") and b.json().get("revalidation_job_id")
    assert process(app, "LIBRARY_MAP")["error_code"] == "REVISION_CONFLICT"
    assert process(app, "LIBRARY_MAP")["state"] == "READY"
    assert not client.get(path).json()["validation"]["supported"]

    # Policy denial preserves the edit but reports that no verification was queued.
    with psycopg.connect(dsn) as c:
        c.execute(
            "UPDATE library_policy SET external_ai=false,version=version+1 WHERE tenant_id=%s",
            (fixture_id("school-demo"),),
        )
    denied = mutate(client, path, {"expected_revision": 7, "content": edited}, "patch")
    assert denied.status_code == 200 and not denied.json().get("revalidation_job_id")
    assert client.get(path).json()["validation"]["reason"] == "EXTERNAL_AI_DENIED"
    with psycopg.connect(dsn) as c:
        c.execute(
            "UPDATE library_policy SET external_ai=true,version=version+1 WHERE tenant_id=%s",
            (fixture_id("school-demo"),),
        )
    retry = mutate(client, path, {"expected_revision": 8, "content": edited}, "patch")
    review_job = retry.json()["revalidation_job_id"]
    assert mutate(client, "/api/v1/library/jobs/" + review_job + "/cancel", {}).status_code == 200
    assert client.get(path).json()["validation"]["reason"] == "REVALIDATION_CANCELLED"


def test_regeneration_uses_generation_settings_not_provider_provenance(pg_app):
    client, app, _ = pg_app
    login(client)
    document = upload(client).json()
    assert process(app)["state"] == "READY"
    assert mutate(client, "/api/v1/library/generations", generation_body(document)).status_code == 202
    generated = process(app, "LIBRARY_GENERATE")
    qid = generated["question_ids"][0]
    original = client.get("/api/v1/library/questions/" + qid).json()
    assert original["settings"]["provider_protocol"] == "local"
    response = mutate(client, "/api/v1/library/questions/" + qid + "/regenerate", {})
    assert response.status_code == 202, response.text
    fresh = process(app, "LIBRARY_GENERATE")
    assert fresh["question_ids"][0] != qid
    assert client.get("/api/v1/library/questions/" + qid).json() == original


def test_retention_ledger_scope_immutability_atomic_validation_and_receipt_scrub(pg_app):
    import hashlib
    import json
    import psycopg
    import pytest
    from psycopg.rows import dict_row
    from psycopg.types.json import Jsonb
    from scripts.seed_mvc import fixture_id
    from khtn.library.retention import export_ledger, ledger_bytes, replay_ledger
    from khtn.domain.errors import DomainError

    client, app, dsn = pg_app
    login(client)
    d = upload(client).json()
    process(app)
    mutate(client, "/api/v1/library/generations", generation_body(d))
    qid = process(app, "LIBRARY_GENERATE")["question_ids"][0]
    # Defensive legacy receipt fixture, not a claim current responses contain text.
    with psycopg.connect(dsn) as c:
        c.execute(
            "INSERT INTO idempotency_records(tenant_id,actor_id,operation,key,payload_hash,response) VALUES(%s,%s,'LIBRARY_QUESTION_EDIT','legacy-fixture','fixture',%s)",
            (
                fixture_id("school-demo"),
                fixture_id("school-demo:teacher-khtn"),
                Jsonb({"id": qid, "content": {"question": "legacy source excerpt"}}),
            ),
        )
    path = "/api/v1/library/documents/" + d["id"]
    mutate(client, path, change_body(client.get(path).json(), state="DELETED"), "patch")
    with psycopg.connect(dsn, row_factory=dict_row) as c:
        ledger = export_ledger(c)
        assert len(ledger["events"]) == 1
        assert ledger["event_count"] == 1
        assert ledger["head_event_id"] == ledger["events"][0]["event_id"]
        raw_current = ledger_bytes(ledger)
        with pytest.raises(DomainError) as caught:
            replay_ledger(c, raw_current, hashlib.sha256(raw_current).hexdigest())
        assert caught.value.code == "LEDGER_FRESHNESS_REQUIRED"
        assert c.execute("SELECT response FROM idempotency_records WHERE key='legacy-fixture'").fetchone()[
            "response"
        ] == {"id": qid, "state": "STALE", "source_deleted": True}
        # A malformed later event must not insert the preceding valid event.
        new_event = {**ledger["events"][0], "document_id": str(uuid4())}
        for events in [
            [new_event, {"tenant_id": "bad"}],
            [new_event, new_event],
            [new_event, {**new_event, "document_id": "invalid"}],
        ]:
            raw = ledger_bytes({**ledger, "events": events})
            with pytest.raises(DomainError, match=".") as caught:
                replay_ledger(c, raw, hashlib.sha256(raw).hexdigest(), ledger["head_event_id"])
            assert caught.value.code == "LEDGER_FORMAT"
            assert len(export_ledger(c)["events"]) == 1
        # An event id already used by another document is a conflict even when
        # the incoming document has no tombstone yet; ON CONFLICT must not hide it.
        conflicting = ledger_bytes({**ledger, "events": [new_event]})
        with pytest.raises(DomainError) as caught:
            replay_ledger(c, conflicting, hashlib.sha256(conflicting).hexdigest(), ledger["head_event_id"])
        assert caught.value.code == "LEDGER_EVENT_CONFLICT"
        assert len(export_ledger(c)["events"]) == 1
        # A later conflict must not leave an earlier new event applied either.
        first_new = {
            **new_event,
            "event_id": ledger["head_event_id"] + 1,
            "document_id": str(uuid4()),
        }
        mixed = ledger_bytes(
            {
                **ledger,
                "head_event_id": first_new["event_id"],
                "event_count": 2,
                "events": [first_new, new_event],
            }
        )
        with pytest.raises(DomainError) as caught:
            replay_ledger(c, mixed, hashlib.sha256(mixed).hexdigest(), first_new["event_id"])
        assert caught.value.code == "LEDGER_EVENT_CONFLICT"
        assert len(export_ledger(c)["events"]) == 1
        stale = ledger_bytes({**ledger, "head_event_id": 0, "event_count": 0, "events": []})
        with pytest.raises(DomainError) as caught:
            replay_ledger(c, stale, hashlib.sha256(stale).hexdigest(), ledger["head_event_id"])
        assert caught.value.code == "LEDGER_FRESHNESS_REQUIRED"
        assert len(export_ledger(c)["events"]) == 1
        for root in [None, [], "invalid", {"events": []}]:
            raw = json.dumps(root).encode()
            with pytest.raises(DomainError) as caught:
                replay_ledger(c, raw, hashlib.sha256(raw).hexdigest())
            assert caught.value.code == "LEDGER_FORMAT"
        with pytest.raises(psycopg.Error):
            with c.transaction():
                c.execute("DELETE FROM library_deletions")
        assert len(export_ledger(c)["events"]) == 1
    with psycopg.connect(app.state.settings.database_url.get_secret_value(), row_factory=dict_row) as c:
        c.execute("SELECT set_config('app.tenant_id',%s,true)", (str(fixture_id("school-demo")),))
        assert c.execute("SELECT count(*) n FROM library_deletions").fetchone()["n"] == 1
        with pytest.raises(DomainError) as caught:
            export_ledger(c)
        assert caught.value.code == "LEDGER_OPERATOR_REQUIRED"
        c.execute("SELECT set_config('app.tenant_id',%s,true)", (str(fixture_id("school-control")),))
        assert c.execute("SELECT count(*) n FROM library_deletions").fetchone()["n"] == 0
