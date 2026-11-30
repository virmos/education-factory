from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from .assessment_common import MASTERY_SUCCESS_THRESHOLD, MIN_EVIDENCE_FOR_CORROBORATION
from .errors import require

SUPPORTED = "SUPPORTED"
CONTRADICTED = "CONTRADICTED"
INSUFFICIENT = "INSUFFICIENT"
REQUIRES_REVIEW = "REQUIRES_REVIEW"
PROPOSAL_STATUSES = {SUPPORTED, CONTRADICTED, INSUFFICIENT, REQUIRES_REVIEW}
# Error tags are descriptive proposal labels.  They never grant authority or
# alter the published score; a teacher may replace or remove them during
# review.  Keep this set deliberately small so unsupported inference cannot
# masquerade as a calibrated diagnosis.
ERROR_KINDS = frozenset({"SLIP", "CONCEPTUAL", "AMBIGUOUS", "UNCLASSIFIED"})

NORMALIZATION_VERSION = "nfc-lf-v1"
PERSISTED_CRITERION_SCHEMA = "persisted-criterion-v2"
EVALUATOR_KINDS = ("HUMAN_ONLY", "EXACT_MATCH", "NUMERIC_WITH_UNIT", "SYMBOLIC_RESTRICTED")
NUMERIC_WITH_UNIT = "NUMERIC_WITH_UNIT"

PROVENANCE_TEACHER = "TEACHER"
PROVENANCE_RULE = "DETERMINISTIC_RULE"
PROVENANCE_MODEL = "MODEL_DRAFT"
PROVENANCE_FIXTURE = "SYNTHETIC_FIXTURE"

NUMBER = re.compile(
    r"^\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s*"
    r"([A-Za-zÀ-ỹ%°μµ³²/][A-Za-zÀ-ỹ%°μµ³²/0-9]*)?\s*$")
DECIMAL_COMMA = re.compile(r"(?<=\d),(?=\d)")
VIETNAMESE_DIGITS = {
    "không": 0, "linh": 0, "lẻ": 0,
    "một": 1, "mốt": 1,
    "hai": 2,
    "ba": 3,
    "bốn": 4, "tư": 4,
    "năm": 5, "lăm": 5, "nhăm": 5,
    "sáu": 6,
    "bảy": 7,
    "tám": 8,
    "chín": 9,
}
VIETNAMESE_SCALES = {
    "mười": 10, "chục": 10,
    "trăm": 100,
    "nghìn": 1000, "ngàn": 1000,
    "triệu": 10 ** 6,
    "tỉ": 10 ** 9, "tỷ": 10 ** 9,
}
VIETNAMESE_NUMBER_WORDS = {**VIETNAMESE_DIGITS, **VIETNAMESE_SCALES}
VIETNAMESE_DECIMAL_WORD = "phẩy"
VIETNAMESE_WORD = re.compile(r"[^\W\d_]+", re.UNICODE)
CONVERSIONS = {
    ("cm", "m"): Decimal("0.01"),
    ("mm", "m"): Decimal("0.001"),
    ("km", "m"): Decimal("1000"),
    ("m", "cm"): Decimal("100"),
    ("m", "mm"): Decimal("1000"),
    ("dm", "m"): Decimal("0.1"),
    ("m", "dm"): Decimal("10"),
    ("mg", "g"): Decimal("0.001"),
    ("g", "mg"): Decimal("1000"),
    ("g", "kg"): Decimal("0.001"),
    ("kg", "g"): Decimal("1000"),
    ("kg", "tấn"): Decimal("0.001"),
    ("tấn", "kg"): Decimal("1000"),
    ("ml", "l"): Decimal("0.001"),
    ("l", "ml"): Decimal("1000"),
    ("cm3", "ml"): Decimal("1"),
    ("ml", "cm3"): Decimal("1"),
    ("m3", "l"): Decimal("1000"),
    ("l", "m3"): Decimal("0.001"),
    ("s", "min"): Decimal("1") / Decimal("60"),
    ("min", "s"): Decimal("60"),
    ("phút", "s"): Decimal("60"),
    ("s", "phút"): Decimal("1") / Decimal("60"),
    ("giây", "phút"): Decimal("1") / Decimal("60"),
    ("phút", "giây"): Decimal("60"),
    ("s", "giây"): Decimal("1"),
    ("giây", "s"): Decimal("1"),
    ("min", "phút"): Decimal("1"),
    ("phút", "min"): Decimal("1"),
}


