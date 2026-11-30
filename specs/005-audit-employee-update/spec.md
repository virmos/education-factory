# Feature Specification: Cập nhật thông tin nhân viên ở tài khoản audit nhưng không ảnh hưởng đến thông tin nhân viên ở tài khoản HRE

**Feature directory**: `specs/005-audit-employee-update` · **Created**: 2026-09-07 · **Status**: Confirmed Draft; decisions D01–D10 confirmed & accepted by user on 2026-09-07.
**Input**: User request: "Cập nhật thông tin nhân viên ở tài khoản audit nhưng không ảnh hưởng đến thông tin nhân viên ở tài khoản HRE; xử lý tính năng thêm mới nhân viên ở tài khoản HRA/audit." Spec Kit and Reasonix feature-pack preparation before implementation.

Nguyễn Văn An (fixture employee 91001, code NV001) thuộc Chi nhánh Hà Nội (branch 9101, client 901), Phòng Kỹ thuật (department 501), có chức danh "Kỹ sư phần mềm", loại hợp đồng "Có thời hạn", ngày gia nhập 2024-01-15. Trong Nhóm đánh giá hoạt động (Audit Employee Group 101), kiểm toán viên (tài khoản Audit, role `GROUP_HRA`) mở hồ sơ NV001 và cập nhật chức danh thành "Chuyên viên vận hành", bộ phận sang Phòng Vận hành (502), loại hợp đồng sang "Vô thời hạn", ngày gia nhập sang 2024-06-01. Khi tài khoản Audit xem danh sách/chi tiết hoặc xuất báo cáo kiểm toán, thông tin hiển thị là các giá trị đã sửa. Ngược lại, người dùng HRE (tài khoản HRE/HRM) truy cập hồ sơ NV001 vẫn thấy nguyên vẹn chức danh "Kỹ sư phần mềm", Phòng Kỹ thuật, "Có thời hạn", ngày gia nhập 2024-01-15. Thiết bị camera tại cổng nhà máy nhận 0 sự kiện Kafka.

Trần Thị Bình (fixture employee 91002, code NV002) có thông tin thai sản trong HRE. Kiểm toán viên sửa ngày sinh và chức vụ trong Audit nhưng không sửa thai sản; dữ liệu thai sản HRE và lịch công recompute HRE giữ nguyên, trong khi HRA Entry Projection và Audit Report sử dụng hồ sơ hỗn hợp đúng luật ưu tiên (Audit Override > HRE Base).

Lê Văn Cường (fixture employee 91003, code NV003) được thêm mới trực tiếp bởi tài khoản Audit. NV003 chỉ xuất hiện trong phạm vi Nhóm đánh giá Audit của chi nhánh 9101, tuyệt đối không xuất hiện trong danh sách nhân viên HRE, không phát sinh lệnh đồng bộ nhận diện khuôn mặt qua Kafka tới camera cổng, và không tham gia tính công vận hành thực tế.

---

## User Scenarios & Testing

### User Story 1 — Cập nhật thông tin nhân viên trong tài khoản Audit (Priority: P1)

Kiểm toán viên (tài khoản thuộc vai trò `GROUP_HRA` / có thẩm quyền HRA) mở màn hình Quản lý nhân viên trong ngữ cảnh Audit, chọn một nhân viên đã có từ HRE trong nhóm đánh giá đang hoạt động (ví dụ Nguyễn Văn An - NV001), chỉnh sửa các trường thông tin (Họ tên, Bộ phận, Chức vụ, Loại hợp đồng, Ngày gia nhập, Giới tính, Bảo hiểm) và bấm "Lưu thay đổi".

**Why this priority**: Đây là năng lực cốt lõi của tính năng: cho phép điều chỉnh số liệu hồ sơ nhân sự phục vụ thanh tra/đánh giá mà không làm sai lệch hồ sơ thực tế của doanh nghiệp.

**Independent test**:
1. Đăng nhập tài khoản Audit, mở chi tiết nhân viên NV001, cập nhật Title thành "Chuyên viên vận hành", Department thành Department 502, Contract Type thành "Vô thời hạn". Lưu qua POST update (204 không body) hoặc PATCH detail (200 wrapped result), rồi đọc lại; xem contracts/interfaces.md.
2. Đọc lại từ tài khoản Audit: `GET /api/v1/branch-management/employees/91001/` trả về Title "Chuyên viên vận hành", Department 502.
3. Đăng nhập tài khoản HRE (`Canbothienson` / role `GROUP_HRE` hoặc `GROUP_HRM`), gọi `GET /api/v1/branch-management/employees/91001/`: Title vẫn là "Kỹ sư phần mềm", Department vẫn là Department 501.
4. Kiểm tra hàng đợi Kafka thiết bị: không có message nào gửi tới topic `location_9101` cho sự kiện cập nhật này.

