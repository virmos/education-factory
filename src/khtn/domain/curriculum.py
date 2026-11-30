"""Deterministic candidate reasoning over reviewed evidence.

Candidates are questions for a teacher, never learner diagnoses.  The module
stores graph/path identity and source revisions so a later correction creates a
new run rather than silently changing a prior decision.
"""
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4
from psycopg.types.json import Jsonb
from .errors import require
from .scope import authorize_student, Principal
from .content import snapshot
from khtn.governance.acceptance import digest


def _paths(content, target, maximum=3):
    """Shortest prerequisite paths, stable across edge order; target excluded.

    Breadth-first traversal expands each reached node once. Paths keep the
    existing target-outward representation consumed by candidate snapshots.
    """
    from collections import deque

    incoming = {}
    for edge in sorted(content['edges'], key=lambda e: (e['dependent'], e['prerequisite'], e['id'])):
        incoming.setdefault(edge['dependent'], []).append(edge)
    found, seen = {}, {target}
    queue = deque([(target, [])])
    while queue:
        node, path = queue.popleft()
        if len(path) >= maximum:
            continue
        for edge in incoming.get(node, []):
            candidate = edge['prerequisite']
            if candidate in seen:
                continue
            seen.add(candidate)
            next_path = path + [edge]
            found[candidate] = next_path
            queue.append((candidate, next_path))
    return found


def _observations(c, actor, class_id, student_id, cutoff):
    rows = c.execute('''SELECT e.id,e.source_event_id,r.id AS revision_id,r.observed_at,r.assertions,r.text,
        rr.payload AS result_payload
      FROM evidence_events e JOIN evidence_revisions r
        ON r.tenant_id=e.tenant_id AND r.id=e.current_revision_id
      LEFT JOIN result_revisions rr
        ON rr.tenant_id=e.tenant_id AND rr.evidence_id=e.id AND rr.evidence_revision_id=r.id
      WHERE e.tenant_id=%s AND e.class_id=%s AND e.student_id=%s
        AND r.status='APPROVED' AND r.observed_at >= %s
      ORDER BY r.observed_at,e.id''', (actor.tenant_id, class_id, student_id, cutoff)).fetchall()
    # New assessment evidence is stored as criterion-level observations.  Keep
    # the legacy teacher-observation stream above for compatibility, then add
    # the reviewed criterion stream in the same normalized shape so candidate
    # reasoning uses one source window and one freshness rule.
    mapped = c.execute('''SELECT o.event_id,o.submission_id,o.concept_id,o.mapping_version,
          o.comparison_key,o.authority_revision,o.earned,o.maximum,o.grounded,o.observed_at,
          e.rubric_revision,e.kind,s.question_id,s.answer_text
        FROM criterion_concept_observations o
        JOIN evaluation_evidence_events e
          ON e.tenant_id=o.tenant_id AND e.id=o.event_id
        JOIN evaluation_evidence_heads h
          ON h.tenant_id=e.tenant_id AND h.evaluation_id=e.evaluation_id
         AND h.head_event_id=e.id
        JOIN student_submissions s
          ON s.tenant_id=o.tenant_id AND s.id=o.submission_id
        WHERE o.tenant_id=%s AND o.class_id=%s AND o.student_id=%s
          AND o.observed_at >= %s AND e.kind IN ('CONFIRMED','CORRECTED')
        ORDER BY o.observed_at,o.event_id,o.concept_id''',
        (actor.tenant_id, class_id, student_id, cutoff)).fetchall()
    for row in mapped:
        direction = 'UNDERSTANDS' if row['earned'] == row['maximum'] else 'DIFFICULTY'
        rows.append({
            'id': row['event_id'],
            # Submission ids are UUIDs in the evidence tables.  Candidate
            # reasons are persisted as JSON, so normalize the source identity
            # at this boundary while retaining the event UUID as the evidence
            # id used for freshness checks.
            'source_event_id': str(row['submission_id']),
            'revision_id': row['event_id'],
            'authority_revision': row['authority_revision'],
            'source_kind': 'CRITERION_OBSERVATION',
            'observed_at': row['observed_at'],
            'text': row['answer_text'],
            'result_payload': {
                'question_id': str(row['question_id']),
                'recorded_answer': row['answer_text'],
                'outcome_code': direction,
            },
            'assertions': [{
                'concept_id': row['concept_id'],
                'direction': direction,
                'task_family': None,
                'rubric_version': str(row['rubric_revision']),
                'conditions': None,
                'comparison_key': row['comparison_key'],
                'grounded': row['grounded'],
            }],
        })
    return rows


