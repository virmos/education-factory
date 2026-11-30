"""Validate feature006 authoring structure only; never product acceptance."""
import json
import re
from pathlib import Path


def validate(root):
    errors = []
    ledger = json.loads((root / 'obligations.json').read_text())
    obligations = ledger['obligations']
    spec = (root / 'spec.md').read_text()
    tasks = (root / 'tasks.md').read_text()
    task_ids = re.findall(r'^- \[[ x]\] (T\d{3})\b', tasks, re.M)
    unchecked = re.findall(r'^- \[ \] (T\d{3})\b', tasks, re.M)
    if len(task_ids) != len(set(task_ids)) or len(task_ids) != 66:
        errors.append('Task inventory must contain 66 unique tasks')
    clauses = set(re.findall(r'^(FR-\d{3}|ER-\d{3}):', spec, re.M))
    covered = {c for o in obligations for c in o['source_clauses']}
    if clauses != covered:
        errors.append(f'Clause coverage mismatch: {sorted(clauses ^ covered)}')
    ids = {o['id'] for o in obligations}
    if len(ids) != len(obligations) or len(ids) != 21:
        errors.append('Expected 21 unique obligations')
    by_id = {o['id']: o for o in obligations}
    for o in obligations:
        for field in ['owner', 'profile', 'scenario', 'wrong_behavior', 'nearest_control',
                      'failure_response', 'evaluator_selector', 'implementation_paths',
                      'evaluator_command', 'verification_command']:
            if not o.get(field):
                errors.append(f'{o["id"]}: missing {field}')
        if o['status'] == 'PLANNED':
            if o['verification_evidence'] or o['command_state'] != 'PLANNED_NOT_IMPLEMENTED':
                errors.append(f'{o["id"]}: planning state must not claim execution')
        elif o['status'] in ('AI_VERIFIED', 'IMPLEMENTED_VERIFIED'):
            if not o['verification_evidence'] or o['command_state'] != 'RUNNABLE':
                errors.append(f'{o["id"]}: verified state requires runnable evidence')
        else:
            errors.append(f'{o["id"]}: unknown status {o["status"]}')
        for field in ['evaluator_task', 'implementation_task', 'verification_task']:
            if o[field] not in task_ids:
                errors.append(f'{o["id"]}: unknown task {o[field]}')
        for dep in o['dependencies']:
            if dep not in ids:
                errors.append(f'{o["id"]}: missing dependency {dep}')
            else:
                line = next((s for s in tasks.splitlines()
                             if re.match(r'- \[[ x]\] '+o['evaluator_task']+r'\b', s)), '')
                if by_id[dep]['verification_task'] not in line:
                    errors.append(f'{o["id"]}: task missing dependency {dep}')
    visiting, visited = set(), set()
    def visit(oid):
        if oid in visiting:
            errors.append(f'Dependency cycle at {oid}')
            return
        if oid in visited:
            return
        visiting.add(oid)
        for dep in by_id[oid]['dependencies']:
            if dep in by_id:
                visit(dep)
        visiting.remove(oid)
        visited.add(oid)
    for oid in ids:
        visit(oid)
    variants = json.loads((root / 'scenario-variants.json').read_text())['variants']
    variant_ids = [v['id'] for v in variants]
    expected_ids = [c for o in obligations for c in o['required_children']]
    if len(variant_ids) != len(set(variant_ids)) or sorted(variant_ids) != sorted(expected_ids):
        errors.append('Mandatory child inventory mismatch')
    for v in variants:
        o = by_id[v['obligation_id']]
        slug = v['id'].split('.', 1)[1]
        if v['selector'] != o['evaluator_selector'] + '[' + slug + ']':
            errors.append('Incorrect child selector: ' + v['id'])
        if any(not v.get(k) for k in ['profile', 'oracle', 'wrong_behavior', 'nearest_control']):
            errors.append('Incomplete child contract: ' + v['id'])
    ancestors = set()
    def collect(oid):
        for dep in by_id[oid]['dependencies']:
            if dep in by_id and dep not in ancestors:
                ancestors.add(dep)
                collect(dep)
    collect('Q20')
    if ancestors != ids - {'Q20'}:
        errors.append('Final qualification does not depend on all obligations')
    for path in root.rglob('*.md'):
        for target in re.findall(r'\]\(([^)]+)\)', path.read_text()):
            if '://' not in target and not target.startswith('#'):
                if not (path.parent / target.split('#')[0]).exists():
                    errors.append(f'Broken local link {path.name}: {target}')
    return {'scope': 'authoring_only', 'obligations': len(obligations),
            'tasks': len(task_ids), 'children': len(variants), 'source_clauses': len(clauses),
            'errors': errors, 'product_verified': False}


if __name__ == '__main__':
    result = validate(Path(__file__).resolve().parents[1])
    print(json.dumps(result, indent=2))
    raise SystemExit(1 if result['errors'] else 0)
