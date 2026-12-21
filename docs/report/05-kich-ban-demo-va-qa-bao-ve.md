# Kịch bản Diễn tập Demo End-to-End (10 phút) & Q&A Phản biện Hội đồng

> **Đề tài:** Xây dựng hệ thống quản lý kiểm định và truy xuất vòng đời thiết bị điện tử cũ (*Refurbished Device Lifecycle & Inspection System*)  
> **Sinh viên thực hiện:** La Văn Hiến (`DTC235210019` — `KTPM K22B`) · **GVHD:** ThS. Trần Hải Thanh  
> **Địa chỉ Production trực tuyến (Plan A):** `https://refurbcheck.store` (AWS EC2 Ubuntu `24.04.5 LTS` · Elastic IP `52.65.131.136` · Chứng chỉ **Let's Encrypt HTTPS**)  
> **Thời lượng chuẩn trước hội đồng:** **15–20 phút** (Trình bày Slide: `8–10 phút` · Demo trực tiếp Web EC2 + Android 4G: `8–10 phút` · Hỏi đáp phản biện: `5–10 phút`).

---

## 1. Checklist Tiền kiểm 15 phút trước khi lên Hội đồng

### 1.1. Phương án A — Trình diễn trực tuyến trên AWS EC2 + Mạng 4G/5G (Ưu tiên)
1. **Kiểm tra nhanh tình trạng máy chủ trực tuyến (`https://refurbcheck.store`):**
   - Mở trình duyệt xác nhận `https://refurbcheck.store/login` hiển thị **khóa xanh HTTPS Let's Encrypt** (`0` cảnh báo SSL) và API sức khỏe `https://refurbcheck.store/api/v1/health?check_db=true` trả `"database": "connected"`.
   - Kiểm tra nhanh một trang Hộ chiếu Sản phẩm Số mẫu (ví dụ `REC-SEED-0037`): `https://refurbcheck.store/trace/832ad3519dab59daab90350ef0e004995d66f20a3a975faa80f619d77bf2f98e`.
2. **Chuẩn bị Điện thoại vật lý Android (`app-release.apk` ký số `v2/v3` trỏ `https://refurbcheck.store/`):**
   - Pin > 60%, bật **4G/5G** (hoặc Wi-Fi có Internet), tắt khóa màn hình trong 5 phút.
   - Mở sẵn ứng dụng **RefurbCheck** đã đăng nhập tài khoản kỹ thuật viên (`technician`), kiểm tra tab **Hàng đợi**, **Thay linh kiện**, **Bảo hành** tải mượt qua 4G.
   - Cắm cáp USB bật phản chiếu màn hình lên máy chiếu (`scrcpy`) để Hội đồng quan sát trực tiếp thao tác trên điện thoại.
   - Chuẩn bị sẵn `2–3` tem QR in giấy (hoặc hiển thị trên điện thoại / màn chiếu) dán lên máy mẫu để mời Quý thầy cô quét bằng điện thoại cá nhân.
3. **Chuẩn bị 3 tab trình duyệt sẵn sàng trên máy chiếu:**
   - **Tab 1:** Web Quản trị (`admin`) tại `https://refurbcheck.store/admin/dashboard` (Dashboard KPI `Recharts`).
   - **Tab 2:** Web Bán hàng (`salesperson`, cửa sổ ẩn danh) tại `https://refurbcheck.store/admin/intake` (kèm sẵn 4 ảnh góc mẫu trong thư mục `Desktop/demo_photos/`).
   - **Tab 3:** Ảnh mã vạch Code-128 / màn hình `*#06#` để quét trực tiếp bằng CameraX + ML Kit trên điện thoại.

### 1.2. Phương án B — Dự phòng cục bộ trên laptop khi hội trường mất Internet (< 30 giây)
Khởi chạy sẵn trước giờ bảo vệ (nếu mạng hội trường chập chờn thì chuyển sang ngay):
```powershell
make up-prod-local      # Dựng 3 container Docker HTTPS tự ký tại https://localhost
make db-seed-prod       # Nạp idempotent dữ liệu mẫu PI 4.2 (>=100 máy, >=200 phiếu, >=50 LK/BH)
make adb-reverse        # Cầu nối USB loopback tcp:8000 nếu demo Android cục bộ không cần Wi-Fi
```

---

## 2. Kịch bản Diễn tập Demo Trực tiếp E2E (10 phút — Plan A trên AWS EC2 + 4G)

| Mốc thời gian | Phân hệ & Vai trò | Thao tác thực tế trình diễn | Điểm nhấn kỹ thuật nhấn mạnh với Hội đồng |
|---|---|---|---|
| **`00:00 – 01:30`** | **Chặng 1 — Web Dashboard** (`Salesperson`) | 1. Mở `https://refurbcheck.store/admin/intake`, quét/nhập IMEI 15 số (nhấn Enter tự chuyển ô như đầu đọc USB), chọn dòng máy `iPhone 14 Pro 256GB`, nhập người bán.<br>2. Tải lần lượt 3 ảnh → chỉ rõ máy **chưa vào hàng đợi kiểm định (`TR-01`)**.<br>3. Tải đủ ảnh góc thứ 4 → mở trang chi tiết máy. | - **Khóa xanh HTTPS thật** trên AWS EC2 (`refurbcheck.store`).<br>- **Partial Unique Index (`BR-01`)**: chặn trùng IMEI đang xử lý (`409`) nhưng vẫn cho thu mua lại máy đã `SOLD`.<br>- Bắt buộc đủ **4 ảnh góc phía máy chủ (`TR-01`)** và **che bớt SĐT/CCCD (`masking`)**. |
| **`01:30 – 03:30`** | **Chặng 2 — Android 4G** (`Technician`) | 1. Trên điện thoại (chạy **4G/5G**, phản chiếu `scrcpy`), bấm **Quét IMEI** → mở CameraX, đưa mã vạch/màn hình `*#06#` vào khung ngắm, chuyển nhanh `Mã vạch / QR ↔ Đọc chữ OCR`.<br>2. Bấm **Nhận kiểm định** (`INSPECTING`) → **Bắt đầu chấm 25 hạng mục**.<br>3. Đánh dấu `CK01` *Hao mòn*, `CK08` (Pin) *Cần thay* → mở **Bộ chọn linh kiện kho**.<br>4. Bấm biểu tượng **✨ Trợ lý AI**, nhập triệu chứng pin/màn hình → nhận 3 bước đo kiểm + thẻ kho → bấm **Gắn vào hạng mục**. | - Quét ML Kit thực tế **`p95 = 76 ms` (Barcode)** / **`286–531 ms` (OCR)** (`< 1,0s`).<br>- **Bộ chọn linh kiện thủ công hoạt động độc lập AI**.<br>- Thanh đáy tính điểm/hạng/giá **khớp 100% Python (`BR-03`)**.<br>- AI Gemini live trên EC2 trả lời **`< 3s`**, **`0%` bịa mã `part_code`**, cảnh báo `stock = 0`. |
| **`03:30 – 05:00`** | **Chặng 3 — Android Offline** (`Technician`) | 1. Bấm dấu tích kép `✓✓` đánh dấu đạt các mục còn lại lên `25/25`.<br>2. Bật **Chế độ máy bay** → bấm **Gửi phiếu kiểm định**.<br>3. App chuyển mượt sang **`Chờ có mạng`** (lưu Room SQLite + ảnh lỗi tại `filesDir/pending_defect_photos`). Tắt hẳn ứng dụng rồi mở lại → thẻ **`Phiếu đang lưu trên máy (1)`** vẫn nguyên `25/25`.<br>4. Tắt Chế độ máy bay (bật lại 4G) → `WorkManager` tự đồng bộ sạch toàn bộ hàng đợi bản nháp lên AWS EC2. | - Chứng minh thực tế **`NFR-06` & `TR-03`** trên bản **Release APK bật R8 (`64,05 MB`)**: `0` mất dữ liệu, `0` crash obfuscation, đồng bộ đa máy chống trùng nhờ **`client_offline_id`**. |
| **`05:00 – 07:00`** | **Chặng 4 — Web Admin + Android** (`Sales` → `Admin` → `Tech` → `Admin`) | 1. `Salesperson` xác nhận Cổng 2: người bán đồng ý giá → `WAITING_APPROVAL`.<br>2. `Admin` mở `/admin/approvals`, rà soát 25 hạng mục & bấm **Duyệt xuất kho (Cổng 3)** → tồn kho trừ nguyên tử, máy sang `REFURBISHING`.<br>3. Trên Android tab **Thay linh kiện**, mở máy (chỉ rõ **đã ẩn đơn giá vốn** đối với KTV) → bấm **Xác nhận đã thay xong** → điểm tự tính lại (`88 → 96đ`, giữ `Hạng B`).<br>4. `Admin` chốt giá bán lẻ cuối cùng & bấm **Khóa phiếu bất biến (`LOCKED`)**. | - **Trừ kho nguyên tử (`BR-05`)** bằng `SELECT ... FOR UPDATE`, rollback toàn bộ nếu thiếu tồn.<br>- **Khóa bất biến 2 lớp (`BR-04`)**: chặn ở API (`409`) lẫn **3 PostgreSQL Triggers** trên `inspection_records`, `inspection_details`, `replacement_history`.<br>- Sinh **token QR 64 ký tự hex (256-bit)**. |
| **`07:00 – 08:30`** | **Chặng 5 — In tem Android & Quét QR 4G** (`Tech` / `Sales` & `Hội đồng`) | 1. Trên Android (`Technician`), quét/nhập mã phiếu máy `LOCKED` → bấm **Xem & in tem kiểm định** (hộp thoại in PDF khổ A6/A4 qua `Android PrintManager` + nút **Chia sẻ / Lưu ảnh tem PNG**, chỉ đọc không đổi trạng thái — đáp ứng sát `H01` Mục 7a).<br>2. Trên Web, `Salesperson` bấm **Xác nhận đã dán tem** (`POST /mark-ready` → `READY_FOR_SALE`).<br>3. **Mời Quý thầy cô dùng camera điện thoại thường (bật 4G) quét trực tiếp tem QR** trên máy chiếu/tem giấy để mở `https://refurbcheck.store/trace/...`. | - **HTTP GET chỉ đọc (`TR-06`)**: in lại tem không đổi mã QR, KTV không có quyền đổi trạng thái bán (`POST /mark-ready` chặn `403`).<br>- **Mở thẳng bằng 4G không cảnh báo SSL**, không cần đăng nhập, ưu tiên 7 khối (Pin → Thay LK → Điểm/Hạng → Ẩn PII → Bảo hành → 25 mục → 4 ảnh).<br>- **Zero-PII tuyệt đối (`BR-06`)**. |
| **`08:30 – 10:00`** | **Chặng 6 — Bán lẻ, Bảo hành & Dashboard** (`Salesperson` & `Admin`) | 1. `Salesperson` vào `/admin/sales` xuất bán lẻ → `SOLD`, kích hoạt tự động bảo hành `6 tháng` (Hạng B).<br>2. Vào `/admin/warranties`, tra cứu IMEI/QR thấy bảo hành còn hạn, lập nhanh phiếu bảo hành `WAR-*` phân công KTV.<br>3. Chuyển về Tab **Admin `/admin/dashboard`**: trình chiếu biểu đồ KPI `Recharts`, cảnh báo tồn kho thấp, chuông thông báo In-app và kết thúc demo. | - Khép kín trọn vẹn **9 trạng thái vòng đời `BR-02`**.<br>- Chốt số liệu thực nghiệm: **Locust 50 đồng thời `p95 = 120 ms`**, **`6/6` E2E PASS trên AWS EC2**, **R8 Release ký số `v2/v3`**, **CI `3/3` xanh**. |

---

## 3. Phương án Dự phòng (Plan B) khi xảy ra sự cố tại phòng bảo vệ

| Sự cố có thể gặp | Dấu hiệu | Cách ứng cứu tức thì (< 30 giây) |
|---|---|---|
| **Hội trường mất Internet / sóng 4G yếu** | Không mở được `https://refurbcheck.store` | Chuyển ngay sang **Plan B cục bộ** trên laptop (`make up-prod-local` chạy sẵn `https://localhost`) + cắm cáp USB chạy `make adb-reverse` để app Android kết nối thẳng qua cổng USB loopback `127.0.0.1:8000`. |
| **LLM Gemini chậm `> 5s` hoặc chạm hạn mức `429` khi demo** | Nút hỏi AI mất ~5 giây hoặc báo chế độ dự phòng | **Biến thành điểm cộng kiến trúc:** chỉ ngay biểu ngữ hổ phách *“Dịch vụ suy luận AI tạm thời gián đoạn, hiển thị danh sách linh kiện tương thích từ kho”* và nhấn mạnh đây chính là cơ chế **Fallback 5s (`NFR-07`)** giúp KTV không bao giờ bị gián đoạn công việc. |
| **Máy chiếu mờ khiến điện thoại khó bắt nét QR từ xa** | Camera không nhận mã QR trên phông chiếu | Đưa trực tiếp **tem QR giấy in sẵn** hoặc màn hình điện thoại cầm tay lại gần bàn Hội đồng để quét trực tiếp vào `https://refurbcheck.store/trace/...`, đồng thời chiếu song song chế độ Mobile `390×844` trên màn chiếu. |

---

## 4. Bộ 16 Câu hỏi Phản biện Hội đồng (Q&A) & Hướng Trả lời Chuẩn

### Nhóm 1 — Kiến trúc, CSDL & Toàn vẹn nghiệp vụ (`BR-01` – `BR-06`)

**Câu 1: Tại sao không đặt `UNIQUE` trực tiếp trên cột `imei_1`/`imei_2` của bảng `devices` mà phải dùng Partial Unique Index (`BR-01`)?**
- *Trả lời:* Trong thực tế kinh doanh máy cũ, một chiếc điện thoại sau khi bán (`SOLD`) hoặc hoàn trả người bán (`RETURNED_TO_SELLER`) hoàn toàn có thể quay lại cửa hàng để thu mua lần 2 ở vòng đời mới. Nếu dùng `UNIQUE` cứng toàn bảng sẽ không thể tiếp nhận lại thiết bị đó. Dùng **Partial Unique Index** (`WHERE status NOT IN ('RETURNED_TO_SELLER', 'SOLD')`) vừa chặn tuyệt đối việc nhập trùng máy đang xử lý (`HTTP 409`), vừa lưu trọn lịch sử đa vòng đời theo cùng một IMEI.

**Câu 2: Hệ thống bảo đảm phiếu kiểm định sau khi khóa không bị sửa lén dữ liệu như thế nào (`BR-04`)?**
- *Trả lời:* Áp dụng khóa bất biến 2 lớp: (1) tầng **Backend Service** kiểm tra `is_locked = true` trả `HTTP 403/409`; (2) tầng **CSDL PostgreSQL** cài đặt đủ **3 Triggers** (`trg_lock_inspection_records`, `trg_lock_inspection_details`, `trg_lock_replacement_history`) chặn cứng mọi câu lệnh `UPDATE`/`DELETE` kể cả khi truy cập trực tiếp bằng SQL vào bảng cha lẫn 2 bảng con. Đã kiểm chứng trực tiếp trên cả DB cục bộ lẫn DB Production AWS EC2.

**Câu 3: Khi 2 Admin cùng duyệt xuất kho chiếc linh kiện cuối cùng (`stock = 1`), hệ thống tránh âm kho bằng cách nào (`BR-05`)?**
- *Trả lời:* Toàn bộ thao tác kiểm tra tồn, trừ `spare_parts.stock_quantity` và ghi `replacement_history` nằm trong **1 ACID Transaction** sử dụng khóa bi quan mức dòng **`SELECT ... FOR UPDATE`** (khóa đa linh kiện theo thứ tự `part_id ASC` chống deadlock) kết hợp `populate_existing=True` tránh đọc cache cũ của SQLAlchemy. Nếu bất kỳ linh kiện nào thiếu tồn, toàn bộ transaction tự rollback và trả `HTTP 409`. Đã kiểm thử tranh chấp đồng thời bằng đa luồng `Barrier(2)` cho kết quả chính xác `[200, 409]` và tồn kho dừng ở `0`.

**Câu 4: Tại sao một máy có điểm `96/100` (≥ 90) nhưng vẫn chỉ xếp `Hạng B` thay vì `Hạng A` (`BR-03`)?**
- *Trả lời:* Theo quy tắc phân hạng ưu tiên `REJECTED → A → B → C`, **Hạng A (Like New)** yêu cầu kép: vừa đạt `>= 90` điểm **và** không có bất kỳ hạng mục nào `FAIL_REPLACE` (linh kiện nguyên bản 100%). Khi máy thay pin (`CK08`, trừ 8 điểm) xong trong khi còn `CK01` (-4 điểm), điểm được cộng hoàn 8 điểm (`88 → 96đ`) phản ánh tình trạng vận hành tốt nhưng hạng bị giới hạn tối đa ở **Hạng B** để minh bạch với người mua rằng máy đã thay linh kiện hao mòn.

**Câu 5: Làm thế nào đảm bảo tính điểm trên Android lúc chấm dở khớp 100% với Backend khi nộp phiếu?**
- *Trả lời:* Xây dựng bộ **16 vector kiểm thử chuẩn dùng chung** (`docs/specs/scoring_test_vectors.json`) phủ mọi ca biên (`59đ → REJECTED`, `CK25 FAIL_REPLACE → REJECTED`, `>= 90` nguyên bản `→ A`, `>= 90` thay pin `→ B`, thay màn hình `→ C`, hoàn điểm sau `complete-refurbish`). Cả `InspectionPricingService` (Python Pytest) và `InspectionScoringEngine` (Kotlin JUnit) đều bắt buộc vượt qua `16/16` vector này.

**Câu 6: Làm sao chắc chắn trang công khai `/trace/:qrCode` không bị rò rỉ thông tin cá nhân người bán cũ (`BR-06`) và không bị kẻ xấu dò quét?**
- *Trả lời:* Ba cơ chế đồng thời: (1) Token `qr_code` sinh ngẫu nhiên 64 ký tự hex (`secrets.token_hex(32)` — 256 bit entropy, không thể đoán tuần tự); (2) Endpoint công khai dùng **Response DTO riêng độc lập** không JOIN trường PII của bảng `customers` và kiểm thử tự động đệ quy xác nhận `0` khóa/giá trị trong 6 trường PII trên cả JSON lẫn DOM; (3) Nginx đặt vùng **Rate Limiting `public_trace_limit` (`5 req/giây`, `burst=10`)** trả `HTTP 429` kèm `Retry-After: 5` (đã xác minh bắn 24 yêu cầu đồng thời lên `https://refurbcheck.store` chặn đúng 12 yêu cầu `429`).

### Nhóm 2 — Ứng dụng Android, Ngoại tuyến & Đóng gói Release

**Câu 7: Tại sao nhân viên bán hàng tiếp nhận `BM-01` trên Web Dashboard còn ứng dụng Android chỉ dành riêng cho Kỹ thuật viên?**
- *Trả lời:* Qua khảo sát tại quầy tiếp nhận (`UC01`), nhân viên bán hàng cần nhập thông tin khách hàng, tải 4 ảnh góc và dùng **đầu đọc mã vạch USB** rất nhanh trên máy tính quầy; trong khi kỹ thuật viên (`UC02`) thao tác cơ động tại bàn sửa chữa, cần **CameraX/ML Kit quét & đọc OCR IMEI**, chấm 25 hạng mục một tay, xem/in tem kiểm định và lưu nháp khi mất sóng. Việc chuyên biệt hóa giúp tối giản giao diện, siết chặt phân quyền RBAC theo nền tảng và giảm tối đa rủi ro sai sót.

**Câu 8: Nếu kỹ thuật viên bật chế độ máy bay, kiểm định liên tiếp nhiều máy, tắt hẳn ứng dụng rồi có mạng lại thì xử lý thế nào (`NFR-06`, `TR-03`)?**
- *Trả lời:* Mỗi bản nháp trong **Room SQLite** được gán một mã **`client_offline_id` duy nhất** (gắn `UNIQUE` ở PostgreSQL), còn ảnh lỗi đã nén được lưu bền vững tại `filesDir/pending_defect_photos` (không bị Android OS dọn như `cacheDir` và chỉ xóa sau khi nộp phiếu thành công). Khi có mạng trở lại, `WorkManager` (`InspectionSyncWorker`) luôn đồng bộ **toàn bộ hàng đợi bản nháp đang chờ** (không ghi đè mất máy trước) và Backend kiểm tra trùng `client_offline_id` bảo đảm idempotent.

**Câu 9: Khi bật R8 Full-Mode obfuscation trên `app-release.apk`, làm sao bảo đảm Retrofit, Room DB và ML Kit không bị crash lúc chạy thật?**
- *Trả lời:* Toàn bộ **`38/38` lớp DTO** đều có `@SerializedName` tường minh, kết hợp tệp `app/src/main/keepRules/rules.keep` giữ thuộc tính `Signature`/`Metadata`, giao diện Retrofit `InspectionApiService`, `RefurbCheckDatabase_Impl`, constructor `InspectionSyncWorker`, `CameraXConfig$Provider`, các lớp JNI ML Kit và đặc biệt là constructor không tham số của các lớp `ComponentRegistrar` (khắc phục cơ chế cắt constructor của R8 Full-Mode trên AGP 9). Bản phát hành `64,05 MB` (obfuscate `286` lớp UI) đã vượt qua kiểm định `apksigner v2/v3`, `zipalign -p 4`, kiểm tra tự động `seeds.txt` và chạy ổn định qua 4G trên thiết bị thật Xiaomi.

### Nhóm 3 — AI Chatbot & Hiệu năng Hệ thống

**Câu 10: Làm thế nào khống chế AI Chatbot không bịa mã linh kiện không có trong kho (`Anti-Hallucination`)?**
- *Trả lời:* Kết hợp 4 lớp phòng vệ: (1) ngữ cảnh tối giản không chứa PII (`< 150` từ); (2) ép gọi công cụ `search_compatible_spare_parts` với tham số `model_id` khóa cứng từ Backend theo đúng máy đang kiểm định; (3) lớp hậu kiểm Regex phía máy chủ tự động lọc bỏ mọi mã không tồn tại trong kết quả PostgreSQL vừa truy vấn; (4) ép cảnh báo rõ khi `stock_quantity = 0`. Đánh giá thực nghiệm trên 12 kịch bản đạt **`0,0%` bịa mã** và **`5/5` cảnh báo hết hàng**.

**Câu 11: Nếu dịch vụ LLM (Gemini/OpenAI) ngừng hoạt động, hết quota hoặc mạng chậm > 5 giây thì quy trình kiểm định có bị tắc không?**
- *Trả lời:* Hoàn toàn không. Thứ nhất, `AIAssistantService` đặt đồng hồ đơn điệu cứng `MonotonicDeadline(5,0s)` (cập nhật cả `socket.settimeout` sau TLS handshake): vượt 5s hoặc gặp `HTTP 503`/`429` lập tức chuyển **Fallback truy vấn thẳng PostgreSQL `part_compatibilities`** (thực đo cắt lúc `5.015,6 ms`, `HTTP 503` trong `11,2 ms`, `HTTP 429` trong `8,2 ms`). Thứ hai, màn hình Checklist trên Android luôn có **Bộ chọn linh kiện kho thủ công** hoạt động độc lập 100% kể cả khi tắt AI hoặc ngoại tuyến.

**Câu 12: Hệ thống đã tối ưu gì để đạt `p95 = 120 ms < 200 ms` dưới tải 50 người dùng đồng thời (`NFR-01`)?**
- *Trả lời:* Hai tối ưu chính: (1) **Tầng CSDL:** thiết kế đủ 13 chỉ mục nghiệp vụ (B-Tree, Composite, Partial Index) giúp `6/6` truy vấn lõi chạy trong `< 0,20 ms` qua `EXPLAIN ANALYZE`; (2) **Tầng ứng dụng:** chạy FastAPI Uvicorn `--workers 2` và cấu hình SQLAlchemy Connection Pool (`DB_POOL_SIZE=20`, `DB_MAX_OVERFLOW=20`, tối đa `80` kết nối < `max_connections=100` của PostgreSQL) giúp xử lý **`5.897` requests / 45s (`132,78 req/s`)**, **`0%` lỗi** và **`p95 = 120,0 ms`**.

### Nhóm 4 — Bảo mật, Triển khai AWS EC2 & Thiết kế Nghiệp vụ

**Câu 13: Tại sao tách `GET /qr-label` với `POST /mark-ready`, và tại sao cho phép Kỹ thuật viên in tem trên Android nhưng vẫn chặn chuyển trạng thái `READY_FOR_SALE`?**
- *Trả lời:* Theo chuẩn RESTful HTTP (`TR-06`), `GET` phải an toàn và chỉ đọc để cho phép xem trước/in lại tem nhiều lần khi máy in kẹt giấy mà không làm đổi trạng thái hay mã QR. Mở quyền **chỉ đọc** `GET /qr-label` (`can_mark_ready = false`) cho Kỹ thuật viên trên Android giúp đáp ứng trọn vẹn Mục 7a Đề cương H01 (in/lưu ảnh tem kiểm định tại bàn kỹ thuật), đồng thời vẫn chặn `POST /mark-ready` (`HTTP 403`) để bảo toàn nguyên tắc tách bạch nhiệm vụ bán hàng và kiểm định (`BR-04`).

**Câu 14: Ở tính năng Quản lý nhân sự, làm sao tránh trường hợp Admin mới tạo đi khóa ngược lại tài khoản Admin ban đầu?**
- *Trả lời:* Hệ thống áp dụng **mô hình phân cấp Quản trị gốc và Quản trị ủy quyền** trên đúng 3 vai trò chuẩn mà không cần thay đổi lược đồ CSDL: tài khoản Quản trị gốc (`ROOT_ADMIN_USERNAME=admin`) được bảo vệ tuyệt đối; chỉ Quản trị gốc được tạo, nâng quyền, sửa hoặc khóa các tài khoản `ADMIN` khác, còn Quản trị ủy quyền chỉ quản lý `SALESPERSON`/`TECHNICIAN` (cố tác động vào Quản trị gốc hoặc Admin ngang hàng bị chặn `HTTP 403`). Mọi tài khoản cũng bị chặn tự khóa/tự hạ quyền (`HTTP 409`).

**Câu 15: Triển khai thực tế trên AWS EC2 cần xử lý những bài toán bảo mật & vận hành nào so với môi trường phát triển cục bộ?**
- *Trả lời:* Bốn lớp phòng vệ thực tế đã áp dụng trên `https://refurbcheck.store`: (1) **Fail-fast cấu hình Production** tại `config.py` chặn khởi động nếu còn JWT secret yếu/mẫu hoặc `localhost`, đồng thời tắt `/docs` trả `404` và ngăn `seed.py` ghi đè mật khẩu tài khoản hiện có; (2) **Mạng & SSL thật**: Security Group chỉ mở `80`/`443` công khai (đóng `5432`/`8000`), chứng chỉ **Let's Encrypt** dùng symlink + cron tự gia hạn `03:30` gọi `nginx -s reload` không gián đoạn dịch vụ; (3) **Chống OOM & Sao lưu**: tạo `2 GiB Swapfile` cho `t3.micro`, chạy `backup_prod.sh` lúc `02:00` hằng đêm nén `pg_dump` + `/app/uploads` kèm kiểm chứng `SHA-256`; (4) **CI tự động**: GitHub Actions kiểm thử Backend, Web bundle sạch mock và đối soát Specs trên mỗi Pull Request.

**Câu 16: Hạn chế lớn nhất của hệ thống hiện tại là gì và hướng phát triển khả thi nhất nếu đưa ra thị trường?**
- *Trả lời:* Hạn chế lớn nhất là khâu đánh giá 25 tiêu chí phần cứng vẫn phụ thuộc thao tác nhập tay của kỹ thuật viên và giá tham chiếu `BaseMarketPrice` cấu hình tĩnh. Hướng phát triển thực tế và mang lại hiệu quả cao nhất là: (1) xây dựng cầu nối USB (`ADB`/`libimobiledevice`) tự đọc IMEI, dung lượng pin, số chu kỳ sạc điền thẳng vào phiếu; (2) áp dụng mô hình Học máy dự báo giá thu mua–bán lẻ theo dữ liệu thị trường; và (3) mở rộng kiến trúc đa chi nhánh kèm hóa đơn điện tử/VietQR.
