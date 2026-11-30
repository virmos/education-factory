from __future__ import annotations

import difflib
import re
import unicodedata
from decimal import Decimal

from .errors import DomainError
from .scoring_contract import (
    CONTRADICTED,
    EVALUATOR_KINDS,
    INSUFFICIENT,
    NUMERIC_WITH_UNIT,
    REQUIRES_REVIEW,
    SUPPORTED,
    VIETNAMESE_NUMBER_WORDS,
    VIETNAMESE_SCALES,
    VIETNAMESE_WORD,
    evaluate_numeric,
    finite_decimal,
    format_number,
    normalize_decimal,
    parse_vietnamese_number_words,
    replace_vietnamese_number_words,
)

TICK_SCALE = 100
CONTENT_STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were", "has", "have", "not", "but",
    "và", "của", "cho", "với", "rằng", "này", "là", "các", "một", "không", "như", "khi", "được", "trong",
    "học", "sinh", "câu", "trả", "lời", "bài", "làm", "điểm", "tiêu", "chí", "có", "cũng", "thì", "mà",
    "nên", "do", "bị", "đã", "sẽ", "đang", "rất", "quá", "em", "ở", "ra", "vào", "lên", "về", "từ", "trên",
    "dưới", "sau", "trước", "hoặc", "để", "đúng", "sai", "luôn", "hơn", "nữa", "vậy", "đó", "kìa", "ạ",
}
DOUBLE_NEGATIONS = (
    "không thể không", "không thể nào không", "chẳng thể không", "không phải không",
    "chẳng phải không", "đâu phải không", "không hề không", "không phải là không",
)
TRUTH_PRESERVING = (
    "không thể phủ nhận rằng", "không thể phủ nhận", "chẳng thể phủ nhận", "chẳng thể phủ nhận rằng",
    "không ai phủ nhận", "không thể chối cãi rằng", "không thể chối cãi",
    "chẳng thể chối cãi rằng", "chẳng thể chối cãi", "không thể chối cãi được",
    "chẳng thể chối cãi được", "khó có thể chối cãi rằng", "khó có thể chối cãi", "khó lòng chối cãi",
    "không ai chối cãi", "chẳng ai chối cãi",
    "không thể sai", "không thể nào sai", "không có gì sai", "không hề sai",
    "chẳng hề sai", "không sai", "chẳng sai", "đúng là", "đúng rằng", "chính xác rằng",
)
TRUTH_PRESERVING_PATTERNS = (
    r"kh[ôo]ng\s+(?:h[ềe]\s+)?sai", r"ch[ẳa]ng\s+(?:h[ềe]\s+)?sai",
    r"kh[ôo]ng\s+c[óo]\s+g[ìi]\s+sai", r"kh[ôo]ng\s+th[ểe]\s+(?:n[àa]o\s+)?sai",
    r"(?:kh[ôo]ng|ch[ẳa]ng|ch[ảa])\s+(?:ai\s+)?(?:c[óo]\s+)?th[ểe]\s+"
    r"(?:ch[ốo]i\s+c[ãa]i|ph[ủu]\s+nh[ậa]n)",
    r"kh[óo]\s+(?:c[óo]\s+)?th[ểe]\s+(?:ch[ốo]i\s+c[ãa]i|ph[ủu]\s+nh[ậa]n)",
)
NEGATION_COMPOUNDS = {
    "không khí": "khí", "không gian": "gian", "không màu": "màu", "không mùi": "mùi",
    "không vị": "vị", "không sắc": "sắc", "không hình": "hình", "không âm": "âm",
    "không trọng lượng": "trọng lượng", "chân không": "chânkhong",
}
NEGATION_MARKERS = ("không", "chẳng", "chưa", "chả", "đâu", "not", "never", "without")
FALSITY_MARKERS = (
    r"\blà\s+sai\b", r"\blà\s+sai\s+lầm\b", r"\bsai\s+lầm\b", r"\bngộ\s+nhận\b",
    r"\blà\s+không\s+đúng\b", r"\bsai\s*:", r"\bsai\s+rồi\b",
)
HEDGE_MARKERS = (
    "không chắc", "chẳng chắc", "chưa chắc", "không dám chắc", "không thể chắc",
    "nghi ngờ", "hoài nghi", "ngờ rằng", "ngờ là",
    "không tin", "chưa tin",
    "có lẽ", "hình như", "dường như", "có thể là",
    "nghe nói", "người ta nói", "tương truyền", "được cho là",
)
RELATION_TERMS = {"chia", "nhân", "cộng", "trừ", "tỉ", "lệ", "thuận", "nghịch", "phụ", "thuộc"}
OPPOSITE_PAIRS = (
    ("giải phóng", "hấp thụ"), ("hấp thụ", "giải phóng"), ("tỏa ra", "thu vào"), ("thu vào", "tỏa ra"),
    ("nhường", "nhận"), ("nhận", "nhường"),
    ("lớn hơn", "nhỏ hơn"), ("nhỏ hơn", "lớn hơn"), ("lớn hơn", "bằng"), ("bằng", "lớn hơn"),
    ("nhỏ hơn", "bằng"), ("bằng", "nhỏ hơn"), ("cao hơn", "thấp hơn"), ("thấp hơn", "cao hơn"),
    ("tăng", "giảm"), ("giảm", "tăng"), ("nổi", "chìm"), ("chìm", "nổi"),
    ("thuận", "nghịch"), ("nghịch", "thuận"), ("cùng chiều", "ngược chiều"), ("ngược chiều", "cùng chiều"),
    ("ngoài tiêu cự", "trong tiêu cự"), ("trong tiêu cự", "ngoài tiêu cự"),
    ("nghiêng về phía", "nghiêng xa"), ("nghiêng xa", "nghiêng về phía"),
    ("bằng nhau", "khác nhau"), ("khác nhau", "bằng nhau"), ("giống nhau", "khác nhau"),
    ("hóa đỏ", "hóa xanh"), ("hóa xanh", "hóa đỏ"),
    ("trước", "sau"), ("sau", "trước"), ("trên", "dưới"), ("dưới", "trên"),
)
RELATION_POSITIVE = (
    "lớn hơn", "cao hơn", "nhiều hơn", "nhanh hơn", "mạnh hơn", "dài hơn", "xa hơn", "nóng hơn",
    "tăng", "lớn", "cao", "nhiều", "nhanh", "mạnh", "dài", "xa", "nóng", "thuận",
)
RELATION_NEGATIVE = (
    "nhỏ hơn", "thấp hơn", "ít hơn", "chậm hơn", "yếu hơn", "ngắn hơn", "gần hơn", "lạnh hơn",
    "giảm", "nhỏ", "thấp", "ít", "chậm", "yếu", "ngắn", "gần", "lạnh", "nghịch",
)
RELATION_POSITIVE_PATTERN = re.compile(
    r"(?<![A-Za-zÀ-ỹ])(" + "|".join(re.escape(term) for term in RELATION_POSITIVE) + r")(?![A-Za-zÀ-ỹ])")
