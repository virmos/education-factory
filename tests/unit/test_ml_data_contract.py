from copy import deepcopy
from datetime import datetime,timezone
from ml.data_contract import Observation,validate_dataset,expand_pairs

NOW=datetime(2026,9,5,tzinfo=timezone.utc)


def rows():
    texts=['Đổi lít sang mililít trong bài về dung dịch.', 'Tính phần chưa biết trong hai tỉ số bằng nhau.', 'Hoàn thành bảng theo cột đại lượng được yêu cầu.']
    result=[]
    for i,(split,text) in enumerate(zip(['train','dev','test'],texts)):
        row={'id':str(i),'text':text,'content_version':'v1','rights_id':'right','author_id':f'author-{i}',
             'source_family':f'book-{i}','scenario_family':f'scenario-{i}','paraphrase_origin':f'original-{i}',
             'labels':{'volume':1 if i==0 else 0,'ratio':1 if i==1 else 0},'ambiguous':False,'no_match':i==2,
             'generated':False,'split':split,'authored_at':'2026-08-01T00:00:00Z','reviews':[]}
        digest=Observation.model_validate(row).review_hash()
        row['reviews']=[{'reviewer_id':f'reviewer-{j}','decision':'agree','content_hash':digest} for j in [1,2]]
        result.append(row)
    return result


def check(data,**kwargs):
    rights={'right':{'status':'AUTHORIZED','purposes':['model-training'],'evidence_sha256':'a'*64,
        'authorizing_party':'fictional-test-owner','starts_at':'2026-01-01T00:00:00Z','ends_at':'2027-01-01T00:00:00Z','content_versions':['v1']}}
    reviewers={f'reviewer-{i}':{'active':True,'curriculum_reviewer':True} for i in [1,2]}
    return validate_dataset(data,['volume','ratio'],'v1',rights,reviewers,now=NOW,**kwargs)


def test_family_isolation_reviews_and_expansion():
    report,data=check(rows());assert report['valid'] and report['acceptance_eligible']
    pairs=expand_pairs(data,{'volume':'đơn vị','ratio':'tỉ lệ'},'test')
    assert len(pairs)==2 and {p['observation_id'] for p in pairs}=={'2'}
    for field in ['author_id','source_family','scenario_family','paraphrase_origin']:
        bad=rows();bad[1][field]=bad[0][field]
        report,_=check(bad);assert any(e['code']=='SPLIT_LEAKAGE' for e in report['errors'])


def test_tampered_label_stale_review_and_duplicate_text_fail():
    bad=rows();bad[0]['text']='Thay đổi quan sát nhưng giữ chữ ký cũ.'
    assert any(e['code']=='REVIEW_MISSING' for e in check(bad)[0]['errors'])
    bad=rows();bad[1]['text']=bad[0]['text'].upper()
    assert any(e['code']=='SPLIT_LEAKAGE' for e in check(bad)[0]['errors'])
    bad=rows();bad[1]['text']=bad[0]['text']+' Nhé.'
    assert any(e['code']=='NEAR_DUPLICATE_ACROSS_SPLITS' for e in check(bad)[0]['errors'])


def test_experimental_data_never_becomes_acceptance_evidence():
    data=rows()
    for r in data:r['reviews']=[];r['rights_id']='unknown';r['generated']=True
    report,_=check(data,experimental=True)
    assert report['valid'] and report['experimental'] and not report['acceptance_eligible']
    report,_=check(data)
    assert not report['valid'] and {'RIGHTS_UNVERIFIED','REVIEW_MISSING','GENERATED_CAP_EXCEEDED'}<={e['code'] for e in report['errors']}


def test_future_sensitive_empty_label_and_unresolved_disagreement_rejected():
    for field,value in [('authored_at','2028-01-01T00:00:00Z'),('text','Quan sát bệnh và sức khỏe học sinh.'),('labels',{'arbitrary':1})]:
        bad=rows();bad[0][field]=value;assert not check(bad)[0]['valid']
    bad=rows();bad[2]['reviews'][1]['decision']='disagree'
    assert any(e['code']=='UNRESOLVED_DISAGREEMENT' for e in check(bad)[0]['errors'])
    bad=rows();bad[2]['split']='challenge';bad[2]['generated']=True
    assert any(e['code']=='CHALLENGE_NOT_PROSPECTIVE' for e in check(bad,model_frozen_at=NOW)[0]['errors'])
