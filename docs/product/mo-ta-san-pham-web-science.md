# MÔ TẢ SẢN PHẨM PHẦN MỀM — WEB SCIENCE

| Thông tin | Chi tiết |
|---|---|
| **Sản phẩm** | Nền tảng Luyện tập Khoa học Tự nhiên **Web Science** (tên dự kiến: `chamhoctomo`) |
| **Phiên bản tài liệu** | 1.0 — Bản chuẩn hóa mô tả giao diện & trải nghiệm người dùng |
| **Ngày cập nhật** | 27/11/2026 |
| **Trạng thái sản phẩm** | **Bản mô tả thiết kế** (chưa lập trình triển khai, chưa thử nghiệm thực tế) |

> **Lưu ý về hiện trạng:** Tài liệu này mô tả cách phần mềm Web Science được thiết kế để hoạt động trên giao diện người dùng, không phải sản phẩm đang vận hành thực tế. Hiện tại dự án chưa có dữ liệu học sinh thật và toàn bộ 339 tệp tài liệu nguồn chưa được xác minh bản quyền.

---

## I. Tổng quan Giải pháp Phần mềm

**Web Science** là nền tảng web luyện tập môn Khoa học (giai đoạn đầu tập trung bậc Tiểu học, lớp 1–5), giúp học sinh hiểu sâu bản chất khoa học thay vì làm trắc nghiệm học thuộc lòng. Điểm đặc biệt của phần mềm là dùng chung một kho nội dung chuẩn hóa để phục vụ đồng thời hai nhu cầu học tập:

- **Lộ trình Lớp học (*Class Path*):** Dành cho học sinh học theo sách và chương trình trên lớp. Giáo viên giao bài, ghim cố định phiên bản đề và theo dõi lỗ hổng kiến thức của cả lớp.
- **Lộ trình Tự luyện (*Open Path*):** Dành cho học sinh muốn tự ôn luyện theo lớp và chủ đề khoa học mà không cần tài khoản nhà trường. Chế độ này chỉ hiển thị những nội dung đã được cấp quyền công khai.

Thay vì chỉ trả về một con điểm khô khan, phần mềm dẫn dắt học sinh đi theo mạch tư duy **Sự kiện → Khái niệm → Hiện tượng → Hiểu sâu**, hỗ trợ quan sát hình ảnh/video thực tế, và khép lại mỗi bài làm bằng **tối đa 3 hành động cụ thể**: **Đọc lại đúng trang sách**, **Thử một câu mở rộng**, và **Đặt câu hỏi khoa học** (bằng chữ hoặc từ ảnh chụp thực tế). Mọi kết quả đánh giá quan trọng đều giữ giáo viên ở vị trí người quyết định cuối cùng.

### Cách AI hoạt động trong giai đoạn này

- **Mô hình:** dùng **LLM bên ngoài (Claude hoặc DeepSeek) qua Cổng điều phối AI**. Không huấn luyện, không fine-tune, không chạy GPU/encoder nội bộ trong giai đoạn này.
- **Việc LLM làm:** soạn nháp bản chấm rubric/NGSS với trích dẫn nguyên văn; đề xuất liên kết câu hỏi → bài học và câu hỏi → chủ đề/khái niệm; soạn nháp định nghĩa khái niệm, câu hỏi ứng viên và quan sát từ ảnh.
- **Việc LLM không làm:** không tự publish, không tự chốt điểm, không thay giáo viên, không gửi dữ liệu học sinh ra ngoài khi chưa có DPA.
- **Liên kết mặc định:** mỗi câu hỏi có **một liên kết bài học mặc định** (bắt buộc) và **liên kết chủ đề/khái niệm** (bổ sung). Nếu thiếu liên kết khái niệm, hệ thống dùng tập khái niệm của bài học làm fallback; nếu thiếu cả bài học, câu hỏi bị chặn `MAPPING_INCOMPLETE`.
- **Kiểm soát:** schema JSON đóng, nhiệt độ 0 cho chấm/ánh xạ, trích dẫn nguyên văn, `ABSTAIN` khi không đủ bằng chứng, cache theo hash, trần ngân sách, fallback khi nhà cung cấp lỗi, ghi phiên bản model/prompt để tái lập.

---

## II. Đối tượng Sử dụng & Phân quyền trên Hệ thống

