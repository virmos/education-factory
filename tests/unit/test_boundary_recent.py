from khtn.domain.recent_evidence import summarize


def observation(i, success, comparison='arithmetic:1:skill:100:standard'):
    return {'observed_at': i, 'event_id': str(i), 'source_id': str(i), 'revision': 1,
            'reviewed': True, 'earned': 1 if success else 0, 'maximum': 1, 'grounded': True,
            'comparison_key': comparison}


def test_recovery_preserves_history_without_permanent_deficiency():
    history = [observation(i, i >= 5) for i in range(10)]
    assert summarize(history)['state'] == 'RECOVERED'
    assert summarize(history)['independent_observations'] == 5
    assert len(history) == 10
    assert summarize(history[:5])['state'] == 'CORROBORATED_CANDIDATE'
    assert summarize(history[:1])['state'] == 'OBSERVED_DIFFICULTY'
    assert summarize([])['state'] == 'UNKNOWN'


def test_duplicates_incomparability_and_revocation():
    source = observation(0, False)
    assert summarize([source]*5)['independent_observations'] == 1
    assert summarize([dict(source, active=False)])['state'] == 'UNKNOWN'
    history = [observation(i, True, str(i)) for i in range(5)]
    assert summarize(history)['state'] == 'OBSERVED_SUCCESS'
    assert len(summarize(history)['incomparable_sources']) == 4
