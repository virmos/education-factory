"""Versioned proposal policy, independent of providers and grade publication.

An admitted proposal remains a teacher-review draft. Span integrity is not an
entailment check. Legacy untyped rubrics must keep their existing executor;
callers opt into this port with a fully published routing policy.
"""

from copy import deepcopy
import hashlib
import json
import re
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError

from .errors import DomainError, require
from .scoring_contract import answer_sha256, canonicalize_answer, validate_anchor

SEMANTIC_KINDS = {"SEMANTIC_RUBRIC", "HYBRID_COMPONENTS"}
EXACT_KINDS = {"EXACT_MATCH", "NUMERIC_WITH_UNIT", "SYMBOLIC_RESTRICTED"}
KINDS = SEMANTIC_KINDS | EXACT_KINDS | {"HUMAN_ONLY"}
Identity = Annotated[str, Field(min_length=1, max_length=100, pattern=r"^[A-Za-z0-9_-]+$")]
References = Annotated[list[Identity], Field(max_length=32)]
Uncertainty = Literal[
    "SEMANTIC_DISAGREEMENT",
    "EVIDENCE_INSUFFICIENT",
    "SOURCE_CONFLICT",
    "TRANSCRIPTION_UNCERTAIN",
    "PROVIDER_UNAVAILABLE",
    "HUMAN_REVIEW_REQUIRED",
]


class ClosedModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class ComponentVerdict(ClosedModel):
    component_id: Identity
    verdict: Literal["SUPPORTED", "CONTRADICTED", "INSUFFICIENT", "REQUIRES_REVIEW"]
    evidence_ref_ids: References


class ProposalBase(ClosedModel):
    schema_version: Literal["criterion-proposal-v1"]
    criterion_id: Identity
    evidence_ref_ids: References
    counterevidence_ref_ids: References
    justification: Annotated[str, Field(min_length=1, max_length=2000)]
    uncertainty_codes: Annotated[list[Uncertainty], Field(max_length=6)]
    alternative_interpretations: Annotated[
        list[Annotated[str, Field(min_length=1, max_length=1000)]], Field(max_length=3)
    ]


class ComponentProposal(ProposalBase):
    status: Literal["SUPPORTED", "CONTRADICTED", "INSUFFICIENT"]
    score_basis: Literal["COMPONENTS"]
    component_verdicts: Annotated[list[ComponentVerdict], Field(min_length=1, max_length=64)]


class OrdinalProposal(ProposalBase):
    status: Literal["SUPPORTED", "CONTRADICTED", "INSUFFICIENT"]
    score_basis: Literal["ORDINAL_LEVEL"]
    score_level_id: Identity


class UnscoredProposal(ProposalBase):
    status: Literal["REQUIRES_REVIEW", "HUMAN_REQUIRED"]
    score_basis: Literal["UNSCORED"]


Proposal = Annotated[
    ComponentProposal | OrdinalProposal | UnscoredProposal, Field(discriminator="score_basis")
]
PROPOSAL_ADAPTER = TypeAdapter(Proposal)


def proposal_schema():
    return PROPOSAL_ADAPTER.json_schema()


def _check(condition, code="PROPOSAL_POLICY_INVALID"):
    require(condition, code, "Đề xuất hoặc chính sách chấm chưa hợp lệ; cần kiểm tra lại.", 422)


def _positive_int(value):
    return type(value) is int and value > 0


def _identity(value):
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,100}", value) is not None


def _definitions(rows):
    _check(isinstance(rows, list) and 1 <= len(rows) <= 64)
    _check(all(isinstance(row, dict) and _identity(row.get("id")) for row in rows))
    _check(len({row["id"] for row in rows}) == len(rows))
    return rows


