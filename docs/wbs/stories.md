# Product Backlog — User Stories (`36` Stories)

> Đồng bộ từ `docs/Phân Rã Công Việc ĐATN - Refurbished Device Lifecycle & Inspection System.xlsx` (`Product Backlog (User Stories)`).

## Bảng tổng hợp nhanh

| Story ID | Epic | Tên User Story | Vai trò | Phân hệ | SP | Phụ thuộc | Tuần | Trạng thái | Ưu tiên | Phân loại H01 |
|---|---|---|---|---|---:|---|---|---|---|---|
| `RDL-01-US-001` | `RDL-01` | Thiết kế & Triển khai CSDL PostgreSQL 14 bảng (có suggested_part_id, Partial Unique IMEI & 3 Triggers) | Admin | Backend API | 18 | — | Tuần 3 | Hoàn thành | Bắt buộc | Chuẩn H01 (Bắt buộc) |
| `RDL-01-US-002` | `RDL-01` | Thiết lập khung Backend FastAPI phân tầng, JSON Envelope & Dockerfiles nền | Developer / QA | Backend API, Web Dashboard | 13 | — | Tuần 3 | Hoàn thành | Bắt buộc | Chuẩn H01 (Bắt buộc) |
| `RDL-01-US-003` | `RDL-01` | Thiết lập khung Web Dashboard (React/Ant Design) & Axios JWT Interceptor | Developer / QA | Web Dashboard | 8 | — | Tuần 3 | Hoàn thành | Bắt buộc | Chuẩn H01 (Bắt buộc) |
| `RDL-01-US-004` | `RDL-01` | Thiết lập khung Android App (Kotlin/Compose M3), Dependencies & Retrofit/Navigation | Developer / QA | Android App | 7 | — | Tuần 3 | Hoàn thành | Bắt buộc | Chuẩn H01 (Bắt buộc) |
| `RDL-01-US-005` | `RDL-01` | Đăng nhập JWT phi trạng thái và kiểm soát phân quyền RBAC trên cả 3 phân hệ | Admin, Salesperson, Technician | Backend API, Web Dashboard, Android App | 9 | RDL-01-US-001, RDL-01-US-002 | Tuần 3 | Hoàn thành | Bắt buộc | Chuẩn H01 (Bắt buộc) |
| `RDL-01-US-006` | `RDL-01` | Quản lý tài khoản nhân sự và trạng thái hoạt động (Admin CRUD Users) | Admin | Backend API, Web Dashboard | 5 | RDL-01-US-005 | Tuần 8 | Hoàn thành | Nên có | Mở rộng vượt chuẩn H01 |
| `RDL-02-US-001` | `RDL-02` | Tiếp nhận thiết bị BM-01 trên Web bằng đầu đọc mã vạch USB & kiểm tra IMEI đang xử lý | Salesperson | Backend API, Web Dashboard | 6 | RDL-01-US-005 | Tuần 4 | Hoàn thành | Bắt buộc | Chuẩn H01 (Bắt buộc) |
| `RDL-02-US-002` | `RDL-02` | Tải và kiểm tra đủ 4 ảnh hiện trạng góc máy bắt buộc phía Server trước khi vào hàng đợi | Salesperson | Backend API, Web Dashboard | 8 | RDL-02-US-001 | Tuần 4 | Hoàn thành | Bắt buộc | Chuẩn H01 (Bắt buộc) |
| `RDL-02-US-003` | `RDL-02` | Tra cứu danh sách thiết bị, tổng hợp dòng thời gian vòng đời & Masking PII người bán | Salesperson, Admin | Backend API, Web Dashboard | 6 | RDL-02-US-002 | Tuần 4 | Hoàn thành | Bắt buộc | Chuẩn H01 (Bắt buộc) |
| `RDL-03-US-001` | `RDL-03` | Hàng đợi kiểm định, Quét/OCR IMEI (< 1s) & Khóa nhận máy INSPECTING trên Android | Technician | Android App, Backend API | 21 | RDL-01-US-005, RDL-02-US-002 | Tuần 4 | Hoàn thành | Bắt buộc | Chuẩn H01 (Bắt buộc) |
| `RDL-03-US-002` | `RDL-03` | Checklist 25 hạng mục BM-02, Chụp ảnh lỗi & Chọn linh kiện kho không phụ thuộc AI | Technician | Android App, Backend API | 13 | RDL-03-US-001, RDL-06-US-001 | Tuần 5 | Hoàn thành | Bắt buộc | Chuẩn H01 (Bắt buộc) |
| `RDL-03-US-003` | `RDL-03` | Lưu nháp phiếu kiểm định ngoại tuyến bằng Room DB & Đồng bộ Idempotent | Technician | Android App, Backend API | 8 | RDL-03-US-002 | Tuần 5 | Hoàn thành | Bắt buộc | Mở rộng vượt chuẩn H01 |
| `RDL-03-US-004` | `RDL-03` | Nộp và lưu trữ phiếu kiểm định BM-02 kèm suggested_part_id lên Backend | Technician | Backend API, Android App | 5 | RDL-03-US-002 | Tuần 5 | Hoàn thành | Bắt buộc | Chuẩn H01 (Bắt buộc) |
| `RDL-04-US-001` | `RDL-04` | Thử nghiệm LLM Spike Tuần 4, Cấu hình Provider, System Prompt & Bộ nạp ngữ cảnh | Technician, Developer / QA | Tích hợp AI | 13 | RDL-01-US-002 | Tuần 4 | Hoàn thành | Bắt buộc | Chuẩn H01 (Bắt buộc) |
| `RDL-04-US-002` | `RDL-04` | Xây dựng Tool Function Calling search_compatible_spare_parts truy vấn kho thực tế | Technician | Tích hợp AI | 5 | RDL-04-US-001, RDL-06-US-001 | Tuần 6 | Hoàn thành | Bắt buộc | Chuẩn H01 (Bắt buộc) |
| `RDL-04-US-003` | `RDL-04` | Xây dựng Endpoint POST /api/v1/ai/diagnose kèm Timeout 5s & Cơ chế Fallback kho trực tiếp | Technician | Tích hợp AI | 6 | RDL-04-US-002 | Tuần 6 | Hoàn thành | Bắt buộc | Chuẩn H01 (Bắt buộc) |
| `RDL-04-US-004` | `RDL-04` | Giao diện Trợ lý AI Chatbot trên Android App & Gắn nhanh linh kiện vào Checklist | Technician | Android App, Tích hợp AI | 6 | RDL-04-US-003, RDL-03-US-002 | Tuần 6 | Hoàn thành | Bắt buộc | Chuẩn H01 (Bắt buộc) |
| `RDL-05-US-001` | `RDL-05` | Động cơ tính điểm, phân hạng ưu tiên & định giá đề xuất (Đồng nhất Python & Kotlin) | Admin, Salesperson, Technician | Backend API, Android App | 3 | RDL-03-US-004, RDL-06-US-001 | Tuần 5 | Hoàn thành | Bắt buộc | Chuẩn H01 (Bắt buộc) |
| `RDL-05-US-002` | `RDL-05` | Xử lý Cổng quyết định 1 (REJECTED) & Cổng quyết định 2 (Thỏa thuận giá Seller) | Salesperson, Seller | Backend API, Web Dashboard | 5 | RDL-05-US-001 | Tuần 5 | Hoàn thành | Bắt buộc | Chuẩn H01 (Bắt buộc) |
| `RDL-06-US-001` | `RDL-06` | Quản lý kho linh kiện, bảng tương thích N-M & Seed dữ liệu tối thiểu | Admin | Backend API, Web Dashboard | 12 | RDL-01-US-005 | Tuần 5 | Hoàn thành | Bắt buộc | Chuẩn H01 (Bắt buộc) |
| `RDL-06-US-002` | `RDL-06` | Phê duyệt xuất kho linh kiện nguyên tử tại Cổng 3 (WAITING_APPROVAL -> REFURBISHING) | Admin | Backend API, Web Dashboard | 8 | RDL-06-US-001, RDL-05-US-002 | Tuần 6 | Hoàn thành | Bắt buộc | Chuẩn H01 (Bắt buộc) |
| `RDL-06-US-003` | `RDL-06` | Technician xác nhận hoàn tất thay linh kiện (REFURBISHING) & Tự động tính lại điểm/hạng | Technician | Backend API, Android App, Web Dashboard | 6 | RDL-06-US-002 | Tuần 6 | Hoàn thành | Bắt buộc | Chuẩn H01 (Bắt buộc) |
| `RDL-06-US-004` | `RDL-06` | Admin duyệt giá bán lẻ, Khóa phiếu bất biến (sinh token QR 64 ký tự) & Bảo vệ 3 bảng | Admin | Backend API, Web Dashboard | 8 | RDL-06-US-003 | Tuần 6 | Hoàn thành | Bắt buộc | Chuẩn H01 (Bắt buộc) |
| `RDL-07-US-001` | `RDL-07` | Xem/In tem QR (GET chỉ đọc) & Xác nhận dán tem chuyển READY_FOR_SALE | Salesperson | Backend API, Web Dashboard | 6 | RDL-06-US-004 | Tuần 7 | Hoàn thành | Bắt buộc | Chuẩn H01 (Bắt buộc) |
| `RDL-07-US-002` | `RDL-07` | API & Trang Web công khai Hộ chiếu Sản phẩm Số /trace/:qrCode (Mobile-First, ẩn PII) | Customer | Backend API, Web Dashboard | 13 | RDL-07-US-001 | Tuần 7 | Hoàn thành | Bắt buộc | Chuẩn H01 (Bắt buộc) |
| `RDL-08-US-001` | `RDL-08` | Xuất kho bán lẻ, lập hóa đơn & tự động kích hoạt bảo hành điện tử theo hạng | Salesperson | Backend API, Web Dashboard | 8 | RDL-07-US-001 | Tuần 7 | Hoàn thành | Bắt buộc | Chuẩn H01 (Bắt buộc) |
| `RDL-08-US-002` | `RDL-08` | Tra cứu bảo hành theo IMEI/QR, Tạo phiếu bảo hành & Gán kỹ thuật viên | Salesperson, Customer | Backend API, Web Dashboard | 8 | RDL-08-US-001 | Tuần 7 | Hoàn thành | Bắt buộc | Chuẩn H01 (Bắt buộc) |
| `RDL-08-US-003` | `RDL-08` | Cập nhật tiến độ sửa chữa bảo hành (Nhận phiếu/Chẩn đoán/Sửa/Đóng trả máy) | Technician, Salesperson | Backend API, Web Dashboard, Android App | 11 | RDL-08-US-002 | Tuần 7 | Hoàn thành | Bắt buộc | Chuẩn H01 (Bắt buộc) |
| `RDL-09-US-001` | `RDL-09` | Bảng điều khiển thống kê KPI vận hành, tỷ lệ lỗi & cảnh báo tồn kho (Nên có) | Admin | Backend API, Web Dashboard | 8 | RDL-06-US-001, RDL-08-US-001 | Tuần 8 | Hoàn thành | Nên có | Mở rộng vượt chuẩn H01 |
| `RDL-09-US-002` | `RDL-09` | Quản trị danh mục 25 tiêu chí/Dòng máy, Thông báo In-app & Nhật ký AuditLog (Nên có) | Admin, Salesperson | Backend API, Web Dashboard | 10 | RDL-01-US-005 | Tuần 8 | Hoàn thành | Nên có | Mở rộng vượt chuẩn H01 |
| `RDL-10-US-001` | `RDL-10` | Đóng gói hạ tầng triển khai bằng Docker Compose & Nginx Reverse Proxy HTTPS SSL | Developer / QA | Backend API, Web Dashboard | 5 | RDL-07-US-002 | Tuần 8 | Hoàn thành | Bắt buộc | Chuẩn H01 (Bắt buộc) |
| `RDL-10-US-002` | `RDL-10` | Khởi tạo tập dữ liệu mẫu quy mô thực tế (>=100 máy, >=200 phiếu, >=50 linh kiện, >=50 BH) | Developer / QA | Backend API, Tích hợp AI | 7 | RDL-08-US-003 | Tuần 8 | Hoàn thành | Bắt buộc | Chuẩn H01 (Bắt buộc) |
| `RDL-10-US-003` | `RDL-10` | Kiểm thử E2E (Bảng 4.5), Kiểm thử tải API (p95 < 200ms) & Responsive Web (Tuần 9 Buffer) | Developer / QA | Backend API, Web Dashboard | 13 | RDL-10-US-001, RDL-10-US-002 | Tuần 9 | Hoàn thành | Bắt buộc | Chuẩn H01 (Bắt buộc) |
| `RDL-10-US-004` | `RDL-10` | Kiểm thử Android 8.0+ (Quét < 1s, Offline Room) & Đóng gói app-release.apk | Developer / QA | Android App | 9 | RDL-08-US-003 | Tuần 9 | Hoàn thành | Bắt buộc | Chuẩn H01 (Bắt buộc) |
| `RDL-10-US-005` | `RDL-10` | Đánh giá chất lượng AI Chatbot (Hallucination, stock=0, Latency < 5s & Fallback) | Developer / QA | Tích hợp AI | 6 | RDL-04-US-004, RDL-10-US-002 | Tuần 9 | Hoàn thành | Quan trọng | Chuẩn H01 (Bắt buộc) |
| `RDL-10-US-006` | `RDL-10` | Cập nhật ảnh chụp Chương 4 (Tuần 8–9), Viết Kết luận, Slide & Tập bảo vệ ĐATN | Developer / QA | Backend API, Web Dashboard, Android App, Tích hợp AI | 12 | RDL-10-US-003, RDL-10-US-004, RDL-10-US-005 | Tuần 10 | Hoàn thành | Bắt buộc | Chuẩn H01 (Bắt buộc) |

