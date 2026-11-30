# Tasks: Employee bidirectional synchronization

**Input**: [spec.md](spec.md), [plan.md](plan.md), [data-model.md](data-model.md), [acceptance contract](acceptance-contract.md), and [consumer inventory](consumer-research.md).

**Readiness state**: Draft implementation handoff. Tests are mandatory because
the specification selects API, concurrency, worker, artifact and browser
boundaries. Complete a test task fail-first before its implementation task.

## Phase 1: preflight and routing

- [ ] **T001** Reconcile the 007 supersession with `specs/005-audit-employee-update/`, `feature_list.json`, the external `audit-employee-update` feature source, and `docs/harness/audit-employee-update.md`; enumerate every supported v1/v2/admin/partner/delete/restore route and its exact writer for FR-008, FR-009, D-001, D-010.
- [x] **T002** Record the migration inventory, HRE-canonical conflict manifest and legacy archive in `apps/audit/migrations/` and `apps/audit/tests/services/test_employee_bidirectional_sync.py` for FR-002, FR-003, FR-011, NFR-007, D-007, D-010.

## Phase 2: foundation

- [x] **T003** Add additive profile, mutation-receipt and durable-intent models plus migrations in `apps/audit/models.py`, `apps/branch_management/models.py`, and `apps/audit/migrations/` for FR-002, ER-001, ER-002, NFR-005, D-007, D-009.
- [x] **T004** Implement field-policy validation, stable-ID code reservation and deterministic row locks in `apps/branch_management/services/employee_mutations.py` for FR-003, FR-004, FR-007, ER-001, NFR-004, D-005, D-006.
- [ ] **T005** Implement the profile repository and HRE-canonical migration/backfill in `apps/audit/employee_profile_repository.py` and `apps/audit/migrations/` for FR-002, FR-003, FR-011, NFR-007, D-007, D-010.

## Phase 3: User Story 1 — shared employee updates (P1)

**Goal**: An HRE or HRA shared-field edit reaches the same employee identity and
every linked profile without changing another profile's start date.

**Independent test**: S01–S04 with An in HRE and groups A/B, plus a foreign
branch and nonmember control.

- [x] **T006** [US1] Write fail-first service/API tests in `apps/audit/tests/services/test_employee_bidirectional_sync.py` for FR-001, FR-002, FR-003, FR-007, ER-001, D-001, D-002, D-004, D-007.
- [ ] **T007** [US1] Route HRE and HRA create/update/detail mutation paths through the coordinator in `apps/branch_management/services/employees.py`, `apps/audit/employee_profiles.py`, and `apps/branch_management/views/employees.py` for FR-001, FR-003, FR-007, NFR-001, NFR-002, NFR-006, D-001, D-004.
- [ ] **T008** [US1] Update profile list/detail/search hydration and stable ordering in `apps/audit/employee_profiles.py`, `apps/branch_management/services/employees.py`, and `apps/branch_management/serializers.py` for FR-002, FR-009, NFR-003.

## Phase 4: User Story 2 — HRA rename (P1)

**Goal**: An authorized HRA user renames a shared employee by ID and every
reader uses the new code without duplicating the identity.

**Independent test**: S05–S07, duplicate code and cross-branch controls.

- [ ] **T009** [US2] Write fail-first rename/import regression tests in `apps/audit/tests/services/test_employee_bidirectional_sync.py` and `apps/audit/tests/unit/test_bulk_employee_profiles.py` for FR-004, FR-008, ER-002, D-006.
- [ ] **T010** [US2] Add stable-ID rename support to synchronous, v1/v2 and bulk adapters in `apps/branch_management/services/employees.py`, `apps/branch_management/services/employees_v2.py`, `apps/audit/bulk_employee_profiles.py`, and `apps/audit/bulk_jobs.py` for FR-004, FR-008, ER-002, NFR-006.
- [ ] **T011** [US2] Persist and dispatch generation-fenced Camera AI rename/create/update/delete intents in `apps/audit/employee_mutations.py`, `apps/audit/tasks.py`, and `apps/kafka/tasks.py` for FR-004, FR-010, FR-012, ER-003, ER-004, NFR-005, D-001, D-009.

## Phase 5: User Story 3 — creation and lifecycle (P1)

**Goal**: HRA creation creates a shared operational identity only in its creating
group, and resignation/restore/group removal keep the stated lifecycle boundary.

**Independent test**: S08–S10, HRE-only creation, HRA delete-disabled UI and
membership-only removal controls.

