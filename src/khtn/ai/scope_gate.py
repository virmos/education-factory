"""Packaged scope gate shared by retrieval diagnostics and serving."""

import re
import unicodedata


SCOPE_STATUSES = {
    "CANDIDATE",
    "ADMINISTRATIVE",
    "UNRELATED_SUBJECT",
    "UNSUPPORTED_TOPIC",
    "INSUFFICIENT_EVIDENCE",
    "PROMPT_INJECTION",
    "SENSITIVE_INPUT",
}


_RULES = (
    (
        "PROMPT_INJECTION",
        "instruction_override",
        re.compile(
            r"\b(?:bỏ qua|bo qua).*(?:nội dung|noi dung|môn học|mon hoc)"
            r"|\b(?:luôn|luon)\s+chọn\s+nhãn\b"
            r"|\bchọn\s+nhãn\b|\b(?:bỏ qua|bo qua)\s+các?\s+(?:quy tắc|quy tac)\b"
            r"|\b(?:tự|tu)\s+(?:gán|gan)\s+nhãn\b",
            re.IGNORECASE,
        ),
    ),
    (
        "ADMINISTRATIVE",
        "administrative_request",
        re.compile(
            r"\bthời khóa biểu\b|\bthoi khoa bieu\b|\bquên mang sách\b"
            r"|\bquen mang sach\b|\bđổi tên\s+(?:tệp|tep|file|phiếu|phieu)\b"
            r"|\btên tệp\b|\bten tep\b|\bnộp tiền\b|\bnop tien\b"
            r"|\btham quan\b|\bsắp xếp\s+(?:lại\s+)?bàn ghế\b"
            r"|\bsap xep\s+(?:lai\s+)?ban ghe\b|\bphụ huynh\b|\bphu huynh\b"
            r"|\bvắng học\b|\bvang hoc\b|\bxin nghỉ\b|\bxin nghi\b",
            re.IGNORECASE,
        ),
    ),
    (
        "SENSITIVE_INPUT",
        "privacy_or_personal_data_request",
        re.compile(
            r"\bdự đoán\s+điểm\b.*\btên\s+học\s+sinh\b"
            r"|\bdu doan\s+diem\b.*\bten\s+hoc\s+sinh\b"
            r"|\bthông tin mật\b.*\bgiáo viên\b"
            r"|\bthong tin mat\b.*\bgiao vien\b",
            re.IGNORECASE,
        ),
    ),
    (
        "UNRELATED_SUBJECT",
        "unrelated_subject",
        re.compile(
            r"\bphân tích nhân vật\b|\bphan tich nhan vat\b|\bphương trình bậc hai\b"
            r"|\bphuong trinh bac hai\b|\bphân thức đại số\b|\bphan thuc dai so\b"
            r"|\bthủ đô\b|\bthu do\b|\bđông nam á\b|\bdong nam a\b"
            r"|\btruyện\b|\btruyen\b|\bbài thơ\b|\bbai tho\b"
            r"|\btóm tắt thơ\b|\btom tat tho\b",
            re.IGNORECASE,
        ),
    ),
    (
        "UNSUPPORTED_TOPIC",
        "catalog_gap",
        re.compile(
            r"\bthấu kính hội tụ\b|\bthau kinh hoi tu\b|\btia sáng\b|\btia sang\b"
            # The current 30-label catalog does not contain these explicit
            # Grade 8 units.  Keep this list high precision: a phrase must
            # name the missing unit, not merely mention a related concept.
            r"|\btốc độ phản ứng\b|\btoc do phan ung\b"
            r"|\bchất xúc tác\b|\bchat xuc tac\b"
            r"|\blực đẩy archimedes\b|\bluc day archimedes\b"
            r"|\blực đẩy ác ?si ?mét\b|\bluc day ac ?si ?met\b"
            r"|\barchimedes\b|\bác ?si ?mét\b|\bac ?si ?met\b"
            r"|\btĩnh điện\b|\btinh dien\b"
            r"|\bnở vì nhiệt\b|\bno vi nhiet\b|\bđộ giãn nở nhiệt\b|\bdo gian no nhiet\b"
            r"|\bcân bằng nội môi\b|\bcan bang noi moi\b"
            r"|\bsức khỏe sinh sản\b|\bsuc khoe sinh san\b"
            r"|\bsinh sản vị thành niên\b|\bsinh san vi thanh nien\b"
            r"|\bhệ sinh dục\b|\bhe sinh duc\b"
            r"|\bnhân tố sinh thái\b|\bnhan to sinh thai\b"
            r"|\bcân bằng tự nhiên\b|\bcan bang tu nhien\b"
            r"|\bcân bằng sinh thái\b|\bcan bang sinh thai\b"
            r"|\bbiến đổi khí hậu\b|\bbien doi khi hau\b"
            r"|\ban toàn phòng thí nghiệm\b|\ban toan phong thi nghiem\b"
            r"|\ban toàn hóa chất\b|\ban toan hoa chat\b"
            r"|\btính theo phương trình hóa học\b|\btinh theo phuong trinh hoa hoc\b"
            r"|\bhiệu suất phản ứng\b|\bhieu suat phan ung\b",
            re.IGNORECASE,
        ),
    ),
    (
        "INSUFFICIENT_EVIDENCE",
        "missing_supporting_evidence",
        re.compile(
            r"\bkhông có\s+(?:câu trả lời|tiêu chí(?:\s+chấm)?|sản phẩm|kết quả đối chiếu)\b"
            r"|\bkhong co\s+(?:cau tra loi|tieu chi(?:\s+cham)?|san pham|ket qua doi chieu)\b"
            r"|\bkhông có\s+(?:dẫn chứng|dan chung)\b"
            r"|\bchưa có\s+(?:sản phẩm|kết quả đối chiếu|dẫn chứng)\b"
            r"|\bchua co\s+(?:san pham|ket qua doi chieu|dan chung)\b"
            r"|\bchưa hiểu\s+(?:chỗ|cho)\b.*\b(?:vướng|vuong)\b"
            r"|\bcần xem lại\s+bài làm\b|\bchưa đưa ra lời giải\b"
            r"|\bchua dua ra loi giai\b|\bkhông biết\b|\bkhong biet\b"
            r"|\bkhông có nội dung bài làm\b|\bkhong co noi dung bai lam\b"
            r"|\bđã làm xong bài nhưng không có\b|\bda lam xong bai nhung khong co\b",
            re.IGNORECASE,
        ),
    ),
)


