from dataclasses import dataclass
from uuid import UUID
from .errors import require


@dataclass(frozen=True)
class Principal:
    tenant_id: UUID
    user_id: UUID
    account_id: UUID
    session_hash: str
    csrf_token: str
    authentication_method: str


def active_user(c, principal):
    row = c.execute("SELECT * FROM users WHERE tenant_id=%s AND id=%s AND active",
                    (principal.tenant_id, principal.user_id)).fetchone()
    require(bool(row), "SESSION_REVOKED", "Phiên đăng nhập không còn hiệu lực.", 401)
    return row


def authorize_class(c, principal, class_id, action="read"):
    active_user(c, principal)
    row = c.execute("""SELECT c.* FROM classes c WHERE c.tenant_id=%s AND c.id=%s
        AND EXISTS (SELECT 1 FROM memberships m WHERE m.tenant_id=c.tenant_id AND m.class_id=c.id
        AND m.user_id=%s AND m.revoked_at IS NULL AND m.starts_at<=now() AND now()<m.ends_at
        AND %s=ANY(m.actions))""", (principal.tenant_id, class_id, principal.user_id, action)).fetchone()
    require(bool(row), "NOT_FOUND", "Không tìm thấy lớp trong phạm vi được phép.", 404)
    return row


def authorize_student(c, principal, student_id, class_id, action="read"):
    authorize_class(c, principal, class_id, action)
    row = c.execute("""SELECT s.*,e.seat FROM students s JOIN enrollments e
        ON e.tenant_id=s.tenant_id AND e.student_id=s.id
        WHERE s.tenant_id=%s AND s.id=%s AND e.class_id=%s AND s.active
        AND e.starts_at<=now() AND now()<e.ends_at""", (principal.tenant_id, student_id, class_id)).fetchone()
    require(bool(row), "NOT_FOUND", "Không tìm thấy học sinh trong lớp được phép.", 404)
    return row


def allowed_classes(c, principal, action="read"):
    active_user(c, principal)
    return c.execute("""SELECT c.* FROM classes c WHERE c.tenant_id=%s
        AND EXISTS (SELECT 1 FROM memberships m WHERE m.tenant_id=c.tenant_id AND m.class_id=c.id
        AND m.user_id=%s AND m.revoked_at IS NULL AND m.starts_at<=now() AND now()<m.ends_at
        AND %s=ANY(m.actions)) ORDER BY c.name,c.id""", (principal.tenant_id, principal.user_id, action)).fetchall()