**Acceptance criteria**:
- Bản ghi gốc `Employee` trong bảng `branch_management_employee` không bị thay đổi bởi mutation từ tài khoản Audit.
- Thông tin chỉnh sửa được lưu vào thực thể ghi đè của Audit (`HraEmployeeOverride`) gắn với `(branch_id, group_id, employee_id)`.
- Tài khoản Audit đọc ra dữ liệu đã ghi đè; tài khoản HRE đọc ra dữ liệu gốc.
- Hủy thao tác sửa hoặc validation thất bại không lưu dữ liệu rác.
- Chi nhánh khác (Branch 9102) và Tenant khác (Client 902) hoàn toàn độc lập, không bị ảnh hưởng.

---

### User Story 2 — Thêm mới nhân viên trong tài khoản Audit độc lập HRE (Priority: P1)

Kiểm toán viên cần bổ sung một nhân sự mẫu vào nhóm đánh giá để hoàn thiện danh sách kiểm toán. Kiểm toán viên bấm "Thêm mới" trên giao diện Quản lý nhân viên khi đang đăng nhập tài khoản Audit, nhập đầy đủ thông tin của Lê Văn Cường (NV003) và xác nhận tạo.

**Why this priority**: Ngăn ngừa lỗ hổng rò rỉ nhân viên giả lập/kiểm toán vào cơ sở dữ liệu vận hành và hệ thống điểm danh camera thực tế.

**Independent test**:
1. Tài khoản Audit gửi request tạo nhân viên mới NV003 tại Branch 9101.
2. Kiểm tra tài khoản Audit: NV003 xuất hiện trong danh sách nhân viên Audit (`GET /api/v1/branch-management/employees/`) và là thành viên của Active Audit Group.
3. Kiểm tra tài khoản HRE: NV003 KHÔNG xuất hiện trong danh sách nhân viên HRE; gọi `GET /api/v1/branch-management/employees/{nv003_id}/` bằng tài khoản HRE trả về HTTP 404.
4. Kiểm tra Kafka broker: không phát sinh message `type_message="add"` tới camera edge device.

**Acceptance criteria**:
- Nhân viên tạo từ tài khoản Audit được đánh dấu phạm vi `is_audit_only=True` (hoặc phân vùng độc lập thuộc Audit Group).
- Tài khoản HRE bị chặn hoàn toàn truy cập (cả list, search, filter, export, recompute) đối với nhân viên audit-only.
- Tự động gắn nhân viên mới vào `AuditEmployeeGroupMember` của nhóm đánh giá đang hoạt động trong chi nhánh.
- Không gửi message Kafka tới thiết bị camera nhận diện.

---

### User Story 3 — Xem danh sách và chi tiết nhân sự phân tách theo vai trò (Priority: P1)

Người dùng ở từng vai trò truy cập danh sách nhân viên (`/employees/`) và khung chi tiết nhân viên ngay trên `/employees/`:
- Tài khoản HRE: Nhìn thấy toàn bộ nhân viên HRE của chi nhánh với dữ liệu gốc, không thấy nhân viên audit-only, không thấy giá trị ghi đè.
- Tài khoản Audit: Chỉ nhìn thấy nhân viên thuộc Nhóm đánh giá đang hoạt động (`AuditEmployeeGroup.is_active=True`), với các trường đã được hydrate bằng giá trị ghi đè của Audit (nếu có); nhân viên không bị ghi đè thì hiển thị giá trị fallback từ HRE.

**Independent test**:
1. Chuẩn bị 3 nhân viên: An (NV001 - HRE có ghi đè Audit), Bình (NV002 - HRE không ghi đè), Cường (NV003 - Audit-only).
2. HRE List trả về: An (dữ liệu gốc), Bình (dữ liệu gốc). Tổng count = 2. Cường không có trong kết quả.
3. HRA List trả về: An (dữ liệu ghi đè), Bình (dữ liệu gốc), Cường (dữ liệu audit). Tổng count = 3.

**Acceptance criteria**:
- Tốc độ truy vấn ổn định, hỗ trợ tìm kiếm theo tên, mã nhân viên, lọc bộ phận, loại hợp đồng trên tập dữ liệu đã phân vùng.
- Phân trang nhất quán: `code ASC, name ASC, id ASC`.

---

### User Story 4 — Xuất file danh sách nhân viên và báo cáo Audit (Priority: P2)

