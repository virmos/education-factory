"""Calibration custody and atomic test-consumption controls.

These bind artifacts; they do not confer reviewer authority. The operator must
protect the manifest and ledger from edits/deletion using deployment ACLs.
"""
import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from ml.data_contract import normalized


def commitment(row):
    return hashlib.sha256(json.dumps(row, sort_keys=True, ensure_ascii=False,
                                     separators=(',', ':')).encode()).hexdigest()


def build_partition_manifest(rows, assignments):
    """Use explicit operator assignments; never rename authors to manufacture independence."""
    ids = [row['id'] for row in rows]
    if len(ids) != len(set(ids)) or set(ids) != set(assignments):
        raise ValueError('Distinct complete assignment IDs required')
    roles = {'train', 'selection', 'calibration', 'sealed_test', 'challenge'}
    if set(assignments.values()) - roles or not {'train', 'selection', 'calibration'} <= set(assignments.values()):
        raise ValueError('Training, selection and calibration assignments required')
    seen = {}
    result = {}
    for row in rows:
        role = assignments[row['id']]
        expected = 'dev' if role in {'selection', 'calibration'} else role
        if row.get('split') != expected:
            raise ValueError('Assignment does not match row split')
        families = [(field, row.get(field)) for field in
                    ['author_id', 'source_family', 'scenario_family', 'paraphrase_origin']]
        if any(not value for _, value in families):
            raise ValueError('Missing independence family')
        families += [('text', normalized(row['text']))]
        families += [('source_page', value) for value in row.get('source_pages', [])]
        for family in families:
            previous = seen.setdefault(family, role)
            if previous != role:
                raise ValueError('Shared family crosses partition roles')
        result[row['id']] = {'role': role, 'sha256': commitment(row)}
    return {'schema_version': 1, 'status': 'FROZEN_PARTITION_ASSIGNMENTS', 'rows': result,
            'promotion_allowed': False,
            'limitation': 'Exact family/content binding; near-duplicate screening and independent authority separate'}


def verify_training_handoff(rows, manifest_path):
    manifest = json.loads(Path(manifest_path).read_text())
    if manifest.get('status') != 'FROZEN_PARTITION_ASSIGNMENTS':
        raise ValueError('Frozen partition manifest required')
    entries = manifest.get('rows', {})
    if not isinstance(entries, dict) or not entries:
        raise ValueError('Nonempty partition manifest required')
    permitted = {key for key, value in entries.items() if value['role'] in {'train', 'selection'}}
    ids = [row['id'] for row in rows]
    if set(ids) - permitted:
        raise ValueError('Training handoff contains reserved calibration/test rows')
    if set(ids) != permitted or len(ids) != len(set(ids)):
        raise ValueError('Training handoff IDs do not match complete permitted set')
    for row in rows:
        item = entries[row['id']]
        if commitment(row) != item['sha256']:
            raise ValueError('Training row commitment mismatch')
        if row['split'] != ('train' if item['role'] == 'train' else 'dev'):
            raise ValueError('Training row role mismatch')
    return hashlib.sha256(Path(manifest_path).read_bytes()).hexdigest()


def claim_evaluation(ledger_path, row_commitments, run_id):
    """Consume overlapping rows atomically before metrics; crashes remain consumed.

    No unlock or reset path is exposed here. Administrative recovery requires
    a custodian decision, not a retry with a renamed output or split.
    """
    if not row_commitments or len(row_commitments) != len(set(row_commitments)):
        raise ValueError('Distinct nonempty evaluation commitments required')
    path = Path(ledger_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path, timeout=30, isolation_level=None) as database:
        database.execute('CREATE TABLE IF NOT EXISTS consumed '
                         '(row_key TEXT PRIMARY KEY, run_id TEXT NOT NULL, claimed_at TEXT NOT NULL)')
        database.execute('BEGIN IMMEDIATE')
        try:
            now = datetime.now(timezone.utc).isoformat()
            database.executemany('INSERT INTO consumed VALUES (?, ?, ?)',
                                 [(key, run_id, now) for key in row_commitments])
            database.execute('COMMIT')
        except sqlite3.IntegrityError as exc:
            database.execute('ROLLBACK')
            raise ValueError('Sealed rows already consumed; a new evaluation output cannot reopen them') from exc
