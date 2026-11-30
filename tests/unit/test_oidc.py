"""Signed token negative controls; not evidence of the school's actual IdP."""
from datetime import datetime, timezone
from types import SimpleNamespace
import pytest
from authlib.jose import JsonWebKey, JsonWebToken, JoseError
from khtn.api.oidc import validate_id_token


@pytest.fixture
def tokens():
    key=JsonWebKey.generate_key('RSA',2048,is_private=True,options={'kid':'synthetic-test'})
    now=int(datetime.now(timezone.utc).timestamp())
    claims={'iss':'https://id.example','sub':'scoped-subject','aud':'khtn-client','exp':now+300,'iat':now,'nonce':'frozen-nonce'}
    settings=SimpleNamespace(oidc_issuer='https://id.example',oidc_client_id='khtn-client')
    return key,claims,settings


def test_signed_subject_nonce_audience_and_issuer(tokens):
    key,claims,settings=tokens
    token=JsonWebToken(['RS256']).encode({'alg':'RS256','kid':'synthetic-test'},claims,key)
    result=validate_id_token(token,{'keys':[key.as_dict(is_private=False)]},settings,'frozen-nonce')
    assert result['sub']=='scoped-subject'


@pytest.mark.parametrize('field,value',[('nonce','other'),('aud','another-client'),('iss','https://other.example'),('exp',1),('sub','')])
def test_signed_but_wrong_claims_rejected(tokens,field,value):
    key,claims,settings=tokens
    claims[field]=value
    token=JsonWebToken(['RS256']).encode({'alg':'RS256','kid':'synthetic-test'},claims,key)
    with pytest.raises(JoseError):
        validate_id_token(token,{'keys':[key.as_dict(is_private=False)]},settings,'frozen-nonce')


def test_wrong_signing_key_rejected(tokens):
    key,claims,settings=tokens
    other=JsonWebKey.generate_key('RSA',2048,is_private=True,options={'kid':'synthetic-test'})
    token=JsonWebToken(['RS256']).encode({'alg':'RS256','kid':'synthetic-test'},claims,other)
    with pytest.raises(JoseError):
        validate_id_token(token,{'keys':[key.as_dict(is_private=False)]},settings,'frozen-nonce')