---

## Đặc tả chi tiết từng User Story

### `RDL-01-US-001` — Thiết kế & Triển khai CSDL PostgreSQL 14 bảng (có suggested_part_id, Partial Unique IMEI & 3 Triggers)
- **Epic:** `RDL-01` (Hạ tầng CSDL PostgreSQL, Kiến trúc khung & Xác thực JWT/RBAC) | **Vai trò:** Admin | **Phân hệ:** Backend API | **Phân loại H01:** Chuẩn H01 (Bắt buộc)
- **Ưu tiên:** Bắt buộc | **Story Point:** 18 | **Tuần:** Tuần 3 | **Trạng thái:** Hoàn thành | **Phụ thuộc:** —
- **Quy tắc liên quan:** BR-01, BR-04, BR-05, TR-10 | **Ánh xạ:** NFR-01, NFR-02; Mục 3.2
- **User Story:** Là Admin (Quản trị viên hệ thống), tôi muốn CSDL PostgreSQL chuẩn 3NF gồm 14 bảng đầy đủ cột suggested_part_id, Partial Unique Index IMEI, 3 Trigger khóa bất biến và 13 chỉ mục nghiệp vụ, để bảo toàn dữ liệu vòng đời và đạt p95 < 200ms.
- **Giá trị nghiệp vụ:** Khắc phục triệt để lỗ hổng DDL và bảo vệ bất biến trên cả phiếu cha lẫn 2 bảng con.
- **Mô tả chi tiết:** Tạo 14 ORM Models & Alembic migrations (0001, 0002) gồm suggested_part_id trên inspection_details, client_offline_id trên inspection_records, Partial Unique Index imei_1/imei_2 đang xử lý, 3 Trigger chặn UPDATE/DELETE trên inspection_records/inspection_details/replacement_history và 13 chỉ mục nghiệp vụ PostgreSQL 15.
- **Precondition:** Container PostgreSQL trong docker-compose.yml đã sẵn sàng.
- **Postcondition:** 14 bảng, 3 Trigger, Partial Unique Index và dữ liệu nền migrate sạch lên PostgreSQL.
- **Ghi chú:** DDL gốc đã có trong báo cáo, bổ sung các điểm sửa đồng bộ

### `RDL-01-US-002` — Thiết lập khung Backend FastAPI phân tầng, JSON Envelope & Dockerfiles nền
- **Epic:** `RDL-01` (Hạ tầng CSDL PostgreSQL, Kiến trúc khung & Xác thực JWT/RBAC) | **Vai trò:** Developer / QA | **Phân hệ:** Backend API, Web Dashboard | **Phân loại H01:** Chuẩn H01 (Bắt buộc)
- **Ưu tiên:** Bắt buộc | **Story Point:** 13 | **Tuần:** Tuần 3 | **Trạng thái:** Hoàn thành | **Phụ thuộc:** —
- **Quy tắc liên quan:** TR-10 | **Ánh xạ:** NFR-08; Mục 1.2, Mục 3.3.1
- **User Story:** Là Developer / QA (Sinh viên thực hiện), tôi muốn thiết lập hoàn chỉnh khung phân tầng Router–Service–Repository trên FastAPI, JSON Envelope 4 trường, cấu hình .env và Dockerfile cho Backend/Web sớm từ Tuần 3–4.
- **Giá trị nghiệp vụ:** Chuẩn hóa giao tiếp API và đóng gói môi trường chạy đồng nhất sớm để tránh lỗi cuối kỳ.
- **Mô tả chi tiết:** Hoàn thiện cấu trúc package FastAPI, pydantic-settings, Logging, JSON Envelope + HTTP status Bảng 3.8, Dockerfile cho Backend và Web Frontend.
- **Precondition:** Đã có scaffold backend/app/main.py và web-frontend.
- **Postcondition:** Backend API chạy chuẩn JSON Envelope và build được Docker image sạch.
- **Ghi chú:** Scaffold đã có trong repo

### `RDL-01-US-003` — Thiết lập khung Web Dashboard (React/Ant Design) & Axios JWT Interceptor
- **Epic:** `RDL-01` (Hạ tầng CSDL PostgreSQL, Kiến trúc khung & Xác thực JWT/RBAC) | **Vai trò:** Developer / QA | **Phân hệ:** Web Dashboard | **Phân loại H01:** Chuẩn H01 (Bắt buộc)
- **Ưu tiên:** Bắt buộc | **Story Point:** 8 | **Tuần:** Tuần 3 | **Trạng thái:** Hoàn thành | **Phụ thuộc:** —
- **Quy tắc liên quan:** TR-10 | **Ánh xạ:** Mục 1.4.1, Mục 3.5.1
- **User Story:** Là Developer / QA (Sinh viên thực hiện), tôi muốn cấu hình React 19, Ant Design 6, React Router, Axios JWT Interceptor và layout Enterprise sáng, để phát triển các màn hình quản trị và trang công khai nhất quán.
- **Giá trị nghiệp vụ:** Đồng bộ hóa xử lý lỗi API, bảo vệ route theo token và bộ khung giao diện quản trị.
- **Mô tả chi tiết:** Cài đặt/cấu hình Axios Interceptor đính kèm JWT & bắt 401, dựng Sidebar Layout theo vai trò (Admin/Salesperson) và cấu trúc route tách biệt khu quản trị với trang công khai /trace/:qrCode.
- **Precondition:** Đã có scaffold web-frontend với Vite + AntD.
- **Postcondition:** Web Dashboard chạy mượt, điều hướng rõ giữa vùng quản trị và vùng công khai.
- **Ghi chú:** Scaffold đã có trong repo

