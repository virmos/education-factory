# Xác nhận ghi chép theo câu đã quan sát

Giáo viên chọn nội dung học tập, nhận định, rồi câu đã quan sát trong bộ bài.
Danh sách lấy từ câu hỏi và câu cuối hoạt động của các mẫu kiểm tra/luyện tập,
và các câu trong bài đánh giá đã nhập. Đề và đáp án mẫu hiện bên dưới để đọc lại.

Tên câu hỏi là nhãn giao diện. Cặp `task_family` và `rubric_version` được giữ
nguyên từ nguồn đã chọn, không suy ra từ tên khái niệm. Bài đánh giá và bài
luyện tập cùng một nội dung có thể thuộc các dạng bài khác nhau. Ứng dụng không
chọn sẵn; đổi nội dung học tập xóa cả lựa chọn lẫn cặp thông tin đối chiếu cũ.
Chọn nội dung từ gợi ý AI cũng kích hoạt thao tác xóa này.

Bài tự soạn có lựa chọn riêng, yêu cầu tên dạng bài và bộ tiêu chí do giáo viên
nhập. Không tự ghép bài này với bộ bài mẫu. Khi sửa ghi chép, giáo viên có thể
chủ động giữ cặp thông tin đã xác nhận trước đó. Mức hỗ trợ luôn được ghi riêng.
Các quy tắc so sánh ở máy chủ và hợp đồng API không thay đổi.

Kiểm tra trực tiếp: `scripts/rehearse_review_form_browser.py` tạo ghi chép hư cấu,
chọn câu đổi 250 cm³ sang lít, đổi nội dung rồi chọn lại, xác nhận qua giao diện,
và đọc lại bản đã lưu để so sánh chính xác dạng bài/tiêu chí/mức hỗ trợ. Bài kiểm
tra ban đầu thất bại khi giao diện vẫn chỉ có ô nhập mã. Kiểm tra được mở rộng sang sửa ghi chép: giữ cặp cũ bằng lựa chọn tường minh,
chuyển sang cặp bài tự soạn, đọc lại giá trị và kiểm tra lịch sử vẫn giữ bản cũ.
Tên lần đánh giá trên màn hình lớp và nhập bài dùng chung nhãn tiếng Việt,
vẫn giữ nguyên mã định danh của lựa chọn. Nhánh AI chọn nội dung và kiểm tra
biểu mẫu khi chưa chọn câu cần được kiểm tra trực tiếp thêm.

Đây là cải tiến khả năng thao tác, chưa chứng minh giáo viên hiểu đúng hay bộ
câu hỏi đạt chất lượng chuyên môn. Cần dùng thử độc lập và nghiệm thu nội dung.

Sau khi xác nhận, màn hình hiển thị thông báo đã lưu và nút “Sửa ghi chép”.
Biểu mẫu sửa được ẩn cho đến khi giáo viên mở; thao tác hủy bỏ bản nháp và trở
về bản đã lưu, không gửi yêu cầu sửa. Mở lại điền nội dung ghi chép đã lưu,
nhưng vẫn yêu cầu chủ động xác nhận nội dung, dạng bài, tiêu chí và điều kiện.
Trong lúc yêu cầu lưu đang xử lý, thao tác hủy không bỏ qua kết quả đang chờ.
