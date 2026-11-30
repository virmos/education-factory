"""Executable design oracle, NOT the product advisor or scientific validation.

No API, DB, auth or LLM boundary is implemented here. Used to check policy
arithmetic, declared constraints and published schema examples before handoff.
"""
from __future__ import annotations
import copy
import hashlib
import json
import math

WEIGHTS = dict(misconception_resolution=35, cognitive_load_fit=30, time_feasibility=20, active_engagement=15)
CATALOG = {
 'A': ('FIVE_E_LAB_POE','FIVE_E',35,3,4,'NUMBERED_HEADS_TOGETHER'),
 'B': ('FIVE_E_DEMO_POE','FIVE_E',30,2,2,'THINK_PAIR_SHARE'),
 'C': ('FIVE_E_SIM_POE','FIVE_E',30,2,2,'THINK_PAIR_SHARE'),
 'D': ('GUIDED_WORKED_DUAL','GAGNE',25,2,3,'THINK_PAIR_SHARE'),
 'E': ('EXPLICIT_RETRIEVAL','GAGNE',24,1,3,'SOLO_RETRIEVAL'),
 'F': ('JIGSAW_TRANSFER','GAGNE',60,8,4,'JIGSAW'),
}

def digest(value):
 return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def partition(n):
 if n <= 2: return [n]
 if n == 5: return [3,2]
 k = math.ceil(n/4)
 return [4]*(n-3*k)+[3]*(4*k-n)

