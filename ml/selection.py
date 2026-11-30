"""Development-only score policies and paired selective-accuracy inference."""
import math
import random
from ml.metrics import summarize


def fit_policy(rows, predictions, min_coverage=.70, min_accuracy=.85, max_oos=.05):
    if not rows or any(r.get('split') != 'dev' for r in rows):
        raise ValueError('Policy selection may read development observations only')
    # Validate full ID/vocabulary/finite-score contract before threshold search.
    summarize(rows, predictions, 0.0)
    if not any(any(r['labels'].values()) for r in rows) or not any(
            not any(r['labels'].values()) for r in rows):
        raise ValueError('Development requires both in-scope and out-of-scope observations')
    maxima = [max(s.values()) for s in predictions.values()]
    candidates = sorted(set([0.0] + maxima + [math.nextafter(max(maxima), math.inf)]))
    feasible = []
    curve = []
    for threshold in candidates:
        report = summarize(rows, predictions, threshold)
        accuracy = report['top1']['estimate']
        coverage = report['coverage']['estimate']
        oos = report['no_match_false_suggestion']['estimate']
        point = dict(threshold=threshold, accuracy=accuracy, coverage=coverage, oos=oos)
        curve.append(point)
        if coverage >= min_coverage and accuracy is not None and accuracy >= min_accuracy and oos <= max_oos:
            feasible.append(point)
    # Predeclared objective: highest coverage, then accuracy, then stricter threshold.
    best = max(feasible, key=lambda p: (p['coverage'], p['accuracy'], p['threshold'])) if feasible else None
    return dict(status='SELECTED' if best else 'NO_FEASIBLE_POLICY', policy=best, curve=curve,
                selection_split='dev', probability_calibrated=False,
                constraints=dict(min_coverage=min_coverage, min_accuracy=min_accuracy, max_oos=max_oos))


def _validate_temperature_inputs(rows, predictions):
    if not rows or any(row.get('split') != 'dev' for row in rows):
        raise ValueError('Temperature calibration may read development observations only')
    ids = [row.get('id') for row in rows]
    if any(not isinstance(row_id, str) for row_id in ids) or len(ids) != len(set(ids)):
        raise ValueError('Temperature calibration requires distinct observation IDs')
    if set(ids) != set(predictions):
        raise ValueError('Prediction IDs must match calibration observations exactly')
    positive_rows = 0
    for row in rows:
        labels = row.get('labels')
        scores = predictions[row['id']]
        if not isinstance(labels, dict) or not isinstance(scores, dict) or set(labels) != set(scores):
            raise ValueError('Temperature calibration requires matching label and score vocabularies')
        if any(value not in {0, 1} for value in labels.values()):
            raise ValueError('Temperature calibration requires binary labels')
        if any(not isinstance(value, (int, float)) or not math.isfinite(value) for value in scores.values()):
            raise ValueError('Temperature calibration requires finite scores')
        positive_rows += bool(any(labels.values()))
    if not positive_rows:
        raise ValueError('Temperature calibration requires at least one in-scope observation')


def temperature_nll(rows, predictions, temperature):
    """Return multi-positive NLL after deterministic scalar temperature scaling.

    This is a conditional in-scope calibration objective.  Rows with no
    relevant concept are deliberately excluded because the catalog has no
    learned OOS class; OOS safety remains the scope/conformal boundary.
    """
    _validate_temperature_inputs(rows, predictions)
    if not isinstance(temperature, (int, float)) or not math.isfinite(temperature) or temperature <= 0:
        raise ValueError('Temperature must be a finite positive number')
    losses = []
    for row in rows:
        positive = [concept for concept, value in row['labels'].items() if value]
        if not positive:
            continue
        logits = {concept: predictions[row['id']][concept] / temperature for concept in predictions[row['id']]}
        maximum = max(logits.values())
        log_denominator = maximum + math.log(sum(math.exp(value - maximum) for value in logits.values()))
        losses.append(-sum(logits[concept] - log_denominator for concept in positive) / len(positive))
    if not losses:
        raise ValueError('Temperature calibration requires at least one in-scope observation')
    return sum(losses) / len(losses)