### `RDL-01-US-004` — Thiết lập khung Android App (Kotlin/Compose M3), Dependencies & Retrofit/Navigation
- **Epic:** `RDL-01` (Hạ tầng CSDL PostgreSQL, Kiến trúc khung & Xác thực JWT/RBAC) | **Vai trò:** Developer / QA | **Phân hệ:** Android App | **Phân loại H01:** Chuẩn H01 (Bắt buộc)
- **Ưu tiên:** Bắt buộc | **Story Point:** 7 | **Tuần:** Tuần 3 | **Trạng thái:** Hoàn thành | **Phụ thuộc:** —
- **Quy tắc liên quan:** TR-10 | **Ánh xạ:** NFR-05; Mục 1.4.2
- **User Story:** Là Developer / QA (Sinh viên thực hiện), tôi muốn cấu hình đầy đủ dependencies (CameraX, ML Kit, Room DB, Retrofit, Coil, Navigation) và lớp mạng JWT trên Android Kotlin/Jetpack Compose (minSdk 26).
- **Giá trị nghiệp vụ:** Bảo đảm nền tảng Android sạch sẽ, sẵn sàng cho quét IMEI, checklist 25 mục và lưu nháp offline.
- **Mô tả chi tiết:** Cập nhật libs.versions.toml & build.gradle.kts, tạo Retrofit + OkHttp Auth Interceptor, DTO chuẩn JSON Envelope và Compose Navigation Graph.
- **Precondition:** Đã có scaffold android-app (minSdk 26).
- **Postcondition:** Dự án Android sync Gradle và biên dịch sạch sẽ trên Android 8.0+.
- **Ghi chú:** Scaffold đã có trong repo

### `RDL-01-US-005` — Đăng nhập JWT phi trạng thái và kiểm soát phân quyền RBAC trên cả 3 phân hệ
- **Epic:** `RDL-01` (Hạ tầng CSDL PostgreSQL, Kiến trúc khung & Xác thực JWT/RBAC) | **Vai trò:** Admin, Salesperson, Technician | **Phân hệ:** Backend API, Web Dashboard, Android App | **Phân loại H01:** Chuẩn H01 (Bắt buộc)
- **Ưu tiên:** Bắt buộc | **Story Point:** 9 | **Tuần:** Tuần 3 | **Trạng thái:** Hoàn thành | **Phụ thuộc:** RDL-01-US-001, RDL-01-US-002
- **Quy tắc liên quan:** TR-10 | **Ánh xạ:** FR-01, NFR-02; Endpoint 1, 2
- **User Story:** Là Admin (hoặc Salesperson, Technician), tôi muốn đăng nhập bằng tài khoản được cấp để nhận JWT và truy cập đúng chức năng theo vai trò (Web cho Admin/Salesperson; Android riêng cho Technician).
- **Giá trị nghiệp vụ:** Bảo vệ toàn bộ API và giao diện theo đúng ma trận vai trò RBAC.
- **Mô tả chi tiết:** Backend băm mật khẩu bcrypt, POST /auth/login, GET /auth/me, Dependency require_roles; Web Login + Route Guard (Admin/Salesperson); Android Login + DataStore lưu token (chỉ Technician).
- **Precondition:** Đã có bảng users và seed 3 tài khoản mẫu.
- **Postcondition:** Đăng nhập đúng vai trò thành công; truy cập sai vai trò bị chặn HTTP 401/403.
- **Ghi chú:** —

### `RDL-01-US-006` — Quản lý tài khoản nhân sự và trạng thái hoạt động (Admin CRUD Users)
- **Epic:** `RDL-01` (Hạ tầng CSDL PostgreSQL, Kiến trúc khung & Xác thực JWT/RBAC) | **Vai trò:** Admin | **Phân hệ:** Backend API, Web Dashboard | **Phân loại H01:** Mở rộng vượt chuẩn H01
- **Ưu tiên:** Nên có | **Story Point:** 5 | **Tuần:** Tuần 8 | **Trạng thái:** Hoàn thành | **Phụ thuộc:** RDL-01-US-005
- **Quy tắc liên quan:** TR-10 | **Ánh xạ:** FR-14; Endpoint 3
- **User Story:** Là Admin (Quản trị viên), tôi muốn tạo tài khoản nhân sự mới, đổi vai trò hoặc khóa/mở khóa quyền hoạt động trực tiếp trên Web Dashboard.
- **Giá trị nghiệp vụ:** Quản lý nhân sự linh hoạt qua giao diện thay vì dùng script seed (tính năng mở rộng Nên có ở Tuần 8).
- **Mô tả chi tiết:** API GET/POST/PATCH /api/v1/users & GET /users/{id} ghi AuditLog, phân cấp Quản trị gốc (ROOT_ADMIN_USERNAME) và Quản trị ủy quyền; Web Admin màn hình Quản lý nhân sự.
- **Precondition:** Admin đã đăng nhập.
- **Postcondition:** Tạo/sửa/khóa nhân sự thành công; tài khoản bị khóa bị chặn đăng nhập.
- **Ghi chú:** Chuyển sang Nên có Tuần 8

### `RDL-02-US-001` — Tiếp nhận thiết bị BM-01 trên Web bằng đầu đọc mã vạch USB & kiểm tra IMEI đang xử lý
- **Epic:** `RDL-02` (Tiếp nhận thiết bị đầu vào (BM-01) trên Web & Định danh IMEI/Ảnh 4 góc) | **Vai trò:** Salesperson | **Phân hệ:** Backend API, Web Dashboard | **Phân loại H01:** Chuẩn H01 (Bắt buộc)
- **Ưu tiên:** Bắt buộc | **Story Point:** 6 | **Tuần:** Tuần 4 | **Trạng thái:** Hoàn thành | **Phụ thuộc:** RDL-01-US-005
- **Quy tắc liên quan:** BR-01, BR-02, TR-01 | **Ánh xạ:** UC01, FR-02; Endpoint 4; Hình 3.9
- **User Story:** Là Salesperson (Nhân viên bán hàng), tôi muốn dùng đầu đọc mã vạch USB (hoặc gõ tay) nhập IMEI 15 chữ số, thông tin máy và người bán theo mẫu BM-01 trên Web, để khởi tạo hồ sơ nhanh chóng mà vẫn cho phép thu lại máy cũ từng bán/trả.
- **Giá trị nghiệp vụ:** Giải quyết triệt để FR-02 trên Web với chi phí thấp và khắc phục lỗi khóa cứng IMEI cũ (BR-01).
- **Mô tả chi tiết:** Backend kiểm tra regex 15 số IMEI và Partial Unique Index cho IMEI đang xử lý, sinh mã REC-YYYYMMDD-XXXX; Web Form BM-01 hỗ trợ phím Enter từ đầu đọc mã vạch USB.
- **Precondition:** Salesperson đã đăng nhập Web; đã có danh mục device_models.
- **Postcondition:** Tạo hồ sơ thiết bị và phiếu tiếp nhận BM-01 hợp lệ.
- **Ghi chú:** —

### `RDL-02-US-002` — Tải và kiểm tra đủ 4 ảnh hiện trạng góc máy bắt buộc phía Server trước khi vào hàng đợi
- **Epic:** `RDL-02` (Tiếp nhận thiết bị đầu vào (BM-01) trên Web & Định danh IMEI/Ảnh 4 góc) | **Vai trò:** Salesperson | **Phân hệ:** Backend API, Web Dashboard | **Phân loại H01:** Chuẩn H01 (Bắt buộc)
- **Ưu tiên:** Bắt buộc | **Story Point:** 8 | **Tuần:** Tuần 4 | **Trạng thái:** Hoàn thành | **Phụ thuộc:** RDL-02-US-001
- **Quy tắc liên quan:** TR-01 | **Ánh xạ:** UC01, FR-02; Endpoint 5; Hình 3.9
- **User Story:** Là Salesperson (Nhân viên bán hàng), tôi muốn tải đủ 4 ảnh góc máy (FRONT, BACK, LEFT_EDGE, RIGHT_EDGE) và hệ thống xác thực đủ 4 ảnh phía server trước khi đẩy máy vào hàng đợi PENDING_INSPECTION.
- **Giá trị nghiệp vụ:** Thực thi nghiêm ngặt TR-01 cả ở Frontend lẫn Backend để tránh bỏ sót bằng chứng ngoại quan.
- **Mô tả chi tiết:** Dịch vụ lưu ảnh /app/uploads + POST /api/v1/devices/{id}/images + cổng kiểm tra đủ 4 ảnh góc trước khi đưa vào hàng đợi kiểm định; Web BM-01 4 ô preview ảnh + banner nhắc bảo vệ PII.
- **Precondition:** Đã có hồ sơ tiếp nhận thiết bị.
- **Postcondition:** Chỉ thiết bị đủ 4 ảnh góc mới xuất hiện trong hàng đợi PENDING_INSPECTION của Technician.
- **Ghi chú:** —

### `RDL-02-US-003` — Tra cứu danh sách thiết bị, tổng hợp dòng thời gian vòng đời & Masking PII người bán
- **Epic:** `RDL-02` (Tiếp nhận thiết bị đầu vào (BM-01) trên Web & Định danh IMEI/Ảnh 4 góc) | **Vai trò:** Salesperson, Admin | **Phân hệ:** Backend API, Web Dashboard | **Phân loại H01:** Chuẩn H01 (Bắt buộc)
- **Ưu tiên:** Bắt buộc | **Story Point:** 6 | **Tuần:** Tuần 4 | **Trạng thái:** Hoàn thành | **Phụ thuộc:** RDL-02-US-002
- **Quy tắc liên quan:** BR-02, BR-06 | **Ánh xạ:** FR-02, NFR-03; Endpoint 6, 7
- **User Story:** Là Salesperson (hoặc Admin), tôi muốn lọc danh sách thiết bị theo 9 trạng thái, tìm theo IMEI/Serial và xem chi tiết gồm dòng sự kiện tổng hợp từ các bảng nghiệp vụ với CCCD/SĐT người bán được che bớt.
- **Giá trị nghiệp vụ:** Theo dõi trạng thái tức thời và bảo vệ PII trên giao diện nội bộ.
- **Mô tả chi tiết:** GET /api/v1/devices (phân trang/lọc/tìm IMEI) & GET /api/v1/devices/{id} (LifecycleTimelineService tổng hợp sự kiện từ devices/inspections/replacements/invoices/warranties/audit_logs + masking PII); Web List & Detail.
- **Precondition:** Đã có thiết bị trong CSDL.
- **Postcondition:** Hiển thị chính xác trạng thái, dòng thời gian, 4 ảnh góc và masking SĐT/CCCD.
- **Ghi chú:** —

