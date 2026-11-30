# Feature Specification: Bidirectional HRE/HRA Employee Synchronization

**Feature**: `007-employee-bidirectional-sync`  
**Working branch**: `develop` (unchanged; feature directory is independent of Git branch)  
**Created**: 2026-09-16  
**Status**: Draft — specification and architecture proposal; no implementation or runtime acceptance.  
**Extends**: `005-audit-employee-update`.

## Input and confirmed scope

The user requests: “All actions in HRE should update employee data in HRA, same with HRA”; retain a separate HRA employee table; HRE must not mutate “ngày bắt đầu vào làm”; HRA can change employee code; no deadlock; reject whole-branch locking (unacceptable 20-40s lock wait).

Confirmed in this conversation:

1. HRE and HRA start dates remain independent in both directions. Seniority and annual leave in HRA reports are derived from the HRA group's start date.
2. HRA employee mutations work identically to HRE employee mutations for outbound events: Kafka events are dispatched for both CREATE and UPDATE (`EmployeeKafkaMessageType.CREATE` on creation and `UPDATE` on edit/rename, carrying `type_message`, `employee_id`, `employee_name`, `embedding`, and `old_code`/`new_code` on code changes to `location_{branch_id}`) so Camera AI edge devices and downstream consumers receive identical event notifications regardless of source.
3. Creation: Newly created employees in HRE are NOT automatically added to any HRA group. Newly created employees in HRA are created as operational employees in HRE (visible in HRE) and automatically enrolled into that specific creating HRA group; other HRA groups gain no membership.
4. Lifecycle: In HRA, "Xóa" (Delete) is disabled in the frontend UI. "Nghỉ việc" (Resign) in HRA is an operational resignation that propagates to HRE and all linked groups (emitting `DELETE` event). "Loại khỏi nhóm" (Remove from group) in HRA removes only the `AuditEmployeeGroupMember` association, leaving the employee intact in HRE.
5. Department & Shifts: When HRE updates employee department, HRA employee department also updates, and HRA employee shift assignment updates to that HRA group's department default shift (`HraDepartmentShiftDefault`).
6. Concurrency: Whole-branch locking is rejected. Concurrency uses deterministic row-level locking (`Employee` -> `HraEmployeeProfile` ordered by `id ASC`), row-atomic batch imports (~15ms per row transaction), and optimistic revision checks (`X-Employee-Revision`).
7. Separate HRA employee profiles remain per audit group (`HraEmployeeProfile`).


This feature replaces employee-profile isolation from 005 (which was never deployed to production). It does not merge HRE attendance facts with HRA report adjustments or copy HRA shift definitions into HRE. Detailed supersession is in [decisions.md](decisions.md).

Worked fixture: tenant T1, branch B1, employee An (`employee_id=7001`, code `NV001`), audit groups A=71 and B=72. HRE start date is `2024-01-15`, group A start is `2024-06-01`, group B start is `2024-09-01`. An belongs to both groups. Bình (`7002`, `NV002`) is the same-branch control. Branch B2 contains a distinct employee also named An with code `NV001`; tenant T2 is a foreign control. These are proposed deterministic fixtures, not observed production records.

## Four-axis contract

| Axis | Selection |
|---|---|
| Domain | Employee identity/profile and lifecycle, audit membership, assignment/maternity dependencies, reports, authorization and outbound employee events. Primary existing pack: `audit-employee-update`; overlaps recorded in consumer-research.md. |
| Change | CT-02 extension + CT-03 policy change + CT-05 interface change + CT-09 migration. This delivery is a CT-10 design artifact, not rollout. |
| Checklist | Constitution, knowledge-first scenario derivation, document-writing checklist, field contracts, identity-composition/consumer guards and eight-parity gate. |
| Measurement | Planned obligations now; acceptance requires fresh same-surface browser/worker/artifact evidence and independent challenge at evidence level 4. Historical 005 receipts do not cover 007. |

## User Scenarios & Testing

### User Story 1 — Update employee information from either system (P1)

An authorized employee editor saves once and sees the same shared employee data in both systems. Separate audit profiles remain, with their own start dates.