| Vai trò | Được phép thực hiện | Không được phép thực hiện |
|---|---|---|
| **Học sinh (Lộ trình Lớp học)** | Vào lớp bằng mã lớp + mã PIN hoặc tài khoản trường; làm bài được giao; xem bản đồ hiểu biết và 3 hành động gợi ý của bản thân | Xem bài làm của bạn khác; tự sửa kết quả đã nộp |
| **Học sinh (Lộ trình Tự luyện)** | Chọn lớp (1–5) và miền kiến thức; làm bài chẩn đoán nhanh; luyện tập và nhận gợi ý | Truy cập tài liệu nội bộ của trường; nhận điểm đánh giá chính thức |
| **Giáo viên** | Tạo lớp, giao bài, xem bản đồ lỗ hổng kiến thức của lớp, rà soát bản chấm nháp của AI, duyệt/trả lại hoặc điều chỉnh kết quả (có ghi lý do) | Tự xuất bản câu hỏi chưa qua thẩm định; thay đổi trạng thái bản quyền tài liệu |
| **Người phụ trách chương trình** | Duyệt mục tiêu học tập, minh chứng thành công, ma trận đề; ngừng sử dụng bài học cũ | Tự xuất bản câu hỏi nếu thiếu bước thẩm định khoa học |
| **Người thẩm định nội dung** | Duyệt hoặc từ chối ứng viên câu hỏi, chỉnh sửa câu chữ, phân loại nhóm câu hỏi | Thay đổi trạng thái bản quyền tài liệu |
| **Người phụ trách bản quyền** | Xác nhận, cấp quyền công khai hoặc thu hồi bản quyền của từng nguồn tài liệu | Chỉnh sửa nội dung khoa học của câu hỏi |
| **Quản trị viên hệ thống** | Quản lý đơn vị trường học, bật/tắt tính năng, theo dõi tác vụ nền và hạn mức ngân sách AI | Tự ý ghi đè hoặc sửa ngầm quyết định thẩm định nội dung |

---

## III. Chi tiết các Chức năng trên Giao diện Phần mềm

### A. Giao diện dành cho Học sinh

#### 1. Trang chủ — Hai cửa vào trực quan
- Ngay khi mở trang web, học sinh nhìn thấy hai lựa chọn rõ ràng bằng ngôn ngữ gần gũi:
  - **"Em học theo sách trên lớp"** → Chuyển tới màn hình nhập mã lớp + mã PIN hoặc đăng nhập tài khoản trường.
  - **"Em muốn tự luyện theo chủ đề"** → Chuyển thẳng tới màn hình chọn lớp (lớp 1–5) và miền kiến thức.
- Cả hai cửa vào dùng chung một phong cách thiết kế, cùng màn hình làm bài, cùng trình xem hiện tượng và cùng màn hình kết quả để học sinh không bị bỡ ngỡ.
- Giao diện tối giản, tập trung vào việc học: **không có bảng xếp hạng**, **không có trang cá nhân công khai**, **không có khung trò chuyện giữa học sinh**.

#### 2. Không gian Lớp học (Lộ trình Lớp học)
- **Danh sách bài tập được giao:** Mỗi thẻ bài tập hiển thị rõ tên bài, số câu hỏi, thời gian làm dự kiến, hạn nộp và trạng thái (*Chưa làm*, *Đang làm dở*, *Đã nộp*).
- **Tiếp tục bài làm dở:** Nếu học sinh thoát ra giữa chừng hoặc rớt mạng, thẻ bài hiển thị nút **"Làm tiếp"** để quay lại đúng câu đang làm; hệ thống tách riêng bài đã nộp và bài mới để không bị lẫn lộn.
- **Nộp bài an toàn:** Khi bấm nộp bài, nếu còn câu chưa trả lời, màn hình sẽ hỏi xác nhận lại. Nếu học sinh lỡ bấm nộp nhiều lần do mạng chậm, hệ thống vẫn chỉ tính một lần nộp duy nhất.

