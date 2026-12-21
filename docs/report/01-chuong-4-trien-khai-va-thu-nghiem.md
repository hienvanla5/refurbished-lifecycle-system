# CHƯƠNG 4. TRIỂN KHAI VÀ THỬ NGHIỆM HỆ THỐNG

> *Bản thảo hoàn thiện chuẩn học thuật (Tuần 10 — `BE-037`, `WEB-023`, `AND-021`), sẵn sàng dán trực tiếp vào Chương 4 của Báo cáo ĐATN. Mọi số liệu được đối soát 100% từ kết quả thực thi sống trong `docs/evidence/week9/` và `docs/evidence/week10/`.*

---

## 4.1. Môi trường triển khai và đóng gói phần mềm (PI 4.1)

### 4.1.1. Cấu hình môi trường máy chủ và dịch vụ

Toàn bộ phần máy chủ nghiệp vụ, cơ sở dữ liệu và giao diện web được đóng gói đồng nhất theo kiến trúc container hóa bằng **Docker Compose** (`docker-compose.prod.yml`), vận hành trên mạng nội bộ cô lập `app-network` và đặt sau lớp **Nginx Reverse Proxy** hỗ trợ HTTPS/HTTP2. Hệ thống đã được triển khai trực tuyến trên **AWS EC2 Ubuntu `24.04.5 LTS`** (`t3.micro` `2 vCPU`, `1 GiB RAM` + `2,0 GiB Swapfile`, `20 GiB EBS gp3`, Elastic IP `52.65.131.136`), gắn tên miền Namecheap **`https://refurbcheck.store`** kèm chứng chỉ **Let's Encrypt HTTPS** tự gia hạn hằng ngày (`crontab` `03:30`), sao lưu tự động hằng đêm (`02:00` bằng `scripts/backup_prod.sh` kèm kiểm chứng `SHA-256`) và quy trình **GitHub Actions CI** xanh `3/3` luồng (`NFR-08`, `PI 4.1`), che giấu hoàn toàn cổng `5432` và `8000` khỏi Internet.

**Bảng 4.1a: Cấu hình các container và thành phần hạ tầng triển khai Production**

| Dịch vụ (Container) | Image nền / Công nghệ | Cổng mở ra Host | Vai trò & Cấu hình tối ưu |
|---|---|---|---|
| `db` (`refurbished_prod_postgres`) | `postgres:15-alpine` (`PostgreSQL 15.20`) | Không mở cổng ngoài *(chỉ nội bộ `app-network:5432`)* | Lưu trữ 14 bảng chuẩn 3NF, 37 chỉ mục (`pg_indexes`), 3 Trigger khóa bất biến `BR-04`; gắn volume bền vững `postgres_prod_data` và `healthcheck` `pg_isready`. |
| `backend-api` (`refurbished_prod_backend`) | `python:3.14-slim` + `FastAPI` + `Uvicorn` (`--workers 2 --proxy-headers`) | Không mở cổng ngoài *(chỉ nội bộ `app-network:8000`)* | Chạy dưới tài khoản phi đặc quyền `appuser`; tự động áp dụng `alembic upgrade head`; cơ chế **fail-fast** từ chối khởi động Production khi secret yếu/`localhost`; tắt `/docs` công khai (`ENABLE_API_DOCS=false` → `404`); `seed.py` bảo toàn mật khẩu tài khoản hiện có; SQLAlchemy Connection Pool `20+20`; gắn volume `/app/uploads`. |
| `nginx` (`refurbished_prod_nginx`) | Multi-stage `node:22-alpine` (build React 19 + Vite, `0` mã mock DevFixtures) → `nginx:1.27-alpine` | `80/tcp` (chuyển hướng `301` chống phản xạ Host) & `443/tcp` (HTTPS TLS 1.3, HTTP/2) | Mẫu `default.conf.template` gắn `${DOMAIN_NAME}`; phục vụ SPA Web Dashboard & `/trace/:qrCode`, ảnh `/uploads/*`, proxy ngược `/api/*`; mount `/var/www/certbot` & liên kết mềm chứng chỉ **Let's Encrypt** nhận cert mới qua `nginx -s reload`, nén Gzip, 6 Security Headers và 3 vùng Rate Limit. |

Song song với bản Production, hệ thống duy trì cấu hình phát triển cục bộ (`docker-compose.yml`) cho phép chạy nhanh cơ sở dữ liệu PostgreSQL và Backend API phục vụ phát triển và kiểm thử tích hợp tự động.

### 4.1.2. Quy trình đóng gói ứng dụng Mobile Android

Ứng dụng dành riêng cho Kỹ thuật viên (**RefurbCheck**, mã gói `com.hienvla05.deviceinspection`) được phát triển bằng **Kotlin 2.2.10**, **Jetpack Compose Material Design 3** (BOM `2026.02.01`), biên dịch trên **Android Gradle Plugin (AGP) 9.4.1** với ngưỡng tương thích **`minSdk = 26` (Android 8.0 Oreo)** và **`targetSdk = 37`**.

Quy trình tối ưu và đóng gói tệp phát hành `app-release.apk` được chuẩn hóa theo 4 bước khép kín:

1. **Tối ưu mã nguồn, làm rối R8 và khóa HTTPS phát hành:** Bật cấu hình `optimization { enable = true }` trong `app/build.gradle.kts` kèm tập luật `app/src/main/keepRules/rules.keep` (bảo vệ `Signature`/`Metadata`, `@SerializedName` trên toàn bộ `38/38` lớp DTO, `InspectionApiService`, `RefurbCheckDatabase_Impl`, `InspectionSyncWorker`, `CameraXConfig$Provider`, JNI và hàm khởi tạo không tham số của các lớp ML Kit `ComponentRegistrar` dưới chế độ R8 Full-Mode trên AGP 9). Kích thước bản dựng giảm từ **`84,96 MB`** xuống **`64,05 MB`** (`-24,7%`), đóng gói gọn trong **`1` tệp `classes.dex`**, làm rối tên **`286` lớp giao diện UI**; đồng thời tác vụ `VerifyReleaseApiUrlTask` chặn cứng `http://`/`10.0.2.2`, ép bản Release trỏ thẳng **`https://refurbcheck.store/`** (nâng `connectTimeout` lên `12s` cho mạng 4G/5G).
2. **Thiết lập quyền tối thiểu và bảo vệ dữ liệu cục bộ:** Khai báo đúng 3 quyền (`INTERNET`, `ACCESS_NETWORK_STATE`, `CAMERA`), loại bỏ hoàn toàn quyền bộ nhớ ngoài diện rộng (`READ/WRITE_EXTERNAL_STORAGE`) bằng `FileProvider` (lưu ảnh lỗi chờ đồng bộ bền vững tại `filesDir/pending_defect_photos` tránh OS tự dọn `cacheDir` và xuất ảnh tem tạm tại `cacheDir/shared_qr_labels`) kết hợp Android Photo Picker. Đặt `android:allowBackup="false"`, loại trừ tuyệt đối JWT DataStore và Room DB khỏi sao lưu đám mây/ADB.
3. **Ký số phát hành chuẩn PKCS12 RSA-2048:** Tách rời hoàn toàn khóa ký số khỏi Git; bật tường minh **`enableV2Signing = true`** và **`enableV3Signing = true`** ký bằng chứng chỉ `CN=RefurbCheck Release, O=ICTU DATN`.
4. **Kiểm chứng tự động 5 lớp trước phát hành (`scripts/verify_android_release_apk.py`):** Vượt qua `apksigner verify` (**v2/v3**, chặn chứng chỉ Debug), `zipalign -c -p 4` trên `24` thư viện native `.so`, `aapt2` xác nhận `minSdk=26`, `targetSdk=37`, `debuggable=false`, đối soát R8 `mapping.txt`/`seeds.txt` (xác nhận giữ nguyên `InspectionApiService`, Room, WorkManager và `MlKitBarcodeRegistrarInit`/`MlKitTextRegistrarInit`), cài trực tiếp trên Xiaomi Android 16 đạt khởi động lạnh **`239–284 ms`**, **`0` crash Logcat**.

