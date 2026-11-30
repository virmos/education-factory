---

description: "Task list template for feature implementation"
---

# Tasks: [FEATURE NAME]

**Input**: Design documents from `/specs/[###-feature-name]/`

**Prerequisites**: plan.md (required), spec.md (required for user stories), research.md, data-model.md, contracts/

**Readiness State**: Draft <!-- Draft | Implementation-Ready | Implemented-Unverified | Accepted -->

**Tests**: The examples below include test tasks. Checks required by the project constitution and selected obligations are mandatory, whether or not the user explicitly requests tests. Drafts must schedule missing evaluator bindings; they cannot claim acceptance.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

## Path Conventions

- **Single project**: `src/`, `tests/` at repository root
- **Web app**: `backend/src/`, `frontend/src/`
- **Mobile**: `api/src/`, `ios/src/` or `android/src/`
- Paths shown below assume single project - adjust based on plan.md structure

<!--
  ============================================================================
  IMPORTANT: The tasks below are SAMPLE TASKS for illustration purposes only.

  The __SPECKIT_COMMAND_TASKS__ command MUST replace these with actual tasks based on:
  - User stories from spec.md (with their priorities P1, P2, P3...)
  - Feature requirements from plan.md
  - Entities from data-model.md
  - Endpoints from contracts/

  Tasks MUST be organized by user story so each story can be:
  - Implemented independently
  - Tested independently
  - Delivered as an MVP increment

  DO NOT keep these sample tasks in the generated tasks.md file.
  ============================================================================
-->

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Project initialization and basic structure

- [ ] T001 Create project structure per implementation plan
- [ ] T002 Initialize [language] project with [framework] dependencies
- [ ] T003 [P] Configure linting and formatting tools

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core infrastructure that MUST be complete before ANY user story can be implemented

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

Examples of foundational tasks (adjust based on your project):

- [ ] T004 Setup database schema and migrations framework
- [ ] T005 [P] Implement authentication/authorization framework
- [ ] T006 [P] Setup API routing and middleware structure
- [ ] T007 Create base models/entities that all stories depend on
- [ ] T008 Configure error handling and logging infrastructure
- [ ] T009 Setup environment configuration management

**Checkpoint**: Foundation ready - user story implementation can now begin in parallel

---

## Phase 3: User Story 1 - [Title] (Priority: P1) 🎯 MVP

**Goal**: [Brief description of what this story delivers]

**Independent Test**: [How to verify this story works on its own]

### Tests for User Story 1 (required for selected obligations) ⚠️

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [ ] T010 [P] [US1] Contract test for [endpoint] in tests/contract/test_[name].py
- [ ] T011 [P] [US1] Integration test for [user journey] in tests/integration/test_[name].py

### Implementation for User Story 1

- [ ] T012 [P] [US1] Create [Entity1] model in src/models/[entity1].py
- [ ] T013 [P] [US1] Create [Entity2] model in src/models/[entity2].py
- [ ] T014 [US1] Implement [Service] in src/services/[service].py (depends on T012, T013)
- [ ] T015 [US1] Implement [endpoint/feature] in src/[location]/[file].py
- [ ] T016 [US1] Add validation and error handling
- [ ] T017 [US1] Add logging for user story 1 operations

**Checkpoint**: At this point, User Story 1 should be fully functional and testable independently

---

## Phase 4: User Story 2 - [Title] (Priority: P2)

**Goal**: [Brief description of what this story delivers]

**Independent Test**: [How to verify this story works on its own]

### Tests for User Story 2 (required for selected obligations) ⚠️

- [ ] T018 [P] [US2] Contract test for [endpoint] in tests/contract/test_[name].py
- [ ] T019 [P] [US2] Integration test for [user journey] in tests/integration/test_[name].py

### Implementation for User Story 2

- [ ] T020 [P] [US2] Create [Entity] model in src/models/[entity].py
- [ ] T021 [US2] Implement [Service] in src/services/[service].py
- [ ] T022 [US2] Implement [endpoint/feature] in src/[location]/[file].py
- [ ] T023 [US2] Integrate with User Story 1 components (if needed)

**Checkpoint**: At this point, User Stories 1 AND 2 should both work independently

---

## Phase 5: User Story 3 - [Title] (Priority: P3)

**Goal**: [Brief description of what this story delivers]

**Independent Test**: [How to verify this story works on its own]