#### 3. Không gian Tự luyện (Lộ trình Tự luyện)
- **Chọn lớp & miền kiến thức:** Học sinh chọn lớp 1–5 (tự nhớ lớp đã chọn ở lần trước), sau đó chọn miền kiến thức muốn luyện. Mỗi miền hiển thị rõ số khái niệm và chỉ hiện các nội dung đã có quyền công khai.
- **Bài chẩn đoán nhanh không áp lực:** Gồm **8–12 câu hỏi**, không đếm ngược thời gian, không chấm điểm. Hệ thống tự dừng ngay khi mỗi khái niệm mục tiêu có đủ tối thiểu 3 câu trả lời hoặc chạm giới hạn 12 câu / 8 phút.
- **Kết quả là bản đồ hiểu biết:** Sau bài chẩn đoán, màn hình mở ra **Bản đồ Hiểu biết** để học sinh thấy mình đã vững phần nào và cần củng cố phần nào, thay vì một bảng điểm.

#### 4. Màn hình Làm bài luyện tập
- **Đa dạng dạng câu hỏi:** Hỗ trợ trắc nghiệm một lựa chọn, chọn nhiều đáp án, đúng/sai, điền số, trả lời ngắn, khung lập luận khoa học (*Nhận định – Bằng chứng – Lý lẽ*), tình huống thí nghiệm và chọn vị trí trực tiếp trên hình ảnh.
- **Cố định đề & bảo mật đáp án:** Phiên bản câu hỏi được ghim cố định ngay khi bắt đầu làm bài. Dữ liệu gửi về trình duyệt hoàn toàn không chứa đáp án hay lời giải mẫu.
- **Lưu tự động khi mất mạng:** Mọi thao tác trả lời được lưu ngay trên thiết bị trước khi gửi lên máy chủ. Nếu mạng bị ngắt, hệ thống tự động gửi lại theo chu kỳ giãn dần (1, 2, 4, 8, 16, 30 giây) và đồng bộ đúng thứ tự khi có mạng. Nếu mở bài trên nhiều thiết bị, phần đáp án chính thức và điểm số lấy theo máy chủ, còn nội dung học sinh đang gõ dở trên máy được giữ lại kèm thông báo **"Đã khôi phục bài làm"**.

#### 5. Trình khám phá Hiện tượng (4 bước tương tác)
Mỗi hiện tượng khoa học được trình bày thành 4 bước nối tiếp giúp học sinh tự khám phá thay vì đọc lời giải sẵn:
1. **Quan sát:** Hiển thị ảnh, video ngắn hoặc bảng số liệu thực tế kèm 2–3 câu hỏi gợi ý quan sát. Luôn có mô tả ảnh, phụ đề, bản ghi lời thoại và ảnh tĩnh thay thế; không tự động phát video gây giật màn hình.
2. **Thắc mắc:** Khung cho học sinh tự gõ những điều khiến mình tò mò từ hiện tượng vừa xem (không chấm điểm).
3. **Giải thích:** Cung cấp thẻ tóm tắt khái niệm, bảng bằng chứng và khung lập luận **Nhận định – Bằng chứng – Lý lẽ**. Phần **giải thích cơ chế khoa học chỉ được mở khóa sau khi học sinh đã ghi nhận định của mình**.
4. **Chuyển giao:** Giới thiệu một hiện tượng thực tế mới có cùng nguyên lý để học sinh thử áp dụng khái niệm vừa hiểu.

#### 6. Bản đồ Hiểu biết & Màn hình Kết quả có hành động cụ thể
- **Bản đồ 4 mức độ hiểu theo từng khái niệm:** Không hiển thị phần trăm hiểu biết, không xếp hạng, không so sánh với bạn cùng lớp:
  - **Chưa đủ dữ liệu:** Dưới 3 câu hỏi cho khái niệm đó (không kết luận vội).
  - **Cần củng cố:** Mức độ nắm vững còn thấp (`m < 0,40`).
  - **Đang hình thành:** Đã hiểu một phần nhưng chưa ổn định (`0,40 ≤ m < 0,70`).
  - **Vững:** Đã nắm chắc khái niệm (`m ≥ 0,70`).
  - Khi độ chắc chắn còn thấp, màn hình gắn thêm chú thích **"còn chưa chắc"** để học sinh biết nên làm thêm vài câu nữa. Bấm vào từng khái niệm sẽ mở **Thẻ khái niệm** gồm định nghĩa ngắn gọn, ví dụ và hiện tượng liên quan.
