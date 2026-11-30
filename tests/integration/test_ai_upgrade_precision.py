"""Published tick precision must agree with student and authority projections."""
import json
import csv
import io
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import UUID, uuid4
from decimal import Decimal

import httpx

from khtn.worker import run_scoring_once
from khtn.application.scoring_worker import run_proposal_once
from tests.integration._assessment import question_body, create_question, create_assignment, submit
from tests.integration.conftest import login
from tests.integration.test_ai_upgrade_receipts import actor, TENANT, POLICY
from tests.unit.test_ai_upgrade_authoring import semantic_rubric
from tests.unit.test_ai_upgrade_proposals import proposed


def test_published_precision(pg_app, tmp_path):
    client, app, _ = pg_app
    app.state.settings = app.state.settings.model_copy(update={
        'assessment_proposal_scoring_enabled': True, 'assessment_model_scoring_enabled': True,
        'library_provider_url': 'https://fixture.invalid', 'library_provider_model': POLICY['model_id']})
    login(client)
    body = question_body()
    r = semantic_rubric()
    r['criteria'] = r['criteria'][:1]
    r['tick_scale'] = 1000
    c = r['criteria'][0]
    c.update(tick_scale=1000, maximum_ticks=5000)
    c['score_levels'][1]['ticks'] = 5000
    c['score_levels'].append({'id': 'partial', 'ticks': 3333, 'description': 'Đáp ứng một phần', 'evidence_condition': 'SUPPORT'})
    body['rubric'] = r
    q = create_question(client, body)
    a = create_assignment(client, q['id'])
    login(client, 'student-stu-001')
    answer = 'Khối lượng được bảo toàn trong bình kín.'
    submitted = submit(client, a['id'], q['id'], answer)
    assert submitted.status_code == 201
    sid = submitted.json()['submission_id']
    job = run_scoring_once(app.state.db, app.state.settings, TENANT)

    def provider(request):
        return httpx.Response(200, json={'model': POLICY['model_id'], 'choices': [{
            'finish_reason': 'stop', 'message': {'content': json.dumps({'proposals': [proposed(c['id'])]})}}]})

    assert run_proposal_once(app.state.db, app.state.settings, TENANT, transport=httpx.MockTransport(provider))['state'] == 'READY'
    login(client)
    path = '/api/v2/assessment-proposal-runs/' + job['run_id']
    view = client.get(path).json()
    result = client.post(path + '/decision', json={
        'expected_packet_sha256': view['packet_sha256'], 'expected_revision': 0,
        'reason': 'Đã kiểm tra mức đạt một phần.', 'feedback': 'Cần bổ sung giải thích về hệ kín.',
        'criteria': [{'criterion_id': c['id'], 'score_ticks': 3333, 'evidence_action': 'GROUNDED',
                      'evidence_quote': answer, 'reasoning': 'Mức đạt một phần theo tiêu chí đã chốt.'}],
    }, headers={'Idempotency-Key': 'precise-decision'})
    assert result.status_code == 200, result.text
    assert result.json()['total_score'] == 3.333
    decision_body = json.loads(result.request.content)
    receipt = result.json()
    with app.state.db.transaction(actor()) as connection:
        row = connection.execute('SELECT total_score,criteria_scores FROM student_evaluations WHERE submission_id=%s', (sid,)).fetchone()
        assert row['total_score'] == Decimal('3.333'), row
        assert row['criteria_scores'][0]['proposed_ticks'] == 3333
        event = connection.execute('SELECT criterion_decisions FROM evaluation_evidence_events WHERE submission_id=%s', (sid,)).fetchone()
        assert event['criterion_decisions'][0]['awarded_points'] == 3.333
        provenance = event['criterion_decisions'][0]['proposal_provenance']
        assert provenance['run_id'] == job['run_id']
        assert provenance['packet_sha256'] == view['packet_sha256']
        assert provenance['validator_version'] == view['validator_version']
        assert provenance['attempt_id'] == view['attempts'][0]['id']
        original_decision = event['criterion_decisions'][0]
    login(client, 'student-stu-001')
    learner = client.get('/api/v1/submissions/' + sid).json()
    assert learner['evaluation']['total_score'] == 3.333
    (tmp_path / 'precision.json').write_text(json.dumps(learner, ensure_ascii=False, indent=2))
    login(client)
    from khtn.application.exports import run_feedback_once
    bundle_body = {'class_id': a['class_id'], 'assignment_id': a['id'], 'format': 'csv', 'audience': 'STUDENT',
                   'selections': [{'evaluation_id': receipt['evaluation_id'], 'authority_revision': 1}]}
    created = client.post('/api/v1/feedback-exports', json=bundle_body, headers={'Idempotency-Key': 'precision-export'})
    assert created.status_code == 202, created.text
    assert run_feedback_once(app.state.db, app.state.settings, TENANT)['state'] == 'READY'
    download_path = '/api/v1/feedback-exports/' + created.json()['id'] + '/download'
    download = client.get(download_path)
    assert download.status_code == 200, download.text
    rows = list(csv.DictReader(io.StringIO(download.content.decode('utf-8-sig'))))
    assert len(rows) == 1, rows
    assert rows[0]['awarded_ticks'] == '3.333'  # Legacy column carries points.
    assert rows[0]['tick_scale'] == '5.0'  # Legacy denominator is maximum points.
    exported_criteria = json.loads(rows[0]['criterion_ticks'])
    assert exported_criteria[0]['ticks'] == 3333
    assert exported_criteria[0]['awarded_points'] == 3.333
    assert rows[0]['authority_revision'] == '1'
    assert rows[0]['evaluation_id'] == receipt['evaluation_id']
    (tmp_path / 'feedback.csv').write_bytes(download.content)
    decision_body['expected_revision'] = 1
    decision_body['criteria'][0]['score_ticks'] = 5000
    from khtn.application.proposal_decisions import publish_decision
    from khtn.domain.errors import DomainError
    barrier = Barrier(2)

    def competing_decision(index):
        barrier.wait(timeout=10)
        try:
            with app.state.db.transaction(actor()) as connection:
                return {'status': 200, 'body': publish_decision(connection, actor(), UUID(job['run_id']),
                    decision_body, uuid4(), 'competing-correction-' + str(index))}
        except DomainError as error:
            return {'status': error.status, 'code': error.code}

    with ThreadPoolExecutor(max_workers=2) as pool:
        competitors = list(pool.map(competing_decision, range(2)))
    assert sorted(row['status'] for row in competitors) == [200, 409], competitors
    winner = next(row['body'] for row in competitors if row['status'] == 200)
    assert winner['evidence_revision'] == 2
    assert next(row['code'] for row in competitors if row['status'] == 409) == 'DECISION_REVISION_CONFLICT'
    with app.state.db.transaction(actor()) as connection:
        assert connection.execute('SELECT count(*) AS n FROM evaluation_evidence_events WHERE submission_id=%s', (sid,)).fetchone()['n'] == 2
        events = connection.execute('SELECT criterion_decisions FROM evaluation_evidence_events WHERE submission_id=%s ORDER BY evidence_revision', (sid,)).fetchall()
        assert events[0]['criterion_decisions'][0] == original_decision
        assert events[1]['criterion_decisions'][0]['ticks'] == 5000
        assert events[1]['criterion_decisions'][0]['proposal_provenance'] == provenance
    corrected = client.post(path + '/decision', json=decision_body, headers={'Idempotency-Key': 'stale-precision-correction'})
    assert corrected.status_code == 409, corrected.text
    stale = client.get(download_path)
    assert stale.status_code == 409, stale.text
    explanation_path = '/api/v2/evaluations/' + receipt['evaluation_id'] + '/explanation'
    historical = client.get(explanation_path, params={'revision': 1})
    assert historical.status_code == 200, historical.text
    assert historical.json()['historical'] is True and historical.json()['actionable'] is False
    assert historical.json()['criteria'][0]['ticks'] == 3333
    assert historical.json()['criteria'][0]['proposal_provenance'] == provenance
    current = client.get(explanation_path, params={'revision': 2}).json()
    assert current['historical'] is False and current['criteria'][0]['ticks'] == 5000
    assert client.get(explanation_path, params={'revision': 3}).status_code == 409
    login(client, 'student-stu-001')
    student_view = client.get(explanation_path, params={'revision': 1}).json()
    assert student_view['criteria'][0]['ticks'] == 3333 and student_view['actionable'] is False
    assert 'proposal_provenance' not in student_view['criteria'][0]
    login(client, 'student-stu-002')
    assert client.get(explanation_path, params={'revision': 1}).status_code == 403
    (tmp_path / 'explanation.json').write_text(json.dumps({'historical': historical.json(), 'current': current, 'student': student_view}, indent=2))
    (tmp_path / 'correction.json').write_text(json.dumps({'competitors': competitors, 'stale_decision': corrected.json(), 'stale_download': stale.json()}, indent=2))