### 4.1.3. Cấu hình các biện pháp bảo mật cơ bản

Hệ thống áp dụng chiến lược phòng thủ nhiều lớp từ tầng mạng biên (Nginx) đến tầng ứng dụng (FastAPI/Android) và tầng cơ sở dữ liệu (PostgreSQL):

- **Mã hóa đường truyền & Tiêu đề bảo mật HTTP:** Mọi yêu cầu HTTP cổng `80` bị chuyển hướng cứng `301` sang HTTPS (`TLS 1.2/1.3`). Nginx ẩn phiên bản máy chủ (`server_tokens off`, chỉ trả `Server: nginx`) và gắn đồng thời **6 Security Headers** trên mọi phản hồi: `Strict-Transport-Security` (HSTS), `Content-Security-Policy` (CSP giới hạn nguồn tài nguyên, chỉ mở phông chữ `Be Vietnam Pro`/`JetBrains Mono`), `X-Frame-Options: SAMEORIGIN`, `X-Content-Type-Options: nosniff`, `Referrer-Policy` và `Permissions-Policy`. Phía Android Release mặc định chặn hoàn toàn lưu lượng HTTP không mã hóa (`cleartextTrafficPermitted="false"` trong `network_security_config.xml`).
- **Kiểm soát CORS & Chống tấn công vét cạn (Rate Limiting):** Chính sách CORS đơn nguồn (single-origin) giới hạn rõ danh sách domain được phép gọi API, không trùng lặp header `Access-Control-Allow-Origin`. Nginx thiết lập **3 vùng giới hạn tốc độ (`limit_req_zone`)** trả về chuẩn JSON Envelope `HTTP 429` kèm `Retry-After`: vùng `auth_login_limit` (`10 req/phút`, `burst=5`) chống dò mật khẩu brute-force tại `/api/v1/auth/login`; vùng `public_trace_limit` (`5 req/giây`, `burst=10`) chống dò quét token QR tại `/api/v1/public/trace/*` (đã nghiệm thu thực tế bắn burst 25 yêu cầu trả đúng `16` phản hồi `404` và chặn `9` yêu cầu `429`); và vùng `api_general_limit` (`60 req/giây`, `burst=120`) cho các endpoint nghiệp vụ chung.
- **Xác thực, Phân quyền RBAC & Chống chiếm quyền Quản trị:** Mật khẩu nhân sự được băm một chiều bằng **`bcrypt`**; phiên làm việc dùng **JWT HS256** phi trạng thái kết hợp kiểm soát nền tảng (`client_platform`: ứng dụng Android chỉ chấp nhận `TECHNICIAN`; Web chỉ chấp nhận `ADMIN` và `SALESPERSON`). Ở chức năng quản trị tài khoản nhân sự (`BE-030`), hệ thống áp dụng mô hình **1 Quản trị gốc (`ROOT_ADMIN_USERNAME=admin`) + Quản trị ủy quyền** trên 3 vai trò chuẩn, ngăn chặn triệt để rủi ro quản trị viên ngang hàng khóa hoặc hạ quyền nhau (trả cứng `HTTP 403`/`409`).
- **Bảo vệ dữ liệu cá nhân PII (`BR-06`) & Bất biến kiểm định (`BR-04`):** Token QR công khai được sinh ngẫu nhiên 64 ký tự thập lục phân (`secrets.token_hex(32)` — 256 bit entropy). Endpoint công khai `/api/v1/public/trace/{qr_code}` sử dụng Schema DTO độc lập loại bỏ tuyệt đối cả 6 trường nhạy cảm (`seller_id`, `buyer_id`, `full_name`, `phone_number`, `cccd_number`, `address`); giao diện Web nội bộ áp dụng che bớt (`masking`) CCCD và số điện thoại cho cả người bán lẫn người mua. Toàn bộ bí mật môi trường (`.env`, `.env.prod`, API key LLM, chứng chỉ SSL `*.pem`/`*.key`, `keystore.properties`, `*.jks`) đều được quản lý ngoài Git và chỉ lưu phía Backend.

---

## 4.2. Kết quả thi công các phân hệ (PI 3.1, PI 3.2, PI 3.3, PI 3.4)

### 4.2.1. Kết quả thi công cơ sở dữ liệu

Phân hệ cơ sở dữ liệu được triển khai trên **PostgreSQL 15.20** thông qua **14 ORM Models SQLAlchemy** quản lý phiên bản lược đồ bằng **Alembic** (`0001_initial_schema` và `0002_add_client_offline_id`), khớp hoàn chỉnh với thiết kế chuẩn 3NF ở Chương 3 và bảng đối soát đồng bộ:

- **Toàn vẹn quan hệ và nghiệp vụ cốt lõi:** Toàn bộ khóa ngoại vòng đời áp dụng `ON DELETE RESTRICT` để ngăn xóa nhầm lịch sử kiểm định/bán hàng/bảo hành. Bảng `inspection_details` bổ sung đầy đủ cột `suggested_part_id` tham chiếu `spare_parts(part_id)` phục vụ xuất kho nguyên tử Cổng 3. Bảng `devices` thay ràng buộc `UNIQUE` toàn bảng bằng **2 chỉ mục duy nhất bán phần (`uq_devices_active_imei1`, `uq_devices_active_imei2` với điều kiện `WHERE status NOT IN ('RETURNED_TO_SELLER', 'SOLD')`)**, vừa ngăn trùng máy đang xử lý vừa cho phép thu mua lại thiết bị cũ ở vòng đời kế tiếp (`BR-01`).
- **Ba PostgreSQL Triggers khóa bất biến (`BR-04`):** Cài đặt đủ 3 trigger mức hàng (`trg_lock_inspection_records`, `trg_lock_inspection_details`, `trg_lock_replacement_history`) tự động chặn cứng mọi lệnh `UPDATE`/`DELETE` ở cả tầng cơ sở dữ liệu ngay khi `inspection_records.is_locked = TRUE`.
- **Hệ thống 13 chỉ mục tối ưu nghiệp vụ (`37` chỉ mục trên `pg_indexes`):** Bao gồm chỉ mục B-Tree cho `qr_code`, `imei_1`/`imei_2`, `serial_number`, chỉ mục ghép `(status, created_at DESC)`, `(device_id, is_locked)`, chỉ mục tra cứu linh kiện tương thích `idx_part_compat_model`, chỉ mục bán phần cảnh báo tồn kho thấp `idx_spare_parts_low_stock`, chỉ mục chống trùng phiếu bảo hành đang mở `idx_warranty_open_unique` và chống trùng đồng bộ ngoại tuyến `uq_inspection_records_client_offline_id`.

![Hình 4.1: Lược đồ 14 bảng chuẩn 3NF, 13 chỉ mục tối ưu nghiệp vụ và 3 PostgreSQL Triggers khóa bất biến (BR-04)](../evidence/week9/fig_4_2_1_db_schema_indexes.png)
*Hình 4.1: Lược đồ 14 bảng chuẩn 3NF, 13 chỉ mục tối ưu nghiệp vụ và 3 PostgreSQL Triggers khóa bất biến (`BR-04`)*

