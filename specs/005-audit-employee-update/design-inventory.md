> Review qualification (2026-09-07): this earlier inventory contains proposed behavior, not demonstrated implementation. Current contracts/interfaces.md and acceptance-contract.md supersede conflicting route/field/success assumptions. Current source confirms inline detail/edit/create on /employees/; runtime visual evidence remains an implementation gate.

# Visual and UI Surface Inventory: Audit Employee Update

Scope: Web frontend surfaces in HRE vs HRA modes for Employee management.

| ID | Surface / Route | Observed Control | Linked Obligation | Interaction / State Semantics |
|---|---|---|---|---|
| **V01** | `/employees/` (HRE mode) | Employee Table Roster | US3, C01 | Lists only authentic HRE employees (`is_audit_only=False`). Shows operational code, department, title. |
| **V02** | `/employees/` (Audit mode) | Audit Employee Table Roster | US3, C01 | Lists only active Audit Group members. Columns render overridden values (`HraEmployeeOverride`). |
| **V03** | `/employees/` inline detail (HRE mode) | Employee Detail Screen | US3, C02 | Renders authentic operational employee record. Blocks audit-only IDs with 404 error page. |
| **V04** | `/employees/` inline detail (Audit mode) | Audit Employee Detail Screen | US3, C02 | Renders merged Audit profile. Indicates overridden fields with subtle badge or visual clue. |
| **V05** | `/employees/` inline edit (Audit mode) | Edit Employee Form | US1, C03 | Editable fields: Họ tên, Bộ phận, Chức vụ, Loại hợp đồng, Ngày gia nhập, Giới tính, Bảo hiểm. "Lưu" updates `HraEmployeeOverride`. |
| **V06** | `/employees/` inline create (Audit mode) | Add Employee Modal/Page | US2, C04 | Creates audit-only employee record. Automatically associates with active Audit Group. Suppresses camera sync. |
| **V07** | `/employees/` "Tải danh sách nhân viên" | Export Button | US4, C07 | Downloads `Danh sách CBNV_ddmmyyyy.xlsx`. In Audit mode, uses Audit profile; in HRE mode, uses HRE base. |
| **V08** | `/employees/` "Thêm mới/Cập nhật danh sách" | Excel Upload Modal | US1, C05/C06 | In Audit mode, bulk create/update file upload routes to audit-quarantined background task. |
| **V09** | `/employee-group/` | Audit Group Management | US1, C01 | Deactivating Group A and activating Group B switches the active override scope. |
| **V10** | Camera / Edge Device status | Physical Camera Dashboard | US5, C09 | Shows zero updates triggered by audit modifications. |

Code is creation-only and readonly on Audit edits. Complete fields: implementation-contract §2. Source: src/pages/employees/index.tsx → components/employees/list/index.tsx → detail-inline in the sibling frontend. Historical modal components are not the active binding.
