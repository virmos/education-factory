#!/usr/bin/env python3
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OWNER = "quality/backend engineer"
DEFAULT_FAILURE_RESPONSE = (
    "Keep affected obligation unqualified; retain failing artifact, repair and rerun "
    "exact scenario plus nearest control."
)
SCHEMA_VERSION = "route-inventory-v1"
OBLIGATIONS = "specs/006-data-correctness-usability/obligations.json"
FEATURE005_OBLIGATIONS = "specs/005-competitive-mvc/obligations.json"


def _read_json(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _first_check(feature: dict) -> tuple[str | None, list[str] | None]:
    commands = feature.get("commands") or []
    for prefix in ("tests/", "scripts/"):
        for command in commands:
            for token in command:
                if isinstance(token, str) and token.startswith(prefix):
                    return token, list(command)
    if commands:
        return None, list(commands[0])
    return None, None


def _route(route_id: str, source: str, title: str, owner, failure_response, selector, command,
           *, scope, release_blocking, critical) -> dict:
    return {
        "route_id": route_id,
        "source": source,
        "title": title,
        "owner": owner or None,
        "failure_response": failure_response or None,
        "selector": selector or None,
        "command": list(command) if command else None,
        "scope": scope,
        "release_blocking": bool(release_blocking),
        "critical": bool(critical),
    }


def collect_routes(root: Path = ROOT) -> list[dict]:
    feature_list = _read_json(Path(root) / "feature_list.json")
    f6 = {entry["id"]: entry for entry in _read_json(Path(root) / OBLIGATIONS)["obligations"]}
    f5 = {entry["id"]: entry for entry in _read_json(Path(root) / FEATURE005_OBLIGATIONS)["obligations"]}
    routes: list[dict] = []
    for feature in feature_list.get("features", []):
        selector, command = _first_check(feature)
        routes.append(_route(
            feature["id"], "feature", feature.get("id", ""), feature.get("owner"),
            feature.get("failure_response"), selector, command, scope="FEATURE",
            release_blocking=feature.get("release_blocking"),
            critical=feature.get("release_blocking")))
    for entry in feature_list.get("feature005_routes", {}).get("routes", []):
        oid = entry["obligation_id"]
        source = f5.get(oid, {})
        critical = entry.get("scope") == "LOCAL"
        routes.append(_route(
            oid, "feature005_route", entry.get("title", oid),
            source.get("owner") or DEFAULT_OWNER,
            source.get("failure_response") or DEFAULT_FAILURE_RESPONSE,
            entry.get("evaluator_selector"),
            entry.get("verification_command") or entry.get("evaluator_command"),
            scope=entry.get("scope"), release_blocking=critical, critical=critical))
    for entry in feature_list.get("feature006_routes", {}).get("routes", []):
        oid = entry["obligation_id"]
        source = f6.get(oid, {})
        routes.append(_route(
            oid, "feature006_route", entry.get("title", oid),
            source.get("owner") or entry.get("owner") or DEFAULT_OWNER,
            source.get("failure_response") or entry.get("failure_response") or DEFAULT_FAILURE_RESPONSE,
            source.get("evaluator_selector") or entry.get("evaluator_selector"),
            source.get("verification_command") or entry.get("verification_command"),
            scope=entry.get("scope"), release_blocking=True, critical=True))
    return routes


def _module_ast(path: Path):
    try:
        return ast.parse(Path(path).read_text(encoding="utf-8"))
    except (OSError, SyntaxError, ValueError):
        return None


def _module_functions(path: Path) -> set[str]:
    tree = _module_ast(path)
    if tree is None:
        return set()
    return {node.name for node in tree.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}


def _module_bindings(path: Path) -> dict[str, object]:
    tree = _module_ast(path)
    if tree is None:
        return {}
    bindings: dict[str, object] = {}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    bindings[target.id] = node.value
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            bindings[node.target.id] = node.value
    return bindings


def _literal(node):
    if node is None:
        return None
    try:
        return ast.literal_eval(node)
    except (ValueError, SyntaxError):
        return None


def _dict_keys(node) -> set[str]:
    if isinstance(node, ast.Dict):
        return {key.value for key in node.keys
                if isinstance(key, ast.Constant) and isinstance(key.value, str)}
    return set()


def index_test_nodes(root: Path = ROOT) -> dict:
    base = Path(root)
    index: dict[str, dict] = {}
    for path in sorted(base.glob("tests/**/test_*.py")):
        rel = str(path.relative_to(base))
        entry = index.setdefault(rel, {"functions": set(), "params": {}})
        entry["functions"].update(_module_functions(path))
    data_test = "tests/integration/test_data_correctness_usability.py"
    data_entry = index.setdefault(data_test, {"functions": set(), "params": {}})
    for path in sorted((base / "tests/integration").glob("_data_q*.py")):
        bindings = _module_bindings(path)
        function = _literal(bindings.get("FUNCTION"))
        if not function:
            continue
        data_entry["functions"].add(function)
        data_entry["params"][function] = _dict_keys(bindings.get("CASES"))
    cm_test = "tests/integration/test_competitive_mvc.py"
    cm_entry = index.setdefault(cm_test, {"functions": set(), "params": {}})
    for path in sorted((base / "tests/integration").glob("_competitive_cm*.py")):
        function = f"test_{path.stem.removeprefix('_competitive_')}"
        cm_entry["functions"].add(function)
        cm_entry["params"][function] = _dict_keys(_module_bindings(path).get("CASES"))
    return index


def resolve_selector(selector: str | None, root: Path = ROOT, index: dict | None = None) -> dict:
    if not selector:
        return {"ok": False, "reason": "NO_SELECTOR"}
    index = index if index is not None else index_test_nodes(root)
    path_part, sep, node = selector.partition("::")
    file_path = Path(root) / path_part
    if not file_path.is_file():
        return {"ok": False, "reason": "FILE_MISSING", "selector": selector}
    if not sep or not node:
        return {"ok": True, "reason": None, "selector": selector, "param": None}
    name, _, rest = node.partition("[")
    param = rest[:-1] if rest.endswith("]") else None
    entry = index.get(path_part)
    if entry is None:
        return {"ok": False, "reason": "FILE_NOT_INDEXED", "selector": selector}
    if name not in entry["functions"]:
        return {"ok": False, "reason": "NODE_MISSING", "selector": selector}
    params = entry["params"].get(name)
    if param is not None and params and param not in params:
        return {"ok": False, "reason": "PARAM_MISSING", "selector": selector, "param": param}
    return {"ok": True, "reason": None, "selector": selector, "param": param}


def detect_missing_selectors(routes: list[dict], root: Path = ROOT, index: dict | None = None) -> list[dict]:
    index = index if index is not None else index_test_nodes(root)
    missing: list[dict] = []
    for route in routes:
        outcome = resolve_selector(route.get("selector"), root, index)
        if outcome["ok"]:
            continue
        missing.append({"route_id": route["route_id"], "critical": route["critical"],
                        "selector": route.get("selector"), "reason": outcome["reason"]})
    return missing


def detect_unactionable(routes: list[dict]) -> dict:
    return {
        "missing_owner": [route["route_id"] for route in routes if not route["owner"]],
        "missing_failure_response": [route["route_id"] for route in routes
                                     if not route["failure_response"]],
    }


def _quarantine_status(value) -> str | None:
    if isinstance(value, dict):
        return value.get("status")
    return value


def assess_release(routes: list[dict], *, root: Path = ROOT, quarantined: dict | None = None,
                   replacements: dict | None = None, index: dict | None = None) -> dict:
    quarantined = quarantined or {}
    replacements = replacements or {}
    missing = detect_missing_selectors(routes, root, index)
    missing_by_id = {item["route_id"]: item for item in missing}
    unactionable = detect_unactionable(routes)
    blockers: list[dict] = []
    for route in routes:
        route_id = route["route_id"]
        if not route["critical"]:
            continue
        if route_id in missing_by_id:
            blockers.append({"route_id": route_id, "kind": "MISSING_SELECTOR",
                             "reason": missing_by_id[route_id]["reason"]})
        if not route["owner"] or not route["failure_response"]:
            blockers.append({"route_id": route_id, "kind": "UNACTIONABLE"})
        if route_id in quarantined and _quarantine_status(quarantined[route_id]) == "QUARANTINED":
            replacement = replacements.get(route_id) or {}
            if not replacement.get("deterministic"):
                blockers.append({"route_id": route_id, "kind": "QUARANTINED_CRITICAL"})
    return {"release_blocked": bool(blockers), "blockers": blockers,
            "missing_selectors": missing, "unactionable": unactionable}


def dependency_closure(root: Path = ROOT, obligation: str = "Q19") -> set[str]:
    payload = _read_json(Path(root) / OBLIGATIONS)
    by_id = {entry["id"]: entry for entry in payload["obligations"]}
    seen: set[str] = set()
    stack = [obligation]
    while stack:
        oid = stack.pop()
        if oid in seen:
            continue
        seen.add(oid)
        for dependency in by_id.get(oid, {}).get("dependencies", []):
            stack.append(dependency)
    return seen


def selected_route_inventory(routes: list[dict], obligation: str = "Q19",
                             root: Path = ROOT) -> list[dict]:
    ids = dependency_closure(root, obligation)
    present = {route["route_id"] for route in routes}
    missing = ids - present
    if missing:
        raise ValueError(f"selected routes missing from inventory: {sorted(missing)}")
    return [route for route in routes if route["route_id"] in ids]


def dry_run_selection(routes: list[dict], root: Path = ROOT, index: dict | None = None) -> list[dict]:
    index = index if index is not None else index_test_nodes(root)
    results: list[dict] = []
    for route in routes:
        outcome = resolve_selector(route.get("selector"), root, index)
        command = route.get("command") or []
        ok = bool(outcome["ok"]) and bool(command)
        results.append({"route_id": route["route_id"], "selector": route.get("selector"),
                        "result": "PASS" if ok else "FAIL", "reason": outcome.get("reason"),
                        "command_present": bool(command)})
    return results


def execute_selection(routes: list[dict], root: Path = ROOT, timeout: int = 180) -> list[dict]:
    results: list[dict] = []
    for route in routes:
        selector = route.get("selector")
        command = route.get("command") or []
        if not selector or "::" not in selector or not command:
            results.append({"route_id": route["route_id"], "result": "FAIL",
                            "reason": "NO_SELECTOR_OR_COMMAND"})
            continue
        try:
            process = subprocess.run([str(root / ".venv/bin/pytest"), "-q", "--collect-only", selector],
                                     cwd=root, capture_output=True, text=True, timeout=timeout, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            results.append({"route_id": route["route_id"], "result": "FAIL", "reason": str(exc)})
            continue
        collected = "collected" in (process.stdout + process.stderr)
        ok = process.returncode == 0 and collected
        results.append({"route_id": route["route_id"], "result": "PASS" if ok else "FAIL",
                        "exit_code": process.returncode,
                        "reason": None if ok else "COLLECTION_FAILED"})
    return results


def verify_selected_execution(selected: list[dict], executed: list[dict]) -> dict:
    selected_ids = [route["route_id"] for route in selected]
    executed_by_id = {entry["route_id"]: entry for entry in executed}
    missing = [route_id for route_id in selected_ids if route_id not in executed_by_id]
    extra = [route_id for route_id in executed_by_id if route_id not in selected_ids]
    skipped = [route_id for route_id, entry in executed_by_id.items()
               if str(entry.get("result")).upper() in {"SKIP", "SKIPPED"}]
    failed = [route_id for route_id, entry in executed_by_id.items()
              if str(entry.get("result")).upper() not in {"PASS", "READY"}]
    complete = not (missing or extra or skipped or failed)
    return {"complete": complete, "missing": missing, "extra": extra,
            "skipped": skipped, "failed": failed}


def evaluate_run_history(history: list[dict]) -> dict:
    first_failure = next((entry for entry in history
                          if str(entry.get("result")).upper() != "PASS"), None)
    last = str(history[-1].get("result")).upper() if history else "MISSING"
    unchanged = all(not entry.get("code_changed") for entry in history)
    flaky = first_failure is not None and last == "PASS" and unchanged
    retained = first_failure is not None
    accepted = bool(history) and last == "PASS" and not retained
    return {"flaky": flaky, "first_failure_retained": retained, "accepted": accepted,
            "last": last, "runs": len(history)}


def build_inventory(root: Path = ROOT) -> dict:
    routes = collect_routes(root)
    counts = {
        "features": sum(1 for route in routes if route["source"] == "feature"),
        "feature005_routes": sum(1 for route in routes if route["source"] == "feature005_route"),
        "feature006_routes": sum(1 for route in routes if route["source"] == "feature006_route"),
    }
    counts["total"] = len(routes)
    return {"schema_version": SCHEMA_VERSION, "counts": counts, "routes": routes}


def inventory_digest(inventory: dict) -> str:
    payload = json.dumps(inventory["routes"], sort_keys=True, separators=(",", ":"),
                         ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the actionable mapped-check route inventory.")
    parser.add_argument("--obligation", default="Q19")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    inventory = build_inventory()
    routes = inventory["routes"]
    missing = detect_missing_selectors(routes)
    assessment = assess_release(routes)
    selected = selected_route_inventory(routes, args.obligation)
    executed = dry_run_selection(selected)
    execution = verify_selected_execution(selected, executed)
    summary = {
        "schema_version": SCHEMA_VERSION,
        "counts": inventory["counts"],
        "digest": inventory_digest(inventory),
        "selected": [route["route_id"] for route in selected],
        "execution_complete": execution["complete"],
        "missing_selectors": sorted(item["route_id"] for item in missing),
        "release_blocked": assessment["release_blocked"],
        "blockers": len(assessment["blockers"]),
    }
    print(json.dumps({"summary": summary, "routes": routes} if args.json else summary,
                     indent=2, ensure_ascii=False))
    if args.check and (assessment["release_blocked"] or not execution["complete"]):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
