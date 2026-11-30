"""Immutable execution primitives shared by scoring producers and verifiers.

A successful process receipt proves execution only. Domain inventories, metrics,
policy and authority remain separate acceptance checks.
"""
from __future__ import annotations

import hashlib
import importlib.metadata
import json
import os
import signal
import subprocess
import sys
import tempfile
import tomllib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from khtn.governance.scoring_acceptance import confined_path, strict_json


def sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def canonical_sha(value: Any) -> str:
    data = json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=False, allow_nan=False).encode('utf-8')
    return hashlib.sha256(data).hexdigest()


def source_inventory(root: Path) -> dict[str, str]:
    return {str(path.relative_to(root)): sha(path)
            for folder in ('src/khtn', 'ml', 'scripts')
            for path in sorted((root/folder).rglob('*.py')) if '__pycache__' not in path.parts}


def installed_versions() -> dict[str, str]:
    result = {}
    for distribution in importlib.metadata.distributions():
        name = distribution.metadata.get('Name')
        if name:
            normalized = name.lower().replace('_', '-').replace('.', '-')
            if normalized in result and result[normalized] != distribution.version:
                raise ValueError(f'ambiguous installed distribution: {normalized}')
            result[normalized] = distribution.version
    return dict(sorted(result.items()))


def verify_installed_lock(lock: Path, versions: dict[str, str]) -> list[str]:
    """Every observed distribution must resolve to the frozen environment lock.

    PEP 440 local build suffixes (for example +cpu) may refine a public pinned
    version; the full installed version remains bound in the input manifest.
    """
    try:
        packages = tomllib.loads(lock.read_text())['package']
        locked = {}
        for package in packages:
            locked.setdefault(package['name'], set()).add(package['version'])
        if not versions or any(version.split('+')[0] not in
                               {v.split('+')[0] for v in locked.get(name, set())}
                               for name, version in versions.items()):
            return ['RUN_IDENTITY_MISMATCH']
    except (OSError, ValueError, TypeError, KeyError):
        return ['RUN_IDENTITY_MISMATCH']
    return []


def capture_identity(code_root: Path, *, seed: int) -> dict:
    root = code_root.resolve()
    imports = []
    for name, module in sorted(sys.modules.copy().items()):
        location = getattr(module, '__file__', None)
        if not location or not (name in ('khtn', 'ml', 'scripts')
                                or name.startswith(('khtn.', 'ml.', 'scripts.'))):
            continue
        path = Path(location).resolve()
        if path.is_file():
            imports.append({'module': name, 'resolved_path': str(path), 'sha256': sha(path)})
    return {'python_executable': str(Path(sys.executable).resolve()), 'python_version': sys.version,
            'code_root': str(root), 'seed': seed, 'python_hash_seed': os.environ.get('PYTHONHASHSEED'),
            'code_revision_sha256': canonical_sha(source_inventory(root)),
            'installed_versions': installed_versions(), 'imports': imports}


def verify_identity(identity: dict, root: Path, files: dict, versions: dict, *, seed: int) -> list[str]:
    try:
        if (identity['code_root'] != str(root.resolve()) or identity['seed'] != seed
                or type(identity['seed']) is not int or identity['installed_versions'] != versions
                or identity['python_version'] != sys.version
                or identity['python_executable'] != str(Path(sys.executable).resolve())
                or identity['code_revision_sha256'] != canonical_sha(
                    {name:digest for name,digest in files.items() if name.endswith('.py')})
                or not identity['imports']):
            return ['RUN_IDENTITY_MISMATCH']
        names = set()
        for item in identity['imports']:
            if item['module'] in names:
                return ['RUN_IDENTITY_MISMATCH']
            names.add(item['module'])
            path = Path(item['resolved_path'])
            relative = str(path.relative_to(root.resolve()))
            if (confined_path(root, relative) != path or relative not in files
                    or item['sha256'] != files[relative] or sha(path) != files[relative]):
                return ['RUN_IDENTITY_MISMATCH']
    except (KeyError, ValueError, TypeError, OSError):
        return ['RUN_IDENTITY_MISMATCH']
    return []


