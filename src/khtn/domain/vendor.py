"""Vendor delivery boundary with durable outbox and explicit readback.

The only adapter included here is a loopback synthetic receiver for development.
It is intentionally incapable of closing A3; a named school vendor adapter must
implement the same contract after authorization and supported-interface review.
"""
from datetime import datetime, timezone
import json, logging, os
from uuid import UUID, uuid4
from psycopg.types.json import Jsonb
from .errors import require, DomainError
from .scope import authorize_class
from khtn.governance.acceptance import digest
from khtn.governance.authorization import authorize_processing

log = logging.getLogger("khtn.vendor")


def register_synthetic_connection(c, actor, payload):
    require(payload['vendor_name'] == 'local-synthetic-receiver' and payload['environment'] == 'SYNTHETIC',
            'VENDOR_SCOPE', 'Chỉ bộ thu loopback hư cấu được đăng ký trong môi trường phát triển.', 403)
    connection_id = uuid4()
    config_hash = digest({'vendor_name': payload['vendor_name'], 'interface_version': payload['interface_version'],
                          'environment': payload['environment'], 'capabilities': payload.get('capabilities', {})})
    c.execute('''INSERT INTO vendor_connections(tenant_id,id,vendor_name,interface_version,environment,status,capabilities,config_hash,created_by)
      VALUES(%s,%s,%s,%s,%s,'ACTIVE',%s,%s,%s)''',
      (actor.tenant_id, connection_id, payload['vendor_name'], payload['interface_version'], payload['environment'],
       Jsonb(payload.get('capabilities', {})), config_hash, actor.user_id))
    return {'id': str(connection_id), 'vendor_name': payload['vendor_name'], 'interface_version': payload['interface_version'],
            'environment': payload['environment'], 'status': 'ACTIVE', 'config_hash': config_hash}


def connections(c, actor):
    return {'items': c.execute('''SELECT id,vendor_name,interface_version,environment,status,capabilities,config_hash,created_at
      FROM vendor_connections WHERE tenant_id=%s AND status='ACTIVE' ORDER BY created_at,id''', (actor.tenant_id,)).fetchall()}


def _connection(c, actor, connection_id):
    row = c.execute('SELECT * FROM vendor_connections WHERE tenant_id=%s AND id=%s',
                    (actor.tenant_id, connection_id)).fetchone()
    require(bool(row) and row['status'] == 'ACTIVE', 'VENDOR_CONNECTION', 'Kết nối đích không còn hoạt động.', 409)
    require(row['environment'] == 'SYNTHETIC', 'VENDOR_AUTHORIZATION',
            'Kết nối vendor thật cần hồ sơ ủy quyền và giao diện được hỗ trợ.', 403)
    return row


