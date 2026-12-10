# Kịch bản Diễn tập Demo End-to-End (10 phút) & Q&A Phản biện Hội đồng (`AI-014`)

> **Đề tài:** Xây dựng hệ thống quản lý kiểm định và truy xuất vòng đời thiết bị điện tử cũ (*Refurbished Device Lifecycle & Inspection System*)  
> **Sinh viên thực hiện:** La Văn Hiến (`DTC235210019` — `KTPM K22B`) · **GVHD:** ThS. Trần Hải Thanh  
> **Thời lượng chuẩn trước hội đồng:** **15–20 phút** (Trình bày Slide: `8–10 phút` · Demo trực tiếp trên Web + Android thật: `8–10 phút` · Hỏi đáp phản biện: `5–10 phút`).

---

## 1. Checklist Tiền kiểm 15 phút trước khi lên Hội đồng

Chạy tuần tự trước giờ bảo vệ để đảm bảo 100% mượt mà ngay từ giây đầu tiên:

1. **Khởi động cụm Production HTTPS & Nạp dữ liệu PI 4.2:**
   ```powershell
   make up-prod            # Khởi chạy 3 container: db, backend-api, nginx (HTTPS 443)
   make db-seed-prod       # Nạp idempotent dữ liệu PI 4.2 (>=100 máy, >=200 phiếu, >=50 LK/BH)
   docker compose -f docker-compose.prod.yml ps   # Xác nhận cả 3 container Healthy
   ```
   *(Nếu demo Android qua `adb reverse` tới cổng `8000` cục bộ trên máy trình diễn, chạy bản Dev `make up-db` + `uvicorn` hoặc bật `adb reverse tcp:8000 tcp:8000` tương ứng — kiểm tra `make android-net` trước giờ lên bàn).*
2. **Chuẩn bị Điện thoại vật lý Android (`app-release.apk` ký số `v2/v3`):**
   - Sạc pin > 60%, bật chế độ không tắt màn hình (hoặc thời gian chờ 5 phút), kết nối sẵn cáp USB (ưu tiên **ổn định hơn Wi-Fi trường**) và chạy `make adb-reverse`.
   - Mở sẵn ứng dụng **RefurbCheck**, đăng nhập trước bằng `technician` / `Tech@123`, kiểm tra tab **Hàng đợi**, **Thay linh kiện**, **Bảo hành** tải xong tức thì.
   - Bật sẵn phản chiếu màn hình điện thoại lên máy chiếu (ví dụ `scrcpy` qua USB) để toàn bộ hội đồng quan sát trực tiếp thao tác trên điện thoại.
3. **Chuẩn bị 4 tab trình duyệt sẵn sàng trên máy chiếu:**
   - **Tab 1:** Web Admin đăng nhập `admin` / `Admin@123` tại `/admin/dashboard` (Dashboard KPI `Recharts`).
   - **Tab 2:** Web Salesperson (cửa sổ ẩn danh) đăng nhập `salesperson` / `Sales@123` tại `/admin/intake` (Tiếp nhận `BM-01` + chuẩn bị sẵn 4 file ảnh góc mẫu trong thư mục `Desktop/demo_photos/`).
   - **Tab 3:** Ảnh mã vạch Code-128 in sẵn (hoặc mở sẵn ảnh mã IMEI của thiết bị vừa tiếp nhận) để đưa vào khung ngắm CameraX trên điện thoại.
   - **Tab 4:** Swagger UI `https://localhost/docs` và 1 URL `/trace/:qrCode` của máy đã bán (`REC-SEED-0059`) sẵn sàng phòng khi cần minh chứng tức thì.

---

## 2. Kịch bản Diễn tập Demo Trực tiếp E2E (10 phút)