Kết quả đo kế hoạch thực thi `EXPLAIN (ANALYZE, BUFFERS)` trên tập dữ liệu thực nghiệm PI 4.2 (`169` thiết bị, `258` phiếu kiểm định, `6.450` chi tiết `inspection_details`) xác nhận **6/6 truy vấn cốt lõi** đều sử dụng đúng chỉ mục thiết kế (Index Scan / Bitmap Index Scan) với thời gian thực thi dưới **`0,20 ms`** (tra cứu QR công khai `0,040 ms`, tra cứu IMEI `0,064 ms`, lọc trạng thái `0,122 ms`, lấy phiếu đã khóa `0,034 ms`, AI tra linh kiện tương thích `0,185 ms`, cảnh báo tồn kho thấp `0,070 ms`).

![Hình 4.2: Kết quả phân tích kế hoạch thực thi EXPLAIN (ANALYZE, BUFFERS) của 6 truy vấn cốt lõi trên dữ liệu PI 4.2](../evidence/week9/fig_4_2_1_explain_analyze.png)
*Hình 4.2: Kết quả phân tích kế hoạch thực thi `EXPLAIN (ANALYZE, BUFFERS)` của 6 truy vấn cốt lõi trên dữ liệu PI 4.2*

### 4.2.2. Kết quả xây dựng phân hệ Backend Server và Swagger

Phân hệ Backend được xây dựng trên **FastAPI (Python 3.14 ASGI)** theo kiến trúc 3 tầng tách biệt rõ trách nhiệm: **Router (`app/api/v1/`) → Service (`app/services/`) → Repository (`app/repositories/`)**, chuẩn hóa toàn bộ đầu ra bằng **JSON Envelope 4 trường** (`success`, `code`, `message`, `data`) và mã lỗi nghiệp vụ thống nhất theo Bảng 3.7.

- **Hoàn thiện 100% hợp đồng API (`39` đường dẫn OpenAPI 3.1):** Bao phủ đầy đủ 5 Use Case chính (`UC01`–`UC05`), các cổng nghiệp vụ bổ sung (`POST /start-inspection`, `POST /complete-refurbish`, tách `GET /qr-label` chỉ đọc với `POST /mark-ready`, `POST /release-inspection` nhả khóa máy kẹt), mô-đun **AI Chatbot** (`POST /api/v1/ai/diagnose` với timeout cứng `5,0s` và fallback kho trực tiếp) và nhóm tính năng quản trị mở rộng (`users`, `dashboard/stats`, `device-models`, `criteria`, `audit-logs`, `notifications`).
- **Đảm bảo tính nguyên tử và đồng nhất quy tắc:** Các giao dịch nhạy cảm (nhận kiểm định `TR-02`, xuất kho linh kiện Cổng 3 `BR-05`, thay đổi tồn kho, khóa phiếu, tạo hóa đơn bán lẻ `TR-07`) đều thực thi trong ACID transaction với khóa mức dòng **`SELECT ... FOR UPDATE`** (khóa đa dòng theo thứ tự `part_id ASC` chống deadlock) kèm `populate_existing=True` tránh dữ liệu cũ trên Identity Map. Động cơ chấm điểm `InspectionPricingService` đạt độ khớp `100%` với ứng dụng Android trên cùng tập 16 vector chuẩn (`scoring_test_vectors.json`).
- **Kiểm định tự động:** Bộ kiểm thử Backend gồm **`176/176` ca Pytest** thực thi trên PostgreSQL 15 đạt tỷ lệ vượt qua `100%` (bao gồm tranh chấp đồng thời `Barrier(2)`, cứng hóa Production, bảo toàn mật khẩu `seed.py`, mở quyền `ADMIN` tải ảnh và quyền chỉ đọc `GET /qr-label` cho `TECHNICIAN`, chạy tự động xanh trên GitHub Actions CI), kiểm tra tĩnh `ruff check` sạch `0` lỗi và đồng bộ tự động `docs/specs/openapi.json`.

![Hình 4.3: Tổng quan giao diện tài liệu RESTful API tự động chuẩn OpenAPI 3.1 (Swagger UI /docs)](../evidence/week9/fig_4_2_2_swagger_overview.png)
*Hình 4.3: Tổng quan giao diện tài liệu RESTful API tự động chuẩn OpenAPI 3.1 (Swagger UI `/docs`)*

![Hình 4.4: Chi tiết nhóm Endpoint cốt lõi và cấu trúc phản hồi JSON Envelope 4 trường trên Swagger UI](../evidence/week9/fig_4_2_2_swagger_endpoints.png)
*Hình 4.4: Chi tiết nhóm Endpoint cốt lõi và cấu trúc phản hồi JSON Envelope 4 trường trên Swagger UI*

### 4.2.3. Giao diện và luồng hoạt động thực tế của Web Dashboard

Phân hệ Web Dashboard dành cho **Quản trị viên (`Admin`)** và **Nhân viên bán hàng (`Salesperson`)** được xây dựng trên **React 19, Vite, Ant Design 6, Recharts và Axios** với hệ màu Enterprise sáng (`#F1F5F9` / `#0F766E`), 5 nhóm nhãn trạng thái ngữ nghĩa thống nhất, thanh điều hướng Sidebar 3 nhóm phân quyền tự động theo vai trò, thanh tìm nhanh IMEI toàn cục, chuông thông báo In-app (`UC02-E2` máy bị từ chối, `UC05` phiếu bảo hành mới, tồn kho thấp) và hộp thoại xác nhận đăng xuất 2 bước.

Các màn hình nghiệp vụ cốt lõi đã hoàn thiện và nghiệm thu trực tiếp trên môi trường Docker Production HTTPS (`https://localhost`):

1. **Bảng điều khiển thống kê KPI (`DashboardPage` — Hình 4.5):** Hiển thị 4 thẻ chỉ số dẫn nhanh theo bộ lọc thời gian tùy chọn, biểu đồ miền (`AreaChart`) doanh thu bán lẻ tự động gom theo ngày/tháng, biểu đồ tròn (`PieChart`) cơ cấu phân hạng `A/B/C/Từ chối`, biểu đồ cột ngang tỷ lệ lỗi theo 7 nhóm `BM-02`, thanh phân bổ 9 trạng thái vòng đời hỗ trợ bấm lọc trực tiếp sang danh sách thiết bị và bảng cảnh báo linh kiện tồn kho dưới ngưỡng (tận dụng Partial Index `idx_spare_parts_low_stock`).

![Hình 4.5: Giao diện Bảng điều khiển thống kê KPI, biểu đồ tỷ lệ lỗi 7 nhóm BM-02 và cảnh báo tồn kho thấp trên Web Admin](../evidence/week9/fig_4_2_3_web_dashboard_kpi.png)
*Hình 4.5: Giao diện Bảng điều khiển thống kê KPI, biểu đồ tỷ lệ lỗi 7 nhóm `BM-02` và cảnh báo tồn kho thấp trên Web Admin*

2. **Tiếp nhận thiết bị đầu vào `BM-01` (`IntakePage` — Hình 4.6):** Hỗ trợ nhập nhanh chuỗi 15 số IMEI từ đầu đọc mã vạch USB (tự cắt ký tự Enter), tự động gợi ý danh mục màu sắc theo dòng máy, kiểm tra trùng IMEI đang xử lý (`BR-01`) ngay khi lưu và yêu cầu tải đủ **4 ảnh hiện trạng góc máy** (`Mặt trước`, `Mặt sau`, `Cạnh trái`, `Cạnh phải`) có xác thực phía máy chủ (`TR-01`) kèm thông báo bảo vệ PII trước khi máy vào hàng đợi kiểm định.

![Hình 4.6: Giao diện Biểu mẫu tiếp nhận thiết bị đầu vào (BM-01) hỗ trợ máy quét mã vạch USB và tải đủ 4 ảnh góc](../evidence/week9/fig_4_2_3_web_intake_bm01.png)
*Hình 4.6: Giao diện Biểu mẫu tiếp nhận thiết bị đầu vào (`BM-01`) hỗ trợ máy quét mã vạch USB và tải đủ 4 ảnh góc*

