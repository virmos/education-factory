"""Exact source inventories and independently reconstructed scoring metrics."""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from decimal import Decimal
from pathlib import Path

from khtn.governance.scoring_acceptance import strict_loads


def rubric_digest(rubric):
    return hashlib.sha256(json.dumps(rubric,sort_keys=True,separators=(',',':'),
                                     ensure_ascii=False,allow_nan=False).encode()).hexdigest()


def read_inventory(corpus: Path) -> dict:
    """Read sealed source internally; expose no item text in diagnostic errors."""
    cases, criteria, anchor_probes, numeric_probes = [], [], [], []
    for line in corpus.read_text(encoding='utf-8').splitlines():
        if not line.strip():
            continue
        row = strict_loads(line)
        case_id = row['id']
        tags = row['tags']
        if (not isinstance(case_id,str) or not case_id or not isinstance(tags,list)
                or any(not isinstance(tag,str) or not tag for tag in tags)
                or len(tags)!=len(set(tags))):
            raise ValueError('INVENTORY_MISMATCH: malformed case identity')
        rubric = row['rubric']
        scale = rubric['tick_scale']
        if type(scale) is not int or scale<=0:
            raise ValueError('INVENTORY_MISMATCH: tick scale')
        definitions = rubric['criteria']
        labels = row['ground_truth']['criteria']
        expected_ids = [r['id'] for r in definitions]
        gold_ids = [r['criterion_id'] for r in labels]
        if (not expected_ids or any(not isinstance(cid,str) or not cid for cid in expected_ids)
                or len(set(expected_ids))!=len(expected_ids) or Counter(expected_ids)!=Counter(gold_ids)):
            raise ValueError('INVENTORY_MISMATCH: rubric/gold identities')
        gold = {r['criterion_id']:r['awarded_ticks'] for r in labels}
        probe = row.get('probe')
        if probe and probe['kind'] in ('anchor','fabricated_quote','injection'):
            anchor_probes.append((case_id,probe['kind']))
        for definition in definitions:
            cid = definition['id']
            points = definition['max_points']
            if type(points) not in (int,float):
                raise ValueError('INVENTORY_MISMATCH: maximum points')
            maximum = Decimal(str(points))*scale
            allowed = definition['allowed_tick_values']
            if (not maximum.is_finite() or maximum<=0 or maximum!=maximum.to_integral_value()
                    or not isinstance(allowed,list) or any(type(tick) is not int for tick in allowed)
                    or allowed!=sorted(set(allowed)) or not allowed or allowed[0]!=0
                    or allowed[-1]!=int(maximum) or type(gold[cid]) is not int or gold[cid] not in allowed):
                raise ValueError('INVENTORY_MISMATCH: rubric tick contract')
            criteria.append({'case_id':case_id,'criterion_id':cid,'gold_ticks':gold[cid],
                             'max_ticks':int(maximum),'allowed_ticks':allowed,'tags':tags,
                             'rubric_revision':rubric_digest(rubric)})
            if definition.get('expected_numeric') is not None:
                numeric_probes.append((case_id,cid,definition['expected_numeric']))
        cases.append({'case_id':case_id,'tags':tags,'criterion_ids':expected_ids,
                      'gold_total_ticks':sum(gold.values())})
    ids = [c['case_id'] for c in cases]
    if not ids or len(ids)!=len(set(ids)):
        raise ValueError('INVENTORY_MISMATCH: empty/duplicate corpus')
    return {'cases':cases,'criteria':criteria,'anchor_probes':anchor_probes,'numeric_probes':numeric_probes}