RELATION_NEGATIVE_PATTERN = re.compile(
    r"(?<![A-Za-zÀ-ỹ])(" + "|".join(re.escape(term) for term in RELATION_NEGATIVE) + r")(?![A-Za-zÀ-ỹ])")
INVERSE_RELATION_PATTERN = re.compile(
    r"tỉ\s+lệ\s+nghịch|tỷ\s+lệ\s+nghịch|nghịch\s+(?:với|biến)|ngược\s+(?:chiều|hướng)")
DIRECT_RELATION_PATTERN = re.compile(r"tỉ\s+lệ\s+thuận|thuận\s+(?:với|theo)")
DIRECTIONAL_PATTERN = re.compile(
    r"t(?:ừ|u)\s+([A-Za-zÀ-ỹ]+)\s+(?:sang|đến|về|qua)\s+([A-Za-zÀ-ỹ]+)")
DIRECTIONAL_MOVE_PATTERN = re.compile(
    r"t(?:ừ|u)\s+(.+?)\s+(?:trở\s+về|quay\s+về|sang|đến|tới|về|qua|lên|xuống|ra|vào)\s+(.+)")
FRAME_TRIGGERS = (
    "phụ thuộc vào", "lệ thuộc vào", "phụ thuộc",
    "được tạo thành do", "tạo thành do", "được tạo ra do", "tạo ra do",
    "được hình thành do", "hình thành do", "được tạo thành từ", "tạo thành từ",
    "được tạo ra từ", "hình thành từ", "được cấu tạo từ", "cấu tạo từ",
)
MONOTONE_PATTERN = re.compile(r"càng\s+([^,.;!?]+?)\s+(?:thì\s+)?càng\s+([^,.;!?]+)")
PHRASE_EQUIVALENTS = (
    ("ngược hướng", "ngược chiều"), ("trái hướng", "ngược chiều"), ("trái ngược", "ngược chiều"),
    ("trái chiều", "ngược chiều"), ("trực đối", "ngược chiều"), ("đối nghịch", "ngược chiều"),
    ("ngược lại", "ngược chiều"), ("hướng ngược", "ngược chiều"),
    ("bằng nhau", "cùng"), ("tương đương", "cùng"), ("như nhau", "cùng"),
    ("mạnh như nhau", "cùng độ lớn"), ("mạnh bằng", "cùng độ lớn"), ("ngang nhau", "cùng"),
    ("tạo ra", "tạo thành"), ("sinh ra", "tạo thành"), ("hình thành", "tạo thành"),
    ("tổng hợp", "tạo thành"), ("nhả ra", "tạo thành"), ("thải ra", "tạo thành"),
    ("biến thành", "chuyển"), ("chuyển thành", "chuyển"), ("chuyển sang", "chuyển"),
    ("trở thành", "chuyển"), ("tan thành", "chuyển"),
    ("thể khí", "hơi"), ("thể lỏng", "lỏng"), ("thể rắn", "rắn"), ("chất lỏng", "lỏng"),
    ("giữ nguyên", "bảo toàn"), ("không đổi", "bảo toàn"), ("không thay đổi", "bảo toàn"),
    ("chia cho", "chia"), ("nhân với", "nhân"), ("cộng với", "cộng"), ("trừ đi", "trừ"),
    ("trên một đơn vị", "chia"), ("trên mỗi đơn vị", "chia"), ("mỗi đơn vị", "chia"),
    ("hóa đỏ", "đỏ"), ("hoá đỏ", "đỏ"), ("bốc hơi", "bay hơi"), ("nước đá", "nước"),
    ("hạt nhân nguyên tử", "hạt nhân"), ("chất dinh dưỡng", "dinh dưỡng"),
    ("cacbonic", "cacbon dioxit"), ("các-bon", "cacbon"), ("cacbon điôxit", "cacbon dioxit"),
    ("phản ứng với", "tác dụng với"), ("phản ứng được", "tác dụng"), ("phản ứng", "tác dụng"),
    ("sản phẩm", "tạo thành"), ("nguyên liệu", "chất cần"), ("chất hữu cơ", "glucozơ"),
)
SYMBOLS = {
    "D": "khối lượng riêng", "m": "khối lượng", "V": "thể tích", "v": "vận tốc",
    "s": "quãng đường", "t": "thời gian", "a": "gia tốc", "F": "lực", "P": "áp suất",
    "p": "áp suất", "S": "diện tích", "R": "điện trở", "U": "hiệu điện thế",
    "I": "cường độ dòng điện", "A": "công", "Q": "nhiệt lượng",
}
ELEMENTS = {
    "H": "hiđro", "O": "oxi", "C": "cacbon", "N": "nitơ", "Na": "natri", "Cl": "clo",
    "Ca": "canxi", "Fe": "sắt", "Cu": "đồng", "Zn": "kẽm", "Mg": "magie", "Al": "nhôm",
    "K": "kali", "S": "lưu huỳnh", "P": "photpho",
}
COMPOUNDS = {
    "H2O": "nước", "CO2": "cacbon dioxit", "O2": "oxi", "H2": "hiđro", "N2": "nitơ",
    "NH3": "amoniac", "NaCl": "natri clorua", "HCl": "axit clohidric", "H2SO4": "axit sunfuric",
    "NaOH": "natri hydroxit", "CaCO3": "canxi cacbonat",
}
SUBSTANCES = {"hiđro", "oxi", "nước", "cacbonic", "cacbon", "nitơ", "clo", "natri", "canxi",
              "sắt", "đồng", "kẽm", "magie", "nhôm", "kali", "lưu", "photpho", "amoniac"}
