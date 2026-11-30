from __future__ import annotations

import contextlib
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from khtn.domain import collaboration
from khtn.domain.errors import DomainError
from khtn.domain.scope import Principal
from khtn.domain.scoring_contract import canonicalize_answer
from khtn.domain.student_submissions import assignment_item_statuses, submission_window
from scripts.seed_mvc import fixture_id
from tests.integration import conftest
from tests.integration._assessment import CLASS_8A1, TENANT, create_assignment, create_question, question_body, submit
from tests.integration.conftest import login
from tests.integration.test_evidence import post as post_v1
from tests.integration.test_import_transactions import commit, preview, trends

ANSWER = "Khối lượng các chất phản ứng bằng khối lượng sản phẩm trong bình kín."
DRAFT_A = "Bản nháp đang viết cho bài tập A"
DRAFT_B = "Bản nháp đang viết cho bài tập B"
STUDENT_A = fixture_id("stu-001")
STUDENT_B = fixture_id("stu-002")


@contextlib.contextmanager
def _pg():
    generator = conftest.pg_app.__wrapped__()
    value = next(generator)
    try:
        yield value
    finally:
        with contextlib.suppress(StopIteration):
            next(generator)


def _fetch(dsn, sql, params=()):
    with psycopg.connect(dsn, row_factory=dict_row) as connection:
        return connection.execute(sql, params).fetchone()


def _fetchall(dsn, sql, params=()):
    with psycopg.connect(dsn, row_factory=dict_row) as connection:
        return connection.execute(sql, params).fetchall()


def _principal(dsn, subject):
    row = _fetch(dsn, "SELECT tenant_id,user_id,id FROM accounts WHERE issuer='local-synthetic' AND subject=%s",
                 (subject,))
    return Principal(row["tenant_id"], row["user_id"], row["id"], "", "", "SYNTHETIC_LOCAL_ONLY")


def _user_id(dsn, subject):
    return _fetch(dsn, "SELECT id FROM users WHERE tenant_id=%s AND legacy_id=%s", (TENANT, subject))["id"]


def _rejected(operation, code, status):
    try:
        operation()
    except DomainError as error:
        assert error.code == code, (error.code, code)
        assert error.status == status, (error.status, status)
        return
    raise AssertionError(f"expected {code}")


def _insert_handoff(dsn, members, state="OPEN"):
    handoff_id = uuid4()
    snapshot = [{"student_id": str(member), "external_id": f"EXT-{index}", "sources": []}
                for index, member in enumerate(members)]
    with psycopg.connect(dsn) as connection:
        connection.execute(
            """INSERT INTO team_assignments(tenant_id,id,class_id,attempt_id,concept_id,query_hash,
                 member_snapshot,requester_id,assignee_id,purpose,due_at,state,version)
               VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,1)""",
            (TENANT, handoff_id, CLASS_8A1, fixture_id("attempt:class-8a1"),
             "KHTN8.CHEM.MASS_CONSERVATION", "0" * 64, Jsonb(snapshot), _user_id(dsn, "teacher-khtn"),
             _user_id(dsn, "teacher-math"), "Kiểm tra nhóm học sinh theo phân công.",
             datetime.now(timezone.utc) + timedelta(days=1), state))
    return handoff_id


def _all_items():
    with _pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        question_ids = []
        for index in range(20):
            response = client.post("/api/v1/questions", json=question_body(title=f"Câu hỏi {index + 1}"),
                                   headers={"Idempotency-Key": f"cm11-all-q{index}"})
            assert response.status_code == 201, response.text
            question_ids.append(response.json()["id"])
        body = {"class_id": str(CLASS_8A1), "title": "Bài kiểm tra 20 câu", "question_ids": question_ids,
                "allow_late_submissions": False}
        created = client.post("/api/v1/assessment/assignments", json=body, headers={"Idempotency-Key": "cm11-all-a"})
        assert created.status_code == 201, created.text
        assignment_id = created.json()["id"]
        login(client, "student-stu-001")
        for index in range(3):
            receipt = submit(client, assignment_id, question_ids[index], ANSWER, key=f"cm11-all-s{index}")
            assert receipt.status_code == 201, receipt.text
        student = _principal(dsn, "student-stu-001")
        with app.state.db.transaction(student) as connection:
            view = assignment_item_statuses(connection, student, assignment_id)
        assert view["total"] == 20
        assert [item["question_id"] for item in view["items"]] == [str(UUID(key)) for key in question_ids]
        assert [item["status"] for item in view["items"]].count("QUEUED") == 3
        assert [item["status"] for item in view["items"]].count("NOT_SUBMITTED") == 17
        assert all(item["submission_id"] for item in view["items"][:3])
        assert all(item["submission_id"] is None for item in view["items"][3:])
        other = _principal(dsn, "student-stu-002")
        with app.state.db.transaction(other) as connection:
            foreign = assignment_item_statuses(connection, other, assignment_id)
        assert [item["status"] for item in foreign["items"]] == ["NOT_SUBMITTED"] * 20
        assert all(item["submission_id"] is None for item in foreign["items"])
        outsider = _principal(dsn, "student-stu-043")
        with app.state.db.transaction(outsider) as connection:
            _rejected(lambda: assignment_item_statuses(connection, outsider, assignment_id), "FORBIDDEN", 403)


