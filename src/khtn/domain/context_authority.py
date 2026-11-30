from uuid import UUID

from .errors import require
from .scope import active_user

TEACHER_ROLES = frozenset({"teacher", "lead", "administrator"})
OPERATION_ACTIONS = {"read": "read", "mutate": "instruct", "download": "export"}
OPERATION_LABELS = {"read": "đọc", "mutate": "ghi", "download": "tải"}


def _as_uuid(value):
    try:
        return value if isinstance(value, UUID) else UUID(str(value))
    except (TypeError, ValueError):
        require(False, "INVALID_ID", "Mã định danh không hợp lệ.", 400)


def authorize_context_scope(c, principal, class_id, operation):
    require(operation in OPERATION_ACTIONS, "OPERATION_UNKNOWN", "Thao tác không được hỗ trợ.", 422)
    user = active_user(c, principal)
    if user["role"] not in TEACHER_ROLES:
        return None
    class_id = _as_uuid(class_id)
    require(bool(c.execute("SELECT 1 FROM classes WHERE tenant_id=%s AND id=%s",
                           (principal.tenant_id, class_id)).fetchone()),
            "NOT_FOUND", "Không tìm thấy lớp trong phạm vi được phép.", 404)
    required = OPERATION_ACTIONS[operation]
    membership = c.execute(
        """SELECT version,
                  (revoked_at IS NULL AND starts_at<=now() AND now()<ends_at AND %s=ANY(actions)) AS active
           FROM memberships WHERE tenant_id=%s AND class_id=%s AND user_id=%s
           ORDER BY id DESC LIMIT 1""",
        (required, principal.tenant_id, class_id, principal.user_id),
    ).fetchone()
    require(membership is not None and membership["active"], "ROLE_REVOKED",
            f"Quyền truy cập lớp đã bị thu hồi hoặc không hợp lệ; thao tác "
            f"{OPERATION_LABELS[operation]} bị chặn.", 403)
    return {"class_id": str(class_id), "operation": operation, "action": required,
            "membership_version": membership["version"], "tenant_id": str(principal.tenant_id),
            "actor_id": str(principal.user_id)}