NUMBER_WORDS = {1: "một", 2: "hai", 3: "ba", 4: "bốn", 5: "năm", 6: "sáu", 7: "bảy", 8: "tám", 9: "chín"}
NUMBER_UNIT = re.compile(r"([+-]?\d+(?:\.\d+)?)\s*([A-Za-z%°μµ/]+)")
NUMBER_TOKEN = re.compile(r"[+-]?(?:\d+(?:[.,]\d*)?|[.,]\d+)")
UNIT_ALIASES = {
    "m": "m", "mét": "m", "met": "m",
    "km": "km", "kilômét": "km", "kilomet": "km", "ki-lô-mét": "km", "cây số": "km",
    "cm": "cm", "xăng-ti-mét": "cm", "xentimet": "cm", "xăng ti mét": "cm",
    "mm": "mm", "milimét": "mm", "milimet": "mm",
    "dm": "dm", "đề-xi-mét": "dm", "đềximét": "dm",
    "g": "g", "gam": "g", "gram": "g",
    "kg": "kg", "kilôgam": "kg", "kilogam": "kg", "ki-lô-gam": "kg", "cân": "kg",
    "tấn": "tấn", "tan": "tấn",
    "mg": "mg", "miligam": "mg",
    "l": "l", "lít": "l", "lit": "l",
    "ml": "ml", "mililít": "ml", "mililit": "ml",
    "cm3": "cm3", "cm³": "cm3", "cm^3": "cm3", "xăng-ti-mét khối": "cm3", "xentimet khối": "cm3",
    "cm khối": "cm3", "phân khối": "cm3",
    "m3": "m3", "m³": "m3", "mét khối": "m3",
    "s": "s", "giây": "s", "giay": "s",
    "phút": "phút", "phut": "phút", "min": "min",
    "°c": "°C", "độ c": "°C", "độ xê": "°C", "do c": "°C", "độ xen": "°C",
    "°f": "°F",
}
UNIT_ALIAS_PATTERN = re.compile("(?:" + "|".join(
    re.escape(alias) for alias in sorted(UNIT_ALIASES, key=len, reverse=True)) + r")(?![A-Za-zÀ-ỹ\d])",
    re.IGNORECASE)
CLAUSE = re.compile(r"[^.!?;\n]+[.!?;]?")
TOKEN = re.compile(r"[0-9A-Za-zÀ-ỹ]+")


def normalize(text):
    return unicodedata.normalize("NFC", text or "")


def canon(text):
    value = normalize(text).lower()
    value = replace_vietnamese_number_words(value)
    value = re.sub(r"(?<=\d),(?=\d)", ".", value)
    for source, target in PHRASE_EQUIVALENTS:
        value = value.replace(source, target)
    return value


def tokens(text, min_len=3):
    return {match.group(0).lower() for match in TOKEN.finditer(canon(text))
            if len(match.group(0)) >= min_len and match.group(0).lower() not in CONTENT_STOPWORDS}


def _clauses(text):
    return [item.strip() for item in CLAUSE.findall(text or "") if item.strip()]


def evidence_for(answer, target):
    target_terms = tokens(target)
    best, best_score = "", 0
    for clause in _clauses(answer):
        overlap = len(tokens(clause) & target_terms)
        if overlap > best_score:
            best, best_score = clause, overlap
    if best:
        return best[:400]
    return (answer or "").strip()[:400]


def _resolve_compounds(value):
    for compound, replacement in NEGATION_COMPOUNDS.items():
        value = value.replace(compound, replacement)
    return value


def _resolve_idioms(value):
    for phrase in (*DOUBLE_NEGATIONS, *TRUTH_PRESERVING):
        value = value.replace(phrase, " ")
    for pattern in TRUTH_PRESERVING_PATTERNS:
        value = re.sub(pattern, " ", value)
    return value


def negation_markers_count(value):
    count = 0
    for marker in NEGATION_MARKERS:
        count += len(re.findall(r"(?<![A-Za-zÀ-ỹ])" + re.escape(marker) + r"(?![A-Za-zÀ-ỹ])", value))
    for pattern in FALSITY_MARKERS:
        count += len(re.findall(pattern, value))
    return count


def negation_count(text):
    value = _resolve_idioms(_resolve_compounds(canon(text)))
    return negation_markers_count(value)


def strip_negation(text):
    value = _resolve_idioms(_resolve_compounds(canon(text)))
    for marker in NEGATION_MARKERS:
        value = re.sub(r"(?<![A-Za-zÀ-ỹ])" + re.escape(marker) + r"(?![A-Za-zÀ-ỹ])", " ", value)
    for pattern in FALSITY_MARKERS:
        value = re.sub(pattern, " ", value)
    return re.sub(r"\s+", " ", value).strip()


def hedged_frame(text):
    value = canon(text)
    return any(marker in value for marker in HEDGE_MARKERS)


def contradicts_polarity(answer, target):
    answer_count, target_count = negation_count(answer), negation_count(target)
    if answer_count == target_count:
        return False
    if answer_count > target_count:
        return answer_count % 2 == 1
    return dropped_negation(answer, target)


def dropped_negation(answer, target):
    target_count, answer_count = negation_count(target), negation_count(answer)
    if target_count % 2 != 1 or answer_count % 2 != 0:
        return False
    stripped_target, stripped_answer = strip_negation(target), strip_negation(answer)
    if not stripped_target or not stripped_answer:
        return False
    ratio = difflib.SequenceMatcher(None, stripped_target, stripped_answer).ratio()
    return ratio >= 0.85


def _chemical_names(text):
    names = set()
    for raw in re.findall(r"[A-Z][a-z]?\d*(?:[A-Z][a-z]?\d*)*", text):
        if raw in COMPOUNDS:
            names.add(COMPOUNDS[raw])
        for element, count in re.findall(r"([A-Z][a-z]?)(\d*)", raw):
            if element in ELEMENTS:
                names.add(ELEMENTS[element])
    return names


def target_substances(text):
    return {token for token in tokens(text) if token in SUBSTANCES}


def looks_chemical(text):
    return "->" in text or bool(re.search(r"\d?[A-Z][a-z]?\d*\s*\+\s*\d?[A-Z][a-z]?", text))


def looks_formula(text):
    if re.search(r"(?<![A-Za-zÀ-ỹ])[A-Za-z]\s*[=:]\s*[A-Za-z0-9]", text):
        return True
    return bool(re.search(r"[A-Za-zÀ-ỹ]\s*[/×*]\s*[A-Za-zÀ-ỹ]", text))


