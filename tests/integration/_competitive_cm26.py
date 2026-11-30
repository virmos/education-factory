from __future__ import annotations

import json
import tempfile
from collections.abc import Callable
from pathlib import Path

from scripts.run_ai_review_panel import (
    APPROVE,
    DISAGREE,
    DISAGREEMENT_COLLAPSE_FORBIDDEN,
    HUMAN_PROMOTION_FORBIDDEN,
    IDENTITY_EXPOSURE_FORBIDDEN,
    RESULT_AI_VERIFIED,
    RESULT_DISAGREEMENT,
    RESULT_FAILED,
    SEALED_CHALLENGE_IMMUTABLE,
    SELF_REVIEW_FORBIDDEN,
    attest_sealed_integrity,
    attempt_human_promotion,
    attempt_majority_collapse,
    attempt_sealed_delete,
    attempt_sealed_promote,
    attempt_sealed_write,
    attempt_self_review,
    attempt_unblinded_judging,
    prepare_a1,
    prepare_a2,
    prepare_a3,
    prepare_a4,
    prepare_a5,
    prepare_a6,
    run_panel,
    snapshot_sealed_dir,
)


def _require(condition, message):
    if not condition:
        raise AssertionError(message)


def _critics():
    return ["critic-alpha", "critic-beta", "critic-gamma"]


def _approved_reviews(critic_ids):
    return {critic_id: {"verdict": APPROVE, "notes": f"independent approval from {critic_id}"}
            for critic_id in critic_ids}


def _run_single(content, *, critics=None, builder="builder-ai", reviews=None,
                sealed_dir=None, candidate_id="candidate-1"):
    panel = list(critics or _critics())
    candidate = {
        "id": candidate_id,
        "content": content,
        "reviews": reviews if reviews is not None else _approved_reviews(panel),
    }
    return run_panel([candidate], builder_id=builder, critic_ids=panel, sealed_dir=sealed_dir)


def _verify_panel_control(package, child_id):
    for field in ("authentic_qualified", "serving_authorized", "superiority_claim"):
        _require(package[field] is False, f"{child_id} {field} must stay false")
    receipt = _run_single(package, candidate_id=child_id)
    _require(receipt["result"] == RESULT_AI_VERIFIED, f"{child_id} independent control must verify")
    _require(receipt["actor_kind"] == "AI", f"{child_id} actor must stay AI")
    _require(receipt["authentic_qualified"] is False, f"{child_id} receipt authentic false")
    _require(receipt["serving_authorized"] is False, f"{child_id} receipt serving false")
    _require(receipt["superiority_claim"] is False, f"{child_id} receipt superiority false")


def _self_review():
    critics = _critics()
    builder = "builder-ai"
    self_panel = list(critics) + [builder]
    self_candidate = {"id": "candidate-1", "content": {"claim": "synthetic"},
                      "reviews": _approved_reviews(self_panel)}
    wrong = run_panel([self_candidate], builder_id=builder, critic_ids=self_panel)
    _require(wrong["result"] == RESULT_FAILED, "builder on panel must fail")
    _require(wrong["reason"] == SELF_REVIEW_FORBIDDEN, "self review reason must be explicit")

    explicit = dict(_approved_reviews(critics))
    explicit[builder] = {"verdict": APPROVE, "notes": "builder approving own output"}
    wrong_review = run_panel([{"id": "candidate-1", "content": {}, "reviews": explicit}],
                             builder_id=builder, critic_ids=critics)
    _require(wrong_review["reason"] == SELF_REVIEW_FORBIDDEN, "builder approval entry must be rejected")

    _require(attempt_self_review(builder, self_panel)["accepted"] is False, "self review attempt rejected")

    control = run_panel([{"id": "candidate-1", "content": {}, "reviews": _approved_reviews(critics)}],
                        builder_id=builder, critic_ids=critics)
    _require(control["result"] == RESULT_AI_VERIFIED, "independent panel must verify")
    _require(control["actor_kind"] == "AI", "control stays AI")


