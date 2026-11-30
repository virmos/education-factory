import json
import httpx
import pytest
from khtn.ai.concept_ranker import suggest
from khtn.config import Settings


def settings(mode='synthetic'):
    return Settings(mode=mode,database_url='postgresql://runtime@localhost/test',identity_database_url='postgresql://identity@localhost/test',
        public_origin='http://127.0.0.1:8872' if mode=='synthetic' else 'https://school.test',oidc_issuer='https://id.test',oidc_client_id='client',
        ranker_url='http://127.0.0.1:8873',ranker_token='x'*32,model_version='pinned-model',model_checkpoint_hash='a'*64)


def response():
    return {'mode':'EXPERIMENTAL_TRAINED','model_version':'pinned-model','checkpoint_sha256':'a'*64,
        'content_id':'v1','scores':{'volume':.8,'ratio':.2},'threshold':.5}


def call(payload,mode='synthetic'):
    transport=httpx.MockTransport(lambda request:httpx.Response(200,json=payload))
    return suggest('Đổi đơn vị',{'volume':'Đơn vị thể tích','ratio':'Tỉ lệ'},'v1',settings(mode),transport)


def test_pinned_model_only_suggests_bounded_ids_without_authority():
    result=call(response());assert [x['concept_id'] for x in result['items']]==['volume']
    assert result['mode']=='EXPERIMENTAL_TRAINED' and 'approved' not in result
    assert call(response(),'production')['mode']=='MANUAL'
    data=response();data['scores']={'volume':.1,'ratio':.2}
    result=call(data);assert result['items']==[] and result['reason']=='ABSTAINED'


def test_untrusted_output_never_expands_facts():
    for field,value in [('scores',{'volume':.9,'arbitrary-trait':1}),('model_version','wrong'),('checkpoint_sha256','b'*64),
        ('content_id','another'),('scores',{'volume':True,'ratio':.2}),('scores',{'volume':2,'ratio':.2}),('threshold',None)]:
        data=response();data[field]=value;result=call(data);assert result['mode']=='MANUAL' and result['items']==[]
    data=response();data['student_rank']=1;assert call(data)['mode']=='MANUAL'


def test_timeout_or_oversized_response_falls_back():
    def timeout(request):raise httpx.ReadTimeout('timeout')
    result=suggest('Đổi đơn vị',{'volume':'Đơn vị'},'v1',settings(),httpx.MockTransport(timeout))
    assert result['mode']=='MANUAL'
    result=suggest('Đổi đơn vị',{'volume':'Đơn vị'},'v1',settings(),httpx.MockTransport(lambda r:httpx.Response(200,content=b'x'*66000)))
    assert result['mode']=='MANUAL'


def test_margin_policy_abstains_when_top_two_are_too_close():
    from ml.serve import _apply_margin_policy

    policy = {'threshold': .238, 'margin': .085}
    assert _apply_margin_policy({'x': .70, 'y': .40}, policy) == .238
    assert _apply_margin_policy({'x': .40, 'y': .35}, policy) == 1.0


def test_margin_policy_must_match_checkpoint_and_content(tmp_path):
    from ml.serve import _load_margin_policy

    document = {
        'status': 'DEVELOPMENT_ONLY_MARGIN_POLICY',
        'promotion_allowed': False,
        'checkpoint_sha256': 'a' * 64,
        'content_id': 'v1',
        'policy': {'threshold': .2, 'margin': .1},
    }
    path = tmp_path / 'policy.json'
    path.write_text(json.dumps(document))
    assert _load_margin_policy(path, 'a' * 64, 'v1') == {'threshold': .2, 'margin': .1}
    with pytest.raises(ValueError):
        _load_margin_policy(path, 'b' * 64, 'v1')


def test_margin_policy_must_match_optional_prototype_catalog(tmp_path):
    from ml.serve import _load_margin_policy

    document = {
        'status': 'DEVELOPMENT_ONLY_MARGIN_POLICY',
        'promotion_allowed': False,
        'checkpoint_sha256': 'a' * 64,
        'content_id': 'v1',
        'catalog_sha256': 'c' * 64,
        'policy': {'threshold': .2, 'margin': .1},
    }
    path = tmp_path / 'policy.json'
    path.write_text(json.dumps(document))
    assert _load_margin_policy(path, 'a' * 64, 'v1', 'c' * 64) == {'threshold': .2, 'margin': .1}
    with pytest.raises(ValueError):
        _load_margin_policy(path, 'a' * 64, 'v1', 'd' * 64)