3. **Danh sách và chi tiết vòng đời thiết bị (`DevicesPage` & `DeviceDetailPage` — Hình 4.7):** Phân nhóm theo 4 tab giai đoạn kèm số đếm trực tiếp, tìm kiếm theo IMEI/Serial/mã phiếu, giải thích trực quan phân hạng `BR-03` (`Nguyên bản` / `Đã thay N linh kiện`), cho phép in tem QR hàng loạt chỉ đọc (`GET /qr-label`), xem dòng thời gian vòng đời tổng hợp từ 6 bảng nghiệp vụ với SĐT/CCCD người bán–người mua được che bớt (`masking`) và chức năng Admin nhả khóa máy bị kẹt ở trạng thái đang kiểm định.

![Hình 4.7: Giao diện Danh sách thiết bị theo 9 trạng thái vòng đời, bộ lọc nhanh và tìm kiếm theo IMEI/Serial](../evidence/week9/fig_4_2_3_web_devices_list.png)
*Hình 4.7: Giao diện Danh sách thiết bị theo 9 trạng thái vòng đời, bộ lọc nhanh và tìm kiếm theo IMEI/Serial*

4. **Phê duyệt Cổng 3, Chốt giá & Khóa phiếu bất biến (`ApprovalsPage` — Hình 4.8):** Hiển thị chi tiết 25 hạng mục `BM-02`, danh sách linh kiện kỹ thuật viên đề xuất (`suggested_part_id`) đối chiếu tồn kho thời gian thực để Admin duyệt xuất kho nguyên tử (`BR-05`), theo dõi trạng thái kỹ thuật viên xác nhận hoàn tất thay thế (`REFURBISHING` → tính lại điểm/hạng), sau đó chốt giá bán lẻ và kích hoạt khóa bất biến (`LOCKED` + sinh token QR 64 ký tự hex).

![Hình 4.8: Giao diện Phê duyệt xuất kho linh kiện nguyên tử Cổng 3 và chốt giá khóa phiếu bất biến](../evidence/week9/fig_4_2_3_web_approvals_gate3.png)
*Hình 4.8: Giao diện Phê duyệt xuất kho linh kiện nguyên tử Cổng 3 và chốt giá khóa phiếu bất biến*

5. **Quản lý kho linh kiện & Tương thích dòng máy `N-M` (`PartsInventoryPage` — Hình 4.9):** Quản lý đầy đủ 6 nhóm linh kiện (`Pin`, `Màn hình`, `Camera`, `IC/Bo mạch`, `Cổng sạc`, `Âm thanh`), lọc nhanh linh kiện sắp hết/hết hàng (`stock = 0`), điều chỉnh tồn kho an toàn cạnh tranh, gán danh mục tương thích nhiều–nhiều (`part_compatibilities`) và tra cứu lịch sử thay thế linh kiện đa vòng đời theo IMEI.

![Hình 4.9: Giao diện Quản lý kho linh kiện thay thế, cảnh báo tồn kho dưới ngưỡng và tương thích dòng máy N-M](../evidence/week9/fig_4_2_3_web_parts_inventory.png)
*Hình 4.9: Giao diện Quản lý kho linh kiện thay thế, cảnh báo tồn kho dưới ngưỡng và tương thích dòng máy `N-M`*

6. **Xuất bán lẻ & Bảo hành điện tử (`SalesPage` & `WarrantiesPage` — Hình 4.10):** Nhân viên bán hàng xác nhận dán tem QR (`POST /mark-ready`), lập hóa đơn bán lẻ tự động kích hoạt bảo hành theo hạng (`A: 12 tháng`, `B: 6 tháng`, `C: 3 tháng`), tra cứu hạn bảo hành theo IMEI hoặc mã QR, lập phiếu tiếp nhận có phân công kỹ thuật viên (chặn mở trùng theo `TR-08` và chặn chuyển sang `Đang sửa chữa` khi chưa phân công kỹ thuật viên), theo dõi tiến trình 4 bước và xác nhận đóng phiếu trả máy về trạng thái `Đã bán`.

![Hình 4.10: Giao diện Quản lý hóa đơn bán lẻ và tra cứu/xử lý phiếu bảo hành điện tử trên Web Dashboard](../evidence/week9/fig_4_2_3_web_sales_warranty.png)
*Hình 4.10: Giao diện Quản lý hóa đơn bán lẻ và tra cứu/xử lý phiếu bảo hành điện tử trên Web Dashboard*

Ngoài 6 màn hình chính, phân hệ Web hoàn thiện đầy đủ trang **Quản lý nhân sự** (`/admin/users` theo mô hình phân cấp Quản trị gốc và Quản trị ủy quyền) và **Quản trị danh mục dòng máy, 25 tiêu chí & Nhật ký đối soát AuditLog** (`/admin/audit-logs`), đồng thời tách toàn bộ dữ liệu mock thử nghiệm sang tải động có điều kiện chỉ ở môi trường phát triển để gói build Production đạt `0` mã giả lập.

### 4.2.4. Giao diện và luồng hoạt động thực tế của Android App

Ứng dụng di động **RefurbCheck** trên Android được triển khai theo kiến trúc **MVVM (Jetpack Compose Material 3 + Retrofit/OkHttp + CameraX/ML Kit + Room SQLite + WorkManager)**, tối ưu thao tác một tay tại bàn kỹ thuật (`NFR-05`, vùng chạm tối thiểu `48×48 dp`), thuần tiếng Việt không lộ mã nội bộ và đã được kiểm chứng thực tế trên điện thoại vật lý **Xiaomi `24069RA21C` (Android 16 / API 36, độ phân giải `1220×2712`, cỡ chữ hệ thống `1.25x`)**:

1. **Đăng nhập phân quyền chặt cho Kỹ thuật viên (`LoginScreen` — Hình 4.11):** Bản dựng Release R8 tự động ẩn toàn bộ bảng cấu hình máy chủ thử nghiệm, xác thực qua `POST /api/v1/auth/login` với `client_platform="ANDROID"`, lưu JWT vào DataStore và từ chối đăng nhập bằng thông báo tiếng Việt rõ ràng đối với tài khoản `ADMIN`/`SALESPERSON`.

![Hình 4.11: Màn hình Đăng nhập ứng dụng Android bản Release (R8) giới hạn riêng cho vai trò Kỹ thuật viên](../evidence/week9/fig_4_2_4_android_login.png)
*Hình 4.11: Màn hình Đăng nhập ứng dụng Android bản Release (R8) giới hạn riêng cho vai trò Kỹ thuật viên*

2. **Hàng đợi kiểm định & Điều hướng 3 phân hệ (`TechnicianHomeScreen` & `InspectionQueueContent` — Hình 4.12):** Hiển thị duy nhất các thiết bị đã đủ 4 ảnh góc (`TR-01`), hỗ trợ tìm kiếm nhanh, kéo làm mới, sao chép 1 chạm IMEI/Serial, cảnh báo thời gian chờ bằng màu hổ phách (`Chờ 2 ngày`), thanh điều hướng đáy 3 tab với huy hiệu đếm thời gian thực (`Thay linh kiện`, `Bảo hành`) và nút nổi **Quét IMEI**; thông tin hồ sơ cùng hộp thoại xác nhận đăng xuất 2 bước được gom gọn trong biểu tượng avatar góc trên phải.

![Hình 4.12: Màn hình Hàng đợi chờ kiểm định (PENDING_INSPECTION đủ 4 ảnh góc) và điều hướng 3 phân hệ trên thiết bị thật](../evidence/week9/fig_4_2_4_android_queue_home.png)
*Hình 4.12: Màn hình Hàng đợi chờ kiểm định (`PENDING_INSPECTION` đủ 4 ảnh góc) và điều hướng 3 phân hệ trên thiết bị thật*

