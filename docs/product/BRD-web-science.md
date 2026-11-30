# TÀI LIỆU YÊU CẦU NGHIỆP VỤ (BUSINESS REQUIREMENTS DOCUMENT – BRD)

| Thông tin | Chi tiết |
|---|---|
| **Dự án** | Nền tảng Luyện tập Khoa học Tự nhiên **Web Science** (tên dự kiến: `chamhoctomo`) |
| **Đơn vị phát triển** | Nhóm Sản phẩm Web Science |
| **Phiên bản** | 1.0 — Bản chuẩn hóa trình bày & ngôn ngữ nghiệp vụ để trình duyệt |
| **Ngày cập nhật** | 27/11/2026 |
| **Trạng thái** | Hoàn thiện ở mức **hồ sơ thiết kế** (chưa lập trình triển khai, chưa thử nghiệm thực tế) |

> **Lưu ý quan trọng về hiện trạng dữ liệu và bản quyền:**
> Toàn bộ tài liệu này mô tả hệ thống ở giai đoạn **thiết kế**. Tính đến thời điểm lập tài liệu, hệ thống **chưa được triển khai**, **chưa có dữ liệu học sinh thật**, và **bản quyền toàn bộ 339 tệp tài liệu gốc chưa được xác minh**. Trong tài liệu này, mọi con số được phân tách rõ thành 3 nhóm: *(1) Số liệu đã đo trên bộ tài liệu thiết kế*, *(2) Mục tiêu hoặc ước tính lập kế hoạch*, và *(3) Ví dụ minh họa* — tuyệt đối không được hiểu nhầm là kết quả thử nghiệm thực tế.

---

## 1. TỔNG QUAN DỰ ÁN & ĐỊNH HƯỚNG CHIẾN LƯỢC

### 1.1. Bối cảnh giáo dục & Bước chuyển về tư duy luyện tập

Hiện nay, giáo viên giảng dạy môn Khoa học (chương trình *Science Dimensions* bậc Tiểu học, lớp 1–5) đã tích lũy được một kho tài liệu và câu hỏi tương đối lớn nhờ sử dụng công cụ AI (NotebookLM) để tạo đề, xuất ra tệp Word rồi đưa lên Google Classroom cho học sinh làm. Tuy nhiên, nếu xem xét dưới góc độ một **hệ thống luyện tập thực thụ**, kho câu hỏi hiện tại đang bộc lộ nhiều giới hạn cốt lõi (số liệu đã kiểm kê trên bộ tài liệu nguồn ngày 21/11/2026):

- **Có đề bài nhưng không thể chấm điểm tự động:** Đã tách được **1.640 câu hỏi** từ 33 tệp đề kiểm tra, nhưng **0 câu có đáp án đi kèm**; ngoài ra có 77 câu nhắc tới hình ảnh minh họa nhưng bị thiếu tệp ảnh.
- **Có danh mục bài học nhưng thiếu tiêu chí đánh giá:** Đã trích xuất **546 dòng mục tiêu học tập** của 33 chủ đề (lớp 1–5), nhưng mới chỉ có **1 dòng có tiêu chí/minh chứng thành công** rõ ràng và chưa có dòng nào qua bước rà soát của người phụ trách chương trình.
- **Luyện tập chỉ dừng ở ghi nhớ, rời rạc với hiện tượng thực tế:** Kho hiện tại chưa có thư viện hiện tượng khoa học (**0 hiện tượng**) và chưa hỗ trợ học sinh đặt câu hỏi từ ảnh chụp thực tế.
- **Gắn chặt với sách giáo khoa, khó mở rộng cho người tự học:** Câu hỏi chỉ sắp xếp theo từng bài trong sách, chưa được gắn nhãn theo **lớp học và miền kiến thức** để học sinh không học bộ sách này vẫn có thể tự luyện.
- **Kết quả làm bài chưa biến thành hành động cụ thể:** Sau khi nộp bài, học sinh chưa biết mình nên đọc lại chính xác trang sách nào, nên thử bài mở rộng nào, hay nên đặt câu hỏi gì tiếp theo; giáo viên cũng khó nhìn nhanh lỗ hổng khái niệm chung của cả lớp.
- **Nội dung do AI tạo chưa có hàng rào kiểm soát:** Thiếu quy trình thẩm định khoa học, kiểm tra trùng lặp, quản lý phiên bản và xác minh bản quyền trước khi đưa tới tay trẻ em.

> **Tư duy cốt lõi của Web Science:**
> Không chỉ là một "ngân hàng câu hỏi trắc nghiệm có đáp án", Web Science là **nền tảng luyện tập Khoa học dựa trên bằng chứng** với nguyên tắc: **Một trang web – Hai lối vào – Một kho nội dung duy nhất**.
>
> - **Lộ trình Lớp học (*Class Path*):** Phục vụ học sinh học theo sách và chương trình trên lớp; giáo viên trực tiếp giao bài, cố định phiên bản đề và theo dõi kết quả.
> - **Lộ trình Tự luyện (*Open Path*):** Phục vụ học sinh tự luyện theo lớp và miền kiến thức; không bắt buộc tạo tài khoản; chỉ sử dụng các nội dung đã được xác minh đủ quyền công khai.
> - **Chuỗi tư duy khoa học thống nhất:** Cả hai lối vào đều khai thác cùng một kho nội dung được tổ chức theo mạch **Sự kiện → Khái niệm → Hiện tượng → Hiểu sâu** *(ví dụ: "gà mái đẻ trứng" là một sự kiện; "động vật lưỡng cư là nhóm động vật có các đặc điểm X, Y" là khái niệm; dùng khái niệm đó để giải thích hoặc dự đoán một tình huống thực tế mới là hiểu sâu)*.
> - **Mọi phiên luyện tập đều khép lại bằng tối đa 3 hành động cụ thể:** **Đọc lại** (đúng trang sách/khái niệm còn hổng) – **Mở rộng** (thử câu hỏi vận dụng sang hiện tượng mới) – **Đặt câu hỏi** (tự viết câu hỏi khoa học hoặc hỏi từ ảnh chụp thực tế).

---

### 1.2. Các bài toán thách thức cần giải quyết

#### 1. Kho câu hỏi chưa thể chấm điểm và chưa thể lập ma trận đề
- Khi chưa có đáp án chuẩn, hệ thống không thể chấm điểm hay tạo tín hiệu học tập đáng tin cậy; khi chưa có tiêu chí/minh chứng thành công, không thể kiểm soát xem bộ đề đã phủ đủ mục tiêu học tập hay chưa.
- Đây là bài toán về **chuẩn hóa và thẩm định nội dung**, không thể giải quyết bằng cách chỉ thay đổi mô hình AI.

#### 2. Một kho câu hỏi phải phục vụ đồng thời hai cách học mà không nhân bản dữ liệu
- Cùng một câu hỏi phải vừa truy xuất được theo **bài học trong sách/chương trình** (cho lớp học), vừa truy xuất được theo **lớp và miền kiến thức** (cho người tự luyện).
- Nếu sao chép câu hỏi thành hai bản riêng biệt sẽ dẫn tới lệch phiên bản, sửa một nơi quên nơi khác và làm đứt gãy dữ liệu theo dõi tiến độ hiểu bài.

#### 3. Kết quả làm bài hiện tại không tạo ra hành động học tập cụ thể
- Chỉ trả về điểm số hoặc xếp loại là chưa đủ. Học sinh cần biết ngay trong 10 phút tới mình nên làm gì để lấp lỗ hổng; giáo viên cần nhìn thấy cả lớp đang hiểu nhầm khái niệm nào thay vì chỉ thấy điểm trung bình.

#### 4. Bài tập nặng về nhớ máy móc, thiếu hiện tượng và kỹ năng điều tra khoa học
- Các câu hỏi xuất tự động thường chỉ kiểm tra trí nhớ sự kiện. Mục tiêu sư phạm yêu cầu học sinh phải biết **quan sát, dự đoán, giải thích hiện tượng, suy luận thực nghiệm** (đo cái gì, thu thập dữ liệu nào, rút ra kết luận gì) và **biết đặt câu hỏi khoa học**.

#### 5. Rủi ro khi dùng AI tạo nội dung và chấm bài cho trẻ em
- Nếu không có bộ quy tắc kiểm tra tự động, quy trình người duyệt bắt buộc và cổng kiểm soát bản quyền, AI có thể tạo ra thông tin sai khoa học, câu hỏi trùng lặp, làm lộ đáp án, vi phạm bản quyền sách hoặc tạo ra nội dung không phù hợp lứa tuổi.

#### 6. Lộ trình Tự luyện không có giáo viên giám sát trực tiếp
- Người học tự do có thể dùng tài khoản khách mà không cần đăng nhập trường học. Do đó không thể áp dụng nguyên mô hình lớp học; hệ thống bắt buộc phải có định danh khách an toàn, giới hạn tần suất sử dụng chống lạm dụng, giới hạn ngân sách AI, quy định thời hạn lưu dữ liệu và chỉ hiển thị nội dung đã được cấp quyền công khai.

#### 7. Đảm bảo an toàn tuyệt đối cho trẻ em khi tải ảnh đặt câu hỏi
- Ảnh do trẻ em chụp và tải lên có thể vô tình chứa khuôn mặt, bảng tên trường, thông tin cá nhân hoặc hình ảnh không phù hợp.
- Hệ thống phải áp dụng nguyên tắc **an toàn tuyệt đối khi gặp nghi ngờ (*fail-closed*)**: từ chối xử lý ngay nếu phát hiện khuôn mặt người hoặc dấu hiệu không an toàn, tuyệt đối không nhận diện danh tính hay cảm xúc, và luôn mở sẵn cách đặt câu hỏi bằng văn bản để học sinh không bị gián đoạn việc học.

---

### 1.3. Mục tiêu dự án

- **Mục tiêu nghiệp vụ:**
  - Giảm thời gian soạn đề, nhập liệu và chấm bài lặp đi lặp lại cho giáo viên.
  - Chuyển việc luyện tập của học sinh từ "làm nhiều câu tràn lan" sang "luyện có trọng tâm dựa trên lỗ hổng thực tế".
  - Cung cấp bằng chứng học tập minh bạch, có thể truy xuất nguồn gốc cho giáo viên và nhà trường.
  - Mở rộng thêm một kênh tự luyện an toàn, miễn phí rào cản đăng nhập cho học sinh ngoài lớp học khi đã có nội dung đủ quyền công khai.
