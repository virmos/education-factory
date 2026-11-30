"""Transparent BM25 and reciprocal-rank fusion development controls.

Corpus statistics use concept descriptions only, never held-out observations.
RRF combines rankings, not incomparable cosine and BM25 score magnitudes.
"""
import math
from collections import Counter
from ml.data_contract import normalized


class BM25:
    def __init__(self, concepts, k1=1.2, b=.75):
        if not concepts or k1 <= 0 or not 0 <= b <= 1:
            raise ValueError('Nonempty corpus and valid BM25 parameters required')
        self.documents = {cid: Counter(normalized(text).split()) for cid, text in concepts.items()}
        self.lengths = {cid: sum(terms.values()) for cid, terms in self.documents.items()}
        self.average = sum(self.lengths.values()) / len(concepts) or 1
        df = Counter(term for terms in self.documents.values() for term in terms)
        self.idf = {term: math.log1p((len(concepts)-count+.5)/(count+.5)) for term, count in df.items()}
        self.k1, self.b = k1, b
        self.postings = {}
        for cid, document in self.documents.items():
            norm = k1 * (1-b+b*self.lengths[cid]/self.average)
            for term, frequency in document.items():
                contribution = self.idf[term] * frequency * (k1+1) / (frequency+norm)
                self.postings.setdefault(term, []).append((cid, contribution))

    def score(self, text):
        # Preserve the full vocabulary (including zero-score controls) for RRF.
        # Sorted terms make accumulation reproducible across hash seeds.
        scores = dict.fromkeys(self.documents, 0.)
        for term in sorted(set(normalized(text).split())):
            for cid, contribution in self.postings.get(term, ()):
                scores[cid] += contribution
        return scores


def reciprocal_rank_fusion(*scores, k=60):
    return weighted_reciprocal_rank_fusion(*scores, k=k)


def weighted_reciprocal_rank_fusion(*scores, weights=None, k=60):
    """Fuse ranked concept scores with deterministic source weights.

    Scores are converted to within-source ranks before fusion, so BM25 and
    cosine scales are never mixed.  ``weights`` are positive finite source
    reliabilities; omitting them preserves ordinary equal-weight RRF.
    Tied source scores receive the same rank and therefore do not gain an
    arbitrary concept-id ordering advantage.
    """
    if not scores or not math.isfinite(k) or k <= 0 or any(set(s) != set(scores[0]) for s in scores):
        raise ValueError('Identical concept vocabulary and positive rank constant required')
    if any(not math.isfinite(v) for s in scores for v in s.values()):
        raise ValueError('Finite scores required')
    if weights is None:
        weights = [1.] * len(scores)
    if len(weights) != len(scores) or any(not math.isfinite(weight) or weight <= 0 for weight in weights):
        raise ValueError('One positive finite weight is required per score source')
    fused = {cid: 0. for cid in scores[0]}
    for source, weight in zip(scores, weights):
        # Equal scores carry equal rank; arbitrary ID order must not add evidence.
        values = sorted(source.values(), reverse=True)
        ranks = {}
        for position, value in enumerate(values, 1):
            ranks.setdefault(value, position)
        for cid, value in source.items():
            fused[cid] += weight/(k+ranks[value])
    return fused
