#!/usr/bin/env python3
"""Authoring-only validation. Never executes or certifies scoring/serving gates."""

import argparse
import copy
import json
import re
from pathlib import Path


def ledger_errors(obligations, task_ids, fr_ids, ct_ids, consumer_ids, gates):
    errors = []
    ids = [o["id"] for o in obligations]
    if len(ids) != len(set(ids)):
        errors.append("duplicate obligation")
    if set(ids) != {f"O{i:02}" for i in range(1, 37)}:
        errors.append("incomplete obligation inventory")
    covered = set()
    for o in obligations:
        covered.update(o.get("source_clauses", []))
        for key in (
            "owner",
            "oracle",
            "wrong_behavior",
            "nearest_control",
            "boundary",
            "evaluator_selector",
            "evaluator_command",
            "verification_command",
        ):
            if not o.get(key):
                errors.append(f"{o['id']}: missing {key}")
        chain = [o.get(k) for k in ("evaluator_task", "implementation_task", "verification_task")]
        if any(t not in task_ids for t in chain):
            errors.append(f"{o['id']}: unbound task")
        elif not (chain[0] < chain[1] < chain[2]):
            errors.append(f"{o['id']}: E/I/V order")
        if o.get("status") not in ("PLANNED", "IMPLEMENTED_UNQUALIFIED"):
            errors.append(f"{o['id']}: unsupported implementation status")
        if o.get('status')=='IMPLEMENTED_UNQUALIFIED' and (
                not o.get('verification_evidence') or not o.get('current_rejection_evidence')):
            errors.append(f"{o['id']}: implemented control missing evidence reference")
    if covered != set(fr_ids) | set(ct_ids) | set(consumer_ids):
        errors.append("source/obligation coverage mismatch")
    selected = [oid for g in gates if g["id"] != "G0" for oid in g["obligations"]]
    if sorted(selected) != sorted(ids):
        errors.append("gate selection mismatch")
    gate_ids = {g["id"] for g in gates}
    if gate_ids != {f"G{i}" for i in range(7)}:
        errors.append("gate inventory mismatch")
    for g in gates:
        if any(dep not in gate_ids or dep >= g["id"] for dep in g["prerequisites"]):
            errors.append(f"{g['id']}: invalid dependency")
    return errors


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    pack = Path(__file__).resolve().parents[1]
    try:
        from jsonschema import Draft202012Validator, FormatChecker
    except ImportError:
        print(json.dumps({"scope": "authoring_only", "status": "BLOCKED", "reason": "jsonschema missing"}))
        return 4
    required = [
        "spec.md",
        "requirements.md",
        "plan.md",
        "research.md",
        "consumer-research.md",
        "data-model.md",
        "quickstart.md",
        "tasks.md",
        "obligations.json",
        "source-coverage.json",
        "quality-gates.json",
        "contracts/interfaces.md",
        "contracts/obligation-contracts.md",
        "checklists/requirements.md",
        "agent-context.md",
        "scenario-variants.json",
    ]
    errors = [f"missing {name}" for name in required if not (pack / name).is_file()]
    if errors:
        print(json.dumps({"scope": "authoring_only", "errors": errors}))
        return 1
    tasks = (pack / "tasks.md").read_text()
    task_ids = re.findall(r"^- \[[ xX]\] (T\d{3})\b", tasks, re.M)
    if len(task_ids) != 114 or len(set(task_ids)) != 114:
        errors.append("task inventory must be T001–T114 once each")
    if set(task_ids) != {f"T{i:03}" for i in range(1, 115)}:
        errors.append("task ID mismatch")
    if "all child tasks T001–T113" not in tasks:
        errors.append("missing final hard dependency")
    for line in tasks.splitlines():
        if re.match(r"^- \[[ xX]\] T", line) and not re.search(r"(?:\w+/)+[\w.{}-]+", line):
            errors.append("task without concrete path: " + line)
    obligations = json.loads((pack / "obligations.json").read_text())["obligations"]
    gates = json.loads((pack / "quality-gates.json").read_text())["gates"]
    fr = re.findall(r"^- \*\*(FR-\d{3})\*\*", (pack / "requirements.md").read_text(), re.M)
    ct = re.findall(r"^\*\*(CT-\d{2}) ", (pack / "contracts/obligation-contracts.md").read_text(), re.M)
    consumers = re.findall(r"^\| (C\d{2}) \|", (pack / "consumer-research.md").read_text(), re.M)
    errors += ledger_errors(obligations, set(task_ids), fr, ct, consumers, gates)
    variants = json.loads((pack / "scenario-variants.json").read_text())["variants"]
    variant_ids = [v["id"] for v in variants]
    if len(variant_ids) != 14 or len(set(variant_ids)) != 14:
        errors.append("scenario variant inventory mismatch")
    declared_children = [x for o in obligations for x in o.get("required_scenario_ids", [])]
    if sorted(declared_children) != sorted(variant_ids):
        errors.append("missing scenario child binding")
    for variant in variants:
        for key in ("evaluator_task", "implementation_task", "verification_task"):
            if variant[key] not in task_ids:
                errors.append(variant["id"] + ": missing task")
        if not variant.get("oracle") or not variant.get("nearest_control") or not variant.get("selector"):
            errors.append(variant["id"] + ": missing assertion")
    source_coverage = json.loads((pack / "source-coverage.json").read_text())
    expected_sources = {
        f"{p}-{i:03}" for p, n in [("ER", 6), ("D", 5), ("SC", 6), ("EC", 5)] for i in range(1, n + 1)
    }
    expected_sources |= {f"TL-{i:02}" for i in range(1, 7)}
    if set(source_coverage) != expected_sources:
        errors.append("ER/D/SC/EC/TL source coverage mismatch")
    for source, ids in source_coverage.items():
        if not ids or any(x not in {o["id"] for o in obligations} for x in ids):
            errors.append(f"{source}: empty/unknown obligation mapping")
    validators = {}
    samples = {}
    for stem in ("run-receipt", "metric", "verdict"):
        schema = json.loads((pack / f"contracts/{stem}.schema.json").read_text())
        sample = json.loads((pack / f"contracts/{stem}.example.json").read_text())
        Draft202012Validator.check_schema(schema)
        validator = Draft202012Validator(schema, format_checker=FormatChecker())
        errors.extend(f"{stem}: {e.message}" for e in validator.iter_errors(sample))
        validators[stem], samples[stem] = validator, sample
    controls = []
    if args.self_test:
        ledger_mutants = []
        altered=copy.deepcopy(obligations)
        altered[0]['status']='IMPLEMENTED_UNQUALIFIED'
        altered[0].pop('verification_evidence',None)
        ledger_mutants.append(('implemented_without_evidence',altered,set(task_ids),gates))
        altered = copy.deepcopy(obligations)
        altered.pop()
        ledger_mutants.append(("missing_obligation", altered, set(task_ids), gates))
        ledger_mutants.append(("missing_evaluator_task", obligations, set(task_ids) - {"T004"}, gates))
        altered_gates = copy.deepcopy(gates)
        altered_gates[1]["obligations"] = []
        ledger_mutants.append(("empty_gate_selection", obligations, set(task_ids), altered_gates))
        for name, obs, tids, gs in ledger_mutants:
            rejected = bool(ledger_errors(obs, tids, fr, ct, consumers, gs))
            controls.append({"name": name, "rejected": rejected})
            if not rejected:
                errors.append("self-test accepted " + name)
        mutants = []
        m = copy.deepcopy(samples["run-receipt"])
        m["mode"] = "pure"
        mutants.append(("path_mode_mismatch", "run-receipt", m))
        m = copy.deepcopy(samples["run-receipt"])
        m["worker_exit"] = 1
        mutants.append(("success_with_failed_worker", "run-receipt", m))
        m = copy.deepcopy(samples["run-receipt"])
        del m["input_manifest_sha256"]
        mutants.append(("missing_manifest", "run-receipt", m))
        m = copy.deepcopy(samples["run-receipt"])
        m["imports"] = []
        mutants.append(("success_without_imports", "run-receipt", m))
        m = copy.deepcopy(samples["metric"])
        m["denominator"] = 1
        mutants.append(("invalid_NA", "metric", m))
        m = copy.deepcopy(samples["verdict"])
        m["serving_authorized"] = True
        mutants.append(("implicit_serving_permission", "verdict", m))
        for name, stem, mutant in mutants:
            rejected = not validators[stem].is_valid(mutant)
            controls.append({"name": name, "rejected": rejected})
            if not rejected:
                errors.append("self-test accepted " + name)
    result = {
        "scope": "authoring_structure_and_schema_only",
        "valid": not errors,
        "readiness": "Implementation in progress" if any(o["status"]=="IMPLEMENTED_UNQUALIFIED" for o in obligations) else "Draft",
        "obligations": len(obligations),
        "tasks": len(task_ids),
        "primary_source_clauses": len(fr) + len(ct) + len(consumers),
        "additional_source_clauses": len(source_coverage),
        "gates": len(gates),
        "independent_scenario_variants": len(variants),
        "errors": errors,
        "negative_controls": controls,
        "product_checks_executed": False,
        "serving_authorized": False,
        "limitation": "Does not validate semantics of future evaluators, actual run provenance, model quality or application behavior.",
    }
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