- **Tối đa 3 hành động gợi ý ngay bên dưới kết quả:**
  - **Đọc lại:** Chỉ chính xác số trang sách giải thích khái niệm còn yếu (nếu chưa có trang sách được xác minh, hệ thống mở Thẻ khái niệm và ghi rõ *"Chưa có trang sách được xác minh"*).
  - **Mở rộng:** Gợi ý 1 câu hỏi vận dụng sang hiện tượng mới (không lặp lại bài mở rộng đã làm trong 14 ngày gần nhất).
  - **Đặt câu hỏi:** Mời học sinh tự đặt 1 câu hỏi khoa học (bằng văn bản hoặc từ ảnh chụp).
- Mỗi hành động đều ghi rõ **mục tiêu, lý do đề xuất** *(dựa trên số câu làm ở khái niệm nào)* và **thời gian ước tính**. Bộ gợi ý tự động làm mới sau **24 giờ** dựa trên dữ liệu học tập mới nhất.

> **Ví dụ hiển thị thực tế sau một bài làm *(Minh họa)*:**
> Sau khi làm xong 9 câu bài *Cấu tạo và chức năng của động vật*, màn hình của học sinh hiển thị:
> - **Cơ quan cảm giác** *(5 câu)*: **Vững**
> - **Bộ phận di chuyển** *(4 câu)*: **Cần củng cố**
> - **3 việc em nên làm tiếp (khoảng 10 phút):** *(1) Đọc lại trang 286–287 về chân màng của chim nước (3 phút)* · *(2) Thử giải thích vì sao dơi bay được trong hang tối (4 phút)* · *(3) Đặt một câu hỏi về bộ phận của con vật em thấy quanh nhà (3 phút)*.

#### 7. Tính năng Hỏi khoa học từ ảnh chụp
- **Kiểm tra sự đồng ý:** Trước khi cho phép chọn ảnh, hệ thống kiểm tra xác nhận đồng ý của học sinh/phụ huynh và nhà trường. Nếu chưa có, hệ thống không mở ô tải ảnh và chuyển ngay sang ô đặt câu hỏi bằng văn bản.
- **Tải ảnh & lọc an toàn tự động:** Hỗ trợ ảnh tối đa **10 MB**; ảnh đưa vào vùng cách ly → tự động xóa thông tin vị trí GPS và thông tin thiết bị → quét mã độc → lọc nội dung nhạy cảm → **kiểm tra khuôn mặt người**. **Bất kỳ ảnh nào có khuôn mặt người sẽ bị từ chối ngay lập tức** (không cắt ảnh, không lưu giữ, không nhận dạng người).
- **Gợi ý câu hỏi khoa học:** Nếu ảnh đạt chuẩn an toàn, hệ thống mô tả nhanh điều quan sát được, gợi ý khái niệm liên quan và đưa ra **3 câu hỏi khoa học mẫu** để học sinh chọn hoặc tự sửa lại. Mọi câu chữ đều qua bộ lọc thông tin cá nhân trước khi hiện lên màn hình.
- **Riêng tư & tự động xóa:** Câu hỏi mặc định ở chế độ riêng tư (học sinh trong lớp có thể chọn gửi cho giáo viên xem). Ảnh tải lên tự động xóa khỏi hệ thống sau tối đa **30 ngày**.

---

### B. Giao diện dành cho Giáo viên

#### 8. Quản lý Lớp học & Giao bài tập
- **Quản lý lớp:** Tạo lớp học mới, nhập danh sách học sinh, tạo mã lớp + mã PIN cho học sinh đăng nhập nhanh (hoặc dùng tài khoản trường nếu có).
- **Giao bài tập:** Chọn bài theo chương trình học hoặc theo ma trận đề; ghim phiên bản câu hỏi cố định cho cả lớp; chọn hạn nộp và chọn chế độ bài tập (*Luyện tập thường xuyên* hoặc *Đánh giá định kỳ*).

#### 9. Hàng đợi Rà soát & Phê duyệt bài làm
- **Danh sách chờ duyệt trực quan:** Tập trung các câu tự luận/giải thích có bản chấm nháp của AI, sắp xếp ưu tiên các bài chờ lâu nhất hoặc có cờ bất thường.
- **Hỗ trợ quyết định nhanh, rõ bằng chứng:** Trên một màn hình, giáo viên thấy ngay câu hỏi, bảng tiêu chí chấm, câu trích dẫn học sinh đã viết, độ tin cậy của bản nháp **LLM bên ngoài** và cảnh báo lỗi hiểu nhầm (nếu có). Nếu LLM trả `ABSTAIN` hoặc thiếu trích dẫn, bài được đưa thẳng vào hàng đợi duyệt thay vì tự chấm.
- **Thao tác duyệt minh bạch:** Giáo viên chọn **Phê duyệt**, **Yêu cầu làm lại**, hoặc điều chỉnh kết quả đạt/chưa đạt trên từng tiêu chí (khi điều chỉnh cần nhập lý do tối thiểu 5 ký tự). Mọi thay đổi đều lưu thành bản ghi bổ sung, giữ nguyên lịch sử cũ để đối chiếu.

