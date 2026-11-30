"""HTTP-authored hybrid policy reaches the real queue and deterministic composer."""
import json

import httpx
import pytest

from khtn.application.scoring_worker import run_proposal_once
from khtn.worker import run_scoring_once
from tests.integration._assessment import create_assignment, create_question, question_body, submit
from tests.integration.conftest import login
from tests.integration.test_ai_upgrade_receipts import POLICY, TENANT
from tests.unit.test_ai_upgrade_proposals import proposed


@pytest.mark.parametrize('answer,expected', [
    ('Khối lượng bảo toàn. 20 g', 200),
    ('Khối lượng bảo toàn. 21 g', 100),
    ('Khối lượng bảo toàn. 20 g. 21 g.', None),
    ('Khối lượng bảo toàn. Ví dụ: 20 g.', None),
])
def test_kind_roundtrip(pg_app, tmp_path, answer, expected):
    client, app, _ = pg_app
    app.state.settings = app.state.settings.model_copy(update={
        'assessment_proposal_scoring_enabled': True,
        'assessment_model_scoring_enabled': True,
        'library_provider_url': 'https://fixture.invalid',
        'library_provider_model': POLICY['model_id'],
    })
    login(client)
    body = question_body()
    criterion = body['rubric']['criteria'][0]
    criterion.update(evaluator_kind='HYBRID_COMPONENTS', score_basis='COMPONENTS',
                     tick_scale=100, maximum_ticks=200, max_points=2, components=[
        {'id': 'reason', 'ticks': 100, 'description': 'Giải thích bảo toàn.', 'evaluator_kind': 'SEMANTIC_RUBRIC'},
        {'id': 'mass', 'ticks': 100, 'description': 'Khối lượng là 20 g.', 'evaluator_kind': 'NUMERIC_WITH_UNIT',
         'target_value': '20', 'target_unit': 'g', 'unit_dimension': 'mass'},
    ])
    body['rubric'] = {'criteria': [criterion], 'tick_scale': 100, 'maximum_ticks': 200,
                      'credit_allocation_policy': 'INDEPENDENT_CRITERIA'}
    question = create_question(client, body)
    assignment = create_assignment(client, question['id'])
    login(client, 'student-stu-001')
    response = submit(client, assignment['id'], question['id'], answer)
    assert response.status_code == 201, response.text
    scheduled = run_scoring_once(app.state.db, app.state.settings, TENANT)
    assert scheduled['state'] == 'PROPOSAL_QUEUED'

    def provider(request):
        task = json.loads(json.loads(request.content)['messages'][1]['content'])
        assert task['assigned_criterion_ids'] == [criterion['id']]
        p = proposed(criterion['id'])
        p.pop('score_level_id')
        p.update(score_basis='COMPONENTS', component_verdicts=[{
            'component_id': 'reason', 'verdict': 'SUPPORTED', 'evidence_ref_ids': ['answer-1'],
        }])
        return httpx.Response(200, json={'model': POLICY['model_id'], 'usage': {'prompt_tokens': 8, 'completion_tokens': 4},
            'choices': [{'finish_reason': 'stop', 'message': {'content': json.dumps({'proposals': [p]})}}]})

    result = run_proposal_once(app.state.db, app.state.settings, TENANT, transport=httpx.MockTransport(provider))
    assert result['state'] == 'READY', result
    login(client)
    response = client.get('/api/v2/assessment-proposal-runs/' + scheduled['run_id'])
    assert response.status_code == 200, response.text
    view = response.json()
    assert view['criteria'][0]['proposed_ticks'] == expected, json.dumps(view, ensure_ascii=False)
    assert view['total_ticks'] == expected
    assert view['authoritative'] is False
    (tmp_path / 'hybrid-readback.json').write_text(json.dumps(view, ensure_ascii=False, indent=2))
