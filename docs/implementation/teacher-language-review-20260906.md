# Rà soát giao diện dành cho giáo viên

Mục tiêu: giáo viên hiểu thông tin đang xem, nguồn thông tin và việc cần làm
mà không cần biết mã dữ liệu hay thuật toán.

## Quy tắc biên tập

- Gọi đúng vật cụ thể: bài làm, câu trả lời trên bài, ghi chép của giáo viên,
  kết quả kiểm tra, nhận xét. Không dùng “dữ liệu minh chứng” làm tên bao trùm.
- Thiếu thông tin là chưa biết, không phải học sinh yếu. Gom nội dung chưa thể
  đề xuất, giải thích lý do một lần và cung cấp bước tiếp theo.
- Tên kiến thức lấy từ nội dung bài học. Mã khái niệm, mã cạnh, mã mẫu bài và
  trạng thái máy không được dùng làm nhãn giao diện.
- Màn hình giáo viên ưu tiên câu hỏi thực tế và hành động; thống kê vận hành,
  kế hoạch truy vấn và mã kiểm chứng thuộc phần kiểm tra kỹ thuật thu gọn.
- Tên mô hình và thuật toán được giữ khi đang giải thích kỹ thuật, kèm ý nghĩa
  tiếng Việt. Không thay một thuật ngữ không hiểu bằng thuật ngữ khác.
- Mô hình gợi ý không đồng nghĩa kết luận học lực. Ghi rõ suy luận vừa chạy hay
  đang xem lại kết quả; không mô tả kết quả lưu sẵn như tương tác AI trực tiếp.

## Đã thay đổi trong mã

| Màn hình | Trước | Cách thể hiện mới |
| --- | --- | --- |
| Nội dung cần kiểm tra | Nhiều thẻ INSUFFICIENT | Một lời giải thích và danh sách thu gọn |
| Quan hệ kiến thức | edge-volume-calculation | Tên kiến thức và câu giải thích quan hệ |
| Bài kiểm tra | Mã mẫu, trạng thái tiếng Anh | Tên nội dung, mục đích và kết quả bằng tiếng Việt |
| Bài làm | Hộp minh chứng | Bài làm và ghi chép của giáo viên |
| Sửa kết quả và lịch sử | UNDERSTOOD / DIFFICULTY | Diễn đạt theo hướng nhận định từ bộ tiêu chí, giữ mã gốc trong dữ liệu |
| Câu hỏi và nguồn bài làm | q1 / q3 | Số câu và tên nội dung học tập |
| Tổng quan | Lượt học sinh–câu hỏi | Câu trả lời của cả lớp |
| Nhập tệp | recorded_unit, mã băm | Đơn vị; bỏ mã băm khỏi tóm tắt |
| Khám phá AI | Thuật ngữ thuật toán dẫn đầu | Đọc câu hỏi → so sánh bằng học sâu → tài liệu gợi ý → giáo viên chọn |

## Chưa được coi là hoàn tất

1. Đã thêm nhập câu mới và suy luận E5 thật trong môi trường hư cấu cục bộ:
   giới hạn 500 ký tự, một yêu cầu suy luận đồng thời, giáo viên có thể bỏ qua
   toàn bộ gợi ý. Đây là truy xuất tài liệu; chưa sinh câu trả lời và chưa có
   cơ chế tự nhận diện câu ngoài phạm vi. Cần đánh giá độc lập trước sử dụng thật.
2. Cần rà soát nội dung do dữ liệu sinh ra: thông báo lỗi nhập tệp, lịch sử sửa,
   tên bài đánh giá và biểu mẫu xem xét ghi chép. Không chỉ tìm chuỗi tĩnh.
3. Biểu mẫu xác nhận ghi chép đã có lựa chọn theo câu trong bộ bài, tự giữ đúng
   dạng bài/phiên bản tiêu chí. Bài tự soạn và giữ tiêu chí cũ khi sửa cần thêm
   kiểm tra trình duyệt. Xem `review-form-context.md` để biết phạm vi và giới hạn.
4. Cần kiểm tra giáo viên có hiểu tác vụ hay không bằng buổi dùng thử độc lập;
   kiểm thử tự động không chứng minh khả năng hiểu.
5. Demo kiến thức không thay cho việc ứng dụng thuật toán vào đường đi thật của
   giáo viên. Đo hiệu năng truy vấn thật và minh họa học sâu vẫn thuộc mục tiêu.