Người quản trị thực hiện tải file Excel "Danh sách CBNV" (`GET /api/v1/branch-management/employees/export/`) hoặc xuất báo cáo chấm công kiểm toán (`/api/v1/audit/report-items/config/download/`):
- Khi tải từ tài khoản Audit: file Excel thể hiện chính xác họ tên, mã nhân viên, bộ phận, chức vụ, loại hợp đồng, ngày gia nhập đã được ghi đè bởi Audit.
- Khi tải từ tài khoản HRE: file Excel thể hiện dữ liệu nguyên bản từ HRE.

**Independent test**:
1. Kích hoạt export danh sách CBNV từ tài khoản Audit: tải file, parse các ô của NV001 -> kiểm tra cột Chức vụ là "Chuyên viên vận hành", Mã bộ phận là "OPS01".
2. Kích hoạt export danh sách CBNV từ tài khoản HRE: tải file, parse các ô của NV001 -> kiểm tra cột Chức vụ là "Kỹ sư phần mềm", Mã bộ phận là "TECH01".

**Acceptance criteria**:
- Cả hai file Excel được sinh ra độc lập, parse ô chính xác theo đúng quyền của tài khoản gọi export.
- Các báo cáo downstream HRA (`AuditReportItem`, `HraEntryProjection`) tự động phản ánh thông tin nhân viên Audit.

---

### User Story 5 — Ngăn chặn phát tán sự kiện Kafka và recompute vận hành HRE (Priority: P1)

Mọi thao tác thay đổi thông tin nhân sự trong tài khoản Audit (sửa thông tin cá nhân, sửa bộ phận, cập nhật ảnh thẻ, xóa nhân viên khỏi nhóm) không bao giờ được phép:
1. Gửi message Kafka tới camera nhận diện khuôn mặt (`kafka_send_update_message_task`).
2. Kích hoạt tái tính toán công (`schedule_employee_pregnancy_attendance_recompute` hoặc recompute pipeline của HRE).
3. Làm thay đổi phân ca làm việc vận hành HRE (`sync_employee_assignments` / `sync_employee_department_change`).

**Independent test**:
1. Đặt mock/spy trên `kafka_send_update_message_task.delay` và `sync_employee_department_change`.
2. Thực hiện cập nhật bộ phận và ảnh thẻ cho NV001 từ tài khoản Audit.
3. Assert: không có cuộc gọi nào tới `kafka_send_update_message_task.delay` và không có recompute HRE nào được xếp hàng.

---

## Edge Cases

| Tình huống | Hợp đồng kỳ vọng | Trạng thái kiểm chứng |
|---|---|---|
| **E01: Sửa nhân viên khi chi nhánh chưa có Active Audit Group** | Từ chối thao tác với lỗi 400 Bad Request: "Chưa có nhóm nhân viên đánh giá nào đang hoạt động trong chi nhánh." | Cần kiểm tra unit & integration test |
| **E02: Chuyển Active Group sang nhóm khác (Group Switch)** | Ghi đè của nhóm cũ vẫn lưu trữ độc lập; nhóm mới kích hoạt sẽ áp dụng ghi đè của nhóm mới (hoặc fallback HRE nếu nhóm mới chưa ghi đè). | Cần kiểm tra group-switch isolation |
| **E03: HRE cập nhật thông tin nhân viên sau khi Audit đã ghi đè** | Trường nào Audit đã ghi đè (`is not None`) thì Audit tiếp tục giữ giá trị Audit; trường nào Audit để trống/chưa ghi đè thì tự động nhận giá trị mới cập nhật từ HRE. | Nguyên lý 3-way merge rõ ràng |
| **E04: Audit xóa ghi đè (Reset to HRE)** | Reset nguyên tử các trường hỗ trợ về null; giữ bản ghi, membership và lịch sử. Nhân viên Audit-only trở về giá trị khởi tạo. | Cần API / action hỗ trợ |
| **E05: Nhân viên HRE bị xóa mềm (`is_deleted=True`)** | Tuân thủ chính sách tồn tại: nếu nhân viên đã vào nhóm Audit trước khi xóa, Audit vẫn giữ lịch sử cho các kỳ báo cáo quá khứ theo `docs/harness/audit-report-group.md`. | Kiểm tra deleted-member window |
| **E06: Trùng mã nhân viên (Employee Code Collision)** | Mã nhân viên tạo mới trong Audit không được trùng với mã nhân viên khác trong cùng Audit Group; việc trùng với mã HRE của chi nhánh khác vẫn được cô lập theo tenant/branch. | Validate unique constraint |
| **E07: Upload danh sách cập nhật từ file (Bulk Update) ở tài khoản Audit** | File Excel tải lên ở tài khoản Audit chỉ ghi nhận vào tầng ghi đè Audit, tuyệt đối không gọi `model_update` lên bảng HRE. | Quarantined bulk task |
| **E08: Thay đổi bộ phận trong Audit không làm đổi HRE Shift Assignment** | Trong HRE, nhân viên giữ nguyên ca làm việc mặc định theo bộ phận cũ; trong HRA, áp dụng D02: tự động gán ca mặc định của bộ phận mới (`HraDepartmentShiftDefault`) bắt đầu từ ngày hiệu lực (`start_date` hoặc `today`); đóng phân ca cũ tại D-1; không bảo lưu ca thủ công riêng lẻ (ca Audit quản lý theo 1 bộ phận = 1 ca mặc định). | Cô lập phân ca HRA/HRE |

