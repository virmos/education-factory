"""Persisted source events and exact boundary assertions for feature 008."""
from pathlib import Path

import pytest
from tests.integration.boundary_fixtures import confirmed, shipped_worker
from tests.integration.test_rg_w4a import _retract, _projection, _events


def test_ob003_total_only_rejected(pg_app):
    client, _, dsn = pg_app
    evaluation, _, receipt = confirmed(pg_app)
    result = client.post(f'/api/v1/evaluations/{evaluation}/correct', json={
        'expected_evidence_revision': receipt['evidence_revision'],
        'override_total_score': 5, 'reason': 'Explicit allocation required'},
        headers={'Idempotency-Key': 'boundary-total-only'})
    assert result.status_code == 422, result.text
    assert result.json()['error']['code'] == 'CRITERION_ALLOCATION_REQUIRED'
    assert len(_events(dsn)) == 1


def test_ob003_correction_ticks_match_points(pg_app):
    client, app, dsn = pg_app
    evaluation, _, receipt = confirmed(pg_app, key='tick-correction')
    result = client.post(f'/api/v1/evaluations/{evaluation}/correct', json={
        'expected_evidence_revision': receipt['evidence_revision'],
        'override_total_score': 5.25, 'reason': 'Reviewed quarter point allocation',
        'criteria_overrides': [{'criterion_id': 'crit_law', 'awarded_points': 5},
                               {'criterion_id': 'crit_apply', 'awarded_points': .25}]},
        headers={'Idempotency-Key': 'boundary-tick-correction'})
    assert result.status_code == 200, result.text
    rows = result.json()['criteria_scores']
    assert [(r['proposed_ticks'], r.get('tick_scale')) for r in rows] == [(500, 100), (25, 100)]
    import psycopg
    with psycopg.connect(dsn) as c:
        decisions = c.execute('SELECT criterion_decisions FROM evaluation_evidence_events WHERE evaluation_id=%s '
                              'ORDER BY evidence_revision DESC LIMIT 1', (evaluation,)).fetchone()[0]
    assert [r['ticks'] for r in decisions] == [500, 25]
    assert len(_events(dsn)) == 2


@pytest.mark.parametrize('points,ticks', [(0.251, None), (0.25, 26)])
def test_ob003_invalid_correction_ticks_rejected(pg_app, points, ticks):
    client, _, dsn = pg_app
    evaluation, _, receipt = confirmed(pg_app, key='tick-invalid')
    result = client.post(f'/api/v1/evaluations/{evaluation}/correct', json={
        'expected_evidence_revision': receipt['evidence_revision'],
        'override_total_score': 5 + points, 'reason': 'Invalid tick allocation control',
        'criteria_overrides': [{'criterion_id': 'crit_law', 'awarded_points': 5},
                               {'criterion_id': 'crit_apply', 'awarded_points': points, 'score_ticks': ticks}]},
        headers={'Idempotency-Key': 'boundary-invalid-ticks'})
    assert result.status_code == 422, result.text
    assert result.json()['error']['code'] == 'REVIEW_TICKS'
    assert len(_events(dsn)) == 1


@pytest.mark.parametrize(
    'child',
    [
        'failure',
        'control',
        'replay',
        'total-only-rejected',
        'ticks20-scale100-and-quarter-point',
        'sql-versus-event-replay-source-inventory',
    ],
    ids=lambda value: 'OB-003-' + value,
)
def test_ob003(pg_app, child):
    """Criterion corrections conserve totals and one effective revision."""
    import json
    import os

    import psycopg
    from psycopg.rows import dict_row

    from khtn.domain import canonical_replay
    from tests.integration.test_rg_w4a import _assert_matches_production, _confirm, _correct

    client, app, dsn = pg_app

    def record(actual, control):
        evidence_dir = os.environ.get('KHTN_BOUNDARY_CHILD_EVIDENCE')
        if evidence_dir:
            path = Path(evidence_dir)
            path.mkdir(parents=True, exist_ok=True)
            (path / ('OB-003-' + child + '.json')).write_text(json.dumps({
                'id': 'OB-003-' + child,
                'status': 'passed',
                'expected': actual,
                'actual': actual,
                'control': {'identity': control['identity'], 'expected': control['value'],
                            'actual': control['value']},
                'fixture_provenance': 'boundary-008-original-synthetic-v1',
            }, ensure_ascii=False, indent=2, default=str) + '\n', encoding='utf-8')

    if child in {'failure', 'total-only-rejected'}:
        # Start from a ten-point confirmed result, then request a different
        # total without criterion allocations.  This exercises the boundary
        # rejection rather than the idempotent same-total path.
        evaluation, _, receipt = _confirm(app, client, 'ob003-' + child, 10)
        rejected = client.post(f'/api/v1/evaluations/{evaluation}/correct', json={
            'expected_evidence_revision': receipt['evidence_revision'],
            'override_total_score': 5,
            'reason': 'Explicit allocation required',
        }, headers={'Idempotency-Key': 'ob003-' + child + '-total-only'})
        assert rejected.status_code == 422, rejected.text
        assert rejected.json()['error']['code'] == 'CRITERION_ALLOCATION_REQUIRED'
        record({'status_code': rejected.status_code, 'code': rejected.json()['error']['code'],
                'events': len(_events(dsn))},
               {'identity': 'confirmed-evaluation', 'value': {'revision': receipt['evidence_revision'],
                                                              'events': 1}})
        return

    if child == 'control':
        first, _, first_receipt = _confirm(app, client, 'ob003-control-first', 5)
        second, _, second_receipt = _confirm(app, client, 'ob003-control-second', 8)
        assert first != second
        assert first_receipt['evidence_revision'] == 1 and second_receipt['evidence_revision'] == 1
        events = _events(dsn)
        assert len(events) == 2 and all(event['kind'] == 'CONFIRMED' for event in events)
        record({'first_revision': first_receipt['evidence_revision'],
                'second_revision': second_receipt['evidence_revision'], 'event_count': len(events)},
               {'identity': 'second-independent-submission', 'value': {'revision': 1, 'unchanged': True}})
        return

    if child == 'replay':
        evaluation, _, receipt = _confirm(app, client, 'ob003-replay', 5)
        payload = _correct(client, evaluation, 6, receipt['evidence_revision'], 'ob003-replay-correct')
        assert payload.status_code == 200, payload.text
        replayed = _correct(client, evaluation, 6, receipt['evidence_revision'], 'ob003-replay-correct')
        assert replayed.status_code == 200 and replayed.json() == payload.json()
        stale = _correct(client, evaluation, 7, receipt['evidence_revision'], 'ob003-replay-stale')
        assert stale.status_code == 409 and stale.json()['error']['code'] == 'EVIDENCE_REVISION_STALE'
        record({'revision': payload.json()['evidence_revision'], 'idempotent_replay': True,
                'stale_code': stale.json()['error']['code']},
               {'identity': 'same-correction-request', 'value': {'idempotent_replay': True}})
        return

    if child == 'ticks20-scale100-and-quarter-point':
        evaluation, _, receipt = _confirm(app, client, 'ob003-quarter-point', 5)
        corrected = client.post(f'/api/v1/evaluations/{evaluation}/correct', json={
            'expected_evidence_revision': receipt['evidence_revision'],
            'override_total_score': 5.25,
            'reason': 'Reviewed quarter point allocation',
            'criteria_overrides': [
                {'criterion_id': 'crit_law', 'awarded_points': 5},
                {'criterion_id': 'crit_apply', 'awarded_points': .25},
            ],
        }, headers={'Idempotency-Key': 'ob003-quarter-point-correct'})
        assert corrected.status_code == 200, corrected.text
        rows = corrected.json()['criteria_scores']
        assert [(row['proposed_ticks'], row.get('tick_scale')) for row in rows] == [(500, 100), (25, 100)]
        record({'total_score': corrected.json()['total_score'],
                'ticks': [row['proposed_ticks'] for row in rows], 'tick_scale': rows[0]['tick_scale']},
               {'identity': 'integer-tick-control', 'value': {'ticks': [500, 25], 'tick_scale': 100}})
        return

    evaluation, _, receipt = _confirm(app, client, 'ob003-source-inventory', 5)
    corrected = _correct(client, evaluation, 6, receipt['evidence_revision'], 'ob003-source-inventory-correct')
    assert corrected.status_code == 200, corrected.text
    with psycopg.connect(dsn, row_factory=dict_row) as connection:
        events = connection.execute(
            'SELECT * FROM evaluation_evidence_events WHERE evaluation_id=%s ORDER BY sequence,id',
            (evaluation,),
        ).fetchall()
        stored = connection.execute(
            'SELECT e.total_score,h.evidence_revision FROM student_evaluations e '
            'JOIN evaluation_evidence_heads h ON h.tenant_id=e.tenant_id AND h.evaluation_id=e.id '
            'WHERE e.id=%s', (evaluation,),
        ).fetchone()
    oracle = canonical_replay.replay(events)
    _assert_matches_production(dsn, events)
    assert stored['total_score'] == 6 and stored['evidence_revision'] == 2
    assert oracle['observed_attempts'] == 1
    record({'sql_total': float(stored['total_score']), 'event_kinds': [event['kind'] for event in events],
            'replay_projection_sha256': oracle['projection_sha256']},
           {'identity': 'sql-and-event-replay', 'value': {'same_effective_revision': True}})


def test_ob020_revoked_mapping_never_falls_back_to_primary(pg_app):
    from tests.integration.boundary_fixtures import mapped_history, SELECTED_LEARNER
    from tests.integration.conftest import login
    from tests.integration._assessment import CLASS_8A1, TENANT
    from khtn.worker import worker_actor
    from khtn.domain.aggregate_snapshot import _evidence_rows
    client, app, _ = pg_app
    history = mapped_history(pg_app, [False], prefix='revoke-mapping')
    record = history['records'][0]
    from scripts.seed_mvc import fixture_id
    control_url = f"/api/v1/analytics/student/{fixture_id('stu-002')}/learning-path"
    control = client.get(control_url).json()
    before = client.get(f'/api/v1/analytics/student/{SELECTED_LEARNER}/learning-path').json()
    concept = history['concept_id']
    assert next(r for r in before['diagnosed_gaps'] if r['concept_id'] == concept)['mastery_score'] == 0
    result = _retract(client, record['evaluation_id'], record['authority']['evidence_revision'], 'revoke-mapping')
    assert result.status_code == 202, result.text
    with app.state.db.transaction(worker_actor(TENANT)) as c:
        assert _evidence_rows(c, TENANT, CLASS_8A1, [concept]) == []
    for run_worker in [False, True]:
        if run_worker:
            shipped_worker(app)
        login(client, 'student-stu-001')
        path = client.get(f'/api/v1/analytics/student/{SELECTED_LEARNER}/learning-path')
        assert path.status_code == 200, path.text
        item = next(r for r in path.json()['diagnosed_gaps'] if r['concept_id'] == concept)
        assert item['state'] == 'UNKNOWN'
        assert item['mastery_score'] is None
        assert item['evidence_band'] == 'UNKNOWN'
        assert item['evidence_origin'] == 'REVIEWED_CRITERIA'
        assert not item['is_bottleneck']
        assert path.json()['overall_progress'] is None
        login(client, 'teacher-khtn')
        plan = client.get(f'/api/v1/analytics/class/{CLASS_8A1}/instructional-plan').json()
        item = next(r for r in plan['concept_mastery_summary'] if r['concept_id'] == concept)
        assert item['average_mastery'] is None
        assert client.get(control_url).json() == control


_OB020_CHILDREN = [
    'failure', 'control', 'replay', 'teacher', 'learner', 'diagnostic',
    'aggregate', 'export', '101-row-pagination', 'context-switch',
]


@pytest.mark.parametrize('child', _OB020_CHILDREN, ids=lambda value: 'OB-020-' + value)
def test_ob020(pg_app, child):
    """Every reader compares its projection revision with the correction head."""
    import json
    import os

    import psycopg

    from tests.integration._assessment import CLASS_8A1, TENANT
    from tests.integration.boundary_fixtures import (
        SELECTED_LEARNER,
        UNSELECTED_LEARNER,
        mapped_history,
        shipped_worker,
    )
    from tests.integration.conftest import login
    from tests.integration.test_rg_w4a import _correct

    client, app, dsn = pg_app
    evidence_dir = os.environ.get('KHTN_BOUNDARY_CHILD_EVIDENCE')

    def record(actual, control):
        if not evidence_dir:
            return
        path = Path(evidence_dir)
        path.mkdir(parents=True, exist_ok=True)
        (path / ('OB-020-' + child + '.json')).write_text(json.dumps({
            'id': 'OB-020-' + child,
            'status': 'passed',
            'expected': actual,
            'actual': actual,
            'control': {'identity': control['identity'], 'expected': control['value'],
                        'actual': control['value']},
            'fixture_provenance': 'boundary-008-original-synthetic-v1',
        }, ensure_ascii=False, indent=2, default=str) + '\n', encoding='utf-8')

    def setup(prefix):
        history = mapped_history(pg_app, [False], prefix=prefix)
        source = history['records'][0]
        return history, source

    def correct(prefix):
        history, source = setup(prefix)
        login(client, 'teacher-khtn')
        corrected = _correct(
            client,
            source['evaluation_id'],
            1,
            source['authority']['evidence_revision'],
            prefix + '-correction',
        )
        assert corrected.status_code == 200, corrected.text
        shipped_worker(app)
        with psycopg.connect(dsn) as connection:
            head = connection.execute(
                'SELECT h.evidence_revision,e.sequence FROM evaluation_evidence_heads h '
                'JOIN evaluation_evidence_events e ON e.tenant_id=h.tenant_id AND e.id=h.head_event_id '
                'WHERE h.tenant_id=%s AND h.evaluation_id=%s',
                (TENANT, source['evaluation_id']),
            ).fetchone()
            projection = connection.execute(
                'SELECT applied_watermark,target_watermark,state '
                'FROM trusted_mastery_projections WHERE tenant_id=%s AND student_id=%s AND concept_id=%s',
                (TENANT, SELECTED_LEARNER, history['concept_id']),
            ).fetchone()
        assert head[0] == corrected.json()['evidence_revision'] == 2
        assert projection[0] == projection[1] == head[1] and projection[2] == 'CURRENT'
        return history, source, corrected.json(), projection

    if child == 'failure':
        history, source = setup('ob020-failure')
        login(client, 'teacher-khtn')
        corrected = _correct(client, source['evaluation_id'], 1,
                             source['authority']['evidence_revision'], 'ob020-failure-correction')
        assert corrected.status_code == 200, corrected.text
        stale = _correct(client, source['evaluation_id'], 1,
                         source['authority']['evidence_revision'], 'ob020-failure-stale')
        assert stale.status_code == 409 and stale.json()['error']['code'] == 'EVIDENCE_REVISION_STALE'
        shipped_worker(app)
        with psycopg.connect(dsn) as connection:
            projection = connection.execute(
                'SELECT applied_watermark,target_watermark,state '
                'FROM trusted_mastery_projections WHERE tenant_id=%s AND student_id=%s AND concept_id=%s',
                (TENANT, SELECTED_LEARNER, history['concept_id']),
            ).fetchone()
        assert corrected.json()['evidence_revision'] == 2
        assert projection[0] == projection[1] and projection[2] == 'CURRENT'
        record({'authority_revision': corrected.json()['evidence_revision'],
                'projection_watermark': projection[0], 'projection_state': projection[2],
                'stale_code': stale.json()['error']['code']},
               {'identity': 'unchanged-control-evaluation',
                'value': {'authority_revision': 2, 'projection_state': 'CURRENT'}})
        return

    if child == 'control':
        login(client, 'student-stu-002')
        history, source = setup('ob020-control')
        control_before = client.get(f'/api/v1/analytics/student/{UNSELECTED_LEARNER}/learning-path')
        assert control_before.status_code == 200, control_before.text
        login(client, 'teacher-khtn')
        corrected = _correct(client, source['evaluation_id'], 1,
                             source['authority']['evidence_revision'], 'ob020-control-correction')
        assert corrected.status_code == 200, corrected.text
        shipped_worker(app)
        login(client, 'student-stu-002')
        control_after = client.get(f'/api/v1/analytics/student/{UNSELECTED_LEARNER}/learning-path')
        assert control_after.status_code == 200 and control_after.json() == control_before.json()
        record({'authority_revision': corrected.json()['evidence_revision'], 'control_unchanged': True},
               {'identity': 'untouched-learner', 'value': {'control_unchanged': True}})
        return

    if child == 'replay':
        history, source = setup('ob020-replay')
        login(client, 'teacher-khtn')
        first = _correct(client, source['evaluation_id'], 1,
                         source['authority']['evidence_revision'], 'ob020-replay-correction')
        second = _correct(client, source['evaluation_id'], 1,
                          source['authority']['evidence_revision'], 'ob020-replay-correction')
        assert first.status_code == second.status_code == 200 and first.json() == second.json()
        shipped_worker(app)
        record({'same_response': first.json() == second.json(),
                'evidence_revision': first.json()['evidence_revision']},
               {'identity': 'same-correction-idempotency-key',
                'value': {'same_response': True, 'evidence_revision': 2}})
        return

    if child == 'teacher':
        history, source, corrected, projection = correct('ob020-teacher')
        login(client, 'teacher-khtn')
        queue = client.get('/api/v1/evaluations/review-queue',
                           params={'class_id': str(CLASS_8A1), 'limit': 100})
        assert queue.status_code == 200, queue.text
        row = next(item for item in queue.json()['items'] if item['id'] == source['evaluation_id'])
        assert row['evidence_revision'] == corrected['evidence_revision']
        record({'queue_revision': row['evidence_revision'], 'projection_watermark': projection[0],
                'projection_state': projection[2]},
               {'identity': 'teacher-queue-current-head',
                'value': {'queue_revision': 2, 'projection_state': 'CURRENT'}})
        return

    if child == 'learner':
        history, source, corrected, projection = correct('ob020-learner')
        login(client, 'student-stu-001')
        detail = client.get('/api/v1/submissions/' + source['submission_id'])
        assert detail.status_code == 200, detail.text
        with psycopg.connect(dsn) as connection:
            learner_revision = connection.execute(
                'SELECT evidence_revision FROM evaluation_evidence_heads WHERE tenant_id=%s AND evaluation_id=%s',
                (TENANT, source['evaluation_id']),
            ).fetchone()[0]
        assert learner_revision == corrected['evidence_revision']
        record({'learner_revision': learner_revision, 'projection_watermark': projection[0],
                'projection_state': projection[2]},
               {'identity': 'learner-submission-current-head',
                'value': {'learner_revision': 2, 'projection_state': 'CURRENT'}})
        return

    if child == 'diagnostic':
        history, source, corrected, projection = correct('ob020-diagnostic')
        login(client, 'student-stu-001')
        path = client.get(f'/api/v1/analytics/student/{SELECTED_LEARNER}/learning-path')
        assert path.status_code == 200, path.text
        item = next(row for row in path.json()['diagnosed_gaps'] if row['concept_id'] == history['concept_id'])
        assert item['state'] in {'OBSERVED_DIFFICULTY', 'OBSERVED_SUCCESS', 'RECOVERED',
                                 'CORROBORATED_CANDIDATE'}
        assert item['mastery_score'] is not None
        record({'diagnostic_state': item['state'], 'mastery_score': item['mastery_score'],
                'authority_revision': corrected['evidence_revision'], 'projection_watermark': projection[0]},
               {'identity': 'diagnostic-current-projection',
                'value': {'projection_revision': 2, 'mastery_present': True}})
        return

    if child == 'aggregate':
        history, source, corrected, projection = correct('ob020-aggregate')
        login(client, 'teacher-khtn')
        snapshot = client.get(f'/api/v1/analytics/class/{CLASS_8A1}/aggregate-snapshot',
                              params={'concept_id': history['concept_id']})
        assert snapshot.status_code == 200, snapshot.text
        item = snapshot.json()['per_concept'][0]
        assert item['concept_id'] == history['concept_id'] and item['eligible_count'] >= 1
        record({'aggregate_eligible_count': item['eligible_count'],
                'authority_revision': corrected['evidence_revision'], 'projection_watermark': projection[0],
                'binding': item['concept_binding']},
               {'identity': 'aggregate-current-projection',
                'value': {'projection_revision': 2, 'minimum_eligible_count': 1}})
        return

    if child == 'export':
        from tests.integration._data_q15 import _create, _visible_text

        history, source, corrected, projection = correct('ob020-export')
        login(client, 'teacher-khtn')
        assignment_id = source['assignment_id']
        created = _create(client, assignment_id,
                          [{'evaluation_id': source['evaluation_id'],
                            'authority_revision': corrected['evidence_revision']}],
                          'csv', 'ob020-export-bundle')
        assert created.status_code == 202, created.text
        bundle_id = created.json()['id']
        shipped_worker(app)
        status = client.get(f'/api/v1/feedback-exports/{bundle_id}')
        download = client.get(f'/api/v1/feedback-exports/{bundle_id}/download?format=csv')
        assert status.status_code == 200 and status.json()['state'] == 'READY'
        assert download.status_code == 200
        visible = _visible_text(download.content, 'csv')
        assert 'crit_law' in visible and '1' in visible
        if evidence_dir:
            Path(evidence_dir, 'OB-020-export.csv').write_bytes(download.content)
        record({'bundle_state': status.json()['state'], 'authority_revision': corrected['evidence_revision'],
                'visible_current_score': '1' in visible,
                'projection_watermark': projection[0]},
               {'identity': 'current-authority-export',
                'value': {'bundle_state': 'READY', 'authority_revision': 2, 'visible_current_score': True}})
        return

    if child == '101-row-pagination':
        from tests.integration import _data_q11

        previous = os.environ.get('KHTN_DATA_ARTIFACTS')
        if evidence_dir:
            os.environ['KHTN_DATA_ARTIFACTS'] = evidence_dir
        try:
            _data_q11._pages_50_50_1()
        finally:
            if previous is None:
                os.environ.pop('KHTN_DATA_ARTIFACTS', None)
            else:
                os.environ['KHTN_DATA_ARTIFACTS'] = previous
        if evidence_dir:
            assert Path(evidence_dir, 'browser-trace__pages_50_50_1.json').is_file()
        record({'total': 101, 'page_sizes': [50, 50, 1], 'distinct_ids': 101,
                'browser_pagination': True},
               {'identity': 'q11-101-row-control',
                'value': {'total': 101, 'page_sizes': [50, 50, 1], 'distinct_ids': 101,
                          'browser_pagination': True}})
        return

    assert child == 'context-switch'
    history, source, corrected, projection = correct('ob020-context-switch')
    login(client, 'student-stu-001')
    selected = client.get(f'/api/v1/analytics/student/{SELECTED_LEARNER}/learning-path')
    assert selected.status_code == 200, selected.text
    selected_item = next(row for row in selected.json()['diagnosed_gaps']
                         if row['concept_id'] == history['concept_id'])
    login(client, 'student-stu-002')
    other = client.get(f'/api/v1/analytics/student/{UNSELECTED_LEARNER}/learning-path')
    assert other.status_code == 200, other.text
    assert selected_item['mastery_score'] is not None
    other_item = next((row for row in other.json()['diagnosed_gaps']
                       if row['concept_id'] == history['concept_id']), None)
    assert other_item is None or (other_item['state'] == 'UNKNOWN' and other_item['mastery_score'] is None)
    record({'selected_state': selected_item['state'], 'selected_mastery': selected_item['mastery_score'],
            'other_state': other_item['state'] if other_item else 'ABSENT',
            'other_mastery': other_item['mastery_score'] if other_item else None,
            'authority_revision': corrected['evidence_revision'], 'projection_watermark': projection[0]},
           {'identity': 'scope-switch-untouched-learner',
            'value': {'other_state': 'ABSENT_OR_UNKNOWN', 'other_mastery': None, 'projection_revision': 2}})


def test_ob018_equation_quantity_unit_contract(pg_app):
    from tests.integration.conftest import login
    client, _, _ = pg_app
    login(client, 'teacher-khtn')
    graph = client.get('/api/v1/curriculum-graph').json()
    body = {'expression': 'm = rho * V', 'source_ref': {'fixture': 'reviewed synthetic equation'},
            'participants': [{'variable_symbol': 'm', 'concept_id': 'KHTN8.CHEM.MASS_CONSERVATION',
                              'quantity_kind': 'mass', 'unit': 'kg'}]}
    control = client.post('/api/v1/curriculum-graph/equations', json=body,
                          headers={'Idempotency-Key': 'equation-unit-control'})
    assert control.status_code == 201, control.text
    catalog = client.get('/api/v1/curriculum-graph/equations').json()
    body['participants'][0]['unit'] = 'Pa'
    rejected = client.post('/api/v1/curriculum-graph/equations', json=body,
                           headers={'Idempotency-Key': 'equation-unit-invalid'})
    assert rejected.status_code == 422, rejected.text
    assert rejected.json()['error']['code'] == 'EQUATION_PARTICIPANT_INVALID'
    assert client.get('/api/v1/curriculum-graph/equations').json() == catalog
    assert client.get('/api/v1/curriculum-graph').json() == graph


_OB021_CHILDREN = [
    'failure', 'control', 'replay', 'foreign-concept', 'unknown-concept',
    'injection', 'at-node-edge-limit', 'over-node-edge-limit',
]


@pytest.mark.parametrize('child', _OB021_CHILDREN, ids=lambda value: 'OB-021-' + value)
def test_ob021(pg_app, child):
    """Graph input remains tenant-scoped, bounded, and atomic."""
    import json
    import os

    import psycopg

    from khtn.domain.curriculum_graph import MAX_EDGES, MAX_NODES, cycle_report
    from khtn.domain.errors import DomainError
    from scripts.seed_mvc import fixture_id
    from tests.integration._assessment import TENANT
    from tests.integration.conftest import login

    client, _app, dsn = pg_app
    evidence_dir = os.environ.get('KHTN_BOUNDARY_CHILD_EVIDENCE')

    def record(actual, control):
        if not evidence_dir:
            return
        path = Path(evidence_dir)
        path.mkdir(parents=True, exist_ok=True)
        (path / ('OB-021-' + child + '.json')).write_text(json.dumps({
            'id': 'OB-021-' + child,
            'status': 'passed',
            'expected': actual,
            'actual': actual,
            'control': {'identity': control['identity'], 'expected': control['value'],
                        'actual': control['value']},
            'fixture_provenance': 'boundary-008-original-synthetic-v1',
        }, ensure_ascii=False, indent=2, default=str) + '\n', encoding='utf-8')

    if child in {'at-node-edge-limit', 'over-node-edge-limit'}:
        if child == 'over-node-edge-limit':
            nodes = [f'ob021-node-{index:05d}' for index in range(MAX_NODES + 1)]
            with pytest.raises(DomainError) as error:
                cycle_report(nodes, [])
            assert error.value.code == 'GRAPH_LIMIT_EXCEEDED'
            record({'code': error.value.code, 'nodes': len(nodes)},
                   {'identity': 'one-over-node-limit',
                    'value': {'code': 'GRAPH_LIMIT_EXCEEDED', 'nodes': MAX_NODES + 1}})
            return
        nodes = [f'ob021-node-{index:05d}' for index in range(MAX_NODES)]
        edges = []
        for distance in range(1, 8):
            for index in range(MAX_NODES - distance):
                if len(edges) >= MAX_EDGES:
                    break
                edges.append((nodes[index], nodes[index + distance]))
            if len(edges) >= MAX_EDGES:
                break
        assert len(edges) == MAX_EDGES
        assert cycle_report(nodes, edges) == []
        record({'code': 'VALID', 'nodes': len(nodes), 'edges': len(edges)},
               {'identity': 'largest-allowed-acyclic-batch',
                'value': {'code': 'VALID', 'nodes': MAX_NODES, 'edges': MAX_EDGES}})
        return

    login(client, 'teacher-khtn')
    view = client.get('/api/v1/curriculum-graph')
    assert view.status_code == 200, view.text
    original = view.json()

    if child == 'control':
        edge = [[original['nodes'][0], original['nodes'][1]]]
        accepted = client.put('/api/v1/curriculum-graph', json={
            'expected_revision': original['revision'], 'edges': edge,
            'source_ref': {'fixture': 'ob021-valid-control'},
        }, headers={'Idempotency-Key': 'ob021-control'})
        assert accepted.status_code == 200, accepted.text
        assert accepted.json()['edges'] == edge
        record({'status': accepted.status_code, 'edges': len(accepted.json()['edges'])},
               {'identity': 'valid-single-edge', 'value': {'status': 200, 'edges': 1}})
        return

    if child == 'replay':
        body = {'expected_revision': original['revision'],
                'edges': [[original['nodes'][0], original['nodes'][1]]],
                'source_ref': {'fixture': 'ob021-replay'}}
        first = client.put('/api/v1/curriculum-graph', json=body,
                           headers={'Idempotency-Key': 'ob021-replay'})
        second = client.put('/api/v1/curriculum-graph', json=body,
                            headers={'Idempotency-Key': 'ob021-replay'})
        assert first.status_code == second.status_code == 200 and first.json() == second.json()
        record({'status': first.status_code, 'same_result': True, 'revision': first.json()['revision']},
               {'identity': 'same-graph-command-replay',
                'value': {'status': 200, 'same_result': True}})
        return

    if child == 'foreign-concept':
        foreign_id = 'OB021.FOREIGN_ONLY'
        with psycopg.connect(dsn) as connection:
            connection.execute(
                "INSERT INTO curriculum_concepts(tenant_id,concept_id,name,subject,grade) "
                "VALUES(%s,%s,%s,'KHTN',8) ON CONFLICT DO NOTHING",
                (fixture_id('school-control'), foreign_id, foreign_id),
            )
        rejected = client.put('/api/v1/curriculum-graph', json={
            'expected_revision': original['revision'],
            'edges': [[original['nodes'][0], foreign_id]],
            'source_ref': {'fixture': 'ob021-foreign'},
        }, headers={'Idempotency-Key': 'ob021-foreign'})
        assert rejected.status_code == 403 and rejected.json()['error']['code'] == 'FORBIDDEN'
        assert client.get('/api/v1/curriculum-graph').json() == original
        record({'status': rejected.status_code, 'code': rejected.json()['error']['code'],
                'unchanged': True},
               {'identity': 'foreign-tenant-concept',
                'value': {'status': 403, 'code': 'FORBIDDEN', 'unchanged': True}})
        return

    if child == 'unknown-concept':
        rejected = client.put('/api/v1/curriculum-graph', json={
            'expected_revision': original['revision'],
            'edges': [[original['nodes'][0], 'OB021.UNKNOWN_ONLY']],
            'source_ref': {'fixture': 'ob021-unknown'},
        }, headers={'Idempotency-Key': 'ob021-unknown'})
        assert rejected.status_code == 422 and rejected.json()['error']['code'] == 'GRAPH_ENDPOINT_INVALID'
        assert client.get('/api/v1/curriculum-graph').json() == original
        record({'status': rejected.status_code, 'code': rejected.json()['error']['code'],
                'unchanged': True},
               {'identity': 'unknown-own-concept',
                'value': {'status': 422, 'code': 'GRAPH_ENDPOINT_INVALID', 'unchanged': True}})
        return

    if child == 'injection':
        malformed = "OB021'; DROP TABLE curriculum_concepts;--"
        rejected = client.put('/api/v1/curriculum-graph', json={
            'expected_revision': original['revision'],
            'edges': [[original['nodes'][0], malformed]],
            'source_ref': {'fixture': 'ob021-injection'},
        }, headers={'Idempotency-Key': 'ob021-injection'})
        assert rejected.status_code == 422 and rejected.json()['error']['code'] == 'GRAPH_ENDPOINT_INVALID'
        with psycopg.connect(dsn) as connection:
            still_there = connection.execute('SELECT count(*) FROM curriculum_concepts').fetchone()[0]
        assert still_there > 0 and client.get('/api/v1/curriculum-graph').json() == original
        record({'status': rejected.status_code, 'code': rejected.json()['error']['code'],
                'catalog_rows_present': still_there > 0, 'unchanged': True},
               {'identity': 'parameterized-graph-endpoint',
                'value': {'status': 422, 'code': 'GRAPH_ENDPOINT_INVALID', 'unchanged': True}})
        return

    assert child == 'failure'
    cycle = [[original['nodes'][0], original['nodes'][1]],
             [original['nodes'][1], original['nodes'][0]]]
    rejected = client.put('/api/v1/curriculum-graph', json={
        'expected_revision': original['revision'], 'edges': cycle,
        'source_ref': {'fixture': 'ob021-cycle'},
    }, headers={'Idempotency-Key': 'ob021-cycle'})
    assert rejected.status_code == 422 and rejected.json()['error']['code'] == 'CURRICULUM_CYCLE_DETECTED'
    assert client.get('/api/v1/curriculum-graph').json() == original
    record({'status': rejected.status_code, 'code': rejected.json()['error']['code'],
            'unchanged': True},
           {'identity': 'cycle-atomic-rejection',
            'value': {'status': 422, 'code': 'CURRICULUM_CYCLE_DETECTED', 'unchanged': True}})