**Independent test**: edit and refresh An in HRE and HRA, then query both group profiles and controls.

1. **S01**: Given the worked fixture, when HRE changes An's title to `Tổ trưởng` and its start date to `2024-02-01`, HRE and both HRA profiles show `Tổ trưởng`; A stays `2024-06-01`, B stays `2024-09-01`.
2. **S02**: When HRA group A changes title to `Trưởng ca` and start date to `2024-07-01`, HRE and A/B show `Trưởng ca`; only A's start date changes. HRE stays `2024-01-15`, B stays `2024-09-01` when run from the base fixture.
3. **S03**: When only phone number is edited, all other fields and all dates remain unchanged. An explicit clear of an optional email clears it in all profiles; omission preserves it. `using_insurance=false` remains false.
4. **S04**: Switching A → B → A preserves each start date and current shared fields. An employee outside the selected group remains absent even though its profile exists in another group.

### User Story 2 — Change employee code from HRA (P1)

**Independent test**: rename An in the HRA edit form, refresh both systems, search and export by the new code, verify Camera AI event.

1. **S05**: Change `NV001` to `NV007` in HRA. All profiles expose `NV007`, `Employee.code` becomes `NV007`, employee ID stays `7001`, a Kafka update event is dispatched to `location_{branch_id}` for Camera AI, historical attendance/membership references still resolve to 7001, and live exact-code search for `NV001` excludes An.
2. **S06**: Change An to Bình's `NV002`: reject with a field error and change zero employee/profile/event rows. Same code in branch B2 remains legal and untouched.
3. **S07**: File update identifies An by immutable ID (or separately captured current code), changes to `NV007`, and never treats the new code as a new employee lookup. Replaying the same submission does not create another employee or rename twice.

### User Story 3 — Share creation and lifecycle (P1)

**Independent test**: create, resign/delete and restore an employee from each surface, then inspect both systems and a historical report.

1. **S08**: HRA creates Chi (`NV008`, start `2026-09-01`) in group A. Exactly one employee identity exists, visible in HRE and group A; group B gains no membership. The initial HRE and A dates are seeded equally once, then can diverge.
2. **S09**: HRE creates Chi (`NV008`). Operational employee is created in HRE; Chi is NOT automatically enrolled in any HRA group. Profile initialization for group A happens when Chi is later explicitly added to group A.
3. **S10**: Resign An in HRA or HRE: all linked profiles expose `status="Đã nghỉ việc"` and effective termination boundary. History remains available for its valid employment period. "Xóa" is disabled in HRA UI. "Loại khỏi nhóm" in HRA removes group membership only and leaves HRE intact. Restore uses the same employee ID; each saved start date remains unchanged. Repeating either action has no duplicate side effects.

### User Story 4 — Concurrent work completes safely (P1)

**Independent test**: simultaneous HRE/HRA writes, reversed bulk orders, activation and code conflicts against actual concurrent database sessions.

1. **S11**: HRE and HRA submit changes against the same revision: one commits; the stale command receives a conflict and does not silently overwrite the winner. Refresh and resubmit can succeed.
2. **S12**: Two batches submit `[7001,7002]` and `[7002,7001]` while a group switch runs. Every row reaches a result within the bounded deadline; no deadlock, partial dual-profile commit or indefinitely active spinner occurs.
3. **S13**: A worker stops immediately after committing row 1. Replay preserves that result, processes remaining authorized rows, and produces no duplicate employee mutation/event. Revocation blocks subsequent uncommitted rows.
4. **S14**: The application loses a save acknowledgement. Retry with the same operation identity returns the prior result; changed content under that identity is rejected.

### User Story 5 — Every consumer sees the correct profile (P2)

**Independent test**: after S01/S05, exercise list/detail/search/filter/sort/page, pickers, reports, exports, dashboard/history and delivery consumers independently.