def add_mapping(c, actor, payload):
    _connection(c, actor, payload['connection_id'])
    internal_id = payload['internal_id']
    if payload['entity_type'] == 'CLASS':
        row = c.execute('SELECT id FROM classes WHERE tenant_id=%s AND id=%s', (actor.tenant_id, internal_id)).fetchone()
        require(bool(row), 'VENDOR_MAPPING', 'Lớp nội bộ không thuộc phạm vi.', 404)
        authorize_class(c, actor, internal_id, 'read')
    elif payload['entity_type'] == 'STUDENT':
        row = c.execute('SELECT id FROM students WHERE tenant_id=%s AND id=%s', (actor.tenant_id, internal_id)).fetchone()
        require(bool(row), 'VENDOR_MAPPING', 'Học sinh nội bộ không thuộc phạm vi.', 404)
        # A mapping must be created by a teacher who can read at least one
        # current enrollment for that learner; no name-based matching occurs.
        classes = c.execute('''SELECT class_id FROM enrollments WHERE tenant_id=%s AND student_id=%s
          AND starts_at<=now() AND now()<ends_at''', (actor.tenant_id, internal_id)).fetchall()
        can_read = False
        for enrollment in classes:
            try:
                authorize_class(c, actor, enrollment['class_id'], 'read')
                can_read = True
                break
            except DomainError:
                continue
        require(can_read, 'VENDOR_MAPPING', 'Học sinh không thuộc lớp được phép.', 404)
    else:
        row = c.execute('''SELECT a.class_id FROM assessment_attempts a WHERE a.tenant_id=%s AND a.id=%s''',
                        (actor.tenant_id, internal_id)).fetchone()
        require(bool(row), 'VENDOR_MAPPING', 'Lần đánh giá nội bộ không thuộc phạm vi.', 404)
        authorize_class(c, actor, row['class_id'], 'read')
    mapping_id = uuid4()
    c.execute('''INSERT INTO vendor_id_mappings(tenant_id,id,connection_id,entity_type,internal_id,external_id,
      valid_from,valid_to,metadata,created_by) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)''',
      (actor.tenant_id, mapping_id, payload['connection_id'], payload['entity_type'], internal_id,
       payload['external_id'], payload['valid_from'], payload.get('valid_to'), Jsonb(payload.get('metadata', {})), actor.user_id))
    return {'id': str(mapping_id), 'connection_id': str(payload['connection_id']),
            'entity_type': payload['entity_type'], 'internal_id': str(internal_id),
            'external_id': payload['external_id'], 'valid_from': payload['valid_from'].isoformat(),
            'valid_to': payload.get('valid_to').isoformat() if payload.get('valid_to') else None}


def mappings(c, actor, connection_id):
    _connection(c, actor, connection_id)
    rows = c.execute('''SELECT id,connection_id,entity_type,internal_id,external_id,valid_from,valid_to,metadata,created_at
      FROM vendor_id_mappings WHERE tenant_id=%s AND connection_id=%s ORDER BY entity_type,external_id,id''',
                     (actor.tenant_id, connection_id)).fetchall()
    return {'items': rows}


def enqueue(c, actor, export_id, connection_id, settings):
    _connection(c, actor, connection_id)
    authorize_processing(c, actor, settings, 'vendor-test', None, 'internal-school')
    manifest = c.execute('SELECT * FROM export_manifests WHERE tenant_id=%s AND id=%s',
                         (actor.tenant_id, export_id)).fetchone()
    require(bool(manifest), 'EXPORT_NOT_READY', 'Cần bản xuất đã sẵn sàng trước khi gửi.', 409)
    authorize_class(c, actor, manifest['class_id'], 'export')
    rows = []
    for row in manifest['rows']:
        # Prefer a time-valid, explicitly reviewed external mapping. The
        # internal export ID is retained for audit and is only a synthetic
        # fallback while no school vendor has supplied its mapping.
        mapping = c.execute('''SELECT id,external_id FROM vendor_id_mappings
          WHERE tenant_id=%s AND connection_id=%s AND entity_type='STUDENT' AND internal_id=%s
            AND valid_from<=now() AND (valid_to IS NULL OR now()<valid_to)
          ORDER BY valid_from DESC,id DESC LIMIT 1''',
          (actor.tenant_id, connection_id, UUID(row['student_id']))).fetchone()
        rows.append({**row, 'vendor_student_id': mapping['external_id'] if mapping else row['student_external_id'],
                     'vendor_mapping_id': str(mapping['id']) if mapping else None})
    payload = {'connection_id': str(connection_id), 'export_id': str(export_id), 'profile_version': manifest['profile_version'],
               'rows': rows, 'row_count': len(rows)}
    request_hash = digest(payload)
    delivery_id = uuid4()
    c.execute('''INSERT INTO vendor_deliveries(tenant_id,id,connection_id,export_id,class_id,actor_id,purpose,payload,request_hash)
      VALUES(%s,%s,%s,%s,%s,%s,'APPROVED_COMMENT_DELIVERY',%s,%s)''',
      (actor.tenant_id, delivery_id, connection_id, export_id, manifest['class_id'], actor.user_id, Jsonb(payload), request_hash))
    return {'id': str(delivery_id), 'state': 'QUEUED', 'request_hash': request_hash, 'row_count': len(rows),
            'connection_id': str(connection_id), 'export_id': str(export_id)}