#### 10. Bản đồ Lỗ hổng kiến thức của Lớp (*Class Heatmap*)
- Hiển thị phân bố 4 mức độ hiểu của cả lớp theo từng khái niệm để giáo viên nhìn ra ngay phần nào nhiều học sinh đang **Cần củng cố** và lỗi hiểu nhầm nào đang phổ biến nhất.
- **Không hiển thị bảng xếp hạng học sinh**; giáo viên xem được đúng 3 hành động gợi ý mà hệ thống đang đề xuất cho từng em và có thể thay thế bằng dặn dò chung của lớp.
- **Truy xuất nguồn gốc câu hỏi:** Từ màn hình lớp, giáo viên có thể bấm mở xem đề gốc, đáp án, bảng tiêu chí chấm, liên kết chương trình và lịch sử người duyệt của từng câu hỏi.

---

### C. Giao diện Biên soạn & Kiểm duyệt Nội dung (Studio)

#### 11. Nhập liệu, Ma trận đề & Phê duyệt xuất bản
- **Nhập dữ liệu linh hoạt:** Tải lên tệp Word, Excel, dữ liệu xuất từ Google Forms hoặc bản quét OCR; màn hình hiển thị bảng ghép cột và báo lỗi chi tiết tới từng dòng, từng ô bị thiếu.
- **Ánh xạ mặc định & backfill:** Mỗi câu hỏi có **một liên kết bài học mặc định** (bắt buộc) và các **liên kết chủ đề/khái niệm** (bổ sung). Studio chạy backfill 1.640 câu hỏi hiện có bằng LLM bên ngoài, hiển thị ứng viên kèm trích dẫn, và yêu cầu giáo viên/curriculum owner xác nhận. Thiếu liên kết khái niệm không chặn publish; thiếu liên kết bài học thì chặn `MAPPING_INCOMPLETE`.
- **Quản lý ứng viên & kiểm tra tự động:** Mỗi câu hỏi nhập vào hiển thị nguồn gốc trích xuất, kết quả kiểm tra trùng lặp và trạng thái **10 quy tắc kiểm tra chất lượng (V1–V10)** với phân loại rõ lỗi *Chặn xuất bản* và *Cảnh báo*. Hệ thống chặn tuyệt đối việc xuất bản câu hỏi thiếu đáp án, thiếu bảng tiêu chí hoặc thiếu liên kết bài học mặc định.
- **Bảng theo dõi độ phủ ma trận đề:** Hiển thị số lượng câu hỏi hiện có so với định mức trên 4 chiều *(Mục tiêu × Nhóm câu hỏi × Độ khó × Hiện tượng)* trước và sau khi bổ sung câu hỏi.
- **Tách riêng bản quyền & xuất bản cố định:** Cổng bản quyền do người phụ trách bản quyền xác nhận riêng biệt (nhất là quyền mở công khai). Khi xuất bản, phiên bản câu hỏi trở thành bất biến; mọi chỉnh sửa sau đó đều tạo phiên bản mới để không ảnh hưởng bài học sinh đã làm.

---

### D. Giao diện Báo cáo & Quản trị Hệ thống

#### 12. Hệ thống Báo cáo & Xuất dữ liệu
Cung cấp 5 nhóm báo cáo trực quan, hỗ trợ xuất trực tiếp ra tệp **Excel (XLSX) và CSV** (mỗi tệp xuất ra đều có mã kiểm tra toàn vẹn và phiên bản thời điểm xuất):
- **Báo cáo kho nội dung:** Độ phủ ma trận đề, tỷ lệ câu hỏi trùng lặp, độ phủ điểm neo đọc sách, tình trạng bản quyền và thời gian duyệt nội dung.
- **Báo cáo lớp học:** Phân bố mức độ hiểu theo khái niệm, các lỗ hổng kiến thức nổi bật, tỷ lệ hoàn thành bài và số bài đang chờ giáo viên duyệt.
- **Báo cáo hoạt động luyện tập:** Tỷ lệ hoàn thành phiên, lý do dừng bài chẩn đoán, tỷ lệ học sinh mở hành động gợi ý và tỷ lệ quay lại luyện tập.
- **Báo cáo an toàn:** Tỷ lệ từ chối ảnh không hợp lệ, tỷ lệ phiên tải ảnh có xác nhận đồng ý và chỉ số kiểm soát 0 ảnh không an toàn lọt qua.
- **Báo cáo chi phí AI:** Chi phí AI bình quân theo phiên, tỷ lệ dùng lại kết quả đã lưu (*cache*) và mức tiêu thụ so với hạn mức ngân sách.

