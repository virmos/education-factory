"""Provenance validation before pair expansion; experimental data never passes acceptance."""
from collections import Counter,defaultdict
from datetime import datetime,timezone
from difflib import SequenceMatcher
import hashlib,json,re,unicodedata
from typing import Literal
from pydantic import BaseModel,ConfigDict,Field,ValidationError,model_validator
from khtn.domain.evidence import flagged
from khtn.governance.acceptance import digest


class Review(BaseModel):
    model_config=ConfigDict(extra='forbid')
    reviewer_id:str
    decision:Literal['agree','disagree']
    content_hash:str=Field(pattern='^[a-f0-9]{64}$')


class DiagnosticCheck(BaseModel):
    model_config=ConfigDict(extra='forbid')
    id:str=Field(min_length=1,max_length=120)
    prompt:str=Field(min_length=3,max_length=500)
    expected_signal:str=Field(min_length=1,max_length=500)
    follow_up_prompt:str=Field(min_length=3,max_length=500)


class PracticePlan(BaseModel):
    model_config=ConfigDict(extra='forbid')
    objective:str=Field(min_length=3,max_length=300)
    activity:str=Field(min_length=3,max_length=500)
    success_criterion:str=Field(min_length=3,max_length=300)
    estimated_minutes:int=Field(ge=1,le=60)


class Observation(BaseModel):
    model_config=ConfigDict(extra='forbid')
    id:str=Field(min_length=1,max_length=100)
    text:str=Field(min_length=3,max_length=500)
    content_version:str
    rights_id:str
    author_id:str
    source_family:str
    scenario_family:str
    paraphrase_origin:str
    source_pages:list[str]=Field(default_factory=list)
    labels:dict[str,Literal[0,1]]
    ambiguous:bool
    no_match:bool
    noisy:bool=False
    generated:bool
    split:Literal['train','dev','test','sealed_test','challenge']
    authored_at:datetime
    reviews:list[Review]=Field(default_factory=list)
    adjudication:Review|None=None
    data_origin:Literal['source-derived','synthetic','authentic']='synthetic'
    evidence_ids:list[str]=Field(default_factory=list)
    plausible_hypotheses:list[str]=Field(default_factory=list)
    diagnostic_check:DiagnosticCheck|None=None
    practice_plan:PracticePlan|None=None
    acceptable_conclusion:str|None=Field(default=None,max_length=500)
    uncertainty:str='not_assessed'

    @model_validator(mode='after')
    def valid(self):
        if self.authored_at.tzinfo is None:raise ValueError('aware date required')
        if self.no_match!=(not any(self.labels.values())):raise ValueError('no-match label inconsistent')
        if sum(self.labels.values())>1 and not self.ambiguous:raise ValueError('multi-concept ambiguity must be explicit')
        if flagged(self.text):raise ValueError('sensitive content')
        for k in ['rights_id','author_id','source_family','scenario_family','paraphrase_origin','content_version']:
            if not getattr(self,k).strip():raise ValueError('provenance required')
        if len(self.evidence_ids)!=len(set(self.evidence_ids)) or any(not e.strip() for e in self.evidence_ids):
            raise ValueError('evidence IDs must be distinct and nonempty')
        if self.data_origin=='source-derived' and not self.evidence_ids:
            raise ValueError('source-derived observation requires evidence IDs')
        if self.data_origin=='authentic' and self.generated:
            raise ValueError('authentic observation cannot be generated')
        if not self.uncertainty.strip():
            raise ValueError('uncertainty required')
        return self

    def review_hash(self):
        return digest(self.model_dump(mode='json',exclude={'reviews','adjudication','split'}))


def normalized(text):
    text=unicodedata.normalize('NFKD',text.casefold())
    text=''.join(c for c in text if not unicodedata.combining(c)).replace('đ','d')
    return ' '.join(re.findall(r'\w+',text))


