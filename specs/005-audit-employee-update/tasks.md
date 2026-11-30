# Tasks: Audit Employee Update HRE Isolation

**Branch/Spec**: `specs/005-audit-employee-update` · **Status**: implementation exists; acceptance remains open. See [implementation-status.md](implementation-status.md) for source/test mappings. Decisions D01–D10 confirmed & accepted by user on 2026-09-07.

Unchecked tasks below retain their complete verification obligation and do not mean their product code is absent. No tests are rerun in this session, as requested.

## Phase 1: Setup & Preflight

- [ ] **T01-PREFLIGHT**: Verify existing migration chain in `apps/branch_management` and `apps/audit`. Check that no unapplied migrations exist.
- [ ] **T02-BRANCH-GUARD**: Record current baseline and preserve unrelated dirty work; use an isolated implementation checkout; verify test runner can execute `apps/audit` and `apps/branch_management` suites.

## Phase 2: Data Model & Schema Migrations

- [ ] **T03-MODEL-EMP-FLAG**: In `apps.branch_management.models.Employee`:
  - Add `is_audit_only = models.BooleanField(default=False, db_index=True)`.
  - Make `embedding` nullable (`VectorField(dimensions=512, null=True, blank=True)`) per D04.
  - Preserve `unique_client_employee` as an UNFILTERED constraint on `(code, branch)` to guarantee Base Reservation for audit-only employees per D01 Invariant 2.
- [ ] **T04-MODEL-OVERRIDE**: Create `HraEmployeeOverride` model in `apps/audit/models.py`:
  - Foreign keys to `Branch`, `AuditEmployeeGroup`, `Employee`, `Department`.
  - Fields for all overridable profile attributes (excluding `code` per D01 Invariant 1), including `status` (for "Đã nghỉ việc" per D03) and `pregnancy` (per D08).
  - `UniqueConstraint(fields=["branch", "group", "employee"])`.
  - Indexes: `idx_hra_emp_ovr_lookup`, `idx_hra_emp_ovr_dept`.
- [ ] **T05-MIGRATE-EXEC**: Run `python manage.py migrate` in test environment and verify tables `audit_hraemployeeoverride` and modified `Employee` columns/constraints are created correctly.

## Phase 3: Service Layer & Resolver Core

- [ ] **T06-RESOLVER-CORE**: Implement `resolve_audit_employee_profile(employee, group_id=None)` and `apply_audit_employee_overrides_to_queryset(queryset, group_id)` in `apps/audit/services.py`. Unit test with partial overrides and fallback to base values.
- [ ] **T07-UPDATE-INTERCEPT**: Modify `employee_update` in `apps/branch_management/services/employees.py`:
  - Enforce the amended mixed-role rule (AITIMELOG-1755 / AL-AUDIT-DUALROLE-01): mixed-role accounts may use the HRE path without audit context; only pure HRA actors without context are rejected.
  - Check `if _should_apply_hra_scope(request_user):`
  - Get active audit group for branch. If none, raise `ValidationError`.
  - Upsert `HraEmployeeOverride` record.
  - Skip `model_update` on base `Employee`.
  - Skip `kafka_send_update_message_task`.
  - Skip `sync_employee_department_change`.
  - If department updated, apply D02 cascade: update `HraShiftAssignment` to `HraDepartmentShiftDefault` of the new department starting from effective date (`start_date` or `today`), closing old assignment at D-1.
  - Return hydrated representation.
- [ ] **T08-CREATE-INTERCEPT**: Modify `employee_create` in `apps/branch_management/services/employees.py`:
  - Check `if _should_apply_hra_scope(request_user):`
  - Get active audit group for branch.
  - Create `Employee` with `is_audit_only=True` and `embedding=None`.
  - Add to `AuditEmployeeGroupMember`.
  - Create `HraEmployeeOverride` with initial fields.
  - Skip `kafka_send_update_message_task`.
  - Return created audit employee.
- [ ] **T08B-DELETE-INTERCEPT**: Modify employee deletion in Audit context:
  - When called by Audit actor, update `HraEmployeeOverride.status = "Đã nghỉ việc"` per D03.
  - Do NOT delete or soft-delete base `Employee`.