---

## Requirements

### Functional Requirements

- **FR-001**: Hệ thống phân biệt ngữ cảnh thực thi theo actor matrix (D09, sửa đổi bởi AITIMELOG-1755 / AL-AUDIT-DUALROLE-01): tài khoản hỗn hợp (`GROUP_HRA` + `GROUP_HRE`/`GROUP_HRM`) được phép thực hiện cập nhật HRE khi không có audit header (guard trả về `None`, đi theo HRE path); tài khoản thuần HRA (không có quyền ghi HRE) khi không có audit context bị từ chối với `ValidationError({"audit_context": "X-Audit-Group-Id and X-Audit-Context-Revision are required."})`; khi có `X-Audit-Group-Id` + revision hợp lệ thì áp dụng Audit override path; superuser được miễn. Tài khoản Audit hoạt động độc lập với tài khoản HRE.
- **FR-002**: Khi tài khoản Audit thực hiện cập nhật nhân viên (`employee_update`), hệ thống không cập nhật trực tiếp vào model `Employee` gốc.
- **FR-003**: Hệ thống lưu trữ các trường cập nhật của Audit vào bảng ghi đè `HraEmployeeOverride` liên kết với `(branch, group, employee)`.
- **FR-004**: Hỗ trợ ghi đè các trường: `name` (Họ và tên), `phone_number` (Số điện thoại), `gender` (Giới tính), `birth_date` (Ngày sinh), `start_date` (Ngày gia nhập), `rejoin_date` (Ngày quay lại làm việc), `title` (Chức vụ), `contract_type` (Loại hợp đồng), `status` (Trạng thái, bao gồm "Đã nghỉ việc" theo D03), `using_insurance` (Tham gia bảo hiểm), `insurance_start_date` (Ngày bắt đầu bảo hiểm), `insurance_end_date` (Ngày hết hạn bảo hiểm), `department` (Bộ phận), `pregnancy` (danh sách thai sản theo D08), `email`, `government_id`, `photo` (ảnh riêng của nhóm Audit). Trường `seniority` (Thâm niên) là computed/read-only: lưu số ngày tích lũy dạng số nguyên, hiển thị dạng bản địa hóa, và không thể ghi qua Audit REST payload (giá trị gửi lên bị bỏ qua, không có trong `validated_data`). Trường `code` (Mã nhân viên) là bất biến (Read-Only) trong Audit đối với nhân viên dùng chung HRE (theo D01 Invariant 1); không hỗ trợ ghi đè mã nhân viên đã có.
- **FR-005**: Cho phép ghi đè từng phần (partial override): key không cung cấp giữ nguyên ghi đè hiện có; key null xóa ghi đè trường đó để kế thừa HRE. Không có ghi đè thì kế thừa HRE. `false`, `0` và chuỗi rỗng hợp lệ là giá trị tường minh, không dùng truthiness để fallback. Xem acceptance-contract.md §3.
- **FR-006**: Khi tài khoản Audit thêm mới nhân viên (`employee_create`), bản ghi được lưu vào model `Employee` gốc với cờ `is_audit_only=True` và tự động gắn vào nhóm đánh giá đang hoạt động (`AuditEmployeeGroupMember`). Mã nhân viên được bảo lưu và bảo vệ trực tiếp bởi ràng buộc toàn vẹn `unique_client_employee` không lọc (unfiltered) trên bảng `Employee` (theo D01 Invariant 2 Base Reservation), loại trừ khả năng HRE cấp trùng mã này sau này. Hỗ trợ quy ước tiền tố tùy chọn (như `AUD-xxxx`).
- **FR-007**: Bản ghi có `is_audit_only=True` bị ẩn hoàn toàn khỏi mọi truy vấn của tài khoản HRE (list, detail, search, filter, export, recompute).
- **FR-008**: Khi tài khoản Audit xem chi tiết nhân viên (`employee_detail`), hệ thống trả về thông tin đã hợp nhất (Audit Override đè lên HRE Base).
- **FR-009**: Khi tài khoản Audit xem danh sách nhân viên (`employee_list`), danh sách chỉ bao gồm nhân viên thuộc Active Audit Group, hiển thị thông tin đã hợp nhất.
- **FR-010**: Khi tài khoản Audit xuất danh sách nhân viên (Excel Export), file sinh ra chứa các cột thông tin đã được hợp nhất từ tầng Audit Override, bao gồm đầy đủ dữ liệu các cột M–P (Ngày sinh, CCCD, Email, SĐT theo D08).
- **FR-011**: Khi tài khoản Audit cập nhật thông tin nhân viên hoặc tạo nhân viên mới, hệ thống KHÔNG kích hoạt task gửi message Kafka tới camera (`kafka_send_update_message_task`).
- **FR-012**: Khi tài khoản Audit cập nhật bộ phận của nhân viên, hệ thống KHÔNG gọi `sync_employee_department_change` của HRE.
- **FR-013**: Khi tài khoản Audit cập nhật thông tin thai sản, hệ thống KHÔNG kích hoạt `schedule_employee_pregnancy_attendance_recompute` trên dữ liệu chấm công HRE.
- **FR-014**: Khi chuyển đổi Active Audit Group (Deactivate nhóm cũ, Activate nhóm mới), các ghi đè của nhóm cũ được bảo lưu an toàn và hệ thống chuyển sang áp dụng ghi đè của nhóm mới.
- **FR-015**: Thao tác tạo/sửa nhân viên từ file Excel (Bulk Create / Bulk Update from File) trong ngữ cảnh Audit phải tuân thủ đúng quy tắc cách ly, chỉ ảnh hưởng dữ liệu Audit, xử lý từng dòng với báo cáo lỗi chi tiết theo D10. Mỗi dòng kết quả mang `error_line` (= row_number), `error_field`, `error_code`, `code_value` cùng message bản địa hóa dạng `Cột '<column>' ... ở dòng <n>`; các mã lỗi: `employee_code_blank`, `employee_code_duplicate`, `employee_row_invalid`. Envelope tổng hợp có `summary{success,fail,unprocessed}`.
- **FR-016**: Các workbook báo cáo HRA là consumer độc lập của hồ sơ hiệu lực Audit: HRA generic (`POST /api/v1/audit/report-items/download/`), HRA config (`POST .../config/download/`) và HRA tabular (`POST .../tabular-report/download/`). Mỗi workbook dùng `name`/`code`/`title`/`gender`/`department`/`start_date`/`status` hiệu lực và render cột `Chuyên cần Tháng X`. Tier chuyên cần trong ngữ cảnh Audit dùng tập ngày nghỉ thứ Bảy/Chủ nhật giải từ `ReportRuleGroup.is_saturday_leave`/`is_sunday_leave` theo nhân viên/ngày (`AL-ATT-BONUS-03`), không dùng `Branch.dayoffs_of_week`; HRE tiếp tục dùng `Branch.dayoffs_of_week`. Một workbook HRA không được thay thế bằng CBNV-list export hay bằng workbook HRE.

