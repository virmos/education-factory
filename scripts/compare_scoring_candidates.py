#!/usr/bin/env python3
"""Prospectively specified paired question-family scoring comparisons."""
from __future__ import annotations
from datetime import datetime, timezone
import math


def main():
    """Expose arithmetic review without claiming authenticated qualification."""
    import argparse
    import json
    import sys
    from pathlib import Path

    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
    from khtn.governance.scoring_acceptance import strict_json
    from khtn.governance.scoring_execution import atomic_json, sha

    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('protocol','output'):
        parser.add_argument('--'+name,type=Path,required=True)
    for name in ('baseline', 'candidate'):
        parser.add_argument('--'+name, type=Path)
    parser.add_argument('--mode',choices=('arithmetic','promotion','upgrade-inventory'),default='arithmetic')
    parser.add_argument('--attempts',type=Path)
    parser.add_argument('--holdout',type=Path)
    parser.add_argument('--manifest',type=Path)
    parser.add_argument('--hardware',default='synthetic-cpu')
    args=parser.parse_args()
    required = ('protocol', 'attempts') if args.mode == 'upgrade-inventory' else ('protocol','baseline','candidate')
    for name in required:
        if getattr(args, name) is None:
            parser.error('--'+name+' is required for '+args.mode)
    try:
        files={name:getattr(args,name).resolve() for name in required}
        if args.output.resolve() in files.values():
            raise ValueError('OUTPUT_OVERWRITES_INPUT')
        before={name:sha(path) for name,path in files.items()}
        documents={name:strict_json(path) for name,path in files.items()}
        optional=lambda path: strict_json(path) if path is not None else None
        if args.mode == 'upgrade-inventory':
            result = upgrade_inventory(documents['protocol'], documents['attempts'])
            result.update(input_sha256=before)
        elif args.mode=='promotion':
            result=promotion_gate(documents['protocol'],documents['baseline'],documents['candidate'],
                                  attempts=optional(args.attempts),holdout=optional(args.holdout),
                                  manifest=optional(args.manifest),hardware=args.hardware)
            result.update(scope='comparison_promotion',input_sha256=before)
        else:
            result=compare(documents['protocol'],documents['baseline'],documents['candidate'])
            result.update(scope='comparison_arithmetic',execution_authenticated=False,
                          serving_authorized=False,superiority_claim=False,input_sha256=before)
        if before!={name:sha(path) for name,path in files.items()}:
            raise ValueError('COMPARISON_INPUT_DRIFT')
        args.output.parent.mkdir(parents=True,exist_ok=True)
        atomic_json(args.output,result)
    except (OSError,ValueError,TypeError) as exc:
        print(json.dumps({'status':'INELIGIBLE','reason':str(exc),'superiority_claim':False}))
        return 2
    print(json.dumps(result))
    return {'ELIGIBLE':0,'INCONCLUSIVE':4,'INELIGIBLE':2}[result['status']]


def upgrade_inventory(protocol, attempts):
    """Check frozen A/B/C/D inventory, never authenticate model or holdout authority.

    This is a mechanical preflight. The consumed-source list is an input bound
    in the receipt, not a replacement for the existing custody/access ledger.
    Every refusal/failure and repair stays in the all-attempt denominator.
    """
    from collections import Counter
    import re

    from khtn.governance.scoring_execution import canonical_sha

    def verdict(status, reason=None, **values):
        return dict(schema_version='ai-upgrade-inventory-receipt-v1', status=status,
                    reason=reason, scope='comparison_inventory', execution_authenticated=False,
                    authentic_qualified=False, serving_authorized=False, superiority_claim=False,
                    **values)

    def digest(value):
        return isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value) is not None

    def identity(value):
        return isinstance(value, str) and bool(value.strip()) and len(value) <= 200

    try:
        fields = {'schema_version', 'scope', 'purpose', 'cases', 'corpus_sha256',
                  'consumed_source_sha256', 'arms'}
        if (not isinstance(protocol, dict) or set(protocol) != fields
                or protocol['schema_version'] != 'ai-upgrade-inventory-v1'
                or protocol['scope'] not in {'LOCAL_SYNTHETIC', 'AUTHENTIC'}
                or protocol['purpose'] not in {'REGRESSION', 'FRESH_CONFIRMATION'}):
            return verdict('INELIGIBLE', 'PROTOCOL_INVALID')
        cases = protocol['cases']
        if not isinstance(cases, list) or not cases:
            return verdict('INELIGIBLE', 'PROTOCOL_INVALID')
        case_ids = set()
        for case in cases:
            if (not isinstance(case, dict) or set(case) != {'id', 'family', 'source_sha256'}
                    or not identity(case['id']) or not identity(case['family'])
                    or not digest(case['source_sha256']) or case['id'] in case_ids):
                return verdict('INELIGIBLE', 'PROTOCOL_INVALID')
            case_ids.add(case['id'])
        if protocol['corpus_sha256'] != canonical_sha(cases):
            return verdict('INELIGIBLE', 'CORPUS_DIGEST_MISMATCH')
        consumed = protocol['consumed_source_sha256']
        if not isinstance(consumed, list) or any(not digest(value) for value in consumed):
            return verdict('INELIGIBLE', 'PROTOCOL_INVALID')
        if protocol['purpose'] == 'FRESH_CONFIRMATION' and any(
                case['source_sha256'] in consumed for case in cases):
            return verdict('INELIGIBLE', 'HOLDOUT_CONSUMED')
        arms = protocol['arms']
        if not isinstance(arms, dict) or set(arms) not in ({'A', 'B', 'C', 'D'}, {'A', 'B', 'C', 'D', 'E'}):
            return verdict('INELIGIBLE', 'COMPARISON_ARMS_INVALID')
        for arm in arms.values():
            if (not isinstance(arm, dict)
                    or set(arm) != {'model_sha256', 'prompt_sha256', 'context_sha256', 'budget'}
                    or any(not digest(arm[key]) for key in ('model_sha256', 'prompt_sha256', 'context_sha256'))
                    or type(arm['budget']) is not int or arm['budget'] <= 0):
                return verdict('INELIGIBLE', 'PROTOCOL_INVALID')
        if arms['C'] != arms['D']:
            return verdict('INELIGIBLE', 'MATCHED_ARM_IDENTITY_MISMATCH')
        if not isinstance(attempts, list):
            return verdict('INELIGIBLE', 'ATTEMPT_INVENTORY_MISMATCH')
        planned = {(arm, case_id) for arm in arms for case_id in case_ids}
        observed, attempt_ids = set(), set()
        outcomes = {arm: Counter() for arm in arms}
        terminal = {'SUCCESS', 'REFUSED', 'TIMEOUT', 'INVALID_OUTPUT', 'UNAVAILABLE',
                    'SOURCE_UNAVAILABLE', 'CANCELLED', 'UNKNOWN_EXECUTION'}
        for attempt in attempts:
            if (not isinstance(attempt, dict)
                    or set(attempt) != {'attempt_id', 'arm', 'case_id', 'outcome'}
                    or not identity(attempt['attempt_id']) or attempt['attempt_id'] in attempt_ids):
                return verdict('INELIGIBLE', 'ATTEMPT_ID_INVALID')
            attempt_ids.add(attempt['attempt_id'])
            key = (attempt['arm'], attempt['case_id'])
            if key not in planned:
                return verdict('INELIGIBLE', 'ATTEMPT_INVENTORY_MISMATCH')
            if attempt['outcome'] not in terminal:
                return verdict('INELIGIBLE', 'ATTEMPT_OUTCOME_INVALID')
            observed.add(key)
            outcomes[attempt['arm']][attempt['outcome']] += 1
        if observed != planned:
            return verdict('INELIGIBLE', 'ATTEMPT_INVENTORY_MISMATCH')
        return verdict('ELIGIBLE', planned_runs=len(planned), observed_runs=len(observed),
                       attempt_count=len(attempts), outcomes={arm: dict(value) for arm, value in outcomes.items()},
                       corpus_sha256=protocol['corpus_sha256'], data_scope=protocol['scope'],
                       purpose=protocol['purpose'])
    except (KeyError, TypeError, ValueError):
        return verdict('INELIGIBLE', 'PROTOCOL_INVALID')