- **Mục tiêu giáo dục:**
  - Giúp học sinh nắm chắc khái niệm thông qua quan sát và giải thích hiện tượng thực tế, không học vẹt.
  - Rèn thói quen học chủ động: biết đọc lại đúng chỗ khi hổng, biết vận dụng sang tình huống mới khi đã vững, và biết đặt câu hỏi khoa học.
  - Giúp giáo viên phát hiện sớm các lỗi hiểu nhầm phổ biến của lớp để điều chỉnh bài giảng kịp thời.
- **Mục tiêu kỹ thuật & vận hành:**
  - Xây dựng kiến trúc tinh gọn (một hệ thống nguyên khối chia mô-đun rõ ràng trên cơ sở dữ liệu PostgreSQL, kho lưu trữ tệp và một nhóm tiến trình xử lý nền), tránh phức tạp hóa hạ tầng trong năm đầu tiên.
  - Mọi quyết định chọn câu hỏi, xếp mức độ hiểu và đề xuất hành động đều được ghi vết đầy đủ để có thể kiểm tra và tái lập lại chính xác trong vòng 30 ngày.
  - Kiểm soát chặt chi phí AI bằng cơ chế lưu kết quả dùng lại (*cache*), giới hạn ngân sách theo hạn mức và có phương án dự phòng không phụ thuộc AI khi cần.

### 1.4. Quyết định AI cho giai đoạn này

Giai đoạn này dùng **mô hình ngôn ngữ lớn bên ngoài (external LLM — Claude hoặc DeepSeek) thông qua Cổng điều phối AI (AI Gateway)**. Không huấn luyện, không tinh chỉnh (fine-tune), không chạy GPU và không xây dựng encoder/BERT nội bộ trong giai đoạn này.

- **Phạm vi dùng LLM:** ánh xạ câu trả lời của học sinh tới tiêu chí rubric/NGSS; ánh xạ câu hỏi tới bài học và chủ đề/khái niệm; soạn nháp định nghĩa khái niệm, câu hỏi ứng viên và quan sát từ ảnh. BM25/tìm kiếm toàn văn PostgreSQL vẫn là công cụ truy xuất ứng viên và baseline, không bị thay thế.
- **Liên kết mặc định:** mỗi câu hỏi có **một liên kết bài học mặc định** (`question → lesson`, bắt buộc) và các **liên kết chủ đề/khái niệm** (bổ sung). Nếu thiếu liên kết khái niệm, hệ thống dùng tập khái niệm đã duyệt của bài học làm fallback (`mapping_source = LESSON_FALLBACK`); nếu thiếu cả bài học, câu hỏi bị chặn `MAPPING_INCOMPLETE`.
- **Kiểm soát đầu ra:** schema JSON đóng, nhiệt độ 0 cho chấm/ánh xạ, trích dẫn nguyên văn từ câu trả lời, cho phép `ABSTAIN` và chuyển giáo viên, phiên bản model/prompt, cache theo hash, trần ngân sách, fallback khi nhà cung cấp lỗi, audit/tái lập 30 ngày.
- **Quyền riêng tư:** không gửi thông tin cá nhân của học sinh nếu chưa có DPA; yêu cầu cam kết không dùng dữ liệu để huấn luyện; rà soát vị trí lưu trữ dữ liệu và quyền nội dung trước khi gửi văn bản sách.
- **Quyết định cuối cùng vẫn thuộc về giáo viên:** LLM chỉ tạo nháp/ứng viên; mọi ánh xạ, điểm rubric và nội dung publish đều phải có người duyệt.

---

## 2. PHẠM VI DỰ ÁN

### 2.1. Trong phạm vi giai đoạn này

- **Mô hình hóa kho nội dung khoa học:** Quản lý thống nhất các đối tượng gồm Sự kiện, Khái niệm, Hiện tượng, Mục tiêu học tập (*LO*), Minh chứng thành công (*SE*), Câu hỏi (có phiên bản), Tài nguyên hình ảnh/video và Điểm neo đọc sách (chỉ rõ trang sách giải thích khái niệm).
- **Quy trình nhập liệu & biên soạn nội dung (Studio):** Hỗ trợ nhập từ tệp Word (DOCX), Excel (XLSX), dữ liệu xuất từ Google Forms và bản quét tài liệu (OCR); tự động kiểm tra chất lượng theo 10 tiêu chí; quy trình thẩm định có người ký duyệt và cổng kiểm soát bản quyền riêng biệt.
- **Một kho câu hỏi – Hai chỉ mục tra cứu:** Mỗi câu hỏi có **liên kết bài học mặc định** (bắt buộc) và các **liên kết khái niệm/hiện tượng** (bổ sung; thiếu khái niệm thì dùng `LESSON_FALLBACK`) mà không sao chép bản ghi.
- **Hai lối vào trên cùng nền tảng:** Vận hành đồng thời **Lộ trình Lớp học** và **Lộ trình Tự luyện** dùng chung giao diện làm bài, trình xem hiện tượng và màn hình kết quả.
- **Hệ thống làm bài bền vững trên thiết bị phổ thông:** Ghim phiên bản câu hỏi khi bắt đầu làm bài, tự động lưu tạm ngay trên máy học sinh khi mất mạng, đồng bộ lại theo đúng thứ tự khi có mạng, đảm bảo nộp bài nhiều lần không tạo bản ghi trùng.
- **Chấm điểm kết hợp & Hai luồng bằng chứng:** Chấm tự động tuyệt đối cho câu hỏi khách quan; AI hỗ trợ chấm nháp theo tiêu chí (*rubric*) cho câu tự luận/giải thích và chờ giáo viên phê duyệt; tách biệt dữ liệu luyện tập thường xuyên với dữ liệu đánh giá chính thức.
- **Chẩn đoán mức độ hiểu & Gợi ý 3 hành động:** Ước lượng mức độ nắm vững theo từng khái niệm (4 mức độ, không hiển thị phần trăm hay bảng xếp hạng), nhận diện hiểu nhầm khoa học và đề xuất tối đa 3 hành động (*Đọc lại – Mở rộng – Đặt câu hỏi*).
- **Trình tương tác Hiện tượng:** Dẫn dắt học sinh qua 4 bước *Quan sát → Thắc mắc → Giải thích → Chuyển giao* với hình ảnh/video tối ưu cho mạng yếu.
- **Đặt câu hỏi khoa học từ ảnh chụp:** Quy trình kiểm duyệt ảnh khép kín (xin đồng ý → cách ly → xóa thông tin vị trí/thiết bị → quét mã độc → lọc nội dung nhạy cảm & chặn khuôn mặt người → AI gợi ý 3 câu hỏi khoa học).
- **Không gian Giáo viên & Quản trị:** Tạo lớp, giao bài, hàng đợi rà soát chấm tiêu chí, bản đồ lỗ hổng kiến thức của lớp, báo cáo tổng hợp, phân quyền cách ly dữ liệu theo từng trường học, quản lý tác vụ nền và ngân sách AI.

### 2.2. Ngoài phạm vi giai đoạn này

- **Không thay thế hệ thống quản lý học tập (LMS) hay sổ điểm chính thức:** Không đồng bộ điểm tổng kết vào sổ điểm nhà trường; Google Classroom chỉ đóng vai trò kênh phân phối liên kết trong giai đoạn đầu.
- **Không phục vụ thi cử chính thức hay giám sát chống gian lận (*proctoring*):** Hệ thống hướng tới luyện tập và đánh giá thường xuyên, không khóa trình duyệt hay quay camera giám sát thi.
- **Không phát triển ứng dụng di động cài đặt riêng (*native app*):** Phiên bản đầu là ứng dụng web thích ứng đa màn hình (hỗ trợ cài lối tắt dạng PWA trên điện thoại).
- **Không có tính năng mạng xã hội cho trẻ em:** Không có bảng xếp hạng giữa học sinh, không có trang cá nhân công khai, không có nhắn tin giữa học sinh với nhau.
- **Không nhận diện khuôn mặt, cảm xúc hay định danh qua ảnh:** Tuyệt đối cấm sử dụng ảnh học sinh tải lên để nhận dạng con người.
- **Không tự động xuất bản nội dung do AI tạo:** Mọi câu hỏi, đáp án hoặc hiện tượng do AI gợi ý đều phải có người duyệt có tên mới được đưa vào sử dụng.
- **Không sử dụng tài liệu chưa xác minh bản quyền cho Lộ trình Tự luyện công khai:** Bộ tài liệu *Science Dimensions* và sách Singapore đã tải về không được phép mở công khai khi chưa có xác nhận bản quyền hợp pháp.
- **Không thu thập dữ liệu học sinh thật khi chưa hoàn tất thủ tục pháp lý & bảo vệ dữ liệu:** Bắt buộc phải hoàn thiện Đánh giá tác động dữ liệu (DPIA), Thỏa thuận xử lý dữ liệu (DPA), cơ chế lưu trữ sự đồng ý của phụ huynh/nhà trường và quy trình ứng phó sự cố trước khi mở cho học sinh thật.
- **Không mở rộng sang chương trình KHTN THCS (lớp 6–9) ở đợt phát hành đầu:** Đợt phát hành đầu tập trung vào bậc Tiểu học (lớp 1–5); bậc THCS được quy hoạch cho giai đoạn tiếp theo.

---

## 3. ĐẶC TẢ YÊU CẦU NGHIỆP VỤ & TÍNH NĂNG HỆ THỐNG

### 3.1. Quản trị kho nội dung & Quy trình nhập liệu

- **Nhập liệu đa nguồn qua bước trung gian (*ứng viên câu hỏi*):** Hỗ trợ nhập từ tệp Word (DOCX), Excel (XLSX), tệp xuất từ Google Forms (CSV/JSON) và bản quét tài liệu (OCR). Mọi dữ liệu nhập vào đều chỉ tạo ra **ứng viên câu hỏi**, tuyệt đối không xuất bản thẳng ra cho học sinh.
- **Lưu vết nguồn gốc đầy đủ:** Mỗi ứng viên câu hỏi đều lưu kèm mã băm tệp gốc, vị trí chính xác trong tài liệu gốc (trang/đoạn), phiên bản bộ đọc tài liệu và danh sách các điểm mơ hồ cần người kiểm tra.
- **Quy trình bổ sung và xác nhận đáp án:** Nếu nguồn nhập từ Google Forms đã có sẵn đáp án thì nhập kèm; nếu nguồn chỉ có đề bài (như 1.640 câu hỏi hiện có), người biên soạn tạo đáp án đề xuất và **phải có người thẩm định thứ hai xác nhận** trước khi câu hỏi được phép chấm điểm.
- **Bộ 10 quy tắc kiểm tra chất lượng tự động (V1–V10):** Trước khi duyệt xuất bản, hệ thống tự động kiểm tra 10 tiêu chí bắt buộc:
  1. *(V1)* Có duy nhất một phương án đúng (đối với câu trắc nghiệm một lựa chọn).
  2. *(V2)* Có tối thiểu hai phương án lựa chọn hợp lệ.
  3. *(V3)* Có đáp án chuẩn (với câu khách quan) hoặc bảng tiêu chí chấm điểm (với câu tự luận/giải thích).
  4. *(V4)* Đã gắn với **bài học mặc định** (`question → lesson`); liên kết khái niệm là bổ sung, không bắt buộc.
  5. *(V5)* Mục tiêu học tập truy được trực tiếp hoặc qua bài học mặc định.
  6. *(V6)* Không trùng lặp hoàn toàn hoặc gần trùng với câu hỏi đã có trong kho.
  7. *(V7)* Độ khó ngôn ngữ phù hợp lứa tuổi học sinh tiểu học.
  8. *(V8)* Có giải thích lý do vì sao các phương án nhiễu là sai (giúp chẩn đoán hiểu nhầm).
  9. *(V9)* Hình ảnh/video đi kèm có văn bản mô tả khoa học thay thế (phục vụ trợ năng và mạng yếu).
  10. *(V10)* Đã xác định rõ trạng thái bản quyền hợp lệ cho phạm vi sử dụng.
