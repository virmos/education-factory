from __future__ import annotations

import copy
import json
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from uuid import UUID

import psycopg
from psycopg.rows import dict_row

from scripts import build_scoring_coverage as coverage
from scripts.seed_mvc import fixture_id
from tests.integration._data_harness import emit, login, pg

FUNCTION = "test_coverage_oracles"
ROOT = Path(__file__).resolve().parents[2]
CONTRACT = ROOT / "tests/fixtures/scoring/scoring_coverage_v1.contract.json"
DATASET = ROOT / "tests/fixtures/scoring/scoring_coverage_v1.jsonl"
TENANT = fixture_id("school-demo")
CLASS_8A1 = fixture_id("class-8a1")
AUTHOR = "teacher-khtn"
REVIEWERS = ("teacher-math", "lead")
ADJUDICATOR = "admin"


def _user_id(subject: str) -> str:
    return str(fixture_id(f"school-demo:{subject}"))


def _rows(dsn, sql: str, params=()):
    with psycopg.connect(dsn, row_factory=dict_row) as connection:
        return connection.execute(sql, params).fetchall()


def _cli(directory, rows, contract_path=CONTRACT) -> dict:
    data = Path(directory) / "dataset.jsonl"
    output = Path(directory) / "report.json"
    coverage.write_rows(data, rows)
    command = [sys.executable, str(ROOT / "scripts/build_scoring_coverage.py"),
               "--contract", str(contract_path), "--dataset", str(data), "--output", str(output)]
    process = subprocess.run(command, capture_output=True, text=True, cwd=ROOT)
    assert process.returncode == 0, process.stderr
    return json.loads(output.read_text(encoding="utf-8"))


def _report() -> dict:
    return coverage.build_coverage_report(coverage.load_contract(CONTRACT), coverage.load_rows(DATASET))


def _cell(report: dict, cell_id: str) -> dict:
    return next(cell for cell in report["cells"] if cell["cell_id"] == cell_id)


def _cell_id(family: str) -> str:
    return f"CM-{family}"


def _family_rows(rows: list[dict], family: str) -> list[dict]:
    return [row for row in rows if row["concept_family"] == family]


def _family_source_families(rows: list[dict], family: str) -> list[str]:
    return sorted({row["source_family"] for row in _family_rows(rows, family)
                   if row.get("independent") is True})


def _rule(contract: dict, family: str) -> dict:
    return next(rule for rule in contract["deterministic_rules"] if rule["concept_family"] == family)


def _exercise(family: str) -> None:
    rows = coverage.load_rows(DATASET)
    with tempfile.TemporaryDirectory() as directory:
        report = _cli(directory, rows)
        cell = _cell(report, _cell_id(family))
        assert cell["covered"] is True, (family, cell)
        assert cell["independent_family_count"] >= report["min_independent_families"], cell
        assert cell["complete_pairs"], cell
        assert cell["oracle_mismatches"] == [], cell
        assert cell["wrong_count"] >= 1 and cell["control_count"] >= 1, cell

        without_control = [row for row in rows if not (row["concept_family"] == family
                                                       and row["role"] == "control")]
        degraded = _cli(directory, without_control)
        degraded_cell = _cell(degraded, _cell_id(family))
        assert degraded_cell["covered"] is False, degraded_cell
        assert "NO_COMPLETE_WRONG_CONTROL_PAIR" in degraded_cell["reasons"], degraded_cell

        families = _family_source_families(rows, family)
        thin_rows = [row for row in rows if not (row["concept_family"] == family
                                                 and row["source_family"] == families[-1])]
        thin = _cli(directory, thin_rows)
        thin_cell = _cell(thin, _cell_id(family))
        assert thin_cell["covered"] is False, thin_cell
        assert "INDEPENDENT_FAMILIES_BELOW_MIN" in thin_cell["reasons"], thin_cell

        mismatched = copy.deepcopy(rows)
        control = next(row for row in mismatched if row["concept_family"] == family
                       and row["role"] == "control")
        control["expected"] = dict(control["expected"],
                                   verdict="REJECT" if control["expected"]["verdict"] == "ACCEPT" else "ACCEPT")
        corrupt = _cli(directory, mismatched)
        corrupt_cell = _cell(corrupt, _cell_id(family))
        assert corrupt_cell["covered"] is False, corrupt_cell
        assert "ORACLE_DECLARED_MISMATCH" in corrupt_cell["reasons"], corrupt_cell

        emit("cli-envelope", family,
             {"cell": cell, "degraded_reasons": degraded_cell["reasons"],
              "thin_reasons": thin_cell["reasons"], "mismatch_reasons": corrupt_cell["reasons"]})