def _candidate_stats(rows, concept_id):
    negatives, positives = [], []
    for row in rows:
        for assertion in row['assertions']:
            if assertion.get('concept_id') != concept_id:
                continue
            text = row.get('text', '') or ''
            result_payload = row.get('result_payload') or {}
            question_id = result_payload.get('question_id') or (text.split(' · ')[0] if ' · ' in text else '')
            recorded_answer = result_payload.get('recorded_answer') or (text.split(' · ')[2] if len(text.split(' · ')) >= 3 else '')
            recorded_unit = result_payload.get('recorded_unit', '') or ''
            outcome_code = result_payload.get('outcome_code') or (text.split(' · ')[1] if len(text.split(' · ')) >= 2 else '')
            item = {'source_event_id': row['source_event_id'], 'evidence_id': str(row['id']),
                    'revision_id': str(row['revision_id']), 'observed_at': row['observed_at'].isoformat(),
                    'task_family': assertion.get('task_family'), 'rubric_version': assertion.get('rubric_version'),
                    'conditions': assertion.get('conditions'),
                    'comparison_key': assertion.get('comparison_key'),
                    'source_kind': row.get('source_kind', 'LEGACY_EVIDENCE'),
                    'authority_revision': row.get('authority_revision'),
                    'concept_id': assertion.get('concept_id'),
                    'grounded': assertion.get('grounded', True),
                    'text': text,
                    'question_id': question_id,
                    'recorded_answer': recorded_answer,
                    'recorded_unit': recorded_unit,
                    'outcome_code': outcome_code}
            if assertion.get('direction') == 'DIFFICULTY':
                negatives.append(item)
            elif assertion.get('direction') == 'UNDERSTANDS':
                positives.append(item)
    # An event can carry several copied revisions; source_event_id is the unit of
    # independence. Keep the first deterministic occurrence for each source.
    def distinct(items):
        return list({item['source_event_id']: item for item in items}.values())
    negatives, positives = distinct(negatives), distinct(positives)
    from .recent_evidence import summarize
    observations = []
    for successful, items in ((False, negatives), (True, positives)):
        for item in items:
            comparison = (item['task_family'],item['rubric_version'],item['conditions'])
            observations.append({'source_id':item['source_event_id'],'event_id':item['evidence_id'],
                'observed_at':item['observed_at'],'revision':item['revision_id'],'earned':int(successful),
                'maximum':1,'grounded':item['grounded'],'reviewed':True,
                'comparison_key':item['comparison_key'] or (comparison if all(v is not None for v in comparison) else None)})
    summary = summarize(observations)
    window_ids = set(summary.get('source_ids', []))
    recent_negatives = [n for n in negatives if str(n['source_event_id']) in window_ids]
    recent_positives = [n for n in positives if str(n['source_event_id']) in window_ids]
    latest_negative = max((x['observed_at'] for x in negatives), default=None)
    latest_positive = max((x['observed_at'] for x in positives), default=None)
    conflict = summary['state'] in {'CONFLICTED','REVIEW_NEEDED'}
    band = {'CORROBORATED_CANDIDATE':'CORROBORATED', 'OBSERVED_DIFFICULTY':'PRELIMINARY',
            'CONFLICTED':'CONFLICTED', 'REVIEW_NEEDED':'CONFLICTED'}.get(summary['state'],'INSUFFICIENT')
    return {'negatives': negatives, 'positives': positives, 'latest_negative': latest_negative,
            'latest_positive': latest_positive, 'band': band, 'conflict': conflict,
            'policy_state': summary['state'], 'recent_negatives': recent_negatives, 'recent_positives': recent_positives}