def validate_policy(criterion):
    """Validate exact v1 policy without rewriting legacy criterion meaning."""
    _check(isinstance(criterion, dict) and _identity(criterion.get("id")))
    kind = criterion.get("evaluator_kind")
    _check(isinstance(kind, str) and kind in KINDS, "EVALUATOR_KIND_UNSUPPORTED")
    _check(_positive_int(criterion.get("maximum_ticks")))
    maximum = criterion["maximum_ticks"]
    allowed = criterion.get("allowed_tick_values")
    if allowed is not None:
        _check(
            isinstance(allowed, list)
            and bool(allowed)
            and all(type(tick) is int and 0 <= tick <= maximum for tick in allowed)
            and allowed == sorted(set(allowed))
            and allowed[0] == 0
            and allowed[-1] == maximum
        )
    if kind not in SEMANTIC_KINDS:
        return
    basis = criterion.get("score_basis")
    _check(isinstance(basis, str) and basis in {"COMPONENTS", "ORDINAL_LEVEL"})
    if basis == "ORDINAL_LEVEL":
        _check(kind == "SEMANTIC_RUBRIC" and "components" not in criterion)
        levels = _definitions(criterion.get("score_levels"))
        for level in levels:
            _check(
                type(level.get("ticks")) is int
                and 0 <= level["ticks"] <= maximum
                and isinstance(level.get("description"), str)
                and bool(level["description"].strip())
                and isinstance(level.get("evidence_condition"), str)
                and level["evidence_condition"] in {"SUPPORT", "CONTRADICTION", "OMISSION"}
            )
            _check(allowed is None or level["ticks"] in allowed)
        _check({0, maximum} <= {level["ticks"] for level in levels})
    else:
        _check("score_levels" not in criterion)
        components = _definitions(criterion.get("components"))
        for component in components:
            _check(
                _positive_int(component.get("ticks"))
                and isinstance(component.get("description"), str)
                and bool(component["description"].strip())
            )
            route = component.get("evaluator_kind")
            _check(
                isinstance(route, str)
                and (route == "SEMANTIC_RUBRIC" or kind == "HYBRID_COMPONENTS" and route in EXACT_KINDS)
            )
        _check(sum(c["ticks"] for c in components) == maximum)
        _check(any(c["evaluator_kind"] == "SEMANTIC_RUBRIC" for c in components))


def routing_plan(rubric):
    _check(isinstance(rubric, dict) and _positive_int(rubric.get("tick_scale")))
    _check(rubric.get("credit_allocation_policy") in (None, "INDEPENDENT_CRITERIA", "EXCLUSIVE_EVIDENCE"))
    criteria = _definitions(rubric.get("criteria"))
    routes = []
    for criterion in criteria:
        validate_policy(criterion)
        kind = criterion["evaluator_kind"]
        route = (
            "HUMAN"
            if kind == "HUMAN_ONLY"
            else "EXACT"
            if kind in EXACT_KINDS
            else ("HYBRID" if kind == "HYBRID_COMPONENTS" else "SEMANTIC")
        )
        routes.append({"criterion_id": criterion["id"], "route": route})
    return routes


def _refs(ids, refs, answer, *, required_kind=None):
    _check(
        isinstance(ids, list) and all(_identity(ref) for ref in ids) and len(ids) == len(set(ids)),
        "EVIDENCE_ANCHOR_INVALID",
    )
    kinds = []
    for ref_id in ids:
        _check(ref_id in refs and isinstance(refs[ref_id], dict), "EVIDENCE_ANCHOR_INVALID")
        ref = refs[ref_id]
        kind = ref.get("kind")
        _check(ref.get("answer_sha256") == answer_sha256(answer), "EVIDENCE_ANCHOR_INVALID")
        if kind == "ANSWER_SPAN":
            validate_anchor(answer, ref.get("quote"), ref.get("start"), ref.get("end"), ref["answer_sha256"])
        else:
            _check(
                kind == "ANSWER_SCOPE"
                and type(ref.get("start")) is int
                and type(ref.get("end")) is int
                and ref["start"] == 0
                and ref["end"] == len(answer),
                "EVIDENCE_ANCHOR_INVALID",
            )
        kinds.append(kind)
    _check(required_kind is None or required_kind in kinds, "EVIDENCE_ANCHOR_INVALID")


def _finding(code, severity="HARD", outcome="REJECTED", check_id="PROPOSAL_INTEGRITY"):
    return {"check_id": check_id, "severity": severity, "outcome": outcome, "reason_code": code}


def _unscored(criterion, reason, status="REQUIRES_REVIEW"):
    return {
        "criterion_id": criterion["id"],
        "status": status,
        "proposed_ticks": None,
        "maximum_ticks": criterion["maximum_ticks"],
        "component_ticks": {},
        "evidence_ref_ids": [],
        "proposal": None,
        "authoritative": False,
        "findings": [_finding(reason)],
    }


def _exact(criterion, answer, refs, evaluator):
    _check(evaluator is not None, "EXACT_EVALUATOR_UNAVAILABLE")
    result = evaluator(criterion, answer)
    _check(isinstance(result, dict), "EXACT_RESULT_INVALID")
    ticks = result.get("ticks")
    _check(type(ticks) is int and 0 <= ticks <= criterion["maximum_ticks"], "EXACT_RESULT_INVALID")
    allowed = criterion.get("allowed_tick_values")
    _check(allowed is None or ticks in allowed, "EXACT_RESULT_INVALID")
    _refs(result.get("evidence_ref_ids"), refs, answer, required_kind="ANSWER_SPAN")
    return ticks, result["evidence_ref_ids"]