3. **CameraX + ML Kit Quét mã vạch & Đọc chữ OCR (`ImeiScannerScreen` — Hình 4.13):** Xin quyền Camera runtime mượt mà trên Android 16, tích hợp khung ngắm định vị, bật/tắt đèn pin, chạm lấy nét, chuyển đổi tức thời không khởi động lại camera giữa chế độ **`Mã vạch / QR`** (Code-128, Code-39, QR...) và **`Đọc chữ OCR`** (màn hình `*#06#`, máy 2 SIM, tem mờ với bộ ổn định đồng thuận 2 khung `OcrConsensusStabilizer`), kèm hộp thoại nhập thủ công dự phòng.

![Hình 4.13: Màn hình CameraX + ML Kit hỗ trợ chuyển đổi 1 chạm giữa quét mã vạch/QR và đọc chữ OCR IMEI](../evidence/week9/fig_4_2_4_android_scanner_camerax.png)
*Hình 4.13: Màn hình CameraX + ML Kit hỗ trợ chuyển đổi 1 chạm giữa quét mã vạch/QR và đọc chữ OCR IMEI*

4. **Checklist 25 hạng mục `BM-02`, Chọn linh kiện kho độc lập AI & Tính điểm trực tiếp (`InspectionChecklistScreen` — Hình 4.14):** Sau khi khóa nhận máy nguyên tử (`POST /start-inspection`), kỹ thuật viên đánh giá 25 hạng mục chia 7 nhóm (`Đạt chuẩn` / `Hao mòn` / `Cần thay`), điều chỉnh điểm trừ trong đúng khung chuẩn `[min..max]`, chụp/nén ảnh lỗi (`<= 1600px`, `<= 1,5 MB`) và mở **Bộ chọn linh kiện kho tương thích** lấy trực tiếp từ API/Room cache (hoạt động độc lập 100% kể cả khi không dùng AI). Thanh đáy dính cố định tính tức thời `Điểm sức khỏe`, `Phân hạng` (`90/100 · Hạng B`), `Bảo hành gợi ý` và `Giá đề xuất` (`15.400.000 ₫`) khớp 100% Backend.

![Hình 4.14: Màn hình Checklist 25 hạng mục BM-02 tối ưu một tay, bộ chọn linh kiện kho độc lập AI và thanh tính điểm/giá trực tiếp](../evidence/week9/fig_4_2_4_android_checklist_bm02.png)
*Hình 4.14: Màn hình Checklist 25 hạng mục `BM-02` tối ưu một tay, bộ chọn linh kiện kho độc lập AI và thanh tính điểm/giá trực tiếp*

5. **Trợ lý chẩn đoán AI trên thiết bị thật (`AiAssistantScreen` — Hình 4.15):** Tự động đồng bộ ngữ cảnh dòng máy và các hạng mục đang lỗi từ phiếu kiểm định, gọi `POST /api/v1/ai/diagnose` trả về hướng dẫn đo kiểm 3 bước cô đọng cùng thẻ linh kiện kho thực tế (`IC-PMIC-338S-01 · Còn 14 cái · 650.000 ₫`) có nút **Gắn vào hạng mục** chỉ bằng 1 chạm; khi LLM gián đoạn tự động hiện biểu ngữ chế độ dự phòng không làm gián đoạn thao tác.

![Hình 4.15: Màn hình Trợ lý chẩn đoán AI trả về hướng dẫn đo kiểm 3 bước và thẻ linh kiện tồn kho thực tế trên máy thật](../evidence/week9/fig_4_2_4_android_ai_assistant.png)
*Hình 4.15: Màn hình Trợ lý chẩn đoán AI trả về hướng dẫn đo kiểm 3 bước và thẻ linh kiện tồn kho thực tế trên máy thật*

6. **Lưu nháp ngoại tuyến Room SQLite & Đồng bộ đa máy WorkManager (Hình 4.16):** Mọi thao tác chấm điểm, chọn `suggested_part_id` và ảnh lỗi đều được lưu tức thời vào 4 bảng Room SQLite kèm ảnh nén bền vững trong `filesDir/pending_defect_photos` (chỉ xóa sau khi nộp phiếu thành công). Khi mất mạng trên bản Release R8, ứng dụng chuyển mượt sang trạng thái **`Chờ có mạng`**, bảo toàn nguyên vẹn `25/25` hạng mục sau ép tắt tiến trình (`am force-stop`), và khi có mạng trở lại `WorkManager` luôn đồng bộ toàn bộ hàng đợi bản nháp nhiều máy cùng lúc với cơ chế chống trùng `client_offline_id`.

![Hình 4.16: Minh chứng lưu nháp ngoại tuyến Room SQLite (Chờ có mạng) và đồng bộ tự động trên bản Release APK bật R8](../evidence/week9/fig_4_2_4_android_offline_room_sync.png)
*Hình 4.16: Minh chứng lưu nháp ngoại tuyến Room SQLite (`Chờ có mạng`) và đồng bộ tự động trên bản Release APK bật R8*

7. **Xem, in và chia sẻ ảnh tem kiểm định chỉ đọc trên Android (`H01` Mục 7a):** Khi kỹ thuật viên quét IMEI hoặc tra mã phiếu của thiết bị ở trạng thái `Đã khóa hồ sơ` hoặc `Sẵn sàng bán`, ứng dụng gọi `GET /api/v1/devices/{id}/qr-label` (`can_mark_ready=false`) để mở thẻ tem QR độ tương phản cao, hỗ trợ in hoặc lưu PDF khổ tem `A6`/`A4` qua `Android PrintManager` (`PrintedPdfDocument`) và chia sẻ/lưu ảnh tem PNG `1080×1500 px` qua `FileProvider` (0 quyền bộ nhớ ngoài), trong khi vẫn chặn `POST /mark-ready` (`403`) bảo toàn `BR-04`.

8. **Xác nhận thay thế linh kiện & Xử lý phiếu bảo hành (`RefurbishDetailScreen` & `WarrantyTicketDetailScreen` — Hình 4.17 và Hình 4.18):** Màn hình thay linh kiện (`REFURBISHING`) hiển thị danh sách linh kiện Admin đã xuất kho, **ẩn hoàn toàn đơn giá vốn (`unit_cost_snapshot`)** đối với vai trò kỹ thuật viên ở cả API lẫn UI, ghi nhận `replaced_by` và cập nhật lại điểm/hạng sau khi xác nhận lắp xong. Màn hình bảo hành (`IN_WARRANTY`) trình bày thanh tiến trình nối mạch 4 bước (`Tiếp nhận → Kiểm tra → Sửa chữa → Hoàn tất`), che bớt số điện thoại khách mua (`******8083`), yêu cầu chọn tường minh kết quả đóng phiếu kèm ghi chú tối thiểu 15 ký tự và hộp thoại xác nhận trước khi trả máy về `Đã bán`.

![Hình 4.17: Màn hình Xác nhận hoàn tất thay thế linh kiện (REFURBISHING) đã ẩn đơn giá vốn đối với Kỹ thuật viên](../evidence/week9/fig_4_2_4_android_refurbish.png)
*Hình 4.17: Màn hình Xác nhận hoàn tất thay thế linh kiện (`REFURBISHING`) đã ẩn đơn giá vốn đối với Kỹ thuật viên*

![Hình 4.18: Màn hình Chi tiết xử lý phiếu bảo hành (IN_WARRANTY) với tiến trình 4 bước và che bớt số điện thoại khách mua](../evidence/week9/fig_4_2_4_android_warranty.png)
*Hình 4.18: Màn hình Chi tiết xử lý phiếu bảo hành (`IN_WARRANTY`) với tiến trình 4 bước và che bớt số điện thoại khách mua*

### 4.2.5. Hoạt động thực tế của trang Web truy xuất thông tin QR

