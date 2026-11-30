#!/usr/bin/env python3
"""Validate evaluation custody before publishing a usable data admission."""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from ml.data_custody import validate_scoring_data
from khtn.governance.scoring_acceptance import strict_json, file_sha256
from khtn.governance.scoring_execution import atomic_json


class _Reject(Exception):
    def __init__(self, reason, exit_code=2):
        super().__init__(reason)
        self.reason = reason
        self.exit_code = exit_code


def _reviewer_authority(entry):
    if not isinstance(entry, dict):
        raise _Reject('REVIEWER_UNKNOWN')
    if entry.get('kind') != 'HUMAN':
        raise _Reject('REVIEWER_NOT_HUMAN')
    if entry.get('subject_qualified') is not True:
        raise _Reject('REVIEWER_NOT_QUALIFIED')
    if entry.get('active') is not True:
        raise _Reject('REVIEWER_INACTIVE')
    if entry.get('independent') is not True:
        raise _Reject('REVIEWER_NOT_INDEPENDENT')
    return entry.get('person_id') or entry.get('reviewer_id')


def validate_split_custody(rows, reviews=None, reviewers=None, source_families=None):
    import hashlib
    import re
    import unicodedata
    from datetime import datetime, timezone
    from difflib import SequenceMatcher
    errors=[];families={};questions=[]
    reviews=reviews or []
    if source_families is None:
        return [{'reason':'SOURCE_FAMILY_REGISTRY_REQUIRED','exit_code':4}]
    if 'reviewers' in (reviewers or {}):
        entries=reviewers.get('reviewers');revision=reviewers.get('revision')
        expires_at=reviewers.get('expires_at');scope=reviewers.get('scope')
    else:
        entries=reviewers or {};revision=(reviewers or {}).get('revision')
        expires_at=None;scope=None
    if not isinstance(entries,dict):
        entries={}
    def normalized(text):
        return ' '.join(re.findall(r'\w+',unicodedata.normalize('NFKC',text).casefold()))
    def digest(row):
        return hashlib.sha256(json.dumps(row,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
    def canonical_family(row):
        key=f"{row.get('source_id')}:{row.get('source_record_id')}"
        entry=source_families.get(key)
        if entry is None:
            raise _Reject('SOURCE_FAMILY_UNBOUND',4)
        value=entry if isinstance(entry,str) else entry.get('canonical_family')
        if not isinstance(value,str) or not value.strip():
            raise _Reject('SOURCE_FAMILY_UNBOUND',4)
        return value
    def reviewer_person(identity):
        entry=entries.get(identity) if isinstance(identity,str) else None
        if isinstance(entry,dict):
            return entry.get('person_id') or identity
        return identity
    def authority(identity):
        entry=entries.get(identity)
        if entry is None:raise _Reject('REVIEWER_UNKNOWN',4)
        if entry.get('kind')!='HUMAN':raise _Reject('REVIEWER_NOT_HUMAN',2)
        if entry.get('subject_qualified') is not True:raise _Reject('REVIEWER_NOT_QUALIFIED',2)
        if entry.get('active') is not True:raise _Reject('REVIEWER_INACTIVE',2)
        if entry.get('independent') is not True:raise _Reject('REVIEWER_NOT_INDEPENDENT',2)
        return entry.get('person_id') or identity
    def registry_rejection():
        if revision is None or not str(revision).strip():
            return ('REVIEWER_REGISTRY_REVISION_MISSING',4)
        if expires_at is not None:
            try:
                stamp=datetime.fromisoformat(str(expires_at).replace('Z','+00:00'))
                if stamp.tzinfo is None or stamp<=datetime.now(timezone.utc):
                    return ('REVIEWER_REGISTRY_EXPIRED',4)
            except (TypeError,ValueError):
                return ('ANNOTATION_REGISTRY_INVALID',2)
        if scope is not None and 'split_custody' not in scope:
            return ('REVIEWER_REGISTRY_OUT_OF_SCOPE',4)
        return None
    for row in rows:
        try:
            if row['source_sha256']=='9528fd00a071ace6c2eac3c5662e96e512d1c6ffbdb78ae608ebaa22e81a3b65' and row['split']!='regression':
                errors.append({'reason':'CONSUMED_REGRESSION_CORPUS','exit_code':2,'row_id':row['id']})
            canonical=canonical_family(row)
            fields=[('question_family',row['question_family']),('rubric_family',row['rubric_family']),
                    ('source_template_family',row['source_template_family'])]
            if canonical is not None:
                fields.append(('canonical_family',canonical))
            for field,value in fields:
                key=(field,value);previous=families.setdefault(key,row['split'])
                if previous!=row['split']:
                    errors.append({'reason':'SPLIT_FAMILY_OVERLAP','exit_code':2,'row_id':row['id'],'field':field})
            question=normalized(row['content']['question'])
            if not question:raise ValueError('empty question')
            for other,text in questions:
                if row['split']==other['split']:continue
                if question==text:
                    errors.append({'reason':'NORMALIZED_DUPLICATE','exit_code':2,'row_ids':[other['id'],row['id']]})
                elif SequenceMatcher(None,question,text,autojunk=False).ratio()>=0.9:
                    reviewed=False;rejection=None;persons=[]
                    matching=[item for item in reviews
                              if set(item.get('row_ids',[]))=={row['id'],other['id']}]
                    if not matching:
                        rejection=('NEAR_DUPLICATE_REVIEW_REQUIRED',4)
                    else:
                        rejection=registry_rejection()
                    if matching and rejection is None:
                        for review in matching:
                            if review.get('decision')!='DISTINCT_FAMILIES':
                                continue
                            try:
                                if review.get('row_sha256')!={row['id']:digest(row),other['id']:digest(other)}:
                                    raise _Reject('REVIEW_BINDING_MISMATCH',2)
                                if str(review.get('registry_revision'))!=str(revision):
                                    raise _Reject('REVIEWER_REGISTRY_REVISION_MISMATCH',2)
                                if not (isinstance(review.get('rationale'),str) and review['rationale'].strip()):
                                    raise _Reject('NEAR_DUPLICATE_REVIEW_REQUIRED',4)
                                person=authority(review.get('reviewer_id'))
                                author_person=reviewer_person(row.get('author_id'))
                                if person==row.get('author_id') or person==author_person:
                                    raise _Reject('REVIEWER_AUTHOR_CONFLICT',2)
                                persons.append(person);reviewed=True
                            except _Reject as exc:
                                reviewed=False;rejection=(exc.reason,exc.exit_code);break
                    if reviewed and len(set(persons))!=len(persons):
                        reviewed=False;rejection=('REVIEWER_IDENTITY_DUPLICATE',2)
                    if not reviewed:
                        reason,code=rejection or ('NEAR_DUPLICATE_REVIEW_REQUIRED',4)
                        errors.append({'reason':reason,'exit_code':code,'row_ids':[other['id'],row['id']]})
            questions.append((row,question))
        except _Reject as exc:
            errors.append({'reason':exc.reason,'exit_code':exc.exit_code,'row_id':row.get('id')})
        except (KeyError,TypeError,ValueError):
            errors.append({'reason':'SPLIT_INVENTORY_INVALID','exit_code':2})
    return errors


AGREEMENT_SCHEMA='scoring-agreement-metrics-v1'
AGREEMENT_WEIGHTING='linear_ordinal_distance'
AGREEMENT_MINIMUM_PAIRS=4


def _fraction_json(value):
    from fractions import Fraction
    value=Fraction(value)
    return value.numerator if value.denominator==1 else float(value)


def _agreement_metric(name,numerator,denominator,*,reason='ZERO_DENOMINATOR'):
    from fractions import Fraction
    numerator=Fraction(numerator)
    denominator=int(denominator)
    value=float(numerator/denominator) if denominator else None
    return {'name':name,'numerator':_fraction_json(numerator),'denominator':denominator,
            'value':value,'undefined_reason':None if denominator else reason}


def _validated_pairs(pairs):
    validated=[]
    for pair in pairs:
        if not isinstance(pair,dict):
            raise ValueError('AGREEMENT_PAIR_INVALID')
        left=pair.get('left')
        right=pair.get('right')
        maximum=pair.get('maximum')
        minimum=pair.get('minimum',0)
        if (type(left) is not int or type(right) is not int or type(maximum) is not int
                or type(minimum) is not int or maximum<=minimum or left<minimum or left>maximum
                or right<minimum or right>maximum):
            raise ValueError('AGREEMENT_PAIR_INVALID')
        validated.append({'left':left,'right':right,'maximum':maximum,'minimum':minimum,
                          'slice':pair.get('slice') or 'all'})
    return validated


def exact_agreement(pairs):
    validated=_validated_pairs(pairs)
    agreed=sum(1 for pair in validated if pair['left']==pair['right'])
    return _agreement_metric('exact_agreement',agreed,len(validated))


def ordinal_weighted_agreement(pairs):
    from fractions import Fraction
    from ml.ordinal_calibration import ordinal_distance_weight
    validated=_validated_pairs(pairs)
    weights=sum((ordinal_distance_weight(abs(pair['left']-pair['right']),
                                         pair['maximum']-pair['minimum']) for pair in validated),Fraction())
    return _agreement_metric('ordinal_weighted_agreement',weights,len(validated))


def normalized_absolute_difference(pairs):
    from fractions import Fraction
    from ml.ordinal_calibration import ordinal_distance_weight
    validated=_validated_pairs(pairs)
    total=len(validated)
    penalties=Fraction(total)-sum((ordinal_distance_weight(abs(pair['left']-pair['right']),
                                 pair['maximum']-pair['minimum']) for pair in validated),Fraction())
    return _agreement_metric('normalized_absolute_difference',penalties,total)


weighted_agreement=ordinal_weighted_agreement
normalized_error=normalized_absolute_difference


def chance_adjusted_weighted_agreement(pairs,*,minimum_pairs=AGREEMENT_MINIMUM_PAIRS):
    from fractions import Fraction
    validated=_validated_pairs(pairs)
    total=len(validated)
    blank={'name':'chance_adjusted_weighted_agreement','numerator':None,'denominator':total,
           'value':None,'observed_agreement':None,'expected_agreement':None,
           'undefined_reason':None,'minimum_pairs':minimum_pairs}
    if not validated or total<minimum_pairs:
        return {**blank,'undefined_reason':'INSUFFICIENT_PRECISION'}
    spans={pair['maximum']-pair['minimum'] for pair in validated}
    if len(spans)!=1:
        return {**blank,'undefined_reason':'INCONSISTENT_SCALE'}
    span=spans.pop()
    left={}
    right={}
    for pair in validated:
        left[pair['left']]=left.get(pair['left'],0)+1
        right[pair['right']]=right.get(pair['right'],0)+1
    categories=sorted(set(left)|set(right))
    observed_penalty=Fraction(sum(abs(pair['left']-pair['right']) for pair in validated),total)
    expected_penalty=Fraction(sum(abs(a-b)*left[a]*right[b] for a in categories for b in categories),
                              total*total)
    if expected_penalty==0:
        return {**blank,'undefined_reason':'ZERO_EXPECTED_AGREEMENT_DENOMINATOR','span':span}
    value=Fraction(1)-observed_penalty/expected_penalty
    return {**blank,'numerator':_fraction_json(value),'value':float(value),
            'observed_agreement':float(1-observed_penalty/span),
            'expected_agreement':float(1-expected_penalty/span),'span':span}


def _agreement_summary(group,minimum_pairs):
    return {'denominator':len(group),
            'precision':'SUFFICIENT' if len(group)>=minimum_pairs else 'INSUFFICIENT',
            'exact_agreement':exact_agreement(group),
            'ordinal_weighted_agreement':ordinal_weighted_agreement(group),
            'normalized_absolute_difference':normalized_absolute_difference(group),
            'chance_adjusted_weighted_agreement':chance_adjusted_weighted_agreement(
                group,minimum_pairs=minimum_pairs)}


def agreement_report(pairs,*,minimum_pairs=AGREEMENT_MINIMUM_PAIRS):
    validated=_validated_pairs(pairs)
    grouped={}
    for pair in validated:
        grouped.setdefault(pair['slice'],[]).append(pair)
    report=_agreement_summary(validated,minimum_pairs)
    report.update(schema_version=AGREEMENT_SCHEMA,weighting=AGREEMENT_WEIGHTING,
                  agreement_basis='pre_adjudication_initial_ratings',adjudication_used=False,
                  source='independent_labels',minimum_pairs=minimum_pairs,
                  per_slice={name:_agreement_summary(group,minimum_pairs)
                             for name,group in sorted(grouped.items())})
    return report


def validate_human_annotation(rows, annotations, reviewers, events=None):
    """Verify independent review records; registry authority and event receipts
    are external inputs. This proves mechanical binding only and never establishes
    authentic real-world reviewer authority."""
    from datetime import datetime, timezone
    import hashlib
    errors=[];pairs=0;agreed=0;reviewed=0;review_inventory=[];rating_pairs=[]
    if not isinstance(rows,list) or not rows or not isinstance(annotations,dict) or not isinstance(reviewers,dict):
        return [{'reason':'ANNOTATION_INVALID','exit_code':2}],{}
    events=events if isinstance(events,dict) else {}
    if 'reviewers' in reviewers:
        entries=reviewers.get('reviewers');revision=reviewers.get('revision')
        expires_at=reviewers.get('expires_at');scope=reviewers.get('scope')
    else:
        entries=reviewers;revision=reviewers.get('revision');expires_at=None;scope=None
    if not isinstance(entries,dict) or not entries:
        return [{'reason':'ANNOTATION_REGISTRY_INVALID','exit_code':2}],{}
    if revision is None or not str(revision).strip():
        return [{'reason':'REVIEWER_REGISTRY_REVISION_MISSING','exit_code':4}],{}
    def canonical(value):
        return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
    def digest(value):
        return hashlib.sha256(canonical(value)).hexdigest()
    def timestamp(value):
        stamp=datetime.fromisoformat(value.replace('Z','+00:00'))
        if stamp.tzinfo is None or stamp>datetime.now(timezone.utc):
            raise _Reject('ANNOTATION_TIMESTAMP_INVALID')
        return stamp
    if expires_at is not None:
        try:
            if timestamp(expires_at)<=datetime.now(timezone.utc):
                return [{'reason':'REVIEWER_REGISTRY_EXPIRED','exit_code':4}],{}
        except (TypeError,ValueError):
            return [{'reason':'ANNOTATION_REGISTRY_INVALID','exit_code':2}],{}
    if scope is not None and 'human_annotation' not in scope:
        return [{'reason':'REVIEWER_REGISTRY_OUT_OF_SCOPE','exit_code':4}],{}
    def person_identity(identity):
        entry=entries.get(identity) if isinstance(identity,str) else None
        if isinstance(entry,dict):
            return entry.get('person_id') or identity
        return identity
    def authority(identity):
        entry=entries.get(identity)
        if entry is None:raise _Reject('REVIEWER_UNKNOWN')
        if entry.get('kind')!='HUMAN':raise _Reject('REVIEWER_NOT_HUMAN')
        if entry.get('subject_qualified') is not True:raise _Reject('REVIEWER_NOT_QUALIFIED')
        if entry.get('active') is not True:raise _Reject('REVIEWER_INACTIVE')
        if entry.get('independent') is not True:raise _Reject('REVIEWER_NOT_INDEPENDENT')
        return entry.get('person_id') or identity
    def rating_digest(review):
        return digest({'reviewer_id':review['reviewer_id'],'row_sha256':review['row_sha256'],
                       'rubric_revision':review['rubric_revision'],'ticks':review['ticks']})
    def event(receipt_id,kind,review,row,row_digest):
        record=events.get(receipt_id)
        if not isinstance(record,dict):raise _Reject('BLIND_RECEIPT_MISSING',4)
        if (record.get('event_type')!=kind or record.get('reviewer_id')!=review['reviewer_id']
                or record.get('row_sha256')!=row_digest
                or record.get('rubric_revision')!=row['rubric_revision']
                or record.get('rating_sha256')!=rating_digest(review)
                or str(record.get('registry_revision'))!=str(revision)):
            raise _Reject('BLIND_RECEIPT_MISMATCH')
        if type(record.get('sequence')) is not int:
            raise _Reject('BLIND_RECEIPT_MISMATCH')
        return record
    if set(annotations)!={r.get('id') for r in rows}:
        errors.append({'reason':'ANNOTATION_INVENTORY_MISMATCH','exit_code':2})
    for row in rows:
        try:
            if row['authentic'] is not True or row['origin']!='AUTHENTIC':
                raise _Reject('AUTHENTIC_EVIDENCE_REQUIRED',4)
            row_digest=digest(row)
            annotation=annotations[row['id']];reviews=annotation['reviews']
            allowed=row['content']['allowed_ticks']
            if (not isinstance(allowed,dict) or not allowed or any(
                not isinstance(values,list) or not values or any(type(t) is not int or t<0 for t in values)
                or values!=sorted(set(values)) for values in allowed.values())):
                raise _Reject('RUBRIC_TICKS_INVALID')
            if annotation['allowed_ticks']!=allowed:raise _Reject('RUBRIC_BINDING_MISMATCH')
            if set(annotation)!={'reviews','adjudication','allowed_ticks'}:
                raise _Reject('ANNOTATION_INVENTORY_MISMATCH')
            author=row.get('author_id')
            author_person=person_identity(author)
            if len(reviews)!=2 or len({r['reviewer_id'] for r in reviews})!=2:
                raise _Reject('REVIEWER_INDEPENDENCE_REQUIRED')
            def ticks(record):
                values=record['ticks']
                if (not isinstance(values,dict) or set(values)!=set(allowed)
                        or any(type(v) is not int or v not in allowed[k] for k,v in values.items())):
                    raise _Reject('RATING_TICKS_INVALID')
                if record['row_sha256']!=row_digest:raise _Reject('REVIEW_BINDING_MISMATCH')
                if record.get('rubric_revision')!=row['rubric_revision']:
                    raise _Reject('REVIEW_BINDING_MISMATCH')
                if str(record.get('registry_revision'))!=str(revision):
                    raise _Reject('REVIEWER_REGISTRY_REVISION_MISMATCH')
            persons=set()
            for review in reviews:
                ticks(review)
                if review['reviewer_id']==author:raise _Reject('REVIEWER_AUTHOR_CONFLICT')
                person=authority(review['reviewer_id'])
                if person==author or person==author_person:raise _Reject('REVIEWER_AUTHOR_CONFLICT')
                persons.add(person)
                if review.get('rating_sha256')!=rating_digest(review):
                    raise _Reject('RATING_DIGEST_MISMATCH')
                if timestamp(review['blind_commit_at'])>=timestamp(review['model_reveal_at']):
                    raise _Reject('BLIND_ORDER_INVALID')
                commit=event(review.get('blind_commit_receipt'),'COMMIT',review,row,row_digest)
                reveal=event(review.get('model_reveal_receipt'),'REVEAL',review,row,row_digest)
                if commit['sequence']>=reveal['sequence']:raise _Reject('BLIND_ORDER_INVALID')
            if len(persons)!=2:raise _Reject('REVIEWER_IDENTITY_DUPLICATE')
            judge=annotation['adjudication'];ticks(judge)
            if judge['reviewer_id'] in {r['reviewer_id'] for r in reviews}:
                raise _Reject('ADJUDICATOR_IS_REVIEWER')
            if judge['reviewer_id']==author:
                raise _Reject('REVIEWER_AUTHOR_CONFLICT')
            judge_person=authority(judge['reviewer_id'])
            if judge_person in persons:
                raise _Reject('ADJUDICATOR_IS_REVIEWER')
            if judge_person==author or judge_person==author_person:
                raise _Reject('REVIEWER_AUTHOR_CONFLICT')
            if (not isinstance(judge['reason'],str) or not judge['reason'].strip()
                    or timestamp(judge['reviewed_at'])<max(timestamp(r['blind_commit_at']) for r in reviews)):
                raise _Reject('ADJUDICATION_INVALID')
            pairs+=len(allowed)
            agreed+=sum(reviews[0]['ticks'][key]==reviews[1]['ticks'][key] for key in allowed)
            for key in allowed:
                if max(allowed[key])>min(allowed[key]):
                    rating_pairs.append({'left':reviews[0]['ticks'][key],'right':reviews[1]['ticks'][key],
                                         'maximum':max(allowed[key]),'minimum':min(allowed[key]),
                                         'slice':row.get('question_family') or 'all'})
            reviewed+=1
            review_inventory.append({'row_id':row['id'],'reviewers':[
                {'reviewer_id':review['reviewer_id'],'ticks':dict(review['ticks']),
                 'rating_sha256':review['rating_sha256']} for review in reviews],
                'adjudication':{'reviewer_id':judge['reviewer_id'],'ticks':dict(judge['ticks'])}})
        except _Reject as exc:
            errors.append({'reason':exc.reason,'exit_code':exc.exit_code,'row_id':row.get('id')})
        except (KeyError,TypeError,ValueError,AttributeError):
            errors.append({'reason':'ANNOTATION_INVALID','exit_code':2,'row_id':row.get('id')})
    return errors,{'double_reviewed_rows':reviewed,'criterion_pairs':pairs,
                   'exact_agreements':agreed,'exact_agreement_rate':agreed/pairs if pairs else None,
                   'agreement_basis':'pre_adjudication_initial_ratings',
                   'independent_agreement':agreement_report(rating_pairs) if rating_pairs else None,
                   'review_inventory':review_inventory}


def build_split_receipt(rows, source_families=None):
    receipt={}
    for row in rows:
        key=f"{row.get('source_id')}:{row.get('source_record_id')}"
        entry=(source_families or {}).get(key)
        if isinstance(entry,str):
            family=entry
        elif isinstance(entry,dict):
            family=entry.get('canonical_family')
        else:
            family=None
        receipt[key]={'question_family':row.get('question_family'),'rubric_family':row.get('rubric_family'),
                      'canonical_family':family,'rubric_revision':row.get('rubric_revision'),
                      'split':row.get('split'),'content_sha256':_canonical_digest(row.get('content')),
                      'row_sha256':_canonical_digest(row)}
    return receipt


SPLIT_ADMISSION_SCHEMA='scoring-split-admission-v1'
SPLIT_ACCESS_SCHEMA='scoring-split-access-v1'


def _canonical_digest(value):
    import hashlib
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()


def seal_split_admission(split_receipt, source_family_registry_sha256, *, sealed_at):
    if not isinstance(split_receipt,dict) or not split_receipt:
        raise _Reject('SPLIT_ADMISSION_INVALID',2)
    return {'schema_version':SPLIT_ADMISSION_SCHEMA,'status':'SEALED','sealed_at':sealed_at,
            'split_receipt':split_receipt,'split_receipt_sha256':_canonical_digest(split_receipt),
            'source_family_registry_sha256':source_family_registry_sha256,
            'serving_authorized':False}


def _atomic_replace_json(path, value):
    import os
    import tempfile
    path=Path(path)
    fd,name=tempfile.mkstemp(prefix='.'+path.name,suffix='.partial',dir=str(path.parent))
    temp=Path(name)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as handle:
            json.dump(value,handle,ensure_ascii=False,sort_keys=True,allow_nan=False)
            handle.write('\n');handle.flush();os.fsync(handle.fileno())
        os.replace(temp,path)
    finally:
        if temp.exists():temp.unlink()


def load_split_admission(admission_path):
    from khtn.governance.scoring_acceptance import strict_json
    admission_path=Path(admission_path)
    if not admission_path.is_file():
        raise _Reject('SPLIT_ADMISSION_MISSING',4)
    admission=strict_json(admission_path)
    if (not isinstance(admission,dict) or admission.get('schema_version')!=SPLIT_ADMISSION_SCHEMA
            or admission.get('status')!='SEALED' or not admission.get('sealed_at')):
        raise _Reject('SPLIT_ADMISSION_INVALID',2)
    return admission


def verify_split_binding(split_receipt_path, corpus_path, admission):
    from khtn.governance.scoring_acceptance import strict_json
    receipt_path=Path(split_receipt_path);corpus_path=Path(corpus_path)
    receipt=strict_json(receipt_path)
    if isinstance(receipt,dict) and isinstance(receipt.get('split_receipt'),dict):
        receipt=receipt['split_receipt']
    if _canonical_digest(receipt)!=admission.get('split_receipt_sha256'):
        raise _Reject('SPLIT_RECEIPT_CHANGED',2)
    if not isinstance(receipt,dict) or not receipt:
        raise _Reject('SPLIT_ADMISSION_INVALID',2)
    if not corpus_path.is_file():
        raise _Reject('SPLIT_CORPUS_CHANGED',2)
    rows=[json.loads(line) for line in corpus_path.read_text(encoding='utf-8').splitlines() if line.strip()]
    if not rows:
        raise _Reject('SPLIT_CORPUS_CHANGED',2)
    corpus_keys=[]
    for row in rows:
        source_id=row.get('source_id');source_record_id=row.get('source_record_id')
        if (not isinstance(source_id,str) or not source_id.strip()
                or not isinstance(source_record_id,str) or not source_record_id.strip()):
            raise _Reject('SPLIT_CORPUS_IDENTITY_INVALID',2)
        key=f"{source_id}:{source_record_id}"
        corpus_keys.append(key)
        entry=receipt.get(key)
        if not isinstance(entry,dict):
            raise _Reject('SPLIT_CORPUS_CHANGED',2)
        if (entry.get('split')!=row.get('split')
                or entry.get('question_family')!=row.get('question_family')
                or entry.get('rubric_family')!=row.get('rubric_family')
                or entry.get('rubric_revision')!=row.get('rubric_revision')
                or entry.get('content_sha256')!=_canonical_digest(row.get('content'))
                or entry.get('row_sha256')!=_canonical_digest(row)):
            raise _Reject('SPLIT_CORPUS_CHANGED',2)
        if not isinstance(entry.get('canonical_family'),str) or not entry['canonical_family'].strip():
            raise _Reject('SPLIT_FAMILY_UNBOUND',4)
    if len(corpus_keys)!=len(set(corpus_keys)) or set(corpus_keys)!=set(receipt):
        raise _Reject('SPLIT_CORPUS_CHANGED',2)
    return receipt


def _load_access_entries(log_path, admission):
    from datetime import datetime
    from khtn.governance.scoring_acceptance import strict_json
    log_path=Path(log_path)
    if not log_path.is_file():
        return []
    document=strict_json(log_path)
    entries=document.get('entries') if isinstance(document,dict) else None
    if not isinstance(entries,list):
        raise _Reject('SPLIT_ACCESS_INVALID',2)
    try:
        sealed=datetime.fromisoformat(str(admission['sealed_at']).replace('Z','+00:00'))
    except (TypeError,ValueError):
        raise _Reject('SPLIT_ADMISSION_INVALID',2) from None
    for prior in entries:
        try:
            accessed=datetime.fromisoformat(str(prior.get('accessed_at')).replace('Z','+00:00'))
        except (TypeError,ValueError):
            raise _Reject('SPLIT_ACCESS_INVALID',2) from None
        if accessed<sealed:
            raise _Reject('SPLIT_ACCESS_BEFORE_SEALING',2)
    return entries


def consume_split_receipt(split_receipt_path, corpus_path, admission_path, access_log_path):
    import fcntl
    import os
    import time
    from datetime import datetime, timezone
    from khtn.governance.scoring_execution import sha
    receipt_path=Path(split_receipt_path);corpus_path=Path(corpus_path)
    admission_path=Path(admission_path);log_path=Path(access_log_path)
    if not receipt_path.is_file() or not admission_path.is_file():
        raise _Reject('SPLIT_ADMISSION_MISSING',4)
    admission=load_split_admission(admission_path)
    verify_split_binding(receipt_path,corpus_path,admission)
    log_path.parent.mkdir(parents=True,exist_ok=True)
    lock_path=log_path.parent/(log_path.name+'.lock')
    with lock_path.open('a+') as lock_handle:
        fcntl.flock(lock_handle,fcntl.LOCK_EX)
        try:
            entries=_load_access_entries(log_path,admission)
            delay=os.environ.get('KHTN_ACCESS_LOG_TEST_DELAY')
            if delay:
                time.sleep(float(delay))
            entry={'sequence':len(entries)+1,'split_receipt_sha256':admission['split_receipt_sha256'],
                   'source_family_registry_sha256':admission.get('source_family_registry_sha256'),
                   'corpus_sha256':sha(corpus_path),'sealed_at':admission['sealed_at'],
                   'accessed_at':datetime.now(timezone.utc).isoformat(),'serving_authorized':False}
            _atomic_replace_json(log_path,{'schema_version':SPLIT_ACCESS_SCHEMA,'entries':[*entries,entry]})
            return entry
        finally:
            fcntl.flock(lock_handle,fcntl.LOCK_UN)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rows',type=Path,required=True)
    parser.add_argument('--sources',type=Path,required=True)
    parser.add_argument('--repo-root',type=Path,default=ROOT)
    parser.add_argument('--check',choices=['provenance','splits','annotation'],required=True)
    parser.add_argument('--near-duplicate-reviews',type=Path)
    parser.add_argument('--source-families',type=Path)
    parser.add_argument('--reviewers',type=Path)
    parser.add_argument('--annotations',type=Path)
    parser.add_argument('--authority-events',type=Path)
    parser.add_argument('--purpose',choices=['evaluation','training','regression'],default='evaluation')
    parser.add_argument('--require-authentic',action='store_true')
    parser.add_argument('--split-admission',type=Path)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    source_families=None
    try:
        agreement=None
        split_receipt=None
        rows=strict_json(args.rows);sources=strict_json(args.sources)
        source_families=strict_json(args.source_families) if args.source_families else None
        errors=validate_scoring_data(rows,sources,args.repo_root,purpose=args.purpose,
                                     require_authentic=args.require_authentic)
        if not errors and args.check=='splits':
            if args.source_families is None:
                errors=[{'reason':'SOURCE_FAMILY_REGISTRY_REQUIRED','exit_code':4}]
            else:
                errors=validate_split_custody(rows,
                    strict_json(args.near_duplicate_reviews) if args.near_duplicate_reviews else None,
                    strict_json(args.reviewers) if args.reviewers else None,
                    source_families)
        if not errors and args.check=='annotation':
            if args.annotations is None or args.reviewers is None:
                errors=[{'reason':'HUMAN_REVIEWS_REQUIRED','exit_code':4}]
            else:
                errors,agreement=validate_human_annotation(rows,strict_json(args.annotations),
                    strict_json(args.reviewers),
                    strict_json(args.authority_events) if args.authority_events else None)
        inputs={str(p.resolve()):file_sha256(p) for p in
                (args.rows,args.sources,args.near_duplicate_reviews,args.source_families,
                 args.reviewers,args.annotations,args.authority_events) if p is not None}
        from khtn.governance.scoring_acceptance import confined_path
        for source in sources.values():
            path=confined_path(args.repo_root,source['path'])
            digest=file_sha256(path)
            inputs[str(path)]=digest
            if digest!=source['sha256']:errors.append({'reason':'SOURCE_HASH_MISMATCH','exit_code':2})
    except (OSError,ValueError,TypeError,KeyError,AttributeError):
        agreement=None
        errors=[{'reason':'DATA_POLICY_INVALID','exit_code':3}];inputs={}
    code=next((value for value in (3,2,4) if any(e['exit_code']==value for e in errors)),0)
    split_admission_sha256=None
    if args.check=='splits' and code==0:
        split_receipt=build_split_receipt(rows,source_families)
        if args.split_admission is not None:
            from datetime import datetime, timezone
            registry_sha=file_sha256(args.source_families)
            admission=seal_split_admission(split_receipt,registry_sha,
                                           sealed_at=datetime.now(timezone.utc).isoformat())
            args.split_admission.parent.mkdir(parents=True,exist_ok=True)
            atomic_json(args.split_admission,admission)
            split_admission_sha256=_canonical_digest(admission)
    result={'schema_version':'scoring-data-admission-v2','scope':'data_admission' if args.check=='provenance' else 'split_custody' if args.check=='splits' else 'human_annotation',
            'status':{0:'ADMITTED',2:'REJECTED',3:'INVALID',4:'BLOCKED'}[code],'exit_code':code,
            'purpose':args.purpose,'errors':errors,'input_sha256':inputs,
            'source_family_registry_sha256':file_sha256(args.source_families) if args.source_families else None,
            'split_receipt':split_receipt,'split_admission_sha256':split_admission_sha256,
            'authentic_qualified':False,'annotation_validated':args.check=='annotation' and code==0,
            'agreement':agreement,'serving_authorized':False}
    try:
        args.output.parent.mkdir(parents=True,exist_ok=True)
        atomic_json(args.output,result)
    except (OSError,ValueError):
        print(json.dumps({'status':'INVALID','reason':'OUTPUT_EXISTS_OR_UNAVAILABLE'}));return 3
    print(json.dumps(result));return code


def scoring_coverage_report(contract_path, dataset_path):
    from scripts.build_scoring_coverage import build_coverage_report, load_contract, load_rows
    return build_coverage_report(load_contract(contract_path), load_rows(dataset_path))


def promotion_slice_report(rows, *, slice_field='slice', minimum_slice_responses=60):
    from scripts.compare_scoring_candidates import severe_error_report
    return severe_error_report(rows, slice_field=slice_field,
                               minimum_slice_responses=minimum_slice_responses)


if __name__=='__main__':raise SystemExit(main())