### `RDL-03-US-001` — Hàng đợi kiểm định, Quét/OCR IMEI (< 1s) & Khóa nhận máy INSPECTING trên Android
- **Epic:** `RDL-03` (Kiểm định 25 hạng mục phần cứng (BM-02) & Lưu nháp ngoại tuyến Android) | **Vai trò:** Technician | **Phân hệ:** Android App, Backend API | **Phân loại H01:** Chuẩn H01 (Bắt buộc)
- **Ưu tiên:** Bắt buộc | **Story Point:** 21 | **Tuần:** Tuần 4 | **Trạng thái:** Hoàn thành | **Phụ thuộc:** RDL-01-US-005, RDL-02-US-002
- **Quy tắc liên quan:** BR-01, BR-02, TR-02 | **Ánh xạ:** UC02, FR-03, NFR-01; Hình 3.12
- **User Story:** Là Technician (Kỹ thuật viên), tôi muốn xem hàng đợi PENDING_INSPECTION, dùng CameraX/ML Kit quét mã vạch hoặc OCR chuỗi 15 số IMEI (< 1s) và gọi API nhận máy chuyển INSPECTING ngay, để không bị 2 người kiểm trùng 1 máy.
- **Giá trị nghiệp vụ:** Thực thi đúng UC02 bước 2 và tối ưu tốc độ nhận máy tại bàn kỹ thuật.
- **Mô tả chi tiết:** Backend POST /api/v1/devices/{id}/start-inspection chuyển nguyên tử PENDING_INSPECTION -> INSPECTING; Android màn hình hàng đợi + CameraX/ML Kit Barcode & OCR.
- **Precondition:** Technician đã đăng nhập Android; có máy đủ 4 ảnh ở PENDING_INSPECTION.
- **Postcondition:** Quét/OCR < 1s và nhận máy chuyển ngay sang INSPECTING.
- **Ghi chú:** —

### `RDL-03-US-002` — Checklist 25 hạng mục BM-02, Chụp ảnh lỗi & Chọn linh kiện kho không phụ thuộc AI
- **Epic:** `RDL-03` (Kiểm định 25 hạng mục phần cứng (BM-02) & Lưu nháp ngoại tuyến Android) | **Vai trò:** Technician | **Phân hệ:** Android App, Backend API | **Phân loại H01:** Chuẩn H01 (Bắt buộc)
- **Ưu tiên:** Bắt buộc | **Story Point:** 13 | **Tuần:** Tuần 5 | **Trạng thái:** Hoàn thành | **Phụ thuộc:** RDL-03-US-001, RDL-06-US-001
- **Quy tắc liên quan:** BR-03, TR-02 | **Ánh xạ:** UC02, FR-03, FR-13; Phụ lục 1; Hình 3.13
- **User Story:** Là Technician (Kỹ thuật viên), tôi muốn chấm 25 hạng mục BM-02 (PASS/DEGRADED/FAIL_REPLACE), chụp ảnh lỗi, xem điểm live và chọn linh kiện tương thích từ kho (suggested_part_id) cho mục FAIL_REPLACE ngay trên checklist mà không bắt buộc phải dùng AI.
- **Giá trị nghiệp vụ:** Bảo đảm luồng kiểm định & đề xuất linh kiện hoạt động độc lập 100% ngay cả khi tắt AI hoặc offline.
- **Mô tả chi tiết:** GET /api/v1/criteria; Android Checklist 25 mục nhóm 7 danh mục, bộ chọn điểm trừ, chụp ảnh lỗi, Compatible Parts Picker tải từ kho/Room cache gán suggested_part_id, cuộn tới mục thiếu nếu < 25.
- **Precondition:** Đã nhận máy kiểm định ở trạng thái INSPECTING.
- **Postcondition:** Hoàn tất đánh giá 25/25 mục kèm ảnh lỗi và suggested_part_id cho các mục cần thay.
- **Ghi chú:** —

### `RDL-03-US-003` — Lưu nháp phiếu kiểm định ngoại tuyến bằng Room DB & Đồng bộ Idempotent
- **Epic:** `RDL-03` (Kiểm định 25 hạng mục phần cứng (BM-02) & Lưu nháp ngoại tuyến Android) | **Vai trò:** Technician | **Phân hệ:** Android App, Backend API | **Phân loại H01:** Mở rộng vượt chuẩn H01
- **Ưu tiên:** Bắt buộc | **Story Point:** 8 | **Tuần:** Tuần 5 | **Trạng thái:** Hoàn thành | **Phụ thuộc:** RDL-03-US-002
- **Quy tắc liên quan:** TR-03 | **Ánh xạ:** UC02, FR-03, NFR-06; Hình 3.13
- **User Story:** Là Technician (Kỹ thuật viên), tôi muốn tiến độ kiểm định 25 hạng mục, ảnh lỗi và suggested_part_id được tự động lưu nháp vào Room DB và tự đồng bộ chống trùng bằng client_offline_id khi có mạng trở lại.
- **Giá trị nghiệp vụ:** Không mất dữ liệu kiểm tra tại khu vực sóng yếu (NFR-06).
- **Mô tả chi tiết:** Room Entities/DAOs (kèm cache 25 tiêu chí & linh kiện theo model), Auto-save & badge offline/syncing, SyncWorker (WorkManager) upload ảnh lỗi rồi gửi POST /inspections kèm client_offline_id.
- **Precondition:** Android App đã cấu hình Room Database.
- **Postcondition:** Dữ liệu nháp bền vững khi mất mạng/tắt app và đồng bộ đúng 1 lần lên server.
- **Ghi chú:** —

### `RDL-03-US-004` — Nộp và lưu trữ phiếu kiểm định BM-02 kèm suggested_part_id lên Backend
- **Epic:** `RDL-03` (Kiểm định 25 hạng mục phần cứng (BM-02) & Lưu nháp ngoại tuyến Android) | **Vai trò:** Technician | **Phân hệ:** Backend API, Android App | **Phân loại H01:** Chuẩn H01 (Bắt buộc)
- **Ưu tiên:** Bắt buộc | **Story Point:** 5 | **Tuần:** Tuần 5 | **Trạng thái:** Hoàn thành | **Phụ thuộc:** RDL-03-US-002
- **Quy tắc liên quan:** BR-02, TR-02, TR-03 | **Ánh xạ:** UC02, FR-03; Endpoint 9, 10
- **User Story:** Là Technician (Kỹ thuật viên), tôi muốn gửi kết quả đủ 25 hạng mục kèm suggested_part_id lên Backend, để lưu phiếu chính thức vào PostgreSQL và kích hoạt bước chấm điểm/định giá.
- **Giá trị nghiệp vụ:** Lưu đầy đủ 25 chi tiết kiểm định và liên kết linh kiện đề xuất cho Cổng 3.
- **Mô tả chi tiết:** POST /api/v1/inspections kiểm tra đủ 25 mục, chống trùng client_offline_id, lưu suggested_part_id vào inspection_details, tính điểm/giá/Cổng 1; GET /api/v1/inspections/{record_id}.
- **Precondition:** 25 hạng mục BM-02 đã được đánh giá hợp lệ.
- **Postcondition:** Lưu thành công InspectionRecord & 25 InspectionDetail kèm suggested_part_id.
- **Ghi chú:** —

### `RDL-04-US-001` — Thử nghiệm LLM Spike Tuần 4, Cấu hình Provider, System Prompt & Bộ nạp ngữ cảnh
- **Epic:** `RDL-04` (Trợ lý AI Chatbot chẩn đoán lỗi IC & Gợi ý linh kiện kho) | **Vai trò:** Technician, Developer / QA | **Phân hệ:** Tích hợp AI | **Phân loại H01:** Chuẩn H01 (Bắt buộc)
- **Ưu tiên:** Bắt buộc | **Story Point:** 13 | **Tuần:** Tuần 4 | **Trạng thái:** Hoàn thành | **Phụ thuộc:** RDL-01-US-002
- **Quy tắc liên quan:** TR-09 | **Ánh xạ:** FR-04, NFR-07; Mục 3.4.1
- **User Story:** Là Developer / QA (và Technician), tôi muốn thử nghiệm sớm LLM Function Calling từ Việt Nam ở Tuần 4 để kiểm tra độ trễ/hạn mức, rồi cấu hình LLM Client, Bộ nạp ngữ cảnh thiết bị và System Prompt chống bịa mã linh kiện.
- **Giá trị nghiệp vụ:** Khử rủi ro mạng/quota LLM từ Tuần 4 thay vì đợi đến Tuần 6 mới phát hiện nghẽn.
- **Mô tả chi tiết:** Spike test LLM Tool Calling ở Tuần 4; cấu hình .env + timeout 5s; Context Loader lấy model & các mục lỗi BM-02; System Prompt <= 250 từ cấm bịa part_code.
- **Precondition:** Đã có dữ liệu mẫu device_models & spare_parts.
- **Postcondition:** Xác định rõ latency thực tế từ VN và hoàn thiện Context/System Prompt an toàn.
- **Ghi chú:** Làm Spike ở Tuần 4, hoàn thiện ở Tuần 6