Trang công khai **Hộ chiếu Sản phẩm Số (`/trace/:qrCode`)** được thiết kế theo triết lý **Mobile-First (`360–430 px`)**, tách biệt hoàn toàn với vùng quản trị (không yêu cầu đăng nhập JWT, không hiển thị thanh điều hướng nội bộ), đáp ứng trực tiếp kết quả khảo sát nhu cầu người mua (Hình 2.3) và thiết kế Mockup Hình 3.14.

Kết quả kiểm thử tự động đa trình duyệt (Chromium & Microsoft Edge) trên môi trường Production HTTPS (`WEB-022`) đối với thiết bị mẫu `REC-SEED-0059` (đã bán, có lịch sử thay linh kiện và bảo hành) xác nhận:

- **Thứ tự ưu tiên 7 khối thông tin tăng nghiêm ngặt từ trên xuống trên màn hình `360×800 px`:** *(1) Tình trạng pin* (`Y = 352,8 px`) → *(2) Lịch sử thay thế linh kiện* (`530,3 px`) → *(3) Điểm sức khỏe & Phân hạng chất lượng* (`765,6 px`) → *(4) Thông điệp minh bạch ẩn thông tin cá nhân* (`1.036,2 px`) → *(5) Trạng thái & lịch sử bảo hành điện tử* (`1.185,9 px`) → *(6) Bảng thu gọn (Accordion) đầy đủ 25 hạng mục kiểm định `BM-02`* (`1.833,8 px`) → *(7) Thư viện 4 ảnh ngoại quan các góc máy* (`3.526,0 px`, tải thành công `5/5` ảnh PNG qua Nginx).
- **Bảo vệ tuyệt đối PII (`BR-06`, `NFR-03`):** Quét đệ quy trên cả phản hồi JSON của `GET /api/v1/public/trace/{qr_code}` lẫn toàn bộ cây DOM hiển thị xác nhận **`0` khóa nhạy cảm** (`full_name`, `phone_number`, `cccd_number`, `address`, `seller_id`, `buyer_id`) và **`0` giá trị PII thực** của người bán hay người mua bị rò rỉ; mã IMEI không hiển thị trần dạng văn bản định danh người dùng.
- **Tương thích Responsive & Xử lý lỗi `404`:** Toàn bộ **`49/49` tổ hợp màn hình × viewport** (`1280px`, `768px`, `390px`, `360px`) đạt **`0 px` tràn ngang**, **`0` lỗi Console**, **`0` ảnh vỡ** và **`0` mã trạng thái/enum nội bộ**. Khi quét mã QR giả mạo hoặc sai định dạng, trang hiển thị màn hình thông báo `404` thân thiện bằng tiếng Việt (Hình 4.22).

![Hình 4.19: Trang công khai Hộ chiếu Sản phẩm Số /trace/:qrCode trên điện thoại di động (390px) hiển thị đầy đủ 7 khối ưu tiên](../evidence/week9/fig_4_2_5_public_trace_mobile_390.png)
*Hình 4.19: Trang công khai Hộ chiếu Sản phẩm Số `/trace/:qrCode` trên điện thoại di động (`390px`) hiển thị đầy đủ 7 khối ưu tiên*

![Hình 4.20: Bố cục Responsive trên màn hình hẹp 360px không tràn ngang, ưu tiên đầu trang Pin – Thay linh kiện – Điểm/Hạng](../evidence/week9/fig_4_2_5_public_trace_mobile_360.png)
*Hình 4.20: Bố cục Responsive trên màn hình hẹp `360px` không tràn ngang, ưu tiên đầu trang Pin – Thay linh kiện – Điểm/Hạng*

![Hình 4.21: Hiển thị Trang tra cứu công khai /trace/:qrCode trên màn hình máy tính (1280px) hoàn toàn không lộ PII](../evidence/week9/fig_4_2_5_public_trace_desktop_1280.png)
*Hình 4.21: Hiển thị Trang tra cứu công khai `/trace/:qrCode` trên màn hình máy tính (`1280px`) hoàn toàn không lộ PII*

![Hình 4.22: Màn hình thông báo 404 thân thiện khi khách hàng quét mã QR không hợp lệ hoặc không tồn tại](../evidence/week9/fig_4_2_5_public_trace_404.png)
*Hình 4.22: Màn hình thông báo `404` thân thiện khi khách hàng quét mã QR không hợp lệ hoặc không tồn tại*

### 4.2.6. Hoạt động thực tế của AI Chatbot

Nội dung đầy đủ Mục **4.2.6** (4 lớp chống suy diễn & Fallback `5,0s`, Bảng `4.2a`–`4.2c` tổng hợp `12/12` ca sống `gemini-3.5-flash-lite` + `3/3` ca ép Fallback, trích lục hội thoại thực tế và 3 hình minh chứng `Hình 4.23`–`Hình 4.25`) được biên soạn chi tiết tại tệp [`04-muc-4-2-6-ai-chatbot.md`](04-muc-4-2-6-ai-chatbot.md) để dán trực tiếp vào đúng vị trí này trong Báo cáo Word.

---

## 4.3. Hoạt động thử nghiệm và đánh giá chất lượng phần mềm (PI 4.2)

### 4.3.1. Phương pháp khởi tạo dữ liệu mẫu

Để đánh giá chân thực khả năng chịu tải, tính đúng đắn của các chỉ mục CSDL và độ chính xác của mô-đun AI theo tiêu chí **PI 4.2**, hệ thống xây dựng bộ script nạp dữ liệu mẫu tự động có tính lũy đẳng (idempotent — chạy lặp không phát sinh lỗi trùng khóa) gồm seed nền (`backend/app/db/seed.py`, `make db-seed`) và seed quy mô đầy đủ (`backend/scripts/seed_sample_data.py`, `make db-seed-full` / `make db-seed-prod`).

Dữ liệu mẫu được sinh có cấu trúc logic sát thực tế vận hành: phủ đủ **9 trạng thái vòng đời (`BR-02`)**, gồm cả **3 cặp thu mua lại thiết bị đã bán/đã hoàn trả (`BR-01`)**, ảnh PNG 4 góc thực tế tại `/uploads/seed_assets/`, toàn bộ điểm số/phân hạng/giá đề xuất được tính qua chính `InspectionPricingService.evaluate()`, khóa phiếu theo đúng thứ tự của 3 Trigger `BR-04`, hóa đơn bảo hành đủ cả còn hạn và hết hạn theo 3 hạng (`12/6/3` tháng), cùng `120` ánh xạ `part_compatibilities` phủ kín **`12/12` dòng máy × `6/6` nhóm linh kiện AI** (gồm cả `8` mã `stock = 0` và `9` mã tồn kho thấp).

**Bảng 4.1b: So sánh quy mô tập dữ liệu mẫu thực tế trên 14 bảng PostgreSQL 15 với tiêu chí PI 4.2**

