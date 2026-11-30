import io
import zipfile

import psycopg

from tests.integration._lesson import create_plan, generate
from tests.integration.conftest import login


def _generated(pg_app):
    client, app, dsn = pg_app
    login(client, "teacher-khtn")
    created = create_plan(client)
    assert generate(app)["state"] == "READY"
    return client, app, dsn, created


def _run_export(app):
    from khtn.application.lesson_worker import run_export_once
    from scripts.seed_mvc import fixture_id

    return run_export_once(app.state.db, app.state.settings, fixture_id("school-demo"))


def test_docx_export_roundtrip(pg_app):
    client, app, dsn, created = _generated(pg_app)
    queued = client.post(f"/api/v1/lesson-plans/{created['id']}/exports",
                         json={"revision": 1, "format": "DOCX"}, headers={"Idempotency-Key": "exp-1"})
    assert queued.status_code == 202, queued.text
    job_id = queued.json()["job_id"]
    assert _run_export(app)["state"] == "READY"
    with psycopg.connect(dsn) as c:
        manifest_id, artifact_sha = c.execute(
            "SELECT id,artifact_sha256 FROM lesson_export_manifests WHERE job_id=%s", (job_id,)).fetchone()
    download = client.get(f"/api/v1/lesson-plans/{created['id']}/exports/{manifest_id}/download")
    assert download.status_code == 200, download.text
    data = download.content
    assert data[:2] == b"PK"
    assert download.headers["x-artifact-sha256"] == artifact_sha
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        document = archive.read("word/document.xml").decode()
    assert "Dung dịch 8A" in document
    assert "BẢN NHÁP" in document
    assert "PHỤ LỤC THỰC HIỆN" in document


def test_export_of_missing_revision_denied(pg_app):
    client, app, dsn, created = _generated(pg_app)
    response = client.post(f"/api/v1/lesson-plans/{created['id']}/exports",
                           json={"revision": 9, "format": "DOCX"}, headers={"Idempotency-Key": "exp-bad"})
    assert response.status_code == 404


def test_expired_export_returns_410(pg_app):
    client, app, dsn, created = _generated(pg_app)
    queued = client.post(f"/api/v1/lesson-plans/{created['id']}/exports",
                         json={"revision": 1, "format": "DOCX"}, headers={"Idempotency-Key": "exp-2"})
    job_id = queued.json()["job_id"]
    _run_export(app)
    with psycopg.connect(dsn) as c:
        manifest_id = c.execute("SELECT id FROM lesson_export_manifests WHERE job_id=%s", (job_id,)).fetchone()[0]
    with psycopg.connect(dsn) as c, c.transaction():
        c.execute("SET LOCAL session_replication_role='replica'")
        c.execute("""UPDATE lesson_export_manifests SET created_at=now()-interval '2 hours',
                     expires_at=now()-interval '1 hour' WHERE id=%s""", (manifest_id,))
    response = client.get(f"/api/v1/lesson-plans/{created['id']}/exports/{manifest_id}/download")
    assert response.status_code == 410