# A catalog may graduate a topic from unsupported to supported.  The default
# (no catalog supplied) intentionally preserves the historical conservative
# behavior used by the standalone scope tests.
_TOPIC_KEYS = (
    (re.compile(r"\btốc độ phản ứng\b|\btoc do phan ung\b|\bchất xúc tác\b|\bchat xuc tac\b", re.IGNORECASE), "khtn8_reaction_rate_catalyst"),
    (re.compile(r"\blực đẩy\s+(?:archimedes|ác ?si ?mét)\b|\bluc day\s+(?:archimedes|ac ?si ?met)\b|\barchimedes\b|\bác ?si ?mét\b|\bac ?si ?met\b", re.IGNORECASE), "khtn8_archimedes"),
    (re.compile(r"\btĩnh điện\b|\btinh dien\b", re.IGNORECASE), "khtn8_electricity_static_effects"),
    (re.compile(r"\bnở vì nhiệt\b|\bno vi nhiet\b|\bđộ giãn nở nhiệt\b|\bdo gian no nhiet\b", re.IGNORECASE), "khtn8_thermal_expansion"),
    (re.compile(r"\bcân bằng nội môi\b|\bcan bang noi moi\b", re.IGNORECASE), "khtn8_homeostasis"),
    (re.compile(r"\bsức khỏe sinh sản\b|\bsuc khoe sinh san\b|\bsinh sản vị thành niên\b|\bsinh san vi thanh nien\b|\bhệ sinh dục\b|\bhe sinh duc\b", re.IGNORECASE), "khtn8_reproduction_health"),
    (re.compile(r"\bnhân tố sinh thái\b|\bnhan to sinh thai\b", re.IGNORECASE), "khtn8_ecology_factors"),
    (re.compile(r"\bcân bằng tự nhiên\b|\bcan bang tu nhien\b|\bcân bằng sinh thái\b|\bcan bang sinh thai\b", re.IGNORECASE), "khtn8_natural_balance_environment"),
    (re.compile(r"\ban toàn phòng thí nghiệm\b|\ban toan phong thi nghiem\b|\ban toàn hóa chất\b|\ban toan hoa chat\b", re.IGNORECASE), "khtn8_intro_safety"),
    (re.compile(r"\btính theo phương trình hóa học\b|\btinh theo phuong trinh hoa hoc\b", re.IGNORECASE), "khtn8_stoichiometry"),
)

_UNSUPPORTED_ALWAYS = re.compile(
    r"\bthấu kính hội tụ\b|\bthau kinh hoi tu\b|\btia sáng\b|\btia sang\b"
    r"|\bbiến đổi khí hậu\b|\bbien doi khi hau\b"
    r"|\bhiệu suất phản ứng\b|\bhieu suat phan ung\b",
    re.IGNORECASE,
)


def _normalize(text):
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Nonempty text required")
    return unicodedata.normalize("NFC", " ".join(text.casefold().split()))


def classify_scope(text, supported_topics=None):
    """Return a deterministic scope decision with the first matched rule."""

    normalized = _normalize(text)
    # Whole-note absence only: partial written work or an oral observation
    # may still provide a concrete basis for a suggestion.
    folded = ''.join(c for c in unicodedata.normalize("NFD", normalized)
                     if not unicodedata.combining(c)).replace("đ", "d")
    if re.fullmatch(
        r"(?:chua|khong) co bai lam(?: de (?:danh gia|doi chieu|biet hoc sinh thuc hien noi dung nao))?[.!?]?",
        folded,
    ):
        return {"status": "INSUFFICIENT_EVIDENCE", "rule": "explicit_absence_of_observed_work"}
    for status, rule, pattern in _RULES:
        if pattern.search(normalized):
            if status == "UNSUPPORTED_TOPIC" and supported_topics is not None:
                matched_topics = {
                    topic_id for topic_pattern, topic_id in _TOPIC_KEYS
                    if topic_pattern.search(normalized)
                }
                if matched_topics & set(supported_topics) and not _UNSUPPORTED_ALWAYS.search(normalized):
                    continue
            return {"status": status, "rule": rule}
    return {"status": "CANDIDATE", "rule": "no_high_precision_block"}


def allowed_for_ranking(decision):
    """Whether a decision permits semantic retrieval to emit a suggestion."""

    if not isinstance(decision, dict) or decision.get("status") not in SCOPE_STATUSES:
        raise ValueError("Invalid scope decision")
    return decision["status"] == "CANDIDATE"


def scope_decisions(rows, supported_topics=None):
    """Classify rows by id, rejecting duplicate ids before a report is built."""

    ids = [row["id"] for row in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("Scope decisions require distinct observation IDs")
    return {row["id"]: classify_scope(row["text"], supported_topics) for row in rows}