def groups(context, candidate):
 n=context['class_size']; blocks=context['seat_blocks']
 if sum(blocks)!=n: raise ValueError('PROFILE_CONTEXT_INVALID')
 if candidate in ['A','F']:
  if context['room_layout']=='FIXED_ROWS' or (context['room_layout']=='MOVABLE_DESKS' and not context['movement_allowed']):
   raise ValueError('ROOM_MOVEMENT')
  sizes = partition(n) if context['room_layout']=='MOVABLE_DESKS' else [s for b in blocks for s in partition(b)]
  if any(s<3 for s in sizes): raise ValueError('TEAM_CAPACITY')
 else:
  sizes = [1]*n if candidate=='E' else [s for b in blocks for s in ([2]*(b//2)+([1] if b%2 else []))]
 result=[]; seat=1
 for i,size in enumerate(sizes,1):
  seats=list(range(seat,seat+size));seat+=size
  fs=([['LEADER'],['SCRIBE'],['TECHNICIAN'],['SPEAKER']] if size==4 else
      [['LEADER'],['SCRIBE','SPEAKER'],['TECHNICIAN']] if size==3 else
      [['LEADER','SPEAKER'],['SCRIBE','TECHNICIAN']] if size==2 else
      [['LEADER','SCRIBE','TECHNICIAN','SPEAKER']])
  result.append({'id':f'g{i}','seats':seats,'roles':[{'seat':p,'functions':f} for p,f in zip(seats,fs)]})
 return result

def rank(context, annotation, exclude=None):
 if not 1<=context['class_size']<=60 or context['duration_minutes'] not in [45,90]:raise ValueError('PROFILE_CONTEXT_INVALID')
 if sum(context['seat_blocks'])!=context['class_size']:raise ValueError('PROFILE_CONTEXT_INVALID')
 if context['room_layout']=='FIXED_ROWS' and context['movement_allowed']:raise ValueError('CONTEXT_CONTRADICTION')
 inventory={x['resource_id']:x['count'] for x in context['inventory']}
 if len(inventory)!=len(context['inventory']):raise ValueError('PROFILE_CONTEXT_INVALID')
 reqs={x['candidate_id']:x['requirements'] for x in annotation['candidate_resources']}
 if set(reqs)!=set(annotation['eligible_candidate_ids']):raise ValueError('CONTENT_REVIEW_REQUIRED')
 survivors=[];pruned=[]
 for cid,(strategy,framework,minimum,transition,engagement,structure) in CATALOG.items():
  reasons=[];fields=[]
  def prune(reason,field):reasons.append(reason);fields.append(field)
  if cid==exclude:prune('EXCLUDED_PRIMARY','primary.candidate_id')
  if cid not in annotation['eligible_candidate_ids']:prune('CONTENT_NOT_ADMITTED','eligible_candidate_ids')
  if minimum>context['duration_minutes']:prune('TIME_MINIMUM','duration_minutes')
  try:g=groups(context,cid)
  except ValueError as e:g=[];prune(str(e),'room_layout')
  if cid in 'AB' and cid in annotation['eligible_candidate_ids'] and not reqs.get(cid):prune('RESOURCE_REQUIREMENTS_MISSING','candidate_resources')
  if cid=='A':
   if context['equipment_tier']!='FULL_LAB_KITS':prune('STUDENT_KITS_DISABLED','equipment_tier')
   if not annotation['observation_claim_ids']:prune('OBSERVATION_MISSING','observation_claim_ids')
  if cid=='B':
   if context['equipment_tier']=='NO_EQUIPMENT_DIGITAL_ONLY':prune('DEMO_DISABLED','equipment_tier')
   if not annotation['observation_claim_ids']:prune('OBSERVATION_MISSING','observation_claim_ids')
  if cid=='C' and not(annotation['simulation_claim_ids'] and context['projector'] and (context['internet'] or context['offline_simulation'])):
   prune('SIMULATION_UNAVAILABLE','projector, internet, offline_simulation, simulation_claim_ids')
  if cid=='D' and not(annotation['visual_claim_ids'] and annotation['worked_example_claim_ids'] and (context['board'] or context['projector'] or context['printed_sources'])):
   prune('REPRESENTATION_UNAVAILABLE','visual_claim_ids, worked_example_claim_ids, board, projector, printed_sources')
  if cid=='E' and not annotation['spoken_claim_ids']:prune('SPOKEN_OUTCOME_UNAVAILABLE','spoken_claim_ids')
  if cid=='F':
   if not(context['room_layout']=='MOVABLE_DESKS' and context['movement_allowed'] and context['class_size']>=6 and context['noise']!='QUIET_ONLY' and context['printed_sources'] and len(annotation['jigsaw_segment_ids'])==3):
    prune('JIGSAW_PRECONDITION','room_layout, movement_allowed, class_size, noise, printed_sources, jigsaw_segment_ids')
  resources=[]
  for req in reqs.get(cid,[]):
   count=req['count']*(len(g) if req['basis']=='PER_GROUP' else 1)
   available=inventory.get(req['resource_id'],0)
   resources.append({'resource_id':req['resource_id'],'required_count':count,'available_count':available})
   if available<count:prune('RESOURCE_SHORTAGE','inventory.'+req['resource_id'])
  if reasons:
   pruned.append({'candidate_id':cid,'reason_codes':sorted(set(reasons)),'context_fields':sorted(set(fields))});continue
  emp=annotation['empirical_misconception'];sev=annotation['misconception_severity']
  m=({'A':4,'B':4,'C':4,'D':3,'E':2,'F':2}[cid] if emp and sev=='HIGH' else 3 if emp and sev=='MEDIUM' and cid in 'ABC' else 2)
  need=annotation['cognitive_load_index']>=4 or context['pace']=='NEEDS_SUPPORT' or context['learner_variance']=='HIGH_VARIANCE_WIDE_GAP'
  domain=annotation['knowledge_domain']
  if need:c={'A':2,'B':2,'C':2,'D':4,'E':3,'F':1}[cid]
  elif domain=='PROCEDURAL':c=4 if cid=='D' else 3 if cid=='E' else 2
  elif domain=='CONCEPTUAL':c=4 if cid in 'ABC' else 3
  elif domain=='FACTUAL':c=4 if cid=='E' else 3 if cid=='D' else 2
  else:c=4 if cid=='F' else 3 if cid in 'DE' else 2
  slack=context['duration_minutes']-minimum;t=4 if slack>=10 else 3 if slack>=5 else 2
  factors=dict(zip(WEIGHTS,[m,c,t,engagement]));score=sum(WEIGHTS[k]*v for k,v in factors.items())
  expert=[]
  if cid=='F':
   for segment_index,segment in enumerate(annotation['jigsaw_segment_ids']):
    seats=[seat for group in g for j,seat in enumerate(group['seats']) if j%3==segment_index]
    start=0
    for size in partition(len(seats)):
     expert.append({'segment_id':segment,'seats':seats[start:start+size]});start+=size
  layout='INDIVIDUAL' if cid=='E' else ('MOVABLE_TEAMS' if context['room_layout']=='MOVABLE_DESKS' else 'BENCH_LOCAL') if cid in 'AF' else 'NEIGHBOR_PAIRS'
  grouping={'mode':'SOLO' if cid=='E' else 'TEAMS' if cid in 'AF' else 'THINK_PAIR_SHARE','structure':structure,'layout':layout,'groups':g,'expert_groups':expert,'individual_accountability':'Mỗi em chuẩn bị câu trả lời riêng và nộp phiếu cuối hoạt động.','shared_goal':'Giải thích có bằng chứng và kiểm tra cách hiểu của nhóm.','turn_protocol':'Luân phiên lượt theo số chỗ; phản hồi cá nhân trước khi chia sẻ.','reflection_prompt':'Điều gì giúp nhóm hiểu rõ hơn?','visual_cue':'Hiển thị thẻ chuyển bước.','audible_cue':'' if context['noise']=='QUIET_ONLY' else 'Tín hiệu ngắn, tùy chọn.','transition_minutes':transition}
  principles=['CONCEPTUAL_CHANGE_1982'] if cid in 'ABC' and emp else ['DUAL_CODING_1991','CLT_2019'] if cid=='D' else ['COOPERATIVE_ACCOUNTABILITY'] if cid=='F' else ['CLT_2019']
  advantage=(f'Dự đoán–quan sát–giải thích giúp đối chiếu ngộ nhận thực nghiệm mức {sev} với bằng chứng đã duyệt.' if cid in 'ABC' and emp else
             'Chuỗi dự đoán–quan sát–giải thích nối dự đoán cá nhân với quan sát đã duyệt.' if cid in 'ABC' else
             f'Ví dụ có hướng dẫn cùng biểu diễn bằng lời và hình hỗ trợ xử lý từng bước; mức hỗ trợ {context["pace"]}, tải nội dung {annotation["cognitive_load_index"]}/5.' if cid=='D' else
             'Mỗi em tự nhớ lại và giải thích sau hướng dẫn rõ ràng; không cần thêm thiết bị trình chiếu.' if cid=='E' else
             'Ba phần nội dung bổ sung nhau tạo trách nhiệm dạy lại ở nhóm gốc sau trao đổi nhóm chuyên gia.')
  resource_text=', '.join(f'{x["required_count"]}/{x["available_count"]} {x["resource_id"]}' for x in resources) or 'không cần bộ dụng cụ bổ sung'
  why=[{'code':'PEDAGOGICAL_FIT','text_vi':advantage,'principle_ids':principles,'context_fields':['knowledge_domain','misconception_severity','pace','cognitive_load_index']},{'code':'FEASIBLE_CONTEXT','text_vi':f'{len(g)} nhóm/phần cá nhân bao phủ {context["class_size"]} em trong bố trí {context["room_layout"]}; {resource_text}; {transition} phút chuyển bước đã nằm trong {context["duration_minutes"]} phút.','principle_ids':['COOPERATIVE_ACCOUNTABILITY'] if cid!='E' else ['CLT_2019'],'context_fields':['room_layout','class_size','inventory','duration_minutes']}]
  survivors.append({'candidate_id':cid,'strategy':strategy,'framework':framework,'activity_patterns':['POE','RETRIEVAL'] if cid in 'ABC' else ['GUIDED_PRACTICE','RETRIEVAL'] if cid=='D' else ['TRANSFER','RETRIEVAL'] if cid=='F' else ['DIRECT_INSTRUCTION','RETRIEVAL'],'factors':factors,'score':score,'minimum_minutes':minimum,'period_totals':[45]*(context['duration_minutes']//45),'required_resources':resources,'grouping':grouping,'reasons':why})
 return sorted(survivors,key=lambda x:(-x['score'],x['grouping']['transition_minutes'],x['candidate_id'])),pruned

def fallback(context,annotation,primary):
 changed=copy.deepcopy(context); removed=[]
 if primary['candidate_id']=='A':
  trigger='STUDENT_KITS_UNAVAILABLE';req={r['resource_id'] for c in annotation['candidate_resources'] if c['candidate_id']=='A' for r in c['requirements']}
  for item in changed['inventory']:
   if item['resource_id'] in req:item['count']=0;removed.append(item['resource_id'])
  demo=next((x['requirements'] for x in annotation['candidate_resources'] if x['candidate_id']=='B'),None)
  inv={x['resource_id']:x['count'] for x in changed['inventory']}
  complete=bool(demo) and all(inv.get(x['resource_id'],0)>=x['count'] for x in demo)
  changed['equipment_tier']='TEACHER_DEMO_ONLY' if complete else 'NO_EQUIPMENT_DIGITAL_ONLY'
 elif primary['required_resources']:
  trigger='PRIMARY_RESOURCE_UNAVAILABLE';rid=sorted(x['resource_id'] for x in primary['required_resources'])[0];removed=[rid]
  for item in changed['inventory']:
   if item['resource_id']==rid:item['count']=0
 else:trigger='ALTERNATIVE_METHOD'
 ranked,pruned=rank(changed,annotation,exclude=primary['candidate_id'])
 return changed,trigger,sorted(removed),ranked,pruned
