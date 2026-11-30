"""Synthetic controls for evaluation custody; never evidence of authentic data."""
import copy
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest
from ml import data_custody

ROOT=Path(__file__).resolve().parents[2]


def source_fixture(tmp_path):
    source={'r1':{'question':'What is velocity?','answer':'distance divided by time'}}
    (tmp_path/'source.json').write_text(json.dumps(source))
    digest=hashlib.sha256((tmp_path/'source.json').read_bytes()).hexdigest()
    receipts={'s1':{'source_id':'s1','path':'source.json','sha256':digest,'origin':'SYNTHETIC',
        'authentic':False,'rights_status':'AUTHORIZED','allowed_purposes':['evaluation','training']}}
    rows=[{'id':'r1','source_id':'s1','source_record_id':'r1','source_sha256':digest,
        'content':source['r1'],'origin':'SYNTHETIC','authentic':False,'allowed_purposes':['evaluation'],
        'question_family':'velocity','rubric_family':'velocity-rubric','source_template_family':'velocity-template',
        'rubric_revision':'a'*64,'split':'development','label_provenance':'SYNTHETIC_ORACLE'}]
    return rows,receipts


def test_data_provenance(tmp_path):
    validate=getattr(data_custody,'validate_scoring_data',None)
    assert callable(validate),'row-bound scoring data admission is absent'
    rows,receipts=source_fixture(tmp_path)
    assert validate(rows,receipts,tmp_path,purpose='evaluation')==[]
    cases={}
    missing=copy.deepcopy(rows);del missing[0]['question_family']
    cases['missing identity field']=(missing,receipts,'evaluation','DATA_IDENTITY_INVALID',2,'r1')
    noid=copy.deepcopy(rows);del noid[0]['id']
    cases['missing row id']=(noid,receipts,'evaluation','DATA_IDENTITY_INVALID',2,None)
    origin=copy.deepcopy(rows);origin[0]['origin']='AUTHENTIC'
    cases['origin mismatch']=(origin,receipts,'evaluation','ORIGIN_INVALID',2,'r1')
    authentic=copy.deepcopy(rows);authentic[0]['authentic']='false'
    cases['authentic type']=(authentic,receipts,'evaluation','ORIGIN_INVALID',2,'r1')
    empty_purpose=copy.deepcopy(rows);empty_purpose[0]['allowed_purposes']=[]
    cases['row purpose empty']=(empty_purpose,receipts,'evaluation','PURPOSE_UNAUTHORIZED',2,'r1')
    wrong_purpose=copy.deepcopy(rows);wrong_purpose[0]['allowed_purposes']=['training']
    cases['row purpose wrong']=(wrong_purpose,receipts,'evaluation','PURPOSE_UNAUTHORIZED',2,'r1')
    denied=copy.deepcopy(receipts);denied['s1']['rights_status']='DENIED'
    cases['rights denied']=(rows,denied,'evaluation','SOURCE_UNAUTHORIZED',2,'r1')
    unknown=copy.deepcopy(receipts);unknown['s1']['rights_status']='UNKNOWN'
    cases['rights unknown']=(rows,unknown,'evaluation','SOURCE_UNAUTHORIZED',2,'r1')
    changed=copy.deepcopy(rows);changed[0]['content']['answer']='unrelated replacement'
    cases['content changed']=(changed,receipts,'evaluation','SOURCE_CONTENT_MISMATCH',2,'r1')
    rowdigest=copy.deepcopy(rows);rowdigest[0]['source_sha256']='0'*64
    cases['row digest']=(rowdigest,receipts,'evaluation','SOURCE_HASH_MISMATCH',2,'r1')
    srcdigest=copy.deepcopy(receipts);srcdigest['s1']['sha256']='0'*64
    cases['source digest']=(rows,srcdigest,'evaluation','SOURCE_HASH_MISMATCH',2,'r1')
    escape=copy.deepcopy(receipts);escape['s1']['path']='../../etc/passwd'
    cases['path escape']=(rows,escape,'evaluation','DATA_PROVENANCE_INVALID',2,'r1')
    for name,(selected,sources,purpose,reason,code,identity) in cases.items():
        errors=validate(selected,sources,tmp_path,purpose=purpose)
        assert len(errors)==1,(name,errors)
        assert errors[0]['reason']==reason,(name,errors)
        assert errors[0]['exit_code']==code,(name,errors)
        assert errors[0]['row_id']==identity,(name,errors)
    assert validate(rows,receipts,tmp_path,purpose='bogus')==[{'reason':'DATA_POLICY_INVALID','exit_code':3}]
    assert validate(rows,receipts,tmp_path,purpose='evaluation',require_authentic='yes')==[
        {'reason':'DATA_POLICY_INVALID','exit_code':3}]
    training=validate(rows,receipts,tmp_path,purpose='training')
    assert len(training)==1 and training[0]['reason']=='PURPOSE_UNAUTHORIZED'
    assert validate(rows,receipts,tmp_path,purpose='evaluation',require_authentic=True)==[
        {'reason':'AUTHENTIC_EVIDENCE_REQUIRED','exit_code':4,'row_id':'r1'}]
    (tmp_path/'rows.json').write_text(json.dumps(rows));(tmp_path/'sources.json').write_text(json.dumps(receipts))
    command=[sys.executable,str(ROOT/'scripts/build_scoring_evaluation.py'),'--rows',str(tmp_path/'rows.json'),
             '--sources',str(tmp_path/'sources.json'),'--repo-root',str(tmp_path),'--check','provenance',
             '--output',str(tmp_path/'result.json')]
    process=subprocess.run(command,capture_output=True,text=True)
    assert process.returncode==0,process.stderr
    result=json.loads((tmp_path/'result.json').read_text())
    assert result['scope']=='data_admission' and result['authentic_qualified'] is False
    command[-1]=str(tmp_path/'authentic.json')
    process=subprocess.run([*command,'--require-authentic'],capture_output=True,text=True)
    assert process.returncode==4,process.stdout+process.stderr
    blocked=json.loads((tmp_path/'authentic.json').read_text())
    assert blocked['status']=='BLOCKED'
    assert blocked['errors']==[{'reason':'AUTHENTIC_EVIDENCE_REQUIRED','exit_code':4,'row_id':'r1'}]
    denied_rows=copy.deepcopy(rows);denied_rows[0]['allowed_purposes']=[]
    (tmp_path/'denied-rows.json').write_text(json.dumps(denied_rows))
    command[command.index('--rows')+1]=str(tmp_path/'denied-rows.json')
    command[-1]=str(tmp_path/'denied.json')
    process=subprocess.run(command,capture_output=True,text=True)
    assert process.returncode==2,process.stdout+process.stderr
    denied_receipt=json.loads((tmp_path/'denied.json').read_text())
    assert denied_receipt['errors']==[{'reason':'PURPOSE_UNAUTHORIZED','exit_code':2,'row_id':'r1'}]
    (tmp_path/'source.json').write_text('{}')
    command[-1]=str(tmp_path/'drift.json')
    process=subprocess.run(command,capture_output=True,text=True)
    assert process.returncode==2