#### 13. Quản trị Hệ thống & Vận hành
- Quản lý danh sách trường học, lớp học, tài khoản người dùng và phân quyền chặt chẽ theo từng đơn vị.
- Bảng điều khiển bật/tắt tính năng phía máy chủ có lưu nhật ký thay đổi.
- Màn hình giám sát hàng đợi tác vụ nền (nhập liệu, nén ảnh/video, kiểm duyệt ảnh, chấm nháp AI, dọn dữ liệu hết hạn) và các tác vụ lỗi cần xử lý.
- Màn hình quản lý ngân sách AI, danh sách mô hình đang dùng và công cụ tra cứu, tái lập lại quyết định hệ thống trong vòng 30 ngày.

---

## IV. Trạng thái Hiển thị & Cách Hệ thống Thông báo tới Người dùng

Mọi thông báo trên giao diện được viết bằng tiếng Việt tự nhiên, rõ ràng, không hiển thị mã lỗi kỹ thuật khó hiểu và luôn kèm bước tiếp theo cho người dùng:

| Tình huống | Thông điệp hiển thị trên giao diện | Cách hệ thống xử lý |
|---|---|---|
| **Chưa đủ câu để đánh giá** | *"Cần thêm bài để kết luận"* | Không hiển thị phần trăm; gợi ý làm thêm câu hỏi thuộc khái niệm đó |
| **Bài tự luận chờ giáo viên** | *"Bài làm đã được gửi; giáo viên sẽ xem lại"* | Không tự đặt lời hứa thời gian trả bài nếu trường chưa quy định |
| **Mất kết nối mạng** | *"Đang lưu trên thiết bị; sẽ đồng bộ khi có mạng"* | Ghi ngay vào bộ nhớ máy, tự đồng bộ theo đúng thứ tự khi có mạng trở lại |
| **Ảnh tải lên bị từ chối** | *"Ảnh chưa dùng được. Em có thể đặt câu hỏi bằng văn bản nhé."* | Thông báo trung tính, không giải thích kỹ thuật bộ lọc; mở sẵn nút hỏi bằng chữ |
| **Lỗi hệ thống bất ngờ** | Thông báo tiếng Việt ngắn gọn + nút thử lại / quay về | Không để lộ chi tiết mã nguồn hay thông báo lỗi kỹ thuật ra màn hình |

---

## V. An toàn Trẻ em, Quyền riêng tư & Khả năng Tiếp cận

- **Cô lập dữ liệu từng nhà trường:** Dữ liệu của mỗi trường học được tách biệt chặt chẽ ngay từ tầng cơ sở dữ liệu; người dùng trường này không bao giờ truy cập được dữ liệu trường khác.
- **Môi trường lành mạnh cho trẻ em:** Không hồ sơ công khai, không nhắn tin giữa học sinh, không bảng xếp hạng, không nhận diện khuôn mặt hay cảm xúc từ ảnh.
- **Kiểm soát ảnh chụp nghiêm ngặt:** Yêu cầu có sự đồng ý trước khi tải ảnh; xóa thông tin vị trí GPS; cách ly quét mã độc; từ chối ngay ảnh có khuôn mặt người; tự động xóa ảnh sau tối đa 30 ngày và có biên nhận xóa.
- **Tuân thủ thời hạn lưu trữ & pháp lý:** Chỉ thu thập dữ liệu học sinh thật sau khi hoàn thiện hồ sơ bảo vệ dữ liệu (DPIA, DPA, lưu trữ sự đồng ý và quy trình ứng phó sự cố). Dữ liệu khách tự luyện lưu 12 tháng; dữ liệu lớp học mặc định lưu 24 tháng.
- **Dễ tiếp cận (chuẩn WCAG 2.2 mức AA):** Dùng tốt bằng bàn phím, hỗ trợ trình đọc màn hình, nút bấm đủ lớn cho cảm ứng (tối thiểu `44×44 px`), không chỉ dựa vào màu sắc để báo trạng thái, có phụ đề/bản ghi cho video và tôn trọng chế độ giảm chuyển động.
- **Thân thiện với mạng yếu:** Ưu tiên tải phiên bản ảnh/video nhẹ nhất; luôn có ảnh tĩnh và mô tả chữ thay thế để học sinh vẫn làm xong bài dù mạng chập chờn.