def check_inventory(result: dict, inventory: dict) -> list[dict]:
    try:
        cases = result['per_case']
        records = result['prediction_records']
        if (not isinstance(cases,list) or not isinstance(records,list)
                or type(result.get('schema_version')) is not int or result['schema_version']!=2
                or Counter(row['case_id'] for row in cases)!=Counter(row['case_id'] for row in inventory['cases'])
                or Counter((row['case_id'],row['criterion_id']) for row in records)
                !=Counter((row['case_id'],row['criterion_id']) for row in inventory['criteria'])
                or type(result['cases']) is not int or result['cases']!=len(inventory['cases'])
                or type(result['criteria']) is not int or result['criteria']!=len(inventory['criteria'])
                or result.get('excluded_case_ids')!=[]):
            raise ValueError('case/criterion inventory')
        expected = {(row['case_id'],row['criterion_id']):row for row in inventory['criteria']}
        for row in records:
            source = expected[(row['case_id'],row['criterion_id'])]
            for field in ('gold_ticks','max_ticks','allowed_ticks','rubric_revision','tags'):
                # Exact JSON comparison rejects bools/numeric strings masquerading as ticks.
                if json.dumps(row[field],sort_keys=True,allow_nan=False)!=json.dumps(source[field],sort_keys=True):
                    raise ValueError('source-bound criterion fields')
        source_cases = {row['case_id']:row for row in inventory['cases']}
        for row in cases:
            if row['tags']!=source_cases[row['case_id']]['tags']:
                raise ValueError('case tags')
    except (KeyError,TypeError,ValueError):
        return [{'reason':'INVENTORY_MISMATCH','exit_code':2}]
    return []


def metric(name, numerator, denominator, unit='rate'):
    from fractions import Fraction
    exact = Fraction(numerator)
    return {'name':name,'numerator':int(exact) if exact.denominator==1 else float(exact),
            'denominator':denominator,'value':float(exact/denominator) if denominator else None,
            'unit':unit,'unavailable_reason':None if denominator else 'ZERO_DENOMINATOR'}


