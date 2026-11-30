# Implementation Plan: Audit Employee Update HRE Isolation

**Branch/Spec**: `specs/005-audit-employee-update` · **Date**: 2026-09-07 · **Status**: Implemented in part; source and verification status are reconciled in [implementation-status.md](implementation-status.md). Decisions D01–D10 confirmed & accepted by user on 2026-09-07

## 1. System Shape and Architectural Boundaries

This feature guarantees strict data isolation between HRE (operational attendance engine) and HRA (labor compliance audit).

```
                      ┌────────────────────────────────────────┐
                      │             HTTP REQUEST               │
                      └───────────────────┬────────────────────┘
                                          │
                        _should_apply_hra_scope(user)?
                                   /             \
                             [YES]                [NO]
                              /                     \
                             ▼                       ▼
                ┌─────────────────────────┐  ┌─────────────────────────┐
                │   AUDIT CONTEXT (HRA)   │  │    HRE CONTEXT (HRE)    │
                ├─────────────────────────┤  ├─────────────────────────┤
                │ - Intercept mutations   │  │ - Direct model_update   │
                │ - Write to Override     │  │ - Save to Employee      │
                │ - Suppress Kafka/Cam    │  │ - Dispatch Kafka event  │
                │ - Filter Active Group   │  │ - Trigger HRE Recompute │
                │ - Hydrate from Override │  │ - Read base Employee    │
                └─────────────────────────┘  └─────────────────────────┘
```

---

## 2. Technical Approach Comparison Depth (4 Options Evaluated)

To ensure rigorous analysis, four architectural approaches were evaluated:

| Factor | Approach 1: Complete Shadow Table (`AuditEmployee`) | Approach 2: Dual Columns on `Employee` (`hra_*`) | Approach 3: JSONB Overrides in `AuditEmployeeGroupMember` | Approach 4 (Chosen): Normalized `HraEmployeeOverride` + `is_audit_only` |
|---|---|---|---|---|
| **Data Duplication** | High (100% clone of all fields) | Low (sparse columns) | Very Low (sparse JSON) | Very Low (sparse normalized rows) |
| **HRE Schema Cleanliness** | High (clean split) | Very Poor (pollutes core model with 15+ HRA columns) | High (isolated to audit member) | High (isolated to `apps.audit`, 1 flag on Employee) |
| **FK & Constraint Integrity** | Poor (breaks FK to `Employee` across HRA) | Fair (DB columns) | Poor (no FK validation on JSON keys) | Excellent (relational FKs to `Department`, `Employee`, `Group`) |
| **Multi-Group Isolation** | Difficult (requires group clone) | Impossible (single HRA state) | Good (group-scoped) | Excellent (`UniqueConstraint` on branch+group+employee) |
| **Query & Index Performance** | Good for pure audit reads | Good | Poor (JSON extraction in WHERE/ORDER BY) | High (B-tree composite indexes) |
| **Side-effect Quarantine** | High | Low (easily leaks in save()) | High | High (centralized service gate) |

