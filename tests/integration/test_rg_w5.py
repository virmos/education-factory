import copy
import json
import re
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest
from psycopg.types.json import Jsonb

from khtn.domain import policy_admission
from khtn.domain.pedagogy_advisor import rank as production_rank, recommend as production_recommend
from scripts.seed_mvc import fixture_id
from tests.integration.conftest import login
from tests.unit import pre_oracle

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE_DIR = ROOT / "evidence" / "remaining-gaps-w5"
V1_SHA256 = "7a7481a51087079717de4a6f07851bc6defffdf74e11c428d8c8438d5aeae279"
TENANT = fixture_id("school-demo")
CONTROL_TENANT = fixture_id("school-control")
TEACHER = fixture_id("school-demo:teacher-khtn")
CONTROL_TEACHER = fixture_id("school-control:control-teacher")
CONCEPT = "KHTN8.CHEM.MASS_CONSERVATION"
ENROLL_START = datetime(2026, 8, 1, tzinfo=timezone.utc)
ENROLL_END = datetime(2027, 8, 1, tzinfo=timezone.utc)
FORBIDDEN_KEYS = {"student_id", "student_name", "display_name", "external_id", "answer_text", "feedback_text"}


def _consistent(priorities, factor_order):
    order = list(factor_order)
    matrix = []
    for i in range(len(order)):
        row = []
        for j in range(len(order)):
            row.append(str(Decimal(priorities[order[i]]) / Decimal(priorities[order[j]])))
        matrix.append(row)
    return matrix


def _registry(provenance_class="IDENTIFIED_QUALIFIED_EXPERTS", revision=3):
    return {
        "provenance_class": provenance_class,
        "revision": revision,
        "experts": [
            {"expert_id": "expert-chem", "authority": "profesor-quimica", "qualified": True,
             "independent": True, "provenance": "signed-registry-2026-08-01"},
            {"expert_id": "expert-pedagogy", "authority": "profesor-pedagogia", "qualified": True,
             "independent": True, "provenance": "signed-registry-2026-08-02"},
            {"expert_id": "expert-teacher", "authority": "senior-teacher", "qualified": True,
             "independent": True, "provenance": "signed-registry-2026-08-03"},
        ],
    }


def _walk(node):
    if isinstance(node, dict):
        for key, value in node.items():
            yield key, value
            yield from _walk(value)
    elif isinstance(node, list):
        for item in node:
            yield from _walk(item)


