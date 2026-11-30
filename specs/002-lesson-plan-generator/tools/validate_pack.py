#!/usr/bin/env python3
"""Offline specification checks only; does not certify the proposed product."""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
import re
import sys

try:
    from jsonschema import Draft202012Validator, FormatChecker
    from referencing import Registry, Resource
    SCHEMA_LIBRARY = True
except ImportError:
    Draft202012Validator = FormatChecker = Registry = Resource = None
    SCHEMA_LIBRARY = False

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]
checks: list[str] = []


def require(condition, name):
    if not condition:
        raise AssertionError(name)
    checks.append(name)


def selector_audit(ledger):
    present, missing_files, missing_functions = 0, [], []
    for item in ledger:
        selector = item['command'][-1]
        path, _, name = selector.partition('::')
        target = REPO / path
        if not target.exists():
            missing_files.append(selector)
        elif not re.search(r'def ' + re.escape(name) + r'\b', target.read_text()):
            missing_functions.append(selector)
        else:
            present += 1
    return present, missing_files, missing_functions


def schema_checks(schemas, registry):
    def validator(file, definition=None):
        schema = schemas[file]
        target = {'$ref': schema['$id'] + (f'#/$defs/{definition}' if definition else '')}
        return Draft202012Validator(target, registry=registry, format_checker=FormatChecker())

    def walk_refs(value, resolver):
        if isinstance(value, dict):
            if '$ref' in value:
                resolver.lookup(value['$ref'])
                checks.append('resolved:' + value['$ref'])
            for child in value.values():
                walk_refs(child, resolver)
        elif isinstance(value, list):
            for child in value:
                walk_refs(child, resolver)

    for name, schema in schemas.items():
        Draft202012Validator.check_schema(schema)
        checks.append('metaschema:' + name)
    for schema in schemas.values():
        walk_refs(schema, registry.resolver(schema['$id']))
    author = schemas['lesson-plan-authoring.json']
    plan = json.loads((ROOT / 'examples/lesson-45.json').read_text())
    projection = json.loads((ROOT / 'examples/export-45.json').read_text())
    pv = validator('lesson-plan-authoring.json', 'PlanContent')
    ev = validator('export-cv5512.json')
    pv.validate(plan)
    ev.validate(projection)
    checks.extend(['positive:lesson45', 'positive:export45'])
    require(plan['notes'] == 'SYNTHETIC_SCHEMA_FIXTURE_ONLY', 'examples:synthetic label')
    require(sum(a['duration_minutes'] for a in plan['activities'] if a['setting'] == 'IN_CLASS') == 45,
            'example:45 instructional minutes')
    require(sum(a['duration_minutes'] for a in plan['activities'] if a['setting'] == 'OUTSIDE_CLASS') == 10,
            'example:10 outside minutes')
    require(len(plan['activities']) == 6 and sum(len(a['tiers']) for a in plan['activities']) == 18,
            'example:6 activities18 tiers')
    require(projection['execution_activities'] == plan['activities'], 'projection:exact source activities')
    projected_ids = [i for section in projection['teaching_process'] for i in section['activity_ids']]
    require(projected_ids == [a['id'] for a in plan['activities']], 'projection:all source IDs exactly once')
    canonical = json.dumps(plan, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()
    require(projection['content_sha256'] == hashlib.sha256(canonical).hexdigest(), 'projection:content hash')
    for name, mutate in [
        ('missingTier3', lambda p: p['activities'][0]['tiers'].pop()),
        ('duplicateTier2', lambda p: p['activities'][0]['tiers'][2].update(tier=2)),
        ('emptyTier1Hints', lambda p: p['activities'][0]['tiers'][0].update(hints=[])),
        ('blankPrompt', lambda p: p['activities'][0]['tiers'][0].update(prompt='   ')),
        ('stringDuration', lambda p: p['activities'][0].update(duration_minutes='5')),
        ('booleanDuration', lambda p: p['activities'][0].update(duration_minutes=True)),
        ('extraTenant', lambda p: p.update(tenant_id='forged')),
        ('outsidePeriod', lambda p: p['activities'][-1].update(period=1)),
        ('missingCompetency', lambda p: p['objectives'][1].update(category='KNOWLEDGE')),
        ('invalidUUID', lambda p: p['activities'][0].update(id='not-a-uuid')),
    ]:
        bad = copy.deepcopy(plan)
        mutate(bad)
        require(bool(list(pv.iter_errors(bad))), 'schema rejection:' + name)
    bad = copy.deepcopy(projection)
    bad['teaching_process'][3]['section'] = 'PRACTICE'
    require(bool(list(ev.iter_errors(bad))), 'schema rejection:duplicate export group')
    review = {'expected_revision': 1, 'content_sha256': 'a' * 64, 'decision': 'APPROVE', 'reason': '',
              'checks': dict.fromkeys(['curriculum', 'pedagogy', 'logistics', 'differentiation', 'safety'], True)}
    rv = validator('lesson-plan-authoring.json', 'ReviewRequest')
    rv.validate(review)
    review['checks']['safety'] = False
    require(bool(list(rv.iter_errors(review))), 'schema rejection:approval without safety')
    review['decision'] = 'REJECT'
    require(bool(list(rv.iter_errors(review))), 'schema rejection:blank rejection reason')
    endpoints = author['x-endpoints']
    require(len({(x['method'], x['path']) for x in endpoints}) == len(endpoints), 'unique endpoint bindings')
    for endpoint in endpoints:
        for key in ['request', 'response']:
            ref = endpoint.get(key)
            if ref and ref != 'binary':
                registry.resolver(author['$id']).lookup(ref)
        require(endpoint['request_location'] == ('query' if endpoint['method'] == 'GET' else 'body'),
                'transport:' + endpoint['method'] + endpoint['path'])
    return author, endpoints


def main():
    if not SCHEMA_LIBRARY:
        print(json.dumps({'status': 'BLOCKED_PREREQUISITE', 'scope': 'SPECIFICATION_ARTIFACTS_ONLY',
                          'reason': 'SCHEMA_LIBRARY_MISSING',
                          'diagnostic': 'jsonschema/referencing unavailable; strict prerequisite gate fails closed',
                          'readiness': 0, 'runtime_acceptance': 'NOT_CLAIMED'}, indent=2))
        return 1
    schemas = {p.name: json.loads(p.read_text()) for p in (ROOT / 'contracts').glob('*.json')}
    registry = Registry()
    for schema in schemas.values():
        registry = registry.with_resource(schema['$id'], Resource.from_contents(schema))
    author, endpoints = schema_checks(schemas, registry)

    tasks_text = (ROOT / 'tasks.md').read_text()
    task_lines = [line for line in tasks_text.splitlines() if line.startswith('- [ ] T')]
    task_ids = []
    for line in task_lines:
        match = re.match(r'^- \[ \] (T\d{3})(?: \[P\])?(?: \[US[123]\])? .+`[^`]+/[^`]+`', line)
        require(bool(match), 'task format:' + line[:18])
        task_ids.append(match.group(1))
    require(task_ids == [f'T{i:03}' for i in range(1, 67)], 'tasks:66 sequential unique')
    spec = (ROOT / 'spec.md').read_text()
    expected = {f'{prefix}-{i:03}' for prefix, n in [('FR', 18), ('NFR', 8), ('ER', 4), ('D', 5)]
                for i in range(1, n + 1)} | {f'TL-{i:02}' for i in range(1, 7)} | {f'EC-{i:03}' for i in range(1, 8)}
    for source in expected:
        require(source in spec, 'spec source:' + source)
    ledger = json.loads((ROOT / 'obligations.json').read_text())['obligations']
    require([x['id'] for x in ledger] == [f'O{i:02}' for i in range(1, len(ledger)+1)], 'ledger:sequential')
    covered = {source for item in ledger for source in item['sources']}
    require(expected <= covered, 'ledger:all mandatory sources covered')
    require({f'C{i:02}' for i in range(1, 15)} <= {x['consumer'] for x in ledger}, 'ledger:all consumers')
    for item in ledger:
        for field in ['implementation_task', 'evaluator_task', 'verification_task']:
            require(item[field] in task_ids, 'binding:' + item['id'] + ':' + field)
        require(item['command'][:4] == ['.venv/bin/python', '-m', 'pytest', '-q'] and
                '::test_' in item['command'][-1], 'selector:' + item['id'])
        require(all(item[k] for k in ['oracle', 'nearest_control', 'wrong_implementation', 'owner']),
                'oracle:' + item['id'])
        require(item['status'] == 'PLANNED' and item['current_rejection_evidence'] == 'NOT_EXECUTED',
                'enforcement truth:' + item['id'])
    present, missing_files, missing_functions = selector_audit(ledger)
    require(not missing_files and not missing_functions,
            'selector missing:' + (','.join((missing_files + missing_functions)[:3])))
    checks.append(f'selectors:present={present}')
    plan_doc = (ROOT / 'plan.md').read_text()
    require(all('| ' + item['id'] + ' |' in plan_doc for item in ledger), 'ledger:human table parity')
    amendment = {f'O{i}' for i in range(96, 102)}
    require(amendment <= {item['id'] for item in ledger}, 'ledger:amendment obligations present')
    require(all(('| ' + oid + ' |') in plan_doc for oid in amendment), 'plan:amendment obligations documented')
    o93 = next(item for item in ledger if item['id'] == 'O93')
    require('expert-elicited' in o93['oracle'] and 'uncalibrated' not in o93['oracle'],
            'ledger:O93 calibrated wording matches plan')
    sql = (ROOT / 'contracts/schema.sql').read_text()
    require(sql in (ROOT / 'data-model.md').read_text(), 'DDL:document exact parity')
    require((ROOT / 'contracts/pre-schema.sql').read_text() in (ROOT / 'data-model.md').read_text(),
            'PRE DDL:document exact parity')
    for path in ROOT.rglob('*.md'):
        source = path.read_text()
        require('[NEEDS CLARIFICATION' not in source and '[FEATURE NAME]' not in source,
                'no unresolved marker:' + path.name)
        for target in re.findall(r'\]\(([^)]+)\)', source):
            if '://' in target or target.startswith('#'):
                continue
            require((path.parent / target.split('#')[0]).exists(), 'local link:' + target)
    print(json.dumps({'status': 'PASS',
                      'scope': 'SPECIFICATION_ARTIFACTS_ONLY', 'checks': len(checks),
                      'schemas': len(schemas), 'endpoints': len(endpoints),
                      'tasks': len(task_ids), 'obligations': len(ledger),
                      'selector_files_missing': len(missing_files),
                      'selector_functions_missing': len(missing_functions),
                      'readiness': 1,
                      'runtime_acceptance': 'NOT_CLAIMED'}, indent=2))
    return 0


if __name__ == '__main__':
    try:
        code = main()
    except Exception as exc:
        print(json.dumps({'status': 'FAIL', 'type': type(exc).__name__, 'detail': str(exc)}, indent=2))
        sys.exit(1)
    sys.exit(code)