| STT | Nhóm / Bảng CSDL (`3NF`) | Yêu cầu tối thiểu (`PI 4.2`) | Quy mô thực tế nạp được | Đánh giá |
|---:|---|---:|---:|:---:|
| 1 | Tài khoản nhân sự (`users`) | Đủ 3 vai trò RBAC | **12** tài khoản (gồm Quản trị gốc, ủy quyền, 1 tài khoản khóa) | **Đạt** |
| 2 | Khách hàng bán/mua (`customers`) | Đa dạng `SELLER`/`BUYER`/`BOTH` | **122** hồ sơ | **Đạt** |
| 3 | Dòng thiết bị (`device_models`) | Smartphone & Tablet hỗ trợ SIM | **12** dòng máy (`9` Smartphone + `3` Tablet SIM) | **Đạt** |
| 4 | **Thiết bị di động (`devices`)** | **`>= 100` thiết bị** | **`169` thiết bị** (đủ 9 trạng thái, 74+ token QR 64 hex) | **Vượt mốc** |
| 5 | Ảnh hiện trạng & lỗi (`device_images`) | Đủ 4 ảnh góc `TR-01` | **731** tệp ảnh PNG thực tế | **Đạt** |
| 6 | Tiêu chí kiểm định (`inspection_criteria`) | Đúng `25` tiêu chí `BM-02` | **25** tiêu chí (`CK01`–`CK25`, `CK25` critical) | **Đạt** |
| 7 | **Phiếu kiểm định (`inspection_records`)** | **`>= 200` phiếu** | **`258` phiếu** (`6.450` bản ghi `inspection_details`) | **Vượt mốc** |
| 8 | **Kho linh kiện (`spare_parts`)** | **`>= 50` linh kiện** | **`57` linh kiện** (`120` ánh xạ `part_compatibilities`) | **Vượt mốc** |
| 9 | Lịch sử thay thế (`replacement_history`) | Ghi nhận `approved_by` & `replaced_by` | **63** lượt thay thế | **Đạt** |
| 10 | Hóa đơn bán lẻ (`sales_invoices`) | Kích hoạt bảo hành theo hạng | **66** hóa đơn | **Đạt** |
| 11 | **Phiếu bảo hành (`warranty_tickets`)** | **`>= 50` phiếu bảo hành** | **`68` phiếu** (đủ 5 trạng thái, không vi phạm `idx_warranty_open_unique`) | **Vượt mốc** |
| 12 | Nhật ký đối soát (`audit_logs`) | Ghi vết thao tác, sạch PII | **1.061** bản ghi | **Đạt** |

### 4.3.2. Kiểm thử chức năng (Functional Testing)

Kiểm thử chức năng được thực hiện ở 3 cấp độ: (1) bộ kiểm thử đơn vị và tích hợp tự động (`176/176` Backend Pytest, `62/62` Android JUnit, `3/3` Instrumented trên phần cứng Android thật, `49/49` Playwright Web/QR, GitHub Actions CI `3/3` luồng xanh); (2) bộ kiểm thử End-to-End 6 kịch bản nghiệp vụ lõi trên cả **Docker Compose Production cục bộ** (`4.530,18 ms`) lẫn **máy chủ đám mây AWS EC2 `https://refurbcheck.store`** (`6/6` PASS trong **`12.001,65 ms`**, xác thực Root CA `--verify-tls`, `/docs` `404`, AI Gemini live `2,97s < 5,0s`, Rate Limit `429` và Playwright Chromium `390px`/`1440px` không lỗi SSL); và (3) xác minh trực tiếp **3 PostgreSQL Triggers khóa bất biến (`BR-04`)** trên cả DB cục bộ lẫn DB Production AWS EC2.

**Bảng 4.1: Kết quả kiểm thử chức năng End-to-End 6 kịch bản cốt lõi (PI 4.2)**

| STT | Tên Use Case kiểm thử | Kết quả mong đợi | Kết quả kiểm thử thực tế | Trạng thái |
|---:|---|---|---|:---:|
| 1 | **UC01 - Tiếp nhận thiết bị** | Lưu đúng IMEI 1/2, ảnh 4 góc và sinh mã phiếu | Tạo thành công phiếu `REC-20261210-0002` (IMEI1/IMEI2 15 chữ số cắt ký tự Enter đầu đọc USB), chặn IMEI sai định dạng (`422`), chặn trùng IMEI đang xử lý `BR-01` (`409`), chặn vào hàng đợi khi mới có 3/4 ảnh `TR-01` (`400`), tải đủ 4 ảnh PNG phục vụ qua Nginx (`200`) và che bớt SĐT/CCCD người bán (`589,26 ms`). | **PASS** |
| 2 | **UC02 - Kiểm định trên App** | Đồng bộ 25 hạng mục BM-02, AI Chatbot và lưu nháp Room | Lấy danh mục `25` tiêu chí `BM-02`, khóa nhận máy nguyên tử `PENDING_INSPECTION -> INSPECTING` (chặn thợ thứ 2 `409`), gọi AI Chatbot sạch mã bịa & fallback kho, tải ảnh lỗi, chặn nộp phiếu thiếu tiêu chí (`24/25` → `400`), nộp đủ `25/25` kèm `suggested_part_id` đạt `88đ/Hạng B` và đồng bộ lặp cùng `client_offline_id` không nhân bản phiếu (`393,43 ms`). | **PASS** |
| 3 | **UC03 - Định giá & Duyệt xuất kho** | Tự động tính điểm/giá, trừ kho nguyên tử và khóa phiếu | Cổng 2 chuyển `WAITING_APPROVAL`; kiểm chứng `BR-05` rollback toàn bộ giao dịch (`409`) khi linh kiện thiếu tồn; duyệt xuất kho nguyên tử Cổng 3 trừ tồn (`11 → 10`); chặn Admin khóa sớm trước khi thay xong (`409`); KTV `complete-refurbish` ghi `replaced_by` nâng điểm `88 → 96đ` (giữ `Hạng B` theo `BR-03`); chặn KTV gọi `/lock` (`403`); Admin chốt giá `17.490.000đ` khóa `LOCKED` sinh QR 64 hex; cả API (`409`) lẫn 3 Trigger PostgreSQL (`BR-04`) chặn tuyệt đối sửa/xóa sau khóa (`539,01 ms`). | **PASS** |
| 4 | **UC04 - Cấp QR & Xuất bán lẻ** | Sinh token QR ngẫu nhiên, in tem và lập hóa đơn bán | Gọi `GET /qr-label` 2 lần liên tiếp xác nhận chỉ đọc (giữ nguyên `LOCKED`, giữ nguyên token 64 hex và ảnh PNG hợp lệ); chặn bán khi chưa xác nhận dán tem (`409`); gọi `POST /mark-ready` chuyển `READY_FOR_SALE`; lập hóa đơn `INV-20261210-0002` (`17.490.000đ`) chuyển `SOLD` và tự kích hoạt bảo hành 6 tháng cho Hạng B (`247,03 ms`). | **PASS** |
| 5 | **UC05 - Bảo hành điện tử** | Kích hoạt bảo hành theo IMEI/QR và cập nhật tiến độ xử lý | Tra cứu bảo hành hợp lệ bằng cả IMEI lẫn mã QR (`ACTIVE`); lập phiếu `WAR-20261210-0001` chuyển máy `IN_WARRANTY`; chặn mở trùng phiếu đang mở `TR-08` (`409`) và chặn chuyển `REPAIRING` khi chưa có kỹ thuật viên (`409`); KTV nhận xử lý tuần tự `RECEIVED → DIAGNOSING → REPAIRING → COMPLETED` ghi kết quả và tự động trả thiết bị về trạng thái `SOLD` (`476,08 ms`). | **PASS** |
| 6 | **Tra cứu vòng đời công khai qua QR** | Hiển thị lịch sử tân trang, ẩn toàn bộ PII người bán | Mở SPA `/trace/:qrCode` và API công khai qua Nginx HTTPS (`200`, không cần JWT), hiển thị đủ `96đ/Hạng B`, pin mới thay, `1` lịch sử thay linh kiện, `1` lịch sử bảo hành, `25` hạng mục `BM-02`, `4` ảnh góc; quét đệ quy xác nhận `0` khóa và `0` giá trị PII rò rỉ; token giả trả `404`; xác nhận thu mua lại thành công chính IMEI máy đã `SOLD` theo `BR-01` (`237,98 ms`). | **PASS** |

