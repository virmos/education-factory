"""Observation-balanced ranking objectives with a pointwise anchor for no-match examples.

RankNet: Burges et al. (2005). The BCE auxiliary is our extension, not a
paper-reproduction claim. The listwise objective follows the top-one ListNet
formulation of Cao et al. (2007). Scores remain uncalibrated relevance scores.
"""
import torch
from torch.nn import functional as F


def observation_ranking_loss(logits, labels, anchor_weight=1.0):
    """Average queries equally; never use another relevant concept as a negative."""
    if logits.ndim != 2 or logits.shape != labels.shape or not logits.numel():
        raise ValueError('Expected nonempty observation-by-concept tensors')
    if not torch.isfinite(logits).all() or not ((labels == 0) | (labels == 1)).all():
        raise ValueError('Finite logits and binary labels required')
    if anchor_weight <= 0:
        raise ValueError('Positive anchor weight required for no-match learning')
    losses = []
    for scores, target in zip(logits, labels):
        positive, negative = scores[target == 1], scores[target == 0]
        groups = []
        if positive.numel():
            groups.append(F.softplus(-positive).mean())
        if negative.numel():
            groups.append(F.softplus(negative).mean())
        anchor = torch.stack(groups).mean()
        rank = F.softplus(negative[None, :] - positive[:, None]).mean() if (
            positive.numel() and negative.numel()) else scores.sum() * 0
        losses.append(rank + anchor_weight * anchor)
    return torch.stack(losses).mean()


def observation_listwise_loss(logits, labels, anchor_weight=1.0):
    """Optimize each observation's top-one list while retaining no-match anchors.

    Relevant concepts share the target probability mass, so multi-label rows do
    not force one relevant concept to act as a negative.  No-match rows have no
    listwise target and are trained through the negative anchor.  The batch is
    averaged by observation, matching :func:`observation_ranking_loss`.
    """
    if logits.ndim != 2 or logits.shape != labels.shape or not logits.numel():
        raise ValueError('Expected nonempty observation-by-concept tensors')
    if not torch.isfinite(logits).all() or not ((labels == 0) | (labels == 1)).all():
        raise ValueError('Finite logits and binary labels required')
    if anchor_weight <= 0:
        raise ValueError('Positive anchor weight required for no-match learning')
    losses = []
    for scores, target in zip(logits, labels):
        positive, negative = scores[target == 1], scores[target == 0]
        if positive.numel():
            # Uniform mass over all relevant concepts is the multi-label
            # extension of ListNet's top-one cross-entropy.
            listwise = -F.log_softmax(scores, dim=0)[target == 1].mean()
        else:
            listwise = scores.sum() * 0
        groups = []
        if positive.numel():
            groups.append(F.softplus(-positive).mean())
        if negative.numel():
            groups.append(F.softplus(negative).mean())
        anchor = torch.stack(groups).mean()
        losses.append(listwise + anchor_weight * anchor)
    return torch.stack(losses).mean()


def observation_contrastive_loss(
    similarities,
    labels,
    *,
    temperature=0.05,
    no_match_margin=0.25,
    no_match_weight=1.0,
    hard_negative_margin=0.0,
    hard_negative_weight=0.0,
):
    """Train a query encoder against a complete concept catalog.

    This is the supervised multi-positive softmax objective used for the E5
    adaptation experiment. A positive row maximizes total positive probability
    mass (plus the constant log positive-count); it does NOT impose a uniform
    target over positive concepts. This is an any-positive retrieval objective,
    not an all-positive mastery classifier. A no-match row has no
    positive target and smoothly penalizes its largest cosine with softplus
    centered at ``no_match_margin`` (not a hard ceiling). When enabled, the hinge keeps
    the highest-scoring negative below the highest-scoring positive by
    ``hard_negative_margin``.  Averaging losses by observation keeps no-match
    rows from becoming an accidental majority through pair expansion.
    """
    if similarities.ndim != 2 or similarities.shape != labels.shape or not similarities.numel():
        raise ValueError('Expected nonempty observation-by-concept tensors')
    if not torch.isfinite(similarities).all() or not ((labels == 0) | (labels == 1)).all():
        raise ValueError('Finite similarities and binary labels required')
    if temperature <= 0 or no_match_weight <= 0:
        raise ValueError('Positive temperature and no-match weight required')
    if hard_negative_margin < 0 or hard_negative_weight < 0:
        raise ValueError('Hard-negative margin and weight must be nonnegative')
    scaled = similarities / temperature
    losses = []
    for scores, target in zip(scaled, labels):
        positive = target == 1
        if positive.any():
            denominator = torch.logsumexp(scores, dim=0)
            numerator = torch.logsumexp(scores[positive], dim=0) - positive.sum().log()
            loss = -(numerator - denominator)
            negative = ~positive
            if hard_negative_weight:
                if negative.any():
                    positive_reference = similarities[len(losses)][positive].max()
                    hard_negative = similarities[len(losses)][negative].max()
                    loss = loss + hard_negative_weight * F.relu(
                        hard_negative - positive_reference + hard_negative_margin
                    )
            losses.append(loss)
        else:
            raw_max = similarities[len(losses)].max()
            losses.append(no_match_weight * F.softplus(raw_max - no_match_margin))
    return torch.stack(losses).mean()