- **Bốn quyết định thẩm định nội dung:** Người thẩm định có thể chọn: **Phê duyệt**, **Yêu cầu chỉnh sửa**, **Từ chối**, hoặc **Ngừng sử dụng** (đối với câu hỏi cũ). Mọi quyết định đều ghi rõ họ tên người duyệt và thời điểm thực hiện.
- **Bốn trạng thái bản quyền độc lập:** Tách biệt hoàn toàn với bước thẩm định khoa học, mỗi nguồn tài liệu mang một trong bốn trạng thái: **Chưa xác minh** *(mặc định — bị khóa, không hiển thị cho học sinh)*, **Chỉ dùng nội bộ lớp học**, **Đủ quyền công khai**, hoặc **Đã thu hồi**.

---

### 3.2. Chuẩn hóa Mục tiêu học tập, Minh chứng thành công & Ma trận đề

- **Chuẩn hóa Mục tiêu học tập (LO):** Trích xuất mục tiêu từ chương trình học kèm vị trí gốc, sau đó viết lại theo cấu trúc chuẩn gồm: *động từ quan sát được + nội dung khoa học + điều kiện/tiêu chí*.
- **Bổ sung Minh chứng thành công (SE):** Vì bộ chương trình hiện có mới chỉ chứa 1 tiêu chí trên 546 dòng, người phụ trách chương trình cần biên soạn minh chứng thành công (mô tả rõ học sinh phải làm được gì thì coi là đạt) và phê duyệt song song cả LO lẫn SE. **Mục tiêu nào chưa có minh chứng thành công sẽ chưa được đưa vào ma trận sinh đề.**
- **Ma trận đề 4 chiều:** Thiết kế theo 4 trục: **Mục tiêu học tập × Nhóm câu hỏi × Độ khó × Hiện tượng**, với định mức mặc định tối thiểu **2 câu hỏi cho mỗi ô ma trận**.
- **Báo cáo độ phủ trước khi dùng AI hỗ trợ tạo đề:** Hệ thống hiển thị rõ những ô nào đã đủ câu hỏi, những ô nào còn trống. Các ô chưa có hiện tượng hoặc chưa có điểm neo đọc sách sẽ được đánh dấu là **lỗ hổng cần bổ sung nội dung gốc**, tuyệt đối không dùng AI sinh câu hỏi chung chung để lấp đầy hình thức.

---

### 3.3. Một kho câu hỏi chung – Hai cách tra cứu & Hai lối vào

- **Bất biến theo phiên bản:** Mỗi câu hỏi có một mã định danh cố định; mỗi lần chỉnh sửa sau khi xuất bản sẽ tạo ra một **phiên bản mới bất biến**, đảm bảo bài làm cũ của học sinh luôn đối chiếu được đúng nội dung đề tại thời điểm các em làm bài.
- **Hai chỉ mục trên cùng một bản ghi:** Mỗi câu hỏi có **một liên kết bài học mặc định** (`question → lesson`, bắt buộc) và các **liên kết khái niệm/chủ đề** (bổ sung). Hệ thống dùng 4 bảng nối: *bài học mặc định*, *chương trình/mục tiêu học tập*, *khái niệm*, và *hiện tượng*. Nếu thiếu liên kết khái niệm, hệ thống dùng tập khái niệm đã duyệt của bài học làm fallback (`mapping_source = LESSON_FALLBACK`); nếu thiếu cả bài học, câu hỏi bị chặn `MAPPING_INCOMPLETE`.
  - Khi đi từ **Lộ trình Lớp học**, hệ thống truy vấn theo mạch: *Chương trình → Bài học → Mục tiêu học tập → Câu hỏi*.
  - Khi đi từ **Lộ trình Tự luyện**, hệ thống truy vấn theo mạch: *Lớp → Miền kiến thức → Khái niệm → Câu hỏi*.
  - Cả hai lối vào đọc chung một câu hỏi, không sao chép dữ liệu. Câu hỏi thiếu liên kết bài học mặc định bị chặn `MAPPING_INCOMPLETE`.

**Bảng so sánh hai lối vào trên cùng nền tảng:**

| Tiêu chí | Lộ trình Lớp học (*Class Path*) | Lộ trình Tự luyện (*Open Path*) |
|---|---|---|
| **Cách vào hệ thống** | Mã lớp + mã PIN hoặc đăng nhập tài khoản trường (SSO) | Dùng ngay với phiên khách (không cần đăng nhập); cho phép tạo tài khoản sau |
| **Định danh người học** | Học sinh đã ghi danh trong không gian dữ liệu của nhà trường | Người dùng khách; hỗ trợ gộp dữ liệu lịch sử một lần khi đăng ký tài khoản |
| **Nguồn câu hỏi sử dụng** | Phiên bản đề do giáo viên giao; cho phép dùng tài liệu có quyền nội bộ trường | Chỉ sử dụng câu hỏi có trạng thái bản quyền **Đủ quyền công khai** |
| **Trình tự làm bài** | Theo bài tập giáo viên giao; phiên bản đề được ghim cố định | Làm bài chẩn đoán nhanh (8–12 câu), sau đó gợi ý câu hỏi thích ứng |
| **Vai trò giáo viên** | Có giáo viên giao bài, rà soát chấm tiêu chí và xem bản đồ lớp | Không có giáo viên giám sát |
| **Tính chất đánh giá** | Luyện tập thường xuyên là mặc định; có thể đánh dấu đánh giá định kỳ nếu giáo viên chọn | Chỉ phục vụ luyện tập thường xuyên (không chấm điểm chính thức) |
| **Thời hạn lưu dữ liệu** | Theo chính sách nhà trường (mặc định 24 tháng) | Phiên khách lưu tối đa 12 tháng |

---

### 3.4. Bốn nhóm câu hỏi cốt lõi

Mỗi câu hỏi khi xuất bản **bắt buộc thuộc một trong bốn nhóm chính** dưới đây. Hệ thống sẽ từ chối xuất bản nếu thiếu nhóm câu hỏi, bảng tiêu chí chấm không khớp với nhóm, hoặc câu hỏi kỹ năng nghiên cứu nhưng không chỉ rõ biến số cần đo.

| Nhóm câu hỏi | Mã đối chiếu | Mục đích & Bằng chứng yêu cầu | Cách chấm mặc định |
|---|---|---|---|
| **1. Kiểm tra khái niệm** | `CONCEPT_CHECK` | Kiểm tra khả năng phân biệt, nhận diện đúng bản chất khái niệm (không chỉ thuộc lòng câu chữ) | Chấm tự động chính xác theo đáp án |
| **2. Nhận diện hiện tượng** | `PHENOMENON_RECOGNITION` | Kiểm tra khả năng quan sát đúng dấu hiệu khoa học từ hình ảnh, video hoặc tình huống | Chấm tự động (trắc nghiệm hoặc chọn điểm trên ảnh) |
| **3. Thực hành nghiên cứu & thực nghiệm** | `RESEARCH_PRACTICE` | Kiểm tra kỹ năng thiết kế thí nghiệm: đo đại lượng nào, thu dữ liệu gì, rút ra kết luận gì | Kết hợp chấm tự động + chấm theo bảng tiêu chí |
| **4. Giải thích hiện tượng** | `PHENOMENON_EXPLANATION` | Kiểm tra khả năng vận dụng khái niệm để giải thích cơ chế bằng lập luận có bằng chứng | AI chấm nháp theo bảng tiêu chí + Giáo viên duyệt |

---

### 3.5. Trải nghiệm làm bài, chấm điểm & Ghi nhận minh chứng

- **Cố định phiên bản đề trong suốt phiên làm bài:** Khi học sinh bấm bắt đầu, hệ thống ghim cố định phiên bản của từng câu hỏi trong phiên đó. Nếu giáo viên hay biên tập viên sửa câu hỏi sau đó, phiên đang làm của học sinh không bị thay đổi đột ngột.
- **Lưu tạm ngoại tuyến, không mất bài khi rớt mạng:** Mọi câu trả lời đều được ghi ngay vào bộ nhớ cục bộ trên trình duyệt trước khi gửi lên máy chủ. Nếu mất mạng, hệ thống tự động thử gửi lại theo chu kỳ giãn dần và đồng bộ đúng thứ tự khi có mạng trở lại.
- **Chống nộp trùng & bảo vệ đáp án:** Nút nộp bài có bước xác nhận nếu còn câu bỏ trống; việc bấm nộp nhiều lần do mạng chậm vẫn chỉ ghi nhận một lần duy nhất. Dữ liệu câu hỏi gửi xuống thiết bị học sinh **tuyệt đối không chứa đáp án chuẩn, đáp án mẫu hay phần giải thích cơ chế**.
- **Chấm điểm khách quan (không dùng AI):** So khớp chính xác với trắc nghiệm một/nhiều lựa chọn, đúng/sai, sắp xếp thứ tự hoặc giá trị số có sai số cho phép.
- **Chấm điểm theo tiêu chí có giáo viên kiểm soát:** Với câu tự luận/giải thích, **LLM bên ngoài (Claude/DeepSeek) qua Cổng điều phối AI** chỉ tạo **bản chấm nháp** (gồm nhận định đạt/chưa đạt từng tiêu chí, trích dẫn đúng câu học sinh đã viết, và `ABSTAIN` nếu không đủ bằng chứng). Giáo viên chỉ cần xác nhận **Đúng/Sai** hoặc **Đạt/Chưa đạt** trên từng tiêu chí (và nhập lý do ngắn tối thiểu 5 ký tự nếu điều chỉnh kết quả) — giáo viên không phải tự nhập các con số tham số kỹ thuật phức tạp.
- **Lưu lịch sử chỉ ghi thêm, không ghi đè:** Mọi điều chỉnh điểm của giáo viên đều tạo ra một bản ghi mới thay thế bản ghi cũ nhưng vẫn giữ nguyên dấu vết lịch sử.
- **Tách bạch hai luồng bằng chứng:**
  - *Luồng Luyện tập thường xuyên:* Cập nhật ngay sau khi học sinh nộp bài để đưa ra mức độ hiểu tham khảo và 3 hành động gợi ý tức thì.
  - *Luồng Đánh giá chính thức:* Chỉ tiếp nhận kết quả câu tự luận sau khi đã có xác nhận của giáo viên và không có cờ bất thường.

