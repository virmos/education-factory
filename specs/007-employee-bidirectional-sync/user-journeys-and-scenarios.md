# User Journeys and Scenarios: Employee Bidirectional Synchronization (Feature 007)

**Feature**: `007-employee-bidirectional-sync`  
**Status**: Normative Specification Document  
**Related Documents**: [spec.md](spec.md), [plan.md](plan.md), [data-model.md](data-model.md), [contracts/interfaces.md](contracts/interfaces.md), [enforcement-ledger.json](enforcement-ledger.json)

---

## 1. Executive Summary & Core Rules

Feature 007 establishes **symmetrical bidirectional synchronization** for operational employee data between **HRE** (Human Resource Enterprise - core operations) and **HRA** (Human Resource Audit - compliance/audit groups BSCI/SMETA/WRAP), while strictly protecting domain-specific boundaries:

1. **Shared Facts Synchronize Symmetrically**: Fields like `code`, `name`, `department`, `photo`, `title`, `phone_number`, `gender`, `birth_date`, `contract_type`, `insurance`, and `pregnancy` propagate identically across HRE and all linked HRA profiles, regardless of whether edited in HRE or HRA.
2. **`start_date` is Domain-Local**: HRE and every audit group retain independent start dates ("Ngày gia nhập công ty"). Sửa ngày ở một nơi không làm thay đổi ngày ở nơi khác. Seniority and leave entitlements calculate from the local date.
3. **Stable Identity Across Renames**: Employee code changes preserve the immutable `Employee.id` (PK). All historical attendance, overtime, logs, and memberships remain intact.
4. **Kafka Camera AI Parity**: Every creation, rename, profile edit, photo upload, and resignation emits identical Kafka events to `location_{branch_id}` for Camera AI edge devices, regardless of whether originating in HRE or HRA.
5. **No Whole-Branch Locks**: Concurrency relies on row-level locks sorted deterministically (`Employee` by `id ASC`, then `HraEmployeeProfile` by `group_id, id ASC`), optimistic revisions (`X-Employee-Revision`), and row-atomic bulk imports (~15ms per row transaction).

---

## 2. Master Journey Map

The 17 user scenarios (`S01`–`S17`) and technical edge scenarios (`R1`–`R3`) are grouped into **5 Primary User Journeys**:

```mermaid
flowchart LR
  J1[Journey 1: Shared Fields & Local Dates] --> S14[S01-S04]
  J2[Journey 2: Stable-ID Rename] --> S57[S05-S07]
  J3[Journey 3: Creation & Lifecycle] --> S810[S08-S10]
  J4[Journey 4: Concurrency & Recovery] --> S1114[S11-S14, R1-R3]
  J5[Journey 5: Consumers & Side-Effects] --> S1517[S15-S17, C01-C15]
```

| Journey | Theme | Scenarios | Primary Invariants |
|---|---|---|---|
| **Journey 1** | Shared Profile Mutations & Start Date Isolation | `S01`, `S02`, `S03`, `S04` | Shared fields fan out to all profiles; `start_date` never crosses domain boundaries. |
| **Journey 2** | Stable-ID Employee Code Rename | `S05`, `S06`, `S07` | PK unchanged; branch uniqueness enforced; Camera AI notified; file renames safe. |
| **Journey 3** | Creation, Resignation & Membership Boundaries | `S08`, `S09`, `S10` | HRE creation does not auto-join HRA; HRA creation joins creating group only; HRA delete button disabled; resignation propagates; remove-from-group is membership-only. |
| **Journey 4** | Concurrency, Idempotency & Crash Recovery | `S11`, `S12`, `S13`, `S14`, `R1`–`R3` | Deterministic row locks; optimistic 409 conflict checks; row-atomic imports; durable receipts replay identically. |
| **Journey 5** | Downstream Consumers, Shift Cascades & Camera AI | `S15`, `S16`, `S17`, `C01`–`C15` | Department changes cascade to domain shift defaults; HRA reports derive from HRA start date; Kafka Camera AI events have 100% payload parity. |