### `RDL-04-US-002` — Xây dựng Tool Function Calling search_compatible_spare_parts truy vấn kho thực tế
- **Epic:** `RDL-04` (Trợ lý AI Chatbot chẩn đoán lỗi IC & Gợi ý linh kiện kho) | **Vai trò:** Technician | **Phân hệ:** Tích hợp AI | **Phân loại H01:** Chuẩn H01 (Bắt buộc)
- **Ưu tiên:** Bắt buộc | **Story Point:** 5 | **Tuần:** Tuần 6 | **Trạng thái:** Hoàn thành | **Phụ thuộc:** RDL-04-US-001, RDL-06-US-001
- **Quy tắc liên quan:** TR-09 | **Ánh xạ:** FR-04, FR-06, NFR-07; Bảng 3.10
- **User Story:** Là Technician (Kỹ thuật viên), tôi muốn trợ lý AI gọi hàm truy vấn kho linh kiện tương thích theo dòng máy (tận dụng idx_part_compat_model), sắp xếp còn hàng lên trước.
- **Giá trị nghiệp vụ:** Rút ngắn thời gian đối chiếu linh kiện tương thích từ 15–20 phút xuống tích tắc (KS04).
- **Mô tả chi tiết:** Tool JSON Schema search_compatible_spare_parts(model_id, category, keyword) theo Bảng 3.10 + Repository JOIN spare_parts & part_compatibilities.
- **Precondition:** Đã có bảng spare_parts, part_compatibilities và dữ liệu seed.
- **Postcondition:** Tool trả về đúng danh sách JSON linh kiện thực tế và cảnh báo nếu stock=0.
- **Ghi chú:** —

### `RDL-04-US-003` — Xây dựng Endpoint POST /api/v1/ai/diagnose kèm Timeout 5s & Cơ chế Fallback kho trực tiếp
- **Epic:** `RDL-04` (Trợ lý AI Chatbot chẩn đoán lỗi IC & Gợi ý linh kiện kho) | **Vai trò:** Technician | **Phân hệ:** Tích hợp AI | **Phân loại H01:** Chuẩn H01 (Bắt buộc)
- **Ưu tiên:** Bắt buộc | **Story Point:** 6 | **Tuần:** Tuần 6 | **Trạng thái:** Hoàn thành | **Phụ thuộc:** RDL-04-US-002
- **Quy tắc liên quan:** TR-09, TR-10 | **Ánh xạ:** FR-04, NFR-07; Endpoint 20; Hình 3.7
- **User Story:** Là Technician (Kỹ thuật viên), tôi muốn API AI trả về hướng dẫn đo kiểm và thẻ linh kiện trong < 5 giây, hoặc tự động fallback sang truy vấn kho trực tiếp nếu LLM gián đoạn.
- **Giá trị nghiệp vụ:** Bảo đảm công tác kiểm định không bao giờ bị treo khi LLM chậm hoặc lỗi mạng (NFR-07).
- **Mô tả chi tiết:** Triển khai vòng lặp Function Calling trong AIAssistantService + POST /api/v1/ai/diagnose (RBAC: TECHNICIAN) với timeout cứng 5s & fallback theo từ khóa triệu chứng.
- **Precondition:** Tool search_compatible_spare_parts và System Prompt đã hoàn thiện.
- **Postcondition:** Trả chẩn đoán có cấu trúc < 5s, hoặc fallback mượt mà với thông báo chuẩn.
- **Ghi chú:** —

### `RDL-04-US-004` — Giao diện Trợ lý AI Chatbot trên Android App & Gắn nhanh linh kiện vào Checklist
- **Epic:** `RDL-04` (Trợ lý AI Chatbot chẩn đoán lỗi IC & Gợi ý linh kiện kho) | **Vai trò:** Technician | **Phân hệ:** Android App, Tích hợp AI | **Phân loại H01:** Chuẩn H01 (Bắt buộc)
- **Ưu tiên:** Bắt buộc | **Story Point:** 6 | **Tuần:** Tuần 6 | **Trạng thái:** Hoàn thành | **Phụ thuộc:** RDL-04-US-003, RDL-03-US-002
- **Quy tắc liên quan:** TR-09 | **Ánh xạ:** FR-04, NFR-07; Hình 3.13
- **User Story:** Là Technician (Kỹ thuật viên), tôi muốn mở khung chat Trợ lý AI từ checklist Android để hỏi mã lỗi IC và bấm chọn nhanh linh kiện gợi ý điền vào suggested_part_id.
- **Giá trị nghiệp vụ:** Trải nghiệm tra lỗi và chọn linh kiện liền mạch ngay trên app di động.
- **Mô tả chi tiết:** Xây dựng DTO/ViewModel/Compose Chat Screen trên Android App hiển thị hướng dẫn kỹ thuật, thẻ tồn kho/cảnh báo stock=0, banner Fallback và callback gán suggested_part_id vào Checklist.
- **Precondition:** Endpoint POST /api/v1/ai/diagnose và Checklist Android đã có.
- **Postcondition:** Kỹ thuật viên hỏi AI và áp dụng linh kiện gợi ý vào phiếu mượt mà.
- **Ghi chú:** —

### `RDL-05-US-001` — Động cơ tính điểm, phân hạng ưu tiên & định giá đề xuất (Đồng nhất Python & Kotlin)
- **Epic:** `RDL-05` (Tự động tính điểm, xếp hạng, định giá thu mua & Thỏa thuận người bán) | **Vai trò:** Admin, Salesperson, Technician | **Phân hệ:** Backend API, Android App | **Phân loại H01:** Chuẩn H01 (Bắt buộc)
- **Ưu tiên:** Bắt buộc | **Story Point:** 3 | **Tuần:** Tuần 5 | **Trạng thái:** Hoàn thành | **Phụ thuộc:** RDL-03-US-004, RDL-06-US-001
- **Quy tắc liên quan:** BR-03 | **Ánh xạ:** FR-05, BR-03; Phụ lục 1 Mục 3
- **User Story:** Là Admin (hoặc Salesperson, Technician), tôi muốn hệ thống tự động tính OverallScore, phân hạng ưu tiên REJECTED -> A -> B -> C và tính SuggestedPrice dựa trên BaseMarketPrice và đơn giá linh kiện kho, đảm bảo kết quả khớp tuyệt đối giữa Backend và Android.
- **Giá trị nghiệp vụ:** Loại bỏ sai lệch định giá cảm tính (KS05) và sai khác giữa preview trên app với server.
- **Mô tả chi tiết:** Tạo file vector test chuẩn scoring_test_vectors.json từ các ví dụ AC; cài đặt InspectionPricingService (Python) & live score calculator (Kotlin) vượt qua 100% cùng bộ vector.
- **Precondition:** Đã có dữ liệu device_models (BaseMarketPrice) và spare_parts (unit_price).
- **Postcondition:** Mọi phiếu kiểm định đều tính chính xác overall_score, overall_grade, total_replacement_cost, suggested_price.
- **Ghi chú:** —

### `RDL-05-US-002` — Xử lý Cổng quyết định 1 (REJECTED) & Cổng quyết định 2 (Thỏa thuận giá Seller)
- **Epic:** `RDL-05` (Tự động tính điểm, xếp hạng, định giá thu mua & Thỏa thuận người bán) | **Vai trò:** Salesperson, Seller | **Phân hệ:** Backend API, Web Dashboard | **Phân loại H01:** Chuẩn H01 (Bắt buộc)
- **Ưu tiên:** Bắt buộc | **Story Point:** 5 | **Tuần:** Tuần 5 | **Trạng thái:** Hoàn thành | **Phụ thuộc:** RDL-05-US-001
- **Quy tắc liên quan:** BR-02, TR-04 | **Ánh xạ:** UC03, FR-05; Endpoint 11
- **User Story:** Là Salesperson (Nhân viên bán hàng), tôi muốn hệ thống xử lý tự động máy REJECTED (Cổng 1) và cho phép ghi nhận đồng ý/từ chối giá của Seller (Cổng 2) trên Web Dashboard.
- **Giá trị nghiệp vụ:** Ngăn thu mua máy hỏng nặng hoặc không đạt thỏa thuận giá (RETURNED_TO_SELLER).
- **Mô tả chi tiết:** Cổng 1 tự chuyển RETURNED_TO_SELLER nếu REJECTED; PATCH /api/v1/inspections/{id}/seller-decision chuyển WAITING_APPROVAL hoặc RETURNED_TO_SELLER; Web UI hiển thị giá thu mua & nút xác nhận/từ chối.
- **Precondition:** Đã hoàn tất tính điểm/giá của phiếu kiểm định.
- **Postcondition:** Thiết bị chuyển đúng trạng thái sau Cổng 1 & 2, chặn duyệt kho nếu bị trả lại.
- **Ghi chú:** —

### `RDL-06-US-001` — Quản lý kho linh kiện, bảng tương thích N-M & Seed dữ liệu tối thiểu
- **Epic:** `RDL-06` (Kho linh kiện, Xuất kho nguyên tử, Xác nhận thay thế & Khóa bất biến) | **Vai trò:** Admin | **Phân hệ:** Backend API, Web Dashboard | **Phân loại H01:** Chuẩn H01 (Bắt buộc)
- **Ưu tiên:** Bắt buộc | **Story Point:** 12 | **Tuần:** Tuần 5 | **Trạng thái:** Hoàn thành | **Phụ thuộc:** RDL-01-US-005
- **Quy tắc liên quan:** BR-05 | **Ánh xạ:** FR-06; Endpoint 12 & Mở rộng; Hình 3.11
- **User Story:** Là Admin (Quản trị viên), tôi muốn quản lý kho linh kiện, thiết lập tương thích dòng máy (PartCompatibility), tra cứu lịch sử thay theo IMEI và nạp sớm tập linh kiện tối thiểu (5 dòng máy, ~20 linh kiện) để phục vụ định giá và AI.
- **Giá trị nghiệp vụ:** Cung cấp đơn giá và dữ liệu tương thích kịp thời cho định giá (RDL-05) và AI Chatbot (RDL-04).
- **Mô tả chi tiết:** API GET/POST/PATCH /api/v1/parts, /api/v1/parts/{id}/compatibilities, GET /api/v1/devices/by-imei/{imei}/replacements; seed tối thiểu 5 model + 20 linh kiện từ Tuần 4–5; Web UI Kho linh kiện & Tương thích (Hình 3.11).
- **Precondition:** Đã có bảng device_models và spare_parts.
- **Postcondition:** Quản lý đầy đủ tồn kho, cảnh báo dưới ngưỡng, tương thích N-M và tra cứu theo IMEI.
- **Ghi chú:** Seed tối thiểu nạp ở Tuần 4 để phục vụ Spike AI & Định giá