*Ghi chú:* Ngoài 6 kịch bản chính trên, kiểm thử tự động `test_be_035_e2e_table_4_1.py` đã xác minh bổ sung đầy đủ các nhánh biên: Cổng 1 tự động từ chối (`REJECTED` khi `< 60đ` hoặc `CK25` lỗi nặng), Cổng 2 người bán không đồng ý giá (`RETURNED_TO_SELLER`), nhánh khóa tắt `WAITING_APPROVAL → LOCKED` cho máy nguyên bản Hạng A (`12` tháng bảo hành), Admin nhả khóa máy kẹt ở `INSPECTING`, từ chối bảo hành (`REJECTED`) và chặn bảo hành quá hạn.

### 4.3.3. Kiểm thử hiệu năng và độ ổn định

Hệ thống được đo đạc hiệu năng định lượng trên 3 trụ cột khớp các yêu cầu phi chức năng `NFR-01`, `NFR-05`, `NFR-06` và `NFR-07`:

#### a) Kiểm thử tải RESTful API với 50 người dùng đồng thời (`NFR-01`: `p95 < 200 ms`)

Sử dụng công cụ **Locust (`FastHttpUser`, `backend/scripts/locustfile.py`)** mô phỏng đồng thời **`50` người dùng** thuộc 4 nhóm tác nhân (Khách hàng quét QR công khai, Nhân viên bán hàng, Kỹ thuật viên và Quản trị viên) với tốc độ tăng tải `10 users/s` liên tục trong `45` giây trên tập dữ liệu PI 4.2 (`169` thiết bị / `258` phiếu / `6.450` chi tiết) qua FastAPI `--workers 2` (SQLAlchemy pool `20+20`).

**Bảng 4.2: Kết quả kiểm thử tải RESTful API với 50 người dùng đồng thời (Locust)**

| Chỉ số hiệu năng | Kết quả đo thực tế | Ngưỡng nghiệm thu (`NFR-01`) | Đánh giá |
|---|---:|---:|:---:|
| Tổng số yêu cầu xử lý trong `45s` | **`5.897` requests** | Tải ổn định 50 đồng thời | **PASS** |
| Tỷ lệ lỗi HTTP (`Failure Ratio`) | **`0,00%` (`0` lỗi)** | `0%` | **PASS** |
| Thông lượng trung bình | **`132,78 req/s`** | Ổn định liên tục | **PASS** |
| Độ trễ trung vị (`p50`) / Trung bình (`avg`) | **`31,0 ms` / `45,0 ms`** | Tham chiếu | **PASS** |
| **Độ trễ phân vị 95 (`p95`) toàn hệ thống** | **`120,0 ms`** | **`< 200 ms`** | **PASS** |
| Độ trễ `p95` endpoint chịu tải cao nhất (`/public/trace/{qr_code}`, `2.117` req) | **`110,0 ms`** | **`< 200 ms`** | **PASS** |

![Hình 4.26: Bảng tổng hợp kết quả kiểm thử tải Locust 50 người dùng đồng thời (5.897 requests, 0% lỗi, p95 = 120 ms)](../evidence/week9/fig_4_3_3_locust_summary.png)
*Hình 4.26: Bảng tổng hợp kết quả kiểm thử tải Locust 50 người dùng đồng thời (`5.897` requests, `0%` lỗi, `p95 = 120 ms`)*

![Hình 4.27: Biểu đồ biến thiên thông lượng (req/s) và độ trễ (p50/p95) trong phiên kiểm thử tải 45 giây](../evidence/week9/fig_4_3_3_locust_charts.png)
*Hình 4.27: Biểu đồ biến thiên thông lượng (`req/s`) và độ trễ (`p50`/`p95`) trong phiên kiểm thử tải 45 giây*

#### b) Đo tốc độ quét Barcode/OCR (`< 1,0s`), độ tương thích Android & độ ổn định Offline R8 (`NFR-01`, `NFR-05`, `NFR-06`)

Thực nghiệm trực tiếp trên thiết bị vật lý **Xiaomi `24069RA21C` (Android 16 / API 36, `1220×2712`, cỡ chữ `1.25x`)** bằng cả bộ kiểm thử phần cứng `RealDeviceBarcodeOcrAndOfflineSyncTest` lẫn cài sạch bản phát hành **`app-release.apk` bật R8 & ký số v2/v3**:

**Bảng 4.3: Kết quả đo hiệu năng phần cứng và độ ổn định ứng dụng Android trên thiết bị vật lý**

| Hạng mục đo đạc thực tế | Kết quả thực đo trên Xiaomi Android 16 | Ngưỡng nghiệm thu | Đánh giá |
|---|---|---|---|
| **ML Kit Barcode (`Code-128` & `Code-39`, `10` ca `1280×720`)** | `10/10` chính xác · cold **`212 ms`** · ấm `min = 36 ms`, `avg = 53 ms`, **`p95 = 76 ms`** | **`< 1.000 ms`** (`NFR-01`/`05`) | **PASS** |
| **ML Kit OCR (`10` bối cảnh sáng/tối/2-SIM/tem mờ `1280×720`)** | `10/10` chính xác · cold **`401 ms`** · chốt 1 khung **`p95 = 286 ms`** · đồng thuận 2 khung **`p95 = 531 ms`** (max `531 ms`) | **`< 1.000 ms`** (`NFR-01`/`05`) | **PASS** |
| **Hiệu năng nén ảnh lỗi & Room SQLite Offline** | Nén JPEG `2400×1800` → `<= 1600px` mất **`107 ms`** (`21,4 KB`); đóng/mở lại Room DB không mất `25/25` mục & `suggested_part_id`; đồng bộ idempotent (`1` lần tải ảnh, `2` lượt replay `client_offline_id`) mất **`383 ms`** | `0` mất dữ liệu, `0` nhân bản (`NFR-06`/`TR-03`) | **PASS** |
| **Ổn định bản Release APK bật R8 (`app-release.apk`)** | `64,01 MB` (`-24,7%`), `minSdk = 26`, khởi động lạnh **`239–284 ms`**; ngắt mạng nộp `REC-SEED-0002` → `am force-stop` → mở lại lạnh **`187 ms`** giữ nguyên `25/25` → đồng bộ thẳng vào PostgreSQL (`92/100 · Hạng B · 14.030.000 ₫`); **`0` crash Logcat**, **`0` mã nội bộ** trên `8/8` màn hình | Không crash, không mất dữ liệu do obfuscation (`RDL-10-US-004`) | **PASS** |

![Hình 4.28: Biểu đồ hiệu năng đo trên thiết bị vật lý Xiaomi Android 16 (ML Kit Barcode/OCR < 1,0s, Release R8 & Room DB)](../evidence/week9/fig_4_3_3_android_scan_offline_metrics.png)
*Hình 4.28: Biểu đồ hiệu năng đo trên thiết bị vật lý Xiaomi Android 16 (ML Kit Barcode/OCR `< 1,0s`, Release R8 & Room DB)*

#### c) Độ ổn định và tin cậy của mô-đun AI Chatbot (`NFR-07`: `< 5,0s` & Fallback)

Thử nghiệm trực tiếp trên 12 kịch bản lỗi phần cứng đủ 6 nhóm linh kiện với Google Gemini (`gemini-3.5-flash-lite`) và 3 kịch bản tiêm lỗi đạt **`12/12` phản hồi trực tiếp `< 5,0s`** (`avg = 1.922,7 ms`, `p95 = 2.111,5 ms`, `max = 2.237,6 ms`), **`0,0%` bịa mã linh kiện**, **`100%` (`5/5`) cảnh báo hết hàng (`stock = 0`)**, và **`3/3` ca ép lỗi Fallback (`Timeout 5,8s` cắt cứng tại `5.015,6 ms`, `HTTP 503` xử lý trong `11,2 ms`, `HTTP 429` xử lý trong `8,2 ms`)** đều chuyển mượt về danh sách linh kiện tương thích từ PostgreSQL mà không làm treo ứng dụng.
