"""One command, one transaction: response replay and audit commit together."""
from uuid import uuid4
from psycopg.types.json import Jsonb
from khtn.governance.acceptance import digest
from khtn.domain.errors import require


def execute_command(c, principal, operation, key, payload, request_id, apply):
    require(bool(key) and len(key)<=128, 'IDEMPOTENCY_KEY_REQUIRED', 'Yêu cầu cần mã thao tác hợp lệ.')
    payload_hash=digest(payload)
    c.execute('''INSERT INTO idempotency_records(tenant_id,actor_id,operation,key,payload_hash)
        VALUES(%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING''',
        (principal.tenant_id,principal.user_id,operation,key,payload_hash))
    row=c.execute('''SELECT * FROM idempotency_records WHERE tenant_id=%s AND actor_id=%s
        AND operation=%s AND key=%s FOR UPDATE''',
        (principal.tenant_id,principal.user_id,operation,key)).fetchone()
    require(row['payload_hash']==payload_hash,'IDEMPOTENCY_CONFLICT',
            'Mã thao tác này đã được dùng với nội dung khác.',409)
    if row['response'] is not None:
        return row['response']
    response=apply()
    c.execute('''UPDATE idempotency_records SET response=%s WHERE tenant_id=%s
        AND actor_id=%s AND operation=%s AND key=%s''',
        (Jsonb(response),principal.tenant_id,principal.user_id,operation,key))
    c.execute('''INSERT INTO audit_events(tenant_id,id,actor_id,action,target_id,request_id,outcome,detail)
        VALUES(%s,%s,%s,%s,%s,%s,'SUCCESS',%s)''',
        (principal.tenant_id,uuid4(),principal.user_id,operation,str(response.get('id','')),
         request_id,Jsonb({'payload_hash':payload_hash})))
    return response