def _lost_response():
    with _pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        question = create_question(client, key="cm11-lost-q")
        assignment = create_assignment(client, question["id"], key="cm11-lost-a")
        control_question = create_question(client, key="cm11-lost-q2")
        control_assignment = create_assignment(client, control_question["id"], key="cm11-lost-a2")
        login(client, "student-stu-001")
        first = submit(client, assignment["id"], question["id"], ANSWER, key="cm11-lost-key")
        assert first.status_code == 201, first.text
        submission_id = first.json()["submission_id"]
        replay = submit(client, assignment["id"], question["id"], ANSWER, key="cm11-lost-key")
        assert replay.status_code == 200, replay.text
        assert replay.json()["submission_id"] == submission_id
        assert replay.json()["replayed"] is True
        assert len(_fetchall(dsn, "SELECT id FROM student_submissions WHERE tenant_id=%s AND id=%s",
                             (TENANT, UUID(submission_id)))) == 1
        assert len(_fetchall(dsn, "SELECT id FROM outbox_scoring_intents WHERE tenant_id=%s AND submission_id=%s",
                             (TENANT, UUID(submission_id)))) == 1
        control = submit(client, control_assignment["id"], control_question["id"], ANSWER, key="cm11-lost-control")
        assert control.status_code == 201, control.text
        assert control.json()["submission_id"] != submission_id
        login(client, "student-stu-002")
        reused = submit(client, assignment["id"], question["id"], ANSWER, key="cm11-lost-key")
        assert reused.status_code == 201, reused.text
        assert reused.json()["submission_id"] != submission_id
        reused_row = _fetch(dsn, "SELECT student_id, idempotency_key FROM student_submissions "
                                 "WHERE tenant_id=%s AND id=%s",
                            (TENANT, UUID(reused.json()["submission_id"])))
        original_row = _fetch(dsn, "SELECT student_id, idempotency_key FROM student_submissions "
                                   "WHERE tenant_id=%s AND id=%s", (TENANT, UUID(submission_id)))
        assert reused_row["student_id"] != original_row["student_id"]
        assert reused_row["idempotency_key"] == original_row["idempotency_key"] == "cm11-lost-key"


def _changed_retry():
    with _pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        question = create_question(client, key="cm11-changed-q")
        assignment = create_assignment(client, question["id"], key="cm11-changed-a")
        login(client, "student-stu-001")
        first = submit(client, assignment["id"], question["id"], ANSWER, key="cm11-changed-key")
        assert first.status_code == 201, first.text
        submission_id = first.json()["submission_id"]
        changed = submit(client, assignment["id"], question["id"], ANSWER + " Sửa đổi", key="cm11-changed-key")
        assert changed.status_code == 409, changed.text
        assert changed.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"
        row = _fetch(dsn, "SELECT answer_text FROM student_submissions WHERE tenant_id=%s AND id=%s",
                     (TENANT, UUID(submission_id)))
        assert row["answer_text"] == canonicalize_answer(ANSWER)
        assert len(_fetchall(dsn, "SELECT id FROM student_submissions WHERE tenant_id=%s AND assignment_id=%s",
                             (TENANT, UUID(assignment["id"])))) == 1
        replay = submit(client, assignment["id"], question["id"], ANSWER, key="cm11-changed-key")
        assert replay.status_code == 200
        assert replay.json()["submission_id"] == submission_id