| Mốc thời gian | Phân hệ & Vai trò | Thao tác thực tế trình diễn | Điểm nhấn kỹ thuật nhấn mạnh với Hội đồng |
|---|---|---|---|
| **`00:00 – 01:30`** | **Cảnh 1 — Web Dashboard** (`Salesperson`) | 1. Mở `/admin/intake`, quét/nhập IMEI 15 số (nhấn Enter tự chuyển ô như đầu đọc USB), chọn dòng máy `iPhone 14 Pro 256GB`, nhập người bán.<br>2. Tải lần lượt 3 ảnh → chỉ rõ máy **chưa vào hàng đợi kiểm định (`TR-01`)**.<br>3. Tải đủ ảnh góc thứ 4 → mở trang chi tiết máy. | - Ràng buộc **Partial Unique Index (`BR-01`)**: chặn trùng IMEI đang xử lý (`409`) nhưng vẫn cho thu mua lại máy đã `SOLD`.<br>- Bắt buộc đủ **4 ảnh góc phía máy chủ (`TR-01`)**.<br>- **Che bớt SĐT/CCCD (`masking`)** ngay trên giao diện nội bộ. |
| **`01:30 – 03:30`** | **Cảnh 2 — Android thật** (`Technician`) | 1. Trên điện thoại (phản chiếu `scrcpy`), bấm nút **Quét IMEI** → mở CameraX, đưa mã vạch/màn hình `*#06#` vào khung ngắm, chuyển nhanh `Mã vạch / QR ↔ Đọc chữ OCR`.<br>2. Bấm **Nhận kiểm định** (`INSPECTING`) → **Bắt đầu chấm 25 hạng mục**.<br>3. Đánh dấu `CK01` *Hao mòn*, `CK08` (Pin) *Cần thay* → mở **Bộ chọn linh kiện kho** chọn pin tương thích.<br>4. Bấm biểu tượng **✨ Trợ lý AI**, nhập triệu chứng ăn dòng IC/pin → nhận hướng dẫn 3 bước + thẻ kho → bấm **Gắn vào hạng mục**. | - Quét ML Kit thực tế **`p95 = 76 ms` (Barcode)** / **`286 ms` (OCR)** (`< 1,0s`).<br>- **Bộ chọn linh kiện thủ công hoạt động độc lập AI** (`A3`).<br>- Thanh đáy tính điểm/hạng/giá **khớp 100% Python (`BR-03`)**.<br>- AI trả lời `< 2s`, **`0%` bịa mã `part_code`**, cảnh báo `stock = 0`. |
| **`03:30 – 05:00`** | **Cảnh 3 — Android Offline** (`Technician`) | 1. Bấm dấu tích kép `✓✓` đánh dấu đạt các mục còn lại lên `25/25`.<br>2. Bật **Chế độ máy bay** (hoặc tạm ngắt `adb reverse`) → bấm **Gửi phiếu kiểm định**.<br>3. App chuyển mượt sang **`Chờ có mạng`** (lưu Room SQLite). Tắt hẳn ứng dụng rồi mở lại → thẻ **`Phiếu đang lưu trên máy (1)`** vẫn nguyên `25/25`.<br>4. Khôi phục mạng → bấm **Đồng bộ ngay** (hoặc để `WorkManager` tự chạy) → phiếu gửi sạch lên PostgreSQL. | - Chứng minh thực tế **`NFR-06` & `TR-03`** trên bản **Release APK bật R8 (`64,01 MB`)**: 0 mất dữ liệu, 0 crash obfuscation, đồng bộ chống trùng nhờ **`client_offline_id`**. |
| **`05:00 – 07:00`** | **Cảnh 4 — Web Admin + Android** (`Sales` → `Admin` → `Tech` → `Admin`) | 1. `Salesperson` xác nhận Cổng 2: người bán đồng ý giá → `WAITING_APPROVAL`.<br>2. `Admin` mở `/admin/approvals`, rà soát 25 hạng mục & bấm **Duyệt xuất kho (Cổng 3)** → tồn kho trừ nguyên tử, máy sang `REFURBISHING`.<br>3. Trên Android tab **Thay linh kiện**, mở máy (chỉ rõ **đã ẩn đơn giá vốn** đối với KTV) → bấm **Xác nhận đã thay xong** → điểm tự tính lại (ví dụ `88 → 96đ`, giữ `Hạng B`).<br>4. `Admin` chốt giá bán lẻ cuối cùng & bấm **Khóa phiếu bất biến (`LOCKED`)**. | - **Trừ kho nguyên tử (`BR-05`)** bằng `SELECT ... FOR UPDATE`, rollback toàn bộ nếu thiếu tồn.<br>- **Khóa bất biến 2 lớp (`BR-04`)**: chặn ở API (`409`) lẫn **3 PostgreSQL Triggers** trên `inspection_records`, `inspection_details`, `replacement_history`.<br>- Sinh **token QR 64 ký tự hex (256-bit)**. |
| **`07:00 – 08:30`** | **Cảnh 5 — Quét QR công khai** (`Salesperson` & `Customer`) | 1. `Salesperson` mở Modal **In tem QR** (`GET /qr-label` chỉ đọc, trạng thái vẫn `LOCKED`), sau đó bấm **Xác nhận đã dán tem** (`POST /mark-ready` → `READY_FOR_SALE`).<br>2. Phóng to tem QR trên màn chiếu và **mời thành viên Hội đồng dùng camera điện thoại thường quét trực tiếp** (hoặc mở tab mobile `390px` `/trace/:qrCode`). | - **HTTP GET chỉ đọc (`TR-06`)**: in lại tem không đổi mã QR.<br>- **Trang công khai không cần đăng nhập**, thứ tự ưu tiên 7 khối (Pin → Thay linh kiện → Điểm/Hạng → Ẩn PII → Bảo hành → 25 mục → 4 ảnh).<br>- **Zero-PII tuyệt đối (`BR-06`)**: không lộ tên, SĐT, CCCD, địa chỉ người bán/mua. |
| **`08:30 – 10:00`** | **Cảnh 6 — Bán lẻ, Bảo hành & Dashboard** (`Salesperson` & `Admin`) | 1. `Salesperson` vào `/admin/sales` xuất bán lẻ → `SOLD`, kích hoạt tự động bảo hành `6 tháng` (Hạng B).<br>2. Vào `/admin/warranties`, tra cứu IMEI/QR thấy bảo hành còn hạn, lập nhanh phiếu bảo hành `WAR-*` phân công KTV.<br>3. Chuyển về Tab **Admin `/admin/dashboard`**: trình chiếu biểu đồ KPI `Recharts`, cảnh báo tồn kho thấp, chuông thông báo In-app và kết thúc demo. | - Khép kín trọn vẹn **9 trạng thái vòng đời `BR-02`**.<br>- Chốt số liệu thực nghiệm: **Locust 50 đồng thời `p95 = 120 ms`**, **`6/6` E2E PASS**, **R8 Release ký số `v2/v3`**. |

