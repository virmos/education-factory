# Implementation contract after the answered questions

Review date: 2026-09-07. Owner: implementation engineer for feature 005;
independent challenge: Codex `independent_challenge` and `consumer_inventory`.
This document refines the accepted D00–D10 decisions. Technical choices below
are review decisions, not additional quotations from the user. It supersedes
older ambiguous implementation prose; `decisions.md` remains product authority.
The revised D01 answer (read from decisions.md on 2026-09-08) supersedes the earlier group-code collision proposal.
Product code and runtime acceptance are separate work.

## 1. Boundary and examples

An (NV001) shares one Employee identity between HRE and Audit groups 101/102.
Editing An's title in 101 changes only that group's profile. HRE and 102 stay
unchanged. Bình (NV002) retains inherited fields; a later HRE phone change must
appear in Audit unless phone is explicitly overridden. Cường (NV003) is created
only in 101, with a new audit-only identity; he never enters an operational
roster, biometric checkpoint, partner export or HRE recompute job.

Chosen design: normalized scalar overrides and audit-only identities, with a
validated nested pregnancy value and group-owned media. Keep one Django
transaction boundary; reuse pure classification/calculation through value
adapters. Do not pass an Audit-mutated Employee instance into HRE services.

| Context | Model and responsibility | Relation and translation |
|---|---|---|
| Operational personnel | `apps/branch_management`, Employee/Assignment/Pregnancy | Upstream of HRA. Existing operational identities retain HRE facts. Audit-only identities are excluded at every operational boundary. |
| Audit personnel | `apps/audit`, group profile/membership | Downstream adapter merges explicit values over upstream facts into an immutable effective profile; never writes upstream. |
| HRA shifts/projections | `apps/audit`, dated assignment and derived facts | Consumes effective employee values and preserves explicit HRA shift/upload precedence. |
| API/frontend | employee views, serializers, frontend employee forms/store | Adapts authenticated scope and typed dirty fields; renders effective values plus inheritance provenance. |
| Reports/partners/devices | independent writers, API and checkpoint readers | Audit writers consume group profile; operational consumers explicitly exclude audit-only IDs before caches, joins and dispatch. |

Alternative comparison and positives captured remain in plan §2. Reversal cost:
moderate before data activation; high afterward because audit-only rows and
audit-only rows cannot safely be read by old binaries. Reconsider separate
identity tables if every operational boundary cannot be enumerated and guarded.

## 2. Complete field and transport contract

| Field family | Storage / typed value | Validation and consumer rules |
| name | nullable typed scalar override | Preserve existing lengths; nonblank effective identity. Note: `code` is immutable for shared employees in Audit per D01 Invariant 1. |
| phone_number, email, government_id, title | nullable typed scalar override | Existing validators/lengths, permitted empty string stays explicit. API, form and workbook use same value; never log contents. |
| gender, contract_type, status | nullable choice override | Exact existing stored enums/labels. Status resignation is §5, not deletion. |
| birth_date, start_date, rejoin_date | nullable date override | Existing date parsing/bounds; use effective values in eligibility, age and tenure rules. ISO dates on JSON, existing localized workbook representation. |
| seniority | computed/read-only output (stored integer days; `IntegerField(read_only=True)`) | Not writable through the Audit REST payload: posted localized (`"1 tháng 10 ngày"`) or integer (`40`) values are ignored, absent from `validated_data`, and trigger no `HraEmployeeOverride`/`Employee` seniority write. Expose the stored integer separately from the existing calendar-tenure label/workbook E, which derives from effective start_date. Never initialize days from formatted years/months. |
| using_insurance, insurance_start_date, insurance_end_date | nullable Boolean/date overrides | Validate the merged profile; end strictly after start when both exist. Disabled-insurance response keeps existing omitted-date representation; stored dates are not silently erased. |
| department_id | nullable FK override mapped to public department | Authorized branch-owned department only; reject conflicting aliases. Null inherits; this feature does not invent a separate explicit no-department sentinel. Cascade/reset under §6. |
| photo | group-owned nullable media reference | §4. No embedding, feature extraction, operational photo timestamp or upstream image mutation. |
| pregnancy | nullable validated JSON collection, not a scalar/string status | §4. Existing nested wire vocabulary; omission/null/empty collection are distinct. |