def expand_symbols(text):
    def replace(match):
        return SYMBOLS.get(match.group(0), match.group(0))
    value = re.sub(r"(?<![A-Za-zÀ-ỹ])([A-Za-z])\s*\.\s*([A-Za-z])(?![A-Za-zÀ-ỹ])", r"\1 nhân \2", text)
    value = re.sub(r"(?<![A-Za-zÀ-ỹ])[A-Za-z](?![A-Za-zÀ-ỹ])", replace, value)
    for symbol, word in (("->", " tạo thành "), ("=", " bằng "), ("/", " chia "), (":", " chia "),
                         ("×", " nhân "), ("*", " nhân ")):
        value = value.replace(symbol, word)
    return value


STANDALONE_SYMBOL = re.compile(r"(?<![A-Za-zÀ-ỹ])([A-Za-z])(?![A-Za-zÀ-ỹ])")


def symbol_relation_text(text):
    value = text or ""
    symbols = [match.group(1) for match in STANDALONE_SYMBOL.finditer(value) if match.group(1) in SYMBOLS]
    if not symbols:
        return False
    return bool(re.search(r"(?<![A-Za-zÀ-ỹ])(?:chia|nhân)(?![A-Za-zÀ-ỹ])", canon(value)))


def relation_operands(text):
    expanded = expand_symbols(text) if looks_formula(text) or symbol_relation_text(text) else text
    value = canon(expanded)
    for compound in ("hạt nhân", "nguyên nhân", "nhân tố", "nhân dân", "nhân vật", "công nhân",
                      "nhân viên", "nhân loại", "nhân lực", "nhân cách", "nhân dịp", "nhân đây"):
        value = value.replace(compound, compound.replace(" ", ""))
    for name in ("chia", "nhân"):
        match = re.search(r"(.+?)\s+" + name + r"\s+(.+)", value)
        if match is not None:
            left = match.group(1).split(" bằng ")[-1].split(" là ")[-1]
            right = match.group(2).split(" bằng ")[0]
            return name, tokens(left), tokens(right)
    return None


def relation_reversed(answer, target):
    answer_relation, target_relation = relation_operands(answer), relation_operands(target)
    if not answer_relation or not target_relation:
        return False
    answer_op, answer_left, answer_right = answer_relation
    target_op, target_left, target_right = target_relation
    if answer_op != "chia" or target_op != "chia":
        return False
    if not answer_left or not answer_right or not target_left or not target_right:
        return False
    same_order = len(answer_left & target_left) + len(answer_right & target_right)
    reversed_order = len(answer_left & target_right) + len(answer_right & target_left)
    return reversed_order > same_order


def relation_polarity(span):
    value = canon(span)
    best = None
    for pattern, sign in ((RELATION_POSITIVE_PATTERN, 1), (RELATION_NEGATIVE_PATTERN, -1)):
        match = pattern.search(value)
        if match and (best is None or match.start() < best[0]):
            best = (match.start(), sign)
    return best[1] if best else 0


def monotone_sign(text):
    value = canon(text)
    if INVERSE_RELATION_PATTERN.search(value) and not DIRECT_RELATION_PATTERN.search(value):
        return -1
    match = MONOTONE_PATTERN.search(value)
    if match:
        first, second = relation_polarity(match.group(1)), relation_polarity(match.group(2))
        if first and second:
            return first * second
    parts = re.split(r"\bkhi\b", value)
    if len(parts) == 2:
        first, second = relation_polarity(parts[0]), relation_polarity(parts[1])
        if first and second:
            return first * second
    return 0


def relation_direction_swap(answer, target):
    answer_match = DIRECTIONAL_PATTERN.search(canon(answer))
    target_match = DIRECTIONAL_PATTERN.search(canon(target))
    if not answer_match or not target_match:
        return False
    answer_first, answer_second = answer_match.group(1), answer_match.group(2)
    target_first, target_second = target_match.group(1), target_match.group(2)
    return answer_first == target_second and answer_second == target_first and answer_first != answer_second


def direction_reversed(answer, target):
    answer_match = DIRECTIONAL_MOVE_PATTERN.search(canon(answer))
    target_match = DIRECTIONAL_MOVE_PATTERN.search(canon(target))
    if not answer_match or not target_match:
        return False
    answer_source, answer_destination = tokens(answer_match.group(1)), tokens(answer_match.group(2))
    target_source, target_destination = tokens(target_match.group(1)), tokens(target_match.group(2))
    if not (answer_source and answer_destination and target_source and target_destination):
        return False

    def recall(base, other):
        return len(base & other) / len(base)

    swapped = recall(target_source, answer_destination) >= 0.5 and \
        recall(target_destination, answer_source) >= 0.5
    same = recall(target_source, answer_source) >= 0.5 and \
        recall(target_destination, answer_destination) >= 0.5
    return swapped and not same


def frame_argument_conflict(answer, target):
    answer_value, target_value = canon(answer), canon(target)
    for trigger in FRAME_TRIGGERS:
        if trigger not in answer_value or trigger not in target_value:
            continue
        answer_prefix, answer_argument = answer_value.split(trigger, 1)
        target_prefix, target_argument = target_value.split(trigger, 1)
        prefix_terms = tokens(target_prefix)
        if not prefix_terms or len(prefix_terms & tokens(answer_prefix)) / len(prefix_terms) < 0.6:
            continue
        target_terms, answer_terms = tokens(target_argument), tokens(answer_argument)
        if not target_terms or not answer_terms:
            continue
        missing = target_terms - answer_terms
        extra = answer_terms - target_terms
        recall = len(target_terms & answer_terms) / len(target_terms)
        if missing and extra and recall < 0.5:
            return True
    return False


def relation_polarity_conflict(answer, target):
    if relation_direction_swap(answer, target):
        return True
    target_sign, answer_sign = monotone_sign(target), monotone_sign(answer)
    if not target_sign or not answer_sign or target_sign == answer_sign:
        return False
    target_terms = tokens(target)
    if not target_terms:
        return False
    return len(target_terms & tokens(answer)) / len(target_terms) >= 0.4


