# Kiểm tra mô hình đang dùng trong demo giáo viên

Lượt 13 đối chiếu bốn phương án trên 20 tình huống mới do AI soạn: 16 tình
huống có nhãn dự kiến (8 có dấu, 8 không dấu) và 4 tình huống ngoài phạm vi.
Nhãn chưa được giáo viên độc lập xác nhận; đây là tập phát triển đã lộ kết quả,
không được dùng làm bằng chứng nghiệm thu hoặc tập kiểm tra kín sau này.

Bộ câu được ghi trước lần suy luận đầu tiên. Chỉ dùng seed 17 đã định trước
cho hai mô hình huấn luyện, không chọn seed theo kết quả. So sánh xếp hạng thô,
không thay ngưỡng phục vụ. Mô hình, mã nguồn và bộ câu có mã băm trong báo cáo.

| Phương án dùng tên + mô tả nội dung | Đúng vị trí đầu / 16 | Có trong 3 gợi ý / 16 |
| --- | ---: | ---: |
| Tìm từ khóa BM25 | 12 | 15 |
| E5 gốc, chưa tinh chỉnh | 8 | 11 |
| Mô hình đang chạy, seed 17 | 2 | 8 |
| Mô hình BCE cân bằng, seed 17 | 2 | 6 |

Phản hồi API thật cho câu đổi 250 cm³ sang lít đặt `ratio` ở đầu (0,1169),
trong khi `volume` chỉ 0,0925 và ngưỡng hiện tại là 0,5. Vì vậy, giảm ngưỡng
không chữa được thứ tự xếp hạng sai. Điểm này không phải xác suất đúng đã
được hiệu chuẩn. Bản mô hình hiện tại vẫn là thử nghiệm, không được quảng bá
là gợi ý có độ chính xác hữu ích dựa trên việc gọi API thành công.

Sau khi nhìn thấy bảng trên, thực hiện một nhánh phát triển thăm dò: thêm các
ví dụ gốc đã có trong tập huấn luyện làm mẫu đại diện cho mỗi nội dung. Chỉ
lấy bản ghi `train`, có quyền `original-generated-development`, có nhãn phù
hợp; loại các bản ngoài phạm vi và bản có quyền chưa xác minh. Không dùng tập
kiểm tra kín. Đây là thay đổi bộ tra cứu, không phải một lần huấn luyện mới.

| Phương án có ví dụ đại diện | Đúng vị trí đầu / 16 | Có trong 3 gợi ý / 16 |
| --- | ---: | ---: |
| Tìm từ khóa BM25 | 15 | 16 |
| E5, lấy độ tương đồng lớn nhất theo nội dung | 9 | 14 |
| Kết hợp thứ hạng BM25 + E5 theo công thức RRF hiện có | 11 | 15 |

Nhánh này được đánh dấu `EXPLORATORY_AFTER_BASELINE`. Không chọn hoặc triển
khai mô hình theo bảng này; chưa có đánh giá độc lập về gợi ý sai ngoài phạm
vi. Kết hợp thêm mô hình học sâu không tự động cải thiện kết quả. Hướng tiếp
theo là chất lượng mô tả/ví dụ và nhãn độc lập; tránh tiếp tục đổi thuật toán
hoặc hạ ngưỡng chỉ để demo luôn có câu trả lời.

Mã chạy lại: `scripts/compare_teacher_models.py --output NEW_REPORT.json`, dùng
`PYTHONPATH=.:src .venv/bin/python`. Báo cáo cuối:
`evidence/codex-demo-gauntlet-20260906-13-model-diagnostic/final-comparison.json`.
Báo cáo giữ toàn bộ điểm để kiểm tra từng tình huống, từ chối ghi đè, chỉ dùng
mẫu huấn luyện làm ví dụ đại diện và kiểm tra mã nguồn không đổi trong lần chạy.