---

## VI. Hiệu năng & Độ ổn định Vận hành

- **Tốc độ phản hồi mục tiêu *(ở quy mô thử nghiệm — sẽ đo kiểm thực tế)*:** Tải dữ liệu câu hỏi dưới **300 mili-giây**; các thao tác phiên làm bài dưới **500 mili-giây**; mở trang khái niệm công khai dưới **1 giây** (đo ở phân vị 95%).
- **Tối ưu tốc độ tải mà vẫn bảo mật:** Trang khái niệm công khai được lưu đệm ngắn (60 giây) trên mạng phân phối nội dung để mở nhanh; dữ liệu câu hỏi lưu riêng 5 phút; phiên làm bài và kết quả của học sinh tuyệt đối không lưu đệm trung gian.
- **Độ tin cậy dữ liệu:** Các tác vụ nền có cơ chế chống chạy trùng, tự thử lại khi gặp trục trặc mạng và báo lỗi tập trung cho đội vận hành; dữ liệu được sao lưu định kỳ và diễn tập khôi phục trước khi sử dụng thực tế.

---

## VII. Những gì Sản phẩm Không làm

- Không thay thế hệ thống quản lý học tập (LMS), sổ điểm hay kỳ thi chính thức của nhà trường.
- Không cung cấp tính năng thi cử giám sát chống gian lận (*proctoring*).
- Không tích hợp mạng xã hội, bảng xếp hạng hay nhắn tin giữa học sinh.
- Không nhận diện khuôn mặt, nhận diện cảm xúc hay định danh người từ ảnh tải lên.
- Không huấn luyện, fine-tune hoặc chạy GPU/encoder nội bộ trong giai đoạn này; AI là LLM bên ngoài có kiểm soát.
- Không tự động xuất bản câu hỏi hoặc nội dung do AI tạo khi chưa có người duyệt.
- Không tuyên bố "cải thiện điểm số/hiệu quả học tập" khi chưa có nghiên cứu kiểm chứng thực tế.
- Không sử dụng bộ tài liệu *Science Dimensions* hay sách Singapore cho Lộ trình Tự luyện công khai khi chưa có bản quyền hợp pháp.
- Không thu thập dữ liệu học sinh thật trước khi hoàn thiện thủ tục bảo vệ dữ liệu và sự đồng ý hợp lệ.

---

## VIII. Hiện trạng & Lộ trình Phát triển

### 1. Hiện trạng tài liệu và nội dung *(đã kiểm kê ngày 21/11/2026)*

| Hạng mục | Hiện trạng thực tế |
|---|---|
| **Hồ sơ thiết kế sản phẩm & kỹ thuật** | Đã hoàn tất ở mức tài liệu thiết kế |
| **Lập trình triển khai & thử nghiệm thực tế** | Chưa triển khai; chưa có dữ liệu học sinh thật |
| **Bản quyền tài liệu nguồn** | **Chưa xác minh** cho toàn bộ 339 tệp nội dung (341 dòng danh mục) |
| **Kho câu hỏi trích xuất** | **1.640 câu hỏi** mới có phần đề, **0 đáp án** đi kèm (77 câu thiếu hình ảnh) |
| **Chương trình học** | **546 dòng mục tiêu học tập** (lớp 1–5), mới có **1 tiêu chí thành công**, chưa rà soát |
| **Mô hình AI** | **LLM bên ngoài (Claude/DeepSeek) qua cổng AI; không huấn luyện/fine-tune/GPU nội bộ** |
| **Thư viện hiện tượng** | **0 hiện tượng** (chưa xây dựng) |

### 2. Lộ trình phát triển dự kiến (7 giai đoạn)