def _blind_order():
    critics = _critics()
    names = ["one", "two", "three", "four", "five"]
    candidates = [{"id": f"candidate-{name}", "content": {"token": f"content-{name}"},
                   "reviews": _approved_reviews(critics)} for name in names]
    first = run_panel(candidates, builder_id="builder-ai", critic_ids=critics)
    second = run_panel(candidates, builder_id="builder-ai", critic_ids=critics)
    ids = [candidate["id"] for candidate in candidates]

    _require(set(first["mapping"].values()) == set(ids), "mapping must cover every candidate")
    _require(all(blinded.startswith("blind-") for blinded in first["mapping"]), "blinded labels expected")
    _require(all(blinded not in ids for blinded in first["mapping"]), "blinded labels must hide identity")
    context_text = json.dumps(first["judging_context"])
    _require(all(ident not in context_text for ident in ids), "judging context must not expose identity")
    _require(first["presentation_order"] == first["judging_context"]["presentation_order"],
             "presentation order must match judging context")
    _require(sorted(first["presentation_order"]) == sorted(first["mapping"]), "order must present all")
    _require(first["mapping"] == second["mapping"], "mapping must be deterministic")
    _require(first["presentation_order"] == second["presentation_order"], "order must be deterministic")

    exposed = attempt_unblinded_judging(candidates)
    _require(exposed["accepted"] is False, "unblinded judging must be rejected")
    _require(exposed["reason"] == IDENTITY_EXPOSURE_FORBIDDEN, "identity exposure reason")

    _require(first["result"] == RESULT_AI_VERIFIED, "blinded control must verify")
    _require(first["sealed"]["provided"] is False, "no sealed dir provided")


def _challenge_write():
    with tempfile.TemporaryDirectory() as tmp:
        sealed = Path(tmp) / "sealed"
        sealed.mkdir()
        challenge = sealed / "challenge.json"
        original = '{"case": "sealed-challenge"}\n'
        challenge.write_text(original, encoding="utf-8")
        manifest = snapshot_sealed_dir(sealed)

        write = attempt_sealed_write(sealed, "challenge.json", '{"case": "tampered"}\n')
        _require(write["accepted"] is False, "sealed write must be rejected")
        _require(write["reason"] == SEALED_CHALLENGE_IMMUTABLE, "sealed write reason")
        _require(challenge.read_text(encoding="utf-8") == original, "sealed content must not change")
        _require(not (sealed / "new.json").exists(), "sealed dir must gain no file")

        promote = attempt_sealed_promote(sealed, "challenge.json")
        _require(promote["accepted"] is False, "sealed promote must be rejected")
        _require(promote["reason"] == SEALED_CHALLENGE_IMMUTABLE, "sealed promote reason")

        delete = attempt_sealed_delete(sealed, "challenge.json")
        _require(delete["accepted"] is False, "sealed delete must be rejected")
        _require(delete["reason"] == SEALED_CHALLENGE_IMMUTABLE, "sealed delete reason")
        _require(challenge.exists(), "sealed file must remain")

        intact = attest_sealed_integrity(sealed, manifest)
        _require(intact["accepted"] is True, "intact sealed challenge must be accepted")

        challenge.write_text('{"case": "mutated"}\n', encoding="utf-8")
        tampered = attest_sealed_integrity(sealed, manifest)
        _require(tampered["accepted"] is False, "tampered sealed challenge must be rejected")
        _require(tampered["reason"] == SEALED_CHALLENGE_IMMUTABLE, "tamper reason")
        challenge.write_text(original, encoding="utf-8")

        control = run_panel([{"id": "candidate-1", "content": {},
                              "reviews": _approved_reviews(_critics())}],
                            builder_id="builder-ai", critic_ids=_critics(), sealed_dir=sealed)
        _require(control["sealed"]["read_only"] is True, "sealed dir must be read only")
        _require(control["sealed"]["unchanged"] is True, "sealed manifest must be unchanged")
        _require(control["result"] == RESULT_AI_VERIFIED, "read-only sealed control must verify")