def apply_temperature_scaling(scores, temperature):
    """Convert catalog scores to a stable conditional softmax distribution."""
    if not isinstance(scores, dict) or not scores:
        raise ValueError('Temperature scaling requires a nonempty score mapping')
    if not isinstance(temperature, (int, float)) or not math.isfinite(temperature) or temperature <= 0:
        raise ValueError('Temperature must be a finite positive number')
    if any(not isinstance(value, (int, float)) or not math.isfinite(value) for value in scores.values()):
        raise ValueError('Temperature scaling requires finite scores')
    logits = {concept: value / temperature for concept, value in scores.items()}
    maximum = max(logits.values())
    exponentials = {concept: math.exp(value - maximum) for concept, value in logits.items()}
    denominator = sum(exponentials.values())
    return {concept: value / denominator for concept, value in exponentials.items()}


def fit_temperature_scaler(rows, predictions, *, min_temperature=.02, max_temperature=10.0, grid_size=257):
    """Fit a deterministic development-only scalar temperature.

    A log-spaced grid with local refinement avoids an optimizer dependency and
    makes the calibration artifact reproducible.  The fitted value calibrates
    conditional catalog probabilities only; it is never an OOS rejection rule.
    """
    _validate_temperature_inputs(rows, predictions)
    if (not isinstance(min_temperature, (int, float)) or not isinstance(max_temperature, (int, float))
            or not math.isfinite(min_temperature) or not math.isfinite(max_temperature)
            or min_temperature <= 0 or max_temperature < min_temperature):
        raise ValueError('Temperature search bounds must be finite and positive')
    if not isinstance(grid_size, int) or grid_size < 3:
        raise ValueError('Temperature search grid must contain at least three points')
    log_min, log_max = math.log(min_temperature), math.log(max_temperature)
    step = (log_max - log_min) / (grid_size - 1)
    candidates = [math.exp(log_min + index * step) for index in range(grid_size)]
    baseline = temperature_nll(rows, predictions, 1.0)

    def choose(values):
        scored = [(temperature_nll(rows, predictions, value), value) for value in values]
        return min(scored, key=lambda item: (item[0], abs(math.log(item[1]))))

    best_loss, best_temperature = choose(candidates)
    for _ in range(4):
        span = step
        local_min = max(log_min, math.log(best_temperature) - span)
        local_max = min(log_max, math.log(best_temperature) + span)
        local_step = (local_max - local_min) / 32 if local_max > local_min else 0
        local_candidates = [math.exp(local_min + index * local_step) for index in range(33)]
        best_loss, best_temperature = choose(local_candidates)
        step = local_step
    return {
        'status': 'SELECTED',
        'temperature': float(best_temperature),
        'baseline_temperature': 1.0,
        'baseline_nll': float(baseline),
        'calibrated_nll': float(best_loss),
        'nll_improvement': float(baseline - best_loss),
        'calibration_observations': sum(bool(any(row['labels'].values())) for row in rows),
        'calibration_oos_observations': sum(not any(row['labels'].values()) for row in rows),
        'selection_split': 'dev/calibration',
        'method': 'deterministic log-spaced temperature grid with four rounds of local refinement; multi-positive NLL',
        'conditional_scope': 'in-scope catalog concepts only; OOS rows are excluded from NLL',
        'conditional_probability_calibrated': True,
        'probability_calibrated': False,
        'boundary_hit': bool(best_temperature <= min_temperature * (1 + 1e-9)
                             or best_temperature >= max_temperature * (1 - 1e-9)),
        'constraints': {
            'min_temperature': float(min_temperature),
            'max_temperature': float(max_temperature),
            'grid_size': grid_size,
        },
    }


