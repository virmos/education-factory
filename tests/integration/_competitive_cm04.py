from __future__ import annotations

import copy
import hashlib
import json
import tempfile
from collections.abc import Callable
from pathlib import Path

from ml.data_custody import execute_admitted_scoring_data
from scripts import build_scoring_evaluation as build

RUBRIC_REVISION = 'a' * 64
SOURCE_CONTENT = {'r1': {'question': 'What is velocity?', 'answer': 'distance divided by time'}}


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                     ensure_ascii=False).encode()).hexdigest()


def _corpus(root):
    source_path = root / 'source.json'
    source_path.write_text(json.dumps(SOURCE_CONTENT), encoding='utf-8')
    digest = hashlib.sha256(source_path.read_bytes()).hexdigest()
    rows = [{
        'id': 'r1', 'source_id': 's1', 'source_record_id': 'r1', 'source_sha256': digest,
        'content': SOURCE_CONTENT['r1'], 'origin': 'SYNTHETIC', 'authentic': False,
        'allowed_purposes': ['evaluation'], 'question_family': 'velocity',
        'rubric_family': 'velocity-rubric', 'source_template_family': 'velocity-template',
        'rubric_revision': RUBRIC_REVISION, 'split': 'development',
        'label_provenance': 'SYNTHETIC_ORACLE'}]
    sources = {'s1': {
        'source_id': 's1', 'path': 'source.json', 'sha256': digest, 'origin': 'SYNTHETIC',
        'authentic': False, 'rights_status': 'AUTHORIZED',
        'allowed_purposes': ['evaluation', 'training']}}
    return rows, sources


def _split_rows(near=False):
    first = 'Explain how the velocity of a moving object can be calculated from its distance and time.'
    second = 'Explain how the velocity of a moving object can be calculated using its distance and time.'
    return [
        {'id': 'r1', 'source_id': 's1', 'source_record_id': 'r1', 'source_sha256': '1' * 64,
         'question_family': 'velocity', 'rubric_family': 'velocity-rubric',
         'source_template_family': 'velocity-template', 'split': 'development',
         'content': {'question': first if near else 'What is velocity?',
                     'answer': 'distance divided by time'}},
        {'id': 'r2', 'source_id': 's1', 'source_record_id': 'r2', 'source_sha256': '2' * 64,
         'question_family': 'photosynthesis', 'rubric_family': 'plant-rubric',
         'source_template_family': 'plant-template', 'split': 'confirmation',
         'content': {'question': second if near else 'Which gas does photosynthesis produce?',
                     'answer': 'oxygen'}},
    ]


def _families():
    return {'s1:r1': 'family-velocity', 's1:r2': 'family-photosynthesis'}


def _review(rows, revision):
    return {'row_ids': ['r1', 'r2'], 'row_sha256': {row['id']: _digest(row) for row in rows},
            'reviewer_id': 'fixture-human', 'decision': 'DISTINCT_FAMILIES',
            'rationale': 'LOCAL_SYNTHETIC_FIXTURE', 'registry_revision': revision}


def _reviewers(revision):
    return {'revision': revision, 'scope': ['split_custody'], 'reviewers': {
        'fixture-human': {'person_id': 'p1', 'kind': 'HUMAN', 'subject_qualified': True,
                          'active': True, 'independent': True},
        'other-human': {'person_id': 'p2', 'kind': 'HUMAN', 'subject_qualified': True,
                        'active': True, 'independent': True}}}


def _rights_missing():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        rows, sources = _corpus(root)
        assert build.validate_scoring_data(rows, sources, root, purpose='evaluation') == []
        denied = copy.deepcopy(sources)
        denied['s1']['rights_status'] = 'DENIED'
        errors = build.validate_scoring_data(rows, denied, root, purpose='evaluation')
        assert errors == [{'reason': 'SOURCE_UNAUTHORIZED', 'row_id': 'r1', 'exit_code': 2}], errors
        absent = copy.deepcopy(sources)
        del absent['s1']['rights_status']
        errors = build.validate_scoring_data(rows, absent, root, purpose='evaluation')
        assert errors == [{'reason': 'DATA_PROVENANCE_INVALID', 'row_id': 'r1', 'exit_code': 2}], errors
        unauthorized = copy.deepcopy(sources)
        unauthorized['s1']['allowed_purposes'] = ['training']
        errors = build.validate_scoring_data(rows, unauthorized, root, purpose='evaluation')
        assert errors == [{'reason': 'PURPOSE_UNAUTHORIZED', 'row_id': 'r1', 'exit_code': 2}], errors


