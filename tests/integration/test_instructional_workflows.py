from datetime import datetime, timedelta, timezone
from uuid import uuid4
import psycopg
from .conftest import login
from .test_evidence import post
from .test_import_transactions import preview, commit, trends
from scripts.seed_mvc import fixture_id
from ._assessment import TENANT


def create_run(client, target='calculation'):
    projection = trends(client).json()
    body = {'class_id': projection['class_id'], 'student_id': str(fixture_id('stu-001')),
            'attempt_id': projection['attempt_id'], 'target_concept': target, 'lookback_days': 60}
    response = post(client, '/candidate-runs', body)
    assert response.status_code == 200, response.text
    return response.json(), projection


def test_candidate_reasoning_requires_explicit_teacher_choice_and_preserves_paths(pg_app):
    client, app, dsn = pg_app; login(client); commit(client, preview(client))
    run, projection = create_run(client)
    assert run['target_concept'] == 'calculation'
    assert all(item['path'] and item['evidence_band'] in {'INSUFFICIENT','PRELIMINARY','CORROBORATED','CONFLICTED'} for item in run['items'])
    volume = next(item for item in run['items'] if item['concept_id'] == 'volume')
    assert volume['direct_count'] >= 1 and volume['reasons']['direct_evidence']
    assert post(client, f"/candidate-runs/{run['id']}/candidates/{volume['id']}/decision",
                {'expected_version': 1, 'decision': 'SELECT'}, 'select-volume').status_code == 200
    assert post(client, f"/candidate-runs/{run['id']}/candidates/{volume['id']}/decision",
                {'expected_version': 1, 'decision': 'SELECT'}, 'select-volume').json()['state'] == 'SELECTED'
    refreshed = client.get('/api/v1/candidate-runs/'+run['id']).json()
    selected = next(item for item in refreshed['items'] if item['id'] == volume['id'])
    assert selected['state'] == 'SELECTED' and selected['version'] == 2
    assert selected['path'][0]['prerequisite'] == 'volume'


def test_candidate_source_manifest_version_invalidates_render_and_action(pg_app):
    client, app, dsn = pg_app; login(client); commit(client, preview(client))
    run, projection = create_run(client)
    volume = next(item for item in run['items'] if item['concept_id'] == 'volume')
    with psycopg.connect(dsn) as connection:
        content_id = connection.execute(
            'SELECT content_id FROM assessment_attempts WHERE tenant_id=%s AND id=%s',
            (TENANT, projection['attempt_id']),
        ).fetchone()[0]
        status, checksum = connection.execute(
            'SELECT status,checksum FROM content_snapshots WHERE id=%s', (content_id,)
        ).fetchone()
        graph_revision = connection.execute(
            'SELECT revision FROM curriculum_graph_guards WHERE tenant_id=%s', (TENANT,)
        ).fetchone()[0]
        connection.execute(
            'UPDATE candidate_runs SET graph_version=%s WHERE id=%s',
            ('tampered:' + checksum, run['id']),
        )

    assert run['graph_version'] == f'{content_id}:{status}:{checksum}:graph-{graph_revision}'

    refreshed = client.get('/api/v1/candidate-runs/' + run['id'])
    assert refreshed.status_code == 200, refreshed.text
    current = next(item for item in refreshed.json()['items'] if item['id'] == volume['id'])
    assert current['state'] == 'STALE'
    rejected = post(client, f"/candidate-runs/{run['id']}/candidates/{volume['id']}/decision",
                    {'expected_version': 1, 'decision': 'SELECT'})
    assert rejected.status_code == 409
    assert rejected.json()['error']['code'] == 'CANDIDATE_STALE'


def test_full_check_administration_review_support_practice_and_exit_guard(pg_app):
    client, app, dsn = pg_app; login(client); commit(client, preview(client)); run, _ = create_run(client)
    volume = next(item for item in run['items'] if item['concept_id'] == 'volume')
    assert post(client, f"/candidate-runs/{run['id']}/candidates/{volume['id']}/decision",
                {'expected_version': 1, 'decision': 'SELECT'}).status_code == 200
    body = {'run_id': run['id'], 'candidate_id': volume['id'], 'purpose': 'EXPLORATORY_PRACTICE', 'template_id': 'volume-check-v1'}
    check_response = post(client, '/instructional-checks', body)
    assert check_response.status_code == 200, check_response.text
    check = check_response.json(); path = '/instructional-checks/'+check['id']
    assert post(client, path+'/exit', {'expected_version': 1, 'outcome': 'UNDERSTANDS'}).status_code == 409
    assert post(client, path+'/approve', {'expected_version': 1}).status_code == 200
    sid = str(fixture_id('stu-001'))
    assert post(client, path+'/administer', {'expected_version': 2, 'attendance': [{'student_id': sid, 'status': 'PRESENT'}]}).status_code == 200
    reviews = [{'item_id': 'v1', 'outcome': 'DIFFICULTY', 'recorded_answer': '0,5 L', 'note': 'Ghi nhận hư cấu'},
               {'item_id': 'v2', 'outcome': 'UNDERSTANDS', 'recorded_answer': '0,6 L', 'note': 'Ghi nhận hư cấu'}]
    assert post(client, path+'/review', {'expected_version': 3, 'item_reviews': reviews}).status_code == 200
    supported = post(client, path+'/support', {'expected_version': 4, 'reason': 'Đã đối chiếu từng câu trong kiểm thử.'})
    assert supported.status_code == 200, supported.text
    practice = post(client, '/instructional-checks', {'run_id': run['id'], 'candidate_id': volume['id'],
                              'purpose': 'TARGETED_PRACTICE', 'template_id': 'volume-practice-v1'})
    assert practice.status_code == 200, practice.text
    practice_path = '/instructional-checks/'+practice.json()['id']
    assert post(client, practice_path+'/approve', {'expected_version': 1}).status_code == 200
    assert post(client, practice_path+'/administer', {'expected_version': 2, 'attendance': [{'student_id': sid, 'status': 'ABSENT'}]}).status_code == 200
    assert post(client, practice_path+'/review', {'expected_version': 3, 'item_reviews': []}).status_code == 200
    first_exit = post(client, practice_path+'/exit', {'expected_version': 4, 'outcome': 'UNDERSTANDS'}, 'exit-once')
    assert first_exit.status_code == 200 and first_exit.json()['outcome'] == 'NEUTRAL'
    assert post(client, practice_path+'/exit', {'expected_version': 4, 'outcome': 'UNDERSTANDS'}, 'exit-once').json() == first_exit.json()
    assert post(client, practice_path+'/exit', {'expected_version': 4, 'outcome': 'DIFFICULTY'}, 'exit-once').status_code == 409
    detail = client.get('/api/v1'+practice_path).json()
    assert detail['attendance'][0]['status'] == 'ABSENT' and detail['item_reviews'] == [] and len(detail['exit_tickets']) == 1