1. **S15**: Exact search `NV007` returns 7001 in authorized scopes; `NV001` does not. Count, pagination, ordering and department filters operate on the synchronized values before page slicing.
2. **S16**: CBNV export, HRE normal/tabular reports, HRA generic/config/tabular reports each show `NV007` and `Trưởng ca` after S02/S05; each uses its own system/group start date. Frozen previously produced artifacts retain their original snapshot.
3. **S17**: Department/pregnancy changes schedule the corresponding HRE and HRA recalculations without copying audit-only shift/report rules into operational rules. Delayed obsolete work cannot overwrite newer results.

### Edge Cases & Failure Scenarios

| Lens | Scenario and exact outcome | Nearest control |
|---|---|---|
| Transport | Missing/malformed revision/context, unknown field, blank code, invalid date → 400 with field/code; stale valid revision → 409. No writes. | Corrected same command succeeds. |
| Temporal | Future rejoin/resignation affects only applicable dates; original start dates stay independent; prior immutable report artifacts are unchanged. | Same-day effective lifecycle transition applies. |
| Cascade | `department_id=null` clears the shared department; each domain recomputes its own applicable assignment/no-shift state. No dangling relationship or old default remains active. | Explicit valid department derives each domain's default. |
| Query | Rename/department filter across page limit+1, tied names, included/excluded IDs: exact set/count/order, not only rendered values. | Same-name employee and nonmember remain independently scoped. |
| Async ownership | Foreign actor cannot poll/download/retry another actor's job: 404. | Owner can see the same terminal job. |
| Migration | Legacy NULL HRA start date must be captured before the first HRE edit; missing profile is an integrity error after cutover, not silent fallback. | Profile explicitly dated differently remains different. |
| Concurrency | Code collision, group switch, deletion vs edit, worker replay, same operation/different payload, provider outage: bounded terminal error or atomic success. | Noncontending branch mutation succeeds. |

## Requirements

### Functional Requirements

- **FR-001**: Every supported employee mutation entrypoint in HRE and HRA MUST apply supplied shared-field changes to the employee and every linked audit-group employee profile as one successful operation. Source mode must not determine whether shared fields propagate.
- **FR-002**: HRA employee data MUST remain persisted separately and independently addressable per `(branch, group, employee)`; HRA reads MUST use that profile after cutover, not a virtual HRE-only alias.
- **FR-003**: `start_date` (“ngày bắt đầu vào làm”, current UI label “Ngày gia nhập công ty”) MUST be local to HRE or the selected HRA group. Updates, resets, retries, restores and synchronization MUST NOT alter another profile's date. Creation/member initialization seeds a date once; no ongoing fallback is allowed.
- **FR-004**: Authorized HRA editors MUST be able to change employee code. Code remains unique across employee identities within a branch, including deleted identities; stable employee identity and historical references MUST survive rename. Renaming in HRA MUST update `Employee.code` in HRE and all HRA profiles, and dispatch a Kafka update event (`EmployeeKafkaMessageType.UPDATE`) to Camera AI edge devices on `location_{branch_id}`.
- **FR-005**: Creation in HRE MUST create an operational employee identity in HRE only; it MUST NOT automatically enroll the employee into any HRA group. Creation in HRA MUST create an operational employee identity in HRE (visible in HRE) AND automatically enroll the employee into the active/creating HRA group only; other HRA groups gain no membership.
- **FR-006**: In HRA, "Xóa" (hard/soft delete) MUST remain disabled in the frontend UI. "Nghỉ việc" (Resignation) in either HRA or HRE MUST propagate to all linked profiles, retain history and identity, preserve independent start dates, and dispatch a Kafka delete event (`EmployeeKafkaMessageType.DELETE`) to `location_{branch_id}` for Camera AI edge devices. "Loại khỏi nhóm" (Remove from group) in HRA MUST remove only the `AuditEmployeeGroupMember` association and leave the HRE employee, other groups, and Camera AI enrollment unaffected.
- **FR-007**: Omitted fields MUST stay unchanged; explicit null MUST clear nullable shared fields rather than restore 005 inheritance. Invalid null/blank values MUST be rejected atomically. Derived/biometric/internal fields MUST NOT become user-writable.
- **FR-008**: Single, bulk, v1/v2, partner/admin and worker entrypoints MUST share mutation semantics or explicitly reject unsupported operations safely. File rename MUST identify the original employee independently from the new code.
- **FR-009**: Each independent reader, selector, report and delivery consumer MUST observe the committed shared values with the appropriate local start date and authorized membership/date scope. HRA reports MUST derive seniority and annual leave entitlements from the HRA group's start date.
- **FR-010**: A shared employee-data change MUST durably request applicable operational and audit dependent updates exactly once logically. When an employee's department changes in either HRE or HRA, HRE employee assignment MUST update to the HRE department default shift, and HRA employee shift assignment MUST update to the HRA department default shift (`HraDepartmentShiftDefault`). HRA shift definitions, uploaded attendance values and audit report rules MUST remain isolated.
- **FR-011**: Migration MUST preserve every prior profile and start date in recoverable history, explicitly resolve conflicting shared values, and never silently overwrite a legacy audit-only record or divergent field during backfill.
- **FR-012**: Employee mutations originating from either HRA or HRE MUST dispatch outbound Kafka events with 100% parity to the branch topic `location_{branch_id}` for Camera AI edge devices: `EmployeeKafkaMessageType.CREATE` on creation, `UPDATE` on code rename, profile, or photo change, and `DELETE` on resignation. Every event MUST use the current Camera AI field names `type_message`, `employee_id`, `employee_name`, and `embedding`; UPDATE MUST also use `old_code` and `new_code`. Downstream edge devices MUST observe identical lifecycle events regardless of ingress origin.

