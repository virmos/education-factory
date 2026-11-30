# Implementation Plan: Employee synchronization 007

**Status**: Draft architecture recommendation, 2026-09-16. **Spec**: [spec.md](spec.md). **Feature directory**: `specs/007-employee-bidirectional-sync`. Working Git branch remains `develop`; no product implementation is included.

## Summary

Replace independent employee writers with one explicit command coordinator. Persist HRE and every linked HRA group profile together in the existing primary database. Preserve each profile's start date, use stable employee IDs for code changes, and move provider/recompute delivery behind durable intents. Group membership, shift definitions, attendance adjustments and report rules stay domain-specific.

## Technical Context

Existing application: Python/Django/DRF, PostgreSQL, Celery, operational Kafka/provider integrations and sibling Next.js frontend at `/home/ubuntu/aitimelog-front-end`. Keep existing dependencies; no new distributed storage or lock service. Pin exact dependency/runtime versions from deployment manifests before testing; no runtime was inspected here.

Targets: `apps/branch_management/services/employees.py`, v1/v2 employee views/tasks; `apps/audit/employee_profiles.py`, `bulk_employee_profiles.py`, `bulk_jobs.py`, models and group/membership services; employee signals and derived consumers; frontend employee/store/control paths. Proposed new coordinator `apps/branch_management/services/employee_mutations.py`, profile repository `apps/audit/employee_profile_repository.py`, migrations, and dedicated concurrency tests. These filenames are proposed, not existing code.

## Constitution Check

Knowledge and source clauses are recorded; employee-only bidirectionality intentionally supersedes 005 isolation under user authority. Preserve raw/HRE/HRA computation boundaries. UI, worker, artifact, ownership, negative control and scenario obligations remain mandatory. No runtime startup/deployment is authorized by this planning task. Independent semantic review, source/external-pack synchronization, executable evaluator binding and P1–P8 admission are outstanding, so this is not Implementation-Ready.

## Architecture

```mermaid
flowchart TD
  UI[HRE / HRA forms] --> API[v1 / v2 scoped adapters]
  IMPORT[Imports / partner / admin commands] --> API
  API --> CMD[Employee mutation coordinator]
  CMD --> POLICY[Authorize scope + field policy + expected revision]
  POLICY --> TX[Primary transaction: row-level locks in sorted order]
  TX --> HRE[Employee: shared facts + HRE start date]
  TX --> HRA[HRA profiles: shared facts + each group start date]
  TX --> RECEIPT[Mutation receipt + durable intents]
  RECEIPT --> DISPATCH[Dispatcher after commit]
  DISPATCH --> DERIVED[HRE / HRA recompute, Camera AI Kafka, partner, cache]
  HRE --> READ[Primary reads / captured export snapshot]
  HRA --> READ
```

### D-005 command algorithm

1. Parse transport and identify authorized tenant/branch/source, immutable employee IDs, group activation revision, supplied fields, expected employee revision and operation key. Validate upload/media outside the transaction; stage owned files and clean them on abort. Never perform provider I/O while holding database locks.
2. Enter the coordinator's transaction on `default`. No caller may enter with pre-acquired employee/member/assignment/job locks. **Whole-branch locking is rejected**: do NOT acquire a table/row lock on `Branch`. Recheck authorization inside this boundary. Check current context/versions only for a new mutation after the authorized replay lookup in step 3; a completed same-key replay must not fail merely because its original revision is now old.
3. Lock existing receipt by key (`EmployeeMutationReceipt` by unique `(branch_id, actor_id, operation_key)`). If already committed with same digest and current access to that result, return its saved result; altered digest → 409. For a new command, now check active context/expected revisions. Code uniqueness checks include deleted/legacy identities.
4. Lock employees, memberships and profiles in the deterministic order below (ascending IDs). Load the candidate employee + full profile set. Missing required profile after cutover is a hard integrity failure, not fallback. For first-time member initialization only, persist start_date before applying any subsequent employee edit.
5. Apply only supplied shared keys to Employee and all member profiles. Apply start_date only to the source profile (HRE or selected group). Normalize null/blank/collections with the 007 field contract. Validate every resulting profile and dependent reference before writing. HRA code edits change Employee.code and all code snapshots; IDs/FKs remain unchanged.
6. Persist source facts, lifecycle/history boundary, each materialized profile revision, mutation audit/receipt and durable dependent intents atomically. When department changes, schedule HRE assignment default update AND HRA shift default update via `HraDepartmentShiftDefault`. Camera AI Kafka events use `type_message`, `employee_id`, `employee_name`, and `embedding`; UPDATE also uses `old_code` and `new_code`. Do not call existing HRE and HRA top-level services from one another or emit reciprocal save signals.
7. Commit. Return existing success envelope or terminal worker row result. Wake the durable dispatcher; a periodic sweep handles lost wakeups. A primary read after success sees one committed generation. A combined response must use a single joined statement or an explicitly repeatable-read snapshot. Primary routing alone does not make several READ COMMITTED queries coherent; paginated count+rows and export snapshot capture need a shared snapshot too.

