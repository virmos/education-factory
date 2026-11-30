from __future__ import annotations

import contextlib
import json
import subprocess
from collections.abc import Callable
from pathlib import Path
from uuid import UUID

import psycopg
from psycopg.rows import dict_row

from tests.integration import conftest
from tests.integration._assessment import CLASS_8A1, TENANT, create_assignment, create_question, score_now, submit
from tests.integration.conftest import login

ROOT = Path(__file__).resolve().parents[2]
ANSWER = "Khối lượng các chất phản ứng bằng khối lượng sản phẩm trong phản ứng kín."
REASON = "Xác nhận lại điểm theo tiêu chí đã chấm"


@contextlib.contextmanager
def _pg():
    generator = conftest.pg_app.__wrapped__()
    value = next(generator)
    try:
        yield value
    finally:
        with contextlib.suppress(StopIteration):
            next(generator)


def _node(expression, payload):
    script = (
        "const L = await import('./web/teacher_review.mjs');\n"
        "const input = JSON.parse(process.argv[1] || '{}');\n"
        "const out = await (async (L, input) => { " + expression + " })(L, input);\n"
        "process.stdout.write(JSON.stringify(out));\n"
    )
    completed = subprocess.run(['node', '--input-type=module', '-e', script, json.dumps(payload)],
                               cwd=ROOT, capture_output=True, text=True)
    assert completed.returncode == 0, completed.stderr
    return json.loads(completed.stdout)


def _fetch(dsn, sql, params=()):
    with psycopg.connect(dsn, row_factory=dict_row) as connection:
        return connection.execute(sql, params).fetchone()


def _audit_count(dsn, evaluation_id, action):
    return _fetch(dsn, "SELECT count(*) AS total FROM audit_events WHERE tenant_id=%s AND action=%s AND target_id=%s",
                  (TENANT, action, evaluation_id))["total"]


def _scored(pg):
    client, app, dsn = pg
    login(client, "teacher-khtn")
    question = create_question(client, key="cm13-question")
    assignment = create_assignment(client, question["id"], key="cm13-assignment")
    login(client, "student-stu-001")
    submitted = submit(client, assignment["id"], question["id"], ANSWER, key="cm13-submission")
    assert submitted.status_code == 201, submitted.text
    assert score_now(app)["state"] == "SCORED"
    login(client, "teacher-khtn")
    queue = client.get("/api/v1/evaluations/review-queue", params={"class_id": str(CLASS_8A1)}).json()
    assert queue["total"] >= 1
    return queue["items"][0]


def _criteria_values(item):
    return [{"criterion_id": entry["criterion_id"], "awarded_points": float(entry["max_points"])}
            for entry in item["criteria_scores"]]


def _pending_label():
    draft = _node("return L.authorityLabel(input.item);", {"item": {"state": "MODEL_DRAFT"}})
    assert draft["pending"] is True and draft["confirmed"] is False, draft
    assert draft["code"] == "MODEL_DRAFT_PENDING", draft
    assert "NHÁP" in draft["label"] and "CHỜ" in draft["label"], draft
    assert draft["role"] == "status", draft
    review = _node("return L.authorityLabel(input.item);", {"item": {"state": "PENDING_REVIEW", "needs_review": True}})
    assert review["pending"] is True and review["code"] == "PENDING_REVIEW", review
    control = _node("return L.authorityLabel(input.item);", {"item": {"state": "TEACHER_APPROVED"}})
    assert control["pending"] is False and control["confirmed"] is True, control
    assert control["code"] == "TEACHER_CONFIRMED", control


def _criterion_edit():
    criteria = [{"criterion_id": "crit_law", "max_points": 5.0}, {"criterion_id": "crit_apply", "max_points": 5.0}]
    control = _node("return L.buildCriterionOverride(input.criteria, input.awarded, input.reason);",
                    {"criteria": criteria, "awarded": {"crit_law": 5.0, "crit_apply": 4.0}, "reason": REASON})
    assert control["ok"] is True, control
    assert control["total"] == 9.0, control
    assert [entry["awarded_points"] for entry in control["payload"]["criteria_overrides"]] == [5.0, 4.0], control
    assert control["payload"]["override_total_score"] == 9.0, control
    over = _node("return L.buildCriterionOverride(input.criteria, input.awarded, input.reason);",
                 {"criteria": criteria, "awarded": {"crit_law": 9.0, "crit_apply": 4.0}, "reason": REASON})
    assert over["ok"] is False and over["status"] == 422 and over["code"] == "REVIEW_BOUNDS", over
    unknown = _node("return L.buildCriterionOverride(input.criteria, input.awarded, input.reason);",
                    {"criteria": criteria, "awarded": {"crit_law": 5.0, "crit_x": 1.0}, "reason": REASON})
    assert unknown["code"] == "REVIEW_CRITERIA", unknown
    short = _node("return L.buildCriterionOverride(input.criteria, input.awarded, input.reason);",
                  {"criteria": criteria, "awarded": {"crit_law": 5.0, "crit_apply": 4.0}, "reason": "x"})
    assert short["code"] == "REVIEW_REASON", short


