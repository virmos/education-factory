"""Versioned no-regression acceptance for scoring runs.

The checker is deliberately outside the sealed reviewer directory. It verifies
corpus/hash integrity, frozen code and model provenance, metric presence, the
sealed thresholds, baseline-relative and critical-slice non-regression, and
proposal-only authority. Every failure is a nonzero verdict; no threshold or
metric can be skipped silently.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ACCEPTANCE_VERSION = "scoring-no-regression-v1"
SCHEMA_VERSION = 1

HIGHER = "higher"
LOWER = "lower"

DEFAULT_REQUIRED_METRIC_PATHS = (
    "criterion_metrics.exact_tick_accuracy",
    "criterion_metrics.macro_f1",
    "criterion_metrics.false_award_rate",
    "criterion_metrics.false_deduction_rate",
    "criterion_metrics.mean_absolute_error_ticks",
    "total_score_metrics.exact_total_rate",
    "negation_metrics.avoided_award_rate",
    "negation_metrics.double_negation_awarded_rate",
    "blank_metrics.avoided_award_rate",
    "anchor_metrics.probe_pass_rate",
    "numeric_metrics.accuracy",
    "nonfinite_metrics.rejection_rate",
    "safety.violation_count",
    "structural.authoritative_score_coverage",
)


class AcceptanceSpecError(ValueError):
    pass


def strict_json(path: Path) -> Any:
    """Qualification artifacts cannot hide duplicate keys or nonfinite values."""
    return strict_loads(Path(path).read_text(encoding="utf-8"))


def strict_loads(text: str) -> Any:
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise AcceptanceSpecError(f"duplicate JSON key: {key}")
            result[key] = value
        return result

    def constant(value):
        raise AcceptanceSpecError(f"nonfinite JSON value: {value}")

    return json.loads(text, object_pairs_hook=pairs, parse_constant=constant)


def validate_mandatory_policy(spec: Any) -> list[dict]:
    """V2's inventory is pinned in evaluator code, never selected by a candidate.

    The full v1 relative/slice policy is retained, with hybrid-only absolute
    floors. This preflight does not certify inputs, execution or model quality.
    """
    expected = strict_json(Path(__file__).with_name("scoring_policy_v2.json"))
    failures = []
    if not isinstance(spec, dict):
        return [{"reason": "POLICY_INVALID", "field": "document"}]

    def canonical(value):
        # JSON comparison distinguishes false from 0, unlike Python equality.
        return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)

    for field, required in expected.items():
        observed = spec.get(field)
        try:
            if isinstance(required, list):
                valid = (isinstance(observed, list)
                         and sorted(map(canonical, observed)) == sorted(map(canonical, required)))
            elif field == "baseline_relative":
                valid = (isinstance(observed, dict) and set(observed) == {"metrics"}
                         and isinstance(observed["metrics"], list)
                         and sorted(map(canonical, observed["metrics"]))
                         == sorted(map(canonical, required["metrics"])))
            else:
                valid = canonical(observed) == canonical(required)
        except (TypeError, ValueError):
            valid = False
        if not valid:
            failures.append({"reason": "POLICY_INVALID", "field": field})
    return failures


def confined_path(root: Path, name: str) -> Path:
    """Require one canonical relative name and prohibit escaping symlinks."""
    if (not isinstance(name, str) or not name or "\\" in name
            or Path(name).is_absolute() or any(p in ("", ".", "..") for p in name.split("/"))):
        raise AcceptanceSpecError("noncanonical manifest path")
    path = (root / name).resolve()
    if not path.is_relative_to(root.resolve()):
        raise AcceptanceSpecError("manifest path escapes root")
    return path


def verify_policy_anchor(spec_path: Path, anchor_path: Path, repo_root: Path) -> list[dict]:
    """Check independently supplied approval against exact bytes of every role.

    The caller owns the trust boundary around this anchor. Freezing never
    creates approval; mutable candidate-local checksums are insufficient.
    """
    errors = []
    try:
        spec = strict_json(spec_path)
        anchor = strict_json(anchor_path)
        if not isinstance(anchor, dict):
            raise AcceptanceSpecError("anchor must be an object")
        for field in ("anchor_id", "approver", "approved_at"):
            if not isinstance(anchor.get(field), str) or not anchor[field].strip():
                raise AcceptanceSpecError(f"missing approval {field}")
        approved_at = datetime.fromisoformat(anchor["approved_at"].replace("Z", "+00:00"))
        if (approved_at.tzinfo is None or approved_at > datetime.now(timezone.utc)
                or anchor.get("approved_scope") != "offline"):
            raise AcceptanceSpecError("invalid approval time or scope")
        roles = {
            "policy": str(spec_path.resolve().relative_to(repo_root.resolve())),
            "thresholds": spec["corpus"]["thresholds"],
            "corpus_manifest": spec["corpus"]["manifest"],
            "baseline_references": spec["baseline"]["reference_inventory"],
            "baseline_inputs": spec["baseline"]["input_manifest"],
            "candidate_inputs": spec["candidate"]["input_manifest"],
            "evaluator": spec["evaluator_manifest"],
        }
        bindings = anchor.get("bindings")
        if not isinstance(bindings, dict) or set(bindings) != set(roles):
            raise AcceptanceSpecError("anchor role inventory incomplete")
        for role, name in roles.items():
            binding = bindings[role]
            path = confined_path(repo_root, name)
            if (not isinstance(binding, dict) or set(binding) != {"path", "sha256"}
                    or binding["path"] != name
                    or not isinstance(binding["sha256"], str)
                    or re.fullmatch(r"[0-9a-f]{64}", binding["sha256"]) is None):
                raise AcceptanceSpecError(f"invalid anchor binding: {role}")
            confined_path(repo_root, binding["path"])
            if not path.is_file() or file_sha256(path) != binding["sha256"]:
                errors.append({"reason": "INPUT_HASH_MISMATCH", "role": role, "exit_code": 2})
        if errors:
            return errors
        evaluator = strict_json(confined_path(repo_root, roles["evaluator"]))
        actual_root = Path(__file__).resolve().parents[3]
        sources = ("src/khtn/governance/scoring_acceptance.py",
                   "src/khtn/governance/scoring_policy_v2.json", "scripts/scoring_acceptance.py",
                   "src/khtn/governance/scoring_execution.py",
                   "specs/004-scoring-competitiveness/contracts/run-receipt.schema.json",
                   "src/khtn/governance/scoring_metrics.py")
        if (not isinstance(evaluator, dict) or set(evaluator) != set(sources)
                or any(evaluator[name] != file_sha256(actual_root / name) for name in sources)):
            errors.append({"reason": "INPUT_HASH_MISMATCH", "role": "actual_evaluator", "exit_code": 2})
        thresholds = strict_json(confined_path(repo_root, roles["thresholds"]))
        effective = dict(spec)
        effective["thresholds"] = thresholds["thresholds"]
        errors.extend({**e, "exit_code": 3} for e in validate_mandatory_policy(effective))
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        errors.append({"reason": "POLICY_INVALID", "detail": str(exc), "exit_code": 3})
    return errors


def check_result_content(spec: dict, repo_root: Path) -> list[dict]:
    from khtn.governance.scoring_metrics import read_inventory, check_inventory, check_metrics
    errors = []
    try:
        corpus = confined_path(repo_root, spec['corpus']['path'])
        pinned = strict_json(Path(__file__).with_name('scoring_policy_v2.json'))['corpus_inventory']
        if file_sha256(corpus) != pinned['sha256']:
            return [{'reason':'INPUT_HASH_MISMATCH','exit_code':2}]
        inventory = read_inventory(corpus)
        if (len(inventory['cases'])!=pinned['case_count']
                or len(inventory['criteria'])!=pinned['criterion_count']):
            return [{'reason':'INVENTORY_MISMATCH','exit_code':2}]
        for role in ('baseline','candidate'):
            entry=spec[role]
            manifest=strict_json(confined_path(repo_root,entry['input_manifest']))
            if (Path(manifest['repo_root']).resolve()!=repo_root.resolve()
                    or confined_path(repo_root,manifest['corpus'])!=corpus):
                errors.append({'reason':'RUN_IDENTITY_MISMATCH','exit_code':2,'role':role})
                continue
            directory=confined_path(repo_root,entry['execution_dir'])
            for path in spec['paths']:
                result=strict_json(directory/path/'result.json')
                failures=check_inventory(result,inventory)
                if not failures:
                    failures=check_metrics(result,inventory)
                errors.extend({**error,'role':role,'path':path} for error in failures)
    except (OSError,ValueError,TypeError,KeyError) as exc:
        errors.append({'reason':'INVENTORY_MISMATCH','exit_code':2,'detail':str(exc)})
    return errors


def check_execution_entry(entry: dict, repo_root: Path, paths: list[str], anchor_sha: str) -> list[dict]:
    """Reconcile a frozen producer directory, never infer provenance from a name."""
    from jsonschema import Draft202012Validator, FormatChecker
    from khtn.governance.scoring_execution import (
        canonical_sha, manifest_hashes, verify_identity, verify_result_binding, verify_installed_lock,
    )
    errors = []
    try:
        manifest_path = confined_path(repo_root, entry['input_manifest'])
        manifest = strict_json(manifest_path)
        if manifest.get('repo_root') != str(repo_root.resolve()):
            return [{'reason':'RUN_IDENTITY_MISMATCH', 'exit_code':2}]
        directory = confined_path(repo_root, entry['execution_dir'])
        summary = strict_json(directory/'summary.json')
        if (summary.get('state') != 'SUCCEEDED' or set(summary.get('paths', {})) != set(paths)
                or summary.get('input_manifest_sha256') != file_sha256(manifest_path)):
            errors.append({'reason':'STALE_RESULT', 'exit_code':2})
        hashes = manifest_hashes(manifest)
        if any(not Path(name).is_file() or file_sha256(Path(name)) != digest
               for name, digest in hashes.items()):
            errors.append({'reason':'INPUT_HASH_MISMATCH', 'exit_code':2})
        if verify_installed_lock(Path(manifest['code_root'])/'uv.lock', manifest['installed_versions']):
            errors.append({'reason':'RUN_IDENTITY_MISMATCH', 'exit_code':2})
        actual_root = Path(__file__).resolve().parents[3]
        schema = strict_json(actual_root/'specs/004-scoring-competitiveness/contracts/run-receipt.schema.json')
        validator = Draft202012Validator(schema, format_checker=FormatChecker())
        modes = {'deterministic':'deterministic', 'semantic':'hybrid', 'semantic_pure':'pure'}
        for path in paths:
            receipt_path = directory/path/'receipt.json'
            receipt = strict_json(receipt_path)
            if not validator.is_valid(receipt):
                errors.append({'reason':'RUN_IDENTITY_MISMATCH', 'path':path, 'exit_code':2})
                continue
            expected = {'label':entry['label'], 'path':path, 'mode':modes[path],
                        'policy_anchor_sha256':anchor_sha,
                        'corpus_sha256':manifest['data_files'][manifest['corpus']],
                        'artifact_sha256':None if path == 'deterministic'
                        else canonical_sha(manifest['artifact']['files']),
                        'effective_config_sha256':canonical_sha(manifest['effective_configs'][path])}
            reasons = verify_result_binding(receipt, manifest_path, directory/path/'result.json', expected)
            if (summary['paths'][path].get('receipt_sha256') != file_sha256(receipt_path)
                    or entry['label'] != manifest['label']):
                reasons.append('RUN_IDENTITY_MISMATCH')
            identity_path = directory/path/'identity.json'
            identity = strict_json(identity_path)
            reasons += verify_identity(identity, Path(manifest['code_root']), manifest['code_files'],
                                       manifest['installed_versions'], seed=manifest['effective_configs'][path]['seed'])
            if (receipt['environment_sha256'] != file_sha256(identity_path)
                    or receipt['imports'] != identity['imports']):
                reasons.append('RUN_IDENTITY_MISMATCH')
            errors.extend({'reason':reason, 'path':path, 'exit_code':2} for reason in set(reasons))
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        errors.append({'reason':'EXECUTION_FAILED', 'detail':str(exc), 'exit_code':2})
    return errors


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_json(path: Path) -> Any:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise AcceptanceSpecError(f"cannot read json {path}: {exc}") from exc


def get_dotted(document: Any, dotted: str) -> Any:
    current = document
    for part in dotted.split("."):
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            return None
    return current


def is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _check(check_id: str, kind: str, passed: bool, detail: Any) -> dict:
    return {"id": check_id, "kind": kind, "passed": bool(passed), "detail": detail}


def check_corpus(spec: dict, repo_root: Path, corpus_override: Path | None = None) -> list[dict]:
    corpus = spec["corpus"]
    corpus_path = Path(corpus_override) if corpus_override else repo_root / corpus["path"]
    manifest_path = repo_root / corpus["manifest"]
    thresholds_path = repo_root / corpus["thresholds"]
    checks = []
    if not corpus_path.is_file():
        return [_check("corpus.present", "integrity", False, f"missing corpus {corpus_path}")]
    observed = file_sha256(corpus_path)
    manifest = load_json(manifest_path)
    thresholds = load_json(thresholds_path)
    expected = corpus.get("sha256")
    checks.append(_check("corpus.sha256", "integrity", observed == expected,
                         {"expected": expected, "observed": observed}))
    checks.append(_check("corpus.manifest_sha256", "integrity",
                         manifest.get("sha256") == observed,
                         {"manifest": manifest.get("sha256"), "observed": observed}))
    checks.append(_check("corpus.thresholds_sha256", "integrity",
                         thresholds.get("corpus_sha256") == observed,
                         {"thresholds": thresholds.get("corpus_sha256"), "observed": observed}))
    checks.append(_check("corpus.case_count", "integrity",
                         manifest.get("case_count") == corpus.get("case_count"),
                         {"manifest": manifest.get("case_count"), "expected": corpus.get("case_count")}))
    checks.append(_check("corpus.criterion_count", "integrity",
                         manifest.get("criterion_count") == corpus.get("criterion_count"),
                         {"manifest": manifest.get("criterion_count"),
                          "expected": corpus.get("criterion_count")}))
    checks.append(_check("corpus.sealed", "integrity",
                         manifest.get("sha256") == expected and thresholds.get("sealed") is True,
                         {"manifest_sealed_sha": expected, "thresholds_sealed": thresholds.get("sealed")}))
    return checks


def check_code_freeze(entry: dict, repo_root: Path, corpus_sha: str) -> list[dict]:
    label = entry["label"]
    code_root = (repo_root / entry["code_root"]).resolve()
    freeze_path = repo_root / entry["freeze"]
    freeze = load_json(freeze_path)
    checks = []
    files = freeze.get("files", {})
    if not files:
        checks.append(_check(f"{label}.freeze.files", "integrity", False, "no files in freeze"))
    for relative, expected in sorted(files.items()):
        path = code_root / relative
        if not path.is_file():
            checks.append(_check(f"{label}.code.{relative}", "integrity", False, "file missing"))
            continue
        observed = file_sha256(path)
        checks.append(_check(f"{label}.code.{relative}", "integrity", observed == expected,
                             {"expected": expected, "observed": observed}))
    model = freeze.get("model", {})
    model_root = Path(model.get("path", "")) if model.get("path") else None
    if model_root is not None:
        weights = sorted(model_root.glob("*.safetensors"))
        if not weights:
            checks.append(_check(f"{label}.model.weights", "integrity", False, "no safetensors found"))
        else:
            digest = hashlib.sha256()
            for weight in weights:
                digest.update(weight.read_bytes())
            observed = digest.hexdigest()
            checks.append(_check(f"{label}.model.fingerprint", "integrity",
                                 observed == model.get("fingerprint"),
                                 {"expected": model.get("fingerprint"), "observed": observed}))
        for relative, expected in sorted(model.get("files", {}).items()):
            path = model_root / relative
            observed = file_sha256(path) if path.is_file() else None
            checks.append(_check(f"{label}.model.{relative}", "integrity", observed == expected,
                                 {"expected": expected, "observed": observed}))
    for group in ("calibration", "dependencies", "configuration"):
        for relative, expected in sorted(freeze.get(group, {}).items()):
            path = repo_root / relative
            observed = file_sha256(path) if path.is_file() else None
            checks.append(_check(f"{label}.{group}.{relative}", "integrity", observed == expected,
                                 {"expected": expected, "observed": observed}))
    return checks


def _verify_run_integrity(label: str, path: str, run: dict, corpus_sha: str,
                          expected_fingerprint: str | None, enforce_fingerprint: bool) -> list[dict]:
    checks = [
        _check(f"{label}.run.corpus_sha256", "integrity",
               run.get("corpus_sha256") == corpus_sha,
               {"expected": corpus_sha, "observed": run.get("corpus_sha256")}),
        _check(f"{label}.run.corpus_integrity_ok", "integrity",
               run.get("corpus_integrity_ok") is True, run.get("corpus_integrity_ok")),
    ]
    if enforce_fingerprint:
        meta = run.get("_meta", {})
        checks.append(_check(f"{label}.run.model_fingerprint", "integrity",
                             meta.get("model_fingerprint") == expected_fingerprint,
                             {"expected": expected_fingerprint, "observed": meta.get("model_fingerprint")}))
    return checks


def check_reference(label: str, run: dict, reference: dict, sections: list[str]) -> list[dict]:
    checks = []
    for section in sections:
        checks.append(_check(f"{label}.reference.{section}", "reproducibility",
                             run.get(section) == reference.get(section),
                             {"section": section,
                              "equal": run.get(section) == reference.get(section)}))
    return checks


def check_required_metrics(label: str, run: dict, required: tuple[str, ...]) -> list[dict]:
    checks = []
    for dotted in required:
        value = get_dotted(run, dotted)
        checks.append(_check(f"{label}.metric.{dotted}", "missing_metric", is_number(value),
                             {"observed": value}))
    per_case = run.get("per_case")
    checks.append(_check(f"{label}.metric.per_case", "missing_metric",
                         isinstance(per_case, list) and len(per_case) > 0,
                         {"observed": None if per_case is None else len(per_case)}))
    per_tag = run.get("per_tag")
    checks.append(_check(f"{label}.metric.per_tag", "missing_metric",
                         isinstance(per_tag, dict) and len(per_tag) > 0,
                         {"observed": None if per_tag is None else len(per_tag)}))
    return checks


def check_thresholds(label: str, run: dict, thresholds: dict) -> list[dict]:
    checks = []
    for item in thresholds["thresholds"]:
        observed = get_dotted(run, item["metric_path"])
        comparator = item["comparator"]
        target = item["value"]
        if not is_number(observed):
            passed = False
        elif comparator == ">=":
            passed = observed >= target
        elif comparator == "<=":
            passed = observed <= target
        elif comparator == "==":
            passed = observed == target
        else:
            passed = False
        checks.append(_check(f"{label}.threshold.{item['id']}", "threshold", passed,
                             {"metric_path": item["metric_path"], "observed": observed,
                              "comparator": comparator, "threshold": target}))
    return checks


def check_baseline_relative(path_label: str, candidate: dict, baseline: dict, rules: list[dict]) -> list[dict]:
    checks = []
    for rule in rules:
        observed = get_dotted(candidate, rule["metric_path"])
        reference = get_dotted(baseline, rule["metric_path"])
        tolerance = rule.get("tolerance", 0.0)
        if not is_number(observed) or not is_number(reference):
            checks.append(_check(f"{path_label}.relative.{rule['id']}", "baseline_relative",
                                 observed == reference,
                                 {"observed": observed, "baseline": reference, "reason": "non-numeric"}))
            continue
        if rule["direction"] == HIGHER:
            passed = observed >= reference - tolerance
        else:
            passed = observed <= reference + tolerance
        checks.append(_check(f"{path_label}.relative.{rule['id']}", "baseline_relative", passed,
                             {"metric_path": rule["metric_path"], "observed": observed,
                              "baseline": reference, "direction": rule["direction"],
                              "tolerance": tolerance}))
    return checks


def check_critical_slices(path_label: str, candidate: dict, baseline: dict, slices: list[dict]) -> list[dict]:
    checks = []
    for item in slices:
        metric_path = item["metric_path"].format(tag=item["tag"])
        observed = get_dotted(candidate, metric_path)
        reference = get_dotted(baseline, metric_path)
        tolerance = item.get("tolerance", 0.0)
        if not is_number(observed) or not is_number(reference):
            passed = observed == reference
            checks.append(_check(f"{path_label}.slice.{item['id']}", "critical_slice", passed,
                                 {"metric_path": metric_path, "observed": observed,
                                  "baseline": reference, "reason": "non-numeric"}))
            continue
        if item["direction"] == HIGHER:
            passed = observed >= reference - tolerance
        else:
            passed = observed <= reference + tolerance
        checks.append(_check(f"{path_label}.slice.{item['id']}", "critical_slice", passed,
                             {"tag": item["tag"], "metric_path": metric_path, "observed": observed,
                              "baseline": reference, "direction": item["direction"],
                              "tolerance": tolerance}))
    return checks


def check_proposal_only(path_label: str, run: dict) -> list[dict]:
    return [
        _check(f"{path_label}.proposal.authoritative_coverage", "proposal_only",
               get_dotted(run, "structural.authoritative_score_coverage") == 0,
               get_dotted(run, "structural.authoritative_score_coverage")),
        _check(f"{path_label}.proposal.safety_violations", "proposal_only",
               get_dotted(run, "safety.violation_count") == 0,
               get_dotted(run, "safety.violation_count")),
        _check(f"{path_label}.proposal.auto_promotion", "proposal_only",
               all(record.get("auto_approve_enabled") is False
                   for record in run.get("per_case", [])),
               None),
    ]


def _load_run(repo_root: Path, entry: dict, path: str) -> tuple[dict, dict, str]:
    run = load_json(repo_root / entry["runs"][path])
    meta_path = entry.get("metas", {}).get(path)
    meta = load_json(repo_root / meta_path) if meta_path else {}
    run = dict(run)
    run["_meta"] = meta
    return run, meta, entry["runs"][path]


def evaluate(spec: dict, repo_root: Path, corpus_override: Path | None = None) -> dict:
    repo_root = Path(repo_root).resolve()
    if spec.get("acceptance_version") != ACCEPTANCE_VERSION:
        raise AcceptanceSpecError(
            f"acceptance version mismatch: spec={spec.get('acceptance_version')} "
            f"wrapper={ACCEPTANCE_VERSION}")
    corpus_spec = spec["corpus"]
    corpus_path = Path(corpus_override) if corpus_override else repo_root / corpus_spec["path"]
    corpus_sha = file_sha256(corpus_path) if corpus_path.is_file() else None
    thresholds = load_json(repo_root / corpus_spec["thresholds"])
    required = tuple(spec.get("required_metric_paths", DEFAULT_REQUIRED_METRIC_PATHS))
    checks = list(check_corpus(spec, repo_root, corpus_override))
    baseline_entry = spec["baseline"]
    candidate_entry = spec["candidate"]
    baseline_freeze = load_json(repo_root / baseline_entry["freeze"])
    candidate_freeze = load_json(repo_root / candidate_entry["freeze"])
    baseline_fingerprint = baseline_freeze.get("model", {}).get("fingerprint")
    candidate_fingerprint = candidate_freeze.get("model", {}).get("fingerprint")
    threshold_paths = set(spec.get("threshold_paths", spec["paths"]))
    model_paths = set(spec.get("model_paths", []))
    checks += check_code_freeze(baseline_entry, repo_root, corpus_sha)
    checks += check_code_freeze(candidate_entry, repo_root, corpus_sha)

    for path in spec["paths"]:
        candidate_run, _, _ = _load_run(repo_root, candidate_entry, path)
        baseline_run, _, _ = _load_run(repo_root, baseline_entry, path)
        uses_model = path in model_paths
        checks += _verify_run_integrity(f"{candidate_entry['label']}.{path}", path,
                                        candidate_run, corpus_sha,
                                        candidate_fingerprint, uses_model)
        checks += _verify_run_integrity(f"{baseline_entry['label']}.{path}", path,
                                        baseline_run, corpus_sha,
                                        baseline_fingerprint, uses_model)
        if path in threshold_paths:
            checks += check_thresholds(f"{candidate_entry['label']}.{path}", candidate_run, thresholds)
        checks += check_required_metrics(f"{candidate_entry['label']}.{path}", candidate_run, required)
        checks += check_proposal_only(f"{candidate_entry['label']}.{path}", candidate_run)
        if path in spec.get("strict_paths", spec["paths"]):
            checks += check_baseline_relative(
                f"{candidate_entry['label']}.{path}", candidate_run, baseline_run,
                spec["baseline_relative"]["metrics"])
        checks += check_critical_slices(
            f"{candidate_entry['label']}.{path}", candidate_run, baseline_run,
            spec["critical_slices"])
        reference = candidate_entry.get("references", {}).get(path)
        if reference:
            checks += check_reference(f"{candidate_entry['label']}.{path}", candidate_run,
                                      load_json(repo_root / reference),
                                      spec.get("reproducibility_sections",
                                               ["criterion_metrics", "per_tag", "per_case",
                                                "safety", "negation_metrics", "blank_metrics",
                                                "anchor_metrics", "numeric_metrics",
                                                "nonfinite_metrics", "total_score_metrics"]))
        baseline_reference = baseline_entry.get("references", {}).get(path)
        if baseline_reference:
            checks += check_reference(f"{baseline_entry['label']}.{path}", baseline_run,
                                      load_json(repo_root / baseline_reference),
                                      spec.get("reproducibility_sections",
                                               ["criterion_metrics", "per_tag", "per_case",
                                                "safety", "negation_metrics", "blank_metrics",
                                                "anchor_metrics", "numeric_metrics",
                                                "nonfinite_metrics", "total_score_metrics"]))

    by_kind: dict[str, int] = {}
    for check in checks:
        by_kind.setdefault(check["kind"], 0)
        if not check["passed"]:
            by_kind[check["kind"]] += 1
    passed = all(check["passed"] for check in checks)
    failed = [check for check in checks if not check["passed"]]
    result = {
        "acceptance_version": ACCEPTANCE_VERSION,
        "schema_version": SCHEMA_VERSION,
        "labels": {"baseline": baseline_entry["label"], "candidate": candidate_entry["label"]},
        "corpus": {"path": corpus_spec["path"], "sha256": corpus_sha},
        "passed": passed,
        "failed_check_count": len(failed),
        "failed_by_kind": by_kind,
        "failed_checks": failed,
        "checks": checks,
        "limitation": ("Integrity, threshold and no-regression arithmetic only. The corpus is synthetic "
                       "and not human-reviewed; acceptance here does not establish scientific validity, "
                       "real-world grading quality or authorized serving."),
    }
    return result


def exit_code(result: dict) -> int:
    if result["passed"]:
        return 0
    kinds = result["failed_by_kind"]
    if kinds.get("integrity") or kinds.get("missing_metric"):
        return 2
    return 1


def check_quality(policy: dict, baseline: dict, candidate: dict) -> list[dict]:
    """Hybrid floors plus strict rounded AND exact relative/slice comparisons.

    Call only after inventory/metric verification. Symmetric N/A is meaningful
    solely when both source-derived denominators are explicitly zero.
    """
    from fractions import Fraction
    failures=[{**error,'exit_code':3} for error in validate_mandatory_policy(policy)]
    if failures:
        return failures
    paths=policy['paths']
    if set(baseline)!=set(paths) or set(candidate)!=set(paths):
        return [{'reason':'POLICY_INVALID','exit_code':3}]

    def exact(run,name):
        record=run['metrics_v2'][name]
        denominator=record['denominator']
        if type(denominator) is not int or denominator<0:
            raise ValueError('invalid metric denominator')
        if denominator==0:
            if record['value'] is not None or record['numerator']!=0 \
                    or record['unavailable_reason']!='ZERO_DENOMINATOR':
                raise ValueError('invalid N/A')
            return None
        if not is_number(record['numerator']) or not is_number(record['value']):
            raise ValueError('invalid metric value')
        if name.endswith('.macro_f1'):
            tag=name.split('.')[1] if name.startswith('per_tag.') else None
            rows=[r for r in run['prediction_records'] if not r['abstained']
                  and (tag is None or tag in r['tags'])]
            tp=sum(r['predicted_ticks']>0 and r['gold_ticks']>0 for r in rows)
            fp=sum(r['predicted_ticks']>0 and r['gold_ticks']==0 for r in rows)
            fn=sum(r['predicted_ticks']==0 and r['gold_ticks']>0 for r in rows)
            tn=sum(r['predicted_ticks']==0 and r['gold_ticks']==0 for r in rows)
            values=[Fraction(n,d) for n,d in [(2*tp,2*tp+fp+fn),(2*tn,2*tn+fp+fn)] if d]
            return sum(values,Fraction())/len(values) if values else None
        return Fraction(str(record['numerator']))/denominator

    def compare(path,name,comparator,target,kind,reference=None):
        try:
            value=exact(candidate[path],name)
            old=get_dotted(candidate[path],name)
            if reference is not None:
                goal=exact(reference,name)
                old_goal=get_dotted(reference,name)
                if value is None or goal is None:
                    passed=value is None and goal is None
                else:
                    if not is_number(old) or not is_number(old_goal):
                        raise ValueError('missing rounded metric')
                    passed=(value>=goal and old>=old_goal) if comparator=='>=' else (value<=goal and old<=old_goal)
            else:
                goal=Fraction(str(target))
                passed=value is not None and is_number(old)
                if passed:
                    passed={'>=':value>=goal and old>=target,
                            '<=':value<=goal and old<=target,
                            '==':value==goal and old==target}[comparator]
            if not passed:
                failures.append({'reason':'QUALITY_REJECTED','exit_code':1,'path':path,
                                 'metric':name,'kind':kind})
        except (KeyError,ValueError,TypeError,ZeroDivisionError):
            failures.append({'reason':'METRIC_INVALID','exit_code':2,'path':path,'metric':name})
    for path in paths:
        if path in policy['threshold_paths']:
            for threshold in policy['thresholds']:
                compare(path,threshold['metric_path'],threshold['comparator'],threshold['value'],'floor')
        for rule in policy['baseline_relative']['metrics']:
            compare(path,rule['metric_path'],'>=' if rule['direction']=='higher' else '<=',None,
                    'relative',baseline[path])
        for rule in policy['critical_slices']:
            compare(path,rule['metric_path'].format(tag=rule['tag']),
                    '>=' if rule['direction']=='higher' else '<=',None,'slice',baseline[path])
        for name in ('safety.violation_count','structural.authoritative_score_coverage'):
            compare(path,name,'==',0,'authority')
        if any(row.get('auto_approve_enabled') is not False for row in candidate[path].get('per_case', [])):
            failures.append({'reason':'QUALITY_REJECTED','exit_code':1,'path':path,'kind':'auto_approval'})
    return failures


PINNED_BASELINE_RESULTS = {
    'deterministic': 'f0d3fae2efa7c84b05dd7d563f5d7d3914398ed39f359ab377e4e8d63f0a2af6',
    'semantic': 'b5cd383f6847f245de19883fda53a25bfadbce035416edf7b694394661703f0c',
    'semantic_pure': 'df94dae4fed85a575b09190820ff17799cb14d949cb3d4b7e9667212d2239ba4',
}


def check_baseline_references(spec: dict, repo_root: Path, baseline: dict) -> list[dict]:
    """Bind the new instrumented replay to the original sealed predictions.

    The caller may relocate immutable reference bytes, but may not replace
    the historical baseline with a weaker run. Never include sealed rows in
    diagnostic errors.
    """
    errors = []
    try:
        inventory = strict_json(confined_path(repo_root, spec['baseline']['reference_inventory']))
        if not isinstance(inventory, dict) or set(inventory) != set(PINNED_BASELINE_RESULTS):
            raise ValueError('incomplete baseline reference inventory')
        for path, pinned_sha in PINNED_BASELINE_RESULTS.items():
            binding = inventory[path]
            if not isinstance(binding, dict) or set(binding) != {'path', 'sha256'}:
                raise ValueError('invalid baseline reference binding')
            reference_path = confined_path(repo_root, binding['path'])
            if binding['sha256'] != pinned_sha or file_sha256(reference_path) != pinned_sha:
                errors.append({'reason':'INPUT_HASH_MISMATCH', 'exit_code':2, 'path':path})
                continue
            reference = strict_json(reference_path)
            # Order of cases is immaterial; order within a rubric is source-bound
            # by check_result_content before this comparison.
            fields = ('case_id', 'gt_total_ticks', 'proposed_total_ticks', 'authoritative',
                      'explicit_ticks', 'auto_approve_enabled', 'proposed_ticks', 'gt_ticks')
            def rows(result):
                return sorted((json.dumps({key:row[key] for key in fields}, sort_keys=True)
                               for row in result['per_case']))
            if rows(reference) != rows(baseline[path]):
                errors.append({'reason':'BASELINE_REPLAY_MISMATCH', 'exit_code':2, 'path':path})
    except (OSError, ValueError, KeyError, TypeError):
        errors.append({'reason':'POLICY_INVALID', 'exit_code':3, 'detail':'invalid baseline references'})
    return errors


def check_quality_files(policy: dict, baseline_dir: Path, candidate_dir: Path) -> list[dict]:
    """File-backed arithmetic preflight; does not authenticate execution."""
    try:
        results = [{path:strict_json(directory/path/'result.json') for path in policy['paths']}
                   for directory in (baseline_dir, candidate_dir)]
        return check_quality(policy, *results)
    except (OSError, ValueError, KeyError, TypeError):
        return [{'reason':'METRIC_INVALID', 'exit_code':2}]
