"""Conservative engineering evidence window; not a psychometric diagnosis."""
from decimal import Decimal

POLICY_VERSION = 'recent-comparable-v1'


def summarize(observations):
    active = [o for o in observations if o.get('active', True) and o.get('reviewed', False)]
    # Deduplication is source identity, never criterion count.
    sources = {}
    for row in sorted(active, key=lambda o: (o['observed_at'], str(o['event_id']))):
        sources[str(row['source_id'])] = row
    ordered = sorted(sources.values(), key=lambda o: (o['observed_at'], str(o['event_id'])), reverse=True)
    base = {'policy_version': POLICY_VERSION, 'confirmed_gap': False, 'next_action': 'DIAGNOSTIC_CHECK',
            'independent_observations': 0, 'source_revisions': [], 'incomparable_sources': [],
            'normalized_criterion_score': None}
    if not ordered:
        return {**base, 'state': 'UNKNOWN'}
    comparison = ordered[0].get('comparison_key')
    comparable = [o for o in ordered if comparison is not None and o.get('comparison_key') == comparison]
    window = comparable[:5]
    base['incomparable_sources'] = [str(o['source_id']) for o in ordered if o not in comparable]
    if not window:
        return {**base, 'state': 'REVIEW_NEEDED'}
    full = [Decimal(str(o['earned'])) == Decimal(str(o['maximum'])) and Decimal(str(o['maximum'])) > 0 for o in window]
    if any(not success and not o.get('grounded', False) for o, success in zip(window, full)):
        state = 'REVIEW_NEEDED'
    elif len(window) == 5 and all(full):
        state = 'RECOVERED'
    elif len(window) >= 3 and full.count(False) >= 2:
        state = 'CORROBORATED_CANDIDATE'
    elif any(full) and not all(full):
        state = 'CONFLICTED'
    else:
        state = 'OBSERVED_SUCCESS' if all(full) else 'OBSERVED_DIFFICULTY'
    return {**base, 'state': state, 'independent_observations': len(window),
            'normalized_criterion_score': float(sum(Decimal(str(o['earned'])) / Decimal(str(o['maximum']))
                                                  for o in window) / len(window)),
            'source_revisions': [o['revision'] for o in window],
            'source_ids': [str(o['source_id']) for o in window],
            'next_action': 'TEACHER_REVIEW' if state == 'CORROBORATED_CANDIDATE' else
                           'CONTINUE_LEARNING' if state in {'RECOVERED', 'OBSERVED_SUCCESS'} else 'DIAGNOSTIC_CHECK'}