- [ ] **T09-LIST-DETAIL-FILTER**:
  - In `employee_list`: for HRE users, enforce `employees = employees.filter(is_audit_only=False)`. For HRA users, continue filtering via `apply_active_hra_scope_to_employee_queryset` and hydrate with `HraEmployeeOverride`.
  - In `employee_detail`: for HRA users, resolve active group override; for HRE users, block access to `is_audit_only=True` employees with `Http404`.

## Phase 4: Export & Downstream Integration

- [ ] **T10-EXPORT-OVERLAY**: Update `employee_list_export` in `apps/branch_management/services/employees.py`:
  - In Audit context, use hydrated employee data (Audit Override > Base Employee) when building Excel rows for `Danh sách CBNV_ddmmyyyy.xlsx`.
  - In HRE context, use pure base `Employee` data.
  - Populate columns M–P: M birth date, N government ID, O email, P phone number for both HRE and Audit (D08).
- [ ] **T11-DOWNSTREAM-HRA**: Ensure `HraEntryProjection` and `AuditReportItem` row resolution queries use overridden employee fields when available.

## Phase 5: Side-Effect Quarantine & Security Guards

- [ ] **T12-KAFKA-GUARD**: Add unit/integration test asserting that `kafka_send_update_message_task.delay` is NEVER invoked during audit employee updates or creates.
- [ ] **T13-RECOMPUTE-GUARD**: Add unit test asserting that HRE `schedule_employee_pregnancy_attendance_recompute` is NOT called when an auditor updates employee fields in Audit mode.
- [ ] **T14-BULK-QUARANTINE**: Check `EmployeeCreateFromFileView` and `EmployeeUpdateFromFileView` to route to audit-quarantined handlers when caller has HRA role.

## Phase 6: Fail-First Regression Tests & Negative Controls

- [ ] **T15-REGRESSION-UPDATE**: Implement `test_audit_employee_update_does_not_affect_hre` in `apps/audit/tests/integration/test_audit_employee_isolation.py`.
  - Update employee NV001 in Audit.
  - Assert Audit read reflects new values.
  - Assert HRE read reflects original values.
- [ ] **T16-REGRESSION-CREATE**: Implement `test_audit_employee_create_hidden_from_hre`.
  - Create employee NV003 in Audit.
  - Assert NV003 in Audit employee list.
  - Assert NV003 absent from HRE employee list (and 404 on HRE detail).
- [ ] **T17-NEGATIVE-CONTROLS**:
  - Sibling branch control: verify mutations in Branch A do not alter Branch B.
  - Foreign tenant control: verify Client B cannot read or mutate overrides of Client A.
  - Group switch control: verify deactivating Group A and activating Group B isolates overrides per group.

## Phase 7: Feature Pack & Harness Synchronization

- [ ] **T18-FEATURE-PACK-DOCS**: Update `feature_list.json` and canonical Reasonix source descriptors.
- [ ] **T19-HARNESS-RUNBOOK**: Document commands and test procedures in `docs/harness/audit-employee-update.md`.


## Review gate and revised dependency order

These tasks refine the original T01–T19. The original specification-only review is historical; implementation has subsequently landed. Execute T20/T21 before T03–T14. Move
T15–T17 fail-first assertions ahead of the corresponding product changes.

- [x] **T20-DECISIONS-INVENTORY**: Decisions D01–D10 resolved and accepted by user (2026-09-07).
  Code constraints (D01), shift cascade (D02), delete semantics (D03), photo/biometrics (D04),
  merge precedence (D05), bulk celery tasks (D06), in-flight group switch (D07),
  field & export parity (D08), amended mixed-role rule (D09, AITIMELOG-1755), and bulk upload
  atomicity & limits (D10) are frozen for implementation.
- [ ] **T21-FAIL-FIRST-BINDINGS**: Bind every current ledger obligation and expanded
  parameter/consumer variants to reusable evaluators. Demonstrate no-op Audit
  success, missing observation/child, wrong group, truthiness fallback and
  post-commit replay rejection at the intended assertion. Record exact IDs.
- [ ] **T22-ENTRYPOINT-PARITY**: Cover POST update, PATCH detail, v1/v2 create,
  v2 worker update, both file operations, task access and partner/direct-ID
  bypasses; approved unsupported paths safely deny before any side effect.