def compare(protocol, baseline, candidate):
    """Arithmetic eligibility only; callers must authenticate protocol/run bytes."""
    invalid=lambda reason:{'status':'INELIGIBLE','reason':reason,'superiority_claim':False}
    try:
        fixed={'schema_version':'scoring-comparison-v2','primary_claim':'partial_credit_improvement',
               'bootstrap_resamples':10000,'seed':20260912,'cluster':'question_family','weighting':'criterion',
               'minimum_responses':600,'minimum_families':60,'minimum_zero':150,'minimum_partial':150,
               'confirmation_use_count':1}
        if any(type(protocol.get(k)) is not type(v) or protocol[k]!=v for k,v in fixed.items()):
            return invalid('PROTOCOL_INVALID')
        def stamp(key):
            value=datetime.fromisoformat(protocol[key].replace('Z','+00:00'))
            if value.tzinfo is None or value>datetime.now(timezone.utc):raise ValueError('time')
            return value
        if not stamp('confirmation_sealed_at')<=stamp('locked_at')<stamp('candidate_selected_at')<stamp('results_started_at'):
            return invalid('PROTOCOL_NOT_PROSPECTIVE')
        width=protocol['max_interval_width']
        if type(width) not in (int,float) or not math.isfinite(width) or not 0<width<=0.1:
            return invalid('PRECISION_POLICY_INVALID')
        def index(rows):
            result={}
            for row in rows:
                key=(row['id'],row['criterion_id'])
                if key in result or any(not isinstance(v,str) or not v for v in (*key,row['question_family'])):
                    raise ValueError('identity')
                gold=row['gold_ticks'];maximum=row['max_ticks'];pred=row['predicted_ticks']
                if (type(gold) is not int or type(maximum) is not int or not 0<=gold<=maximum or maximum<=0
                        or type(row['abstained']) is not bool
                        or (row['abstained'] and pred is not None)
                        or (not row['abstained'] and (type(pred) is not int or not 0<=pred<=maximum))):
                    raise ValueError('ticks')
                result[key]=row
            return result
        left=index(baseline);right=index(candidate)
        if not left or set(left)!=set(right):return invalid('PAIRED_INVENTORY_MISMATCH')
        for key in left:
            if any(left[key][field]!=right[key][field] for field in ('question_family','gold_ticks','max_ticks')):
                return invalid('PAIRED_SOURCE_MISMATCH')
        families=sorted({row['question_family'] for row in left.values()})
        response_families={}
        response_totals={}
        for row in left.values():
            previous=response_families.setdefault(row['id'],row['question_family'])
            if previous!=row['question_family']:return invalid('QUESTION_CLUSTER_MISMATCH')
            totals=response_totals.setdefault(row['id'],[0,0])
            totals[0]+=row['gold_ticks']
            totals[1]+=row['max_ticks']
        # Recruitment floors count complete responses, while the registered
        # error estimator below retains criterion weighting. A mixed zero/full
        # response is partial credit, never a zero-credit response.
        zero=sum(gold==0 for gold,maximum in response_totals.values())
        partial=sum(0<gold<maximum for gold,maximum in response_totals.values())
        if len(response_families)<600 or len(families)<60 or zero<150 or partial<150:
            return {'status':'INCONCLUSIVE','reason':'INSUFFICIENT_SAMPLE','superiority_claim':False}
        import numpy as np
        # Columns: partial baseline error, candidate error, count; zero-credit
        # false awards baseline/candidate/count. Resample whole families.
        matrix=np.zeros((len(families),6));family_index={name:i for i,name in enumerate(families)}
        response_errors={}
        for key,a in left.items():
            b=right[key];target=matrix[family_index[a['question_family']]]
            if 0<a['gold_ticks']<a['max_ticks']:
                errors=[1.0 if r['abstained'] else abs(r['predicted_ticks']-r['gold_ticks'])/r['max_ticks'] for r in (a,b)]
                target[:3]+=np.array([*errors,1])
                response_errors.setdefault(a['id'],[]).append(errors)
            if a['gold_ticks']==0:
                target[3:]+=np.array([int(not r['abstained'] and r['predicted_ticks']>0) for r in (a,b)]+[1])
        totals=matrix.sum(axis=0)
        if totals[2]==0 or totals[5]==0:
            return {'status':'INCONCLUSIVE','reason':'EMPTY_METRIC_DENOMINATOR','superiority_claim':False}
        base,cand=totals[:2]/totals[2];false_base,false_cand=totals[3:5]/totals[5]
        rng=np.random.default_rng(20260912)
        samples=matrix[rng.integers(0,len(families),size=(10000,len(families)))].sum(axis=1)
        if np.any(samples[:,2]==0) or np.any(samples[:,5]==0):
            return {'status':'INCONCLUSIVE','reason':'EMPTY_BOOTSTRAP_DENOMINATOR','superiority_claim':False}
        delta=(samples[:,1]-samples[:,0])/samples[:,2]
        false_delta=(samples[:,4]-samples[:,3])/samples[:,5]
        interval=np.percentile(delta,[2.5,97.5]).tolist()
        false_interval=np.percentile(false_delta,[2.5,97.5]).tolist()
        equal_case=np.mean([np.mean(values,axis=0) for values in response_errors.values()],axis=0)
        return {'status':'ELIGIBLE' if interval[1]-interval[0]<=width else 'INCONCLUSIVE',
                'partial_baseline_mae':float(base),'partial_candidate_mae':float(cand),
                'partial_relative_reduction':float((base-cand)/base) if base else None,
                'partial_delta_ci95':interval,'false_award_delta':float(false_cand-false_base),
                'false_award_delta_ci95':false_interval,'equal_case_partial_mae':equal_case.tolist(),
                'responses':len(response_families),'families':len(families),
                'superiority_claim':False,'execution_authenticated':False}
    except (KeyError,ValueError,TypeError,AttributeError):
        return invalid('COMPARISON_INVALID')