def claim(c, tenant_id):
    # A crash after the fifth send must not leave an unprocessable SENDING row.
    # Terminalize it before polling the bounded outbox, mirroring the export
    # worker's lease-exhaustion rule.
    c.execute("""UPDATE vendor_deliveries SET state='FAILED',error_code='LEASE_EXHAUSTED',
      lease_token=NULL,lease_until=NULL,updated_at=now()
      WHERE tenant_id=%s AND state='SENDING' AND lease_until<now() AND attempts>=5""", (tenant_id,))
    job = c.execute('''SELECT * FROM vendor_deliveries WHERE tenant_id=%s AND attempts<5
      AND ((state IN ('QUEUED','RETRY') AND available_at<=now()) OR (state='SENDING' AND lease_until<now()))
      ORDER BY created_at,id FOR UPDATE SKIP LOCKED LIMIT 1''', (tenant_id,)).fetchone()
    if not job:
        return None
    return c.execute('''UPDATE vendor_deliveries SET state='SENDING',attempts=attempts+1,lease_token=%s,
      lease_until=now()+interval '120 seconds',updated_at=now(),error_code=NULL WHERE tenant_id=%s AND id=%s RETURNING *''',
                     (uuid4(), tenant_id, job['id'])).fetchone()


def _fence(c, job):
    current = c.execute('SELECT * FROM vendor_deliveries WHERE tenant_id=%s AND id=%s FOR UPDATE',
                        (job['tenant_id'], job['id'])).fetchone()
    require(bool(current) and current['state'] == 'SENDING' and current['lease_token'] == job['lease_token'] and
            current['lease_until'] > datetime.now(timezone.utc), 'LEASE_LOST',
            'Tác vụ vendor đã được giao lại; phản hồi cũ không được công bố.', 409)
    return current


def _receipt_path(delivery_id):
    from khtn.config import ROOT
    root = ROOT / '.local' / 'vendor-receipts'
    root.mkdir(parents=True, exist_ok=True)
    return root / (str(delivery_id) + '.json')


def _synthetic_send(job):
    payload = job['payload']
    require(payload.get('row_count') == len(payload.get('rows', [])), 'VENDOR_PAYLOAD', 'Số dòng gửi không khớp.', 409)
    destination_hash = digest({'rows': payload['rows'], 'profile_version': payload['profile_version']})
    receipt_id = 'synthetic-receipt-' + str(job['id'])
    receipt = {'receipt_id': receipt_id, 'request_hash': job['request_hash'], 'destination_hash': destination_hash,
               'accepted_count': len(payload['rows']), 'rejected_count': 0, 'export_id': payload['export_id'],
               'rows': [{'comment_id': row['comment_id'], 'student_external_id': row.get('vendor_student_id', row['student_external_id'])}
                        for row in payload['rows']]}
    path = _receipt_path(job['id']);temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(receipt, ensure_ascii=False, sort_keys=True), encoding='utf-8');os.replace(temp, path)
    return receipt