---

## 3. Phương án Dự phòng (Plan B) khi xảy ra sự cố tại phòng bảo vệ

| Sự cố có thể gặp | Dấu hiệu | Cách ứng cứu tức thì (< 15 giây) |
|---|---|---|
| **Wi-Fi hội trường yếu / chặn LAN giữa laptop và điện thoại** | App Android không gọi được IP LAN | Dùng **cáp USB** cắm thẳng điện thoại vào laptop và chạy **`make adb-reverse`** — lưu lượng đi trực tiếp qua cầu USB loopback `127.0.0.1:8000` (không phụ thuộc Wi-Fi trường). |
| **LLM Gemini chậm `> 5s` hoặc chạm hạn mức `429` khi demo** | Nút hỏi AI mất ~5 giây hoặc báo chế độ dự phòng | **Biến thành điểm cộng kiến trúc:** chỉ ngay biểu ngữ hổ phách *“Dịch vụ suy luận AI tạm thời gián đoạn, hiển thị danh sách linh kiện tương thích từ kho”* và nhấn mạnh đây chính là cơ chế **Fallback 5s (`NFR-07`)** đã thiết kế để KTV không bao giờ bị gián đoạn công việc. |
| **Khách mời quét QR trên máy chiếu không truy cập được `localhost`** | Điện thoại giám khảo khác mạng nội bộ | Mở sẵn cửa sổ DevTools chế độ Mobile `390×844` tại `https://localhost/trace/<qr_code>` trên màn chiếu (hoặc phát Hotspot từ điện thoại/dùng URL LAN `http://<IP>:5173/trace/...` nếu cùng mạng), kèm ảnh minh chứng `fig_4_2_5_public_trace_mobile_390.png`. |

---

## 4. Bộ 15 Câu hỏi Phản biện Hội đồng (Q&A) & Hướng Trả lời Chuẩn

### Nhóm 1 — Kiến trúc, CSDL & Toàn vẹn nghiệp vụ (`BR-01` – `BR-06`)

**Câu 1: Tại sao không đặt `UNIQUE` trực tiếp trên cột `imei_1`/`imei_2` của bảng `devices` mà phải dùng Partial Unique Index (`BR-01`)?**
- *Trả lời:* Trong thực tế kinh doanh máy cũ, một chiếc điện thoại sau khi bán (`SOLD`) hoặc hoàn trả người bán (`RETURNED_TO_SELLER`) hoàn toàn có thể quay lại cửa hàng để thu mua lần 2 ở vòng đời mới. Nếu dùng `UNIQUE` cứng toàn bảng sẽ không thể tiếp nhận lại thiết bị đó. Dùng **Partial Unique Index** (`WHERE status NOT IN ('RETURNED_TO_SELLER', 'SOLD')`) vừa chặn tuyệt đối việc nhập trùng máy đang xử lý (`HTTP 409`), vừa lưu trọn lịch sử đa vòng đời theo cùng một IMEI.

