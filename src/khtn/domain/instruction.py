"""Durable teacher-controlled checks, administration and follow-up.

The server never infers a learner result from an answer.  A teacher records an
item outcome explicitly, and attendance/missing states remain first-class.
"""
from datetime import datetime, timezone
from uuid import UUID, uuid4
from psycopg.types.json import Jsonb
from .errors import require
from .scope import authorize_class, authorize_student, Principal
from .content import snapshot
from .curriculum import get_run


def _check_row(c, actor, check_id, lock=False):
    row = c.execute('SELECT * FROM instructional_checks WHERE tenant_id=%s AND id=%s'+(' FOR UPDATE' if lock else ''),
                    (actor.tenant_id, check_id)).fetchone()
    require(bool(row), 'NOT_FOUND', 'Không tìm thấy hoạt động học tập.', 404)
    authorize_student(c, actor, row['student_id'], row['class_id'], 'instruct')
    return row


def _template(content, template_id, concept_id):
    found = next((t for t in content['templates'] if t['id'] == template_id), None)
    require(found is not None and found['concept_id'] == concept_id, 'TEMPLATE',
            'Mẫu hoạt động không khớp ứng viên đã chọn.', 409)
    return found


def create_check(c, actor: Principal, payload, synthetic):
    run = c.execute('SELECT * FROM candidate_runs WHERE tenant_id=%s AND id=%s',
                    (actor.tenant_id, UUID(payload['run_id']))).fetchone()
    require(bool(run), 'NOT_FOUND', 'Không tìm thấy lượt đối chiếu.', 404)
    authorize_student(c, actor, run['student_id'], run['class_id'], 'instruct')
    candidate = c.execute('SELECT * FROM candidate_items WHERE tenant_id=%s AND id=%s AND run_id=%s',
                          (actor.tenant_id, UUID(payload['candidate_id']), run['id'])).fetchone()
    require(bool(candidate), 'NOT_FOUND', 'Không tìm thấy ứng viên.', 404)
    from .curriculum import require_current_candidate
    require_current_candidate(c, actor, run, candidate)
    purpose = payload['purpose']
    require(purpose in {'EXPLORATORY_GROUP','EXPLORATORY_PRACTICE','TARGETED_PRACTICE'}, 'PURPOSE',
            'Mục đích hoạt động không hợp lệ.')
    require(candidate['state'] == ('SUPPORTED' if purpose == 'TARGETED_PRACTICE' else 'SELECTED'), 'CANDIDATE_STATE',
            'Cần chọn rõ ứng viên trước khi tạo hoạt động.', 409)
    require(not (purpose == 'TARGETED_PRACTICE' and candidate['state'] != 'SUPPORTED'),
            'CANDIDATE_STATE', 'Luyện tập mục tiêu chỉ dùng sau khi giáo viên xác nhận ứng viên được hỗ trợ.', 409)
    attempt = c.execute('SELECT content_id FROM assessment_attempts WHERE tenant_id=%s AND id=%s',
                        (actor.tenant_id, run['attempt_id'])).fetchone()
    content = snapshot(c, attempt['content_id'], synthetic)
    template_id = payload.get('template_id') or next(t['id'] for t in content['templates']
                                                     if t['concept_id'] == candidate['concept_id'] and
                                                     t['kind'] == ('practice' if purpose == 'TARGETED_PRACTICE' else 'check'))
    template = _template(content, template_id, candidate['concept_id'])
    check_id = uuid4()
    c.execute('''INSERT INTO instructional_checks(tenant_id,id,run_id,candidate_id,class_id,student_id,concept_id,
      template_id,content_id,purpose,state,created_by) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'DRAFT',%s)''',
      (actor.tenant_id, check_id, run['id'], candidate['id'], run['class_id'], run['student_id'], candidate['concept_id'],
       template['id'], attempt['content_id'], purpose, actor.user_id))
    return {'id': str(check_id), 'state': 'DRAFT', 'version': 1, 'run_id': str(run['id']),
            'candidate_id': str(candidate['id']), 'student_id': str(run['student_id']), 'concept_id': candidate['concept_id'],
            'template_id': template['id'], 'purpose': purpose, 'items': template['items'], 'follow_up': template['follow_up']}


