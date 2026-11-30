"""Opaque server-side sessions; OIDC subjects map to provisioned accounts only."""
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import secrets
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from khtn.domain.errors import require
from khtn.domain.scope import Principal, active_user, allowed_classes

router = APIRouter(prefix="/api/v1")


def token_hash(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def principal(request: Request) -> Principal:
    token = request.cookies.get("khtn_session", "")
    require(bool(token), "UNAUTHENTICATED", "Vui lòng đăng nhập.", 401)
    with request.app.state.db.identity_pool.connection() as c:
        row = c.execute("""SELECT a.id,a.tenant_id,a.user_id,a.synthetic,s.* FROM auth_sessions s
            JOIN accounts a ON a.id=s.account_id WHERE s.token_hash=%s AND a.active
            AND s.revoked_at IS NULL AND s.expires_at>now()""", (token_hash(token),)).fetchone()
    require(bool(row), "SESSION_EXPIRED", "Phiên đăng nhập hết hạn hoặc bị thu hồi.", 401)
    require(request.app.state.settings.mode == "synthetic" or not row["synthetic"],
            "SYNTHETIC_SESSION_DENIED", "Tài khoản thử nghiệm không được dùng tại triển khai này.", 401)
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        require(hmac.compare_digest(row["csrf_token"], request.headers.get("x-csrf-token", "")),
                "CSRF_REJECTED", "Yêu cầu không có xác nhận phiên hợp lệ.", 403)
    return Principal(row["tenant_id"], row["user_id"], row["account_id"], row["token_hash"],
                     row["csrf_token"], row["authentication_method"])


def create_session(request, account, method):
    token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    settings = request.app.state.settings
    with request.app.state.db.identity_pool.connection() as c:
        # Rotate and revoke the previous local session on authentication.
        old = request.cookies.get("khtn_session")
        if old:
            c.execute("UPDATE auth_sessions SET revoked_at=now() WHERE token_hash=%s", (token_hash(old),))
        c.execute("""INSERT INTO auth_sessions(token_hash,account_id,csrf_token,expires_at,authentication_method)
            VALUES(%s,%s,%s,%s,%s)""", (token_hash(token), account["id"], csrf,
                      datetime.now(timezone.utc) + timedelta(seconds=settings.session_seconds), method))
    response = JSONResponse({"authenticated": True, "csrf_token": csrf, "synthetic": account["synthetic"]})
    response.set_cookie("khtn_session", token, max_age=settings.session_seconds,
                        httponly=True, secure=settings.mode == "production", samesite="lax", path="/")
    return response


class DemoLogin(BaseModel):
    model_config = ConfigDict(extra="forbid")
    subject: str = Field(min_length=1, max_length=80)


@router.get("/auth/methods")
def auth_methods(request: Request):
    synthetic = request.app.state.settings.mode == "synthetic"
    subjects = []
    if synthetic:
        with request.app.state.db.identity_pool.connection() as c:
            subjects = [r["subject"] for r in c.execute("SELECT subject FROM accounts WHERE issuer='local-synthetic' AND synthetic AND active ORDER BY subject")]
    return {"synthetic": synthetic, "subjects": subjects, "oidc_available": bool(request.app.state.settings.oidc_issuer)}


@router.post("/auth/demo")
def demo_login(body: DemoLogin, request: Request):
    require(request.app.state.settings.mode == "synthetic", "NOT_FOUND", "Không có đường dẫn này.", 404)
    with request.app.state.db.identity_pool.connection() as c:
        account = c.execute("SELECT * FROM accounts WHERE issuer='local-synthetic' AND subject=%s AND synthetic AND active",
                            (body.subject,)).fetchone()
    require(bool(account), "UNAUTHENTICATED", "Tài khoản thử nghiệm không hợp lệ.", 401)
    return create_session(request, account, "SYNTHETIC_LOCAL_ONLY")


@router.get("/session")
def session(request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        user = active_user(c, actor)
        classes = allowed_classes(c, actor)
        tenant = c.execute("SELECT id,name,synthetic,timezone FROM tenants WHERE id=%s", (actor.tenant_id,)).fetchone()
    return {"user": user, "tenant": tenant, "classes": classes, "csrf_token": actor.csrf_token,
            "authentication_method": actor.authentication_method, "mvc_acceptance": "UNMET"}


@router.post("/auth/logout")
def logout(request: Request):
    actor = principal(request)
    with request.app.state.db.identity_pool.connection() as c:
        c.execute("UPDATE auth_sessions SET revoked_at=now() WHERE token_hash=%s", (actor.session_hash,))
    response = JSONResponse({"logged_out": True})
    response.delete_cookie("khtn_session", path="/")
    return response
