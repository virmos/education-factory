from __future__ import annotations

from collections.abc import Callable

from scripts.build_route_inventory import (
    assess_release,
    build_inventory,
    collect_routes,
    dependency_closure,
    detect_missing_selectors,
    detect_unactionable,
    evaluate_run_history,
    execute_selection,
    index_test_nodes,
    inventory_digest,
    resolve_selector,
    selected_route_inventory,
    verify_selected_execution,
)
from tests.integration._data_harness import emit

FUNCTION = "test_gate_routing"


def _route_inventory() -> None:
    inventory = build_inventory()
    routes = inventory["routes"]
    assert inventory["counts"] == {"features": 30, "feature005_routes": 34,
                                   "feature006_routes": 21, "total": 85}, inventory["counts"]
    for route in routes:
        if route["source"] in {"feature005_route", "feature006_route"}:
            assert route["owner"], route
            assert route["failure_response"], route
            assert route["selector"], route
            assert route["command"], route
    closure = dependency_closure(obligation="Q19")
    selected = selected_route_inventory(routes)
    assert {route["route_id"] for route in selected} == closure, selected
    index = index_test_nodes()
    for route in selected:
        outcome = resolve_selector(route["selector"], index=index)
        assert outcome["ok"] is True, (route, outcome)
    missing = detect_missing_selectors(routes)
    for item in missing:
        assert item["route_id"] and item["reason"], item
    assessment = assess_release(routes)
    assert isinstance(assessment["release_blocked"], bool), assessment
    if missing:
        assert assessment["release_blocked"] is True, assessment
    blocker_ids = {item["route_id"] for item in assessment["blockers"]}
    assert {item["route_id"] for item in missing if item["critical"]} <= blocker_ids, assessment
    emit("cli-envelope", "route_inventory",
         {"counts": inventory["counts"], "digest": inventory_digest(inventory),
          "selected": sorted(closure),
          "missing": sorted(item["route_id"] for item in missing),
          "release_blocked": assessment["release_blocked"]})


def _missing_selector() -> None:
    routes = [dict(route) for route in collect_routes()]
    index = index_test_nodes()
    q19 = next(route for route in routes if route["route_id"] == "Q19")
    q19["selector"] = None
    absent = detect_missing_selectors(routes, index=index)
    assert any(item["route_id"] == "Q19" and item["reason"] == "NO_SELECTOR"
               for item in absent), absent
    assessment = assess_release(routes, index=index)
    assert any(item["route_id"] == "Q19" and item["kind"] == "MISSING_SELECTOR"
               for item in assessment["blockers"]), assessment
    q02 = next(route for route in routes if route["route_id"] == "Q02")
    q02["selector"] = ("tests/integration/test_data_correctness_usability.py"
                       "::test_absent_node[missing]")
    absent = detect_missing_selectors(routes, index=index)
    assert any(item["route_id"] == "Q02" and item["reason"] == "NODE_MISSING"
               for item in absent), absent
    q03 = next(route for route in routes if route["route_id"] == "Q03")
    q03["selector"] = ("tests/integration/test_data_correctness_usability.py"
                       "::test_dataset_inventory[absent_param]")
    absent = detect_missing_selectors(routes, index=index)
    assert any(item["route_id"] == "Q03" and item["reason"] == "PARAM_MISSING"
               for item in absent), absent
    emit("cli-envelope", "missing_selector",
         {"missing": absent, "blockers": assessment["blockers"]})


def _quarantined_critical() -> None:
    routes = collect_routes()
    external = next(route for route in routes
                    if route["source"] == "feature005_route" and not route["critical"])
    index = index_test_nodes()
    quarantined = {"Q19": {"status": "QUARANTINED", "owner": "quality/backend engineer",
                           "expires": "2026-09-21"}}
    blocked = assess_release(routes, quarantined=quarantined, index=index)
    assert any(item["route_id"] == "Q19" and item["kind"] == "QUARANTINED_CRITICAL"
               for item in blocked["blockers"]), blocked
    assert blocked["release_blocked"] is True, blocked
    replaced = assess_release(
        routes, quarantined=quarantined,
        replacements={"Q19": {"deterministic": True,
                              "equivalent": "Q19 deterministic replacement"}},
        index=index)
    assert not any(item["kind"] == "QUARANTINED_CRITICAL"
                   for item in replaced["blockers"]), replaced
    non_critical = assess_release(
        routes, quarantined={external["route_id"]: {"status": "QUARANTINED"}}, index=index)
    assert not any(item["route_id"] == external["route_id"]
                   for item in non_critical["blockers"]), non_critical
    emit("cli-envelope", "quarantined_critical",
         {"external_route": external["route_id"], "blockers": blocked["blockers"],
          "replacement_clear": [item for item in replaced["blockers"]
                                if item["kind"] == "QUARANTINED_CRITICAL"]})