def _semantic(criterion, raw, answer, refs, evaluator):
    p = PROPOSAL_ADAPTER.validate_python(raw)
    _check(p.criterion_id == criterion["id"], "PROPOSAL_CRITERION_MISMATCH")
    _check(bool(p.justification.strip()), "PROPOSAL_SCHEMA_INVALID")
    _refs(p.evidence_ref_ids, refs, answer)
    _refs(p.counterevidence_ref_ids, refs, answer)
    if isinstance(p, UnscoredProposal):
        _check(p.status != "HUMAN_REQUIRED", "PROPOSAL_ROUTE_FORBIDDEN")
        row = _unscored(criterion, "SEMANTIC_UNRESOLVED")
        row["proposal"] = p.model_dump()
        return row
    _check(p.score_basis == criterion["score_basis"], "PROPOSAL_BASIS_MISMATCH")
    components = {}
    evidence = list(p.evidence_ref_ids)
    if isinstance(p, OrdinalProposal):
        levels = {level["id"]: level for level in criterion["score_levels"]}
        _check(p.score_level_id in levels, "PROPOSAL_LEVEL_UNKNOWN")
        level = levels[p.score_level_id]
        condition = level["evidence_condition"]
        _refs(
            p.counterevidence_ref_ids if condition == "CONTRADICTION" else p.evidence_ref_ids,
            refs,
            answer,
            required_kind="ANSWER_SCOPE" if condition == "OMISSION" else "ANSWER_SPAN",
        )
        ticks = level["ticks"]
    else:
        definitions = criterion["components"]
        semantic_ids = {c["id"] for c in definitions if c["evaluator_kind"] == "SEMANTIC_RUBRIC"}
        values = {v.component_id: v for v in p.component_verdicts}
        _check(
            len(values) == len(p.component_verdicts) and set(values) == semantic_ids,
            "PROPOSAL_COMPONENT_COVERAGE",
        )
        for c in definitions:
            if c["id"] in semantic_ids:
                v = values[c["id"]]
                _check(v.verdict != "REQUIRES_REVIEW", "SEMANTIC_UNRESOLVED")
                _refs(
                    v.evidence_ref_ids,
                    refs,
                    answer,
                    required_kind="ANSWER_SCOPE" if v.verdict == "INSUFFICIENT" else "ANSWER_SPAN",
                )
                components[c["id"]] = c["ticks"] if v.verdict == "SUPPORTED" else 0
                evidence.extend(v.evidence_ref_ids)
            else:
                component_ticks, component_refs = _exact(
                    dict(c, maximum_ticks=c["ticks"]), answer, refs, evaluator
                )
                components[c["id"]] = component_ticks
                evidence.extend(component_refs)
        ticks = sum(components.values())
    allowed = criterion.get("allowed_tick_values")
    _check(allowed is None or ticks in allowed, "PROPOSAL_TICKS_DISALLOWED")
    return {
        "criterion_id": criterion["id"],
        "status": p.status,
        "proposed_ticks": ticks,
        "maximum_ticks": criterion["maximum_ticks"],
        "component_ticks": components,
        "evidence_ref_ids": sorted(set(evidence)),
        "proposal": p.model_dump(),
        "authoritative": False,
        "findings": [
            _finding("POLICY_AND_LOCATION_VALID", "HARD", "ACCEPTED"),
            _finding("TEACHER_REVIEW_REQUIRED", "SOFT", "UNVERIFIED", "SEMANTIC_SUPPORT"),
        ],
    }