### `RDL-06-US-002` — Phê duyệt xuất kho linh kiện nguyên tử tại Cổng 3 (WAITING_APPROVAL -> REFURBISHING)
- **Epic:** `RDL-06` (Kho linh kiện, Xuất kho nguyên tử, Xác nhận thay thế & Khóa bất biến) | **Vai trò:** Admin | **Phân hệ:** Backend API, Web Dashboard | **Phân loại H01:** Chuẩn H01 (Bắt buộc)
- **Ưu tiên:** Bắt buộc | **Story Point:** 8 | **Tuần:** Tuần 6 | **Trạng thái:** Hoàn thành | **Phụ thuộc:** RDL-06-US-001, RDL-05-US-002
- **Quy tắc liên quan:** BR-02, BR-05, TR-10 | **Ánh xạ:** UC03, FR-07, BR-05; Endpoint 13; Hình 3.10
- **User Story:** Là Admin (Quản trị viên), tôi muốn duyệt xuất kho linh kiện theo danh sách suggested_part_id từ phiếu kiểm định để trừ tồn kho nguyên tử và ghi nhận replacement_history.
- **Giá trị nghiệp vụ:** Triệt tiêu sai lệch tồn kho (KS07) bằng khóa mức dòng SELECT ... FOR UPDATE.
- **Mô tả chi tiết:** POST /api/v1/inspections/{id}/approve-parts đọc suggested_part_id (cho phép Admin điều chỉnh nếu cần), trừ kho nguyên tử, ghi replacement_history và chuyển REFURBISHING; Web UI duyệt xuất kho Cổng 3 (Hình 3.10).
- **Precondition:** Thiết bị ở WAITING_APPROVAL và có hạng mục cần thay thế.
- **Postcondition:** Tồn kho trừ chuẩn xác, rollback HTTP 409 nếu thiếu tồn.
- **Ghi chú:** —

### `RDL-06-US-003` — Technician xác nhận hoàn tất thay linh kiện (REFURBISHING) & Tự động tính lại điểm/hạng
- **Epic:** `RDL-06` (Kho linh kiện, Xuất kho nguyên tử, Xác nhận thay thế & Khóa bất biến) | **Vai trò:** Technician | **Phân hệ:** Backend API, Android App, Web Dashboard | **Phân loại H01:** Chuẩn H01 (Bắt buộc)
- **Ưu tiên:** Bắt buộc | **Story Point:** 6 | **Tuần:** Tuần 6 | **Trạng thái:** Hoàn thành | **Phụ thuộc:** RDL-06-US-002
- **Quy tắc liên quan:** BR-02, BR-03, TR-05 | **Ánh xạ:** UC03 Bước 4, FR-07; Mở rộng Bảng 3.9
- **User Story:** Là Technician (Kỹ thuật viên), tôi muốn xác nhận đã thay xong các linh kiện được duyệt xuất kho trên Android App để ghi nhận replaced_by và tự động tính lại điểm sức khỏe/hạng máy trước khi Admin khóa phiếu.
- **Giá trị nghiệp vụ:** Khép kín bước REFURBISHING (UC03 bước 4), ghi đầy đủ replaced_by và giải thích nhất quán việc điểm tăng sau thay pin (88 -> 96).
- **Mô tả chi tiết:** POST /api/v1/inspections/{id}/complete-refurbish cập nhật replaced_by/replaced_at, xác nhận các mục đã thay đạt chuẩn, tính lại OverallScore & Grade theo Phụ lục 1; Android màn hình xác nhận thay linh kiện; Web hiển thị trạng thái đã thay xong chờ khóa.
- **Precondition:** Thiết bị đang ở trạng thái REFURBISHING và đã duyệt xuất kho.
- **Postcondition:** Ghi nhận replaced_by đầy đủ; OverallScore/Grade được cập nhật chuẩn xác để Admin duyệt khóa.
- **Ghi chú:** —

### `RDL-06-US-004` — Admin duyệt giá bán lẻ, Khóa phiếu bất biến (sinh token QR 64 ký tự) & Bảo vệ 3 bảng
- **Epic:** `RDL-06` (Kho linh kiện, Xuất kho nguyên tử, Xác nhận thay thế & Khóa bất biến) | **Vai trò:** Admin | **Phân hệ:** Backend API, Web Dashboard | **Phân loại H01:** Chuẩn H01 (Bắt buộc)
- **Ưu tiên:** Bắt buộc | **Story Point:** 8 | **Tuần:** Tuần 6 | **Trạng thái:** Hoàn thành | **Phụ thuộc:** RDL-06-US-003
- **Quy tắc liên quan:** BR-02, BR-04, BR-06, TR-05, TR-10 | **Ánh xạ:** UC03, FR-07, FR-08; Endpoint 14; Hình 3.10
- **User Story:** Là Admin (Quản trị viên), tôi muốn chốt giá bán lẻ cuối cùng và khóa bất biến phiếu kiểm định (sinh ngay token QR 64 ký tự), hỗ trợ cả nhánh không thay linh kiện (WAITING_APPROVAL -> LOCKED) lẫn nhánh đã xác nhận thay xong (REFURBISHING -> LOCKED).
- **Giá trị nghiệp vụ:** Niêm phong dữ liệu kiểm định trên cả 3 bảng trước khi cấp tem QR.
- **Mô tả chi tiết:** Xây dựng QRPassportService sinh token 64 ký tự trước bước khóa; POST /api/v1/inspections/{id}/lock kiểm tra điều kiện trạng thái, đặt is_locked=true, sinh token QR, ghi AuditLog; Web Modal xác nhận khóa bất biến.
- **Precondition:** Máy ở WAITING_APPROVAL (không cần thay) hoặc REFURBISHING (đã complete-refurbish).
- **Postcondition:** Phiếu khóa bất biến trên cả 3 bảng (Trigger SQL); máy chuyển LOCKED và có sẵn token QR 64 ký tự.
- **Ghi chú:** —

### `RDL-07-US-001` — Xem/In tem QR (GET chỉ đọc) & Xác nhận dán tem chuyển READY_FOR_SALE
- **Epic:** `RDL-07` (In tem QR (Read-only GET), Xác nhận sẵn sàng bán & Trang công khai DPP ẩn PII) | **Vai trò:** Salesperson | **Phân hệ:** Backend API, Web Dashboard | **Phân loại H01:** Chuẩn H01 (Bắt buộc)
- **Ưu tiên:** Bắt buộc | **Story Point:** 6 | **Tuần:** Tuần 7 | **Trạng thái:** Hoàn thành | **Phụ thuộc:** RDL-06-US-004
- **Quy tắc liên quan:** BR-02, BR-06, TR-06 | **Ánh xạ:** UC04, FR-08; Endpoint 15 & Mở rộng
- **User Story:** Là Salesperson (Nhân viên bán hàng), tôi muốn xem trước/in (hoặc in lại) tem QR mà không làm thay đổi dữ liệu, sau đó bấm xác nhận đã dán tem để chuyển thiết bị sang trạng thái READY_FOR_SALE.
- **Giá trị nghiệp vụ:** Tuân thủ nguyên tắc HTTP GET an toàn và giữ nguyên token cố định khi in lại tem bị mờ.
- **Mô tả chi tiết:** GET /api/v1/devices/{id}/qr-label render ảnh QR bằng thư viện qrcode từ token có sẵn (chỉ đọc); POST /api/v1/devices/{id}/mark-ready chuyển LOCKED -> READY_FOR_SALE; Web Modal In tem & nút Xác nhận đã dán tem.
- **Precondition:** Thiết bị đã ở trạng thái LOCKED và có token qr_code.
- **Postcondition:** In/in lại cùng một mã QR; chỉ chuyển READY_FOR_SALE khi bấm xác nhận.
- **Ghi chú:** —

### `RDL-07-US-002` — API & Trang Web công khai Hộ chiếu Sản phẩm Số /trace/:qrCode (Mobile-First, ẩn PII)
- **Epic:** `RDL-07` (In tem QR (Read-only GET), Xác nhận sẵn sàng bán & Trang công khai DPP ẩn PII) | **Vai trò:** Customer | **Phân hệ:** Backend API, Web Dashboard | **Phân loại H01:** Chuẩn H01 (Bắt buộc)
- **Ưu tiên:** Bắt buộc | **Story Point:** 13 | **Tuần:** Tuần 7 | **Trạng thái:** Hoàn thành | **Phụ thuộc:** RDL-07-US-001
- **Quy tắc liên quan:** BR-06 | **Ánh xạ:** UC04, FR-09, NFR-03, NFR-04; Endpoint 17; Hình 3.11
- **User Story:** Là Customer (Khách mua lẻ), tôi muốn quét QR trên điện thoại để xem thông tin pin, lịch sử thay linh kiện, điểm/hạng, bảo hành, 25 hạng mục và ảnh 4 góc mà không cần đăng nhập và không lộ thông tin cá nhân.
- **Giá trị nghiệp vụ:** Giải quyết nhu cầu minh bạch của 92,6% khách mua và ẩn PII tuyệt đối cho 94,4% người bán.
- **Mô tả chi tiết:** GET /api/v1/public/trace/{qr_code} (không JWT, DTO lọc tuyệt đối PII, HTTP 404 khi sai token); Web Page Mobile-First 360–430px ưu tiên vùng đầu trang + banner ẩn PII + bảo hành + accordion 25 mục + ảnh 4 góc + trang 404 thân thiện.
- **Precondition:** Thiết bị đã khóa và có token qr_code hợp lệ.
- **Postcondition:** Hiển thị mượt trên màn hình di động; kiểm chứng JSON payload không chứa PII.
- **Ghi chú:** —