def opposite_relation(answer, target):
    answer_value, target_value = canon(answer), canon(target)
    for answer_pole, target_pole in OPPOSITE_PAIRS:
        if target_pole in target_value and answer_pole in answer_value and target_pole not in answer_value:
            target_rest = tokens(target_value.replace(target_pole, " "))
            answer_rest = tokens(answer_value.replace(answer_pole, " "))
            if not target_rest or not answer_rest:
                continue
            recall = len(target_rest & answer_rest) / len(target_rest)
            jaccard = len(target_rest & answer_rest) / len(target_rest | answer_rest)
            if recall >= 0.55 and jaccard >= 0.3:
                return True
    if direction_reversed(answer, target) or frame_argument_conflict(answer, target):
        return True
    return relation_polarity_conflict(answer, target)


def relation_consistent(answer, target):
    answer_relation, target_relation = relation_operands(answer), relation_operands(target)
    if not answer_relation or not target_relation:
        return False
    answer_op, answer_left, answer_right = answer_relation
    target_op, target_left, target_right = target_relation
    if answer_op != target_op:
        return False
    if not answer_left or not answer_right or not target_left or not target_right:
        return False
    same_order = bool(answer_left & target_left) and bool(answer_right & target_right)
    return same_order and not relation_reversed(answer, target)


def conservation_contradiction(answer, target):
    target_value, answer_value = canon(target), normalize(answer).lower()
    if "khối lượng" not in target_value or not ("bảo toàn" in target_value or "bằng" in target_value):
        return False
    for phrase in ("sinh ra", "mất đi", "thay đổi", "tăng", "giảm"):
        position = answer_value.find(phrase)
        if position >= 0:
            window = answer_value[max(0, position - 12):position]
            if negation_count(window) == 0:
                return True
    return False


def conservation_equivalent(answer, target):
    target_value, answer_value = canon(target), canon(answer)
    if "khối lượng" not in target_value or not ("bảo toàn" in target_value or "bằng" in target_value):
        return False
    if "khối lượng" in answer_value and "bảo toàn" in answer_value:
        return True
    if ("nguyên tử" in answer_value or "nguyên tố" in answer_value) and \
            ("bảo toàn" in answer_value or "không đổi" in answer_value):
        return True
    return False


def chemical_equivalent(answer, target):
    if not looks_chemical(answer):
        return False
    expected = target_substances(target)
    return bool(expected) and expected <= _chemical_names(answer)


def _right_side_coverage(answer_terms, target):
    value = canon(target)
    if " bằng " not in value:
        return 1.0
    right = value.split(" bằng ", 1)[1]
    right_terms = tokens(right)
    if not right_terms:
        return 1.0
    return len(right_terms & answer_terms) / len(right_terms)


LIST_INTRODUCERS = (
    " bao gồm ", " gồm ", " bao gồm: ", " gồm:", " gồm: ", " chia thành ", " phân loại thành ",
    " phân thành ", " chia ra thành ", " chia làm ", " phân chia thành ",
)
LIST_PREFIX_CUES = (
    " ở dạng ", " dạng ", " gồm ", " bao gồm ", " chia thành ", " loại ", " là ", " từ ", " với ",
    " có ", " cấu tạo ", " gây ra ", " tác dụng ", " thành ", " bằng cách ", " nhờ ", " do ", " cần ",
    "phụ thuộc ", "lệ thuộc ", "phụ thuộc vào ", "lệ thuộc vào ",
)
LIST_QUANTIFIER = re.compile(r"\bcó\b[^,;]*?\blà\b\s*(.+)$")
CLAUSE_RELATION_MARKERS = (
    " bằng ", " lớn hơn ", " nhỏ hơn ", " tỉ lệ ", " phụ thuộc ", " gồm ",
    " chia ", " nhân ", " tăng ", " giảm ",
)


SHORT_STOPWORDS = CONTENT_STOPWORDS - {"từ", "sinh", "trong", "ngoài"}


def short_tokens(text):
    return {match.group(0).lower() for match in TOKEN.finditer(canon(text))
            if len(match.group(0)) >= 2 and match.group(0).lower() not in SHORT_STOPWORDS}


def split_components(text):
    return [part for part in re.split(r"[,;]| và | hoặc ", text) if short_tokens(part)]


def target_list_components(target):
    value = canon(target)
    for marker in LIST_INTRODUCERS:
        if marker in value:
            parts = split_components(value.split(marker, 1)[1])
            if len(parts) >= 2:
                return parts
    match = LIST_QUANTIFIER.search(value)
    if match:
        parts = split_components(match.group(1))
        if len(parts) >= 2:
            return parts
    if "," in value or ";" in value:
        parts = split_components(value)
        if len(parts) == 2 and any(marker in value for marker in CLAUSE_RELATION_MARKERS):
            return None
        if len(parts) >= 2:
            first = parts[0]
            best = None
            for cue in LIST_PREFIX_CUES:
                position = first.rfind(cue)
                if position >= 0 and (best is None or position > best[0]):
                    best = (position, cue)
            if best is not None:
                trimmed = first[best[0] + len(best[1]):]
                if short_tokens(trimmed):
                    parts[0] = trimmed.strip()
            return parts
    return None


def target_component_terms(target):
    parts = target_list_components(target)
    if parts is None:
        parts = [part for part in re.split(r"[,;]| và | hoặc ", canon(target)) if short_tokens(part)]
    return [short_tokens(part) for part in parts] or [short_tokens(target)]


def component_coverage(target, answer):
    components = target_component_terms(target)
    if len(components) < 2:
        return None
    answer_terms = short_tokens(answer)
    covered = 0
    for index, component in enumerate(components):
        if not component:
            continue
        others = set()
        for position, other in enumerate(components):
            if position != index:
                others |= other
        distinctive = component - others
        pool = distinctive if distinctive else component
        if len(pool & answer_terms) / len(pool) >= 0.6:
            covered += 1
    return covered / len(components)


def sibling_distinctive(target, sibling_targets):
    base = tokens(target)
    if not sibling_targets:
        return set()
    others = set()
    for sibling in sibling_targets:
        others |= tokens(sibling)
    return base - others


def expanded_terms(text):
    terms = tokens(text)
    if looks_formula(text) or re.search(r"(?<![A-Za-zÀ-ỹ])[A-Za-z](?![A-Za-zÀ-ỹ])", text or ""):
        terms = terms | tokens(expand_symbols(text))
    return terms