---

## 3. Detailed Journey & Scenario Breakdown

### Journey 1: Shared Profile Mutations & Start Date Isolation

#### Scenario S01: Shared Field Update Originating from HRE
* **Actor & Context**: HR Manager in HRE operational view.
* **Target Employee**: Nguyễn Văn An (ID `7001`, Code `NV001`). Belongs to HRA Group A (BSCI, Group ID `71`) and Group B (SMETA, Group ID `72`).
* **Pre-conditions**:
  * HRE: `name="Nguyễn Văn An"`, `title="Nhân viên"`, `start_date="2024-01-15"`
  * Group A Profile: `title="Nhân viên"`, `start_date="2024-07-01"`
  * Group B Profile: `title="Nhân viên"`, `start_date="2024-09-01"`
* **Action**: User updates title to `"Trưởng ca"` and phone to `"0901234567"` via `POST /api/v1/branch-management/employees/7001/update/`.
* **System Execution**:
  1. `EmployeeMutationCoordinator` identifies `source="hre"`, `audit_context=None`.
  2. Acquires row lock on Employee `7001`, then row locks on HRA profiles `(71, 7001)` and `(72, 7001)`.
  3. Updates `Employee.title="Trưởng ca"`, increments `Employee.mutation_revision` (e.g. `12` $\rightarrow$ `13`).
  4. Fans out `title="Trưởng ca"` and `phone="0901234567"` to Group A and Group B profiles.
  5. Sets `profile.shared_revision=13` on both profiles.
* **Expected Outcome**:
  * HRE, Group A, and Group B all show title `"Trưởng ca"`.
  * Group A `start_date` remains `"2024-07-01"`. Group B `start_date` remains `"2024-09-01"`. HRE `start_date` remains `"2024-01-15"`.
* **Negative Control**: Editing an unrelated employee leaves An's data untouched.

#### Scenario S02: Shared Field Update Originating from HRA
* **Actor & Context**: Auditor in HRA Group A (Group ID `71`, header `X-Audit-Group-Id: 71`).
* **Target Employee**: Nguyễn Văn An (ID `7001`).
* **Action**: User updates title to `"Tổ phó"` and email to `"an.nguyen@company.com"` via HRA modal.
* **System Execution**:
  1. `EmployeeMutationCoordinator` identifies `source="hra"`, `source_group_id=71`.
  2. Locks Employee `7001` then profiles in ascending order.
  3. Updates `Employee.title="Tổ phó"` and `Employee.email="an.nguyen@company.com"`. Increments `mutation_revision`.
  4. Fans out new title and email to Group A and Group B profiles.
* **Expected Outcome**:
  * All 3 representations (HRE, Group A, Group B) show `"Tổ phó"` and `"an.nguyen@company.com"`.
  * Start dates remain completely untouched across all 3 representations.
* **Negative Control**: An actor without valid HRA group permissions is rejected with `403 Forbidden`.

#### Scenario S03: `start_date` Update in HRE
* **Actor & Context**: HRE Administrator.
* **Target Employee**: Nguyễn Văn An (ID `7001`).
* **Action**: User modifies `start_date` in HRE from `"2024-01-15"` to `"2024-02-01"`.
* **System Execution**:
  1. Coordinator detects `patch` contains only `start_date`, with `source="hre"`.
  2. Updates `Employee.start_date = "2024-02-01"`.
  3. Increments `Employee.mutation_revision`.
  4. Does NOT modify any `HraEmployeeProfile.start_date`.
* **Expected Outcome**:
  * HRE `start_date` becomes `"2024-02-01"`.
  * Group A `start_date` stays `"2024-07-01"`. Group B `start_date` stays `"2024-09-01"`.

