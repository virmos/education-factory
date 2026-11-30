"""Exact policy/contract tests; provider fixtures cannot prove semantic quality."""

import copy

import pytest

from khtn.domain.errors import DomainError
from khtn.domain.scoring_contract import answer_sha256
from khtn.domain.scoring_proposals import (
    compose_proposals,
    execute_routed_proposals,
    proposal_schema,
    routing_plan,
)


ANSWER = "Em dùng m = n × M. Kết quả là 160 g."
REFS = {
    "answer-1": {
        "kind": "ANSWER_SPAN",
        "start": 0,
        "end": len(ANSWER),
        "quote": ANSWER,
        "answer_sha256": answer_sha256(ANSWER),
    },
    "whole-answer": {
        "kind": "ANSWER_SCOPE",
        "start": 0,
        "end": len(ANSWER),
        "answer_sha256": answer_sha256(ANSWER),
    },
}


def rubric(manual=True):
    criteria = [
        {
            "id": "method",
            "evaluator_kind": "SEMANTIC_RUBRIC",
            "maximum_ticks": 100,
            "score_basis": "ORDINAL_LEVEL",
            "score_levels": [
                {
                    "id": "none",
                    "ticks": 0,
                    "description": "Chưa có phương pháp đúng",
                    "evidence_condition": "OMISSION",
                },
                {
                    "id": "full",
                    "ticks": 100,
                    "description": "Phương pháp hợp lệ",
                    "evidence_condition": "SUPPORT",
                },
            ],
        },
        {"id": "arithmetic", "evaluator_kind": "NUMERIC_WITH_UNIT", "maximum_ticks": 100},
        {"id": "units", "evaluator_kind": "EXACT_MATCH", "maximum_ticks": 50},
    ]
    if manual:
        criteria.append({"id": "presentation", "evaluator_kind": "HUMAN_ONLY", "maximum_ticks": 50})
    return {"tick_scale": 100, "credit_allocation_policy": "INDEPENDENT_CRITERIA", "criteria": criteria}


def proposed(cid="method"):
    return {
        "schema_version": "criterion-proposal-v1",
        "criterion_id": cid,
        "status": "SUPPORTED",
        "score_basis": "ORDINAL_LEVEL",
        "score_level_id": "full",
        "evidence_ref_ids": ["answer-1"],
        "counterevidence_ref_ids": [],
        "justification": "Công thức đúng; phép tính cần kiểm tra riêng.",
        "uncertainty_codes": [],
        "alternative_interpretations": [],
    }


def exact(criterion, answer):
    assert answer == ANSWER
    return {"ticks": {"arithmetic": 0, "units": 50}[criterion["id"]], "evidence_ref_ids": ["answer-1"]}


def compose(r=None, proposals=None, refs=None):
    return compose_proposals(
        r or rubric(),
        [proposed()] if proposals is None else proposals,
        ANSWER,
        REFS if refs is None else refs,
        exact_evaluator=exact,
    )


def test_mixed_routes_and_incomplete_total():
    assert routing_plan(rubric()) == [
        {"criterion_id": "method", "route": "SEMANTIC"},
        {"criterion_id": "arithmetic", "route": "EXACT"},
        {"criterion_id": "units", "route": "EXACT"},
        {"criterion_id": "presentation", "route": "HUMAN"},
    ]
    result = compose()
    assert [c["proposed_ticks"] for c in result["criteria"]] == [100, 0, 50, None]
    assert result["known_ticks"] == 150 and result["total_ticks"] is None
    assert result["criteria"][-1]["status"] == "HUMAN_REQUIRED"
    assert result["state"] == "INCOMPLETE"
    assert result["authoritative"] is False
    assert compose(rubric(False))["total_ticks"] == 150