def _round_payload(key: str, family: str, contract: dict, rows: list[dict]) -> tuple[dict, dict, dict]:
    rule = _rule(contract, family)
    by_id = {row["case_id"]: row for row in rows}
    failing, control = by_id[rule["failing_example_id"]], by_id[rule["nearest_valid_control_id"]]
    payload = {
        "class_id": str(CLASS_8A1),
        "title": f"Đợt duyệt coverage {family}",
        "items": [
            {"content": {"question": failing["question"], "answer": failing["answer"]},
             "author_id": _user_id(AUTHOR), "model_label": {"value": "AUTO-REJECT"}},
            {"content": {"question": control["question"], "answer": control["answer"]},
             "author_id": _user_id(AUTHOR), "model_label": {"value": "AUTO-ACCEPT"}},
        ],
        "reviewer_ids": [_user_id(subject) for subject in REVIEWERS],
        "adjudicator_ids": [_user_id(ADJUDICATOR)],
        "idempotency_key": key,
    }
    return payload, failing, control


def _label_admission(family: str = "numeric_units") -> None:
    contract = coverage.load_contract(CONTRACT)
    rows = coverage.load_rows(DATASET)
    payload, failing, control = _round_payload(f"q05-{family}", family, contract, rows)
    expected_label = {failing["answer"]: "REJECT", control["answer"]: "ACCEPT"}
    api_trace: list[dict] = []
    with pg() as (client, _app, dsn):
        login(client, AUTHOR)
        created = client.post("/api/v1/data-reviews/rounds", json=payload,
                              headers={"Idempotency-Key": payload["idempotency_key"]})
        assert created.status_code == 201, created.text
        api_trace.append({"method": "POST", "path": "/api/v1/data-reviews/rounds",
                          "status": created.status_code})
        round_id = created.json()["round"]["id"]
        for subject in REVIEWERS:
            login(client, subject)
            items = client.get(f"/api/v1/data-reviews/rounds/{round_id}/items")
            assert items.status_code == 200, items.text
            for item in items.json()["items"]:
                commit_key = f"q05-{subject}-{item['id']}"
                committed = client.post(
                    f"/api/v1/data-reviews/rounds/{round_id}/commit",
                    json={"item_id": item["id"],
                          "label": {"value": expected_label[item["content"]["answer"]]},
                          "expected_revision": 0, "idempotency_key": commit_key},
                    headers={"Idempotency-Key": commit_key})
                assert committed.status_code == 201, committed.text
            api_trace.append({"method": "GET", "path": f"/api/v1/data-reviews/rounds/{round_id}/items",
                              "status": items.status_code})
            api_trace.append({"method": "POST", "path": f"/api/v1/data-reviews/rounds/{round_id}/commit",
                              "status": 201})
        login(client, REVIEWERS[0])
        revealed = client.post(f"/api/v1/data-reviews/rounds/{round_id}/reveal", json={})
        assert revealed.status_code == 200, revealed.text
        api_trace.append({"method": "POST", "path": f"/api/v1/data-reviews/rounds/{round_id}/reveal",
                          "status": revealed.status_code})
        votes = _rows(dsn,
                      "SELECT v.item_id,v.reviewer_id,v.label,v.sealed "
                      "FROM data_review_votes v JOIN data_review_items i ON i.id=v.item_id "
                      "WHERE v.tenant_id=%s AND i.round_id=%s ORDER BY v.item_id",
                      (TENANT, UUID(round_id)))
        assert len(votes) == 4, votes
        assert all(row["sealed"] is True for row in votes), votes
        assert len({str(row["reviewer_id"]) for row in votes}) == 2, votes
        items = revealed.json()["items"]
        answers = {item["id"]: item["content"]["answer"] for item in items}
        for row in votes:
            assert row["label"]["value"] == expected_label[answers[str(row["item_id"])]], row
        round_row = _rows(dsn, "SELECT status FROM data_review_rounds WHERE tenant_id=%s AND id=%s",
                          (TENANT, UUID(round_id)))[0]
        assert round_row["status"] == "REVEALED", round_row
        emit("api-trace", "nearest_valid_pairs", api_trace)
        emit("db-readback", "nearest_valid_pairs",
             {"round_status": round_row["status"],
              "votes": [{"item_id": str(row["item_id"]), "reviewer_id": str(row["reviewer_id"]),
                         "label": row["label"], "sealed": row["sealed"]} for row in votes],
              "failing_answer": failing["answer"], "control_answer": control["answer"]})


def _numeric_units() -> None:
    _exercise("numeric_units")


def _symbolic_equivalence() -> None:
    _exercise("symbolic_equivalence")


def _partial_credit() -> None:
    _exercise("partial_credit")