#### Scenario S04: `start_date` Update in HRA Group A
* **Actor & Context**: Auditor in HRA Group A (`X-Audit-Group-Id: 71`).
* **Target Employee**: Nguyễn Văn An (ID `7001`).
* **Action**: User modifies `start_date` in Group A to `"2024-06-01"`.
* **System Execution**:
  1. Coordinator detects `source="hra"`, `source_group_id=71`.
  2. Locates target profile `(group_id=71, employee_id=7001)`.
  3. Updates only this profile's `start_date = "2024-06-01"`, increments `local_revision`.
  4. Does NOT modify `Employee.start_date` or Group B's `HraEmployeeProfile.start_date`.
* **Expected Outcome**:
  * Group A `start_date` is now `"2024-06-01"`.
  * HRE `start_date` remains `"2024-01-15"`. Group B `start_date` remains `"2024-09-01"`.
  * Seniority and annual leave in Group A audit reports recalculate using `"2024-06-01"`.

---

### Journey 2: Stable-ID Employee Code Rename

#### Scenario S05: Successful Code Rename in HRA
* **Actor & Context**: Authorized HRA Auditor in Group A (`X-Audit-Group-Id: 71`).
* **Target Employee**: Nguyễn Văn An (ID `7001`, Code `NV001`).
* **Action**: User changes employee code from `NV001` to `NV007`.
* **System Execution**:
  1. Coordinator validates `NV007` does not exist in branch (including active and deleted employees).
  2. Updates `Employee.code = "NV007"`.
  3. Updates `code = "NV007"` across Group A and Group B `HraEmployeeProfile` rows.
  4. Enqueues Kafka intent to `location_{branch_id}` carrying `{"type_message": "update", "employee_id": 7001, "employee_name": "Nguyễn Văn An", "embedding": [...], "old_code": "NV001", "new_code": "NV007"}`.
  5. All FK relationships (Attendance, Overtime, Leave, Group Memberships) remain bound to immutable PK `7001`.
* **Expected Outcome**:
  * Live search for `NV001` returns 0 results; search for `NV007` returns An.
  * Historical reports, punches, and logs prior to rename still correctly associate with An (via `employee_id=7001`).
  * Camera AI edge devices receive Kafka update message and update edge face database.

#### Scenario S06: Code Collision Rejection (Active or Soft-Deleted)
* **Actor & Context**: HRE or HRA User.
* **Target Employee**: Nguyễn Văn An (ID `7001`).
* **Action**: User attempts to rename An to `NV002` (which belongs to Trần Thị Bình, ID `7002`), or `NV099` (a previously resigned/soft-deleted employee).
* **System Execution**:
  1. System executes unfiltered uniqueness check: `Employee.objects.filter(branch_id=branch_id, code=new_code).exclude(id=7001).exists()`.
  2. Detects collision.
* **Expected Outcome**:
  * Aborts transaction immediately with HTTP `400 Bad Request`:
    `{"code": ["Mã nhân viên đã tồn tại trong hệ thống"]}`.
  * Zero database changes, zero revision increments, zero Kafka events.

#### Scenario S07: Code Rename via Excel File Import
* **Actor & Context**: HR Administrator importing employee update workbook.
* **Action**: Uploads Excel file where Row 1 specifies `id=7001` and new code `NV007`.
* **System Execution**:
  1. Import worker resolves target by stable `id=7001` (not mutable code).
  2. Processes Row 1 in its own transaction (~15ms).
  3. Renames `NV001` $\rightarrow$ `NV007` across HRE and all profiles.
* **Expected Outcome**:
  * Subsequent rows in the same workbook or dependent lookups resolve An under `7001` without duplicate creation.

---

### Journey 3: Creation, Resignation & Membership Boundaries

#### Scenario S08: Employee Creation in HRE
* **Actor & Context**: HRE Officer creating a new recruit.
* **Action**: Submits creation form with code `NV088`, name `"Lê Văn C"`, photo, `start_date="2026-10-01"`.
* **System Execution**:
  1. Creates operational `Employee` record in `branch_management_employee`.
  2. Generates Triton face embedding vector from photo.
  3. Enqueues Kafka message to `location_{branch_id}`: `{"type_message": "create", "employee_id": 7088, "employee_name": "Lê Văn C", "embedding": [...]}`.
  4. **Does NOT create any record** in `AuditEmployeeGroupMember` or `HraEmployeeProfile`.