**Câu 2: Hệ thống bảo đảm phiếu kiểm định sau khi khóa không bị sửa lén dữ liệu như thế nào (`BR-04`)?**
- *Trả lời:* Áp dụng khóa bất biến 2 lớp: (1) tầng **Backend Service** kiểm tra `is_locked = true` trả `HTTP 403/409`; (2) tầng **CSDL PostgreSQL** cài đặt đủ **3 Triggers** (`trg_lock_inspection_records`, `trg_lock_inspection_details`, `trg_lock_replacement_history`) chặn cứng mọi câu lệnh `UPDATE`/`DELETE` kể cả khi truy cập trực tiếp bằng SQL vào bảng cha lẫn 2 bảng con. Đã kiểm chứng thực tế trên container PostgreSQL Production trong `BE-035`.

**Câu 3: Khi 2 Admin cùng duyệt xuất kho chiếc linh kiện cuối cùng (`stock = 1`), hệ thống tránh âm kho bằng cách nào (`BR-05`)?**
- *Trả lời:* Toàn bộ thao tác kiểm tra tồn, trừ `spare_parts.stock_quantity` và ghi `replacement_history` nằm trong **1 ACID Transaction** sử dụng khóa bi quan mức dòng **`SELECT ... FOR UPDATE`** (khóa đa linh kiện theo thứ tự `part_id ASC` chống deadlock) kết hợp `populate_existing=True` tránh đọc cache cũ của SQLAlchemy. Nếu bất kỳ linh kiện nào thiếu tồn, toàn bộ transaction tự rollback và trả `HTTP 409`. Đã kiểm thử tranh chấp đồng thời bằng đa luồng `Barrier(2)` cho kết quả chính xác `[200, 409]` và tồn kho dừng ở `0`.

**Câu 4: Tại sao một máy có điểm `96/100` (≥ 90) nhưng vẫn chỉ xếp `Hạng B` thay vì `Hạng A` (`BR-03`)?**
- *Trả lời:* Theo quy tắc phân hạng ưu tiên `REJECTED → A → B → C`, **Hạng A (Like New)** yêu cầu kép: vừa đạt `>= 90` điểm **và** không có bất kỳ hạng mục nào `FAIL_REPLACE` (linh kiện nguyên bản 100%). Khi máy thay pin (`CK08`) xong, điểm được cộng lại (`88 → 96đ`) phản ánh tình trạng vận hành tốt nhưng hạng bị giới hạn tối đa ở **Hạng B** để minh bạch với người mua rằng máy đã thay linh kiện hao mòn. Trên cả Web và Android đều hiển thị chú thích giải thích ngắn ngay dưới nhãn hạng.

**Câu 5: Làm thế nào đảm bảo tính điểm trên Android lúc chấm dở khớp 100% với Backend khi nộp phiếu?**
- *Trả lời:* Nhóm xây dựng bộ **16 vector kiểm thử chuẩn dùng chung** (`docs/specs/scoring_test_vectors.json`) phủ mọi ca biên (`59đ → REJECTED`, `CK25 FAIL_REPLACE → REJECTED`, `>= 90` nguyên bản `→ A`, `>= 90` thay pin `→ B`, thay màn hình `→ C`, hoàn điểm sau `complete-refurbish`). Cả `InspectionPricingService` (Python Pytest) và `InspectionScoringEngine` (Kotlin JUnit) đều bắt buộc pass `16/16` vector này.

**Câu 6: Làm sao chắc chắn trang công khai `/trace/:qrCode` không bị rò rỉ thông tin cá nhân người bán cũ (`BR-06`) và không bị kẻ xấu dò quét?**
- *Trả lời:* Ba cơ chế đồng thời: (1) Token `qr_code` sinh ngẫu nhiên 64 ký tự hex (`secrets.token_hex(32)` — 256 bit entropy, không thể đoán tuần tự); (2) Endpoint công khai dùng **Response DTO riêng độc lập** không JOIN bảng `customers` cho trường PII và kiểm thử tự động đệ quy xác nhận `0` khóa/giá trị trong 6 trường (`full_name`, `phone_number`, `cccd_number`, `address`, `seller_id`, `buyer_id`) trên cả JSON lẫn DOM; (3) Nginx đặt vùng **Rate Limiting `public_trace_limit` (`5 req/s`, `burst=10`)** trả `HTTP 429` chống dò quét hàng loạt.

