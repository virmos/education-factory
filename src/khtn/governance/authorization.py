"""Exact-use authorization checked before protected data processing.

Only the deployment operator can write gate records; runtime has SELECT only.
This is enforcement of recorded authorization, not an automated legal judgment.
"""
from khtn.domain.errors import require


def authorize_processing(c, principal, settings, purpose, class_id=None, recipient="internal-school"):
    tenant = c.execute('SELECT synthetic FROM tenants WHERE id=%s',(principal.tenant_id,)).fetchone()
    require(bool(tenant),'NOT_FOUND','Không tìm thấy phạm vi.',404)
    if settings.mode == 'synthetic':
        require(tenant['synthetic'], 'LIVE_DATA_BLOCKED', 'Môi trường thử nghiệm chỉ dùng dữ liệu hư cấu.', 403)
        require(recipient == 'internal-school', 'RECIPIENT_NOT_AUTHORIZED', 'Chưa cho phép gửi dữ liệu ra ngoài.',403)
        return {'mode':'SYNTHETIC_DEVELOPMENT','authorization_id':None}
    require(not tenant['synthetic'] or purpose == 'vendor-test', 'PURPOSE_NOT_AUTHORIZED', 'Mục đích chưa được cho phép.',403)
    gates = c.execute('''SELECT * FROM authorization_gates WHERE tenant_id=%s AND status='AUTHORIZED'
        AND effective_at<=now() AND now()<expires_at AND deployment=%s AND build_version=%s
        AND config_version=%s AND model_version=%s AND content_version=%s AND region=%s
        AND %s=ANY(purposes) AND %s=ANY(recipients)''',
        (principal.tenant_id,settings.deployment_id,settings.build_version,settings.config_version,
         settings.model_version,settings.content_version,settings.region,purpose,recipient)).fetchall()
    eligible = [g for g in gates if (class_id is None or class_id in g['cohort_class_ids'])
                and g['evidence_refs'] and g['reviewer_decisions']]
    require(len(eligible)==1,'OPERATING_AUTHORIZATION_REQUIRED',
            'Chưa có phê duyệt còn hiệu lực cho đúng phiên bản, mục đích và lớp này.',403)
    return {'mode':'AUTHORIZED','authorization_id':str(eligible[0]['id'])}


OPERATIONS = ('list','detail','mutate','poll','export')
REQUIRED_ACTION = {'list':'read','detail':'read','mutate':'assign','poll':'read','export':'export'}


def _class_membership(c, principal, class_id):
    return c.execute(
        '''SELECT m.version,m.actions,
                  (m.revoked_at IS NULL AND m.starts_at<=now() AND now()<m.ends_at) AS active
           FROM memberships m WHERE m.tenant_id=%s AND m.class_id=%s AND m.user_id=%s
           ORDER BY m.id DESC LIMIT 1''',
        (principal.tenant_id,class_id,principal.user_id)).fetchone()


def authorize_operation(c, principal, class_id, operation, action=None):
    require(operation in OPERATIONS,'OPERATION_UNKNOWN','Thao tác không được hỗ trợ.',422)
    user = c.execute('SELECT role,active FROM users WHERE tenant_id=%s AND id=%s',
                     (principal.tenant_id,principal.user_id)).fetchone()
    require(bool(user and user['active']),'SESSION_REVOKED','Phiên đăng nhập không còn hiệu lực.',401)
    require(bool(c.execute('SELECT 1 FROM classes WHERE tenant_id=%s AND id=%s',
                           (principal.tenant_id,class_id)).fetchone()),
            'NOT_FOUND','Không tìm thấy lớp trong phạm vi được phép.',404)
    required = action or REQUIRED_ACTION[operation]
    membership = _class_membership(c,principal,class_id)
    require(bool(membership and membership['active'] and required in membership['actions']),
            'NOT_FOUND','Không tìm thấy lớp trong phạm vi được phép.',404)
    return {'class_id':str(class_id),'operation':operation,'action':required,
            'membership_version':membership['version'],'tenant_id':str(principal.tenant_id),
            'actor_id':str(principal.user_id)}


def fence_pending_write(c, principal, class_id, receipt):
    require(receipt.get('operation')=='mutate' and 'membership_version' in receipt,
            'FENCE_OPERATION_INVALID','Chỉ thao tác ghi đang chờ mới cần hàng rào quyền.',422)
    membership = _class_membership(c,principal,class_id)
    require(bool(membership and membership['active']
                 and membership['version']==receipt['membership_version']),
            'ROLE_REVOKED','Quyền ghi đã bị thu hồi; thao tác đang chờ bị chặn.',403)
    return {**receipt,'fenced':True}
