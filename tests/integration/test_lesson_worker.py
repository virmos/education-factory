import psycopg

from scripts.seed_mvc import fixture_id
from tests.integration._lesson import CLASS_8A1, TENANT, create_plan, generate
from tests.integration.conftest import login


def test_worker_publishes_single_revision(pg_app):
    client, app, dsn = pg_app
    login(client, "teacher-khtn")
    created = create_plan(client)
    result = generate(app)
    assert result["state"] == "READY"
    with psycopg.connect(dsn) as c:
        revisions = c.execute("SELECT count(*) FROM lesson_plan_revisions WHERE plan_id=%s",
                              (created["id"],)).fetchone()[0]
        activities = c.execute("SELECT count(*) FROM learning_activities WHERE plan_id=%s",
                               (created["id"],)).fetchone()[0]
        job = c.execute("SELECT state FROM durable_jobs WHERE id=%s", (created["job_id"],)).fetchone()
    assert revisions == 1
    assert activities == 6
    assert job[0] == "READY"
    assert generate(app) is None


def test_deadline_produces_terminal_failure(pg_app):
    client, app, dsn = pg_app
    login(client, "teacher-khtn")
    created = create_plan(client)
    with psycopg.connect(dsn) as c, c.transaction():
        c.execute("SET LOCAL session_replication_role='replica'")
        c.execute("UPDATE lesson_job_inputs SET deadline_at=now()-interval '1 second' WHERE job_id=%s",
                  (created["job_id"],))
    result = generate(app)
    assert result["state"] == "FAILED"
    assert result["error_code"] == "GENERATION_TIMEOUT"
    plan = client.get(f"/api/v1/lesson-plans/{created['id']}").json()
    assert plan["status"] == "FAILED"
    assert plan["current_revision"] is None


def test_revoked_membership_blocks_worker(pg_app):
    client, app, dsn = pg_app
    login(client, "teacher-khtn")
    created = create_plan(client)
    with psycopg.connect(dsn) as c, c.transaction():
        c.execute("UPDATE memberships SET revoked_at=now() WHERE tenant_id=%s AND user_id=%s AND class_id=%s",
                  (TENANT, fixture_id("school-demo:teacher-khtn"), CLASS_8A1))
    result = generate(app)
    assert result["state"] in {"BLOCKED", "RETRY", "FAILED"}
    assert result["error_code"] != "WORKER_ERROR"
    with psycopg.connect(dsn) as c:
        row = c.execute("SELECT status,current_revision FROM lesson_plans WHERE id=%s",
                        (created["id"],)).fetchone()
    assert row[1] is None