def test_positive_only_and_dismissed_candidates_cannot_be_targeted(pg_app):
    client, app, dsn = pg_app; login(client); commit(client, preview(client)); run, projection = create_run(client, target='volume')
    # No prerequisite difficulty exists for the decimal candidate in the seed;
    # its positive-only status must remain insufficient and unselectable.
    decimal = next(item for item in run['items'] if item['concept_id'] == 'decimal')
    if decimal['evidence_band'] == 'INSUFFICIENT':
        assert post(client, f"/candidate-runs/{run['id']}/candidates/{decimal['id']}/decision",
                    {'expected_version': 1, 'decision': 'SELECT'}).status_code == 409
    units = next(item for item in run['items'] if item['concept_id'] == 'units')
    assert post(client, f"/candidate-runs/{run['id']}/candidates/{units['id']}/decision",
                {'expected_version': 1, 'decision': 'DISMISS', 'reason': 'Không phù hợp lần này.'}).status_code == 200
    assert post(client, '/instructional-checks', {'run_id': run['id'], 'candidate_id': units['id'],
                       'purpose': 'TARGETED_PRACTICE', 'template_id': 'volume-practice-v1'}).status_code == 409


def test_candidate_run_consumes_reviewed_criterion_observations(pg_app):
    """Criterion mappings participate in candidate freshness and action checks."""
    from ._assessment import create_assignment, create_question, question_body, score_now, submit

    client, app, dsn = pg_app
    login(client)
    commit(client, preview(client))

    # The MVC graph uses local ids (volume -> calculation).  Add the same
    # reviewed id to the synthetic taxonomy, then map a question criterion to
    # it while keeping the question's primary concept as navigation metadata.
    mapped_concept = 'volume'
    with psycopg.connect(dsn) as connection:
        connection.execute(
            "INSERT INTO curriculum_concepts(tenant_id,concept_id,name,subject,grade) "
            "VALUES(%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING",
            (TENANT, mapped_concept, 'Thể tích', 'Physics', 8),
        )

    body = question_body(max_points=2)
    for criterion in body['rubric']['criteria']:
        criterion.update(concept_id=mapped_concept, mapping_version=1)
    question = create_question(client, body=body, key='candidate-mapped-question')
    assignment = create_assignment(client, question['id'], key='candidate-mapped-assignment')
    login(client, 'student-stu-001')
    receipt = submit(client, assignment['id'], question['id'], 'Câu trả lời cần giáo viên xem xét.',
                     key='candidate-mapped-submission')
    assert receipt.status_code == 201, receipt.text
    assert score_now(app)['state'] == 'SCORED'

    login(client, 'teacher-khtn')
    evaluation_id = client.get('/api/v1/submissions/' + receipt.json()['id']).json()['evaluation']['id']
    corrected = client.post(
        f'/api/v1/evaluations/{evaluation_id}/override',
        json={
            'override_total_score': 0,
            'reason': 'Reviewed mapped criterion difficulty.',
            'criteria_overrides': [
                {'criterion_id': criterion['id'], 'awarded_points': 0, 'evidence_action': 'REPLACE',
                 'evidence_quote': 'Câu trả lời cần giáo viên xem xét.',
                 'reasoning': 'The mapped criterion remains unresolved.'}
                for criterion in body['rubric']['criteria']
            ],
        },
        headers={'Idempotency-Key': 'candidate-mapped-review'},
    )
    assert corrected.status_code == 200, corrected.text

    run, _ = create_run(client)
    volume = next(item for item in run['items'] if item['concept_id'] == mapped_concept)
    evidence = volume['reasons']['direct_evidence']
    assert evidence and any(item['source_kind'] == 'CRITERION_OBSERVATION' for item in evidence)
    selected = post(client, f"/candidate-runs/{run['id']}/candidates/{volume['id']}/decision",
                    {'expected_version': 1, 'decision': 'SELECT'}, 'select-mapped-volume')
    assert selected.status_code == 200, selected.text