def _family_overlap():
    rows = _split_rows()
    families = _families()
    assert build.validate_split_custody(rows, source_families=families) == []
    overlap = copy.deepcopy(rows)
    overlap[1]['question_family'] = overlap[0]['question_family']
    errors = build.validate_split_custody(overlap, source_families=families)
    assert any(item['reason'] == 'SPLIT_FAMILY_OVERLAP' and item.get('field') == 'question_family'
               for item in errors), errors
    shared = {'s1:r1': 'lineage-velocity', 's1:r2': 'lineage-velocity'}
    errors = build.validate_split_custody(copy.deepcopy(rows), source_families=shared)
    assert any(item['reason'] == 'SPLIT_FAMILY_OVERLAP' and item.get('field') == 'canonical_family'
               for item in errors), errors
    unbound = build.validate_split_custody(copy.deepcopy(rows), source_families={'s1:r1': 'lineage'})
    assert any(item['reason'] == 'SOURCE_FAMILY_UNBOUND' and item['exit_code'] == 4
               for item in unbound), unbound


def _reviewer_alias():
    rows = _split_rows(near=True)
    families = _families()
    revision = 'split-registry-3'
    review = _review(rows, revision)
    assert build.validate_split_custody(rows, [review], _reviewers(revision), families) == []
    machine = _reviewers(revision)
    machine['reviewers']['fixture-human']['kind'] = 'MACHINE'
    errors = build.validate_split_custody(rows, [review], machine, families)
    assert any(item['reason'] == 'REVIEWER_NOT_HUMAN' and item['exit_code'] == 2
               for item in errors), errors
    aliased = _reviewers(revision)
    aliased['reviewers']['other-human']['person_id'] = 'p1'
    duplicate = copy.deepcopy(review)
    duplicate['reviewer_id'] = 'other-human'
    errors = build.validate_split_custody(rows, [review, duplicate], aliased, families)
    assert any(item['reason'] == 'REVIEWER_IDENTITY_DUPLICATE' for item in errors), errors


def _valid_synthetic():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        rows, sources = _corpus(root)
        assert build.validate_scoring_data(rows, sources, root, purpose='evaluation') == []
        blocked = build.validate_scoring_data(rows, sources, root, purpose='evaluation',
                                              require_authentic=True)
        assert blocked == [{'reason': 'AUTHENTIC_EVIDENCE_REQUIRED', 'row_id': 'r1', 'exit_code': 4}], blocked
        (root / 'rows.json').write_text(json.dumps(rows), encoding='utf-8')
        (root / 'sources.json').write_text(json.dumps(sources), encoding='utf-8')
        outcome = execute_admitted_scoring_data(root / 'rows.json', root / 'sources.json', root,
                                                purpose='evaluation',
                                                operation=lambda snapshot: len(snapshot))
        assert outcome['result'] == 1, outcome
        assert outcome['purpose'] == 'evaluation', outcome
        assert outcome['serving_authorized'] is False, outcome


def _source_drift():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        rows, sources = _corpus(root)
        (root / 'rows.json').write_text(json.dumps(rows), encoding='utf-8')
        (root / 'sources.json').write_text(json.dumps(sources), encoding='utf-8')
        outcome = execute_admitted_scoring_data(root / 'rows.json', root / 'sources.json', root,
                                                purpose='evaluation',
                                                operation=lambda snapshot: len(snapshot))
        assert outcome['result'] == 1, outcome

        def drift(snapshot):
            (root / 'source.json').write_text(json.dumps({'r1': {'question': 'changed', 'answer': 'x'}}),
                                              encoding='utf-8')
            return len(snapshot)

        try:
            execute_admitted_scoring_data(root / 'rows.json', root / 'sources.json', root,
                                          purpose='evaluation', operation=drift)
        except ValueError as exc:
            assert str(exc) == 'DATA_INPUT_DRIFT', exc
        else:
            raise AssertionError('source drift was not rejected')


CASES: dict[str, Callable[[], None]] = {
    'rights_missing': _rights_missing,
    'family_overlap': _family_overlap,
    'reviewer_alias': _reviewer_alias,
    'valid_synthetic': _valid_synthetic,
    'source_drift': _source_drift,
}
