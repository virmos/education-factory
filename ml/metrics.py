"""Observation-level ranking metrics and paired uncertainty, no fabricated denominators."""
import math,random
from collections import defaultdict


def wilson(success,n,z=1.959963984540054):
    if not n:return None
    p=success/n;den=1+z*z/n;mid=(p+z*z/(2*n))/den;half=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
    return [max(0,mid-half),min(1,mid+half)]


def summarize(observations,predictions,threshold,scope_decisions=None,margin_threshold=None):
    ids=[r['id'] for r in observations]
    if len(ids)!=len(set(ids)) or set(ids)!=set(predictions):raise ValueError('Prediction IDs must match distinct observations exactly')
    if scope_decisions is not None:
        if set(scope_decisions)!=set(ids):raise ValueError('Scope decision IDs must match observations exactly')
        from khtn.ai.scope_gate import allowed_for_ranking
        for decision in scope_decisions.values():allowed_for_ranking(decision)
    eligible=[];outside=[];by_id={};slices=defaultdict(list)
    scope_counts=defaultdict(int)
    for row in observations:
        scores=predictions[row['id']]
        if set(scores)!=set(row['labels']):raise ValueError('Concept vocabulary mismatch')
        if any(type(v) not in {int,float} or not math.isfinite(v) for v in scores.values()):raise ValueError('Nonfinite prediction')
        ranking=sorted(scores,key=lambda c:(-scores[c],c));relevant={c for c,v in row['labels'].items() if v==1}
        decision=scope_decisions[row['id']] if scope_decisions is not None else {'status':'CANDIDATE','rule':'not_provided'}
        scope_status=decision['status'];scope_counts[scope_status]+=1
        margin = scores[ranking[0]] - scores[ranking[1]] if len(ranking) > 1 else math.inf
        margin_ok = margin_threshold is None or margin >= margin_threshold
        emitted=[c for c in ranking[:3] if scores[c]>=threshold] if scope_status=='CANDIDATE' and margin_ok else []
        item={'id':row['id'],'eligible':bool(relevant),'emitted':int(bool(emitted)),'abstained':not emitted,
            'top1':int(bool(emitted) and emitted[0] in relevant),'top3':int(bool(emitted) and bool(set(emitted)&relevant)),
            'raw_top1':int(ranking[0] in relevant),'raw_top3':int(bool(set(ranking[:3])&relevant)),
            'false_suggestion':int(bool(emitted) and not relevant),'mrr':next((1/(i+1) for i,c in enumerate(ranking) if c in relevant),0),
            'scope_status':scope_status,'scope_rule':decision['rule']}
        dcg=sum((1 if c in relevant else 0)/math.log2(i+2) for i,c in enumerate(ranking[:3]))
        ideal=sum(1/math.log2(i+2) for i in range(min(3,len(relevant))))
        item['ndcg3']=dcg/ideal if ideal else None;by_id[row['id']]=item
        (eligible if relevant else outside).append(item)
        for name,active in [('ambiguous',row.get('ambiguous')),('noisy',row.get('noisy')),('short',len(row['text'].split())<=8)]:
            if active:slices[name].append(item)
    def rate(items,key):
        n=len(items);success=sum(x[key] for x in items)
        return {'numerator':success,'denominator':n,'estimate':success/n if n else None,'ci95':wilson(success,n)}
    emitted_eligible=[x for x in eligible if x['emitted']]
    result={k:rate(emitted_eligible,k) for k in ['top1','top3']}
    result.update(raw_top1=rate(eligible,'raw_top1'),raw_top3=rate(eligible,'raw_top3'),coverage=rate(eligible,'emitted'))
    result.update(no_match_false_suggestion=rate(outside,'false_suggestion'),abstention=rate(list(by_id.values()),'abstained'),
        in_scope_abstention=rate(eligible,'abstained'),
        eligible_observations=len(eligible),no_match_observations=len(outside),mrr=sum(x['mrr'] for x in eligible)/len(eligible) if eligible else None,
        ndcg3=sum(x['ndcg3'] for x in eligible)/len(eligible) if eligible else None,
        selective_top1=result['top1'],selective_top3=result['top3'],
        confusion_matrix={
            'in_scope':{
                'emitted_correct':sum(x['top1'] for x in eligible if x['emitted']),
                'emitted_incorrect':sum(1-x['top1'] for x in eligible if x['emitted']),
                'abstained':sum(x['abstained'] for x in eligible),
            },
            'out_of_scope':{
                'false_suggestion':sum(x['false_suggestion'] for x in outside),
                'abstained':sum(x['abstained'] for x in outside),
            },
        },
        slices={
            k:{
                'observations':len(v),
                'coverage':rate([x for x in v if x['eligible']],'emitted'),
                'top1':rate([x for x in v if x['eligible'] and x['emitted']],'top1'),
                'raw_top3':rate([x for x in v if x['eligible']],'raw_top3'),
            }
            for k,v in slices.items()
        },by_observation=by_id)
    if scope_decisions is not None:
        result['scope_gate']={'status_counts':dict(sorted(scope_counts.items())),
                              'blocked_observations':sum(n for status,n in scope_counts.items() if status!='CANDIDATE'),
                              'rule_version':'scope-gate-v1'}
    return result


def paired_difference(trained,baseline,seed=9021,repetitions=5000):
    if set(trained)!=set(baseline):raise ValueError('Paired observation IDs must match')
    ids=sorted(i for i,v in trained.items() if v['eligible'])
    if not ids:return {'observations':0,'estimate':None,'ci95':None}
    values=[trained[i]['top1']-baseline[i]['top1'] for i in ids];rng=random.Random(seed)
    draws=sorted(sum(rng.choice(values) for _ in values)/len(values) for _ in range(repetitions))
    return {'observations':len(values),'estimate':sum(values)/len(values),'ci95':[draws[int(.025*repetitions)],draws[min(repetitions-1,int(.975*repetitions))]],
        'method':'paired observation bootstrap','seed':seed,'replicates':repetitions}


def promotion_metrics(trained,baselines,eligible_evidence=False):
    if not {'lexical','unadapted_encoder'}.issubset(baselines):raise ValueError('Both prescribed baselines are required')
    from ml.selection import compare_selective
    differences={name:compare_selective(trained['by_observation'],b['by_observation']) for name,b in baselines.items()}
    enough=trained['eligible_observations']>0 and trained['no_match_observations']>0
    enough = enough and trained['top1']['estimate'] is not None
    enough = enough and all(b['no_match_false_suggestion']['estimate'] is not None and
        b['no_match_false_suggestion']['estimate'] <= .05 for b in baselines.values())
    passed=bool(enough and trained['raw_top3']['estimate']>=.9 and trained['top1']['estimate']>=.85 and
        trained['coverage']['estimate']>=.70 and trained['no_match_false_suggestion']['estimate']<=.05 and
        all(d['comparable'] and d['estimate'] is not None and d['estimate']>=.05 and d['ci95'][0]>0 for d in differences.values()))
    sample_gate = trained['eligible_observations'] >= 300 and trained['no_match_observations'] >= 200
    return {'metric_thresholds_met':passed,'sample_gate_met':sample_gate,'promotable':passed and sample_gate and eligible_evidence,'paired_improvement':differences,
        'evidence_eligible':eligible_evidence,'acceptance':'UNMET','note':'Scientific/rights/reviewer/latency/deployment evidence is separate; metrics alone never close A1.'}
