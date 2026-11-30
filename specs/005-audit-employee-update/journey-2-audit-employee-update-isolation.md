# Journey 2: `audit-employee-update-isolation` (Core Profile Mutation & Readback)

Journey 2 is the **backbone lifecycle of Feature 005** (`specs/005-audit-employee-update`). It governs the mutation and readback of employee profiles under Audit (HRA) isolation, ensuring that overrides persist in `HraEmployeeOverride` without leaking side-effects or corrupting base `Employee` records in HRE (Human Resources Enterprise).

This document details all **8 Scenarios** (Scenarios 3 to 10) and their constituent **23 Obligations** registered in `specs/005-audit-employee-update/enforcement-ledger.json`.

---

## Scenario 3: `fr001-context-detection` (Execution Context & Actor Guard)

### Purpose
Guards the single unified API entry point (`/api/v1/employees/{id}/` per **D05**). It detects whether an incoming actor is executing in **HRA (Audit)** or **HRE (Production)** mode and validates that caller permissions match the execution context.

---

### Obligations

#### 1. `OB-FR001` (Mapped to `FR-001`)
- **Primary Assertion & Oracle**: When an actor with role `GROUP_HRA` provides valid audit context headers (`X-Audit-Group-Id` and `X-Audit-Context-Revision`), the request is intercepted by `_should_apply_hra_scope` and redirected strictly to the active group's `HraEmployeeOverride` table. Authorized HRE writes mutate only the base `Employee` record. Unauthorized actors produce zero mutations.
- **Wrong Behavior Rejected**: An audit actor mutating base `Employee` rows directly, or an unauthenticated/unauthorized actor succeeding without explicit context.
- **Nearest Control**: `audit-employee.control` asserting `same_subject_hre_title = "Kỹ sư phần mềm"` and an unrelated employee (`id: 91002`) remains untouched.
- **Domain Significance**: Enforces **D07** (stateless contextual headers) and **D09** (context routing).

#### 2. `OB-FR001-scope` (Mapped to `ER-01`, alias `OB-FR001-hre`)
- **Primary Assertion & Oracle**: A granted branch differing from an actor's default attributes is honored only where explicit RBAC policy permits. Forged headers (`X-Audit-Group-Id`, fake `branch_id`, or `is_audit_only`) cannot broaden permissions or switch an actor into an unauthorized mode.
- **Wrong Behavior Rejected**: Header tampering or privilege escalation where an actor writes to an audit group or branch they do not administer.
- **Nearest Control**: Standard HRE actor executing an update without audit headers routes to operational tables without creating override rows.

#### 3. `OB-FR001-roles` (Mapped to `ER-01`, AL-AUDIT-DUALROLE-01 / AITIMELOG-1755)
- **Primary Assertion & Oracle**: 
  - **Mixed-Role Accounts** (`GROUP_HRA` + `GROUP_HRE`/`GROUP_HRM`): When operating *without* audit headers, the guard exempts them (`_has_hre_employee_write_access` returns `True`, guard returns `None`) and routes execution to standard HRE.
  - **Pure HRA Accounts**: Lacking HRE write permissions, calling the endpoint without audit context is rejected immediately with HTTP 400 (`ValidationError: X-Audit-Group-Id and X-Audit-Context-Revision are required`).
  - **Superusers**: Exempt from audit header validation.
- **Wrong Behavior Rejected**: Regressing into the **AITIMELOG-1755** escape, where company admins holding both HRA and HRE roles were blocked from standard HR operations because the system blindly enforced audit headers on anyone possessing `GROUP_HRA`.
- **Nearest Control**: Pure HRA actor without headers is rejected with 400; dual-role actor without headers succeeds in updating base HRE.

---

## Scenario 4: `fr002-employee-update-base-untouched` (Base Row Non-Contamination)

### Purpose
Proves that updating an employee profile within an Audit group updates *only* `HraEmployeeOverride`, leaving the underlying `Employee` record in `apps_branch_management_employee` 100% byte-identical.

---

### Obligations