def run_once(db, settings, tenant_id):
    from khtn.domain.scope import Principal
    actor = Principal(tenant_id, UUID(int=0), UUID(int=0), '', '', 'vendor-worker')
    with db.transaction(actor) as c: job = claim(c, tenant_id)
    if not job:return None
    try:
        connection = job['payload'].get('connection_id')
        with db.transaction(actor) as c:
            _fence(c, job)
            row = c.execute('SELECT * FROM vendor_connections WHERE tenant_id=%s AND id=%s',
                            (tenant_id, UUID(connection))).fetchone()
            require(bool(row) and row['status'] == 'ACTIVE' and row['environment'] == 'SYNTHETIC',
                    'VENDOR_AUTHORIZATION', 'Kết nối vendor không được phép trong worker.', 403)
        receipt = _synthetic_send(job)
        # Read back the persisted destination receipt before marking delivery received.
        stored = json.loads(_receipt_path(job['id']).read_text(encoding='utf-8'))
        require(stored == receipt and stored['request_hash'] == job['request_hash'] and
                stored['accepted_count'] == job['payload']['row_count'] and stored['rejected_count'] == 0,
                'VENDOR_READBACK', 'Biên nhận đích không khớp yêu cầu gửi.', 409)
        with db.transaction(actor) as c:
            _fence(c, job)
            c.execute('''INSERT INTO vendor_delivery_events(tenant_id,id,delivery_id,phase,request_hash,response_hash,receipt_id,outcome,detail)
              VALUES(%s,%s,%s,'RECEIVE',%s,%s,%s,'RECEIVED',%s)''',
              (tenant_id, uuid4(), job['id'], job['request_hash'], digest(receipt), receipt['receipt_id'], Jsonb({'accepted': receipt['accepted_count'], 'rejected': 0})))
            c.execute('''UPDATE vendor_deliveries SET state='RECEIVED',receipt_id=%s,destination_hash=%s,received_count=%s,
              rejected_count=%s,lease_token=NULL,lease_until=NULL,updated_at=now() WHERE tenant_id=%s AND id=%s''',
              (receipt['receipt_id'], receipt['destination_hash'], receipt['accepted_count'], receipt['rejected_count'], tenant_id, job['id']))
        return {'id': str(job['id']), 'state': 'RECEIVED', 'receipt_id': receipt['receipt_id']}
    except Exception as exc:
        code = exc.code if hasattr(exc, 'code') else 'VENDOR_WORKER_ERROR'
        try:
            with db.transaction(actor) as c:
                _fence(c, job)
                final = 'FAILED' if job['attempts'] >= 5 else 'RETRY'
                c.execute('''UPDATE vendor_deliveries SET state=%s,error_code=%s,lease_token=NULL,lease_until=NULL,
                  available_at=now()+(%s * interval '1 second'),updated_at=now() WHERE tenant_id=%s AND id=%s''',
                          (final, code, min(2 ** job['attempts'], 60), tenant_id, job['id']))
                c.execute('''INSERT INTO vendor_delivery_events(tenant_id,id,delivery_id,phase,request_hash,outcome,detail)
                  VALUES(%s,%s,%s,'ERROR',%s,%s,%s)''',
                          (tenant_id, uuid4(), job['id'], job['request_hash'], code, Jsonb({'error_code': code})))
        except Exception:
            log.exception('vendor delivery failure could not be recorded delivery=%s code=%s',
                          job['id'], code)
        return {'id': str(job['id']), 'state': 'RETRY' if job['attempts'] < 5 else 'FAILED', 'error_code': code}


def get_delivery(c, actor, delivery_id):
    row = c.execute('SELECT * FROM vendor_deliveries WHERE tenant_id=%s AND id=%s',
                    (actor.tenant_id, delivery_id)).fetchone()
    require(bool(row), 'NOT_FOUND', 'Không tìm thấy lượt gửi vendor.', 404)
    authorize_class(c, actor, row['class_id'], 'export')
    events = c.execute('SELECT id,phase,request_hash,response_hash,receipt_id,outcome,detail,created_at FROM vendor_delivery_events WHERE tenant_id=%s AND delivery_id=%s ORDER BY created_at,id',
                       (actor.tenant_id, delivery_id)).fetchall()
    return {**dict(row), 'id': str(row['id']), 'connection_id': str(row['connection_id']), 'export_id': str(row['export_id']),
            'class_id': str(row['class_id']), 'actor_id': str(row['actor_id']),
            'lease_token': None, 'lease_until': None, 'events': events,
            'receipt_path': str(_receipt_path(delivery_id)) if row['state'] == 'RECEIVED' else None}
