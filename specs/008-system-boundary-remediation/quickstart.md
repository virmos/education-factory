# Verification and implementation handoff

Start from repository root. Preserve unrelated dirty files and historical receipts. Implementation is in progress. `tests/integration/test_boundary_008.py` contains focused runnable tests; the full named obligation/child selector inventory remains incomplete. Current evidence is local synthetic and does not qualify this pack for release.

## Authoring checks available now

```bash
.venv/bin/python specs/008-system-boundary-remediation/tools/validate_plan.py
bash .specify/scripts/bash/check-prerequisites.sh --json --require-tasks --include-tasks
.venv/bin/python scripts/lint_spec.py --spec specs/008-system-boundary-remediation --stage ready --format json
```

The last command may require an optional external lint engine; retain its exact failure instead of treating an unavailable engine as success. Read review.md for the resulting readiness status.

## Implementation sequence

Complete T001–T003 and story dependencies in tasks.md. Create new integration file and every declared test/child; fail first against current defects. Run new tests with the project's configured PostgreSQL fixture and actual worker runtime. Representative future command:

```bash
.venv/bin/python -m pytest tests/integration/test_boundary_008.py -vv --junitxml=evidence/<run-id>/boundary.xml
```

Use current project dependency runner if required; do not install or upgrade packages merely to follow this spelling. Set up a disposable database with the full migration chain and actual runtime role. Record PostgreSQL version, role privileges, pool isolation, two-session concurrency schedule and final committed edge set. Exercise real APIs and separate worker process. In-process synchronous service calls cannot close worker obligations.

Read feature_list.json and docs/general_harness/harness.md again before selecting inherited tests; supplement routing for the new tests in T069. Run affected curriculum reasoning, graph traversal, scoring quality, trusted evidence, result correction, teacher override and instructional planner suites; also assigned frontend/format checks. Existing review recorded55 passes but those are historical and cannot close this pack.

For UI verification use served browser flows with deterministic fixture IDs: selected/unselected learners, teacher correction, stale candidate, class switch, mapping save/reload, intake cycle report. Retain screenshot/text, console/network, request/response and authoritative follow-up plus unaffected control. Export proof requires four actual worker-backed artifacts, parsed values and PDF/DOCX rendered pages. Use proposed local30-second completion fixture target and60-second poll timeout; failed/pending is not accepted.

## Required receipt

Each OB receipt contains run ID, source/config hashes, tenant/class/actor fixture identities, child IDs and results, command/exit, authority/projection versions, relevant browser/network/console or database/artifact files, expected/actual values and control identity. No personal data beyond authorized synthetic fixtures. Qualifier must reject empty child inventories, skipped children, stale hashes, unexpected formats and proof from a different environment.

Before any closure claim populate all applicable Codex run phases through exact_verification. Shared deployment claims additionally require evidence from that deployment. No deployment is requested by the planning task.

## Local qualification checker

Run `.venv/bin/python scripts/qualify_boundary.py --evidence evidence/<run-id>`. Exit 1 is expected for an incomplete run. The checker requires `release-manifest.json`, `run.json`, and one `OB-xxx.json` per obligation. It checks complete child inventories, current source/config hashes, completed phases, successful command logs, fail-first rejection logs, exact outcomes, unaffected controls, native evidence types and artifact hashes. It does not certify the truth of externally supplied receipts; reviewers must inspect the cited evidence.

Manifest fields: `schema_version:1`, `run_id`, `environment`, `children`, `source_hashes`, `postgres_version`, `runtime_role`, `transaction_isolation`, and `fixture_provenance`. Source hashes must match `scripts.qualify_boundary.source_inventory(repo)` exactly. Each obligation receipt carries the same run/environment/hashes, its `obligation` ID, `artifacts` entries (`path`, `sha256`, `kind`), `commands` (`argv`, `exit_code`, `log`), a nonzero `fail_first` command receipt, and `children`. Child entries require `id`, `status:"passed"`, equal nonempty `expected`/`actual` objects, a named `control` with equal expected/actual values, and referenced artifact paths. All paths are relative to the evidence directory. Do not generate passing receipts merely by copying the expected values.