#### 1. `OB-FR002` (Mapped to `FR-002`)
- **Primary Assertion & Oracle**: An auditor updates employee 91001's title to *"Chuyên viên vận hành"* and department to `502`. An immediate audit readback shows the updated values. However, a direct SQL query or HRE API read against base `Employee(id=91001)` proves every column matches its pre-mutation snapshot (`title = "Kỹ sư phần mềm"`, `department_id = 501`).
- **Wrong Behavior Rejected**: Any partial write, leak, or fallback write that mutates any column in the base `Employee` table.
- **Nearest Control**: Reading the same employee through an HRE API token returns `title: "Kỹ sư phần mềm"` and `department_id: 501`.
- **Domain Significance**: Validates **D00** (clean separation of concerns) and **D05** (unified endpoint routing).

#### 2. `OB-FR002-ui` (Mapped to `ER-02`)
- **Primary Assertion & Oracle**: Full end-to-end browser verification via Playwright/DevTools. An auditor changes title and department via the visible UI form. The network request sends proper payload, the UI renders immediate optimistic feedback, and a hard page refresh retains the audit values without causing duplicate form submissions or polluting the HRE frontend session.
- **Wrong Behavior Rejected**: Form submission errors, stale DOM rendering, or frontend sending duplicate PATCH/POST requests on refresh.
- **Nearest Control**: Loading the HRE Employee Management screen in a separate browser context displays the original HRE data.

---

## Scenario 5: `fr003-override-persistence` (Override Integrity & Immutability)

### Purpose
Governs the persistence lifecycle of `HraEmployeeOverride` keyed by `(branch_id, group_id, employee_id)` and enforces code immutability.

---

### Obligations

#### 1. `OB-FR003` (Mapped to `FR-003`)
- **Primary Assertion & Oracle**: Exactly one override record exists for `(branch=9101, group=101, employee=91001)` containing the submitted title and department. The same employee in Audit Group 102 (`group_id=102`) remains completely unaffected.
- **Wrong Behavior Rejected**: Cross-group pollution (Group 101 changes reflecting in Group 102) or duplicate override records created for the same tuple.
- **Nearest Control**: Querying Group 102 returns its own isolated title (e.g. *"Kiểm soát viên"*).

#### 2. `OB-FR003-atomic` (Mapped to `ER-02`, alias `OB-FR003-conflict`)
- **Primary Assertion & Oracle**: Concurrent disjoint updates (e.g., Actor A updates `phone_number`, Actor B updates `title`) merge atomically into the single override row without lost updates or 500 deadlocks. If an unhandled exception or persistence failure occurs midway, the entire transaction rolls back cleanly.
- **Wrong Behavior Rejected**: Lost updates where Actor B overwrites Actor A's field, or partial persistence where only half of the payload commits.
- **Nearest Control**: Positive sequential update test confirming clean merge without version collisions.

#### 3. `OB-FR003-identity` (Mapped to `ER-03`, alias `OB-FR003-unfiltered-code`)
- **Primary Assertion & Oracle**: 
  - **Invariant 1 (Code Immutability)**: Employee `code` is strictly immutable for shared employees in Audit (**D01**).
  - **Invariant 2 (Base Reservation)**: When creating an audit-only employee, the `code` is pre-reserved in the base `Employee` table under the unfiltered database constraint `unique_client_employee(code, branch)`. This structurally guarantees 0% collision risk between HRE and HRA codes.
- **Wrong Behavior Rejected**: An auditor attempting to re-code an existing employee, or an audit-only employee colliding with an existing HRE code.
- **Nearest Control**: An audit-only employee reservation prevents HRE from creating another employee with the same code.

#### 4. `OB-FR003-code-reset` (Mapped to `ER-03`)
- **Primary Assertion & Oracle**: Attempting to supply a modified `code`, `code: null`, or `code: ""` in an audit update payload is rejected with HTTP 400. Shared employees always inherit `code` from the base `Employee` table.
- **Wrong Behavior Rejected**: Code being wiped, nulled out, or modified in `HraEmployeeOverride`.
- **Nearest Control**: Omitting `code` from payload or passing the identical existing code succeeds without modification.

---

## Scenario 6: `fr004-supported-override-fields` (Field Support & Sanitization)

### Purpose
Validates all supported mutable scalar and complex fields in `HraEmployeeOverride` while enforcing strict boundary quarantine.

---

### Obligations

