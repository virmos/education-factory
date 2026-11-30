from datetime import datetime, timezone
from khtn.domain.curriculum import _candidate_stats, _paths


def event(source, when, concept='x', direction='DIFFICULTY', family='family', conditions='no-aid'):
    return {'id': source, 'source_event_id': source, 'revision_id': source+'-r',
            'observed_at': datetime.fromisoformat(when).replace(tzinfo=timezone.utc),
            'assertions': [{'concept_id': concept, 'direction': direction,
                            'task_family': family, 'rubric_version': 'v1', 'conditions': conditions}]}


def test_positive_only_is_insufficient_and_duplicate_event_is_not_corroboration():
    rows = [event('same', '2026-09-01T00:00:00', direction='UNDERSTANDS'),
            event('same', '2026-09-01T00:01:00', direction='DIFFICULTY')]
    stats = _candidate_stats(rows, 'x')
    assert stats['band'] == 'PRELIMINARY' and len(stats['negatives']) == 1
    positive = _candidate_stats([event('positive', '2026-09-01T00:00:00', direction='UNDERSTANDS')], 'x')
    assert positive['band'] == 'INSUFFICIENT' and not positive['negatives']


def test_incomparable_success_does_not_corroborate_and_one_success_does_not_erase_difficulty():
    conflicted = _candidate_stats([event('negative', '2026-09-01T00:00:00'), event('positive', '2026-09-02T00:00:00', direction='UNDERSTANDS', conditions='with-aid')], 'x')
    assert conflicted['band'] == 'INSUFFICIENT'
    assert conflicted['recent_negatives'] == []
    assert len(conflicted['negatives']) == 1
    reconciled = _candidate_stats([event('negative', '2026-09-01T00:00:00'), event('positive', '2026-09-02T00:00:00', direction='UNDERSTANDS')], 'x')
    assert reconciled['band'] == 'CONFLICTED'
    assert reconciled['policy_state'] != 'RECOVERED'


def test_paths_stop_at_three_edges_and_cycles():
    content = {'edges': [
        {'id': 'e1', 'prerequisite': 'a', 'dependent': 'target', 'rationale': 'r'},
        {'id': 'e2', 'prerequisite': 'b', 'dependent': 'a', 'rationale': 'r'},
        {'id': 'e3', 'prerequisite': 'c', 'dependent': 'b', 'rationale': 'r'},
        {'id': 'e4', 'prerequisite': 'd', 'dependent': 'c', 'rationale': 'r'},
        {'id': 'e5', 'prerequisite': 'target', 'dependent': 'd', 'rationale': 'cycle'},
    ]}
    paths = _paths(content, 'target')
    assert set(paths) == {'a','b','c'} and len(paths['c']) == 3 and 'd' not in paths


def test_paths_choose_shortest_route_and_never_return_target_in_cycle():
    edges = [
        {'id': '1', 'prerequisite': 'a', 'dependent': 'target'},
        {'id': '2', 'prerequisite': 'b', 'dependent': 'a'},
        {'id': '3', 'prerequisite': 'x', 'dependent': 'b'},
        {'id': '4', 'prerequisite': 'x', 'dependent': 'target'},
        {'id': '5', 'prerequisite': 'target', 'dependent': 'a'},
    ]
    paths = _paths({'edges': edges}, 'target')
    assert 'target' not in paths
    assert [edge['id'] for edge in paths['x']] == ['4']
    assert _paths({'edges': list(reversed(edges))}, 'target') == paths