def controlled_ablations(control, treatment):
    invalid=lambda reason:{'schema_version':'scoring-ablation-verdict-v1','status':'INELIGIBLE',
                           'reason':reason,'superiority_claim':False,'execution_authenticated':False,
                           'serving_authorized':False}
    required={'schema_version','factor','weights_sha256','algorithm_policy_sha256','data_sha256',
              'policy_anchor_sha256','budget','shared_numeric_rule_logic'}
    try:
        if (not isinstance(control,dict) or not isinstance(treatment,dict)
                or set(control)!=required or set(treatment)!=required
                or control['schema_version']!='scoring-ablation-v1'
                or treatment['schema_version']!='scoring-ablation-v1'
                or control['factor'] not in ('weights','algorithm_policy')
                or treatment['factor']!=control['factor']):
            return invalid('ABLATION_POLICY_INVALID')
        for field,reason in (('data_sha256','CHANGED_DATA_COMPARISON'),
                             ('policy_anchor_sha256','ABLATION_POLICY_INVALID'),
                             ('budget','ABLATION_BUDGET_MISMATCH')):
            if control[field]!=treatment[field]:
                return invalid(reason)
        weights_differ=control['weights_sha256']!=treatment['weights_sha256']
        policy_differ=control['algorithm_policy_sha256']!=treatment['algorithm_policy_sha256']
        if control['factor']=='weights':
            if not weights_differ or policy_differ:
                return invalid('CHANGED_POLICY_WEIGHT_ATTRIBUTION')
            if control['shared_numeric_rule_logic'] is not True or treatment['shared_numeric_rule_logic'] is not True:
                return invalid('SHARED_LOGIC_UNDISCLOSED')
        elif not policy_differ or weights_differ:
            return invalid('CHANGED_POLICY_WEIGHT_ATTRIBUTION')
        return {'schema_version':'scoring-ablation-verdict-v1','status':'ELIGIBLE',
                'factor':control['factor'],'data_sha256':control['data_sha256'],
                'policy_anchor_sha256':control['policy_anchor_sha256'],'budget':control['budget'],
                'superiority_claim':False,'execution_authenticated':False,'serving_authorized':False}
    except (KeyError,TypeError):
        return invalid('ABLATION_POLICY_INVALID')


