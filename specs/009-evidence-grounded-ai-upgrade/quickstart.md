# Verification and implementation handoff

This document gives runnable **authoring** commands and separately marks future runtime work. Run from `/home/ubuntu/Documents/education`. No product/model deployment is performed by these instructions during the planning turn.

## Read and inspect

1. Read global Codex memory, project constitution, current project memory and `feature_list.json` before each implementation session.
2. Read this package's system-review, plan, spec, evaluation, consumers, data model, contracts and obligation ledger. Recheck current code; older 004/005/006/008 receipts are historical.
3. Record a fresh `codex_harness_run_id`, source/configuration/fixture/model hashes and phase evidence. Preserve user files and consumed R6 data.

## Authoring commands

```bash
SPECIFY_FEATURE_DIRECTORY=specs/009-evidence-grounded-ai-upgrade ./.specify/scripts/bash/check-prerequisites.sh --json --require-tasks --include-tasks
.venv/bin/python scripts/lint_spec.py --spec specs/009-evidence-grounded-ai-upgrade --stage authoring --format json
```

The optional external-backed semantic linter may expose inherited parser/manifest limitations; retain its actual result and keep formal readiness blocked. Codex can continue independent draft authoring without the optional Reasonix engine. Schema/link/task accounting checks are narrower than semantic admission and never override that result.

Agent context was updated using `.specify/scripts/bash/update-agent-context.sh agy` because this repository already maintains `.agent/rules/specify-rules.md`. The active feature pointer now selects009; prior008 documents remain intact. The shell script's `BRANCH` field is a feature identifier, not proof that a Git branch was created.

## Existing checks to inherit during implementation

Use the exact commands and required native artifacts in `feature_list.json`, especially E10/E14/E21/E22–E30, feature004 scoring routes, feature005/006 obligations and feature008 boundary qualification. Existing focused tests include:

```bash
.venv/bin/pytest -q tests/unit/test_scoring_contracts.py tests/unit/test_scoring_quality.py tests/unit/test_library_provider.py tests/unit/test_library_responses.py tests/unit/test_lesson_pedagogy.py tests/unit/test_pedagogy_advisor.py
.venv/bin/pytest -q tests/integration/test_criterion_scoring.py tests/integration/test_lesson_worker.py tests/integration/test_library_provider_admission.py tests/integration/test_boundary_008.py
```

These commands are not claimed executed in the planning turn. Integration tests use their approved disposable database fixture paths; never reset `data/demo.db` or a user's active tenant. Run mapped real-browser rehearsals and parsed exports when those surfaces change, preserving action/request/readback/render/control plus console/network records.

## Planned new evaluators

The commands in `obligations.json` mostly name future selectors. AI-001 now has a partial executable CLI inventory check; its MODEL/custody proof remains open. Implement other selectors before use. Extend the repository's existing acceptance/qualification tools with native receipt requirements rather than accepting invented files or writing a weaker parallel gate. Add actual browser rehearsal commands, provider fixtures, worker kill/replay and artifact parsers to routing as implementation lands.

Real-provider evaluation requires an admitted provider/configuration, authorized data purpose and budget. A fake HTTPS provider is useful protocol evidence but cannot qualify semantic capability. Hands-on competitor studies and school rollout require the named access/authority; do not substitute public marketing or simulated teachers.

## Stop and rollback conditions

- Any authority, tenant, source or rubric mismatch: stop publication and preserve evidence.
- Semantic quality inconclusive: remain review-only/current route; do not silently lower thresholds.
- Model or prompt change: requalify affected task/slices; don't reuse old receipt as current.
- Rollback: disable new routing for new jobs, retain committed decisions and audit data, drain/settle pinned jobs; no destructive reverse migration.

Planning evidence lives in `evidence/codex-ai-upgrade-plan-20260919/`. It is not an implementation or school acceptance receipt.