@pytest.mark.parametrize(
    "field,value",
    [
        ("score_level_id", "invented"),
        ("authority_state", "APPROVED"),
        ("proposed_ticks", 100),
        ("confidence_score", 0.99),
        ("component_verdicts", []),
        ("score_basis", "UNKNOWN"),
        ("evidence_ref_ids", ["not-sent"]),
        ("evidence_ref_ids", []),
    ],
)
def test_invalid_semantic_sibling_preserves_exact_values(field, value):
    bad = proposed()
    bad[field] = value
    result = compose(proposals=[bad])
    assert [c["proposed_ticks"] for c in result["criteria"]] == [None, 0, 50, None]
    assert result["total_ticks"] is None
    assert result["criteria"][0]["findings"][0]["severity"] == "HARD"


def test_quote_location_is_not_semantic_authority():
    result = compose()
    assert result["criteria"][0]["findings"][-1] == {
        "check_id": "SEMANTIC_SUPPORT",
        "severity": "SOFT",
        "outcome": "UNVERIFIED",
        "reason_code": "TEACHER_REVIEW_REQUIRED",
    }
    refs = copy.deepcopy(REFS)
    refs["answer-1"]["answer_sha256"] = "0" * 64
    assert compose(refs=refs)["criteria"][0]["proposed_ticks"] is None


def test_omission_needs_scope_not_a_quote():
    p = proposed()
    p.update(status="INSUFFICIENT", score_level_id="none")
    assert compose(proposals=[p])["criteria"][0]["proposed_ticks"] is None
    p["evidence_ref_ids"] = ["whole-answer"]
    assert compose(proposals=[p])["criteria"][0]["proposed_ticks"] == 0


def test_duplicate_and_foreign_proposals_cannot_overwrite_or_gain_authority():
    result = compose(proposals=[proposed(), proposed(), proposed("presentation")])
    assert result["criteria"][0]["proposed_ticks"] is None
    assert result["criteria"][-1]["proposed_ticks"] is None
    assert result["findings"][0]["reason_code"] == "PROPOSAL_ROUTE_FORBIDDEN"


def test_unresolved_has_no_score_and_no_components():
    p = proposed()
    p.pop("score_level_id")
    p.update(status="REQUIRES_REVIEW", score_basis="UNSCORED", uncertainty_codes=["SEMANTIC_DISAGREEMENT"])
    result = compose(proposals=[p])
    assert result["criteria"][0]["proposed_ticks"] is None
    assert result["criteria"][0]["status"] == "REQUIRES_REVIEW"


def test_hybrid_uses_independent_exact_components():
    r = {
        "tick_scale": 100,
        "criteria": [
            {
                "id": "hybrid",
                "evaluator_kind": "HYBRID_COMPONENTS",
                "maximum_ticks": 250,
                "score_basis": "COMPONENTS",
                "components": [
                    {
                        "id": "method",
                        "ticks": 100,
                        "description": "Phương pháp",
                        "evaluator_kind": "SEMANTIC_RUBRIC",
                    },
                    {
                        "id": "arithmetic",
                        "ticks": 100,
                        "description": "Tính toán",
                        "evaluator_kind": "NUMERIC_WITH_UNIT",
                    },
                    {"id": "units", "ticks": 50, "description": "Đơn vị", "evaluator_kind": "EXACT_MATCH"},
                ],
            }
        ],
    }
    p = proposed("hybrid")
    p.pop("score_level_id")
    p.update(
        score_basis="COMPONENTS",
        component_verdicts=[
            {"component_id": "method", "verdict": "SUPPORTED", "evidence_ref_ids": ["answer-1"]}
        ],
    )
    result = compose(r, [p])
    assert result["total_ticks"] == 150
    assert result["criteria"][0]["component_ticks"] == {"method": 100, "arithmetic": 0, "units": 50}
    p["component_verdicts"].append(
        {"component_id": "arithmetic", "verdict": "SUPPORTED", "evidence_ref_ids": ["answer-1"]}
    )
    assert compose(r, [p])["total_ticks"] is None
    r["criteria"][0]["components"][0]["ticks"] = 101
    with pytest.raises(DomainError):
        routing_plan(r)


