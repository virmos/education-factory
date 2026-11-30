> Review qualification (2026-09-07): this earlier inventory contains proposed behavior, not demonstrated implementation. Current contracts/interfaces.md and acceptance-contract.md supersede conflicting route/field/success assumptions. Frontend routes/controls have not yet been fully source-verified; exact visual bindings remain blocked.

# Research Findings: Audit Employee Update HRE Isolation

**Date**: 2026-09-07 · **Status**: Completed

## 1. Domain & Architecture Invariants

1. **HRE vs HRA Boundary (`docs/memory/feature-requirements.md`)**:
   - Primary data flow is strictly `HRE -> HRA`.
   - HRA must NEVER write back to HRE tables or trigger HRE operational side effects.
   - HRA operations are scoped per active `AuditEmployeeGroup`. Exactly one group can be active per branch at any given time.
2. **Current Implementation Gap**:
   - `employee_update` (`apps/branch_management/services/employees.py`) currently executes `model_update(instance=employee, ...)` directly on `branch_management_employee` regardless of caller role.
   - Furthermore, `employee_update` triggers `kafka_send_update_message_task.delay(f"location_{branch_id}", ...)` to sync facial recognition embeddings to physical camera hardware at the factory gates.
   - For an audit account, this pollutes operational employee records and disrupts edge cameras.
3. **Selected Architectural Resolution**:
   - Quarantine audit mutations into a new `HraEmployeeOverride` table scoped by `(branch_id, group_id, employee_id)`.
   - Add an `is_audit_only` boolean flag to `Employee` so net-new audit employees are excluded from HRE queries and edge camera sync.
   - Intercept `employee_update` and `employee_create` when `_should_apply_hra_scope(request_user)` is `True`.

## 2. Alternatives & Conflicts Evaluated

- **Conflict**: Should audit employees be in a completely separate table or share the `Employee` model?
  - Resolving: Sharing `Employee` with `is_audit_only=True` preserves existing foreign key relations (`AuditEmployeeGroupMember`, `HraShiftAssignment`, `HraEntryProjection`) while completely filtering them out from HRE using query scoping.
- **Side Effect Resolution**:
  - `kafka_send_update_message_task` must be strictly conditional:
    `if not is_audit_context and not employee.is_audit_only:`
  - `sync_employee_department_change` must be skipped in audit context.