def _content_version(row, graph_revision):
    """Return the immutable source identity bound to a candidate run.

    ``content_snapshots.id`` alone is insufficient: a corrected payload may
    keep the same logical ID.  The checksum and publication state therefore
    travel with the run and are compared again before every action.
    """
    return f"{row['id']}:{row['status']}:{row['checksum']}:graph-{graph_revision}"


def create_run(c, actor: Principal, payload, synthetic):
    class_id, student_id, attempt_id = UUID(payload['class_id']), UUID(payload['student_id']), UUID(payload['attempt_id'])
    authorize_student(c, actor, student_id, class_id, 'instruct')
    assessment = c.execute('SELECT * FROM assessment_attempts WHERE tenant_id=%s AND id=%s AND class_id=%s',
                            (actor.tenant_id, attempt_id, class_id)).fetchone()
    require(bool(assessment), 'NOT_FOUND', 'Không tìm thấy lần đánh giá trong lớp này.', 404)
    content = snapshot(c, assessment['content_id'], synthetic)
    content_meta = c.execute('SELECT id,status,checksum FROM content_snapshots WHERE id=%s',
                             (assessment['content_id'],)).fetchone()
    require(content_meta is not None, 'CONTENT_UNAVAILABLE', 'Nội dung không còn khả dụng.', 409)
    graph_guard = c.execute('SELECT revision,state FROM curriculum_graph_guards WHERE tenant_id=%s',
                            (actor.tenant_id,)).fetchone()
    require(graph_guard is not None and graph_guard['state'] == 'VALID', 'GRAPH_UNAVAILABLE',
            'Đồ thị chương trình chưa sẵn sàng cho đối chiếu.', 409)
    concepts = {node['id']: node for node in content['concepts']}
    target = payload['target_concept']
    require(target in concepts, 'CONCEPT', 'Khái niệm không thuộc bản nội dung đã chọn.')
    days = int(payload.get('lookback_days', 60))
    require(1 <= days <= 365, 'LOOKBACK', 'Khoảng thời gian đối chiếu cần từ 1 đến 365 ngày.')
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    rows = _observations(c, actor, class_id, student_id, cutoff)
    paths = _paths(content, target)
    run_id = uuid4()
    graph_version = _content_version(content_meta, graph_guard['revision'])
    policy_version = 'recent-comparable-v1'
    fingerprint = digest({'class_id': str(class_id), 'student_id': str(student_id), 'attempt_id': str(attempt_id),
                          'target_concept': target, 'lookback_days': days,
                          'evidence': sorted((str(row['id']), str(row['revision_id'])) for row in rows),
                          'graph_version': graph_version, 'policy_version': policy_version})
    c.execute('''INSERT INTO candidate_runs(tenant_id,id,class_id,student_id,attempt_id,target_concept,lookback_days,
      evidence_cutoff,graph_version,policy_version,fingerprint,created_by)
      VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)''',
      (actor.tenant_id, run_id, class_id, student_id, attempt_id, target, days, cutoff, graph_version,
       policy_version, fingerprint, actor.user_id))
    result = []
    for candidate, path in sorted(paths.items()):
        stats = _candidate_stats(rows, candidate)
        reasons = {'candidate_title': concepts[candidate]['title'], 'target_title': concepts[target]['title'],
                   'lookback_days': days, 'policy_state': stats['policy_state'], 'direct_evidence': stats['negatives'],
                   'positive_evidence': stats['positives'],
                   'explanation': ('Không có nhận định khó khăn trực tiếp trong khoảng đối chiếu.' if stats['band']=='INSUFFICIENT'
                     else f"{len(stats['negatives'])} sự kiện khó khăn độc lập; {len(stats['positives'])} sự kiện tích cực; trạng thái {stats['band']}.")}
        item_id = uuid4()
        c.execute('''INSERT INTO candidate_items(tenant_id,id,run_id,concept_id,path,evidence_band,direct_count,
          corroboration_count,conflict_count,latest_observed_at,reasons)
          VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)''',
          (actor.tenant_id, item_id, run_id, candidate,
           Jsonb([{'id': edge['id'], 'prerequisite': edge['prerequisite'], 'dependent': edge['dependent']}
                  for edge in path]), stats['band'], len(stats['negatives']),
           max(0, len(stats['negatives']) - 1), int(stats['conflict']),
           stats['latest_negative'] or stats['latest_positive'], Jsonb(reasons)))
        result.append({'id': str(item_id), 'concept_id': candidate, 'title': concepts[candidate]['title'],
                       'evidence_band': stats['band'], 'direct_count': len(stats['negatives']),
                       'corroboration_count': max(0, len(stats['negatives']) - 1), 'conflict_count': int(stats['conflict']),
                       'path': [{'id': edge['id'], 'prerequisite': edge['prerequisite'], 'dependent': edge['dependent']}
                                for edge in path], 'reasons': reasons, 'state': 'ELIGIBLE', 'version': 1})
    return {'id': str(run_id), 'student_id': str(student_id), 'class_id': str(class_id), 'target_concept': target,
            'lookback_days': days, 'graph_version': graph_version, 'policy_version': policy_version,
            'evidence_cutoff': cutoff.isoformat(), 'fingerprint': fingerprint, 'items': result}


