#!/usr/bin/env python3
"""Freeze a scoring candidate: code, model, calibration, dependency and config hashes.

Writes a versioned, labelled manifest so the PRE-ROUND baseline and the current
candidate can never be confused. Read-only with respect to every hashed file.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

CODE_FILES = (
    "ml/scoring_model.py",
    "ml/ordinal_calibration.py",
    "src/khtn/domain/scoring_quality.py",
    "src/khtn/domain/scoring_contract.py",
    "src/khtn/domain/semantic_evaluator.py",
    "src/khtn/domain/scoring_validator.py",
    "src/khtn/application/assessment_scoring.py",
    "scripts/benchmark_scoring.py",
    "scripts/run_scoring_round_paths.py",
)
MODEL_FILES = (
    "config.json",
    "model.safetensors",
    "tokenizer.json",
    "tokenizer_config.json",
    "special_tokens_map.json",
    "added_tokens.json",
    "spm.model",
    "scoring_config.json",
    "ordinal_calibration.json",
    "calibration.json",
    "training_receipt.json",
)
CALIBRATION_FILES = (
    ".local/scoring-data/scoring-synth-v4/manifest.json",
    ".local/scoring-data/scoring-ordinal-v1/manifest.json",
)
DEPENDENCY_FILES = ("pyproject.toml", "uv.lock")
CONFIGURATION_FILES = (
    "src/khtn/config.py",
    "specs/003-system-correctness-performance/scoring-research-protocol.json",
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def model_fingerprint(model_root: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(model_root.glob("*.safetensors")):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def hash_group(paths: tuple[str, ...], root: Path) -> dict[str, str | None]:
    return {relative: (sha256_file(root / relative) if (root / relative).is_file() else None)
            for relative in paths}


def build(label: str, model_root: Path) -> dict:
    missing = [relative for relative in CODE_FILES + DEPENDENCY_FILES + CONFIGURATION_FILES
               if not (REPO_ROOT / relative).is_file()]
    if missing:
        raise SystemExit(f"missing required files: {missing}")
    return {
        "schema_version": 1,
        "label": label,
        "frozen_at": datetime.now(timezone.utc).isoformat(),
        "note": ("Read-only hash freeze of the candidate tree. Not a scientific certification; "
                 "no sealed item content is read or reproduced."),
        "files": hash_group(CODE_FILES, REPO_ROOT),
        "model": {
            "path": str(model_root),
            "fingerprint": model_fingerprint(model_root),
            "files": hash_group(MODEL_FILES, model_root),
        },
        "calibration": hash_group(CALIBRATION_FILES, REPO_ROOT),
        "dependencies": hash_group(DEPENDENCY_FILES, REPO_ROOT),
        "configuration": hash_group(CONFIGURATION_FILES, REPO_ROOT),
    }


def freeze_prospective_comparison(files: dict, output: Path, *, source_manifest: Path) -> dict:
    from scripts.compare_scoring_candidates import lock_comparison
    from khtn.governance.scoring_acceptance import strict_json
    from khtn.governance.scoring_execution import atomic_json, sha
    required = {"protocol", "confirmation", "baseline", "candidate"}
    if not isinstance(files, dict) or set(files) != required:
        raise ValueError("COMPARISON_INPUTS_INVALID")
    if source_manifest is None or not Path(source_manifest).is_file():
        raise ValueError("SOURCE_MANIFEST_MISSING")
    output = Path(output)
    interim = output.with_name(output.name + ".lock-interim")
    try:
        lock = lock_comparison(files, interim)
        manifest = strict_json(Path(source_manifest))
        declared = {row.get("path"): row.get("sha256") for row in manifest.get("inputs", [])
                    if isinstance(row, dict)}
        for path in files.values():
            if declared.get(str(Path(path).resolve())) != sha(Path(path)):
                raise ValueError("SOURCE_MANIFEST_MISMATCH")
        record = {**lock, "source_manifest_sha256": sha(Path(source_manifest)),
                  "source_manifest_bound": True, "approval_created": False}
        atomic_json(output, record)
    finally:
        interim.unlink(missing_ok=True)
    return record


def validate_artifact_lineage(model_root: Path, repo_root: Path) -> dict:
    """Verify full artifact bytes and a connected, evidence-bound weight lineage."""
    from khtn.governance.scoring_acceptance import confined_path, strict_json
    from ml.scoring_model import load_effective_configurations
    import re
    try:
        configs=load_effective_configurations(model_root)
        lineage=strict_json(model_root/'artifact_lineage.json')
        if lineage['schema_version']!='scoring-artifact-v2':raise ValueError('schema')
        observed={str(p.relative_to(model_root)):sha256_file(confined_path(model_root,str(p.relative_to(model_root))))
                  for p in model_root.rglob('*') if p.is_file() and '.git' not in p.parts
                  and p.name!='artifact_lineage.json'}
        if observed!=lineage['files']:raise ValueError('artifact file inventory/hash')
        if not {'model.safetensors','config.json','tokenizer.json','tokenizer_config.json',
                'effective_configuration.json','scoring_config.json','ordinal_calibration.json',
                'training_receipt.json'}<=observed.keys():raise ValueError('missing artifact members')
        if lineage['effective_configuration_sha256']!=observed['effective_configuration.json']:
            raise ValueError('effective configuration hash')
        dependencies={}
        def binding(entry):
            if (not isinstance(entry,dict) or set(entry)!={'path','sha256'}
                    or not isinstance(entry['sha256'],str)
                    or re.fullmatch(r'[0-9a-f]{64}',entry['sha256']) is None):raise ValueError('binding')
            path=confined_path(repo_root,entry['path'])
            if sha256_file(path)!=entry['sha256']:raise ValueError('lineage input hash')
            dependencies[entry['path']]=entry['sha256']
            return entry['sha256']
        def receipt_data(stage):
            binding(stage['receipt'])
            document=strict_json(confined_path(repo_root,stage['receipt']['path']))
            declared={row['sha256'] for row in stage.get('data',[])}
            def walk(value):
                if isinstance(value,dict):
                    if 'path' in value and 'sha256' in value:
                        path=Path(value['path'])
                        name=str(path.relative_to(repo_root)) if path.is_absolute() else str(path)
                        digest=binding({'path':name,'sha256':value['sha256']})
                        if digest not in declared:raise ValueError('receipt data undeclared')
                    else:
                        for child in value.values():walk(child)
                elif isinstance(value,list):
                    for child in value:walk(child)
            for key in ('data','calibration_data'):
                if key in document:walk(document[key])
        upstream=lineage['upstream']
        if (not isinstance(upstream['repository'],str) or not upstream['repository'].strip()
                or not isinstance(upstream['revision'],str)
                or re.fullmatch(r'[0-9a-f]{40,64}',upstream['revision']) is None
                or not upstream['weights']):raise ValueError('upstream revision')
        known={binding(row) for row in upstream['weights']}
        if 'download_metadata' in upstream:
            binding(upstream['download_metadata'])
            metadata=confined_path(repo_root,upstream['download_metadata']['path']).read_text().splitlines()
            if len(metadata)<2 or metadata[0]!=upstream['revision'] or metadata[1] not in known:
                raise ValueError('upstream download revision/hash')
        if 'migration' in lineage and 'source_code' in lineage['migration']:
            binding(lineage['migration']['source_code'])
        stages=lineage['transformations']
        if not isinstance(stages,list):raise ValueError('transformations')
        ids=set()
        for stage in stages:
            if (not isinstance(stage['id'],str) or not stage['id'] or stage['id'] in ids
                    or stage['kind'] not in ('training','weight_average','dtype_conversion','identity')
                    or not stage['inputs']):raise ValueError('stage inventory')
            ids.add(stage['id'])
            inputs=[binding(row) for row in stage['inputs']]
            if any(digest not in known for digest in inputs):raise ValueError('disconnected stage')
            receipt_data(stage)
            if stage['kind']=='training' and not stage.get('data'):raise ValueError('training data absent')
            for row in stage.get('data',[]):binding(row)
            known.add(binding(stage['output']))
        weights={digest for name,digest in observed.items() if name.endswith('.safetensors')}
        if not weights<=known:raise ValueError('unresolved output weights')
        if not lineage['calibration'] or not lineage['historical_receipts']:raise ValueError('receipts absent')
        for stage in lineage['calibration']:
            receipt_data(stage)
            if not stage['data']:raise ValueError('calibration data absent')
            for row in stage['data']:binding(row)
        historical={binding(row) for row in lineage['historical_receipts']}
        if observed['training_receipt.json'] not in historical:raise ValueError('historical receipt unbound')
        origins=lineage['parameter_origins']
        if set(origins)!=set(configs):raise ValueError('parameter origin paths')
        for path,config in configs.items():
            required={f'{section}.{key}' for section in ('scoring','ordinal') for key in config[section]}
            if (set(origins[path])!=required or any(value not in
                    ('inherited_fixed_policy','selected_by_calibration') for value in origins[path].values())):
                raise ValueError('parameter origin inventory')
        return {'files':observed,'dependencies':dependencies,'lineage_sha256':sha256_file(model_root/'artifact_lineage.json')}
    except (OSError,ValueError,KeyError,TypeError,AttributeError) as exc:
        raise ValueError('ARTIFACT_INVALID: '+str(exc)) from exc


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--label", default="ROUND-6-CANDIDATE")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--model", type=Path, default=REPO_ROOT / ".local/models/scoring-nli-v4")
    parser.add_argument("--format", choices=("v1", "v2", "artifact-v2"), default="v1")
    parser.add_argument("--repo-root", type=Path, default=REPO_ROOT)
    parser.add_argument("--code-root", type=Path, default=REPO_ROOT)
    parser.add_argument("--corpus", type=Path)
    parser.add_argument("--corpus-manifest", type=Path)
    parser.add_argument("--effective-config", type=Path)
    parser.add_argument("--deterministic-only", action="store_true")
    args = parser.parse_args()
    if args.format == "artifact-v2":
        from khtn.governance.scoring_execution import atomic_json
        try:
            artifact = validate_artifact_lineage(args.model.resolve(), args.repo_root.resolve())
            args.output.parent.mkdir(parents=True, exist_ok=True)
            atomic_json(args.output, {'schema_version':'scoring-artifact-freeze-v2', **artifact,
                                     'serving_authorized':False})
        except (OSError, ValueError) as exc:
            print(json.dumps({'status':'INVALID','reason_codes':['ARTIFACT_INVALID'],'detail':str(exc)}))
            return 3
        print(json.dumps({'status':'FROZEN','artifact_sha256':sha256_file(args.output),
                          'approval_created':False}))
        return 0
    if args.format == "v2":
        if args.corpus is None or args.corpus_manifest is None or args.effective_config is None:
            parser.error("v2 requires --corpus, --corpus-manifest and --effective-config")
        sys.path.insert(0, str(REPO_ROOT))
        from khtn.governance.scoring_acceptance import confined_path, strict_json
        from khtn.governance.scoring_execution import (
            atomic_json, canonical_sha, installed_versions, source_inventory, verify_installed_lock,
        )
        try:
            root, code = args.repo_root.resolve(), args.code_root.resolve()
            corpus = str(args.corpus.resolve().relative_to(root))
            corpus_manifest = str(args.corpus_manifest.resolve().relative_to(root))
            configs = strict_json(args.effective_config)
            expected_paths = {"deterministic"} if args.deterministic_only else {
                "deterministic", "semantic", "semantic_pure"}
            if not isinstance(configs, dict) or set(configs) != expected_paths:
                raise ValueError("explicit effective configurations required for every selected path")
            from ml.scoring_model import validate_effective_configuration, load_effective_configurations
            for path, config in configs.items():
                validate_effective_configuration(config)
                if config['mode'] != {'deterministic':'deterministic','semantic':'hybrid','semantic_pure':'pure'}[path]:
                    raise ValueError('CONFIG_INVALID: path/mode mismatch')
            if not args.deterministic_only:
                actual = load_effective_configurations(args.model)
                if any(configs[path] != actual[path] for path in actual):
                    raise ValueError('CONFIG_INVALID: declared and artifact settings differ')
            versions = installed_versions()
            if verify_installed_lock(code / "uv.lock", versions):
                raise ValueError("installed environment differs from uv.lock")
            code_files = source_inventory(code)
            for name in ("uv.lock", "pyproject.toml", "src/khtn/governance/scoring_policy_v2.json"):
                code_files[name] = sha256_file(code / name)
            artifact = None
            if not args.deterministic_only:
                model_root = args.model.resolve()
                files = {str(p.relative_to(model_root)): sha256_file(
                    confined_path(model_root, str(p.relative_to(model_root))))
                    for p in sorted(model_root.rglob("*")) if p.is_file() and ".git" not in p.parts}
                if (not any(name.endswith(".safetensors") for name in files)
                        or not {"config.json", "tokenizer_config.json", "scoring_config.json",
                                "ordinal_calibration.json", "effective_configuration.json"} <= files.keys()):
                    raise ValueError("incomplete full model artifact")
                lineage = validate_artifact_lineage(model_root, root)
                artifact = {"root": str(model_root), "files": files}
            else:
                lineage = {'dependencies':{}}
            freeze = {"schema_version": "scoring-input-manifest-v2", "label": args.label,
                      "repo_root": str(root), "code_root": str(code), "code_files": code_files,
                      "corpus": corpus, "corpus_manifest": corpus_manifest,
                      "data_files": {**lineage['dependencies'], **{name: sha256_file(confined_path(root, name))
                                     for name in (corpus, corpus_manifest)}},
                      "artifact": artifact, "effective_configs": configs,
                      "installed_versions": versions,
                      "code_revision_sha256": canonical_sha(
                          {name:digest for name,digest in code_files.items() if name.endswith('.py')}),
                      "canonicalization": "json-sort-compact-utf8-v1"}
            args.output.parent.mkdir(parents=True, exist_ok=True)
            atomic_json(args.output, freeze)
        except (OSError, ValueError, TypeError, KeyError) as exc:
            print(json.dumps({"status": "INVALID", "reason_codes": ["CONFIG_INVALID"],
                              "detail": str(exc)}))
            return 3
        print(json.dumps({"status": "FROZEN", "label": args.label,
                          "input_manifest_sha256": sha256_file(args.output),
                          "approval_created": False}))
        return 0
    freeze = build(args.label, args.model.resolve())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(freeze, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                           encoding="utf-8")
    print(json.dumps({"label": freeze["label"], "output": str(args.output),
                      "fingerprint": freeze["model"]["fingerprint"],
                      "files": len(freeze["files"])}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