### Derived Engineering Requirements

- **ER-01 (Tenant & Branch Authorization Gate)**: Mọi thao tác đọc/ghi phải kiểm tra quyền `client_id`, `branch_id` và vai trò `GROUP_HRA` trước khi thực hiện. Người dùng HRA không thể truy cập hoặc ghi đè nhân viên của chi nhánh khác.
- **ER-02 (Atomic Mutation & Read-After-Write Consistency)**: Thao tác tạo/sửa ghi đè Audit phải nằm trong `transaction.atomic()`, đọc lại trực tiếp từ primary database (`using("default")`), không dựa vào cache stale.
- **ER-03 (Unique Constraint & Data Integrity - Base Reservation)**: Mỗi nhân viên chỉ có tối đa 1 bản ghi `HraEmployeeOverride` trong một `(branch, group)`, đảm bảo `UniqueConstraint(fields=["branch", "group", "employee"])`. Do `code` không được phép ghi đè trên nhân viên dùng chung, `HraEmployeeOverride` không có trường `code`. Ràng buộc `unique_client_employee` trên bảng `Employee` được GIỮ NGUYÊN dạng UNFILTERED `UniqueConstraint(fields=["code", "branch"])` (Base Reservation theo D01 Invariant 2), bảo đảm mọi mã nhân viên trong toàn chi nhánh là duy nhất tuyệt đối ở cấp độ cơ sở dữ liệu (ràng buộc DB từ chối mã trùng; API trả lỗi trường code an toàn).
- **ER-04 (Fallback & Pure Projection Resolver)**: Xây dựng hàm resolver chuyên biệt `resolve_audit_employee_profile(employee, group_id)` thực hiện merge thuần túy trong memory hoặc subquery tối ưu, không biến đổi bản ghi DB gốc.
- **ER-05 (Side-Effect Quarantine)**: Toàn bộ side-effect đối ngoại (Kafka message, edge device sync, Triton face embeddings, public webhooks) phải được bọc trong guard kiểm tra ngữ cảnh Audit để triệt để dập tắt khi là Audit actor. `Employee.embedding` được cấu hình `null=True` theo D04.
- **ER-06 (Downstream HRA Reporting Convergence)**: Các báo cáo `AuditReportItem`, `HraEntryProjection`, `AuditReportContainer` phải hội tụ trên cùng một nguồn định danh nhân sự đã qua resolver của Audit.
- **ER-07 (Audit-Only Employee Deletion & Resigned Status)**: Thao tác "Xóa nhân viên" trong ngữ cảnh Audit cập nhật trạng thái `status = "Đã nghỉ việc"` trong `HraEmployeeOverride` (theo D03), tuyệt đối không xóa mềm hoặc thay đổi bản ghi gốc `Employee` của HRE.
- **ER-08 (Negative Controls Isolation)**: Chi nhánh anh em và Tenant khác phải có test kiểm chứng độc lập: dữ liệu ở Branch A thay đổi không làm suy suyển Branch B.
- **ER-09 (HRA Workbook Consumer Parity)**: Ba workbook HRA (generic/config/tabular) phải được đánh giá như ba consumer độc lập, mỗi cái có entrypoint, worker/task, writer và artifact parse riêng; dùng chung `_build_audit_rule_truth_report_data` không chứng minh consumer kia. Mỗi oracle phải kiểm tra metadata hiệu lực, cột `Chuyên cần Tháng X` và một control HRE/nhóm khác.

