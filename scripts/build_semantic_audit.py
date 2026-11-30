#!/usr/bin/env python3
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "specs/002-lesson-plan-generator/obligations.json"
SPEC = ROOT / "specs/002-lesson-plan-generator/spec.md"
PLAN = ROOT / "specs/002-lesson-plan-generator/plan.md"
OUT_DIR = ROOT / "evidence/remaining-gaps-w0"
OUT_FILE = OUT_DIR / "semantic_audit.json"
RUNS_FILE = OUT_DIR / "selector_runs.json"

REQUIRED_FIELDS = [
    "obligation_id",
    "clause_path",
    "clause_hash",
    "selector",
    "intended_selector",
    "assertion_ids",
    "fixture_hash",
    "boundary",
    "property",
    "expected_value",
    "wrong_behavior",
    "nearest_control",
    "owner",
    "status",
    "run_id",
    "rejection_receipt",
    "rejection_reason",
    "reviewer_id",
]

STATUSES = {"ENFORCED", "PARTIAL", "MISBOUND", "MISSING", "BLOCKED_PREREQUISITE"}

LATENCY_TOKENS = re.compile(r"p95|p99|latency|perf_counter|percentile")
PROVENANCE_TOKENS = re.compile(r"provenance|\bahp\b|expert-elicited|expert panel|dissent|consistency|\bcr\s*<|matrices")
LEARNING_TOKENS = re.compile(
    r"holdout|acceptance registry|promotion registry|admissible|training/reflection|learning event"
    r"|public/derived transfer|gate \+ holdout|gate\+holdout"
)
DISPATCH_TOKENS = re.compile(
    r"runtime model scoring|model scorer|forbidden dispatch|dispatch/writes|learner evidence"
    r"|auto-grading|auto_grading|library/sibling cannot write"
)

STAR = {
    "O85": ("latency_budget", "LATENCY", "selector asserts vector equality; no timing or percentile samples"),
    "O96": ("expert_provenance", "PROVENANCE", "selector does not reject absent expert provenance; vector equality only"),
    "O100": (
        "admissible_learning_events",
        "LEARNING",
        "selector checks recommendation binding, not training/reflection gate or holdout admission",
    ),
    "O101": (
        "forbidden_dispatch_writes",
        "DISPATCH",
        "selector does not observe zero forbidden dispatch or learner-evidence writes",
    ),
}


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_ledger(path: Path = LEDGER) -> list[dict]:
    document = json.loads(path.read_text())
    rows = document["obligations"]
    ids = [row["id"] for row in rows]
    expected = [f"O{i:02}" for i in range(1, len(rows) + 1)]
    if ids != expected:
        raise ValueError("ledger ids are missing, duplicated or out of order")
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate obligation identifiers")
    return rows


def planned_selectors(plan_path: Path = PLAN) -> dict[str, str]:
    mapping: dict[str, str] = {}
    pattern = re.compile(r"^\| (O\d{2,3}) \|.*?\| `([^`]+)` \|")
    for line in plan_path.read_text().splitlines():
        match = pattern.match(line)
        if match:
            mapping[match.group(1)] = match.group(2)
    return mapping


def clause_index() -> dict[str, tuple[str, str]]:
    spec = SPEC.read_text()
    plan = PLAN.read_text()
    index: dict[str, tuple[str, str]] = {}
    for match in re.finditer(r"\*\*((?:FR|NFR|AR|ER|EC|D|TL|SC)-\d{2,3})", spec):
        index.setdefault(match.group(1), (str(SPEC.relative_to(ROOT)), match.group(1)))
    for match in re.finditer(r"\|\s*((?:TL|SC|ER|EC|D)-\d{2,3})\s*\|", spec):
        index.setdefault(match.group(1), (str(SPEC.relative_to(ROOT)), match.group(1)))
    for match in re.finditer(r"^#{1,3} (A\d\.\d)", plan, re.M):
        index[match.group(1)] = (str(PLAN.relative_to(ROOT)), match.group(1))
    for match in re.finditer(r"^\| (O\d{2,3}) \|", plan, re.M):
        index.setdefault(match.group(1), (str(PLAN.relative_to(ROOT)), match.group(1)))
    return index


def parse_selector(selector: str) -> tuple[Path, str]:
    path_part, _, name = selector.partition("::")
    return ROOT / path_part, name


