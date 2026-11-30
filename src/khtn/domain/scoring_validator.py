"""Mathematical and schema validation for semantic scoring output."""
from decimal import Decimal, InvalidOperation

from .errors import DomainError, require
from .scoring_contract import (
    CONTRADICTED,
    ERROR_KINDS,
    INSUFFICIENT,
    PROPOSAL_STATUSES,
    REQUIRES_REVIEW,
    SUPPORTED,
    find_anchor,
    validate_anchor,
)


def _decimal(value, field):
    require(isinstance(value, (int, float, Decimal)) and not isinstance(value, bool), "SCORING_SCHEMA",
            "Điểm chấm không phải là số hợp lệ.", 409, [{"field": field, "code": "number"}])
    try:
        parsed = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise DomainError("SCORING_SCHEMA", "Điểm chấm không hợp lệ.", 409, [{"field": field, "code": "number"}])
    require(parsed.is_finite(), "SCORING_SCHEMA", "Điểm chấm phải là số hữu hạn.", 422,
            [{"field": field, "code": "finite"}])
    return parsed


def _anchor(item, index, answer, answer_sha256):
    quote = item.get("evidence_quote")
    if not quote or not quote.strip():
        return None
    require(answer is not None, "SCORING_ANCHOR", "Cần bài làm để kiểm tra trích dẫn.", 422,
            [{"field": f"criteria_scores.{index}.evidence_quote", "code": "answer_required"}])
    start, end = item.get("evidence_start"), item.get("evidence_end")
    if start is not None or end is not None:
        return validate_anchor(answer, quote, start, end, answer_sha256)
    anchor = find_anchor(answer, quote)
    require(anchor is not None, "SCORING_ANCHOR", "Trích dẫn không tồn tại trong bài làm.", 422,
            [{"field": f"criteria_scores.{index}.evidence_quote", "code": "not_found"}])
    return anchor