### Lock order, proof boundary and tradeoff

Whole-branch locking (`SELECT ... FOR UPDATE` on `Branch`) is explicitly rejected because a 20–40 second lock duration during bulk imports is unacceptable in multi-user factory environments. Concurrency is governed by strict **deterministic row-level locking** combined with **row-atomic imports** and **optimistic revision checks**.

| Rank | Resource | Ordering / rule |
|---|---|---|
| 0.5 | Mutation receipt reservation | Unique `(branch_id, actor_id, operation_key)`. |
| 1 | Audit groups | Ascending group ID (when group scope/context requires lock). |
| 2 | Employee identities | Ascending immutable employee ID (`Employee.objects.select_for_update().filter(id__in=sorted_ids)`). |
| 3 | Membership rows | `(group_id, employee_id)` ascending order. |
| 4 | HRA profiles | `(group_id, employee_id)` ascending order. |
| 5 | Audit/outbox rows and receipt finalization | Unique operation/effect scope; no callbacks acquire earlier ranks. |

#### Concurrency and Bulk Import Guarantees:
1. **Row-atomic bulk processing**: Every row in an Excel/batch import executes in its own independent database transaction (~10–15ms per row). A 500-row file commits 500 times. An HR user modifying an unrelated employee at the same time is never blocked by the import.
2. **Deterministic sorting**: When an operation touches multiple employees (e.g. bulk actions), IDs MUST be sorted in ascending numerical order before acquiring locks. This mathematically eliminates cycle deadlocks between concurrent multi-employee updates.
3. **Optimistic revision validation**: Single-row edits provide `X-Employee-Revision`. If another user committed a change in the interim, the update fails fast with HTTP 409 (`employee_revision_conflict`) rather than waiting on locks or silently overwriting.

Known inversions to remove: HRE Employee→Branch versus HRA Branch→Employee; unsorted bulk memberships/employees; shift sync's unsorted employee locks; overtime's OvertimeEmployee→Employee. The coordinator never locks overtime/attendance rows or synchronously invokes recomputation while holding Employee. Outbox consumers claim an intent in a short transaction, release it, then acquire domain locks in order. Admission requires enumerating implicit FK/unique/trigger locks too.

Database `atomic` alone does not prevent deadlocks. A detected deadlock rolls back and becomes a bounded safe error plus alert; it fails the acceptance run even if a later retry succeeds. Lock contention and stale revisions have explicit terminal UI outcomes. Budgets live only in contracts/interfaces.md.

### Dependent effects and generation safety

Shared department changes persist a dated source change; each domain resolves its own assignment defaults:
- **HRE shift cascade**: In HRE, `sync_employee_department_change` assigns the employee to the HRE department's default shift.
- **HRA shift cascade**: In HRA, the coordinator resolves `HraDepartmentShiftDefault` for `(group_id, new_department_id)` and updates `HraShiftAssignment` for that employee in that group.
Preserve inclusive stored assignment end dates and close the prior interval at D−1. Start-date-only edits schedule only the owning domain/group's affected derived calculations. Pregnancy changes are shared facts and invalidate both domains within applicable windows. Never run slow calculations inside the coordinator.