#### 1. `OB-FR004` (Mapped to `FR-004`)
- **Primary Assertion & Oracle**: All declared scalar profile fields survive persistence and readback with exact types: `title`, `phone_number`, `email`, `government_id`, `birth_date`, `rejoin_date`, `seniority`, `insurance_start_date`, and `insurance_end_date`. Omitting a field retains its existing override value.
- **Wrong Behavior Rejected**: Type corruption (e.g., date formatted as string or timezone shift) or omission causing field erasure.
- **Nearest Control**: Unrelated employee record remains unchanged in before/after snapshots.

#### 2. `OB-FR004-validation` (Mapped to `ER-04`, alias `OB-FR004-insurance`)
- **Primary Assertion & Oracle**: Validates domain constraints: `insurance_end_date >= insurance_start_date`, valid phone format, valid email regex, and foreign keys referencing valid departments in the branch. Invalid input produces HTTP 400 field errors with zero database writes. When `is_insurance=False`, insurance dates are omitted.
- **Wrong Behavior Rejected**: Committing invalid date ranges or invalid department references.
- **Nearest Control**: Valid payload with valid insurance date range passes.

#### 3. `OB-FR004-extended` (Mapped to `FR-013`, incorporates AITIMELOG-1754 Seniority)
- **Primary Assertion & Oracle**:
  - **Seniority Bug (AITIMELOG-1754)**: `seniority` is `read_only=True` on `AuditEmployeePayloadSerializer`. If the frontend posts a localized display string (e.g., `"1 tháng 10 ngày"`) or integer days, the serializer silently ignores it and preserves the stored integer.
  - **Photo Storage (D04)**: Profile photos are stored in media/S3 for Audit visual reference, but facial embedding generation via Triton is bypassed (`embedding = None`).
  - **Pregnancy (D08)**: Persisted in `HraEmployeeOverride.pregnancy` and feeds HRA projections only.
- **Wrong Behavior Rejected**: Serializer throwing 400 on localized seniority strings, or triggering Triton facial recognition pipelines for audit photo uploads.
- **Nearest Control**: Checking that base `Employee`, HRE photo, embedding, and HRE pregnancy records remain unchanged.

#### 4. `OB-FR004-pregnancy-collection` (Mapped to `FR-004`, D08)
- **Primary Assertion & Oracle**: Governs the `pregnancy` JSON structure: omission preserves prior override, `null` inherits from base, and `[]` explicitly clears audit pregnancy episodes. Validates maximum 5 episodes and nested date/start/end formats.
- **Wrong Behavior Rejected**: Exceeding 5 episodes, corrupting nested pregnancy dates, or audit updates wiping HRE maternity records.
- **Nearest Control**: HRE `Pregnancy` table and other audit groups remain completely untouched.

#### 5. `OB-FR004-media-ownership` (Mapped to `FR-004`, D04)
- **Primary Assertion & Oracle**: Photo replacement or clearing modifies only the audit group's override reference. A failed media upload retains the previous avatar without leaving orphaned files in staging.
- **Wrong Behavior Rejected**: An audit photo update replacing the employee's real photo in HRE or facial vector databases.
- **Nearest Control**: Positive check confirming HRE avatar URL remains unchanged.

---

## Scenario 7: `fr008-detail-profile-hydration` (Detail View Merging)

### Purpose
Ensures that `GET /api/v1/employees/{id}/` merges base attributes with active group overrides when accessed by an auditor, while strictly enforcing group membership.

---

### Obligations

#### 1. `OB-FR008` (Mapped to `FR-008`)
- **Primary Assertion & Oracle**: An authorized audit user requesting employee 91001 receives a hydrated envelope: `title` is *"Chuyên viên vận hành"*, and `department` is *"Phòng Vận hành"* (ID 502). Un-overridden fields fall back seamlessly to base values. The response conforms to the standard envelope.
- **Wrong Behavior Rejected**: Returning raw base values to an auditor, or failing to fall back to base for non-overridden fields.
- **Nearest Control**: The exact same endpoint called by an HRE user returns `title: "Kỹ sư phần mềm"` and `department_id: 501`.

#### 2. `OB-FR008-member` (Mapped to `ER-01`)
- **Primary Assertion & Oracle**: If employee 91005 belongs to the same branch but is **not** a member of active audit group 101, an audit request for employee 91005 returns HTTP 404 (or 403 Forbidden). It must **never** fall back to displaying the base HRE profile.
- **Wrong Behavior Rejected**: Leaking unassigned branch employees into an audit group's detail view.
- **Nearest Control**: Requesting an employee who is an active member of group 101 succeeds with HTTP 200.