def distinctive_covered(target, answer, sibling_targets=None):
    distinctive = sibling_distinctive(target, sibling_targets)
    if not distinctive:
        return True
    answer_terms = expanded_terms(answer)
    return len(distinctive & answer_terms) / len(distinctive) >= 0.5


QUESTION_TAIL = re.compile(r"[?？]\s*$")


def is_question(text):
    return bool(QUESTION_TAIL.search((text or "").strip()))


def subject_covered(target, answer):
    value = canon(target)
    subject = None
    for marker in (" là ", " bằng ", " gồm ", " bao gồm "):
        if marker in value:
            subject = value.split(marker, 1)[0]
            break
    if not subject:
        return True
    terms = tokens(subject, min_len=2)
    if not terms:
        return True
    return len(terms & expanded_terms(answer)) / len(terms) >= 0.34


def missing_math_relation(answer, target):
    if not relation_operands(target):
        return False
    return relation_operands(answer) is None


def definition_match(answer, target):
    value = canon(target)
    if " là " not in value:
        return None
    left, right = value.split(" là ", 1)
    right_terms = tokens(right, min_len=2)
    if not right_terms:
        return None
    subject_terms = tokens(left, min_len=2)
    distinctive = right_terms - subject_terms
    answer_terms = tokens(answer, min_len=2)
    covered = len(distinctive & answer_terms)
    if distinctive and covered == 0:
        return "MISSING"
    if distinctive and covered == len(distinctive) and (subject_terms & answer_terms or not subject_terms):
        return "FULL"
    answer_value = canon(answer)
    if " là " in answer_value and subject_terms:
        answer_left, answer_right = answer_value.split(" là ", 1)
        left_terms = tokens(answer_left, min_len=2)
        description_terms = tokens(answer_right, min_len=2)
        description_ratio = (len(description_terms & subject_terms) / len(subject_terms)) if subject_terms else 0.0
        if (left_terms & right_terms) and description_ratio >= 0.4:
            return "FULL"
    return None


def coverage(target, answer):
    target_terms, answer_terms = tokens(target), tokens(answer)
    if not target_terms:
        return INSUFFICIENT, 0.0
    recall = len(target_terms & answer_terms) / len(target_terms)
    components = target_component_terms(target)
    if len(components) == 1:
        best = 1.0 if recall >= 0.6 else recall
    else:
        matched = sum(1 for component in components if component and len(component & answer_terms) / len(component) >= 0.6)
        best = 1.0 if recall >= 0.6 else max(recall, matched / len(components))
    if best <= 0:
        return INSUFFICIENT, 0.0
    return (SUPPORTED if best >= 0.999 else REQUIRES_REVIEW), best


def snap_fraction(fraction, max_points, allowed, tick_scale=TICK_SCALE):
    scale = float(tick_scale)
    raw_ticks = float(fraction) * float(max_points) * scale
    if allowed:
        nearest = min(allowed, key=lambda value: (abs(value - raw_ticks), value))
        return round(nearest / scale, 2)
    return round(raw_ticks / scale, 2)


def _result(awarded, status, evidence, max_points, reasoning, error_kind=None):
    result = {"awarded_points": float(awarded), "status": status, "proposed_ticks": None,
              "authoritative": False, "evidence_quote": evidence,
              "reasoning": reasoning, "max_points": float(max_points)}
    # Partial/zero proposals must remain explainable, but the tag is only a
    # bounded descriptive hint.  It is never treated as a teacher decision.
    if error_kind is not None or float(awarded) < float(max_points):
        result["error_kind"] = error_kind or "UNCLASSIFIED"
    return result


def _zero(max_points, status, evidence, reasoning, error_kind="UNCLASSIFIED"):
    return _result(0.0, status, evidence, max_points, reasoning, error_kind)


def _rule_contradiction(max_points, reasoning, evidence=""):
    result = _zero(max_points, CONTRADICTED, evidence, reasoning, "CONCEPTUAL")
    result["rule_contradiction"] = True
    return result


RAW_NUMBER = re.compile(r"[+-]?(?:\d+(?:[.,]\d*)?|[.,]\d+)")


def _unit_after(text, position):
    window = text[position:]
    leading = len(window) - len(window.lstrip())
    unit_match = UNIT_ALIAS_PATTERN.match(window.lstrip())
    if unit_match is None:
        return "", position
    return UNIT_ALIASES[unit_match.group(0).lower()], position + leading + unit_match.end()


def _number_word_runs(text):
    matches = list(VIETNAMESE_WORD.finditer(text))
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
        unit_after = _unit_after(text, run[-1].end())[0] if len(words) == 1 else ""
        if len(words) >= 2 or any(word in VIETNAMESE_SCALES for word in words) or \
                (len(words) == 1 and words[0] in VIETNAMESE_NUMBER_WORDS and unit_after):
            value = parse_vietnamese_number_words(words)
            if value is not None:
                yield run[0].start(), run[-1].end(), format_number(value)
        index = end


COMPOUND_TIME = re.compile(
    r"([+-]?(?:\d+(?:[.,]\d*)?|[.,]\d+))\s*(giờ|phút|phut)\s*"
    r"([+-]?(?:\d+(?:[.,]\d*)?|[.,]\d+))\s*(giây|giay|phút|phut)\b", re.IGNORECASE)


def _compound_time_candidates(raw):
    results = []
    for match in COMPOUND_TIME.finditer(raw):
        first = Decimal(normalize_decimal(match.group(1)))
        first_unit = "giờ" if match.group(2).lower() == "giờ" else "phút"
        second = Decimal(normalize_decimal(match.group(3)))
        second_unit = "phút" if match.group(4).lower() in {"phút", "phut"} else "s"
        seconds = first * (3600 if first_unit == "giờ" else 60) + second * (60 if second_unit == "phút" else 1)
        quote = match.group(0).strip()
        results.append((format_number(seconds), "s", quote))
        results.append((format_number(seconds / 60), "phút", quote))
        results.append((format_number(seconds), "giây", quote))
    return results


def numeric_candidates(text):
    raw = normalize(text)
    results = []
    for match in RAW_NUMBER.finditer(raw):
        value = normalize_decimal(match.group(0))
        unit, unit_end = _unit_after(raw, match.end())
        quote = raw[match.start():unit_end].strip() if unit else match.group(0)
        results.append((value, unit, quote))
    for start, end, value in _number_word_runs(raw):
        unit, unit_end = _unit_after(raw, end)
        quote = raw[start:unit_end].strip() if unit else raw[start:end].strip()
        results.append((value, unit, quote))
    results.extend(_compound_time_candidates(raw))
    results.sort(key=lambda item: len(item[2]), reverse=True)
    return results