def test_split_custody(tmp_path):
    from scripts import build_scoring_evaluation as build
    check=getattr(build,'validate_split_custody',None)
    assert callable(check),'cross-family split custody is absent'
    rows,_=source_fixture(tmp_path)
    second=copy.deepcopy(rows[0]);second.update(id='r2',source_record_id='r2',split='confirmation',
        question_family='photosynthesis',rubric_family='plant-rubric',source_template_family='plant-template',
        content={'question':'Which gas does photosynthesis produce?','answer':'oxygen'})
    rows.append(second)
    families={'s1:r1':'family-velocity','s1:r2':'family-photosynthesis'}
    def cust(*args,**kwargs):
        kwargs.setdefault('source_families',families)
        return check(*args,**kwargs)
    assert cust(rows)==[]
    for field in ('question_family','rubric_family','source_template_family'):
        bad=copy.deepcopy(rows);bad[1][field]=bad[0][field]
        assert any(e['reason']=='SPLIT_FAMILY_OVERLAP' for e in cust(bad))
    duplicate=copy.deepcopy(rows);duplicate[1]['content']['question']=' WHAT IS VELOCITY ? '
    assert any(e['reason']=='NORMALIZED_DUPLICATE' for e in cust(duplicate))
    near=copy.deepcopy(rows);near[0]['content']['question']='Explain how the velocity of a moving object can be calculated from its distance and time.'
    near[1]['content']['question']='Explain how the velocity of a moving object can be calculated using its distance and time.'
    assert any(e['reason']=='NEAR_DUPLICATE_REVIEW_REQUIRED' for e in cust(near))
    consumed=copy.deepcopy(rows);consumed[1]['source_sha256']='9528fd00a071ace6c2eac3c5662e96e512d1c6ffbdb78ae608ebaa22e81a3b65'
    assert any(e['reason']=='CONSUMED_REGRESSION_CORPUS' for e in cust(consumed))
    consumed[1]['split']='regression'
    assert cust(consumed)==[]
    # The splits helper refuses to invent family lineage when no registry is supplied.
    assert any(e['reason']=='SOURCE_FAMILY_REGISTRY_REQUIRED' for e in check(rows))
    # Review must bind both exact rows, the registry revision and qualified person identity.
    def digest(row):
        return hashlib.sha256(json.dumps(row,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
    split_revision='split-registry-3'
    review={'row_ids':['r1','r2'],'row_sha256':{r['id']:digest(r) for r in near},
            'reviewer_id':'fixture-human','decision':'DISTINCT_FAMILIES','rationale':'TEST_FIXTURE_ONLY',
            'registry_revision':split_revision}
    def split_registry():
        return {'revision':split_revision,'scope':['split_custody'],'reviewers':{
            'fixture-human':{'person_id':'p1','kind':'HUMAN','subject_qualified':True,'active':True,'independent':True},
            'other-human':{'person_id':'p2','kind':'HUMAN','subject_qualified':True,'active':True,'independent':True}}}
    assert cust(near,[review],split_registry())==[]
    altered=copy.deepcopy(near);altered[1]['content']['answer']='changed after review'
    rebound=copy.deepcopy(review);rebound['row_sha256']={r['id']:digest(r) for r in altered}
    assert cust(altered,[rebound],split_registry())==[]
    assert any(e['reason']=='REVIEW_BINDING_MISMATCH' for e in cust(altered,[review],split_registry()))
    changed_decision=copy.deepcopy(review);changed_decision['decision']='SAME_FAMILY'
    assert any(e['reason']=='NEAR_DUPLICATE_REVIEW_REQUIRED' for e in cust(near,[changed_decision],split_registry()))
    unknown_review=copy.deepcopy(review);unknown_review['reviewer_id']='ghost'
    assert any(e['reason']=='REVIEWER_UNKNOWN' and e['exit_code']==4 for e in cust(near,[unknown_review],split_registry()))
    stale_review=copy.deepcopy(review);stale_review['registry_revision']='split-registry-2'
    assert any(e['reason']=='REVIEWER_REGISTRY_REVISION_MISMATCH' for e in cust(near,[stale_review],split_registry()))
    no_revision={'fixture-human':{'person_id':'p1','kind':'HUMAN','subject_qualified':True,'active':True,'independent':True}}
    assert any(e['reason']=='REVIEWER_REGISTRY_REVISION_MISSING' and e['exit_code']==4
               for e in cust(near,[review],no_revision))
    inactive=split_registry();inactive['reviewers']['fixture-human']['active']=False
    assert any(e['reason']=='REVIEWER_INACTIVE' for e in cust(near,[review],inactive))
    machine=split_registry();machine['reviewers']['fixture-human']['kind']='MACHINE'
    assert any(e['reason']=='REVIEWER_NOT_HUMAN' for e in cust(near,[review],machine))
    nonindependent=split_registry();nonindependent['reviewers']['fixture-human']['independent']=False
    assert any(e['reason']=='REVIEWER_NOT_INDEPENDENT' for e in cust(near,[review],nonindependent))
    expired=split_registry();expired['expires_at']='2020-01-01T00:00:00Z'
    assert any(e['reason']=='REVIEWER_REGISTRY_EXPIRED' and e['exit_code']==4 for e in cust(near,[review],expired))
    out_scope=split_registry();out_scope['scope']=['human_annotation']
    assert any(e['reason']=='REVIEWER_REGISTRY_OUT_OF_SCOPE' and e['exit_code']==4 for e in cust(near,[review],out_scope))
    duplicate_review=copy.deepcopy(review);duplicate_review['reviewer_id']='other-human'
    alias_registry=split_registry();alias_registry['reviewers']['other-human']['person_id']='p1'
    assert any(e['reason']=='REVIEWER_IDENTITY_DUPLICATE' for e in cust(near,[review,duplicate_review],alias_registry))
    author_near=copy.deepcopy(near)
    author_near[0]['author_id']='fixture-human';author_near[1]['author_id']='fixture-human'
    author_review=copy.deepcopy(review);author_review['row_sha256']={r['id']:digest(r) for r in author_near}
    assert any(e['reason']=='REVIEWER_AUTHOR_CONFLICT' for e in cust(author_near,[author_review],split_registry()))
    # Canonical source-family lineage cannot be defeated by renamed IDs, renamed
    # labels or a paraphrase below the similarity threshold.
    repackaged=copy.deepcopy(rows)
    repackaged[0].update(id='x1',source_record_id='x1',question_family='velocity-renamed',
                         rubric_family='velocity-rubric-renamed',source_template_family='velocity-template-renamed')
    repackaged[1].update(id='x2',source_record_id='x2',question_family='oxygen-renamed',
                         rubric_family='plant-rubric-renamed',source_template_family='plant-template-renamed')
    repackaged[0]['content']['question']='Describe how speed is obtained from distance and time.'
    repackaged[1]['content']['question']='Which substance do plants release when they make food?'
    from difflib import SequenceMatcher
    assert SequenceMatcher(None,repackaged[0]['content']['question'].lower(),
                           repackaged[1]['content']['question'].lower()).ratio()<0.9
    shared={'s1:x1':'lineage-velocity','s1:x2':'lineage-velocity'}
    assert any(e['reason']=='SPLIT_FAMILY_OVERLAP' and e.get('field')=='canonical_family'
               for e in check(repackaged,source_families=shared))
    assert any(e['reason']=='SOURCE_FAMILY_UNBOUND' and e['exit_code']==4
               for e in check(repackaged,source_families={'s1:x1':'lineage-velocity'}))
    distinct={'s1:r1':'lineage-velocity','s1:r2':'lineage-photosynthesis'}
    assert check(rows,source_families=distinct)==[]
    assert any(e['reason']=='SOURCE_FAMILY_UNBOUND' and e['exit_code']==4
               for e in check(rows,source_families={'s1:r1':'lineage-velocity'}))
    # Exercise the source-bound CLI, not only the pairwise helper.
    source={r['source_record_id']:r['content'] for r in rows}
    (tmp_path/'source.json').write_text(json.dumps(source))
    source_sha=hashlib.sha256((tmp_path/'source.json').read_bytes()).hexdigest()
    for row in rows:row['source_sha256']=source_sha
    receipts={'s1':{'source_id':'s1','path':'source.json','sha256':source_sha,'origin':'SYNTHETIC',
        'authentic':False,'rights_status':'AUTHORIZED','allowed_purposes':['evaluation']}}
    (tmp_path/'sources.json').write_text(json.dumps(receipts))
    (tmp_path/'rows.json').write_text(json.dumps(rows))
    (tmp_path/'families.json').write_text(json.dumps(distinct))
    command=[sys.executable,str(ROOT/'scripts/build_scoring_evaluation.py'),'--rows',str(tmp_path/'rows.json'),
        '--sources',str(tmp_path/'sources.json'),'--repo-root',str(tmp_path),'--check','splits',
        '--source-families',str(tmp_path/'families.json'),
        '--output',str(tmp_path/'splits.json')]
    process=subprocess.run(command,capture_output=True,text=True)
    assert process.returncode==0,process.stdout+process.stderr
    verdict=json.loads((tmp_path/'splits.json').read_text())
    assert verdict['scope']=='split_custody'
    assert set(verdict['split_receipt'])=={'s1:r1','s1:r2'}
    assert verdict['source_family_registry_sha256']==hashlib.sha256((tmp_path/'families.json').read_bytes()).hexdigest()
    rows[1]['rubric_family']=rows[0]['rubric_family']
    (tmp_path/'rows.json').write_text(json.dumps(rows))
    command[-1]=str(tmp_path/'overlap.json')
    process=subprocess.run(command,capture_output=True,text=True)
    assert process.returncode==2
    assert any(e['reason']=='SPLIT_FAMILY_OVERLAP' for e in json.loads(process.stdout)['errors'])


def test_human_annotation(tmp_path):
    from scripts import build_scoring_evaluation as build
    check=getattr(build,'validate_human_annotation',None)
    assert callable(check),'independent human annotation gate is absent'
    rows,_=source_fixture(tmp_path)
    rows[0].update(origin='AUTHENTIC',authentic=True,author_id='author-1')
    row=rows[0]
    row['content']['allowed_ticks']={'c1':[0,50,100]}
    revision='registry-7'
    def row_digest(target):
        return hashlib.sha256(json.dumps(target,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
    def registry():
        return {'revision':revision,'scope':['human_annotation'],'reviewers':{
            'a':{'person_id':'p1','kind':'HUMAN','subject_qualified':True,'active':True,'independent':True},
            'b':{'person_id':'p2','kind':'HUMAN','subject_qualified':True,'active':True,'independent':True},
            'judge':{'person_id':'p3','kind':'HUMAN','subject_qualified':True,'active':True,'independent':True}}}
    def rating_digest(reviewer_id,row_sha,ticks):
        return hashlib.sha256(json.dumps({'reviewer_id':reviewer_id,'row_sha256':row_sha,
            'rubric_revision':row['rubric_revision'],'ticks':ticks},sort_keys=True,
            separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
    def build_annotation():
        row_sha=row_digest(row)
        reviews=[]
        for reviewer_id,ticks in [('a',50),('b',100)]:
            payload={'c1':ticks}
            reviews.append({'reviewer_id':reviewer_id,'row_sha256':row_sha,
                'rubric_revision':row['rubric_revision'],'registry_revision':revision,'ticks':payload,
                'blind_commit_at':'2026-09-01T00:00:00Z','model_reveal_at':'2026-09-02T00:00:00Z',
                'blind_commit_receipt':f'commit-{reviewer_id}','model_reveal_receipt':f'reveal-{reviewer_id}',
                'rating_sha256':rating_digest(reviewer_id,row_sha,payload)})
        judge={'reviewer_id':'judge','row_sha256':row_sha,'rubric_revision':row['rubric_revision'],
               'registry_revision':revision,'ticks':{'c1':50},'reason':'TEST_FIXTURE_ONLY',
               'reviewed_at':'2026-09-03T00:00:00Z'}
        return {'r1':{'reviews':reviews,'adjudication':judge,'allowed_ticks':{'c1':[0,50,100]}}}
    def build_events(annotation):
        events={}
        for review in annotation['r1']['reviews']:
            for kind,sequence in (('COMMIT',1),('REVEAL',2)):
                events[f'{kind.lower()}-{review["reviewer_id"]}']={
                    'event_type':kind,'reviewer_id':review['reviewer_id'],
                    'row_sha256':review['row_sha256'],'rubric_revision':review['rubric_revision'],
                    'rating_sha256':review['rating_sha256'],'registry_revision':revision,'sequence':sequence}
        return events
    annotation=build_annotation();events=build_events(annotation)
    errors,agreement=check(rows,annotation,registry(),events)
    assert errors==[]
    assert agreement['double_reviewed_rows']==1 and agreement['criterion_pairs']==1
    assert agreement['exact_agreements']==0 and agreement['exact_agreement_rate']==0.0
    assert agreement['agreement_basis']=='pre_adjudication_initial_ratings'
    assert len(agreement['review_inventory'])==1
    inventory=agreement['review_inventory'][0]
    assert [entry['reviewer_id'] for entry in inventory['reviewers']]==['a','b']
    assert [entry['ticks']['c1'] for entry in inventory['reviewers']]==[50,100]
    assert inventory['adjudication']['ticks']=={'c1':50}
    cases={}
    conflicted=copy.deepcopy(rows);conflicted[0]['author_id']='a'
    original_author=row['author_id'];row['author_id']='a'
    conflicted_annotation=build_annotation();conflicted_events=build_events(conflicted_annotation)
    row['author_id']=original_author
    cases['author conflict']=(conflicted,conflicted_annotation,registry(),conflicted_events,'REVIEWER_AUTHOR_CONFLICT')
    row['author_id']='ghost'
    ghost_rows=copy.deepcopy(rows)
    ghost_annotation=build_annotation();ghost_events=build_events(ghost_annotation)
    row['author_id']=original_author
    alias_author=registry()
    alias_author['reviewers']['ghost']={'person_id':'p1','kind':'HUMAN','subject_qualified':True,
                                        'active':True,'independent':True}
    cases['author alias same person']=(ghost_rows,ghost_annotation,alias_author,ghost_events,'REVIEWER_AUTHOR_CONFLICT')
    inactive=registry();inactive['reviewers']['a']['active']=False
    cases['inactive']=(rows,annotation,inactive,events,'REVIEWER_INACTIVE')
    nonindependent=registry();nonindependent['reviewers']['a']['independent']=False
    cases['non-independent']=(rows,annotation,nonindependent,events,'REVIEWER_NOT_INDEPENDENT')
    machine=registry();machine['reviewers']['a']['kind']='MACHINE'
    cases['machine reviewer']=(rows,annotation,machine,events,'REVIEWER_NOT_HUMAN')
    alias=registry();alias['reviewers']['b']['person_id']='p1'
    cases['duplicate person alias']=(rows,annotation,alias,events,'REVIEWER_IDENTITY_DUPLICATE')
    expired=registry();expired['expires_at']='2020-01-01T00:00:00Z'
    cases['expired registry']=(rows,annotation,expired,events,'REVIEWER_REGISTRY_EXPIRED')
    out_of_scope=registry();out_of_scope['scope']=['other']
    cases['out-of-scope registry']=(rows,annotation,out_of_scope,events,'REVIEWER_REGISTRY_OUT_OF_SCOPE')
    stale=copy.deepcopy(annotation);stale['r1']['reviews'][0]['registry_revision']='registry-6'
    cases['stale registry revision']=(rows,stale,registry(),events,'REVIEWER_REGISTRY_REVISION_MISMATCH')
    missing_receipt=copy.deepcopy(annotation);del missing_receipt['r1']['reviews'][0]['blind_commit_receipt']
    cases['missing blind receipt']=(rows,missing_receipt,registry(),events,'BLIND_RECEIPT_MISSING')
    bad_order=build_events(annotation)
    bad_order['commit-a']['sequence']=2;bad_order['reveal-a']['sequence']=1
    cases['reveal before commit']=(rows,annotation,registry(),bad_order,'BLIND_ORDER_INVALID')
    forged_digest=copy.deepcopy(annotation);forged_digest['r1']['reviews'][0]['rating_sha256']='0'*64
    cases['forged rating digest']=(rows,forged_digest,registry(),events,'RATING_DIGEST_MISMATCH')
    adjudicator_reviewer=copy.deepcopy(annotation);adjudicator_reviewer['r1']['adjudication']['reviewer_id']='a'
    cases['reviewer also adjudicator']=(rows,adjudicator_reviewer,registry(),events,'ADJUDICATOR_IS_REVIEWER')
    alias_adjudicator=registry();alias_adjudicator['reviewers']['judge']['person_id']='p1'
    cases['adjudicator person alias']=(rows,annotation,alias_adjudicator,events,'ADJUDICATOR_IS_REVIEWER')
    author_adjudicator=copy.deepcopy(annotation);author_adjudicator['r1']['adjudication']['reviewer_id']='author-1'
    cases['author as adjudicator']=(rows,author_adjudicator,registry(),events,'REVIEWER_AUTHOR_CONFLICT')
    changed_row=copy.deepcopy(rows);changed_row[0]['content']['answer']='changed after review'
    cases['changed row']=(changed_row,annotation,registry(),events,'REVIEW_BINDING_MISMATCH')
    bool_tick=copy.deepcopy(annotation);bool_tick['r1']['reviews'][0]['ticks']['c1']=True
    cases['bool tick']=(rows,bool_tick,registry(),events,'RATING_TICKS_INVALID')
    missing_adjudication=copy.deepcopy(annotation);del missing_adjudication['r1']['adjudication']
    cases['missing adjudication']=(rows,missing_adjudication,registry(),events,'ANNOTATION_INVENTORY_MISMATCH')
    extra_inventory=copy.deepcopy(annotation);extra_inventory['r1']['notes']='extra'
    cases['extra annotation inventory']=(rows,extra_inventory,registry(),events,'ANNOTATION_INVENTORY_MISMATCH')
    for name,(selected,doc,actors,authority_events,reason) in cases.items():
        selected_errors,_=check(selected,doc,actors,authority_events)
        assert selected_errors and selected_errors[0]['reason']==reason,(name,selected_errors)
        selected_errors,_=check(selected,doc,actors,{})
        assert selected_errors,name
    selected=copy.deepcopy(rows);selected[0].update(origin='SYNTHETIC',authentic=False)
    assert check(selected,annotation,registry(),events)[0][0]['reason']=='AUTHENTIC_EVIDENCE_REQUIRED'
    # Authentic identities here are explicit test records, never real reviewers.
    source={'r1':rows[0]['content']}
    (tmp_path/'source.json').write_text(json.dumps(source))
    source_sha=hashlib.sha256((tmp_path/'source.json').read_bytes()).hexdigest()
    rows[0]['source_sha256']=source_sha
    row_sha=row_digest(rows[0])
    for review in annotation['r1']['reviews']:
        review['row_sha256']=row_sha
        review['rating_sha256']=rating_digest(review['reviewer_id'],row_sha,review['ticks'])
    annotation['r1']['adjudication']['row_sha256']=row_sha
    events=build_events(annotation)
    receipts={'s1':{'source_id':'s1','path':'source.json','sha256':source_sha,'origin':'AUTHENTIC',
        'authentic':True,'rights_status':'AUTHORIZED','allowed_purposes':['evaluation']}}
    for name,document in [('rows',rows),('sources',receipts),('annotations',annotation),
                          ('reviewers',registry()),('events',events)]:
        (tmp_path/(name+'.json')).write_text(json.dumps(document))
    command=[sys.executable,str(ROOT/'scripts/build_scoring_evaluation.py'),'--rows',str(tmp_path/'rows.json'),
        '--sources',str(tmp_path/'sources.json'),'--repo-root',str(tmp_path),'--check','annotation',
        '--annotations',str(tmp_path/'annotations.json'),'--reviewers',str(tmp_path/'reviewers.json'),
        '--authority-events',str(tmp_path/'events.json'),
        '--output',str(tmp_path/'annotation-verdict.json')]
    process=subprocess.run(command,capture_output=True,text=True)
    assert process.returncode==0,process.stdout+process.stderr
    verdict=json.loads(process.stdout)
    assert verdict['annotation_validated'] is True and verdict['authentic_qualified'] is False
    bad_registry=registry();bad_registry['reviewers']['a']['active']=False
    (tmp_path/'reviewers.json').write_text(json.dumps(bad_registry))
    command[-1]=str(tmp_path/'inactive-verdict.json')
    process=subprocess.run(command,capture_output=True,text=True)
    assert process.returncode==2
    assert json.loads(process.stdout)['annotation_validated'] is False


def test_human_annotation_agreement_denominator(tmp_path):
    from scripts import build_scoring_evaluation as build
    check=build.validate_human_annotation
    rows,_=source_fixture(tmp_path)
    rows[0].update(origin='AUTHENTIC',authentic=True,author_id='author-1',
                   content={'question':'q','answer':'a','allowed_ticks':{'c1':[0,50,100],'c2':[0,100]}})
    row=rows[0]
    revision='registry-9'
    def row_digest(target):
        return hashlib.sha256(json.dumps(target,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
    def registry():
        return {'revision':revision,'scope':['human_annotation'],'reviewers':{
            'a':{'person_id':'p1','kind':'HUMAN','subject_qualified':True,'active':True,'independent':True},
            'b':{'person_id':'p2','kind':'HUMAN','subject_qualified':True,'active':True,'independent':True},
            'judge':{'person_id':'p3','kind':'HUMAN','subject_qualified':True,'active':True,'independent':True}}}
    def rating_digest(reviewer_id,row_sha,ticks):
        return hashlib.sha256(json.dumps({'reviewer_id':reviewer_id,'row_sha256':row_sha,
            'rubric_revision':row['rubric_revision'],'ticks':ticks},sort_keys=True,
            separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
    def build_annotation():
        row_sha=row_digest(row)
        reviews=[]
        for reviewer_id,ticks in [('a',{'c1':50,'c2':0}),('b',{'c1':100,'c2':0})]:
            reviews.append({'reviewer_id':reviewer_id,'row_sha256':row_sha,
                'rubric_revision':row['rubric_revision'],'registry_revision':revision,'ticks':ticks,
                'blind_commit_at':'2026-09-01T00:00:00Z','model_reveal_at':'2026-09-02T00:00:00Z',
                'blind_commit_receipt':f'commit-{reviewer_id}','model_reveal_receipt':f'reveal-{reviewer_id}',
                'rating_sha256':rating_digest(reviewer_id,row_sha,ticks)})
        judge={'reviewer_id':'judge','row_sha256':row_sha,'rubric_revision':row['rubric_revision'],
               'registry_revision':revision,'ticks':{'c1':50,'c2':0},'reason':'TEST_FIXTURE_ONLY',
               'reviewed_at':'2026-09-03T00:00:00Z'}
        return {'r1':{'reviews':reviews,'adjudication':judge,'allowed_ticks':{'c1':[0,50,100],'c2':[0,100]}}}
    def build_events(annotation):
        events={}
        for review in annotation['r1']['reviews']:
            for kind,sequence in (('COMMIT',1),('REVEAL',2)):
                events[f'{kind.lower()}-{review["reviewer_id"]}']={'event_type':kind,
                    'reviewer_id':review['reviewer_id'],'row_sha256':review['row_sha256'],
                    'rubric_revision':review['rubric_revision'],'rating_sha256':review['rating_sha256'],
                    'registry_revision':revision,'sequence':sequence}
        return events
    annotation=build_annotation();events=build_events(annotation)
    errors,agreement=check(rows,annotation,registry(),events)
    assert errors==[]
    assert agreement['double_reviewed_rows']==1
    assert agreement['criterion_pairs']==2
    assert agreement['exact_agreements']==1
    assert agreement['exact_agreement_rate']==0.5
    assert agreement['review_inventory'][0]['reviewers'][0]['ticks']=={'c1':50,'c2':0}
    assert agreement['review_inventory'][0]['reviewers'][1]['ticks']=={'c1':100,'c2':0}
    assert agreement['review_inventory'][0]['adjudication']['ticks']=={'c1':50,'c2':0}
    second=copy.deepcopy(row);second['id']='r2';second['author_id']='author-2'
    rows.append(second)
    invalid_annotation=copy.deepcopy(annotation)
    invalid_annotation['r2']={'reviews':[dict(review) for review in annotation['r1']['reviews']],
                              'adjudication':dict(annotation['r1']['adjudication']),
                              'allowed_ticks':{'c1':[0,50,100],'c2':[0,100]}}
    invalid_annotation['r2']['reviews'][0]['ticks']={'c1':999,'c2':0}
    invalid_annotation['r2']['reviews'][0]['rating_sha256']=rating_digest(
        'a',row_digest(second),{'c1':999,'c2':0})
    invalid_errors,invalid_agreement=check(rows,invalid_annotation,registry(),events)
    assert any(error['reason']=='RATING_TICKS_INVALID' and error.get('row_id')=='r2'
               for error in invalid_errors),invalid_errors
    assert invalid_agreement['double_reviewed_rows']==1
    assert invalid_agreement['criterion_pairs']==2


def _open_case(index,gold_ticks):
    criteria=[];gold=[]
    for position,value in enumerate(gold_ticks,start=1):
        criterion_id=f'c{position}'
        allowed=[0,100] if value in (0,100) else [0,50,100]
        criteria.append({'id':criterion_id,'name':f'n{index}-{criterion_id}','description':'open development',
                         'target':f'target-{index}-{criterion_id}','max_points':1.0,
                         'allowed_tick_values':allowed,'evaluator_kind':'EXACT_MATCH'})
        gold.append({'criterion_id':criterion_id,'awarded_ticks':value,'justification':''})
    rubric={'rubric_id':f'open-{index}','tick_scale':100,'total_max_score':float(len(criteria)),
            'criteria':criteria}
    return {'id':f'open-{index}','question':f'question {index}','answer':f'answer {index}',
            'tags':['open_development'],'rubric':rubric,
            'ground_truth':{'criteria':gold,'total_points':0.0,
                            'total_ticks':sum(item['awarded_ticks'] for item in gold)}}


def _family_mapping(cases,family_count=None):
    count=family_count or len(cases)
    return {case['id']:f'family-{index%count}' for index,case in enumerate(cases)}


def _authenticated_pair(base,corpus_rows,families,name='pair',split_files=None):
    from tests.integration.test_execution_receipts import runtime_dossier
    from scripts.compare_scoring_candidates import lock_comparison
    from khtn.governance.scoring_execution import sha
    workspace=base/name
    workspace.mkdir(parents=True,exist_ok=True)
    root,anchor=runtime_dossier(workspace,corpus_rows=corpus_rows)
    candidate=json.loads((root/'candidate-inputs.json').read_text())
    baseline=dict(candidate);baseline['label']='synthetic-baseline'
    (root/'baseline-inputs.json').write_text(json.dumps(baseline))
    approval=json.loads(anchor.read_text())
    approval['bindings']['baseline_inputs']['sha256']=sha(root/'baseline-inputs.json')
    anchor.write_text(json.dumps(approval))
    family_path=root/'family-manifest.json'
    family_path.write_text(json.dumps(families,sort_keys=True))
    protocol={'schema_version':'scoring-comparison-v2','primary_claim':'partial_credit_improvement',
              'bootstrap_resamples':10000,'seed':20260912,'cluster':'question_family','weighting':'criterion',
              'minimum_responses':600,'minimum_families':60,'minimum_zero':150,'minimum_partial':150,
              'max_interval_width':0.1,'locked_at':'2026-09-01T00:00:00Z',
              'confirmation_sealed_at':'2026-08-30T00:00:00Z','candidate_selected_at':'2026-09-02T00:00:00Z',
              'results_started_at':'2026-09-03T00:00:00Z','confirmation_use_count':1,
              'execution_paths':['deterministic'],'comparison_path':'deterministic',
              'policy_anchor_sha256':sha(anchor),'question_family_manifest_sha256':sha(family_path)}
    protocol_path=root/'comparison-protocol.json'
    protocol_path.write_text(json.dumps(protocol))
    files={'protocol':protocol_path,'confirmation':root/'corpus.jsonl',
           'baseline':root/'baseline-inputs.json','candidate':root/'candidate-inputs.json'}
    if split_files:
        files.update(split_files)
    lock=root/'comparison-lock.json'
    lock_comparison(files,lock)
    custody=workspace/'custody'
    pair_dir=root/'paired'
    command=[sys.executable,str(ROOT/'scripts/run_scoring_comparison.py'),
             '--lock',str(lock),'--expected-lock-sha256',sha(lock),'--anchor',str(anchor),
             '--custody',str(custody),'--output',str(pair_dir)]
    process=subprocess.run(command,capture_output=True,text=True,timeout=180)
    assert process.returncode==0,process.stdout+process.stderr
    return {'root':root,'anchor':anchor,'lock':lock,'protocol':protocol_path,
            'protocol_record':protocol,'pair_dir':pair_dir,'family':family_path,
            'families':families,'custody':custody}


def _run_protocol(module,pair,claim=None,family=None,pair_file=None,output=None,anchor=None,
                  force_no_family=False):
    selected_family=None if force_no_family else (family if family is not None else pair['family'])
    return module.statistical_protocol(pair['lock'],
        claim if claim is not None else pair['pair_dir']/'claim.json',
        pair_file if pair_file is not None else pair['pair_dir']/'paired-execution.json',
        anchor if anchor is not None else pair['anchor'],
        family_manifest=selected_family,output=output)


def _resign(pair,protocol=None,claim_extra=None):
    from khtn.governance.scoring_execution import sha
    lock_path=Path(pair['lock']);pair_path=pair['pair_dir']/'paired-execution.json'
    claim_path=pair['pair_dir']/'claim.json'
    lock=json.loads(lock_path.read_text())
    if protocol is not None:
        Path(pair['protocol']).write_text(json.dumps(protocol))
        lock['bindings']['protocol']['sha256']=sha(Path(pair['protocol']))
    lock_path.write_text(json.dumps(lock))
    lock_sha=sha(lock_path)
    claim=json.loads(claim_path.read_text())
    if claim_extra:
        claim.update(claim_extra)
    claim['lock_sha256']=lock_sha
    claim_path.write_text(json.dumps(claim))
    pair_doc=json.loads(pair_path.read_text())
    pair_doc['lock_sha256']=lock_sha
    pair_doc['claim_sha256']=sha(claim_path)
    pair_path.write_text(json.dumps(pair_doc))
    return pair_doc


def _resign_result(pair,role,mutate,path='deterministic'):
    from khtn.governance.scoring_execution import sha
    pair_path=pair['pair_dir']/'paired-execution.json'
    pair_doc=json.loads(pair_path.read_text())
    result_path=pair['pair_dir']/role/path/'result.json'
    result=json.loads(result_path.read_text())
    mutate(result)
    result_path.write_text(json.dumps(result))
    receipt_path=pair['pair_dir']/role/path/'receipt.json'
    receipt=json.loads(receipt_path.read_text())
    receipt['result_sha256']=sha(result_path)
    receipt_path.write_text(json.dumps(receipt))
    summary_path=pair['pair_dir']/role/'summary.json'
    summary=json.loads(summary_path.read_text())
    summary['paths'][path]['receipt_sha256']=sha(receipt_path)
    summary_path.write_text(json.dumps(summary))
    pair_doc['runs'][role][path]['result_sha256']=sha(result_path)
    pair_doc['runs'][role][path]['receipt_sha256']=sha(receipt_path)
    pair_path.write_text(json.dumps(pair_doc))


def _rejected(receipt,name,reason):
    assert receipt['status']=='INELIGIBLE',(name,receipt.get('status'))
    assert receipt['reason']==reason,(name,receipt.get('reason'),reason)
    assert receipt['execution_authenticated'] is False,(name,receipt.get('execution_authenticated'))
    assert receipt['superiority_claim'] is False,name
    assert receipt['serving_authorized'] is False,name


def test_statistical_protocol(tmp_path):
    import importlib.util
    path=ROOT/'scripts/compare_scoring_candidates.py'
    assert path.is_file(),'prospective paired comparison evaluator is absent'
    spec=importlib.util.spec_from_file_location('scoring_comparison',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    protocol={'schema_version':'scoring-comparison-v2','primary_claim':'partial_credit_improvement',
        'bootstrap_resamples':10000,'seed':20260912,'cluster':'question_family',
        'weighting':'criterion','minimum_responses':600,'minimum_families':60,
        'minimum_zero':150,'minimum_partial':150,'max_interval_width':0.1,
        'locked_at':'2026-09-01T00:00:00Z','confirmation_sealed_at':'2026-08-30T00:00:00Z',
        'candidate_selected_at':'2026-09-02T00:00:00Z','results_started_at':'2026-09-03T00:00:00Z',
        'confirmation_use_count':1}
    rows=[]
    for i in range(600):
        gold=0 if i%4==0 else 50 if i%4==1 else 100
        rows.append({'id':f'r{i}','criterion_id':'c1','question_family':f'f{i//10}',
            'gold_ticks':gold,'max_ticks':100,'predicted_ticks':gold,'abstained':False})
    baseline=copy.deepcopy(rows)
    for row in baseline:
        if row['gold_ticks']==50:row['predicted_ticks']=0
    outcome=module.compare(protocol,baseline,rows)
    assert outcome['status']=='ELIGIBLE'
    assert outcome['partial_delta_ci95'][1]<0
    assert outcome['partial_relative_reduction']==1
    assert outcome==module.compare(protocol,baseline,rows)
    for key,value in [('primary_claim','overall_superiority'),('bootstrap_resamples',100),
                      ('confirmation_use_count',2),('locked_at','2026-09-04T00:00:00Z')]:
        bad=copy.deepcopy(protocol);bad[key]=value
        assert module.compare(bad,baseline,rows)['status']=='INELIGIBLE'
    assert module.compare(protocol,baseline,rows[:-1])['status']=='INELIGIBLE'
    assert module.compare(protocol,baseline[:10],rows[:10])['status']=='INCONCLUSIVE'
    # Many criteria in a few responses cannot manufacture the response floor.
    expanded=[]
    for i in range(600):
        gold=0 if i%10==0 else 50 if i%10==1 else 100
        for criterion in range(3):
            expanded.append({'id':f'r{i}','criterion_id':f'c{criterion}',
                'question_family':f'f{i//10}','gold_ticks':gold,'max_ticks':100,
                'predicted_ticks':gold,'abstained':False})
    outcome=module.compare(protocol,expanded,expanded)
    assert outcome['status']=='INCONCLUSIVE', '60 responses counted as 180 independent observations'
    assert outcome['reason']=='INSUFFICIENT_SAMPLE'
    # The same floor must reject source files at the public arithmetic boundary.
    for name,value in [('protocol',protocol),('baseline',expanded),('candidate',expanded)]:
        (tmp_path/(name+'.json')).write_text(json.dumps(value))
    command=[sys.executable,str(path),'--protocol',str(tmp_path/'protocol.json'),
        '--baseline',str(tmp_path/'baseline.json'),'--candidate',str(tmp_path/'candidate.json'),
        '--output',str(tmp_path/'insufficient.json')]
    process=subprocess.run(command,capture_output=True,text=True)
    assert process.returncode==4,process.stdout+process.stderr
    receipt=json.loads((tmp_path/'insufficient.json').read_text())
    assert receipt['reason']=='INSUFFICIENT_SAMPLE'
    assert receipt['execution_authenticated'] is False and receipt['superiority_claim'] is False
    for name,value in [('baseline',baseline),('candidate',rows)]:
        (tmp_path/(name+'.json')).write_text(json.dumps(value))
    command[-1]=str(tmp_path/'eligible.json')
    process=subprocess.run(command,capture_output=True,text=True)
    assert process.returncode==0,process.stdout+process.stderr
    receipt=json.loads((tmp_path/'eligible.json').read_text())
    assert receipt['status']=='ELIGIBLE' and receipt['scope']=='comparison_arithmetic'
    assert receipt['execution_authenticated'] is False and receipt['superiority_claim'] is False
    # A zero criterion in an otherwise correct response is partial, not zero-credit.
    mixed=copy.deepcopy(rows)
    for row in rows:
        sibling=copy.deepcopy(row);sibling.update(criterion_id='c2',gold_ticks=100,predicted_ticks=100)
        mixed.append(sibling)
    outcome=module.compare(protocol,mixed,mixed)
    assert outcome['status']=='INCONCLUSIVE'
    assert outcome['reason']=='INSUFFICIENT_SAMPLE'
    # Authenticated executed-result path: open development fixture only, never R6.
    protocol_fn=getattr(module,'statistical_protocol',None)
    assert callable(protocol_fn),'executed-result statistical protocol binding is absent'
    normalize=getattr(module,'_normalize_records',None)
    assert callable(normalize),'explicit case_id to id normalization is absent'
    from khtn.governance.scoring_metrics import read_inventory
    benchmark=ROOT/'tests/fixtures/scoring/scoring_benchmark_v1.jsonl'
    open_cases=[json.loads(line) for line in benchmark.read_text().splitlines() if line.strip()]
    families=json.loads((ROOT/'tests/fixtures/scoring/scoring_benchmark_v1.families.json').read_text())
    assert set(families)=={case['id'] for case in open_cases}
    control=_authenticated_pair(tmp_path,open_cases,families,name='control')
    control_receipt=_run_protocol(module,control,output=tmp_path/'control-receipt.json')
    assert control_receipt['execution_authenticated'] is True
    assert control_receipt['status']=='INCONCLUSIVE'
    assert control_receipt['reason']=='INSUFFICIENT_SAMPLE'
    assert control_receipt['superiority_claim'] is False and control_receipt['serving_authorized'] is False
    assert control_receipt['execution_paths']==['deterministic']
    assert control_receipt['comparison_path']=='deterministic'
    assert control_receipt['normalized_record_counts']=={'baseline':87,'candidate':87}
    assert (tmp_path/'control-receipt.json').is_file()
    inventory=read_inventory(control['root']/'corpus.jsonl')
    crafted_case=inventory['cases'][0]['case_id']
    crafted_criterion=inventory['criteria'][0]['criterion_id']
    normalized=normalize({'prediction_records':[{'case_id':crafted_case,'criterion_id':crafted_criterion,
        'predicted_ticks':None,'abstained':True}]},inventory,{crafted_case:'open-family'})[0]
    assert set(normalized)=={'id','criterion_id','question_family','gold_ticks','max_ticks',
                             'predicted_ticks','abstained'}
    assert normalized['id']==crafted_case and normalized['predicted_ticks'] is None
    assert normalized['abstained'] is True
    small_cases=[_open_case(0,[50]),_open_case(1,[0]),_open_case(2,[0,100])]
    small_families=_family_mapping(small_cases,family_count=3)
    reason_matrix=[]
    digest_pair=_authenticated_pair(tmp_path,small_cases,small_families,name='digest')
    result_path=digest_pair['pair_dir']/'baseline/deterministic/result.json'
    original_result=result_path.read_bytes()
    result_path.write_bytes(original_result+b' ')
    reason_matrix.append(('changed result after worker exit',
        _run_protocol(module,digest_pair),'EXECUTION_ENTRY_INVALID'))
    result_path.write_bytes(original_result)
    receipt_path=digest_pair['pair_dir']/'baseline/deterministic/receipt.json'
    original_receipt=receipt_path.read_bytes()
    receipt_path.write_bytes(original_receipt+b' ')
    reason_matrix.append(('wrong receipt digest',
        _run_protocol(module,digest_pair),'EXECUTION_ENTRY_INVALID'))
    receipt_path.write_bytes(original_receipt)
    candidate_manifest=digest_pair['root']/'candidate-inputs.json'
    original_candidate=candidate_manifest.read_bytes()
    candidate_manifest.write_bytes(original_candidate+b' ')
    reason_matrix.append(('changed candidate after lock',
        _run_protocol(module,digest_pair),'COMPARISON_INPUT_DRIFT'))
    candidate_manifest.write_bytes(original_candidate)
    baseline_manifest=digest_pair['root']/'baseline-inputs.json'
    original_baseline=baseline_manifest.read_bytes()
    baseline_manifest.write_bytes(original_baseline+b' ')
    reason_matrix.append(('stale refrozen manifest',
        _run_protocol(module,digest_pair),'COMPARISON_INPUT_DRIFT'))
    baseline_manifest.write_bytes(original_baseline)
    reason_matrix.append(('missing claim record',
        _run_protocol(module,digest_pair,claim=digest_pair['root']/'absent-claim.json'),'CLAIM_MISSING'))
    wrong_claim=digest_pair['root']/'wrong-claim.json'
    wrong_claim.write_text(json.dumps({'schema_version':'scoring-confirmation-use-v3','state':'CLAIMED'}))
    reason_matrix.append(('wrong claim record',
        _run_protocol(module,digest_pair,claim=wrong_claim),'CLAIM_DIGEST_MISMATCH'))
    wrong_anchor=digest_pair['root']/'wrong-anchor.json'
    wrong_anchor.write_text(json.dumps({'anchor_id':'wrong'}))
    reason_matrix.append(('wrong anchor',_run_protocol(module,digest_pair,anchor=wrong_anchor),'ANCHOR_MISMATCH'))
    hash_pair=_authenticated_pair(tmp_path,small_cases,small_families,name='pair-hash')
    hash_path=hash_pair['pair_dir']/'paired-execution.json'
    hash_document=json.loads(hash_path.read_text())
    stored_result=hash_document['runs']['baseline']['deterministic']['result_sha256']
    hash_document['runs']['baseline']['deterministic']['result_sha256']='0'*64
    hash_path.write_text(json.dumps(hash_document))
    reason_matrix.append(('result digest mismatch',_run_protocol(module,hash_pair),'RESULT_DIGEST_MISMATCH'))
    hash_document['runs']['baseline']['deterministic']['result_sha256']=stored_result
    hash_document['runs']['baseline']['deterministic']['receipt_sha256']='0'*64
    hash_path.write_text(json.dumps(hash_document))
    reason_matrix.append(('receipt digest mismatch',_run_protocol(module,hash_pair),'RECEIPT_DIGEST_MISMATCH'))
    path_pair=_authenticated_pair(tmp_path,small_cases,small_families,name='paths')
    path_document=json.loads((path_pair['pair_dir']/'paired-execution.json').read_text())
    dropped=path_document['runs']['candidate'].pop('deterministic')
    (path_pair['pair_dir']/'paired-execution.json').write_text(json.dumps(path_document))
    reason_matrix.append(('missing execution path inventory',
        _run_protocol(module,path_pair),'PAIRED_PATH_INVENTORY_MISMATCH'))
    path_document['runs']['candidate']['deterministic']=dropped
    path_document['runs']['candidate']['extra']=dropped
    (path_pair['pair_dir']/'paired-execution.json').write_text(json.dumps(path_document))
    reason_matrix.append(('extra execution path inventory',
        _run_protocol(module,path_pair),'PAIRED_PATH_INVENTORY_MISMATCH'))
    claim_pair=_authenticated_pair(tmp_path,small_cases,small_families,name='claim')
    second_claim=json.loads((claim_pair['pair_dir']/'claim.json').read_text())
    second_claim['claimed_at']='2999-01-01T00:00:00Z'
    (claim_pair['custody']/'second.json').write_text(json.dumps(second_claim))
    reason_matrix.append(('repeated confirmation',
        _run_protocol(module,claim_pair,claim=claim_pair['custody']),'CONFIRMATION_REUSED'))
    timeline_pair=_authenticated_pair(tmp_path,small_cases,small_families,name='timeline')
    _resign(timeline_pair,claim_extra={'claimed_at':'2999-01-01T00:00:00Z'})
    reason_matrix.append(('claim after execution',
        _run_protocol(module,timeline_pair),'CLAIM_AFTER_EXECUTION'))
    claim_order_pair=_authenticated_pair(tmp_path,small_cases,small_families,name='claim-order')
    claim_order=dict(claim_order_pair['protocol_record'])
    claim_order['candidate_selected_at']='2999-01-01T00:00:00Z'
    _resign(claim_order_pair,protocol=claim_order)
    reason_matrix.append(('protocol recorded after claim',
        _run_protocol(module,claim_order_pair),'PROTOCOL_RECORDED_AFTER_CLAIM'))
    ordering_pair=_authenticated_pair(tmp_path,small_cases,small_families,name='ordering')
    from datetime import datetime as clock, timezone as tz
    started=[]
    for role in ('baseline','candidate'):
        receipt=json.loads((ordering_pair['pair_dir']/role/'deterministic/receipt.json').read_text())
        started.append(receipt['started_at'])
    first_start=clock.fromisoformat(min(started).replace('Z','+00:00'))
    now=clock.now(tz.utc)
    later=first_start+(now-first_start)/2
    moved=dict(ordering_pair['protocol_record']);moved['results_started_at']=later.isoformat()
    _resign(ordering_pair,protocol=moved)
    reason_matrix.append(('protocol recorded after results',
        _run_protocol(module,ordering_pair),'PROTOCOL_RECORDED_AFTER_RESULTS'))
    family_pair=_authenticated_pair(tmp_path,small_cases,small_families,name='family')
    fabricated=family_pair['root']/'fabricated-families.json'
    fabricated.write_text(json.dumps({'open-0':'x'}))
    reason_matrix.append(('fabricated family manifest',
        _run_protocol(module,family_pair,family=fabricated),'FAMILY_MANIFEST_UNBOUND'))
    bogus=dict(small_families);bogus['open-extra']='extra'
    bogus_path=family_pair['root']/'bogus-families.json'
    bogus_path.write_text(json.dumps(bogus,sort_keys=True))
    pinned=dict(family_pair['protocol_record'])
    pinned['question_family_manifest_sha256']=hashlib.sha256(bogus_path.read_bytes()).hexdigest()
    _resign(family_pair,protocol=pinned)
    reason_matrix.append(('family manifest inventory mismatch',
        _run_protocol(module,family_pair,family=bogus_path),'FAMILY_MANIFEST_INVENTORY_MISMATCH'))
    reason_matrix.append(('family source unbound',
        _run_protocol(module,digest_pair,force_no_family=True),'FAMILY_SOURCE_UNBOUND'))
    source_cases=[{**case,'question_family':'source-'+case['id']}
                  for case in (_open_case(0,[50]),_open_case(1,[0]))]
    source_families={case['id']:'manifest-'+case['id'] for case in source_cases}
    conflict_pair=_authenticated_pair(tmp_path,source_cases,source_families,name='family-conflict')
    reason_matrix.append(('family source conflict',
        _run_protocol(module,conflict_pair),'FAMILY_SOURCE_CONFLICT'))
    for label,tampered,expected_reason in reason_matrix:
        _rejected(tampered,label,expected_reason)
    for label,mutation in [
        ('missing criterion',lambda document:document['prediction_records'].pop(0)),
        ('extra criterion',lambda document:document['prediction_records'].append(
            {**copy.deepcopy(document['prediction_records'][0]),'criterion_id':'ghost'})),
        ('duplicate criterion',lambda document:document['prediction_records'].append(
            copy.deepcopy(document['prediction_records'][0]))),
        ('fabricated gold',lambda document:document['prediction_records'][0].__setitem__('gold_ticks',100)),
        ('changed allowed ticks',lambda document:document['prediction_records'][0].__setitem__('allowed_ticks',[0,1,100])),
        ('changed rubric revision',lambda document:document['prediction_records'][0].__setitem__('rubric_revision','0'*64)),
        ('invalid abstention',lambda document:document['prediction_records'][0].update({'abstained':True})),
    ]:
        forged=_authenticated_pair(tmp_path,small_cases,small_families,name='forge-'+label.replace(' ','-'))
        _resign_result(forged,'baseline',mutation)
        _rejected(_run_protocol(module,forged),label,'RESULT_SOURCE_MISMATCH')
    many_cases=[_open_case(index,[0,100,0]) for index in range(60)]
    many=_authenticated_pair(tmp_path,many_cases,_family_mapping(many_cases,family_count=60),name='many-criteria')
    many_receipt=_run_protocol(module,many)
    assert many_receipt['execution_authenticated'] is True
    assert many_receipt['status']=='INCONCLUSIVE' and many_receipt['reason']=='INSUFFICIENT_SAMPLE'
    assert many_receipt['normalized_record_counts']=={'baseline':180,'candidate':180}
    empty_cases=[_open_case(index,[0]) for index in range(300)]+[_open_case(1000+index,[0,100]) for index in range(300)]
    empty=_authenticated_pair(tmp_path,empty_cases,_family_mapping(empty_cases,family_count=60),name='empty-denominator')
    empty_receipt=_run_protocol(module,empty)
    assert empty_receipt['execution_authenticated'] is True
    assert empty_receipt['status']=='INCONCLUSIVE'
    assert empty_receipt['reason']=='EMPTY_METRIC_DENOMINATOR'
    assert empty_receipt['normalized_record_counts']=={'baseline':900,'candidate':900}


def test_admission_handoff(tmp_path):
    use=getattr(data_custody,'execute_admitted_scoring_data',None)
    assert callable(use),'data admission is not enforced at execution handoff'
    rows,sources=source_fixture(tmp_path)
    for name,value in [('rows',rows),('sources',sources)]:
        (tmp_path/(name+'.json')).write_text(json.dumps(value))
    called=[]
    def work(content):
        called.append(content)
        return {'count':len(content)}
    result=use(tmp_path/'rows.json',tmp_path/'sources.json',tmp_path,purpose='evaluation',operation=work)
    assert result['result']=={'count':1} and len(called)==1
    called.clear()
    with pytest.raises(ValueError,match='DATA_ADMISSION_REJECTED'):
        use(tmp_path/'rows.json',tmp_path/'sources.json',tmp_path,purpose='training',operation=work)
    assert called==[]
    sources['s1']['rights_status']='UNKNOWN'
    (tmp_path/'sources.json').write_text(json.dumps(sources))
    with pytest.raises(ValueError,match='DATA_ADMISSION_REJECTED'):
        use(tmp_path/'rows.json',tmp_path/'sources.json',tmp_path,purpose='evaluation',operation=work)
    assert called==[]
    sources['s1']['rights_status']='AUTHORIZED'
    (tmp_path/'sources.json').write_text(json.dumps(sources))
    def drift(content):
        (tmp_path/'source.json').write_text('{}')
        return 'must not be published'
    with pytest.raises(ValueError,match='DATA_INPUT_DRIFT'):
        use(tmp_path/'rows.json',tmp_path/'sources.json',tmp_path,purpose='evaluation',operation=drift)


def test_confirmation_lock(tmp_path):
    from scripts import compare_scoring_candidates as compare
    lock=getattr(compare,'lock_comparison',None)
    claim=getattr(compare,'claim_confirmation',None)
    assert callable(lock) and callable(claim),'prospective confirmation custody is absent'
    for name in ('protocol','confirmation','candidate','baseline'):
        (tmp_path/(name+'.json')).write_text(json.dumps({'fixture':name}))
    files={name:tmp_path/(name+'.json') for name in ('protocol','confirmation','candidate','baseline')}
    destination=tmp_path/'lock.json'
    record=lock(files,destination)
    assert set(record['bindings'])==set(files)
    attempt=claim(destination,tmp_path/'uses',expected_lock_sha256=hashlib.sha256(destination.read_bytes()).hexdigest())
    assert attempt['state']=='CLAIMED' and attempt['confirmation_use_count']==1
    with pytest.raises(ValueError,match='CONFIRMATION_ALREADY_CONSUMED'):
        claim(destination,tmp_path/'uses',expected_lock_sha256=hashlib.sha256(destination.read_bytes()).hexdigest())
    # A different protocol or candidate does not reset the consumed corpus.
    files['candidate'].write_text('{"changed":true}')
    replacement=tmp_path/'replacement.json';lock(files,replacement)
    with pytest.raises(ValueError,match='CONFIRMATION_ALREADY_CONSUMED'):
        claim(replacement,tmp_path/'uses',expected_lock_sha256=hashlib.sha256(replacement.read_bytes()).hexdigest())
    with pytest.raises(ValueError,match='COMPARISON_INPUT_DRIFT'):
        claim(destination,tmp_path/'other-uses',expected_lock_sha256=hashlib.sha256(destination.read_bytes()).hexdigest())
    # Reformatting identical confirmation data cannot reset its one-use ledger.
    content=json.loads(files['confirmation'].read_text())
    files['confirmation'].write_text(json.dumps(content,indent=4)+'\n')
    reformatted=tmp_path/'reformatted-lock.json';lock(files,reformatted)
    with pytest.raises(ValueError,match='CONFIRMATION_ALREADY_CONSUMED'):
        claim(reformatted,tmp_path/'uses',expected_lock_sha256=hashlib.sha256(reformatted.read_bytes()).hexdigest())
    # Actual benchmark JSONL case ordering does not manufacture a fresh corpus.
    files['confirmation']=tmp_path/'cases.jsonl'
    cases=[{'id':'a','answer':'one'},{'id':'b','answer':'two'}]
    files['confirmation'].write_text('\n'.join(json.dumps(row) for row in cases)+'\n')
    case_lock=tmp_path/'case-lock.json';lock(files,case_lock)
    claim(case_lock,tmp_path/'uses',expected_lock_sha256=hashlib.sha256(case_lock.read_bytes()).hexdigest())
    files['confirmation'].write_text('\n'.join(json.dumps(row,sort_keys=True) for row in reversed(cases))+'\n')
    ordered_lock=tmp_path/'ordered-lock.json';lock(files,ordered_lock)
    with pytest.raises(ValueError,match='CONFIRMATION_ALREADY_CONSUMED'):
        claim(ordered_lock,tmp_path/'uses',expected_lock_sha256=hashlib.sha256(ordered_lock.read_bytes()).hexdigest())
    # Legacy history is retained and blocks automatic reuse after the migration.
    legacy=tmp_path/'legacy';legacy.mkdir()
    (legacy/'old.json').write_text(json.dumps({'schema_version':'scoring-confirmation-use-v2'}))
    with pytest.raises(ValueError,match='CONFIRMATION_CUSTODY_MIGRATION_REQUIRED'):
        claim(ordered_lock,legacy,expected_lock_sha256=hashlib.sha256(ordered_lock.read_bytes()).hexdigest())
    # Two simultaneous claimants have exactly one winner.
    from concurrent.futures import ThreadPoolExecutor
    def compete(_):
        try:
            claim(ordered_lock,tmp_path/'concurrent',expected_lock_sha256=hashlib.sha256(ordered_lock.read_bytes()).hexdigest())
            return 'CLAIMED'
        except ValueError as exc:
            return str(exc)
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(compete,range(2)))==['CLAIMED','CONFIRMATION_ALREADY_CONSUMED']


def test_admitted_scoring_cli(tmp_path):
    rows,sources=source_fixture(tmp_path)
    rows[0]['content']={'question':{},'answer':'v = s / t','rubric':{'tick_scale':100,'total_max_score':1.0,
        'criteria':[{'id':'c1','name':'Vận tốc','target':'Vận tốc bằng quãng đường chia cho thời gian',
         'max_points':1.0,'evaluator_kind':'SYMBOLIC_RESTRICTED','allowed_tick_values':[0,50,100]}]}}
    (tmp_path/'source.json').write_text(json.dumps({'r1':rows[0]['content']}))
    digest=hashlib.sha256((tmp_path/'source.json').read_bytes()).hexdigest()
    rows[0]['source_sha256']=digest;sources['s1']['sha256']=digest
    for name,value in [('rows',rows),('sources',sources)]:
        (tmp_path/(name+'.json')).write_text(json.dumps(value))
    command=[sys.executable,str(ROOT/'scripts/run_admitted_scoring.py'),'--rows',str(tmp_path/'rows.json'),
        '--sources',str(tmp_path/'sources.json'),'--repo-root',str(tmp_path),'--output',str(tmp_path/'scores.json')]
    process=subprocess.run(command,capture_output=True,text=True)
    assert process.returncode==0,process.stdout+process.stderr
    output=json.loads((tmp_path/'scores.json').read_text())
    assert output['result'][0]['proposal']['total_score']==1.0
    assert output['result'][0]['authoritative'] is False
    sources['s1']['rights_status']='UNKNOWN'
    (tmp_path/'sources.json').write_text(json.dumps(sources));command[-1]=str(tmp_path/'forbidden.json')
    process=subprocess.run(command,capture_output=True,text=True)
    assert process.returncode==2 and not (tmp_path/'forbidden.json').exists()


def _training_root(tmp_path,name='training',allowed=('training','evaluation','regression'),
                   origin='SYNTHETIC_MACHINE_VERIFICATION',authentic=False,
                   rights_status='AUTHORIZED',source_register_sha256=None,split_rows=None):
    root=tmp_path/name;root.mkdir()
    if split_rows is None:
        split_rows={
            'train':[{'id':'t1','split':'train','answer':'a','criterion_target':'t','label':'entailment',
                      'origin':origin,'authentic':authentic}],
            'dev':[{'id':'d1','split':'dev','answer':'b','criterion_target':'t','label':'neutral',
                    'origin':origin,'authentic':authentic}],
            'test':[{'id':'e1','split':'test','answer':'c','criterion_target':'t','label':'contradiction',
                     'origin':origin,'authentic':authentic}]}
    files={}
    for split,rows in split_rows.items():
        payload=''.join(json.dumps(row,sort_keys=True)+'\n' for row in rows)
        path=root/(split+'.jsonl');path.write_text(payload)
        files[split]={'path':split+'.jsonl','rows':len(rows),
                      'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
    manifest={'schema_version':'scoring-training-data-v1','origin':origin,'authentic':authentic,
              'diagnostic_only':True,'production_dispatch':'DEFAULT_OFF','rights_status':rights_status,
              'source_register_sha256':source_register_sha256 or data_custody.SOURCE_REGISTER_SHA256,
              'files':files}
    if allowed is not None:manifest['allowed_purposes']=allowed
    (root/'manifest.json').write_text(json.dumps(manifest))
    return root


def test_training_admission_boundary(tmp_path):
    from ml import data_custody
    admit=getattr(data_custody,'admit_scoring_training_data',None)
    assert callable(admit),'training admission handoff is absent'
    root=_training_root(tmp_path,name='admitted')
    called=[]
    result=admit(root,purpose='training',operation=lambda splits:(called.append(splits) or len(splits['train'])))
    assert result['result']==1 and len(called)==1
    assert result['serving_authorized'] is False
    assert called[0]['train'][0]['id']=='t1'
    called.clear()
    restricted=_training_root(tmp_path,name='restricted',allowed=['training'])
    with pytest.raises(ValueError,match='PURPOSE_UNAUTHORIZED'):
        admit(restricted,purpose='regression',operation=lambda splits:called.append(splits))
    omitted=_training_root(tmp_path,name='omitted-scope',allowed=None)
    with pytest.raises(ValueError,match='PURPOSE_UNAUTHORIZED'):
        admit(omitted,purpose='training',operation=lambda splits:called.append(splits))
    empty=_training_root(tmp_path,name='empty-scope',allowed=[])
    with pytest.raises(ValueError,match='PURPOSE_UNAUTHORIZED'):
        admit(empty,purpose='training',operation=lambda splits:called.append(splits))
    assert called==[]
    with pytest.raises(ValueError,match='AUTHENTIC_EVIDENCE_REQUIRED'):
        admit(root,purpose='training',require_authentic=True,operation=lambda splits:called.append(splits))
    assert called==[]
    def drift(splits):
        (root/'train.jsonl').write_text('{}\n')
        return 'must not be published'
    with pytest.raises(ValueError,match='DATA_INPUT_DRIFT'):
        admit(root,purpose='training',operation=drift)
    tampered=_training_root(tmp_path,name='tampered')
    (tampered/'dev.jsonl').write_text('{}\n')
    with pytest.raises(ValueError,match='TRAINING_FILE_HASH_MISMATCH'):
        admit(tampered,purpose='training')
    # Expensive imports and model loading must not occur before admission fails.
    bad=_training_root(tmp_path,name='sentinel',allowed=['evaluation'])
    program=(
        'import sys, json, importlib.util\n'
        f'sys.path.insert(0, {str(ROOT)!r})\n'
        f"sys.argv = ['train_scoring_model.py', '--data-root', {str(bad)!r}]\n"
        f"spec = importlib.util.spec_from_file_location('trainer', {str(ROOT/'scripts/train_scoring_model.py')!r})\n"
        'mod = importlib.util.module_from_spec(spec)\n'
        'spec.loader.exec_module(mod)\n'
        'mod.main()\n'
        "print(json.dumps({'torch': 'torch' in sys.modules, 'transformers': 'transformers' in sys.modules}))\n")
    process=subprocess.run([sys.executable,'-c',program],cwd=ROOT,capture_output=True,text=True)
    assert process.returncode==0,process.stdout+process.stderr
    assert json.loads(process.stdout.strip().splitlines()[-1])=={'torch':False,'transformers':False}


def _leaking_training_root(tmp_path,name):
    return _training_root(tmp_path,name=name,split_rows={
        'train':[{'id':'t1','split':'train','answer':'same answer','criterion_target':'same target',
                  'label':'entailment','origin':'SYNTHETIC_MACHINE_VERIFICATION','authentic':False}],
        'dev':[{'id':'d1','split':'dev','answer':'same answer','criterion_target':'same target',
                'label':'neutral','origin':'SYNTHETIC_MACHINE_VERIFICATION','authentic':False}],
        'test':[{'id':'e1','split':'test','answer':'unique answer','criterion_target':'same target',
                 'label':'contradiction','origin':'SYNTHETIC_MACHINE_VERIFICATION','authentic':False}]})


def test_training_rejects_cross_split_exact_pair(tmp_path):
    from ml import data_custody
    leaking=_leaking_training_root(tmp_path,name='leaking')
    with pytest.raises(ValueError,match='DATA_SPLIT_LEAKAGE'):
        data_custody.admit_scoring_training_data(leaking,purpose='training')
    manifest,splits=data_custody.load_scoring_training_splits(leaking)
    errors=data_custody.validate_scoring_training_data(manifest,splits,leaking,purpose='training')
    assert any(error['reason']=='DATA_SPLIT_LEAKAGE' for error in errors)
    clean=_training_root(tmp_path,name='no-leak')
    assert data_custody.validate_scoring_training_data(
        *data_custody.load_scoring_training_splits(clean),clean,purpose='training')==[]


def test_training_rejects_normalized_cross_split_pair(tmp_path):
    import unicodedata
    from ml import data_custody
    nfc=unicodedata.normalize('NFC','Áp suất bằng lực trên diện tích')
    nfd=unicodedata.normalize('NFD',nfc)
    assert nfc!=nfd
    for index,answer in enumerate((nfd,nfc.replace(' ','  '))):
        root=_training_root(tmp_path,name='normalized-'+str(index),split_rows={
            'train':[{'id':'t1','split':'train','answer':nfc,'criterion_target':'target-one',
                      'label':'entailment','origin':'SYNTHETIC_MACHINE_VERIFICATION','authentic':False}],
            'dev':[{'id':'d1','split':'dev','answer':answer,'criterion_target':'target-one',
                    'label':'neutral','origin':'SYNTHETIC_MACHINE_VERIFICATION','authentic':False}],
            'test':[{'id':'e1','split':'test','answer':'khac hoan toan','criterion_target':'target-two',
                     'label':'contradiction','origin':'SYNTHETIC_MACHINE_VERIFICATION','authentic':False}]})
        manifest,splits=data_custody.load_scoring_training_splits(root)
        errors=data_custody.validate_scoring_training_data(manifest,splits,root,purpose='training')
        assert any(error['reason']=='DATA_SPLIT_LEAKAGE' for error in errors)
    generic=_training_root(tmp_path,name='generic-distractors',split_rows={
        'train':[{'id':'t1','split':'train','answer':'khong biet','criterion_target':'target-one',
                  'label':'neutral','origin':'SYNTHETIC_MACHINE_VERIFICATION','authentic':False}],
        'dev':[{'id':'d1','split':'dev','answer':'khong biet','criterion_target':'target-two',
                'label':'neutral','origin':'SYNTHETIC_MACHINE_VERIFICATION','authentic':False}],
        'test':[{'id':'e1','split':'test','answer':'khac hoan toan','criterion_target':'target-three',
                 'label':'contradiction','origin':'SYNTHETIC_MACHINE_VERIFICATION','authentic':False}]})
    manifest,splits=data_custody.load_scoring_training_splits(generic)
    assert data_custody.validate_scoring_training_data(manifest,splits,generic,purpose='training')==[]


def test_training_rejects_format_and_combining_evasions(tmp_path):
    import unicodedata
    from ml import data_custody
    base='điện trở'
    evasions={
        'zero-width-space':'\u200b','zero-width-non-joiner':'\u200c','zero-width-joiner':'\u200d',
        'word-joiner':'\u2060','bom':'\ufeff','soft-hyphen':'\u00ad',
        'combining-low-line':'\u0332','combining-acute':'\u0301','variation-selector':'\ufe0f'}
    for index,(name,marker) in enumerate(evasions.items()):
        dev=base+marker
        assert dev!=base,name
        root=_training_root(tmp_path,name='evasion-'+str(index),split_rows={
            'train':[{'id':'t1','split':'train','answer':base,'criterion_target':'target-one',
                      'label':'entailment','origin':'SYNTHETIC_MACHINE_VERIFICATION','authentic':False}],
            'dev':[{'id':'d1','split':'dev','answer':dev,'criterion_target':'target-one',
                    'label':'entailment','origin':'SYNTHETIC_MACHINE_VERIFICATION','authentic':False}],
            'test':[{'id':'e1','split':'test','answer':'khac hoan toan','criterion_target':'target-two',
                     'label':'contradiction','origin':'SYNTHETIC_MACHINE_VERIFICATION','authentic':False}]})
        manifest,splits=data_custody.load_scoring_training_splits(root)
        errors=data_custody.validate_scoring_training_data(manifest,splits,root,purpose='training')
        assert any(error['reason']=='DATA_SPLIT_LEAKAGE' for error in errors),(name,errors)
    nfd=unicodedata.normalize('NFD',base)
    root=_training_root(tmp_path,name='evasion-nfd',split_rows={
        'train':[{'id':'t1','split':'train','answer':base,'criterion_target':'target-one',
                  'label':'entailment','origin':'SYNTHETIC_MACHINE_VERIFICATION','authentic':False}],
        'dev':[{'id':'d1','split':'dev','answer':nfd,'criterion_target':'target-one',
                'label':'neutral','origin':'SYNTHETIC_MACHINE_VERIFICATION','authentic':False}],
        'test':[{'id':'e1','split':'test','answer':'khac hoan toan','criterion_target':'target-two',
                 'label':'contradiction','origin':'SYNTHETIC_MACHINE_VERIFICATION','authentic':False}]})
    manifest,splits=data_custody.load_scoring_training_splits(root)
    errors=data_custody.validate_scoring_training_data(manifest,splits,root,purpose='training')
    assert any(error['reason']=='DATA_SPLIT_LEAKAGE' for error in errors)
    within=_training_root(tmp_path,name='within-split',split_rows={
        'train':[{'id':'t1','split':'train','answer':base,'criterion_target':'target-one',
                  'label':'entailment','origin':'SYNTHETIC_MACHINE_VERIFICATION','authentic':False},
                 {'id':'t2','split':'train','answer':base+'\u200b','criterion_target':'target-one',
                  'label':'entailment','origin':'SYNTHETIC_MACHINE_VERIFICATION','authentic':False}],
        'dev':[{'id':'d1','split':'dev','answer':'điện tro','criterion_target':'target-two',
                'label':'contradiction','origin':'SYNTHETIC_MACHINE_VERIFICATION','authentic':False}],
        'test':[{'id':'e1','split':'test','answer':'khac hoan toan','criterion_target':'target-three',
                 'label':'neutral','origin':'SYNTHETIC_MACHINE_VERIFICATION','authentic':False}]})
    manifest,splits=data_custody.load_scoring_training_splits(within)
    assert data_custody.validate_scoring_training_data(manifest,splits,within,purpose='training')==[]
    assert data_custody._normalized_identity(base)!=data_custody._normalized_identity('điện tro')


def test_training_rejects_control_and_unassigned_evasions(tmp_path):
    from ml import data_custody
    base='điện trở'
    evasions={'nul':'\u0000','bel':'\u0007','escape':'\u001b','unit-separator':'\u001f',
              'unassigned-0378':'\u0378','noncharacter-fdd0':'\ufdd0','noncharacter-fffe':'\ufffe',
              'noncharacter-1fffe':'\U0001fffe','private-use-e000':'\ue000'}
    for index,(name,marker) in enumerate(evasions.items()):
        dev=base+marker
        assert dev!=base,name
        root=_training_root(tmp_path,name='control-'+str(index),split_rows={
            'train':[{'id':'t1','split':'train','answer':base,'criterion_target':'target-one',
                      'label':'entailment','origin':'SYNTHETIC_MACHINE_VERIFICATION','authentic':False}],
            'dev':[{'id':'d1','split':'dev','answer':dev,'criterion_target':'target-one',
                    'label':'entailment','origin':'SYNTHETIC_MACHINE_VERIFICATION','authentic':False}],
            'test':[{'id':'e1','split':'test','answer':'khac hoan toan','criterion_target':'target-two',
                     'label':'contradiction','origin':'SYNTHETIC_MACHINE_VERIFICATION','authentic':False}]})
        manifest,splits=data_custody.load_scoring_training_splits(root)
        errors=data_custody.validate_scoring_training_data(manifest,splits,root,purpose='training')
        assert any(error['reason']=='DATA_SPLIT_LEAKAGE' for error in errors),(name,errors)
    normalize=data_custody._normalized_identity
    assert normalize('a\nb')!=normalize('ab')
    assert normalize('a\tb')!=normalize('ab')
    assert normalize('a\rb')!=normalize('ab')
    assert normalize('a\u0000b')==normalize('ab')
    assert normalize(base)!=normalize('điện tro')
    generic=_training_root(tmp_path,name='control-generic',split_rows={
        'train':[{'id':'t1','split':'train','answer':'khong biet','criterion_target':'target-one',
                  'label':'neutral','origin':'SYNTHETIC_MACHINE_VERIFICATION','authentic':False}],
        'dev':[{'id':'d1','split':'dev','answer':'khong biet','criterion_target':'target-two',
                'label':'neutral','origin':'SYNTHETIC_MACHINE_VERIFICATION','authentic':False}],
        'test':[{'id':'e1','split':'test','answer':'khac hoan toan','criterion_target':'target-three',
                 'label':'contradiction','origin':'SYNTHETIC_MACHINE_VERIFICATION','authentic':False}]})
    manifest,splits=data_custody.load_scoring_training_splits(generic)
    assert data_custody.validate_scoring_training_data(manifest,splits,generic,purpose='training')==[]
    within=_training_root(tmp_path,name='control-within',split_rows={
        'train':[{'id':'t1','split':'train','answer':base,'criterion_target':'target-one',
                  'label':'entailment','origin':'SYNTHETIC_MACHINE_VERIFICATION','authentic':False},
                 {'id':'t2','split':'train','answer':base+'\u0000','criterion_target':'target-one',
                  'label':'entailment','origin':'SYNTHETIC_MACHINE_VERIFICATION','authentic':False}],
        'dev':[{'id':'d1','split':'dev','answer':'điện tro','criterion_target':'target-two',
                'label':'contradiction','origin':'SYNTHETIC_MACHINE_VERIFICATION','authentic':False}],
        'test':[{'id':'e1','split':'test','answer':'khac hoan toan','criterion_target':'target-three',
                 'label':'neutral','origin':'SYNTHETIC_MACHINE_VERIFICATION','authentic':False}]})
    manifest,splits=data_custody.load_scoring_training_splits(within)
    assert data_custody.validate_scoring_training_data(manifest,splits,within,purpose='training')==[]


def test_training_rejects_blank_symbol_evasions(tmp_path):
    from ml import data_custody
    base = 'điện trở'
    for index, (name, marker) in enumerate({'braille-blank': '\u2800',
                                            'object-replacement': '\ufffc'}.items()):
        dev = base + marker
        assert dev != base, name
        assert data_custody._normalized_identity(dev) == data_custody._normalized_identity(base), name
        root = _training_root(tmp_path, name='blank-' + str(index), split_rows={
            'train': [{'id': 't1', 'split': 'train', 'answer': base, 'criterion_target': 'target-one',
                       'label': 'entailment', 'origin': 'SYNTHETIC_MACHINE_VERIFICATION', 'authentic': False}],
            'dev': [{'id': 'd1', 'split': 'dev', 'answer': dev, 'criterion_target': 'target-one',
                     'label': 'entailment', 'origin': 'SYNTHETIC_MACHINE_VERIFICATION', 'authentic': False}],
            'test': [{'id': 'e1', 'split': 'test', 'answer': 'khac hoan toan', 'criterion_target': 'target-two',
                      'label': 'contradiction', 'origin': 'SYNTHETIC_MACHINE_VERIFICATION', 'authentic': False}]})
        manifest, splits = data_custody.load_scoring_training_splits(root)
        errors = data_custody.validate_scoring_training_data(manifest, splits, root, purpose='training')
        assert any(error['reason'] == 'DATA_SPLIT_LEAKAGE' for error in errors), (name, errors)
    assert data_custody._normalized_identity(base) != data_custody._normalized_identity('điện tro')


def test_training_rejects_unauthorized_rights_and_unbound_registry(tmp_path):
    from ml import data_custody
    for rights in ('DENIED','UNKNOWN',None):
        root=_training_root(tmp_path,name=f'rights-{rights}',rights_status=rights)
        with pytest.raises(ValueError,match='SOURCE_UNAUTHORIZED'):
            data_custody.admit_scoring_training_data(root,purpose='training')
    authorized=_training_root(tmp_path,name='authorized')
    assert data_custody.admit_scoring_training_data(authorized,purpose='training')['serving_authorized'] is False
    for digest in ('0'*64,'a'*64,data_custody.SOURCE_REGISTER_SHA256[::-1]):
        root=_training_root(tmp_path,name='registry-'+digest[:8],source_register_sha256=digest)
        with pytest.raises(ValueError,match='SOURCE_REGISTER_UNBOUND'):
            data_custody.admit_scoring_training_data(root,purpose='training')


def test_clean_v6_manifest_passes_admission():
    from ml import data_custody
    root=ROOT/'.local/scoring-data/scoring-synth-v6'
    if not (root/'manifest.json').is_file():
        pytest.skip('clean v6 scoring dataset is not present')
    manifest,splits=data_custody.load_scoring_training_splits(root)
    errors=data_custody.validate_scoring_training_data(manifest,splits,root,purpose='training')
    assert errors==[],errors
    assert manifest['rights_status']=='AUTHORIZED'
    assert manifest['source_register_sha256']==data_custody.SOURCE_REGISTER_SHA256
    admitted=data_custody.admit_scoring_training_data(root,purpose='evaluation')
    assert admitted['serving_authorized'] is False
    pairs={}
    for name in data_custody.TRAINING_SPLITS:
        for row in splits[name]:
            pairs.setdefault((row['answer'],row['criterion_target']),set()).add(name)
    assert not any(len(names)>1 for names in pairs.values())


def test_training_boundary_purpose_tracing(tmp_path):
    from ml import data_custody
    training_only=_training_root(tmp_path,name='training-only',allowed=['training'])
    assert data_custody.admit_scoring_training_data(
        training_only,purpose='training')['serving_authorized'] is False
    with pytest.raises(ValueError,match='PURPOSE_UNAUTHORIZED'):
        data_custody.admit_scoring_training_data(training_only,purpose='evaluation')
    eval_only=_training_root(tmp_path,name='eval-only',allowed=['evaluation'])
    path=eval_only/'dev.jsonl'
    admitted=data_custody.admit_scoring_eval_data(path,purpose='evaluation')
    assert admitted['serving_authorized'] is False and len(admitted['rows'])==1
    with pytest.raises(ValueError,match='PURPOSE_UNAUTHORIZED'):
        data_custody.admit_scoring_eval_data(path,purpose='training')
    with pytest.raises(ValueError,match='PURPOSE_UNAUTHORIZED'):
        data_custody.admit_scoring_training_data(eval_only,purpose='training')
    with pytest.raises(ValueError,match='PURPOSE_UNAUTHORIZED'):
        data_custody.admit_scoring_training_data(training_only,purpose='evaluation')


def test_split_receipt_consumption(tmp_path):
    from scripts import build_scoring_evaluation as build
    rows,_=source_fixture(tmp_path)
    second=copy.deepcopy(rows[0]);second.update(id='r2',source_record_id='r2',split='confirmation',
        question_family='photosynthesis',rubric_family='plant-rubric',source_template_family='plant-template',
        content={'question':'Which gas does photosynthesis produce?','answer':'oxygen'})
    rows.append(second)
    families={'s1:r1':'lineage-velocity','s1:r2':'lineage-photosynthesis'}
    source={r['source_record_id']:r['content'] for r in rows}
    (tmp_path/'source.json').write_text(json.dumps(source))
    source_sha=hashlib.sha256((tmp_path/'source.json').read_bytes()).hexdigest()
    for row in rows:row['source_sha256']=source_sha
    receipts={'s1':{'source_id':'s1','path':'source.json','sha256':source_sha,'origin':'SYNTHETIC',
        'authentic':False,'rights_status':'AUTHORIZED','allowed_purposes':['evaluation']}}
    (tmp_path/'sources.json').write_text(json.dumps(receipts))
    (tmp_path/'rows.json').write_text(json.dumps(rows))
    (tmp_path/'families.json').write_text(json.dumps(families))
    receipt_path=tmp_path/'split-receipt.json';admission_path=tmp_path/'split-admission.json'
    command=[sys.executable,str(ROOT/'scripts/build_scoring_evaluation.py'),'--rows',str(tmp_path/'rows.json'),
        '--sources',str(tmp_path/'sources.json'),'--repo-root',str(tmp_path),'--check','splits',
        '--source-families',str(tmp_path/'families.json'),'--split-admission',str(admission_path),
        '--output',str(receipt_path)]
    process=subprocess.run(command,capture_output=True,text=True)
    assert process.returncode==0,process.stdout+process.stderr
    admission=json.loads(admission_path.read_text())
    assert admission['status']=='SEALED'
    assert admission['source_family_registry_sha256']==hashlib.sha256(
        (tmp_path/'families.json').read_bytes()).hexdigest()
    inner_path=tmp_path/'split-receipt-inner.json'
    inner_path.write_text(json.dumps(json.loads(receipt_path.read_text())['split_receipt']))
    original_receipt=inner_path.read_bytes()
    corpus=tmp_path/'corpus.jsonl'
    corpus.write_text('\n'.join(json.dumps(row) for row in rows)+'\n')
    original_corpus=corpus.read_bytes()
    access_log=tmp_path/'access.json'
    consume=[sys.executable,str(ROOT/'scripts/admit_split_corpus.py'),'--split-receipt',str(inner_path),
        '--corpus',str(corpus),'--admission',str(admission_path),'--access-log',str(access_log),
        '--output',str(tmp_path/'consumed.json')]
    process=subprocess.run(consume,capture_output=True,text=True)
    assert process.returncode==0,process.stdout+process.stderr
    first=json.loads(process.stdout)
    assert first['status']=='ADMITTED' and first['access']['sequence']==1
    changed=json.loads(original_receipt);changed['s1:r1']['canonical_family']='other'
    inner_path.write_text(json.dumps(changed))
    consume[-1]=str(tmp_path/'changed-receipt.json')
    process=subprocess.run(consume,capture_output=True,text=True)
    assert process.returncode==2,process.stdout+process.stderr
    assert json.loads(process.stdout)['reason']=='SPLIT_RECEIPT_CHANGED'
    inner_path.write_bytes(original_receipt)
    altered=[json.loads(line) for line in original_corpus.decode().splitlines() if line.strip()]
    altered[1]['split']='development'
    corpus.write_text('\n'.join(json.dumps(row) for row in altered)+'\n')
    consume[-1]=str(tmp_path/'changed-split.json')
    process=subprocess.run(consume,capture_output=True,text=True)
    assert process.returncode==2,process.stdout+process.stderr
    assert json.loads(process.stdout)['reason']=='SPLIT_CORPUS_CHANGED'
    corpus.write_bytes(original_corpus)
    consume[consume.index('--admission')+1]=str(tmp_path/'absent-admission.json')
    consume[-1]=str(tmp_path/'missing.json')
    process=subprocess.run(consume,capture_output=True,text=True)
    assert process.returncode==4,process.stdout+process.stderr
    assert json.loads(process.stdout)['reason']=='SPLIT_ADMISSION_MISSING'
    consume[consume.index('--admission')+1]=str(admission_path)
    access_log.write_text(json.dumps({'schema_version':'scoring-split-access-v1','entries':[
        {'sequence':1,'accessed_at':'2000-01-01T00:00:00Z'}]}))
    consume[-1]=str(tmp_path/'before-sealing.json')
    process=subprocess.run(consume,capture_output=True,text=True)
    assert process.returncode==2,process.stdout+process.stderr
    assert json.loads(process.stdout)['reason']=='SPLIT_ACCESS_BEFORE_SEALING'
    access_log.unlink()
    consume[-1]=str(tmp_path/'consumed-a.json')
    process=subprocess.run(consume,capture_output=True,text=True)
    assert process.returncode==0,process.stdout+process.stderr
    consume[-1]=str(tmp_path/'consumed-b.json')
    process=subprocess.run(consume,capture_output=True,text=True)
    assert process.returncode==0,process.stdout+process.stderr
    logged=json.loads(access_log.read_text())
    assert [entry['sequence'] for entry in logged['entries']]==[1,2]
    assert all(entry['split_receipt_sha256']==admission['split_receipt_sha256']
               for entry in logged['entries'])
    altered=[json.loads(line) for line in original_corpus.decode().splitlines() if line.strip()]
    altered[1]['content']['question']='Which gas do plants release while making food?'
    altered[1]['rubric_family']='plant-rubric-renamed'
    corpus.write_text('\n'.join(json.dumps(row) for row in altered)+'\n')
    consume[-1]=str(tmp_path/'changed-content.json')
    process=subprocess.run(consume,capture_output=True,text=True)
    assert process.returncode==2,process.stdout+process.stderr
    assert json.loads(process.stdout)['reason']=='SPLIT_CORPUS_CHANGED'
    corpus.write_bytes(original_corpus)
    identity_less=[{key:value for key,value in row.items() if key not in ('source_id','source_record_id')}
                   for row in rows]
    corpus.write_text('\n'.join(json.dumps(row) for row in identity_less)+'\n')
    consume[-1]=str(tmp_path/'identity-less.json')
    process=subprocess.run(consume,capture_output=True,text=True)
    assert process.returncode==2,process.stdout+process.stderr
    assert json.loads(process.stdout)['reason']=='SPLIT_CORPUS_IDENTITY_INVALID'
    corpus.write_bytes(original_corpus)
    single_entry=json.loads(original_receipt)['s1:r1']
    single_receipt=tmp_path/'single-receipt.json';single_receipt.write_text(json.dumps({'s1:r1':single_entry}))
    single_admission=build.seal_split_admission({'s1:r1':single_entry},'0'*64,
                                                sealed_at='2026-09-01T00:00:00Z')
    single_path=tmp_path/'single-admission.json';single_path.write_text(json.dumps(single_admission))
    consume[consume.index('--admission')+1]=str(single_path)
    consume[consume.index('--split-receipt')+1]=str(single_receipt)
    consume[-1]=str(tmp_path/'single-entry.json')
    process=subprocess.run(consume,capture_output=True,text=True)
    assert process.returncode==2,process.stdout+process.stderr
    assert json.loads(process.stdout)['reason']=='SPLIT_CORPUS_CHANGED'
    consume[consume.index('--admission')+1]=str(admission_path)
    consume[consume.index('--split-receipt')+1]=str(inner_path)
    future=json.loads(admission_path.read_text());future['sealed_at']='2999-01-01T00:00:00Z'
    future_path=tmp_path/'future-admission.json';future_path.write_text(json.dumps(future))
    consume[consume.index('--admission')+1]=str(future_path)
    consume[-1]=str(tmp_path/'future-seal.json')
    process=subprocess.run(consume,capture_output=True,text=True)
    assert process.returncode==2,process.stdout+process.stderr
    assert json.loads(process.stdout)['reason']=='SPLIT_ACCESS_BEFORE_SEALING'


def _split_identified_case(index,gold_ticks):
    case=_open_case(index,gold_ticks)
    case['source_id']='src'
    case['source_record_id']=f'rec-{index}'
    case['question_family']=f'family-{index}'
    case['rubric_family']=f'rubric-{index}'
    case['rubric_revision']='b'*64
    case['split']='confirmation'
    case['content']={'question':case['question'],'answer':case['answer']}
    return case


def test_split_bound_comparison_lock(tmp_path):
    from scripts import build_scoring_evaluation as build
    from khtn.governance.scoring_execution import sha
    cases=[_split_identified_case(index,[0,100,0]) for index in range(3)]
    families={f'src:rec-{index}':f'lineage-{index}' for index in range(3)}
    receipt=build.build_split_receipt(cases,families)
    admission=build.seal_split_admission(receipt,'0'*64,sealed_at='2026-09-01T00:00:00Z')
    receipt_path=tmp_path/'split-receipt.json';receipt_path.write_text(json.dumps(receipt))
    admission_path=tmp_path/'split-admission.json';admission_path.write_text(json.dumps(admission))
    pair=_authenticated_pair(tmp_path,cases,families,name='split-bound',
                             split_files={'split_receipt':receipt_path,'split_admission':admission_path})
    lock=json.loads(pair['lock'].read_text())
    assert lock['schema_version']=='scoring-comparison-lock-v4'
    assert set(lock['bindings'])=={'protocol','confirmation','candidate','baseline',
                                   'split_receipt','split_admission'}
    access_log=pair['custody']/'split-access'/'access.json'
    assert access_log.is_file()
    logged=json.loads(access_log.read_text())
    assert logged['entries'][0]['split_receipt_sha256']==build._canonical_digest(receipt)
    corpus=pair['root']/'corpus.jsonl'
    original=corpus.read_bytes()
    altered=[json.loads(line) for line in original.decode().splitlines() if line.strip()]
    altered[0]['content']['question']='changed after sealing'
    corpus.write_text('\n'.join(json.dumps(row) for row in altered)+'\n')
    command=[sys.executable,str(ROOT/'scripts/run_scoring_comparison.py'),
             '--lock',str(pair['lock']),'--expected-lock-sha256',sha(pair['lock']),
             '--anchor',str(pair['anchor']),'--custody',str(pair['custody']/'second'),
             '--output',str(pair['root']/'paired-second')]
    process=subprocess.run(command,capture_output=True,text=True,timeout=180)
    assert process.returncode==2,process.stdout+process.stderr
    assert 'SPLIT_CORPUS_CHANGED' in process.stdout
    corpus.write_bytes(original)
    benchmark=ROOT/'tests/fixtures/scoring/scoring_benchmark_v1.jsonl'
    benchmark_rows=[json.loads(line) for line in benchmark.read_text().splitlines() if line.strip()]
    assert not any('source_id' in row for row in benchmark_rows)
    degenerate_receipt={'None:None':{'split':benchmark_rows[0].get('split'),'canonical_family':'x',
                                     'content_sha256':build._canonical_digest(benchmark_rows[0].get('content')),
                                     'row_sha256':build._canonical_digest(benchmark_rows[0])}}
    degenerate=build.seal_split_admission(degenerate_receipt,'0'*64,sealed_at='2026-09-01T00:00:00Z')
    degenerate_receipt_path=tmp_path/'degenerate-receipt.json'
    degenerate_receipt_path.write_text(json.dumps(degenerate_receipt))
    degenerate_admission_path=tmp_path/'degenerate-admission.json'
    degenerate_admission_path.write_text(json.dumps(degenerate))
    with pytest.raises(build._Reject) as failure:
        build.consume_split_receipt(degenerate_receipt_path,benchmark,degenerate_admission_path,
                                    tmp_path/'degenerate-access.json')
    assert failure.value.reason=='SPLIT_CORPUS_IDENTITY_INVALID'
    assert failure.value.exit_code==2


def test_statistical_protocol_split_bound(tmp_path):
    import importlib.util
    from scripts import build_scoring_evaluation as build
    from khtn.governance.scoring_execution import sha as digest

    path=ROOT/'scripts/compare_scoring_candidates.py'
    spec=importlib.util.spec_from_file_location('scoring_comparison_split',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    cases=[_split_identified_case(index,[0,100,0]) for index in range(3)]
    families={}
    for case in cases:
        family='lineage-'+case['source_record_id']
        case['question_family']=family
        families[case['id']]=family
    source_families={f"src:{case['source_record_id']}":families[case['id']] for case in cases}
    receipt=build.build_split_receipt(cases,source_families)
    admission=build.seal_split_admission(receipt,'0'*64,sealed_at='2026-09-01T00:00:00Z')
    receipt_path=tmp_path/'split-receipt.json';receipt_path.write_text(json.dumps(receipt))
    admission_path=tmp_path/'split-admission.json';admission_path.write_text(json.dumps(admission))
    pair=_authenticated_pair(tmp_path,cases,families,name='split-statistics',
                             split_files={'split_receipt':receipt_path,'split_admission':admission_path})
    lock=json.loads(pair['lock'].read_text())
    assert lock['schema_version']=='scoring-comparison-lock-v4'
    control=_run_protocol(module,pair,output=tmp_path/'split-statistics-receipt.json')
    assert control['execution_authenticated'] is True
    assert control['status']=='INCONCLUSIVE'
    assert control['reason']=='INSUFFICIENT_SAMPLE'
    assert control['superiority_claim'] is False and control['serving_authorized'] is False
    assert control['normalized_record_counts']=={'baseline':9,'candidate':9}

    def repin(**overrides):
        lock_doc=json.loads(pair['lock'].read_text())
        for name,value in overrides.items():
            lock_doc['bindings'][name]['sha256']=digest(value)
        pair['lock'].write_text(json.dumps(lock_doc))
        return _resign(pair)

    incomplete=json.loads(pair['lock'].read_text());incomplete['bindings'].pop('split_admission')
    invalid_lock=tmp_path/'invalid-lock.json';invalid_lock.write_text(json.dumps(incomplete))
    rejected=module.statistical_protocol(invalid_lock,pair['pair_dir']/'claim.json',
        pair['pair_dir']/'paired-execution.json',pair['anchor'],family_manifest=pair['family'])
    _rejected(rejected,'v4 missing split binding','COMPARISON_LOCK_INVALID')

    tampered_receipt={
        f'src:other-{index}':{'split':'confirmation','question_family':f'lineage-other-{index}',
            'rubric_family':'rubric','rubric_revision':'b'*64,
            'canonical_family':f'lineage-other-{index}','content_sha256':build._canonical_digest({}),
            'row_sha256':build._canonical_digest({'other':index})}
        for index in range(3)}
    tampered_admission=build.seal_split_admission(tampered_receipt,'0'*64,sealed_at='2026-09-01T00:00:00Z')
    receipt_path.write_text(json.dumps(tampered_receipt))
    admission_path.write_text(json.dumps(tampered_admission))
    repin(split_receipt=receipt_path,split_admission=admission_path)
    _rejected(_run_protocol(module,pair),'split corpus not bound to receipt','SPLIT_CORPUS_CHANGED')

    receipt_path.write_text(json.dumps(receipt))
    mismatched=dict(admission);mismatched['split_receipt_sha256']='0'*64
    admission_path.write_text(json.dumps(mismatched))
    repin(split_receipt=receipt_path,split_admission=admission_path)
    _rejected(_run_protocol(module,pair),'admission does not bind receipt','SPLIT_RECEIPT_CHANGED')

    future=build.seal_split_admission(receipt,'0'*64,sealed_at='2999-01-01T00:00:00Z')
    admission_path.write_text(json.dumps(future))
    repin(split_receipt=receipt_path,split_admission=admission_path)
    _rejected(_run_protocol(module,pair),'split admission after lock','SPLIT_ADMISSION_AFTER_LOCK')


def test_split_access_log_serializes_two_processes(tmp_path):
    import os
    from scripts import build_scoring_evaluation as build

    cases=[_split_identified_case(index,[0,100,0]) for index in range(2)]
    families={f"src:rec-{index}":f'lineage-{index}' for index in range(2)}
    receipt=build.build_split_receipt(cases,families)
    admission=build.seal_split_admission(receipt,'0'*64,sealed_at='2026-09-01T00:00:00Z')
    receipt_path=tmp_path/'split-receipt.json';receipt_path.write_text(json.dumps(receipt))
    admission_path=tmp_path/'split-admission.json';admission_path.write_text(json.dumps(admission))
    corpus=tmp_path/'corpus.jsonl';corpus.write_text('\n'.join(json.dumps(row) for row in cases)+'\n')
    access_log=tmp_path/'access.json'
    environment={**os.environ,'KHTN_ACCESS_LOG_TEST_DELAY':'0.3'}
    processes=[]
    for index in range(2):
        command=[sys.executable,str(ROOT/'scripts/admit_split_corpus.py'),
                 '--split-receipt',str(receipt_path),'--corpus',str(corpus),
                 '--admission',str(admission_path),'--access-log',str(access_log),
                 '--output',str(tmp_path/f'consumed-{index}.json')]
        processes.append(subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                                          text=True,env=environment))
    results=[process.communicate(timeout=120) for process in processes]
    assert [process.returncode for process in processes]==[0,0],results
    logged=json.loads(access_log.read_text())
    sequences=[entry['sequence'] for entry in logged['entries']]
    assert len(sequences)==2 and sorted(sequences)==[1,2],logged
    assert len({entry['split_receipt_sha256'] for entry in logged['entries']})==1
    assert all(entry['serving_authorized'] is False for entry in logged['entries'])


def test_eval_consumer_admission_gate(tmp_path):
    from ml import data_custody
    root=tmp_path/'ordinal';root.mkdir()
    rows=[{'id':'o1','criterion_target':'t','answer':'a','label':'entailment'}]
    path=root/'dev.jsonl'
    path.write_text(''.join(json.dumps(row,sort_keys=True)+'\n' for row in rows))
    manifest={'schema_version':'scoring-ordinal-data-v1','origin':'SYNTHETIC_MACHINE_VERIFICATION',
              'diagnostic_only':True,'authentic':False,'production_dispatch':'DEFAULT_OFF',
              'rights_status':'AUTHORIZED','allowed_purposes':['evaluation','training'],
              'source_register_sha256':data_custody.SOURCE_REGISTER_SHA256,
              'files':{'dev':{'path':str(path),'rows':len(rows),
                      'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}}}
    (root/'manifest.json').write_text(json.dumps(manifest))
    admitted=data_custody.admit_scoring_eval_data(path,purpose='evaluation')
    assert admitted['serving_authorized'] is False and len(admitted['rows'])==1
    manifest['rights_status']='DENIED'
    (root/'manifest.json').write_text(json.dumps(manifest))
    with pytest.raises(ValueError,match='SOURCE_UNAUTHORIZED'):
        data_custody.admit_scoring_eval_data(path,purpose='evaluation')
    manifest['rights_status']='AUTHORIZED';manifest['source_register_sha256']='0'*64
    (root/'manifest.json').write_text(json.dumps(manifest))
    with pytest.raises(ValueError,match='SOURCE_REGISTER_UNBOUND'):
        data_custody.admit_scoring_eval_data(path,purpose='evaluation')


def test_paired_execution_custody(tmp_path):
    from datetime import datetime
    from tests.integration.test_execution_receipts import runtime_dossier
    from scripts.compare_scoring_candidates import lock_comparison
    from khtn.governance.scoring_execution import sha

    root,anchor=runtime_dossier(tmp_path)
    baseline=json.loads((root/'candidate-inputs.json').read_text())
    baseline['label']='synthetic-baseline'
    (root/'baseline-inputs.json').write_text(json.dumps(baseline))
    approval=json.loads(anchor.read_text())
    approval['bindings']['baseline_inputs']['sha256']=sha(root/'baseline-inputs.json')
    anchor.write_text(json.dumps(approval))
    (root/'comparison-protocol.json').write_text(json.dumps({'execution_paths':['deterministic']}))
    files={'protocol':root/'comparison-protocol.json','confirmation':root/'corpus.jsonl',
           'baseline':root/'baseline-inputs.json','candidate':root/'candidate-inputs.json'}
    lock=root/'comparison-lock.json';lock_comparison(files,lock)
    command=[sys.executable,str(ROOT/'scripts/run_scoring_comparison.py'),
             '--lock',str(lock),'--expected-lock-sha256',sha(lock),'--anchor',str(anchor),
             '--custody',str(root/'custody'),'--output',str(root/'paired')]
    process=subprocess.run(command,capture_output=True,text=True,timeout=90)
    assert process.returncode==0,process.stdout+process.stderr
    receipt=json.loads((root/'paired/paired-execution.json').read_text())
    assert receipt['state']=='SUCCEEDED' and set(receipt['runs'])=={'baseline','candidate'}
    assert receipt['superiority_claim'] is False and receipt['serving_authorized'] is False
    claim=json.loads((root/'paired/claim.json').read_text())
    for role in ('baseline','candidate'):
        run=json.loads((root/f'paired/{role}/deterministic/receipt.json').read_text())
        assert run['state']=='SUCCEEDED' and run['case_count']==1
        assert datetime.fromisoformat(claim['claimed_at'])<=datetime.fromisoformat(run['started_at'])
        assert receipt['runs'][role]['deterministic']['result_sha256']==sha(root/f'paired/{role}/deterministic/result.json')
    # A new output directory and label cannot cause a second worker launch.
    command[-1]=str(root/'repeated')
    process=subprocess.run(command,capture_output=True,text=True,timeout=30)
    assert process.returncode==2 and 'CONFIRMATION_ALREADY_CONSUMED' in process.stdout
    assert not (root/'repeated/baseline.log').exists()
    # A separately isolated failure fixture consumes its claim even when the
    # existing producer rejects an invalid policy anchor before inference.
    approval['bindings']['baseline_inputs']['sha256']='0'*64
    anchor.write_text(json.dumps(approval))
    command[command.index('--custody')+1]=str(root/'failure-fixture-custody')
    command[-1]=str(root/'failed')
    process=subprocess.run(command,capture_output=True,text=True,timeout=30)
    assert process.returncode==2,process.stdout+process.stderr
    failure=json.loads((root/'failed/paired-execution.json').read_text())
    assert failure['state']=='FAILED' and failure['reason']=='COMPARISON_WORKER_FAILED'
    command[-1]=str(root/'failed-retry')
    process=subprocess.run(command,capture_output=True,text=True,timeout=30)
    assert process.returncode==2 and 'CONFIRMATION_ALREADY_CONSUMED' in process.stdout
    assert not (root/'failed-retry/baseline.log').exists()


def test_controlled_ablations():
    from scripts.compare_scoring_candidates import controlled_ablations
    budget={'resamples':10000,'seed':20260912,'max_interval_width':0.1}
    control={'schema_version':'scoring-ablation-v1','factor':'weights','weights_sha256':'a'*64,
             'algorithm_policy_sha256':'p'*64,'data_sha256':'d'*64,'policy_anchor_sha256':'h'*64,
             'budget':budget,'shared_numeric_rule_logic':True}
    treatment=dict(control);treatment['weights_sha256']='b'*64
    assert controlled_ablations(control,treatment)['status']=='ELIGIBLE'
    changed_data=dict(treatment);changed_data['data_sha256']='e'*64
    assert controlled_ablations(control,changed_data)['reason']=='CHANGED_DATA_COMPARISON'
    both=dict(treatment);both['algorithm_policy_sha256']='q'*64
    assert controlled_ablations(control,both)['reason']=='CHANGED_POLICY_WEIGHT_ATTRIBUTION'
    policy_control=dict(control);policy_control['factor']='algorithm_policy'
    policy=dict(policy_control);policy['algorithm_policy_sha256']='r'*64
    assert controlled_ablations(policy_control,policy)['status']=='ELIGIBLE'
    hidden=dict(treatment);hidden['shared_numeric_rule_logic']=False
    assert controlled_ablations(control,hidden)['reason']=='SHARED_LOGIC_UNDISCLOSED'
    other_budget=dict(treatment);other_budget['budget']={'resamples':100,'seed':1,'max_interval_width':0.1}
    assert controlled_ablations(control,other_budget)['reason']=='ABLATION_BUDGET_MISMATCH'
    assert controlled_ablations(control,{'factor':'weights'})['status']=='INELIGIBLE'


def test_partial_improvement():
    import importlib.util
    path=ROOT/'scripts/compare_scoring_candidates.py'
    spec=importlib.util.spec_from_file_location('scoring_partial',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    protocol={'schema_version':'scoring-comparison-v2','primary_claim':'partial_credit_improvement',
        'bootstrap_resamples':10000,'seed':20260912,'cluster':'question_family',
        'weighting':'criterion','minimum_responses':600,'minimum_families':60,
        'minimum_zero':150,'minimum_partial':150,'max_interval_width':0.1,
        'locked_at':'2026-09-01T00:00:00Z','confirmation_sealed_at':'2026-08-30T00:00:00Z',
        'candidate_selected_at':'2026-09-02T00:00:00Z','results_started_at':'2026-09-03T00:00:00Z',
        'confirmation_use_count':1}
    rows=[]
    for i in range(600):
        gold=0 if i%4==0 else 50 if i%4==1 else 100
        rows.append({'id':f'r{i}','criterion_id':'c1','question_family':f'f{i//10}',
            'gold_ticks':gold,'max_ticks':100,'predicted_ticks':gold,'abstained':False})
    baseline=copy.deepcopy(rows)
    for row in baseline:
        if row['gold_ticks']==50:row['predicted_ticks']=0
    verdict=module.partial_improvement(module.compare(protocol,baseline,rows))
    assert verdict['status']=='ELIGIBLE'
    assert verdict['partial_relative_reduction']>=0.20 and verdict['partial_delta_ci95'][1]<0
    assert verdict['superiority_claim'] is False and verdict['serving_authorized'] is False
    unchanged=module.partial_improvement(module.compare(protocol,baseline,baseline))
    assert unchanged['status']=='INCONCLUSIVE' and unchanged['reason']=='IMPROVEMENT_THRESHOLD_NOT_MET'
    small=module.partial_improvement(module.compare(protocol,baseline[:10],rows[:10]))
    assert small['status']=='INCONCLUSIVE'
    binary={'status':'ELIGIBLE','partial_relative_reduction':None,'partial_delta_ci95':[0,0],
            'false_award_delta':0,'false_award_delta_ci95':[0,0]}
    assert module.partial_improvement(binary)['status']=='INELIGIBLE'
    assert module.partial_improvement({'status':'ELIGIBLE','partial_relative_reduction':0.5,
        'partial_delta_ci95':[-0.4,-0.1],'false_award_delta':0.05,'false_award_delta_ci95':[0.0,0.05]})[
            'status']=='INCONCLUSIVE'


def test_performance_budget():
    from scripts.benchmark_scoring_runtime import performance_budget, run_benchmark
    attempts=[{'outcome':'SUCCESS','latency_ms':10.0,'cold':True,'clauses':1,'criteria':1},
              {'outcome':'SUCCESS','latency_ms':12.0,'cold':False,'clauses':4,'criteria':4},
              {'outcome':'FAILED','latency_ms':30.0,'cold':False,'retries':1,'clauses':16,'criteria':8},
              {'outcome':'INVALID','latency_ms':5.0,'cold':False,'clauses':64,'criteria':8},
              {'outcome':'TRUNCATED','latency_ms':7.0,'cold':False,'clauses':64,'criteria':8}]
    report=performance_budget(attempts,'cpu-test',minimum_attempts=5)
    assert report['status']=='ELIGIBLE'
    assert report['attempts']==5 and report['failures']==3 and report['retries']==1
    assert report['cost_denominator']=='ALL_ATTEMPTS' and report['success_only_denominator'] is False
    assert report['terminal_outcomes']=={'FAILED':1,'INVALID':1,'SUCCESS':2,'TRUNCATED':1}
    assert report['p95_ms']>=report['p50_ms']
    assert performance_budget(attempts,'cpu-test',minimum_attempts=1000)['status']=='INCONCLUSIVE'
    assert performance_budget([{'outcome':'SUCCESS'}],'cpu-test')['reason']=='ATTEMPT_RECORD_INVALID'
    assert performance_budget([],'cpu-test')['reason']=='ATTEMPTS_REQUIRED'
    assert performance_budget(attempts,'')['reason']=='HARDWARE_UNNAMED'
    live=run_benchmark(4,'cpu-test')
    assert live['attempts']==4 and live['failures']==0 and live['status']=='ELIGIBLE'
    assert live['qualification']=='LOCAL_IMPLEMENTATION_ONLY' and live['serving_authorized'] is False