---

## Scenario 8: `fr009-list-profile-hydration` (List View Hydration & Ordering)

### Purpose
Governs list retrieval, multi-attribute filtering, and pagination over merged HRA/HRE records.

---

### Obligations

#### 1. `OB-FR009` (Mapped to `FR-009`)
- **Primary Assertion & Oracle**: `GET /api/v1/employees/` returns employees belonging to the active group, hydrated with override values. Searching by new Audit title (*"Chuyên viên vận hành"*) or department `502` matches and returns employee An. Filtering by old HRE values (*"Kỹ sư phần mềm"*) excludes An in Audit, while remaining valid in HRE.
- **Wrong Behavior Rejected**: Search/filter queries executing against base DB columns instead of effective merged audit values.
- **Nearest Control**: In HRE list view, filtering by department `501` returns An.

#### 2. `OB-FR009-pagination` (Mapped to `ER-04`)
- **Primary Assertion & Oracle**: Merged filtering and deterministic ordering (`code ASC, name ASC, id ASC`) are evaluated **in the database queryset before pagination limits (`limit`/`offset`) are applied**. Page boundaries contain distinct records with no duplicates or skipped rows.
- **Wrong Behavior Rejected**: In-memory sorting after pagination (which results in missing rows or duplicates across pages), or non-deterministic ordering.
- **Nearest Control**: Querying adjacent pages (page 1 and page 2) shows continuous, non-overlapping employee IDs.

---

## Scenario 9: `fr012-department-sync-quarantine` (Department Sync Isolation)

### Purpose
Quarantines side-effects when an employee's department is changed in Audit, preventing unintended HRE background tasks while cascading shift assignments within HRA.

---

### Obligations

#### 1. `OB-FR012` (Mapped to `FR-012`)
- **Primary Assertion & Oracle**: Updating an employee's department in Audit (e.g. from 501 to 502) does **not** enqueue or dispatch the Celery background task `sync_employee_department_change`. All HRE shift assignments in `apps_shift_management` remain byte-identical to baseline.
- **Wrong Behavior Rejected**: Enqueuing HRE Celery tasks that would alter real-world operational shift schedules.
- **Nearest Control**: Verifying in HRE that employee 91001 remains assigned to department 501's production shift roster.

#### 2. `OB-FR012-hra` (Mapped to `ER-06`, D02)
- **Primary Assertion & Oracle**: Cascades the department update **strictly inside HRA**: the employee's active group shift assignment is updated to the `HraDepartmentShiftDefault` of the new department starting from the effective date (`override.start_date` if present, else today). The previous HRA shift assignment interval is closed at `D-1`. Group 102 and HRE assignments remain untouched.
- **Wrong Behavior Rejected**: Failing to update HRA shift rosters, or retaining obsolete HRA shift intervals for the new department.
- **Nearest Control**: Shift assignments in audit group 102 and HRE operational rosters remain unaltered.

#### 3. `OB-FR012-intervals` (Mapped to `FR-012`, D02)
- **Primary Assertion & Oracle**: Ensures temporal validity of shift intervals: closes previous interval at `D-1`, starts new assignment at `D`. If the new department has no default shift defined, it falls back to an explicit "no-shift" assignment without throwing an error. A subsequent HRE sync cannot overwrite this HRA assignment.
- **Wrong Behavior Rejected**: Overlapping shift assignment intervals (e.g. two active shifts on date `D`) or unhandled exceptions when department shift defaults are missing.
- **Nearest Control**: Valid interval boundaries (`end_date = D - 1 day`, `start_date = D`).

---

## Scenario 10: `fr013-recompute-quarantine` (Maternity & Attendance Recompute Quarantine)

### Purpose
Prevents Audit maternity and pregnancy updates from triggering high-cost production attendance recomputation tasks in HRE.

---

### Obligations