def _first_failure_retained() -> None:
    flaky = evaluate_run_history([
        {"run": "r1", "result": "FAIL", "code_changed": False},
        {"run": "r2", "result": "PASS", "code_changed": False},
    ])
    assert flaky["flaky"] is True, flaky
    assert flaky["first_failure_retained"] is True, flaky
    assert flaky["accepted"] is False, flaky
    clean = evaluate_run_history([{"run": "r1", "result": "PASS", "code_changed": False}])
    assert clean["accepted"] is True and clean["first_failure_retained"] is False, clean
    failed = evaluate_run_history([
        {"run": "r1", "result": "FAIL", "code_changed": False},
        {"run": "r2", "result": "FAIL", "code_changed": False},
    ])
    assert failed["accepted"] is False and failed["first_failure_retained"] is True, failed
    skipped = evaluate_run_history([
        {"run": "r1", "result": "SKIP", "code_changed": False},
        {"run": "r2", "result": "PASS", "code_changed": False},
    ])
    assert skipped["accepted"] is False and skipped["first_failure_retained"] is True, skipped
    emit("cli-envelope", "first_failure_retained",
         {"flaky": flaky, "clean": clean, "failed": failed, "skipped": skipped})


def _owner_response() -> None:
    routes = collect_routes()
    unactionable = detect_unactionable(routes)
    assert unactionable["missing_owner"] == [], unactionable
    assert unactionable["missing_failure_response"] == [], unactionable
    for route in routes:
        if route["source"] == "feature006_route" or (
                route["source"] == "feature005_route" and route["critical"]):
            assert route["owner"], route
            assert route["failure_response"], route
    mutated = [dict(route) for route in routes]
    target = next(route for route in mutated if route["route_id"] == "Q19")
    target["owner"] = None
    detected = detect_unactionable(mutated)
    assert detected["missing_owner"] == ["Q19"], detected
    assessment = assess_release(mutated)
    assert any(item["route_id"] == "Q19" and item["kind"] == "UNACTIONABLE"
               for item in assessment["blockers"]), assessment
    emit("cli-envelope", "owner_response",
         {"owners": len(routes), "detected": detected,
          "release_blocked": assessment["release_blocked"]})


def _complete_control() -> None:
    first = build_inventory()
    second = build_inventory()
    assert inventory_digest(first) == inventory_digest(second)
    selected = selected_route_inventory(first["routes"])
    assert selected, selected
    for route in selected:
        assert route["owner"] and route["failure_response"], route
        assert route["selector"] and route["command"], route
    executed = execute_selection(selected)
    assert all(item["result"] == "PASS" for item in executed), executed
    outcome = verify_selected_execution(selected, executed)
    assert outcome["complete"] is True, outcome
    assert outcome["missing"] == [] and outcome["skipped"] == [] and outcome["failed"] == [], outcome
    tampered = [item for item in executed if item["route_id"] != "Q02"]
    silent_skip = verify_selected_execution(selected, tampered)
    assert silent_skip["complete"] is False, silent_skip
    assert "Q02" in silent_skip["missing"], silent_skip
    emit("cli-envelope", "complete_control",
         {"selected": [route["route_id"] for route in selected],
          "digest": inventory_digest(first),
          "executed": [item["route_id"] for item in executed],
          "silent_skip_detected": silent_skip["missing"]})


CASES: dict[str, Callable[[], None]] = {
    "route_inventory": _route_inventory,
    "missing_selector": _missing_selector,
    "quarantined_critical": _quarantined_critical,
    "first_failure_retained": _first_failure_retained,
    "owner_response": _owner_response,
    "complete_control": _complete_control,
}