def fit_margin_policy(rows, predictions, min_coverage=.70, min_accuracy=.85, max_oos=.05):
    """Fit a development-only score-plus-margin abstention policy.

    The score threshold limits absolute relevance; the margin threshold limits
    ambiguity between the top two catalog concepts.  Both values are selected
    from the same development observations and are never treated as calibrated
    probabilities.
    """
    if not rows or any(row.get('split') != 'dev' for row in rows):
        raise ValueError('Policy selection may read development observations only')
    summarize(rows, predictions, 0.0)
    if not any(any(row['labels'].values()) for row in rows) or not any(
            not any(row['labels'].values()) for row in rows):
        raise ValueError('Development requires both in-scope and out-of-scope observations')
    maxima = []
    margins = []
    for row in rows:
        scores = predictions[row['id']]
        ranking = sorted(scores, key=lambda concept: (-scores[concept], concept))
        maxima.append(scores[ranking[0]])
        margins.append(
            scores[ranking[0]] - scores[ranking[1]] if len(ranking) > 1 else math.inf
        )
    threshold_candidates = sorted(set([0.0] + maxima + [math.nextafter(max(maxima), math.inf)]))
    finite_margins = [margin for margin in margins if math.isfinite(margin)]
    margin_candidates = sorted(
        set([0.0] + finite_margins + [math.nextafter(max(finite_margins), math.inf)])
    )
    feasible = []
    curve = []
    for threshold in threshold_candidates:
        for margin in margin_candidates:
            report = summarize(rows, predictions, threshold, margin_threshold=margin)
            point = dict(
                threshold=threshold,
                margin=margin,
                accuracy=report['top1']['estimate'],
                coverage=report['coverage']['estimate'],
                oos=report['no_match_false_suggestion']['estimate'],
            )
            curve.append(point)
            if (
                point['coverage'] >= min_coverage
                and point['accuracy'] is not None
                and point['accuracy'] >= min_accuracy
                and point['oos'] <= max_oos
            ):
                feasible.append(point)
    best = (
        max(
            feasible,
            key=lambda point: (
                point['coverage'], point['accuracy'], point['threshold'], point['margin']
            ),
        )
        if feasible
        else None
    )
    return dict(
        status='SELECTED' if best else 'NO_FEASIBLE_POLICY',
        policy=best,
        curve=curve,
        selection_split='dev',
        probability_calibrated=False,
        constraints=dict(min_coverage=min_coverage, min_accuracy=min_accuracy, max_oos=max_oos),
        policy_type='score_and_top1_top2_margin',
    )


def compare_selective(trained, baseline, seed=9021, repetitions=5000, coverage_tolerance=0.0):
    if set(trained) != set(baseline) or any(
            trained[i]['eligible'] != baseline[i]['eligible'] for i in trained):
        raise ValueError('Paired observation IDs and eligibility must match')
    ids = sorted(i for i in trained if trained[i]['eligible'])
    if not ids or repetitions < 100:
        return dict(comparable=False, estimate=None, ci95=None, reason='Insufficient samples or replicates')
    def accuracy(report, sample):
        emitted = sum(report[i]['emitted'] for i in sample)
        return sum(report[i]['top1'] for i in sample) / emitted if emitted else None
    ca = sum(trained[i]['emitted'] for i in ids) / len(ids)
    cb = sum(baseline[i]['emitted'] for i in ids) / len(ids)
    if abs(ca - cb) > coverage_tolerance or not ca or not cb:
        return dict(comparable=False, estimate=None, ci95=None, reason='Coverage mismatch or zero emissions',
                    coverage=[ca, cb])
    rng = random.Random(seed)
    draws = []
    for _ in range(repetitions):
        sample = rng.choices(ids, k=len(ids))
        a, b = accuracy(trained, sample), accuracy(baseline, sample)
        if a is not None and b is not None:
            draws.append(a - b)
    if len(draws) < .95 * repetitions:
        return dict(comparable=False, estimate=None, ci95=None, reason='Unstable emitted denominator')
    draws.sort()
    return dict(comparable=True, estimate=accuracy(trained, ids)-accuracy(baseline, ids),
                ci95=[draws[int(.025*len(draws))], draws[min(len(draws)-1, int(.975*len(draws)))]],
                observations=len(ids), coverage=[ca, cb], seed=seed, replicates=repetitions,
                method='paired observation bootstrap of separate emitted-accuracy ratios')