## Non-Functional Requirements

- **NFR-01 (Consumer parity / artifact independence)**: HRE workbook, HRA workbook (generic/config/tabular) và CBNV-list export là các consumer tách biệt; không được promote một consumer vì dùng chung helper. Mỗi artifact phải parse độc lập. (`consumer-matrix.md` Consumer-Family Trace Guard.)
- **NFR-02 (Scope before feature filters)**: Effective employee resolution và group membership phải được áp dụng trước search/order/page và trước khi build artifact; một filter không được mở rộng scope hay rò nhóm/chi nhánh khác.
- **NFR-03 (Ordering / stable pagination)**: Danh sách và workbook giữ thứ tự `code ASC, name ASC, id ASC`; pagination ổn định sau mutation.
- **NFR-04 (Derived-value authority)**: Tier chuyên cần là derived value; đơn vị (giờ) và nguồn ngày nghỉ theo `AL-ATT-BONUS-02`/`AL-ATT-BONUS-03`; không so sánh giá trị hiển thị công với ngưỡng giờ.
- **NFR-05 (Authorization / ownership)**: Mỗi workbook HRA áp dụng `client_id`/`branch_id`/active group và quyền HRA trước khi đọc dữ liệu; poll/status endpoint kiểm tra owner của `task_id`.
- **NFR-06 (Failure / timeout / partial-failure)**: Worker tải workbook phải kết thúc ở trạng thái terminal (success/failure/timeout/cancel) và không để lại artifact/spinner/poll treo; lỗi provider không được tính là pass.

---

## Key Entities

```
┌────────────────────────────────────────────────────────┐
│ HRE DOMAIN                                             │
│                                                        │
│  ┌────────────────────────┐                            │
│  │ Employee (HRE Base)    │                            │
│  │   id                   │                            │
│  │   name, code, title    │                            │
│  │   dept, contract_type  │                            │
│  │   is_audit_only (bool) │◄── default False           │
│  └───────────┬────────────┘                            │
└──────────────┼─────────────────────────────────────────┘
               │
               │ 1:N memberships
               ▼
┌────────────────────────────────────────────────────────┐
│ AUDIT DOMAIN (HRA)                                     │
│                                                        │
│  ┌────────────────────────┐    ┌─────────────────────┐ │
│  │ AuditEmployeeGroup     │──1:N│AuditEmployeeGroup   │ │
│  │   branch_id            │    │Member               │ │
│  │   is_active (bool)     │    │  employee_id (FK)   │ │
│  └───────────┬────────────┘    └─────────────────────┘ │
│              │                                         │
│              │ scopes overrides                        │
│              ▼                                         │
│  ┌────────────────────────┐                            │
│  │ HraEmployeeOverride    │                            │
│  │   branch (FK)          │                            │
│  │   group (FK)           │                            │
│  │   employee (FK)        │                            │
│  │   name, title, dept    │◄── nullable overrides      │
│  │   department (FK)      │    (code is read-only)     │
│  │   contract_type, start │                            │
│  │   source (hra_override)│                            │
│  └────────────────────────┘                            │
└────────────────────────────────────────────────────────┘
```