---

### 3.6. Chẩn đoán mức độ hiểu & Đề xuất ba hành động tiếp theo

#### Nguyên tắc đánh giá dễ hiểu, không gây áp lực điểm số
Hệ thống kết hợp các mô hình phân tích dữ liệu học tập chạy ẩn phía sau (ước lượng xác suất nắm vững khái niệm theo từng câu trả lời, hiệu chỉnh độ khó câu hỏi khi đủ dữ liệu, kiểm tra kiến thức nền tảng bắt buộc, nhận diện lỗi hiểu nhầm khoa học và chọn câu hỏi tiếp theo phù hợp thời gian). Điểm quan trọng về mặt nghiệp vụ là:

- **Chỉ kết luận khi đủ bằng chứng:** Nếu học sinh mới làm dưới 3 câu hỏi thuộc một khái niệm, hệ thống hiển thị **Chưa đủ dữ liệu**, không vội xếp loại.
- **Hiển thị theo 4 mức độ hiểu (không hiển thị phần trăm, không xếp hạng):**

| Mức độ hiển thị cho người dùng | Điều kiện áp dụng | Ý nghĩa hành động |
|---|---|---|
| **Chưa đủ dữ liệu** | Dưới 3 câu hỏi cho khái niệm (`n < 3`) | Cần làm thêm câu hỏi trước khi đưa ra nhận định |
| **Cần củng cố** | Đủ từ 3 câu trở lên và mức ước lượng thấp (`m < 0,40`) | Ưu tiên đọc lại đúng trang sách/khái niệm nền tảng |
| **Đang hình thành** | Đủ từ 3 câu trở lên và mức ước lượng trung bình (`0,40 ≤ m < 0,70`) | Luyện thêm tình huống sát thực tế và kiểm tra lỗi hiểu nhầm |
| **Vững** | Đủ từ 3 câu trở lên và mức ước lượng cao (`m ≥ 0,70`) | Sẵn sàng chuyển sang câu hỏi mở rộng/chuyển giao sang hiện tượng mới |

*(Lưu ý: Nếu khoảng không chắc chắn của ước lượng còn rộng trên 0,35, hệ thống gắn thêm nhãn **"còn chưa chắc"** để học sinh và giáo viên hiểu rằng cần thêm dữ liệu xác nhận.)*

- **Kiểm tra kiến thức nền trước khi dạy nâng cao:** Nếu một khái niệm nâng cao đòi hỏi kiến thức nền bắt buộc mà mức nắm vững kiến thức nền đang dưới `0,40`, hệ thống sẽ chặn đẩy bài nâng cao và hướng học sinh quay lại củng cố phần nền.
- **Nhận diện hiểu nhầm khoa học thận trọng:** Chỉ hiển thị cảnh báo hiểu nhầm khi hệ thống đạt độ tin cậy từ `0,70` trở lên **và** có ít nhất hai bằng chứng độc lập từ bài làm (hoặc được giáo viên xác nhận).
- **Dừng bài chẩn đoán hợp lý:** Trong Lộ trình Tự luyện, bài chẩn đoán gồm **8–12 câu hỏi**, tập trung tối đa 3 khái niệm, không đặt đồng hồ đếm ngược gây áp lực và tự dừng khi mỗi khái niệm đã có đủ ít nhất 3 câu hoặc chạm trần 12 câu / 8 phút.
- **Tối đa 3 hành động gợi ý sau mỗi phiên làm bài:**
  1. **Đọc lại (*RE_READ*):** Chỉ chính xác trang sách đã được xác minh giải thích khái niệm đang yếu (nếu chưa có trang sách xác minh, hiển thị thẻ tóm tắt khái niệm và ghi rõ *"chưa có trang sách được xác minh"*).
  2. **Mở rộng (*EXTEND*):** Đề xuất 1 câu hỏi vận dụng hoặc hiện tượng mới cùng nguyên lý (không lặp lại bài mở rộng mà học sinh đã hoàn thành trong 14 ngày gần nhất).
  3. **Đặt câu hỏi (*ASK*):** Gợi ý học sinh tự đặt 1 câu hỏi khoa học (bằng văn bản hoặc từ ảnh chụp thực tế); hệ thống phản hồi mang tính hướng dẫn gợi mở theo 5 tiêu chí chất lượng câu hỏi, không chấm điểm.
  - Mỗi loại chỉ hiển thị tối đa **1 hành động**, có nêu rõ lý do và thời gian ước tính; bộ gợi ý hết hạn sau **24 giờ** để luôn tính lại theo kết quả mới nhất. Giáo viên xem được đúng 3 gợi ý này của học sinh và có thể thay bằng hướng dẫn riêng của lớp.

#### Ví dụ minh họa xuyên suốt một phiên luyện tập *(Ví dụ minh họa — không phải dữ liệu học sinh thật)*
> **Bối cảnh:** Học sinh Minh (Lớp 4A) làm bài luyện tập *Bài 5: Cấu tạo và chức năng của động vật* gồm 9 câu hỏi xoay quanh 2 khái niệm: **(1) Cơ quan cảm giác của động vật** và **(2) Bộ phận giúp động vật di chuyển**.
>
> 1. **Khi Minh làm bài:** Trong 5 câu về *Cơ quan cảm giác*, Minh làm đúng 4 câu (ước lượng mức hiểu đạt `0,76`, khoảng tin cậy hẹp). Trong 4 câu về *Bộ phận di chuyển*, Minh trả lời đúng câu nhận biết sự kiện ("cá bơi bằng vây") nhưng trả lời sai 3 câu giải thích thích nghi môi trường (nhầm rằng cấu tạo chân màng của vịt chỉ để đi trên cạn; ước lượng mức hiểu là `0,32`).
> 2. **Hệ thống tổng hợp bằng chứng:**
>    - Khái niệm *Cơ quan cảm giác* (5 câu) → Xếp mức **Vững**.
>    - Khái niệm *Bộ phận di chuyển* (4 câu) → Xếp mức **Cần củng cố**; ghi nhận 2 lần cùng chọn phương án nhiễu về "chân màng vịt" → gắn tín hiệu hiểu nhầm để giáo viên lưu ý.
> 3. **Hệ thống đề xuất đúng 3 hành động cho Minh trong 10 phút tới:**
>    - **Đọc lại (3 phút):** Mở lại *Sách Science Dimensions Lớp 4 – Bài 5, trang 286–287* (phần cấu tạo chân chim nước và vây cá).
>    - **Mở rộng (4 phút):** Vì khái niệm *Cơ quan cảm giác* đã **Vững**, thử trả lời 1 tình huống mới: *"Vì sao dơi có thể bay tìm mồi trong hang tối mà không đâm vào vách đá?"*
>    - **Đặt câu hỏi (3 phút):** *"Quan sát một con vật quanh nhà em (hoặc tải ảnh chụp con vật không có mặt người), em thắc mắc bộ phận nào giúp nó sống được ở môi trường đó?"*
> 4. **Phía Giáo viên:** Trên bản đồ lớp 4A, cô giáo thấy 18/30 học sinh đang ở mức *Cần củng cố* ở khái niệm *Bộ phận di chuyển*, nên dành 10 phút đầu tiết sau cho cả lớp quan sát lại thí nghiệm mô phỏng chân màng.

---

### 3.7. Trình tương tác Hiện tượng (Quan sát → Thắc mắc → Giải thích → Chuyển giao)

Mỗi hiện tượng khoa học là một đối tượng học tập độc lập (gồm phần quan sát được, cơ chế giải thích, các hiểu nhầm thường gặp, hình ảnh/video và câu hỏi dẫn dắt), vận hành qua 4 bước bắt buộc:

- **Bước 1 — Quan sát (*Observe*):** Hiển thị hình ảnh, video ngắn hoặc bảng số liệu kèm 2–3 câu hỏi định hướng quan sát. Tài nguyên hình ảnh/video bắt buộc có văn bản mô tả khoa học, phụ đề và bản ghi lời thoại; không tự động phát (*no autoplay*); ưu tiên tải bản dung lượng nhỏ nhất trước để chạy mượt trên mạng yếu.
- **Bước 2 — Thắc mắc (*Wonder*):** Học sinh ghi lại điều khiến mình tò mò hoặc câu hỏi muốn tìm lời giải; bước này khuyến khích tư duy, không chấm điểm.
- **Bước 3 — Giải thích (*Explain*):** Hiển thị thẻ khái niệm, bảng bằng chứng và khung lập luận khoa học **Nhận định – Bằng chứng – Lý lẽ (CER)**. Phần **cơ chế giải thích chuẩn bị khóa từ phía máy chủ** và chỉ được mở sau khi học sinh đã gửi nhận định của chính mình (không chỉ ẩn tạm bằng giao diện để tránh lộ đáp án).
- **Bước 4 — Chuyển giao (*Transfer*):** Đưa ra một hiện tượng mới nhưng dùng chung nguyên lý khoa học để học sinh tự vận dụng giải thích.
- **Kiểm soát chất lượng tài nguyên:** Hình ảnh hoặc video không phục vụ rõ mục đích quan sát khoa học sẽ bị từ chối ở bước thẩm định.

---

### 3.8. Đặt câu hỏi từ ảnh chụp thực tế (ưu tiên an toàn trẻ em)