### Edge & Reliability Requirements

- **ER-001**: Concurrent commands MUST prevent silent lost updates using version conflicts and preserve atomicity across profile rows, result receipts and durable downstream intentions. Bulk imports MUST use row-atomic transactions to prevent long branch-level lockouts.
- **ER-002**: Duplicate commands with the same identity/content MUST return the original durable result; different content under the same identity MUST conflict. Import rows MUST have atomic mutation/result receipts.
- **ER-003**: Asynchronous work MUST freeze requested patch, employee IDs, expected versions, source/group context and effective dates; replay MUST not re-resolve mutable codes or silently use a new group. Permissions MUST be rechecked at execution.
- **ER-004**: Failures before commit MUST leave neither side changed; failures after commit MUST preserve recoverable downstream intentions. Jobs/pollers MUST reach success, partial failure, failure, cancellation or timeout with exact row accounting.

### Non-Functional Requirements

- **NFR-001**: Whole-branch locking is REJECTED (20-40s lock wait during bulk imports is unacceptable). Lock ordering MUST operate deterministically at the row level (`Employee` by ascending `id`, followed by `HraEmployeeProfile` by ascending `group_id, id`). Bulk imports MUST be row-atomic (~15ms per row transaction) with optimistic revision checks (`X-Employee-Revision`), guaranteeing that bulk imports never block single employee edits across the branch.
- **NFR-002**: Every command MUST enforce tenant/branch/action authority and HRA context/member scope before mutation. Pure HRA, pure HRE, mixed-role, superuser, branchless and foreign-scope identities each need explicit positive/negative cases.
- **NFR-003**: Critical readback MUST return committed primary data. Lists MUST sort stably by code/name/ID; immutable artifacts MUST retain submission snapshot semantics.
- **NFR-004**: Commands MUST have bounded lock waits and total duration; file limits and terminal deadlines are in contracts/interfaces.md. No external provider/network call may lengthen a held employee transaction.
- **NFR-005**: Audit records MUST identify initiating actor/mode/group, immutable employee ID, changed fields, before/after revisions and outcome. No sensitive profile values in general metrics/log labels. Drift, deadlock and overdue intent alerts need an operator repair path.
- **NFR-006**: Forms MUST enable code edits for authorized HRA users, preserve dirty-field transport, show localized field/conflict errors, stop spinners on every terminal path, and invalidate stale responses after group switches. Existing success envelopes remain compatible as documented.
- **NFR-007**: Migration/cutover MUST prevent old and new writers from running concurrently against the same branch; rollback MUST preserve changes accepted after cutover. No speculative historical attendance rewrite is allowed.