def validate_scoring_output(raw, rubric, answer=None, answer_sha256=None, answer_revision=None,
                            expected_answer_revision=None):
    require(answer_revision is None or expected_answer_revision is None
            or str(answer_revision) == str(expected_answer_revision), "SCORING_ANCHOR",
            "Phiên bản bài làm không khớp.", 422, [{"field": "answer_revision", "code": "mismatch"}])
    require(isinstance(raw, dict), "SCORING_SCHEMA", "Kết quả chấm không đúng cấu trúc.", 409,
            [{"field": "result", "code": "object"}])
    criteria = rubric.get("criteria") if isinstance(rubric, dict) else None
    require(isinstance(criteria, list) and criteria, "SCORING_SCHEMA", "Thiếu tiêu chí chấm đã chốt.", 409)
    expected = {item["id"]: Decimal(str(item["max_points"])) for item in criteria}
    items = raw.get("criteria_scores")
    require(isinstance(items, list) and len(items) == len(expected), "SCORING_SCHEMA",
            "Kết quả chấm thiếu hoặc thừa tiêu chí.", 409, [{"field": "criteria_scores", "code": "coverage"}])
    seen = {}
    total = Decimal("0")
    normalized = []
    for index, item in enumerate(items):
        field = f"criteria_scores.{index}"
        require(isinstance(item, dict), "SCORING_SCHEMA", "Mục điểm không hợp lệ.", 409,
                [{"field": field, "code": "object"}])
        cid = item.get("criterion_id")
        require(isinstance(cid, str) and cid in expected, "SCORING_SCHEMA", "Tiêu chí chấm không khớp rubric.", 409,
                [{"field": f"{field}.criterion_id", "code": "unknown"}])
        require(cid not in seen, "SCORING_SCHEMA", "Tiêu chí chấm bị lặp.", 409,
                [{"field": f"{field}.criterion_id", "code": "duplicate"}])
        max_points = _decimal(item.get("max_points"), f"{field}.max_points")
        require(max_points == expected[cid], "SCORING_SCHEMA", "Điểm tối đa không khớp rubric đã chốt.", 409,
                [{"field": f"{field}.max_points", "code": "mismatch"}])
        awarded = _decimal(item.get("awarded_points"), f"{field}.awarded_points")
        require(Decimal("0") <= awarded <= max_points, "SCORING_BOUNDS",
                "Điểm chấm vượt quá khoảng cho phép.", 409, [{"field": f"{field}.awarded_points", "code": "range"}])
        reasoning = item.get("reasoning")
        evidence = item.get("evidence_quote")
        require(isinstance(reasoning, str) and reasoning.strip(), "SCORING_SCHEMA", "Thiếu lý giải chấm điểm.", 409,
                [{"field": f"{field}.reasoning", "code": "required"}])
        require(isinstance(evidence, str), "SCORING_SCHEMA", "Trích dẫn minh chứng không hợp lệ.", 409,
                [{"field": f"{field}.evidence_quote", "code": "string"}])
        abstained=item.get('abstained',False)
        require(type(abstained) is bool, 'SCORING_SCHEMA', 'Trạng thái chưa chấm không hợp lệ.', 422)
        require((not isinstance(answer, str) or not answer.strip()) or abstained or bool(evidence.strip()),
                "SCORING_EVIDENCE", "Điểm số phải kèm trích dẫn minh chứng.", 422,
                [{"field": f"{field}.evidence_quote", "code": "required"}])
        error_kind = item.get("error_kind")
        require(error_kind is None or error_kind in ERROR_KINDS, "SCORING_ERROR_KIND",
                "Nhãn lỗi chấm điểm không được hỗ trợ.", 422,
                [{"field": f"{field}.error_kind", "code": "enum"}])
        if error_kind is None and awarded < max_points:
            error_kind = "UNCLASSIFIED"
        if abstained:
            require(awarded==0 and item.get('authoritative',False) is False
                    and item.get('proposed_ticks') is None
                    and isinstance(item.get('abstention_reason'),str) and bool(item['abstention_reason'].strip()),
                    'SCORING_SCHEMA','Chưa chấm phải có lý do và không được có điểm xác nhận.',422)
        anchor = _anchor(item, index, answer, answer_sha256)
        status = item.get("status") if item.get("status") in PROPOSAL_STATUSES else (
            SUPPORTED if awarded == max_points else REQUIRES_REVIEW if awarded > 0 else INSUFFICIENT)
        component_score=item.get('component_score')
        definition=next(row for row in criteria if row['id']==cid)
        if 'components' in definition and not abstained:
            from ml.ordinal_calibration import component_ticks
            try:
                computed=component_ticks(definition,component_score['supported_component_ids'],
                    tick_scale=rubric.get('tick_scale',100),return_details=True)
                valid=component_score==computed and awarded==Decimal(computed['snapped_ticks'])/rubric.get('tick_scale',100)
            except (ValueError,KeyError,TypeError):
                valid=False
            require(valid,'SCORING_SCHEMA','Điểm thành phần không khớp rubric.',422)
        seen[cid] = awarded
        total += awarded
        normalized.append({"criterion_id": cid, "awarded_points": float(awarded), "max_points": float(max_points),
                           "tick_scale": definition.get('tick_scale') or rubric.get('tick_scale') or 100,
                           "reasoning": reasoning, "evidence_quote": evidence, "evidence_anchor": anchor,
                           "error_kind": error_kind,
                           "status": status, "proposed_ticks": item.get("proposed_ticks"),
                           "authoritative": bool(item.get("authoritative", False)),
                           "abstained":abstained,"abstention_reason":item.get("abstention_reason"),
                           "component_score":component_score})
    require(set(seen) == set(expected), "SCORING_SCHEMA", "Kết quả chấm thiếu tiêu chí.", 409,
            [{"field": "criteria_scores", "code": "coverage"}])
    declared = _decimal(raw.get("total_score"), "total_score")
    require(declared == total, "SCORING_SUM", "Tổng điểm không khớp tổng các tiêu chí.", 409,
            [{"field": "total_score", "code": "sum"}])
    confidence = _decimal(raw.get("confidence_score"), "confidence_score")
    require(Decimal("0") <= confidence <= Decimal("1"), "SCORING_SCHEMA", "Độ tin cậy ngoài khoảng.", 409,
            [{"field": "confidence_score", "code": "range"}])
    confidence_kind=raw.get('confidence_kind','legacy_unspecified')
    confidence_calibrated=raw.get('confidence_calibrated',False)
    require(confidence_kind in ('diagnostic_not_probability','legacy_unspecified')
            and confidence_calibrated is False,'SCORING_SCHEMA','Chưa có hiệu chuẩn xác suất.',422)
    feedback = raw.get("feedback_text")
    require(isinstance(feedback, str) and feedback.strip(), "SCORING_SCHEMA", "Thiếu nhận xét cho học sinh.", 409,
            [{"field": "feedback_text", "code": "required"}])
    misconceptions = raw.get("detected_misconceptions", [])
    require(isinstance(misconceptions, list) and all(isinstance(x, str) for x in misconceptions), "SCORING_SCHEMA",
            "Danh sách lỗi sai không hợp lệ.", 409, [{"field": "detected_misconceptions", "code": "list"}])
    max_score = sum(expected.values())
    semantic_state = CONTRADICTED if any(item["status"] == CONTRADICTED for item in normalized) else "REVIEWABLE"
    return {"total_score": float(total), "max_score": float(max_score), "criteria_scores": normalized,
            "detected_misconceptions": misconceptions, "feedback_text": feedback,
            "confidence_score": float(confidence), "answer_revision": answer_revision,
            "confidence_kind":confidence_kind,"confidence_calibrated":confidence_calibrated,
            "semantic_state": semantic_state}