- **Kiểm tra sự đồng ý trước khi tải ảnh:** Hệ thống kiểm tra xác nhận đồng ý sử dụng tính năng ảnh của học sinh/phụ huynh và thỏa thuận xử lý dữ liệu của nhà trường trước khi cho phép tải tệp. Nếu chưa có, hệ thống từ chối tải ảnh và mở ngay khung đặt câu hỏi bằng văn bản.
- **Quy trình lọc an toàn nhiều lớp (nguyên tắc *fail-closed*):**
  1. Kiểm tra định dạng hợp lệ và dung lượng tối đa **10 MB**, đưa ảnh vào vùng cách ly riêng.
  2. Tự động xóa toàn bộ siêu dữ liệu ẩn gắn trong ảnh (vị trí GPS, thông tin thiết bị, thời gian chụp – EXIF/XMP).
  3. Quét mã độc.
  4. Kiểm tra nội dung nhạy cảm (NSFW).
  5. **Cổng chặn khuôn mặt người:** Bất kỳ ảnh nào phát hiện có khuôn mặt người sẽ bị **từ chối ngay lập tức** (không tự động cắt ảnh, không lưu giữ, không nhận diện danh tính trong phiên bản đầu).
- **Gợi ý câu hỏi khoa học:** Chỉ những ảnh vượt qua toàn bộ 5 lớp kiểm tra mới được chuyển sang mô hình thị giác để trích xuất các chi tiết quan sát được, khái niệm liên quan và **3 câu hỏi khoa học gợi ý**. Mọi câu chữ đầu ra tiếp tục đi qua bộ lọc thông tin cá nhân và danh sách từ cấm trước khi hiển thị.
- **Quyền kiểm soát của học sinh & thời hạn lưu ảnh:** Học sinh chọn hoặc tự chỉnh sửa một câu hỏi; câu hỏi mặc định ở chế độ riêng tư và có thể gửi cho giáo viên trong lớp. Ảnh gốc và các bản thu nhỏ đều tự động xóa sau tối đa **30 ngày**.
- **Thông báo lỗi an toàn:** Khi ảnh bị từ chối, hệ thống hiển thị thông báo trung tính, dễ hiểu *(ví dụ: "Ảnh chưa dùng được. Em có thể đặt câu hỏi bằng văn bản nhé.")*, không giải thích chi tiết kỹ thuật bộ lọc và luôn giữ nút hỏi bằng chữ ngay bên cạnh.

---

### 3.9. Phân hệ Giáo viên, Lớp học & Các mẫu báo cáo nghiệp vụ

- **Quản lý lớp & giao bài:** Tạo lớp học, nhập danh sách học sinh, cấp mã lớp + mã PIN (hoặc đăng nhập trường), chọn bài theo chương trình/ma trận đề, ghim phiên bản câu hỏi và đặt hạn nộp.
- **Hàng đợi rà soát chấm tiêu chí:** Tập trung các bài tự luận/giải thích cần giáo viên duyệt, sắp xếp theo thời gian chờ và mức độ ưu tiên. Mỗi bài hiển thị rõ: bảng tiêu chí, câu trích dẫn học sinh đã viết, độ tin cậy của bản nháp AI, dấu hiệu hiểu nhầm (nếu có) và cờ bất thường.
- **Bản đồ lỗ hổng kiến thức của lớp (*Class Heatmap*):** Hiển thị phân bố 4 mức độ hiểu của cả lớp theo từng khái niệm để giáo viên thấy ngay phần kiến thức cần giảng lại; **không hiển thị bảng xếp hạng học sinh**. Giáo viên có thể mở xem lại câu hỏi gốc, đáp án, tiêu chí chấm và lịch sử thẩm định của từng câu.

#### 3.9.1. Mẫu Báo cáo Tổng hợp Mức độ Hiểu theo Khái niệm của Lớp *(Ví dụ minh họa — không phải dữ liệu thật)*

Cấu trúc tổng hợp giúp giáo viên nhìn nhanh bức tranh toàn lớp sau một bài luyện tập (ví dụ: Lớp 4A – 30 học sinh – Bài 5: Cấu tạo và chức năng của động vật):

| Chủ đề / Khái niệm | Số HS đã làm | Vững | Đang hình thành | Cần củng cố | Chưa đủ dữ liệu | Lỗi hiểu nhầm nổi bật | Gợi ý ưu tiên cho lớp |
|---|---:|---:|---:|---:|---:|---|---|
| **Cơ quan cảm giác động vật** | 30 | 21 | 6 | 2 | 1 | Không đáng kể | Giao thêm câu mở rộng về giác quan đặc biệt |
| **Bộ phận di chuyển & thích nghi** | 30 | 5 | 7 | 18 | 0 | Nhầm cấu tạo chân màng chỉ để đi trên cạn (14 HS) | Giảng lại trang 286–287; cho quan sát hiện tượng chim nước |
| **Cấu tạo bên trong (hô hấp)** | 28 | 10 | 11 | 5 | 2 | Nhầm mang cá hoạt động giống phổi trên cạn (6 HS) | Thảo luận nhóm 5 phút trước khi sang Bài 6 |

#### 3.9.2. Mẫu Báo cáo Chi tiết Tiến độ & Hành động Gợi ý theo Học sinh *(Ví dụ minh họa — không phải dữ liệu thật)*

| Mã HS | Họ và tên | Trạng thái bài | Số câu đã làm | Câu chờ GV duyệt | Khái niệm mức "Vững" | Khái niệm mức "Cần củng cố" | 3 Hành động hệ thống đang gợi ý |
|---|---|---|---:|---:|---|---|---|
| HS01 | Nguyễn Gia Minh | Đã nộp | 9/9 | 1 | Cơ quan cảm giác | Bộ phận di chuyển | Đọc lại tr.286–287 · Mở rộng (Dơi) · Đặt câu hỏi |
| HS02 | Trần Bảo An | Đã nộp | 9/9 | 0 | Cơ quan cảm giác; Bộ phận di chuyển | *(Không có)* | Mở rộng (Cá heo) · Đặt câu hỏi từ hiện tượng |
| HS03 | Lê Khánh Vy | Đang làm dở | 5/9 | 0 | *(Chưa đủ dữ liệu)* | *(Chưa đủ dữ liệu)* | Tiếp tục hoàn thành 4 câu còn lại |

#### 3.9.3. Mẫu Báo cáo Độ phủ Kho Câu hỏi theo Ma trận Đề *(Ví dụ minh họa — dùng cho Studio biên soạn)*

| Mục tiêu học tập (LO) | Minh chứng thành công (SE) | Kiểm tra khái niệm (Định mức: 2) | Nhận diện hiện tượng (Định mức: 2) | Thực hành nghiên cứu (Định mức: 2) | Giải thích hiện tượng (Định mức: 2) | Điểm neo sách | Trạng thái sẵn sàng |
|---|---|---:|---:|---:|---:|---|---|
| **G4-U5-LO1:** Giải thích vai trò bộ phận bên ngoài giúp động vật tồn tại | Đã duyệt | 4/2 *(Đủ)* | 2/2 *(Đủ)* | 2/2 *(Đủ)* | 2/2 *(Đủ)* | Tr. 286–287 | **Sẵn sàng xuất bản** |
| **G4-U5-LO2:** Mô tả quá trình tiếp nhận tín hiệu qua giác quan | Đã duyệt | 3/2 *(Đủ)* | 1/2 *(Thiếu 1)* | 0/2 *(Thiếu 2)* | 1/2 *(Thiếu 1)* | Tr. 294–295 | **Cần bổ sung 4 câu** |
| **G4-U5-LO3:** So sánh cơ quan hô hấp ở môi trường nước và cạn | *Chưa có SE* | 2/2 | 0/2 | 0/2 | 0/2 | *Chưa xác minh* | **Bị chặn (thiếu SE & neo sách)** |

---

### 3.10. Quản trị hệ thống & Vận hành

- **Cách ly dữ liệu theo đơn vị (nhà trường):** Quản lý danh mục trường học, lớp học, tài khoản và phân quyền chặt chẽ; dữ liệu của trường này được cô lập hoàn toàn với trường khác ngay từ tầng cơ sở dữ liệu.
- **Bật/tắt tính năng an toàn:** Mọi tính năng thử nghiệm (như tải ảnh hỏi khoa học, mở Lộ trình Tự luyện) đều quản lý tập trung phía máy chủ và ghi nhật ký mỗi lần bật/tắt.
- **Xử lý tác vụ nền bền vững:** Các tác vụ nặng (nhập tệp, kiểm tra chất lượng câu hỏi, nén ảnh/video, chấm nháp AI, tính gợi ý, kiểm duyệt ảnh, xóa dữ liệu hết hạn) chạy qua hàng đợi có khóa chống chạy trùng, tự thử lại khi gặp lỗi tạm thời và chuyển lỗi kéo dài sang danh sách cần đội vận hành xử lý.
- **Cổng quản lý AI tập trung:** Điều phối mô hình theo loại tác vụ, kiểm tra chặt định dạng kết quả AI trả về, lưu kết quả dùng lại để tiết kiệm chi phí, khóa tự động khi chạm hạn mức ngân sách và chuyển sang phương án dự phòng khi dịch vụ AI gián đoạn.

---

## 4. YÊU CẦU PHI CHỨC NĂNG

### 4.1. Bảo mật & Cách ly dữ liệu
- **Cô lập dữ liệu bắt buộc ở tầng cơ sở dữ liệu:** Áp dụng cơ chế bảo mật theo từng dòng dữ liệu (*Row-Level Security – RLS*) cho mọi truy vấn theo mã trường học; truy cập chéo sang dữ liệu trường khác trả về không tìm thấy (404).
- **Xác thực & bảo vệ phiên đăng nhập:** Sử dụng đăng nhập chuẩn (OIDC) cho giáo viên/quản trị viên; phiên đăng nhập an toàn, chống giả mạo yêu cầu (CSRF), chính sách bảo mật nội dung chỉ cho phép tải tài nguyên từ nguồn tin cậy, không chạy mã nhúng bên thứ ba.
- **Tách biệt phiên khách:** Phiên dùng thử của Lộ trình Tự luyện chỉ gắn với tên miền công khai, không chia sẻ sang khu vực quản trị hoặc lớp học.
- **Không lưu lộ thông tin nhạy cảm:** Không ghi khóa bí mật hay dữ liệu cá nhân vào nhật ký lỗi hệ thống; giới hạn kích thước yêu cầu gửi lên.

### 4.2. Quyền riêng tư & An toàn dữ liệu trẻ em
- **Điều kiện tiên quyết trước khi dùng dữ liệu thật:** Phải hoàn thiện hồ sơ Đánh giá tác động dữ liệu (DPIA), Thỏa thuận xử lý dữ liệu (DPA), sổ ghi nhận sự đồng ý của phụ huynh/nhà trường và quy trình xử lý sự cố rò rỉ dữ liệu.
- **Bảo vệ danh tính trẻ em:** Không có hồ sơ công khai, không nhắn tin giữa học sinh, không bảng xếp hạng, không nhận diện khuôn mặt hay phân tích cảm xúc từ ảnh.
- **Thời hạn lưu trữ và chứng nhận xóa dữ liệu:** Phiên khách lưu 12 tháng; dữ liệu lớp học mặc định lưu 24 tháng (theo chính sách trường); ảnh học sinh tải lên lưu tối đa 30 ngày. Mọi lệnh xóa dữ liệu theo yêu cầu hoặc hết hạn đều tạo biên nhận xác nhận xóa.