def get_check(c, actor, check_id, synthetic):
    row = _check_row(c, actor, check_id)
    run = c.execute('SELECT * FROM candidate_runs WHERE tenant_id=%s AND id=%s', (actor.tenant_id, row['run_id'])).fetchone()
    attempt = c.execute('SELECT * FROM assessment_attempts WHERE tenant_id=%s AND id=%s',
                        (actor.tenant_id, run['attempt_id'])).fetchone()
    content = snapshot(c, attempt['content_id'], synthetic)
    template = _template(content, row['template_id'], row['concept_id'])
    attendance = c.execute('SELECT * FROM instructional_check_attendance WHERE tenant_id=%s AND check_id=%s',
                           (actor.tenant_id, check_id)).fetchall()
    reviews = c.execute('SELECT * FROM instructional_item_reviews WHERE tenant_id=%s AND check_id=%s ORDER BY item_id',
                       (actor.tenant_id, check_id)).fetchall()
    exits = c.execute('SELECT * FROM instructional_exit_tickets WHERE tenant_id=%s AND check_id=%s ORDER BY student_id',
                      (actor.tenant_id, check_id)).fetchall()
    candidate = c.execute('SELECT id,state,evidence_band,reasons,version FROM candidate_items WHERE tenant_id=%s AND id=%s',
                          (actor.tenant_id, row['candidate_id'])).fetchone()
    return {'id': str(row['id']), 'state': row['state'], 'version': row['version'], 'run_id': str(row['run_id']),
            'candidate_id': str(row['candidate_id']), 'class_id': str(row['class_id']), 'student_id': str(row['student_id']),
            'concept_id': row['concept_id'], 'template_id': row['template_id'], 'content_id': row['content_id'],
            'purpose': row['purpose'], 'administered_at': row['administered_at'].isoformat() if row['administered_at'] else None,
            'reviewed_at': row['reviewed_at'].isoformat() if row['reviewed_at'] else None, 'candidate': candidate,
            'template': template, 'attendance': attendance, 'item_reviews': reviews, 'exit_tickets': exits}


def approve(c, actor, check_id, expected_version):
    row = _check_row(c, actor, check_id, True)
    require(row['version'] == expected_version and row['state'] == 'DRAFT', 'STATE_CONFLICT',
            'Bản hoạt động không còn ở trạng thái chờ duyệt.', 409)
    candidate = c.execute('SELECT * FROM candidate_items WHERE tenant_id=%s AND id=%s FOR SHARE',
                          (actor.tenant_id, row['candidate_id'])).fetchone()
    _check_candidate_freshness(c, actor, row, candidate)
    required = 'SUPPORTED' if row['purpose'] == 'TARGETED_PRACTICE' else 'SELECTED'
    require(candidate['state'] == required, 'CANDIDATE_STATE', 'Ứng viên đã thay đổi; tải lại trước khi duyệt.', 409)
    c.execute('UPDATE instructional_checks SET state=\'APPROVED\',approved_by=%s,version=version+1 WHERE tenant_id=%s AND id=%s',
              (actor.user_id, actor.tenant_id, check_id))
    return {'id': str(check_id), 'state': 'APPROVED', 'version': expected_version + 1}


def administer(c, actor, check_id, expected_version, attendance):
    row = _check_row(c, actor, check_id, True)
    candidate = c.execute('SELECT * FROM candidate_items WHERE tenant_id=%s AND id=%s FOR SHARE',
                          (actor.tenant_id, row['candidate_id'])).fetchone()
    _check_candidate_freshness(c, actor, row, candidate)
    require(row['version'] == expected_version and row['state'] == 'APPROVED', 'STATE_CONFLICT',
            'Chỉ hoạt động đã duyệt mới được ghi nhận đã tổ chức.', 409)
    require(len(attendance) == 1 and UUID(attendance[0]['student_id']) == row['student_id'], 'ATTENDANCE',
            'Cần ghi đúng một trạng thái tham dự cho học sinh đã chọn.')
    status = attendance[0]['status']; require(status in {'PRESENT','ABSENT','NOT_ADMINISTERED'}, 'ATTENDANCE',
                                               'Trạng thái tham dự không hợp lệ.')
    c.execute('''INSERT INTO instructional_check_attendance(tenant_id,check_id,student_id,status)
      VALUES(%s,%s,%s,%s) ON CONFLICT(tenant_id,check_id,student_id) DO UPDATE SET status=EXCLUDED.status,recorded_at=now()''',
      (actor.tenant_id, check_id, row['student_id'], status))
    when = datetime.now(timezone.utc)
    c.execute('UPDATE instructional_checks SET state=\'ADMINISTERED\',administered_at=%s,version=version+1 WHERE tenant_id=%s AND id=%s',
              (when, actor.tenant_id, check_id))
    return {'id': str(check_id), 'state': 'ADMINISTERED', 'version': expected_version + 1, 'administered_at': when.isoformat()}


