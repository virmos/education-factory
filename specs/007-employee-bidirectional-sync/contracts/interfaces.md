# Interface and failure contract

Status: proposed 007 semantics; existing routes/envelopes preserved except explicitly additive command metadata. Route source: `apps/branch_management/urls/employees.py`, `urls_v2/employees.py`, corresponding views; 005 contracts provide baseline.

## 1. Mutation transport

V1 prefix `/api/v1/branch-management/employees`, V2 `/api/v2/branch-management/employees`.

| Action | Route | Success contract |
|---|---|---|
| List/detail | GET `V1/`, `V1/{id}/` | Existing 200 envelope plus revision metadata, effective group-local start date. |
| Edit | POST `V1/{id}/update/` | Preserve 204, then primary GET readback. |
| Detail edit | PATCH `V1/{id}/` | Preserve 200 wrapped employee + revision. |
| Create | POST `V1/create/` | Preserve 201 wrapped identity; HRA identity is now operationally shared. |
| V2 create/update | POST `V2/create/`, `V2/{id}/update/` | Preserve existing 201/200 wrapped task identity and existing poll routes; terminal success means committed profiles. |
| Files | POST `V1/create-from-file/`, `V1/update-from-file/`, `V2/create-from-file/` | Existing asynchronous envelope and same-path task polls; exact per-row result. |
| Export | GET `V1/export/` | Synchronous owned XLSX, no worker claim for this consumer. |

Delete/delete-many/restore and any additional v2/partner/admin routes must be enumerated from registered URLs in T001 before readiness. Do not invent route aliases or declare those adapters covered by edit tests.

007 writes use `Idempotency-Key` and, for edits/lifecycle, `X-Employee-Revision`. The latter represents the common Employee mutation revision, not 005's independent override revision. HRA also uses existing `X-Audit-Group-Id` and `X-Audit-Context-Revision`. Return additive `employee_revision` and `audit_profile_revision` in reads. Update frontend/OpenAPI/partner contracts before enabling mandatory headers per migrated branch. Old clients cannot silently bypass optimistic concurrency; they receive an actionable upgrade/validation error. The old audit-profile revision may be retained as additional validation during transition, never substituted for Employee revision.

Example S02/S05, separate commands against the refreshed revision:

```http
PATCH /api/v1/branch-management/employees/7001/
Idempotency-Key: 007-an-rename-1
X-Employee-Revision: 12
X-Audit-Group-Id: 71
X-Audit-Context-Revision: <current server revision>
Content-Type: application/json

{"code":"NV007","title":"Trưởng ca","start_date":"2024-07-01"}
```

Expected: same ID 7001, next revision 13, code/title updated in HRE and A/B, A date `2024-07-01`, HRE `2024-01-15`, B `2024-09-01`. Revision above is fixture data; context revision comes from actual group readback. The idempotent replay returns the original response/result without an extra revision increment. A no-op records a receipt but increments no data revision and creates no dependent effect.

## 2. Errors and scope

Stable codes appear within the existing `response_with`/field-error envelope, not a second unrelated top-level format. Bind exact envelope shapes per route in T006 and frontend tests before readiness.

| Condition | HTTP | Code / field |
|---|---|---|
| Missing/malformed operation key, revision or HRA context | 400 | invalid_mutation_context; offending header/field |
| Required/blank code, malformed date, forbidden internal field | 400 | employee_code_blank / invalid_date / protected_field |
| Explicit null/blank start_date | 400 | invalid_start_date; start_date |
| Duplicate reserved code | 400 | employee_code_duplicate; code; `Mã nhân viên đã tồn tại trong hệ thống` |
| Stale employee revision or active-group revision | 409 | employee_revision_conflict / audit_context_conflict |
| Same idempotency key, different digest | 409 | idempotency_conflict |
| Missing post-cutover profile | 409 | profile_not_initialized; no fallback |
| Invalid lifecycle transition / branch transfer | 409 / 400 | invalid_transition / unsupported_branch_transfer |
| Foreign employee/group/job/artifact, or HRA nonmember | 404 | not_found; no identifying details |
| Known same-scope resource, actor lacks action | 403 | permission_denied |
| Bounded lock wait/deadlock/primary unavailable | 503 | employee_mutation_busy / employee_mutation_unavailable; retryable same key |
| Expired owned job result | 410 | job_expired |

HRA permission authorizes the requested employee action within its group and branch; synchronization to linked representations is an internal consequence, not a second fabricated user permission. Pure HRA still requires audit context; mixed HRA+HRE without context uses HRE; explicit valid context selects HRA; branchless and foreign scopes fail closed. Revalidate revoked permissions during each worker row. No employee response reveals memberships outside actor scope.

## 3. Import contract

Freeze ordered normalized rows, stable employee IDs, intended patch, expected employee revisions, source mode, captured group/policy version and effective date before execution. Code-only legacy update files resolve targets once in the authorized submission scope; ambiguous/unresolvable rows fail. Add separate `new_code` (UI label `Mã nhân viên mới`) for rename; never overload the lookup column. New employee rows reserve code within the create transaction.