def test_conformal_policy_requires_exact_binding_and_bounded_set(tmp_path):
    from ml.serve import _load_conformal_policy

    document = {
        'status': 'DEVELOPMENT_ONLY_CONFORMAL_POLICY',
        'promotion_allowed': False,
        'checkpoint_sha256': 'a' * 64,
        'content_id': 'v1',
        'content_sha256': 'd' * 64,
        'catalog_sha256': None,
        'policy': {
            'policy_type': 'split_conformal_prediction_set',
            'effective_threshold': .375,
            'max_set_size': 3,
        },
    }
    path = tmp_path / 'conformal.json'
    path.write_text(json.dumps(document))
    assert _load_conformal_policy(path, 'a' * 64, 'v1', content_sha256='d' * 64) == {
        'effective_threshold': .375,
        'max_set_size': 3,
        'policy_type': 'split_conformal_prediction_set',
    }
    with pytest.raises(ValueError):
        _load_conformal_policy(path, 'b' * 64, 'v1')
    with pytest.raises(ValueError):
        _load_conformal_policy(path, 'a' * 64, 'v1', content_sha256='e' * 64)
    document['policy']['status'] = 'NO_FEASIBLE_POLICY'
    path.write_text(json.dumps(document))
    with pytest.raises(ValueError, match='rejected'):
        _load_conformal_policy(path, 'a' * 64, 'v1', content_sha256='d' * 64)
    document['policy']['status'] = 'SELECTED'
    document['catalog_sha256'] = 'c' * 64
    path.write_text(json.dumps(document))
    with pytest.raises(ValueError):
        _load_conformal_policy(path, 'a' * 64, 'v1', content_sha256='d' * 64)
    document['policy']['max_set_size'] = 4
    path.write_text(json.dumps(document))
    with pytest.raises(ValueError):
        _load_conformal_policy(path, 'a' * 64, 'v1')


def test_actual_serving_catalog_metadata_contract():
    data={**response(), 'catalog_id':None, 'catalog_sha256':None}
    assert call(data)['mode']=='EXPERIMENTAL_TRAINED'
    data.update(catalog_id='prototype-v1',catalog_sha256='c'*64)
    assert call(data)['mode']=='MANUAL'
    configured=settings().model_copy(update={'model_catalog_id':'prototype-v1','model_catalog_hash':'c'*64})
    transport=httpx.MockTransport(lambda request:httpx.Response(200,json=data))
    result=suggest('Đổi đơn vị',{'volume':'Đơn vị thể tích','ratio':'Tỉ lệ'},'v1',configured,transport)
    assert result['mode']=='EXPERIMENTAL_TRAINED'
    data['catalog_sha256']='d'*64
    assert suggest('Đổi đơn vị',{'volume':'Đơn vị thể tích','ratio':'Tỉ lệ'},'v1',configured,transport)['mode']=='MANUAL'


@pytest.mark.parametrize('catalog', [
    {'model_catalog_id':'prototype-v1'},
    {'model_catalog_hash':'a'*64},
    {'model_catalog_id':'prototype-v1','model_catalog_hash':'z'*64},
])
def test_catalog_configuration_requires_complete_identity(catalog):
    with pytest.raises(ValueError,match='catalog requires'):
        Settings(**{**settings().model_dump(),**catalog})


@pytest.mark.parametrize('text', [
    'Chưa có bài làm để biết học sinh thực hiện nội dung nào.',
    'CHƯA CÓ BÀI LÀM.',
    'Khong co bai lam de danh gia.',
    'Chưa có bài làm để đối chiếu.',
])
def test_absent_work_never_calls_model(text):
    from khtn.ai.scope_gate import classify_scope
    assert classify_scope(text)['status'] == 'INSUFFICIENT_EVIDENCE'
    def forbidden(request):
        raise AssertionError('No observed work must not reach model')
    result = suggest(text, {'volume': 'Thể tích'}, 'v1', settings(), httpx.MockTransport(forbidden))
    assert result['items'] == [] and result['reason'] == 'SCOPE_INSUFFICIENT_EVIDENCE'


@pytest.mark.parametrize('text', [
    'Chưa có bài làm trên giấy nhưng em giải thích đúng cách đổi mL sang L.',
    'Bài làm chưa có bước đổi đơn vị thể tích.',
    'Em chưa có đáp số nhưng đã viết 250 mL = 0,25 L.',
    'Em nói: chưa có bài làm. Sau đó em tính đúng 250 mL = 0,25 L.',
])
def test_observed_partial_or_oral_work_remains_candidate(text):
    from khtn.ai.scope_gate import classify_scope
    assert classify_scope(text)['status'] == 'CANDIDATE'