### 4.3. Khả năng tiếp cận & Tối ưu cho thiết bị phổ thông, mạng yếu
- **Chuẩn tiếp cận WCAG 2.2 mức AA:** Hỗ trợ đầy đủ thao tác bằng bàn phím, quản lý tiêu điểm rõ ràng, hỗ trợ trình đọc màn hình cho trạng thái tiến độ (ví dụ: *"Câu 3 trên 10"*), vùng bấm tối thiểu `44×44 px` cho màn hình cảm ứng, không dùng màu sắc làm tín hiệu phân biệt duy nhất và tôn trọng chế độ giảm chuyển động của thiết bị.
- **Hoạt động ổn định trên điện thoại phổ thông & mạng chập chờn:** Tải phiên bản ảnh/video nhẹ nhất trước, luôn có ảnh tĩnh đại diện và mô tả chữ dự phòng để học sinh vẫn hoàn thành được bài luyện tập ngay cả khi video không tải được; luồng hỏi từ ảnh luôn có lối đi thay thế bằng văn bản.

### 4.4. Hiệu năng & Độ tin cậy vận hành
- **Mục tiêu tốc độ phản hồi *(Mục tiêu thiết kế — cần đo kiểm ở giai đoạn thử nghiệm)*:**
  - Thời gian tải dữ liệu một câu hỏi (phân vị 95%): **dưới 300 mili-giây**.
  - Thời gian phản hồi các thao tác trong phiên làm bài (phân vị 95%): **dưới 500 mili-giây**.
  - Thời gian mở trang khái niệm công khai (phân vị 95%): **dưới 1 giây** ở quy mô thử nghiệm.
- **Chính sách lưu đệm (cache) hợp lý:** Trang khái niệm công khai lưu đệm trên mạng phân phối nội dung (CDN) 60 giây; dữ liệu câu hỏi lưu riêng 5 phút; kết quả làm bài và phiên học sinh tuyệt đối không lưu đệm trung gian (`no-store`).
- **Sao lưu & phục hồi:** Thực hiện sao lưu dữ liệu định kỳ và diễn tập khôi phục thực tế trước khi vận hành; mọi thay đổi cấu trúc cơ sở dữ liệu đều phải có mã kiểm tra toàn vẹn và đảm bảo không phá vỡ dữ liệu cũ.

### 4.5. Khả năng truy vết & Tái lập quyết định
- Mọi quyết định chọn câu hỏi, ước lượng mức hiểu, chấm nháp AI và đề xuất hành động đều ghi lại đầy đủ: phiên bản quy tắc áp dụng, mã băm dữ liệu đầu vào, hạt giống ngẫu nhiên, phiên bản mô hình AI và phiên bản câu lệnh (*prompt*).
- Trong vòng **30 ngày**, khi chạy tái lập lại với cùng bộ dữ liệu đầu vào, hệ thống phải cho ra cùng thứ tự câu hỏi, cùng bộ gợi ý hành động và kết quả chấm nằm trong sai số cho phép.

---

## 5. CHỈ SỐ THEO DÕI, NGHIỆM THU & CỔNG KIỂM DUYỆT

### 5.1. Hệ thống chỉ số theo dõi chất lượng

| Nhóm | Chỉ số | Cách đo / Định nghĩa | Hiện trạng *(đã đo trên bộ tài liệu thiết kế)* | Mục tiêu dự kiến *(cần hiệu chỉnh khi thử nghiệm)* |
|---|---|---|---|---|
| **Nội dung** | Tỷ lệ câu hỏi có đáp án | Số câu có đáp án/tiêu chí hợp lệ ÷ Tổng câu hỏi | **0 / 1.640** câu | **100%** cho bộ đề đưa vào thử nghiệm |
| **Nội dung** | Tỷ lệ mục tiêu học tập có minh chứng thành công | Số LO có ít nhất 1 SE được duyệt ÷ Tổng LO | **1 / 546** dòng | **100%** cho các bài học đưa vào thử nghiệm |
| **Nội dung** | Độ phủ ma trận đề | Số ô ma trận đạt định mức ÷ Tổng số ô | Chưa có bộ đề hoàn chỉnh | **≥ 80%** |
| **Nội dung** | Độ phủ điểm neo đọc sách | Khái niệm yếu có trang sách xác minh ÷ Tổng khái niệm | Chưa đo được | **≥ 60%** |
| **Thẩm định** | Thời gian duyệt nội dung (SLA) | Thời gian từ khi tạo ứng viên đến lúc có quyết định duyệt | Chưa vận hành | **≤ 48 giờ** (ưu tiên) / **≤ 5 ngày** (thường) |
| **Luyện tập** | Tỷ lệ hoàn thành phiên làm bài | Phiên đã nộp ÷ Phiên đã bắt đầu | Chưa có dữ liệu thật | Đo và đặt chuẩn trong đợt thử nghiệm |
| **Luyện tập** | Tỷ lệ mở hành động gợi ý | Số gợi ý học sinh bấm mở ÷ Số gợi ý hiển thị | Chưa có dữ liệu thật | **≥ 40%** |
| **Chất lượng** | Độ đồng thuận mức độ hiểu với giáo viên | Tỷ lệ mức hiểu hệ thống khớp đánh giá độc lập của giáo viên | Chưa có dữ liệu thật | **≥ 70%** |
| **Chất lượng** | Độ đồng thuận chấm tiêu chí | Tỷ lệ bản nháp AI khớp giáo viên trên mẫu chấm chéo | Chưa có dữ liệu thật | Đo và hiệu chỉnh trong đợt thử nghiệm |
| **An toàn** | Số ảnh không an toàn lọt qua kiểm duyệt | Ảnh chứa khuôn mặt/nội dung nhạy cảm đi qua cổng lọc | Chưa vận hành | **0** *(tuyệt đối)* |
| **An toàn** | Tỷ lệ phiên tải ảnh có xác nhận đồng ý | Phiên tải ảnh có bản ghi đồng ý hợp lệ ÷ Tổng phiên | Chưa vận hành | **100%** *(tuyệt đối)* |
| **Chi phí** | Chi phí AI bình quân mỗi phiên | Tổng chi phí gọi mô hình AI ÷ Tổng phiên luyện tập | Chưa vận hành | **≤ 0,03 USD (≈766 VNĐ)/phiên**; theo dõi riêng dòng chấm rubric |
| **Vận hành** | Tỷ lệ tái lập quyết định thành công | Số lần tái lập trong 30 ngày cho kết quả khớp ÷ Tổng lần thử | Chưa vận hành | **100%** |

### 5.2. Nguyên tắc nghiệm thu tính năng & 8 cổng kiểm duyệt nội dung

Một tính năng chỉ được nghiệm thu đạt yêu cầu khi có đủ **4 yếu tố**: (1) Yêu cầu nêu rõ mức độ bắt buộc, (2) Kịch bản kiểm chứng cụ thể (kiểm thử tự động, kiểm thử trình duyệt hoặc kiểm tra dữ liệu), (3) Hành vi xử lý khi gặp lỗi kèm thông báo tiếng Việt dễ hiểu, và (4) Bằng chứng kiểm chứng lưu lại được (tệp kết quả, nhật ký hoặc báo cáo).

Riêng đối với **kho nội dung**, mọi câu hỏi/hiện tượng trước khi đến tay học sinh phải đi qua đủ **8 cổng kiểm duyệt độc lập** — tuyệt đối không gộp chung thành một nút "hợp lệ" duy nhất:

| Cổng | Tên cổng kiểm duyệt | Yêu cầu & Bằng chứng bắt buộc | Người chịu trách nhiệm |
|---|---|---|---|
| **G1** | **Bản quyền** | Hồ sơ bản quyền cho từng tệp nguồn; xác nhận riêng cho quyền công khai | Người phụ trách bản quyền |
| **G2** | **Nguồn gốc** | Mã băm tệp gốc và vị trí trích xuất cho mọi ứng viên câu hỏi | Bộ nhập liệu / Biên soạn |
| **G3** | **Chương trình** | Mục tiêu học tập, minh chứng thành công và **liên kết bài học mặc định** đã duyệt (liên kết khái niệm nếu có; thiếu thì dùng `LESSON_FALLBACK`) | Người phụ trách chương trình |
| **G4** | **Khoa học** | Xác nhận nội dung hoàn toàn chính xác về mặt khoa học | Người thẩm định nội dung |
| **G5** | **Đánh giá** | Đủ nhóm câu hỏi, đáp án/bảng tiêu chí và giải thích phương án nhiễu | Người thẩm định nội dung |
| **G6** | **Tiếp cận** | Có mô tả ảnh, phụ đề và ngôn ngữ phù hợp lứa tuổi tiểu học | Trưởng nhóm nội dung |
| **G7** | **Trùng lặp** | Vượt qua kiểm tra trùng hoàn toàn và gần trùng | Hệ thống tự động |
| **G8** | **Xuất bản** | Có tên người duyệt, số phiên bản cố định và phạm vi hiển thị rõ ràng | Người thẩm định + Quản trị |

---

## 6. KIẾN TRÚC, HẠ TẦNG KỸ THUẬT & QUY MÔ THAM CHIẾU

### 6.1. Bảng các thành phần hệ thống & định hướng hạ tầng năm đầu

Hệ thống được thiết kế theo nguyên tắc **tinh gọn – dễ bảo trì – tối ưu chi phí** cho đội ngũ nhỏ (2–5 kỹ sư), tránh dựng sớm các cụm hạ tầng phức tạp chưa cần thiết.