def validate_dataset(raw,concept_ids,content_version,rights,reviewers,*,experimental=False,now=None,model_frozen_at=None,generated_cap=0,required_splits=('train','dev','test')):
    now=now or datetime.now(timezone.utc);errors=[];records=[]
    if not raw:errors.append({'id':None,'code':'EMPTY_DATASET'})
    for i,item in enumerate(raw):
        try:r=Observation.model_validate(item)
        except ValidationError:
            errors.append({'id':str(item.get('id',i)) if isinstance(item,dict) else str(i),'code':'RECORD_INVALID'});continue
        records.append(r)
        if set(r.labels)!=set(concept_ids) or r.content_version!=content_version:errors.append({'id':r.id,'code':'CONTENT_LABEL_MISMATCH'})
        if r.authored_at>now:errors.append({'id':r.id,'code':'FUTURE_AUTHORSHIP'})
        if r.split=='challenge' and (r.generated or not model_frozen_at or r.authored_at<=model_frozen_at):errors.append({'id':r.id,'code':'CHALLENGE_NOT_PROSPECTIVE'})
        right=rights.get(r.rights_id)
        if not experimental:
            try:
                valid=right and right['status']=='AUTHORIZED' and 'model-training' in right['purposes'] and right['evidence_sha256'] and right['authorizing_party'] and datetime.fromisoformat(right['starts_at'])<=now<datetime.fromisoformat(right['ends_at']) and content_version in right['content_versions']
            except (KeyError,TypeError,ValueError):valid=False
            if not valid:errors.append({'id':r.id,'code':'RIGHTS_UNVERIFIED'})
            signed=[]
            for review in r.reviews:
                authority=reviewers.get(review.reviewer_id,{})
                if authority.get('active') and authority.get('curriculum_reviewer') and review.reviewer_id!=r.author_id and review.content_hash==r.review_hash():signed.append(review)
            required=2 if r.split in {'test','sealed_test','challenge'} else 1
            if len({v.reviewer_id for v in signed})<required:errors.append({'id':r.id,'code':'REVIEW_MISSING'})
            if any(v.decision=='disagree' for v in signed):
                a=r.adjudication;authority=reviewers.get(a.reviewer_id,{}) if a else {}
                if not(a and a.decision=='agree' and authority.get('adjudicator') and authority.get('active') and a.content_hash==r.review_hash() and a.reviewer_id not in {r.author_id,*[v.reviewer_id for v in signed]}):errors.append({'id':r.id,'code':'UNRESOLVED_DISAGREEMENT'})
    counts=Counter(r.id for r in records)
    errors.extend({'id':k,'code':'DUPLICATE_ID'} for k,n in counts.items() if n>1)
    families=defaultdict(list)
    for r in records:
        for field in ['author_id','source_family','scenario_family','paraphrase_origin']:
            families[(field,getattr(r,field))].append(r)
        families[('text',normalized(r.text))].append(r)
    for (field,_),members in families.items():
        if len({r.split for r in members})>1:errors.append({'ids':sorted({r.id for r in members}),'code':'SPLIT_LEAKAGE','field':field})
    # Historical generator encoded split names as author identity. Renaming one
    # generator does not create independent authors; reject even diagnostics.
    generators=defaultdict(list)
    for r in records:
        if r.generated and r.author_id.startswith('codex-synthetic-generator-'):
            generator=re.sub(r'-(train|dev|test|challenge)$','',r.author_id)
            generators[generator].append(r)
    for members in generators.values():
        if len({r.split for r in members})>1:
            errors.append({'code':'GENERATOR_SPLIT_LEAKAGE','ids':sorted(r.id for r in members)})
    normalized_texts={r.id:normalized(r.text) for r in records}
    character_counts={r.id:Counter(normalized_texts[r.id]) for r in records}
    for i,a in enumerate(records):
        for b in records[i+1:]:
            if a.split==b.split:continue
            ta,tb=normalized_texts[a.id],normalized_texts[b.id]
            if ta==tb:continue # exact duplication already reported
            sa,sb=set(ta.split()),set(tb.split())
            jaccard=len(sa&sb)/max(len(sa|sb),1)
            length_ratio=min(len(ta),len(tb))/max(len(ta),len(tb),1)
            common_characters=sum((character_counts[a.id]&character_counts[b.id]).values())
            max_sequence_ratio=2*common_characters/max(len(ta)+len(tb),1)
            if jaccard>=.82 or (length_ratio>=.85 and max_sequence_ratio>=.92 and SequenceMatcher(None,ta,tb,autojunk=False).ratio()>=.92):
                errors.append({'ids':[a.id,b.id],'code':'NEAR_DUPLICATE_ACROSS_SPLITS'})
    source_pages=defaultdict(list)
    for r in records:
        for page in r.source_pages:source_pages[page].append(r)
    for page,members in source_pages.items():
        if len({r.split for r in members})>1:
            errors.append({'page':page,'code':'SOURCE_PAGE_SPLIT_LEAKAGE','splits':sorted({r.split for r in members})})
    generated=sum(r.generated for r in records)/max(len(records),1)
    if not experimental and generated>generated_cap:errors.append({'id':None,'code':'GENERATED_CAP_EXCEEDED'})
    split_counts=Counter(r.split for r in records)
    if any(not split_counts[s] for s in required_splits):errors.append({'id':None,'code':'SPLIT_EMPTY'})
    return {'valid':not errors,'acceptance_eligible':not errors and not experimental,'experimental':experimental,
            'record_count':len(records),'split_counts':dict(split_counts),'generated_fraction':generated,
            'origin_counts':dict(Counter(r.data_origin for r in records)),
            'source_page_split_overlap':sorted(page for page,members in source_pages.items() if len({r.split for r in members})>1),
            'dataset_hash':digest([r.model_dump(mode='json') for r in records]),'errors':errors},records


def expand_pairs(records,concepts,split):
    """Expansion cannot change an observation's split or treat pairs as samples."""
    return [{'observation_id':r.id,'text':r.text,'concept_id':cid,'description':description,'label':label,'split':r.split}
            for r in records if r.split==split for cid,label in sorted(r.labels.items()) for description in [concepts[cid]]]