#### 1. `OB-FR013` (Mapped to `FR-013`, D08)
- **Primary Assertion & Oracle**: Updating pregnancy or maternity records in Audit saves strictly to `HraEmployeeOverride.pregnancy`. The HRE attendance recomputation task (`schedule_employee_pregnancy_attendance_recompute`) is **never dispatched**. HRE `Pregnancy`, `Attendance`, and production projections remain byte-identical to baseline.
- **Wrong Behavior Rejected**: Audit updates triggering Celery recompute tasks that recalculate production timekeeping or payroll.
- **Nearest Control**: An update to pregnancy via the standard HRE endpoint correctly triggers the HRE recompute Celery task (proving the test fixture detects dispatch events).

#### 2. `OB-FR013-projection` (Mapped to `ER-06`)
- **Primary Assertion & Oracle**: Downstream HRA reports, maternity summaries, and audit projection tables in Group 101 consume the active group's `pregnancy` override data under the standard maternity calculation contract. Group 102 projections remain unaffected.
- **Wrong Behavior Rejected**: Downstream audit reports using base HRE maternity data instead of the active audit group's override.
- **Nearest Control**: Downstream HRE reports continue to reflect only base HRE maternity records.

---

## Summary Matrix: Journey 2 Scenarios & Obligations

| Scenario | Obligation ID | Req ID | Evidence Surface | Key Oracle / Protected Boundary |
|---|---|---|---|---|
| **Scenario 3** (`fr001`) | `OB-FR001` | `FR-001` | API + DB | Actor context detection & override redirection |
| | `OB-FR001-scope` | `ER-01` | API + DB | Reject forged branch/group headers |
| | `OB-FR001-roles` | `ER-01` | API + DB | Mixed-role fallthrough vs. pure HRA rejection (**AITIMELOG-1755**) |
| **Scenario 4** (`fr002`) | `OB-FR002` | `FR-002` | Browser + DB | Base `Employee` remains byte-identical |
| | `OB-FR002-ui` | `ER-02` | Browser + Network | UI form save, optimistic update, hard reload convergence |
| **Scenario 5** (`fr003`) | `OB-FR003` | `FR-003` | API + DB | Isolated composite key persistence `(branch, group, emp)` |
| | `OB-FR003-atomic` | `ER-02` | API + DB | Concurrent disjoint merge & transaction rollback |
| | `OB-FR003-identity` | `ER-03` | API + DB | Invariant 1 code immutability & Invariant 2 base reservation |
| | `OB-FR003-code-reset` | `ER-03` | API + DB | Reject code modification or reset to null (400) |
| **Scenario 6** (`fr004`) | `OB-FR004` | `FR-004` | API + DB | Supported scalar round-trip & omitted field preservation |
| | `OB-FR004-validation` | `ER-04` | API + DB | Insurance date validation (`end >= start`) & FK check |
| | `OB-FR004-extended` | `FR-013` | API + DB | Seniority read-only (**AITIMELOG-1754**), photo S3/no-Triton |
| | `OB-FR004-pregnancy-collection`| `FR-004` | API + DB | Max 5 pregnancy episodes, `null` inherit, `[]` clear |
| | `OB-FR004-media-ownership` | `FR-004` | API + DB | Group avatar ownership, orphan staging cleanup |
| **Scenario 7** (`fr008`) | `OB-FR008` | `FR-008` | Browser + DB | Detail view hydration with group overrides |
| | `OB-FR008-member` | `ER-01` | Browser + Network | Same-branch nonmember returns 404/403, never HRE fallback |
| **Scenario 8** (`fr009`) | `OB-FR009` | `FR-009` | Browser + DB | List view search & filter on merged audit values |
| | `OB-FR009-pagination` | `ER-04` | Browser + DB | Deterministic sort & filter before pagination limits |
| **Scenario 9** (`fr012`) | `OB-FR012` | `FR-012` | API + Worker + DB | Suppress HRE `sync_employee_department_change` Celery task |
| | `OB-FR012-hra` | `ER-06` | API + Worker + DB | Cascade to `HraDepartmentShiftDefault` within HRA (**D02**) |
| | `OB-FR012-intervals` | `FR-012` | API + DB | Non-overlapping intervals (close `D-1`, start `D`) |
| **Scenario 10** (`fr013`)| `OB-FR013` | `FR-013` | API + Worker + DB | Suppress HRE `schedule_employee_pregnancy_attendance_recompute` |
| | `OB-FR013-projection` | `ER-06` | API + DB | HRA reports use group pregnancy override |