### Architectural Decisions

- **D-001**: Employee creation, shared facts and lifecycle synchronize in both directions; raw punches, HRA uploads, report rules and shift definitions remain domain-owned.
- **D-002**: HRE and every HRA group own independent start dates; resignation is operational across linked profiles, while HRA remove-from-group remains membership-only.
- **D-003**: HRA profiles are separate per audit group. HRE creation does not join a group; HRA creation creates the HRE identity and joins only the creating group.
- **D-004**: Supplied shared employee fields fan out to every linked profile; `start_date` is the sole profile-local employee field.
- **D-005**: Mutations use deterministic row-level locks, row-atomic imports and optimistic revisions; whole-branch locks and reciprocal save signals are prohibited.
- **D-006**: Rename is keyed by immutable `Employee.id`; branch-scoped code collisions and swaps fail atomically.
- **D-007**: An additive materialized `HraEmployeeProfile` replaces active sparse inheritance after migration; legacy override rows remain an archive.
- **D-008**: A synchronized department change applies each domain's own default shift, including the selected HRA group's `HraDepartmentShiftDefault`.
- **D-009**: Durable receipts and effects make retries idempotent, bound lock/contention failures, and preserve per-row import outcomes.
- **D-010**: Migration archives all legacy source values, selects HRE as the automatic canonical shared value, materializes effective local HRA start dates before cutover, and never auto-promotes a historical audit-only identity.

## Key Entities

Employee identity/HRE profile; separately stored HRA employee profile per audit-group membership; independent start dates; mutation revision and durable operation receipt; derived refresh/delivery intention; immutable migration archive. Storage choices are defined in data-model.md.

## Failure timelines and exact policy constants

See contracts/interfaces.md for TL-01 through TL-06, timeout/file/replay limits and transport outcomes. These are proposed engineering budgets, not measured service capabilities.

## Success Criteria

- **SC-001**: Every successful mutation in the declared action/consumer matrix produces exact shared-field equality and zero unintended start-date changes.
- **SC-002**: Code rename retains the same employee identity with zero duplicate identities or broken historical links; collision attempts leave all rows unchanged.
- **SC-003**: Every selected race schedule completes within its deadline with zero deadlocks, partial profile commits or lost acknowledged updates.
- **SC-004**: Each import input row is accounted for exactly once; replay produces zero additional committed effects for already completed rows.
- **SC-005**: Each independent UI/export/delivery consumer meets its own exact-value, scope, temporal and recovery assertion; no consumer inherits another's evidence.

## Assumptions and recommendation boundaries

Shared changes fan out to every linked group, including inactive groups; otherwise an HRA change propagated through HRE would leave other profiles stale. Their separate start dates and group-owned report/shift rules remain independent. This is the proposed interpretation of bidirectional synchronization plus separate group profiles.

Legacy divergent shared values require a reviewed migration manifest; HRE is the recommended default seed, but a conflicting HRA value must be surfaced and resolved explicitly. Existing audit-only employees require explicit conversion review before becoming operationally visible. New post-cutover HRA creations are shared as confirmed by the user.

Photos are shared employee data; recognition vectors remain derived operational data, never blindly copied from an audit profile. Provider failures are visible pending/failed delivery, not rollback of already committed profile data. Group creation still controls membership; an HRE employee without any group has no HRA profile until membership initialization.

## Admission parity and scenario derivation receipt

Status remains Draft. See implementation-status.md and evidence/design-run.json. P1–P8 are evaluated there with blockers; no runtime or implementation-readiness claim is made. Source clauses are conserved in source-clause-ledger.json; planned evaluators, independent controls and handoff work packages are in enforcement-ledger.json and plan.md. The matrix includes source completeness, null/clear dependencies, lifecycle, query, temporal, ownership, concurrency and async boundaries.

## Lint manifest declarations

Machine declarations are in lint-manifest.json. Human-readable consumer instances are in consumer-research.md; field tuples and authority/supersession are in data-model.md and decisions.md. All five failure lenses are applicable. No historical acceptance receipt is reused.