def verify_result_binding(receipt: dict, manifest: Path, result: Path, expected: dict) -> list[str]:
    errors = []
    try:
        if any(receipt.get(key) != value for key, value in expected.items()):
            errors.append('RUN_IDENTITY_MISMATCH')
        modes = {'deterministic':'deterministic', 'semantic':'hybrid', 'semantic_pure':'pure'}
        if receipt.get('mode') != modes.get(receipt.get('path'), 'INVALID'):
            errors.append('RUN_IDENTITY_MISMATCH')
        if receipt.get('state') != 'SUCCEEDED' or type(receipt.get('worker_exit')) is not int \
                or receipt['worker_exit'] != 0:
            errors.append('EXECUTION_FAILED')
        manifest_sha = sha(manifest)
        if (receipt.get('input_manifest_sha256') != manifest_sha
                or receipt.get('post_input_manifest_sha256') != manifest_sha
                or not result.is_file() or receipt.get('result_sha256') != sha(result)):
            errors.append('STALE_RESULT')
    except (OSError, ValueError, TypeError):
        errors.append('STALE_RESULT')
    return sorted(set(errors))


def atomic_json(path: Path, value: Any) -> None:
    """Publish a fully flushed JSON file without replacing prior evidence."""
    fd, name = tempfile.mkstemp(prefix='.'+path.name, suffix='.partial', dir=path.parent)
    temp = Path(name)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as handle:
            json.dump(value, handle, ensure_ascii=False, sort_keys=True, allow_nan=False)
            handle.write('\n')
            handle.flush()
            os.fsync(handle.fileno())
        os.link(temp, path)
        directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        temp.unlink(missing_ok=True)


def execute_attempt(command: list[str], directory: Path, input_hashes: dict[str, str], *,
                    timeout: float = 1800, parent_run_id: str | None = None,
                    environment: dict | None = None) -> dict:
    """Own a new directory, fence input drift and publish one terminal receipt."""
    if timeout <= 0 or timeout > 1800:
        raise ValueError('path timeout must be in (0, 1800] seconds')
    try:
        directory.mkdir(parents=True, exist_ok=False)
    except FileExistsError:
        return {'state':'FAILED', 'exit_code':3, 'reason_codes':['RUN_EXISTS']}
    started = datetime.now(timezone.utc).isoformat()
    failures = []
    worker_exit = None
    result = directory/'result.json'

    def drifted():
        return any(not Path(name).is_file() or sha(Path(name)) != digest
                   for name, digest in input_hashes.items())

    try:
        if not input_hashes or drifted():
            failures.append('INPUT_HASH_MISMATCH')
        else:
            with (directory/'worker.log').open('wb') as handle:
                process = subprocess.Popen(command, cwd=directory, env=environment,
                                           stdout=handle, stderr=subprocess.STDOUT, start_new_session=True)
                try:
                    worker_exit = process.wait(timeout=timeout)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    worker_exit = process.wait()
                    failures.append('TIMEOUT')
            if worker_exit != 0:
                failures.append('EXECUTION_FAILED')
            if drifted():
                failures.append('INPUT_HASH_MISMATCH')
            if not result.is_file():
                failures.append('RESULT_MISSING')
            else:
                strict_json(result)
    except (OSError, ValueError, TypeError) as exc:
        failures.append('EXECUTION_FAILED')
        atomic_json(directory/'failure.json', {'error':type(exc).__name__, 'detail':str(exc)})
    receipt = {'version':'scoring-process-attempt-v2', 'run_id':directory.name,
               'parent_run_id':parent_run_id, 'started_at':started,
               'finished_at':datetime.now(timezone.utc).isoformat(),
               'state':'FAILED' if failures else 'SUCCEEDED', 'worker_exit':worker_exit,
               'exit_code':2 if failures else 0, 'command':command, 'timeout_seconds':timeout,
               'input_sha256':input_hashes, 'reason_codes':sorted(set(failures)),
               'result_sha256':None if failures else sha(result)}
    atomic_json(directory/'terminal.json', receipt)
    return receipt


def manifest_hashes(manifest: dict) -> dict[str, str]:
    """Resolve every declared input before any worker is launched."""
    hashes = {}
    for root_key, files_key in (('code_root', 'code_files'), ('repo_root', 'data_files')):
        root = Path(manifest[root_key])
        files = manifest[files_key]
        if not files:
            raise ValueError('empty input inventory')
        for name, digest in files.items():
            path = confined_path(root, name)
            if str(path) in hashes and hashes[str(path)] != digest:
                raise ValueError('conflicting input identity')
            hashes[str(path)] = digest
    artifact = manifest.get('artifact')
    if artifact is not None:
        if not artifact['files']:
            raise ValueError('empty model artifact')
        for name, digest in artifact['files'].items():
            path = confined_path(Path(artifact['root']), name)
            hashes[str(path)] = digest
    return hashes