def function_info(selector: str) -> dict:
    path, name = parse_selector(selector)
    info = {
        "file_exists": path.is_file(),
        "function_exists": False,
        "assertion_ids": [],
        "embedded_mutant": False,
        "collects": False,
        "body": "",
    }
    if not path.is_file():
        return info
    source = path.read_text()
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return info
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name:
            info["function_exists"] = True
            info["body"] = ast.get_source_segment(source, node) or ""
            counter = 0
            for child in ast.walk(node):
                if isinstance(child, ast.Assert):
                    counter += 1
                    info["assertion_ids"].append(f"{name}:assert_{counter:04d}")
                    if isinstance(child.test, ast.Compare):
                        for comparator in [child.test.left, *child.test.comparators]:
                            if _is_negative_expectation(comparator):
                                info["embedded_mutant"] = True
                    if _contains_raises(child.test):
                        info["embedded_mutant"] = True
                if isinstance(child, ast.With):
                    for item in child.items:
                        if _is_pytest_raises(item.context_expr):
                            counter += 1
                            info["assertion_ids"].append(f"{name}:raises_{counter:04d}")
                            info["embedded_mutant"] = True
            info["collects"] = bool(info["assertion_ids"]) or "assert " in info["body"]
            break
    return info


def _is_negative_expectation(node: ast.AST) -> bool:
    if isinstance(node, ast.Constant) and isinstance(node.value, int):
        return 400 <= node.value < 500
    return False


def _contains_raises(node: ast.AST) -> bool:
    return any(_is_pytest_raises(child) for child in ast.walk(node) if isinstance(child, ast.Call))


def _is_pytest_raises(node: ast.AST) -> bool:
    if not isinstance(node, ast.Call):
        return False
    func = node.func
    return isinstance(func, ast.Attribute) and func.attr == "raises"


def property_kind(row: dict) -> str:
    corpus = " ".join([row.get("oracle", ""), row.get("wrong_implementation", "")]).lower()
    if LATENCY_TOKENS.search(corpus):
        return "LATENCY"
    if PROVENANCE_TOKENS.search(corpus):
        return "PROVENANCE"
    if LEARNING_TOKENS.search(corpus):
        return "LEARNING"
    if DISPATCH_TOKENS.search(corpus):
        return "DISPATCH"
    return "GENERIC"


def supports_property(kind: str, body: str) -> bool:
    if kind == "LATENCY":
        return bool(LATENCY_TOKENS.search(body))
    if kind == "PROVENANCE":
        return bool(PROVENANCE_TOKENS.search(body))
    if kind == "LEARNING":
        return bool(LEARNING_TOKENS.search(body))
    if kind == "DISPATCH":
        return bool(DISPATCH_TOKENS.search(body))
    return True


def property_name(row: dict, kind: str) -> str:
    mapping = {
        "LATENCY": "latency_budget",
        "PROVENANCE": "expert_provenance",
        "LEARNING": "admissible_learning_events",
        "DISPATCH": "forbidden_dispatch_writes",
    }
    return mapping.get(kind, "functional_property")