def _actor_switch():
    secret_a = "Bản nháp riêng của học sinh A"
    with _pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        question = create_question(client, key="cm11-actor-q")
        assignment = create_assignment(client, question["id"], key="cm11-actor-a")
        login(client, "student-stu-001")
        saved = client.post(f"/api/v1/assignments/{assignment['id']}/draft",
                            json={"question_id": question["id"], "draft_text": secret_a})
        assert saved.status_code == 200, saved.text
        own = client.get(f"/api/v1/assignments/{assignment['id']}/draft",
                         params={"question_id": question["id"]}).json()
        assert own["character_count"] == len(secret_a)
        login(client, "student-stu-002")
        foreign = client.get(f"/api/v1/assignments/{assignment['id']}/draft",
                             params={"question_id": question["id"]})
        assert foreign.status_code == 200
        assert foreign.json()["character_count"] == 0
        assert secret_a not in (foreign.json().get("draft_text") or "")
        login(client, "student-stu-001")
        restored = client.get(f"/api/v1/assignments/{assignment['id']}/draft",
                              params={"question_id": question["id"]}).json()
        assert restored["draft_text"] == secret_a


def _actual_duration():
    with _pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        measured_question = create_question(client, key="cm11-duration-q1")
        unmeasured_question = create_question(client, key="cm11-duration-q2")
        body = {"class_id": str(CLASS_8A1), "title": "Đo thời lượng làm bài",
                "question_ids": [measured_question["id"], unmeasured_question["id"]],
                "allow_late_submissions": False}
        created = client.post("/api/v1/assessment/assignments", json=body,
                              headers={"Idempotency-Key": "cm11-duration-a"})
        assert created.status_code == 201, created.text
        assignment = created.json()
        login(client, "student-stu-001")
        measured = submit(client, assignment["id"], measured_question["id"], ANSWER,
                          key="cm11-duration-measured", duration=47)
        assert measured.status_code == 201, measured.text
        unmeasured = submit(client, assignment["id"], unmeasured_question["id"], ANSWER,
                            key="cm11-duration-unmeasured", duration=None)
        assert unmeasured.status_code == 201, unmeasured.text
        rows = _fetchall(dsn, """SELECT question_id,response_duration_seconds FROM student_submissions
                                 WHERE tenant_id=%s AND assignment_id=%s""", (TENANT, UUID(assignment["id"])))
        durations = {str(row["question_id"]): row["response_duration_seconds"] for row in rows}
        assert durations[str(UUID(measured_question["id"]))] == 47
        assert durations[str(UUID(unmeasured_question["id"]))] is None
        assert all(value != 30 for value in durations.values())
        status = client.get(f"/api/v1/submissions/{measured.json()['submission_id']}").json()
        assert status["response_duration_seconds"] == 47


