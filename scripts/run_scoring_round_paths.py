#!/usr/bin/env python3
"""Run the sealed scoring corpus across deterministic/semantic/semantic_pure.

Each path runs in a fresh interpreter with an explicit code root prepended to
sys.path, so a PRE-ROUND baseline snapshot and the current candidate tree are
compared under identical conditions. The worker never writes to the corpus.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


def _requested_code_root(argv: list[str]) -> str | None:
    for index, argument in enumerate(argv):
        if argument == "--code-root" and index + 1 < len(argv):
            return argv[index + 1]
        if argument.startswith("--code-root="):
            return argument.split("=", 1)[1]
    return None


def _is_worker(argv: list[str]) -> bool:
    return "--worker" in argv


def _activate_code_root(argv: list[str]) -> str | None:
    root = _requested_code_root(argv)
    if not root:
        return None
    resolved = str(Path(root).resolve())
    if resolved not in sys.path:
        sys.path.insert(0, resolved)
    source = str(Path(resolved) / "src")
    if source not in sys.path:
        sys.path.insert(0, source)
    return resolved


if _is_worker(sys.argv):
    _activate_code_root(sys.argv)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def worker(args: argparse.Namespace) -> int:
    from khtn.domain.scoring_contract import PROVENANCE_MODEL, PROVENANCE_RULE
    from scripts.benchmark_scoring import run as benchmark_run

    corpus = Path(args.corpus)
    manifest = Path(args.manifest)
    mode = args.mode or ("pure" if args.path == "semantic_pure" else "hybrid")
    provenance = PROVENANCE_RULE if args.path == "deterministic" else PROVENANCE_MODEL
    infer = None
    scorer = None
    if args.path != "deterministic":
        from ml.scoring_model import load_scoring_model

        scorer = load_scoring_model(model_path=args.model or None, device=args.device, mode=mode)
        if scorer is None:
            raise SystemExit("semantic scorer unavailable")
        infer = scorer.infer

    output, exit_code = benchmark_run(corpus, manifest, None, infer=infer, provenance=provenance)
    code_root = _requested_code_root(sys.argv)
    meta = {
        "run_label": args.label,
        "path": args.path,
        "mode": mode,
        "device": args.device,
        "provenance": provenance,
        "code_root": code_root,
        "requested_model": args.model,
        "python_hash_seed": os.environ.get("PYTHONHASHSEED"),
        "python_executable": sys.executable,
        "model_path": None if scorer is None else scorer.model_path,
        "model_fingerprint": None if scorer is None else scorer.model_fingerprint,
        "scorer_config": None if scorer is None else dict(scorer.config),
        "corpus_path": str(corpus),
        "corpus_sha256": output["corpus_sha256"],
        "corpus_integrity_ok": output["corpus_integrity_ok"],
        "benchmark_exit_code": exit_code,
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = f"{args.label}-{args.path}"
    (out_dir / f"{stem}.json").write_text(
        json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out_dir / f"{stem}.meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return exit_code


def orchestrate(args: argparse.Namespace) -> int:
    corpus = Path(args.corpus)
    manifest_path = Path(args.manifest)
    if not corpus.is_file() or not manifest_path.is_file():
        print(f"missing corpus or manifest: {corpus} / {manifest_path}", file=sys.stderr)
        return 4
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    observed = file_hash(corpus)
    if manifest.get("sha256") != observed:
        print(f"corpus hash mismatch: manifest={manifest.get('sha256')} observed={observed}",
              file=sys.stderr)
        return 3
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    summary = {
        "run_label": args.label,
        "code_root": str(Path(args.code_root).resolve()),
        "corpus": str(corpus),
        "corpus_sha256": observed,
        "python_hash_seed": "0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "paths": {},
    }
    exit_code = 0
    for path in args.paths:
        stem = f"{args.label}-{path}"
        command = [
            sys.executable, str(Path(__file__).resolve()),
            "--worker",
            "--code-root", str(Path(args.code_root).resolve()),
            "--corpus", str(corpus),
            "--manifest", str(manifest_path),
            "--path", path,
            "--label", args.label,
            "--output-dir", str(out_dir),
            "--device", args.device,
        ]
        if args.model:
            command += ["--model", args.model]
        if path == "semantic_pure":
            command += ["--mode", "pure"]
        environment = dict(os.environ)
        environment["PYTHONHASHSEED"] = "0"
        completed = subprocess.run(command, env=environment, capture_output=True, text=True)
        log = completed.stdout + completed.stderr
        (out_dir / f"{stem}.log").write_text(log, encoding="utf-8")
        result_path = out_dir / f"{stem}.json"
        result = json.loads(result_path.read_text(encoding="utf-8")) if result_path.exists() else None
        meta = json.loads((out_dir / f"{stem}.meta.json").read_text(encoding="utf-8")) \
            if (out_dir / f"{stem}.meta.json").exists() else None
        summary["paths"][path] = {
            "exit_code": completed.returncode,
            "result": None if result is None else str(result_path),
            "meta": None if meta is None else str(out_dir / f"{stem}.meta.json"),
        }
        if completed.returncode != 0:
            exit_code = completed.returncode
        line = (f"{args.label} {path} exit={completed.returncode}")
        if result is not None:
            metrics = result["criterion_metrics"]
            line += (f" exact={metrics['exact_tick_accuracy']} f1={metrics['macro_f1']}"
                     f" fa={metrics['false_award_rate']} fd={metrics['false_deduction_rate']}"
                     f" mae={metrics['mean_absolute_error_ticks']}")
        print(line)
    (out_dir / f"{args.label}-summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return exit_code


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--corpus", type=Path)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--code-root", type=Path)
    parser.add_argument("--input-manifest", type=Path)
    parser.add_argument("--anchor", type=Path)
    parser.add_argument("--parent-run-id")
    parser.add_argument("--label", required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--paths", default="deterministic,semantic,semantic_pure")
    parser.add_argument("--path", default=None)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--model", default="")
    parser.add_argument("--mode", default=None)
    parser.add_argument("--worker", action="store_true")
    parser.add_argument("--output-stem")
    args = parser.parse_args()
    args.paths = [item for item in args.paths.split(",") if item]
    if args.input_manifest:
        # Parent launches a fresh interpreter; worker activates the declared
        # source root before importing any scoring implementation.
        if not args.worker and args.anchor is None:
            parser.error("--anchor is required with --input-manifest")
        if not args.worker:
            sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from scripts.scoring_execution_runner import orchestrate as run_v2, worker as worker_v2
        try:
            return worker_v2(args) if args.worker else run_v2(args)
        except (OSError, ValueError, TypeError, KeyError) as exc:
            result = {"state": "FAILED", "reason_codes": ["EXECUTION_FAILED"],
                      "detail": str(exc), "serving_authorized": False}
            if getattr(args, "v2_owned_directory", False):
                from khtn.governance.scoring_execution import atomic_json
                atomic_json(args.output_dir.resolve() / "summary.json", result)
            print(json.dumps(result))
            return 2
    if args.corpus is None or args.manifest is None or args.code_root is None:
        parser.error("legacy runs require --corpus, --manifest and --code-root")
    if args.worker:
        return worker(args)
    return orchestrate(args)


if __name__ == "__main__":
    raise SystemExit(main())