def partial_improvement(comparison, minimum_relative_reduction=0.20, max_false_award_upper=0.02):
    invalid=lambda reason:{'schema_version':'scoring-partial-improvement-v1','status':'INELIGIBLE',
                           'reason':reason,'superiority_claim':False,'execution_authenticated':False,
                           'serving_authorized':False}
    if not isinstance(comparison,dict):
        return invalid('COMPARISON_INVALID')
    status=comparison.get('status')
    if status=='INELIGIBLE':
        return invalid('COMPARISON_INELIGIBLE')
    if status=='INCONCLUSIVE':
        return {'schema_version':'scoring-partial-improvement-v1','status':'INCONCLUSIVE',
                'reason':comparison.get('reason') or 'INSUFFICIENT_SAMPLE','superiority_claim':False,
                'execution_authenticated':False,'serving_authorized':False}
    if status!='ELIGIBLE':
        return invalid('IMPROVEMENT_POLICY_INVALID')
    reduction=comparison.get('partial_relative_reduction')
    interval=comparison.get('partial_delta_ci95')
    false_delta=comparison.get('false_award_delta')
    false_interval=comparison.get('false_award_delta_ci95')
    numeric=lambda value:isinstance(value,(int,float)) and not isinstance(value,bool) and math.isfinite(value)
    if (not numeric(reduction) or not isinstance(interval,list) or len(interval)!=2
            or not all(numeric(value) for value in interval)
            or not numeric(false_delta) or not isinstance(false_interval,list) or len(false_interval)!=2
            or not all(numeric(value) for value in false_interval)
            or interval[0]>interval[1] or false_interval[0]>false_interval[1]):
        return invalid('IMPROVEMENT_POLICY_INVALID')
    met=(reduction>=minimum_relative_reduction and interval[1]<0
         and false_delta<=0 and false_interval[1]<=max_false_award_upper)
    return {'schema_version':'scoring-partial-improvement-v1','status':'ELIGIBLE' if met else 'INCONCLUSIVE',
            'reason':None if met else 'IMPROVEMENT_THRESHOLD_NOT_MET',
            'partial_relative_reduction':float(reduction),'partial_delta_ci95':[float(value) for value in interval],
            'false_award_delta':float(false_delta),'false_award_delta_ci95':[float(value) for value in false_interval],
            'minimum_relative_reduction':minimum_relative_reduction,
            'max_false_award_upper':max_false_award_upper,'superiority_claim':False,
            'execution_authenticated':False,'serving_authorized':False}


SEVERE_ERROR_SCHEMA='scoring-severe-error-v1'
PROMOTION_GATE_SCHEMA='scoring-promotion-gate-v1'


def _severe_error(row):
    if row['abstained'] is True:
        return 1
    if row['gold_ticks']==0:
        return int(row['predicted_ticks']>0)
    return int(abs(row['predicted_ticks']-row['gold_ticks'])*2>=row['max_ticks'])


def _slice_summary(rows):
    scored=[row for row in rows if row['abstained'] is not True]
    normalized=sum(1.0 if row['abstained'] is True
                   else abs(row['predicted_ticks']-row['gold_ticks'])/row['max_ticks'] for row in rows)
    return {'denominator':len(rows),'scored':len(scored),'abstentions':len(rows)-len(scored),
            'severe':sum(_severe_error(row) for row in rows),
            'all_attempt_normalized_error':normalized}


def severe_error_report(rows,*,slice_field='slice',minimum_slice_responses=60):
    invalid=lambda reason:{'schema_version':SEVERE_ERROR_SCHEMA,'status':'INELIGIBLE','reason':reason,
                           'sparse_slices':[],'promotion_allowed':False,'authentic_qualified':False,
                           'serving_authorized':False,'superiority_claim':False}
    try:
        if not isinstance(rows,list) or not rows:
            return invalid('SLICE_INVENTORY_INVALID')
        minimum=minimum_slice_responses
        if type(minimum) is not int or minimum<1:
            return invalid('SLICE_POLICY_INVALID')
        for row in rows:
            if (not isinstance(row,dict) or not isinstance(row.get('question_family'),str)
                    or not row['question_family'] or type(row.get('gold_ticks')) is not int
                    or type(row.get('max_ticks')) is not int or row['max_ticks']<=0
                    or not 0<=row['gold_ticks']<=row['max_ticks']
                    or type(row.get('abstained')) is not bool
                    or (row['abstained'] and row.get('predicted_ticks') is not None)
                    or (not row['abstained'] and (type(row.get('predicted_ticks')) is not int
                                                  or not 0<=row['predicted_ticks']<=row['max_ticks']))):
                return invalid('SLICE_ROW_INVALID')
        groups={}
        for row in rows:
            name=row.get(slice_field)
            if not isinstance(name,str) or not name:
                name='all'
            groups.setdefault(name,[]).append(row)
        per={}
        sparse=[]
        for name,group in sorted(groups.items()):
            summary=_slice_summary(group)
            precision='SUFFICIENT' if len(group)>=minimum else 'INSUFFICIENT'
            summary.update(slice=name,families=len({row['question_family'] for row in group}),
                           severe_error_rate=summary['severe']/len(group),
                           coverage=summary['scored']/len(group),
                           all_attempt_normalized_mae=summary['all_attempt_normalized_error']/len(group),
                           precision=precision)
            summary.pop('all_attempt_normalized_error')
            if precision=='INSUFFICIENT':
                sparse.append(name)
            per[name]=summary
        overall=_slice_summary(rows)
        overall.update(slice='all',families=len({row['question_family'] for row in rows}),
                       severe_error_rate=overall['severe']/len(rows),
                       coverage=overall['scored']/len(rows),
                       all_attempt_normalized_mae=overall['all_attempt_normalized_error']/len(rows))
        overall.pop('all_attempt_normalized_error')
        return {'schema_version':SEVERE_ERROR_SCHEMA,
                'status':'ELIGIBLE' if not sparse else 'INCONCLUSIVE',
                'reason':None if not sparse else 'SPARSE_SLICE','sparse_slices':sparse,
                'minimum_slice_responses':minimum,'overall':overall,'per_slice':per,
                'promotion_allowed':False,'authentic_qualified':False,
                'serving_authorized':False,'superiority_claim':False}
    except (KeyError,TypeError,ZeroDivisionError):
        return invalid('SLICE_INVENTORY_INVALID')