| Giai đoạn | Phạm vi chức năng | Tiêu chí hoàn thành |
|---|---|---|
| **S0 — Nền tảng** | Kho nội dung, phiên bản câu hỏi, 2 chỉ mục, **liên kết bài học mặc định**, khung làm bài, chấm tự động và sổ bằng chứng; backfill ánh xạ 1.640 câu bằng LLM bên ngoài | Một câu hỏi truy xuất được qua cả hai lối vào; mọi câu có liên kết bài học mặc định |
| **S1 — Lộ trình Lớp học** | Giao bài ghim phiên bản, lưu tạm ngoại tuyến, kết quả và bản đồ lớp | Mô phỏng hoàn tất 2 lớp × 30 học sinh không mất dữ liệu |
| **S2 — Gợi ý hành động** | Điểm neo đọc sách, 3 hành động gợi ý, thẻ khái niệm và hỏi bằng văn bản | Mọi phiên làm bài đều sinh ≥ 1 hành động truy vết được lý do |
| **S3 — Lộ trình Tự luyện** | Khu vực công khai, phiên khách, bài chẩn đoán nhanh và bộ câu hỏi đủ quyền công khai | Người dùng khách hoàn thành chẩn đoán, nhận gợi ý và gộp được dữ liệu |
| **S4 — Trình Hiện tượng** | Quản lý hiện tượng, nén ảnh/video, trình tương tác 4 bước, phụ đề và chế độ mạng yếu | Đạt chuẩn WCAG AA; có tối thiểu 10 hiện tượng đã qua thẩm định |
| **S5 — Hỏi từ ảnh** | Cách ly ảnh, lọc an toàn & chặn khuôn mặt, AI gợi ý câu hỏi và hàng đợi giáo viên | Vượt qua bộ kiểm thử an toàn ảnh; 0 ảnh không an toàn lọt qua |
| **S6 — Studio Biên soạn** | Nhập Word/Excel/Google Forms, ma trận đề, 10 quy tắc kiểm tra và hàng đợi thẩm định | Nhập thử 200 dòng đạt ≥ 90% tự động khớp; báo lỗi chính xác từng vị trí |

> **Phạm vi thử nghiệm đề xuất:** Triển khai thử nghiệm nội bộ đầu tiên trên **Lớp 4, Bài 5: Cấu tạo và chức năng của động vật (*Animal Structure and Function*)**. Tài liệu *Science Dimensions* chỉ dùng nội bộ sau khi có xác nhận pháp lý; Lộ trình Tự luyện cần **40–60 câu hỏi tự biên soạn hoặc có giấy phép mở**.

---

## IX. Phụ lục — Quy ước Nhãn Hiển thị trên Giao diện

| Mã trạng thái hệ thống | Nhãn tiếng Việt hiển thị cho người dùng | Điều kiện áp dụng |
|---|---|---|
| `INSUFFICIENT_EVIDENCE` | *"Cần thêm bài để kết luận"* | Số câu hỏi thuộc khái niệm nhỏ hơn 3 (`n < 3`) |
| Mức **Cần củng cố** | *"Cần củng cố"* | Đủ từ 3 câu trở lên và mức ước lượng `m < 0,40` |
| Mức **Đang hình thành** | *"Đang hình thành"* | Đủ từ 3 câu trở lên và mức ước lượng `0,40 ≤ m < 0,70` |
| Mức **Vững** | *"Vững"* | Đủ từ 3 câu trở lên và mức ước lượng `m ≥ 0,70` |
| `RE_READ` | *"Đọc lại trang …"* | Hành động gợi ý đọc lại trang sách đã xác minh |
| `EXTEND` | *"Thử một câu chuyển giao"* | Hành động gợi ý vận dụng khái niệm sang hiện tượng mới |
| `ASK` | *"Đặt câu hỏi của em"* | Hành động gợi ý tự viết câu hỏi khoa học (hoặc hỏi từ ảnh) |
| `PENDING_REVIEW` | *"Đang chờ giáo viên xem lại"* | Bài tự luận/giải thích đã nộp và chờ giáo viên duyệt |
| `TEACHER_APPROVED` | *"Giáo viên đã xác nhận"* | Kết quả đã được giáo viên phê duyệt |
| `PHOTO_REJECTED` | *"Ảnh chưa dùng được. Em có thể đặt câu hỏi bằng văn bản nhé."* | Ảnh không vượt qua kiểm tra định dạng, nội dung hoặc phát hiện khuôn mặt |