def test_unknown_legacy_and_duplicate_criteria_do_not_infer_new_policy():
    for kind in ("", "UNRECOGNIZED"):
        r = rubric()
        r["criteria"][0]["evaluator_kind"] = kind
        with pytest.raises(DomainError):
            routing_plan(r)
    r = rubric()
    r["criteria"].append(r["criteria"][0])
    with pytest.raises(DomainError):
        routing_plan(r)


def test_strict_schema_is_executable():
    import jsonschema

    schema = proposal_schema()
    jsonschema.Draft202012Validator.check_schema(schema)
    jsonschema.validate(proposed(), schema)
    invalid = proposed()
    invalid["authority_state"] = "APPROVED"
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(invalid, schema)


def test_shared_span_requires_published_permission_even_with_alias_ids():
    r = rubric(False)
    r.pop("credit_allocation_policy")
    refs = dict(REFS, alias=REFS["answer-1"])
    p = proposed()
    p["evidence_ref_ids"] = ["alias"]
    result = compose(r, [p], refs)
    assert result["total_ticks"] is None
    assert result["criteria"][0]["findings"][0]["reason_code"] == "SHARED_CREDIT_NOT_AUTHORIZED"
    assert compose(rubric(False), [p], refs)["total_ticks"] == 150
    # Partial overlaps are also shared evidence even when IDs and offsets differ.
    refs["alias"] = dict(REFS["answer-1"], end=5, quote=ANSWER[:5])
    assert compose(r, [p], refs)["criteria"][0]["proposed_ticks"] is None


@pytest.mark.parametrize("field", ["evaluator_kind", "score_basis", "score_levels", "maximum_ticks"])
@pytest.mark.parametrize("value", [[], {}, False, None])
def test_malformed_policy_is_a_domain_error(field, value):
    r = rubric()
    r["criteria"][0][field] = value
    with pytest.raises(DomainError):
        routing_plan(r)


def test_selected_semantic_port_receives_full_context_without_legacy_veto():
    calls = []

    def proposer(packet):
        calls.append(copy.deepcopy(packet))
        assert packet["assigned_criterion_ids"] == ["method"]
        assert len(packet["rubric"]["criteria"]) == 4
        assert packet["answer"] == ANSWER
        assert packet["temperature"] == 0.0
        # A hostile adapter cannot rewrite the caller's frozen rubric/packet.
        packet["rubric"]["criteria"][0]["maximum_ticks"] = 999
        return [proposed()]

    r = rubric()
    result = execute_routed_proposals({}, r, ANSWER, REFS, semantic_proposer=proposer, exact_evaluator=exact)
    assert len(calls) == 1
    assert result["composition"]["known_ticks"] == 150
    assert result["composition"]["total_ticks"] is None
    assert result["packet"]["rubric"]["criteria"][0]["maximum_ticks"] == 100
    assert r["criteria"][0]["maximum_ticks"] == 100
    replay = execute_routed_proposals({}, r, ANSWER, REFS, semantic_proposer=proposer, exact_evaluator=exact)
    assert result == replay


def test_provider_failure_keeps_exact_sibling_and_manual_only_never_calls_model():
    def unavailable(packet):
        raise DomainError("PROVIDER_REFUSED", "Refused", 422)

    result = execute_routed_proposals(
        {}, rubric(), ANSWER, REFS, semantic_proposer=unavailable, exact_evaluator=exact
    )
    assert result["provider_failure"] == "PROVIDER_REFUSED"
    assert [row["proposed_ticks"] for row in result["composition"]["criteria"]] == [None, 0, 50, None]
    r = rubric()
    r["criteria"] = [r["criteria"][-1]]

    def forbidden(packet):
        pytest.fail("HUMAN_ONLY must never enter a model")

    result = execute_routed_proposals({}, r, ANSWER, REFS, semantic_proposer=forbidden)
    assert result["packet"]["assigned_criterion_ids"] == []
    assert result["composition"]["criteria"][0]["status"] == "HUMAN_REQUIRED"