* **Expected Outcome**:
  * Lê Văn C is visible in HRE employee lists and available for attendance punch.
  * Lê Văn C is **invisible** in all HRA audit groups until explicitly added by an auditor.

#### Scenario S09: Employee Creation in HRA
* **Actor & Context**: HRA Auditor in Group A (`X-Audit-Group-Id: 71`).
* **Action**: Creates new recruit `NV089`, name `"Phạm Thị D"`, in Group A.
* **System Execution**:
  1. Creates operational `Employee` in `branch_management_employee` with `is_audit_only=False`.
  2. Automatically enrolls employee into Group A: creates `AuditEmployeeGroupMember(group_id=71, employee_id=7089)`.
  3. Materializes `HraEmployeeProfile(group_id=71, employee_id=7089)` with Group A's supplied `start_date`.
  4. Enqueues Kafka message `{"type_message": "create", ...}` to `location_{branch_id}`.
  5. **Does NOT enroll** into Group B (`72`).
* **Expected Outcome**:
  * Phạm Thị D is immediately visible in HRE lists and Group A.
  * Phạm Thị D is NOT a member of Group B.

#### Scenario S10: Resignation vs Removal from Group
* **Case 1: "Nghỉ việc" (Resignation) in either HRE or HRA**:
  * Action: User sets status to "Đã nghỉ việc" or triggers Resignation action.
  * Execution:
    - Sets `Employee.deleted_at = timezone.now()`.
    - Updates `status = "Đã nghỉ việc"` across all linked `HraEmployeeProfile` rows.
    - Preserves historical attendance, start dates, and memberships.
    - Dispatches Kafka delete event to `location_{branch_id}`:
      `{"type_message": "delete", "employee_id": 7001}` so Camera AI removes face recognition for this person.
* **Case 2: "Loại khỏi nhóm" (Remove from Group) in HRA**:
  * Action: Auditor in Group A clicks "Loại khỏi nhóm" for An.
  * Execution:
    - Deletes only `AuditEmployeeGroupMember(group_id=71, employee_id=7001)`.
    - `Employee` in HRE remains active and untouched.
    - Group B membership remains active and untouched.
    - Camera AI continues to recognize An (zero Kafka delete events).
* **Case 3: Hard Delete in HRA**:
  * The "Xóa" button in the HRA web frontend is permanently **disabled**. Calling hard-delete routes directly is forbidden for HRA context.

---

### Journey 4: Concurrency, Idempotency & Crash Recovery

#### Scenario S11: Concurrent Edits on the Same Employee (Optimistic Conflict)
* **Setup**:
  * Employee `7001` is at `mutation_revision=12`.
  * User 1 (HRE) and User 2 (HRA) both open An's detail screen simultaneously. Both browsers hold `X-Employee-Revision: 12`.
* **Timeline**:
  * `T0`: User 1 clicks Save (updates phone). Request reaches coordinator.
  * `T1`: User 1 acquires row lock on `Employee(7001)`. Checks `12 == 12` $\rightarrow$ OK.
  * `T2`: User 2 clicks Save (updates title). Request reaches coordinator.
  * `T3`: User 2 attempts `select_for_update()` on `Employee(7001)`. PostgreSQL blocks User 2 waiting for User 1's transaction.
  * `T4`: User 1 commits. `Employee.mutation_revision` becomes `13`. User 1's row lock is released.
  * `T5`: User 2 unblocks. Coordinator inspects `employee.mutation_revision` (now `13`) against User 2's expected `12`.
  * `T6`: Revision mismatch detected! User 2's transaction aborts immediately.
* **Expected Outcome**:
  * User 1 receives `204 No Content`.
  * User 2 receives `HTTP 409 Conflict`: `{"employee_revision": "Employee data has changed. Refresh and retry."}`.
  * Zero dirty writes or silent overwrites. User 2 refreshes and sees User 1's phone before re-submitting title.