### Tests for User Story 3 (required for selected obligations) ⚠️

- [ ] T024 [P] [US3] Contract test for [endpoint] in tests/contract/test_[name].py
- [ ] T025 [P] [US3] Integration test for [user journey] in tests/integration/test_[name].py

### Implementation for User Story 3

- [ ] T026 [P] [US3] Create [Entity] model in src/models/[entity].py
- [ ] T027 [US3] Implement [Service] in src/services/[service].py
- [ ] T028 [US3] Implement [endpoint/feature] in src/[location]/[file].py

**Checkpoint**: All user stories should now be independently functional

---

[Add more user story phases as needed, following the same pattern]

---

## Phase N: Polish & Cross-Cutting Concerns

**Purpose**: Improvements that affect multiple user stories

- [ ] TXXX [P] Documentation updates in docs/
- [ ] TXXX Code cleanup and refactoring
- [ ] TXXX Performance optimization across all stories
- [ ] TXXX [P] Additional risk-selected unit tests in tests/unit/
- [ ] TXXX Security hardening
- [ ] TXXX Run quickstart.md validation

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies - can start immediately
- **Foundational (Phase 2)**: Depends on Setup completion - BLOCKS all user stories
- **User Stories (Phase 3+)**: All depend on Foundational phase completion
  - User stories can then proceed in parallel (if staffed)
  - Or sequentially in priority order (P1 → P2 → P3)
- **Polish (Final Phase)**: Depends on all desired user stories being complete

### User Story Dependencies

- **User Story 1 (P1)**: Can start after Foundational (Phase 2) - No dependencies on other stories
- **User Story 2 (P2)**: Can start after Foundational (Phase 2) - May integrate with US1 but should be independently testable
- **User Story 3 (P3)**: Can start after Foundational (Phase 2) - May integrate with US1/US2 but should be independently testable

### Within Each User Story

- Required obligation tests MUST be written and FAIL before implementation
- Models before services
- Services before endpoints
- Core implementation before integration
- Story complete before moving to next priority

### Parallel Opportunities

- All Setup tasks marked [P] can run in parallel
- All Foundational tasks marked [P] can run in parallel (within Phase 2)
- Once Foundational phase completes, all user stories can start in parallel (if team capacity allows)
- All tests for a user story marked [P] can run in parallel
- Models within a story marked [P] can run in parallel
- Different user stories can be worked on in parallel by different team members

---

## Parallel Example: User Story 1

