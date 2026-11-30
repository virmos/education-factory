"""Explicit complete teacher decisions enter the existing authority ledger."""
from decimal import Decimal
from uuid import uuid4

from psycopg.types.json import Jsonb

from khtn.application.scoring_packets import _authorized_packet, _digest
from khtn.application.scoring_validation import VALIDATOR_VERSION
from khtn.domain.context_authority import authorize_context_scope
from khtn.domain.errors import require
from khtn.domain.scoring_contract import find_anchor
from khtn.domain import evidence_events
from khtn.domain.evaluation_review import mutation_fields


def decision_context(c, actor, run_id):
    job = c.execute('''SELECT j.*,i.packet_id FROM durable_jobs j JOIN ai_scoring_job_inputs i
        ON i.tenant_id=j.tenant_id AND i.job_id=j.id WHERE j.tenant_id=%s AND j.id=%s''',
        (actor.tenant_id, run_id)).fetchone()
    require(job is not None, 'NOT_FOUND', 'Không tìm thấy lượt đề xuất.', 404)
    packet = _authorized_packet(c, actor, job['packet_id'], 'instruct')
    # Serialize before taking shared source locks: two decisions must not each
    # hold a source lock while one waits for the other's publication lock.
    c.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,9013))',
              (str(actor.tenant_id) + ':' + packet['packet']['submission_id'],))
    authorize_context_scope(c, actor, packet['packet']['class_id'], 'mutate')
    source = c.execute('''SELECT q.status FROM student_submissions s JOIN questions q
        ON q.tenant_id=s.tenant_id AND q.id=s.question_id
        WHERE s.tenant_id=%s AND s.id=%s FOR SHARE OF s,q''',
        (actor.tenant_id, packet['packet']['submission_id'])).fetchone()
    require(source is not None and source['status'] == 'ACTIVE', 'SCORING_SOURCE_UNAVAILABLE',
            'Nguồn câu hỏi đã ngừng sử dụng; không thể công bố quyết định mới.', 409)
    packet = _authorized_packet(c, actor, job['packet_id'], 'instruct')
    return job, packet