def compose_proposals(rubric, proposals, answer, evidence_refs, *, exact_evaluator=None):
    """Preserve per-criterion drafts and null totals; never publish authority.

    The exact evaluator is a trusted application port, never model output. All
    proposed semantic rows, including rejected ones, remain caller-owned for
    append-only receipt persistence. This function has no side effects.
    """
    routes = routing_plan(rubric)
    _check(isinstance(proposals, list) and len(proposals) <= 128, "PROPOSAL_SCHEMA_INVALID")
    _check(isinstance(answer, str) and isinstance(evidence_refs, dict), "PROPOSAL_CONTEXT_INVALID")
    answer = canonicalize_answer(answer)
    allowed = {r["criterion_id"] for r in routes if r["route"] in {"SEMANTIC", "HYBRID"}}
    grouped = {cid: [] for cid in allowed}
    findings = []
    for raw in proposals:
        cid = raw.get("criterion_id") if isinstance(raw, dict) else None
        if not isinstance(cid, str) or cid not in allowed:
            findings.append(_finding("PROPOSAL_ROUTE_FORBIDDEN"))
        else:
            grouped[cid].append(raw)
    rows = []
    for criterion, route in zip(rubric["criteria"], routes):
        try:
            if route["route"] == "HUMAN":
                row = _unscored(criterion, "HUMAN_REVIEW_REQUIRED", "HUMAN_REQUIRED")
            elif route["route"] == "EXACT":
                ticks, ids = _exact(criterion, answer, evidence_refs, exact_evaluator)
                row = {
                    "criterion_id": criterion["id"],
                    "status": "SUPPORTED" if ticks else "CONTRADICTED",
                    "proposed_ticks": ticks,
                    "maximum_ticks": criterion["maximum_ticks"],
                    "component_ticks": {},
                    "evidence_ref_ids": ids,
                    "proposal": None,
                    "authoritative": False,
                    "findings": [_finding("EXACT_CHECK_VALID", "HARD", "ACCEPTED")],
                }
            else:
                raw = grouped[criterion["id"]]
                _check(len(raw) == 1, "PROPOSAL_MISSING" if not raw else "PROPOSAL_DUPLICATE")
                row = _semantic(criterion, raw[0], answer, evidence_refs, exact_evaluator)
        except ValidationError:
            row = _unscored(criterion, "PROPOSAL_SCHEMA_INVALID")
        except DomainError as exc:
            row = _unscored(criterion, exc.code)
        rows.append(dict(row, route=route["route"]))
    if rubric.get("credit_allocation_policy") != "INDEPENDENT_CRITERIA":
        spans = sorted(
            {
                (evidence_refs[ref]["start"], evidence_refs[ref]["end"], index)
                for index, row in enumerate(rows)
                for ref in row["evidence_ref_ids"]
                if evidence_refs[ref]["kind"] == "ANSWER_SPAN"
            }
        )
        active, conflicts = [], set()
        for start, end, index in spans:
            active = [(other_end, other_index) for other_end, other_index in active if other_end > start]
            for _, other_index in active:
                if index != other_index:
                    conflicts.update((index, other_index))
            active.append((end, index))
        for index, row in enumerate(rows):
            if index in conflicts:
                rows[index] = dict(
                    _unscored(rubric["criteria"][index], "SHARED_CREDIT_NOT_AUTHORIZED"), route=row["route"]
                )
    complete = not findings and all(row["proposed_ticks"] is not None for row in rows)
    known = sum(row["proposed_ticks"] for row in rows if row["proposed_ticks"] is not None)
    return {
        "schema_version": "criterion-composition-v1",
        "criteria": rows,
        "findings": findings,
        "known_ticks": known,
        "total_ticks": known if complete else None,
        "maximum_ticks": sum(c["maximum_ticks"] for c in rubric["criteria"]),
        "tick_scale": rubric["tick_scale"],
        "state": "REVIEWABLE" if complete else "INCOMPLETE",
        "authoritative": False,
    }


def execute_routed_proposals(
    question, rubric, answer, evidence_refs, *, semantic_proposer=None, exact_evaluator=None
):
    """Invoke one selected semantic port with full sibling context and bounded IDs.

    The application must assemble scoped inputs and persist the packet/response
    before using this projection. Nothing here chooses a local model over the
    published route or turns provider failure into a zero grade.
    """
    _check(
        isinstance(question, dict) and isinstance(answer, str) and isinstance(evidence_refs, dict),
        "PROPOSAL_CONTEXT_INVALID",
    )
    rubric = deepcopy(rubric)
    question = deepcopy(question)
    refs = deepcopy(evidence_refs)
    routes = routing_plan(rubric)
    assigned = [route["criterion_id"] for route in routes if route["route"] in {"SEMANTIC", "HYBRID"}]
    answer = canonicalize_answer(answer)
    packet = {
        "schema_version": "criterion-request-v1",
        "operation": "SCORING",
        "temperature": 0.0,
        "question": question,
        "rubric": rubric,
        "answer": answer,
        "answer_sha256": answer_sha256(answer),
        "evidence_refs": refs,
        "assigned_criterion_ids": assigned,
        "response_schema": proposal_schema(),
    }
    digest = hashlib.sha256(
        json.dumps(
            packet, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False
        ).encode()
    ).hexdigest()
    raw, failure = [], None
    if assigned:
        if semantic_proposer is None:
            failure = "SEMANTIC_PROVIDER_UNAVAILABLE"
        else:
            try:
                raw = semantic_proposer(deepcopy(packet))
            except DomainError as exc:
                failure = exc.code
            if not isinstance(raw, list) or len(raw) > 128:
                raw, failure = [], "PROPOSAL_SCHEMA_INVALID"
    result = compose_proposals(rubric, raw, answer, refs, exact_evaluator=exact_evaluator)
    if failure:
        for row in result["criteria"]:
            if row["criterion_id"] in assigned:
                row["findings"] = [_finding(failure)]
    # Return the original packet and raw response for append-only persistence;
    # do not claim an attempt was durable or an external request ran exactly once.
    return {
        "packet_sha256": digest,
        "packet": packet,
        "raw_proposals": deepcopy(raw),
        "provider_failure": failure,
        "composition": result,
    }
