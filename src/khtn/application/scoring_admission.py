"""Shared admission and frozen policy for explicit and automatic proposals."""

from khtn.application.scoring_packets import freeze_packet
from khtn.application.scoring_worker import enqueue_proposal
from khtn.domain.errors import require


def admit_configuration(settings):
    require(settings.assessment_proposal_scoring_enabled, "SCORING_PROPOSALS_DISABLED",
            "Tính năng đề xuất chấm điểm chưa được bật.", 403)
    require(settings.assessment_model_scoring_enabled and settings.library_provider_url,
            "PROVIDER_UNAVAILABLE", "Chưa có mô hình chấm điểm khả dụng.", 503)
    require(settings.library_provider_protocol == "custom", "SCORING_PROTOCOL_UNSUPPORTED",
            "Giao thức mô hình chưa được hỗ trợ.", 422)


def schedule_proposal(c, actor, submission_id, settings):
    admit_configuration(settings)
    packet = freeze_packet(c, actor, submission_id, {
        "model_id": settings.library_provider_model,
        "model_version": settings.library_provider_model,
        "prompt_version": "criterion-request-v1",
        "policy_version": "criterion-policy-v1",
        "schema_version": "criterion-proposal-v1",
        "temperature": 0.0,
    })
    job = enqueue_proposal(c, actor, packet["id"])
    return {"run_id": job["id"], "state": job["state"], "packet_sha256": packet["packet_sha256"]}
