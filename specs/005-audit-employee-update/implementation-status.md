# Implementation status — 2026-09-08

Source implementation and test acceptance are separate. The user requested repairs but explicitly deferred test execution in this session. Existing Runtime/RBAC deployment receipts cover their recorded scope only. Checkboxes in tasks.md retain the whole task, including its acceptance oracle; an unchecked task does not mean no code exists.

| Tasks | Current implementation source | Remaining acceptance |
|---|---|---|
| T03/T04 | Employee audit-only/nullable-embedding migration `apps/branch_management/migrations/0052_attendance_bonus_policy.py`; `HraEmployeeOverride` and `apps/audit/migrations/0055_hra_employee_override.py` | Migration/backfill and mixed-version rollout verification T05/T25 |
| T06–T09/T27–T30 | `apps/audit/employee_profiles.py`, profile/effective-value modules, employee service/view/serializer routing | Complete field/reset/status/cascade/race and exact browser consumers; code inspection does not close these task bundles |
| T10/T11/T25 | Employee/report consumers use effective Audit profile data; see `consumer-trace-completion.md` for every independent reader/writer | Parsed independent artifacts and all operational quarantine controls remain mandatory |
| T14/T24/T31 | `apps/audit/bulk_employee_profiles.py`, Audit upload routing and `audit_employee_bulk_profile_task`; durable job/row/refresh recovery repair tracked in the current code change | Real worker crash, replay, broker outage, timeout/cancel, exact row accounting, captured-group and UI reconciliation acceptance deferred |
| T12/T13/T15–T17 | Existing service isolation tests in `apps/audit/tests/services/test_audit_employee_profiles.py` | Full Kafka/HRE positive controls, API/browser and cross-tenant/group matrix. The originally planned `tests/integration/test_audit_employee_isolation.py` does not exist |
| T18/T19 | Canonical feature source already active with 17 scenarios; repository routing/runbook synchronization is tracked in the current repair | Public current review/plan/receipt still required for admission |
| T21–T23/T26 | 59 authored obligations and consumer traces exist | Complete executable evaluator bindings, rejection evidence and performance are still acceptance gates |

## Existing tests and their boundaries

- `apps/audit/tests/services/test_audit_employee_profiles.py::AuditEmployeeProfileIsolationTests`: persisted title override with unchanged HRE title; stale activation rollback; Audit pregnancy [] with unchanged HRE pregnancy; Audit-only creation/code reservation without embedding; null pregnancy inheritance. These call services and do not prove all HTTP/frontend/worker paths.
- `apps/audit/tests/unit/test_bulk_employee_profiles.py::AuditEmployeeBulkPreparationTests`: blank preservation with false/zero, duplicate-code row marking with an unaffected valid row, formula rejection, required identity fields and oversized-file rejection. These prepare files; they do not execute a durable worker or prove crash recovery.
- `apps/audit/tests/unit/test_effective_employee_consumers.py`: effective-consumer helper assertions. These do not replace each independent persisted report/selector/artifact consumer.

Supporting test references are recorded below and in enforcement-ledger.json without inventing complete evaluator coverage or observed rejection. `evaluator: null` remains intentional where the authored obligation spans more variants/surfaces than an existing test. This session leaves runtime evidence empty.

## Recovery contract retained

`implementation-contract.md` §8 is authoritative: row receipt and mutation commit together; replay reads the receipt; durable counts sum to total; 300-second worker hard limit and queue deadline; reconciliation within 60 seconds; current authorization before disclosure. A committed profile mutation also requires durable HRA refresh intent. A callback publication failure cannot reverse the committed mutation or count one row as both success and failure. Recovery must operate from a periodic dispatcher/watchdog after process restart, with bounded retry and stale-worker fencing.

Tests and deployment are deferred. Use `../../docs/harness/audit-employee-update.md` for the later verification sequence and retain all task checkboxes that include unexecuted acceptance.

## Durable recovery repair sources

- `apps/audit/bulk_job_models.py`, migration 0059, `bulk_jobs.py`: stored ownership, request digest/key, captured update identities, row receipts, queue/worker deadlines, 72-hour durable retention window, HTTP 410 expiry response, cancellation and primary readback. Rows and receipts share one transaction; the watchdog settles remaining rows and retries publication.
- `apps/audit/refresh_models.py`, migration 0058, `refresh_outbox.py` and `refresh_tasks.py`: durable refresh intent with safe after-commit wakeup and periodic retry.
- Authored regression files: `apps/audit/tests/services/test_durable_employee_jobs.py` and `test_refresh_outbox.py`. These are unexecuted this session.
- Frontend employee progress handlers settle PARTIAL/TIMED_OUT/CANCELLED and retain unknown task outcomes for refresh; upload requests reuse an idempotency key when the response is lost.
- Deploy the additive migrations before web/workers, and enable both 30-second Beat drain entries. No deployment or migration was performed in this session.

Repository routing now includes both canonical features as blocked pending the deferred acceptance checks. Focused ledger support is authored, not executed. Static review: 23 Python files parsed and six frontend TypeScript files transpiled without syntax diagnostics; no typecheck, test suite, migration or deployment was run.

## Escape fixes implemented and executed (2026-09-14)

The three open escapes AITIMELOG-1754/1755/1756 now have implemented fixes and
checked-in fail-first evaluators, executed inside the deployed Box13 backend
image `aitimelog-web-server:box13-fix-jira-1753-1757-box13-e0fa1fcb` against the
Box13 Postgres test database.

| Escape | Implementation | Evaluator |
|---|---|---|
| 1754 | `seniority` is `read_only=True` on `AuditEmployeePayloadSerializer` (`apps/audit/employee_profiles.py`); a posted localized/`IntegerField`-invalid value is ignored and the stored integer survives. | `apps/audit/tests/services/test_audit_employee_profiles.py::test_seniority_is_read_only_and_ignores_the_localized_display_value` |
| 1755 | `require_explicit_audit_context_for_hra_actor` exempts actors with HRE write access via `_has_hre_employee_write_access`; a pure HRA actor is still forced to supply explicit audit context. | `apps/audit/tests/integration/test_hra_authorization_regressions.py::MixedRoleHreUpdateGuardRegressionTests` |
| 1756 | Audit bulk validation emits `Cột '<column>' ... ở dòng <n>` and attaches `error_field`/`error_code`; `_apply_audit_employee_rows` surfaces them in the per-row result. | `apps/audit/tests/unit/test_bulk_employee_profiles.py::AuditEmployeeBulkPreparationTests::test_invalid_cell_reports_line_and_column` |

The Reasonix controller executed the harness on Box13 on 2026-09-14
(`run-1789353862728-485455dc152b`): 17/17 scenarios satisfied and receipted,
`closure_eligible=true`, `feature admit` approved; the registry status is
`runtime-certified` and escapes 1754/1755/1756 are `closed`. The post-receipt
`FR-016` audit-consumer delta does not inherit that certification — its P2
(external `feature.yaml` sync), P3 (`enforcement-ledger.json` obligation↔evaluator
binding) and P7 (status-surface reconciliation) items are open. See the parity
status in `README.md` and `docs/feature-packs/audit-employee-update.md` §7 for the
authoring-gap analysis (`G-1754`/`G-1755`/`G-1756` in
`docs/standards/checklist-index.md`).