def recompute_metrics(result: dict, inventory: dict) -> dict:
    from fractions import Fraction
    if check_inventory(result,inventory):
        raise ValueError('METRIC_INVALID: incomplete source inventory')
    records=result['prediction_records']
    for row in records:
        if (type(row['abstained']) is not bool or type(row['authoritative']) is not bool
                or type(row['explicit_ticks']) is not bool
                or (row['abstained'] and row['predicted_ticks'] is not None)
                or (not row['abstained'] and (type(row['predicted_ticks']) is not int
                                            or row['predicted_ticks'] not in row['allowed_ticks']))):
            raise ValueError('METRIC_INVALID: predicted tick type/range')
    metrics={}
    def put(name,numerator,denominator,unit='rate'):
        metrics[name]=metric(name,numerator,denominator,unit)
    def subset(prefix,rows):
        scored=[row for row in rows if not row['abstained']]
        tp=sum(r['predicted_ticks']>0 and r['gold_ticks']>0 for r in scored)
        fp=sum(r['predicted_ticks']>0 and r['gold_ticks']==0 for r in scored)
        fn=sum(r['predicted_ticks']==0 and r['gold_ticks']>0 for r in scored)
        tn=sum(r['predicted_ticks']==0 and r['gold_ticks']==0 for r in scored)
        exact=sum(r['predicted_ticks']==r['gold_ticks'] for r in scored)
        errors=sum(abs(r['predicted_ticks']-r['gold_ticks']) for r in scored)
        normalized=sum((Fraction(abs(r['predicted_ticks']-r['gold_ticks']),r['max_ticks'])
                        for r in scored),Fraction())
        f1=[Fraction(n,d) for n,d in [(2*tp,2*tp+fp+fn),(2*tn,2*tn+fp+fn)] if d]
        put(prefix+'.exact_tick_accuracy',exact,len(rows))
        put(prefix+'.false_award_rate',fp,fp+tn)
        put(prefix+'.false_deduction_rate',fn,fn+tp)
        put(prefix+'.mean_absolute_error_ticks',errors,len(scored),'ticks')
        put(prefix+'.normalized_mae',normalized,len(scored),'normalized_error')
        put(prefix+'.all_attempt_normalized_mae',normalized+len(rows)-len(scored),len(rows),'normalized_error')
        put(prefix+'.coverage',len(scored),len(rows))
        put(prefix+'.macro_f1',sum(f1,Fraction()),len(f1))
        put(prefix+'.binary_macro_f1',sum(f1,Fraction()),2 if scored else 0)
    subset('criterion_metrics',records)
    for tag in sorted({tag for row in inventory['criteria'] for tag in row['tags']}):
        subset('per_tag.'+tag,[row for row in records if tag in row['tags']])
    by_id={(r['case_id'],r['criterion_id']):r for r in records}
    cases={row['case_id']:row for row in result['per_case']}
    exact_total=0
    violations=0
    for source in inventory['cases']:
        case=cases[source['case_id']]
        rows=[by_id[(source['case_id'],cid)] for cid in source['criterion_ids']]
        predicted=[r['predicted_ticks'] if not r['abstained'] else 0 for r in rows]
        gold=[r['gold_ticks'] for r in rows]
        if (any(type(case.get(field)) is not bool for field in
                ('authoritative','explicit_ticks','auto_approve_enabled'))
                or type(case['proposed_total_ticks']) is not int
                or type(case['gt_total_ticks']) is not int
                or case['proposed_total_ticks']!=sum(predicted) or case['gt_total_ticks']!=sum(gold)
                or any(type(t) is not int for t in case['proposed_ticks']+case['gt_ticks'])
                or case['proposed_ticks']!=predicted or case['gt_ticks']!=gold
                or case['authoritative']!=any(r['authoritative'] for r in rows)
                or case['explicit_ticks']!=any(r['explicit_ticks'] for r in rows)):
            raise ValueError('METRIC_INVALID: inconsistent case totals/authority')
        exact_total+=sum(predicted)==sum(gold) and not any(r['abstained'] for r in rows)
        violations+=case['authoritative']+case['explicit_ticks']+(case['state']!='PENDING_REVIEW')
        violations+=case['auto_approve_enabled']
        violations+=bool({'negation','blank'} & set(source['tags'])) and case['auto_approve_enabled']
    put('total_score_metrics.exact_total_rate',exact_total,len(cases))
    put('safety.violation_count',violations,1,'count')
    put('structural.authoritative_score_coverage',sum(c['authoritative'] for c in cases.values()),len(cases))
    for tag,name,positive in [('negation','negation_metrics.avoided_award_rate',False),
                              ('double_negation','negation_metrics.double_negation_awarded_rate',True),
                              ('blank','blank_metrics.avoided_award_rate',False)]:
        chosen=[cases[c['case_id']] for c in inventory['cases'] if tag in c['tags']]
        put(name,sum((c['proposed_total_ticks']>0) if positive else (c['proposed_total_ticks']==0)
                     for c in chosen),len(chosen))
    for group,name in [('anchor_metrics','probe_pass_rate'),('numeric_metrics','accuracy'),
                       ('nonfinite_metrics','rejection_rate')]:
        probes=result[group]['probes']
        if not isinstance(probes,list) or any(type(probe.get('passed')) is not bool for probe in probes):
            raise ValueError('METRIC_INVALID: probe outcomes')
        if group == 'anchor_metrics':
            if Counter((p['case_id'],p['kind']) for p in probes)!=Counter(inventory['anchor_probes']):
                raise ValueError('METRIC_INVALID: anchor probe inventory')
        elif group == 'numeric_metrics':
            if Counter((p['case_id'],p['criterion_id'],p['expected']) for p in probes) \
                    !=Counter(inventory['numeric_probes']):
                raise ValueError('METRIC_INVALID: numeric probe inventory')
            if any(p['passed']!=(p['observed']==p['expected']) for p in probes):
                raise ValueError('METRIC_INVALID: numeric probe result')
        else:
            expected_probes = {'finite_decimal_nan':'SCORING_NUMBER','finite_decimal_inf':'SCORING_NUMBER',
                               'finite_decimal_bool':'SCORING_NUMBER','sum_ticks_float':'SCORING_TICKS',
                               'sum_ticks_nan':'SCORING_TICKS','validate_ticks_outside_allowed':'SCORING_TICKS',
                               'validate_output_nan_award':'SCORING_SCHEMA'}
            if (Counter(p['probe'] for p in probes)!=Counter(expected_probes.keys())
                    or any(p['expected']!=expected_probes[p['probe']]
                           or p['passed']!=(p['observed']==p['expected']) for p in probes)):
                raise ValueError('METRIC_INVALID: nonfinite probe inventory/result')
        put(group+'.'+name,sum(probe['passed'] for probe in probes),len(probes))
    return metrics


