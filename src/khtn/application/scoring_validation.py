"""Replay stored attempts into versioned, immutable, non-authoritative drafts."""

from decimal import Decimal

from psycopg.types.json import Jsonb

from khtn.application.llm_boundary import strict_json as _strict_json
from khtn.application.scoring_packets import _authorized_packet, _digest
from khtn.domain.assessment_common import as_uuid
from khtn.domain.errors import DomainError, require
from khtn.domain.scoring_proposals import compose_proposals
from khtn.domain.scoring_quality import propose_criterion

VALIDATOR_VERSION = "criterion-validation-v1"


def _exact_port(packet, refs):
    def evaluate(criterion, answer):
        scale = packet["rubric"]["tick_scale"]
        definition = dict(criterion, max_points=criterion["maximum_ticks"] / scale)
        # API optional fields serialize to null. The exact evaluator's absent
        # tolerances mean zero; preserve the frozen packet and adapt only this
        # execution copy to that established contract.
        for field in ("abs_tolerance", "rel_tolerance"):
            if definition.get(field) is None:
                definition.pop(field, None)
        proposal = propose_criterion(definition, answer, packet["question"], tick_scale=scale)
        require(
            proposal["status"] in {"SUPPORTED", "CONTRADICTED", "INSUFFICIENT"},
            "EXACT_RESULT_UNRESOLVED",
            "Tiêu chí cần giáo viên xem xét.",
            422,
        )
        ticks = Decimal(str(proposal["awarded_points"])) * scale
        require(
            ticks == ticks.to_integral_value(), "EXACT_RESULT_INVALID", "Điểm không khớp đơn vị tick.", 422
        )
        quote = proposal.get("evidence_quote")
        require(
            isinstance(quote, str) and bool(quote) and quote in answer,
            "EVIDENCE_ANCHOR_INVALID",
            "Không có minh chứng chính xác.",
            422,
        )
        start = answer.index(quote)
        matched = [
            ref_id
            for ref_id, ref in refs.items()
            if ref["kind"] == "ANSWER_SPAN" and ref["start"] <= start and ref["end"] >= start + len(quote)
        ]
        require(bool(matched), "EVIDENCE_ANCHOR_INVALID", "Minh chứng nằm ngoài gói đã chốt.", 422)
        return {"ticks": int(ticks), "evidence_ref_ids": [matched[0]]}

    return evaluate


def validate_attempt(c, actor, attempt_id):
    attempt_id = as_uuid(attempt_id)
    c.execute(
        "SELECT pg_advisory_xact_lock(hashtextextended(%s, 9011))",
        (str(actor.tenant_id) + ":" + str(attempt_id),),
    )
    stored = c.execute(
        """SELECT a.packet_id,r.* FROM ai_scoring_attempts a
        JOIN ai_scoring_attempt_results r ON r.tenant_id=a.tenant_id AND r.attempt_id=a.id
        WHERE a.tenant_id=%s AND a.id=%s""",
        (actor.tenant_id, attempt_id),
    ).fetchone()
    require(stored is not None, "SCORING_RESULT_PENDING", "Chưa có kết quả lượt chấm.", 409)
    record = _authorized_packet(c, actor, stored["packet_id"], "instruct")
    require(
        _digest(stored["response"]) == stored["response_sha256"],
        "SCORING_RESPONSE_CHANGED",
        "Kết quả mô hình không khớp bản đã lưu.",
        409,
    )
    previous = c.execute(
        """SELECT * FROM ai_scoring_validations
        WHERE tenant_id=%s AND attempt_id=%s AND validator_version=%s""",
        (actor.tenant_id, attempt_id, VALIDATOR_VERSION),
    ).fetchone()
    if previous:
        require(
            previous["packet_sha256"] == record["packet_sha256"]
            and previous["response_sha256"] == stored["response_sha256"]
            and previous["composition_sha256"] == _digest(previous["composition"]),
            "SCORING_VALIDATION_CHANGED",
            "Bản kiểm tra không khớp dữ liệu.",
            409,
        )
        return {
            "attempt_id": str(attempt_id),
            "validator_version": VALIDATOR_VERSION,
            "composition": previous["composition"],
            "composition_sha256": previous["composition_sha256"],
        }
    proposals, failure = [], None
    if stored["outcome"] == "SUCCESS":
        try:
            content = _strict_json(stored["response"]["choices"][0]["message"]["content"])
            require(
                isinstance(content, dict)
                and set(content) == {"proposals"}
                and isinstance(content["proposals"], list)
                and len(content["proposals"]) <= 64,
                "PROPOSAL_SCHEMA_INVALID",
                "Kết quả sai cấu trúc.",
                422,
            )
            proposals = content["proposals"]
        except (KeyError, IndexError, TypeError, ValueError, DomainError):
            failure = "PROPOSAL_SCHEMA_INVALID"
    else:
        failure = "PROVIDER_" + stored["outcome"]
    packet = record["packet"]
    refs = dict(packet["evidence_refs"])
    composition = compose_proposals(
        packet["rubric"], proposals, packet["answer"], refs, exact_evaluator=_exact_port(packet, refs)
    )
    if failure:
        composition["provider_failure"] = failure
    composition["evidence_refs"] = refs
    digest = _digest(composition)
    c.execute(
        """INSERT INTO ai_scoring_validations(tenant_id,attempt_id,validator_version,packet_sha256,
        response_sha256,composition_sha256,composition) VALUES(%s,%s,%s,%s,%s,%s,%s)""",
        (
            actor.tenant_id,
            attempt_id,
            VALIDATOR_VERSION,
            record["packet_sha256"],
            stored["response_sha256"],
            digest,
            Jsonb(composition),
        ),
    )
    return {
        "attempt_id": str(attempt_id),
        "validator_version": VALIDATOR_VERSION,
        "composition": composition,
        "composition_sha256": digest,
    }