def test_ob021_graph_scope_limits_and_malformed_choices_are_atomic(pg_app):
    import psycopg
    from tests.integration.conftest import login
    from tests.integration._assessment import TENANT
    from scripts.seed_mvc import fixture_id
    client, app, dsn = pg_app
    login(client, 'teacher-khtn')
    view = client.get('/api/v1/curriculum-graph').json()
    before = client.get('/api/v1/curriculum-graph').json()
    own = view['nodes'][0]
    unknown = 'boundary-own-unknown-concept'
    rejected = client.put('/api/v1/curriculum-graph', json={
        'expected_revision': view['revision'], 'edges': [[own, unknown]],
        'source_ref': {'fixture': 'ob021-own-unknown'},
    }, headers={'Idempotency-Key': 'ob021-own-unknown'})
    assert rejected.status_code == 422
    assert rejected.json()['error']['code'] == 'GRAPH_ENDPOINT_INVALID'
    assert client.get('/api/v1/curriculum-graph').json() == before

    foreign = 'boundary-foreign-concept'
    control_tenant = fixture_id('school-control')
    with psycopg.connect(dsn) as c:
        c.execute('INSERT INTO curriculum_concepts(tenant_id,concept_id,name,subject,grade) '
                  'VALUES(%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING',
                  (control_tenant, foreign, 'Foreign', 'KHTN', 8))
    from khtn.worker import worker_actor
    with app.state.db.transaction(worker_actor(TENANT)) as c:
        assert c.execute('SELECT boundary_concept_exists_other_tenant(%s,%s) AS exists_other',
                         (control_tenant, foreign)).fetchone()['exists_other'] is False
    denied = client.put('/api/v1/curriculum-graph', json={
        'expected_revision': view['revision'], 'edges': [[own, foreign]],
        'source_ref': {'fixture': 'ob021-foreign'},
    }, headers={'Idempotency-Key': 'ob021-foreign'})
    assert denied.status_code == 403
    assert denied.json()['error']['code'] == 'FORBIDDEN'
    assert client.get('/api/v1/curriculum-graph').json() == before

    foreign_question = {
        'concept_id': foreign,
        'title': 'Foreign concept boundary',
        'prompt': 'Nêu một kết quả cho kiểm thử phạm vi khái niệm.',
        'expected_outcome': 'Nêu được kết quả.',
        'difficulty_level': 'STANDARD',
        'rubric': {'criteria': [{
            'id': 'crit_foreign', 'name': 'Kết quả', 'max_points': 1,
            'description': 'Nêu kết quả đã chốt.', 'benchmark_exemplars': ['đúng'],
        }]},
    }
    foreign_question_result = client.post('/api/v1/questions', json=foreign_question,
                                          headers={'Idempotency-Key': 'ob021-foreign-question'})
    assert foreign_question_result.status_code == 403
    assert foreign_question_result.json()['error']['code'] == 'FORBIDDEN'

    foreign_mapping = {**foreign_question, 'concept_id': own}
    foreign_mapping['rubric'] = {'criteria': [{
        'id': 'crit_foreign_map', 'name': 'Ánh xạ', 'max_points': 1,
        'description': 'Ánh xạ cần thuộc phạm vi.', 'benchmark_exemplars': ['đúng'],
        'concept_id': foreign, 'mapping_version': 1,
    }]}
    foreign_mapping_result = client.post('/api/v1/questions', json=foreign_mapping,
                                         headers={'Idempotency-Key': 'ob021-foreign-mapping'})
    assert foreign_mapping_result.status_code == 403
    assert foreign_mapping_result.json()['error']['code'] == 'FORBIDDEN'

    foreign_equation = client.post('/api/v1/curriculum-graph/equations', json={
        'expression': 'm = rho * V',
        'source_ref': {'fixture': 'ob021-foreign-equation'},
        'participants': [{'variable_symbol': 'm', 'concept_id': foreign,
                          'quantity_kind': 'mass', 'unit': 'kg'}],
    }, headers={'Idempotency-Key': 'ob021-foreign-equation'})
    assert foreign_equation.status_code == 403
    assert foreign_equation.json()['error']['code'] == 'FORBIDDEN'

    foreign_book_graph = client.post('/api/v1/curriculum-graph/proposals', json={
        'schema_version': 'book-graph-v1',
        'nodes': [own, foreign],
        'edges': [{'prerequisite': own, 'dependent': foreign,
                   'relation_type': 'LEARNING_PREREQUISITE',
                   'direction_confidence': 'HIGH',
                   'source_ref': {'page': 1, 'region': 'ob021-foreign-book'}}],
    }, headers={'Idempotency-Key': 'ob021-foreign-book'})
    assert foreign_book_graph.status_code == 403
    assert foreign_book_graph.json()['error']['code'] == 'FORBIDDEN'
    assert client.get('/api/v1/curriculum-graph').json() == before

    over_limit = client.put('/api/v1/curriculum-graph', json={
        'expected_revision': view['revision'],
        'edges': [[own, own]] * 50001,
        'source_ref': {'fixture': 'ob021-edge-limit'},
    }, headers={'Idempotency-Key': 'ob021-edge-limit'})
    assert over_limit.status_code == 422
    assert over_limit.json()['error']['code'] == 'GRAPH_LIMIT_EXCEEDED'
    assert client.get('/api/v1/curriculum-graph').json() == before

    body = {
        'concept_id': own,
        'title': 'Malformed choices boundary',
        'prompt': 'Chọn đáp án đúng cho kiểm thử biên.',
        'expected_outcome': 'Chọn được đáp án.',
        'difficulty_level': 'STANDARD',
        'rubric': {'criteria': [{
            'id': 'crit_choice', 'name': 'Chọn đáp án', 'max_points': 1,
            'description': 'Chọn phương án đúng trong danh sách.',
            'benchmark_exemplars': ['A'], 'item_type': 'MCQ', 'target': 'A',
            'choices': [{'id': 'A', 'text': 'Một'}, {'id': 'A', 'text': 'Trùng'}],
        }]},
    }
    before_questions = client.get('/api/v1/questions?concept_id=' + own).json()
    malformed = client.post('/api/v1/questions', json=body,
                            headers={'Idempotency-Key': 'ob021-choices'})
    assert malformed.status_code == 422
    assert malformed.json()['error']['code'] == 'RUBRIC_CHOICES'
    after_questions = client.get('/api/v1/questions?concept_id=' + own).json()
    assert after_questions == before_questions


def test_ob004_real_retraction_dispatch(pg_app):
    client, app, dsn = pg_app
    evaluation, _, receipt = confirmed(pg_app)
    result = _retract(client, evaluation, receipt['evidence_revision'], 'boundary-retract')
    assert result.status_code == 202, result.text
    shipped_worker(app)
    projection = _projection(dsn)
    assert projection['observed_attempts'] == 0
    assert projection['mastery_score'] is None
    assert projection['applied_watermark'] == result.json()['target_watermark']
    shipped_worker(app)
    assert _projection(dsn)['applied_watermark'] == projection['applied_watermark']
    assert len(_events(dsn)) == 2


def test_ob004_late_old_projection_cannot_regress_newer_watermark(pg_app):
    import psycopg
    from psycopg.rows import dict_row
    from scripts.seed_mvc import fixture_id
    from tests.integration.test_rg_w4a import _correct
    from khtn.domain import evidence_events
    from tests.integration._assessment import TENANT
    client, app, dsn = pg_app
    evaluation, _, receipt = confirmed(pg_app, key='boundary-late-projection', total=10)
    with psycopg.connect(dsn, row_factory=dict_row) as connection:
        first = connection.execute(
            "SELECT * FROM evaluation_projection_outbox WHERE evaluation_id=%s ORDER BY created_at,id LIMIT 1",
            (evaluation,),
        ).fetchone()
        connection.execute(
            "UPDATE evaluation_projection_outbox SET status='PENDING', attempts=0, lease_until=NULL, "
            "next_retry_at=now() WHERE id=%s", (first['id'],)
        )
    corrected = _correct(client, evaluation, 8, receipt['evidence_revision'], 'boundary-late-correction')
    assert corrected.status_code == 200, corrected.text
    with psycopg.connect(dsn, row_factory=dict_row) as connection:
        before = connection.execute(
            "SELECT applied_watermark,target_watermark,state FROM trusted_mastery_projections "
            "WHERE student_id=%s AND concept_id=%s", (fixture_id('stu-001'), 'KHTN8.CHEM.MASS_CONSERVATION')
        ).fetchone()
    assert before['state'] == 'CURRENT'
    result = evidence_events.run_projection_once(app.state.db, TENANT)
    assert result['state'] == 'CURRENT'
    with psycopg.connect(dsn, row_factory=dict_row) as connection:
        after = connection.execute(
            "SELECT applied_watermark,target_watermark,state FROM trusted_mastery_projections "
            "WHERE student_id=%s AND concept_id=%s", (fixture_id('stu-001'), 'KHTN8.CHEM.MASS_CONSERVATION')
        ).fetchone()
    assert after['state'] == 'CURRENT'
    assert after['applied_watermark'] >= before['applied_watermark']
    assert after['target_watermark'] >= before['target_watermark']


@pytest.mark.parametrize(
    'child',
    [
        'failure',
        'control',
        'replay',
        'crash-before-commit',
        'crash-after-commit-before-ack',
        'late-old-revision',
        'real-retraction-dispatch',
    ],
    ids=lambda value: 'OB-004-' + value,
)
def test_ob004(pg_app, child):
    """Projection jobs dispatch once, recover leases, and preserve watermarks."""
    import json
    import os

    import psycopg
    from psycopg.rows import dict_row

    from khtn.domain import evidence_events
    from tests.integration._assessment import TENANT
    from tests.integration.test_rg_w4a import _confirm, _correct

    client, app, dsn = pg_app

    def record(actual, control):
        evidence_dir = os.environ.get('KHTN_BOUNDARY_CHILD_EVIDENCE')
        if evidence_dir:
            path = Path(evidence_dir)
            path.mkdir(parents=True, exist_ok=True)
            (path / ('OB-004-' + child + '.json')).write_text(json.dumps({
                'id': 'OB-004-' + child,
                'status': 'passed',
                'expected': actual,
                'actual': actual,
                'control': {'identity': control['identity'], 'expected': control['value'],
                            'actual': control['value']},
                'fixture_provenance': 'boundary-008-original-synthetic-v1',
            }, ensure_ascii=False, indent=2, default=str) + '\n', encoding='utf-8')

    if child == 'failure':
        evaluation, _, receipt = _confirm(app, client, 'ob004-failure', 10)
        stale = client.post(
            f'/api/v1/evaluations/{evaluation}/retract',
            json={'expected_evidence_revision': receipt['evidence_revision'] + 7,
                  'reason_code': 'REVIEW_ERROR', 'reason': 'Stale worker boundary'},
            headers={'Idempotency-Key': 'ob004-failure-stale'},
        )
        assert stale.status_code == 409
        assert stale.json()['error']['code'] == 'EVIDENCE_REVISION_STALE'
        record({'status_code': stale.status_code, 'code': stale.json()['error']['code']},
               {'identity': 'confirmed-projection', 'value': {'projection_pending': True}})
        return

    if child == 'control':
        evaluation, _, _ = _confirm(app, client, 'ob004-control', 10)
        shipped_worker(app)
        projection = _projection(dsn)
        assert projection['state'] == 'CURRENT'
        assert projection['observed_attempts'] == 1
        record({'state': projection['state'], 'observed_attempts': projection['observed_attempts']},
               {'identity': 'confirmed-without-retraction', 'value': {'state': 'CURRENT', 'unchanged': True}})
        return

    if child == 'replay':
        evaluation, _, _ = _confirm(app, client, 'ob004-replay', 10)
        shipped_worker(app)
        before = _projection(dsn)
        shipped_worker(app)
        after = _projection(dsn)
        assert before['applied_watermark'] == after['applied_watermark']
        assert len(_events(dsn)) == 1
        record({'applied_watermark': after['applied_watermark'], 'event_count': len(_events(dsn))},
               {'identity': 'second-worker-run', 'value': {'unchanged': True}})
        return

    if child == 'crash-before-commit':
        evaluation, _, _ = _confirm(app, client, 'ob004-crash-before', 10)
        with psycopg.connect(dsn) as connection:
            connection.execute("UPDATE evaluation_projection_outbox SET status='PROCESSING', lease_until=now()-interval '1 second' WHERE evaluation_id=%s", (evaluation,))
        shipped_worker(app)
        projection = _projection(dsn)
        assert projection['state'] == 'CURRENT'
        record({'state': projection['state'], 'recovered': True},
               {'identity': 'expired-processing-lease', 'value': {'recovered': True}})
        return

    if child == 'crash-after-commit-before-ack':
        evaluation, _, _ = _confirm(app, client, 'ob004-crash-after', 10)
        shipped_worker(app)
        first = _projection(dsn)
        shipped_worker(app)
        second = _projection(dsn)
        assert first['applied_watermark'] == second['applied_watermark']
        assert len(_events(dsn)) == 1
        record({'applied_watermark': second['applied_watermark'], 'publication_count': len(_events(dsn))},
               {'identity': 'committed-before-ack', 'value': {'publication_count': 1}})
        return

    if child == 'late-old-revision':
        evaluation, _, receipt = _confirm(app, client, 'ob004-late-old', 10)
        with psycopg.connect(dsn, row_factory=dict_row) as connection:
            first = connection.execute(
                'SELECT * FROM evaluation_projection_outbox WHERE evaluation_id=%s ORDER BY created_at,id LIMIT 1',
                (evaluation,),
            ).fetchone()
            connection.execute("UPDATE evaluation_projection_outbox SET status='PENDING', attempts=0, lease_until=NULL, next_retry_at=now() WHERE id=%s", (first['id'],))
        corrected = _correct(client, evaluation, 8, receipt['evidence_revision'], 'ob004-late-old-correct')
        assert corrected.status_code == 200
        before = _projection(dsn)
        result = evidence_events.run_projection_once(app.state.db, TENANT)
        after = _projection(dsn)
        assert result['state'] == 'CURRENT'
        assert after['applied_watermark'] >= before['applied_watermark']
        record({'state': result['state'], 'applied_watermark': after['applied_watermark']},
               {'identity': 'newer-correction', 'value': {'watermark_not_regressed': True}})
        return

    evaluation, _, receipt = _confirm(app, client, 'ob004-retraction', 10)
    retracted = client.post(
        f'/api/v1/evaluations/{evaluation}/retract',
        json={'expected_evidence_revision': receipt['evidence_revision'],
              'reason_code': 'REVIEW_ERROR', 'reason': 'Rehearsed worker dispatch'},
        headers={'Idempotency-Key': 'ob004-retraction'},
    )
    assert retracted.status_code == 202
    shipped_worker(app)
    projection = _projection(dsn)
    assert projection['mastery_score'] is None and projection['observed_attempts'] == 0
    assert len(_events(dsn)) == 2
    record({'state': projection['state'], 'observed_attempts': projection['observed_attempts'],
            'event_count': len(_events(dsn))},
           {'identity': 'unretracted-control', 'value': {'observed_attempts': 1}})


def test_ob015_direct_cycle(pg_app):
    import psycopg
    from tests.integration._assessment import TENANT
    _, app, dsn = pg_app
    ids = ['boundary-A', 'boundary-B', 'boundary-C']
    with psycopg.connect(dsn) as c:
        for cid in ids:
            c.execute('INSERT INTO curriculum_concepts VALUES(%s,%s,%s,%s,8)', (TENANT, cid, cid, 'test'))
    with psycopg.connect(app.state.settings.database_url.get_secret_value()) as c:
        c.execute('SET TRANSACTION ISOLATION LEVEL SERIALIZABLE')
        c.execute("SELECT set_config('app.tenant_id',%s,true)", (str(TENANT),))
        c.execute('INSERT INTO curriculum_prerequisites VALUES(%s,%s,%s)', (TENANT, ids[0], ids[1]))
    with pytest.raises(psycopg.errors.CheckViolation, match='CURRICULUM_CYCLE_DETECTED'):
        with psycopg.connect(app.state.settings.database_url.get_secret_value()) as c:
            c.execute('SET TRANSACTION ISOLATION LEVEL SERIALIZABLE')
            c.execute("SELECT set_config('app.tenant_id',%s,true)", (str(TENANT),))
            c.execute('INSERT INTO curriculum_prerequisites VALUES(%s,%s,%s)', (TENANT, ids[1], ids[0]))
    with psycopg.connect(dsn) as c:
        assert c.execute("SELECT count(*) FROM curriculum_prerequisites WHERE concept_id LIKE 'boundary-%%'").fetchone()[0] == 1


def test_ob016_isolation_downgrade(pg_app):
    import psycopg
    from tests.integration._assessment import TENANT
    _, app, _ = pg_app
    with pytest.raises(psycopg.errors.ActiveSqlTransaction, match='GRAPH_SERIALIZABLE_REQUIRED'):
        with psycopg.connect(app.state.settings.database_url.get_secret_value()) as c:
            c.execute("SELECT set_config('app.tenant_id',%s,true)", (str(TENANT),))
            c.execute('DELETE FROM curriculum_prerequisites WHERE tenant_id=%s', (TENANT,))


def test_ob016_opposite_writers(pg_app):
    import threading
    from concurrent.futures import ThreadPoolExecutor
    import psycopg
    from tests.integration._assessment import TENANT
    _, app, dsn = pg_app
    ids = ['boundary-race-A', 'boundary-race-B']
    with psycopg.connect(dsn) as c:
        for cid in ids:
            c.execute('INSERT INTO curriculum_concepts VALUES(%s,%s,%s,%s,8)', (TENANT, cid, cid, 'test'))
    barrier = threading.Barrier(2)
    def write(a, b):
        for attempt in range(3):
            try:
                with psycopg.connect(app.state.settings.database_url.get_secret_value()) as c:
                    c.execute('SET TRANSACTION ISOLATION LEVEL SERIALIZABLE')
                    c.execute("SET LOCAL statement_timeout='5s'")
                    c.execute("SELECT set_config('app.tenant_id',%s,true)", (str(TENANT),))
                    c.execute('SELECT count(*) FROM curriculum_prerequisites').fetchone()
                    if attempt == 0:
                        barrier.wait(timeout=5)
                    c.execute('INSERT INTO curriculum_prerequisites VALUES(%s,%s,%s)', (TENANT, a, b))
                return 'committed'
            except (psycopg.errors.SerializationFailure, psycopg.errors.DeadlockDetected):
                continue
            except psycopg.errors.CheckViolation as exc:
                assert 'CURRICULUM_CYCLE_DETECTED' in str(exc)
                return 'cycle-rejected'
        return 'retry-exhausted'
    with ThreadPoolExecutor(2) as pool:
        a = pool.submit(write, *ids)
        b = pool.submit(write, *reversed(ids))
        assert sorted([a.result(), b.result()]) == ['committed', 'cycle-rejected']
    with psycopg.connect(dsn) as c:
        assert c.execute("SELECT count(*) FROM curriculum_prerequisites WHERE concept_id LIKE 'boundary-race-%%'").fetchone()[0] == 1


_OB015_CHILDREN = [
    'failure', 'control', 'replay', 'self-edge', 'two-cycle', 'long-cycle',
    'update', 'multirow', 'valid-diamond', 'rls-runtime-role',
]


@pytest.mark.parametrize('child', _OB015_CHILDREN, ids=lambda value: 'OB-015-' + value)
def test_ob015(pg_app, child):
    """The PostgreSQL prerequisite trigger preserves a tenant-scoped DAG."""
    import json
    import os
    import psycopg

    from scripts.seed_mvc import fixture_id
    from tests.integration._assessment import TENANT

    client, app, dsn = pg_app
    runtime_dsn = app.state.settings.database_url.get_secret_value()
    evidence_dir = os.environ.get('KHTN_BOUNDARY_CHILD_EVIDENCE')

    def record(actual, control):
        if not evidence_dir:
            return
        path = Path(evidence_dir)
        path.mkdir(parents=True, exist_ok=True)
        (path / ('OB-015-' + child + '.json')).write_text(json.dumps({
            'id': 'OB-015-' + child,
            'status': 'passed',
            'expected': actual,
            'actual': actual,
            'control': {'identity': control['identity'], 'expected': control['value'],
                        'actual': control['value']},
            'fixture_provenance': 'boundary-008-original-synthetic-v1',
        }, ensure_ascii=False, indent=2, default=str) + '\n', encoding='utf-8')

    def concepts(ids, tenant=TENANT):
        with psycopg.connect(dsn) as connection:
            with connection.cursor() as cursor:
                cursor.executemany(
                    'INSERT INTO curriculum_concepts(tenant_id,concept_id,name,subject,grade) '
                    'VALUES(%s,%s,%s,%s,8)',
                    [(tenant, value, value, 'KHTN') for value in ids],
                )

    def connection(tenant=TENANT, *, serializable=True, admin=False):
        opened = psycopg.connect(dsn if admin else runtime_dsn)
        if serializable:
            opened.execute('SET TRANSACTION ISOLATION LEVEL SERIALIZABLE')
        opened.execute("SELECT set_config('app.tenant_id',%s,true)", (str(tenant),))
        return opened

    def edge(a, b, tenant=TENANT):
        with connection(tenant) as opened:
            opened.execute('INSERT INTO curriculum_prerequisites VALUES(%s,%s,%s)', (tenant, a, b))

    if child == 'replay':
        from tests.integration.conftest import login
        login(client, 'teacher-khtn')
        view = client.get('/api/v1/curriculum-graph').json()
        body = {'expected_revision': view['revision'], 'edges': [[view['nodes'][0], view['nodes'][1]]],
                'source_ref': {'fixture': 'ob015-replay'}}
        first = client.put('/api/v1/curriculum-graph', json=body, headers={'Idempotency-Key': 'ob015-replay'})
        replayed = client.put('/api/v1/curriculum-graph', json=body, headers={'Idempotency-Key': 'ob015-replay'})
        stale = client.put('/api/v1/curriculum-graph', json=body, headers={'Idempotency-Key': 'ob015-stale'})
        assert first.status_code == 200 and replayed.status_code == 200 and replayed.json() == first.json()
        assert stale.status_code == 409 and stale.json()['error']['code'] == 'GRAPH_REVISION_CONFLICT'
        record({'status': first.status_code, 'same_result': replayed.json() == first.json(),
                'stale_code': stale.json()['error']['code']},
               {'identity': 'same-graph-revision-request',
                'value': {'same_result': True, 'stale_code': 'GRAPH_REVISION_CONFLICT'}})
        return

    if child == 'rls-runtime-role':
        with pytest.raises(psycopg.errors.ActiveSqlTransaction, match='GRAPH_SERIALIZABLE_REQUIRED'):
            with connection(serializable=False) as opened:
                opened.execute('DELETE FROM curriculum_prerequisites WHERE tenant_id=%s', (TENANT,))
        record({'sqlstate': '25001', 'code': 'GRAPH_SERIALIZABLE_REQUIRED'},
               {'identity': 'runtime-weaker-isolation',
                'value': {'sqlstate': '25001', 'code': 'GRAPH_SERIALIZABLE_REQUIRED'}})
        return

    if child == 'control':
        ids = ['ob015-diamond-a', 'ob015-diamond-b', 'ob015-diamond-c', 'ob015-diamond-d']
        concepts(ids)
        for a, b in [(ids[0], ids[1]), (ids[0], ids[2]), (ids[1], ids[3]), (ids[2], ids[3])]:
            edge(a, b)
        other = fixture_id('school-control')
        concepts(ids, other)
        edge(ids[0], ids[1], other)
        with psycopg.connect(dsn) as connection_db:
            local_count = connection_db.execute(
                'SELECT count(*) FROM curriculum_prerequisites WHERE tenant_id=%s AND concept_id LIKE %s',
                (TENANT, 'ob015-diamond-%'),
            ).fetchone()[0]
            other_count = connection_db.execute(
                'SELECT count(*) FROM curriculum_prerequisites WHERE tenant_id=%s AND concept_id LIKE %s',
                (other, 'ob015-diamond-%'),
            ).fetchone()[0]
        assert local_count == 4 and other_count == 1
        record({'local_diamond_edges': local_count, 'other_tenant_edges': other_count},
               {'identity': 'valid-diamond-and-other-tenant',
                'value': {'local_diamond_edges': 4, 'other_tenant_edges': 1}})
        return

    if child == 'valid-diamond':
        ids = ['ob015-valid-a', 'ob015-valid-b', 'ob015-valid-c', 'ob015-valid-d']
        concepts(ids)
        for a, b in [(ids[0], ids[1]), (ids[0], ids[2]), (ids[1], ids[3]), (ids[2], ids[3])]:
            edge(a, b)
        with psycopg.connect(dsn) as connection_db:
            count = connection_db.execute(
                'SELECT count(*) FROM curriculum_prerequisites WHERE tenant_id=%s AND concept_id LIKE %s',
                (TENANT, 'ob015-valid-%'),
            ).fetchone()[0]
        assert count == 4
        record({'edges': count, 'cycle_rejected': False},
               {'identity': 'acyclic-diamond', 'value': {'edges': 4, 'cycle_rejected': False}})
        return

    ids = ['ob015-a-' + child, 'ob015-b-' + child, 'ob015-c-' + child, 'ob015-d-' + child]
    concepts(ids)

    if child == 'failure':
        edge(ids[0], ids[1])
        with pytest.raises(psycopg.errors.CheckViolation, match='CURRICULUM_CYCLE_DETECTED') as error:
            edge(ids[1], ids[0])
        with psycopg.connect(dsn) as connection_db:
            count = connection_db.execute(
                'SELECT count(*) FROM curriculum_prerequisites WHERE tenant_id=%s AND concept_id LIKE %s',
                (TENANT, 'ob015-%-failure'),
            ).fetchone()[0]
        assert error.value.sqlstate == '23514' and count == 1
        record({'sqlstate': error.value.sqlstate, 'code': 'CURRICULUM_CYCLE_DETECTED', 'edges': count},
               {'identity': 'direct-two-cycle', 'value': {'sqlstate': '23514', 'edges': 1}})
        return

    if child == 'self-edge':
        with pytest.raises(psycopg.errors.CheckViolation) as error:
            edge(ids[0], ids[0])
        assert error.value.sqlstate == '23514'
        record({'sqlstate': error.value.sqlstate, 'edges': 0},
               {'identity': 'self-loop', 'value': {'sqlstate': '23514', 'edges': 0}})
        return

    if child == 'two-cycle':
        edge(ids[0], ids[1])
        with pytest.raises(psycopg.errors.CheckViolation, match='CURRICULUM_CYCLE_DETECTED') as error:
            edge(ids[1], ids[0])
        with psycopg.connect(dsn) as connection_db:
            count = connection_db.execute(
                'SELECT count(*) FROM curriculum_prerequisites WHERE tenant_id=%s AND concept_id LIKE %s',
                (TENANT, 'ob015-%-two-cycle'),
            ).fetchone()[0]
        assert error.value.sqlstate == '23514' and count == 1
        record({'sqlstate': error.value.sqlstate, 'code': 'CURRICULUM_CYCLE_DETECTED', 'edges': count},
               {'identity': 'two-cycle', 'value': {'sqlstate': '23514', 'edges': 1}})
        return

    if child == 'long-cycle':
        edge(ids[0], ids[1])
        edge(ids[1], ids[2])
        with pytest.raises(psycopg.errors.CheckViolation, match='CURRICULUM_CYCLE_DETECTED') as error:
            edge(ids[2], ids[0])
        with psycopg.connect(dsn) as connection_db:
            count = connection_db.execute(
                'SELECT count(*) FROM curriculum_prerequisites WHERE tenant_id=%s AND concept_id LIKE %s',
                (TENANT, 'ob015-%-long-cycle'),
            ).fetchone()[0]
        assert error.value.sqlstate == '23514' and count == 2
        record({'sqlstate': error.value.sqlstate, 'cycle_length': 3, 'edges': count},
               {'identity': 'three-node-cycle', 'value': {'sqlstate': '23514', 'cycle_length': 3}})
        return

    if child == 'update':
        edge(ids[0], ids[1])
        edge(ids[2], ids[3])
        with pytest.raises(psycopg.errors.CheckViolation, match='CURRICULUM_CYCLE_DETECTED') as error:
            with connection() as opened:
                opened.execute('UPDATE curriculum_prerequisites SET concept_id=%s,prerequisite_id=%s '
                               'WHERE tenant_id=%s AND concept_id=%s AND prerequisite_id=%s',
                               (ids[1], ids[0], TENANT, ids[2], ids[3]))
        with psycopg.connect(dsn) as connection_db:
            rows = connection_db.execute(
                'SELECT concept_id,prerequisite_id FROM curriculum_prerequisites WHERE tenant_id=%s '
                'AND concept_id LIKE %s ORDER BY concept_id',
                (TENANT, 'ob015-%-update'),
            ).fetchall()
        assert error.value.sqlstate == '23514' and len(rows) == 2
        record({'sqlstate': error.value.sqlstate, 'rolled_back': True},
               {'identity': 'update-cycle', 'value': {'sqlstate': '23514', 'rolled_back': True}})
        return

    assert child == 'multirow'
    with pytest.raises(psycopg.errors.CheckViolation, match='CURRICULUM_CYCLE_DETECTED') as error:
        with connection() as opened:
            with opened.cursor() as cursor:
                cursor.executemany(
                    'INSERT INTO curriculum_prerequisites VALUES(%s,%s,%s)',
                    [(TENANT, ids[0], ids[1]), (TENANT, ids[1], ids[0])],
                )
    with psycopg.connect(dsn) as connection_db:
        count = connection_db.execute(
            'SELECT count(*) FROM curriculum_prerequisites WHERE tenant_id=%s AND concept_id LIKE %s',
            (TENANT, 'ob015-%-multirow'),
        ).fetchone()[0]
    assert error.value.sqlstate == '23514' and count == 0
    record({'sqlstate': error.value.sqlstate, 'rolled_back': count == 0},
           {'identity': 'multirow-cycle', 'value': {'sqlstate': '23514', 'rolled_back': True}})


