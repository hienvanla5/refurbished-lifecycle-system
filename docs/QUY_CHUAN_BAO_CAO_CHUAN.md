# BỘ QUY CHUẨN ĐỊNH DẠNG & TRÌNH BÀY BÁO CÁO HỌC PHẦN (`.docx`)

Tài liệu quy chuẩn chung áp dụng cho toàn bộ các báo cáo học phần / đồ án (chuẩn ICTU), dùng làm căn cứ thiết kế, biên tập và kiểm định trước khi nộp bản Word (`.docx`) và bản in A4.

---

## 1. Thiết lập trang in, khổ giấy & trang bìa

- **Khổ giấy:** A4 (`21,0 × 29,7 cm`).
- **Căn lề chuẩn:** Trái **`3 cm`**, Trên **`2 cm`**, Dưới **`2 cm`**, Phải **`2 cm`**; vùng đầu/chân trang (Header/Footer) khoảng `1,2–1,27 cm`.
- **Trang bìa (Section riêng, ẩn số trang):**
  - Đóng khung viền đôi nét dày–mỏng (`thickThinSmallGap`, tổng độ dày khoảng `2–3 mm`, màu đen `#000000`), **chỉ áp dụng riêng cho trang bìa**, không tràn sang các trang nội dung.
  - Toàn bộ dòng chữ trên trang bìa và logo trường **căn giữa tuyệt đối** (xóa hết thụt lề `left`/`firstLine`).
  - Không gán style `Heading 1` cho chữ `BÁO CÁO` hoặc tên đề tài trên trang bìa để tránh bị kéo vào Mục lục tự động.
  - Ngắt dòng tên đề tài cân đối; khóa khoảng trắng không ngắt (`Non-breaking space`, `\u00A0`) cho các cụm từ ghép quan trọng (ví dụ: `hướng\u00A0đối\u00A0tượng`) ở trang bìa và tiêu đề để không bị rơi lẻ 1 từ sang dòng mới.
  - Bố cục thông tin chuẩn: `ĐẠI HỌC THÁI NGUYÊN` → Tên trường → Khoa → Logo trường → `BÁO CÁO` → Tên học phần / đồ án → Tên đề tài → Bảng GVHD & Danh sách nhóm (Họ tên, Mã SV) → *`Thái Nguyên, tháng ... năm ...`* (in nghiêng, căn giữa).

---

## 2. Cấu trúc phân đoạn (Sections) & đánh số trang

Báo cáo chia tối thiểu **3 Section** rõ ràng:

1. **Section 1 — Trang bìa:** Có khung viền bìa, **không đánh số trang**.
2. **Section 2 — Phần mở đầu:** Gồm `LỜI MỞ ĐẦU`, `PHÂN CÔNG CÔNG VIỆC NHÓM` (bảng thành viên, MSSV, vai trò, nhiệm vụ phụ trách, tỷ lệ `%` đóng góp tổng = `100%`), `MỤC LỤC`, `DANH MỤC HÌNH ẢNH`, `DANH MỤC BẢNG BIỂU` *(và `DANH MỤC TỪ VIẾT TẮT` nếu có)*. Đánh số trang **chữ số La Mã thường (`i, ii, iii...`)**, căn giữa ở chân trang.
3. **Section 3 — Nội dung chính đến hết:** Từ `CHƯƠNG 1` đến hết `KẾT LUẬN`, `TÀI LIỆU THAM KHẢO`, `PHỤ LỤC`. Đánh số trang **chữ số Ả Rập (`1, 2, 3...`) bắt đầu lại từ `1`**, căn giữa ở chân trang.

---

## 3. Quy chuẩn chữ, đoạn văn & chống lạm dụng in đậm

- **Font chữ thống nhất:** **Times New Roman**, màu chữ đen thuần (`#000000`), ngôn ngữ kiểm lỗi tiếng Việt (`vi-VN`).
  - *Ngoại lệ duy nhất:* Khối mã nguồn / cây thư mục dùng font đơn cách (**Consolas**, cỡ `10–11pt`, nền sáng dễ đọc khi in A4).
- **Văn bản thân bài:**
  - Cỡ chữ **`13pt`**, giãn dòng **Multiple `1.3`**, căn đều hai bên (**Justify**), thụt đầu dòng dòng đầu tiên **`1,0 cm`** (trừ danh sách gạch đầu dòng).
  - **Không in đậm 100%** trong toàn bộ đoạn văn thân bài, gạch đầu dòng liệt kê và các ô dữ liệu của bảng (ngoại trừ hàng tổng kết đặc biệt nếu cần nhấn mạnh).
- **Hệ thống tiêu đề phân cấp (chỉ giữ in đậm ở đây, trang bìa và hàng tiêu đề bảng):**
  - **Heading 1** *(Chương / Đề mục lớn đầu mỗi phần)*: Times New Roman **`14pt`**, **IN ĐẬM**, IN HOA, không thụt đầu dòng (`firstLine=0`).
  - **Heading 2** *(Mục `X.Y`)*: Times New Roman **`13pt`**, **IN ĐẬM**, không thụt đầu dòng (`firstLine=0`).
  - **Heading 3** *(Tiểu mục `X.Y.Z`)*: Times New Roman **`13pt`**, **IN ĐẬM + IN NGHIÊNG**, không thụt đầu dòng (`firstLine=0`).

---

## 4. Mục lục, danh mục tự động & bảng biểu