def promotion_gate(protocol,baseline,candidate,*,attempts=None,holdout=None,manifest=None,
                   minimum_attempts=1000,minimum_slice_responses=60,hardware='synthetic-cpu'):
    def verdict(status,reason,**extra):
        return {'schema_version':PROMOTION_GATE_SCHEMA,'status':status,'reason':reason,
                'authentic_qualified':False,'serving_authorized':False,'superiority_claim':False,
                'execution_authenticated':False,'approval_created':False,**extra}
    holdout=holdout if isinstance(holdout,dict) else {}
    state=holdout.get('state')
    if state!='UNUSED' or holdout.get('exposed') is True or holdout.get('retuned_after_exposure') is True:
        reason=('HOLDOUT_MISSING' if state in (None,'MISSING')
                else 'HOLDOUT_CONSUMED' if state=='CONSUMED'
                else 'HOLDOUT_EXPOSED' if holdout.get('exposed') is True
                else 'RETUNED_AFTER_EXPOSURE' if holdout.get('retuned_after_exposure') is True
                else 'HOLDOUT_INVALID')
        return verdict('INELIGIBLE',reason,holdout=holdout)
    if manifest is not None:
        if not isinstance(manifest,dict):
            return verdict('INELIGIBLE','SOURCE_DRIFT',manifest=manifest)
        if (not isinstance(manifest.get('source_manifest_sha256'),str)
                or manifest.get('source_manifest_sha256')!=manifest.get('observed_source_sha256')):
            return verdict('INELIGIBLE','SOURCE_DRIFT',manifest=manifest)
        if manifest.get('config_sha256')!=manifest.get('observed_config_sha256'):
            return verdict('INELIGIBLE','CONFIG_DRIFT',manifest=manifest)
    comparison=compare(protocol,baseline,candidate)
    if comparison.get('status')=='INELIGIBLE':
        return verdict('INELIGIBLE',comparison.get('reason'),comparison=comparison)
    if comparison.get('status')=='INCONCLUSIVE':
        return verdict('INCONCLUSIVE',comparison.get('reason'),comparison=comparison)
    budget=None
    if attempts is not None:
        from scripts.benchmark_scoring_runtime import performance_budget
        budget=performance_budget(attempts,hardware,minimum_attempts=minimum_attempts)
        if budget.get('status')!='ELIGIBLE':
            return verdict('INCONCLUSIVE',budget.get('reason') or 'ATTEMPT_BUDGET_INSUFFICIENT',
                           comparison=comparison,attempts=budget)
    report=severe_error_report(candidate,minimum_slice_responses=minimum_slice_responses)
    if report.get('status')!='ELIGIBLE':
        return verdict('INCONCLUSIVE',report.get('reason') or 'SLICE_INSUFFICIENT',
                       comparison=comparison,attempts=budget,severe_error=report)
    return verdict('ELIGIBLE',None,comparison=comparison,attempts=budget,severe_error=report)


def confirmation_identity(document):
    """Ignore JSON layout and case order, retaining all case/rubric content."""
    from khtn.governance.scoring_execution import canonical_sha

    def ordered(rows):
        if not isinstance(rows,list) or not rows:
            raise ValueError('CONFIRMATION_INVENTORY_INVALID')
        ids=[row.get('id') if isinstance(row,dict) else None for row in rows]
        if any(not isinstance(identity,str) or not identity.strip() for identity in ids):
            raise ValueError('CONFIRMATION_INVENTORY_INVALID')
        if len(ids)!=len(set(ids)):
            raise ValueError('CONFIRMATION_INVENTORY_INVALID')
        return sorted(rows,key=lambda row:row['id'])

    if isinstance(document,list):
        document=ordered(document)
    elif isinstance(document,dict) and 'cases' in document:
        document={**document,'cases':ordered(document['cases'])}
    elif not isinstance(document,dict) or not document:
        raise ValueError('CONFIRMATION_INVENTORY_INVALID')
    return canonical_sha(document)


def read_confirmation(path):
    from pathlib import Path
    from khtn.governance.scoring_acceptance import strict_json, strict_loads
    path=Path(path)
    if path.suffix=='.jsonl':
        return [strict_loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]
    return strict_json(path)


def lock_comparison(files, output):
    """Freeze prospective inputs. This creates no independent approval."""
    from pathlib import Path
    from khtn.governance.scoring_execution import atomic_json, sha
    base={'protocol','confirmation','candidate','baseline'}
    split_bound={'split_receipt','split_admission'}
    if set(files) not in (base,base|split_bound):
        raise ValueError('COMPARISON_LOCK_INVALID')
    bindings={name:{'path':str(Path(path).resolve()),'sha256':sha(Path(path))} for name,path in files.items()}
    identity=confirmation_identity(read_confirmation(Path(files['confirmation'])))
    if any(sha(Path(item['path']))!=item['sha256'] for item in bindings.values()):
        raise ValueError('COMPARISON_INPUT_DRIFT')
    version='scoring-comparison-lock-v4' if set(files)==base|split_bound else 'scoring-comparison-lock-v3'
    record={'schema_version':version,'locked_at':datetime.now(timezone.utc).isoformat(),
            'bindings':bindings,'confirmation_identity_sha256':identity,'approval_created':False}
    output=Path(output);output.parent.mkdir(parents=True,exist_ok=True)
    atomic_json(output,record)
    return record