def test_expert_policy_admission():
    order = policy_admission.FACTOR_ORDER
    registry = _registry()
    judgments = [
        {"expert_id": "expert-chem", "matrix": _consistent(
            {"misconception_resolution": "0.4", "cognitive_load_fit": "0.3", "time_feasibility": "0.2",
             "active_engagement": "0.1"}, order), "dissent": None},
        {"expert_id": "expert-pedagogy", "matrix": _consistent(
            {"misconception_resolution": "0.5", "cognitive_load_fit": "0.25", "time_feasibility": "0.15",
             "active_engagement": "0.10"}, order)},
        {"expert_id": "expert-teacher", "matrix": _consistent(
            {"misconception_resolution": "0.3", "cognitive_load_fit": "0.35", "time_feasibility": "0.20",
             "active_engagement": "0.15"}, order)},
    ]
    record = policy_admission.admit_experts(
        registry, judgments,
        factor_definitions={key: f"frozen:{key}" for key in order},
        instructions="paired Saaty comparisons",
        oracle_receipt={"oracle": "independent-enumeration", "sha256": "a" * 64},
        evaluation_manifest={"manifest": "held-out", "sha256": "b" * 64},
        approval_receipt={"reviewer": "policy-owner", "sha256": "c" * 64})
    assert record["policy_id"] == "pre-policy-v2"
    assert record["release_label"] == "pre-policy-v2"
    assert record["integer_apportionment_version"] == policy_admission.APPORTIONMENT_VERSION
    assert set(record["weights"]) == set(order)
    assert sum(record["weights"].values()) == 100
    assert all(Decimal(item["cr"]) < Decimal("0.10") for item in record["consistency_results"])
    assert Decimal(record["combined_consistency"]["cr"]) < Decimal("0.10")
    assert len(record["panel"]) == 3
    assert all(item["matrix_sha256"] for item in record["panel"])
    assert record["instructions"] == "paired Saaty comparisons"
    assert record["ri_table_version"] == policy_admission.RI_TABLE_VERSION
    assert record["ri_table_hash"]
    assert record["experts_registry_revision"] == 3
    assert set(record["original_judgments"]) == {"expert-chem", "expert-pedagogy", "expert-teacher"}
    assert record["oracle_receipt"]["oracle"] == "independent-enumeration"
    assert record["evaluation_manifest"]["manifest"] == "held-out"
    assert record["approval_receipt"]["reviewer"] == "policy-owner"
    assert record["limitations"]["establishes_pedagogy"] is False
    assert record["limitations"]["establishes_superior_results"] is False

    equal = policy_admission.apportion([Decimal("0.25")] * 4, order, total=10)
    assert equal == {order[0]: 2, order[1]: 3, order[2]: 2, order[3]: 3}

    trivial_order = order[:2]
    trivial = policy_admission.admit_experts(
        _registry(),
        [{"expert_id": "expert-chem", "matrix": [["1", "3"], ["0.333333333333", "1"]]},
         {"expert_id": "expert-pedagogy", "matrix": [["1", "2"], ["0.5", "1"]]},
         {"expert_id": "expert-teacher", "matrix": [["1", "4"], ["0.25", "1"]]}],
        factor_order=trivial_order)
    assert all(item["trivial"] is True for item in trivial["consistency_results"])
    assert trivial["combined_consistency"]["trivial"] is True
    assert sum(trivial["weights"].values()) == 100

    inconsistent = {"expert_id": "expert-chem",
                    "matrix": [["1", "5", "9"], ["0.2", "1", "5"], ["0.111111111111", "0.2", "1"]]}
    others = [_consistent({"a": "1", "b": "2", "c": "3"}, ("a", "b", "c")) for _ in ("expert-pedagogy", "expert-teacher")]
    with pytest.raises(Exception) as error:
        policy_admission.admit_experts(
            _registry(),
            [inconsistent,
             {"expert_id": "expert-pedagogy", "matrix": others[0]},
             {"expert_id": "expert-teacher", "matrix": others[1]}],
            factor_order=("a", "b", "c"))
    assert getattr(error.value, "code", "") == "POLICY_CONSISTENCY_REJECTED"

    broken = copy.deepcopy(judgments)
    broken[0]["matrix"][0][1] = "2"
    broken[0]["matrix"][1][0] = "3"
    with pytest.raises(Exception) as error:
        policy_admission.admit_experts(registry, broken)
    assert getattr(error.value, "code", "") == "POLICY_RECIPROCAL"

    for synthetic in (None, _registry(provenance_class="SYNTHETIC_CONSTRUCTED")):
        with pytest.raises(Exception) as error:
            policy_admission.admit_experts(synthetic, judgments)
        assert getattr(error.value, "code", "") == "POLICY_UNCALIBRATED"
        assert policy_admission.UNCALIBRATED_LABEL == "UNCALIBRATED"

    def bad_geometric_mean(matrices):
        return [[Decimal("1"), Decimal("5"), Decimal("9")],
                [Decimal("0.2"), Decimal("1"), Decimal("5")],
                [Decimal("0.111111111111"), Decimal("0.2"), Decimal("1")]]

    original = policy_admission.geometric_mean
    policy_admission.geometric_mean = bad_geometric_mean
    try:
        with pytest.raises(Exception) as error:
            policy_admission.admit_experts(
                registry,
                [{"expert_id": "expert-chem", "matrix": _consistent({"a": "0.5", "b": "0.3", "c": "0.2"}, ("a", "b", "c"))},
                 {"expert_id": "expert-pedagogy", "matrix": _consistent({"a": "0.6", "b": "0.25", "c": "0.15"}, ("a", "b", "c"))},
                 {"expert_id": "expert-teacher", "matrix": _consistent({"a": "0.55", "b": "0.3", "c": "0.15"}, ("a", "b", "c"))}],
                factor_order=("a", "b", "c"))
        assert getattr(error.value, "code", "") == "POLICY_CONSISTENCY_REJECTED"
    finally:
        policy_admission.geometric_mean = original

    replay = policy_admission.v1_replay_receipt()
    assert replay["policy_version"] == "pre-policy-v1"
    assert replay["policy_sha256"] == V1_SHA256
    assert replay["science_status"] == "UNCALIBRATED_PRODUCT_HEURISTICS"
    assert replay["label"] == "UNCALIBRATED_PRODUCT_HEURISTICS"
    assert record["v1_replay"]["policy_version"] == "pre-policy-v1"
    assert record["v1_replay"]["science_status"] == "UNCALIBRATED_PRODUCT_HEURISTICS"