For existing employees, omit preserves an override, null resets to inheritance,
and valid false/zero/blank remain explicit. For audit-only employees, reset
means return to the immutable creation baseline stored on their Employee;
label the UI action “Reset to initial values” rather than promising an HRE
source that does not exist. Required create values are validated after defaults;
null cannot create an invalid effective name/code. Audit edits never rewrite
that baseline, even for audit-only employees.

Audit edit forms submit **only dirty keys**. Use JSON PATCH for typed partial
updates, with the existing wrapped success response. Photo forms use multipart
with one JSON `profile` part containing the same typed keys and a `photo` file
part; reject duplicate/conflicting top-level/profile keys with field-level 400.
This multipart envelope is an explicit new serializer contract. Existing HRE
multipart semantics remain compatible. Do not stringify null as `"null"` or
submit a hydrated full form for an unchanged field. The legacy POST update
route retains a genuinely empty 204 response and uses fresh GET readback.

Full reset uses the existing PATCH route with every supported override key set
to null, atomically; do not hard-delete the override, membership or history.
Changing only title must preserve live inheritance of code/phone/pregnancy.
No-op Save writes no values and creates no refresh generation. Photo upload
failure leaves the old photo/profile usable. Reset and Save reject stale
context using §7. Add read-only per-field provenance and context revision to
Audit responses; unknown request keys are 400, never silently ignored.

## 3. Effective code integrity and Base Reservation

Per D01, code collisions between HRE and Audit are structurally eliminated through two invariants:
1. **Invariant 1 (Shared Employees)**: `code` is strictly immutable in Audit. Shared employees cannot have their `code` overridden; `HraEmployeeOverride` has no `code` column. Any Audit update request containing `code` for a shared employee returns field-level 400 `read_only_field`, including an unchanged value or null; the frontend omits the readonly key.
2. **Invariant 2 (Audit-Only Employees - Base Reservation)**: Audit-only employees (`is_audit_only=True`) are created directly in `apps.branch_management.models.Employee`. The base constraint `unique_client_employee` (`UniqueConstraint(fields=["code", "branch"])`) remains **UNFILTERED**.
   - The database enforces code uniqueness globally across all employees in the branch.
   - HRE cannot create an employee or rename an existing employee to a code held by an Audit-only employee (the DB constraint rejects it immediately with a standard 400 validation error).
   - Audit cannot create an audit-only employee with a code that already exists in HRE or Audit.
   - Optional recommended convention: Audit-only employees may use a distinct prefix (e.g., `AUD-xxxx`).

Because `code` is unique in `Employee` across the branch and shared employees mirror their HRE code, no two employees in an Audit group can ever share a code. The database rejects duplicate reservations, including concurrent attempts; the API must translate IntegrityError into a safe field-level code conflict, not a 500. No collision flags, frozen states, or upstream drift repair policies are required.

Audit-only code is creation-only in this release: its immutable baseline and absence of a code override make later Audit code updates a 400 `read_only_field`. File-update code is a lookup column, never a mutable field. HRE code changes on shared identities remain visible in Audit.

Serialize audit-only creates on the stable branch parent to prevent race conditions during creation. Two concurrent creates for NV003 yield one created identity and one field-level conflict, never a 500. Stored relationships always use employee IDs; identity changes never remap attendance by string.

## 4. Pregnancy and photo ownership

`HraEmployeeOverride.pregnancy` is nullable JSON with strict validation of the
existing collection shape. Missing key preserves; null inherits the current
HRE collection; `[]` means explicitly no pregnancies in this group. A submitted
list atomically replaces the Audit collection, including nested leave values.
Maximum five entries; validate effective gender and all existing pregnancy and
leave date relationships independently of the HRE ORM mutation handler.

```json
{"pregnancy":[{"status":"Mang thai","maternity_start_date":"2026-08-01",
"expected_giving_birth_date":"2026-11-01","actual_giving_birth_date":null,
"leave":null}]}
```