def claim_confirmation(lock_path, custody_directory, *, expected_lock_sha256):
    """Consume a corpus once before inference under an external custody directory.

    The caller must protect this directory and pin the approved lock digest.
    Failed attempts remain consumed. A new candidate cannot reset this record.
    """
    from pathlib import Path
    from khtn.governance.scoring_acceptance import strict_json
    from khtn.governance.scoring_execution import atomic_json, sha
    lock_path=Path(lock_path)
    if sha(lock_path)!=expected_lock_sha256:raise ValueError('COMPARISON_INPUT_DRIFT')
    lock=strict_json(lock_path)
    valid_bindings=({'protocol','confirmation','candidate','baseline'},
                    {'protocol','confirmation','candidate','baseline','split_receipt','split_admission'})
    if (lock.get('schema_version') not in ('scoring-comparison-lock-v3','scoring-comparison-lock-v4')
            or set(lock.get('bindings',{})) not in valid_bindings):
        raise ValueError('COMPARISON_LOCK_INVALID')
    try:
        if any(sha(Path(item['path']))!=item['sha256'] for item in lock['bindings'].values()):
            raise ValueError('COMPARISON_INPUT_DRIFT')
    except (OSError,KeyError,TypeError):raise ValueError('COMPARISON_INPUT_DRIFT') from None
    corpus_sha=lock['bindings']['confirmation']['sha256']
    identity=confirmation_identity(read_confirmation(Path(lock['bindings']['confirmation']['path'])))
    if (identity!=lock.get('confirmation_identity_sha256') or sha(lock_path)!=expected_lock_sha256
            or any(sha(Path(item['path']))!=item['sha256'] for item in lock['bindings'].values())):
        raise ValueError('COMPARISON_INPUT_DRIFT')
    directory=Path(custody_directory);directory.mkdir(parents=True,exist_ok=True)
    # Legacy byte-only claims cannot establish that a differently serialized
    # corpus is fresh. Require a reviewed migration; never reset their history.
    for path in directory.glob('*.json'):
        prior=strict_json(path)
        if not isinstance(prior,dict) or prior.get('schema_version')!='scoring-confirmation-use-v3':
            raise ValueError('CONFIRMATION_CUSTODY_MIGRATION_REQUIRED')
    record={'schema_version':'scoring-confirmation-use-v3','state':'CLAIMED',
            'claimed_at':datetime.now(timezone.utc).isoformat(),'confirmation_sha256':corpus_sha,
            'confirmation_identity_sha256':identity,
            'lock_sha256':expected_lock_sha256,'confirmation_use_count':1,'serving_authorized':False}
    try:atomic_json(directory/(identity+'.json'),record)
    except FileExistsError:raise ValueError('CONFIRMATION_ALREADY_CONSUMED') from None
    return record


def _timestamp(value):
    parsed=datetime.fromisoformat(str(value).replace('Z','+00:00'))
    if parsed.tzinfo is None:
        raise ValueError('COMPARISON_TIMESTAMP_INVALID')
    return parsed


def _source_families(corpus):
    from pathlib import Path
    from khtn.governance.scoring_acceptance import strict_loads
    mapping={}
    for line in Path(corpus).read_text(encoding='utf-8').splitlines():
        if not line.strip():
            continue
        row=strict_loads(line)
        family=row.get('question_family')
        if not isinstance(family,str) or not family.strip():
            return None
        mapping[row['id']]=family
    return mapping or None


def _family_map(corpus,inventory,family_manifest,protocol):
    from pathlib import Path
    from khtn.governance.scoring_acceptance import strict_json
    from khtn.governance.scoring_execution import sha
    case_ids={case['case_id'] for case in inventory['cases']}
    source=_source_families(corpus)
    if family_manifest is not None:
        path=Path(family_manifest)
        if not path.is_file():
            raise ValueError('FAMILY_MANIFEST_MISSING')
        digest=sha(path)
        if protocol.get('question_family_manifest_sha256')!=digest:
            raise ValueError('FAMILY_MANIFEST_UNBOUND')
        document=strict_json(path)
        if not isinstance(document,dict) or not document:
            raise ValueError('FAMILY_MANIFEST_INVALID')
        if any(not isinstance(key,str) or not key or not isinstance(value,str) or not value.strip()
               for key,value in document.items()):
            raise ValueError('FAMILY_MANIFEST_INVALID')
        if set(document)!=case_ids:
            raise ValueError('FAMILY_MANIFEST_INVENTORY_MISMATCH')
        if source is not None and document!=source:
            raise ValueError('FAMILY_SOURCE_CONFLICT')
        return document,digest
    if source is None:
        raise ValueError('FAMILY_SOURCE_UNBOUND')
    if set(source)!=case_ids:
        raise ValueError('FAMILY_MANIFEST_INVENTORY_MISMATCH')
    return source,None


def _resolve_claim(claim,pair,identity):
    from pathlib import Path
    from khtn.governance.scoring_acceptance import strict_json
    from khtn.governance.scoring_execution import sha
    path=Path(claim)
    if path.is_dir():
        matches=[]
        for candidate in sorted(path.glob('*.json')):
            try:
                document=strict_json(candidate)
            except (OSError,ValueError,TypeError):
                continue
            if isinstance(document,dict) and document.get('confirmation_identity_sha256')==identity:
                matches.append(candidate)
        if not matches:
            raise ValueError('CLAIM_MISSING')
        if len({sha(item) for item in matches})!=1:
            raise ValueError('CONFIRMATION_REUSED')
        path=matches[0]
    if not path.is_file():
        raise ValueError('CLAIM_MISSING')
    if sha(path)!=pair.get('claim_sha256'):
        raise ValueError('CLAIM_DIGEST_MISMATCH')
    return path


def _normalize_records(result,inventory,families):
    source={(row['case_id'],row['criterion_id']):row for row in inventory['criteria']}
    rows=[]
    for record in result['prediction_records']:
        key=(record.get('case_id'),record.get('criterion_id'))
        if key not in source:
            raise ValueError('RESULT_INVENTORY_MISMATCH')
        origin=source[key]
        if record.get('abstained') is True:
            predicted=None
        elif record.get('abstained') is False:
            predicted=record.get('predicted_ticks')
            if type(predicted) is not int:
                raise ValueError('RESULT_TICK_INVALID')
        else:
            raise ValueError('RESULT_ABSTENTION_INVALID')
        if record['case_id'] not in families:
            raise ValueError('QUESTION_FAMILY_MISSING')
        rows.append({'id':record['case_id'],'criterion_id':record['criterion_id'],
                     'question_family':families[record['case_id']],'gold_ticks':origin['gold_ticks'],
                     'max_ticks':origin['max_ticks'],'predicted_ticks':predicted,
                     'abstained':record['abstained']})
    rows.sort(key=lambda row:(row['id'],row['criterion_id']))
    return rows