def _blocks(seats):
    blocks = []
    remaining = seats
    while remaining > 0:
        block = min(remaining, 20)
        blocks.append(block)
        remaining -= block
    return blocks


def _context(seats, duration, layout="MOVABLE_DESKS", movement=True, student_kit=400, demo_kit=50,
             equipment="FULL_LAB_KITS", noise="STANDARD"):
    return {
        "class_size": seats, "duration_minutes": duration, "room_layout": layout,
        "seat_blocks": _blocks(seats), "movement_allowed": movement, "equipment_tier": equipment,
        "inventory": [
            {"resource_id": "student-kit", "count": student_kit, "unit": "bo",
             "verified_at": "2026-09-01T00:00:00+00:00"},
            {"resource_id": "demo-kit", "count": demo_kit, "unit": "bo",
             "verified_at": "2026-09-01T00:00:00+00:00"}],
        "projector": True, "board": True, "internet": True, "offline_simulation": True,
        "printed_sources": True, "pace": "STANDARD", "learner_variance": "HOMOGENEOUS",
        "prior_knowledge": "NOVICE", "attention": "STANDARD", "noise": noise,
    }


def _annotation(domain="CONCEPTUAL", severity="HIGH", empirical=True, load=3, eligible=None):
    eligible = eligible or ["A", "B", "C", "D", "E", "F"]
    resources = []
    for candidate in eligible:
        if candidate == "A":
            resources.append({"candidate_id": "A", "requirements": [
                {"resource_id": "student-kit", "count": 1, "basis": "PER_GROUP"}]})
        elif candidate == "B":
            resources.append({"candidate_id": "B", "requirements": [
                {"resource_id": "demo-kit", "count": 1, "basis": "CLASS"}]})
        else:
            resources.append({"candidate_id": candidate, "requirements": []})
    return {
        "knowledge_domain": domain, "misconception_severity": severity,
        "empirical_misconception": empirical, "cognitive_load_index": load,
        "eligible_candidate_ids": list(eligible), "candidate_resources": resources,
        "observation_claim_ids": ["c1"], "simulation_claim_ids": ["c1"], "visual_claim_ids": ["c1"],
        "worked_example_claim_ids": ["c1"], "spoken_claim_ids": ["c1"],
        "jigsaw_segment_ids": ["s1", "s2", "s3"],
    }


def _corpus():
    cases = []
    for seats in range(1, 61):
        for duration in (45, 90):
            cases.append((f"seats-{seats}-{duration}", _context(seats, duration), _annotation()))
    for kit in (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10):
        cases.append((f"kit-{kit}", _context(30, 45, student_kit=kit), _annotation()))
    for demo in (0, 1, 2):
        cases.append((f"demo-{demo}", _context(30, 45, demo_kit=demo), _annotation()))
    cases.append(("movement-off", _context(30, 45, movement=False), _annotation()))
    cases.append(("fixed-rows", _context(30, 45, layout="FIXED_ROWS", movement=False), _annotation()))
    cases.append(("lab-benches", _context(30, 45, layout="LAB_BENCHES", movement=False), _annotation()))
    cases.append(("no-equipment", _context(30, 45, equipment="NO_EQUIPMENT_DIGITAL_ONLY"), _annotation()))
    for domain in ("CONCEPTUAL", "PROCEDURAL", "FACTUAL", "META"):
        for load in (1, 3, 5):
            cases.append((f"{domain}-{load}", _context(32, 45), _annotation(domain=domain, load=load)))
    for severity in ("HIGH", "MEDIUM", "LOW"):
        cases.append((f"severity-{severity}", _context(32, 45),
                      _annotation(severity=severity, empirical=severity == "HIGH")))
    return cases


