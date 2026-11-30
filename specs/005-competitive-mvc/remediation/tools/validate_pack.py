#!/usr/bin/env python3
"""Authoring consistency checks only. Never qualifies product execution."""
import copy
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def read_pack():
    names = ['obligations', 'scenario-variants', 'source-coverage', 'reopen-map', 'quality-gates']
    return dict({n: json.loads((ROOT / (n + '.json')).read_text()) for n in names}, tasks=(ROOT / 'tasks.md').read_text())

def validate(pack):
    errors = []
    def check(ok, msg):
        if not ok: errors.append(msg)
    obs = pack['obligations']['obligations']; children = pack['scenario-variants']['variants']
    ids = [o['id'] for o in obs]; wanted = {f'RM{i:02}' for i in range(1,17)}
    check(set(ids) == wanted and len(ids) == 16, 'exact RM catalog')
    cids = [c['id'] for c in children]
    check(len(cids) == len(set(cids)), 'unique children')
    tasks = re.findall(r'^- \[([ xX])\] (R\d{3})\b', pack['tasks'], re.M)
    tids = [t[1] for t in tasks]
    check(len(tids) == 51 and set(tids) == {f'R{i:03}' for i in range(1,52)}, 'exact task catalog')
    check(all(t[0] == ' ' for t in tasks), 'all tasks planned')
    byid = {o['id']: o for o in obs}
    parents = json.loads((ROOT.parent / 'obligations.json').read_text())['obligations']
    parentmap = {o['id']: o for o in parents}
    documents = '\n'.join((ROOT/f).read_text() for f in ['spec.md','consumer-research.md','contracts/obligation-contracts.md'])
    profile_tokens = {'RENDER','UNIT','REAL_CONTROL','SUBPROCESS','BROWSER','API_DB','WORKER','DOWNLOAD','INDEPENDENT_PARSE','CLI','SEMANTIC_VALIDATION','ALL_DECLARED_PROFILES','INDEPENDENT_CHALLENGE'}
    for o in obs:
        check(o.get('status') == 'PLANNED' and o.get('command_state') == 'PLANNED' and o.get('verification_evidence') == [], o['id']+' no runtime claim')
        check(bool(o.get('profile')) and set(o['profile'].split('+')) <= profile_tokens, o['id']+' governed profile')
        check(all(x in parentmap for x in o['parent_obligations']), o['id']+' parent reference')
        check(all(x in documents for x in o['source_clauses']), o['id']+' source anchors')
        check(all(x in byid and x != o['id'] for x in o['dependencies']), o['id']+' dependency references')
        group = [c['id'] for c in children if c['parent'] == o['id']]
        check(set(group) == set(o['required_children']) and len(group) == len(o['required_children']) and bool(group), o['id']+' exact children')
        for k in ('evaluator_task','implementation_task','verification_task'):
            check(o[k] in tids, o['id']+' task reference')
        chain = [int(o[k][1:]) for k in ('evaluator_task','implementation_task','verification_task')]
        check(chain == list(range(chain[0],chain[0]+3)), o['id']+' E/I/V order')
        check(bool(o.get('owner')) and bool(o.get('evaluator_command')) and bool(o.get('verification_command')), o['id']+' execution ownership')
    def visit(node, path):
        if node in path: errors.append('dependency cycle'); return
        for dep in byid.get(node,{}).get('dependencies',[]):
            if dep in byid: visit(dep,path|{node})
    for oid in byid: visit(oid,set())
    for c in children:
        o = byid.get(c['parent'])
        check(o is not None, c['id']+' orphan')
        check(all(isinstance(c.get(k),str) and c[k].strip() for k in ('oracle','wrong_behavior','nearest_control','evaluator_selector','profile')), c['id']+' complete oracle/control')
        check(c.get('status') == 'PLANNED', c['id']+' planned')
        if o:
            check(all(c[k] == o[k] for k in ('evaluator_task','implementation_task','verification_task','profile')), c['id']+' parent binding')
            check(c['evaluator_selector'] == o['evaluator_selector']+'['+c['id'].split('.',1)[1]+']', c['id']+' exact selector')
    coverage = pack['source-coverage']
    check(set(coverage['requirements']) == {f'FR-R{i:02}' for i in range(1,17)}, 'FR coverage')
    for clause, refs in {**coverage['requirements'], **coverage['additional_clauses']}.items():
        check(clause in documents and bool(refs) and all(x in byid for x in refs), 'source coverage '+clause)
    reopen = pack['reopen-map']['entries']
    check(len(reopen) == 34 and {e['parent_obligation'] for e in reopen} == set(parentmap), 'all 34 reopened parent reviews')
    for e in reopen:
        parent=parentmap.get(e['parent_obligation'],{})
        check(e['verification_status'] == 'REOPEN_REQUIRED' and e['historical_receipts'] == 'retain unchanged', 'preserve history and reopen')
        for k in ('implementation_task','verification_task'): check(e[k] == parent.get(k), 'exact parent task '+e['parent_obligation'])
    gates=pack['quality-gates']['gates']; gids={g['id'] for g in gates}
    check(pack['quality-gates']['serving_authorized'] is False,'no serving authorization')
    gateobs=[o for g in gates for o in g['obligations']]
    check(len(gateobs)==16 and set(gateobs)==wanted,'gate obligation coverage')
    check(all(d in gids for g in gates for d in g['prerequisites']),'gate references')
    return errors

def main():
    pack=read_pack(); errors=validate(pack)
    mutations={
        'missing_obligation': lambda p:p['obligations']['obligations'].pop(),
        'missing_child': lambda p:p['scenario-variants']['variants'].pop(),
        'duplicate_child': lambda p:p['scenario-variants']['variants'].append(copy.deepcopy(p['scenario-variants']['variants'][0])),
        'missing_oracle': lambda p:p['scenario-variants']['variants'][0].update(oracle=''),
        'missing_control': lambda p:p['scenario-variants']['variants'][0].update(nearest_control=''),
        'unknown_profile': lambda p:p['obligations']['obligations'][0].update(profile='LABEL_ONLY'),
        'false_completion': lambda p:p['obligations']['obligations'][0].update(status='AI_VERIFIED'),
        'unchecked_scope': lambda p:p.update(tasks=p['tasks'].replace('- [ ] R001','- [x] R001')),
        'cycle': lambda p:p['obligations']['obligations'][0].update(dependencies=['RM04']),
        'wrong_selector': lambda p:p['scenario-variants']['variants'][0].update(evaluator_selector='test_other'),
        'missing_parent': lambda p:p['reopen-map']['entries'].pop(),
        'wrong_parent_task': lambda p:p['reopen-map']['entries'][0].update(verification_task='T999'),
        'missing_source': lambda p:p['source-coverage']['requirements'].pop('FR-R01'),
        'runtime_evidence': lambda p:p['obligations']['obligations'][0].update(verification_evidence=['fake']),
        'serving_claim': lambda p:p['quality-gates'].update(serving_authorized=True),
        'missing_gate': lambda p:p['quality-gates']['gates'][-1]['obligations'].pop(),
    }
    rejected=[]
    for name,mutate in mutations.items():
        altered=copy.deepcopy(pack);mutate(altered)
        if validate(altered): rejected.append(name)
        else: errors.append('mutation accepted: '+name)
    result={'scope':'AUTHORING_ONLY','product_verified':False,'errors':errors,'obligations':len(pack['obligations']['obligations']),'children':len(pack['scenario-variants']['variants']),'tasks':51,'negative_controls_rejected':rejected}
    print(json.dumps(result,indent=2));return bool(errors)
if __name__=='__main__': raise SystemExit(main())