One row = one transaction for both profiles, row receipt and effects. Batch is best effort with exact `summary{success,fail,unprocessed}`; each input row belongs to exactly one bucket. Row failure keeps `error_line`, `error_field`, `error_code`, `code_value` and Vietnamese `Cột '<column>' ... ở dòng <n>`. Blank update cells preserve current values; explicit clear uses a distinct declared import instruction, not ambiguous empty cells. Duplicate target identities/code requests within a file fail deterministically before mutation; simple two-employee code swaps are rejected, not temporized using fake codes.

## 4. Exact constants (proposed engineering budgets)

| Constant | Value | Verification |
|---|---|---|
| PROFILE_LOCK_WAIT | 2 seconds | Holder exceeds bound → 503 with no writes. |
| PROFILE_STATEMENT_TIMEOUT | 5 seconds | Slow DB statement aborts transaction. |
| PROFILE_COMMAND_DEADLINE | 10 seconds | Watchdog/connection cancellation terminates entire command, including multiple statements; not merely per-statement timeout. |
| IMPORT_MAX_BYTES | 10,000,000 bytes | Limit+1 rejected before job mutation. |
| IMPORT_MAX_ROWS | 1,000 data rows | 1,001 rejected; header not a data row. |
| JOB_SOFT/HARD_DEADLINE | 290 / 300 seconds | Terminal settlement accounts for committed/unprocessed rows. |
| IDEMPOTENCY_KEY_MAX | 128 characters | 129 rejected with 400. |
| REPLAY_RETENTION | 72 hours after terminal result | Same-key replay guaranteed inside window; after expiry return 410 using retained key tombstone, never silently reexecute. |
| INTENT_LEASE | 30 seconds | Expired lease reclaimed with new fence; prior worker cannot finalize. |
| INTENT_MAX_ATTEMPTS | 5 within 300 seconds | Then failed, visible repair action; no infinite pending. |
| CONCURRENCY_ACCEPTANCE | 20 concurrent clients, 1,000 mixed operations, 10 groups × 1,000 members/branch | Zero deadlocks and atomicity violations; p95 uncontended single edit ≤1 second; every contention result ≤command deadline. Proposed workload, not measured capacity. |

Old docs use “10MB”; implementation must reconcile actual deployed size constant versus this explicit byte interpretation before admission. The duration/scale numbers are proposed test budgets, not measured SLA promises. Long-term audit/archive retention remains existing policy; short result expiry does not authorize deletion of mutation history.

## 5. Failure timelines

| Timeline | Durable state / recovery | Exact required proof |
|---|---|---|
| TL-01 committed intent, broker unavailable | Profiles/receipt/outbox committed; sweep retries until intent deadline then failed | Profile readback remains correct; intent reaches delivered or failed, not lost. |
| TL-02 worker crash after row commit before ACK | Same row receipt reused; rest processed under fresh authorization | One revision increment, one logical effect, exact summary counts. |
| TL-03 acknowledgement lost | Client uses same key/digest | Same employee ID/result, zero second mutation. |
| TL-04 data changes while queued | Frozen command/expected revision retained | Stale revision → row conflict, never silently overwrites new values; exported snapshot stays frozen. |
| TL-05 activation/revocation while pending | Captured group identity never retargeted; deactivation alone preserves captured async context as in 005, but permission/member revocation blocks writes | Synchronous stale active context →409; authorized captured-group async command succeeds there; revoked rows fail. |
| TL-06 cancel/timeout/restart/expiry | Committed rows remain; next row checks cancellation/deadline; watchdog settles pending and clears staged files | Terminal counts exact; stopped UI poll; owned expired poll410, foreign poll404. |

## 6. Coherent reads and delivery generations

Combined profile responses, count+page and export snapshot capture must use one SQL statement or one explicit repeatable-read snapshot. Two independent primary READ COMMITTED queries can straddle a commit and are insufficient. Capture all profile/rule data or immutable version references needed by the worker in that coherent snapshot; retry does not rebuild it from current live data.

Intent freshness is per employee/effect-kind/target-scope. A group-local date change cannot supersede an operational rename/photo delivery. Supersede only with a durable same-scope cumulative replacement; sequential code changes must reconcile from acknowledged downstream identity, not assume intermediate delivery. On employee create, code rename, profile/photo update, or resignation from either HRE or HRA, the outbox/dispatcher produces the corresponding Kafka message to topic `location_{branch_id}` (`EmployeeKafkaMessageType.CREATE`, `UPDATE`, or `DELETE`) matching the existing `create_kafka_message` payload schema (`type_message`, `employee_id`, `employee_name`, `embedding`, with `old_code`/`new_code` on code changes) to ensure Camera AI edge devices stay fully synchronized. Exact revision/no-op rules are owned by data-model.md.