def review(c, actor, check_id, expected_version, item_reviews):
    row = _check_row(c, actor, check_id, True)
    require(row['version'] == expected_version and row['state'] == 'ADMINISTERED', 'STATE_CONFLICT',
            'Hoạt động chưa sẵn sàng ghi kết quả.', 409)
    attendance = c.execute('SELECT status FROM instructional_check_attendance WHERE tenant_id=%s AND check_id=%s AND student_id=%s',
                           (actor.tenant_id, check_id, row['student_id'])).fetchone()
    require(bool(attendance), 'ATTENDANCE', 'Cần ghi tham dự trước khi chấm.')
    attempt = c.execute('SELECT * FROM assessment_attempts WHERE tenant_id=%s AND id=(SELECT attempt_id FROM candidate_runs WHERE tenant_id=%s AND id=%s)',
                        (actor.tenant_id, actor.tenant_id, row['run_id'])).fetchone()
    content = snapshot(c, attempt['content_id'], True)
    template = _template(content, row['template_id'], row['concept_id'])
    item_ids = {i['id'] for i in template['items']}
    if attendance['status'] == 'ABSENT' or attendance['status'] == 'NOT_ADMINISTERED':
        require(not item_reviews, 'ATTENDANCE', 'Học sinh vắng hoặc chưa tổ chức không có kết quả câu hỏi.', 409)
    else:
        require(len(item_reviews) == len(item_ids) and {x['item_id'] for x in item_reviews} == item_ids,
                'ITEM_RESULTS', 'Cần ghi kết quả từng câu hỏi, không thêm hoặc bỏ câu.')
        require(all(x['outcome'] in {'UNDERSTANDS','DIFFICULTY','NEUTRAL'} for x in item_reviews), 'ITEM_RESULTS',
                'Kết quả câu hỏi không hợp lệ.')
    for item in item_reviews:
        require(not any(ch in item.get('note','') for ch in ['email','phone','address']), 'SENSITIVE_NOTE',
                'Ghi chú cần biên tập.')
        evidence_id = item.get('evidence_id')
        if evidence_id:
            event = c.execute('''SELECT e.id,r.status,r.assertions FROM evidence_events e JOIN evidence_revisions r
              ON r.tenant_id=e.tenant_id AND r.id=e.current_revision_id WHERE e.tenant_id=%s AND e.id=%s''',
              (actor.tenant_id, UUID(evidence_id))).fetchone()
            require(bool(event) and event['status'] == 'APPROVED' and any(a['concept_id'] == row['concept_id'] for a in event['assertions']),
                    'EVIDENCE', 'Minh chứng gắn với kết quả chưa được xác nhận hoặc sai khái niệm.', 409)
        c.execute('''INSERT INTO instructional_item_reviews(tenant_id,id,check_id,student_id,item_id,outcome,recorded_answer,note,evidence_id,reviewer_id)
          VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT(tenant_id,check_id,student_id,item_id) DO UPDATE SET outcome=EXCLUDED.outcome,recorded_answer=EXCLUDED.recorded_answer,note=EXCLUDED.note,evidence_id=EXCLUDED.evidence_id,reviewer_id=EXCLUDED.reviewer_id''',
          (actor.tenant_id, uuid4(), check_id, row['student_id'], item['item_id'], item['outcome'], item.get('recorded_answer',''), item.get('note',''),
           UUID(evidence_id) if evidence_id else None, actor.user_id))
    when = datetime.now(timezone.utc)
    c.execute('UPDATE instructional_checks SET state=\'REVIEWED\',reviewed_at=%s,version=version+1 WHERE tenant_id=%s AND id=%s',
              (when, actor.tenant_id, check_id))
    return {'id': str(check_id), 'state': 'REVIEWED', 'version': expected_version + 1}


