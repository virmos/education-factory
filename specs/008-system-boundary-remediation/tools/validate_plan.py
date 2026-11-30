"""Authoring integrity only. Never certifies product correctness."""
import copy
import json
import re
from pathlib import Path
P = Path(__file__).resolve().parents[1]

def validate(obligations, scenarios, tasks, spec):
    expected_findings = {f'R{i:02}' for i in range(1,14)} | {'G01','G02','G03'}
    assert {x for o in obligations for x in o['findings']} == expected_findings, 'finding conservation'
    expected_obs = {f'OB-{i:03}' for i in range(1,23)}
    assert {o['id'] for o in obligations} == expected_obs and len(obligations)==22, 'obligation conservation'
    tids = re.findall(r'^- \[ \] (T\d{3}) ',tasks,re.M)
    assert len(tids)==69 and set(tids)=={f'T{i:03}' for i in range(1,70)}, 'task format/count'
    assert '- [x]' not in tasks, 'unexecuted tasks'
    assert {o['source'] for o in obligations} == set(re.findall(r'^### (FR-\d{3})',spec,re.M)), 'requirement coverage'
    sids=[s['id'] for s in scenarios]
    assert len(set(sids))==len(sids), 'duplicate child'
    assert {s['obligation'] for s in scenarios} == expected_obs, 'scenario owners'
    for o in obligations:
        assert o['status']=='planned', 'unearned status'
        for k in ['evaluator','implementation','verification']:
            assert o[k] in tids, 'missing task binding'
        assert int(o['evaluator'][1:]) < int(o['implementation'][1:]) < int(o['verification'][1:]), 'E/I/V order'
        assert o['depends_on']==['T003',o['evaluator']], 'foundation dependency'
        assert o['negative_control'] and o['oracle'] and o['owner'], 'missing assertion/control/owner'
        assert set(o['children'])=={s['id'] for s in scenarios if s['obligation']==o['id']}, 'child completeness'
        assert {'failure','control','replay'} <= {s['kind'] for s in scenarios if s['obligation']==o['id']}, 'scenario lenses'
        assert o['contract']=='contracts/interfaces.md', 'contract binding'
    for s in scenarios:
        assert s['status']=='planned' and s['expected'], 'child status/oracle'

if __name__ == '__main__':
    o=json.loads((P/'obligations.json').read_text()); s=json.loads((P/'scenario-variants.json').read_text())
    t=(P/'tasks.md').read_text(); spec=(P/'spec.md').read_text()
    validate(o,s,t,spec)
    mutations=[]
    a=copy.deepcopy(o);a[0]['findings']=['R99'];mutations.append(('unknown finding',a,s,t,spec))
    a=copy.deepcopy(o);a[0]['evaluator']=None;mutations.append(('null evaluator',a,s,t,spec))
    a=copy.deepcopy(o);a[0]['negative_control']='';mutations.append(('missing control',a,s,t,spec))
    a=copy.deepcopy(o);a[0]['status']='accepted';mutations.append(('false acceptance',a,s,t,spec))
    a=copy.deepcopy(o);a[0]['depends_on']=[];mutations.append(('dependency lost',a,s,t,spec))
    mutations.append(('missing child',o,s[1:],t,spec))
    mutations.append(('checked task',o,s,t.replace('- [ ]','- [x]',1),spec))
    mutations.append(('unmapped requirement',o,s,t,spec+'\n### FR-099 extra\n'))
    for name,*args in mutations:
        try: validate(*args)
        except AssertionError: pass
        else: raise AssertionError('mutation accepted: '+name)
    missing=[]
    for f in P.rglob('*.md'):
        for target in re.findall(r'\]\(([^)]+)\)',f.read_text()):
            if '://' not in target and not target.startswith('#') and not (f.parent/target.split('#')[0]).exists(): missing.append((str(f),target))
    assert not missing, missing
    print(json.dumps({'scope':'authoring only','obligations':len(o),'tasks':69,'scenarios':len(s),'negative_mutations_rejected':len(mutations),'local_links':'valid'}))