| STT | Thành phần | Vai trò & Đặc tả kỹ thuật | Phạm vi sử dụng năm đầu |
|---:|---|---|---|
| 1 | **Ứng dụng Web & API hợp nhất** | Kiến trúc nguyên khối chia rõ các phân hệ độc lập (nghiệp vụ, giao diện web, cổng API, dữ liệu, tích hợp AI) | Triển khai duy nhất một khối ứng dụng dễ vận hành |
| 2 | **Cơ sở dữ liệu PostgreSQL** | Lưu toàn bộ nội dung, phiên làm bài, bằng chứng học tập, hàng đợi tác vụ nền, tìm kiếm toàn văn và cô lập dữ liệu từng trường (RLS) | Dùng làm nguồn dữ liệu trung tâm duy nhất |
| 3 | **Kho lưu trữ tệp (*Object Storage*)** | Lưu hình ảnh, video hiện tượng, các bản nén dung lượng thấp và vùng cách ly kiểm duyệt ảnh học sinh | Có thể dùng lưu trữ cục bộ ở giai đoạn thử nghiệm, S3 khi mở rộng |
| 4 | **Nhóm tiến trình nền (*Worker Pool*)** | Xử lý bất đồng bộ: nhập tệp, nén ảnh/video, kiểm duyệt ảnh, chấm nháp AI, tính gợi ý và tự động xóa dữ liệu hết hạn | Một cụm xử lý chung nhiều loại tác vụ |
| 5 | **Mạng phân phối nội dung (CDN)** | Tăng tốc tải trang khái niệm công khai và ảnh/video hiện tượng cho học sinh dùng mạng di động | Áp dụng cho tài nguyên công khai |
| 6 | **Cổng điều phối AI (*AI Gateway*)** | Chỉ gọi **LLM bên ngoài** (Claude/DeepSeek) theo nhiệm vụ; schema JSON đóng, nhiệt độ 0 cho chấm/ánh xạ, trích dẫn nguyên văn, `ABSTAIN`, phiên bản model/prompt, cache theo hash, trần ngân sách và fallback khi nhà cung cấp lỗi | Gọi dịch vụ AI ngoài có kiểm soát; không huấn luyện/fine-tune/GPU nội bộ |

> **Các thành phần chủ động KHÔNG triển khai trong năm đầu** để tránh đội chi phí và gánh nặng vận hành: bộ nhớ đệm rời (Redis), hàng đợi tin nhắn rời (Kafka/RabbitMQ), cụm tìm kiếm riêng (Elasticsearch), cơ sở dữ liệu vector rời (`pgvector`) và cơ chế chạy ngoại tuyến phức tạp vượt quá nhu cầu lưu bài làm.

### 6.2. Quy mô phục vụ & Ước tính chi phí AI *(Số liệu lập kế hoạch)*

| Hạng mục | Quy mô Thử nghiệm (*Pilot*) | Quy mô Năm đầu (*Year 1*) |
|---|---:|---:|
| **Quy mô người học** | 2.000 học sinh | 20.000 người dùng/tháng (2.000 người dùng/ngày) |
| **Số phiên luyện tập / người / tháng** | 8 phiên | 8 phiên |
| **Số câu hỏi / phiên** | 10 câu | 10 câu |
| **Tỷ lệ câu hỏi cần AI hỗ trợ chấm nháp** | 20% | 20% |
| **Tỷ lệ phiên có sử dụng tính năng hỏi từ ảnh** | 5% | 5% |
| **Số câu AI sinh đề / ánh xạ mới mỗi tháng** | 2.000 / 200 câu | 2.000 / 200 câu |
| **Tỷ lệ phiên có phản hồi câu hỏi (A9)** | 10% | 10% |
| **Ước tính chi phí AI hàng tháng (BASE)** | **431,02 USD / tháng**<br>*(khoảng 23,80–1.239,79 USD)* | **3.978,01 USD / tháng**<br>*(khoảng 223,79–11.288,21 USD)* |
| **Chi phí AI một lần (backfill ánh xạ + soạn rubric/đáp án)** | **30,07 USD** | **30,07 USD** |

*(Ghi chú: Con số chi phí AI ở trên là **ước tính lập kế hoạch** từ giả định token và đơn giá minh họa của LLM bên ngoài; chưa gồm tên miền, máy chủ VPS, chi phí rà soát của giáo viên và chưa phải báo giá. Giá nhà cung cấp phải được xác minh trước khi chốt ngân sách. Không có chi phí huấn luyện/fine-tune/GPU trong giai đoạn này. Quy mô 20.000 MAU × 8 phiên/tháng ≈ 5.300 phiên/ngày, cao hơn 2.000 DAU; cần chốt MAU/DAU trước khi chốt chi phí AI.)*

---

## 7. LỘ TRÌNH TRIỂN KHAI DỰ ÁN

Tổng thời gian dự kiến khoảng **20–26 tuần** với đội ngũ tham chiếu gồm **2–3 kỹ sư phần mềm và 1 trưởng nhóm nội dung** (công tác biên soạn và thẩm định nội dung chạy song song). Đây là kế hoạch ước lượng để phân bổ nguồn lực, không phải cam kết cố định trước khi chốt đội ngũ và tài nguyên nội dung.

| Giai đoạn | Thời lượng dự kiến | Phạm vi triển khai chính | Điều kiện hoàn thành để chuyển giai đoạn |
|---|---|---|---|
| **S0 — Nền tảng cốt lõi** | 3–4 tuần | Cấu trúc dữ liệu nội dung, phiên bản câu hỏi, 2 chỉ mục tra cứu, khung làm bài, chấm tự động và sổ ghi bằng chứng | Một câu hỏi truy xuất được qua cả hai lối vào; phiên chạy thử tạo được bản ghi bằng chứng bất biến |
| **S1 — Lộ trình Lớp học** | 3–4 tuần | Tạo lớp, giao bài ghim phiên bản, lưu tạm/khôi phục khi mất mạng, màn hình kết quả và bản đồ lớp | Mô phỏng hoàn tất 2 lớp × 30 học sinh không mất câu trả lời nào |
| **S2 — Hệ thống Gợi ý hành động** | 2–3 tuần | Điểm neo đọc sách, bộ máy đề xuất 3 hành động, thẻ khái niệm và khung đặt câu hỏi bằng văn bản | Mọi phiên làm bài đều sinh tối thiểu 1 hành động truy vết được lý do; đo được độ phủ điểm neo sách |
| **S3 — Lộ trình Tự luyện** | 3 tuần | Không gian công khai, phiên khách, bài chẩn đoán nhanh, sơ đồ trang và tập câu hỏi đủ quyền công khai | Người dùng khách hoàn thành bài chẩn đoán, nhận gợi ý và gộp được lịch sử một lần khi tạo tài khoản |
| **S4 — Trình Hiện tượng** | 3–4 tuần | Quản lý đối tượng hiện tượng, nén ảnh/video, trình tương tác 4 bước, phụ đề và chế độ mạng yếu | Đạt chuẩn tiếp cận WCAG AA; hoàn thành tốt trên mạng yếu; có tối thiểu 10 hiện tượng đã qua thẩm định |
| **S5 — Hỏi khoa học từ ảnh** | 3–4 tuần | Vùng cách ly, lọc an toàn & chặn khuôn mặt, AI gợi ý câu hỏi, phản hồi hướng dẫn và hàng đợi giáo viên | Vượt qua bộ kiểm thử tấn công ảnh giả lập; **0 ảnh không an toàn lọt qua** |
| **S6 — Studio Biên soạn** | 3–4 tuần | Bộ nhập tệp Word/Excel/Google Forms, ma trận đề, 10 quy tắc kiểm tra tự động và hàng đợi thẩm định | Nhập thử 200 dòng câu hỏi đạt tỷ lệ tự động khớp ≥ 90%; mọi lỗi đều chỉ rõ dòng và trường sai |

> **Đề xuất phạm vi thử nghiệm nội bộ đầu tiên (Pilot):**
> Triển khai trước trên **Lớp 4, Bài 5: Cấu tạo và chức năng của động vật (*Animal Structure and Function*)** — bài học đã tách sẵn 53 đề câu hỏi (riêng Lớp 4 có 429 đề câu hỏi) để hoàn thiện đáp án, minh chứng thành công và 8–12 hiện tượng mẫu. Tài liệu *Science Dimensions* chỉ sử dụng nội bộ sau khi có xác nhận pháp lý; riêng **Lộ trình Tự luyện công khai** cần biên soạn mới hoặc dùng nguồn có giấy phép mở với quy mô khởi điểm **40–60 câu hỏi**.
>
> **Trước khi chạy pilot:** chạy backfill ánh xạ toàn bộ 1.640 câu hỏi hiện có tới **bài học mặc định** (bắt buộc) và **chủ đề/khái niệm** (bổ sung) bằng LLM bên ngoài; giáo viên xác nhận từng liên kết. Đây là điều kiện dữ liệu đầu vào cho S1, không phải công việc huấn luyện model.

---

## 8. QUẢN TRỊ RỦI RO & CÁC GIẢ ĐỊNH TRIỂN KHAI

### 8.1. Nhận diện rủi ro chính & Biện pháp giảm thiểu

| STT | Rủi ro | Mức độ ảnh hưởng | Biện pháp giảm thiểu |
|---:|---|---|---|
| 1 | **Bản quyền bộ tài liệu hiện có chưa được xác minh** | Không thể mở công khai; có nguy cơ phải loại bỏ tài liệu vi phạm | Áp dụng cổng bản quyền độc lập (G1); biên soạn nội dung gốc hoặc dùng tài liệu giấy phép mở cho Lộ trình Tự luyện |
| 2 | **Kho hiện có 0 đáp án và chỉ 1 minh chứng thành công** | Không thể chấm điểm tự động và lập ma trận đề đáng tin cậy | Tổ chức bổ sung đáp án/SE có thẩm định 2 lớp; khóa chặt không xuất bản câu hỏi thiếu đáp án |
| 3 | **Chưa có thư viện hiện tượng (0 hiện tượng)** | Bài luyện tập dễ quay về kiểu trắc nghiệm học thuộc lòng | Biên soạn ưu tiên 8–12 hiện tượng cho bài thử nghiệm; chỉ duyệt hình ảnh/video có mục đích quan sát rõ ràng |
| 4 | **Mô hình phân tích kém chính xác khi dữ liệu còn ít** | Đề xuất sai lệch, làm giảm niềm tin của giáo viên và học sinh | Dùng quy tắc đơn giản đáng tin cậy ở giai đoạn đầu; hiển thị "Chưa đủ dữ liệu" khi dưới 3 câu; giữ bước giáo viên rà soát |
| 5 | **Năng lực người thẩm định nội dung bị quá tải** | Tồn đọng câu hỏi chờ duyệt, chậm tiến độ ra mắt | Giới hạn phạm vi thử nghiệm trên 1 bài học nhỏ trước; quản lý bằng hàng đợi ưu tiên và cam kết thời gian duyệt |
| 6 | **Lộ trình Tự luyện công khai bị lạm dụng tự động** | Tăng đột biến chi phí AI hoặc phát sinh rủi ro an toàn | Giới hạn số lượt thao tác theo phiên khách và địa chỉ mạng; đặt trần ngân sách AI; chỉ mở nội dung công khai |
| 7 | **Học sinh tải lên ảnh nhạy cảm hoặc có khuôn mặt** | Sự cố nghiêm trọng về quyền riêng tư và an toàn trẻ em | Thiết kế kiểm duyệt nhiều lớp chặn tuyệt đối; từ chối ngay ảnh có mặt người; luôn giữ lối hỏi bằng văn bản |
| 8 | **Giáo viên và học sinh không dùng các hành động gợi ý** | Đầu tư hệ thống gợi ý nhưng không mang lại giá trị thực tế | Đo lường trực tiếp tỷ lệ mở gợi ý trong đợt thử nghiệm; cho phép giáo viên thay thế bằng hướng dẫn lớp |
| 9 | **Hàng đợi rà soát rubric quá tải** | 20% bài tự luận cần giáo viên duyệt; ở quy mô năm đầu có thể lên hàng nghìn giờ/tháng | Duyệt theo ngưỡng tin cậy (100% ca thấp + mẫu ngẫu nhiên 5–10% ca cao); đặt trần số bài/giáo viên/ngày; đo thời gian duyệt thực tế |
| 10 | **Trôi giá hoặc đổi phiên bản model của nhà cung cấp** | Chi phí có thể tăng gấp đôi; hành vi chấm thay đổi giữa các phiên bản | Hợp đồng/đơn giá rõ ràng; ghim model/prompt version; cache và replay; hiệu chỉnh lại trên bộ chuẩn khi đổi model |

