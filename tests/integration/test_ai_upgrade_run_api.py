import json

import httpx
import psycopg

from tests.integration.test_ai_upgrade_receipts import POLICY, TENANT
from tests.integration._assessment import create_question, create_assignment, submit, question_body
from tests.unit.test_ai_upgrade_authoring import semantic_rubric
from tests.integration.conftest import login
from tests.unit.test_ai_upgrade_proposals import proposed
from khtn.application.scoring_worker import run_proposal_once


def test_run_admission_worker_readback_and_idempotency(pg_app, tmp_path, monkeypatch):
    client, app, dsn = pg_app
    app.state.settings = app.state.settings.model_copy(update={"assessment_proposal_scoring_enabled": True})
    login(client)
    question_input = question_body()
    r = semantic_rubric()
    manual = r["criteria"][1]
    manual["evaluator_kind"] = "HUMAN_ONLY"
    manual.pop("score_basis")
    manual.pop("score_levels")
    question_input["rubric"] = r
    question = create_question(client, question_input)
    assignment = create_assignment(client, question["id"])
    login(client, "student-stu-001")
    submitted = submit(
        client, assignment["id"], question["id"], "Khối lượng các chất được bảo toàn trong bình kín."
    )
    assert submitted.status_code == 201, submitted.text
    sid = submitted.json()["submission_id"]
    from khtn.worker import run_scoring_once

    legacy = run_scoring_once(app.state.db, app.state.settings, TENANT)
    assert legacy["state"] == "PROPOSAL_REQUIRED"
    from tests.integration.test_ai_upgrade_receipts import actor

    with app.state.db.transaction(actor()) as c:
        assert (
            c.execute(
                "SELECT count(*) AS n FROM student_evaluations WHERE submission_id=%s", (sid,)
            ).fetchone()["n"]
            == 0
        )
    app.state.settings = app.state.settings.model_copy(update={"assessment_proposal_scoring_enabled": False})
    login(client)
    body = {"submission_id": sid, "expected_answer_revision": sid}
    headers = {"Idempotency-Key": "proposal-command"}
    denied = client.post("/api/v2/assessment-proposal-runs", json=body, headers=headers)
    assert denied.status_code == 403
    assert denied.json()["error"]["code"] == "SCORING_PROPOSALS_DISABLED"
    app.state.settings = app.state.settings.model_copy(
        update={
            "assessment_proposal_scoring_enabled": True,
            "assessment_model_scoring_enabled": True,
            "library_provider_url": "https://fixture.invalid",
            "library_provider_model": POLICY["model_id"],
        }
    )
    first = client.post("/api/v2/assessment-proposal-runs", json=body, headers=headers)
    assert first.status_code == 202, first.text
    run = first.json()
    assert run["state"] == "QUEUED"
    listing = client.get('/api/v2/assessment-proposal-runs', params={'class_id': assignment['class_id']})
    assert listing.status_code == 200, listing.text
    assert [row['run_id'] for row in listing.json()['items']] == [run['run_id']]
    assert listing.json()['has_more'] is False
    assert client.get('/api/v2/assessment-proposal-runs', params={'class_id': assignment['class_id'], 'limit': 51}).status_code == 422
    assert client.post("/api/v2/assessment-proposal-runs", json=body, headers=headers).json() == run
    mismatch = client.post(
        "/api/v2/assessment-proposal-runs",
        json=dict(body, expected_answer_revision="changed"),
        headers=headers,
    )
    assert mismatch.status_code == 409
    assert client.get("/api/v2/assessment-proposal-runs/" + run["run_id"]).json()["criteria"] == []

    def provider(request):
        task = json.loads(json.loads(request.content)["messages"][1]["content"])
        assert task["assigned_criterion_ids"] == ["crit_law"]
        assert task["rubric"]["schema_version"] == "persisted-criterion-v3"
        return httpx.Response(
            200,
            json={
                "model": POLICY["model_id"],
                "usage": {"prompt_tokens": 10, "completion_tokens": 3},
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {"content": json.dumps({"proposals": [proposed("crit_law")]})},
                    }
                ],
            },
        )

    result = run_proposal_once(
        app.state.db, app.state.settings, TENANT, transport=httpx.MockTransport(provider)
    )
    assert result["state"] == "READY"
    response = client.get("/api/v2/assessment-proposal-runs/" + run["run_id"])
    assert response.status_code == 200
    view = response.json()
    assert view["state"] == "INCOMPLETE"
    assert view["known_ticks"] == 500 and view["total_ticks"] is None
    assert [c["proposed_ticks"] for c in view["criteria"]] == [500, None]
    assert view["attempts"][0]["input_tokens"] == 10
    assert "response" not in view["attempts"][0]
    assert "choices" not in response.text
    assert view["authoritative"] is False
    assert view['submission_id'] == sid
    assert view['answer'] == 'Khối lượng các chất được bảo toàn trong bình kín.'
    assert view["validator_version"] == "criterion-validation-v1"
    assert view["evidence_refs"]["answer-1"]["kind"] == "ANSWER_SPAN"
    assert view["findings"] == []
    (tmp_path / "api-readback.json").write_text(json.dumps(view, indent=2, ensure_ascii=False))
    decision = {
        'expected_packet_sha256': view['packet_sha256'], 'expected_revision': 0,
        'reason': 'Đã đọc và kiểm tra từng tiêu chí.', 'feedback': 'Giải thích đúng; cần bổ sung phần vận dụng.',
        'criteria': [
            {'criterion_id': 'crit_law', 'score_ticks': 500, 'evidence_action': 'GROUNDED',
             'evidence_quote': view['answer'], 'reasoning': 'Đã nêu được bảo toàn trong bình kín.'},
            {'criterion_id': 'crit_apply', 'score_ticks': 0, 'evidence_action': 'UNAVAILABLE',
             'reasoning': 'Chưa có nội dung vận dụng trong bài làm.'},
        ],
    }
    decision_path = '/api/v2/assessment-proposal-runs/' + run['run_id'] + '/decision'
    incomplete = dict(decision, criteria=decision['criteria'][:1])
    rejected = client.post(decision_path, json=incomplete, headers={'Idempotency-Key': 'incomplete'})
    assert rejected.status_code == 422, rejected.text
    from khtn.domain import evidence_events
    append = evidence_events.append_authority

    def interrupted(*args, **kwargs):
        append(*args, **kwargs)
        raise RuntimeError('injected interruption after authority write')

    with monkeypatch.context() as patch:
        patch.setattr(evidence_events, 'append_authority', interrupted)
        failed = client.post(decision_path, json=decision, headers={'Idempotency-Key': 'teacher-decision'})
        assert failed.status_code == 500
    with app.state.db.transaction(actor()) as c:
        assert c.execute('SELECT count(*) AS n FROM student_evaluations WHERE submission_id=%s', (sid,)).fetchone()['n'] == 0
        assert c.execute('SELECT count(*) AS n FROM evaluation_evidence_events WHERE submission_id=%s', (sid,)).fetchone()['n'] == 0
    approved = client.post(decision_path, json=decision, headers={'Idempotency-Key': 'teacher-decision'})
    assert approved.status_code == 200, approved.text
    receipt = approved.json()
    assert receipt['state'] == 'TEACHER_APPROVED' and receipt['total_score'] == 5
    assert receipt['evidence_revision'] == 1
    current = client.get('/api/v2/assessment-proposal-runs/' + run['run_id']).json()
    assert current['current_decision']['revision'] == 1
    assert current['current_decision']['total_score'] == 5
    assert current['current_decision']['criteria'][1]['awarded_points'] == 0
    assert current['total_ticks'] is None  # The original incomplete proposal is preserved.
    assert client.post(decision_path, json=decision, headers={'Idempotency-Key': 'teacher-decision'}).json() == receipt
    stale = client.post(decision_path, json=decision, headers={'Idempotency-Key': 'stale-decision'})
    assert stale.status_code == 409
    assert stale.json()['error']['code'] == 'DECISION_REVISION_CONFLICT'
    with app.state.db.transaction(actor()) as c:
        assert c.execute('SELECT count(*) AS n FROM evaluation_evidence_events WHERE evaluation_id=%s',
                         (receipt['evaluation_id'],)).fetchone()['n'] == 1
        assert c.execute('SELECT count(*) AS n FROM evaluation_projection_outbox WHERE evaluation_id=%s',
                         (receipt['evaluation_id'],)).fetchone()['n'] == 1
    (tmp_path / 'decision-readback.json').write_text(json.dumps(receipt, indent=2))
    login(client, 'student-stu-001')
    learner = client.get('/api/v1/submissions/' + sid)
    assert learner.status_code == 200, learner.text
    assert learner.json()['evaluation']['total_score'] == 5
    login(client)
    # Replaying a cached command still requires current permission.
    from tests.integration.test_ai_upgrade_receipts import actor

    with psycopg.connect(dsn) as c:
        c.execute(
            "UPDATE memberships SET revoked_at=now() WHERE tenant_id=%s AND user_id=%s",
            (TENANT, actor().user_id),
        )
    assert client.post("/api/v2/assessment-proposal-runs", json=body, headers=headers).status_code in (
        403,
        404,
    )
    assert client.get("/api/v2/assessment-proposal-runs/" + run["run_id"]).status_code in (403, 404)
    assert client.get('/api/v2/assessment-proposal-runs', params={'class_id': assignment['class_id']}).status_code in (403, 404)
    assert client.post(decision_path, json=decision, headers={'Idempotency-Key': 'teacher-decision'}).status_code in (403, 404)
    login(client, "student-stu-001")
    assert client.get("/api/v2/assessment-proposal-runs/" + run["run_id"]).status_code == 403
    assert client.get('/api/v2/assessment-proposal-runs', params={'class_id': assignment['class_id']}).status_code == 403
    login(client, "unassigned")
    assert client.get("/api/v2/assessment-proposal-runs/" + run["run_id"]).status_code in (403, 404)
