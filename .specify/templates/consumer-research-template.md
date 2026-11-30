# Consumer Research: [FEATURE NAME]

**Feature Directory**: `specs/[###-feature-name]`
**Date**: [DATE]
**Status**: Phase 0 Active Research

## 1. Mutated / Created Entity Attributes

Inventory all entity fields, models, or configurations that this feature introduces, mutates, or overrides:

| Model / Entity | Field / Attribute | Mutation Type (New / Edit / Override / Delete) | Storage Location (Table / Column) |
|---|---|---|---|
| e.g. `HraEmployeeOverride` | `name` | Override | `audit_hraemployeeoverride.name` |
| e.g. `PaidLeaveType` | `is_deductible` | New Flag | `short_leave_paidleavetype.is_deductible` |

---

## 2. Consumer Surface & Interactive Control Inventory

For EVERY surface (UI page, modal, report, API, export) that displays, queries, or consumes the entities above, inventory the exact controls and backend queries. Do NOT stop at the primary edit modal or backend API.

| Surface ID | Surface Name | Frontend Route & Component | Backend View & Query Path | Bound Fields | Interactive User Controls (Search, Filter, Picker, Sort, Action) | Identified Gap / Obligation |
|---|---|---|---|---|---|---|
| **C01** | Employee List | `/employee/`<br/>`components/employees/EmployeeTable.tsx` | `EmployeeListView`<br/>`Employee.objects.filter(...)` | `name`, `code`, `department` | 1. **Search Input**: `v-model="searchQuery"` (searches name/code)<br/>2. **Dept Filter**: dropdown filter<br/>3. **Column Sort**: name/code sort | **Gap**: DB query filters base table `Employee.name`. Must `Coalesce` with `HraEmployeeOverride` so search matches overridden names. |
| **C02** | Employee Picker Modal | `/employee-group/`<br/>`components/group/EmployeePickerModal.tsx` | `EmployeePickerView` | `name`, `code` | 1. **Picker Autocomplete**: dropdown search | Autocomplete must search and display overridden names in Audit mode. |
| **C03** | Aggregation Export | `/reports/`<br/>`components/reports/ReportTable.tsx` | `ReportEmployeeAggregationDownloadView` | `department`, `name` | 1. **Export Button**: triggers background Celery task | Downstream Excel export must render overridden department instead of base HRE department. |

### Consumer Surface Checklists (Must evaluate all 6 categories):
- [ ] **1. Discovery & Query Surfaces**: List pages, search inputs, filter dropdowns, sortable headers, pagination.
- [ ] **2. Selection & Picker Surfaces**: Modals, dropdown pickers in other features where this entity can be selected.
- [ ] **3. Mutation & Readback Surfaces**: Create/Edit modals, form inputs, save buttons, reopen to verify persisted state.
- [ ] **4. Calculation & Processing Pipelines**: Attendance recomputation, ingestion, bonus calculation, status determination.
- [ ] **5. Reports & Artifact Exports**: On-screen summary tables, Celery-backed Excel/CSV exports, templates, email delivery.
- [ ] **6. Audit & Supervision Surfaces**: Audit diff logs, rollcall dashboard, poller endpoints.

---

## 3. Transformation Boundaries & Data Flow

Trace the entity facts across every boundary from raw input to final delivered artifact:
1. **Raw Source / Trigger**: [e.g. User edits name in modal / HTTP PUT request / CSV upload]
2. **Storage / DB Layer**: [e.g. Saved in `HraEmployeeOverride` table, scoped by tenant and active audit group]
3. **Queue / Task Serialization (if async)**: [e.g. Celery task reads ORM, serializes payload]
4. **Worker Execution / Projection**: [e.g. Celery worker aggregates employee hours into `AttendanceReportProjection`]
5. **Final Output / Artifact Delivery**: [e.g. Frontend renders table row / Excel file generated and parsed]

---

## 4. Invariants & Negative Controls

Derive explicit failure and isolation scenarios for this feature:

- **Tenant / Actor Isolation (Anti-IDOR)**:
  - Endpoints with task/resource IDs: [e.g. `GET /api/v1/tasks/{task_id}/status/`]
  - Validation rule: Must verify requesting user belongs to the same tenant/client as the task owner. Return HTTP 403/404 if mismatched.
- **Temporal Isolation**:
  - Boundary facts: [e.g. `rejoin_date`, future maternity leave, future resignation]
  - Validation rule: Future lifecycle facts must NOT leak into or alter historical calculation windows.
- **Cascade & Reset Semantics**:
  - Relational resets: [e.g. Setting `department_id` to null/reset]
  - Validation rule: Must restore default fallback cascade; must NOT leave entity in orphan or no-shift state.
- **Transport & Boundary Fuzzing**:
  - Malformed inputs: [e.g. Missing `X-Revision-Hash`, non-integer header, blank string]
  - Validation rule: Must return exact HTTP 400 Bad Request, never unhandled HTTP 500.