Reuse the existing integer item-ID representation via server-assigned IDs scoped
to this employee/group JSON collection; incoming IDs must belong to the current
effective collection. Inherited source IDs are copied as references when first
overriding and are never dereferenced for writes to Pregnancy/PregnancyLeave.
Reject duplicate/foreign item IDs and unknown nested keys. Allocate new IDs
under the profile transaction. Never call `_handle_pregnancies`, whose deletion
and recompute behavior belongs to HRE. Classification receives immutable
pregnancy/leave values through an HRA adapter.

Changing gender while inherited/explicit pregnancy is nonempty validates the
**resulting** profile. To remove applicability, explicitly clear pregnancy in
the same request; never silently discard medical history. Recompute HRA using
the union of the old/new applicable dates, including expected/actual birth,
nursing boundary and leave interval changes. Null reset also invalidates the
old range. Metadata-only edits do not change attendance totals; gender, birth,
pregnancy, employment dates or department can legitimately change HRA totals
and require exact independent calculation examples.

Photo files are stored under the authorized tenant/branch/group/employee
namespace and referenced from the override, not Employee.image. Signed/private
reads require the same authorization as detail. A reference in another group
or a shared HRE image is never deleted during reset/replacement. Stage files
before the transaction; persist the new reference atomically; clean unreferenced
staging files after failure and old Audit-only references after commit using a
retryable cleanup record. Repeated upload with the same request identity does
not leak duplicate files. Preserve the existing upload format/size validator;
validate without calling Triton. HRE embedding remains unchanged; new audit-only
identities use embedding=None.

## 5. Resignation, deletion and membership

D03 is status-only resignation: set effective Audit status to `Đã nghỉ việc`,
retain membership, Employee.deleted_at, original status and every historical
row. The active-status filter excludes this member; resigned filter includes
it; an unfiltered authorized member list still includes it. A repeat resignation
is a no-op. Reset status restores inherited/initial status, not an upstream
undelete. Audit hard-delete and restore-base routes are explicitly denied.
Bulk resignation uses one atomic authorized selection; one foreign/nonmember
ID rejects the operation, avoiding partial unauthorized disclosure.

Do not invent a termination date or suppress historical/future attendance from
status alone. HRE soft deletion independently retains its exclusive deleted_at
cutoff and employment-overlap rules, which an Audit status/start-date override
cannot bypass. Report windows just before/at/after deletion must use the existing
historical eligibility contract. A resigned Audit-only person remains eligible
for historical report selection; no operational row becomes visible.

Removing membership is a separate group-management action. It denies subsequent
profile access in that group and must not delete another group's profile or
shared Employee. Re-adding the same identity reuses retained profile values;
validate namespace and current authority. Group deletion during a running job
must terminate remaining work as scope unavailable, never switch groups. It
must not cascade into shared Employee. Ordinary Audit creation attaches only to
the captured group; no automatic discovery of audit-only people in another
Audit group's candidate list. Explicit cross-group ownership expansion is not
introduced by this feature.

## 6. Department cascade and derived convergence

D02 is date-aware. On department change/reset, use the resulting **explicit
Audit start_date override**, else branch-local today, as the effective date;
an inherited HRE start date does not silently backdate a cascade. Compute once
at request acceptance, persist for retries. Start-date-only edits do not invent
a department reassignment, but invalidate applicable HRA calculations.

On department update, close the active open `HraShiftAssignment` at `effective_from - 1 day`
(inclusive D-1). Create a new open `HraShiftAssignment` starting at `effective_from`
(`effective_to=None`, `source="hre_sync"`) referencing the new department's group-specific
`HraDepartmentShiftDefault`. Per-employee `hra_override` retention is eliminated (deprecated
legacy; HRA shift configuration is strictly 1 department = 1 default template). Absence of
a default produces an explicit no-shift HRA interval (`shift=None`, `hra_shift_template=None`)
and existing no-shift calculation behavior, never fallback to the old department's shift.
Department reset follows the same rule. Future HRE synchronization must respect an explicit
Audit department; it cannot overwrite the chosen Audit department/default chain with the
operational department.

Assignment DateField ends are inclusive. Close prior assignment at D−1; never create
overlapping or reversed ranges. Retain historical prior intervals untouched. Translate to
half-open dates only inside pure computation functions.