### `RDL-08-US-001` — Xuất kho bán lẻ, lập hóa đơn & tự động kích hoạt bảo hành điện tử theo hạng
- **Epic:** `RDL-08` (Bán lẻ thiết bị, Lập hóa đơn & Quản lý bảo hành điện tử) | **Vai trò:** Salesperson | **Phân hệ:** Backend API, Web Dashboard | **Phân loại H01:** Chuẩn H01 (Bắt buộc)
- **Ưu tiên:** Bắt buộc | **Story Point:** 8 | **Tuần:** Tuần 7 | **Trạng thái:** Hoàn thành | **Phụ thuộc:** RDL-07-US-001
- **Quy tắc liên quan:** BR-02, TR-07, TR-10 | **Ánh xạ:** UC04, UC05, FR-10, FR-11; Endpoint 16
- **User Story:** Là Salesperson (Nhân viên bán hàng), tôi muốn lập hóa đơn bán lẻ thiết bị READY_FOR_SALE để chuyển máy sang SOLD và tự động kích hoạt thời hạn bảo hành điện tử (A:12th, B:6th, C:3th).
- **Giá trị nghiệp vụ:** Loại bỏ phiếu bảo hành giấy và chuẩn hóa doanh thu bán lẻ.
- **Mô tả chi tiết:** POST /api/v1/sales/invoices tạo Buyer, sinh SalesInvoice với warranty_months theo hạng A/B/C, chuyển SOLD và ghi AuditLog; Web UI thanh toán & xuất hóa đơn.
- **Precondition:** Thiết bị ở trạng thái READY_FOR_SALE.
- **Postcondition:** Hóa đơn được lưu, máy thành SOLD, hạn bảo hành hiển thị ngay trên trang QR.
- **Ghi chú:** —

### `RDL-08-US-002` — Tra cứu bảo hành theo IMEI/QR, Tạo phiếu bảo hành & Gán kỹ thuật viên
- **Epic:** `RDL-08` (Bán lẻ thiết bị, Lập hóa đơn & Quản lý bảo hành điện tử) | **Vai trò:** Salesperson, Customer | **Phân hệ:** Backend API, Web Dashboard | **Phân loại H01:** Chuẩn H01 (Bắt buộc)
- **Ưu tiên:** Bắt buộc | **Story Point:** 8 | **Tuần:** Tuần 7 | **Trạng thái:** Hoàn thành | **Phụ thuộc:** RDL-08-US-001
- **Quy tắc liên quan:** BR-02, TR-08 | **Ánh xạ:** UC05, FR-11; Endpoint 18 & Mở rộng
- **User Story:** Là Salesperson (Nhân viên bán hàng), tôi muốn tra cứu hạn bảo hành theo IMEI/QR, tạo phiếu tiếp nhận sự cố (có chọn kỹ thuật viên xử lý) và chặn mở trùng phiếu đang xử lý.
- **Giá trị nghiệp vụ:** Xử lý bảo hành minh bạch bằng IMEI/QR, chống mở trùng 2 phiếu cùng lúc.
- **Mô tả chi tiết:** GET /api/v1/warranties/lookup & GET/POST /api/v1/warranties/tickets (kiểm tra SOLD + còn hạn BH, gán technician_id tùy chọn, chặn trùng qua idx_warranty_open_unique, chuyển IN_WARRANTY); Web UI tra cứu & lập phiếu BH.
- **Precondition:** Thiết bị đã bán (SOLD) và có hóa đơn SalesInvoice.
- **Postcondition:** Tạo phiếu RECEIVED gắn IMEI/hóa đơn hoặc cảnh báo hết hạn BH; chặn mở trùng HTTP 409.
- **Ghi chú:** —

### `RDL-08-US-003` — Cập nhật tiến độ sửa chữa bảo hành (Nhận phiếu/Chẩn đoán/Sửa/Đóng trả máy)
- **Epic:** `RDL-08` (Bán lẻ thiết bị, Lập hóa đơn & Quản lý bảo hành điện tử) | **Vai trò:** Technician, Salesperson | **Phân hệ:** Backend API, Web Dashboard, Android App | **Phân loại H01:** Chuẩn H01 (Bắt buộc)
- **Ưu tiên:** Bắt buộc | **Story Point:** 11 | **Tuần:** Tuần 7 | **Trạng thái:** Hoàn thành | **Phụ thuộc:** RDL-08-US-002
- **Quy tắc liên quan:** BR-02, TR-08 | **Ánh xạ:** UC05, FR-11; Endpoint 19
- **User Story:** Là Technician (hoặc Salesperson), tôi muốn xem danh sách phiếu bảo hành được giao (hoặc tự nhận từ hàng chờ), cập nhật tuần tự RECEIVED -> DIAGNOSING -> REPAIRING -> COMPLETED/REJECTED và đóng phiếu trả máy về SOLD.
- **Giá trị nghiệp vụ:** Đồng bộ tiến độ sửa chữa bảo hành giữa kỹ thuật viên, quầy lễ tân và trang QR của khách.
- **Mô tả chi tiết:** PATCH /api/v1/warranties/tickets/{ticket_id}/status (tự gán technician_id nếu chưa có khi chuyển DIAGNOSING; khi COMPLETED/REJECTED đóng ticket & chuyển Device về SOLD); UI cập nhật trên Android và Web.
- **Precondition:** Có phiếu bảo hành đang mở.
- **Postcondition:** Tiến độ cập nhật tuần tự, lịch sử bảo hành hiển thị trên trang QR công khai.
- **Ghi chú:** —

### `RDL-09-US-001` — Bảng điều khiển thống kê KPI vận hành, tỷ lệ lỗi & cảnh báo tồn kho (Nên có)
- **Epic:** `RDL-09` (Dashboard thống kê KPI, Quản trị danh mục, Thông báo & AuditLog (Nên có)) | **Vai trò:** Admin | **Phân hệ:** Backend API, Web Dashboard | **Phân loại H01:** Mở rộng vượt chuẩn H01
- **Ưu tiên:** Nên có | **Story Point:** 8 | **Tuần:** Tuần 8 | **Trạng thái:** Hoàn thành | **Phụ thuộc:** RDL-06-US-001, RDL-08-US-001
- **Quy tắc liên quan:** TR-10 | **Ánh xạ:** FR-12; Endpoint 20; Hình 3.8
- **User Story:** Là Admin (Quản trị viên), tôi muốn xem Dashboard tổng hợp số lượng thiết bị theo 9 trạng thái, biểu đồ tỷ lệ lỗi 7 nhóm, phân bổ hạng A/B/C, cảnh báo tồn thấp và doanh thu.
- **Giá trị nghiệp vụ:** Giúp quản lý quan sát bức tranh kinh doanh và tồn kho trực quan (ưu tiên Nên có tại Tuần 8).
- **Mô tả chi tiết:** GET /api/v1/dashboard/stats tổng hợp KPI từ PostgreSQL (dùng idx_spare_parts_low_stock); Web Dashboard biểu đồ & thẻ KPI (Hình 3.8).
- **Precondition:** Đã có dữ liệu thiết bị, kiểm định, kho và hóa đơn.
- **Postcondition:** Dashboard tải chính xác số liệu KPI và cảnh báo tồn thấp.
- **Ghi chú:** Ưu tiên Nên có tại Tuần 8 để giữ đường găng MVP

### `RDL-09-US-002` — Quản trị danh mục 25 tiêu chí/Dòng máy, Thông báo In-app & Nhật ký AuditLog (Nên có)
- **Epic:** `RDL-09` (Dashboard thống kê KPI, Quản trị danh mục, Thông báo & AuditLog (Nên có)) | **Vai trò:** Admin, Salesperson | **Phân hệ:** Backend API, Web Dashboard | **Phân loại H01:** Mở rộng vượt chuẩn H01
- **Ưu tiên:** Nên có | **Story Point:** 10 | **Tuần:** Tuần 8 | **Trạng thái:** Hoàn thành | **Phụ thuộc:** RDL-01-US-005
- **Quy tắc liên quan:** BR-03, TR-10 | **Ánh xạ:** FR-13, FR-14, UC02-E2, UC05
- **User Story:** Là Admin (và Salesperson), tôi muốn cấu hình giá tham chiếu BaseMarketPrice/25 tiêu chí qua giao diện, tra cứu AuditLog và nhận thông báo In-app khi có máy REJECTED (UC02-E2) hoặc phiếu bảo hành mới (UC05).
- **Giá trị nghiệp vụ:** Hoàn thiện các chức năng quản trị cấu hình, đối soát và thông báo nội bộ ở Tuần 8.
- **Mô tả chi tiết:** API CRUD /device-models, PATCH /criteria/{id}, GET /audit-logs và GET/PATCH /notifications tổng hợp động & lưu trạng thái đọc trên audit_logs (giữ đúng 14 bảng 3NF).
- **Precondition:** Admin/Salesperson đã đăng nhập.
- **Postcondition:** Cập nhật được cấu hình, tra cứu AuditLog và nhận thông báo kịp thời trên Web.
- **Ghi chú:** Ưu tiên Nên có tại Tuần 8

### `RDL-10-US-001` — Đóng gói hạ tầng triển khai bằng Docker Compose & Nginx Reverse Proxy HTTPS SSL
- **Epic:** `RDL-10` (Đóng gói Docker/Nginx/APK, Dữ liệu mẫu, Kiểm thử Đệm Tuần 9 & Bảo vệ ĐATN) | **Vai trò:** Developer / QA | **Phân hệ:** Backend API, Web Dashboard | **Phân loại H01:** Chuẩn H01 (Bắt buộc)
- **Ưu tiên:** Bắt buộc | **Story Point:** 5 | **Tuần:** Tuần 8 | **Trạng thái:** Hoàn thành | **Phụ thuộc:** RDL-07-US-002
- **Quy tắc liên quan:** BR-06 | **Ánh xạ:** NFR-08; Mục 3.1.2, Mục 4.1
- **User Story:** Là Developer / QA (Sinh viên thực hiện), tôi muốn đóng gói toàn bộ PostgreSQL, FastAPI và React Build sau Nginx Reverse Proxy có HTTPS SSL và Rate Limiting qua Docker Compose.
- **Giá trị nghiệp vụ:** Triển khai đồng nhất môi trường bằng một lệnh duy nhất (NFR-08, Hình 3.2).
- **Mô tả chi tiết:** Hoàn thiện docker-compose.prod.yml (3 container db/backend-api/nginx cô lập trong app-network) và Nginx Reverse Proxy (HTTPS, 6 Security Headers, Gzip, CORS, 3 vùng Rate Limit).
- **Precondition:** Dockerfiles và mã nguồn Backend/Web đã sẵn sàng.
- **Postcondition:** Chạy docker-compose up -d --build toàn bộ container Healthy.
- **Ghi chú:** —