def finite_decimal(value, code="SCORING_NUMBER", message="Giá trị chấm phải là số hữu hạn."):
    require(isinstance(value, (int, float, Decimal, str)) and not isinstance(value, bool), code, message, 422,
            [{"field": "value", "code": "number"}])
    try:
        parsed = Decimal(str(value))
    except (InvalidOperation, ValueError):
        require(False, code, message, 422, [{"field": "value", "code": "number"}])
    require(parsed.is_finite(), code, message, 422, [{"field": "value", "code": "finite"}])
    return parsed


def canonicalize_answer(text):
    value = (text or "").replace("\r\n", "\n").replace("\r", "\n")
    return unicodedata.normalize("NFC", value)


def raw_answer_sha256(text):
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()


def criteria_sha256(criteria):
    canonical = json.dumps(criteria or [], sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                           allow_nan=False, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def persisted_evaluator_kind(criterion):
    if not isinstance(criterion, dict):
        return ""
    return str(criterion.get("evaluator_kind") or "").upper()


def validate_persisted_criterion(criterion):
    require(isinstance(criterion, dict), "RUBRIC_CRITERION", "Tiêu chí chấm không hợp lệ.", 422,
            [{"field": "criterion", "code": "object"}])
    normalized = dict(criterion)
    for field in ('score_basis', 'score_levels', 'components'):
        if normalized.get(field) is None:
            normalized.pop(field, None)
    kind = persisted_evaluator_kind(criterion)
    if kind in {'SEMANTIC_RUBRIC', 'HYBRID_COMPONENTS'}:
        from .scoring_proposals import validate_policy
        validate_policy(normalized)
    if kind:
        require(kind in EVALUATOR_KINDS or kind in {'SEMANTIC_RUBRIC', 'HYBRID_COMPONENTS'}, "RUBRIC_EVALUATOR", "Loại bộ đánh giá không được hỗ trợ.", 422,
                [{"field": "evaluator_kind", "code": "enum"}])
        normalized["evaluator_kind"] = kind
    tick_scale = normalized.get("tick_scale")
    if tick_scale is not None:
        require(isinstance(tick_scale, int) and not isinstance(tick_scale, bool) and tick_scale > 0,
                "RUBRIC_TICKS", "Tỉ lệ tick không hợp lệ.", 422, [{"field": "tick_scale", "code": "integer"}])
    maximum = normalized.get("maximum_ticks")
    if maximum is not None:
        require(isinstance(maximum, int) and not isinstance(maximum, bool) and maximum > 0,
                "RUBRIC_TICKS", "Số tick tối đa không hợp lệ.", 422,
                [{"field": "maximum_ticks", "code": "integer"}])
    allowed = normalized.get("allowed_tick_values")
    if allowed is not None:
        require(isinstance(allowed, list) and all(isinstance(item, int) and not isinstance(item, bool)
                for item in allowed), "RUBRIC_TICKS", "Tập tick cho phép không hợp lệ.", 422,
                [{"field": "allowed_tick_values", "code": "integers"}])
        require(allowed == sorted(set(allowed)), "RUBRIC_TICKS", "Tập tick cho phép phải sắp xếp và không trùng.", 422,
                [{"field": "allowed_tick_values", "code": "sorted_unique"}])
        require(all(item >= 0 for item in allowed), "RUBRIC_TICKS", "Tick không được âm.", 422,
                [{"field": "allowed_tick_values", "code": "range"}])
        if maximum is not None:
            require(all(item <= maximum for item in allowed), "RUBRIC_TICKS",
                    "Tick vượt quá số tick tối đa.", 422, [{"field": "allowed_tick_values", "code": "range"}])
    if kind == NUMERIC_WITH_UNIT:
        require(normalized.get("target_value") is not None, "RUBRIC_NUMERIC",
                "Tiêu chí số cần giá trị đích đã chốt.", 422, [{"field": "target_value", "code": "required"}])
        target_unit = normalized.get("target_unit")
        require(isinstance(target_unit, str) and target_unit.strip(), "RUBRIC_NUMERIC",
                "Tiêu chí số cần đơn vị đích đã chốt.", 422, [{"field": "target_unit", "code": "required"}])
        dimension = normalized.get("unit_dimension")
        require(isinstance(dimension, str) and dimension.strip(), "RUBRIC_NUMERIC",
                "Tiêu chí số cần chiều đại lượng đã chốt.", 422, [{"field": "unit_dimension", "code": "required"}])
        finite_decimal(normalized.get("target_value"), "SCORING_NUMBER", "Giá trị đích phải là số hữu hạn.")
        for field in ("abs_tolerance", "rel_tolerance"):
            value = normalized.get(field)
            if value is not None:
                require(finite_decimal(value) >= 0, "SCORING_NUMBER", "Dung sai phải không âm.", 422,
                        [{"field": field, "code": "range"}])
    return normalized


def normalize_decimal(text):
    return DECIMAL_COMMA.sub(".", text or "")


def _vietnamese_section(tokens):
    total = 0
    remaining = list(tokens)
    if "trăm" in remaining:
        position = remaining.index("trăm")
        hundreds = VIETNAMESE_DIGITS.get(remaining[position - 1], 1) if position > 0 else 1
        total += hundreds * 100
        remaining = remaining[position + 1:]
    for word in ("mười", "chục"):
        if word in remaining:
            position = remaining.index(word)
            tens = VIETNAMESE_DIGITS.get(remaining[position - 1], 1) if position > 0 else 1
            total += tens * 10
            remaining = remaining[position + 1:]
            break
    for token in remaining:
        if token in VIETNAMESE_DIGITS:
            total += VIETNAMESE_DIGITS[token]
    return total


def _vietnamese_integer(tokens):
    for word, scale in (("tỉ", 10 ** 9), ("tỷ", 10 ** 9), ("triệu", 10 ** 6),
                        ("nghìn", 1000), ("ngàn", 1000)):
        if word in tokens:
            position = tokens.index(word)
            total = _vietnamese_section(tokens[:position]) * scale
            return total + _vietnamese_integer(tokens[position + 1:])
    return _vietnamese_section(tokens)


def parse_vietnamese_number_words(tokens):
    words = [token for token in tokens if token]
    if not words:
        return None
    if VIETNAMESE_DECIMAL_WORD in words:
        position = words.index(VIETNAMESE_DECIMAL_WORD)
        integer = _vietnamese_integer(words[:position])
        digits = "".join(str(VIETNAMESE_DIGITS[token]) for token in words[position + 1:]
                         if token in VIETNAMESE_DIGITS)
        fractional = Decimal("0." + digits) if digits else Decimal(0)
        return Decimal(integer) + fractional
    return Decimal(_vietnamese_integer(words))


def format_number(value):
    value = value.normalize()
    if value == value.to_integral_value():
        return str(int(value))
    return format(value, "f").rstrip("0").rstrip(".")


def replace_vietnamese_number_words(text):
    value = text or ""
    matches = list(VIETNAMESE_WORD.finditer(value))
    pieces = []
    cursor = 0
    index = 0
    while index < len(matches):
        token = matches[index].group(0).lower()
        if token not in VIETNAMESE_NUMBER_WORDS:
            index += 1
            continue
        run = [matches[index]]
        end = index + 1
        while end < len(matches) and matches[end].group(0).lower() in VIETNAMESE_NUMBER_WORDS:
            run.append(matches[end])
            end += 1
        words = [item.group(0).lower() for item in run]
        qualifies = len(words) >= 2 or any(word in VIETNAMESE_SCALES for word in words)
        if qualifies and run[0].start() >= cursor:
            parsed = parse_vietnamese_number_words(words)
            if parsed is not None:
                pieces.append(value[cursor:run[0].start()])
                pieces.append(format_number(parsed))
                cursor = run[-1].end()
        index = end
    pieces.append(value[cursor:])
    return "".join(pieces)


def parse_number(text):
    match = NUMBER.match(normalize_decimal(text or ""))
    if match is None:
        return None
    try:
        parsed = Decimal(match.group(1))
    except (InvalidOperation, ValueError):
        return None
    if not parsed.is_finite():
        return None
    return parsed, (match.group(2) or "")


def convert(value, unit, target_unit, conversions=None):
    if unit == target_unit:
        return value
    table = CONVERSIONS if conversions is None else conversions
    reverse = table.get((target_unit, unit))
    if reverse is not None and reverse != 0:
        return value / reverse
    factor = table.get((unit, target_unit))
    require(factor is not None, "SCORING_DIMENSION", "Đơn vị không tương thích.", 422,
            [{"field": "unit", "code": "dimension"}])
    return value * factor


def _evaluate_numeric_text(text, target, target_unit, abs_tolerance, rel_tolerance, conversions):
    parsed = parse_number(text)
    require(parsed is not None, "SCORING_NUMBER", "Không đọc được giá trị số.", 422,
            [{"field": "proposed", "code": "malformed"}])
    value, unit = parsed
    require(bool(unit), "SCORING_UNIT", "Thiếu đơn vị đo.", 422, [{"field": "unit", "code": "required"}])
    converted = convert(value, unit, target_unit, conversions)
    goal = finite_decimal(target)
    tolerance = max(finite_decimal(abs_tolerance), finite_decimal(rel_tolerance) * abs(goal))
    delta = abs(converted - goal)
    return {"status": SUPPORTED if delta <= tolerance else CONTRADICTED, "value": converted,
            "target": goal, "tolerance": tolerance, "delta": delta}


def evaluate_numeric(proposed, target, target_unit, abs_tolerance=0, rel_tolerance=0, conversions=None,
                     allow_words=False):
    if allow_words:
        candidates = []
        try:
            from .scoring_quality import numeric_candidates
            candidates = [f"{value}{unit}" for value, unit, _ in numeric_candidates(proposed)]
        except Exception:
            candidates = []
        for text in candidates:
            if parse_number(text) is not None:
                return _evaluate_numeric_text(text, target, target_unit, abs_tolerance, rel_tolerance,
                                              conversions)
    return _evaluate_numeric_text(proposed, target, target_unit, abs_tolerance, rel_tolerance, conversions)


def sum_ticks(values):
    require(all(isinstance(value, int) and not isinstance(value, bool) for value in values), "SCORING_TICKS",
            "Điểm phải là số nguyên.", 422, [{"field": "ticks", "code": "integer"}])
    return sum(values)


def validate_ticks(value, allowed=None):
    require(isinstance(value, int) and not isinstance(value, bool), "SCORING_TICKS",
            "Điểm phải là số nguyên.", 422, [{"field": "ticks", "code": "integer"}])
    if allowed is not None:
        require(value in set(allowed), "SCORING_TICKS", "Điểm không nằm trong tập cho phép.", 422,
                [{"field": "ticks", "code": "allowed"}])
    return value


def answer_sha256(answer):
    return hashlib.sha256(canonicalize_answer(answer).encode("utf-8")).hexdigest()


def find_anchor(answer, quote):
    if not quote or answer is None:
        return None
    start = answer.find(quote)
    if start < 0:
        return None
    return {"start": start, "end": start + len(quote), "answer_sha256": answer_sha256(answer)}


def validate_anchor(answer, quote, start, end, expected_sha256=None):
    require(isinstance(answer, str) and isinstance(quote, str) and bool(quote), "SCORING_ANCHOR",
            "Trích dẫn minh chứng không hợp lệ.", 422, [{"field": "evidence_quote", "code": "required"}])
    require(isinstance(start, int) and isinstance(end, int) and not isinstance(start, bool)
            and not isinstance(end, bool) and 0 <= start <= end <= len(answer), "SCORING_ANCHOR",
            "Vị trí trích dẫn nằm ngoài bài làm.", 422, [{"field": "evidence_start", "code": "range"}])
    require(answer[start:end] == quote, "SCORING_ANCHOR", "Trích dẫn không khớp bài làm.", 422,
            [{"field": "evidence_start", "code": "mismatch"}])
    digest = answer_sha256(answer)
    if expected_sha256 is not None:
        require(digest == expected_sha256, "SCORING_ANCHOR", "Mã băm bài làm không khớp.", 422,
                [{"field": "answer_sha256", "code": "mismatch"}])
    return {"start": start, "end": end, "answer_sha256": digest}


def _ratio(total, maximum):
    return (Decimal(str(total)) / Decimal(str(maximum))).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)