Persist profile, affected assignments, change log and durable HRA refresh
intent in one transaction. Publish refresh after commit. A durable outbox or
existing equivalent DB record is required: on_commit alone loses the job if
broker publication fails. Generation-fence refresh writes so an old task cannot
overwrite newer profile/shift state. HRE data, queues and sibling groups stay
unchanged. Primary reads and group/profile revision keys prevent cache leakage.

For every report list, history, picker, dashboard and writer, record whether it
reads metadata live or from a snapshot. Invalidate/rebuild stale snapshots by
employee/group/affected dates. Export captures group, selected IDs and a
consistent effective profile snapshot at acceptance; worker never looks up the
new active group. Check relevant HRA derivation generation before final output;
report pending/failed refresh explicitly instead of exporting mixed generations.
Each independent generic POST/config/tabular writer needs a real worker/artifact
result. Keep uploaded numeric values and explicit blank/zero precedence intact.

## 7. Concurrency, role and context fencing

Single locking order for this feature: branch parent → groups in ID order →
members/profiles in employee ID order. Hold DB locks only for validation/write,
not uploads, Kafka, or whole-file processing. All group activation and relevant
membership mutation paths must participate. Serialize first override creation
on an existing parent; an absent-row lock is not protection.

Expose an activation generation alongside group ID. A synchronous mutation
captures and validates both under the branch lock before commit; A→B→A is a
409 `audit_context_changed`, not success because IDs happen to match. Requests
without expected Audit context receive `ValidationError({"audit_context": "X-Audit-Group-Id and X-Audit-Context-Revision are required."})`; deliver
frontend and backend together before activation. Background jobs validate/capture
context at enqueue, then keep the authorized group even if inactive. Revoked
actor/branch permission or removed membership stops uncommitted rows; inactivity
alone does not. Use row-level profile revision checking: stale conflicting
same-field updates return 409 `audit_profile_conflict`; all stale profile revisions return 409, including disjoint-field edits. After fresh readback the UI preserves unsaved dirty values for explicit reconciliation. Fresh dirty-field updates merge atomically; no silent loss.

D09 (amended by AITIMELOG-1755 / AL-AUDIT-DUALROLE-01) changes assignment validation
and **existing** mixed accounts: mixed-role/superuser actors without an audit context
fall through to the HRE path (guard returns `None`); only a pure HRA actor without
context is rejected. Do not automatically remove legitimate grants. Expand canonical/compatibility
roles before classification. Preserve other authorized combinations. Superusers
are exempt from the guard; absence of context rejects only pure HRA employee mutations,
not arbitrary fallback to HRE.
Branchless granted users use the granted branch, not request_user.branch_id.
A submitted context selects within authority; it never grants authority.

## 8. Bulk processing and unknown outcomes

D10: row-by-row commits with exact report, not whole-file rollback. Validate file
shape, limits and duplicate codes before writes; all occurrences of duplicated
codes are invalid rows, while unrelated valid rows can proceed. Malformed file,
wrong columns, unsupported formula cells or exceeded limits reject the file
before enqueue. Blank update cells preserve overrides; explicit false/0 remain
values. Reset is available via typed API/UI; blank Excel is never reset.
Code-based updates resolve one captured employee ID during validation; do not
reinterpret the same code after earlier rows mutate the namespace.

Durable job record: owner/client/branch/group, captured activation generation,
request idempotency key, canonical payload/file digest, accepted time, deadline,
state and counts. Unique `(owner, branch, group, operation, idempotency_key)`;
same key/different payload returns 409. Each row has a unique `(job, row_number)`
receipt committed with its actual mutation and identity. Crash after commit but
before acknowledgement replays the receipt, not the mutation. A UI retry reuses
the key after readback. A new intentional submission gets a new key.

States: VALIDATING → QUEUED → RUNNING → SUCCEEDED / PARTIAL / FAILED /
TIMED_OUT / CANCELLED. Public existing task envelopes remain compatible; expose
these durable states, counts, row errors and captured-group information in the
result. `total = success + failed + unprocessed`; partial success never becomes
SUCCESS with a hidden error list. Each failed row result carries `message`,
`status=400`, `error_line` (= row_number), `error_field`, `error_code` and
`code_value`, together with the localized message format
`Cột '<column>' ... ở dòng <n>` and codes `employee_code_blank`,
`employee_code_duplicate`, `employee_row_invalid`; `job_result` exposes
`{status, error, operation, file_name, progress{current,total}, summary{success,fail,unprocessed}, results, audit_context{branch_id,group_id,activation_revision}}`.
Poll/download authorization precedes result
cache access and rechecks current grants; task ID possession grants nothing.