def _compare(context, annotation, catalog_order=None):
    production, production_pruned = production_rank(context, annotation)
    oracle, oracle_pruned = pre_oracle.rank(context, annotation, catalog_order=catalog_order)
    production_view = [(item["candidate_id"], item["score"], item["factors"],
                        [len(group["seats"]) for group in item["grouping"]["groups"]],
                        item["grouping"]["transition_minutes"]) for item in production]
    oracle_view = [(item["candidate_id"], item["score"], item["factors"], item["group_sizes"],
                    item["transition_minutes"]) for item in oracle]
    production_pruned_view = sorted((item["candidate_id"], tuple(item["reason_codes"]),
                                     tuple(item["context_fields"])) for item in production_pruned)
    oracle_pruned_view = sorted((item["candidate_id"], tuple(item["reason_codes"]),
                                 tuple(item["context_fields"])) for item in oracle_pruned)
    production_recommendation = production_recommend(context, annotation)
    oracle_recommendation = pre_oracle.recommend(context, annotation, catalog_order=catalog_order)
    primary_id = production_recommendation["primary"]["candidate_id"] if production_recommendation["primary"] else None
    fallback = production_recommendation["fallback"]
    fallback_candidate = fallback["candidate"]
    resolved = {
        "enrolled": production_view,
        "oracle": oracle_view,
        "production_pruned": production_pruned_view,
        "oracle_pruned": oracle_pruned_view,
        "primary": primary_id,
        "fallback_status": fallback["status"],
        "fallback_candidate": fallback_candidate["candidate_id"] if fallback_candidate else None,
        "removed_resources": fallback["removed_resources"],
        "fallback_inventory": fallback["resolved_context"]["inventory"] if fallback["resolved_context"] else None,
        "fallback_equipment_tier": (fallback["resolved_context"]["equipment_tier"]
                                    if fallback["resolved_context"] else None),
    }
    oracle_resolved = {
        "enrolled": oracle_view,
        "oracle": oracle_view,
        "production_pruned": oracle_pruned_view,
        "oracle_pruned": oracle_pruned_view,
        "primary": oracle_recommendation["primary"]["candidate_id"] if oracle_recommendation["primary"] else None,
        "fallback_status": oracle_recommendation["fallback"]["status"],
        "fallback_candidate": (oracle_recommendation["fallback"]["candidate"]["candidate_id"]
                               if oracle_recommendation["fallback"]["candidate"] else None),
        "removed_resources": oracle_recommendation["fallback"]["removed_resources"],
        "fallback_inventory": (oracle_recommendation["fallback"]["resolved_context"]["inventory"]
                               if oracle_recommendation["fallback"]["resolved_context"] else None),
        "fallback_equipment_tier": (oracle_recommendation["fallback"]["resolved_context"]["equipment_tier"]
                                    if oracle_recommendation["fallback"]["resolved_context"] else None),
    }
    differing = {key: {"production": resolved[key], "oracle": oracle_resolved[key]}
                 for key in resolved if resolved[key] != oracle_resolved[key]}
    return differing


def _mutant_diff(context, annotation):
    production, _ = production_rank(context, annotation)
    mutant, _ = pre_oracle.rank(context, annotation)
    for item in mutant:
        item["score"] = item["score"] + 1
    production_view = [(item["candidate_id"], item["score"]) for item in production]
    mutant_view = [(item["candidate_id"], item["score"]) for item in mutant]
    return production_view != mutant_view


