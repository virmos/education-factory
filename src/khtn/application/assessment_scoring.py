"""External scoring provider adapter for the assessment subsystem."""
import json

from khtn.application.llm_boundary import ScoringRequest, exchange
from khtn.domain.errors import DomainError
from khtn.domain.scoring_contract import PROVENANCE_MODEL, PROVENANCE_RULE
from khtn.domain.semantic_evaluator import deterministic_infer

PROVIDER_KIND = "SCORING"
PERSISTED_DETERMINISTIC_KINDS = {"HUMAN_ONLY", "EXACT_MATCH", "NUMERIC_WITH_UNIT", "SYMBOLIC_RESTRICTED"}


def provider_infer(settings, question, rubric, answer):
    if not settings.assessment_model_scoring_enabled:
        raise DomainError("SCORING_MODEL_DISABLED",
                          "Chấm điểm bằng mô hình đang tắt theo cấu hình an toàn.", 403)
    if not settings.library_provider_url:
        raise DomainError("PROVIDER_UNAVAILABLE", "Chưa cấu hình nhà cung cấp chấm điểm.", 503)
    from khtn.domain.semantic_evaluator import build_scoring_prompt

    prompt = build_scoring_prompt(question, rubric, answer)
    request = ScoringRequest(
        model=settings.library_provider_model,
        operation=PROVIDER_KIND,
        messages=[{"role": "system", "content": prompt["system"]},
                  {"role": "user", "content": prompt["user"]}],
    )
    reply = exchange(request, settings)
    if reply.outcome == "UNAVAILABLE":
        raise DomainError("PROVIDER_UNAVAILABLE", "Nhà cung cấp chấm điểm đang bận.", 503)
    if reply.outcome == "TIMEOUT":
        raise DomainError("PROVIDER_UNAVAILABLE", "Không kết nối được nhà cung cấp chấm điểm.", 503)
    if reply.outcome == "REFUSED":
        raise DomainError("PROVIDER_REJECTED", "Nhà cung cấp chấm điểm từ chối yêu cầu.", 422)
    if reply.succeeded:
        body = reply.body
        content = body["choices"][0]["message"]["content"] if "choices" in body else body.get("output_text", "")
        content = content.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        try:
            return json.loads(content)
        except (ValueError, TypeError) as exc:
            raise DomainError("PROVIDER_INVALID_OUTPUT", "Kết quả chấm không hợp lệ.", 422) from exc
    raise DomainError("PROVIDER_INVALID_OUTPUT", "Kết quả chấm không hợp lệ.", 422)


def default_infer(settings):
    if getattr(settings, "assessment_semantic_scoring_enabled", False):
        from ml.scoring_model import load_scoring_model

        scorer = load_scoring_model(settings=settings,
                                    device=getattr(settings, "assessment_semantic_scoring_device", "cpu"))
        if scorer is not None:
            return scorer.infer
    if settings.mode == "synthetic" or not settings.library_provider_url \
            or not settings.assessment_model_scoring_enabled:
        return deterministic_infer
    return lambda question, rubric, answer: provider_infer(settings, question, rubric, answer)


def persisted_evaluator_kinds(rubric):
    criteria = (rubric or {}).get("criteria") if isinstance(rubric, dict) else None
    if not isinstance(criteria, list):
        return set()
    return {str(item.get("evaluator_kind") or "").upper() for item in criteria if isinstance(item, dict)}


def rubric_pins_deterministic(rubric):
    return bool(persisted_evaluator_kinds(rubric) & PERSISTED_DETERMINISTIC_KINDS)


def scoring_dispatch(settings, infer=None, rubric=None):
    if persisted_evaluator_kinds(rubric) & {'SEMANTIC_RUBRIC', 'HYBRID_COMPONENTS'}:
        def proposal_required(question, rubric, answer):
            raise DomainError('SCORING_PROPOSAL_ROUTE_REQUIRED',
                              'Tiêu chí cần luồng đề xuất mới và giáo viên xem xét.', 422)
        return proposal_required, PROVENANCE_RULE
    if infer is not None:
        return infer, PROVENANCE_RULE
    if getattr(settings, "assessment_semantic_scoring_enabled", False):
        from ml.scoring_model import load_scoring_model

        scorer = load_scoring_model(settings=settings,
                                    device=getattr(settings, "assessment_semantic_scoring_device", "cpu"))
        if scorer is not None:
            return scorer.infer, PROVENANCE_MODEL
    if rubric is not None and rubric_pins_deterministic(rubric):
        return deterministic_infer, PROVENANCE_RULE
    if settings.mode != "synthetic" and settings.assessment_model_scoring_enabled \
            and settings.library_provider_url:
        return (lambda question, rubric, answer: provider_infer(settings, question, rubric, answer)), PROVENANCE_MODEL
    return deterministic_infer, PROVENANCE_RULE
