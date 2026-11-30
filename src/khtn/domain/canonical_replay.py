from __future__ import annotations

import hashlib
import json
from decimal import Decimal, ROUND_HALF_UP

REPLAY_VERSION = "canonical-replay-v1"
CONFIRMED_KINDS = {"CONFIRMED", "CORRECTED"}
BLOCKED_MISCONCEPTIONS = {"SUSPICIOUS_CONTENT", "SCORING_FALLBACK_REVIEW"}
MASTERY_SUCCESS_THRESHOLD = Decimal("0.6")
MIN_EVIDENCE_FOR_CORROBORATION = 2
RECENT_WINDOW = 5
DECAY = Decimal("0.8")


def canonical_json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def canonical_sha256(value):
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def committed_order(events):
    return sorted(events, key=lambda event: (int(event["sequence"]), str(event["id"])))


def lineage_heads(events):
    heads = {}
    for event in committed_order(events):
        heads[str(event["evaluation_id"])] = event
    return heads


def _ratio(awarded, maximum):
    return (Decimal(str(awarded)) / Decimal(str(maximum))).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)


def criterion_totals(event):
    awarded, maximum = Decimal("0"), Decimal("0")
    for decision in event.get("criterion_decisions") or []:
        awarded += Decimal(str(decision.get("awarded_points", 0)))
        maximum += Decimal(str(decision.get("max_points", 0)))
    return awarded, maximum


def admissible_head(event):
    if event.get("kind") not in CONFIRMED_KINDS:
        return False
    from .evidence_admission import validity_reason
    if validity_reason(event.get('scoring_source'), event.get('misconceptions'), event.get('human_regraded', False)):
        return False
    _, maximum = criterion_totals(event)
    return maximum.is_finite() and maximum > 0


def validate_comparable_scales(events):
    scales = set()
    for event in events:
        _, maximum = criterion_totals(event)
        if not maximum.is_finite() or maximum <= 0:
            continue
        scales.add((str(event.get("rubric_sha256")), str(maximum)))
    return scales


def surviving_observations(events):
    return [head for head in lineage_heads(events).values() if admissible_head(head)]


def watermark(events):
    return max((int(event["sequence"]) for event in events), default=0)


def replay(events):
    validate_comparable_scales(events)
    observations = surviving_observations(events)
    ordered = sorted(observations,
                     key=lambda event: (event["observed_at"], str(event["evaluation_id"])), reverse=True)
    recent = ordered[:RECENT_WINDOW]
    if not recent:
        summary = {"mastery_score": None, "evidence_band": "UNKNOWN", "observed_attempts": 0,
                   "successful_attempts": 0}
    else:
        weights = [DECAY ** index for index in range(len(recent))]
        weighted = sum((_ratio(*criterion_totals(event)) * weight for event, weight in zip(recent, weights)),
                       Decimal("0"))
        mastery = (weighted / sum(weights)).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
        observed = len(ordered)
        successful = sum(1 for event in ordered if _ratio(*criterion_totals(event)) >= MASTERY_SUCCESS_THRESHOLD)
        if observed < MIN_EVIDENCE_FOR_CORROBORATION:
            band = "PRELIMINARY"
        else:
            overall = Decimal(successful) / Decimal(observed)
            band = "CONFLICTED" if Decimal("0.4") <= overall <= Decimal("0.6") else "CORROBORATED"
        summary = {"mastery_score": str(mastery), "evidence_band": band, "observed_attempts": observed,
                   "successful_attempts": successful}
    payload = {"algorithm_version": REPLAY_VERSION, "evidence_watermark": watermark(events),
               "eligible_event_ids": [str(event["id"]) for event in ordered], **summary}
    payload["projection_sha256"] = canonical_sha256(payload)
    return payload


def naive_counter_decrement(previous, retracted):
    result = dict(previous)
    result["observed_attempts"] = max(0, int(previous.get("observed_attempts", 0)) - 1)
    awarded, maximum = criterion_totals(retracted)
    if maximum > 0 and _ratio(awarded, maximum) >= MASTERY_SUCCESS_THRESHOLD:
        result["successful_attempts"] = max(0, int(previous.get("successful_attempts", 0)) - 1)
    return result