### `RDL-10-US-002` — Khởi tạo tập dữ liệu mẫu quy mô thực tế (>=100 máy, >=200 phiếu, >=50 linh kiện, >=50 BH)
- **Epic:** `RDL-10` (Đóng gói Docker/Nginx/APK, Dữ liệu mẫu, Kiểm thử Đệm Tuần 9 & Bảo vệ ĐATN) | **Vai trò:** Developer / QA | **Phân hệ:** Backend API, Tích hợp AI | **Phân loại H01:** Chuẩn H01 (Bắt buộc)
- **Ưu tiên:** Bắt buộc | **Story Point:** 7 | **Tuần:** Tuần 8 | **Trạng thái:** Hoàn thành | **Phụ thuộc:** RDL-08-US-003
- **Quy tắc liên quan:** BR-01..BR-06, TR-01..TR-10 | **Ánh xạ:** Mục 4.3.1 (PI 4.2)
- **User Story:** Là Developer / QA (Sinh viên thực hiện), tôi muốn viết script seed đầy đủ tập dữ liệu thực tế cho cả 14 bảng và tương thích linh kiện AI để kiểm thử tải và nghiệm thu PI 4.2.
- **Giá trị nghiệp vụ:** Kiểm chứng hiệu năng chỉ mục và hoạt động AI trên dữ liệu quy mô thực.
- **Mô tả chi tiết:** Mở rộng script seed nạp đủ >=100 thiết bị đủ 9 trạng thái, >=200 phiếu kiểm định, >=50 linh kiện kho kèm PartCompatibility (cả stock=0 cho AI) và >=50 hồ sơ bảo hành.
- **Precondition:** Lược đồ 14 bảng và seed tối thiểu Tuần 5 đã hoàn tất.
- **Postcondition:** Nạp dữ liệu mẫu lặp lại an toàn không lỗi khóa ngoại/CHECK.
- **Ghi chú:** —

### `RDL-10-US-003` — Kiểm thử E2E (Bảng 4.5), Kiểm thử tải API (p95 < 200ms) & Responsive Web (Tuần 9 Buffer)
- **Epic:** `RDL-10` (Đóng gói Docker/Nginx/APK, Dữ liệu mẫu, Kiểm thử Đệm Tuần 9 & Bảo vệ ĐATN) | **Vai trò:** Developer / QA | **Phân hệ:** Backend API, Web Dashboard | **Phân loại H01:** Chuẩn H01 (Bắt buộc)
- **Ưu tiên:** Bắt buộc | **Story Point:** 13 | **Tuần:** Tuần 9 | **Trạng thái:** Hoàn thành | **Phụ thuộc:** RDL-10-US-001, RDL-10-US-002
- **Quy tắc liên quan:** BR-01..BR-06, TR-01..TR-10 | **Ánh xạ:** NFR-01, NFR-04, NFR-05; Bảng 4.5
- **User Story:** Là Developer / QA (Sinh viên thực hiện), tôi muốn thực hiện kiểm thử tích hợp E2E 6 kịch bản Bảng 4.5, kiểm thử tải Locust 50 đồng thời (p95 < 200ms) và Responsive đa màn hình trong Tuần 9 đệm sửa lỗi.
- **Giá trị nghiệp vụ:** Phát hiện và sửa triệt để lỗi tích hợp/hiệu năng trước tuần cuối đóng gói.
- **Mô tả chi tiết:** Chạy E2E 6 luồng Bảng 4.5, chạy Locust/JMeter 50 req đồng thời đo p95 < 200ms, kiểm thử Responsive 360–430px & >=1280px trên Chrome/Edge/Safari và vá lỗi.
- **Precondition:** Feature Freeze cuối Tuần 8 và dữ liệu mẫu >=100 máy.
- **Postcondition:** 6/6 kịch bản Bảng 4.5 PASS; p95 < 200ms; giao diện Web/QR không vỡ layout.
- **Ghi chú:** —

### `RDL-10-US-004` — Kiểm thử Android 8.0+ (Quét < 1s, Offline Room) & Đóng gói app-release.apk
- **Epic:** `RDL-10` (Đóng gói Docker/Nginx/APK, Dữ liệu mẫu, Kiểm thử Đệm Tuần 9 & Bảo vệ ĐATN) | **Vai trò:** Developer / QA | **Phân hệ:** Android App | **Phân loại H01:** Chuẩn H01 (Bắt buộc)
- **Ưu tiên:** Bắt buộc | **Story Point:** 9 | **Tuần:** Tuần 9 | **Trạng thái:** Hoàn thành | **Phụ thuộc:** RDL-08-US-003
- **Quy tắc liên quan:** TR-02, TR-03 | **Ánh xạ:** NFR-01, NFR-05, NFR-06; Mục 4.1.2, 4.3.3
- **User Story:** Là Developer / QA (Sinh viên thực hiện), tôi muốn kiểm thử thực tế trên thiết bị Android 8.0+ (API 26+) tốc độ quét < 1s, chế độ máy bay offline/sync và biên dịch file app-release.apk hoàn chỉnh.
- **Giá trị nghiệp vụ:** Bảo đảm ứng dụng di động kỹ thuật viên chạy ổn định khi cài đặt thực tế.
- **Mô tả chi tiết:** Cấu hình ProGuard/keepRules & Manifest, đo benchmark quét Barcode/OCR < 1.0s, test offline Room DB & SyncWorker trên máy thật API 26+, build app-release.apk.
- **Precondition:** Mã nguồn Android App hoàn chỉnh sau Feature Freeze Tuần 8.
- **Postcondition:** File app-release.apk cài đặt chạy ổn định, không crash, scan < 1s.
- **Ghi chú:** —

### `RDL-10-US-005` — Đánh giá chất lượng AI Chatbot (Hallucination, stock=0, Latency < 5s & Fallback)
- **Epic:** `RDL-10` (Đóng gói Docker/Nginx/APK, Dữ liệu mẫu, Kiểm thử Đệm Tuần 9 & Bảo vệ ĐATN) | **Vai trò:** Developer / QA | **Phân hệ:** Tích hợp AI | **Phân loại H01:** Chuẩn H01 (Bắt buộc)
- **Ưu tiên:** Quan trọng | **Story Point:** 6 | **Tuần:** Tuần 9 | **Trạng thái:** Hoàn thành | **Phụ thuộc:** RDL-04-US-004, RDL-10-US-002
- **Quy tắc liên quan:** TR-09 | **Ánh xạ:** NFR-07; Mục 4.2.6
- **User Story:** Là Developer / QA (Sinh viên thực hiện), tôi muốn kiểm thử chuyên sâu AI Chatbot trên >= 10 ca lỗi IC/Mainboard để xác nhận 0 mã linh kiện bịa, cảnh báo đúng stock=0 và fallback hoạt động khi timeout > 5s.
- **Giá trị nghiệp vụ:** Chứng minh tính tin cậy và an toàn dữ liệu của mô-đun AI trước hội đồng.
- **Mô tả chi tiết:** Chạy bộ đánh giá >= 10 kịch bản lỗi IC/Pin/Màn hình/Sạc, test ép timeout > 5s kiểm tra fallback và đo latency < 5s.
- **Precondition:** AI Chatbot và dữ liệu PartCompatibility hoàn thiện.
- **Postcondition:** Đạt 0 lỗi hallucination part_code, latency < 5s, fallback thông suốt.
- **Ghi chú:** —

### `RDL-10-US-006` — Cập nhật ảnh chụp Chương 4 (Tuần 8–9), Viết Kết luận, Slide & Tập bảo vệ ĐATN
- **Epic:** `RDL-10` (Đóng gói Docker/Nginx/APK, Dữ liệu mẫu, Kiểm thử Đệm Tuần 9 & Bảo vệ ĐATN) | **Vai trò:** Developer / QA | **Phân hệ:** Backend API, Web Dashboard, Android App, Tích hợp AI | **Phân loại H01:** Chuẩn H01 (Bắt buộc)
- **Ưu tiên:** Bắt buộc | **Story Point:** 12 | **Tuần:** Tuần 10 | **Trạng thái:** Hoàn thành | **Phụ thuộc:** RDL-10-US-003, RDL-10-US-004, RDL-10-US-005
- **Quy tắc liên quan:** TR-10 | **Ánh xạ:** Chương 4, Kết luận, Mục 4.2–4.4
- **User Story:** Là Developer / QA (Sinh viên thực hiện), tôi muốn cập nhật ảnh chụp thực tế & bảng kết quả vào Chương 4 đúng mốc Tuần 8–9, viết hoàn chỉnh phần Kết luận/Hướng dẫn cài đặt, làm Slide và diễn tập Demo bảo vệ ở Tuần 10.
- **Giá trị nghiệp vụ:** Hoàn tất trọn vẹn hồ sơ đồ án tốt nghiệp đúng hạn 21/01/2027.
- **Mô tả chi tiết:** Chụp ảnh thực tế Swagger/CSDL/Web/QR/Android/AI (Tuần 8–9), cập nhật Bảng 4.5 & Mục 4.2–4.4, viết Chương 4 & Kết luận, soạn Slide bảo vệ, diễn tập Demo End-to-End.
- **Precondition:** Hệ thống đã chạy ổn định qua tuần kiểm thử đệm Tuần 9.
- **Postcondition:** Báo cáo ĐATN hoàn chỉnh, Slide rõ nét và buổi diễn tập Demo trôi chảy.
- **Ghi chú:** —