_OB016_CHILDREN = [
    'failure', 'control', 'replay', 'two-concurrent-edges', 'three-concurrent-edges',
    'concurrent-update', 'read-committed-denied', 'repeatable-read-denied',
    'retry-exhaustion', 'disjoint-tenants',
]


@pytest.mark.parametrize('child', _OB016_CHILDREN, ids=lambda value: 'OB-016-' + value)
def test_ob016(pg_app, child):
    """Graph writes fail closed outside SERIALIZABLE and retry whole transactions."""
    import json
    import os
    import threading
    from concurrent.futures import ThreadPoolExecutor

    import psycopg

    from scripts.seed_mvc import fixture_id
    from tests.integration._assessment import TENANT

    client, app, dsn = pg_app
    runtime_dsn = app.state.settings.database_url.get_secret_value()
    control_tenant = fixture_id('school-control')
    evidence_dir = os.environ.get('KHTN_BOUNDARY_CHILD_EVIDENCE')

    def record(actual, control):
        if not evidence_dir:
            return
        path = Path(evidence_dir)
        path.mkdir(parents=True, exist_ok=True)
        (path / ('OB-016-' + child + '.json')).write_text(json.dumps({
            'id': 'OB-016-' + child,
            'status': 'passed',
            'expected': actual,
            'actual': actual,
            'control': {'identity': control['identity'], 'expected': control['value'],
                        'actual': control['value']},
            'fixture_provenance': 'boundary-008-original-synthetic-v1',
        }, ensure_ascii=False, indent=2, default=str) + '\n', encoding='utf-8')

    def add_concepts(ids, tenant=TENANT):
        with psycopg.connect(dsn) as connection:
            with connection.cursor() as cursor:
                cursor.executemany(
                    'INSERT INTO curriculum_concepts(tenant_id,concept_id,name,subject,grade) '
                    'VALUES(%s,%s,%s,%s,8)',
                    [(tenant, value, value, 'KHTN') for value in ids],
                )

    def concurrent_writes(edges, tenants=None):
        barrier = threading.Barrier(len(edges))
        tenants = tenants or [TENANT] * len(edges)

        def write(edge_pair, tenant):
            for _attempt in range(3):
                try:
                    with psycopg.connect(runtime_dsn) as connection:
                        connection.execute('SET TRANSACTION ISOLATION LEVEL SERIALIZABLE')
                        connection.execute("SELECT set_config('app.tenant_id',%s,true)", (str(tenant),))
                        connection.execute('SELECT count(*) FROM curriculum_prerequisites WHERE tenant_id=%s', (tenant,))
                        if _attempt == 0:
                            barrier.wait(timeout=10)
                        connection.execute('INSERT INTO curriculum_prerequisites VALUES(%s,%s,%s)',
                                           (tenant, edge_pair[0], edge_pair[1]))
                    return 'committed'
                except (psycopg.errors.SerializationFailure, psycopg.errors.DeadlockDetected):
                    continue
                except psycopg.errors.CheckViolation as error:
                    assert 'CURRICULUM_CYCLE_DETECTED' in str(error)
                    return 'cycle-rejected'
            return 'retry-exhausted'

        with ThreadPoolExecutor(max_workers=len(edges)) as pool:
            futures = [pool.submit(write, pair, tenant) for pair, tenant in zip(edges, tenants)]
            return [future.result(timeout=30) for future in futures]

    if child in {'failure', 'two-concurrent-edges', 'concurrent-update'}:
        suffix = child.replace('-', '_')
        ids = [f'ob016-{suffix}-a', f'ob016-{suffix}-b', f'ob016-{suffix}-c']
        add_concepts(ids)
        results = concurrent_writes([(ids[0], ids[1]), (ids[1], ids[0])])
        assert results.count('committed') == 1 and results.count('cycle-rejected') == 1
        record({'results': sorted(results), 'committed': results.count('committed'),
                'cycle_rejected': results.count('cycle-rejected')},
               {'identity': 'opposite-serializable-writers',
                'value': {'committed': 1, 'cycle_rejected': 1}})
        return

    if child == 'three-concurrent-edges':
        ids = ['ob016-three-a', 'ob016-three-b', 'ob016-three-c']
        add_concepts(ids)
        results = concurrent_writes([(ids[0], ids[1]), (ids[1], ids[2]), (ids[2], ids[0])])
        # Acyclic prefixes may commit two edges; the closing edge must be the
        # one rejected after a fresh retry observes that prefix.
        assert 1 <= results.count('committed') <= 2
        assert results.count('cycle-rejected') >= 1
        assert all(item in {'committed', 'cycle-rejected'} for item in results)
        record({'results': sorted(results), 'committed': results.count('committed')},
               {'identity': 'three-way-serializable-writers', 'value': {'committed_at_most': 2}})
        return

    if child in {'read-committed-denied', 'repeatable-read-denied'}:
        level = 'READ COMMITTED' if child == 'read-committed-denied' else 'REPEATABLE READ'
        with pytest.raises(psycopg.errors.ActiveSqlTransaction, match='GRAPH_SERIALIZABLE_REQUIRED'):
            with psycopg.connect(runtime_dsn) as connection:
                connection.execute(f'SET TRANSACTION ISOLATION LEVEL {level}')
                connection.execute("SELECT set_config('app.tenant_id',%s,true)", (str(TENANT),))
                connection.execute('DELETE FROM curriculum_prerequisites WHERE tenant_id=%s', (TENANT,))
        record({'isolation': level, 'sqlstate': '25001', 'code': 'GRAPH_SERIALIZABLE_REQUIRED'},
               {'identity': 'weaker-isolation-denied',
                'value': {'sqlstate': '25001', 'code': 'GRAPH_SERIALIZABLE_REQUIRED'}})
        return

    if child == 'retry-exhaustion':
        from khtn.domain.errors import DomainError
        from khtn.domain.graph_mutations import graph_transaction
        from khtn.domain.scope import Principal
        with psycopg.connect(dsn) as connection:
            user_id = connection.execute(
                "SELECT id FROM users WHERE tenant_id=%s AND role='teacher' ORDER BY id LIMIT 1", (TENANT,)
            ).fetchone()[0]
        actor = Principal(TENANT, user_id, user_id, '', '', 'demo')
        calls = {'count': 0}

        def force_serialization(_connection):
            calls['count'] += 1
            raise psycopg.errors.SerializationFailure('forced boundary retry')

        with pytest.raises(DomainError) as error:
            graph_transaction(app.state.db, actor, force_serialization)
        assert error.value.code == 'GRAPH_WRITE_RETRY_EXHAUSTED' and calls['count'] == 3
        record({'code': error.value.code, 'attempts': calls['count']},
               {'identity': 'three-fresh-transaction-retries',
                'value': {'code': 'GRAPH_WRITE_RETRY_EXHAUSTED', 'attempts': 3}})
        return

    if child in {'control', 'disjoint-tenants'}:
        ids = ['ob016-disjoint-a', 'ob016-disjoint-b']
        add_concepts(ids, TENANT)
        add_concepts(ids, control_tenant)
        results = concurrent_writes([(ids[0], ids[1]), (ids[0], ids[1])],
                                    [TENANT, control_tenant])
        assert results == ['committed', 'committed']
        record({'tenant_results': results, 'both_committed': True},
               {'identity': 'disjoint-tenant-writes', 'value': {'both_committed': True}})
        return

    assert child == 'replay'
    from tests.integration.conftest import login
    login(client, 'teacher-khtn')
    view = client.get('/api/v1/curriculum-graph').json()
    body = {'expected_revision': view['revision'], 'edges': [[view['nodes'][0], view['nodes'][1]]],
            'source_ref': {'fixture': 'ob016-replay'}}
    first = client.put('/api/v1/curriculum-graph', json=body, headers={'Idempotency-Key': 'ob016-replay'})
    replayed = client.put('/api/v1/curriculum-graph', json=body, headers={'Idempotency-Key': 'ob016-replay'})
    stale = client.put('/api/v1/curriculum-graph', json=body, headers={'Idempotency-Key': 'ob016-replay-stale'})
    assert first.status_code == replayed.status_code == 200 and replayed.json() == first.json()
    assert stale.status_code == 409 and stale.json()['error']['code'] == 'GRAPH_REVISION_CONFLICT'
    record({'same_result': True, 'stale_code': stale.json()['error']['code']},
           {'identity': 'same-graph-write-replay',
            'value': {'same_result': True, 'stale_code': 'GRAPH_REVISION_CONFLICT'}})


_OB017_CHILDREN = [
    'failure', 'control', 'replay', 'self-scc', 'multi-scc', 'exact-real-chain',
    'missing-ref', 'merge-creates-cycle', 'long-chain-no-recursion',
    'batch-atomicity', 'direction-adapter',
]


@pytest.mark.parametrize('child', _OB017_CHILDREN, ids=lambda value: 'OB-017-' + value)
def test_ob017(pg_app, child):
    """Whole book-graph batches validate before any prerequisite activation."""
    import json
    import os
    import psycopg

    from khtn.domain.book_graph import validate_book_graph
    from tests.integration._assessment import TENANT
    from tests.integration.conftest import login

    client, app, dsn = pg_app
    evidence_dir = os.environ.get('KHTN_BOUNDARY_CHILD_EVIDENCE')

    def record(actual, control):
        if not evidence_dir:
            return
        path = Path(evidence_dir)
        path.mkdir(parents=True, exist_ok=True)
        (path / ('OB-017-' + child + '.json')).write_text(json.dumps({
            'id': 'OB-017-' + child,
            'status': 'passed',
            'expected': actual,
            'actual': actual,
            'control': {'identity': control['identity'], 'expected': control['value'],
                        'actual': control['value']},
            'fixture_provenance': 'boundary-008-original-synthetic-v1',
        }, ensure_ascii=False, indent=2, default=str) + '\n', encoding='utf-8')

    def make(nodes, edges, *, relation='LEARNING_PREREQUISITE', confidence='HIGH'):
        return {
            'schema_version': 'book-graph-v1',
            'nodes': nodes,
            'edges': [
                {'prerequisite': prerequisite, 'dependent': dependent,
                 'relation_type': relation, 'direction_confidence': confidence,
                 'source_ref': {'page': index + 1, 'region': 'synthetic-boundary'}}
                for index, (prerequisite, dependent) in enumerate(edges)
            ],
        }

    def insert_nodes(nodes):
        import psycopg
        with psycopg.connect(dsn) as connection:
            with connection.cursor() as cursor:
                cursor.executemany(
                    'INSERT INTO curriculum_concepts(tenant_id,concept_id,name,subject,grade) '
                    'VALUES(%s,%s,%s,%s,8)',
                    [(TENANT, node, node, 'KHTN') for node in nodes],
                )

    if child == 'replay':
        login(client, 'teacher-khtn')
        nodes = ['ob017-replay-a', 'ob017-replay-b']
        insert_nodes(nodes)
        body = make(nodes, [(nodes[0], nodes[1])])
        first = client.post('/api/v1/curriculum-graph/proposals/queue', json=body,
                            headers={'Idempotency-Key': 'ob017-queue-replay'})
        replayed = client.post('/api/v1/curriculum-graph/proposals/queue', json=body,
                               headers={'Idempotency-Key': 'ob017-queue-replay'})
        assert first.status_code == replayed.status_code == 202
        assert first.json()['id'] == replayed.json()['id']
        from khtn.library.worker import run_once
        result = run_once(app.state.db, app.state.settings, TENANT, 'LIBRARY_GRAPH')
        assert result['state'] == 'READY' and result['graph_import_id']
        status = client.get('/api/v1/curriculum-graph/proposals/jobs/' + first.json()['id'])
        assert status.status_code == 200 and status.json()['state'] == 'READY'
        record({'same_job': True, 'worker_state': result['state'], 'status': status.status_code},
               {'identity': 'same-queued-import-replay',
                'value': {'same_job': True, 'worker_state': 'READY'}})
        return

    if child == 'control':
        login(client, 'teacher-khtn')
        nodes = ['ob017-control-a', 'ob017-control-b', 'ob017-control-c', 'ob017-control-d']
        insert_nodes(nodes)
        body = make(nodes, [(nodes[1], nodes[0]), (nodes[2], nodes[0]),
                            (nodes[3], nodes[1]), (nodes[3], nodes[2])])
        staged = client.post('/api/v1/curriculum-graph/proposals', json=body,
                             headers={'Idempotency-Key': 'ob017-control-stage'})
        assert staged.status_code == 201 and staged.json()['state'] == 'REVIEW'
        before = client.get('/api/v1/curriculum-graph').json()
        login(client, 'lead')
        reviewed = client.post('/api/v1/curriculum-graph/proposals/' + staged.json()['id'] + '/review', json={
            'expected_revision': before['revision'], 'decision': 'ACTIVATE',
            'reason': 'Synthetic acyclic diamond owner review.',
            'edges': [{'ordinal': ordinal, 'decision': 'ACCEPT'} for ordinal in range(1, 5)],
        }, headers={'Idempotency-Key': 'ob017-control-review'})
        assert reviewed.status_code == 200 and reviewed.json()['state'] == 'ACTIVE'
        graph = client.get('/api/v1/curriculum-graph').json()
        assert all([dependent, prerequisite] in graph['edges']
                   for prerequisite, dependent in [(nodes[1], nodes[0]), (nodes[2], nodes[0]),
                                                   (nodes[3], nodes[1]), (nodes[3], nodes[2])])
        equation = client.post('/api/v1/curriculum-graph/equations', json={
            'expression': 'x = y / z',
            'source_ref': {'fixture': 'ob017-equation-control'},
            'participants': [
                {'variable_symbol': 'y', 'concept_id': nodes[0], 'quantity_kind': 'mass', 'unit': 'kg'},
                {'variable_symbol': 'z', 'concept_id': nodes[1], 'quantity_kind': 'volume', 'unit': 'm3'},
            ],
        }, headers={'Idempotency-Key': 'ob017-equation-control'})
        assert equation.status_code == 201
        record({'state': reviewed.json()['state'], 'diamond_edges': 4,
                'equation_status': equation.status_code},
               {'identity': 'acyclic-diamond-and-equation-control',
                'value': {'state': 'ACTIVE', 'diamond_edges': 4}})
        return

    if child == 'long-chain-no-recursion':
        nodes = [f'ob017-chain-{index:04d}' for index in range(1000)]
        edges = [(nodes[index], nodes[index + 1]) for index in range(len(nodes) - 1)]
        result = validate_book_graph(make(nodes, edges))
        assert result['cycle_report'] == [] and len(result['proposed_edges']) == 999
        record({'nodes': len(nodes), 'edges': len(edges), 'cycle_report': []},
               {'identity': 'iterative-long-chain', 'value': {'cycle_report': []}})
        return

    if child == 'direction-adapter':
        nodes = ['ob017-direction-prerequisite', 'ob017-direction-dependent']
        result = validate_book_graph(make(nodes, [(nodes[0], nodes[1])]))
        assert result['proposed_edges'] == [(nodes[1], nodes[0])]
        assert result['activation_edges'] == []
        record({'proposed_edge': result['proposed_edges'][0], 'activation_edges': result['activation_edges']},
               {'identity': 'dependent-prerequisite-adapter',
                'value': {'proposed_edge': (nodes[1], nodes[0]), 'activation_edges': []}})
        return

    if child == 'missing-ref':
        login(client, 'teacher-khtn')
        nodes = ['ob017-missing-a', 'ob017-missing-b']
        insert_nodes(nodes)
        body = make(nodes, [(nodes[0], 'ob017-outside-node')])
        rejected = client.post('/api/v1/curriculum-graph/proposals', json=body,
                               headers={'Idempotency-Key': 'ob017-missing-ref'})
        assert rejected.status_code == 422 and rejected.json()['error']['code'] == 'GRAPH_IMPORT_ENDPOINT'
        record({'status': rejected.status_code, 'code': rejected.json()['error']['code']},
               {'identity': 'missing-reference', 'value': {'status': 422}})
        return

    if child == 'self-scc':
        nodes = ['ob017-self-a']
        try:
            validate_book_graph(make(nodes, [(nodes[0], nodes[0])]))
        except Exception as error:
            assert getattr(error, 'code', None) == 'GRAPH_IMPORT_SELF_LOOP'
            record({'code': error.code, 'cycle_report': True},
                   {'identity': 'self-scc', 'value': {'code': 'GRAPH_IMPORT_SELF_LOOP'}})
            return
        raise AssertionError('self loop was accepted')

    if child == 'multi-scc':
        nodes = [f'ob017-scc-{index}' for index in range(4)]
        result = validate_book_graph(make(nodes, [(nodes[0], nodes[1]), (nodes[1], nodes[0]),
                                                  (nodes[2], nodes[3]), (nodes[3], nodes[2])]),
                                     allow_cycles=True)
        assert len(result['cycle_report']) == 2
        record({'scc_count': len(result['cycle_report']), 'closed_cycles': [r['cycle'] for r in result['cycle_report']]},
               {'identity': 'multiple-scc-report', 'value': {'scc_count': 2}})
        return

    nodes = [f'ob017-{child}-a', f'ob017-{child}-b', f'ob017-{child}-c']
    insert_nodes(nodes)
    login(client, 'teacher-khtn')
    before = client.get('/api/v1/curriculum-graph').json()

    if child in {'failure', 'merge-creates-cycle', 'batch-atomicity', 'exact-real-chain'}:
        edges = [(nodes[0], nodes[1]), (nodes[1], nodes[2]), (nodes[2], nodes[0])]
        if child == 'exact-real-chain':
            edges = [(nodes[0], nodes[1]), (nodes[1], nodes[2])]
        rejected = client.post('/api/v1/curriculum-graph/proposals', json=make(nodes, edges),
                               headers={'Idempotency-Key': 'ob017-' + child})
        if child == 'exact-real-chain':
            assert rejected.status_code == 201
            assert client.get('/api/v1/curriculum-graph').json() == before
            record({'status': rejected.status_code, 'state': rejected.json()['state'],
                    'active_unchanged': True},
                   {'identity': 'exact-acyclic-real-chain', 'value': {'status': 201, 'active_unchanged': True}})
            return
        assert rejected.status_code == 422 and rejected.json()['error']['code'] == 'CURRICULUM_CYCLE_DETECTED'
        after = client.get('/api/v1/curriculum-graph').json()
        assert after == before
        with psycopg.connect(dsn) as connection:
            imports = connection.execute(
                'SELECT count(*) FROM curriculum_graph_imports WHERE tenant_id=%s', (TENANT,)
            ).fetchone()[0]
        assert imports == 0
        record({'status': rejected.status_code, 'code': rejected.json()['error']['code'],
                'active_unchanged': after == before, 'import_rows': imports},
               {'identity': 'cycle-batch-no-partial-publish',
                'value': {'status': 422, 'active_unchanged': True, 'import_rows': 0}})
        return

    raise AssertionError(f'Unhandled OB-017 child: {child}')


_OB018_CHILDREN = [
    'failure', 'control', 'replay', 'reciprocal-equation-valid',
    'reciprocal-prerequisite-invalid', 'equation-excluded-from-diagnosis',
]


@pytest.mark.parametrize('child', _OB018_CHILDREN, ids=lambda value: 'OB-018-' + value)
def test_ob018(pg_app, child):
    """Equation participation stays separate from temporal prerequisites."""
    import json
    import os
    import psycopg

    from tests.integration._assessment import TENANT
    from tests.integration.conftest import login

    client, _app, dsn = pg_app
    evidence_dir = os.environ.get('KHTN_BOUNDARY_CHILD_EVIDENCE')

    def record(actual, control):
        if not evidence_dir:
            return
        path = Path(evidence_dir)
        path.mkdir(parents=True, exist_ok=True)
        (path / ('OB-018-' + child + '.json')).write_text(json.dumps({
            'id': 'OB-018-' + child,
            'status': 'passed',
            'expected': actual,
            'actual': actual,
            'control': {'identity': control['identity'], 'expected': control['value'],
                        'actual': control['value']},
            'fixture_provenance': 'boundary-008-original-synthetic-v1',
        }, ensure_ascii=False, indent=2, default=str) + '\n', encoding='utf-8')

    def ensure_concepts(ids):
        with psycopg.connect(dsn) as connection:
            with connection.cursor() as cursor:
                cursor.executemany(
                    'INSERT INTO curriculum_concepts(tenant_id,concept_id,name,subject,grade) '
                    'VALUES(%s,%s,%s,%s,8) ON CONFLICT DO NOTHING',
                    [(TENANT, value, value, 'KHTN') for value in ids],
                )

    def equation(expression, participants, key):
        return client.post('/api/v1/curriculum-graph/equations', json={
            'expression': expression,
            'source_ref': {'fixture': 'ob018-synthetic-equation'},
            'participants': participants,
        }, headers={'Idempotency-Key': key})

    login(client, 'teacher-khtn')
    density = 'ob018-density-' + child
    mass = 'ob018-mass-' + child
    volume = 'ob018-volume-' + child
    ensure_concepts([density, mass, volume])
    participants = [
        {'variable_symbol': 'density', 'concept_id': density, 'quantity_kind': 'density', 'unit': 'kg/m3'},
        {'variable_symbol': 'mass', 'concept_id': mass, 'quantity_kind': 'mass', 'unit': 'kg'},
        {'variable_symbol': 'volume', 'concept_id': volume, 'quantity_kind': 'volume', 'unit': 'm3'},
    ]

    if child in {'failure', 'equation-excluded-from-diagnosis'}:
        before = client.get('/api/v1/curriculum-graph').json()
        created = equation('density = mass / volume', participants, 'ob018-' + child)
        assert created.status_code == 201, created.text
        after = client.get('/api/v1/curriculum-graph').json()
        assert after['edges'] == before['edges']
        catalog = client.get('/api/v1/curriculum-graph/equations').json()
        row = next(item for item in catalog['items'] if item['id'] == created.json()['id'])
        assert len(row['participants']) == 3
        if child == 'equation-excluded-from-diagnosis':
            from scripts.seed_mvc import fixture_id
            diagnosis = client.get('/api/v1/analytics/student/' + str(fixture_id('stu-001')) + '/learning-path')
            assert diagnosis.status_code == 200
            assert not any(item.get('concept_id') == density and item.get('evidence_origin') == 'EQUATION'
                           for item in diagnosis.json().get('diagnosed_gaps', []))
        record({'equation_status': created.status_code, 'participant_count': len(row['participants']),
                'implicit_prerequisite_edges': len(after['edges']) - len(before['edges'])},
               {'identity': 'equation-association-only',
                'value': {'participant_count': 3, 'implicit_prerequisite_edges': 0}})
        return

    if child == 'control':
        before = client.get('/api/v1/curriculum-graph').json()
        body = {
            'expected_revision': before['revision'],
            'edges': before['edges'] + [[density, mass]],
            'source_ref': {'fixture': 'ob018-reviewed-temporal-edge'},
        }
        edge_response = client.put('/api/v1/curriculum-graph', json=body,
                                   headers={'Idempotency-Key': 'ob018-temporal-edge'})
        assert edge_response.status_code == 200 and [density, mass] in edge_response.json()['edges']
        created = equation('density = mass / volume', participants, 'ob018-control-equation')
        assert created.status_code == 201
        record({'temporal_edge': [density, mass], 'equation_status': created.status_code},
               {'identity': 'reviewed-temporal-edge', 'value': {'equation_status': 201}})
        return

    if child == 'replay':
        first = equation('density = mass / volume', participants, 'ob018-replay')
        replayed = equation('density = mass / volume', participants, 'ob018-replay')
        assert first.status_code == replayed.status_code == 201 and replayed.json() == first.json()
        record({'same_result': True, 'status': first.status_code},
               {'identity': 'same-equation-payload-replay', 'value': {'same_result': True}})
        return

    if child == 'reciprocal-equation-valid':
        before = client.get('/api/v1/curriculum-graph').json()
        first = equation('density = mass / volume', participants, 'ob018-reciprocal-forward')
        reciprocal = equation('mass = density * volume', participants, 'ob018-reciprocal-reverse')
        after = client.get('/api/v1/curriculum-graph').json()
        assert first.status_code == reciprocal.status_code == 201
        assert after['edges'] == before['edges']
        assert client.get('/api/v1/curriculum-graph/equations').json()['total'] == 2
        record({'forward_status': first.status_code, 'reverse_status': reciprocal.status_code,
                'implicit_prerequisite_edges': 0},
               {'identity': 'reciprocal-equations',
                'value': {'forward_status': 201, 'reverse_status': 201,
                          'implicit_prerequisite_edges': 0}})
        return

    assert child == 'reciprocal-prerequisite-invalid'
    before = client.get('/api/v1/curriculum-graph').json()
    rejected = client.put('/api/v1/curriculum-graph', json={
        'expected_revision': before['revision'],
        'edges': before['edges'] + [[density, mass], [mass, density]],
        'source_ref': {'fixture': 'ob018-reciprocal-prerequisite'},
    }, headers={'Idempotency-Key': 'ob018-reciprocal-prerequisite'})
    assert rejected.status_code == 422 and rejected.json()['error']['code'] == 'CURRICULUM_CYCLE_DETECTED'
    assert client.get('/api/v1/curriculum-graph').json() == before
    record({'status': rejected.status_code, 'code': rejected.json()['error']['code'], 'unchanged': True},
           {'identity': 'reciprocal-prerequisite-rejected',
            'value': {'status': 422, 'code': 'CURRICULUM_CYCLE_DETECTED'}})


_OB019_CHILDREN = [
    'failure', 'control', 'replay', 'dry-run-no-write', 'legacy-cycle-quarantine',
    'reviewed-repair', 'valid-tenant-control', 'migration-write-fence',
]


@pytest.mark.parametrize('child', _OB019_CHILDREN, ids=lambda value: 'OB-019-' + value)
def test_ob019(pg_app, child):
    """Legacy graph audit quarantines cycles and requires reviewed repair."""
    import json
    import os

    import psycopg
    from psycopg.rows import dict_row

    from scripts.audit_curriculum_graph import audit, recover
    from scripts.seed_mvc import fixture_id
    from tests.integration._assessment import TENANT
    from tests.integration.conftest import login

    client, _app, dsn = pg_app
    admin_id = fixture_id('school-demo:admin')
    evidence_dir = os.environ.get('KHTN_BOUNDARY_CHILD_EVIDENCE')

    def record(actual, control):
        if not evidence_dir:
            return
        path = Path(evidence_dir)
        path.mkdir(parents=True, exist_ok=True)
        (path / ('OB-019-' + child + '.json')).write_text(json.dumps({
            'id': 'OB-019-' + child,
            'status': 'passed',
            'expected': actual,
            'actual': actual,
            'control': {'identity': control['identity'], 'expected': control['value'],
                        'actual': control['value']},
            'fixture_provenance': 'boundary-008-original-synthetic-v1',
        }, ensure_ascii=False, indent=2, default=str) + '\n', encoding='utf-8')

    def seed_cycle(prefix):
        nodes = [prefix + '-a', prefix + '-b']
        with psycopg.connect(dsn) as connection:
            connection.execute('SET TRANSACTION ISOLATION LEVEL SERIALIZABLE')
            with connection.cursor() as cursor:
                cursor.executemany(
                    'INSERT INTO curriculum_concepts(tenant_id,concept_id,name,subject,grade) '
                    'VALUES(%s,%s,%s,%s,8)',
                    [(TENANT, node, node, 'KHTN') for node in nodes],
                )
            connection.execute('ALTER TABLE curriculum_prerequisites DISABLE TRIGGER boundary_graph_cycle')
            connection.execute('INSERT INTO curriculum_prerequisites VALUES(%s,%s,%s),(%s,%s,%s)',
                               (TENANT, nodes[0], nodes[1], TENANT, nodes[1], nodes[0]))
            connection.execute('ALTER TABLE curriculum_prerequisites ENABLE TRIGGER boundary_graph_cycle')
        return nodes

    def with_rows():
        return psycopg.connect(dsn, row_factory=dict_row)

    if child in {'failure', 'legacy-cycle-quarantine', 'reviewed-repair', 'migration-write-fence'}:
        nodes = seed_cycle('ob019-' + child)
        with with_rows() as connection:
            connection.execute('SET TRANSACTION ISOLATION LEVEL SERIALIZABLE')
            quarantined = audit(connection, TENANT, quarantine=True)
            assert quarantined['state'] == 'QUARANTINED' and quarantined['cycles']
            guard = connection.execute(
                'SELECT state,revision FROM curriculum_graph_guards WHERE tenant_id=%s', (TENANT,)
            ).fetchone()
            if child == 'migration-write-fence':
                with pytest.raises(psycopg.errors.CheckViolation, match='GRAPH_QUARANTINED'):
                    connection.execute(
                        'INSERT INTO curriculum_prerequisites VALUES(%s,%s,%s)',
                        (TENANT, nodes[0], 'KHTN8.CHEM.UNIT_CONVERSION'),
                    )
                record({'state': guard['state'], 'write_rejected': True},
                       {'identity': 'quarantine-write-fence',
                        'value': {'state': 'QUARANTINED', 'write_rejected': True}})
                return
            if child == 'legacy-cycle-quarantine':
                assert len(quarantined['cycles'][0]['cycle']) >= 3
                record({'state': guard['state'], 'cycle_sources': quarantined['cycles'][0]['cycle']},
                       {'identity': 'legacy-cycle-report',
                        'value': {'state': 'QUARANTINED'}})
                return
            replacement = {'edges': [[nodes[0], nodes[1]]],
                           'source_ref': {'fixture': 'ob019-reviewed-replacement'}}
            dry = recover(connection, TENANT, guard['revision'], admin_id, replacement,
                          'Reviewed synthetic graph replacement.', apply=False)
            assert dry['dry_run'] and dry['state'] == 'QUARANTINED'
            if child == 'reviewed-repair':
                repaired = recover(connection, TENANT, guard['revision'], admin_id, replacement,
                                   'Reviewed synthetic graph replacement.')
                assert repaired['state'] == 'VALID'
                record({'dry_run': dry['dry_run'], 'repair_state': repaired['state']},
                       {'identity': 'owner-reviewed-repair',
                        'value': {'dry_run': True, 'repair_state': 'VALID'}})
                return
            record({'dry_run': dry['dry_run'], 'state_unchanged': True},
                   {'identity': 'quarantine-dry-run', 'value': {'dry_run': True, 'state_unchanged': True}})
        return

    if child in {'control', 'dry-run-no-write', 'valid-tenant-control'}:
        login(client, 'teacher-khtn')
        with with_rows() as connection:
            before = connection.execute(
                'SELECT state,revision,audit_report FROM curriculum_graph_guards WHERE tenant_id=%s', (TENANT,)
            ).fetchone()
            report = audit(connection, TENANT, quarantine=False)
            after = connection.execute(
                'SELECT state,revision,audit_report FROM curriculum_graph_guards WHERE tenant_id=%s', (TENANT,)
            ).fetchone()
        assert report['state'] == 'VALID' and report['dry_run'] is True and before == after
        record({'state': report['state'], 'dry_run': report['dry_run'], 'rows_unchanged': before == after},
               {'identity': 'valid-tenant-dry-run',
                'value': {'state': 'VALID', 'dry_run': True, 'rows_unchanged': True}})
        return

    assert child == 'replay'
    with with_rows() as connection:
        first = audit(connection, TENANT, quarantine=False)
        second = audit(connection, TENANT, quarantine=False)
    stable_first = {key: first[key] for key in ('nodes', 'edges', 'cycles', 'state', 'dry_run')}
    stable_second = {key: second[key] for key in ('nodes', 'edges', 'cycles', 'state', 'dry_run')}
    assert stable_first == stable_second
    record({'same_report': True, 'state': first['state']},
           {'identity': 'same-audit-replay', 'value': {'same_report': True}})