def get_run(c, actor, run_id, action='instruct'):
    row = c.execute('SELECT * FROM candidate_runs WHERE tenant_id=%s AND id=%s', (actor.tenant_id, run_id)).fetchone()
    require(bool(row), 'NOT_FOUND', 'Không tìm thấy lượt đối chiếu.', 404)
    authorize_student(c, actor, row['student_id'], row['class_id'], action)
    items = c.execute('SELECT * FROM candidate_items WHERE tenant_id=%s AND run_id=%s ORDER BY concept_id,id',
                      (actor.tenant_id, run_id)).fetchall()
    for item in items:
        if not candidate_current(c, actor, row, item):
            item['state'] = 'STALE'
    return {'id': str(row['id']), 'student_id': str(row['student_id']), 'class_id': str(row['class_id']),
            'target_concept': row['target_concept'], 'lookback_days': row['lookback_days'],
            'graph_version': row['graph_version'], 'policy_version': row['policy_version'],
            'evidence_cutoff': row['evidence_cutoff'].isoformat(), 'fingerprint': row['fingerprint'],
            'items': [dict(item, id=str(item['id']), run_id=str(item['run_id']), decision_by=str(item['decision_by']) if item['decision_by'] else None)
                      for item in items]}


def decide(c, actor, run_id, item_id, expected_version, decision, reason):
    run = c.execute('SELECT * FROM candidate_runs WHERE tenant_id=%s AND id=%s', (actor.tenant_id, run_id)).fetchone()
    require(bool(run), 'NOT_FOUND', 'Không tìm thấy lượt đối chiếu.', 404)
    authorize_student(c, actor, run['student_id'], run['class_id'], 'instruct')
    item = c.execute('SELECT * FROM candidate_items WHERE tenant_id=%s AND id=%s AND run_id=%s FOR UPDATE',
                     (actor.tenant_id, item_id, run_id)).fetchone()
    require(bool(item), 'NOT_FOUND', 'Không tìm thấy ứng viên trong lượt đối chiếu.', 404)
    require_current_candidate(c, actor, run, item)
    require(item['version'] == expected_version, 'VERSION_CONFLICT', 'Ứng viên đã thay đổi. Hãy tải lại.', 409)
    require(decision in {'SELECT', 'DISMISS', 'ABSTAIN'}, 'DECISION', 'Quyết định ứng viên không hợp lệ.')
    require(not (decision == 'SELECT' and item['evidence_band'] == 'INSUFFICIENT'),
            'INSUFFICIENT_EVIDENCE', 'Không thể chọn ứng viên không có nhận định khó khăn trực tiếp.', 409)
    state = {'SELECT': 'SELECTED', 'DISMISS': 'DISMISSED', 'ABSTAIN': 'UNRESOLVED'}[decision]
    require(not reason or len(reason.strip()) <= 300, 'REASON', 'Lý do tối đa 300 ký tự.')
    c.execute('''UPDATE candidate_items SET state=%s,decision_reason=%s,decision_by=%s,decision_at=now(),version=version+1
      WHERE tenant_id=%s AND id=%s''', (state, reason.strip(), actor.user_id, actor.tenant_id, item_id))
    return {'id': str(item_id), 'run_id': str(run_id), 'state': state, 'version': expected_version + 1}


