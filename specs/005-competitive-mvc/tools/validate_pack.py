#!/usr/bin/env python3
"""Validate this planning pack only. Does not execute product/competitive/MVC gates."""
import argparse
import copy
import hashlib
import json
import re
from pathlib import Path
from jsonschema import Draft202012Validator, FormatChecker
PACK = Path(__file__).resolve().parents[1]
REQUIRED = ['spec.md','plan.md','tasks.md','research.md','competitor-research.md','consumer-research.md','ai-verification.md','data-model.md','quickstart.md','agent-context.md','handoff.md','review-resolution.md','obligations.json','scenario-variants.json','quality-gates.json','source-coverage.json','competitive-coverage.json','contracts/interfaces.md','contracts/obligation-contracts.md','contracts/ai-claim.schema.json','contracts/ai-claim.example.json','checklists/requirements.md']

def cycle(graph):
    done=set();active=set()
    def visit(n):
        if n in active:return True
        if n in done:return False
        active.add(n)
        if any(visit(x) for x in graph.get(n,[])):return True
        active.remove(n);done.add(n);return False
    return any(visit(n) for n in graph)

def validate(d,variants,gates,coverage,competitive,tasks):
    errors=[];obs=d['obligations'];ids=[o['id'] for o in obs];expected={f'CM{i:02}' for i in range(1,35)}
    if len(ids)!=34 or set(ids)!=expected:errors.append('OBLIGATION_INVENTORY')
    task_ids=re.findall(r'^- \[ \] (T\d{3})\b',tasks,re.M)
    if len(task_ids)!=108 or set(task_ids)!={f'T{i:03}' for i in range(1,109)}:errors.append('TASK_INVENTORY')
    child_ids=[c['id'] for c in variants['variants']]
    required=[x for o in obs for x in o['required_children']]
    if len(child_ids)!=len(set(child_ids)) or set(child_ids)!=set(required):errors.append('CHILD_INVENTORY')
    childmap={c['id']:c for c in variants['variants']}
    for o in obs:
        for field in ['owner','oracle','wrong_behavior','nearest_control','boundary','evaluator_selector','evaluator_command','verification_command','implementation_path','current_rejection_evidence']:
            if not o.get(field):errors.append('MISSING_'+field.upper())
        if o.get('status')!='PLANNED' or o.get('verification_evidence'):errors.append('FALSE_EXECUTION_CLAIM')
        chain=[o.get(k) for k in ['evaluator_task','implementation_task','verification_task']]
        if any(t not in task_ids for t in chain) or not chain==sorted(chain) or len(set(chain))!=3:errors.append('TASK_BINDING')
        if any(x not in expected for x in o['dependencies']):errors.append('UNKNOWN_DEPENDENCY')
        for child in o['required_children']:
            c=childmap.get(child,{})
            if c.get('parent')!=o['id'] or not c.get('oracle') or not c.get('nearest_control') or not c.get('selector'):errors.append('CHILD_BINDING')
    graph={o['id']:o['dependencies'] for o in obs}
    if cycle(graph):errors.append('OBLIGATION_CYCLE')
    byid={o['id']:o for o in obs}
    def closure(seeds):
        seen=set();todo=list(seeds)
        while todo:
            x=todo.pop()
            if x in seen:continue
            seen.add(x);todo.extend(graph.get(x,[]))
        return seen
    local=set([f'CM{i:02}' for i in range(1,25)]+['CM26','CM27','CM34'])
    if closure(local)-local:errors.append('LOCAL_EXTERNAL_DEPENDENCY_LEAK')
    selected=[i for g in gates['gates'] for i in g['obligations']]
    if len(selected)!=34 or set(selected)!=expected:errors.append('GATE_SELECTION')
    gg={g['id']:g['prerequisites'] for g in gates['gates']}
    if cycle(gg) or any(x not in gg for deps in gg.values() for x in deps):errors.append('GATE_DEPENDENCY')
    for g in gates['gates']:
        if g['id'].startswith('L') and set(g['obligations'])-local:errors.append('LOCAL_GATE_SCOPE')
    if set(coverage['requirements'])!={f'FR-{i:03}' for i in range(1,35)}:errors.append('FR_COVERAGE')
    if any(set(v)-expected or not v for v in list(coverage['requirements'].values())+list(coverage['additional_clauses'].values())):errors.append('SOURCE_BINDING')
    if set(competitive['mandatory'])!={f'CP{i:02}' for i in range(1,17)}:errors.append('COMPETITOR_COVERAGE')
    if any(not competitive['capabilities'].get(cp) or set(competitive['capabilities'][cp])-expected for cp in competitive['mandatory']):errors.append('COMPETITOR_BINDING')
    if len(competitive['workflow_families'])!=12 or competitive['cases_per_family']!=30:errors.append('BENCHMARK_INVENTORY')
    # Dependencies are checked from task text as well as from the obligation graph.
    tg={}
    for line in tasks.splitlines():
        m=re.match(r'^- \[ \] (T\d{3})\b',line)
        if not m:continue
        tail=line.split('Depends on ',1)[1].split(';',1)[0].split('.',1)[0] if 'Depends on ' in line else ''
        tg[m[1]]=re.findall(r'T\d{3}',tail)
        if not re.search(r'`[^`]+/[^`]+`',line):errors.append('TASK_PATH_MISSING')
    if cycle(tg) or any(x not in task_ids for dep in tg.values() for x in dep):errors.append('TASK_DEPENDENCY')
    return sorted(set(errors))

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--self-test',action='store_true');parser.add_argument('--output',type=Path);args=parser.parse_args()
    missing=[f for f in REQUIRED if not (PACK/f).is_file()]
    if missing:print(json.dumps({'scope':'authoring_only','missing':missing}));return 1
    read=lambda n:json.loads((PACK/n).read_text())
    original=[read('obligations.json'),read('scenario-variants.json'),read('quality-gates.json'),read('source-coverage.json'),read('competitive-coverage.json'),(PACK/'tasks.md').read_text()]
    errors=validate(*original)
    spec=(PACK/'spec.md').read_text();ct=(PACK/'contracts/obligation-contracts.md').read_text();cons=(PACK/'consumer-research.md').read_text()
    for o in original[0]['obligations']:
        if not o.get('consumer_group') or o['consumer_group'] not in cons:
            errors.append('MISSING_CONSUMER_GROUP:'+o['id'])
        for clause,body in zip(o['source_clauses'],[spec,ct,cons]):
            if clause not in body:errors.append('MISSING_SOURCE_ANCHOR:'+clause)
    for clause in original[3]['additional_clauses']:
        if clause not in spec:errors.append('MISSING_ADDITIONAL_CLAUSE:'+clause)
    schema=read('contracts/ai-claim.schema.json');Draft202012Validator.check_schema(schema);sv=Draft202012Validator(schema,format_checker=FormatChecker());example=read('contracts/ai-claim.example.json')
    if list(sv.iter_errors(example)):errors.append('PLANNED_EXAMPLE_INVALID')
    negatives=[]
    mutations=[('missing_obligation',lambda x:x[0]['obligations'].pop()),('missing_child',lambda x:x[1]['variants'].pop()),('missing_evaluator',lambda x:x[0]['obligations'][0].update(evaluator_task=None)),('false_verification',lambda x:x[0]['obligations'][0].update(status='AI_VERIFIED')),('cycle',lambda x:x[0]['obligations'][0].update(dependencies=['CM34'])),('local_competitor_leak',lambda x:x[0]['obligations'][25].update(dependencies=['CM25'])),('missing_parity',lambda x:x[4]['capabilities'].pop('CP15')),('missing_gate',lambda x:x[2]['gates'][1]['obligations'].pop()),('unknown_source_binding',lambda x:x[3]['requirements'].update({'FR-001':['CM99']}))]
    if args.self_test:
        for name,mutate in mutations:
            x=copy.deepcopy(original);mutate(x);caught=bool(validate(*x));negatives.append({'case':name,'rejected':caught})
            if not caught:errors.append('NEGATIVE_ESCAPED:'+name)
        for name,changes in [('fake_ai_success',{'result':'AI_VERIFIED'}),('human_relabel',{'actor_kind':'HUMAN'}),('serving_flip',{'serving_authorized':True}),('unknown_alias',{'verified_by_AI':True})]:
            x={**example,**changes};caught=bool(list(sv.iter_errors(x)));negatives.append({'case':name,'rejected':caught})
            if not caught:errors.append('SCHEMA_NEGATIVE_ESCAPED:'+name)
    out={'scope':'authoring_only','status':'VALID' if not errors else 'INVALID','errors':errors,'obligations':len(original[0]['obligations']),'tasks':108,'children':len(original[1]['variants']),'competitor_capabilities':16,'negative_controls':negatives,'product_verified':False,'mvc_accepted':False,'serving_authorized':False,'sha256':{f:hashlib.sha256((PACK/f).read_bytes()).hexdigest() for f in REQUIRED}}
    if args.output:args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(out,indent=2)+'\n')
    print(json.dumps({k:v for k,v in out.items() if k!='sha256'},indent=2));return 1 if errors else 0
if __name__=='__main__':raise SystemExit(main())