#### Scenario S12: High-Volume Bulk Import Concurrency (Row-Atomic Processing)
* **Setup**: Admin uploads a 500-row Excel import file.
* **Architecture Rule**: Whole-branch locking is rejected. The import does NOT hold a lock on `Branch`.
* **Execution**:
  * Worker processes each row in a separate discrete transaction (~10–15ms per row).
  * For Row $K$:
    1. Locks `Employee(id_K)` and linked profiles.
    2. Applies patch, creates `EmployeeMutationReceipt`, commits.
    3. Releases row lock immediately.
* **Expected Outcome**:
  * While the 500-row file is being processed over 15–25 seconds, another HR user editing an unrelated employee in the same factory experiences **zero delay or blocking**.

#### Scenario S13: Idempotent Replay & Network Retry
* **Setup**: Client sends `PATCH /api/v1/.../7001/` with header `Idempotency-Key: op-abc-123`.
* **Execution**:
  1. Transaction 1 applies patch, increments revision $12 \rightarrow 13$, writes `EmployeeMutationReceipt(operation_key="op-abc-123", payload_digest="hash1")`, and commits.
  2. Network drops before client receives response.
  3. Client/Axios retries the exact same request with `Idempotency-Key: op-abc-123`.
  4. Coordinator queries `EmployeeMutationReceipt` at Step 3 $\rightarrow$ finds matching receipt with identical `payload_digest`.
  5. **Coordinator exits early**: skips DB writes, does not increment revision (remains `13`), does not re-emit Kafka events. Returns stored response.
* **Expected Outcome**: Client receives HTTP 200/204 success. System state is identical to single execution.

#### Scenario S14: Idempotency Key Conflict (Reused Key, Altered Payload)
* **Setup**: Client uses `Idempotency-Key: op-abc-123` (previously used to change phone) to send a request changing salary or department.
* **Execution**: Coordinator finds receipt with same key, but `digest != receipt.payload_digest`.
* **Expected Outcome**: Immediately returns `HTTP 409 Conflict`: `idempotency_conflict` ("Request key already used with different data").

---

### Journey 5: Downstream Consumers, Shift Cascades & Camera AI

#### Scenario S15: Department Change Cascades to Domain Default Shifts
* **Setup**: An belongs to HRE Department "Kỹ thuật" (Shift: "Hành chính 8h") and HRA Group A (where Department "Kỹ thuật" has default audit shift "Ca 1").
* **Action**: User changes An's department to "Sản xuất" in HRE.
* **System Execution**:
  1. Coordinator updates `Employee.department_id = San_Xuat`.
  2. Fans out new department to Group A and Group B profiles.
  3. Executes domain-specific shift assignments:
     - **HRE shift cascade**: Assigns An to HRE "Sản xuất" default shift.
     - **HRA shift cascade**: Queries `HraDepartmentShiftDefault` for `(group_id=71, department="Sản xuất")` and assigns An to that audit group's default shift.
* **Expected Outcome**: Both domains reflect the new department while automatically inheriting their respective domain-configured shift defaults.

#### Scenario S16: Seniority & Leave Calculations in HRA vs HRE Reports
* **Setup**:
  * An in HRE: `start_date = "2020-01-01"` (Seniority = 4+ years, Annual leave quota = 14 days).
  * An in HRA Group A: `start_date = "2023-01-01"` (Seniority = 1+ year, Annual leave quota = 12 days).
* **Execution**:
  * HR exports annual leave report from HRE module $\rightarrow$ derives seniority from `Employee.start_date` (`2020-01-01`).
  * Auditor exports annual leave report from HRA module $\rightarrow$ derives seniority from `HraEmployeeProfile.start_date` (`2023-01-01`).
* **Expected Outcome**: Consumer reports in each domain are 100% faithful to their own local start date contract; no cross-contamination.