def _negation_hedging() -> None:
    _exercise("negation_hedging")


def _mixed_clauses() -> None:
    _exercise("mixed_clauses")


def _prompt_injection() -> None:
    _exercise("prompt_injection")


def _unicode_latex() -> None:
    _exercise("unicode_latex")


def _missing_slice() -> None:
    rows = coverage.load_rows(DATASET)
    with tempfile.TemporaryDirectory() as directory:
        complete = _cli(directory, rows)
        assert complete["coverage_status"] == "COMPLETE", complete
        assert complete["quality_claim"] == "SCOPED_COMPLETE", complete
        assert complete["uncovered_cells"] == [], complete["uncovered_cells"]
        assert complete["missing_slices"] == [], complete["missing_slices"]

        without_numeric = [row for row in rows if row["concept_family"] != "numeric_units"]
        blocked = _cli(directory, without_numeric)
        assert blocked["coverage_status"] == "BLOCKED", blocked
        assert blocked["quality_claim"] == "BLOCKED_MISSING_SLICE", blocked
        assert blocked["quality_claim"] != "SCOPED_COMPLETE", blocked
        assert {"dimension": "concept_family", "value": "numeric_units"} in blocked["missing_slices"], blocked

        templated = ([row for row in rows if row["concept_family"] != "numeric_units"]
                     + coverage.synthetic_templated_rows(6136))
        wrong_behavior = _cli(directory, templated)
        numeric = _cell(wrong_behavior, _cell_id("numeric_units"))
        assert numeric["row_count"] == 6136, numeric
        assert numeric["independent_family_count"] < wrong_behavior["min_independent_families"], numeric
        assert numeric["covered"] is False, numeric
        assert "INDEPENDENT_FAMILIES_BELOW_MIN" in numeric["reasons"], numeric
        assert wrong_behavior["coverage_status"] != "COMPLETE", wrong_behavior
        assert wrong_behavior["quality_claim"] != "SCOPED_COMPLETE", wrong_behavior

        emit("cli-envelope", "missing_slice",
             {"complete": complete["coverage_status"], "blocked": blocked["quality_claim"],
              "missing_slices": blocked["missing_slices"], "templated_rows": numeric["row_count"],
              "templated_families": numeric["independent_family_count"],
              "templated_status": wrong_behavior["coverage_status"]})


def _nearest_valid_pairs() -> None:
    contract = coverage.load_contract(CONTRACT)
    rows = coverage.load_rows(DATASET)
    with tempfile.TemporaryDirectory() as directory:
        report = _cli(directory, rows)
        assert report["coverage_status"] == "COMPLETE", report
        for rule in report["deterministic_rules"]:
            assert rule["complete"] is True, rule
            assert rule["failing_verdict"] == "REJECT", rule
            assert rule["control_verdict"] == "ACCEPT", rule
        for family in [rule["concept_family"] for rule in contract["deterministic_rules"]]:
            cell = _cell(report, _cell_id(family))
            assert cell["covered"] is True, (family, cell)

        corrupted = copy.deepcopy(rows)
        failing = next(row for row in corrupted if row["case_id"] == "cov-pair-numeric_units-a-wrong")
        failing["answer"] = "Quãng đường vật đi được là 2 m."
        bad = _cli(directory, corrupted)
        rule = next(row for row in bad["deterministic_rules"] if row["rule_id"] == "rule-pair-numeric_units-a")
        assert rule["complete"] is False, rule
        assert rule["failing_verdict"] == "ACCEPT", rule

        displaced = copy.deepcopy(rows)
        control = next(row for row in displaced if row["case_id"] == "cov-pair-numeric_units-a-control")
        control["target"] = "Quãng đường vật đi được là 3 m."
        distant = _cli(directory, displaced)
        distance_rule = next(row for row in distant["deterministic_rules"]
                             if row["rule_id"] == "rule-pair-numeric_units-a")
        assert distance_rule["complete"] is False, distance_rule

        _label_admission("numeric_units")
        emit("cli-envelope", "nearest_valid_pairs",
             {"rules": report["deterministic_rules"], "corrupted_reason": rule["reason"],
              "distant_reason": distance_rule["reason"]})


CASES: dict[str, Callable[[], None]] = {
    "numeric_units": _numeric_units,
    "symbolic_equivalence": _symbolic_equivalence,
    "partial_credit": _partial_credit,
    "negation_hedging": _negation_hedging,
    "mixed_clauses": _mixed_clauses,
    "prompt_injection": _prompt_injection,
    "unicode_latex": _unicode_latex,
    "missing_slice": _missing_slice,
    "nearest_valid_pairs": _nearest_valid_pairs,
}