def support_candidate(c, actor, check_id, expected_version, reason):
    row = _check_row(c, actor, check_id, True)
    require(row['state'] == 'REVIEWED' and row['version'] == expected_version, 'STATE_CONFLICT',
            'Cần hoạt động đã được xem xét đầy đủ trước khi xác nhận hỗ trợ.', 409)
    reviews = c.execute('SELECT count(*) AS n FROM instructional_item_reviews WHERE tenant_id=%s AND check_id=%s',
                        (actor.tenant_id, check_id)).fetchone()
    attendance = c.execute('SELECT status FROM instructional_check_attendance WHERE tenant_id=%s AND check_id=%s',
                           (actor.tenant_id, check_id)).fetchone()
    require(bool(attendance) and attendance['status'] == 'PRESENT' and reviews['n'] > 0,
            'SUPPORT_EVIDENCE', 'Hoạt động vắng hoặc chưa có chấm từng câu không thể hỗ trợ ứng viên.', 409)
    candidate = c.execute('SELECT * FROM candidate_items WHERE tenant_id=%s AND id=%s FOR UPDATE',
                          (actor.tenant_id, row['candidate_id'])).fetchone()
    _check_candidate_freshness(c, actor, row, candidate)
    require(candidate['state'] == 'SELECTED', 'CANDIDATE_STATE', 'Ứng viên đã có quyết định khác.', 409)
    c.execute('UPDATE candidate_items SET state=\'SUPPORTED\',decision_reason=%s,decision_by=%s,decision_at=now(),version=version+1 WHERE tenant_id=%s AND id=%s',
              (reason.strip(), actor.user_id, actor.tenant_id, row['candidate_id']))
    return {'id': str(row['candidate_id']), 'state': 'SUPPORTED', 'check_id': str(check_id)}


def exit_ticket(c, actor, check_id, expected_version, payload):
    row = _check_row(c, actor, check_id, True)
    require(row['state'] in {'ADMINISTERED','REVIEWED'}, 'STATE_CONFLICT',
            'Phiếu thoát chỉ ghi sau khi đã tổ chức hoạt động.', 409)
    outcome = payload['outcome']; require(outcome in {'UNDERSTANDS','DIFFICULTY','NEUTRAL'}, 'EXIT_RESULT',
                                          'Kết quả phiếu thoát không hợp lệ.')
    attendance = c.execute('SELECT status FROM instructional_check_attendance WHERE tenant_id=%s AND check_id=%s',
                           (actor.tenant_id, check_id)).fetchone()
    if attendance and attendance['status'] != 'PRESENT':
        outcome = 'NEUTRAL'
    ticket_id = uuid4()
    c.execute('''INSERT INTO instructional_exit_tickets(tenant_id,id,check_id,student_id,outcome,recorded_answer,reviewer_id)
      VALUES(%s,%s,%s,%s,%s,%s,%s) ON CONFLICT(tenant_id,check_id,student_id) DO NOTHING''',
      (actor.tenant_id, ticket_id, check_id, row['student_id'], outcome, payload.get('recorded_answer',''), actor.user_id))
    existing = c.execute('SELECT id,outcome FROM instructional_exit_tickets WHERE tenant_id=%s AND check_id=%s AND student_id=%s',
                         (actor.tenant_id, check_id, row['student_id'])).fetchone()
    return {'id': str(existing['id']), 'check_id': str(check_id), 'student_id': str(row['student_id']), 'outcome': existing['outcome']}


def _check_candidate_freshness(c, actor, row, candidate):
    from .curriculum import require_current_candidate
    run = c.execute('SELECT * FROM candidate_runs WHERE tenant_id=%s AND id=%s',
                    (actor.tenant_id,row['run_id'])).fetchone()
    require_current_candidate(c, actor, run, candidate)