def test_independent_feasibility():
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    diffs = []
    catalog_orders = [None, tuple(reversed(tuple(pre_oracle.CATALOG))),
                      ("C", "A", "F", "B", "E", "D")]
    for case_id, context, annotation in _corpus():
        for order in catalog_orders:
            differing = _compare(context, annotation, catalog_order=order)
            if differing:
                diffs.append({"case": case_id, "catalog_order": list(order) if order else None,
                              "diff": differing})
    (EVIDENCE_DIR / "rg017_corpus.json").write_text(json.dumps(
        {"status": "PASS" if not diffs else "FAIL", "cases": len(_corpus()) * len(catalog_orders),
         "diffs": diffs[:20]}, ensure_ascii=False, indent=2))
    assert not diffs, diffs[0]

    removal_checked = 0
    for case_id, context, annotation in _corpus()[:20]:
        full = set(pre_oracle.feasible_ids(context, annotation))
        for candidate in sorted(full):
            reduced = copy.deepcopy(annotation)
            reduced["eligible_candidate_ids"] = [item for item in annotation["eligible_candidate_ids"]
                                                 if item != candidate]
            reduced["candidate_resources"] = [item for item in annotation["candidate_resources"]
                                              if item["candidate_id"] != candidate]
            assert set(pre_oracle.feasible_ids(context, reduced)).issubset(full - {candidate}), case_id
            removal_checked += 1
    assert removal_checked > 0

    mutant_detected = _mutant_diff(_context(32, 45), _annotation())
    (EVIDENCE_DIR / "rg017_mutant.json").write_text(json.dumps(
        {"mutant": "score+1", "detected": mutant_detected}, ensure_ascii=False, indent=2))
    assert mutant_detected is True

    missing_manifest = pre_oracle.family_held_out_evaluation()
    partial_manifest = pre_oracle.family_held_out_evaluation({"rights_cleared_corpus_sha256": "a" * 64})
    for outcome in (missing_manifest, partial_manifest):
        assert outcome["status"] == "BLOCKED_EXTERNAL"
        assert outcome["metrics"] is None
        assert outcome["precondition_passed"] is False
    (EVIDENCE_DIR / "rg017_held_out.json").write_text(json.dumps(
        {"missing": missing_manifest, "partial": partial_manifest}, ensure_ascii=False, indent=2))


def _new_class(c, tenant, owner_id, legacy_id, name):
    class_id = uuid4()
    c.execute("INSERT INTO classes(tenant_id,id,legacy_id,name,school_year,grade) "
              "VALUES(%s,%s,%s,%s,'2026-27',8)", (tenant, class_id, legacy_id, name))
    c.execute("INSERT INTO memberships(tenant_id,id,user_id,class_id,subject,actions,starts_at,ends_at,"
              "granted_by) VALUES(%s,%s,%s,%s,'KHTN',%s,%s,%s,%s)",
              (tenant, uuid4(), owner_id, class_id, ["read", "instruct", "evidence", "instruct"],
               ENROLL_START, ENROLL_END, owner_id))
    return class_id


def _add_students(c, tenant, class_id, prefix, count, start_seat=1):
    students = []
    for index in range(count):
        student_id = uuid4()
        c.execute("INSERT INTO students(tenant_id,id,external_id,display_name,active) VALUES(%s,%s,%s,%s,true)",
                  (tenant, student_id, f"{prefix}-{index:03d}", f"RG018 learner {prefix} {index}"))
        c.execute("INSERT INTO enrollments(tenant_id,id,student_id,class_id,seat,starts_at,ends_at) "
                  "VALUES(%s,%s,%s,%s,%s,%s,%s)",
                  (tenant, uuid4(), student_id, class_id, start_seat + index, ENROLL_START, ENROLL_END))
        students.append(student_id)
    return students


def _new_question(c, tenant, class_id, owner_id, concept):
    question_id, rubric_id, assignment_id = uuid4(), uuid4(), uuid4()
    c.execute("INSERT INTO questions(tenant_id,id,concept_id,title,prompt,expected_outcome,difficulty_level,"
              "current_rubric_version,status,created_by) VALUES(%s,%s,%s,'RG018','mo ta','ket qua','STANDARD',1,"
              "'ACTIVE',%s)", (tenant, question_id, concept, owner_id))
    c.execute("INSERT INTO question_rubrics(tenant_id,id,question_id,version,total_max_score,criteria,created_by) "
              "VALUES(%s,%s,%s,1,10,%s,%s)", (tenant, rubric_id, question_id, Jsonb([]), owner_id))
    c.execute("INSERT INTO assignments(tenant_id,id,class_id,title,question_ids,created_by) "
              "VALUES(%s,%s,%s,'RG018',%s,%s)",
              (tenant, assignment_id, class_id, Jsonb([str(question_id)]), owner_id))
    return assignment_id, question_id, rubric_id


