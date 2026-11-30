import pytest
from ml.metrics import summarize,promotion_metrics,paired_difference


def test_observation_denominators_and_abstention():
    rows=[{'id':'a','text':'Đổi đơn vị','labels':{'volume':1,'ratio':0}}, {'id':'b','text':'Lịch học','labels':{'volume':0,'ratio':0}}]
    report=summarize(rows,{'a':{'volume':.9,'ratio':.1},'b':{'volume':.2,'ratio':.1}},.5)
    assert report['top1']['denominator']==1 and report['top1']['estimate']==1
    assert report['no_match_false_suggestion']['denominator']==1 and report['no_match_false_suggestion']['estimate']==0
    assert report['abstention']['estimate']==.5
    baseline=summarize(rows,{'a':{'volume':.1,'ratio':.8},'b':{'volume':.1,'ratio':.2}},.5)
    result=promotion_metrics(report,{'lexical':baseline,'unadapted_encoder':baseline},False)
    assert result['metric_thresholds_met'] and not result['promotable']
    assert result['paired_improvement']['lexical']['observations']==1


def test_selective_accuracy_has_emitted_denominator_and_coverage():
    rows=[
        {'id':'correct','text':'test','labels':{'x':1,'y':0}},
        {'id':'abstained','text':'test','labels':{'x':1,'y':0}},
        {'id':'outside','text':'test','labels':{'x':0,'y':0}},
    ]
    report=summarize(
        rows,
        {
            'correct':{'x':.9,'y':.1},
            'abstained':{'x':.2,'y':.1},
            'outside':{'x':.2,'y':.1},
        },
        .5,
    )
    assert report['coverage']['denominator']==2
    assert report['coverage']['numerator']==1
    assert report['coverage']['estimate']==.5
    assert report['top1']['denominator']==1
    assert report['top1']['estimate']==1
    assert report['raw_top1']['denominator']==2
    assert report['confusion_matrix']=={
        'in_scope':{'emitted_correct':1,'emitted_incorrect':0,'abstained':1},
        'out_of_scope':{'false_suggestion':0,'abstained':1},
    }


def test_absent_negative_denominator_cannot_promote():
    rows = [{'id': 'a', 'text': 'test', 'labels': {'x': 1}}]
    report = summarize(rows, {'a': {'x': 1}}, .5)
    assert report['no_match_false_suggestion']['estimate'] is None
    assert not promotion_metrics(
        report, {'lexical': report, 'unadapted_encoder': report}, True
    )['promotable']
    with pytest.raises(ValueError):
        summarize(rows, {'wrong': {'x': 1}}, .5)
    with pytest.raises(ValueError):
        summarize(rows, {'a': {'x': float('nan')}}, .5)
    with pytest.raises(ValueError):
        paired_difference({'a': {}}, {'b': {}})


def test_conformal_policy_requires_dev_in_scope_and_oos_calibration():
    from ml.selection import fit_conformal_policy

    rows = [
        {'id': 'a', 'split': 'dev', 'text': 'a', 'labels': {'x': 1, 'y': 0}},
        {'id': 'b', 'split': 'dev', 'text': 'b', 'labels': {'x': 0, 'y': 1}},
        {'id': 'oos', 'split': 'dev', 'text': 'oos', 'labels': {'x': 0, 'y': 0}},
    ]
    predictions = {
        'a': {'x': .90, 'y': .10},
        'b': {'x': .20, 'y': .80},
        'oos': {'x': .30, 'y': .20},
    }
    policy = fit_conformal_policy(rows, predictions, target_coverage=.5, max_oos=.5)
    assert policy['policy_type'] == 'split_conformal_prediction_set'
    assert policy['effective_threshold'] >= policy['conformal_threshold']
    with pytest.raises(ValueError):
        fit_conformal_policy([dict(rows[0])], {'a': predictions['a']})
    with pytest.raises(ValueError):
        fit_conformal_policy([dict(rows[0], split='train'), rows[1], rows[2]], predictions)


def test_conformal_policy_reports_large_sets_as_abstention():
    from ml.selection import apply_conformal_policy

    policy = {'effective_threshold': .2, 'max_set_size': 2}
    result = apply_conformal_policy({'a': .9, 'b': .8, 'c': .7}, policy)
    assert result == {
        'status': 'ABSTAIN_SET_TOO_LARGE',
        'accepted': False,
        'prediction_set': ['a', 'b', 'c'],
        'set_size': 3,
    }
    assert apply_conformal_policy({'a': .3, 'b': .1}, policy)['status'] == 'SET'
    assert apply_conformal_policy({'a': .1, 'b': .1}, policy)['status'] == 'ABSTAIN_EMPTY'
    with pytest.raises(ValueError):
        apply_conformal_policy({'a': 'not-a-score'}, policy)


def test_conformal_policy_rejects_incompatible_oos_and_coverage_constraints():
    from ml.selection import fit_conformal_policy

    rows = [
        {'id': 'a', 'split': 'dev', 'text': 'a', 'labels': {'x': 1, 'y': 0}},
        {'id': 'b', 'split': 'dev', 'text': 'b', 'labels': {'x': 0, 'y': 1}},
        {'id': 'oos', 'split': 'dev', 'text': 'oos', 'labels': {'x': 0, 'y': 0}},
    ]
    policy = fit_conformal_policy(
        rows,
        {'a': {'x': .90, 'y': .10}, 'b': {'x': .20, 'y': .80}, 'oos': {'x': .85, 'y': .20}},
        target_coverage=.90,
        max_oos=0,
    )
    assert policy['status'] == 'NO_FEASIBLE_POLICY'
    assert policy['calibration_set_coverage'] < .90 or policy['calibration_oos_false_suggestion'] > 0


def test_conformal_small_sample_does_not_clamp_unattainable_rank():
    import math
    from ml.selection import _finite_sample_quantile, fit_conformal_policy, apply_conformal_policy

    assert math.isinf(_finite_sample_quantile([.1, .2], .9))
    assert _finite_sample_quantile([.1, .2], .5) == .2
    rows = [{'id': 'in', 'split': 'dev', 'text': 'x', 'labels': {'x': 1}},
            {'id': 'out', 'split': 'dev', 'text': 'y', 'labels': {'x': 0}}]
    policy = fit_conformal_policy(rows, {'in': {'x': .9}, 'out': {'x': .1}})
    assert policy['status'] == 'NO_FEASIBLE_POLICY'
    assert policy['finite_sample_supported'] is False
    assert apply_conformal_policy({'x': 1.0}, policy)['accepted'] is False
    import json
    json.dumps(policy, allow_nan=False)


def test_oos_filter_does_not_inherit_unfiltered_conformal_guarantee():
    from ml.selection import fit_conformal_policy

    rows = [{'id': str(i), 'split': 'dev', 'text': 'x', 'labels': {'x': 1}} for i in range(20)]
    rows += [{'id': 'o' + str(i), 'split': 'dev', 'text': 'y', 'labels': {'x': 0}} for i in range(20)]
    predictions = {r['id']: {'x': .9 if r['labels']['x'] else .8} for r in rows}
    predictions['0']['x'] = .1
    predictions['1']['x'] = .7
    policy = fit_conformal_policy(rows, predictions)
    assert policy['effective_threshold'] > policy['conformal_threshold']
    assert policy['filtered_coverage_guaranteed'] is False
    assert 'unfiltered' in policy['guarantee_scope']