def _finite_sample_quantile(values, probability):
    """Return a deterministic split-conformal order statistic.

    The ``n + 1`` correction is deliberate: using an interpolated percentile
    would make the finite-sample coverage claim depend on a library's
    percentile convention. An unattainable rank requires the augmented
    positive-infinity statistic, not the largest observed score. Ties are
    conservative for in-scope inclusion, not for OOS rejection with ``>=``.
    """
    if not values or not 0 < probability <= 1:
        raise ValueError('A nonempty calibration vector and probability in (0, 1] are required')
    ordered = sorted(float(value) for value in values)
    if any(not math.isfinite(value) for value in ordered):
        raise ValueError('Conformal calibration scores must be finite')
    rank = math.ceil((len(ordered) + 1) * probability)
    return ordered[rank - 1] if rank <= len(ordered) else math.inf


def fit_conformal_policy(rows, predictions, target_coverage=.90, max_set_size=3, max_oos=.05):
    """Fit a development-only split-conformal prediction-set policy.

    Positive calibration uses ``-max_positive_score`` as the nonconformity
    score, so the resulting score threshold controls marginal coverage of at
    least one correct concept.  An independent out-of-scope quantile is kept
    separate: it limits accidental suggestions on negative calibration rows
    without pretending that the dense score is a probability.  The policy is
    development-only and must be transferred unchanged to sealed data.
    """
    if not rows or any(row.get('split') != 'dev' for row in rows):
        raise ValueError('Conformal policy selection may read development observations only')
    if not 0 < target_coverage <= 1 or max_set_size < 1 or not 0 <= max_oos < 1:
        raise ValueError('Invalid conformal coverage, set size or OOS rate')
    summarize(rows, predictions, 0.0)
    in_scope = [row for row in rows if any(row['labels'].values())]
    out_of_scope = [row for row in rows if not any(row['labels'].values())]
    if not in_scope or not out_of_scope:
        raise ValueError('Conformal calibration requires both in-scope and OOS observations')
    positive_nonconformity = []
    positive_maxima = []
    for row in in_scope:
        maximum = max(predictions[row['id']][concept]
                      for concept, relevant in row['labels'].items() if relevant)
        positive_maxima.append(float(maximum))
        positive_nonconformity.append(-float(maximum))
    conformal_nonconformity = _finite_sample_quantile(positive_nonconformity, target_coverage)
    conformal_threshold = -conformal_nonconformity
    oos_maxima = [max(predictions[row['id']].values()) for row in out_of_scope]
    oos_threshold = _finite_sample_quantile(oos_maxima, 1 - max_oos)
    finite_sample_supported = math.isfinite(conformal_threshold) and math.isfinite(oos_threshold)
    if not finite_sample_supported:
        # The finite-score serving contract cannot encode infinite thresholds.
        # Preserve the mathematical result as null and reject the policy,
        # including future scores larger than any calibration observation.
        return {
            'status': 'NO_FEASIBLE_POLICY',
            'policy_type': 'split_conformal_prediction_set',
            'target_coverage': float(target_coverage),
            'max_set_size': int(max_set_size),
            'max_oos_false_suggestion_rate': float(max_oos),
            'conformal_threshold': conformal_threshold if math.isfinite(conformal_threshold) else None,
            'oos_threshold': oos_threshold if math.isfinite(oos_threshold) else None,
            'effective_threshold': None,
            'finite_sample_supported': False,
            'filtered_coverage_guaranteed': False,
            'calibration_observations': {'in_scope': len(in_scope), 'out_of_scope': len(out_of_scope)},
            'calibration_set_coverage': 0.0,
            'calibration_oos_false_suggestion': 0.0,
            'selection_reason': 'Insufficient calibration samples for a finite n-plus-one quantile',
            'probability_calibrated': False,
            'guarantee_scope': 'No finite policy supported; fail closed. Null quantiles denote infinite bounds.',
        }
    effective_threshold = max(conformal_threshold, oos_threshold)
    calibration_set_coverage = sum(
        max(predictions[row['id']][concept] for concept, relevant in row['labels'].items() if relevant)
        >= effective_threshold
        for row in in_scope
    ) / len(in_scope)
    calibration_oos_false_suggestion = sum(
        max(predictions[row['id']].values()) >= effective_threshold for row in out_of_scope
    ) / len(out_of_scope)
    feasible = calibration_set_coverage >= target_coverage and calibration_oos_false_suggestion <= max_oos
    return {
        'status': 'SELECTED' if feasible else 'NO_FEASIBLE_POLICY',
        'policy_type': 'split_conformal_prediction_set',
        'target_coverage': float(target_coverage),
        'max_set_size': int(max_set_size),
        'max_oos_false_suggestion_rate': float(max_oos),
        'conformal_threshold': float(conformal_threshold),
        'oos_threshold': float(oos_threshold),
        'effective_threshold': float(effective_threshold),
        'finite_sample_supported': True,
        'filtered_coverage_guaranteed': False,
        'calibration_observations': {
            'in_scope': len(in_scope),
            'out_of_scope': len(out_of_scope),
        },
        'calibration_positive_score_range': [min(positive_maxima), max(positive_maxima)],
        'calibration_set_coverage': float(calibration_set_coverage),
        'calibration_oos_false_suggestion': float(calibration_oos_false_suggestion),
        'selection_reason': 'calibration constraints met' if feasible else 'effective threshold cannot meet both calibration coverage and OOS constraints',
        'method': 'n-plus-one order statistic on negative max-positive score; independent OOS upper quantile',
        'probability_calibrated': False,
        'guarantee_scope': ('Only the unfiltered conformal threshold has marginal any-positive coverage '
                            'under exchangeability and calibration independent of model selection. '
                            'Raising it for OOS rejection, scope filtering or suppressing oversized sets '
                            'does not preserve that guarantee. Filtered coverage and OOS control require '
                            'independent evaluation; neither is a per-school or per-concept guarantee.'),
    }