def _record(c, tenant, owner_id, student_id, ids, reviewed_at, score=8, maximum=10,
            state="TEACHER_APPROVED"):
    assignment_id, question_id, rubric_id = ids
    submission_id, evaluation_id = uuid4(), uuid4()
    c.execute("INSERT INTO student_submissions(tenant_id,id,assignment_id,student_id,question_id,rubric_id,"
              "answer_text,question_snapshot,rubric_snapshot,idempotency_key,submitted_at) "
              "VALUES(%s,%s,%s,%s,%s,%s,'ok',%s,%s,%s,%s)",
              (tenant, submission_id, assignment_id, student_id, question_id, rubric_id, Jsonb({}), Jsonb({}),
               str(submission_id), reviewed_at))
    c.execute("INSERT INTO student_evaluations(tenant_id,id,submission_id,total_score,max_score,criteria_scores,"
              "feedback_text,confidence_score,state,reviewed_by,reviewed_at) "
              "VALUES(%s,%s,%s,%s,%s,%s,'ok',0.9,%s,%s,%s)",
              (tenant, evaluation_id, submission_id, score, maximum, Jsonb([]), state, owner_id, reviewed_at))
    return evaluation_id


def _scenario(c, tenant, owner_id, legacy_id, name, enrolled, covered, reviewed_at, concept=CONCEPT):
    class_id = _new_class(c, tenant, owner_id, legacy_id, name)
    students = _add_students(c, tenant, class_id, legacy_id, enrolled)
    ids = _new_question(c, tenant, class_id, owner_id, concept)
    evaluations = {}
    for index in covered:
        if index < len(students):
            evaluations[index] = _record(c, tenant, owner_id, students[index], ids, reviewed_at)
    return {"class_id": class_id, "students": students, "ids": ids, "evaluations": evaluations}


def _snapshot(client, class_id, as_of, concept=CONCEPT):
    response = client.get(f"/api/v1/analytics/class/{class_id}/aggregate-snapshot",
                          params=[("concept_id", concept), ("as_of", as_of.isoformat())])
    assert response.status_code == 200, response.text
    return response.json()