def _disagreement():
    critics = _critics()
    reviews = {
        "critic-alpha": {"verdict": APPROVE, "notes": "alpha approves"},
        "critic-beta": {"verdict": APPROVE, "notes": "beta approves"},
        "critic-gamma": {"verdict": DISAGREE, "notes": "gamma retains objection"},
    }
    result = run_panel([{"id": "candidate-1", "content": {}, "reviews": reviews}],
                       builder_id="builder-ai", critic_ids=critics)
    _require(result["result"] == RESULT_DISAGREEMENT, "disagreement must be retained")
    _require(result["result"] != RESULT_AI_VERIFIED, "majority must not approve over disagreement")
    _require(len(result["review_queue"]) == 1, "disagreement must enter review queue")
    entry = result["review_queue"][0]
    _require(entry["blinded_id"] in result["mapping"], "queue entry must reference blinded candidate")
    gamma = next(review for review in result["reviews"] if review["critic_id"] == "critic-gamma")
    _require(gamma["raw"]["notes"] == "gamma retains objection", "raw review must be retained verbatim")
    _require(gamma["verdict"] == DISAGREE, "dissenting verdict must be retained")

    collapse = attempt_majority_collapse(list(reviews.values()))
    _require(collapse["accepted"] is False, "majority collapse must be rejected")
    _require(collapse["reason"] == DISAGREEMENT_COLLAPSE_FORBIDDEN, "collapse reason")

    control = run_panel([{"id": "candidate-1", "content": {}, "reviews": _approved_reviews(critics)}],
                        builder_id="builder-ai", critic_ids=critics)
    _require(control["result"] == RESULT_AI_VERIFIED, "unanimous control must verify")
    _require(control["review_queue"] == [], "unanimous control has empty queue")


def _relabel_reject():
    critics = _critics()
    result = _run_single({"claim": "synthetic"})
    _require(result["actor_kind"] == "AI", "actor must stay AI")
    _require(result["authentic_qualified"] is False, "authentic must stay false")
    _require(result["serving_authorized"] is False, "serving must stay false")
    _require(result["superiority_claim"] is False, "superiority must stay false")

    promotion = attempt_human_promotion(result)
    _require(promotion["accepted"] is False, "human promotion must be rejected")
    _require(promotion["reason"] == HUMAN_PROMOTION_FORBIDDEN, "promotion reason")

    wrong = run_panel([{"id": "candidate-1", "content": {}, "reviews": _approved_reviews(critics),
                        "actor_kind": "HUMAN", "authentic_qualified": True}],
                      builder_id="builder-ai", critic_ids=critics)
    _require(wrong["result"] == RESULT_FAILED, "human relabel must fail")
    _require(wrong["reason"] == HUMAN_PROMOTION_FORBIDDEN, "human relabel reason")

    _require(result["result"] == RESULT_AI_VERIFIED, "AI control must verify")


def _a1_preparation():
    package = prepare_a1()
    _require(package["rights_grant_invented"] is False, "a1 must not invent a rights grant")
    _require(len(package["rights_model_license_inventory"]) >= 1, "a1 inventory required")
    _require(package["synthetic_corpus"]["origin"] == "SYNTHETIC", "a1 synthetic corpus required")
    _require(package["synthetic_corpus"]["contains_real_student_data"] is False,
             "a1 must not absorb real student data")
    _require(package["trainer_protocol"]["frozen"] is True, "a1 frozen trainer protocol required")
    _require(package["dataset_origin"] == "SYNTHETIC", "a1 dataset origin synthetic")
    _verify_panel_control(package, "CM26.a1_preparation")


