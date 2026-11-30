#!/usr/bin/env python3
"""Versioned scoring acceptance wrapper (outside the sealed reviewer directory).

Exits nonzero on threshold failure, corpus/hash mismatch or missing metrics.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from khtn.governance.scoring_acceptance import (  # noqa: E402
    ACCEPTANCE_VERSION,
    AcceptanceSpecError,
    evaluate,
    exit_code,
    strict_json,
    validate_mandatory_policy,
    verify_policy_anchor,
    check_execution_entry,
    file_sha256,
    check_result_content,
    check_quality,
    check_quality_files,
    check_baseline_references,
    confined_path,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spec", type=Path, required=True)
    parser.add_argument("--repo-root", type=Path, default=REPO_ROOT)
    parser.add_argument("--corpus", type=Path, default=None,
                        help="override the spec corpus path (failing-control use only)")
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--quiet", action="store_true")
    preflight = parser.add_mutually_exclusive_group()
    preflight.add_argument("--validate-policy-only", action="store_true",
                        help="v2 inventory preflight only; does not qualify a scoring run")
    preflight.add_argument("--validate-result", type=Path,
                           help="v2 raw-result content preflight; requires --corpus")
    preflight.add_argument("--validate-quality", action="store_true")
    parser.add_argument("--baseline-dir", type=Path)
    parser.add_argument("--candidate-dir", type=Path)
    parser.add_argument("--anchor", type=Path,
                        help="independently approved v2 input anchor")
    args = parser.parse_args()
    if args.validate_quality:
        try:
            policy = strict_json(args.spec)
            errors = [{**e, 'exit_code':3} for e in validate_mandatory_policy(policy)]
            if args.baseline_dir is None or args.candidate_dir is None:
                errors.append({'reason':'POLICY_INVALID','exit_code':3})
            if not errors:
                errors = check_quality_files(policy, args.baseline_dir, args.candidate_dir)
        except (OSError, ValueError, TypeError):
            errors = [{'reason':'POLICY_INVALID','exit_code':3}]
        code = next((c for c in (3,2,1) if any(e['exit_code']==c for e in errors)), 0)
        result = {'scope':'quality_validation', 'status':'REJECTED' if code else 'VALID',
                  'exit_code':code, 'errors':errors, 'serving_authorized':False,
                  'execution_authenticated':False}
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps(result, indent=2)+'\n')
        print(json.dumps(result))
        return code
    if args.validate_result is not None:
        from khtn.governance.scoring_metrics import read_inventory, check_inventory, check_metrics
        try:
            errors = [{**error, 'exit_code':3} for error in validate_mandatory_policy(strict_json(args.spec))]
            if args.corpus is None:
                errors.append({'reason':'POLICY_INVALID','exit_code':3,'detail':'--corpus required'})
            if not errors:
                raw = strict_json(args.validate_result)
                inventory = read_inventory(args.corpus)
                errors = check_inventory(raw, inventory)
                if not errors:
                    errors = check_metrics(raw, inventory)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            errors = [{'reason':'METRIC_INVALID','exit_code':2,'detail':str(exc)}]
        codes = {error['exit_code'] for error in errors}
        code = 3 if 3 in codes else 2 if errors else 0
        result = {'scope':'result_validation','status':'INVALID' if code==3 else 'REJECTED' if code else 'VALID',
                  'exit_code':code,'reason_codes':sorted({e['reason'] for e in errors}),
                  'errors':errors,'serving_authorized':False}
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps(result, indent=2)+'\n')
        print(json.dumps(result))
        return code
    if args.validate_policy_only:
        try:
            errors = validate_mandatory_policy(strict_json(args.spec))
        except (OSError, ValueError, TypeError) as exc:
            errors = [{"reason": "POLICY_INVALID", "detail": str(exc)}]
        result = {"acceptance_version": "scoring-no-regression-v2", "scope": "policy_validation",
                  "status": "INVALID" if errors else "VALID", "exit_code": 3 if errors else 0,
                  "reason_codes": ["POLICY_INVALID"] if errors else [], "errors": errors,
                  "serving_authorized": False, "product_checks_executed": False}
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps(result, indent=2) + "\n")
        print(json.dumps(result))
        return result["exit_code"]
    try:
        spec = strict_json(args.spec)
        if isinstance(spec, dict) and spec.get("acceptance_version") == "scoring-no-regression-v2":
            errors = [{**error, "exit_code": 3} for error in validate_mandatory_policy(spec)]
            if args.anchor is None:
                errors.append({"reason": "POLICY_INVALID", "detail": "approved anchor required",
                               "exit_code": 3})
            elif not errors:
                errors.extend(verify_policy_anchor(args.spec, args.anchor, args.repo_root))
            execution_bound = all(isinstance(spec.get(role), dict) and spec[role].get('execution_dir')
                                  for role in ('baseline', 'candidate'))
            if not errors and execution_bound:
                for role in ('baseline', 'candidate'):
                    errors.extend(check_execution_entry(spec[role], args.repo_root, spec['paths'],
                                                        file_sha256(args.anchor)))
                if not errors:
                    errors.extend(check_result_content(spec, args.repo_root))
                if not errors:
                    results = {role:{path:strict_json(confined_path(args.repo_root,
                        spec[role]['execution_dir'])/path/'result.json') for path in spec['paths']}
                        for role in ('baseline', 'candidate')}
                    errors.extend(check_baseline_references(spec, args.repo_root, results['baseline']))
                    if not errors:
                        errors.extend(check_quality(spec, results['baseline'], results['candidate']))
            if not execution_bound and not errors:
                errors.append({'reason':'EXECUTION_BINDING_MISSING','exit_code':4})
            codes = {error["exit_code"] for error in errors}
            code = next((c for c in (3, 2, 1, 4) if c in codes), 0)
            result = {"acceptance_version": "scoring-no-regression-v2", "scope": "offline",
                      "status": "INVALID" if code == 3 else "REJECTED" if code in (1, 2) else "BLOCKED" if code == 4 else "ACCEPTED",
                      "exit_code": code, "errors": errors,
                      "reason_codes": sorted({e["reason"] for e in errors}) if errors
                      else [],
                      "serving_authorized": False, "passed": code == 0}
            if args.output:
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(json.dumps(result, indent=2) + "\n")
            print(json.dumps(result))
            return code
        result = evaluate(spec, args.repo_root, corpus_override=args.corpus)
    except AcceptanceSpecError as exc:
        print(json.dumps({"acceptance_version": ACCEPTANCE_VERSION, "passed": False,
                          "error": f"invalid acceptance dossier: {exc}"}, ensure_ascii=False, indent=2))
        return 3
    except (OSError, ValueError, TypeError, KeyError) as exc:
        print(json.dumps({"acceptance_version": ACCEPTANCE_VERSION, "passed": False,
                          "error": f"invalid acceptance dossier: {exc}"}, ensure_ascii=False, indent=2))
        return 3
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if not args.quiet:
        summary = {
            "acceptance_version": result["acceptance_version"],
            "labels": result["labels"],
            "passed": result["passed"],
            "failed_check_count": result["failed_check_count"],
            "failed_by_kind": result["failed_by_kind"],
            "failed_checks": result["failed_checks"],
            "limitation": result["limitation"],
        }
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    return exit_code(result)


if __name__ == "__main__":
    raise SystemExit(main())