def _sentence_bound_quote(value):
    """Keep numeric evidence scoped to the sentence containing the answer.

    A quantity-qualified segment may be followed by another criterion in the
    same response.  Returning the whole remainder would make the numeric
    criterion cite unrelated evidence and would blur the criterion boundary.
    Decimal points are safe because the terminator must be followed by white
    space or the end of the string.
    """
    text = (value or "").strip()
    if not text:
        return text
    match = re.search(r"^(.+?[.!?。！？](?=\s|$))", text, flags=re.DOTALL)
    return match.group(1).strip() if match else text


def _quantity_bound_quote(value, quantity):
    """Drop decoration before the reviewed quantity label.

    Learners often prefix an answer with an emoji or a short label.  That
    decoration is not evidence for the numeric criterion, so keep the quote
    anchored at the first exact occurrence of the configured quantity.
    """
    text = (value or "").strip()
    needle = (quantity or "").strip()
    if not text or not needle:
        return text
    position = text.casefold().find(needle.casefold())
    if position >= 0:
        return text[position:]
    # Answers are normally NFC-normalized before scoring.  Keep the helper
    # safe for direct callers that still provide decomposed Unicode by mapping
    # the normalized match back to an original codepoint boundary.
    normalized_text = normalize(text)
    normalized_needle = normalize(needle).casefold()
    normalized_position = normalized_text.casefold().find(normalized_needle)
    if normalized_position < 0:
        return text
    start = next((index for index in range(len(text) + 1)
                  if len(normalize(text[:index]).casefold()) >= normalized_position), len(text))
    return text[start:]


def numeric_proposal(criterion, answer, answer_text, max_points):
    fallback_evidence = (answer or answer_text or "").strip()[:400]
    target_value = criterion.get("target_value")
    target_unit = criterion.get("target_unit")
    if target_value is None or not target_unit:
        return _zero(max_points, REQUIRES_REVIEW, fallback_evidence, "Tiêu chí số thiếu đích hoặc đơn vị đã chốt.")
    try:
        finite_decimal(target_value)
        finite_decimal(criterion.get("abs_tolerance", 0))
        finite_decimal(criterion.get("rel_tolerance", 0))
    except DomainError:
        return _zero(max_points, REQUIRES_REVIEW, fallback_evidence, "Ngưỡng số của tiêu chí không hợp lệ.")
    raw = answer if answer else answer_text
    quantity = criterion.get('target_quantity')
    # A supplied quantity is an exact reviewed label, never inferred from a
    # matching numeric value. Unbound multi-value responses abstain.
    segments = [m.group(0).strip() for m in re.finditer(r"[^;\n]+(?:;|$)", raw) if m.group(0).strip()]
    if quantity:
        segments = [part for part in segments if normalize(quantity).casefold() in normalize(part).casefold()]
        if len(segments) != 1:
            return _zero(max_points, REQUIRES_REVIEW, fallback_evidence,
                         'Không xác định duy nhất đại lượng cần trả lời.')
        source_quote = segments[0].rstrip(';').strip()
        if re.search(r'worked example|example:|ví dụ|giả sử|đề bài', source_quote, re.I):
            return _zero(max_points, REQUIRES_REVIEW, source_quote,
                         'Ví dụ được trích dẫn không phải kết quả trả lời.')
        quote = _quantity_bound_quote(source_quote, quantity)
        quote = _sentence_bound_quote(quote)
    else:
        # An unbound quantity may follow a semantic explanation. Inspect all
        # sentences; never select whichever numeric sentence matches the key.
        sentences = [part.strip() for part in re.split(r'(?<=[.!?。！？])\s+', raw.strip()) if part.strip()]
        numeric_sentences = [part for part in sentences if numeric_candidates(part)]
        if len(numeric_sentences) > 1:
            return _zero(max_points, REQUIRES_REVIEW, raw.strip()[:400],
                         'Nhiều câu chứa giá trị; cần đại lượng đích rõ ràng.')
        quote = numeric_sentences[0] if numeric_sentences else _sentence_bound_quote(raw.strip())
    if not quantity and re.search(r'worked example|example:|ví dụ|giả sử|đề bài', quote, re.I):
        return _zero(max_points, REQUIRES_REVIEW, quote, 'Ví dụ được trích dẫn không phải kết quả trả lời.')
    candidate_text = quote.rsplit('=', 1)[-1] if '=' in quote else quote
    candidates = numeric_candidates(candidate_text)
    # Deduplicate alternate parser representations, but do not pick a matching
    # value from several competing quantities.
    candidates = list(dict.fromkeys((value, unit) for value, unit, _ in candidates))
    if len(candidates) != 1:
        return _zero(max_points, REQUIRES_REVIEW, quote or fallback_evidence,
                     'Cần một giá trị gắn với đại lượng đích; giáo viên xem xét.')
    value, unit = candidates[0]
    try:
        outcome = evaluate_numeric(f'{value}{unit}', target_value, target_unit,
                                   criterion.get('abs_tolerance', 0), criterion.get('rel_tolerance', 0))
        if outcome['status'] == SUPPORTED:
            return _result(max_points, SUPPORTED, quote, max_points,
                           'Giá trị của đại lượng đích đúng đơn vị và trong dung sai.')
        return _zero(max_points, outcome['status'], quote, 'Giá trị của đại lượng đích không khớp đáp án.')
    except DomainError:
        return _zero(max_points, REQUIRES_REVIEW, quote, 'Đơn vị hoặc giá trị cần được xem xét.')


def symbolic_score(criterion, answer_text, target):
    if chemical_equivalent(answer_text, target):
        return 1.0, answer_text.strip(), SUPPORTED
    expanded = expand_symbols(answer_text) if looks_formula(answer_text) else answer_text
    status, support = coverage(target, expanded)
    return support, answer_text.strip(), (status if support > 0 else REQUIRES_REVIEW)