def publish_decision(c, actor, run_id, body, request_id, idempotency_key):
    job, record = decision_context(c, actor, run_id)
    packet = record['packet']
    require(body['expected_packet_sha256'] == record['packet_sha256'], 'DECISION_REVISION_CONFLICT',
            'Gói đề xuất đã thay đổi; hãy tải lại.', 409)
    require(job['state'] == 'READY' and job['result_id'] is not None,
            'PROPOSAL_NOT_READY', 'Lượt đề xuất chưa sẵn sàng để xem xét.', 409)
    validation = c.execute('''SELECT * FROM ai_scoring_validations WHERE tenant_id=%s
        AND attempt_id=%s AND validator_version=%s''',
        (actor.tenant_id, job['result_id'], VALIDATOR_VERSION)).fetchone()
    require(validation is not None and validation['packet_sha256'] == record['packet_sha256']
            and validation['composition_sha256'] == _digest(validation['composition']),
            'SCORING_VALIDATION_CHANGED', 'Bản kiểm tra không còn khớp.', 409)
    existing = c.execute('SELECT * FROM student_evaluations WHERE tenant_id=%s AND submission_id=%s FOR UPDATE',
                         (actor.tenant_id, packet['submission_id'])).fetchone()
    head = evidence_events.head_for(c, actor.tenant_id, existing['id']) if existing else None
    require(body['expected_revision'] == (head['evidence_revision'] if head else 0),
            'DECISION_REVISION_CONFLICT', 'Quyết định đã thay đổi; hãy tải lại.', 409)
    definitions = {row['id']: row for row in packet['rubric']['criteria']}
    require(len(body['reason'].strip()) >= 5 and len(body['feedback'].strip()) >= 5,
            'REVIEW_REASON', 'Cần lý do và nhận xét rõ ràng.', 422)
    decisions = body['criteria']
    require(len(decisions) == len(definitions) and {row['criterion_id'] for row in decisions} == set(definitions),
            'DECISION_INCOMPLETE', 'Cần quyết định rõ điểm cho tất cả tiêu chí.', 422)
    scale = packet['rubric']['tick_scale']
    criteria = []
    for decision in decisions:
        require(len(decision['reasoning'].strip()) >= 5, 'REVIEW_EXPLANATION',
                'Cần giải thích cho từng tiêu chí.', 422)
        definition = definitions[decision['criterion_id']]
        ticks = decision['score_ticks']
        require(0 <= ticks <= definition['maximum_ticks']
                and (definition.get('allowed_tick_values') is None or ticks in definition['allowed_tick_values']),
                'REVIEW_TICKS', 'Điểm không thuộc thang điểm đã phát hành.', 422)
        quote = decision.get('evidence_quote') or ''
        if decision['evidence_action'] == 'UNAVAILABLE':
            require(not quote, 'FEEDBACK_BINDING', 'Không thể vừa thiếu minh chứng vừa có trích dẫn.', 422)
        else:
            require(bool(quote.strip()) and quote in packet['answer'], 'FEEDBACK_BINDING',
                    'Trích dẫn phải thuộc bài làm đã chốt.', 422)
        criteria.append({
            'criterion_id': definition['id'], 'awarded_points': float(Decimal(ticks) / scale),
            'max_points': float(Decimal(definition['maximum_ticks']) / scale),
            'proposed_ticks': ticks, 'tick_scale': scale, 'authoritative': True,
            'status': 'SUPPORTED' if ticks else 'INSUFFICIENT',
            'evidence_quote': quote, 'evidence_anchor': find_anchor(packet['answer'], quote),
            'evidence_availability': decision['evidence_action'], 'reasoning': decision['reasoning'],
            'explanation_source': 'TEACHER_REVIEW_REASON', 'error_kind': 'UNCLASSIFIED',
            'proposal_run_id': str(run_id), 'proposal_packet_sha256': record['packet_sha256'],
            'proposal_attempt_id': str(job['result_id']), 'validator_version': VALIDATOR_VERSION,
        })
    total = sum(Decimal(row['score_ticks']) for row in decisions) / scale
    maximum = sum(Decimal(row['maximum_ticks']) for row in definitions.values()) / scale
    evaluation_id = existing['id'] if existing else uuid4()
    if existing is None:
        c.execute('''INSERT INTO student_evaluations(tenant_id,id,submission_id,total_score,max_score,
            criteria_scores,feedback_text,confidence_score,scoring_source,state,semantic_state,human_regraded)
            VALUES(%s,%s,%s,%s,%s,%s,%s,0,'TEACHER_REVIEW','TEACHER_APPROVED','REVIEWABLE',true)''',
            (actor.tenant_id, evaluation_id, packet['submission_id'], total, maximum, Jsonb(criteria), body['feedback']))
    updated = c.execute('''UPDATE student_evaluations SET total_score=%s,max_score=%s,criteria_scores=%s,
        feedback_text=%s,state='TEACHER_APPROVED',semantic_state='REVIEWABLE',human_regraded=true,
        reviewed_by=%s,reviewed_at=now(),teacher_notes=%s WHERE tenant_id=%s AND id=%s RETURNING *''',
        (total, maximum, Jsonb(criteria), body['feedback'], actor.user_id, body['reason'], actor.tenant_id, evaluation_id)).fetchone()
    submission = c.execute('''UPDATE student_submissions SET status='SCORED'
        WHERE tenant_id=%s AND id=%s RETURNING *''', (actor.tenant_id, packet['submission_id'])).fetchone()
    receipt = evidence_events.append_authority(c, actor, updated, submission,
        expected_revision=body['expected_revision'], reason=body['reason'], payload=body, idempotency_key=idempotency_key)
    c.execute('''INSERT INTO audit_events(tenant_id,id,actor_id,action,target_id,request_id,outcome,detail)
        VALUES(%s,%s,%s,'PROPOSAL_DECISION',%s,%s,'SUCCESS',%s)''',
        (actor.tenant_id, uuid4(), actor.user_id, str(evaluation_id), request_id,
         Jsonb({'run_id': str(run_id), 'packet_sha256': record['packet_sha256'], 'evidence_revision': receipt['evidence_revision']})))
    return {'evaluation_id': str(evaluation_id), 'total_score': float(total),
            'state': 'TEACHER_APPROVED', **mutation_fields(receipt)}
