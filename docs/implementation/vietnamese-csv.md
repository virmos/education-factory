# Tệp kết quả tiếng Việt

Trong màn hình “Nhập kết quả đã chấm”, tải “Mẫu CSV tiếng Việt”. Giữ nguyên
bảy tên cột theo thứ tự: Mã học sinh, Câu hỏi, Tiêu chí chấm, Kết quả chấm,
Câu trả lời, Đơn vị, Nguồn chấm.

Kết quả chấm nhận “Đã làm được”, “Chưa làm được”, “Chưa đủ thông tin”. Nguồn
chấm nhận “Giáo viên” hoặc “Nhà trường”. Dùng bảng mã theo lần đánh giá trong
phần hướng dẫn để điền Câu hỏi và Tiêu chí chấm; mã học sinh lấy từ danh sách
lớp. Mẫu CSV cũ vẫn được hỗ trợ.

Máy chủ chuyển kết quả tiếng Việt theo hướng nhận định của chính bộ câu hỏi.
Nếu không có đúng một mã tương ứng, dòng bị từ chối; hệ thống không chọn một
mã tùy ý. Tên cột tiếng Việt chỉ là một cách nhập cùng dữ liệu chuẩn hóa. Nhập
mẫu tiếng Việt rồi nhập lại mẫu cũ không tạo bản kết quả trùng.

Sửa ô ở bản xem trước giữ cấu trúc và tên cột của tệp ban đầu. Tệp thiếu/thừa
ô phải được sửa cấu trúc và tải lại; không được âm thầm bỏ ô thừa khi sửa một
trường khác. Khi đổi lần đánh giá, bản xem trước được xóa và phản hồi xem trước
cũ đang chờ sẽ không được hiển thị cho lần mới.

Kiểm chứng: test_import_transactions.py kiểm tra chuẩn hóa, sửa đơn vị, nhập
lặp và từ chối sửa ô khi cấu trúc sai; test_csv_language.py kiểm tra tên cột
mẫu và ánh xạ mơ hồ. Trình duyệt tải tệp mẫu thật, phân tích CSV độc lập, xem
trước 164 dòng tiếng Việt có một lỗi, sửa lỗi, xác nhận nhập và nhập lại bằng
mẫu cũ. Toàn bộ dùng cơ sở dữ liệu hư cấu riêng, được xóa sau kiểm tra.

Các thao tác xem trước, sửa ô và xác nhận nhập được gắn với ngữ cảnh lúc gửi.
Đổi lớp, đổi lần đánh giá hoặc chọn tệp khác làm phản hồi cũ không còn được
phép cập nhật bản xem trước hiện tại. Nếu lệnh xác nhận đã tới máy chủ trước
khi đổi lớp, nó vẫn có thể hoàn tất cho lớp gốc; tín hiệu cập nhật cũng phải
mang lớp gốc. Không diễn đạt việc chuyển màn hình như hủy giao dịch đã gửi.

`rehearse_import_context_browser.py` giữ lại phản hồi thật sau khi máy chủ xử
lý, chuyển sang lớp khác bằng giao diện rồi thả phản hồi. Kiểm tra đọc lại cả
hai lớp, theo dõi tín hiệu cập nhật và đợi nút của thao tác cũ hết trạng thái
đang xử lý trước khi chụp màn hình. Cơ sở dữ liệu thử được tạo và xóa riêng.

### Refresh the displayed assessment after commit

The browser's selected class/assessment projection is derived from the scoped
`concept-trends` response. The import transaction writes the authoritative
results, then emits `evidence-changed` for its original class. The workspace now
refreshes both reporting and the selected assessment for that class. The narrow
`refreshAssessment` entry point preserves the selected assessment and open forms;
it does not reload the content catalog or rebuild the assessment selector.

A refresh clears the old projection while loading. Class, assessment and request
sequence checks reject stale responses; failures surface through the existing
status output instead of leaving the old numbers presented as current. There is
no timer-based freshness claim or cross-browser push in this local demo: another
browser's edits require an explicit class reload. Each completion triggers one
scoped assessment read; no background poll or global invalidation is added.

The E01 browser now starts with zero results, imports 164 real fixture rows, and
asserts the rendered 164/168 coverage and every skill count without reload. It
also retains the invalid/unconfirmed import no-write controls and the independent
API readback. The separate context regression covers navigation during commit.

### Teacher-facing file selection and overview wording

The file control keeps the native input, keyboard activation, CSV filter and
validation. Its visible button and no-file status use Vietnamese independent of
the browser language. Selected filenames are assigned with `textContent`; clearing
the class resets the filename too. A focus outline identifies the native input.
The browser regression opens the chooser with Space, then uploads through the
CLI's separate native-dialog command and checks the rendered filename.

The overview now describes what to do with the results in one short numbered
list. It no longer repeats the workflow twice, exposes raw question identifiers,
or presents a checkmark claiming sources have been read. Those actions are not
established by loading an assessment projection.
