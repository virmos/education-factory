"""Training-only sanity diagnostics; never generalization or promotion evidence."""
import math
from collections import Counter


def training_fit(rows, predictions):
    if not rows or len({r['id'] for r in rows}) != len(rows) or set(predictions) != {r['id'] for r in rows}:
        raise ValueError('Distinct training rows and exact prediction IDs required')
    concepts = sorted(rows[0]['labels'])
    if not concepts or any(r.get('split') != 'train' or set(r['labels']) != set(concepts) for r in rows):
        raise ValueError('Training split and identical concept labels required')
    for row in rows:
        if set(predictions[row['id']]) != set(concepts) or any(value not in (0, 1) for value in row['labels'].values()):
            raise ValueError('Exact score vocabulary and binary labels required')
        if any(type(v) not in (int, float) or not math.isfinite(v) or not 0 <= v <= 1 for v in predictions[row['id']].values()):
            raise ValueError('Finite probabilities required for BCE comparison')
    priors = {c: sum(r['labels'][c] for r in rows) / len(rows) for c in concepts}
    def loss(scores):
        terms=[]
        for row in rows:
            for c in concepts:
                p=max(1e-12,min(1-1e-12,scores[row['id']][c]))
                terms.append(-math.log(p if row['labels'][c] else 1-p))
        return sum(terms)/len(terms)
    def ranking_metrics(scores):
        top1=top3=eligible=0
        winners=Counter()
        for row in rows:
            ranking=sorted(concepts,key=lambda c:(-scores[row['id']][c],c))
            winners[ranking[0]]+=1
            if any(row['labels'].values()):
                eligible+=1
                top1+=row['labels'][ranking[0]]
                top3+=any(row['labels'][c] for c in ranking[:3])
        return {'eligible':eligible,'top1_hits':top1,'top3_hits':top3,'winner_counts_all_rows':dict(winners)}
    constant={r['id']:priors for r in rows}
    model_loss,constant_loss=loss(predictions),loss(constant)
    return {
        'training_rows':len(rows),'pairs':len(rows)*len(concepts),
        'model_bce':model_loss,'constant_per_concept_bce':constant_loss,
        'bce_improvement':constant_loss-model_loss,
        'beats_constant_bce':model_loss<constant_loss-1e-8,
        'model_ranking':ranking_metrics(predictions),'constant_ranking':ranking_metrics(constant),
        'constant_scores':priors,
        'score_range_by_concept':{c:max(p[c] for p in predictions.values())-min(p[c] for p in predictions.values()) for c in concepts},
        'promotion_allowed':False,
    }