Photo metadata, employee creation, and employee code/profile changes trigger outbound Kafka delivery to Camera AI edge devices with full parity between HRE and HRA:
- **CREATE**: When an employee is created in either HRA or HRE, enqueues a Kafka event to `location_{branch_id}` carrying `{"type_message": "create", "employee_id": employee.id, "employee_name": employee.name, "embedding": employee.embedding}`.
- **UPDATE**: On code rename, name, photo, or profile update in either HRA or HRE, enqueues a Kafka event to `location_{branch_id}` carrying `{"type_message": "update", "employee_id": employee.id, "employee_name": employee.name, "embedding": employee.embedding}` (with `"old_code"` and `"new_code"` added on code rename).
- **DELETE / RESIGN**: On resignation in either HRA or HRE, enqueues a Kafka event to `location_{branch_id}` carrying `{"type_message": "delete", "employee_id": employee.id, "employee_name": employee.name, "embedding": employee.embedding}`.
- New HRA-created employees may be operationally visible before biometric enrollment succeeds; expose pending/failed enrollment and suppress invalid vector publication. A photo failure never fabricates vectors or leaves a save spinner active.


Outbox delivery is at least once, not exactly once physically. Stable mutation/effect IDs plus per-effect/per-target-scope generation checks prevent duplicate logical effects. A group-local date edit must not obsolete a pending operational code/photo effect. Code-change events include employee_id, branch_id, old_code, new_code, revision and tombstone/lifecycle information. A downstream consumer keyed by code needs explicit rename handling, not a second employee creation. Network calls occur without DB locks. Record terminal failure and repair/replay under the same effect ID; obsolete work becomes superseded only when a durable replacement for that same effect/scope includes its required desired state. Otherwise deliver it in order. For A→B→C code renames, the adapter resolves the acknowledged downstream mapping by stable employee ID and reconciles directly to C, or delivers both ordered transitions; it must not assume B was ever delivered.

## Migration and rollout

1. Inventory Employee, memberships and override rows by branch. Record gaps, divergent values, legacy is_audit_only identities, nullable start dates, references keyed by code, and inactive groups. Archive complete source snapshots and checksums.
2. Add successor HraEmployeeProfile/receipt/intent schema and Employee revision. Keep 005 readers/writers active until cutover; no destructive reinterpretation of old null-as-inherit data.
3. For each existing membership, calculate old effective start_date from override-or-base and persist that exact value. Preserve explicit A/B date differences. Archive a shared-field conflict manifest and select the HRE value as the automatic canonical shared value for backfill; the archive retains every divergent source value, its source and digest. A branch is not blocked awaiting per-record approval.
4. Legacy audit-only conversion must be explicitly enumerated in the migration manifest, including effective lifecycle, membership and biometric enrollment state. No automatic blanket visibility flip. This is distinct from the confirmed rule that new 007 HRA creations are operationally shared.
5. Quiesce/drain old employee jobs for a branch, acquire its root lock, verify source generations, apply idempotent backfill/checksum comparison, then atomically mark its policy version as 007. Old jobs carry a policy version and must fail safely rather than execute old isolation semantics after cutover. Membership creation and backfill use the same root lock.
6. Roll out backend, workers, frontend/API contracts and consumers coherently. Shadow compare reads and shared-field equality before enabling mutations; block a branch only for a missing profile, checksum failure or invariant violation, not merely an archived divergent legacy value. Test a canary branch and all independent exports, refresh/restart/retry scenarios. User-visible state must identify delivery failures where applicable.
7. After new writes are accepted, rollback is not merely toggling to 005. Quiesce, preserve the mutation journal, run a tested reverse mapping/reconciliation with explicit decisions for shared changes, or roll forward. Keep legacy tables and archives until separately approved retention policy permits removal.

## Complexity Tracking

One database transaction avoids a distributed transaction. Materialization duplicates profile fields intentionally to meet separate-storage and independent-date semantics. Branch locking bounds implementation risk but may constrain import throughput; benchmark the stated scale before accepting. No unresolved complexity waiver or runtime success is claimed.

## Obligation Ledger & Executable Handoff

[enforcement-ledger.json](enforcement-ledger.json) maps requirements/decisions/scenarios to planned evaluator, implementation and real-boundary work packages below. IDs here are planning work packages, not a generated Spec Kit tasks.md; pre-tasks gate must run before task generation.