def _schedule_close():
    due = datetime(2026, 9, 10, 10, 0, tzinfo=timezone(timedelta(hours=7)))
    assert submission_window(due, False, due - timedelta(seconds=1)) == {"is_late": False, "closed": False}
    assert submission_window(due, False, due) == {"is_late": False, "closed": False}
    assert submission_window(due, False, due + timedelta(seconds=1)) == {"is_late": True, "closed": True}
    assert submission_window(due, True, due + timedelta(seconds=1)) == {"is_late": True, "closed": False}
    assert submission_window(None, False, due + timedelta(days=1)) == {"is_late": False, "closed": False}
    with _pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        question = create_question(client, key="cm11-schedule-q")
        closed = create_assignment(client, question["id"], key="cm11-schedule-a",
                                   due_date=(datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat(),
                                   allow_late_submissions=False)
        control_question = create_question(client, key="cm11-schedule-q2")
        opened = create_assignment(client, control_question["id"], key="cm11-schedule-a2",
                                   due_date=(datetime.now(timezone.utc) + timedelta(hours=1)).isoformat())
        login(client, "student-stu-001")
        denied = submit(client, closed["id"], question["id"], ANSWER, key="cm11-schedule-submit")
        assert denied.status_code == 409, denied.text
        assert denied.json()["error"]["code"] == "ASSIGNMENT_EXPIRED"
        accepted = submit(client, opened["id"], control_question["id"], ANSWER, key="cm11-schedule-control")
        assert accepted.status_code == 201, accepted.text
        assert accepted.json()["is_late"] is False


def _selected_group():
    with _pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        assert commit(client, preview(client)).status_code == 200
        projection = trends(client).json()
        group = next(concept for concept in projection["concepts"] if concept["concept_id"] == "volume")
        selected = list(group["members"][:3])
        payload = {"class_id": projection["class_id"], "attempt_id": projection["attempt_id"],
                   "query_hash": projection["query_hash"], "concept_id": "volume", "student_ids": selected,
                   "assignee_id": str(fixture_id("school-demo:teacher-math")),
                   "due_at": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat(),
                   "purpose": "Kiểm tra nhóm học sinh được chọn."}
        created = post_v1(client, "/assignments", payload)
        assert created.status_code == 200, created.text
        handoff = created.json()
        detail = client.get("/api/v1/assignments/" + handoff["id"]).json()
        assert {member["student_id"] for member in detail["member_snapshot"]} == set(selected)
        assert len(detail["member_snapshot"]) == len(selected)
        rejected = post_v1(client, "/assignments", {**payload, "student_ids": selected + [str(fixture_id("stu-042"))]})
        assert rejected.status_code == 409, rejected.text
        assert rejected.json()["error"]["code"] == "GROUP_MEMBERS"
        after = client.get("/api/v1/assignments/" + handoff["id"]).json()
        assert {member["student_id"] for member in after["member_snapshot"]} == set(selected)


def _late_resubmit():
    with _pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        question = create_question(client, key="cm11-late-q")
        past = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()
        forbidden = create_assignment(client, question["id"], key="cm11-late-a",
                                      due_date=past, allow_late_submissions=False)
        permitted = create_assignment(client, question["id"], key="cm11-late-b",
                                      due_date=past, allow_late_submissions=True)
        login(client, "student-stu-001")
        denied = submit(client, forbidden["id"], question["id"], ANSWER, key="cm11-late-denied")
        assert denied.status_code == 409, denied.text
        assert denied.json()["error"]["code"] == "ASSIGNMENT_EXPIRED"
        allowed = submit(client, permitted["id"], question["id"], ANSWER, key="cm11-late-allowed")
        # Boundary 008 makes the published end exclusive even for the legacy flag.
        assert allowed.status_code == 409, allowed.text
        assert allowed.json()["error"]["code"] == "ASSIGNMENT_EXPIRED"
        rows = _fetchall(dsn, """SELECT id FROM student_submissions WHERE tenant_id=%s AND assignment_id=%s
                                 AND student_id=%s""", (TENANT, UUID(permitted["id"]), STUDENT_A))
        assert rows == []



def _handoff_accept():
    members = [STUDENT_A, STUDENT_B]
    with _pg() as (client, app, dsn):
        handoff_id = _insert_handoff(dsn, members)
        requester = _principal(dsn, "teacher-khtn")
        with app.state.db.transaction(requester) as connection:
            _rejected(lambda: collaboration.transition(connection, requester, handoff_id, 1, "accept", "", []),
                      "ACTION_SCOPE", 403)
        assignee = _principal(dsn, "teacher-math")
        with app.state.db.transaction(assignee) as connection:
            receipt = collaboration.transition(connection, assignee, handoff_id, 1, "accept", "", [])
        assert receipt["state"] == "ACCEPTED" and receipt["version"] == 2
        with app.state.db.transaction(assignee) as connection:
            detail = collaboration.get(connection, assignee, handoff_id)
        assert detail["state"] == "ACCEPTED"
        assert {member["student_id"] for member in detail["member_snapshot"]} == {str(m) for m in members}


def _handoff_decline():
    members = [STUDENT_A, STUDENT_B]
    with _pg() as (client, app, dsn):
        handoff_id = _insert_handoff(dsn, members)
        assignee = _principal(dsn, "teacher-math")
        with app.state.db.transaction(assignee) as connection:
            declined = collaboration.transition(connection, assignee, handoff_id, 1, "decline",
                                                "Chưa sắp xếp được tiết phù hợp.", [])
        assert declined["state"] == "DECLINED" and declined["version"] == 2
        contributions = [{"student_id": str(member), "status": "NOT_OBSERVED", "evidence_ids": [], "note": ""}
                         for member in members]
        with app.state.db.transaction(assignee) as connection:
            _rejected(lambda: collaboration.transition(connection, assignee, handoff_id, 2, "complete", "",
                                                       contributions), "STATE_CONFLICT", 409)
        with app.state.db.transaction(assignee) as connection:
            detail = collaboration.get(connection, assignee, handoff_id)
        assert detail["state"] == "DECLINED" and detail["version"] == 2
        assert detail["contributions"] == []


def _handoff_contribution():
    members = [STUDENT_A, STUDENT_B]
    outsider = fixture_id("stu-042")
    with _pg() as (client, app, dsn):
        handoff_id = _insert_handoff(dsn, members)
        assignee = _principal(dsn, "teacher-math")
        with app.state.db.transaction(assignee) as connection:
            collaboration.transition(connection, assignee, handoff_id, 1, "accept", "", [])
        invalid = [{"student_id": str(STUDENT_A), "status": "NOT_OBSERVED", "evidence_ids": [], "note": ""},
                   {"student_id": str(outsider), "status": "NOT_OBSERVED", "evidence_ids": [], "note": ""}]
        with app.state.db.transaction(assignee) as connection:
            _rejected(lambda: collaboration.transition(connection, assignee, handoff_id, 2, "complete", "",
                                                       invalid), "MEMBER_RESULTS", 422)
        with app.state.db.transaction(assignee) as connection:
            detail = collaboration.get(connection, assignee, handoff_id)
        assert detail["state"] == "ACCEPTED" and detail["version"] == 2 and detail["contributions"] == []
        valid = [{"student_id": str(member), "status": "NOT_OBSERVED", "evidence_ids": [], "note": ""}
                 for member in members]
        with app.state.db.transaction(assignee) as connection:
            completed = collaboration.transition(connection, assignee, handoff_id, 2, "complete", "", valid)
        assert completed["state"] == "COMPLETED" and completed["version"] == 3
        with app.state.db.transaction(assignee) as connection:
            detail = collaboration.get(connection, assignee, handoff_id)
        assert detail["state"] == "COMPLETED"
        assert [result["student_id"] for result in detail["contributions"]] == [str(member) for member in members]


def _assignment_switch_dirty_draft():
    with _pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        question_a = create_question(client, key="cm11-switch-qa")
        question_b = create_question(client, key="cm11-switch-qb")
        assignment_a = create_assignment(client, question_a["id"], key="cm11-switch-a")
        assignment_b = create_assignment(client, question_b["id"], key="cm11-switch-b")
        login(client, "student-stu-001")
        client.post(f"/api/v1/assignments/{assignment_a['id']}/draft",
                    json={"question_id": question_a["id"], "draft_text": DRAFT_A})
        client.post(f"/api/v1/assignments/{assignment_b['id']}/draft",
                    json={"question_id": question_b["id"], "draft_text": DRAFT_B})
        before_b = client.get(f"/api/v1/assignments/{assignment_b['id']}/draft",
                              params={"question_id": question_b["id"]}).json()
        view_a = client.get(f"/api/v1/assignments/{assignment_a['id']}/draft",
                            params={"question_id": question_a["id"]}).json()
        assert view_a["draft_text"] == DRAFT_A and view_a["draft_text"] != DRAFT_B
        client.post(f"/api/v1/assignments/{assignment_a['id']}/draft",
                    json={"question_id": question_a["id"], "draft_text": DRAFT_A + " cập nhật"})
        after_b = client.get(f"/api/v1/assignments/{assignment_b['id']}/draft",
                             params={"question_id": question_b["id"]}).json()
        assert after_b == before_b
        assert after_b["draft_text"] == DRAFT_B
        view_a = client.get(f"/api/v1/assignments/{assignment_a['id']}/draft",
                            params={"question_id": question_a["id"]}).json()
        assert view_a["draft_text"] == DRAFT_A + " cập nhật"


CASES: dict[str, Callable[[], None]] = {
    "all_items": _all_items,
    "lost_response": _lost_response,
    "changed_retry": _changed_retry,
    "actor_switch": _actor_switch,
    "actual_duration": _actual_duration,
    "schedule_close": _schedule_close,
    "selected_group": _selected_group,
    "late_resubmit": _late_resubmit,
    "handoff_accept": _handoff_accept,
    "handoff_decline": _handoff_decline,
    "handoff_contribution": _handoff_contribution,
    "assignment_switch_dirty_draft": _assignment_switch_dirty_draft,
}
