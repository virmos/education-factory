"""Entirely fictional operator records testing rejection mechanics, never real reviews."""
from datetime import datetime,timedelta,timezone
import copy,hashlib
import pytest
from khtn.domain.content_publication import digest,coverage,validate_attestations,verify_files
from khtn.domain.errors import DomainError
from tests.unit.test_content_contract import draft


def records(content):
    now=datetime.now(timezone.utc)
    return [{'reviewer_id':'fixture-'+role,'role':role,'decision':'APPROVE','synthetic':False,
      'content_sha256':digest(content),'covered_ids':sorted(coverage(content)),
      'reviewed_at':(now-timedelta(hours=1)).isoformat(),'expires_at':(now+timedelta(days=1)).isoformat(),
      **{field:{'path':str(i)+'-'+field+'.txt','sha256':hashlib.sha256((str(i)+field).encode()).hexdigest()}
         for field in ['review_evidence','authority_evidence','rights_evidence']}}
      for i,role in enumerate(['SUBJECT','MATHEMATICAL_SCIENTIFIC_VIETNAMESE'])]


@pytest.mark.parametrize('case',['missing','duplicate','wrong_role','synthetic','string_bool','stale_content','partial','expired','future','shared_review'])
def test_publication_rejects_inadequate_review(case):
    content=draft();r=records(content)
    if case=='missing':r=[]
    elif case=='duplicate':r[1]['reviewer_id']=r[0]['reviewer_id']
    elif case=='wrong_role':r[1]['role']='SUBJECT'
    elif case=='synthetic':r[0]['synthetic']=True
    elif case=='string_bool':r[0]['synthetic']='false'
    elif case=='stale_content':content['concepts'][0]['title']='changed'
    elif case=='partial':r[0]['covered_ids'].pop()
    elif case=='expired':r[0]['expires_at']='2000-01-01T00:00:00Z'
    elif case=='future':r[0]['reviewed_at']='2099-01-01T00:00:00Z'
    elif case=='shared_review':r[1]['review_evidence']=r[0]['review_evidence']
    with pytest.raises(DomainError):validate_attestations(content,r)


def test_operator_checks_files_and_authority_before_admission(tmp_path):
    content=draft();r=records(content);registry={'reviewers':{}}
    for i,review in enumerate(r):
        registry['reviewers'][review['reviewer_id']]={'active':True,'roles':[review['role']],'authority_sha256':review['authority_evidence']['sha256']}
        for field in ['review_evidence','authority_evidence','rights_evidence']:
            (tmp_path/review[field]['path']).write_text(str(i)+field)
    assert len(verify_files(content,r,registry,tmp_path))==2
    (tmp_path/r[0]['rights_evidence']['path']).write_text('changed')
    with pytest.raises(DomainError):verify_files(content,r,registry,tmp_path)
    with pytest.raises(DomainError):verify_files(content,r,{},tmp_path)