def _authenticate_pair(lock_path,claim,pair_path,anchor_path,family_manifest):
    from pathlib import Path
    from khtn.governance.scoring_acceptance import (
        check_execution_entry, confined_path, strict_json, verify_policy_anchor,
    )
    from khtn.governance.scoring_execution import sha
    from khtn.governance.scoring_metrics import check_inventory, check_metrics, read_inventory
    lock_path=Path(lock_path).resolve()
    pair_path=Path(pair_path).resolve()
    anchor_path=Path(anchor_path).resolve()
    lock=strict_json(lock_path)
    lock_version=lock.get('schema_version')
    if lock_version not in ('scoring-comparison-lock-v3','scoring-comparison-lock-v4'):
        raise ValueError('COMPARISON_LOCK_INVALID')
    bindings=lock.get('bindings')
    expected_bindings=({'protocol','confirmation','candidate','baseline'}
                       if lock_version=='scoring-comparison-lock-v3'
                       else {'protocol','confirmation','candidate','baseline','split_receipt','split_admission'})
    if not isinstance(bindings,dict) or set(bindings)!=expected_bindings:
        raise ValueError('COMPARISON_LOCK_INVALID')
    lock_digest=sha(lock_path)
    touched=[]
    for item in bindings.values():
        if not isinstance(item,dict) or set(item)!={'path','sha256'}:
            raise ValueError('COMPARISON_LOCK_INVALID')
        path=Path(item['path'])
        if not path.is_file() or sha(path)!=item['sha256']:
            raise ValueError('COMPARISON_INPUT_DRIFT')
        touched.append((path,item['sha256']))
    protocol=strict_json(Path(bindings['protocol']['path']))
    corpus=Path(bindings['confirmation']['path'])
    identity=confirmation_identity(read_confirmation(corpus))
    if identity!=lock.get('confirmation_identity_sha256'):
        raise ValueError('CONFIRMATION_IDENTITY_MISMATCH')
    if lock_version=='scoring-comparison-lock-v4':
        from scripts.build_scoring_evaluation import (
            load_split_admission, verify_split_binding, _Reject,
        )
        try:
            split_admission=load_split_admission(bindings['split_admission']['path'])
            verify_split_binding(bindings['split_receipt']['path'],corpus,split_admission)
        except _Reject as exc:
            raise ValueError(exc.reason) from None
        if not (_timestamp(split_admission['sealed_at'])<=_timestamp(lock['locked_at'])):
            raise ValueError('SPLIT_ADMISSION_AFTER_LOCK')
    pair=strict_json(pair_path)
    pair_digest=sha(pair_path)
    if pair.get('schema_version')!='scoring-paired-execution-v1' or pair.get('state')!='SUCCEEDED':
        raise ValueError('PAIRED_EXECUTION_NOT_SUCCEEDED')
    if pair.get('lock_sha256')!=lock_digest or pair.get('confirmation_identity_sha256')!=identity:
        raise ValueError('COMPARISON_INPUT_DRIFT')
    claim_path=_resolve_claim(claim,pair,identity)
    claim_digest=sha(claim_path)
    claim_record=strict_json(claim_path)
    if claim_record.get('schema_version')!='scoring-confirmation-use-v3' or claim_record.get('state')!='CLAIMED':
        raise ValueError('CLAIM_INVALID')
    if claim_record.get('confirmation_use_count')!=1:
        raise ValueError('CONFIRMATION_REUSED')
    if claim_record.get('lock_sha256')!=lock_digest:
        raise ValueError('CLAIM_LOCK_MISMATCH')
    if claim_record.get('confirmation_identity_sha256')!=identity:
        raise ValueError('CLAIM_IDENTITY_MISMATCH')
    if claim_record.get('confirmation_sha256')!=bindings['confirmation']['sha256']:
        raise ValueError('CLAIM_CORPUS_MISMATCH')
    anchor_digest=sha(anchor_path)
    anchor_document=strict_json(anchor_path)
    if pair.get('policy_anchor_sha256')!=anchor_digest:
        raise ValueError('ANCHOR_MISMATCH')
    if protocol.get('policy_anchor_sha256')!=anchor_digest:
        raise ValueError('ANCHOR_UNBOUND')
    paths=protocol.get('execution_paths')
    if (not isinstance(paths,list) or not paths or len(paths)!=len(set(paths))
            or any(path not in ('deterministic','semantic','semantic_pure') for path in paths)):
        raise ValueError('COMPARISON_PATHS_INVALID')
    runs=pair.get('runs')
    if not isinstance(runs,dict) or set(runs)!={'baseline','candidate'}:
        raise ValueError('PAIRED_ROLES_MISMATCH')
    for role in ('baseline','candidate'):
        if not isinstance(runs[role],dict) or set(runs[role])!=set(paths):
            raise ValueError('PAIRED_PATH_INVENTORY_MISMATCH')
    inventory=read_inventory(corpus)
    families,family_digest=_family_map(corpus,inventory,family_manifest,protocol)
    rows={}
    starts={}
    outputs={}
    repo_roots={}
    for role in ('baseline','candidate'):
        manifest_path=Path(bindings[role]['path'])
        manifest=strict_json(manifest_path)
        repo_root=Path(manifest['repo_root']).resolve()
        repo_roots[role]=repo_root
        exec_dir=(pair_path.parent/role).resolve()
        try:
            entry={'input_manifest':str(manifest_path.resolve().relative_to(repo_root)),
                   'execution_dir':str(exec_dir.relative_to(repo_root)),'label':manifest['label']}
        except ValueError:
            raise ValueError('EXECUTION_DIR_OUTSIDE_ROOT') from None
        if check_execution_entry(entry,repo_root,paths,anchor_digest):
            raise ValueError('EXECUTION_ENTRY_INVALID')
        rows[role]={}
        for path in paths:
            result_path=exec_dir/path/'result.json'
            receipt_path=exec_dir/path/'receipt.json'
            result=strict_json(result_path)
            if check_inventory(result,inventory) or check_metrics(result,inventory):
                raise ValueError('RESULT_SOURCE_MISMATCH')
            if runs[role][path].get('result_sha256')!=sha(result_path):
                raise ValueError('RESULT_DIGEST_MISMATCH')
            if runs[role][path].get('receipt_sha256')!=sha(receipt_path):
                raise ValueError('RECEIPT_DIGEST_MISMATCH')
            receipt=strict_json(receipt_path)
            starts[(role,path)]=_timestamp(receipt['started_at'])
            if _timestamp(receipt['finished_at'])<starts[(role,path)]:
                raise ValueError('EXECUTION_TIMELINE_INVALID')
            outputs[str(result_path)]=runs[role][path]['result_sha256']
            outputs[str(receipt_path)]=runs[role][path]['receipt_sha256']
            rows[role][path]=_normalize_records(result,inventory,families)
    if repo_roots['baseline']!=repo_roots['candidate']:
        raise ValueError('EXECUTION_ROOT_MISMATCH')
    policy_name=anchor_document['bindings']['policy']['path']
    if verify_policy_anchor(confined_path(repo_roots['baseline'],policy_name),anchor_path,repo_roots['baseline']):
        raise ValueError('POLICY_ANCHOR_INVALID')
    first_start=min(starts.values())
    if not (_timestamp(protocol['confirmation_sealed_at'])<=_timestamp(protocol['locked_at'])
            <=_timestamp(lock['locked_at'])):
        raise ValueError('PROTOCOL_RECORDED_AFTER_LOCK')
    if not (_timestamp(lock['locked_at'])<=_timestamp(claim_record['claimed_at'])):
        raise ValueError('CLAIM_BEFORE_LOCK')
    if not (_timestamp(protocol['candidate_selected_at'])<=_timestamp(claim_record['claimed_at'])):
        raise ValueError('PROTOCOL_RECORDED_AFTER_CLAIM')
    if not (_timestamp(claim_record['claimed_at'])<=first_start):
        raise ValueError('CLAIM_AFTER_EXECUTION')
    if not (_timestamp(protocol['results_started_at'])<=first_start):
        raise ValueError('PROTOCOL_RECORDED_AFTER_RESULTS')
    comparison_path=protocol.get('comparison_path')
    if comparison_path is None:
        if len(paths)==1:
            comparison_path=paths[0]
        else:
            raise ValueError('COMPARISON_PATH_UNSPECIFIED')
    if comparison_path not in paths:
        raise ValueError('COMPARISON_PATH_INVALID')
    comparison=compare(protocol,rows['baseline'][comparison_path],rows['candidate'][comparison_path])
    if sha(lock_path)!=lock_digest or sha(anchor_path)!=anchor_digest or sha(pair_path)!=pair_digest:
        raise ValueError('COMPARISON_INPUT_DRIFT')
    if sha(claim_path)!=claim_digest:
        raise ValueError('CLAIM_DRIFT')
    for path,digest in touched:
        if sha(path)!=digest:
            raise ValueError('COMPARISON_INPUT_DRIFT')
    if family_manifest is not None and sha(Path(family_manifest))!=family_digest:
        raise ValueError('COMPARISON_INPUT_DRIFT')
    for path,digest in outputs.items():
        if sha(Path(path))!=digest:
            raise ValueError('OUTPUT_DRIFT')
    return {'schema_version':'scoring-statistical-protocol-v1','status':comparison.get('status'),
            'reason':comparison.get('reason'),'execution_authenticated':True,
            'superiority_claim':False,'serving_authorized':False,'lock_sha256':lock_digest,
            'claim_sha256':claim_digest,'paired_execution_sha256':pair_digest,
            'policy_anchor_sha256':anchor_digest,'confirmation_sha256':bindings['confirmation']['sha256'],
            'confirmation_identity_sha256':identity,'family_manifest_sha256':family_digest,
            'execution_paths':paths,'comparison_path':comparison_path,
            'baseline_manifest_sha256':bindings['baseline']['sha256'],
            'candidate_manifest_sha256':bindings['candidate']['sha256'],
            'normalized_record_counts':{role:len(rows[role][comparison_path]) for role in ('baseline','candidate')},
            'comparison':comparison}


def statistical_protocol(lock,claim,pair,anchor,family_manifest=None,output=None):
    """Authenticate executed pair bytes, normalize to comparison rows, run arithmetic."""
    import re
    from pathlib import Path
    from khtn.governance.scoring_execution import atomic_json
    try:
        result=_authenticate_pair(lock,claim,pair,anchor,family_manifest)
    except (OSError,ValueError,TypeError,KeyError,AttributeError) as exc:
        detail=str(exc)
        reason=detail if re.fullmatch(r'[A-Z0-9_]+',detail or '') else 'AUTHENTICATION_INVALID'
        result={'schema_version':'scoring-statistical-protocol-v1','status':'INELIGIBLE',
                'reason':reason,'execution_authenticated':False,'superiority_claim':False,
                'serving_authorized':False}
    if output is not None:
        destination=Path(output)
        destination.parent.mkdir(parents=True,exist_ok=True)
        atomic_json(destination,result)
    return result


if __name__=='__main__':
    raise SystemExit(main())
