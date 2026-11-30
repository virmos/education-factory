# Architecture research and decision record

Status: source-inspected design, 2026-09-16. Primary specialist: `distributed-data-and-consistency`, high confidence; artifact is a synchronization design whose dominant risk is cross-profile consistency and lock ordering.

## Fresh facts

- F01: `apps/audit/models.py:HraEmployeeOverride` is scoped by branch/group/employee, contains nullable fields, no code, and a revision.
- F02: `employee_profiles.py:_effective` and `effective_employee_report_values` inherit HRE start_date when the override value is null. Skipping an UPDATE does not protect effective dates.
- F03: `update_audit_employee` locks Branch → membership → Employee → override → HRA assignment, rejects code and updates only the override.
- F04: `services/employees.py:employee_update` writes Employee before assignment synchronization; wrapping an after-save HRA sync around this creates an Employee→Branch / Branch→Employee inversion.
- F05: `resign_audit_employees` acquires unsorted memberships and follows submitted employee order. `sync_hra_shift_from_hre_to_all_groups` also needs explicit employee ordering.
- F06: `services/overtime_employees.py:overtime_update` locks OvertimeEmployee before Employee; the new command must not acquire overtime rows while holding Employee.
- F07: `Employee` has unfiltered unique_client_employee(code, branch), nullable embedding and is_audit_only. New HRA operational visibility requires lifecycle/recognition policy, not just a code field.
- F08: `projection_invalidation.py` Employee signals skip audit-only rows and dispatch on_commit. Existing post-commit dispatch alone does not persist a publish intent against process death.
- F09: v1/v2 services, tasks, imports, restore/delete-many and audit bulk jobs are independent ingress paths. Frontend form uses label `Ngày gia nhập công ty*` for start_date and edit mode currently disables code in audit context.
- F10: minimal Spec Kit setup includes prerequisite/setup scripts but not update-agent-context.sh; `.specify/setup-provenance.json` explains the selective installation.

These observations explain the design; they are not product acceptance evidence. Read-only research agent independently traced F01–F09. No product symbols were edited.

## Alternatives

| Approach | Benefit | Rejection / selection criterion |
|---|---|---|
| One employee table with virtual HRA view | No duplicate-field drift | Reject: violates separate persisted HRA employee data requirement. |
| Reciprocal model signals copying fields | Small endpoint patch | Reject: recursion, hidden entrypoints, Employee/Branch lock inversion and implicit bulk-write bypass. |
| Asynchronous bidirectional profile replication | Short source transaction, independent scaling | Reject for primary profile state: successful save can leave other system stale; loops/conflict resolution need greater complexity. Retain durable async work for derived effects. |
| One coordinator, separate materialized profiles, one local transaction | Atomic read-after-write and explicit field policy | Select: both profiles already live in the same application/database. Costs branch serialization and fanout proportional to group memberships. |

## Positives retained

From the single-table option retain one immutable identity and authoritative code reservation. From signal-based copying retain thin existing API adapters, but make the coordinator explicit. From asynchronous replication retain durable intent/replay for derived work, never profile replication. From 005 retain separate group ownership, scope gates, worker row receipts and local start dates.

## Consistency and conflict model

| Operation | Freshness / ordering | Conflict / idempotency | Failure or lag |
|---|---|---|---|
| Profile edit/create/lifecycle/code rename | One primary commit across affected profiles; shared revision increments once | Expected revision required for edit; key+digest replays durable result | Rollback pre-commit; uncertain acknowledgement recovered by key |
| Detail/list/search/picker | Primary reads with one-statement or repeatable-read snapshot; predicates on materialized fields, stable ordering | Revision returned to editor | Primary unavailable → bounded 503; no replica fallback |
| Import | Frozen row commands; one transaction/result per row, input ordering for result display | Row key and expected revision; conflict remains row failure | Partial committed rows durable; watchdog settles remaining rows |
| Group initialization | Branch-serialized membership+profile creation | Unique scope identity; repeat is no-op | Missing post-cutover profile is an error, never silent inheritance |
| Recompute / external delivery | Durable intent, at-least-once execution; per-effect/per-scope generation-fenced current state | Consumer deduplicates operation+effect; stale generations cannot replace new ones | Profile remains committed; pending/failed delivery visible and repairable |
| Export / email | Immutable captured profile/rule versions and scope per export request | Existing artifact identity/owner binding retained | Queue deadline and failed/expired artifact handled explicitly |

## Replication, failover and partitioning

All authoritative profile writes and critical reads use `default`. Do not distribute HRE/HRA tables across databases or use a replica during this feature. If a database failover loses acknowledgement, use the same durable operation key; no inferred success while primary is unavailable. Availability/durability still depend on actual database replication policy, which must be recorded in deployment evidence; this design does not claim zero data loss under asynchronous replica promotion.

Partition serialization by branch, naturally bounded by tenant/branch authorization. Cross-branch employee transfers remain a dedicated unsupported command (400) until their multi-branch locking and history policy is specified. Do not introduce sharding. Hot branches and very large membership fanout require measured admission; if the branch critical section exceeds the budget, split high-cost derived work or redesign with a reviewed finer-grained order, never silently use eventual profile replication.

## Technical references

PostgreSQL recommends acquiring locks in consistent order and warns that implicit row locks also participate: [Explicit locking](https://www.postgresql.org/docs/17/explicit-locking.html). Django separates atomic transactions from post-commit callbacks: [Database transactions](https://docs.djangoproject.com/en/dev/topics/db/transactions/). These support the lock discipline and publication boundary; the proposed outbox durability/reconciliation and budgets are feature design decisions, not claims that callbacks guarantee delivery. Match actual deployed versions during implementation.