### Nhóm 2 — Ứng dụng Android, Ngoại tuyến & Đóng gói Release

**Câu 7: Tại sao nhân viên bán hàng tiếp nhận `BM-01` trên Web Dashboard còn ứng dụng Android chỉ dành riêng cho Kỹ thuật viên?**
- *Trả lời:* Qua khảo sát tại quầy tiếp nhận (`UC01`), nhân viên bán hàng cần nhập thông tin khách hàng, in biên nhận, chụp/tải 4 ảnh góc và dùng **đầu đọc mã vạch USB** rất nhanh trên máy tính quầy; trong khi kỹ thuật viên (`UC02`) thao tác cơ động tại bàn sửa chữa, cần **CameraX/ML Kit quét & đọc OCR IMEI**, chấm 25 hạng mục một tay và lưu nháp khi mất sóng. Việc chuyên biệt hóa giúp đơn giản hóa giao diện, siết chặt phân quyền RBAC theo nền tảng và giảm tối đa rủi ro sai sót thao tác.

**Câu 8: Nếu kỹ thuật viên bật chế độ máy bay, tắt hẳn ứng dụng rồi có mạng lại và gửi trùng 2 lần thì xử lý thế nào (`NFR-06`, `TR-03`)?**
- *Trả lời:* Mỗi bản nháp trong **Room SQLite** được gán một mã **`client_offline_id` duy nhất** ngay khi khởi tạo và gắn chỉ mục `UNIQUE` ở PostgreSQL (`uq_inspection_records_client_offline_id`). Khi có mạng lại, `WorkManager` (`InspectionSyncWorker`, ràng buộc `NetworkType.CONNECTED`) tải ảnh lỗi lên trước rồi lưu URL vào Room (lần thử lại không tải trùng ảnh), sau đó gửi `POST /api/v1/inspections` kèm `client_offline_id`. Nếu mạng chập chờn gây gửi lặp, Backend phát hiện trùng `client_offline_id` và trả về đúng bản ghi đã tạo (idempotent) thay vì tạo phiếu thứ 2.

**Câu 9: Khi bật R8 obfuscation trên `app-release.apk`, vì sao ứng dụng không bị crash lúc đọc JSON mạng hay mở Room DB?**
- *Trả lời:* Toàn bộ **`38/38` lớp DTO** được chú thích tường minh `@SerializedName` (được JUnit `ReleaseBuildAndKeepRulesTest` tự động kiểm tra), kết hợp tệp `app/src/main/keepRules/rules.keep` giữ nguyên thuộc tính `Signature`/`Metadata`, giao diện Retrofit `InspectionApiService`, lớp sinh KSP `RefurbCheckDatabase_Impl`, constructor `InspectionSyncWorker` và các lớp JNI của ML Kit. Bản phát hành `64,01 MB` (obfuscate `285` lớp UI) đã kiểm chứng ký số `apksigner` v2/v3 và cài sạch chạy thông suốt trên thiết bị thật Android 16 với `0` crash Logcat.

### Nhóm 3 — AI Chatbot & Hiệu năng Hệ thống

**Câu 10: Làm thế nào khống chế AI Chatbot không bịa mã linh kiện không có trong kho (`Anti-Hallucination`)?**
- *Trả lời:* Kết hợp 3 lớp phòng vệ: (1) System Prompt ép mô hình gọi công cụ `search_compatible_spare_parts` và cấm tự suy diễn mã/đơn giá; (2) Backend khóa cứng tham số `model_id` theo đúng máy đang kiểm định (AI không thể truy vấn nhầm dòng máy khác); (3) **Lớp hậu kiểm phía máy chủ** quét regex toàn bộ mã định dạng linh kiện trong câu trả lời và tự động loại bỏ mọi mã không nằm trong kết quả truy vấn PostgreSQL vừa rồi, đồng thời ép cảnh báo khi `stock_quantity = 0`. Đánh giá thực nghiệm trên 12 kịch bản đạt **`0,0%` bịa mã** và **`5/5` cảnh báo hết hàng**.