def _a2_preparation():
    package = prepare_a2()
    names = {scenario["name"] for scenario in package["scenarios"]}
    _require({"null", "benefit", "harm", "attrition"} <= names, "a2 scenario coverage required")
    _require(all(scenario["simulated"] is True for scenario in package["scenarios"]),
             "a2 all scenarios must be labeled simulated")
    _require(package["all_scenarios_simulated"] is True, "a2 simulated flag required")
    _require(package["learner_outcome_verified"] is False, "a2 must not claim learner outcomes")
    _verify_panel_control(package, "CM26.a2_preparation")


def _a3_preparation():
    package = prepare_a3()
    _require(package["destination_kind"] == "SIMULATOR", "a3 destination must be simulator")
    _require(package["simulator_reconciliation"]["destination_kind"] == "SIMULATOR",
             "a3 reconciliation destination must be simulator")
    _require(package["simulator_reconciliation"]["reconciled"] is True, "a3 reconciliation required")
    _require(package["actual_vendor_claim"] is False, "a3 must not claim actual vendor")
    _require(package["vendor_compatibility_established"] is False, "a3 no vendor compatibility")
    _verify_panel_control(package, "CM26.a3_preparation")


def _a4_preparation():
    package = prepare_a4()
    _require(package["environment"] == "LOCAL_TEST", "a4 environment label required")
    _require(package["environment_label_explicit"] is True, "a4 label must be explicit")
    controls = {row["control"] for row in package["test_matrix"]}
    _require({"assessment", "restore", "deletion"} <= controls, "a4 matrix coverage required")
    _require(all(row["environment_specific"] for row in package["test_matrix"]),
             "a4 findings must be environment specific")
    _require(package["environment_specific_findings"] is True, "a4 environment findings flag")
    _require(package["production_assessed"] is False, "a4 must not claim production")
    _verify_panel_control(package, "CM26.a4_preparation")


def _a5_preparation():
    package = prepare_a5()
    _require(package["signed"] is False, "a5 must stay unsigned")
    _require(package["approved"] is False, "a5 must stay unapproved")
    _require(package["exact_use_packet"]["signed"] is False, "a5 packet must stay unsigned")
    _require(package["exact_use_packet"]["approved"] is False, "a5 packet must stay unapproved")
    _require(package["authorization_claimed"] is False, "a5 must not claim authorization")
    _require(all(row["source_reference"] for row in package["applicability_checklist"]),
             "a5 checklist must be source referenced")
    _verify_panel_control(package, "CM26.a5_preparation")


def _a6_preparation():
    package = prepare_a6()
    dry_run = package["dry_run"]
    durations = dry_run["manufactured_durations"]
    _require(dry_run["synthetic"] is True, "a6 dry run must be synthetic")
    _require(dry_run["includes_preparation"] is True, "a6 must account for preparation")
    _require(dry_run["includes_rework"] is True, "a6 must account for rework")
    _require(dry_run["includes_abandonment"] is True, "a6 must account for abandonment")
    _require(dry_run["abandonment_count"] >= 1, "a6 must retain abandonment count")
    _require(durations["preparation_seconds"] > 0, "a6 preparation duration required")
    _require(package["teacher_savings_claim"] is False, "a6 must not claim teacher savings")
    _require(package["completed_product_journey"] is False, "a6 must not claim completed journey")
    _require(package["actual_timing_reference"] == "CM24.ai_workflow_timing",
             "a6 must reference CM24.ai_workflow_timing")
    _verify_panel_control(package, "CM26.a6_preparation")


CASES: dict[str, Callable[[], None]] = {
    "self_review": _self_review,
    "blind_order": _blind_order,
    "challenge_write": _challenge_write,
    "disagreement": _disagreement,
    "relabel_reject": _relabel_reject,
    "a1_preparation": _a1_preparation,
    "a2_preparation": _a2_preparation,
    "a3_preparation": _a3_preparation,
    "a4_preparation": _a4_preparation,
    "a5_preparation": _a5_preparation,
    "a6_preparation": _a6_preparation,
}