def test_aggregate_boundaries(pg_app):
    client, app, dsn = pg_app
    as_of = datetime(2026, 9, 11, 12, 0, tzinfo=timezone.utc)
    recent = as_of - timedelta(days=1)
    base = datetime(2026, 9, 1, 12, 0, tzinfo=timezone.utc)
    with psycopg.connect(dsn) as c, c.transaction():
        nine = _scenario(c, TENANT, TEACHER, "rg018-nine", "RG018 Nine", 9, range(9), recent)
        seven = _scenario(c, TENANT, TEACHER, "rg018-seven", "RG018 Seven", 10, range(7), recent)
        eight = _scenario(c, TENANT, TEACHER, "rg018-eight", "RG018 Eight", 10, range(8), recent)
        empty = _scenario(c, TENANT, TEACHER, "rg018-empty", "RG018 Empty", 0, [], recent)
        future = _scenario(c, TENANT, TEACHER, "rg018-future", "RG018 Future", 10, range(8), recent)
        _record(c, TENANT, TEACHER, future["students"][8], future["ids"], as_of + timedelta(hours=1))
        boundary = _scenario(c, TENANT, TEACHER, "rg018-boundary", "RG018 Boundary", 10, range(8), base)
        duplicates = _scenario(c, TENANT, TEACHER, "rg018-dupes", "RG018 Dupes", 10, range(8), recent)
        second_ids = _new_question(c, TENANT, duplicates["class_id"], TEACHER, CONCEPT)
        _record(c, TENANT, TEACHER, duplicates["students"][0], second_ids, as_of - timedelta(days=2))
        shared = _scenario(c, TENANT, TEACHER, "rg018-shared", "RG018 Shared", 10, range(8), recent)
        control = _scenario(c, CONTROL_TENANT, CONTROL_TEACHER, "rg018-shared", "RG018 Shared", 4, range(4),
                            recent)

    login(client, "teacher-khtn")

    nine_snapshot = _snapshot(client, nine["class_id"], as_of)
    assert nine_snapshot["state"] == "UNKNOWN"
    assert "TOO_FEW_ENROLLED" in nine_snapshot["reason_codes"]
    assert nine_snapshot["per_concept"][0]["enrolled_count"] == 9
    assert nine_snapshot["per_concept"][0]["eligible_count"] == 9
    assert nine_snapshot["per_concept"][0]["coverage"] == "1"
    assert nine_snapshot["per_concept"][0]["statistics"] is None
    assert nine_snapshot["baseline"]["policy_version"] == "pre-policy-v1"
    assert nine_snapshot["baseline"]["science_status"] == "UNCALIBRATED_PRODUCT_HEURISTICS"

    seven_snapshot = _snapshot(client, seven["class_id"], as_of)
    assert seven_snapshot["state"] == "UNKNOWN"
    assert "LOW_COVERAGE" in seven_snapshot["reason_codes"]
    assert seven_snapshot["per_concept"][0]["coverage"] == "0.7"
    assert seven_snapshot["per_concept"][0]["statistics"] is None

    eight_snapshot = _snapshot(client, eight["class_id"], as_of)
    assert eight_snapshot["state"] == "QUALIFIED"
    assert eight_snapshot["reason_codes"] == []
    assert eight_snapshot["per_concept"][0]["coverage"] == "0.8"
    assert eight_snapshot["per_concept"][0]["statistics"] is not None
    assert eight_snapshot["per_concept"][0]["statistics"]["merged"] is False
    assert eight_snapshot["per_concept"][0]["statistics"]["direct_observation_count"] == 0
    assert eight_snapshot["baseline"] is None

    empty_snapshot = _snapshot(client, empty["class_id"], as_of)
    assert empty_snapshot["state"] == "UNKNOWN"
    assert empty_snapshot["per_concept"][0]["enrolled_count"] == 0
    assert empty_snapshot["per_concept"][0]["coverage"] is None
    assert empty_snapshot["per_concept"][0]["statistics"] is None

    future_snapshot = _snapshot(client, future["class_id"], as_of)
    assert future_snapshot["state"] == "UNKNOWN"
    assert "FUTURE_EVIDENCE_EXCLUDED" in future_snapshot["reason_codes"]
    assert future_snapshot["per_concept"][0]["eligible_count"] == 8

    boundary_ok = _snapshot(client, boundary["class_id"], base + timedelta(days=30))
    assert boundary_ok["state"] == "QUALIFIED"
    assert boundary_ok["per_concept"][0]["eligible_count"] == 8
    boundary_stale = _snapshot(client, boundary["class_id"], base + timedelta(days=30, seconds=1))
    assert boundary_stale["state"] == "UNKNOWN"
    assert "STALE_EVIDENCE" in boundary_stale["reason_codes"]
    assert boundary_stale["per_concept"][0]["eligible_count"] == 0

    duplicates_snapshot = _snapshot(client, duplicates["class_id"], as_of)
    assert duplicates_snapshot["state"] == "QUALIFIED"
    assert duplicates_snapshot["per_concept"][0]["enrolled_count"] == 10
    assert duplicates_snapshot["per_concept"][0]["eligible_count"] == 8

    shared_snapshot = _snapshot(client, shared["class_id"], as_of)
    assert shared_snapshot["per_concept"][0]["enrolled_count"] == 10
    login(client, "control-teacher")
    control_snapshot = _snapshot(client, control["class_id"], as_of)
    assert control_snapshot["per_concept"][0]["enrolled_count"] == 4
    assert control_snapshot["per_concept"][0]["eligible_count"] == 4
    assert "TOO_FEW_ENROLLED" in control_snapshot["reason_codes"]

    login(client, "teacher-khtn")
    learner_values = {str(student) for student in nine["students"] + seven["students"] + eight["students"] +
                      duplicates["students"] + shared["students"]}
    for snapshot in (nine_snapshot, seven_snapshot, eight_snapshot, empty_snapshot, future_snapshot,
                     duplicates_snapshot, shared_snapshot):
        serialized = json.dumps(snapshot, ensure_ascii=False)
        for key, _ in _walk(snapshot):
            assert key not in FORBIDDEN_KEYS, key
        for value in learner_values:
            assert value not in serialized
        assert not re.search(r"rg018-(nine|seven|eight|dupes|shared|boundary)-\d{3}", serialized)

    first = _snapshot(client, eight["class_id"], as_of)
    with psycopg.connect(dsn) as c, c.transaction():
        c.execute("UPDATE student_evaluations SET state='RETRACTED' WHERE id=%s",
                  (eight["evaluations"][0],))
    second = _snapshot(client, eight["class_id"], as_of)
    assert second["cache_key"] != first["cache_key"]
    assert second["state"] == "UNKNOWN"
    with psycopg.connect(dsn) as c, c.transaction():
        _add_students(c, TENANT, eight["class_id"], "rg018-eight-extra", 1, start_seat=11)
    third = _snapshot(client, eight["class_id"], as_of)
    assert third["cache_key"] != second["cache_key"]