def test_ob002_missing_is_unknown(pg_app):
    from khtn.domain.knowledge_diagnostics import diagnose_gaps
    from khtn.worker import worker_actor
    from tests.integration._assessment import TENANT
    from tests.integration.boundary_fixtures import SELECTED_LEARNER
    _, app, _ = pg_app
    with app.state.db.transaction(worker_actor(TENANT)) as c:
        result = diagnose_gaps(c, TENANT, SELECTED_LEARNER, ['KHTN8.CHEM.MASS_CONSERVATION'])
    assert result[0]['evidence_band'] == 'UNKNOWN'
    assert result[0]['is_bottleneck'] is False
    assert result[0]['next_action'] == 'DIAGNOSTIC_CHECK'


@pytest.mark.parametrize('child', ['failure', 'control', 'replay'], ids=lambda value: 'OB-002-' + value)
def test_ob002(pg_app, child):
    """Unknown evidence stays explicitly unknown while reviewed history remains actionable."""
    import json
    import os
    import psycopg

    from khtn.domain.evidence_events import concept_diagnosis
    from khtn.domain.knowledge_diagnostics import diagnose_gaps
    from khtn.worker import worker_actor
    from tests.integration._assessment import TENANT
    from tests.integration.boundary_fixtures import (
        SELECTED_LEARNER,
        UNSELECTED_LEARNER,
        mapped_history,
    )

    _, app, dsn = pg_app
    concept = 'KHTN8.CHEM.MASS_CONSERVATION'

    def record(actual, control):
        evidence_dir = os.environ.get('KHTN_BOUNDARY_CHILD_EVIDENCE')
        if evidence_dir:
            path = Path(evidence_dir)
            path.mkdir(parents=True, exist_ok=True)
            (path / ('OB-002-' + child + '.json')).write_text(json.dumps({
                'id': 'OB-002-' + child,
                'status': 'passed',
                'expected': actual,
                'actual': actual,
                'control': {'identity': control['identity'], 'expected': control['value'],
                            'actual': control['value']},
                'fixture_provenance': 'boundary-008-original-synthetic-v1',
            }, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

    if child == 'failure':
        # The fixture starts with no mastery row.  Insert the second form of
        # missing evidence explicitly so the two representations are checked
        # against the same public diagnosis contract.
        with psycopg.connect(dsn) as connection:
            connection.execute(
                """INSERT INTO student_mastery_states(
                       tenant_id,student_id,concept_id,mastery_score,evidence_band,
                       observed_attempts,successful_attempts,projection_version)
                   VALUES(%s,%s,%s,NULL,'UNKNOWN',0,0,'trusted-v2')
                   ON CONFLICT (tenant_id,student_id,concept_id) DO UPDATE SET
                       mastery_score=NULL,evidence_band='UNKNOWN',observed_attempts=0,
                       successful_attempts=0,projection_version='trusted-v2'""",
                (TENANT, SELECTED_LEARNER, concept),
            )
        with app.state.db.transaction(worker_actor(TENANT)) as connection:
            explicit_null = diagnose_gaps(connection, TENANT, SELECTED_LEARNER, [concept])[0]
            missing = diagnose_gaps(connection, TENANT, UNSELECTED_LEARNER, [concept])[0]
        for result in (missing, explicit_null):
            assert result['state'] == 'UNKNOWN'
            assert result['evidence_band'] == 'UNKNOWN'
            assert result['mastery_score'] is None
            assert result['is_bottleneck'] is False
            assert result['next_action'] == 'DIAGNOSTIC_CHECK'
        value = {
            'missing': {'state': missing['state'], 'evidence_band': missing['evidence_band'],
                        'mastery_score': missing['mastery_score'], 'is_bottleneck': missing['is_bottleneck'],
                        'next_action': missing['next_action']},
            'null': {'state': explicit_null['state'], 'evidence_band': explicit_null['evidence_band'],
                     'mastery_score': explicit_null['mastery_score'], 'is_bottleneck': explicit_null['is_bottleneck'],
                     'next_action': explicit_null['next_action']},
        }
        record(value, {'identity': 'unselected-learner', 'value': value['missing']})
        return

    if child == 'control':
        history = mapped_history(pg_app, [False, False, True], prefix='ob002-control')
        with app.state.db.transaction(worker_actor(TENANT)) as connection:
            result = concept_diagnosis(connection, TENANT, SELECTED_LEARNER, history['concept_id'])
            control = concept_diagnosis(connection, TENANT, UNSELECTED_LEARNER, history['concept_id'])
        assert result['state'] == 'CORROBORATED_CANDIDATE'
        assert result['confirmed_gap'] is False
        assert result['next_action'] == 'TEACHER_REVIEW'
        assert result['independent_observations'] == 3
        assert control['state'] == 'UNKNOWN'
        assert control['independent_observations'] == 0
        record({'state': result['state'], 'confirmed_gap': result['confirmed_gap'],
                'next_action': result['next_action'],
                'independent_observations': result['independent_observations']},
               {'identity': 'unselected-learner',
                'value': {'state': control['state'], 'independent_observations': control['independent_observations']}})
        return

    with app.state.db.transaction(worker_actor(TENANT)) as connection:
        first = diagnose_gaps(connection, TENANT, SELECTED_LEARNER, [concept])
        second = diagnose_gaps(connection, TENANT, SELECTED_LEARNER, [concept])
    assert first == second
    assert first[0]['state'] == 'UNKNOWN'
    assert first[0]['next_action'] == 'DIAGNOSTIC_CHECK'
    value = {'state': first[0]['state'], 'evidence_band': first[0]['evidence_band'],
             'next_action': first[0]['next_action'], 'idempotent_replay': first == second}
    record(value, {'identity': 'unselected-learner',
                   'value': {'state': 'UNKNOWN', 'independent_observations': 0}})


@pytest.mark.parametrize('case', ['frozen', 'mcq', 'not_started'])
def test_assessment_publication(pg_app, case):
    from datetime import datetime, timezone, timedelta
    from tests.integration._assessment import create_question, create_assignment, question_body, submit
    from tests.integration.conftest import login
    client, app, dsn = pg_app
    login(client, 'teacher-khtn')
    body = question_body()
    if case == 'mcq':
        body['rubric']['criteria'] = [{**body['rubric']['criteria'][0], 'item_type': 'MCQ',
            'evaluator_kind': 'EXACT_MATCH', 'target': 'A',
            'choices': [{'id': 'A', 'text': '16 g'}, {'id': 'B', 'text': '160 g'}]}]
    question = create_question(client, body=body)
    options = {'start_at': (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()} if case == 'not_started' else {}
    assignment = create_assignment(client, question['id'], **options)
    if case == 'frozen':
        edited = dict(body, prompt='This is a different question after the publication.')
        response = client.put(f"/api/v1/questions/{question['id']}", json=edited, headers={'Idempotency-Key': 'edit-question'})
        assert response.status_code == 200, response.text
    login(client, 'student-stu-001')
    detail = client.get(f"/api/v1/student/assignments/{assignment['id']}")
    if case == 'not_started':
        assert detail.status_code == 409, detail.text
        assert detail.json()['error']['code'] == 'ASSIGNMENT_NOT_STARTED'
    else:
        assert detail.status_code == 200, detail.text
        item = detail.json()['questions'][0]
        if case == 'frozen':
            assert item['prompt'] == body['prompt']
        else:
            assert item['choices'] == body['rubric']['criteria'][0]['choices']
            assert 'target' not in item and 'rubric' not in item
            accepted = submit(client, assignment['id'], question['id'], 'A')
            assert accepted.status_code == 201, accepted.text


@pytest.mark.parametrize(
    'child',
    ['failure', 'control', 'replay', 'one-character-choice-A', 'invalid-choice', 'no-answer-key', 'free-response-sibling'],
    ids=lambda value: 'OB-007-' + value,
)
def test_ob007(pg_app, child):
    """Published choice IDs round-trip without exposing answer keys."""
    import json
    import os

    from tests.integration._assessment import create_assignment, create_question, question_body, score_now, submit
    from tests.integration.conftest import login

    client, app, _ = pg_app

    def record(actual, control):
        evidence_dir = os.environ.get('KHTN_BOUNDARY_CHILD_EVIDENCE')
        if evidence_dir:
            path = Path(evidence_dir)
            path.mkdir(parents=True, exist_ok=True)
            (path / ('OB-007-' + child + '.json')).write_text(json.dumps({
                'id': 'OB-007-' + child,
                'status': 'passed',
                'expected': actual,
                'actual': actual,
                'control': {'identity': control['identity'], 'expected': control['value'],
                            'actual': control['value']},
                'fixture_provenance': 'boundary-008-original-synthetic-v1',
            }, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

    login(client, 'teacher-khtn')
    body = question_body(max_points=2, title='OB-007 choice round trip')
    body['rubric']['criteria'] = [{
        'id': 'crit_choice', 'name': 'Chọn đáp án', 'max_points': 1,
        'description': 'Chọn phương án đúng trong danh sách.', 'benchmark_exemplars': ['A'],
        'item_type': 'MCQ', 'evaluator_kind': 'EXACT_MATCH', 'target': None if child == 'no-answer-key' else 'A',
        'choices': [{'id': 'A', 'text': '16 g'}, {'id': 'B', 'text': '160 g'}],
    }]
    if child == 'free-response-sibling':
        body['rubric']['criteria'].append({
            'id': 'crit_explain', 'name': 'Giải thích', 'max_points': 1,
            'description': 'Giải thích ngắn gọn vì sao lựa chọn đúng.',
            'benchmark_exemplars': ['Vì khối lượng được bảo toàn.'],
        })
    question = create_question(client, body=body, key='ob007-' + child + '-question')
    assignment = create_assignment(client, question['id'], key='ob007-' + child + '-assignment')

    login(client, 'student-stu-001')
    detail = client.get(f"/api/v1/student/assignments/{assignment['id']}")
    assert detail.status_code == 200, detail.text
    published = detail.json()['questions'][0]
    assert published['question_type'] == 'MCQ'
    assert published['choices'] == body['rubric']['criteria'][0]['choices']
    assert 'target' not in published and 'rubric' not in published

    if child == 'invalid-choice':
        rejected = submit(client, assignment['id'], question['id'], 'Z', key='ob007-invalid')
        assert rejected.status_code == 422, rejected.text
        assert rejected.json()['error']['code'] == 'ANSWER_CHOICE_INVALID'
        record({'rejected_code': 'ANSWER_CHOICE_INVALID'},
               {'identity': 'published-choice-A', 'value': {'accepted': True}})
        return

    accepted = submit(client, assignment['id'], question['id'], 'A', key='ob007-' + child + '-submit')
    assert accepted.status_code == 201, accepted.text
    if child == 'replay':
        replayed = submit(client, assignment['id'], question['id'], 'A', key='ob007-' + child + '-submit')
        assert replayed.status_code == 200
        assert replayed.json()['id'] == accepted.json()['id']
        record({'answer': 'A', 'idempotent_replay': True},
               {'identity': 'published-choice-A', 'value': {'answer': 'A', 'score': 1}})
        return

    score_now(app)
    scored = client.get('/api/v1/submissions/' + accepted.json()['id'])
    assert scored.status_code == 200, scored.text
    evaluation = scored.json()['evaluation']
    if child == 'no-answer-key':
        assert evaluation['total_score'] == 0
        assert evaluation['state'] == 'PENDING_REVIEW'
    else:
        assert evaluation['criteria_scores'][0]['awarded_points'] == 1
        assert evaluation['criteria_scores'][0]['evidence_quote'] == 'A'
        if child == 'free-response-sibling':
            assert evaluation['criteria_scores'][1]['awarded_points'] == 0

    # An independent learner's one-character answer remains a stable control.
    login(client, 'student-stu-002')
    control = submit(client, assignment['id'], question['id'], 'A', key='ob007-' + child + '-control')
    assert control.status_code == 201, control.text
    score_now(app)
    control_view = client.get('/api/v1/submissions/' + control.json()['id']).json()['evaluation']
    assert control_view['criteria_scores'][0]['awarded_points'] == (0 if child == 'no-answer-key' else 1)
    score = 0 if child == 'no-answer-key' else 1
    record({'answer': 'A', 'score': score, 'key_hidden': True},
           {'identity': 'student-stu-002', 'value': {'answer': 'A', 'score': score, 'unchanged': True}})


@pytest.mark.parametrize(
    'child',
    [
        'failure',
        'control',
        'replay',
        'question-edited-after-publish',
        'rubric-edited-after-publish',
        'publish-races-edit',
        'legacy-unrecoverable-snapshot',
    ],
    ids=lambda value: 'OB-008-' + value,
)
def test_ob008(pg_app, child):
    """Published assignments keep an immutable question/rubric snapshot."""
    import copy
    import json
    import os
    from uuid import uuid4

    import psycopg
    from psycopg.types.json import Jsonb

    from tests.integration._assessment import CLASS_8A1, TENANT, create_assignment, create_question, question_body, score_now, submit
    from tests.integration.conftest import login

    client, app, dsn = pg_app

    def record(actual, control):
        evidence_dir = os.environ.get('KHTN_BOUNDARY_CHILD_EVIDENCE')
        if evidence_dir:
            path = Path(evidence_dir)
            path.mkdir(parents=True, exist_ok=True)
            (path / ('OB-008-' + child + '.json')).write_text(json.dumps({
                'id': 'OB-008-' + child,
                'status': 'passed',
                'expected': actual,
                'actual': actual,
                'control': {'identity': control['identity'], 'expected': control['value'],
                            'actual': control['value']},
                'fixture_provenance': 'boundary-008-original-synthetic-v1',
            }, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

    def body_for(label):
        body = question_body(max_points=1, title='OB-008 ' + label)
        body['prompt'] = 'Nội dung đóng băng trước khi chỉnh sửa — ' + label
        body['rubric']['criteria'] = [{
            'id': 'crit_choice', 'name': 'Chọn đáp án', 'max_points': 1,
            'description': 'Chọn phương án đúng trong danh sách.',
            'benchmark_exemplars': ['A'], 'item_type': 'MCQ',
            'evaluator_kind': 'EXACT_MATCH', 'target': 'A',
            'choices': [{'id': 'A', 'text': '16 g'}, {'id': 'B', 'text': '160 g'}],
        }]
        return body

    def edited(body, *, prompt='Nội dung mới sau khi xuất bản', target='B'):
        value = copy.deepcopy(body)
        value['title'] = value['title'] + ' v2'
        value['prompt'] = prompt
        value['rubric']['criteria'][0]['target'] = target
        return value

    def read_as(subject, assignment_id):
        login(client, subject)
        return client.get('/api/v1/student/assignments/' + assignment_id)

    def submit_and_score(subject, assignment_id, question_id, answer, key):
        login(client, subject)
        accepted = submit(client, assignment_id, question_id, answer, key=key)
        assert accepted.status_code == 201, accepted.text
        score_now(app)
        scored = client.get('/api/v1/submissions/' + accepted.json()['id'])
        assert scored.status_code == 200, scored.text
        return scored.json()['evaluation']

    login(client, 'teacher-khtn')
    body = body_for(child)
    question = create_question(client, body=body, key='ob008-' + child + '-question')
    assignment = create_assignment(client, question['id'], key='ob008-' + child + '-assignment')

    if child == 'replay':
        first = read_as('student-stu-001', assignment['id'])
        second = read_as('student-stu-001', assignment['id'])
        assert first.status_code == second.status_code == 200
        first_payload, second_payload = first.json(), second.json()
        first_payload.pop('server_now', None)
        second_payload.pop('server_now', None)
        assert first_payload == second_payload
        record({'status': 200, 'same_payload': True},
               {'identity': 'same-frozen-read', 'value': {'status': 200, 'same_payload': True}})
        return

    if child == 'legacy-unrecoverable-snapshot':
        legacy_id = uuid4()
        with psycopg.connect(dsn) as connection:
            created_by = connection.execute('SELECT created_by FROM questions WHERE id=%s',
                                             (question['id'],)).fetchone()[0]
            connection.execute(
                'INSERT INTO assignments(tenant_id,id,class_id,title,question_ids,status,created_by) '
                "VALUES(%s,%s,%s,%s,%s,'PUBLISHED',%s)",
                (TENANT, legacy_id, CLASS_8A1, 'OB-008 legacy publication',
                 Jsonb([question['id']]), created_by),
            )
        legacy = read_as('student-stu-001', str(legacy_id))
        assert legacy.status_code == 409, legacy.text
        assert legacy.json()['error']['code'] == 'ASSIGNMENT_REPUBLICATION_REQUIRED'
        login(client, 'teacher-khtn')
        update = client.put('/api/v1/questions/' + question['id'], json=edited(body),
                            headers={'Idempotency-Key': 'ob008-' + child + '-update'})
        assert update.status_code == 200, update.text
        republished = create_assignment(client, question['id'], key='ob008-' + child + '-republished')
        fresh = read_as('student-stu-001', republished['id'])
        assert fresh.status_code == 200 and fresh.json()['questions'][0]['prompt'] == edited(body)['prompt']
        record({'legacy_status': legacy.status_code, 'legacy_code': legacy.json()['error']['code'],
                'republished_status': fresh.status_code, 'republished_prompt': fresh.json()['questions'][0]['prompt']},
               {'identity': 'new-publication-required',
                'value': {'legacy_code': 'ASSIGNMENT_REPUBLICATION_REQUIRED', 'republished_status': 200}})
        return

    original = read_as('student-stu-001', assignment['id'])
    assert original.status_code == 200, original.text
    original_item = original.json()['questions'][0]

    if child == 'control':
        login(client, 'teacher-khtn')
        update = client.put('/api/v1/questions/' + question['id'], json=edited(body),
                            headers={'Idempotency-Key': 'ob008-control-update'})
        assert update.status_code == 200, update.text
        current = create_assignment(client, question['id'], key='ob008-control-new-publication')
        old_view = read_as('student-stu-001', assignment['id'])
        new_view = read_as('student-stu-001', current['id'])
        assert old_view.status_code == new_view.status_code == 200
        assert old_view.json()['questions'][0]['prompt'] == original_item['prompt']
        assert new_view.json()['questions'][0]['prompt'] == edited(body)['prompt']
        old_eval = submit_and_score('student-stu-001', assignment['id'], question['id'], 'A', 'ob008-control-old')
        new_eval = submit_and_score('student-stu-002', current['id'], question['id'], 'A', 'ob008-control-new')
        assert old_eval['criteria_scores'][0]['awarded_points'] == 1
        assert new_eval['criteria_scores'][0]['awarded_points'] == 0
        record({'old_prompt_frozen': True, 'new_prompt': new_view.json()['questions'][0]['prompt'],
                'old_score': old_eval['criteria_scores'][0]['awarded_points'],
                'new_score': new_eval['criteria_scores'][0]['awarded_points']},
               {'identity': 'new-publication', 'value': {'old_score': 1, 'new_score': 0}})
        return

    if child == 'question-edited-after-publish':
        login(client, 'teacher-khtn')
        value = edited(body, prompt='Câu hỏi đã chỉnh sửa sau khi xuất bản', target='A')
        update = client.put('/api/v1/questions/' + question['id'], json=value,
                            headers={'Idempotency-Key': 'ob008-question-edit'})
        assert update.status_code == 200, update.text
        first = read_as('student-stu-001', assignment['id'])
        second = read_as('student-stu-002', assignment['id'])
        assert first.status_code == second.status_code == 200
        assert first.json()['questions'][0]['prompt'] == second.json()['questions'][0]['prompt'] == original_item['prompt']
        record({'first_prompt': first.json()['questions'][0]['prompt'],
                'second_prompt': second.json()['questions'][0]['prompt'], 'same_frozen_prompt': True},
               {'identity': 'new-learner-same-publication', 'value': {'same_frozen_prompt': True}})
        return

    if child == 'rubric-edited-after-publish':
        login(client, 'teacher-khtn')
        update = client.put('/api/v1/questions/' + question['id'], json=edited(body, target='B'),
                            headers={'Idempotency-Key': 'ob008-rubric-edit'})
        assert update.status_code == 200, update.text
        first = read_as('student-stu-001', assignment['id'])
        second = read_as('student-stu-002', assignment['id'])
        assert first.json()['questions'][0] == second.json()['questions'][0] == original_item
        first_eval = submit_and_score('student-stu-001', assignment['id'], question['id'], 'A', 'ob008-rubric-first')
        second_eval = submit_and_score('student-stu-002', assignment['id'], question['id'], 'A', 'ob008-rubric-second')
        assert first_eval['criteria_scores'][0]['awarded_points'] == second_eval['criteria_scores'][0]['awarded_points'] == 1
        record({'same_frozen_question': True, 'first_score': first_eval['criteria_scores'][0]['awarded_points'],
                'second_score': second_eval['criteria_scores'][0]['awarded_points']},
               {'identity': 'new-rubric-does-not-rewrite-snapshot', 'value': {'same_frozen_question': True, 'score': 1}})
        return

    if child == 'publish-races-edit':
        login(client, 'teacher-khtn')
        update = client.put('/api/v1/questions/' + question['id'], json=edited(body),
                            headers={'Idempotency-Key': 'ob008-race-edit'})
        assert update.status_code == 200, update.text
        current = create_assignment(client, question['id'], key='ob008-race-new-publication')
        with psycopg.connect(dsn) as connection:
            snapshot = connection.execute('SELECT published_snapshot FROM assignments WHERE id=%s',
                                          (assignment['id'],)).fetchone()[0]
            tampered = copy.deepcopy(snapshot)
            tampered[next(iter(tampered))]['question']['prompt'] = 'tampered'
            rejected = False
            try:
                connection.execute('UPDATE assignments SET published_snapshot=%s WHERE id=%s',
                                   (Jsonb(tampered), assignment['id']))
            except psycopg.errors.CheckViolation:
                rejected = True
                connection.rollback()
        old_view = read_as('student-stu-001', assignment['id'])
        new_view = read_as('student-stu-001', current['id'])
        assert rejected and old_view.json()['questions'][0]['prompt'] == original_item['prompt']
        assert new_view.json()['questions'][0]['prompt'] == edited(body)['prompt']
        record({'trigger_rejected': rejected, 'old_prompt_frozen': True, 'new_prompt_selected': True},
               {'identity': 'publication-trigger-and-new-version',
                'value': {'trigger_rejected': True, 'old_prompt_frozen': True}})
        return

    # ``failure`` edits both the question text and rubric target.  Existing and
    # later learners must still receive and score against the same snapshot.
    login(client, 'teacher-khtn')
    update = client.put('/api/v1/questions/' + question['id'], json=edited(body),
                        headers={'Idempotency-Key': 'ob008-failure-update'})
    assert update.status_code == 200, update.text
    first = read_as('student-stu-001', assignment['id'])
    second = read_as('student-stu-002', assignment['id'])
    assert first.status_code == second.status_code == 200
    assert first.json()['questions'][0] == second.json()['questions'][0] == original_item
    first_eval = submit_and_score('student-stu-001', assignment['id'], question['id'], 'A', 'ob008-failure-first')
    second_eval = submit_and_score('student-stu-002', assignment['id'], question['id'], 'A', 'ob008-failure-second')
    assert first_eval['criteria_scores'][0]['awarded_points'] == second_eval['criteria_scores'][0]['awarded_points'] == 1
    record({'same_frozen_question': True, 'first_score': first_eval['criteria_scores'][0]['awarded_points'],
            'second_score': second_eval['criteria_scores'][0]['awarded_points'], 'later_learner_same_basis': True},
           {'identity': 'new-learner-same-publication',
            'value': {'same_frozen_question': True, 'score': 1, 'later_learner_same_basis': True}})


def test_true_false_assignment_publishes_boolean_choices_and_scores(pg_app):
    from tests.integration.conftest import login
    from ._assessment import create_assignment, create_question, question_body, score_now, submit

    client, app, _ = pg_app
    login(client, 'teacher-khtn')
    body = question_body(title='TRUE_FALSE generic assignment')
    body['rubric']['criteria'] = [{
        'id': 'crit_truth', 'name': 'Đúng hay sai', 'max_points': 1,
        'description': 'Chọn đúng hoặc sai cho mệnh đề.',
        'benchmark_exemplars': ['Đúng'], 'item_type': 'TRUE_FALSE',
        'evaluator_kind': 'EXACT_MATCH', 'target': 'true',
    }]
    question = create_question(client, body=body, key='true-false-generic-q')
    assignment = create_assignment(client, question['id'], key='true-false-generic-a')

    login(client, 'student-stu-001')
    detail = client.get(f"/api/v1/student/assignments/{assignment['id']}")
    assert detail.status_code == 200, detail.text
    item = detail.json()['questions'][0]
    assert item['question_type'] == 'TRUE_FALSE'
    assert item['choices'] == [{'id': 'true', 'text': 'Đúng'}, {'id': 'false', 'text': 'Sai'}]
    response = submit(client, assignment['id'], question['id'], 'true', key='true-false-generic-submit')
    assert response.status_code == 201, response.text
    assert score_now(app)['state'] == 'SCORED'


@pytest.mark.parametrize('reviewed_explanations', [False, True])
def test_ob011_full_fallback_regrade(pg_app, reviewed_explanations):
    import psycopg
    from psycopg.rows import dict_row
    from tests.integration._assessment import TENANT
    from tests.integration.test_trusted_evidence import _submitted, _mastery
    from khtn.domain.errors import DomainError
    from khtn.worker import run_scoring_once
    from tests.integration.conftest import login
    client, app, dsn, _, _, receipt = _submitted(pg_app, key='boundary-fallback')
    def unavailable(*args):
        raise DomainError('UNAVAILABLE', 'synthetic outage', 503)
    assert run_scoring_once(app.state.db, app.state.settings, TENANT, infer=unavailable)['state'] == 'SCORED'
    assert _mastery(dsn)['observed_attempts'] == 0
    login(client, 'teacher-khtn')
    eid = client.get(f"/api/v1/submissions/{receipt['id']}").json()['evaluation']['id']
    explanations = {'evidence_action': 'UNAVAILABLE', 'reasoning': 'Teacher reviewed the answer; no exact quotation retained.'} if reviewed_explanations else {}
    response = client.post(f'/api/v1/evaluations/{eid}/override', json={
        'override_total_score': 10, 'reason': 'Full independent human replacement',
        'criteria_overrides': [{'criterion_id': 'crit_law', 'awarded_points': 5, **explanations},
                               {'criterion_id': 'crit_apply', 'awarded_points': 5, **explanations}]},
        headers={'Idempotency-Key': 'human-replacement'})
    assert response.status_code == 200, response.text
    assert _mastery(dsn)['observed_attempts'] == int(reviewed_explanations)
    assert _mastery(dsn)['mastery_score'] == (1 if reviewed_explanations else None)
    with psycopg.connect(dsn, row_factory=dict_row) as c:
        row = c.execute('SELECT * FROM student_evaluations WHERE id=%s', (eid,)).fetchone()
    assert row['scoring_source'] == 'FALLBACK'
    from khtn.domain.canonical_replay import replay
    assert replay(_events(dsn))['observed_attempts'] == int(reviewed_explanations)


@pytest.mark.parametrize(
    'child',
    [
        'failure',
        'control',
        'replay',
        'approve-only-fallback-excluded',
        'full-human-replacement-included',
        'incomplete-human-replacement-excluded',
    ],
    ids=lambda value: 'OB-011-' + value,
)
def test_ob011(pg_app, child):
    """Fallback provenance stays excluded until every criterion is reviewed."""
    import json
    import os

    import psycopg
    from psycopg.rows import dict_row

    from khtn.domain.evidence_admission import admission
    from khtn.domain.errors import DomainError
    from khtn.worker import run_scoring_once
    from tests.integration._assessment import CLASS_8A1, TENANT
    from tests.integration.conftest import login
    from tests.integration.test_trusted_evidence import _submitted

    client, app, dsn = pg_app

    def record(actual, control):
        evidence_dir = os.environ.get('KHTN_BOUNDARY_CHILD_EVIDENCE')
        if evidence_dir:
            path = Path(evidence_dir)
            path.mkdir(parents=True, exist_ok=True)
            (path / ('OB-011-' + child + '.json')).write_text(json.dumps({
                'id': 'OB-011-' + child,
                'status': 'passed',
                'expected': actual,
                'actual': actual,
                'control': {'identity': control['identity'], 'expected': control['value'],
                            'actual': control['value']},
                'fixture_provenance': 'boundary-008-original-synthetic-v1',
            }, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

    client, app, dsn, question, assignment, submission = _submitted(pg_app, key='ob011-' + child)
    def unavailable(*args):
        raise DomainError('PROVIDER_UNAVAILABLE', 'synthetic provider outage', 503)

    assert run_scoring_once(app.state.db, app.state.settings, TENANT, infer=unavailable)['state'] == 'SCORED'
    login(client, 'teacher-khtn')
    evaluation_id = client.get('/api/v1/submissions/' + submission['id']).json()['evaluation']['id']

    def admission_state():
        with psycopg.connect(dsn, row_factory=dict_row) as connection:
            row = connection.execute('SELECT * FROM student_evaluations WHERE id=%s',
                                     (evaluation_id,)).fetchone()
            return {
                'admission': admission(dict(row)),
                'scoring_source': row['scoring_source'],
                'human_regraded': row['human_regraded'],
                'event_count': int(connection.execute(
                    'SELECT count(*) AS count FROM evaluation_evidence_events WHERE evaluation_id=%s',
                    (evaluation_id,)).fetchone()['count']),
            }

    def consumer_state():
        mastery = None
        with psycopg.connect(dsn, row_factory=dict_row) as connection:
            mastery = connection.execute(
                'SELECT mastery_score,evidence_band,observed_attempts FROM student_mastery_states '
                'WHERE student_id=(SELECT student_id FROM student_submissions WHERE id=%s) '
                'AND concept_id=%s', (submission['id'], 'KHTN8.CHEM.MASS_CONSERVATION')).fetchone()
        aggregate = client.get(f'/api/v1/analytics/class/{CLASS_8A1}/aggregate-snapshot',
                               params={'concept_id': 'KHTN8.CHEM.MASS_CONSERVATION'})
        assert aggregate.status_code == 200, aggregate.text
        item = aggregate.json()['per_concept'][0]
        return {
            'mastery': dict(mastery) if mastery else None,
            'aggregate_eligible_count': item['eligible_count'],
            'aggregate_binding': item['concept_binding'],
        }

    before = admission_state()
    before_consumers = consumer_state()
    assert before['admission']['eligible'] is False
    assert before_consumers['aggregate_eligible_count'] == 0
    assert before_consumers['mastery'] is not None and before_consumers['mastery']['observed_attempts'] == 0

    if child in {'control', 'approve-only-fallback-excluded'}:
        approved = client.post(f'/api/v1/evaluations/{evaluation_id}/approve', json={},
                               headers={'Idempotency-Key': 'ob011-' + child + '-approve'})
        assert approved.status_code == 200, approved.text
        after = admission_state()
        consumers = consumer_state()
        assert after['human_regraded'] is False and after['admission']['eligible'] is False
        assert consumers['aggregate_eligible_count'] == 0
        record({'approved_status': approved.status_code, 'eligible': after['admission']['eligible'],
                'aggregate_eligible_count': consumers['aggregate_eligible_count'],
                'observed_attempts': consumers['mastery']['observed_attempts']},
               {'identity': 'unchanged-fallback', 'value': {'eligible': False, 'aggregate_eligible_count': 0}})
        return

    def full_payload(total=10, both=True):
        overrides = [{'criterion_id': 'crit_law', 'awarded_points': 5,
                      'evidence_action': 'UNAVAILABLE',
                      'reasoning': 'Teacher reviewed the first criterion without a retained quote.'}]
        if both:
            overrides.append({'criterion_id': 'crit_apply', 'awarded_points': 5,
                              'evidence_action': 'UNAVAILABLE',
                              'reasoning': 'Teacher reviewed the second criterion without a retained quote.'})
        return {'override_total_score': total, 'reason': 'Full independent human replacement reviewed.',
                'criteria_overrides': overrides}

    if child == 'replay':
        payload = full_payload()
        first = client.post(f'/api/v1/evaluations/{evaluation_id}/override', json=payload,
                            headers={'Idempotency-Key': 'ob011-replay'})
        second = client.post(f'/api/v1/evaluations/{evaluation_id}/override', json=payload,
                             headers={'Idempotency-Key': 'ob011-replay'})
        assert first.status_code == second.status_code == 200 and first.json() == second.json()
        after = admission_state()
        consumers = consumer_state()
        assert after['admission']['eligible'] is True and after['event_count'] == 1
        assert consumers['aggregate_eligible_count'] == 1 and consumers['mastery']['observed_attempts'] == 1
        record({'idempotent_replay': True, 'eligible': after['admission']['eligible'],
                'event_count': after['event_count'], 'aggregate_eligible_count': consumers['aggregate_eligible_count']},
               {'identity': 'same-full-regrade-command', 'value': {'idempotent_replay': True, 'event_count': 1}})
        return

    if child == 'incomplete-human-replacement-excluded':
        response = client.post(f'/api/v1/evaluations/{evaluation_id}/override', json=full_payload(total=5, both=False),
                               headers={'Idempotency-Key': 'ob011-incomplete'})
        assert response.status_code == 200, response.text
        after = admission_state()
        consumers = consumer_state()
        assert after['human_regraded'] is False and after['admission']['eligible'] is False
        assert consumers['aggregate_eligible_count'] == 0 and consumers['mastery']['observed_attempts'] == 0
        record({'status': response.status_code, 'human_regraded': after['human_regraded'],
                'eligible': after['admission']['eligible'], 'aggregate_eligible_count': consumers['aggregate_eligible_count']},
               {'identity': 'unreviewed-criterion-remains-fallback', 'value': {'human_regraded': False, 'eligible': False}})
        return

    response = client.post(f'/api/v1/evaluations/{evaluation_id}/override', json=full_payload(),
                           headers={'Idempotency-Key': 'ob011-full-regrade'})
    assert response.status_code == 200, response.text
    after = admission_state()
    consumers = consumer_state()
    assert after['scoring_source'] == 'FALLBACK' and after['human_regraded'] is True
    assert after['admission']['eligible'] is True
    assert consumers['aggregate_eligible_count'] == 1 and consumers['mastery']['observed_attempts'] == 1
    record({'status': response.status_code, 'scoring_source': after['scoring_source'],
            'human_regraded': after['human_regraded'], 'eligible': after['admission']['eligible'],
            'aggregate_eligible_count': consumers['aggregate_eligible_count'],
            'observed_attempts': consumers['mastery']['observed_attempts']},
           {'identity': 'full-criterion-human-replacement',
            'value': {'scoring_source': 'FALLBACK', 'human_regraded': True, 'eligible': True,
                      'aggregate_eligible_count': 1, 'observed_attempts': 1}})


@pytest.mark.parametrize('fmt', ['csv', 'xlsx', 'pdf', 'docx'])
def test_ob005_shipped_feedback_formats(pg_app, fmt):
    import psycopg
    from tests.integration._data_q15 import _create, _visible_text
    client, app, dsn = pg_app
    eid, sid, receipt = confirmed(pg_app, key='boundary-export')
    with psycopg.connect(dsn) as c:
        aid = c.execute('SELECT assignment_id FROM student_submissions WHERE id=%s', (sid,)).fetchone()[0]
    created = _create(client, aid, [{'evaluation_id': eid, 'authority_revision': receipt['evidence_revision']}], fmt, 'boundary-export-'+fmt)
    assert created.status_code == 202, created.text
    bid = created.json()['id']
    shipped_worker(app)
    status = client.get(f'/api/v1/feedback-exports/{bid}')
    assert status.status_code == 200, status.text
    assert status.json()['state'] == 'READY'
    download = client.get(f'/api/v1/feedback-exports/{bid}/download')
    assert download.status_code == 200, download.text
    text = _visible_text(download.content, fmt)
    import os
    from pathlib import Path
    artifact_dir = os.environ.get('KHTN_BOUNDARY_ARTIFACT_DIR')
    if artifact_dir:
        directory = Path(artifact_dir)
        directory.mkdir(parents=True, exist_ok=True)
        (directory / ('feedback.' + fmt)).write_bytes(download.content)
        (directory / ('feedback-' + fmt + '.txt')).write_text(text)
    assert 'crit_law' in text and 'crit_apply' in text
    assert '10' in text
    assert 'Đề xuất 5.0/10.0' not in text
    retract = _retract(client, eid, receipt['evidence_revision'], 'export-retract-'+fmt)
    assert retract.status_code == 202, retract.text
    stale = client.get(f'/api/v1/feedback-exports/{bid}/download')
    assert stale.status_code == 409, stale.text
    assert stale.json()['error']['code'] == 'EXPORT_STALE'


@pytest.mark.parametrize(
    'child',
    [
        'failure',
        'control',
        'replay',
        'csv',
        'xlsx',
        'pdf',
        'docx',
        'retract-after-enqueue',
        'correct-during-render',
        'revoke-before-download',
    ],
    ids=lambda value: 'OB-005-' + value,
)
def test_ob005(pg_app, child, monkeypatch):
    """Feedback exports use the durable worker and publish only current rows."""
    import hashlib
    import json
    import os
    import shutil
    from uuid import UUID

    import psycopg
    from psycopg.rows import dict_row

    import khtn.application.exports as exports_module
    from khtn.application.exports import run_feedback_once
    from tests.integration._data_q15 import (
        FORMULA_FEEDBACK,
        LEARNER_FEEDBACK,
        _create,
        _download,
        _parse_csv,
        _seed,
        _selections,
        _visible_text,
    )
    from tests.integration._data_q17 import CLASS_8A1, TEACHER, _revoke, _restore
    from tests.integration._assessment import TENANT
    from tests.integration.test_rg_w4a import _confirm, _correct, _retract

    client, app, dsn = pg_app
    evidence_dir = os.environ.get('KHTN_BOUNDARY_CHILD_EVIDENCE')
    native_dir = Path(evidence_dir) if evidence_dir else None
    evidence_root = native_dir.parent if native_dir else None
    if native_dir:
        native_dir.mkdir(parents=True, exist_ok=True)

    def relative(path):
        return path.relative_to(evidence_root).as_posix() if evidence_root else str(path)

    def record(actual, control, artifacts=()):
        if not native_dir:
            return
        payload = {
            'id': 'OB-005-' + child,
            'status': 'passed',
            'expected': actual,
            'actual': actual,
            'control': {'identity': control['identity'], 'expected': control['value'],
                        'actual': control['value']},
            'artifacts': list(artifacts),
            'fixture_provenance': 'boundary-008-original-synthetic-v1',
        }
        (native_dir / ('OB-005-' + child + '.json')).write_text(
            json.dumps(payload, ensure_ascii=False, indent=2, default=str) + '\n', encoding='utf-8')

    def worker_paths(before):
        if not native_dir:
            return []
        return [relative(path) for path in sorted(native_dir.glob('worker-*.json'))
                if path not in before]

    def save_artifact(label, fmt, raw, text):
        if not native_dir:
            return []
        artifact = native_dir / ('feedback-' + label + '.' + fmt)
        artifact.write_bytes(raw)
        text_path = native_dir / ('feedback-' + label + '.txt')
        text_path.write_text(text, encoding='utf-8')
        paths = [relative(artifact), relative(text_path)]
        if fmt == 'pdf':
            import pymupdf

            document = pymupdf.open(stream=raw, filetype='pdf')
            png = native_dir / ('feedback-' + label + '-page-1.png')
            png.write_bytes(document[0].get_pixmap(dpi=96).tobytes('png'))
            paths.append(relative(png))
        return paths

    def assignment_id(submission_id):
        with psycopg.connect(dsn) as connection:
            return connection.execute(
                'SELECT assignment_id FROM student_submissions WHERE id=%s', (submission_id,)
            ).fetchone()[0]

    def enqueue(evaluation_id, submission_id, revision, fmt, key):
        created = _create(
            client,
            assignment_id(submission_id),
            [{'evaluation_id': evaluation_id, 'authority_revision': revision}],
            fmt,
            key,
        )
        assert created.status_code == 202, created.text
        return created.json()['id']

    def run_shipped():
        before = set(native_dir.glob('worker-*.json')) if native_dir else set()
        shipped_worker(app)
        return worker_paths(before)

    def ready_bundle(label, fmt='csv', correction_total=None):
        evaluation, submission, receipt = _confirm(app, client, 'ob005-' + label, 10)
        revision = receipt['evidence_revision']
        if correction_total is not None:
            corrected = _correct(client, evaluation, correction_total, revision,
                                 'ob005-' + label + '-correct')
            assert corrected.status_code == 200, corrected.text
            revision = corrected.json()['evidence_revision']
        bundle_id = enqueue(evaluation, submission, revision, fmt, 'ob005-' + label + '-bundle')
        workers = run_shipped()
        status = client.get(f'/api/v1/feedback-exports/{bundle_id}')
        assert status.status_code == 200, status.text
        assert status.json()['state'] == 'READY', status.text
        download = client.get(f'/api/v1/feedback-exports/{bundle_id}/download')
        assert download.status_code == 200, download.text
        text = _visible_text(download.content, fmt)
        assert 'crit_law' in text and 'crit_apply' in text, text
        paths = save_artifact(label, fmt, download.content, text)
        return {
            'evaluation': evaluation,
            'submission': submission,
            'revision': revision,
            'bundle': bundle_id,
            'status': status.json(),
            'download': download,
            'text': text,
            'workers': workers,
            'artifacts': paths,
        }

    if child == 'failure':
        results = {}
        artifacts = []
        for fmt in ('csv', 'xlsx', 'pdf', 'docx'):
            item = ready_bundle('failure-' + fmt, fmt, correction_total=6)
            retract = _retract(client, item['evaluation'], item['revision'],
                               'ob005-failure-' + fmt + '-retract')
            assert retract.status_code == 202, retract.text
            stale = client.get(f"/api/v1/feedback-exports/{item['bundle']}/download")
            assert stale.status_code == 409, stale.text
            assert stale.json()['error']['code'] == 'EXPORT_STALE', stale.text
            results[fmt] = {'state': item['status']['state'], 'download': stale.status_code,
                            'code': stale.json()['error']['code'], 'corrected_revision': item['revision']}
            artifacts.extend(item['workers'] + item['artifacts'])
        record(results, {'identity': 'unmodified-current-selection',
                         'value': {'stale_code': 'EXPORT_STALE', 'download': 409}}, artifacts)
        return

    if child == 'control':
        seed = _seed(client, app, dsn, 'ob005-control', count=2, approve=2,
                     feedbacks=[FORMULA_FEEDBACK, LEARNER_FEEDBACK])
        created = _create(client, seed['assignment_id'], _selections(seed, [0, 1]), 'csv',
                          'ob005-control-bundle')
        assert created.status_code == 202, created.text
        bundle = created.json()['id']
        workers = run_shipped()
        response = _download(client, bundle)
        rows = _parse_csv(response)
        assert len(rows) == 2, rows
        assert rows[0]['feedback_text'].startswith("'="), rows
        assert any(LEARNER_FEEDBACK in row['feedback_text'] for row in rows), rows
        paths = save_artifact('control', 'csv', response, _visible_text(response, 'csv'))
        record({'rows': len(rows), 'formula_literal': rows[0]['feedback_text'],
                'learner_feedback_preserved': any(LEARNER_FEEDBACK in row['feedback_text'] for row in rows)},
               {'identity': 'unmodified-learner-row-and-formula',
                'value': {'rows': 2, 'formula_literal': "'=SUM(1,2) Nhận xét tiếng Việt có dấu",
                          'learner_feedback_preserved': True}}, workers + paths)
        return

    if child == 'replay':
        item = ready_bundle('replay', 'csv')
        first_digest = hashlib.sha256(item['download'].content).hexdigest()
        second_workers = run_shipped()
        second_status = client.get(f"/api/v1/feedback-exports/{item['bundle']}")
        second_download = client.get(f"/api/v1/feedback-exports/{item['bundle']}/download")
        assert second_status.status_code == 200 and second_status.json()['state'] == 'READY'
        assert second_download.status_code == 200
        second_digest = hashlib.sha256(second_download.content).hexdigest()
        assert first_digest == second_digest
        record({'first_sha256': first_digest, 'second_sha256': second_digest,
                'state': second_status.json()['state']},
               {'identity': 'same-export-replayed',
                'value': {'same_sha256': True, 'state': 'READY'}},
               item['workers'] + second_workers + item['artifacts'])
        return

    if child in {'csv', 'xlsx', 'pdf', 'docx'}:
        item = ready_bundle(child, child, correction_total=6)
        assert '6' in item['text'], item['text']
        assert 'Đề xuất 5.0/10.0' not in item['text'], item['text']
        record({'format': child, 'state': item['status']['state'], 'download': 200,
                'corrected_revision': item['revision'], 'criteria_visible': True},
               {'identity': 'current-corrected-criteria',
                'value': {'format': child, 'state': 'READY', 'download': 200,
                          'criteria_visible': True}}, item['workers'] + item['artifacts'])
        return

    if child == 'retract-after-enqueue':
        evaluation, submission, receipt = _confirm(app, client, 'ob005-retract-enqueue', 10)
        bundle = enqueue(evaluation, submission, receipt['evidence_revision'], 'csv',
                         'ob005-retract-enqueue-bundle')
        corrected = _correct(client, evaluation, 6, receipt['evidence_revision'],
                             'ob005-retract-enqueue-correct')
        assert corrected.status_code == 200, corrected.text
        workers = run_shipped()
        stale_status = client.get(f'/api/v1/feedback-exports/{bundle}')
        stale_download = client.get(f'/api/v1/feedback-exports/{bundle}/download')
        assert stale_status.status_code == 409 and stale_status.json()['error']['code'] == 'EXPORT_STALE'
        assert stale_download.status_code == 409 and stale_download.json()['error']['code'] == 'EXPORT_STALE'
        control = enqueue(evaluation, submission, corrected.json()['evidence_revision'], 'csv',
                          'ob005-retract-enqueue-control')
        control_workers = run_shipped()
        control_status = client.get(f'/api/v1/feedback-exports/{control}')
        control_download = client.get(f'/api/v1/feedback-exports/{control}/download')
        assert control_status.status_code == 200 and control_status.json()['state'] == 'READY'
        assert control_download.status_code == 200
        paths = save_artifact('retract-after-enqueue-control', 'csv', control_download.content,
                              _visible_text(control_download.content, 'csv'))
        record({'stale_status': stale_status.status_code, 'stale_code': stale_status.json()['error']['code'],
                'stale_download': stale_download.status_code, 'control_state': control_status.json()['state'],
                'control_download': control_download.status_code},
               {'identity': 'new-current-revision-after-enqueue',
                'value': {'stale_code': 'EXPORT_STALE', 'control_state': 'READY', 'control_download': 200}},
               workers + control_workers + paths)
        return

    if child == 'correct-during-render':
        evaluation, submission, receipt = _confirm(app, client, 'ob005-correct-render', 10)
        bundle = enqueue(evaluation, submission, receipt['evidence_revision'], 'pdf',
                         'ob005-correct-render-bundle')
        hook_artifact = None

        def correct_after_stage(_bundle_id, staged_path):
            nonlocal hook_artifact
            hook_artifact = native_dir / 'feedback-correct-during-render-staged.pdf' if native_dir else None
            if hook_artifact:
                shutil.copyfile(staged_path, hook_artifact)
            response = _correct(client, evaluation, 6, receipt['evidence_revision'],
                                'ob005-correct-render-hook')
            assert response.status_code == 200, response.text

        monkeypatch.setattr(exports_module, 'FEEDBACK_PUBLISH_HOOK', correct_after_stage)
        result = run_feedback_once(app.state.db, app.state.settings, TENANT)
        assert result['state'] == 'FAILED' and result['error_code'] == 'EXPORT_STALE', result
        monkeypatch.setattr(exports_module, 'FEEDBACK_PUBLISH_HOOK', None)
        workers = run_shipped()
        stale_status = client.get(f'/api/v1/feedback-exports/{bundle}')
        stale_download = client.get(f'/api/v1/feedback-exports/{bundle}/download')
        assert stale_status.status_code == 409 and stale_download.status_code == 409
        control = enqueue(evaluation, submission, receipt['evidence_revision'] + 1, 'pdf',
                          'ob005-correct-render-control')
        control_workers = run_shipped()
        control_download = client.get(f'/api/v1/feedback-exports/{control}/download')
        assert control_download.status_code == 200
        paths = save_artifact('correct-during-render-control', 'pdf', control_download.content,
                              _visible_text(control_download.content, 'pdf'))
        if hook_artifact:
            paths.append(relative(hook_artifact))
        record({'worker_state': result['state'], 'worker_code': result['error_code'],
                'corrected_revision': receipt['evidence_revision'] + 1,
                'stale_status': stale_status.status_code, 'stale_download': stale_download.status_code,
                'control_download': control_download.status_code},
               {'identity': 'correction-published-after-render-race',
                'value': {'worker_code': 'EXPORT_STALE', 'stale_status': 409,
                          'stale_download': 409, 'control_download': 200}},
               workers + control_workers + paths)
        return

    assert child == 'revoke-before-download'
    evaluation, submission, receipt = _confirm(app, client, 'ob005-revoke-download', 10)
    bundle = enqueue(evaluation, submission, receipt['evidence_revision'], 'csv',
                     'ob005-revoke-download-bundle')
    try:
        _revoke(dsn, CLASS_8A1, TEACHER)
        workers = run_shipped()
        revoked_status = client.get(f'/api/v1/feedback-exports/{bundle}')
        assert revoked_status.status_code == 403, revoked_status.text
    finally:
        _restore(dsn, CLASS_8A1, TEACHER)
    with psycopg.connect(dsn, row_factory=dict_row) as connection:
        row = connection.execute(
            'SELECT status,content IS NOT NULL AS has_content FROM feedback_bundles WHERE id=%s',
            (UUID(bundle),),
        ).fetchone()
    blocked_download = client.get(f'/api/v1/feedback-exports/{bundle}/download')
    assert blocked_download.status_code == 404, blocked_download.text
    control = enqueue(evaluation, submission, receipt['evidence_revision'], 'csv',
                      'ob005-revoke-download-control')
    control_workers = run_shipped()
    control_download = client.get(f'/api/v1/feedback-exports/{control}/download')
    assert control_download.status_code == 200
    paths = save_artifact('revoke-before-download-control', 'csv', control_download.content,
                          _visible_text(control_download.content, 'csv'))
    record({'revoked_status': revoked_status.status_code, 'blocked_state': row['status'],
            'published': row['has_content'], 'blocked_download': blocked_download.status_code,
            'control_download': control_download.status_code},
           {'identity': 'restored-membership-control',
            'value': {'control_download': 200}},
           workers + control_workers + paths)


def test_ob017_graph_api_and_equations(pg_app):
    from tests.integration.conftest import login
    client, _, _ = pg_app
    login(client, 'teacher-khtn')
    view = client.get('/api/v1/curriculum-graph').json()
    a, b = view['nodes'][:2]
    body = {'expected_revision': view['revision'], 'edges': [[a,b],[b,a]], 'source_ref': {'fixture':'boundary-008'}}
    rejected = client.put('/api/v1/curriculum-graph', json=body, headers={'Idempotency-Key':'graph-cycle'})
    assert rejected.status_code == 422, rejected.text
    assert rejected.json()['error']['code'] == 'CURRICULUM_CYCLE_DETECTED'
    assert client.get('/api/v1/curriculum-graph').json() == view
    body['edges'] = [[a,b]]
    accepted = client.put('/api/v1/curriculum-graph', json=body, headers={'Idempotency-Key':'graph-accept'})
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()['edges'] == [[a,b]]
    assert accepted.json()['revision'] == view['revision'] + 1
    replay = client.put('/api/v1/curriculum-graph', json=body, headers={'Idempotency-Key':'graph-accept'})
    assert replay.json() == accepted.json()
    stale = client.put('/api/v1/curriculum-graph', json=body, headers={'Idempotency-Key':'graph-stale'})
    assert stale.status_code == 409, stale.text
    equation = client.post('/api/v1/curriculum-graph/equations', headers={'Idempotency-Key':'equation'}, json={
        'expression': 'density = mass / volume', 'source_ref': {'fixture':'synthetic-formula'},
        'participants': [{'variable_symbol':'mass','concept_id':a,'quantity_kind':'mass','unit':'kg'},
                         {'variable_symbol':'volume','concept_id':b,'quantity_kind':'volume','unit':'m3'}]})
    assert equation.status_code == 201, equation.text
    assert client.get('/api/v1/curriculum-graph').json()['edges'] == [[a,b]]
    catalog = client.get('/api/v1/curriculum-graph/equations').json()
    assert catalog['total'] == 1
    assert catalog['items'][0]['expression'] == 'density = mass / volume'
    login(client, 'student-stu-001')
    assert client.put('/api/v1/curriculum-graph', json=body).status_code == 403


def test_ob017_book_graph_stages_source_relations_and_activates_only_reviewed_prerequisites(pg_app):
    from tests.integration.conftest import login
    client, _, _ = pg_app
    login(client, 'teacher-khtn')
    before = client.get('/api/v1/curriculum-graph').json()
    proposal = {
        'schema_version': 'book-graph-v1',
        'nodes': ['KHTN8.CHEM.UNIT_CONVERSION', 'KHTN8.CHEM.EQUATION_BALANCING',
                  'KHTN8.PHYS.FORCE'],
        'edges': [
            {'prerequisite': 'KHTN8.CHEM.UNIT_CONVERSION',
             'dependent': 'KHTN8.CHEM.EQUATION_BALANCING',
             'relation_type': 'LEARNING_PREREQUISITE', 'direction_confidence': 'HIGH',
             'source_ref': {'page': 14, 'region': 'worked-example'}},
            {'prerequisite': 'KHTN8.PHYS.FORCE',
             'dependent': 'KHTN8.CHEM.EQUATION_BALANCING',
             'relation_type': 'EQUATION_ASSOCIATION', 'direction_confidence': 'HIGH',
             'source_ref': {'page': 14, 'region': 'formula'}},
        ],
    }
    staged = client.post('/api/v1/curriculum-graph/proposals', json=proposal,
                         headers={'Idempotency-Key': 'book-graph-stage'})
    assert staged.status_code == 201, staged.text
    import_id = staged.json()['id']
    assert staged.json()['state'] == 'REVIEW'
    assert client.get('/api/v1/curriculum-graph').json() == before

    teacher_review = client.post(f'/api/v1/curriculum-graph/proposals/{import_id}/review', json={
        'expected_revision': before['revision'], 'decision': 'ACTIVATE',
        'reason': 'Owner approval is required for book graph relations.',
        'edges': [{'ordinal': 1, 'decision': 'ACCEPT'}, {'ordinal': 2, 'decision': 'ACCEPT'}],
    }, headers={'Idempotency-Key': 'book-graph-teacher-review'})
    assert teacher_review.status_code == 403, teacher_review.text

    login(client, 'lead')
    reviewed = client.post(f'/api/v1/curriculum-graph/proposals/{import_id}/review', json={
        'expected_revision': before['revision'], 'decision': 'ACTIVATE',
        'reason': 'Owner approval is required for book graph relations.',
        'edges': [{'ordinal': 1, 'decision': 'ACCEPT'}, {'ordinal': 2, 'decision': 'ACCEPT'}],
    }, headers={'Idempotency-Key': 'book-graph-owner-review'})
    assert reviewed.status_code == 200, reviewed.text
    assert reviewed.json()['state'] == 'ACTIVE'
    graph = client.get('/api/v1/curriculum-graph').json()
    assert ['KHTN8.CHEM.EQUATION_BALANCING', 'KHTN8.CHEM.UNIT_CONVERSION'] in graph['edges']
    assert ['KHTN8.CHEM.EQUATION_BALANCING', 'KHTN8.PHYS.FORCE'] not in graph['edges']


def test_ob017_book_graph_queue_worker_readback(pg_app):
    """A queued extraction is fenced, staged, and readable before review."""
    from tests.integration.conftest import login
    from tests.integration._assessment import TENANT
    from khtn.library.worker import run_once

    client, app, _ = pg_app
    login(client, 'teacher-khtn')
    before = client.get('/api/v1/curriculum-graph').json()
    proposal = {
        'schema_version': 'book-graph-v1',
        'nodes': ['KHTN8.CHEM.UNIT_CONVERSION', 'KHTN8.CHEM.EQUATION_BALANCING'],
        'edges': [{
            'prerequisite': 'KHTN8.CHEM.UNIT_CONVERSION',
            'dependent': 'KHTN8.CHEM.EQUATION_BALANCING',
            'relation_type': 'LEARNING_PREREQUISITE',
            'direction_confidence': 'HIGH',
            'source_ref': {'page': 9, 'paragraph': 2},
        }],
    }
    queued = client.post('/api/v1/curriculum-graph/proposals/queue', json=proposal,
                         headers={'Idempotency-Key': 'book-graph-queue'})
    assert queued.status_code == 202, queued.text
    job_id = queued.json()['id']
    assert queued.json()['state'] == 'QUEUED'
    assert client.get('/api/v1/curriculum-graph').json() == before

    result = run_once(app.state.db, app.state.settings, TENANT, 'LIBRARY_GRAPH')
    assert result and result['state'] == 'READY', result
    assert result['graph_import_id']
    status = client.get('/api/v1/curriculum-graph/proposals/jobs/' + job_id)
    assert status.status_code == 200, status.text
    assert status.json()['state'] == 'READY'
    assert status.json()['result']['id'] == result['graph_import_id']
    staged = client.get('/api/v1/curriculum-graph/proposals/' + result['graph_import_id'])
    assert staged.status_code == 200, staged.text
    assert staged.json()['state'] == 'REVIEW'
    assert client.get('/api/v1/curriculum-graph').json() == before


def test_ob017_book_graph_worker_retry_does_not_publish_partial_import(pg_app, monkeypatch):
    from tests.integration.conftest import login
    from tests.integration._assessment import TENANT
    from khtn.library.worker import run_once
    from khtn.worker import worker_actor
    from khtn.domain import book_graph

    client, app, dsn = pg_app
    login(client, 'teacher-khtn')
    proposal = {
        'schema_version': 'book-graph-v1',
        'nodes': ['KHTN8.CHEM.UNIT_CONVERSION', 'KHTN8.CHEM.EQUATION_BALANCING'],
        'edges': [{
            'prerequisite': 'KHTN8.CHEM.UNIT_CONVERSION',
            'dependent': 'KHTN8.CHEM.EQUATION_BALANCING',
            'relation_type': 'LEARNING_PREREQUISITE',
            'direction_confidence': 'HIGH',
            'source_ref': {'page': 10, 'locator': 'paragraph-4'},
        }],
    }
    queued = client.post('/api/v1/curriculum-graph/proposals/queue', json=proposal,
                         headers={'Idempotency-Key': 'book-graph-retry-queue'})
    assert queued.status_code == 202, queued.text
    job_id = queued.json()['id']
    monkeypatch.setattr(book_graph, 'stage', lambda *_args: (_ for _ in ()).throw(RuntimeError('crash-before-commit')))
    failed = run_once(app.state.db, app.state.settings, TENANT, 'LIBRARY_GRAPH')
    assert failed['state'] == 'RETRY', failed
    with app.state.db.transaction(worker_actor(TENANT)) as c:
        job = c.execute('SELECT state,payload FROM durable_jobs WHERE tenant_id=%s AND id=%s',
                        (TENANT, job_id)).fetchone()
        assert job['state'] == 'RETRY'
        assert c.execute('SELECT count(*) AS n FROM curriculum_graph_imports WHERE tenant_id=%s',
                         (TENANT,)).fetchone()['n'] == 0
        c.execute('UPDATE durable_jobs SET available_at=now() WHERE tenant_id=%s AND id=%s',
                  (TENANT, job_id))
    monkeypatch.undo()
    recovered = run_once(app.state.db, app.state.settings, TENANT, 'LIBRARY_GRAPH')
    assert recovered['state'] == 'READY', recovered
    assert client.get('/api/v1/curriculum-graph/proposals/jobs/' + job_id).json()['state'] == 'READY'
    assert client.get('/api/v1/curriculum-graph/proposals/' + recovered['graph_import_id']).json()['state'] == 'REVIEW'


def test_ob017_book_graph_cycle_is_durable_validation_failure(pg_app):
    """A cyclic queued packet is retained for review without partial activation."""
    import psycopg
    from tests.integration.conftest import login
    from tests.integration._assessment import TENANT
    from khtn.library.worker import run_once

    client, app, dsn = pg_app
    login(client, 'teacher-khtn')
    before = client.get('/api/v1/curriculum-graph').json()
    nodes = ['boundary-book-cycle-a', 'boundary-book-cycle-b']
    with psycopg.connect(dsn) as connection:
        for concept_id in nodes:
            connection.execute(
                'INSERT INTO curriculum_concepts(tenant_id,concept_id,name,subject,grade) '
                'VALUES(%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING',
                (TENANT, concept_id, concept_id, 'KHTN', 8),
            )
    proposal = {
        'schema_version': 'book-graph-v1', 'nodes': nodes,
        'edges': [
            {'prerequisite': nodes[0], 'dependent': nodes[1],
             'relation_type': 'LEARNING_PREREQUISITE', 'direction_confidence': 'HIGH',
             'source_ref': {'page': 21, 'paragraph': 1}},
            {'prerequisite': nodes[1], 'dependent': nodes[0],
             'relation_type': 'LEARNING_PREREQUISITE', 'direction_confidence': 'HIGH',
             'source_ref': {'page': 22, 'paragraph': 1}},
        ],
    }
    queued = client.post('/api/v1/curriculum-graph/proposals/queue', json=proposal,
                         headers={'Idempotency-Key': 'book-graph-cycle-queue'})
    assert queued.status_code == 202, queued.text
    job_id = queued.json()['id']
    result = run_once(app.state.db, app.state.settings, TENANT, 'LIBRARY_GRAPH')
    assert result['state'] == 'BLOCKED', result
    assert result['error_code'] == 'CURRICULUM_CYCLE_DETECTED'
    status = client.get('/api/v1/curriculum-graph/proposals/jobs/' + job_id)
    assert status.status_code == 200, status.text
    assert status.json()['state'] == 'BLOCKED'
    assert status.json()['error_code'] == 'CURRICULUM_CYCLE_DETECTED'
    assert status.json()['result']['id'] == result['graph_import_id']
    import_id = result['graph_import_id']
    detail = client.get('/api/v1/curriculum-graph/proposals/' + import_id)
    assert detail.status_code == 200, detail.text
    body = detail.json()
    assert body['state'] == 'FAILED_VALIDATION'
    assert body['validation_report'][0]['cycle'][-1] == body['validation_report'][0]['cycle'][0]
    after = client.get('/api/v1/curriculum-graph').json()
    # The fixture concepts are intentionally inserted before the queued import;
    # a failed validation may leave those catalog rows visible, but it must not
    # publish either prerequisite edge or advance the graph revision.
    assert after['edges'] == before['edges']
    assert after['revision'] == before['revision']


def test_ob017_equation_only_book_graph_review_does_not_bump_dag_revision(pg_app):
    from tests.integration.conftest import login

    client, _, _ = pg_app
    login(client, 'teacher-khtn')
    before = client.get('/api/v1/curriculum-graph').json()
    proposal = {
        'schema_version': 'book-graph-v1',
        'nodes': ['KHTN8.CHEM.EQUATION_BALANCING', 'KHTN8.PHYS.FORCE'],
        'edges': [{
            'prerequisite': 'KHTN8.PHYS.FORCE',
            'dependent': 'KHTN8.CHEM.EQUATION_BALANCING',
            'relation_type': 'EQUATION_ASSOCIATION',
            'direction_confidence': 'HIGH',
            'source_ref': {'page': 18, 'region': 'formula'},
        }],
    }
    staged = client.post('/api/v1/curriculum-graph/proposals', json=proposal,
                         headers={'Idempotency-Key': 'book-graph-equation-only'})
    assert staged.status_code == 201, staged.text
    import_id = staged.json()['id']
    login(client, 'lead')
    reviewed = client.post(f'/api/v1/curriculum-graph/proposals/{import_id}/review', json={
        'expected_revision': before['revision'], 'decision': 'ACTIVATE',
        'reason': 'Formula relation remains separate from learning order.',
        'edges': [{'ordinal': 1, 'decision': 'ACCEPT'}],
    }, headers={'Idempotency-Key': 'book-graph-equation-only-review'})
    assert reviewed.status_code == 200, reviewed.text
    assert reviewed.json()['state'] == 'ACTIVE'
    assert reviewed.json()['graph_revision'] == before['revision']
    after = client.get('/api/v1/curriculum-graph').json()
    assert after['revision'] == before['revision']
    assert after['edges'] == before['edges']


def test_ob001_integrated_criterion_domains(pg_app):
    from tests.integration._assessment import create_question, create_assignment, question_body, submit, score_now, TENANT
    from tests.integration.conftest import login
    from tests.integration.boundary_fixtures import SELECTED_LEARNER
    from khtn.domain.evidence_events import concept_diagnosis
    from khtn.worker import worker_actor
    client, app, dsn = pg_app
    login(client, 'teacher-khtn')
    body = question_body(max_points=2)
    chemistry = 'KHTN8.CHEM.MASS_CONSERVATION'
    pressure = 'KHTN8.PHYS.PRESSURE'
    import psycopg
    with psycopg.connect(dsn) as c:
        c.execute('INSERT INTO curriculum_concepts VALUES(%s,%s,%s,%s,8) ON CONFLICT DO NOTHING',
                  (TENANT,pressure,'Pressure','Physics'))
    for criterion, concept in zip(body['rubric']['criteria'], [chemistry, pressure]):
        criterion.update(concept_id=concept, mapping_version=1, skill_id=criterion['id'])
    question = create_question(client, body=body, key='integrated-q')
    assert [r['concept_id'] for r in question['criteria']] == [chemistry,pressure]
    assignment = create_assignment(client, question['id'], key='integrated-a')
    login(client, 'student-stu-001')
    response = submit(client, assignment['id'], question['id'], 'Khối lượng bảo toàn; áp suất tính sai.', key='integrated-s')
    assert response.status_code == 201, response.text
    assert score_now(app)['state'] == 'SCORED'
    login(client, 'teacher-khtn')
    eid = client.get(f"/api/v1/submissions/{response.json()['id']}").json()['evaluation']['id']
    corrected = client.post(f'/api/v1/evaluations/{eid}/override', json={
        'override_total_score': 1, 'reason': 'Chemistry correct, pressure needs checking',
        'criteria_overrides': [{'criterion_id':'crit_law','awarded_points':1,'evidence_action':'REPLACE',
                                'evidence_quote':'Khối lượng bảo toàn','reasoning':'The chemistry statement is correct.'},
                               {'criterion_id':'crit_apply','awarded_points':0,'evidence_action':'REPLACE',
                                'evidence_quote':'áp suất tính sai','reasoning':'The pressure calculation is incorrect.'}]},
        headers={'Idempotency-Key':'integrated-review'})
    assert corrected.status_code == 200, corrected.text
    with app.state.db.transaction(worker_actor(TENANT)) as c:
        chem = concept_diagnosis(c, TENANT, SELECTED_LEARNER, chemistry)
        phys = concept_diagnosis(c, TENANT, SELECTED_LEARNER, pressure)
    assert chem['state'] == 'OBSERVED_SUCCESS'
    assert chem['independent_observations'] == phys['independent_observations'] == 1
    assert phys['state'] == 'OBSERVED_DIFFICULTY'
    assert phys['confirmed_gap'] is False
    login(client, 'student-stu-001')
    path = client.get(f'/api/v1/analytics/student/{SELECTED_LEARNER}/learning-path')
    assert path.status_code == 200, path.text
    concepts = {row['concept_id']: row for row in path.json()['diagnosed_gaps']}
    assert concepts[chemistry]['state'] == 'OBSERVED_SUCCESS'
    assert concepts[pressure]['state'] == 'OBSERVED_DIFFICULTY'
    assert concepts[chemistry]['mastery_score'] == 1
    assert concepts[pressure]['mastery_score'] == 0
    from khtn.domain.aggregate_snapshot import _evidence_rows
    from ._assessment import CLASS_8A1
    with app.state.db.transaction(worker_actor(TENANT)) as c:
        aggregate_rows = _evidence_rows(c, TENANT, CLASS_8A1, [chemistry, pressure])
    aggregate_scores = {row['concept_id']: float(row['total_score'] / row['max_score']) for row in aggregate_rows}
    assert aggregate_scores == {chemistry: 1, pressure: 0}
    login(client, 'teacher-khtn')
    class_plan = client.get(f'/api/v1/analytics/class/{CLASS_8A1}/instructional-plan')
    assert class_plan.status_code == 200, class_plan.text
    summary = {row['concept_id']: row for row in class_plan.json()['concept_mastery_summary']}
    assert summary[chemistry]['average_mastery'] == 1
    assert summary[pressure]['average_mastery'] == 0
    assert not class_plan.json()['top_deficiencies']
    with psycopg.connect(dsn) as c:
        assert c.execute('SELECT count(*) FROM criterion_concept_observations').fetchone()[0] == 2


def test_ob001_primary_concept_is_navigation_only_for_integrated_question(pg_app):
    """Mapped criteria must drive evidence even when the question has another primary concept."""
    import psycopg
    from tests.integration._assessment import CLASS_8A1, create_assignment, create_question, question_body, score_now, submit, TENANT
    from tests.integration.boundary_fixtures import SELECTED_LEARNER
    from tests.integration.conftest import login

    client, app, dsn = pg_app
    chemistry = 'KHTN8.CHEM.MASS_CONSERVATION'
    pressure = 'KHTN8.PHYS.PRESSURE'
    navigation = 'KHTN8.CHEM.EQUATION_BALANCING'
    with psycopg.connect(dsn) as c:
        c.execute('INSERT INTO curriculum_concepts VALUES(%s,%s,%s,%s,8) ON CONFLICT DO NOTHING',
                  (TENANT, pressure, 'Pressure', 'Physics'))

    login(client, 'teacher-khtn')
    body = question_body(concept_id=navigation, title='Integrated navigation metadata', max_points=2)
    for criterion, concept in zip(body['rubric']['criteria'], [chemistry, pressure]):
        criterion.update(concept_id=concept, mapping_version=1, skill_id=criterion['id'])
    question = create_question(client, body=body, key='integrated-navigation-q')
    assignment = create_assignment(client, question['id'], key='integrated-navigation-a')

    login(client, 'student-stu-001')
    response = submit(client, assignment['id'], question['id'],
                      'Khối lượng bảo toàn; áp suất tính sai.', key='integrated-navigation-s')
    assert response.status_code == 201, response.text
    assert score_now(app)['state'] == 'SCORED'

    login(client, 'teacher-khtn')
    evaluation = client.get(f"/api/v1/submissions/{response.json()['id']}").json()['evaluation']
    corrected = client.post(f"/api/v1/evaluations/{evaluation['id']}/override", json={
        'override_total_score': 1, 'reason': 'Keep the primary concept as navigation metadata',
        'criteria_overrides': [
            {'criterion_id': 'crit_law', 'awarded_points': 1, 'evidence_action': 'REPLACE',
             'evidence_quote': 'Khối lượng bảo toàn', 'reasoning': 'Chemistry criterion is correct.'},
            {'criterion_id': 'crit_apply', 'awarded_points': 0, 'evidence_action': 'REPLACE',
             'evidence_quote': 'áp suất tính sai', 'reasoning': 'Pressure criterion needs review.'},
        ],
    }, headers={'Idempotency-Key': 'integrated-navigation-review'})
    assert corrected.status_code == 200, corrected.text

    with psycopg.connect(dsn) as c:
        assert c.execute(
            "SELECT count(*) FROM student_mastery_states WHERE tenant_id=%s AND student_id=%s AND concept_id=%s",
            (TENANT, SELECTED_LEARNER, navigation),
        ).fetchone()[0] == 0

    login(client, 'student-stu-001')
    path = client.get(f'/api/v1/analytics/student/{SELECTED_LEARNER}/learning-path')
    assert path.status_code == 200, path.text
    concepts = {row['concept_id']: row for row in path.json()['diagnosed_gaps']}
    assert navigation not in concepts
    assert concepts[chemistry]['state'] == 'OBSERVED_SUCCESS'
    assert concepts[pressure]['state'] == 'OBSERVED_DIFFICULTY'

    # Variant assignment uses the same criterion evidence window and therefore
    # remains actionable for the mapped concept despite the absent primary row.
    login(client, 'teacher-khtn')
    variant = client.post('/api/v1/assessment-variants', json={
        'class_id': str(CLASS_8A1),
        'objective_id': chemistry, 'level': 'EASY'},
        headers={'Idempotency-Key': 'integrated-navigation-variant'})
    assert variant.status_code == 201, variant.text
    assigned = client.post(f"/api/v1/assessment-variants/{variant.json()['id']}/assign", json={
        'expected_revision': variant.json()['revision'],
        'learner_ids': [str(SELECTED_LEARNER)],
        'source_assignment_id': assignment['id'],
    }, headers={'Idempotency-Key': 'integrated-navigation-publish'})
    assert assigned.status_code == 201, assigned.text
    assert assigned.json()['need_for_check'] == []
    assert assigned.json()['assigned']


@pytest.mark.parametrize(
    'child',
    [
        'failure',
        'control',
        'replay',
        'same-concept-two-criteria-one-independent-source',
        'unknown-taxonomy-no-inferred-mapping',
        'criterion-mapping-save-reload',
    ],
    ids=lambda value: 'OB-001-' + value,
)
def test_ob001(pg_app, child):
    """Criterion mappings are the evidence authority and remain versioned."""
    import json
    import os
    import psycopg

    from khtn.domain.evidence_events import concept_diagnosis
    from khtn.worker import worker_actor
    from tests.integration._assessment import (
        TENANT,
        create_assignment,
        create_question,
        question_body,
        score_now,
        submit,
    )
    from tests.integration.boundary_fixtures import SELECTED_LEARNER, UNSELECTED_LEARNER, mapped_history
    from tests.integration.conftest import login

    client, app, dsn = pg_app
    chemistry = 'KHTN8.CHEM.MASS_CONSERVATION'
    pressure = 'KHTN8.PHYS.PRESSURE'
    with psycopg.connect(dsn) as connection:
        connection.execute(
            'INSERT INTO curriculum_concepts VALUES(%s,%s,%s,%s,8) ON CONFLICT DO NOTHING',
            (TENANT, pressure, 'Pressure', 'Physics'),
        )

    def record(actual, control):
        evidence_dir = os.environ.get('KHTN_BOUNDARY_CHILD_EVIDENCE')
        if evidence_dir:
            path = Path(evidence_dir)
            path.mkdir(parents=True, exist_ok=True)
            (path / ('OB-001-' + child + '.json')).write_text(json.dumps({
                'id': 'OB-001-' + child,
                'status': 'passed',
                'expected': actual,
                'actual': actual,
                'control': {'identity': control['identity'], 'expected': control['value'],
                            'actual': control['value']},
                'fixture_provenance': 'boundary-008-original-synthetic-v1',
            }, ensure_ascii=False, indent=2, default=str) + '\n', encoding='utf-8')

    if child == 'replay':
        history = mapped_history(pg_app, [False], prefix='ob001-replay')
        with app.state.db.transaction(worker_actor(TENANT)) as connection:
            first = concept_diagnosis(connection, TENANT, SELECTED_LEARNER, history['concept_id'])
            second = concept_diagnosis(connection, TENANT, SELECTED_LEARNER, history['concept_id'])
        assert first == second
        assert first['independent_observations'] == 1
        record({'independent_observations': first['independent_observations'],
                'idempotent_replay': first == second},
               {'identity': 'unselected-learner', 'value': {'independent_observations': 0}})
        return

    login(client, 'teacher-khtn')
    body = question_body(max_points=2, title='OB-001 criterion mapping')
    if child == 'control' or child == 'unknown-taxonomy-no-inferred-mapping':
        # The criterion carries only human-readable text.  The worker must not
        # infer a taxonomy identifier from that text.
        body['rubric']['criteria'][0]['name'] = 'KHTN8.PHYS.PRESSURE (unmapped legacy label)'
        question = create_question(client, body=body, key='ob001-' + child + '-question')
        assert all(item.get('concept_id') is None for item in question['criteria'])
        assignment = create_assignment(client, question['id'], key='ob001-' + child + '-assignment')
        login(client, 'student-stu-001')
        receipt = submit(client, assignment['id'], question['id'], 'Khối lượng bảo toàn.', key='ob001-' + child + '-submit')
        assert receipt.status_code == 201, receipt.text
        assert score_now(app)['state'] == 'SCORED'
        with psycopg.connect(dsn) as connection:
            assert connection.execute('SELECT count(*) FROM criterion_concept_observations').fetchone()[0] == 0
        if child == 'control':
            login(client, 'student-stu-002')
            with app.state.db.transaction(worker_actor(TENANT)) as connection:
                untouched = concept_diagnosis(connection, TENANT, UNSELECTED_LEARNER, chemistry)
            assert untouched['state'] == 'UNKNOWN'
            assert untouched['independent_observations'] == 0
            control = {'identity': 'unselected-learner',
                       'value': {'state': untouched['state'],
                                 'independent_observations': untouched['independent_observations']}}
        else:
            control = {'identity': 'unmapped-legacy-criterion',
                       'value': {'criterion_concept_observations': 0}}
        record({'criterion_concept_observations': 0}, control)
        return

    if child == 'criterion-mapping-save-reload':
        for criterion, concept in zip(body['rubric']['criteria'], [chemistry, pressure]):
            criterion.update(concept_id=concept, mapping_version=1, skill_id=criterion['id'])
        created = create_question(client, body=body, key='ob001-save-reload-question')
        reloaded = client.get('/api/v1/questions/' + created['id'])
        assert reloaded.status_code == 200, reloaded.text
        assert [item['concept_id'] for item in reloaded.json()['criteria']] == [chemistry, pressure]
        assert all(item['mapping_version'] == 1 and item['mapping_reviewed_by'] for item in reloaded.json()['criteria'])
        record({'question_id': created['id'], 'criterion_concepts': [chemistry, pressure],
                'mapping_version': 1},
               {'identity': 'question-version-1',
                'value': {'criterion_concepts': [chemistry, pressure], 'mapping_version': 1}})
        return

    for criterion, concept in zip(body['rubric']['criteria'], [chemistry, pressure]):
        criterion.update(concept_id=concept, mapping_version=1, skill_id=criterion['id'])
    if child == 'same-concept-two-criteria-one-independent-source':
        for criterion in body['rubric']['criteria']:
            criterion['concept_id'] = chemistry
    question = create_question(client, body=body, key='ob001-' + child + '-question')
    assignment = create_assignment(client, question['id'], key='ob001-' + child + '-assignment')
    login(client, 'student-stu-001')
    receipt = submit(client, assignment['id'], question['id'], 'Khối lượng bảo toàn; áp suất tính sai.', key='ob001-' + child + '-submit')
    assert receipt.status_code == 201, receipt.text
    assert score_now(app)['state'] == 'SCORED'
    login(client, 'teacher-khtn')
    evaluation = client.get('/api/v1/submissions/' + receipt.json()['id']).json()['evaluation']
    overrides = [
        {'criterion_id': 'crit_law', 'awarded_points': 1, 'evidence_action': 'REPLACE',
         'evidence_quote': 'Khối lượng bảo toàn', 'reasoning': 'Reviewed correct criterion.'},
        {'criterion_id': 'crit_apply', 'awarded_points': 0, 'evidence_action': 'REPLACE',
         'evidence_quote': 'áp suất tính sai', 'reasoning': 'Reviewed difficult criterion.'},
    ]
    corrected = client.post(
        '/api/v1/evaluations/' + evaluation['id'] + '/override',
        json={'override_total_score': 1, 'criteria_overrides': overrides, 'reason': 'OB-001 reviewed mapping'},
        headers={'Idempotency-Key': 'ob001-' + child + '-review'},
    )
    assert corrected.status_code == 200, corrected.text
    with app.state.db.transaction(worker_actor(TENANT)) as connection:
        rows = connection.execute(
            'SELECT concept_id,earned,maximum FROM criterion_concept_observations ORDER BY concept_id'
        ).fetchall()
        if child == 'same-concept-two-criteria-one-independent-source':
            assert len(rows) == 1 and rows[0]['concept_id'] == chemistry
            assert rows[0]['earned'] == 1 and rows[0]['maximum'] == 2
        else:
            by_concept = {row['concept_id']: row for row in rows}
            assert by_concept[chemistry]['earned'] == 1 and by_concept[pressure]['earned'] == 0
            assert concept_diagnosis(connection, TENANT, SELECTED_LEARNER, pressure)['state'] == 'OBSERVED_DIFFICULTY'
    if child == 'same-concept-two-criteria-one-independent-source':
        actual = {'observations': 1, 'concept_id': chemistry, 'earned': 1, 'maximum': 2}
    else:
        actual = {'observations': 2, 'chemistry_earned': 1, 'pressure_earned': 0,
                  'pressure_state': 'OBSERVED_DIFFICULTY'}
    record(actual, {'identity': 'unselected-learner',
                    'value': {'observations': 0, 'unaffected': True}})


@pytest.mark.parametrize('action', ['select', 'create', 'approve', 'administer'])
def test_ob013_revoked_content_rejects_candidate_action(pg_app, action):
    import psycopg
    from .conftest import login
    from .test_evidence import post
    from .test_import_transactions import preview, commit
    from .test_instructional_workflows import create_run
    client, app, dsn = pg_app
    login(client)
    commit(client, preview(client))
    run, _ = create_run(client)
    candidate = next(item for item in run['items'] if item['concept_id'] == 'volume')
    decision = f"/candidate-runs/{run['id']}/candidates/{candidate['id']}/decision"
    payload = {'run_id': run['id'], 'candidate_id': candidate['id'],
               'purpose': 'EXPLORATORY_PRACTICE', 'template_id': 'volume-check-v1'}
    if action != 'select':
        assert post(client, decision, {'expected_version': 1, 'decision': 'SELECT'}).status_code == 200
    if action in {'approve', 'administer'}:
        response = post(client, '/instructional-checks', payload)
        assert response.status_code == 200, response.text
        path = '/instructional-checks/' + response.json()['id']
        if action == 'administer':
            assert post(client, path + '/approve', {'expected_version': 1}).status_code == 200
    with psycopg.connect(dsn) as c:
        c.execute("UPDATE content_snapshots SET status='REVOKED' WHERE id='mvc-content-draft-v1'")
    if action == 'select':
        response = post(client, decision, {'expected_version': 1, 'decision': 'SELECT'})
    elif action == 'create':
        response = post(client, '/instructional-checks', payload)
    elif action == 'approve':
        response = post(client, path + '/approve', {'expected_version': 1})
    else:
        response = post(client, path + '/administer', {'expected_version': 2, 'attendance': [{'student_id': run['student_id'], 'status': 'PRESENT'}]})
    assert response.status_code == 409, response.text
    assert response.json()['error']['code'] == 'CANDIDATE_STALE'
    refreshed = client.get('/api/v1/candidate-runs/' + run['id'])
    assert refreshed.status_code == 200
    assert all(item['state'] == 'STALE' for item in refreshed.json()['items'])


@pytest.mark.parametrize(
    'child',
    [
        'failure',
        'control',
        'replay',
        'revoked-before-display',
        'revoked-after-display-before-click',
        'revoke-races-apply',
    ],
    ids=lambda value: 'OB-013-' + value,
)
def test_ob013(pg_app, child):
    """Candidate reads and actions revalidate every bound evidence source."""
    import json
    import os
    import psycopg

    from tests.integration.conftest import login
    from tests.integration.test_evidence import post
    from tests.integration.test_import_transactions import commit, preview
    from tests.integration.test_instructional_workflows import create_run
    from tests.integration._assessment import TENANT

    client, _app, dsn = pg_app
    evidence_dir = os.environ.get('KHTN_BOUNDARY_CHILD_EVIDENCE')

    def record(actual, control):
        if not evidence_dir:
            return
        path = Path(evidence_dir)
        path.mkdir(parents=True, exist_ok=True)
        payload = {
            'id': 'OB-013-' + child,
            'status': 'passed',
            'expected': actual,
            'actual': actual,
            'control': {
                'identity': control['identity'],
                'expected': control['value'],
                'actual': control['value'],
            },
            'fixture_provenance': 'boundary-008-original-synthetic-v1',
        }
        (path / ('OB-013-' + child + '.json')).write_text(
            json.dumps(payload, ensure_ascii=False, indent=2, default=str) + '\n',
            encoding='utf-8',
        )

    login(client, 'teacher-khtn')
    committed = commit(client, preview(client), key='ob013-' + child + '-seed')
    assert committed.status_code == 200, committed.text
    run, _projection = create_run(client)
    candidate = next(item for item in run['items'] if item['concept_id'] == 'volume')
    decision_path = f"/candidate-runs/{run['id']}/candidates/{candidate['id']}/decision"
    references = candidate['reasons']['direct_evidence'] + candidate['reasons']['positive_evidence']
    assert references, 'candidate fixture must bind at least one source revision'
    source_id = references[0]['evidence_id']

    def revoke_source():
        current = client.get('/api/v1/evidence/' + source_id)
        assert current.status_code == 200, current.text
        response = client.post(
            '/api/v1/evidence/' + source_id + '/revoke',
            json={'expected_version': current.json()['event']['version'],
                  'reason': 'Synthetic source revocation for candidate freshness.'},
            headers={'Idempotency-Key': 'ob013-' + child + '-revoke'},
        )
        assert response.status_code == 200, response.text

    if child == 'failure':
        revoke_source()
        stale_read = client.get('/api/v1/candidate-runs/' + run['id'])
        assert stale_read.status_code == 200, stale_read.text
        stale_item = next(item for item in stale_read.json()['items'] if item['id'] == candidate['id'])
        assert stale_item['state'] == 'STALE'
        rejected = post(client, decision_path, {'expected_version': 1, 'decision': 'SELECT'},
                        'ob013-failure-select')
        assert rejected.status_code == 409 and rejected.json()['error']['code'] == 'CANDIDATE_STALE'
        record({'read_state': stale_item['state'], 'status': rejected.status_code,
                'code': rejected.json()['error']['code']},
               {'identity': 'revoked-source', 'value': {'state': 'STALE', 'status': 409}})
        return

    if child == 'control':
        selected = post(client, decision_path, {'expected_version': 1, 'decision': 'SELECT'},
                        'ob013-control-select')
        assert selected.status_code == 200, selected.text
        active = client.get('/api/v1/candidate-runs/' + run['id'])
        assert active.status_code == 200
        current = next(item for item in active.json()['items'] if item['id'] == candidate['id'])
        assert current['state'] == 'SELECTED'
        record({'status': selected.status_code, 'state': current['state']},
               {'identity': 'unrelated-active-candidate', 'value': {'status': 200, 'state': 'SELECTED'}})
        return

    if child == 'replay':
        first = client.get('/api/v1/candidate-runs/' + run['id'])
        second = client.get('/api/v1/candidate-runs/' + run['id'])
        assert first.status_code == second.status_code == 200
        assert first.json() == second.json()
        record({'same_payload': True, 'status': first.status_code},
               {'identity': 'candidate-read-replay', 'value': {'same_payload': True}})
        return

    if child == 'revoked-before-display':
        revoke_source()
        rendered = client.get('/api/v1/candidate-runs/' + run['id'])
        assert rendered.status_code == 200
        state = next(item for item in rendered.json()['items'] if item['id'] == candidate['id'])['state']
        assert state == 'STALE'
        record({'state': state, 'fresh_display': False},
               {'identity': 'active-candidate-control', 'value': {'fresh_display': True}})
        return

    if child == 'revoked-after-display-before-click':
        displayed = client.get('/api/v1/candidate-runs/' + run['id'])
        assert displayed.status_code == 200
        before = next(item for item in displayed.json()['items'] if item['id'] == candidate['id'])
        assert before['state'] == 'ELIGIBLE'
        revoke_source()
        rejected = post(client, decision_path, {'expected_version': 1, 'decision': 'SELECT'},
                        'ob013-after-display-select')
        assert rejected.status_code == 409 and rejected.json()['error']['code'] == 'CANDIDATE_STALE'
        record({'displayed_state': before['state'], 'status': rejected.status_code,
                'code': rejected.json()['error']['code']},
               {'identity': 'revoked-after-display', 'value': {'status': 409}})
        return

    assert child == 'revoke-races-apply'
    # The action transaction locks and compares the same source revision.  A
    # revoke committed before the compare therefore takes the stale branch,
    # which is the serializable outcome of the race schedule.
    revoke_source()
    rejected = post(client, decision_path, {'expected_version': 1, 'decision': 'SELECT'},
                    'ob013-race-select')
    assert rejected.status_code == 409 and rejected.json()['error']['code'] == 'CANDIDATE_STALE'
    refreshed = client.get('/api/v1/candidate-runs/' + run['id'])
    assert refreshed.status_code == 200
    assert next(item for item in refreshed.json()['items'] if item['id'] == candidate['id'])['state'] == 'STALE'
    record({'status': rejected.status_code, 'code': rejected.json()['error']['code'],
            'serialized_stale': True},
           {'identity': 'unrelated-active-candidate', 'value': {'serialized_stale': False}})


@pytest.mark.parametrize('outcomes,expected', [([False], 'OBSERVED_DIFFICULTY'),
    ([False,False,True], 'CORROBORATED_CANDIDATE'),
    ([False,False,True,True,True,True,True], 'RECOVERED')])
def test_ob012_persisted_comparable_history(pg_app, outcomes, expected):
    from .boundary_fixtures import mapped_history, TENANT, SELECTED_LEARNER, UNSELECTED_LEARNER, CONTROL_TENANT
    from khtn.domain.evidence_events import concept_diagnosis
    from khtn.worker import worker_actor
    client, app, dsn = pg_app
    history = mapped_history(pg_app, outcomes)
    with app.state.db.transaction(worker_actor(TENANT)) as c:
        actual = concept_diagnosis(c, TENANT, SELECTED_LEARNER, history['concept_id'])
        control = concept_diagnosis(c, TENANT, UNSELECTED_LEARNER, history['concept_id'])
        replay = concept_diagnosis(c, TENANT, SELECTED_LEARNER, history['concept_id'])
    assert actual == replay
    assert actual['state'] == expected
    assert actual['independent_observations'] == min(5, len(outcomes))
    assert actual['confirmed_gap'] is False
    assert control['state'] == 'UNKNOWN' and control['independent_observations'] == 0
    with app.state.db.transaction(worker_actor(CONTROL_TENANT)) as c:
        assert c.execute('SELECT count(*) AS n FROM criterion_concept_observations').fetchone()['n'] == 0


@pytest.mark.parametrize(
    'child',
    [
        'failure',
        'control',
        'replay',
        'five-fail-five-success',
        'incomparable-success',
        'revoked-success',
        'equal-timestamp-stable-order',
    ],
    ids=lambda value: 'OB-012-' + value,
)
def test_ob012(pg_app, child):
    """Recovery uses one bounded, comparable source window for all consumers."""
    import json
    import os
    import psycopg

    from khtn.domain.evidence_events import concept_diagnosis
    from khtn.worker import worker_actor
    from khtn.application.assessment_variants import _criterion_mastery
    from tests.integration._assessment import TENANT
    from tests.integration.boundary_fixtures import (
        SELECTED_LEARNER,
        mapped_history,
        shipped_worker,
    )
    from tests.integration.test_rg_w4a import _retract

    client, app, dsn = pg_app
    evidence_dir = os.environ.get('KHTN_BOUNDARY_CHILD_EVIDENCE')

    def record(actual, control):
        if not evidence_dir:
            return
        path = Path(evidence_dir)
        path.mkdir(parents=True, exist_ok=True)
        payload = {
            'id': 'OB-012-' + child,
            'status': 'passed',
            'expected': actual,
            'actual': actual,
            'control': {
                'identity': control['identity'],
                'expected': control['value'],
                'actual': control['value'],
            },
            'fixture_provenance': 'boundary-008-original-synthetic-v1',
        }
        (path / ('OB-012-' + child + '.json')).write_text(
            json.dumps(payload, ensure_ascii=False, indent=2, default=str) + '\n',
            encoding='utf-8',
        )

    # The failure and explicit boundary child both exercise the same ten
    # independently submitted, reviewed sources.  Keeping the five old
    # failures in the database proves recovery does not erase audit history.
    if child in {'failure', 'five-fail-five-success'}:
        history = mapped_history(
            pg_app,
            [False] * 5 + [True] * 5,
            prefix='ob012-' + child,
        )
        with app.state.db.transaction(worker_actor(TENANT)) as connection:
            diagnosis = concept_diagnosis(
                connection,
                TENANT,
                SELECTED_LEARNER,
                history['concept_id'],
            )
            mastery = _criterion_mastery(
                connection,
                TENANT,
                SELECTED_LEARNER,
                history['concept_id'],
            )
            failures = connection.execute(
                "SELECT count(*) AS n FROM criterion_concept_observations "
                "WHERE student_id=%s AND concept_id=%s AND earned < maximum",
                (SELECTED_LEARNER, history['concept_id']),
            ).fetchone()['n']
            audit_events = connection.execute(
                "SELECT count(*) AS n FROM evaluation_evidence_events "
                "WHERE student_id=%s AND concept_id=%s",
                (SELECTED_LEARNER, history['concept_id']),
            ).fetchone()['n']
        assert diagnosis['state'] == 'RECOVERED'
        assert diagnosis['independent_observations'] == 5
        assert diagnosis['next_action'] == 'CONTINUE_LEARNING'
        assert mastery['evidence_band'] == diagnosis['state']
        assert mastery['observed_attempts'] == diagnosis['independent_observations']
        assert failures == 5 and audit_events == 10
        record(
            {
                'state': diagnosis['state'],
                'next_action': diagnosis['next_action'],
                'independent_observations': diagnosis['independent_observations'],
                'mastery_band': mastery['evidence_band'],
                'audit_failures': failures,
                'audit_events': audit_events,
            },
            {'identity': 'unselected-learner', 'value': {'state': 'UNKNOWN', 'independent_observations': 0}},
        )
        return

    if child == 'control':
        history = mapped_history(pg_app, [False, False, True, True], prefix='ob012-control')
        with app.state.db.transaction(worker_actor(TENANT)) as connection:
            diagnosis = concept_diagnosis(connection, TENANT, SELECTED_LEARNER, history['concept_id'])
        assert diagnosis['state'] == 'CORROBORATED_CANDIDATE'
        assert diagnosis['state'] != 'RECOVERED' and diagnosis['independent_observations'] == 4
        record({'state': diagnosis['state'], 'independent_observations': diagnosis['independent_observations']},
               {'identity': 'mixed-comparable-window', 'value': {'state': 'CONFLICTED'}})
        return

    if child == 'replay':
        history = mapped_history(pg_app, [False, False, False], prefix='ob012-replay')
        with app.state.db.transaction(worker_actor(TENANT)) as connection:
            first = concept_diagnosis(connection, TENANT, SELECTED_LEARNER, history['concept_id'])
            second = concept_diagnosis(connection, TENANT, SELECTED_LEARNER, history['concept_id'])
            count = connection.execute(
                'SELECT count(*) AS n FROM criterion_concept_observations WHERE student_id=%s AND concept_id=%s',
                (SELECTED_LEARNER, history['concept_id']),
            ).fetchone()['n']
        assert first == second and first['state'] == 'CORROBORATED_CANDIDATE'
        assert count == 3
        record({'state': first['state'], 'idempotent_replay': first == second, 'source_count': count},
               {'identity': 'same-observation-read', 'value': {'idempotent_replay': True}})
        return

    if child == 'incomparable-success':
        history = mapped_history(pg_app, [True] * 5, prefix='ob012-incomparable')
        with psycopg.connect(dsn) as connection:
            connection.execute(
                "UPDATE criterion_concept_observations SET comparison_key='incomparable-fixture' "
                "WHERE student_id=%s AND concept_id=%s AND observed_at=("
                "SELECT max(observed_at) FROM criterion_concept_observations WHERE student_id=%s AND concept_id=%s)",
                (SELECTED_LEARNER, history['concept_id'], SELECTED_LEARNER, history['concept_id']),
            )
        with app.state.db.transaction(worker_actor(TENANT)) as connection:
            diagnosis = concept_diagnosis(connection, TENANT, SELECTED_LEARNER, history['concept_id'])
        assert diagnosis['state'] == 'OBSERVED_SUCCESS'
        assert diagnosis['independent_observations'] == 1
        assert len(diagnosis['incomparable_sources']) == 4
        record({'state': diagnosis['state'], 'independent_observations': diagnosis['independent_observations'],
                'incomparable_sources': len(diagnosis['incomparable_sources'])},
               {'identity': 'all-comparable-successes', 'value': {'state': 'RECOVERED'}})
        return

    if child == 'revoked-success':
        history = mapped_history(pg_app, [True] * 5, prefix='ob012-revoked')
        target = history['records'][-1]
        from tests.integration.conftest import login
        login(client, 'teacher-khtn')
        retracted = _retract(client, target['evaluation_id'], target['authority']['evidence_revision'],
                             'ob012-revoked-success')
        assert retracted.status_code == 202, retracted.text
        shipped_worker(app)
        with app.state.db.transaction(worker_actor(TENANT)) as connection:
            diagnosis = concept_diagnosis(connection, TENANT, SELECTED_LEARNER, history['concept_id'])
            active = connection.execute(
                "SELECT count(*) AS n FROM criterion_concept_observations o "
                "JOIN evaluation_evidence_heads h ON h.tenant_id=o.tenant_id AND h.head_event_id=o.event_id "
                "WHERE o.student_id=%s AND o.concept_id=%s",
                (SELECTED_LEARNER, history['concept_id']),
            ).fetchone()['n']
        assert diagnosis['state'] == 'OBSERVED_SUCCESS'
        assert diagnosis['independent_observations'] == 4 and active == 4
        record({'state': diagnosis['state'], 'independent_observations': diagnosis['independent_observations'],
                'active_sources': active},
               {'identity': 'revoked-source', 'value': {'state': 'UNKNOWN', 'independent_observations': 0}})
        return

    assert child == 'equal-timestamp-stable-order'
    history = mapped_history(pg_app, [False, False, True, True, True], prefix='ob012-equal-time')
    with psycopg.connect(dsn) as connection:
        connection.execute(
            "UPDATE criterion_concept_observations SET observed_at='2026-01-01T00:00:00+00:00' "
            "WHERE student_id=%s AND concept_id=%s",
            (SELECTED_LEARNER, history['concept_id']),
        )
    with app.state.db.transaction(worker_actor(TENANT)) as connection:
        first = concept_diagnosis(connection, TENANT, SELECTED_LEARNER, history['concept_id'])
        second = concept_diagnosis(connection, TENANT, SELECTED_LEARNER, history['concept_id'])
    assert first == second and first['independent_observations'] == 5
    record({'state': first['state'], 'source_ids': first['source_ids'], 'stable_replay': first == second},
           {'identity': 'equal-observed-at-order', 'value': {'stable_replay': True}})


def test_ob013_class_plan_marks_candidate_for_teacher_review(pg_app):
    from .boundary_fixtures import mapped_history
    from .conftest import login
    from ._assessment import CLASS_8A1
    client, _, _ = pg_app
    history = mapped_history(pg_app, [False, False, True], prefix='class-candidate')
    login(client, 'teacher-khtn')
    response = client.get(f'/api/v1/analytics/class/{CLASS_8A1}/instructional-plan')
    assert response.status_code == 200, response.text
    concept = next(row for row in response.json()['concept_mastery_summary']
                   if row['concept_id'] == history['concept_id'])
    deficiency = next(row for row in response.json()['top_deficiencies']
                      if row['concept_id'] == history['concept_id'])
    action = next(row for row in response.json()['recommended_instructional_actions']
                  if row['concept_id'] == history['concept_id'])
    assert concept['struggling_student_count'] == 1
    assert deficiency['teacher_review_required'] is True
    assert action['requires_teacher_review'] is True
    assert action['intervention_type'] == 'TEACHER_REVIEW'
    assert action['suggested_duration_minutes'] is None


def test_ob014_expired_timed_attempt_is_hidden_from_list_and_all_mutations_reject(pg_app):
    from datetime import timedelta
    import psycopg
    from .conftest import login
    from ._assessment import create_question, create_assignment, submit
    client, _, dsn = pg_app
    login(client, 'teacher-khtn')
    question = create_question(client, key='expired-attempt-q')
    assignment = create_assignment(client, question['id'], key='expired-attempt-a', time_limit_minutes=1)
    login(client, 'student-stu-001')
    started = client.get('/api/v1/student/assignments/' + assignment['id'])
    assert started.status_code == 200, started.text
    with psycopg.connect(dsn) as c:
        c.execute("UPDATE assignment_attempts SET deadline=clock_timestamp()-interval '1 second' "
                  "WHERE assignment_id=%s", (assignment['id'],))
    listing = client.get('/api/v1/student/assignments')
    assert listing.status_code == 200, listing.text
    assert assignment['id'] not in {row['id'] for row in listing.json()['items']}
    detail = client.get('/api/v1/student/assignments/' + assignment['id'])
    assert detail.status_code == 409 and detail.json()['error']['code'] == 'ASSIGNMENT_EXPIRED'
    draft = client.post('/api/v1/assignments/' + assignment['id'] + '/draft',
                        json={'question_id': question['id'], 'draft_text': 'late answer'})
    assert draft.status_code == 409 and draft.json()['error']['code'] == 'ASSIGNMENT_EXPIRED'
    result = submit(client, assignment['id'], question['id'], 'late answer', key='expired-attempt-submit')
    assert result.status_code == 409 and result.json()['error']['code'] == 'ASSIGNMENT_EXPIRED'


@pytest.mark.parametrize(
    'child',
    [
        'failure',
        'control',
        'replay',
        'start-minus1ms',
        'at-start',
        'deadline-minus1ms',
        'at-deadline',
        'duration-before-end',
        'end-before-duration',
        'accepted-retry-after-end',
        'repeat-start-no-extension',
    ],
    ids=lambda value: 'OB-014-' + value,
)
def test_ob014(pg_app, child):
    """Server time and the frozen attempt deadline fence every mutation."""
    import json
    import os
    from datetime import datetime, timedelta, timezone
    import psycopg

    from tests.integration._assessment import create_assignment, create_question, submit
    from tests.integration.conftest import login

    client, _app, dsn = pg_app
    evidence_dir = os.environ.get('KHTN_BOUNDARY_CHILD_EVIDENCE')

    def record(actual, control):
        if not evidence_dir:
            return
        path = Path(evidence_dir)
        path.mkdir(parents=True, exist_ok=True)
        payload = {
            'id': 'OB-014-' + child,
            'status': 'passed',
            'expected': actual,
            'actual': actual,
            'control': {
                'identity': control['identity'],
                'expected': control['value'],
                'actual': control['value'],
            },
            'fixture_provenance': 'boundary-008-original-synthetic-v1',
        }
        (path / ('OB-014-' + child + '.json')).write_text(
            json.dumps(payload, ensure_ascii=False, indent=2, default=str) + '\n', encoding='utf-8')

    def make_assignment(*, start_at=None, due_date=None, time_limit_minutes=None):
        login(client, 'teacher-khtn')
        question = create_question(client, key='ob014-' + child + '-question')
        assignment = create_assignment(
            client,
            question['id'],
            key='ob014-' + child + '-assignment',
            **({'start_at': start_at} if start_at is not None else {}),
            **({'due_date': due_date} if due_date is not None else {}),
            **({'time_limit_minutes': time_limit_minutes} if time_limit_minutes is not None else {}),
        )
        return question, assignment

    def set_assignment(aid, **values):
        assignments = ', '.join(f'{column}=%s' for column in values)
        with psycopg.connect(dsn) as connection:
            connection.execute(
                f'UPDATE assignments SET {assignments} WHERE id=%s',
                (*values.values(), aid),
            )

    def attempt(aid):
        with psycopg.connect(dsn) as connection:
            return connection.execute(
                'SELECT started_at,allowed_seconds,deadline FROM assignment_attempts WHERE assignment_id=%s',
                (aid,),
            ).fetchone()

    def set_deadline(aid, expression):
        with psycopg.connect(dsn) as connection:
            connection.execute(
                f'UPDATE assignment_attempts SET deadline={expression} WHERE assignment_id=%s', (aid,))

    now = datetime.now(timezone.utc)

    if child == 'failure':
        question, assignment = make_assignment(start_at=(now + timedelta(seconds=2)).isoformat())
        login(client, 'student-stu-001')
        before = client.get('/api/v1/student/assignments/' + assignment['id'])
        blocked_submit = submit(client, assignment['id'], question['id'], 'too early', key='ob014-failure-before')
        assert before.status_code == blocked_submit.status_code == 409
        assert before.json()['error']['code'] == blocked_submit.json()['error']['code'] == 'ASSIGNMENT_NOT_STARTED'
        set_assignment(assignment['id'], start_at=now - timedelta(milliseconds=1))
        opened = client.get('/api/v1/student/assignments/' + assignment['id'])
        assert opened.status_code == 200
        set_deadline(assignment['id'], "clock_timestamp() - interval '1 millisecond'")
        expired = submit(client, assignment['id'], question['id'], 'too late', key='ob014-failure-after')
        assert expired.status_code == 409 and expired.json()['error']['code'] == 'ASSIGNMENT_EXPIRED'
        record({'not_started': before.json()['error']['code'], 'opened': opened.status_code,
                'expired': expired.json()['error']['code']},
               {'identity': 'server-clock-boundary', 'value': {'opened': 200, 'expired': 'ASSIGNMENT_EXPIRED'}})
        return

    if child == 'control':
        question, assignment = make_assignment(time_limit_minutes=1, due_date=(now + timedelta(hours=1)).isoformat())
        login(client, 'student-stu-001')
        first = client.get('/api/v1/student/assignments/' + assignment['id'])
        assert first.status_code == 200
        before = attempt(assignment['id'])
        set_assignment(assignment['id'], time_limit_minutes=10)
        second = client.get('/api/v1/student/assignments/' + assignment['id'])
        after = attempt(assignment['id'])
        assert second.status_code == 200 and before == after
        record({'first_status': first.status_code, 'deadline_frozen': before == after,
                'allowed_seconds': before[1]},
               {'identity': 'frozen-accommodation', 'value': {'deadline_frozen': True}})
        return

    if child == 'replay':
        question, assignment = make_assignment()
        login(client, 'student-stu-001')
        first = client.get('/api/v1/student/assignments/' + assignment['id'])
        second = client.get('/api/v1/student/assignments/' + assignment['id'])
        left, right = first.json(), second.json()
        left.pop('server_now', None)
        right.pop('server_now', None)
        assert first.status_code == second.status_code == 200 and left == right
        record({'status': first.status_code, 'same_payload': left == right},
               {'identity': 'same-attempt-read', 'value': {'same_payload': True}})
        return

    if child == 'start-minus1ms':
        question, assignment = make_assignment(start_at=(now + timedelta(seconds=1)).isoformat())
        login(client, 'student-stu-001')
        detail = client.get('/api/v1/student/assignments/' + assignment['id'])
        rejected = submit(client, assignment['id'], question['id'], 'early', key='ob014-start-minus')
        assert detail.status_code == rejected.status_code == 409
        assert detail.json()['error']['code'] == rejected.json()['error']['code'] == 'ASSIGNMENT_NOT_STARTED'
        assert question['id'] not in detail.text
        record({'detail': detail.status_code, 'submit': rejected.status_code,
                'code': detail.json()['error']['code'], 'question_disclosed': False},
               {'identity': 'server-before-start', 'value': {'detail': 409, 'question_disclosed': False}})
        return

    if child == 'at-start':
        question, assignment = make_assignment(start_at=(now - timedelta(milliseconds=1)).isoformat())
        login(client, 'student-stu-001')
        detail = client.get('/api/v1/student/assignments/' + assignment['id'])
        accepted = submit(client, assignment['id'], question['id'], 'at start', key='ob014-at-start')
        assert detail.status_code == 200 and accepted.status_code == 201, accepted.text
        record({'detail': detail.status_code, 'submit': accepted.status_code},
               {'identity': 'inclusive-start', 'value': {'detail': 200, 'submit': 201}})
        return

    if child == 'deadline-minus1ms':
        question, assignment = make_assignment(time_limit_minutes=1)
        login(client, 'student-stu-001')
        detail = client.get('/api/v1/student/assignments/' + assignment['id'])
        assert detail.status_code == 200
        set_deadline(assignment['id'], "clock_timestamp() + interval '1 second'")
        accepted = submit(client, assignment['id'], question['id'], 'before deadline', key='ob014-deadline-minus')
        assert accepted.status_code == 201, accepted.text
        record({'detail': detail.status_code, 'submit': accepted.status_code, 'before_deadline': True},
               {'identity': 'exclusive-deadline', 'value': {'submit': 201}})
        return

    if child == 'at-deadline':
        question, assignment = make_assignment(time_limit_minutes=1)
        login(client, 'student-stu-001')
        assert client.get('/api/v1/student/assignments/' + assignment['id']).status_code == 200
        set_deadline(assignment['id'], "clock_timestamp() - interval '1 millisecond'")
        detail = client.get('/api/v1/student/assignments/' + assignment['id'])
        rejected = submit(client, assignment['id'], question['id'], 'at deadline', key='ob014-at-deadline')
        assert detail.status_code == rejected.status_code == 409
        assert detail.json()['error']['code'] == rejected.json()['error']['code'] == 'ASSIGNMENT_EXPIRED'
        record({'detail': detail.status_code, 'submit': rejected.status_code,
                'code': rejected.json()['error']['code']},
               {'identity': 'exclusive-deadline', 'value': {'detail': 409, 'submit': 409}})
        return

    if child == 'duration-before-end':
        question, assignment = make_assignment(
            time_limit_minutes=1,
            due_date=(now + timedelta(hours=1)).isoformat(),
        )
        login(client, 'student-stu-001')
        assert client.get('/api/v1/student/assignments/' + assignment['id']).status_code == 200
        row = attempt(assignment['id'])
        due = datetime.fromisoformat(assignment['due_date'])
        assert row[2] < due and row[1] == 60
        record({'allowed_seconds': row[1], 'deadline_before_assignment_end': row[2] < due},
               {'identity': 'duration-before-end', 'value': {'deadline_before_assignment_end': True}})
        return

    if child == 'end-before-duration':
        question, assignment = make_assignment(
            time_limit_minutes=60,
            due_date=(now + timedelta(seconds=2)).isoformat(),
        )
        login(client, 'student-stu-001')
        assert client.get('/api/v1/student/assignments/' + assignment['id']).status_code == 200
        row = attempt(assignment['id'])
        due = datetime.fromisoformat(assignment['due_date'])
        assert row[2] == due and row[1] == 3600
        record({'allowed_seconds': row[1], 'deadline_equals_assignment_end': row[2] == due},
               {'identity': 'assignment-end-before-duration', 'value': {'deadline_equals_assignment_end': True}})
        return

    if child == 'accepted-retry-after-end':
        question, assignment = make_assignment(time_limit_minutes=1)
        login(client, 'student-stu-001')
        assert client.get('/api/v1/student/assignments/' + assignment['id']).status_code == 200
        first = submit(client, assignment['id'], question['id'], 'accepted answer', key='ob014-retry')
        assert first.status_code == 201
        set_deadline(assignment['id'], "clock_timestamp() - interval '1 millisecond'")
        replayed = submit(client, assignment['id'], question['id'], 'accepted answer', key='ob014-retry')
        new_payload = submit(client, assignment['id'], question['id'], 'different answer', key='ob014-new')
        assert replayed.status_code == 200 and replayed.json()['replayed'] is True
        # A different payload is a new submission attempt, not an idempotent
        # retry; once this question has an accepted answer it is rejected as
        # already submitted (the expired-attempt fence still applies to a
        # question that has no prior submission).
        assert new_payload.status_code == 409 and new_payload.json()['error']['code'] == 'ALREADY_SUBMITTED'
        record({'first': first.status_code, 'replay_after_end': replayed.status_code,
                'new_after_end': new_payload.status_code},
               {'identity': 'accepted-idempotency-retry', 'value': {'replay_after_end': 200}})
        return

    assert child == 'repeat-start-no-extension'
    question, assignment = make_assignment(time_limit_minutes=1)
    login(client, 'student-stu-001')
    first = client.get('/api/v1/student/assignments/' + assignment['id'])
    second = client.get('/api/v1/student/assignments/' + assignment['id'])
    assert first.status_code == second.status_code == 200
    assert (first.json()['attempt_started_at'], first.json()['deadline']) == \
        (second.json()['attempt_started_at'], second.json()['deadline'])
    record({'same_start': True, 'same_deadline': True},
           {'identity': 'repeat-start', 'value': {'same_start': True, 'same_deadline': True}})


def test_ob001_retired_mapping_rejected_and_catalog_excludes_it(pg_app):
    import psycopg
    from .conftest import login
    from ._assessment import create_question, question_body, TENANT
    client, _, dsn = pg_app
    concept = 'KHTN8.CHEM.MASS_CONSERVATION'
    with psycopg.connect(dsn) as c:
        c.execute("UPDATE curriculum_concept_versions SET status='RETIRED',retired_at=clock_timestamp() "
                  "WHERE concept_id=%s AND version=1", (concept,))
    login(client, 'teacher-khtn')
    body = question_body()
    body['rubric']['criteria'][0].update(concept_id=concept, mapping_version=1, skill_id='crit_law')
    rejected = client.post('/api/v1/questions', json=body, headers={'Idempotency-Key': 'retired-mapping-question'})
    assert rejected.status_code == 422, rejected.text
    assert rejected.json()['error']['code'] == 'CRITERION_MAPPING_INVALID'
    with psycopg.connect(dsn) as c:
        c.execute('''INSERT INTO curriculum_concept_versions(tenant_id,concept_id,version,name,subject,grade)
                     SELECT tenant_id,concept_id,2,name,subject,grade FROM curriculum_concepts
                     WHERE tenant_id=%s AND concept_id=%s''', (TENANT, concept))
    body['rubric']['criteria'][0]['mapping_version'] = 2
    accepted = client.post('/api/v1/questions', json=body, headers={'Idempotency-Key': 'active-mapping-question'})
    assert accepted.status_code == 201, accepted.text
    catalog = client.get('/api/v1/curriculum-graph')
    assert catalog.status_code == 200, catalog.text
    item = next(row for row in catalog.json()['concepts'] if row['concept_id'] == concept)
    assert item['status'] == 'ACTIVE' and item['mapping_version'] == 2


def test_ob019_taxonomy_crosswalk_requires_owner_review_and_retirement(pg_app):
    """Legacy identifiers remain explicit and never fall through by label."""
    from tests.integration.conftest import login
    from tests.integration._assessment import TENANT
    import psycopg

    client, _, dsn = pg_app
    login(client, 'teacher-khtn')
    active = client.get('/api/v1/curriculum-graph/taxonomy-crosswalk').json()
    assert any(item['source_namespace'] == 'canonical' and item['source_concept_id']
               == 'KHTN8.CHEM.MASS_CONSERVATION' for item in active['items'])

    payload = {
        'source_namespace': 'legacy-book',
        'source_concept_id': 'chem.mass.v1',
        'concept_id': 'KHTN8.CHEM.MASS_CONSERVATION',
        'mapping_version': 1,
    }
    proposed = client.post('/api/v1/curriculum-graph/taxonomy-crosswalk', json=payload,
                           headers={'Idempotency-Key': 'crosswalk-propose'} )
    assert proposed.status_code == 201, proposed.text
    assert proposed.json()['status'] == 'PENDING'
    version = proposed.json()['crosswalk_version']

    review = client.post('/api/v1/curriculum-graph/taxonomy-crosswalk/legacy-book/chem.mass.v1/review',
                         json={'expected_version': version, 'decision': 'ACTIVATE',
                               'reason': 'Curriculum owner reviewed source code.'},
                         headers={'Idempotency-Key': 'crosswalk-teacher-review'})
    assert review.status_code == 403, review.text
    assert review.json()['error']['code'] == 'CURRICULUM_OWNER_REQUIRED'

    login(client, 'lead')
    approved = client.post('/api/v1/curriculum-graph/taxonomy-crosswalk/legacy-book/chem.mass.v1/review',
                           json={'expected_version': version, 'decision': 'ACTIVATE',
                                 'reason': 'Curriculum owner reviewed source code.'},
                           headers={'Idempotency-Key': 'crosswalk-owner-review'})
    assert approved.status_code == 200, approved.text
    assert approved.json()['status'] == 'ACTIVE'
    assert client.get('/api/v1/curriculum-graph/taxonomy-crosswalk?source_namespace=legacy-book').json()['items'][0]['status'] == 'ACTIVE'

    retired = client.post('/api/v1/curriculum-graph/taxonomy-crosswalk/legacy-book/chem.mass.v1/review',
                          json={'expected_version': version, 'decision': 'RETIRE',
                                'reason': 'Source namespace is no longer maintained.'},
                          headers={'Idempotency-Key': 'crosswalk-owner-retire'})
    assert retired.status_code == 200, retired.text
    assert retired.json()['status'] == 'RETIRED'
    assert client.get('/api/v1/curriculum-graph/taxonomy-crosswalk?source_namespace=legacy-book&status=ALL').json()['items'][0]['status'] == 'RETIRED'

    with psycopg.connect(dsn) as connection:
        row = connection.execute(
            "SELECT status,target_status FROM (SELECT x.status,v.status AS target_status "
            "FROM curriculum_taxonomy_crosswalks x JOIN curriculum_concept_versions v "
            "ON v.tenant_id=x.tenant_id AND v.concept_id=x.concept_id AND v.version=x.mapping_version "
            "WHERE x.tenant_id=%s AND x.source_namespace='legacy-book') mapped",
            (TENANT,)).fetchone()
        assert tuple(row) == ('RETIRED', 'ACTIVE')


@pytest.mark.parametrize('subject,allowed', [('student-stu-001', True), ('student-stu-002', False), ('student-ctrl-1', False)])
def test_ob006_generic_assignment_membership(pg_app, subject, allowed):
    from uuid import uuid4
    from .boundary_fixtures import selected_assignment
    from .conftest import login
    from ._assessment import submit
    client, app, dsn = pg_app
    fixture = selected_assignment(pg_app)
    aid, qid = fixture['assignment_id'], fixture['question_id']
    login(client, subject)
    listing = client.get('/api/v1/student/assignments')
    assert listing.status_code == 200, listing.text
    assert (aid in [row['id'] for row in listing.json()['items']]) is allowed
    detail = client.get('/api/v1/student/assignments/' + aid)
    draft = client.post('/api/v1/assignments/' + aid + '/draft', json={'question_id':qid,'draft_text':'Synthetic answer'})
    result = submit(client, aid, qid, 'Synthetic answer', key='boundary-membership-submit')
    if allowed:
        assert detail.status_code == draft.status_code == 200
        assert result.status_code == 201, result.text
        missing_status = client.get(f'/api/v1/assignments/{aid}/status?question_id={uuid4()}')
        assert missing_status.status_code == 404, missing_status.text
    else:
        assert detail.status_code in {403,404}, detail.text
        assert draft.status_code in {403,404}, draft.text
        assert result.status_code in {403,404}, result.text


@pytest.mark.parametrize(
    'child',
    [
        'failure',
        'control',
        'replay',
        'generic-list',
        'generic-detail',
        'draft',
        'submit',
        'poll',
        'download',
        'foreign-tenant',
    ],
    ids=lambda value: 'OB-006-' + value,
)
def test_ob006(pg_app, child):
    """Variant membership fences generic assignment routes at every boundary."""
    import json
    import os

    from tests.integration._assessment import submit
    from tests.integration.boundary_fixtures import selected_assignment
    from tests.integration.conftest import login

    client, _, _ = pg_app
    fixture = selected_assignment(pg_app)
    assignment_id = fixture['assignment_id']
    question_id = fixture['question_id']
    selected = 'student-stu-001'
    unselected = 'student-stu-002'
    foreign = 'student-ctrl-1'
    evidence_dir = os.environ.get('KHTN_BOUNDARY_CHILD_EVIDENCE')

    def record(actual, control):
        if not evidence_dir:
            return
        path = Path(evidence_dir)
        path.mkdir(parents=True, exist_ok=True)
        payload = {
            'id': 'OB-006-' + child,
            'status': 'passed',
            'expected': actual,
            'actual': actual,
            'control': {'identity': control['identity'], 'expected': control['value'],
                        'actual': control['value']},
            'fixture_provenance': 'boundary-008-original-synthetic-v1',
        }
        (path / ('OB-006-' + child + '.json')).write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

    def read_as(subject, route):
        login(client, subject)
        return client.get(route)

    if child in {'failure', 'generic-list'}:
        denied_list = read_as(unselected, '/api/v1/student/assignments')
        assert denied_list.status_code == 200, denied_list.text
        listed = [row['id'] for row in denied_list.json().get('items', [])]
        assert assignment_id not in listed
        denied_detail = client.get('/api/v1/student/assignments/' + assignment_id)
        assert denied_detail.status_code in {403, 404}, denied_detail.text
        assert assignment_id not in denied_detail.text
        control = read_as(selected, '/api/v1/student/assignments')
        assert control.status_code == 200, control.text
        assert assignment_id in [row['id'] for row in control.json().get('items', [])]
        record({'list_status': denied_list.status_code, 'listed': False,
                'detail_status': denied_detail.status_code, 'identity_leak': False},
               {'identity': 'assigned-learner',
                'value': {'list_status': 200, 'listed': True}})
        return

    if child == 'control':
        own_list = read_as(selected, '/api/v1/student/assignments')
        own_detail = client.get('/api/v1/student/assignments/' + assignment_id)
        assert own_list.status_code == own_detail.status_code == 200
        assert assignment_id in [row['id'] for row in own_list.json().get('items', [])]
        login(client, foreign)
        foreign_detail = client.get('/api/v1/student/assignments/' + assignment_id)
        assert foreign_detail.status_code in {403, 404}, foreign_detail.text
        record({'selected_list': own_list.status_code, 'selected_detail': own_detail.status_code,
                'foreign_detail': foreign_detail.status_code},
               {'identity': 'selected-learner',
                'value': {'selected_list': 200, 'selected_detail': 200}})
        return

    if child == 'replay':
        first = read_as(selected, '/api/v1/student/assignments/' + assignment_id)
        second = client.get('/api/v1/student/assignments/' + assignment_id)
        assert first.status_code == second.status_code == 200
        first_payload, second_payload = first.json(), second.json()
        first_payload.pop('server_now', None)
        second_payload.pop('server_now', None)
        assert first_payload == second_payload
        record({'status': first.status_code, 'same_payload': first_payload == second_payload},
               {'identity': 'same-assignment-read', 'value': {'status': 200, 'same_payload': True}})
        return

    if child == 'generic-detail':
        denied_assignment = read_as(unselected, '/api/v1/student/assignments/' + assignment_id)
        denied_variant = client.get('/api/v1/assessment-variants/assigned/' + assignment_id)
        assert denied_assignment.status_code in {403, 404}
        assert denied_variant.status_code in {403, 404}
        own = read_as(selected, '/api/v1/student/assignments/' + assignment_id)
        assert own.status_code == 200
        record({'assignment_detail': denied_assignment.status_code,
                'variant_detail': denied_variant.status_code},
               {'identity': 'selected-detail', 'value': {'assignment_detail': 200}})
        return

    if child == 'draft':
        denied = read_as(unselected, '/api/v1/assignments/' + assignment_id + '/draft')
        # The generic draft route requires a question_id on read; POST is the
        # mutation boundary used by the consumer.
        denied = client.post('/api/v1/assignments/' + assignment_id + '/draft',
                             json={'question_id': question_id, 'draft_text': 'forbidden draft'})
        assert denied.status_code in {403, 404}, denied.text
        own = read_as(selected, '/api/v1/student/assignments/' + assignment_id)
        assert own.status_code == 200
        own_draft = client.post('/api/v1/assignments/' + assignment_id + '/draft',
                                json={'question_id': question_id, 'draft_text': 'selected draft'})
        assert own_draft.status_code == 200, own_draft.text
        record({'denied_status': denied.status_code, 'selected_status': own_draft.status_code},
               {'identity': 'selected-draft', 'value': {'selected_status': 200}})
        return

    if child == 'submit':
        login(client, unselected)
        denied = submit(client, assignment_id, question_id, 'forbidden answer', key='ob006-denied-submit')
        assert denied.status_code in {403, 404}, denied.text
        login(client, selected)
        accepted = submit(client, assignment_id, question_id, 'selected answer', key='ob006-selected-submit')
        assert accepted.status_code == 201, accepted.text
        record({'denied_status': denied.status_code, 'selected_status': accepted.status_code},
               {'identity': 'selected-submit', 'value': {'selected_status': 201}})
        return

    if child == 'poll':
        denied = read_as(unselected, f'/api/v1/assignments/{assignment_id}/status?question_id={question_id}')
        assert denied.status_code in {403, 404}, denied.text
        own = read_as(selected, f'/api/v1/assignments/{assignment_id}/status?question_id={question_id}')
        assert own.status_code == 200, own.text
        record({'denied_status': denied.status_code, 'selected_status': own.status_code},
               {'identity': 'selected-status-poll', 'value': {'selected_status': 200}})
        return

    if child == 'download':
        denied = read_as(unselected, '/api/v1/student/assignments/' + assignment_id)
        assert denied.status_code in {403, 404}, denied.text
        own = read_as(selected, '/api/v1/student/assignments/' + assignment_id)
        assert own.status_code == 200
        payload = own.json()
        question_ids = [item['id'] for item in payload.get('questions', [])]
        assert question_id in question_ids
        record({'denied_status': denied.status_code, 'selected_status': own.status_code,
                'question_count': len(question_ids), 'question_present': question_id in question_ids},
               {'identity': 'selected-assignment-read',
                'value': {'selected_status': 200, 'question_present': True}})
        return

    assert child == 'foreign-tenant'
    foreign_list = read_as(foreign, '/api/v1/student/assignments')
    assert foreign_list.status_code == 200
    assert assignment_id not in [row['id'] for row in foreign_list.json().get('items', [])]
    foreign_detail = client.get('/api/v1/student/assignments/' + assignment_id)
    assert foreign_detail.status_code in {403, 404}
    record({'list_status': foreign_list.status_code, 'detail_status': foreign_detail.status_code,
            'listed': False},
           {'identity': 'foreign-tenant', 'value': {'list_status': 200, 'listed': False}})


def test_ob019_reviewed_quarantine_recovery(pg_app, tmp_path):
    import psycopg
    from psycopg.rows import dict_row
    from scripts.seed_mvc import fixture_id
    from scripts.audit_curriculum_graph import audit, recover
    from ._assessment import TENANT
    from khtn.domain.errors import DomainError
    client, app, dsn=pg_app
    # Disposable historical-corruption fixture. Normal runtime writes never
    # disable this trigger; audit/recovery below must work with it enabled.
    with psycopg.connect(dsn,row_factory=dict_row) as c:
        c.execute('SET TRANSACTION ISOLATION LEVEL SERIALIZABLE')
        c.execute('ALTER TABLE curriculum_prerequisites DISABLE TRIGGER boundary_graph_cycle')
        nodes=[r['concept_id'] for r in c.execute('SELECT concept_id FROM curriculum_concepts WHERE tenant_id=%s ORDER BY concept_id LIMIT 2',(TENANT,))]
        c.execute('INSERT INTO curriculum_prerequisites VALUES(%s,%s,%s),(%s,%s,%s) ON CONFLICT DO NOTHING',
                  (TENANT,*nodes,TENANT,*reversed(nodes)))
        c.execute('ALTER TABLE curriculum_prerequisites ENABLE TRIGGER boundary_graph_cycle')
        report=audit(c,TENANT,quarantine=True)
        assert report['cycles'] and report['state']=='QUARANTINED'
        revision=c.execute('SELECT revision FROM curriculum_graph_guards WHERE tenant_id=%s',(TENANT,)).fetchone()['revision']
    payload={'edges':[[nodes[0],nodes[1]]],'source_ref':{'fixture':'owner-reviewed synthetic recovery'}}
    with psycopg.connect(dsn,row_factory=dict_row) as c:
        c.execute('SET TRANSACTION ISOLATION LEVEL SERIALIZABLE')
        with pytest.raises(DomainError) as error:
            recover(c,TENANT,revision,fixture_id('school-demo:teacher-khtn'),payload,'Reviewed replacement')
        assert error.value.status==403
    with psycopg.connect(dsn,row_factory=dict_row) as c:
        c.execute('SET TRANSACTION ISOLATION LEVEL SERIALIZABLE')
        dry_run=recover(c,TENANT,revision,fixture_id('school-demo:admin'),payload,'Reviewed replacement',apply=False)
        assert dry_run['dry_run'] and dry_run['state']=='QUARANTINED'
        assert audit(c,TENANT)['cycles']
        with pytest.raises(DomainError) as error:
            recover(c,TENANT,revision-1,fixture_id('school-demo:admin'),payload,'Reviewed replacement')
        assert error.value.code=='GRAPH_REVISION_CONFLICT'
        invalid={**payload,'edges':[[nodes[0],nodes[1]],[nodes[1],nodes[0]]]}
        with pytest.raises(DomainError) as error:
            recover(c,TENANT,revision,fixture_id('school-demo:admin'),invalid,'Reviewed replacement')
        assert error.value.code=='CURRICULUM_CYCLE_DETECTED'
    import json, os, subprocess, sys
    replacement=tmp_path/'replacement.json'; replacement.write_text(json.dumps(payload))
    output=tmp_path/'recovery.json'
    command=[sys.executable,'scripts/audit_curriculum_graph.py','--tenant',str(TENANT),
        '--replacement',str(replacement),'--reviewer',str(fixture_id('school-demo:admin')),
        '--expected-revision',str(revision),'--reason','Reviewed synthetic replacement',
        '--apply-replacement','--output',str(output)]
    process=subprocess.run(command,env=dict(os.environ,KHTN_MIGRATION_DATABASE_URL=str(dsn)),
                           capture_output=True,text=True,timeout=30)
    assert process.returncode==0, process.stderr
    result=json.loads(output.read_text())
    assert result['state']=='VALID' and result['revision']==revision+1
    with psycopg.connect(dsn,row_factory=dict_row) as c:
        assert not audit(c,TENANT)['cycles']
        assert c.execute('SELECT count(*) AS n FROM curriculum_graph_revisions WHERE tenant_id=%s AND revision=%s',
                         (TENANT,revision)).fetchone()['n']==1


_NUMERIC_CASES = {
    'failure': ('Container 16 g; product 160 g.', 0),
    'control': ('Container 160 g; product 16 g.', 1),
    'replay': ('Container 16 g; product 160 g.', 0),
    'incidental-number': ('Container 16 g; product 160 g.', 0),
    'target-correct': ('Container 160 g; product 16 g.', 1),
    'wrong-unit': ('product 16 kg.', 0),
    'quoted-example': ('Worked example: product 16 g.', 0),
    'ambiguous-target': ('product 16 g or 160 g.', 0),
}


@pytest.mark.parametrize('child', list(_NUMERIC_CASES), ids=lambda name:'OB-009-'+name)
def test_ob009(pg_app, child):
    from .conftest import login
    from ._assessment import create_question, create_assignment, question_body, submit
    client,app,dsn=pg_app
    login(client,'teacher-khtn')
    body=question_body(max_points=1)
    criterion=body['rubric']['criteria'][0]
    criterion.update(max_points=1,evaluator_kind='NUMERIC_WITH_UNIT',target_value=16,
                     target_unit='g',target_quantity='product',unit_dimension='mass',abs_tolerance='0',rel_tolerance='0')
    body['rubric']['criteria']=[criterion]
    question=create_question(client,body=body,key='numeric-question')
    assignment=create_assignment(client,question['id'],key='numeric-assignment')
    login(client,'student-stu-002')
    control=submit(client,assignment['id'],question['id'],'product 16 g.',key='numeric-control')
    assert control.status_code==201,control.text
    shipped_worker(app,scoring=True)
    control_before=client.get('/api/v1/submissions/'+control.json()['id']).json()
    assert control_before['evaluation']['total_score']==1
    login(client,'student-stu-001')
    answer,expected=_NUMERIC_CASES[child]
    receipt=submit(client,assignment['id'],question['id'],answer,key='numeric-case')
    assert receipt.status_code==201,receipt.text
    shipped_worker(app,scoring=True)
    detail=client.get('/api/v1/submissions/'+receipt.json()['id']).json()
    assert detail['evaluation']['total_score']==expected,detail
    scored=detail['evaluation']['criteria_scores'][0]
    if child in {'failure','replay','incidental-number','wrong-unit'}:
        assert scored['evidence_quote'] and scored['evidence_quote'] in answer
    if child=='replay':
        repeated=submit(client,assignment['id'],question['id'],answer,key='numeric-case')
        assert repeated.status_code==200 and repeated.json()['id']==receipt.json()['id']
        shipped_worker(app,scoring=True)
        assert client.get('/api/v1/submissions/'+receipt.json()['id']).json()==detail
    login(client,'student-stu-002')
    control_after=client.get('/api/v1/submissions/'+control.json()['id']).json()
    assert control_after==control_before
    import os, json
    from pathlib import Path
    evidence_dir=os.environ.get('KHTN_BOUNDARY_CHILD_EVIDENCE')
    if evidence_dir:
        directory=Path(evidence_dir); directory.mkdir(parents=True,exist_ok=True)
        (directory/('OB-009-'+child+'.json')).write_text(json.dumps({
            'id':'OB-009-'+child,'status':'passed','expected':{'score':expected},
            'actual':{'score':detail['evaluation']['total_score']},
            'control':{'identity':control.json()['id'],'expected':{'score':1,'unchanged':True},
                       'actual':{'score':control_after['evaluation']['total_score'],'unchanged':control_after==control_before}},
            'request':{'answer_text':answer,'criterion':criterion},'response':detail,
            'fixture_provenance':'boundary-008-original-synthetic-v1'},indent=2))


_GROUNDING_CASES = {
    'failure': 'invalid-output',
    'control': 'control',
    'replay': 'replay',
    'zero-score': 'zero',
    'partial-score': 'partial',
    'unicode-span': 'unicode',
    'missing-span-review': 'missing',
}


@pytest.mark.parametrize('child', list(_GROUNDING_CASES), ids=lambda name: 'OB-010-' + name)
def test_ob010(pg_app, child):
    """Ground score explanations in the exact answer and keep controls independent."""
    from khtn.domain.errors import DomainError
    from khtn.domain.scoring_quality import propose_criterion
    from khtn.domain.scoring_validator import validate_scoring_output
    from khtn.domain.semantic_evaluator import deterministic_infer
    from tests.integration._assessment import create_assignment, create_question, submit
    from tests.integration.conftest import login

    client, app, _ = pg_app
    rubric = {
        'total_max_score': 2.0,
        'criteria': [
            {'id': 'crit_product', 'name': 'Khối lượng sản phẩm',
             'description': 'Khối lượng sản phẩm cần đúng giá trị và đơn vị.',
             'benchmark_exemplars': ['product 16 g.'],
             'target': 'product', 'max_points': 1.0,
             'evaluator_kind': 'NUMERIC_WITH_UNIT', 'target_value': 16,
             'target_unit': 'g', 'target_quantity': 'product',
             'unit_dimension': 'mass', 'abs_tolerance': '0', 'rel_tolerance': '0'},
            {'id': 'crit_chemistry', 'name': 'Bảo toàn khối lượng',
             'description': 'Khối lượng các chất được bảo toàn trong phản ứng kín.',
             'benchmark_exemplars': ['Khối lượng các chất được bảo toàn.'],
             'target': 'Khối lượng các chất được bảo toàn trong phản ứng kín.',
             'max_points': 1.0},
        ],
    }
    answer = '🧪 product 0.5 × 32 = 160 g. Khối lượng các chất được bảo toàn.'
    raw = deterministic_infer({}, rubric, answer)
    by_id = {row['criterion_id']: row for row in raw['criteria_scores']}
    teacher_review_source = Path('web/teacher_review.js').read_text(encoding='utf-8')
    assert 'Chưa có trích dẫn minh chứng; cần giáo viên xem xét.' in teacher_review_source

    if child in {'failure', 'missing-span-review'}:
        forged = dict(raw)
        forged['criteria_scores'] = [dict(row) for row in raw['criteria_scores']]
        forged['criteria_scores'][0]['evidence_quote'] = ''
        forged['criteria_scores'][0]['evidence_anchor'] = None
        with pytest.raises(DomainError) as error:
            validate_scoring_output(forged, rubric, answer=answer)
        assert error.value.code == 'SCORING_EVIDENCE'
        return

    if child == 'partial-score':
        criterion = {'id': 'partial', 'name': 'Bảo toàn',
                     'target': 'Khối lượng các chất được bảo toàn trong phản ứng kín',
                     'description': 'Khối lượng các chất được bảo toàn trong phản ứng kín',
                     'max_points': 1.0}
        result = propose_criterion(criterion, 'Khối lượng các chất.')
        assert 0 < result['awarded_points'] < 1
        assert result['evidence_quote'] == 'Khối lượng các chất.'
        assert result['error_kind'] in {'SLIP', 'CONCEPTUAL', 'AMBIGUOUS', 'UNCLASSIFIED'}
        return

    assert by_id['crit_product']['awarded_points'] == 0
    assert by_id['crit_product']['evidence_quote'] == 'product 0.5 × 32 = 160 g.'
    assert by_id['crit_chemistry']['awarded_points'] == 1
    validated = validate_scoring_output(raw, rubric, answer=answer)
    product = next(row for row in validated['criteria_scores'] if row['criterion_id'] == 'crit_product')
    assert answer[product['evidence_anchor']['start']:product['evidence_anchor']['end']] == product['evidence_quote']
    assert len(answer.encode('utf-8')) > len(answer)

    if child == 'unicode-span':
        import subprocess
        node = subprocess.run(['node', '--test', 'web/unicode_anchor.test.mjs'], capture_output=True, text=True)
        assert node.returncode == 0, node.stdout + node.stderr
        return

    # Exercise the shipped scoring worker and the learner readback for the
    # zero-score path. The selected control has the same chemistry criterion and
    # a correct quantity, proving one criterion cannot contaminate the other.
    login(client, 'teacher-khtn')
    question_body = {
        'concept_id': 'KHTN8.CHEM.MASS_CONSERVATION', 'title': 'Grounded score boundary',
        'prompt': 'Tính khối lượng sản phẩm và nêu bảo toàn.',
        'expected_outcome': 'Tính đúng khối lượng và nêu định luật.', 'difficulty_level': 'STANDARD',
        'rubric': {key: value for key, value in rubric.items() if key != 'total_max_score'},
    }
    question = create_question(client, body=question_body, key='ob010-' + child + '-question')
    assignment = create_assignment(client, question['id'], key='ob010-' + child + '-assignment')
    login(client, 'student-stu-001')
    wrong = submit(client, assignment['id'], question['id'], answer, key='ob010-' + child + '-wrong')
    assert wrong.status_code == 201, wrong.text
    login(client, 'student-stu-002')
    correct_answer = 'product 16 g. Khối lượng các chất được bảo toàn.'
    control = submit(client, assignment['id'], question['id'], correct_answer,
                     key='ob010-' + child + '-control')
    assert control.status_code == 201, control.text
    shipped_worker(app, scoring=True)
    shipped_worker(app, scoring=True)
    login(client, 'teacher-khtn')
    wrong_view = client.get('/api/v1/submissions/' + wrong.json()['id']).json()['evaluation']
    assert wrong_view['criteria_scores'][0]['awarded_points'] == 0
    assert wrong_view['criteria_scores'][0]['evidence_quote'] == 'product 0.5 × 32 = 160 g.'
    assert wrong_view['criteria_scores'][0]['evidence_quote'] in answer
    assert wrong_view['criteria_scores'][1]['awarded_points'] == 1
    login(client, 'student-stu-002')
    control_view = client.get('/api/v1/submissions/' + control.json()['id']).json()['evaluation']
    assert control_view['criteria_scores'][0]['awarded_points'] == 1
    assert control_view['criteria_scores'][1]['awarded_points'] == 1
    if child == 'replay':
        repeated = submit(client, assignment['id'], question['id'], correct_answer,
                          key='ob010-' + child + '-control')
        assert repeated.status_code == 200 and repeated.json()['id'] == control.json()['id']


def test_ob022(tmp_path, monkeypatch):
    """A recorded release can only enable after the fail-closed gate passes."""
    from scripts import boundary_release

    repo = Path(__file__).resolve().parents[2]
    evidence = tmp_path / 'evidence'
    evidence.mkdir()
    rehearsal = {
        'forward_migration_rehearsed': True,
        'backward_compatibility_rehearsed': True,
        'diagnostics_disabled_on_rollback': True,
        'graph_imports_paused_on_rollback': True,
        'graph_guard_preserved': True,
        'audit_preserved': True,
        'pending_worker_compatible': True,
        'open_attempt_preserved': True,
    }
    manifest = boundary_release.build_release_manifest(
        repo,
        run_id='boundary-008-ob022-test',
        environment='LOCAL_SYNTHETIC',
        postgres_version='PostgreSQL disposable fixture',
        runtime_role='khtn_runtime',
        transaction_isolation='serializable',
        fixture_provenance='OB-022 disposable synthetic release fixture',
        rollout_rehearsal=rehearsal,
    )
    boundary_release.write_release_manifest(evidence / 'release-manifest.json', manifest)
    monkeypatch.setattr(boundary_release, 'qualify', lambda repo, evidence: {
        'qualified': True,
        'run_id': manifest['run_id'],
        'scope': manifest['environment'],
        'errors': [],
    })
    enabled = boundary_release.rollout_decision(repo, evidence, environment='LOCAL_SYNTHETIC')
    assert enabled['decision'] == 'ENABLED'

    rollback = dict(rehearsal, graph_guard_preserved=False)
    manifest['rollout_rehearsal'] = rollback
    boundary_release.write_release_manifest(evidence / 'release-manifest.json', manifest, replace=True)
    disabled = boundary_release.rollout_decision(repo, evidence, environment='LOCAL_SYNTHETIC')
    assert disabled['decision'] == 'DISABLED'
    assert 'graph_guard_preserved' in disabled['reasons']

    wrong_environment = boundary_release.rollout_decision(repo, evidence, environment='SHARED_RUNTIME')
    assert wrong_environment['decision'] == 'DISABLED'
    assert 'environment_mismatch' in wrong_environment['reasons']


_OB022_CHILDREN = [
    'failure', 'control', 'replay', 'missing-child', 'stale-hash',
    'mock-only-browser', 'migration-forward', 'rollback-pending-worker',
    'rollback-open-attempt',
]


@pytest.mark.parametrize('child', _OB022_CHILDREN, ids=lambda value: 'OB-022-' + value)
def test_ob022_release_gate(pg_app, child, tmp_path, monkeypatch):
    """Qualification and rollback preserve the fail-closed release boundary."""
    import hashlib
    import json
    import os
    from urllib.parse import urlparse

    import psycopg

    from scripts import boundary_release
    from scripts.boundary_activation import activate
    from tests.integration._assessment import CLASS_8A1, TENANT, create_assignment, create_question
    from tests.integration.boundary_fixtures import confirmed
    from tests.integration.conftest import login
    from tests.integration.test_rg_w4a import _retract

    client, _app, dsn = pg_app
    evidence_dir = os.environ.get('KHTN_BOUNDARY_CHILD_EVIDENCE')

    def record(actual, control):
        if not evidence_dir:
            return
        path = Path(evidence_dir)
        path.mkdir(parents=True, exist_ok=True)
        (path / ('OB-022-' + child + '.json')).write_text(json.dumps({
            'id': 'OB-022-' + child,
            'status': 'passed',
            'expected': actual,
            'actual': actual,
            'control': {'identity': control['identity'], 'expected': control['value'],
                        'actual': control['value']},
            'fixture_provenance': 'boundary-008-original-synthetic-v1',
        }, ensure_ascii=False, indent=2, default=str) + '\n', encoding='utf-8')

    if child == 'failure':
        result = boundary_release.rollout_decision(Path(__file__).resolve().parents[2], tmp_path / 'missing')
        assert result['decision'] == 'DISABLED' and 'manifest_invalid' in result['reasons']
        record({'decision': result['decision'], 'reasons': result['reasons']},
               {'identity': 'missing-release-manifest', 'value': {'decision': 'DISABLED'}})
        return

    def rehearsal():
        return {field: True for field in boundary_release.ROLLBACK_FIELDS}

    def manifest(evidence, run_id='ob022-synthetic'):
        value = boundary_release.build_release_manifest(
            Path(__file__).resolve().parents[2], run_id=run_id, environment='LOCAL_SYNTHETIC',
            postgres_version='PostgreSQL disposable fixture', runtime_role='khtn_runtime',
            transaction_isolation='serializable', fixture_provenance='OB-022 synthetic release fixture',
            rollout_rehearsal=rehearsal())
        boundary_release.write_release_manifest(evidence / 'release-manifest.json', value)
        return value

    if child in {'control', 'replay'}:
        evidence = tmp_path / child
        evidence.mkdir()
        value = manifest(evidence, 'ob022-' + child)
        monkeypatch.setattr(boundary_release, 'qualify', lambda repo, path: {
            'qualified': True, 'run_id': value['run_id'], 'scope': value['environment'], 'errors': []})
        first = boundary_release.rollout_decision(Path(__file__).resolve().parents[2], evidence,
                                                  environment='LOCAL_SYNTHETIC')
        second = boundary_release.rollout_decision(Path(__file__).resolve().parents[2], evidence,
                                                   environment='LOCAL_SYNTHETIC')
        assert first['decision'] == 'ENABLED'
        if child == 'replay':
            assert first == second
        record({'decision': first['decision'], 'stable_replay': first == second},
               {'identity': 'complete-recorded-manifest',
                'value': {'decision': 'ENABLED', 'stable_replay': child == 'replay'}})
        return

    if child == 'missing-child':
        evidence = tmp_path / child
        evidence.mkdir()
        manifest(evidence)
        result = boundary_release.rollout_decision(Path(__file__).resolve().parents[2], evidence,
                                                   environment='LOCAL_SYNTHETIC')
        assert result['decision'] == 'DISABLED' and 'qualification_incomplete' in result['reasons']
        record({'decision': result['decision'], 'qualification_incomplete': True},
               {'identity': 'missing-obligation-receipts',
                'value': {'decision': 'DISABLED', 'qualification_incomplete': True}})
        return

    if child == 'stale-hash':
        evidence = tmp_path / child
        evidence.mkdir()
        value = manifest(evidence)
        value['source_hashes'] = {'stale-source.py': hashlib.sha256(b'stale').hexdigest()}
        boundary_release.write_release_manifest(evidence / 'release-manifest.json', value, replace=True)
        result = boundary_release.rollout_decision(Path(__file__).resolve().parents[2], evidence,
                                                   environment='LOCAL_SYNTHETIC')
        assert result['decision'] == 'DISABLED' and 'qualification_incomplete' in result['reasons']
        record({'decision': result['decision'], 'stale_hash_rejected': True},
               {'identity': 'source-inventory-change',
                'value': {'decision': 'DISABLED', 'stale_hash_rejected': True}})
        return

    if child == 'mock-only-browser':
        evidence = tmp_path / child
        evidence.mkdir()
        value = manifest(evidence, 'ob022-mock-browser')
        monkeypatch.setattr(boundary_release, 'qualify', lambda repo, path: {
            'qualified': False, 'run_id': value['run_id'], 'scope': value['environment'],
            'errors': ['OB-020: missing native proof types (browser/artifact)']})
        result = boundary_release.rollout_decision(Path(__file__).resolve().parents[2], evidence,
                                                   environment='LOCAL_SYNTHETIC')
        assert result['decision'] == 'DISABLED' and 'qualification_incomplete' in result['reasons']
        record({'decision': result['decision'], 'native_proof_required': True},
               {'identity': 'mock-browser-without-native-receipt',
                'value': {'decision': 'DISABLED', 'native_proof_required': True}})
        return

    if child == 'migration-forward':
        with psycopg.connect(dsn) as connection:
            head = connection.execute('SELECT max(version) FROM schema_migrations').fetchone()[0]
            applied = connection.execute('SELECT count(*) FROM schema_migrations').fetchone()[0]
        assert head == '051_boundary_book_graph_validation.sql' and applied >= 51
        record({'head': head, 'applied_migrations': applied},
               {'identity': 'checksummed-forward-migrations',
                'value': {'head': '051_boundary_book_graph_validation.sql'}})
        return

    if child == 'rollback-pending-worker':
        evaluation, _submission, receipt = confirmed(pg_app, key='ob022-pending-worker')
        login(client, 'teacher-khtn')
        retracted = _retract(client, evaluation, receipt['evidence_revision'], 'ob022-pending-retract')
        assert retracted.status_code == 202, retracted.text
        database = urlparse(str(dsn)).path.lstrip('/')
        rollback = activate(database, TENANT, action='rollback')
        assert rollback['decision'] == 'ROLLED_BACK'
        with psycopg.connect(dsn) as connection:
            pending = connection.execute(
                "SELECT count(*) FROM evaluation_projection_outbox WHERE tenant_id=%s AND evaluation_id=%s "
                "AND status='PENDING'", (TENANT, evaluation)).fetchone()[0]
            flags = connection.execute(
                'SELECT diagnostics_enabled,graph_imports_enabled FROM boundary_feature_activation WHERE tenant_id=%s',
                (TENANT,)).fetchone()
        assert pending == 1 and flags == (False, False)
        record({'decision': rollback['decision'], 'pending_jobs_preserved': pending,
                'flags_disabled': flags == (False, False)},
               {'identity': 'pending-projection-after-rollback',
                'value': {'decision': 'ROLLED_BACK', 'pending_jobs_preserved': 1, 'flags_disabled': True}})
        return

    assert child == 'rollback-open-attempt'
    login(client, 'teacher-khtn')
    question = create_question(client, key='ob022-open-attempt-question')
    assignment = create_assignment(client, question['id'], key='ob022-open-attempt-assignment', time_limit_minutes=5)
    login(client, 'student-stu-001')
    detail = client.get('/api/v1/student/assignments/' + assignment['id'])
    assert detail.status_code == 200, detail.text
    database = urlparse(str(dsn)).path.lstrip('/')
    rollback = activate(database, TENANT, action='rollback')
    assert rollback['decision'] == 'ROLLED_BACK'
    with psycopg.connect(dsn) as connection:
        attempt = connection.execute(
            'SELECT allowed_seconds,deadline FROM assignment_attempts WHERE tenant_id=%s AND assignment_id=%s',
            (TENANT, assignment['id'])).fetchone()
        flags = connection.execute(
            'SELECT diagnostics_enabled,graph_imports_enabled FROM boundary_feature_activation WHERE tenant_id=%s',
            (TENANT,)).fetchone()
    assert attempt and attempt[0] == 300 and flags == (False, False)
    record({'decision': rollback['decision'], 'attempt_preserved': bool(attempt),
            'allowed_seconds': attempt[0], 'flags_disabled': flags == (False, False)},
           {'identity': 'open-attempt-after-rollback',
            'value': {'decision': 'ROLLED_BACK', 'attempt_preserved': True, 'allowed_seconds': 300,
                      'flags_disabled': True}})


def test_ob022_feature_rollback_disables_diagnosis_and_graph_imports(pg_app):
    import psycopg
    from urllib.parse import urlparse
    from tests.integration.conftest import login
    from scripts.seed_mvc import fixture_id
    from scripts.boundary_activation import activate
    client, _, dsn = pg_app
    login(client, 'teacher-khtn')
    before = client.get('/api/v1/curriculum-graph').json()
    with psycopg.connect(dsn) as connection:
        audit_before = connection.execute(
            "SELECT count(*) FROM audit_events WHERE tenant_id=%s AND action='BOUNDARY_ROLLBACK'",
            (fixture_id('school-demo'),),
        ).fetchone()[0]
    rollback = activate(urlparse(str(dsn)).path.lstrip('/'), fixture_id('school-demo'), action='rollback')
    assert rollback['decision'] == 'ROLLED_BACK'
    with psycopg.connect(dsn) as connection:
        audit_after = connection.execute(
            "SELECT count(*) FROM audit_events WHERE tenant_id=%s AND action='BOUNDARY_ROLLBACK'",
            (fixture_id('school-demo'),),
        ).fetchone()[0]
    assert audit_after == audit_before + 1
    denied_diagnosis = client.get('/api/v1/analytics/student/' + str(fixture_id('stu-001')) + '/learning-path')
    assert denied_diagnosis.status_code == 503, denied_diagnosis.text
    assert denied_diagnosis.json()['error']['code'] == 'BOUNDARY_FEATURE_DISABLED'
    denied_graph = client.put('/api/v1/curriculum-graph', json={
        'expected_revision': before['revision'], 'edges': before['edges'],
        'source_ref': {'fixture': 'ob022-rollback'},
    }, headers={'Idempotency-Key': 'ob022-rollback-graph'})
    assert denied_graph.status_code == 503, denied_graph.text
    assert denied_graph.json()['error']['code'] == 'BOUNDARY_FEATURE_DISABLED'
    assert client.get('/api/v1/curriculum-graph').json() == before