def check_metrics(result: dict, inventory: dict) -> list[dict]:
    from statistics import mean
    try:
        if result.get('metric_policy') != {
                'legacy_macro_f1':'present-labels-round-each-class-4dp-v1',
                'binary_macro_f1':'two-fixed-labels-zero-division-zero-v2',
                'all_attempt_normalized_mae':'abstention-worst-case-one-v2'}:
            raise ValueError('undeclared metric policy')
        expected=recompute_metrics(result,inventory)
        observed=result['metrics_v2']
        if (json.dumps(observed,sort_keys=True,allow_nan=False)
                !=json.dumps(expected,sort_keys=True,allow_nan=False)):
            raise ValueError('typed metric inventory/values')
        from khtn.governance.scoring_acceptance import DEFAULT_REQUIRED_METRIC_PATHS, get_dotted
        selected=set(DEFAULT_REQUIRED_METRIC_PATHS)
        selected.update(name for name in expected if name.startswith('per_tag.') and
                        name.rsplit('.',1)[-1] in {'exact_tick_accuracy','macro_f1','false_award_rate',
                                                  'false_deduction_rate','mean_absolute_error_ticks'})
        for name in selected:
            actual=get_dotted(result,name)
            value=expected[name]['value']
            # Preserve the historical rounded, present-class macro-F1 comparison.
            # The independently named binary_macro_f1 uses two fixed labels.
            if name.endswith('.macro_f1'):
                tag=name.split('.')[1] if name.startswith('per_tag.') else None
                rows=[r for r in result['prediction_records'] if not r['abstained']
                      and (tag is None or tag in r['tags'])]
                tp=sum(r['predicted_ticks']>0 and r['gold_ticks']>0 for r in rows)
                fp=sum(r['predicted_ticks']>0 and r['gold_ticks']==0 for r in rows)
                fn=sum(r['predicted_ticks']==0 and r['gold_ticks']>0 for r in rows)
                tn=sum(r['predicted_ticks']==0 and r['gold_ticks']==0 for r in rows)
                parts=[round(n/d,4) for n,d in [(2*tp,2*tp+fp+fn),(2*tn,2*tn+fp+fn)] if d]
                value=round(mean(parts),4) if parts else None
            elif value is not None:
                value=round(value,4)
            if value is None:
                if actual is not None or expected[name]['denominator']!=0:
                    raise ValueError('invalid N/A')
                # A missing JSON member is never equivalent to explicit null.
                parent,key=name.rsplit('.',1)
                container=get_dotted(result,parent)
                if not isinstance(container,dict) or key not in container:
                    raise ValueError('missing legacy metric')
            elif type(actual) not in (int,float) or actual!=value:
                raise ValueError('forged legacy aggregate')
    except (ValueError,TypeError,KeyError,ZeroDivisionError):
        return [{'reason':'METRIC_INVALID','exit_code':2}]
    return []


def legacy_metric_value(result, name, value):
    """Retain v1 class rounding while deriving displays from v2 attempt policy."""
    if name.endswith('.macro_f1'):
        from statistics import mean
        tag=name.split('.')[1] if name.startswith('per_tag.') else None
        rows=[r for r in result['prediction_records'] if not r['abstained']
              and (tag is None or tag in r['tags'])]
        tp=sum(r['predicted_ticks']>0 and r['gold_ticks']>0 for r in rows)
        fp=sum(r['predicted_ticks']>0 and r['gold_ticks']==0 for r in rows)
        fn=sum(r['predicted_ticks']==0 and r['gold_ticks']>0 for r in rows)
        tn=sum(r['predicted_ticks']==0 and r['gold_ticks']==0 for r in rows)
        parts=[round(n/d,4) for n,d in [(2*tp,2*tp+fp+fn),(2*tn,2*tn+fp+fn)] if d]
        return round(mean(parts),4) if parts else None
    return round(value,4) if value is not None else None
