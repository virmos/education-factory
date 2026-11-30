# 007 acceptance contract

Status: implementation handoff. This contract is the normative bridge between
the specification, task graph and runtime evidence. It does not claim that any
product path has executed.

## Requirement trace

| Requirement | Acceptance boundary | Fail-first evaluator | Real-path verification |
|---|---|---|---|
| FR-001, FR-003, FR-007 | A supplied shared patch is committed to Employee and every linked materialized HRA profile, while a local `start_date` and omitted values remain untouched. | T006 | T008 |
| FR-002, FR-011 | A profile exists exactly once for each membership after migration; HRE is selected for shared-value backfill and all legacy values remain archived. | T006 | T008 |
| FR-004, FR-008 | HRA rename uses immutable employee identity, preserves branch uniqueness and reaches every supported adapter. | T006 | T007 |
| FR-005, FR-006 | HRE/HRA creation, resignation, restore and group removal retain their specified membership and lifecycle boundaries. | T006 | T007 |
| FR-009 | Lists, pickers, reports, downloads, history and delivery use committed shared values with their own local date scope. | T007 | T008 |
| FR-010 | Department/pregnancy changes schedule domain-local shift default updates (HRE shift default and HRA HraDepartmentShiftDefault) while attendance and report rules remain isolated. | T006 | T008 |
| FR-012 | Outbound Kafka events (CREATE, UPDATE, DELETE) are emitted to `location_{branch_id}` for Camera AI edge devices with 100% parity across HRE and HRA mutations. Every event has `type_message`, `employee_id`, `employee_name`, and `embedding`; UPDATE also has `old_code` and `new_code`. | T006 | T008 |
| ER-001, ER-002 | Revision conflict, idempotency key replay, lock contention and row-level batch outcomes have bounded terminal results. | T006 | T008 |
| ER-003, ER-004 | Worker input is frozen, authorization is rechecked, intents are fenced, and failure/recovery leaves no indefinite task or stale UI state. | T007 | T008 |
| NFR-001, NFR-002 | Branch/group/tenant/role scope is checked before every mutation, job read, poll, retry and artifact download. | T006 | T008 |
| NFR-003, NFR-004 | Readback uses a coherent primary snapshot and commands obey the declared lock, statement and terminal deadlines. | T006 | T008 |
| NFR-005, NFR-006 | Mutation history is attributable and frontend mutation controls show localized success/conflict/error states and recover after a group switch. | T007 | T008 |
| NFR-007 | Cutover rejects old writers for the migrated branch and rollback preserves the mutation journal. | T006 | T008 |

## Decision trace

| Decision | Enforced by |
|---|---|
| D-001, D-004 | T003 coordinator fanout and T006 negative control for source-only writes. |
| D-002, D-003 | T002 profile schema and T003 lifecycle/membership policy. |
| D-005, D-009 | T003 deterministic lock order/receipts and T006 real PostgreSQL race tests. |
| D-006, D-007 | T002 materialized profile/archive schema and T003 stable-ID rename policy. |
| D-008 | T004 durable domain-local effect dispatch and T006 assignment controls. |
| D-010 | T002 migration archive and HRE-canonical backfill tests. |

## Required evidence

T008 must record the deployed manifest, exact routes, authenticated actor,
request/response, worker provenance, parsed artifacts, refresh/retry readback,
negative controls and cleanup. A unit test, a successful HTTP response, or an
old 005 receipt cannot close this contract.