```bash
# Launch all tests for User Story 1 together (for selected obligations):
Task: "Contract test for [endpoint] in tests/contract/test_[name].py"
Task: "Integration test for [user journey] in tests/integration/test_[name].py"

# Launch all models for User Story 1 together:
Task: "Create [Entity1] model in src/models/[entity1].py"
Task: "Create [Entity2] model in src/models/[entity2].py"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup
2. Complete Phase 2: Foundational (CRITICAL - blocks all stories)
3. Complete Phase 3: User Story 1
4. **STOP and VALIDATE**: Test User Story 1 independently
5. Deploy/demo if ready

### Incremental Delivery

1. Complete Setup + Foundational → Foundation ready
2. Add User Story 1 → Test independently → Deploy/Demo (MVP!)
3. Add User Story 2 → Test independently → Deploy/Demo
4. Add User Story 3 → Test independently → Deploy/Demo
5. Each story adds value without breaking previous stories

### Parallel Team Strategy

With multiple developers:

1. Team completes Setup + Foundational together
2. Once Foundational is done:
   - Developer A: User Story 1
   - Developer B: User Story 2
   - Developer C: User Story 3
3. Stories complete and integrate independently

---

## Notes

- [P] tasks = different files, no dependencies
- [Story] label maps task to specific user story for traceability
- Each user story should be independently completable and testable
- Verify tests fail before implementing
- Commit after each task or logical group
- Stop at any checkpoint to validate story independently
- Avoid: vague tasks, same file conflicts, cross-story dependencies that break independence

## Obligation Closure & Task Disaggregation *(mandatory)*

### 1. Disaggregation of Broad Tasks (Law 8 & Law 11)
**Vague or monolithic tasks are strictly prohibited.** Tasks such as "Implement durable recovery" or "Build export pipeline" MUST be disaggregated into independently reviewable and verifiable obligations:
1. **Job Identity & Idempotency**: Key validation, payload SHA256 digest, HTTP 409 conflict detection.
2. **Atomic Row Receipts**: Per-row transaction commit, durable receipt row creation, duplicate skipping on replay.
3. **Transactional Publication Intent**: Outbox record committed atomically in the same database transaction as the business mutation.
4. **Outbox Dispatcher / Publisher**: Background dispatch task updating publication timestamp.
5. **Watchdog / Reconciliation**: Periodic Celery beat task to recover stalled/orphaned jobs and lost broker publications.
6. **In-Flight Authorization Guard**: Re-checking tenant/branch and user permissions on each row or iteration.
7. **Status Readback & Polling Reconciliation**: Handling progress, cancelled, and timed-out states.
8. **Retention TTL & Expiry**: 72-hour window enforcement (`259200s`), temporary file deletion, HTTP 410 Gone response on expiry.
9. **Dedicated Fail-First Assertions**: A distinct evaluator task asserting boundary/failure behavior before each implementation task.

### 2. Strict Dependency Gates
- **Acceptance Gate**: The final feature acceptance task MUST declare explicit hard dependencies on all child implementation, evaluator, and verification tasks:
  `T099 [US1] Final feature acceptance (depends on T001-T098, all evaluators PASS)`
- A feature CANNOT transition to `Accepted` while any child obligation task is incomplete, unverified, or has `evaluator: null`.

### 3. Back-edge Promotion (no behavioral rule lives only downstream)

A task or test that reveals a behavioral rule not present in `spec.md` MUST promote it to a fact + FR (or a reviewed N/A) with its failure case before the implementation task is accepted; never leave a behavioral rule only downstream. Use stable, append-only IDs (add `FR-064`, never renumber) and record superseded decision IDs plus affected clause/scenario/fixture/consumer IDs. Run `/speckit.analyze` (read-only) after tasks and after implement as the loop detector. See `docs/agent-memory/srs-design-to-feature-pack.md` "Back-edges (loops)" and gate `G-BACKEDGE-01`.

### 4. Readiness Lifecycle & Evidence Invalidation
- **States**: `Draft` → `Implementation-Ready` → `Implemented-Unverified` → `Accepted`.
- **Evidence Invalidation**: A document-validator pass only certifies document structure. Any subsequent change to source clauses, consumers, models, or implementation code immediately invalidates affected acceptance evidence and reverts status.

### 5. Obligation Traceability Ledger

Every obligation from `plan.md` MUST be mapped here with explicit, discrete task IDs:

| Obligation ID | Source Clause | Scenario Description | Implementation Task | Evaluator Task (Fail-First Test) | Verification Task (Boundary Proof) | Status |
|---|---|---|---|---|---|---|
| `OBL-001` | `ER-001` (Frozen Inputs) | Export uses submission snapshot when config mutates | `T014` | `T010` (`tests/test_snapshots.py`) | `T016` (Worker run + parsed artifact) | Planned |
| `OBL-002` | `ER-002` (Idempotent Retry) | Identical retry returns task ID; altered returns 409 | `T022` | `T018` (`tests/test_idempotency.py`) | `T025` (Network replay) | Planned |
| `OBL-003` | `ER-003` (Durable Receipts) | Worker restart skips committed rows without dupes | `T030` | `T028` (`tests/test_worker_crash.py`) | `T033` (Crash simulation + resume) | Planned |
| `OBL-004` | Contract §12 (Retention) | Status polling returns 410 after 72h expiry | `T038` | `T036` (`tests/test_retention.py`) | `T040` (Clock advancement query) | Planned |
| `OBL-005` | `FR-001` (Filter Control) | Dropdown finds and displays overridden data | `T044` | `T042` (`tests/test_list_filter.py`) | `T048` (Browser E2E readback) | Planned |

Apply `docs/harness/knowledge-first-feature-pack-authoring-checklist.md#scenario-derivation-and-implementation-handoff`. Include source-completeness, type boundaries, effective filtering/pagination, relationship reset, temporal isolation and async ownership/recovery when applicable. Allocate independent challenge and current audit/manifest reconciliation tasks. Null evaluators, skipped children and unavailable runtime evidence keep acceptance blocked, with owner and rerun condition. Deployment/demo checkpoints above remain subject to current user authorization and all release gates.

## Lint manifest traceability *(additive; mirrors lint-manifest.json)*