| Work package | Owner | Concrete output / verification |
|---|---|---|
| T001 | Product + backend | Confirm migration resolution policy and D-004/D-008 effects; reconcile old source clauses, update external existing packs, authority/domain docs and routing; get GitNexus impact for target symbols. |
| T002 | Backend | Schema, backfill/archive, checksums, uniqueness and scope constraints; real legacy divergent/null-date fixture. |
| T003 | Backend | Coordinator, field policy, revision/key receipts, all v1/v2/admin/partner/job adapters, complete lock graph. |
| T004 | Worker owner | Durable effects, generation fencing, row receipts, deadlines, replay/revocation and staged-file cleanup. |
| T005 | Frontend + consumer owners | Code edit, dirty fields, import rename identity, all query/export/delivery consumers, primary snapshot reads and localized terminal errors. |
| T006 | Harness owner | Bind fail-first database/API evaluators in a proposed `apps/audit/tests/services/test_employee_bidirectional_sync.py`; real PostgreSQL multi-session races in proposed `test_employee_sync_concurrency.py`. Reject missing fanout, start fallback, duplicate rename and lock inversion mutants. |
| T007 | Harness + frontend | Bind independent browser/worker/artifact evaluators for each consumer row, exact source fixtures and control assertions. Fixtures through runtime, no service-only substitute for worker/browser. |
| T008 | Release + independent reviewer | Verify deployed manifest, full mapped pack runs, zero deadlocks, missing-source and unlisted-consumer challenge, cleanup, P1–P8 and fresh controller receipts. |

Every T006/T007 binding remains planned; no executable coverage claim. Examples for future bound evaluators: `python -m pytest -q apps/audit/tests/services/test_employee_bidirectional_sync.py apps/audit/tests/services/test_employee_sync_concurrency.py` (files to be authored; command is not runnable evidence today). Retain and adapt existing mapped tests in routing-inventory.json instead of deleting isolation tests wholesale: invert shared-field assertions and preserve start-date/report-rule controls.

### Test-boundary ledger

| Layer | Real boundary required | Mock allowance / complementary proof |
|---|---|---|
| Field policy | Actual serializer/model types and persisted fixtures | Isolated malformed-provider response mocks only; API readback still required. |
| Transaction/locks | Separate PostgreSQL connections/processes, barrier schedules and lock/deadlock observation | SQLite and single-threaded service calls cannot prove concurrency. |
| Import/recovery | HTTP upload → durable job → real worker → poll → exact rows | Direct function invocation is unit evidence only. |
| UI | Click/save/rename/delete/upload → captured request/response → render/reopen/refresh, console | Direct API request cannot substitute for visible action. |
| Reports | Each API → queue/worker → download → parsed cells bound to exact headers/coordinates | Shared writer/unit mock does not close sibling artifact variants. |
| Delivery | Durable event → real test sink/device adapter acknowledgement/readback | Provider outage injection complements successful real-path proof. |

## Lint declarations and status

See lint-manifest.json, consumer-research.md, data-model.md and decisions.md. Five failure lenses apply. Eight-parity and implementation blockers remain explicit in implementation-status.md. No registry status is changed by this proposal.

Requirement coverage for the implementation handoff: FR-001, FR-002, FR-003,
FR-004, FR-005, FR-006, FR-007, FR-008, FR-009, FR-010, FR-011, FR-012, ER-001,
ER-002, ER-003, ER-004, NFR-001, NFR-002, NFR-003, NFR-004, NFR-005,
NFR-006, and NFR-007 are mapped in acceptance-contract.md and tasks.md.

## Drift detection and repair

A read-only reconciler compares each branch's expected membership set with actual profile rows, then compares only shared fields/code and their source revision. Different start dates are expected, never drift. Record missing/duplicate profiles, scope mismatches, old generations and divergent shared values using IDs/hashes rather than raw PII logs. Repair must reacquire Branch, re-read current revision and candidate rows, and apply an explicitly selected source value through the coordinator with a repair operation key. If the version changed since diagnosis, restart comparison rather than overwrite. Missing profiles use the archived initialization date/migration receipt; if unavailable, require an explicit date decision instead of copying today's HRE date. Outbox failures replay under the same logical effect identity; periodic sweeps settle expired leases and deadlines.

## Additional adversarial review obligations

- R1: Delay operational code/photo intent at revision12, commit group-A date-only revision13, then deliver. Operational update must still apply once; unrelated group-B date remains unchanged. Delay A→B delivery before B→C; downstream must end with one stable identity at C and no orphan A/B record.
- R2: Pause a multi-query read/export capture between Employee and HRA reads while a writer commits. The result must be entirely generation12 or13, never a mixed tuple. Use real transaction isolation and barrier-controlled connections, not mocked dictionaries.
- R3: No-op, shared-only, HRE-date-only, A-date-only and combined commands must obey the exact counter table in data-model.md; replay returns the same counters.

These were identified by read-only independent source/design review in this turn; their evaluators remain planned and runtime unexecuted.