D10 limits are defined once here: 10 MB = 10,000,000 upload bytes; maximum 1,000
data rows excluding header/wholly trailing blank rows; worker hard limit 300s.
Derived liveness bounds: queue start deadline 300s after acceptance; watchdog
reconciles terminal state within 60s after queue or worker deadline. Transient
DB errors get at most two retries with 1s/5s backoff inside the same deadline;
validation and scope errors never auto-retry. If DB availability prevents
reconciliation, UI stops polling with “status unavailable”, keeps the job ID
and reconciles later; it must not claim rollback or silently resubmit.

Per-row receipts are authoritative after hard kill. A watchdog fences the old
worker, waits for/reconciles any in-flight transaction, then marks remaining rows
unprocessed. Cancel stops future rows, preserves committed receipts and displays
partial/cancelled results. Group A completion while B is selected produces a
non-blocking “completed in Group A” notice; it never injects A's rows into B.
Files/results use existing retention policy with explicit expiry; expired
results are terminal and cannot be resurrected by arbitrary task-cache reads.

## 9. Fitness checks and release sequence

| Property | Measure / threshold | Stage, owner and failure response |
|---|---|---|
| Domain isolation | Zero HRE row changes and operational events for correlated Audit actions; live HRE positive control | Each change, integration + worker lane; implementation owner repairs before promotion. |
| Consumer parity | Exact effective values/IDs for every inventory row, no omitted independent writer | Candidate merge and release, harness owner; missing result blocks receipt. |
| Typed partial edits | All supported field variants preserve/inherit/reset; no no-op freezing | Component/API then browser save, frontend owner; reject wrong payload. |
| Race/liveness | Declared race schedules lose zero accepted updates; all jobs settle or show explicit unavailable state within §8 bounds | Integration/fault worker lane; backend owner repairs state machine. |
| Performance | Bounded query count versus page size; focused p95 <5m/full <10m test targets, measured baseline pending | CI harness owner; optimize, never remove obligations. |
| Dependency direction | Pure profile/calculation values, no HRE mutation adapter used by Audit | Architecture/static check per change; backend owner repairs boundary. |

Build order: fail-first assertions → schema/partition guards on **all** readers
→ typed resolver/mutations → media/pregnancy/shift effects → workers → frontend
→ each consumer/writer → migration and mixed-version tests → pack admission.
Deploy schema additively, keep Audit writes disabled, deploy every web/worker/
beat/device/partner/frontend reader, drain incompatible jobs, verify exclusion,
then enable Audit writes. Rollback after data activation retains partition
filters; keep the unfiltered code constraint and do not reverse embedding nullability against
incompatible data. Disable new writes and repair forward when reversal would
leak or lose Audit records. Never classify existing employees as audit-only
from role/name heuristics; current rows default false.

## 10. Residual readiness and ownership

D00–D10 are accepted. Technical details above are concrete implementation work,
with declared tests; they are not already executable enforcement. The full source-read receipt, external authoring
synchronization and unbound evaluators are separately tracked in analysis.md.
The implementation engineer owns backend/schema/worker tasks; frontend engineer
owns transport/state; harness maintainer owns public bindings/admission. These
are responsibility roles, not invented named people. No runtime was started.


## 11. Final source corrections and compatibility choices