- [ ] **T23-FRONTEND-CONVERGENCE**: Actual edit/create/upload/export/group
  controls, field/catalog serialization, cancel/error recovery, immediate and
  fresh readback, delayed A response after B context, and HRE control.
- [ ] **T24-WORKER-RECOVERY**: Implement D07/D10 captured scope, file atomicity,
  row accounting, durable idempotency and timeout/retry/reconciliation. Real
  worker, terminal UI, exact committed rows and repeat export are mandatory.
- [ ] **T25-CONSUMER-MIGRATION**: Independent report-items/subjects/history/
  filter-options, legacy/config/tabular artifacts and operational selectors,
  hardware/partner/report/recompute isolation. Test migration/backfill and
  mixed-version deployment before creating audit-only rows; safe rollback
  cannot expose them to old readers.
- [ ] **T26-ADMISSION-PERFORMANCE**: Measure setup/cleanup and per-layer p95,
  retain 8 journeys/17 scenarios, no skipped independent obligations. Require
  exact result/manifest sets, mutant kills, independent semantic review and
  cleanup. Map routing to all actually affected child packs, not blindly all 18.

T06 also covers all scalar fields, effective insurance validation and
phone_number naming; T11/T25 close each report writer independently; T12/T13
observe all dispatch forms and terminal effects with live positive controls.
A missing evaluator or unresolved policy keeps its task unchecked and admission
blocked. Planned test filenames are historical targets; the actual test paths and their limited assertion scope are mapped in implementation-status.md. File existence is not runnable proof.

## Answer-review tasks and dependencies

- [ ] **T27-TYPED-FORM** (frontend + API; before T23): dirty-field JSON/multipart profile transport, field provenance/reset, false/zero/blank/null, no-op save, pregnancy [] and subsequent inherited HRE update.
- [ ] **T28-PREGNANCY-MEDIA** (backend + frontend; after T04/T06): validated five-episode collection with nested leave, Audit-local identity, photo ownership/replacement/reset cleanup, HRA-only range invalidation.
- [ ] **T29-IDENTITY-PARTITION** (backend; before creation enablement): retain unfiltered code reservation, readonly shared code, concurrent duplicate safe rejection; periodic Kafka checkpoint, webhook decorators, partner incremental tombstones and warm/cold features cache.
- [ ] **T30-LIFECYCLE-CASCADE** (backend; after T06): status-only resignation/reset distinct from HRE deleted_at; membership removal/re-add; dated default/sync split, manual preservation, no-default and reset cascade.
- [ ] **T31-CONTEXT-RECOVERY** (backend + frontend; before T24): activation generation A→B→A, stale-profile conflict, task-target persistence, durable per-row receipts/outbox, queue deadline/watchdog, bounded retry, cancellation and scoped poll/download.
- [x] **T32-REVIEW-RECEIPT** (implementation + harness owner; completed 2026-09-08): Whole-file source review completed across mapped harness documents (`audit-report-group.md`, `report-export.md`, `factory-scoped-authorization.md`); consumer trace inventory completed with 59 reconciled obligations; source digests frozen in `consumer-trace-source-receipt.json`; consolidated independent review sign-off completed; canonical Reasonix feature source synchronized and validated cleanly (`status: "passed"`).

Execute T32 and fail-first assertions before dependent product changes. Follow implementation-contract.md §§2–9; never treat an unchecked runtime/evaluator task as a missing product answer. T29 must protect all operational readers before any Audit-only data is enabled.


## Concrete completion of consumer discovery (2026-09-08)

T25 executes every row of consumer-trace-completion.md, including gate identity admission, blank attendance/holiday jobs, direct/bulk recompute, dashboard count joins, leave/calendar/assignment writes, both SQL variants, warm partner caches and incremental tombstones. HRA and HRE selection remain explicit domains.

T10/T11/T23/T25 additionally own the four named FR010 obligations: raw-seniority versus calendar label; reachable legacy-route migration; requester-owned email delivery; deployed writer variants. T30 uses the inclusive-date worked split in implementation-contract §6. T27 uses active inline forms, not dormant modal components.

The ordering above is dependency-based, not the numerical phase order: per-slice fail-first contract → additive schema + operational guards → resolver/mutations → domain effects → worker/frontend → independent consumers → rollout verification → admission. Do not enable Audit-only creation before all operational guards are deployed.
