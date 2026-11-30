"""Shared effective validity; immutable inference provenance is never rewritten."""
from decimal import Decimal, InvalidOperation


def validity_reason(source, misconceptions, human_regraded=False):
    if 'SUSPICIOUS_CONTENT' in (misconceptions or []):
        return 'SUSPICIOUS_CONTENT'
    if not human_regraded and (source == 'FALLBACK' or 'SCORING_FALLBACK_REVIEW' in (misconceptions or [])):
        return 'SCORING_FALLBACK_REVIEW'
    return None


def admission(row):
    reasons = []
    if row.get('state') != 'TEACHER_APPROVED':
        reasons.append('NOT_TEACHER_REVIEWED')
    reason = validity_reason(row.get('scoring_source'), row.get('detected_misconceptions'), row.get('human_regraded', False))
    if reason:
        reasons.append(reason)
    try:
        maximum, total = Decimal(str(row['max_score'])), Decimal(str(row['total_score']))
        valid = maximum.is_finite() and total.is_finite() and maximum > 0 and 0 <= total <= maximum
    except (KeyError, InvalidOperation, TypeError):
        valid = False
    if not valid:
        reasons.append('INVALID_SCORE')
    return {'eligible': not reasons, 'reasons': reasons}


def admission_sql(alias='e'):
    if alias != 'e':
        raise ValueError('Only the fixed evaluation alias is supported')
    return """e.state='TEACHER_APPROVED' AND e.max_score>0 AND e.total_score BETWEEN 0 AND e.max_score
      AND NOT (e.detected_misconceptions @> '["SUSPICIOUS_CONTENT"]'::jsonb)
      AND (e.human_regraded OR (e.scoring_source<>'FALLBACK'
      AND NOT (e.detected_misconceptions @> '["SCORING_FALLBACK_REVIEW"]'::jsonb)))"""
