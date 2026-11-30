from __future__ import annotations

import json
from pathlib import Path

DEFAULT_ORDINAL = {
    "schema": "scoring-ordinal-v1",
    "full_confidence": 0.75,
    "cap_contradiction": 0.5,
    "enabled": True,
}


def load_ordinal(model_path):
    config = dict(DEFAULT_ORDINAL)
    path = Path(model_path) / "ordinal_calibration.json"
    if not path.exists():
        return config
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return config
    selected = loaded.get("selected", loaded)
    for key, default in DEFAULT_ORDINAL.items():
        value = selected.get(key)
        if isinstance(value, str) and isinstance(default, str):
            config[key] = value
        elif isinstance(value, (int, float)) and not isinstance(value, bool):
            config[key] = float(value)
        elif isinstance(value, bool) and isinstance(default, bool):
            config[key] = value
    return config


def ordinal_cap(awarded, max_points, allowed, entailment, contradiction, config):
    if not config.get("enabled", True) or not allowed or max_points <= 0:
        return float(awarded)
    try:
        ticks = sorted(float(value) for value in allowed)
    except (TypeError, ValueError):
        return float(awarded)
    if len(ticks) < 2:
        return float(awarded)
    current = float(awarded) * 100.0
    index = min(range(len(ticks)), key=lambda position: (abs(ticks[position] - current), ticks[position]))
    if ticks[index] < max(ticks):
        return float(awarded)
    if entailment >= config["full_confidence"] and contradiction < config["cap_contradiction"]:
        return float(awarded)
    lower = ticks[index - 1]
    return round(lower / 100.0, 2)


def ordinal_distance_weight(distance, span):
    from fractions import Fraction
    if type(span) is not int or span <= 0:
        raise ValueError('ORDINAL_SPAN_INVALID')
    if type(distance) is not int or distance < 0 or distance > span:
        raise ValueError('ORDINAL_DISTANCE_INVALID')
    return Fraction(1) - Fraction(distance, span)


def component_ticks(criterion, supported_ids, *, tick_scale, return_details=False):
    """Exact tick weights and nearest allowed award, with ties to the lower tick."""
    from decimal import Decimal
    from fractions import Fraction
    components=criterion.get('components')
    if (not isinstance(components,list) or not components or type(tick_scale) is not int
            or tick_scale<=0 or not isinstance(supported_ids,list)):
        raise ValueError('COMPONENT_INVALID')
    weights={}
    for component in components:
        if (not isinstance(component,dict) or not isinstance(component.get('id'),str)
                or not component['id'] or component['id'] in weights
                or not isinstance(component.get('target'),str) or not component['target'].strip()
                or type(component.get('weight')) not in (int,float)):
            raise ValueError('COMPONENT_INVALID')
        weight=Decimal(str(component['weight']))
        if not weight.is_finite() or weight<=0:raise ValueError('COMPONENT_INVALID')
        weights[component['id']]=Fraction(weight)
    if (any(not isinstance(key,str) or key not in weights for key in supported_ids)
            or len(supported_ids)!=len(set(supported_ids))):raise ValueError('COMPONENT_INVALID')
    points=criterion['max_points']
    if type(points) not in (int,float):raise ValueError('COMPONENT_INVALID')
    maximum=Decimal(str(points))*tick_scale
    if not maximum.is_finite() or maximum<=0 or maximum!=maximum.to_integral_value():
        raise ValueError('COMPONENT_INVALID')
    allowed=criterion.get('allowed_tick_values')
    if (not isinstance(allowed,list) or not allowed or any(type(t) is not int for t in allowed)
            or allowed!=sorted(set(allowed)) or allowed[0]!=0 or allowed[-1]!=int(maximum)):
        raise ValueError('COMPONENT_INVALID')
    if sum(weights.values())!=Fraction(maximum):raise ValueError('COMPONENT_INVALID: weights must sum to maximum ticks')
    exact=sum((weights[key] for key in supported_ids),Fraction())
    snapped=min(allowed,key=lambda tick:(abs(Fraction(tick)-exact),tick))
    if return_details:
        return {'raw_tick_numerator':exact.numerator,'raw_tick_denominator':exact.denominator,
                'snapped_ticks':snapped,'supported_component_ids':sorted(supported_ids)}
    return snapped