### 8.2. Các giả định lập kế hoạch & Điều kiện cần rà soát lại

Mọi mục dưới đây là **giả định làm việc**, không phải sự thật đã xác minh. Nếu điều kiện mở lại xảy ra, nhóm sản phẩm phải rà soát lại thiết kế tương ứng:

| Mã | Giả định hiện tại | Điều kiện phải rà soát lại thiết kế |
|---|---|---|
| **A1** | Giáo viên có quyền sử dụng tài liệu *Science Dimensions* trong phạm vi lớp học, nhưng chưa chắc có quyền phát hành công khai | Chủ sở hữu bản quyền phản đối hoặc hệ thống mở rộng ra ngoài phạm vi lớp được cấp phép |
| **A2** | Tên `chamhoctomo` chỉ là tên dự kiến, chưa hoàn tất đăng ký nhãn hiệu hay tên miền | Tra cứu nhãn hiệu không hợp lệ hoặc tên miền không đăng ký được |
| **A3** | Đợt phát hành đầu phục vụ bậc Tiểu học (lớp 1–5), thử nghiệm tại Lớp 4 Bài 5 (độ tuổi 9–11); bậc THCS (lớp 6–9) thuộc giai đoạn sau | Trường thử nghiệm chọn khối lớp hoặc chương trình khác |
| **A4** | Phần lớn học sinh sử dụng điện thoại thông minh với kết nối mạng không ổn định | Dữ liệu thực tế cho thấy học sinh chủ yếu học trên máy tính bàn tại phòng máy |
| **A5** | Mã nguồn nền tảng hiện có phù hợp để mở rộng thay vì viết lại hoàn toàn từ đầu | Cấu trúc dữ liệu hiện tại không đáp ứng được mô hình Hiện tượng và hai chỉ mục tra cứu |
| **A6** | Giao diện chính sử dụng tiếng Việt; giữ lại thuật ngữ khoa học tiếng Anh khi thuộc từ vựng bài học | Triển khai cho trường quốc tế hoặc song ngữ hoàn toàn |
| **A7** | Google Classroom chỉ là kênh gửi liên kết bài tập, chưa cần tích hợp đồng bộ sâu | Nhà trường yêu cầu bắt buộc đồng bộ danh sách lớp và sổ điểm tự động |
| **A8** | "Một web cho hai nhóm" nghĩa là dùng chung kho nội dung và bộ máy làm bài, tách biệt lối vào và phân quyền | Lộ trình Tự luyện cần tách thành một sản phẩm độc lập hoàn toàn |
| **A9** | Tính năng hỏi từ ảnh chỉ dùng để luyện tập thường xuyên, không chấm điểm và không định danh | Giáo viên yêu cầu đưa câu hỏi từ ảnh vào chấm điểm định kỳ |
| **A10** | Ngân sách chi cho AI có giới hạn nên bắt buộc đo lường, lưu đệm dùng lại và đặt trần chi phí | Có nguồn tài trợ không giới hạn cho vận hành AI |
| **A11** | Đội ngũ thực hiện gồm 2–5 kỹ sư và 1 trưởng nhóm nội dung | Quy mô nhân sự thay đổi đáng kể |
| **A12** | Mọi kết quả kiểm thử hiện tại chỉ là dữ liệu mô phỏng, không phải kết quả học sinh thực tế | Có báo cáo thử nghiệm thực tế tại trường được kiểm toán độc lập |

---

## 9. RANH GIỚI TRUYỀN THÔNG (NHỮNG TUYÊN BỐ KHÔNG ĐƯỢC PHÉP)

Nhằm đảm bảo tính trung thực khoa học, pháp lý và bảo vệ uy tín dự án, mọi tài liệu giới thiệu, trang web và bài trình bày **bắt buộc tuân thủ ranh giới sau** cho đến khi có bằng chứng xác thực tương ứng:

| Được phép trình bày | Tuyệt đối KHÔNG được tuyên bố (khi chưa có bằng chứng) |
|---|---|
| "Hệ thống luyện tập được thiết kế cho môn Khoa học Lớp 4" | "Đối tác chính thức của Science Dimensions" hoặc "Được HMH chứng nhận" |
| "AI hỗ trợ chấm nháp theo tiêu chí, giáo viên là người quyết định" | "Giáo viên AI", "Tự động chấm điểm chính xác 100%", "Thay thế giáo viên" |
| "Dùng LLM bên ngoài (Claude/DeepSeek) qua cổng kiểm soát" | "Mô hình nội bộ đã huấn luyện", "Fine-tune trên dữ liệu học sinh", "Tự huấn luyện bằng sách" |
| "Tín hiệu luyện tập gợi ý bước học tiếp theo, không phải điểm chính thức" | "Đã được chứng minh giúp cải thiện điểm số / nâng cao kết quả học tập" |
| "Mức độ hiểu ước lượng tham khảo (có ghi rõ số câu đã làm)" | "Đánh giá năng lực chuẩn trắc nghiệm tâm lý" hoặc hiển thị "% hiểu biết" |
| "Nội dung do đội ngũ biên soạn, đang trong quá trình thẩm định" | "Nội dung đã có đầy đủ bản quyền" (khi trạng thái vẫn đang là *Chưa xác minh*) |
| "Bản thiết kế sản phẩm / Kết quả chạy mô phỏng kỹ thuật" | "Đã thử nghiệm thành công tại trường", "Trường học đã chấp nhận", "An toàn tuyệt đối cho trẻ" |
| "Lộ trình Tự luyện đang chuẩn bị kho câu hỏi đủ quyền công khai" | "Lộ trình Tự luyện đã sẵn sàng mở rộng" (khi chưa có bộ đề công khai và cơ chế chống lạm dụng) |

---

## 10. PHỤ LỤC — BẢNG GIẢI THÍCH THUẬT NGỮ

| Thuật ngữ tiếng Việt | Từ gốc / Mã đối chiếu | Giải thích ngắn gọn trong tài liệu này |
|---|---|---|
| **Mục tiêu học tập** | Learning Outcome (`LO`) | Điều học sinh cần làm được sau khi học xong một nội dung |
| **Minh chứng thành công** | Success Evidence (`SE`) | Dấu hiệu cụ thể, quan sát được để xác nhận học sinh đã đạt mục tiêu học tập |
| **Sự kiện** | Fact | Một thông tin khoa học đúng, rời rạc (ví dụ: *"gà mái đẻ trứng"*) |
| **Khái niệm** | Concept | Nhóm đối tượng hoặc mối quan hệ có đặc điểm xác định (ví dụ: *"động vật lưỡng cư"*) |
| **Hiện tượng** | Phenomenon | Sự việc, tình huống quan sát được trong thực tế mà khái niệm khoa học dùng để giải thích |
| **Hiểu sâu** | Understanding | Khả năng vận dụng khái niệm để giải thích, dự đoán hoặc xử lý một hiện tượng mới |
| **Câu hỏi** | Item | Đề bài luyện tập kèm cấu trúc trả lời, đáp án/tiêu chí và phiên bản cố định |
| **Ma trận đề** | Blueprint | Bảng phân bổ câu hỏi theo 4 chiều: Mục tiêu × Nhóm câu hỏi × Độ khó × Hiện tượng |
| **Lộ trình Lớp học** | Class Path | Chế độ luyện tập theo bài giảng/sách trên lớp, do giáo viên giao và quản lý |
| **Lộ trình Tự luyện** | Open Path | Chế độ học sinh tự luyện theo lớp và miền kiến thức, không cần tài khoản trường |
| **Điểm neo đọc sách** | Reading Anchor | Số trang sách cụ thể đã được xác minh giải thích rõ khái niệm liên quan |
| **Hỏi khoa học từ ảnh** | Photo Question | Tính năng học sinh tải ảnh chụp thực tế để đặt câu hỏi tìm hiểu bản chất khoa học |
| **Đánh giá thường xuyên** | Formative | Luyện tập nhẹ nhàng để phát hiện lỗ hổng và định hướng bước học tiếp theo, không chấm điểm chính thức |
| **Đánh giá định kỳ** | Summative | Bài đánh giá có tính chất ghi nhận kết quả học tập, bắt buộc có xác nhận của giáo viên |
| **Minh chứng học tập** | Evidence | Dữ liệu ghi nhận từ bài làm của học sinh dùng làm căn cứ ước lượng mức độ hiểu |
| **KHTN** | Khoa học Tự nhiên | Tên môn học chương trình GDPT bậc THCS (lớp 6–9) — định hướng mở rộng ở giai đoạn sau; đợt phát hành đầu tập trung bậc Tiểu học (lớp 1–5) |
| **LLM bên ngoài** | External LLM | Mô hình ngôn ngữ lớn của nhà cung cấp bên ngoài (Claude/DeepSeek), gọi qua cổng AI; không huấn luyện nội bộ trong giai đoạn này |
| **Liên kết bài học mặc định** | Default lesson link | Liên kết bắt buộc `question → lesson`; dùng làm fallback khi thiếu liên kết khái niệm |
| **Fallback bài học** | Lesson fallback | Khi câu hỏi chưa có liên kết khái niệm, dùng tập khái niệm đã duyệt của bài học để suy ra trọng số bằng chứng |