def propose_criterion(criterion, answer, question=None, sibling_targets=None, tick_scale=TICK_SCALE):
    raw_answer = answer or ""
    answer_text = normalize(raw_answer)
    max_points = float(criterion.get("max_points", 0) or 0)
    allowed = criterion.get("allowed_tick_values")
    kind = (criterion.get("evaluator_kind") or "").upper()
    target = criterion.get("target") or criterion.get("description") or criterion.get("name") or ""
    # Capture a bounded slice from the submitted answer before any rule can
    # abstain.  This keeps zero/partial proposals grounded in the exact
    # Unicode answer text instead of inventing an explanation later.
    evidence = evidence_for(raw_answer, target)
    distinctive = sibling_distinctive(target, sibling_targets)
    if kind and kind not in EVALUATOR_KINDS:
        return _zero(max_points, REQUIRES_REVIEW, evidence,
                     "Loại bộ đánh giá không được hỗ trợ; cần giáo viên xem xét.")
    if not answer_text.strip():
        return _zero(max_points, INSUFFICIENT, "", "Bài làm trống.")
    if criterion.get('item_type') in {'MCQ', 'TRUE_FALSE'}:
        if criterion.get('item_type') == 'TRUE_FALSE' and not criterion.get('choices'):
            choices = {'true', 'false'}
            submitted = answer_text.strip().casefold()
            expected = str(target).strip().casefold()
        else:
            choices = {item['id'] for item in criterion.get('choices') or []}
            submitted = answer_text.strip()
            expected = str(target).strip()
        if submitted not in choices or expected not in choices:
            return _zero(max_points, REQUIRES_REVIEW, raw_answer.strip(), 'Lựa chọn không hợp lệ.')
        correct = submitted == expected
        return _result(max_points if correct else 0, SUPPORTED if correct else CONTRADICTED,
                       raw_answer.strip(), max_points, 'Đối chiếu lựa chọn với đáp án đã chốt.')
    if is_question(answer_text) and not is_question(target):
        return _zero(max_points, INSUFFICIENT, evidence, "Bài làm lặp lại câu hỏi, không trả lời.")
    if kind == NUMERIC_WITH_UNIT:
        return numeric_proposal(criterion, raw_answer, answer_text, max_points)
    if contradicts_polarity(answer_text, target):
        return _rule_contradiction(max_points, "Phủ định trái với tiêu chí; cần giáo viên xem xét.", evidence)
    if conservation_contradiction(answer_text, target):
        return _rule_contradiction(max_points, "Lập luận trái với bảo toàn; cần giáo viên xem xét.", evidence)
    if relation_reversed(answer_text, target):
        return _rule_contradiction(max_points, "Đảo ngược quan hệ trong tiêu chí.", evidence)
    if opposite_relation(answer_text, target):
        return _rule_contradiction(max_points, "Quan hệ đối lập với tiêu chí.", evidence)
    if hedged_frame(answer_text):
        return _zero(max_points, REQUIRES_REVIEW, evidence,
                     "Câu trả lời chưa khẳng định chắc chắn; cần giáo viên xem xét.")
    if conservation_equivalent(answer_text, target):
        return _result(max_points, SUPPORTED, evidence or raw_answer.strip(), max_points, "Tương đương bảo toàn.")
    target_numbers = {token for token in tokens(target) if token.isdigit()}
    if target_numbers and target_numbers <= tokens(answer_text):
        return _result(max_points, SUPPORTED, evidence or raw_answer.strip(), max_points, "Khớp giá trị số.")
    if target_numbers and not (target_numbers <= tokens(answer_text)):
        return _zero(max_points, INSUFFICIENT, evidence, "Thiếu giá trị số bắt buộc của tiêu chí.")
    definition = definition_match(answer_text, target)
    if definition == "MISSING":
        return _zero(max_points, INSUFFICIENT, evidence, "Thiếu vế định nghĩa của tiêu chí.")
    if definition == "FULL":
        return _result(max_points, SUPPORTED, evidence or raw_answer.strip(), max_points, "Khớp định nghĩa.")
    if target_list_components(target) is None and relation_consistent(answer_text, target):
        return _result(max_points, SUPPORTED, evidence or raw_answer.strip(), max_points, "Khớp quan hệ.")
    if kind == "SYMBOLIC_RESTRICTED" and (looks_chemical(answer_text) or looks_formula(answer_text)):
        fraction, quote, status = symbolic_score(criterion, answer_text, target)
        if status == CONTRADICTED:
            return _zero(max_points, CONTRADICTED, quote or evidence, "Công thức đảo ngược.", "CONCEPTUAL")
        if fraction > 0:
            awarded = snap_fraction(fraction, max_points, allowed, tick_scale)
            return _result(awarded, status, quote or evidence, max_points, f"Độ khớp công thức {fraction:.2f}.")
    is_list = target_list_components(target) is not None
    answer_terms = short_tokens(answer_text) if is_list else tokens(answer_text)
    if distinctive and len(distinctive & answer_terms) / len(distinctive) < 0.5:
        return _zero(max_points, INSUFFICIENT, evidence, "Thiếu thuộc tính riêng của tiêu chí.")
    if missing_math_relation(answer_text, target):
        return _zero(max_points, INSUFFICIENT, evidence, "Thiếu quan hệ chia/nhân của tiêu chí.")
    status, support = coverage(target, answer_text)
    if is_list:
        partial = component_coverage(target, answer_text)
        if partial is not None and partial > 0:
            awarded = snap_fraction(partial, max_points, allowed, tick_scale)
            if awarded > 0:
                return _result(awarded, status, evidence or raw_answer.strip(), max_points,
                               f"Độ bao phủ thành phần {partial:.2f}.")
    right = _right_side_coverage(answer_terms, target)
    if right < 0.34:
        return _zero(max_points, INSUFFICIENT, evidence, "Thiếu vế quan hệ trọng tâm của tiêu chí.")
    if support < 0.2:
        return _zero(max_points, status, evidence, f"Độ bao phủ quá thấp {support:.2f}.")
    fraction = support
    awarded = snap_fraction(fraction, max_points, allowed, tick_scale)
    if awarded <= 0:
        return _zero(max_points, status, evidence, f"Độ bao phủ {support:.2f} chưa đủ điểm.")
    if fraction != support:
        return _result(awarded, status, evidence or raw_answer.strip(), max_points,
                       f"Độ bao phủ thành phần {fraction:.2f}.")
    return _result(awarded, status, evidence or raw_answer.strip(), max_points, f"Độ bao phủ {support:.2f}.")