def candidate_current(c, actor, run, item, lock=False):
    """Lock source heads before action so a concurrent revoke cannot slip through."""
    reasons = item['reasons'] or {}
    references = reasons.get('direct_evidence', []) + reasons.get('positive_evidence', [])
    for ref in sorted(references, key=lambda r: r['evidence_id']):
        if ref.get('source_kind') == 'CRITERION_OBSERVATION':
            current = c.execute('''SELECT o.event_id,o.authority_revision,h.head_event_id,e.kind
              FROM criterion_concept_observations o
              JOIN evaluation_evidence_events e
                ON e.tenant_id=o.tenant_id AND e.id=o.event_id
              JOIN evaluation_evidence_heads h
                ON h.tenant_id=e.tenant_id AND h.evaluation_id=e.evaluation_id
              WHERE o.tenant_id=%s AND o.event_id=%s AND o.concept_id=%s'''
              + (' FOR SHARE OF h' if lock else ''),
              (actor.tenant_id, UUID(ref['evidence_id']), ref.get('concept_id'))).fetchone()
            if (current is None or str(current['head_event_id']) != ref['evidence_id']
                    or current['kind'] not in {'CONFIRMED', 'CORRECTED'}
                    or (ref.get('authority_revision') is not None
                        and int(current['authority_revision']) != int(ref['authority_revision']))):
                return False
            continue
        current = c.execute('''SELECT e.current_revision_id,r.status FROM evidence_events e
          JOIN evidence_revisions r ON r.tenant_id=e.tenant_id AND r.id=e.current_revision_id
          WHERE e.tenant_id=%s AND e.id=%s''' + (' FOR SHARE OF e' if lock else ''),
          (actor.tenant_id,UUID(ref['evidence_id']))).fetchone()
        if current is None or str(current['current_revision_id']) != ref['revision_id'] or current['status'] != 'APPROVED':
            return False
    attempt = c.execute('SELECT content_id FROM assessment_attempts WHERE tenant_id=%s AND id=%s',
                         (actor.tenant_id,run['attempt_id'])).fetchone()
    if attempt is None:
        return False
    if lock:
        locked = c.execute('SELECT lock_attempt_content(%s) AS status', (run['attempt_id'],)).fetchone()
        if locked is None or locked['status'] is None:
            return False
    content = c.execute('SELECT id,status,checksum FROM content_snapshots WHERE id=%s',
                        (attempt['content_id'],)).fetchone()
    graph_guard = c.execute('SELECT revision,state FROM curriculum_graph_guards WHERE tenant_id=%s',
                            (actor.tenant_id,)).fetchone()
    return (content is not None and content['status'] != 'REVOKED' and graph_guard is not None
            and graph_guard['state'] == 'VALID'
            and _content_version(content, graph_guard['revision']) == run['graph_version'])


def require_current_candidate(c, actor, run, item):
    require(candidate_current(c, actor, run, item, lock=True), 'CANDIDATE_STALE',
            'Bằng chứng đã thay đổi. Hãy tạo lại đối chiếu.', 409)