- Employee detail/edit/create are inline states on `/employees/`, wired by `components/employees/list` and `detail-inline`; separate `/employees/{id}/edit` routes were unverified assumptions. Tests click actual list controls. Dormant modal files do not establish reachability.
- Registered Audit report interfaces are root list, root subjects with query container ID, generic POST download, config and tabular. Migrate reachable stale frontend container-path callers to these interfaces; remove dead bindings. Do not add compatibility aliases by assumption. Drain the retained old container task before enabling writes because it lacks immutable group capture.
- Current writer selection can prefer Cython; the historical harness explicitly requires optimized Python for the affected aggregation escape. Treat this as source/policy drift: preserve that named fail-first contract during implementation, record the selected writer, and independently test every enabled Python/compiled/legacy variant whose field adapter changes. No stale binary may bypass the effective profile adapter.
- Employee email is profile data. Export recipient remains the authorized requester's captured recipient, never employee email. Preserve delivery-disabled download mode and delivery-enabled worker/provider terminal states; unknown provider outcome must not automatically resend. Revocation must deny subsequent artifact retrieval.
- Seniority compatibility is an engineering default, not another claimed user answer: accumulated days are read-only/output (`IntegerField(read_only=True)`; posted values ignored, absent from `validated_data`); calendar tenure in the existing label/workbook E retains its effective-start-date basis. Stored days 365 and rejoin 2026-08-31 remain raw 365 on 2026-09-02 (not 367 or 365 years); explicit zero remains zero. This feature does not introduce a new total-service or resignation-cutoff formula.
- D09 (amended by AITIMELOG-1755 / AL-AUDIT-DUALROLE-01) allows mixed-role/superuser actors to use the HRE path when no audit context is present; only pure HRA actors without context are rejected. Preserve unrelated legitimate grants, role display policies and environment-specific legacy migrations. Test administrator grant → new Audit actor login → allowed employee action → revoke → denial, with an HRE positive control.


## 12. Transport metadata and retention

Audit responses carry `audit_context: {branch_id, group_id, activation_revision}` and `audit_profile_revision` (nonnegative integer, zero before the first override). Mutations send `X-Audit-Group-Id`, `X-Audit-Context-Revision`, and for employee updates `X-Audit-Profile-Revision`; these are preconditions, never grants. Missing/malformed required metadata is 400; stale context/profile is 409. The same headers apply to JSON and multipart and are captured server-side before async enqueue. Increment profile revision only for an effective stored override change; no-op leaves it unchanged. Branch activation revision increments on every actual activation transition.

Group activation/membership journeys use two actors: the existing authorized branch administrator operates `/employee-group/`; the single-purpose Audit actor observes employee/history/report state and submits employee mutations. This feature does not grant the Audit persona evaluator-group administration. The generation check must detect the administrator's change even when the Audit browser has not refreshed.

For new import jobs use a 72-hour durable status/idempotency retention after terminal completion, matching the existing default task-result window (259200 seconds). Delete uploaded temporary files once terminal row receipts are reconciled; retain a digest and safe row errors for that window. Do not remove durable receipts while a job is nonterminal or an old worker is unfenced. After expiry return 410; a user starting a new job must explicitly reconfirm the file. Report-email artifacts retain the existing REPORT_EMAIL_ARTIFACT_RETENTION_SECONDS contract (default 3600 seconds), independently of import receipts. Configure these named policies centrally; cleanup is retryable and group-owned.


## 13. Race schedules and observable outcomes

| Schedule | Required outcome | Nearest control |
|---|---|---|
| Audit captures A/revision 4; administrator commits B/revision 5 before mutation acquires branch lock | 409 audit_context_changed, zero mutation | Fresh B/revision 5 succeeds |
| Audit captures A/4; administrator commits B/5 then A/6 | Old A/4 rejects despite matching group ID | Fresh A/6 succeeds |
| Mutation validates and commits while holding branch lock before activation can acquire it | Mutation succeeds in A; activation subsequently commits B. Do not require rollback of a mutation that serialized first | No A response applied to B UI |
| Two forms read profile 2; first commits title/profile 3; second submits phone/profile 2 | Second returns 409 with zero writes; reopen/reconcile preserves unsaved phone, then fresh profile 3 submission commits both fields | HRE and other group unchanged |
| Accepted job A starts after B activation | Finish authorized A rows; never substitute B | Removed membership or revoked grant stops uncommitted rows |
| Worker commits row receipt then dies before acknowledgment | Reconciler counts that row once; retry reads receipt | Other uncommitted rows are unprocessed, not silently successful |
| Old refresh generation finishes after newest generation | Conditional write rejects old result | Current generation produces expected HRA values |

These schedules define the transaction linearization point. A test must state where it pauses; a group switch blocked behind an already-held branch lock is not evidence that stale-context validation failed.