def _total_divergence():
    with _pg() as pg:
        client, app, dsn = pg
        item = _scored(pg)
        overrides = _criteria_values(item)
        summed = round(sum(entry["awarded_points"] for entry in overrides), 3)
        before = _fetch(dsn, "SELECT total_score, state FROM student_evaluations WHERE tenant_id=%s AND id=%s",
                        (TENANT, UUID(item["id"])))
        divergent = summed - 1.0
        rejected = client.post(f"/api/v1/evaluations/{item['id']}/override",
                               json={"override_total_score": divergent, "criteria_overrides": overrides, "reason": REASON},
                               headers={"Idempotency-Key": "cm13-divergent"})
        assert rejected.status_code == 422, rejected.text
        assert rejected.json()["error"]["code"] == "REVIEW_SUM", rejected.text
        after = _fetch(dsn, "SELECT total_score, state FROM student_evaluations WHERE tenant_id=%s AND id=%s",
                       (TENANT, UUID(item["id"])))
        assert float(after["total_score"]) == float(before["total_score"]), after
        assert after["state"] == before["state"], after
        assert _audit_count(dsn, item["id"], "SCORE_OVERRIDE") == 0
        control = client.post(f"/api/v1/evaluations/{item['id']}/override",
                              json={"override_total_score": summed, "criteria_overrides": overrides, "reason": REASON},
                              headers={"Idempotency-Key": "cm13-matching"})
        assert control.status_code == 200, control.text
        assert control.json()["state"] == "TEACHER_APPROVED", control.text
        assert control.json()["total_score"] == summed, control.text
        assert _audit_count(dsn, item["id"], "SCORE_OVERRIDE") == 1


def _foreign_actor():
    with _pg() as pg:
        client, app, dsn = pg
        item = _scored(pg)
        before = _fetch(dsn, "SELECT state FROM student_evaluations WHERE tenant_id=%s AND id=%s",
                        (TENANT, UUID(item["id"])))
        login(client, "student-stu-001")
        rejected = client.post("/api/v1/evaluations/batch-approve",
                               json={"class_id": str(CLASS_8A1), "evaluation_ids": [item["id"]]},
                               headers={"Idempotency-Key": "cm13-foreign"})
        assert rejected.status_code == 403, rejected.text
        assert rejected.json()["error"]["code"] == "FORBIDDEN", rejected.text
        assert _audit_count(dsn, item["id"], "SCORE_APPROVE") == 0
        after = _fetch(dsn, "SELECT state FROM student_evaluations WHERE tenant_id=%s AND id=%s",
                       (TENANT, UUID(item["id"])))
        assert after["state"] == before["state"], after
        login(client, "teacher-khtn")
        control = client.post("/api/v1/evaluations/batch-approve",
                              json={"class_id": str(CLASS_8A1), "evaluation_ids": [item["id"]]},
                              headers={"Idempotency-Key": "cm13-scoped"})
        assert control.status_code == 200, control.text
        assert control.json()["approved"] == 1, control.text
        assert _audit_count(dsn, item["id"], "SCORE_APPROVE") == 1


def _late_response():
    scope = _node("const fence = L.createResponseFence(); const first = fence.begin();"
                  "const second = fence.begin();"
                  "return { first: fence.commit(first, 'a'), second: fence.commit(second, 'b') };", {})
    assert scope["first"] == {"applied": False, "reason": "LATE_RESPONSE_CANCELLED"}, scope
    assert scope["second"] == {"applied": True, "value": "b"}, scope
    control = _node("const fence = L.createResponseFence(); const token = fence.begin();"
                    "return fence.commit(token, 'current');", {})
    assert control == {"applied": True, "value": "current"}, control


CASES: dict[str, Callable[[], None]] = {
    "pending_label": _pending_label,
    "criterion_edit": _criterion_edit,
    "total_divergence": _total_divergence,
    "foreign_actor": _foreign_actor,
    "late_response": _late_response,
}
