#!/usr/bin/env python3
"""PRE design/schema/math checks; no product or scientific acceptance claim."""
import copy
import json
from pathlib import Path
from jsonschema import Draft202012Validator,FormatChecker
from referencing import Registry,Resource
from pre_reference import rank,fallback,partition,digest,WEIGHTS,CATALOG
R=Path(__file__).resolve().parents[1]
def main():
 schemas={p.name:json.loads(p.read_text()) for p in (R/'contracts').glob('*.json')}
 registry=Registry()
 for d in schemas.values():registry=registry.with_resource(d['$id'],Resource.from_contents(d))
 def v(file,definition=None):return Draft202012Validator({'$ref':schemas[file]['$id']+('#/$defs/'+definition if definition else '')},registry=registry,format_checker=FormatChecker())
 checks=[]
 def check(ok,label):
  assert ok,label
  checks.append(label)
 def example(name):return json.loads((R/'examples'/name).read_text())
 for name,file,definition in [('pre-context.json','classroom-context-profile.json',None),('pre-annotation.json','curriculum-packet.json','PREAnnotation'),('pedagogical-recommendation.json','pedagogical-recommendation.json',None),('lesson-pre-45.json','lesson-plan-authoring.json','PlanContentV2'),('export-pre-45.json','export-cv5512.json','ExportProjectionV2')]:
  v(file,definition).validate(example(name));checks.append('schema:'+name)
 v('lesson-plan-authoring.json','GenerateRequestV2').validate({'concept_id':'solution'});checks.append('concept-only v2 request accepted')
 legacy={'class_id':example('pre-context.json')['class_id'],'concept_id':'solution','curriculum_version':'synthetic-lesson-v1','duration_minutes':45,'class_size':32,'dominant_pedagogy':'FIVE_E','title':'Test','notes':''}
 v('lesson-plan-authoring.json','GenerateRequest').validate(legacy);checks.append('legacy complete request accepted')
 for vector in example('pre-vectors.json')['vectors']:
  ranked,pruned=rank(vector['context'],vector['annotation']);expected=vector['expected_primary']
  if expected is None:check(not ranked,vector['id']+':empty')
  else:
   actual=ranked[0];check(actual['candidate_id']==expected['candidate_id'] and actual['score']==expected['score'],vector['id']+':winner/score')
   check([len(g['seats']) for g in actual['grouping']['groups']]==expected['group_sizes'],vector['id']+':partition')
  check(set(vector['expected_pruned'])<=set(x['candidate_id'] for x in pruned),vector['id']+':pruned')
  for c in ranked:
   check(c['score']==sum(WEIGHTS[k]*value for k,value in c['factors'].items()),vector['id']+':integer score '+c['candidate_id'])
   seats=[s for g in c['grouping']['groups'] for s in g['seats']]
   check(sorted(seats)==list(range(1,vector['context']['class_size']+1)),vector['id']+':seat conservation '+c['candidate_id'])
 for n in range(1,61):
  p=partition(n);check(sum(p)==n and min(p)>=1 and max(p)<=4,f'N{n} exact partition')
 profile=example('pre-context.json');annotation=example('pre-annotation.json');rec=example('pedagogical-recommendation.json');ranked,pruned=rank(profile['context'],annotation)
 check(rec['ranked_candidates']==ranked and rec['pruned']==pruned,'stored ranking equals oracle')
 changed,trigger,removed,fr,fp=fallback(profile['context'],annotation,ranked[0])
 check(fr[0]['candidate_id']=='B' and fr[0]['score']==370,'fallback B370 after kit loss')
 check(rec['fallback']['candidate']==fr[0] and rec['fallback']['resolved_context']['context']==changed,'stored fallback is recomputed')
 check(changed['inventory'][0]['count']==0 and profile['context']['inventory'][0]['count']==8,'fallback does not mutate primary')
 check(rec['recommendation_sha256']==digest({k:v for k,v in rec.items() if k not in ['id','created_at','expires_at','recommendation_sha256']}),'recommendation digest')
 check(rec['policy_sha256']==digest(example('pre-policy-v1.json')),'policy digest')
 check(rec['resolved_context']['context_sha256']==digest(profile['context']),'resolved context digest')
 # No candidate available for a distinct fallback; no automatic invented resources.
 isolated=copy.deepcopy(annotation);isolated['eligible_candidate_ids']=['E'];isolated['candidate_resources']=[{'candidate_id':'E','requirements':[]}]
 only,_=rank(profile['context'],isolated);_,_,_,other,_=fallback(profile['context'],isolated,only[0]);check(not other,'unavailable distinct fallback remains empty')
 # Negatives must fail for the changed path, rather than unrelated schema errors.
 mutations=[('profile count0','classroom-context-profile.json',None,profile,lambda x:x['context'].update(class_size=0)),('profile extra child data','classroom-context-profile.json',None,profile,lambda x:x['context'].update(student_names=['A'])),('fallback missing candidate','pedagogical-recommendation.json',None,rec,lambda x:x['fallback'].update(candidate=None)),('wrong weight','pedagogical-recommendation.json',None,rec,lambda x:x['weights'].update(cognitive_load_fit=99)),('one rationale','pedagogical-recommendation.json',None,rec,lambda x:x['primary']['reasons'].pop())]
 for name,file,definition,original,change in mutations:
  bad=copy.deepcopy(original);change(bad);check(bool(list(v(file,definition).iter_errors(bad))),'reject:'+name)
 req={'concept_id':'solution','selection':{'recommendation_id':rec['id'],'recommendation_sha256':rec['recommendation_sha256'],'choice':'PRIMARY'},'overrides':{}}
 check(bool(list(v('lesson-plan-authoring.json','GenerateRequestV2').iter_errors(req))),'reject:selection plus overrides')
 # Feasibility cannot be compensated by a high score; score ties stable.
 c=copy.deepcopy(profile['context']);c.update(room_layout='FIXED_ROWS',movement_allowed=False)
 feasible,denied=rank(c,annotation);check('A' not in [x['candidate_id'] for x in feasible],'prune high-utility impossible lab')
 c=copy.deepcopy(profile['context']);c['inventory'][0]['count']=4
 feasible,_=rank(c,annotation);check([x['candidate_id'] for x in feasible][:2]==['B','C'],'equal score B before C stable')
 reordered=dict(reversed(list(annotation.items())));check(rank(c,reordered)==rank(c,annotation),'JSON order irrelevant')
 # Missing reviewed physical requirements cannot become a zero-resource lab.
 empty=copy.deepcopy(annotation)
 for req in empty['candidate_resources']:
  if req['candidate_id'] in ['A','B']:req['requirements']=[]
 candidates,denials=rank(profile['context'],empty)
 check(not {'A','B'} & {x['candidate_id'] for x in candidates},'reject:unreviewed empty lab resource requirements')
 check(all('RESOURCE_REQUIREMENTS_MISSING' in x['reason_codes'] for x in denials if x['candidate_id'] in ['A','B']),'reject:exact missing-resource reason')
 # A shared kit cannot survive its own loss by being renamed a demo kit.
 shared=copy.deepcopy(annotation)
 for req in shared['candidate_resources']:
  if req['candidate_id']=='B':req['requirements'][0]['resource_id']='student-kit'
 primary,_=rank(profile['context'],shared)
 changed,_,_,alternatives,_=fallback(profile['context'],shared,primary[0])
 check(changed['equipment_tier']=='NO_EQUIPMENT_DIGITAL_ONLY' and 'B' not in [x['candidate_id'] for x in alternatives],'shared equipment loss prunes demo too')
 modified=example('lesson-pre-45.json')
 modified['recommendation_metadata']['selection_status']='TEACHER_MODIFIED'
 check(bool(list(v('lesson-plan-authoring.json','PlanContentV2').iter_errors(modified))),'reject:modified advice without reason')
 modified['recommendation_metadata']['override_reason']='Teacher adjusted the supported explanation.'
 v('lesson-plan-authoring.json','PlanContentV2').validate(modified);checks.append('control:modified advice with reason')
 import hashlib
 check(example('pre-policy-v1.json')['rule_source_sha256']==hashlib.sha256((R/'tools/pre_reference.py').read_bytes()).hexdigest(),'reference policy source hash')
 print(json.dumps({'status':'PASS','scope':'PRE_DESIGN_ORACLE_ONLY','checks':len(checks),'vectors':len(example('pre-vectors.json')['vectors']),'runtime_acceptance':'NOT_CLAIMED'},indent=2))
if __name__=='__main__':main()
