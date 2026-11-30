"""Authorization-code + PKCE/nonce OIDC login using an operator-approved issuer.

No auto-enrollment, role inference from email, or user-supplied identity endpoint.
Network work occurs outside transactions; state is single-use and browser-bound.
"""
from datetime import datetime, timedelta, timezone
import hmac
import secrets
from urllib.parse import urlparse
from uuid import uuid4
import httpx
from authlib.integrations.httpx_client import OAuth2Client
from authlib.jose import JsonWebToken, JoseError
from authlib.oidc.core import CodeIDToken
from fastapi import APIRouter, Request, Query
from fastapi.responses import RedirectResponse
from khtn.domain.errors import DomainError, require
from khtn.domain.scope import Principal, active_user
from .auth import create_session, token_hash

router=APIRouter(prefix='/api/v1/auth')


def metadata(settings):
    require(bool(settings.oidc_issuer),'IDENTITY_UNAVAILABLE','Nhà cung cấp danh tính chưa được cấu hình.',503)
    with httpx.Client(timeout=5,follow_redirects=False) as client:
        response=client.get(settings.oidc_issuer.rstrip('/')+'/.well-known/openid-configuration')
        response.raise_for_status()
        require(len(response.content)<128_000,'IDENTITY_METADATA_INVALID','Cấu hình danh tính không hợp lệ.',503)
        data=response.json()
    require(data.get('issuer')==settings.oidc_issuer,'IDENTITY_ISSUER_MISMATCH','Nhà cung cấp danh tính không khớp cấu hình.',503)
    for name in ['authorization_endpoint','token_endpoint','jwks_uri']:
        url=urlparse(data.get(name,''))
        require(url.scheme=='https' and bool(url.hostname) and not url.username,
                'IDENTITY_ENDPOINT_INVALID','Giao diện danh tính không hợp lệ.',503)
    require('S256' in data.get('code_challenge_methods_supported',[]),'PKCE_REQUIRED','Nhà cung cấp phải hỗ trợ PKCE S256.',503)
    return data


def validate_id_token(raw_token, jwks, settings, nonce, access_token=None):
    claims=JsonWebToken(['RS256','ES256']).decode(raw_token,jwks,claims_cls=CodeIDToken,
        claims_options={'sub':{'essential':True}, 'iss':{'essential':True,'value':settings.oidc_issuer},
                        'aud':{'essential':True,'value':settings.oidc_client_id}},
        claims_params={'nonce':nonce,'client_id':settings.oidc_client_id,'access_token':access_token})
    claims.validate(leeway=30)
    return dict(claims)


@router.get('/login')
def login(request: Request):
    settings=request.app.state.settings
    try:
        provider=metadata(settings)
        state,nonce,verifier=secrets.token_urlsafe(32),secrets.token_urlsafe(32),secrets.token_urlsafe(48)
        redirect=settings.public_origin.rstrip('/')+'/api/v1/auth/callback'
        with OAuth2Client(settings.oidc_client_id,settings.oidc_client_secret.get_secret_value(),
                          scope='openid',redirect_uri=redirect,code_challenge_method='S256',timeout=5) as client:
            url,_=client.create_authorization_url(provider['authorization_endpoint'],state=state,nonce=nonce,
                                                  code_verifier=verifier,max_age=3600)
        with request.app.state.db.identity_pool.connection() as c:
            c.execute('INSERT INTO oidc_transactions(state_hash,nonce,verifier,expires_at) VALUES(%s,%s,%s,%s)',
                      (token_hash(state),nonce,verifier,datetime.now(timezone.utc)+timedelta(minutes=5)))
        response=RedirectResponse(url, status_code=303)
        response.set_cookie('khtn_oidc_state',state,max_age=300,httponly=True,secure=True,samesite='lax',path='/api/v1/auth')
        return response
    except (httpx.HTTPError,ValueError,KeyError) as exc:
        raise DomainError('IDENTITY_UNAVAILABLE','Không thể kết nối nhà cung cấp danh tính. Thử lại sau.',503) from exc


@router.get('/callback')
def callback(request: Request, state: str=Query('',max_length=256),code: str=Query('',max_length=4096),error: str=Query('',max_length=100)):
    require(not error and bool(code) and bool(state),'LOGIN_REJECTED','Đăng nhập chưa được xác nhận.',401)
    require(hmac.compare_digest(state,request.cookies.get('khtn_oidc_state','')),'LOGIN_STATE_INVALID','Phiên đăng nhập không hợp lệ.',401)
    with request.app.state.db.identity_pool.connection() as c:
        transaction=c.execute('''UPDATE oidc_transactions SET consumed_at=now() WHERE state_hash=%s
            AND consumed_at IS NULL AND expires_at>now() RETURNING *''',(token_hash(state),)).fetchone()
    require(bool(transaction),'LOGIN_STATE_INVALID','Phiên đăng nhập đã hết hạn hoặc đã dùng.',401)
    settings=request.app.state.settings
    try:
        provider=metadata(settings)
        redirect=settings.public_origin.rstrip('/')+'/api/v1/auth/callback'
        with OAuth2Client(settings.oidc_client_id,settings.oidc_client_secret.get_secret_value(),
                          scope='openid',redirect_uri=redirect,timeout=5,follow_redirects=False) as client:
            token=client.fetch_token(provider['token_endpoint'],grant_type='authorization_code',code=code,
                                     code_verifier=transaction['verifier'])
        with httpx.Client(timeout=5,follow_redirects=False) as client:
            response=client.get(provider['jwks_uri']);response.raise_for_status()
            require(len(response.content)<128_000,'IDENTITY_KEYS_INVALID','Khóa xác thực không hợp lệ.',401)
            jwks=response.json()
        claims=validate_id_token(token['id_token'],jwks,settings,transaction['nonce'],token.get('access_token'))
    except (httpx.HTTPError,JoseError,ValueError,KeyError) as exc:
        raise DomainError('IDENTITY_VERIFICATION_FAILED','Không thể xác minh danh tính. Vui lòng đăng nhập lại.',401) from exc
    with request.app.state.db.identity_pool.connection() as c:
        account=c.execute('SELECT * FROM accounts WHERE issuer=%s AND subject=%s AND active AND NOT synthetic',
                          (settings.oidc_issuer,claims['sub'])).fetchone()
    require(bool(account),'ACCOUNT_NOT_PROVISIONED','Tài khoản chưa được nhà trường cấp quyền.',403)
    actor=Principal(account['tenant_id'],account['user_id'],account['id'],'','','OIDC')
    with request.app.state.db.transaction(actor) as c:
        user=active_user(c,actor)
    if user['role'] in {'administrator','lead'}:
        require(claims.get('acr') in settings.oidc_privileged_acr,'MFA_REQUIRED','Vai trò quản trị cần xác thực tăng cường theo chính sách nhà trường.',403)
    response=create_session(request,account,'OIDC_AUTHORIZATION_CODE_PKCE')
    # Keep token only in the bounded call stack; no provider token is stored in
    # browser storage, audit, application logs or the opaque session record.
    response.status_code=303
    response.headers['location']='/'
    response.delete_cookie('khtn_oidc_state',path='/api/v1/auth')
    return response