- [ ] **T012** [US3] Write fail-first lifecycle and membership tests in `apps/audit/tests/services/test_employee_bidirectional_sync.py` for FR-005, FR-006, FR-010, D-002, D-003, D-008.
- [ ] **T013** [US3] Implement creation, resign, restore and membership-only removal in `apps/branch_management/services/employee_mutations.py`, `apps/audit/employee_profiles.py`, and `apps/audit/models.py` for FR-005, FR-006, ER-001, ER-002.
- [ ] **T014** [US3] Implement domain-local department/pregnancy effects and HRA default assignment updates in `apps/branch_management/services/employee_department_sync.py`, `apps/audit/services.py`, and `apps/audit/tasks.py` for FR-010, NFR-005, D-008.

## Phase 6: User Story 4 — concurrency and recovery (P1)

**Goal**: conflicts, retries, batches and dependent delivery complete with one
durable result and no deadlocks or indefinitely active work.

**Independent test**: S11–S14 and real PostgreSQL barrier-controlled lock races.

- [ ] **T015** [US4] Write fail-first real PostgreSQL concurrency tests in `apps/audit/tests/services/test_employee_sync_concurrency.py` for ER-001, ER-002, NFR-004, D-005, D-009.
- [ ] **T016** [US4] Add mutation receipt replay, bounded lock errors and row-atomic import receipts in `apps/branch_management/services/employee_mutations.py`, `apps/audit/bulk_jobs.py`, and `apps/audit/bulk_job_models.py` for ER-001, ER-002, NFR-004.
- [ ] **T017** [US4] Add frozen input, intent lease, deadline, cancellation and recovery behavior in `apps/audit/employee_mutations.py`, `apps/audit/tasks.py`, and `apps/audit/bulk_jobs.py` for ER-003, ER-004, NFR-005, NFR-006, D-009.

## Phase 7: User Story 5 — independent consumers (P2)

**Goal**: each list, picker, report, export, dashboard/history and delivery path
sees committed shared fields while retaining its own date/group scope.

**Independent test**: S15–S17 with independent C01–C15 consumer assertions.

- [ ] **T018** [US5] Write per-consumer API/artifact tests in `apps/branch_management/tests/services/test_employee_list.py`, `apps/branch_management/tests/services/test_employee_list_export.py`, `apps/reports/tests/`, and `apps/audit/tests/` for FR-009, NFR-003, NFR-005.
- [ ] **T019** [US5] Update report, audit, dashboard and selector read paths in `apps/audit/employee_profiles.py`, `apps/audit/hra_read_model.py`, `apps/audit/tasks.py`, `apps/reports/`, and `apps/dashboard/services.py` for FR-009, FR-010, NFR-003.
- [ ] **T020** [US5] Update the paired frontend controls and stores in `/home/ubuntu/aitimelog-front-end/src/components/employees/` and `/home/ubuntu/aitimelog-front-end/src/store/employee/` for FR-004, FR-006, NFR-006.

## Phase 8: harness, verification and admission

- [ ] **T021** Bind C01–C15 to executable browser, worker and parsed-artifact evaluators in `docs/harness/audit-employee-update.md`, the external 007/005 feature scenarios, and `specs/007-employee-bidirectional-sync/enforcement-ledger.json` for FR-001, FR-002, FR-003, FR-004, FR-005, FR-006, FR-007, FR-008, FR-009, FR-010, FR-011, FR-012, ER-001, ER-002, ER-003, ER-004, NFR-001, NFR-002, NFR-003, NFR-004, NFR-005, NFR-006, NFR-007, D-001 through D-010.
- [ ] **T022** Run mapped backend, concurrency, browser, worker and artifact checks; record fresh evidence under `specs/007-employee-bidirectional-sync/evidence/` for FR-001, FR-002, FR-003, FR-004, FR-005, FR-006, FR-007, FR-008, FR-009, FR-010, FR-011, FR-012, ER-001, ER-002, ER-003, ER-004, NFR-001, NFR-002, NFR-003, NFR-004, NFR-005, NFR-006, NFR-007, D-001 through D-010.
- [ ] **T023** Verify the deployed manifest and execute the exact S01–S17 user scenarios, negative controls, refresh/retry recovery and cleanup; then reconcile registry/index status surfaces for FR-001 through FR-012, ER-001 through ER-004, NFR-001 through NFR-007, D-001 through D-010.

## Dependencies

T001–T005 are foundational. T006 precedes T007–T008; T009 precedes T010–T011;
T012 precedes T013–T014; T015 precedes T016–T017; T018 precedes T019–T020.
T021 follows all implementation slices, T022 follows T021, and T023 follows
T022. User Stories 2–5 share the foundation but must not merge work into an
unverified User Story 1 path.