- **Employee**: Thực thể nhân viên nền tảng. Bổ sung trường `is_audit_only = models.BooleanField(default=False)`. Ràng buộc `unique_client_employee` giữ nguyên UNFILTERED trên `(code, branch)` bảo lưu mã duy nhất toàn chi nhánh (Base Reservation theo D01 Invariant 2).
- **AuditEmployeeGroup**: Nhóm đánh giá audit của từng chi nhánh.
- **AuditEmployeeGroupMember**: Liên kết thành viên của nhóm đánh giá với `Employee`.
- **HraEmployeeOverride**: Thực thể lưu trữ các giá trị ghi đè thông tin nhân viên theo từng nhóm đánh giá Audit (không chứa `code` vì `code` là bất biến đối với nhân viên dùng chung theo D01 Invariant 1).

---

## Success Criteria

- **SC-01**: 100% các thao tác cập nhật nhân viên từ tài khoản Audit không làm thay đổi bất kỳ trường dữ liệu nào của bản ghi `Employee` gốc trong cơ sở dữ liệu.
- **SC-02**: Tài khoản Audit và tài khoản HRE đọc được chính xác thông tin riêng biệt của mình cho cùng một mã nhân viên (NV001) trong cùng một thời điểm.
- **SC-03**: Nhân viên tạo mới từ tài khoản Audit (NV003) không hiển thị trong bất kỳ giao diện, API, export hay báo cáo nào của tài khoản HRE (tỷ lệ rò rỉ = 0%).
- **SC-04**: Số lượng sự kiện Kafka gửi tới topic camera edge device khi thao tác cập nhật/tạo nhân viên ở tài khoản Audit là chính xác bằng 0.
- **SC-05**: File Excel danh sách CBNV và báo cáo kiểm toán xuất ra từ tài khoản Audit thể hiện đúng 100% các trường đã được ghi đè.
- **SC-06**: Chuyển đổi trạng thái nhóm đánh giá (Active/Deactivate) bảo lưu hoàn hảo dữ liệu ghi đè của từng nhóm, không xảy ra xung đột hay mất mát dữ liệu.

---

## Assumptions and Decisions

- **A-01**: Một chi nhánh tại một thời điểm chỉ có tối đa một `AuditEmployeeGroup` có trạng thái `is_active=True` (đã là bất biến nghiệp vụ của hệ thống).
- **A-02**: Khi người dùng chuyển đổi sang một nhóm đánh giá khác, giao diện Quản lý nhân viên Audit sẽ phản ánh danh sách nhân viên và các ghi đè thuộc nhóm mới được kích hoạt.
- **A-03**: Việc cập nhật ảnh thẻ nhân viên trong Audit: không thực hiện gửi embedding nhận diện khuôn mặt tới camera cổng vì camera phục vụ cổng vào ra thực tế của HRE.