### 2.1 Rejection Rationales
- **Approach 1 Rejection**: Cloning the entire `Employee` table breaks existing foreign keys (`HraShiftAssignment.employee_id`, `HraEntryProjection.employee_id`, `AuditReportItem.employee_id`) which all reference `branch_management.Employee`. Synchronizing updates to un-overridden fields becomes an error-prone distributed data challenge.
- **Approach 2 Rejection**: Polluting the core `Employee` model with audit-specific fields (`hra_name`, `hra_title`, `hra_department`, etc.) severely couples HRE domain with Audit compliance. Furthermore, it cannot support historical audit groups or multiple active audit configurations per branch over time.
- **Approach 3 Rejection**: Storing overrides in a JSONB blob (`overrides = JSONField()`) prevents database-level foreign key enforcement (e.g. validating that an overridden `department_id` actually belongs to the employee's branch), degrades indexing for sorting/filtering by overridden fields, and complicates reporting joins.

### 2.2 Positives Captured from Alternatives
- *From Approach 1*: Complete logical isolation so HRE queries never see or load audit-specific values.
- *From Approach 2*: Retaining the primary `Employee.id` as the unifying identifier across both domains.
- *From Approach 3*: Explicit scoping by `(branch, group)` ensuring group switches never leak data between distinct audit campaigns.

### 2.3 Known Limitations of Chosen Approach
- Read operations in Audit context require an outer join or prefetched resolver layer (`resolve_audit_employee_profile`) to merge base `Employee` fields with `HraEmployeeOverride`.
- Bulk operations from file in Audit mode must have dedicated parsing tasks that write to `HraEmployeeOverride` instead of standard `model_update`.

---

## 3. Cascading Complexity & Forcing Functions Analysis

- **F1: SHIFT_BOUNDARY & DEPARTMENT CASCADE**: If an auditor changes an employee's department in Audit, the employee's HRE shift assignment must NOT change. In HRA, D02 applies: cascade directly to `HraDepartmentShiftDefault` for the new department starting from `start_date` or branch-local `today`, closing prior assignment at D-1. No per-employee override preservation. Operational HRE assignments remain untouched.
- **F2: CAMERA KAFKA SUPPRESSION**: In HRE, `employee_update` and `employee_create` dispatch messages to Kafka topic `location_{branch_id}` to update facial recognition weights on physical gate cameras. Audit mutations MUST suppress this dispatch unconditionally.
- **F3: PREGNANCY & RECOMPUTE ISOLATION**: Modifying employee profile fields or pregnancy in Audit must never trigger `schedule_employee_pregnancy_attendance_recompute` or invalidate HRE attendance day projections. Audit pregnancy is tracked in `HraEmployeeOverride` for HRA projections only.
- **F4: GROUP SWITCH ISOLATION**: When a branch deactivates Group A and activates Group B, Employee NV001's overrides under Group A remain intact in database storage. In-flight tasks complete in captured `group_id` per D07.

---

## 4. Detailed Component Changes

### 4.1 Data Layer (`apps/audit/models.py`, `apps/branch_management/models.py`)
- In `apps/branch_management/models.py`:
  - Add `is_audit_only = models.BooleanField(default=False, db_index=True)` to `Employee`.
  - Make `Employee.embedding` nullable: `VectorField(dimensions=512, null=True, blank=True)` (D04).
  - Retain `unique_client_employee` as an UNFILTERED constraint on `(code, branch)` to guarantee Base Reservation for audit-only employees (D01 Invariant 2).
- In `apps/audit/models.py`:
  - Create `HraEmployeeOverride` with fields: `branch`, `group`, `employee`, `name`, `phone_number`, `gender`, `birth_date`, `start_date`, `rejoin_date`, `seniority`, `title`, `contract_type`, `status`, `using_insurance`, `insurance_start_date`, `insurance_end_date`, `department`, `email`, `government_id`, `photo`, `pregnancy`, `source` (omits `code` per D01 Invariant 1).
  - Add `UniqueConstraint(fields=["branch", "group", "employee"])`.
  - Add indexes: `idx_hra_emp_ovr_lookup`, `idx_hra_emp_ovr_dept`.

### 4.2 Service Layer (`apps/branch_management/services/employees.py`, `apps/audit/services.py`)
- In `employee_update`:
  - Detect Audit actor via `_should_apply_hra_scope(request_user)`. Per amended D09 (AITIMELOG-1755 / AL-AUDIT-DUALROLE-01), mixed-role/superuser actors without an audit context fall through to the HRE path; only pure HRA actors without context are rejected.
  - If `True`:
    - Retrieve active `AuditEmployeeGroup` for branch. If none, raise `ValidationError("Chưa có nhóm nhân viên đánh giá nào đang hoạt động trong chi nhánh.")`.
    - Upsert `HraEmployeeOverride` with provided `validated_data`.
    - Do NOT call `model_update` on base `Employee`.
    - Do NOT dispatch `kafka_send_update_message_task`.
    - Do NOT call `sync_employee_department_change` on HRE.
    - If department changed, apply D02 cascade: update `HraShiftAssignment` to `HraDepartmentShiftDefault` for the new department from effective date (`start_date` or `today`), closing old assignment at D-1.
    - Return hydrated employee representation.
- In `employee_create`:
  - If `_should_apply_hra_scope(request_user)`:
    - Retrieve active `AuditEmployeeGroup`.
    - Create `Employee` with `is_audit_only=True` and `embedding=None`.
    - Add to `AuditEmployeeGroupMember`.
    - Create `HraEmployeeOverride`.
    - Do NOT dispatch Kafka message to camera devices.
    - Return created employee.
- In `employee_delete`:
  - If `_should_apply_hra_scope(request_user)`:
    - Update `HraEmployeeOverride.status = "Đã nghỉ việc"` (D03).
    - Do NOT delete or soft-delete base `Employee`.
- In `employee_list`:
  - If HRE actor: filter `employees.filter(is_audit_only=False)`.
  - If Audit actor: filter to active group members (`apply_active_hra_scope_to_employee_queryset`) and annotate/prefetch `HraEmployeeOverride`.
- In `employee_detail`:
  - If Audit actor: resolve and merge `HraEmployeeOverride` over base `Employee`.

### 4.3 Export Layer (`apps/branch_management/services/employees.py` - `employee_list_export`)
- When generating Excel "Danh sách CBNV" (`Danh sách CBNV_ddmmyyyy.xlsx`):
  - In Audit context, fetch hydrated employee dictionaries (Audit Override > Base Employee).
  - Write overridden Name, Code, Department (CODE), Title, Contract Type, Start Date into workbook cells.
  - Populate columns M–P: M birth date, N government ID, O email, P phone number for both HRE and Audit contexts (D08).

---

## 5. Concurrency, Locking & State Machine

- **Concurrency**: Mutations are atomic and serialize on a stable membership/parent row (or equivalent database reservation), including first override creation. Locking an absent override is insufficient. Preserve omitted fields and test two disjoint writers; return 409 for stale same-field writes and reject all stale profile revisions; merge fresh dirty fields under implementation-contract §7.
- **Idempotency**: Repeated updates with the same payload produce identical override rows without side effects.
- **Fail-Safe**: If any validation fails, transaction rolls back; no partial override is persisted.

---

## 6. Risk Selection and Profile Coverage

- **Browser Mutation**: Edit employee form, Save, Readback in Audit vs HRE contexts.
- **API Boundary**: POST update/PATCH detail `/api/v1/branch-management/employees/{id}/`, POST `/api/v1/branch-management/employees/`, GET `/api/v1/branch-management/employees/`, GET `/api/v1/branch-management/employees/{id}/`.
- **Authorization Profile**: Tenant (`client_id`), Branch (`branch_id`), and Role (`GROUP_HRA` vs `GROUP_HRE`/`GROUP_HRM`).
- **Side-Effect Quarantine Profile**: Kafka camera topic emission rate = 0; HRE Celery recompute tasks = 0.
- **Artifact/Export Profile**: Parsed Excel cells match Audit overrides for Audit user, and match base HRE for HRE user.


## 7. Required implementation order and handoff

1. Decisions D01–D10 are resolved and confirmed by user acceptance (2026-09-07).
   Current route/field/consumer inventory and knowledge digests are frozen.
2. Bind fail-first assertions from enforcement-ledger.json before corresponding
   product edits. Draft status and evaluator=null must not be mistaken for a test.
3. Solve Employee.embedding nullability (D04) and code namespace compatibility (D01)
   in migrations. Generate migration names from actual graph.
4. Implement scalar resolution/validation, status override (D03), and atomic persistence,
   then every v1/v2/partner/bulk entrypoint and operational reader exclusion. Never rely
   solely on the employee list flag filter to protect hardware/worker reads.
5. Implement actual frontend save/create/upload/readback and context reset;
   inventory forms and API clients in the paired frontend checkout.
6. Trace every independent report/picker/history/writer, bind its own exact
   obligation, and implement approved HRA downstream effects.
7. Execute the layered/mutant/cleanup gate in acceptance-contract.md. No
   admission until exact requirement/oracle/variant/evidence sets reconcile.

The 12 consumer / 8 journey / 17 scenario structure is retained. The 59 obligations
share setup and observers; exhaustive field/role/race permutations belong at
cheaper layers, not additional browser journeys. Runtime budgets and baseline
measurement are defined once in acceptance-contract.md §7.


## Answer-review refinements (2026-09-08)

[implementation-contract.md](implementation-contract.md) defines the concrete typed transport, pregnancy collection, photo ownership, status lifecycle, ranged shift cascade, concurrent-write policy and durable worker recovery. These refinements supersede older “pin/choose before implementation” wording. D01 keeps the unfiltered base code constraint and removes code from overrides. Accepted fields cannot be substituted with safe denial. Runtime bindings and exact consumer proof remain implementation deliverables.