- **Mục lục (`MỤC LỤC`):**
  - Dùng **trường tự động của Word** (`TOC`), giới hạn hiển thị tối đa **3 cấp (`\o "1-3"`)**, tuyệt đối không gõ tay.
  - Chuẩn hóa các style `TOC1` (`left=0`, in đậm), `TOC2` (`left=0,5 cm`, thường), `TOC3` (`left=1,0 cm`, thường) và `TableofFigures` (`left=0, firstLine=0`): đặt `firstLine=0`, tab chấm dẫn căn phải sát lề (`~16 cm`), loại bỏ khoảng tab thụt quá rộng ở cấp đánh số (`numbering.xml` dùng `space` thay vì `tab` dư) để các mục thẳng hàng tuyệt đối với lề trang.
- **Chú thích Hình & Bảng (`Caption`):**
  - Căn giữa, **in nghiêng, KHÔNG in đậm**, không dư dấu `:` ở cuối câu.
  - Chú thích **Bảng** đặt **trên** bảng; chú thích **Hình** đặt **dưới** hình.
  - Đánh số tự động bằng trường `{ SEQ Hình \* ARABIC }` / `{ SEQ Bảng \* ARABIC }` (hoặc đồng bộ theo chương `Hình X.Y` / `Bảng X.Y`) và tạo `DANH MỤC HÌNH ẢNH`, `DANH MỤC BẢNG BIỂU` tự động qua trường `TOF` của Word.
- **Định dạng Bảng biểu:**
  - Chữ trong bảng: Times New Roman **`11–11,5pt`**, giãn dòng **`1.15`**.
  - Hàng tiêu đề (`tr[0]`): **in đậm**, bật lặp lại tiêu đề khi bảng sang trang (`tblHeader`).
  - Bật chống cắt ngang hàng khi sang trang (`cantSplit`); xóa hết các dòng trống thừa trước và sau bảng.

---

## 5. Quy chuẩn hình ảnh, sơ đồ kỹ thuật & ảnh chụp giao diện

- **Kích thước chèn trong Word:** Chiều rộng đạt **`15,0 – 15,5 cm`** (giữ nguyên tỷ lệ khung hình gốc, không bóp méo).
- **Cỡ chữ thực tế khi in A4:** Chữ bên trong mọi sơ đồ/biểu đồ/ảnh chụp phải đạt tương đương **`~11,5 – 12,5 pt`** trên giấy A4 (tối đa nhỏ hơn chữ văn bản `13pt` đúng 1 cỡ). Thiết kế trên khung logic rộng `~700–760 px` với cỡ chữ `18,5–20 px` (tối thiểu `17 px`), xuất độ phân giải cao (`@2x` trở lên).
- **Phong cách sơ đồ kỹ thuật / UML:**
  - Sơ đồ **nền trắng, viền đen sắc nét** (chuẩn `draw.io`), trình bày cô đọng đúng thành phần trọng tâm, **không dùng ảnh AI rối chữ** và không nhồi đoạn văn dài vào trong hình.
  - Nếu sơ đồ quá nhiều lớp/thành phần (ví dụ > 10 lớp) làm chữ bị thu nhỏ dưới `10pt`: **bắt buộc tách thành 2 sơ đồ lớn toàn khổ (`Hình X.Ya`, `Hình X.Yb`)** để đọc rõ từng chi tiết.
- **Ảnh chụp màn hình Demo:**
  - Giao diện **nền sáng, độ tương phản cao**, cỡ chữ giao diện đủ lớn (`≥ 13–14pt`), cắt sạch thanh địa chỉ trình duyệt và khoảng trống dư thừa, không bị cắt mất chữ cột bảng.

---

## 6. Yêu cầu nội dung cốt lõi, Kết luận & Kiểm định trước khi nộp

- **Phần `KẾT LUẬN`** tách rõ thành **3 tiểu mục**:
  1. *Những kết quả đã đạt được* *(chiếm tỷ trọng lớn nhất, khoảng `60–67%` dung lượng phần Kết luận — nhiều hơn tổng hai phần còn lại)*.
  2. *Những hạn chế* *(thẳng thắn, ngắn gọn, khớp thực tế demo)*.
  3. *Hướng phát triển* *(tương ứng với các hạn chế đã nêu)*.
- **Tính trung thực & trích dẫn:** Mọi tài liệu liệt kê trong `TÀI LIỆU THAM KHẢO` (`[1], [2]...`) đều phải có **trích dẫn thực tế tương ứng trong thân bài**; số liệu thiết kế, kiểm thử và phụ lục chạy lệnh phải khớp 100% với mã nguồn thực tế (tách rõ *Thiết kế Production* vs *Phạm vi Demo* nếu có phần giả lập/chưa bật ở bản chạy thử).
- **Kiểm định bắt buộc sau lần chỉnh cuối:**
  1. Chạy `Update Fields` + `Repaginate` toàn văn trong Word (`Ctrl + A` → `F9`) để cập nhật chính xác 100% số trang Mục lục và Danh mục.
  2. Kiểm tra tổng số trang phần nội dung đánh số Ả Rập nằm đúng ngưỡng quy định của học phần (ví dụ `≤ 60 trang` hoặc `60–80 trang`).
  3. Xuất PDF và kiểm tra trực quan từng nhóm trang trọng yếu: Trang bìa, Phân công nhóm, Mục lục, Danh mục Hình/Bảng, trang thân bài, toàn bộ sơ đồ/ảnh chụp và Trang Kết luận — bảo đảm **0** placeholder sót (`[Điền...]`, `<url>`), **0** đoạn thân bài in đậm và **0** trang trắng thừa.