Each declaration in
[lint-manifest.json](../../specs/[###-feature-name]/lint-manifest.json) (schema
[`spec-lint-manifest/v1`](../../docs/standards/spec-lint.schema.json)) maps to a
task. Run `python3 scripts/lint_spec.py --spec <dir> --stage ready --format json`
after generating this file.

### Consumer instances

| Instance | Family code (`consumer-matrix.md`) | Entrypoint | Implementation task | Verification task (real path) | Status |
|---|---|---|---|---|---|
| `[HRA-generic-workbook]` | `HRA` | `[route]` | `[Tnnn]` | `[Tnnn + parsed artifact]` | `[Planned]` |
| `[HRE-workbook]` | `HRE` | `[route]` | `[Tnnn]` | `[Tnnn]` | `[Planned]` |
| `[CBNV-list-export]` | `L` | `[GET route]` | `[Tnnn]` | `[Tnnn]` | `[Planned]` |

### Field contract

| Field | Representation | Type | Units | Mutability | UI post-back | Verification task |
|---|---|---|---|---|---|---|
| `[field]` | `stored` | `[integer]` | `[days]` | `[read-only]` | `false` | `[Tnnn]` |
| `[field]` | `displayed` | `[string]` | `[localized label]` | `[read-only-display]` | `false` | `[Tnnn]` |
| `[field]` | `imported` | `[string]` | `[characters]` | `[read-write]` | `false` | `[Tnnn]` |

### Failure lenses

| Lens id | Applicable | Rationale | Reviewer | Evaluator task |
|---|---|---|---|---|
| `transport` | `[true/false]` | `[why]` | `[role]` | `[Tnnn]` |
| `temporal` | `[true/false]` | `[why]` | `[role]` | `[Tnnn]` |
| `cascade` | `[true/false]` | `[why]` | `[role]` | `[Tnnn]` |
| `query` | `[true/false]` | `[why]` | `[role]` | `[Tnnn]` |
| `async` | `[true/false]` | `[why]` | `[role]` | `[Tnnn]` |

### Authority and conservation

| Declaration | Manifest key | Task obligation |
|---|---|---|
| Authority decisions | `authority.decisions` | A unit/boundary/control evaluator task per decision. |
| Conserved clauses | `sourceConservation.clauseIds` | A task that preserves every original clause ID. |
| Scoped placeholders | `placeholders` | A task that resolves each declared placeholder before ready. |

- Lint manifest: [`lint-manifest.json`](../../specs/[###-feature-name]/lint-manifest.json)
- Linter policy and commands: [docs/standards/spec-lint.md](../../docs/standards/spec-lint.md)

---

## Agent Factory Parallel Waves & File Ownership *(mandatory for `[P]` tasks)*

To execute `tasks.md` across isolated multi-agent git worktrees without merge collisions (Constitution Laws 12–15):

1. **Explicit File-Ownership Paths on `[P]` Tasks**: Every task marked `[P]` MUST declare exact repository-relative file paths (`src/...`, `tests/...`, `web/...`, `scripts/...`, `tools/...`, `docs/...`, `ml/...`, `.specify/...`) that it exclusively owns during its wave.
2. **Disjoint Ownership Within a Wave**: Two consecutive `[P]` tasks MUST NOT share any file path. If two tasks touch the same file, either remove `[P]` from one or declare an explicit dependency (`depends on T###`) so the wave planner places them in sequential waves.
3. **Deterministic Wave Verification**: After generating or editing `tasks.md`, run the wave planner and resolve all `file_overlap_warnings` before `/speckit.implement`:
   ```bash
   .specify/scripts/bash/factory-gate.sh wave-plan --tasks specs/[###-feature-name]/tasks.md
   ```
4. **Worktree → Self-Lint → Independent Verify → Merge Train Loop**:
   - Dispatch each wave task in its own worktree with leased paths: `.specify/scripts/bash/factory-gate.sh worktree create --task-id T### --agent-id <author> --own <paths...>`
   - Author runs `.specify/scripts/bash/factory-gate.sh lint --diff-base <base_ref>` before handoff.
   - An independent verifier (`verifier != author`) runs `/speckit-verify` (`.specify/scripts/bash/factory-gate.sh verify`) to emit a SHA-bound receipt.
   - Enqueue and integrate via `/speckit-merge` (`.specify/scripts/bash/factory-gate.sh queue enqueue` and `queue drain`).
   - Promote any recurring escaped defect into `.specify/factory/rules.json` via `/speckit-ratchet`.