#### Scenario S17: Camera AI Edge Device Synchronization Parity
* **Action**: Any creation, name/code rename, photo re-upload, or resignation occurring in either HRE or HRA.
* **Execution**:
  * The transactional outbox records `EmployeeMutationIntent`.
  * The outbox dispatcher publishes to Kafka topic `location_{branch_id}` with exact schema:
    ```json
    {
      "type_message": "update",
      "employee_id": 7001,
      "employee_name": "Nguyễn Văn An",
      "embedding": [0.0123, -0.0456, ...],
      "old_code": "NV001",
      "new_code": "NV007"
    }
    ```
* **Expected Outcome**:
  * Camera AI edge devices update their local facial recognition sqlite/faiss indexes.
  * Workers recognize employees at factory gates under their new code/face immediately.

---

## 4. Requirement to Scenario & Consumer Traceability Matrix

| Scenario | Primary Requirement | Supporting Requirements | Consumers Covered | Negative Controls |
|---|---|---|---|---|
| **S01** | `FR-001` | `FR-007`, `D-004` | `C01`, `C02`, `C03` | Unrelated employee unchanged; omitted fields preserved |
| **S02** | `FR-001` | `FR-002`, `D-004` | `C01`, `C02`, `C07` | Unauthorized HRA actor rejected (403) |
| **S03** | `FR-003` | `D-002` | `C02`, `C04`, `C08` | HRA profiles retain independent start dates |
| **S04** | `FR-003` | `D-002`, `FR-009` | `C02`, `C05`, `C11` | HRE and other HRA groups retain independent start dates |
| **S05** | `FR-004` | `D-006`, `FR-012` | `C01`, `C02`, `C13` | Old code search returns empty; PK references survive |
| **S06** | `FR-004` | `ER-001`, `D-006` | `C01`, `C02` | Active and soft-deleted code collisions fail atomically (400) |
| **S07** | `FR-008` | `FR-004`, `D-006` | `C02`, `C10` | Unrelated workbook row unchanged |
| **S08** | `FR-005` | `D-003`, `FR-012` | `C01`, `C02`, `C13` | Employee absent from HRA groups |
| **S09** | `FR-005` | `D-003`, `FR-012` | `C01`, `C02`, `C07`, `C13` | Employee absent from sibling HRA groups |
| **S10** | `FR-006` | `FR-012`, `D-002` | `C01`, `C02`, `C13` | HRA remove-from-group preserves HRE & Camera AI enrollment |
| **S11** | `ER-001` | `NFR-001`, `NFR-004` | `C01`, `C02` | Second concurrent writer gets 409, zero partial writes |
| **S12** | `ER-001` | `NFR-001`, `D-005` | `C02`, `C10` | Concurrent single edit succeeds without branch lock wait |
| **S13** | `ER-002` | `ER-004`, `D-009` | `C01`, `C02`, `C10` | Replayed request returns original result with 0 extra writes |
| **S14** | `ER-002` | `D-009` | `C01`, `C02` | Same key with altered payload conflicts (409) |
| **S15** | `FR-010` | `D-008` | `C02`, `C09`, `C12` | Historical attendance & shift logs remain immutable |
| **S16** | `FR-009` | `FR-003`, `NFR-003` | `C04`, `C05`, `C11`, `C15` | HRE seniority distinct from HRA seniority |
| **S17** | `FR-012` | `D-001`, `NFR-005` | `C13` | Photo failure leaves zero orphaned vectors |

---

## 5. Verification & Acceptance Guidance

For any test or live verification to certify this feature pack as `PASS`:
1. **Automated Evaluator Suite**: Run all test evaluators covering S01–S17:
   ```bash
   python3.12 -m pytest -v \
     apps/audit/tests/services/test_employee_bidirectional_sync.py \
     apps/audit/tests/services/test_employee_sync_concurrency.py \
     apps/audit/tests/services/test_employee_mutation_outbox.py
   ```
2. **Spec Linter Verification**:
   ```bash
   python3.12 scripts/lint_spec.py --spec specs/007-employee-bidirectional-sync --stage pre-tasks
   ```
3. **Browser E2E Proof**: Every UI path must gather evidence demonstrating form entry, network request/response, store updates, and correct visual rendering without page refresh.