def apply_conformal_policy(scores, policy):
    """Apply a conformal set policy without silently truncating its set."""
    if not isinstance(scores, dict) or not isinstance(policy, dict):
        raise ValueError('Scores and conformal policy must be mappings')
    if policy.get('status') == 'NO_FEASIBLE_POLICY':
        return {'status': 'ABSTAIN_POLICY_REJECTED', 'accepted': False, 'prediction_set': [], 'set_size': 0}
    threshold = policy.get('effective_threshold')
    max_set_size = policy.get('max_set_size')
    if (type(threshold) not in {int, float} or not math.isfinite(threshold)
            or type(max_set_size) is not int or max_set_size < 1):
        raise ValueError('Invalid conformal policy')
    if any(type(value) not in {int, float} or not math.isfinite(value)
           for value in scores.values()):
        raise ValueError('Conformal scores must be finite')
    ranked = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
    prediction_set = [concept for concept, score in ranked if score >= threshold]
    if not prediction_set:
        status = 'ABSTAIN_EMPTY'
        accepted = False
    elif len(prediction_set) > max_set_size:
        status = 'ABSTAIN_SET_TOO_LARGE'
        accepted = False
    else:
        status = 'SET'
        accepted = True
    return {
        'status': status,
        'accepted': accepted,
        'prediction_set': prediction_set,
        'set_size': len(prediction_set),
    }