**Câu 11: Nếu dịch vụ LLM (Gemini/OpenAI) ngừng hoạt động, hết quota hoặc mạng chậm > 5 giây thì quy trình kiểm định có bị tắc không?**
- *Trả lời:* Hoàn toàn không. Thứ nhất, `AIAssistantService` đặt đồng hồ đơn điệu cứng `MonotonicDeadline(5,0s)` (cập nhật cả `socket.settimeout` sau TLS handshake): vượt 5s hoặc gặp `HTTP 503`/`429` lập tức chuyển **Fallback truy vấn thẳng PostgreSQL `part_compatibilities`** (thực đo `AI-FB-01` cắt tại `5.015,6 ms`, `HTTP 503` trong `11,2 ms`, `HTTP 429` trong `8,2 ms`). Thứ hai, màn hình Checklist trên Android luôn có **Bộ chọn linh kiện kho thủ công** hoạt động độc lập 100% kể cả khi tắt AI hoặc ngoại tuyến.

**Câu 12: Hệ thống đã tối ưu gì để đạt `p95 = 120 ms < 200 ms` dưới tải 50 người dùng đồng thời (`NFR-01`)?**
- *Trả lời:* Hai tối ưu chính: (1) **Tầng CSDL:** thiết kế đủ 13 chỉ mục nghiệp vụ (B-Tree, Composite, Partial Index) giúp `6/6` truy vấn lõi chạy trong `< 0,20 ms` qua `EXPLAIN ANALYZE`; (2) **Tầng ứng dụng:** chạy FastAPI Uvicorn `--workers 2` và điều chỉnh SQLAlchemy Connection Pool (`DB_POOL_SIZE=20`, `DB_MAX_OVERFLOW=20`, tối đa `80` kết nối < `max_connections=100` của PostgreSQL) giúp xử lý **`5.897` requests / 45s (`132,78 req/s`)**, **`0%` lỗi** và **`p95 = 120,0 ms`**.

### Nhóm 4 — Bảo mật Mở rộng & Thiết kế Nghiệp vụ

**Câu 13: Tại sao tách `GET /qr-label` với `POST /mark-ready` thay vì vừa in tem vừa đổi trạng thái `READY_FOR_SALE`?**
- *Trả lời:* Theo chuẩn RESTful HTTP (`TR-06`), phương thức `GET` phải **an toàn và chỉ đọc (safe & idempotent)**. Trong thực tế nhân viên có thể mở xem trước hoặc in lại tem QR nhiều lần khi máy in kẹt giấy/tem mờ mà chưa dán lên máy; việc tách riêng `POST /mark-ready` bảo đảm trạng thái chỉ chuyển sang `READY_FOR_SALE` khi nhân viên bấm xác nhận đã dán tem thành công.

**Câu 14: Ở tính năng Quản lý nhân sự (`BE-030`), làm sao tránh trường hợp Admin mới tạo đi khóa ngược lại tài khoản Admin ban đầu?**
- *Trả lời:* Hệ thống cài đặt mô hình **Biến thể 1B (1 Quản trị gốc + Quản trị ủy quyền)** trên đúng 3 vai trò chuẩn mà không phải thay đổi lược đồ CSDL: tài khoản Quản trị gốc (`ROOT_ADMIN_USERNAME=admin`) được bảo vệ tuyệt đối; chỉ Quản trị gốc được tạo, nâng quyền, sửa hoặc khóa các tài khoản `ADMIN` khác, còn Quản trị ủy quyền chỉ quản lý `SALESPERSON`/`TECHNICIAN` (cố tác động vào Quản trị gốc hoặc Admin ngang hàng bị chặn `HTTP 403`). Ngoài ra mọi tài khoản đều bị chặn tự khóa/tự hạ quyền (`HTTP 409`).

**Câu 15: Hạn chế lớn nhất của hệ thống hiện tại là gì và hướng phát triển khả thi nhất nếu đưa ra thị trường?**
- *Trả lời:* Hạn chế lớn nhất là khâu đánh giá 25 tiêu chí phần cứng vẫn phụ thuộc thao tác nhập tay của kỹ thuật viên và giá tham chiếu `BaseMarketPrice` cấu hình tĩnh. Hướng phát triển thực tế và mang lại ROI nhanh nhất là: (1) xây dựng cầu nối USB (`ADB`/`libimobiledevice`) tự đọc IMEI, dung lượng pin, số chu kỳ sạc điền thẳng vào phiếu; (2) áp dụng mô hình Học máy dự báo giá thu mua–bán lẻ theo dữ liệu thị trường; và (3) mở rộng kiến trúc đa chi nhánh kèm hóa đơn điện tử/VietQR.
