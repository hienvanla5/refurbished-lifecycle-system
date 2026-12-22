# Đánh Giá & Đối Chiếu Báo Cáo ĐATN với Đồ Án Mẫu Khóa 21

Tài liệu tổng hợp kết quả rà soát định dạng, bố cục trình bày và nội dung giữa đồ án mẫu khóa trước ([DO_AN_KHOA_21.pdf](file:///E:/ICTU/DOAN/refurbished-lifecycle-system/docs/DO_AN_KHOA_21.pdf)) và báo cáo hiện tại ([Báo Cáo ĐATN - Refurbished Device Lifecycle & Inspection System.docx](file:///E:/ICTU/DOAN/refurbished-lifecycle-system/docs/B%C3%A1o%20C%C3%A1o%20%C4%90ATN%20-%20Refurbished%20Device%20Lifecycle%20%26%20Inspection%20System.docx)), đối chiếu theo [QUY_CHUAN_BAO_CAO_CHUAN.md](file:///E:/ICTU/DOAN/refurbished-lifecycle-system/docs/QUY_CHUAN_BAO_CAO_CHUAN.md).

---

## 1. Bảng đối chiếu số liệu chính

| Tiêu chí | Đồ án K21 (`QlTapHoa`, LaTeX) | Đồ án hiện tại (`RefurbCheck`, Word) |
|---|---|---|
| **Tổng số trang vật lý** | **86** (`12` trang đầu + `74` trang đánh số Ả Rập) | **92** (`1` bìa + `10` La Mã `i–x` + `81` Ả Rập `1–81`) |
| **Phân bổ trang phần nội dung (Ả Rập)** | Mở đầu `2` · C1 `7` · **C2 `34`** · C3 `14` · C4 `12` · Kết luận `2` · TLTK `2` · Nhận xét GVHD `1` | Mở đầu `3` · **C1 `4`** · C2 `17` · C3 `26` · C4 `23` · Kết luận `2` · TLTK `1` · Phụ lục `5` *(nội dung lõi `1–75` = **`75` trang**)* |
| **Số từ (đo trên PDF)** | ~`18.700` từ (`18.743`) | ~`28.000` từ (`27.985`, nhiều hơn `~49%`) |
| **Hình / Bảng (trong thân bài)** | `37` hình · `26` bảng *(theo Danh sách hình vẽ / bảng)* | `36` hình có chú thích (`37` ảnh gồm logo bìa) · `33` bảng |
| **Font & cỡ chữ chính** | `VnNimbusRomanNo9L` `13pt` thân bài, bảng `11pt`; `0` trang chữ bảng `≤ 10,5pt` | `Times New Roman` `13pt` thân bài, `Consolas` mã nguồn; **`28` trang** có >50% chữ ngoài code ở `9,5–10,5pt` |
| **Tài liệu tham khảo** | **24** mục *(có 5 giáo trình/sách tiếng Việt)* | **8** mục *(100% nguồn tiếng Anh)* |
| **Bìa trong / Lời cam đoan / Nhận xét GVHD** | Có / Có / Có | Không có *(chỉ 1 bìa)* / **Chưa có** / **Chưa có** |
| **Kết luận cuối mỗi chương** | **Có**, đủ 4/4 chương | **Chưa có** (`0/4` chương) |

---

## 2. Đánh giá Đồ án K21 (`QlTapHoa` — Bản mẫu)

### Ưu điểm
- **Đầy đủ cấu trúc hình thức chuẩn khoa ICTU:** Có bìa ngoài và bìa phụ bên trong, `LỜI CAM ĐOAN`, `LỜI CẢM ƠN`, `MỤC LỤC`, `DANH SÁCH BẢNG`, `DANH SÁCH HÌNH VẼ`, `DANH MỤC TỪ VIẾT TẮT` và trang `NHẬN XÉT CỦA GIÁO VIÊN HƯỚNG DẪN` ở cuối quyển.
- **Mạch liên kết giữa các chương rõ ràng:** Cuối cả 4 chương đều có tiểu mục `Kết luận chương X` tóm tắt ngắn gọn kết quả đạt được và mở đường sang chương kế tiếp.
- **Đặc tả thống nhất và dễ tra cứu:** Cả `10` ca sử dụng chính (`UC1.1` đến `UC5.2`) đều trình bày đồng bộ theo bộ 3: bảng đặc tả → sơ đồ hoạt động → sơ đồ tuần tự. Cả `10` bảng CSDL MySQL đều có bảng mô tả cấu trúc cột riêng; phần kiểm thử liệt kê rõ `25` test case.
- **Văn phong tiếng Việt tự nhiên, bảng dễ đọc:** Ít lạm dụng ký hiệu mã hóa nội bộ trong câu văn xuôi; cỡ chữ trong bảng giữ ổn định ở `11pt`.

### Nhược điểm
- **Mất cân đối nặng ở Chương 2:** Chương 2 dài tới `34` trang (chiếm gần `40%` tổng báo cáo `86` trang) do lặp cấu trúc đặc tả cả các ca đơn giản như Đăng nhập (`UC1.1`), Đăng xuất (`UC1.2`), khiến Chương 3 (`14` trang) và Chương 4 (`12` trang) bị mỏng tương đối.
- **Chất lượng chữ trong sơ đồ tuần tự thấp:** Nhiều sơ đồ tuần tự thu nhỏ nhiều tác nhân/thông điệp vào 1 trang nên chữ rất nhỏ, khó đọc khi in ra giấy A4.
- **Lỗi dàn trang LaTeX & chi tiết nhỏ:** Có `6` trang bị bỏ trống hơn nửa trang dưới vì float đẩy bảng/hình sang trang sau (trang Ả Rập `20, 32, 43, 52, 58, 73`); còn chỗ chữ tràn nhẹ lề phải (như trang Ả Rập `45` mục `3.1.1`) và sót lỗi gõ nhỏ (ví dụ `"Xât dựng"` ở trang Kết luận `70`).
- **Quy cách trang khác quy chuẩn Word hiện hành:** Số trang đặt ở đầu trang, lề dưới rộng bất thường (`~3,9 cm`), lề phải hẹp (`~1,6 cm`).
- **Chiều sâu thực nghiệm ở mức cơ bản:** Chỉ chạy thử cục bộ (`localhost`), kiểm thử phi chức năng mới ở mức liệt kê, chưa có khảo sát định lượng người dùng thực tế và chưa có ma trận truy vết hay đối chiếu đề cương.

---

## 3. Đánh giá Báo cáo hiện tại (`RefurbCheck` — Đồ án đang làm)

### Ưu điểm
- **Tuân thủ chặt chẽ [QUY_CHUAN_BAO_CAO_CHUAN.md](file:///E:/ICTU/DOAN/refurbished-lifecycle-system/docs/QUY_CHUAN_BAO_CAO_CHUAN.md):** Font `Times New Roman 13pt`, lề chuẩn `3 / 2 / 2 / 2 cm`, tách `3` Section rõ ràng, đánh số trang căn giữa ở chân trang (La Mã `i–x` rồi Ả Rập `1–81`), Mục lục / Danh mục tự động, `0` trang trắng thừa, `0` đoạn văn thân bài hoặc ô dữ liệu bảng bị lạm dụng in đậm (`6,7%` chữ đậm toàn tài liệu chỉ nằm ở tiêu đề và hàng đầu bảng).
- **Chiều sâu nghiệp vụ, thiết kế và thực nghiệm vượt trội:**
  - Chương 2 có khảo sát định lượng (`n = 54` kèm biểu đồ), tổng hợp 10 điểm nghẽn, sơ đồ quy trình BPMN và ma trận truy vết (RTM) khép kín từ Khảo sát → Quy trình → Yêu cầu → Use Case.
  - Chương 3 có DFD Cấp 0/1, tách `Class Diagram` (`Hình 3.5a/b`) và `ERD` (`Hình 3.6a/b`) thành 2 phần nên giữ được cỡ chữ lớn, dễ đọc; có `3` PostgreSQL Triggers bảo vệ dữ liệu và hợp đồng RESTful API đầy đủ (`39` paths).
  - Chương 4 trình bày sản phẩm chạy thật trên AWS EC2 có HTTPS (`https://refurbcheck.store`), có số liệu `EXPLAIN (ANALYZE, BUFFERS)`, kiểm thử tải Locust (`50` người dùng đồng thời, `p95 = 120 ms`, `0%` lỗi), đánh giá AI Chatbot (`12` ca sống + `3` ca ép lỗi Fallback `5s`), đo ML Kit/Room trên máy thật và bảng đối chiếu mục tiêu đề cương `H01`.
- **Minh chứng giao diện thật đa nền tảng:** Toàn bộ ảnh giao diện ở Chương 4 là ảnh chụp thực tế trên Web Dashboard, trang QR Mobile-First và ứng dụng Android Release R8.

### Nhược điểm (xếp theo thứ tự ưu tiên cần sửa)
1. **Dày đặc mã ký hiệu và từ kỹ thuật tiếng Anh trong câu văn xuôi:** Toàn văn lặp lại mật độ rất cao các mã nội bộ và thuật ngữ mã hóa: `FR-` (`216` lần), `BR-0x` (`98` lần), `NFR-` (`73` lần), `PI 1..4` (`53` lần), `PASS` (`48` lần), `BM-02` (`36` lần), `BM-01` (`28` lần), `TR-0x` (`20` lần). Ngoài ra, nhiều câu văn chen trực tiếp tên enum trạng thái (`PENDING_INSPECTION` xuất hiện `8` lần), tên cột CSDL (`client_offline_id` `14` lần, `suggested_part_id` `8` lần) hoặc gắn nhãn `(PI x.x)` ngay trong tiêu đề mục. Hội đồng đọc liên tục sẽ thấy nặng nề, khó theo dõi hơn bản K21.
2. **Cỡ chữ trong bảng biểu nhỏ hơn quy chuẩn:** Quy chuẩn yêu cầu bảng đạt `11–11,5pt`, nhưng thực tế có **`28` trang** có trên `50%` chữ ngoài khối code ở cỡ `9,5–10,5pt` (`10,5pt`: `35.298` ký tự; `10,0pt`: `13.066` ký tự; `9,5pt`: `2.323` ký tự; chỉ `9.808` ký tự đạt `11pt`), tập trung ở Chương 2, Chương 3 và Phụ lục — thậm chí một số ô hẹp bị ngắt giữa từ tiếng Anh (như `COMPLETED` xuống dòng thành `CO / MPLETED`).
3. **Lỗi giãn khoảng trắng giữa các từ ở đoạn căn đều (`Justify`):** Khi một dòng chứa tên gói, đường dẫn tệp hoặc URL dài không ngắt (ví dụ `com.hienvla05.deviceinspection`, `filesDir/pending_defect_photos`, `https://refurbcheck.store/` tại mục `4.1.2–4.1.3`, trang Ả Rập `52`), Word kéo giãn rất rộng các khoảng trắng còn lại trên cùng dòng, gây mất thẩm mỹ khi in.
4. **Thiếu các mục hình thức quan trọng như bản mẫu K21:** Chưa có `LỜI CAM ĐOAN`, chưa có đoạn `Kết luận chương X` ở cuối 4 chương để nối mạch báo cáo, chưa có trang `NHẬN XÉT CỦA GIÁO VIÊN HƯỚNG DẪN`, và `TÀI LIỆU THAM KHẢO` mới có `8` mục (toàn bộ là tài liệu/tài liệu mạng tiếng Anh, thiếu giáo trình tiếng Việt về Kỹ nghệ phần mềm / Phân tích thiết kế hệ thống / CSDL như bản K21).
5. **Mất cân đối nhẹ giữa Chương 1 và các chương sau, đồng thời thiếu sơ đồ hành vi cho các UC chính:** Chương 1 chỉ dài `4` trang (mỏng so với tổng `75` trang lõi). Cả quyển mới có `1` sơ đồ tuần tự cho mô-đun AI (`Hình 3.7`); chưa có sơ đồ hoạt động hoặc sơ đồ tuần tự minh họa cho các Use Case cốt lõi (`UC01–UC05`, đặc biệt là kiểm định `BM-02`, chốt duyệt xuất kho Cổng 3/khóa phiếu và tra cứu QR), vốn là phần hội đồng rất hay hỏi khi phản biện.
6. **Chú thích hình/bảng dài và có sự trùng lặp nhẹ giữa Chương 3 và Chương 4:** Có `25/36` chú thích hình dài trên `95` ký tự (nhiều chú thích rớt 2 dòng kèm mã như `(NFR-07, TR-09)`, `(BR-04)`, `(PI 4.2)`). Phần mockup giao diện ở mục `3.5` và ảnh chụp thật ở mục `4.2` có một số mô tả chức năng lặp lại ý nhau.

---

## 4. Tổng hợp hướng cải thiện: Học từ K21 & Giữ thế mạnh hiện tại

| Nên học từ bản K21 | Nên giữ lại từ bản hiện tại |
|---|---|
| Bổ sung `LỜI CAM ĐOAN`, `Kết luận chương` ở cả 4 chương và trang `NHẬN XÉT CỦA GIÁO VIÊN HƯỚNG DẪN`. | Hệ thống định dạng Word chuẩn A4, số trang La Mã/Ả Rập chân trang, mục lục & danh mục tự động, `0%` in đậm thân bài. |
| Văn phong tiếng Việt mạch lạc, hạn chế nhồi mã quy tắc/tên cột code vào câu văn xuôi. | Dữ liệu khảo sát thực tế (`n = 54`), BPMN, ma trận truy vết (RTM), DFD và bảng đối chiếu mục tiêu đề cương `H01`. |
| Bổ sung sơ đồ hoạt động/tuần tự cho các ca sử dụng trọng tâm để dễ giải thích luồng xử lý. | Cách tách sơ đồ lớp và ERD thành 2 phần (`a/b`) để giữ chữ to rõ trên giấy A4. |
| Tăng `TÀI LIỆU THAM KHẢO` lên `15–20` mục (có bổ sung giáo trình tiếng Việt) và giữ chữ trong bảng ở `11pt`. | Sản phẩm triển khai thật trên HTTPS AWS EC2, ảnh chụp thật Web/Android và số liệu kiểm thử định lượng (`Locust`, `EXPLAIN`, AI Eval, thiết bị thật). |

### Thứ tự ưu tiên chỉnh sửa & kiểm soát quỹ trang
> **Ràng buộc quỹ trang cần nhớ:** Báo cáo hiện tại đang ở mức **`75` trang nội dung lõi** (ngưỡng quy định `60–80` trang) và **`92` trang vật lý** (ngưỡng `< 100` trang). Việc tăng chữ bảng lên `11pt` và bổ sung các mục/sơ đồ mới sẽ làm tăng số trang, vì vậy cần **cắt gọn tương ứng** để không vượt trần `80` trang lõi / `100` trang tổng.

1. **Hoàn thiện thủ tục và mạch liên kết:** Thêm `LỜI CAM ĐOAN` (phần La Mã) và viết đoạn `Kết luận chương` ngắn (`3–5` dòng) cuối Chương 1, 2, 3, 4; bổ sung trang `NHẬN XÉT CỦA GIÁO VIÊN HƯỚNG DẪN` ở cuối quyển (khi in bản cứng).
2. **Nâng cỡ chữ trong bảng lên `11pt`:** Đồng bộ font bảng `11pt` theo đúng [QUY_CHUAN_BAO_CAO_CHUAN.md](file:///E:/ICTU/DOAN/refurbished-lifecycle-system/docs/QUY_CHUAN_BAO_CAO_CHUAN.md), rà lại độ rộng cột để tránh từ tiếng Anh bị bẻ ngang dòng.
3. **Làm sạch văn phong học thuật & sửa lỗi giãn chữ:** Thay `PASS`/`FAIL` bằng `Đạt`/`Không đạt`; bỏ nhãn `(PI x.x)` khỏi tiêu đề mục và các chú thích hình/bảng; diễn đạt các cụm `PENDING_INSPECTION`, `client_offline_id`, `BR-0x`, `TR-0x` sang tiếng Việt chuẩn ở phần văn xuôi (chỉ giữ mã ở bảng tra cứu hoặc hộp SQL/API); tinh gọn câu có URL/package name dài hoặc ngắt dòng hợp lý để xóa khoảng trắng rộng bất thường ở Chương 4.
4. **Cân đối sơ đồ hành vi & rút gọn phần lặp để giữ quỹ trang:** Rút gọn chú thích hình/bảng xuống 1 dòng cô đọng, thu gọn phần diễn giải trùng lặp giữa mockup (`3.5`) và ảnh chụp thật (`4.2`), lược bớt độ dài bảng phụ lặp ý ở Chương 2–3 để lấy chỗ bổ sung `2–3` sơ đồ tuần tự cho các UC trọng tâm (`UC02` kiểm định, `UC03` chốt duyệt kho Cổng 3/khóa phiếu, `UC04` cấp QR & tra cứu công khai) và nâng nhẹ Chương 1 (`4` → `6–7` trang nếu còn dư quỹ).
5. **Mở rộng `TÀI LIỆU THAM KHẢO` lên `15–18` mục:** Bổ sung sách/giáo trình tiếng Việt về Kỹ nghệ phần mềm, Phân tích thiết kế hệ thống hướng đối tượng, Cơ sở dữ liệu và chuẩn tài liệu API/Android/OWASP tương ứng với nội dung đã trích dẫn trong Chương 1–4.
