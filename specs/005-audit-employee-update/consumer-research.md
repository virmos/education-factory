> Review qualification (2026-09-07): this earlier inventory contains proposed behavior, not demonstrated implementation. Current contracts/interfaces.md and acceptance-contract.md supersede conflicting route/field/success assumptions. Frontend routes/controls have not yet been fully source-verified; exact visual bindings remain blocked.

# Consumer Research: Audit Employee Update HRE Isolation

**Date**: 2026-09-07 · **Status**: Observed dirty-tree codebase analysis

## 1. Exact Surfaces and Readback Families

| Consumer | Current Implementation | New Obligation / Gap Identified |
|---|---|---|
| **C01: Employee List** | `apps/branch_management/views/employees.py`: `EmployeeListView` -> `employee_list` | In HRE mode, must filter out `is_audit_only=True`. In Audit mode (`_should_apply_hra_scope == True`), must filter to active group members and hydrate from `HraEmployeeOverride`. |
| **C02: Employee Detail** | `EmployeeDetailView` -> `employee_detail` | Currently loads `Employee` without checking audit overrides. In Audit mode, must load `HraEmployeeOverride` and merge onto base `Employee`. In HRE mode, must raise 404 for `is_audit_only=True` employees. |
| **C03: Employee Single Update** | `EmployeeUpdateView` -> `employee_update` | Currently mutates `Employee` directly using `model_update` and dispatches `kafka_send_update_message_task.delay(f"location_{branch_id}", ...)`. In Audit mode, must intercept, write to `HraEmployeeOverride`, skip `model_update`, and skip Kafka push. |
| **C04: Employee Single Create** | `EmployeeCreateView` -> `employee_create` | Currently creates `Employee` and dispatches Kafka `add` message to edge cameras. In Audit mode, must set `is_audit_only=True`, auto-add to active audit group, create initial override, and skip Kafka push. |
| **C05: Employee Bulk Update from File** | `EmployeeUpdateFromFileView` -> `employee_update_from_file_task` | In Audit mode, must write updates to `HraEmployeeOverride` instead of base `Employee`. |
| **C06: Employee Bulk Create from File** | `EmployeeCreateFromFileView` -> `employee_create_from_file_task` | In Audit mode, must set `is_audit_only=True` on created employees and skip camera Kafka broadcast. |
| **C07: Employee List Export** | `EmployeeListExportView` -> `employee_list_export` | In Audit mode, must serialize overridden employee attributes into the Excel cells. In HRE mode, must export base `Employee` data. |
| **C08: Downstream Audit Reports & Projections** | `apps/audit/views/report_items.py`, `apps/audit/views/hra_entries.py`, `apps/audit/hra_read_model.py` | Must resolve employee names, codes, and departments using the active group's `HraEmployeeOverride`. |
| **C09: Edge Camera Hardware Integration** | `kafka_send_update_message_task.delay(f"location_{branch_id}", ...)` | Must receive exactly 0 messages when updates/creates originate from an Audit account. |

---

## 2. Critical Source-Code Findings

1. **`_should_apply_hra_scope(request_user)` in `apps/audit/services.py:69`**:
   - Returns `True` when `is_hra_authorized_user(request_user) and not request_user.is_superuser`.
   - Used by `shift_list`, `shift_detail`, `department_list`, `employee_list` to toggle HRA-specific logic.
   - This is current behavior, not authority for mixed-role execution context; resolve D09 before selecting routing.
2. **`kafka_send_update_message_task` in `apps/branch_management/services/employees.py:616, 693, 703`**:
   - Dispatches facial recognition embeddings and employee metadata directly to the camera gateway topic.
   - Calling this during an audit run causes physical security cameras at factory turnstiles to update employee names/embeddings based on compliance-simulated data.
3. **`sync_employee_department_change` in `apps/branch_management/services/employees.py:670`**:
   - Reassigns shifts and recomputes operational attendance when department changes in HRE.
   - In Audit mode, changing department must NOT trigger this operational pipeline. Its HRA assignment result must follow D02 after approval.
4. **`_handle_pregnancies` in `apps/branch_management/services/employees.py:675`**:
   - Triggers `schedule_employee_pregnancy_attendance_recompute`.
   - Audit employee updates must not invalidate HRE attendance records.

---

## 3. Overlapping Feature Packs

- **`hra-audit-group`**: Direct overlap on active group membership, scope, and downstream HRA reporting.
- **`group-rule-isolation`**: Direct overlap on group-switching semantics and multi-group isolation.
- **`report-export`**: Overlap on Excel generation (`Danh sách CBNV_ddmmyyyy.xlsx`).
- **`factory-scoped-authorization`**: Overlap on user permissions and branch scoping.
