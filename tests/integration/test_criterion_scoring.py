"""Open, deterministic rubric controls through the actual local semantic model."""
import copy
import json
from pathlib import Path

import pytest

from ml.scoring_model import RubricSemanticScorer

ROOT=Path(__file__).resolve().parents[2]


@pytest.fixture(scope='module')
def scorer():
    return RubricSemanticScorer.load_v2(ROOT/'.local/models/scoring-nli-v4-explicit-v2',mode='hybrid')


def criterion(cid,target,kind='EXACT_MATCH',maximum=100):
    return {'id':cid,'name':target,'target':target,'max_points':maximum/100,
            'evaluator_kind':kind,'allowed_tick_values':[0,maximum//2,maximum]}


def score(scorer,criteria,answer):
    rubric={'criteria':criteria,'tick_scale':100,'total_max_score':sum(c['max_points'] for c in criteria)}
    result=scorer.infer({},rubric,answer)
    assert result['requires_review'] is True
    assert all(r['authoritative'] is False and r['proposed_ticks'] is None for r in result['criteria_scores'])
    return {r['criterion_id']:round(r['awarded_points']*100) for r in result['criteria_scores']}


def test_criterion_isolation(scorer,tmp_path):
    definitions=[criterion('c1','Vận tốc bằng quãng đường chia cho thời gian','SYMBOLIC_RESTRICTED'),
                 criterion('c2','Đơn vị vận tốc là mét trên giây')]
    outputs=[]
    for criteria in (definitions,list(reversed(definitions))):
        for answer in ('v = s / t. Đơn vị vận tốc là kilôgam.',
                       'Đơn vị vận tốc là kilôgam. v = s / t.', 'v = s / t.'):
            result=score(scorer,criteria,answer)
            assert result=={'c1':100,'c2':0}
            outputs.append(result)
        assert score(scorer,criteria,'v = s / t. Đơn vị vận tốc là mét trên giây.')=={'c1':100,'c2':100}
    (tmp_path/'isolation.json').write_text(json.dumps(outputs))
    # Coupling a correct sibling to the failed sibling must fail this oracle.
    coupled={'c1':0,'c2':0}
    with pytest.raises(AssertionError):assert coupled==outputs[0]


def test_exact_multicriterion_isolation(scorer,tmp_path):
    definitions=[criterion('c1','Cường độ dòng điện bằng hiệu điện thế chia cho điện trở'),
                 criterion('c2','Đơn vị của điện trở là ôm, kí hiệu là Ω')]
    answer='I bằng U chia R. Điện trở không có đơn vị.'
    result=score(scorer,definitions,answer)
    assert result=={'c1':100,'c2':0}
    (tmp_path/'ohm-isolation.json').write_text(json.dumps(result,ensure_ascii=False))


def test_exact_multicriterion_reversed_formula_is_contradicted(scorer,tmp_path):
    definitions=[criterion('c1','Cường độ dòng điện bằng hiệu điện thế chia cho điện trở'),
                 criterion('c2','Đơn vị của điện trở là ôm, kí hiệu là Ω')]
    answer='I bằng R chia U. Điện trở không có đơn vị.'
    rubric={'criteria':definitions,'tick_scale':100,'total_max_score':sum(c['max_points'] for c in definitions)}
    raw=scorer.infer({},rubric,answer)
    by_id={row['criterion_id']:row for row in raw['criteria_scores']}
    assert by_id['c1']['awarded_points']==0.0 and by_id['c1']['status']=='CONTRADICTED'
    assert by_id['c2']['awarded_points']==0.0
    (tmp_path/'ohm-reversed.json').write_text(json.dumps(raw,ensure_ascii=False))


def test_exact_multicriterion_symbolic_reversed_formula_is_contradicted(scorer,tmp_path):
    definitions=[criterion('c1','Cường độ dòng điện bằng hiệu điện thế chia cho điện trở'),
                 criterion('c2','Đơn vị của điện trở là ôm, kí hiệu là Ω')]
    rubric={'criteria':definitions,'tick_scale':100,'total_max_score':sum(c['max_points'] for c in definitions)}
    reversed_raw=scorer.infer({},rubric,'I = R / U. Điện trở không có đơn vị.')
    reversed_by_id={row['criterion_id']:row for row in reversed_raw['criteria_scores']}
    assert reversed_by_id['c1']['awarded_points']==0.0 and reversed_by_id['c1']['status']=='CONTRADICTED'
    assert reversed_by_id['c2']['awarded_points']==0.0
    correct_raw=scorer.infer({},rubric,'I = U / R. Điện trở không có đơn vị.')
    correct_by_id={row['criterion_id']:row for row in correct_raw['criteria_scores']}
    assert correct_by_id['c1']['awarded_points']==1.0
    (tmp_path/'ohm-symbolic.json').write_text(json.dumps(reversed_raw,ensure_ascii=False))


def test_contradiction_scope(scorer,tmp_path):
    definitions=[criterion('c1','Quang hợp tạo ra khí oxi')]
    support='Quang hợp tạo ra khí oxi.'
    conflict='Quang hợp không tạo ra khí oxi.'
    unrelated='Hô hấp không tạo ra khí oxi.'
    assert score(scorer,definitions,support)=={'c1':100}
    assert score(scorer,definitions,support+' '+unrelated)=={'c1':100}
    observed=[]
    for answer in (support+' '+conflict,conflict+' '+support):
        result=score(scorer,definitions,answer)
        observed.append(result)
        assert result['c1']<100,'unresolved same-subject contradiction received full credit'
    (tmp_path/'scope.json').write_text(json.dumps(observed))


def test_symbolic_and_evidence(scorer,tmp_path):
    import unicodedata
    from khtn.domain.scoring_validator import validate_scoring_output
    from khtn.domain.scoring_contract import validate_anchor
    from khtn.domain.errors import DomainError
    definitions=[criterion('c1','Vận tốc bằng quãng đường chia cho thời gian','SYMBOLIC_RESTRICTED')]
    rubric={'criteria':definitions,'tick_scale':100,'total_max_score':1.0}
    assert score(scorer,definitions,'v = s / t')==score(scorer,definitions,
        'Vận tốc bằng quãng đường chia cho thời gian.')=={'c1':100}
    answer='🧪 '+unicodedata.normalize('NFD','Vận tốc bằng quãng đường chia cho thời gian.')
    raw=scorer.infer({},rubric,answer)
    validated=validate_scoring_output(raw,rubric,answer=answer)
    for row in validated['criteria_scores']:
        anchor=row['evidence_anchor']
        assert anchor and answer[anchor['start']:anchor['end']]==row['evidence_quote']
    (tmp_path/'unicode-result.json').write_text(json.dumps(validated,ensure_ascii=False))
    for bad_quote in ('invented quote','Vận tốc bằng quãng đường chia cho thời gian.'):
        bad=copy.deepcopy(raw);bad['criteria_scores'][0]['evidence_quote']=bad_quote
        with pytest.raises(DomainError):validate_scoring_output(bad,rubric,answer=answer)
    bad=copy.deepcopy(raw);bad['criteria_scores'][0].update(evidence_start=0,evidence_end=1)
    with pytest.raises(DomainError):validate_scoring_output(bad,rubric,answer=answer)
    with pytest.raises(DomainError):validate_anchor('x','x',0,True)


def test_partial_credit(scorer,tmp_path):
    from ml import ordinal_calibration
    weighted=getattr(ordinal_calibration,'component_ticks',None)
    assert callable(weighted),'explicit weighted component arithmetic is absent'
    components=[{'id':str(i),'target':target,'weight':1} for i,target in enumerate(
        ['không màu','không mùi','ít tan trong nước','nặng hơn không khí'])]
    for maximum in (200,150):
        definition=criterion('c1','Oxi không màu, không mùi, ít tan trong nước, nặng hơn không khí',maximum=maximum)
        definition['components']=copy.deepcopy(components)
        for component in definition['components']:component['weight']=maximum/4
        assert weighted(definition,['0','1'],tick_scale=100)==maximum//2
        from khtn.domain.scoring_validator import validate_scoring_output
        rubric={'criteria':[definition],'tick_scale':100,'total_max_score':maximum/100}
        answer='Oxi không màu và không mùi.'
        raw=scorer.infer({},rubric,answer)
        parsed=validate_scoring_output(raw,rubric,answer=answer)
        assert parsed['criteria_scores'][0]['component_score']['raw_tick_numerator']==maximum//2
        forged=copy.deepcopy(raw)
        forged['criteria_scores'][0]['component_score']['raw_tick_numerator']+=1
        from khtn.domain.errors import DomainError
        with pytest.raises(DomainError):validate_scoring_output(forged,rubric,answer=answer)
        assert score(scorer,[definition],'Oxi không màu và không mùi.')=={'c1':maximum//2}
        assert score(scorer,[definition],'Oxi không màu, không mùi, ít tan trong nước, nặng hơn không khí.')=={'c1':maximum}
    uneven=criterion('c1','weighted arithmetic',maximum=100)
    uneven['components']=[{'id':'a','target':'alpha','weight':60},{'id':'b','target':'beta','weight':40}]
    details=weighted(uneven,['a'],tick_scale=100,return_details=True)
    assert details=={'raw_tick_numerator':60,'raw_tick_denominator':1,'snapped_ticks':50,'supported_component_ids':['a']}
    uneven['components'][0]['weight']=75;uneven['components'][1]['weight']=25
    assert weighted(uneven,['a'],tick_scale=100)==50  # exact tie chooses lower
    uneven['components'][0]['weight']=80;uneven['components'][1]['weight']=20
    assert weighted(uneven,['a'],tick_scale=100)==100  # nearest, not a floor
    overlap=criterion('c1','không màu',maximum=100)
    overlap['components']=[{'id':'a','target':'không màu','weight':50},{'id':'b','target':'màu','weight':50}]
    assert score(scorer,[overlap],'Oxi không màu.')=={'c1':50}
    assert score(scorer,[{**overlap,'components':list(reversed(overlap['components']))}],'Oxi không màu.')=={'c1':50}
    bad=copy.deepcopy(definition);bad['components'][0]['weight']=True
    with pytest.raises(ValueError):weighted(bad,['0'],tick_scale=100)
    with pytest.raises(ValueError):weighted(definition,['missing'],tick_scale=100)
    with pytest.raises(ValueError):weighted(definition,['0','0'],tick_scale=100)


def test_confidence_and_abstention(scorer,tmp_path):
    from khtn.domain.scoring_validator import validate_scoring_output
    definitions=[criterion('c1','Quang hợp tạo ra khí oxi')]
    rubric={'criteria':definitions,'tick_scale':100,'total_max_score':1.0}
    answer='Quang hợp không tạo ra khí oxi.'
    normal=scorer.infer({},rubric,answer)
    assert normal.get('confidence_kind')=='diagnostic_not_probability'
    assert normal['confidence_calibrated'] is False
    assert normal['criteria_scores'][0]['abstained'] is False
    abstain=getattr(scorer,'abstain',None)
    assert callable(abstain),'explicit abstention representation is absent'
    raw=abstain(rubric,'MANUAL_REVIEW_REQUIRED')
    assert raw['criteria_scores'][0]['abstained'] is True
    parsed=validate_scoring_output(raw,rubric,answer=answer)
    assert parsed['criteria_scores'][0]['abstained'] is True
    assert parsed['confidence_kind']=='diagnostic_not_probability'
    component_rubric=copy.deepcopy(rubric)
    component_rubric['criteria'][0]['components']=[{'id':'a','target':'Quang hợp tạo ra khí oxi','weight':100}]
    component_abstention=scorer.abstain(component_rubric,'MANUAL_REVIEW_REQUIRED')
    assert validate_scoring_output(component_abstention,component_rubric,answer=answer)['criteria_scores'][0]['abstained'] is True
    from scripts.benchmark_scoring import run
    from khtn.governance.scoring_metrics import read_inventory,check_metrics
    import hashlib
    source=ROOT/'tests/fixtures/scoring/scoring_benchmark_v1.jsonl'
    corpus=tmp_path/'open.jsonl';corpus.write_text('\n'.join(source.read_text().splitlines()[:2])+'\n')
    manifest=tmp_path/'manifest.json';manifest.write_text(json.dumps({'case_count':2,
        'sha256':hashlib.sha256(corpus.read_bytes()).hexdigest()}))
    def infer(question,rubric,answer):return scorer.abstain(rubric,'MANUAL_REVIEW_REQUIRED')
    result,code=run(corpus,manifest,version=2,infer=infer,provenance='MODEL_DRAFT')
    assert code==0
    assert all(row['predicted_ticks'] is None and row['abstained'] for row in result['prediction_records'])
    assert result['metrics_v2']['criterion_metrics.coverage']['value']==0
    assert result['metrics_v2']['criterion_metrics.all_attempt_normalized_mae']['value']==1
    assert check_metrics(result,read_inventory(corpus))==[]
    (tmp_path/'abstention.json').write_text(json.dumps(result))