def selector_shared_counts(rows: list[dict]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for row in rows:
        counts[row["command"][-1]] = counts.get(row["command"][-1], 0) + 1
    return counts


def deterministic_run_id() -> str:
    digest = hashlib.sha256()
    for path in [LEDGER, SPEC, PLAN]:
        if path.is_file():
            digest.update(path.read_bytes())
    return "rg001-" + digest.hexdigest()[:32]


def load_runs() -> dict[str, dict]:
    if RUNS_FILE.is_file():
        return json.loads(RUNS_FILE.read_text())
    return {}


def collect_runs(selectors: list[str]) -> dict[str, dict]:
    runs: dict[str, dict] = {}
    for selector in sorted(set(selectors)):
        command = [".venv/bin/python", "-m", "pytest", "-q", "--tb=no", "-p", "no:cacheprovider", selector]
        try:
            completed = subprocess.run(command, cwd=ROOT, capture_output=True, timeout=600)
            status = "passed" if completed.returncode == 0 else "failed"
            tail = (completed.stdout + completed.stderr).decode("utf-8", "replace").strip().splitlines()
        except (OSError, subprocess.TimeoutExpired):
            status = "error"
            tail = ["runner failure"]
        runs[selector] = {"status": status, "tail": tail[-3:]}
    return runs


def validate_clause_revisions(rows: list[dict], clauses: dict[str, tuple[str, str]] | None = None) -> None:
    index = clauses if clauses is not None else clause_index()
    for row in rows:
        clause_source = row["sources"][0]
        if clause_source not in index:
            raise ValueError(f"unresolved clause revision for {row['id']}: {clause_source}")


def build_audit() -> dict:
    rows = load_ledger()
    planned = planned_selectors()
    clauses = clause_index()
    validate_clause_revisions(rows, clauses)
    runs = load_runs()
    shared = selector_shared_counts(rows)
    run_id = deterministic_run_id()
    spec_text = SPEC.read_text()
    records = []
    for row in rows:
        oid = row["id"]
        actual = row["command"][-1]
        intended = planned.get(oid, "")
        clause_source = row["sources"][0]
        clause_path, clause_text = clauses[clause_source]
        info = function_info(actual)
        status, reason = classify_status(row, intended, info, shared[actual] > 1)
        property_value, kind = property_for(row, oid)
        run = runs.get(actual, {})
        if run:
            if run.get("status") != "passed":
                status = "BLOCKED_PREREQUISITE" if status not in ("MISBOUND", "MISSING") else status
                reason = reason or "selector did not run to completion"
        if oid in STAR:
            status, reason = "MISBOUND", STAR[oid][2]
        clause_hash = sha256_text(extract_clause(spec_text, clause_text))
        record = {
            "obligation_id": oid,
            "clause_path": clause_path,
            "clause_hash": clause_hash,
            "selector": actual,
            "intended_selector": intended,
            "assertion_ids": info["assertion_ids"],
            "fixture_hash": sha256_bytes((ROOT / actual.split("::")[0]).read_bytes())
            if (ROOT / actual.split("::")[0]).is_file()
            else None,
            "boundary": row["nearest_control"],
            "property": property_value,
            "property_kind": kind,
            "expected_value": row["oracle"],
            "wrong_behavior": row["wrong_implementation"],
            "nearest_control": row["nearest_control"],
            "owner": row["owner"],
            "status": status,
            "run_id": run_id,
            "selector_run_status": run.get("status", "not_recorded"),
            "rejection_receipt": None
            if status == "ENFORCED"
            else {"status": status, "reason": reason, "evidence": run.get("tail", [])},
            "rejection_reason": None if status == "ENFORCED" else reason,
            "reviewer_id": None,
        }
        records.append(record)
    enforce_duplicate_cap(records)
    summary = {}
    for record in records:
        summary[record["status"]] = summary.get(record["status"], 0) + 1
    return {
        "schema_version": "semantic-audit-v1",
        "run_id": run_id,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_ledger": str(LEDGER.relative_to(ROOT)),
        "source_ledger_sha256": sha256_bytes(LEDGER.read_bytes()),
        "record_count": len(records),
        "status_counts": summary,
        "records": records,
    }


def classify_status(row: dict, intended: str, info: dict, is_shared: bool) -> tuple[str, str]:
    oid = row["id"]
    actual = row["command"][-1]
    if oid in STAR:
        return "MISBOUND", STAR[oid][2]
    path, name = parse_selector(actual)
    if not path.is_file() or not name:
        return "MISSING", "referenced selector file/name does not exist"
    if not info["function_exists"]:
        return "MISSING", "referenced test function does not exist"
    if not info["collects"]:
        return "BLOCKED_PREREQUISITE", "selector does not collect assertions"
    kind = property_kind(row)
    if kind != "GENERIC" and not supports_property(kind, info["body"]):
        return "MISBOUND", f"selector does not assert the {kind.lower()} property required by this obligation"
    if is_shared:
        return "PARTIAL", "shared selector without a per-row mutant rejection receipt"
    if info["embedded_mutant"]:
        return "ENFORCED", ""
    return "PARTIAL", "fixture runs but no mutant rejection receipt retained"


def property_for(row: dict, oid: str) -> tuple[str, str]:
    if oid in STAR:
        prop, kind, _ = STAR[oid]
        return prop, kind
    kind = property_kind(row)
    return property_name(row, kind), kind


def enforce_duplicate_cap(records: list[dict]) -> None:
    seen: dict[str, str] = {}
    for record in records:
        if record["status"] != "ENFORCED":
            continue
        selector = record["selector"]
        if selector in seen:
            record["status"] = "PARTIAL"
            record["rejection_reason"] = "selector already claims unique enforcement for " + seen[selector]
            record["rejection_receipt"] = {
                "status": "PARTIAL",
                "reason": record["rejection_reason"],
                "evidence": [],
            }
        else:
            seen[selector] = record["obligation_id"]


def extract_clause(spec_text: str, clause_text: str) -> str:
    if clause_text.startswith("A") or clause_text.startswith("O"):
        plan = PLAN.read_text()
        marker = clause_text
        index = plan.find(marker)
        return plan[index:index + 200] if index >= 0 else plan
    lines = spec_text.splitlines()
    for i, line in enumerate(lines):
        if f"**{clause_text}**" in line:
            return "\n".join(lines[i:i + 2])
    return clause_text


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--execute", action="store_true", help="run the referenced selectors and record receipts")
    parser.add_argument("--output", type=Path, default=OUT_FILE)
    args = parser.parse_args()
    try:
        if args.execute:
            rows = load_ledger()
            runs = collect_runs([row["command"][-1] for row in rows])
            RUNS_FILE.parent.mkdir(parents=True, exist_ok=True)
            RUNS_FILE.write_text(json.dumps(runs, indent=2, sort_keys=True) + "\n")
        audit = build_audit()
    except (ValueError, KeyError, OSError) as exc:
        print(json.dumps({"status": "INVALID", "reason": str(exc)}, indent=2))
        return 1
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({k: audit[k] for k in ("schema_version", "run_id", "record_count", "status_counts")},
                     indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
