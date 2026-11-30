"""Original synthetic boundary fixtures; no authentic learner or teacher claims."""
import os
import subprocess
import sys
from scripts.seed_mvc import fixture_id
from tests.integration._assessment import TENANT
from tests.integration.test_rg_w4a import _confirm

SYNTHETIC_PROVENANCE = 'boundary-008-original-synthetic-v1'
CONTROL_TENANT = fixture_id('school-control')
SELECTED_LEARNER = fixture_id('stu-001')
UNSELECTED_LEARNER = fixture_id('stu-002')


def confirmed(pg_app, key='boundary', total=10):
    client, app, _ = pg_app
    return _confirm(app, client, key, total)


def shipped_worker(app, *tenants, scoring=False):
    settings = app.state.settings
    env = dict(os.environ, KHTN_MODE='synthetic',
               KHTN_DATABASE_URL=settings.database_url.get_secret_value(),
               KHTN_IDENTITY_DATABASE_URL=settings.identity_database_url.get_secret_value())
    argv = [sys.executable, '-m', 'khtn.worker', '--once']
    if scoring:
        argv.append('--scoring')
    for tenant in tenants or (TENANT,):
        argv.extend(['--tenant', str(tenant)])
    result = subprocess.run(argv, env=env, capture_output=True, text=True, timeout=30)
    evidence_dir = os.environ.get('KHTN_BOUNDARY_CHILD_EVIDENCE')
    if evidence_dir:
        import json
        from pathlib import Path
        from uuid import uuid4
        directory = Path(evidence_dir)
        directory.mkdir(parents=True, exist_ok=True)
        (directory / ('worker-' + uuid4().hex + '.json')).write_text(json.dumps({
            'test': os.environ.get('PYTEST_CURRENT_TEST'), 'argv': argv, 'exit_code': result.returncode,
            'stdout': result.stdout, 'stderr': result.stderr}, indent=2))
    assert result.returncode == 0, result.stderr
    return result.stdout


def mapped_history(pg_app, outcomes, *, prefix='history', mapping_version=1, student='student-stu-001'):
    """Create independent, reviewed comparable sources through shipped API routes."""
    from .conftest import login
    from ._assessment import create_question, create_assignment, question_body, submit, score_now
    client, app, _ = pg_app
    login(client, 'teacher-khtn')
    body = question_body(max_points=2)
    for criterion in body['rubric']['criteria']:
        criterion.update(concept_id=body['concept_id'], mapping_version=mapping_version, skill_id=criterion['id'])
    question = create_question(client, body=body, key=prefix + '-question')
    records = []
    for index, success in enumerate(outcomes):
        login(client, 'teacher-khtn')
        assignment = create_assignment(client, question['id'], key=f'{prefix}-assignment-{index}')
        login(client, student)
        answer = 'Khối lượng sản phẩm bằng 16 g.' if success else 'Khối lượng sản phẩm bằng 160 g.'
        receipt = submit(client, assignment['id'], question['id'], answer, key=f'{prefix}-submit-{index}')
        assert receipt.status_code == 201, receipt.text
        assert score_now(app)['state'] == 'SCORED'
        login(client, 'teacher-khtn')
        evaluation = client.get('/api/v1/submissions/' + receipt.json()['id']).json()['evaluation']
        response = client.post('/api/v1/evaluations/' + evaluation['id'] + '/override', json={
            'override_total_score': 2 if success else 0,
            'criteria_overrides': [{'criterion_id': criterion['id'], 'awarded_points': int(success),
                'evidence_action': 'REPLACE', 'evidence_quote': answer,
                'reasoning': 'Reviewed synthetic correct result.' if success else 'Reviewed synthetic incorrect result.'}
                for criterion in body['rubric']['criteria']],
            'reason': 'Original synthetic boundary history, independently reviewed.'},
            headers={'Idempotency-Key': f'{prefix}-review-{index}'})
        assert response.status_code == 200, response.text
        records.append({'submission_id': receipt.json()['id'], 'evaluation_id': evaluation['id'],
                        'authority': response.json(), 'assignment_id': assignment['id']})
    return {'provenance': SYNTHETIC_PROVENANCE, 'concept_id': body['concept_id'], 'records': records}


def selected_assignment(pg_app):
    from .conftest import login
    from ._assessment import create_question, CLASS_8A1
    client, app, dsn = pg_app
    mapped_history(pg_app, [True], prefix='membership-history')
    # Variant admission consumes the projected criterion evidence window.  The
    # history helper writes through the API and therefore leaves a durable
    # projection job; run the shipped worker before asking for a recommendation.
    shipped_worker(app)
    login(client, 'teacher-khtn')
    question = create_question(client, key='boundary-membership-question')
    response = client.post('/api/v1/assessment-variants', json={
        'class_id': str(CLASS_8A1), 'objective_id': question['concept_id'], 'level': 'EASY'},
        headers={'Idempotency-Key': 'boundary-membership-variant'})
    assert response.status_code == 201, response.text
    variant = response.json()
    response = client.post('/api/v1/assessment-variants/' + variant['id'] + '/assign', json={
        'expected_revision': variant['revision'], 'learner_ids': [str(SELECTED_LEARNER)]},
        headers={'Idempotency-Key': 'boundary-membership-publish'})
    assert response.status_code == 201, response.text
    return {'provenance': SYNTHETIC_PROVENANCE, 'assignment_id': response.json()['assignment_id'],
            'question_id': question['id'], 'selected': str(SELECTED_LEARNER), 'unselected': str(UNSELECTED_LEARNER),
            'control_tenant': str(CONTROL_TENANT)}