- **D-01 (Resolved)**: Bất biến định danh & Giữ chỗ mã gốc (Base Reservation): Mã nhân viên (`code`) là bất biến (Read-only) trong Audit đối với nhân viên dùng chung HRE (Invariant 1). Nhân viên Audit-only tạo mới được lưu vào bảng `Employee` với `is_audit_only=True`; ràng buộc `unique_client_employee` trên bảng `Employee` được GIỮ NGUYÊN unfiltered `UniqueConstraint(fields=["code", "branch"])` (Invariant 2 Base Reservation). Bảng `Employee` đóng vai trò là sổ đăng ký mã duy nhất toàn chi nhánh, triệt tiêu 100% nguy cơ HRE đổi mã trùng với nhân viên Audit (ràng buộc DB từ chối mã trùng; API trả lỗi trường code an toàn). Hỗ trợ tiền tố phân vùng tùy chọn (`AUD-xxxx`).
- **D-02 (Resolved)**: Khi cập nhật Department trong Audit, tự động gán ca mặc định của bộ phận mới (`HraDepartmentShiftDefault`) bắt đầu từ `start_date` hoặc `today`, đóng ca cũ tại D-1. Không bảo lưu ca gán riêng lẻ (chuẩn hoá 1 bộ phận = 1 ca mặc định). Phân ca HRE giữ nguyên 100%.
- **D-03 (Resolved)**: Thao tác "Xóa nhân viên" trong giao diện Audit đánh dấu trạng thái `status = "Đã nghỉ việc"` trong `HraEmployeeOverride.status`, không xóa bản ghi và không xóa khỏi nhóm, giữ lại dữ liệu lịch sử kiểm toán. Hồ sơ `Employee` bên HRE hoàn toàn không bị ảnh hưởng.
- **D-04 (Resolved)**: Cột `Employee.embedding` được chuyển sang `null=True`. Ảnh thẻ trong Audit lưu trữ file phục vụ báo cáo thị giác; bỏ qua trích xuất Triton embedding và dập tắt Kafka message tới camera cổng.
- **D-07 (Resolved)**: Tác vụ bất đồng bộ (bulk file) liên kết chặt chẽ với `group_id` ghi nhận lúc kích hoạt và hoàn tất ghi nhận vào nhóm đó. Thao tác REST đồng bộ trả về 409 Conflict nếu nhóm active bị thay đổi giữa chừng.
- **D-08 (Resolved)**: Hỗ trợ ghi đè thông tin thai sản trong Audit, cách ly khỏi recompute thai sản HRE; hỗ trợ đầy đủ các trường mở rộng (`email`, `government_id`, `rejoin_date`, `insurance_start_date`); `seniority` là read-only/computed (số ngày tích lũy dạng số nguyên, hiển thị bản địa hóa, không nhận qua Audit REST payload); xuất Excel CBNV đầy đủ các cột M–P.
- **D-09 (Resolved, sửa đổi bởi AITIMELOG-1755 / AL-AUDIT-DUALROLE-01)**: Tài khoản hỗn hợp (`GROUP_HRA` + `GROUP_HRE`/`GROUP_HRM`) được phép thực hiện cập nhật HRE khi không có audit context; chỉ tài khoản thuần HRA không có context mới bị từ chối. Actor matrix: pure HRA no-context -> từ chối với `ValidationError({"audit_context": "X-Audit-Group-Id and X-Audit-Context-Revision are required."})`; mixed HRA+HRE no-context -> HRE path (guard trả về `None`); có `X-Audit-Group-Id` + revision hợp lệ -> Audit override path; superuser -> exempt.
- **D-10 (Resolved)**: Import file xử lý từng dòng với báo cáo kết quả chi tiết; ô trống ở update giữ nguyên giá trị ghi đè; chặn trùng mã trong cùng file; giới hạn file 10MB / 1.000 dòng / timeout 300s. Mỗi dòng lỗi trả `error_line` (= row_number), `error_field`, `error_code`, `code_value` và message bản địa hóa `Cột '<column>' ... ở dòng <n>` (mã lỗi `employee_code_blank`, `employee_code_duplicate`, `employee_row_invalid`); result envelope có `summary{success,fail,unprocessed}`.

## Normative acceptance and confirmed decisions (review 2026-09-07)

Read `acceptance-contract.md`, `contracts/interfaces.md`, and the expanded
`enforcement-ledger.json` together. They refine FR-001–015 and ER-01–08;
each parameter/consumer obligation must execute independently even when one
journey shares setup. Keep 8 journeys and 17 scenarios.

All supported entrypoints—including POST update, PATCH detail, v2 workers,
bulk create/update and direct IDs—must enforce the same isolation or an approved
safe denial. Add exact browser save/create/upload/group-switch/export actions,
fresh readback, complete merged field validation and all independent report
writers. HRA side-effect suppression alone is insufficient: prove the changed
Audit values and unchanged HRE/control identities as well.

Decisions D01–D10 in `decisions.md` are formally resolved and confirmed by user
acceptance on 2026-09-07. Code constraints, photo/biometrics handling, role
separation, bulk import atomicity, shift cascading, and audit deletion lifecycle
are locked for implementation.


Answer-review refinement: [implementation-contract.md](implementation-contract.md) and [consumer-inventory-review.md](consumer-inventory-review.md) are required implementation inputs. Pregnancy is a nullable collection (null inherits, [] explicitly clears), photos are group-owned, dirty-field transport preserves inheritance, and periodic camera/partner/cache paths require independent isolation. No product/runtime verification is claimed by this specification review.