def trusted_mastery(events):
    seen, eligible = set(), []
    for event in events:
        key = event.get("event_id")
        if key is not None:
            if key in seen:
                continue
            seen.add(key)
        if event.get("retracted"):
            continue
        if Decimal(str(event.get("maximum", 0))) <= 0:
            continue
        eligible.append(event)
    ordered = sorted(eligible, key=lambda item: (item["submitted_at"], str(item["event_id"])), reverse=True)
    recent = ordered[:5]
    if not recent:
        return {"mastery_score": None, "evidence_band": "UNKNOWN", "observed_attempts": 0,
                "successful_attempts": 0}
    weights = [Decimal("0.8") ** index for index in range(len(recent))]
    weighted = sum(_ratio(item["total"], item["maximum"]) * weight for item, weight in zip(recent, weights))
    mastery = (weighted / sum(weights)).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
    observed = len(ordered)
    successful = sum(1 for item in ordered if _ratio(item["total"], item["maximum"]) >= MASTERY_SUCCESS_THRESHOLD)
    if observed < MIN_EVIDENCE_FOR_CORROBORATION:
        band = "PRELIMINARY"
    else:
        overall = Decimal(successful) / Decimal(observed)
        band = "CONFLICTED" if Decimal("0.4") <= overall <= Decimal("0.6") else "CORROBORATED"
    return {"mastery_score": mastery, "evidence_band": band, "observed_attempts": observed,
            "successful_attempts": successful}
