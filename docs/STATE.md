# Project Progress State (`docs/STATE.md`)

> File bộ nhớ sống phục vụ bàn giao giữa các phiên làm việc của AI Agent. Đọc đầu phiên và cập nhật ngay sau khi hoàn thành mỗi Task ID.

## Current Phase
- **Active Sprint:** Tuần 4 — Tiếp nhận thiết bị (`BM-01`) & Kiểm định (`BM-02`) (cụm Android `AND-004..006` đang tạm dừng chờ review lại)
- **Project Snapshot:** `26/95` tasks hoàn thành (`26` trên `main` sau PR `#13`), `3` đang sửa lỗi & tạm dừng chờ review lại (`AND-004`, `AND-005`, `AND-006` trên `feat/and-004-006-foundation-auth`), `66` chưa thực hiện (`311 SP` tổng)
- **Last Completed Tasks:** Chuẩn hóa UI Copy thuần tiếng Việt & ẩn mã nội bộ (`chore/web-ui-copy-cleanup` cho `AGENTS.md`, `web-frontend/AGENTS.md`, `android-app/AGENTS.md`, `.agents/workflows/*` và dọn giao diện `WEB-004`/`WEB-005`); trước đó `WEB-006` (đã merge `main` qua PR `#13`)
- **Paused Branch Marker:** **`feat/and-004-006-foundation-auth`** (commit `4c2aec0`, ghi nhận qua PR `#8` từ `chore/mark-and-004-006-paused`) — chứa toàn bộ code `AND-004..006` và bản vá kết nối Wireless Debugging (`DEV_LAN_URL` auto-detect + failover `192.168.1.127:8000 <-> 127.0.0.1:8000`, `src/debug/res/xml/network_security_config.xml`, 9/9 JUnit pass). Khi xử lý các task Android liên quan (`AND-007+`) hoặc tiếp tục review sửa lỗi, bắt buộc **`git checkout feat/and-004-006-foundation-auth`** thay vì tách nhánh mới từ `main`.
- **Next Recommended Tasks:** `WEB-007` (Upload & xem trước 4 ảnh góc + cảnh báo PII `BM-01`), `WEB-008` (Danh sách & Chi tiết thiết bị), `BE-016`–`BE-017` (Dockerfile Backend + Seed linh kiện sớm), `AI-003`; nhánh Android (`AND-004..006`) tiếp tục review/merge trước khi làm `AND-007+` (nhánh backend cho `AND-007` đã sẵn sàng từ `BE-014`/`BE-015`)

## Decisions & Sync Notes
- **A1 (WBS & Word Errata):** Giữ nguyên file Word `.docx` gốc; mọi sai lệch giữa Báo cáo và thiết kế chuẩn được ghi trong `docs/Bảng Đối Soát & Chỉnh Sửa Đồng Bộ Báo Cáo ĐATN.md`.
- **A2 (Role & Thiết bị):** `SALESPERSON` thao tác tiếp nhận `BM-01` trên `web-frontend/` (hỗ trợ đầu đọc mã vạch USB + 4 ảnh góc); `android-app/` chuyên biệt 100% cho `TECHNICIAN`.
- **A3 (Luồng thay linh kiện & AI):** Thêm cột `inspection_details.suggested_part_id`; Android có bộ chọn linh kiện kho độc lập với AI; thêm `POST /api/v1/inspections/{record_id}/complete-refurbish` ghi `replacement_history.replaced_by` và tính lại điểm/hạng (`88 -> 92`) trước khi Admin `lock`.
- **A4 (CSDL & Quy tắc):** `BR-01` dùng Partial Unique Index cho `imei_1`/`imei_2` đang xử lý (`NOT IN ('RETURNED_TO_SELLER', 'SOLD')`); `BR-04` có đủ 3 Trigger PostgreSQL (`inspection_records`, `inspection_details`, `replacement_history`); tách 6 `BR-01..06` và 10 `TR-01..10`; tách `GET /qr-label` (chỉ đọc) với `POST /mark-ready`.
- **A5 (Kế hoạch 10 tuần):** Feature Freeze cuối Tuần 8 (`Nên có` gồm User CRUD, Dashboard KPI, CRUD Model/Criteria/AuditLog, In-app Notifications dời sang Tuần 8); Tuần 9 là tuần đệm kiểm thử & chụp ảnh Chương 4; Tuần 10 đóng gói, báo cáo, slide & tập bảo vệ.
- **Môi trường hiện tại:**
  - Cấu trúc thực tế Monorepo: `backend/`, `web-frontend/`, `android-app/` (`docker-compose.yml` dùng service `db` với `postgres:15-alpine`, container `refurbished_postgres` đang chạy cổng `5432`).
  - `backend/` chuẩn hóa `pyproject.toml`, `core/config.py` (`pydantic-settings` đọc `backend/.env`), `core/logging.py`, `core/exceptions.py`, `db/base.py`, `db/session.py`, `schemas/common.py` (`ApiResponse[T]`, `ErrorResponse`), `api/v1/router.py` (`/api/v1/health`).
  - `backend/app/models/` đã có đủ 14 ORM Models (`ALL_MODELS`) + 9 `StrEnum` khớp `docs/specs/02-database-schema.sql` (dùng `passive_deletes="all"` bảo toàn `ON DELETE RESTRICT`, test PostgreSQL chạy trong schema cô lập để giữ `public` sạch cho `BE-009`); cột `client_offline_id` (`TR-03`) dự kiến bổ sung qua migration khi triển khai `BE-020`.
  - `backend/alembic/` (`alembic.ini`, `env.py`, revision `0001_initial_schema.py`) đã được cấu hình và chạy `make db-migrate` (`0001 (head)`) tạo đủ 14 bảng + `alembic_version`, 11 indexes và 3 triggers `BR-04` trên `device_lifecycle_db`.
  - `backend/app/db/seed.py` & `backend/app/core/security.py`: nạp idempotent 25 tiêu chí `CK01–CK25` từ `docs/specs/05-checklist-bm02.json` (`CK25 is_critical=true`), 3 tài khoản mẫu (`admin`/`Admin@123`, `salesperson`/`Sales@123`, `technician`/`Tech@123` băm `bcrypt`) và 3 dòng máy ban đầu (`iPhone 14 Pro`, `Galaxy S23 Ultra`, `iPad Air 5 Wi-Fi + 5G`) qua `make db-seed`.
  - Xác thực & RBAC (`BE-011`): `core/security.py` (JWT `create_access_token`/`decode_access_token`), `repositories/user_repository.py`, `services/auth_service.py` (kiểm tra `is_active` & `client_platform` WEB/ANDROID), `api/deps.py` (`BearerAuth` + `get_current_user` + `require_roles`), `api/v1/auth.py` (`/api/v1/auth/login`, `/api/v1/auth/me`).
  - Tiếp nhận thiết bị `BM-01` (`BE-012`): `schemas/device.py` (`DeviceReceiveRequest` hỗ trợ `seller` inline hoặc `seller_id`, validate regex `^[0-9]{15}$`, cắt Enter máy quét USB, chống trùng `imei_1 == imei_2`), `repositories/device_repository.py`, `services/device_service.py` (chặn IMEI đang xử lý trên cả `imei_1`/`imei_2` với HTTP `409`, cho phép thu lại máy `SOLD`/`RETURNED_TO_SELLER`, sinh `REC-YYYYMMDD-XXXX` an toàn cạnh tranh, masking SĐT/CCCD người bán trong response & ghi `audit_logs`), `api/v1/devices.py` (`POST /api/v1/devices/receive` cho `SALESPERSON`, `ADMIN`).
  - Lưu trữ ảnh & Cổng 4 ảnh góc `TR-01` (`BE-013`): `services/image_storage.py` (`ImageStorageService` kiểm tra chữ ký JPEG/PNG/WEBP, giới hạn 10MB, chống path traversal vào `UPLOAD_DIR`), `main.py` (mount tĩnh `/uploads`), `POST /api/v1/devices/{device_id}/images` (`SALESPERSON`, `TECHNICIAN`) và `DeviceRepository.list_inspection_queue_devices` / `DeviceService.ensure_four_angle_images_complete` chặn thiết bị thiếu đủ 4 góc `FRONT`/`BACK`/`LEFT_EDGE`/`RIGHT_EDGE` khỏi hàng đợi `PENDING_INSPECTION` (HTTP `400`).
  - Tra cứu thiết bị, Masking PII & Timeline (`BE-014`): `services/privacy.py` (`mask_sensitive_tail`, `build_masked_customer`, `sanitize_audit_metadata`), `services/lifecycle_timeline_service.py` (`LifecycleTimelineService` tổng hợp sự kiện theo thời gian từ `devices`, `inspection_records`, `replacement_history`, `sales_invoices`, `warranty_tickets` & `audit_logs`), `GET /api/v1/devices` (phân trang, lọc 9 trạng thái, `ready_for_inspection_queue` `TR-01`, tìm IMEI/Serial/REC) và `GET /api/v1/devices/{device_id}` (All Auth Roles, 4 ảnh góc & masking PII người bán/mua).
  - Khóa nhận máy kiểm định & Danh mục BM-02 (`BE-015`): `CriteriaRepository`/`CriteriaService`, `GET /api/v1/criteria` (trả 25 tiêu chí `CK01–CK25` theo `display_order`, hỗ trợ lọc `group_name`/`is_critical`) và `POST /api/v1/devices/{device_id}/start-inspection` (`TECHNICIAN`-only, khóa hàng `SELECT ... FOR UPDATE` chuyển nguyên tử `PENDING_INSPECTION -> INSPECTING`, kiểm tra đủ 4 ảnh góc `TR-01` & chặn 2 thợ nhận trùng HTTP `409` `TR-02`).
  - `web-frontend/` (`WEB-004`, `WEB-005`, `WEB-006`): `web-frontend/.env.example` & `.env`, `src/api/client.js` (Axios Bearer + unwrap 4-field Envelope + `401/403/409` handler), `src/api/devicesApi.js`, `src/constants/deviceMeta.js`, `src/context/AuthContext.jsx`, `src/components/auth/RouteGuards.jsx`, `src/layouts/EnterpriseLayout.jsx` (Sidebar Desktop + Drawer Mobile, ẩn menu trái quyền `SALESPERSON`), `src/pages/LoginPage.jsx` (`client_platform: 'WEB'`), `src/pages/IntakePage.jsx` (`/admin/intake` hỗ trợ quét IMEI USB Enter -> auto-focus, chọn dòng máy qua `GET /api/v1/device-models`, màu sắc thuần Việt, chọn khách mới/khách từng bán ẩn UUID `seller_id`, xử lý lỗi nghiệp vụ, xác nhận `REC-...` & danh sách gần đây sạch mã nội bộ), `src/pages/PublicTracePage.jsx` (`/trace/:qrCode` Mobile-First tách biệt 0 auth).
  - Bổ sung sớm endpoint đọc danh mục dòng máy `GET /api/v1/device-models` (`All Auth Roles`, lọc `device_type`/`search`) phục vụ dropdown chọn model trên Form `BM-01` (`WEB-006`) trước cụm CRUD Tuần 8 (`BE-032`).
  - `docs/specs/openapi.json` đã cập nhật từ `backend/app/main.py` (`11` paths gồm `/`, `/api/v1/health`, `/api/v1/auth/login`, `/api/v1/auth/me`, `/api/v1/criteria`, `/api/v1/device-models`, `/api/v1/devices`, `/api/v1/devices/{device_id}`, `/api/v1/devices/receive`, `/api/v1/devices/{device_id}/images`, `/api/v1/devices/{device_id}/start-inspection` kèm `BearerAuth` securityScheme).

## Paused / Pending Re-review (Android Tuần 3 — giữ code tại nhánh riêng)
| Task ID | Branch | Story ID | Status | Dependency / Notes |
| :--- | :--- | :--- | :--- | :--- |
| `AND-004` | `feat/and-004-006-foundation-auth` | `RDL-01-US-004` | `PAUSED / CHỜ REVIEW LẠI` | Phụ thuộc `AND-003` — Đã cấu hình CameraX, ML Kit, Room (`ksp 2.3.6`), Retrofit, Coil, DataStore & `DEV_LAN_URL` auto-detect |
| `AND-005` | `feat/and-004-006-foundation-auth` | `RDL-01-US-004` | `PAUSED / CHỜ REVIEW LẠI` | Phụ thuộc `AND-004` — Retrofit, `AuthInterceptor`, Envelope DTO, `src/debug` `network_security_config.xml`, failover Wi-Fi LAN <-> `adb reverse` (9/9 JUnit pass) |
| `AND-006` | `feat/and-004-006-foundation-auth` | `RDL-01-US-005` | `PAUSED / CHỜ REVIEW LẠI` | Phụ thuộc `BE-011`, `AND-005` — Login `TECHNICIAN`-only, DataStore JWT, nút `Kiểm tra kết nối`; đã sửa lỗi Wireless Debugging trên Xiaomi `24069RA21C`, chờ review lại khi tiếp tục nhánh |

## Active Week 4 Queue
| Task ID | Sheet | Story ID | Status | Dependency / Notes |
| :--- | :--- | :--- | :--- | :--- |
| `BE-016` | Backend | `RDL-01-US-002` | `TODO` | Phụ thuộc `BE-006` — Dockerfile FastAPI Backend & cập nhật `docker-compose.yml` (`app-network`) |
| `BE-017` | Backend | `RDL-06-US-001` | `TODO` | Phụ thuộc `BE-010` — Seed sớm 5 dòng máy, ~20 linh kiện kèm đơn giá & `PartCompatibility` |
| `WEB-007` | Web | `RDL-02-US-002` | `TODO` | Phụ thuộc `BE-013`, `WEB-006` — Upload & xem trước bắt buộc 4 ảnh góc + cảnh báo PII (`BM-01`) |
| `WEB-008` | Web | `RDL-02-US-003` | `TODO` | Phụ thuộc `BE-014`, `WEB-005` — Danh sách thiết bị (9 trạng thái) & Chi tiết (Timeline + Masking PII) |
| `WEB-009` | Web | `RDL-01-US-002` | `TODO` | Phụ thuộc `WEB-004` — Dockerfile multi-stage `vite build` phục vụ SPA qua Nginx (`try_files` cho `/trace/*`) |
| `AND-007` | Android | `RDL-03-US-001` | `TODO` | Phụ thuộc `BE-015`, `AND-006` (cần quay lại `feat/and-004-006-foundation-auth` review & merge trước) — Hàng đợi `PENDING_INSPECTION` |
| `AND-008` | Android | `RDL-03-US-001` | `TODO` | Phụ thuộc `AND-004`, `AND-007` — CameraX + ML Kit Barcode Scanning giải mã IMEI/QR (< 1s) |
| `AND-009` | Android | `RDL-03-US-001` | `TODO` | Phụ thuộc `AND-008` — Chế độ OCR (ML Kit Text Recognition) đọc chuỗi 15 số IMEI (< 1s) |
| `AI-003` | AI | `RDL-04-US-001` | `TODO` | Phụ thuộc `AI-002`, `BE-017` — Thử nghiệm Spike LLM Function Calling (đo latency, quota & fallback) |

## Completed Task Log
| Task ID | Story ID | Status | Test Result | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `BE-001` | `RDL-01-US-001` | `DONE` | N/A (Docs) | Hoàn thành BPMN 5 làn, 14 lớp & ERD 3NF trong Báo cáo |
| `BE-002` | `RDL-01-US-001` | `DONE` | N/A (Design) | Hoàn thành DDL 14 bảng nền; đã đồng bộ bổ sung tại `docs/specs/02-database-schema.sql` |
| `BE-003` | `RDL-01-US-002` | `DONE` | N/A (Design) | Hoàn thành Bảng 3.7 & Bảng 3.8; đồng bộ mở rộng tại `docs/specs/03-api-contract.md` |
| `BE-004` | `RDL-01-US-002` | `DONE` | Verified import | Khởi tạo `backend/app/main.py` & `backend/requirements.txt` |
| `BE-005` | `RDL-01-US-001` | `DONE` | Config present | Khởi tạo service `db` trong `docker-compose.yml` |
| `BE-006` | `RDL-01-US-002` | `DONE` | 11 passed (`pytest`), `ruff` clean | Chuẩn hóa phân tầng `api/v1`, `core`, `db`, `models`, `schemas`, `repositories`, `services`, `pyproject.toml` & kết nối PostgreSQL |
| `BE-007` | `RDL-01-US-002` | `DONE` | 11 passed (`pytest` `TC-01`/`TC-02`) | JSON Envelope 4 trường (`ApiResponse`/`ErrorResponse`) + Global Exception Handler Bảng 3.7 (`400, 401, 403, 404, 409, 422, 503` + `500`) |
| `BE-008` | `RDL-01-US-001` | `DONE` | 14 passed (`pytest`), `ruff` clean | Đủ 14 ORM Models + 9 `StrEnum` khớp `02-database-schema.sql`, `suggested_part_id`, Partial Unique IMEI, `ON DELETE RESTRICT` & test PostgreSQL schema cô lập |
| `BE-009` | `RDL-01-US-001` | `DONE` | 17 passed (`pytest` `TC-01`..`TC-03`), `ruff` clean, `alembic check` clean | Alembic revision `0001` (`upgrade/downgrade`), 14 bảng trên `device_lifecycle_db`, Partial IMEI, 11 Indexes & 3 Triggers khóa bất biến `BR-04` |
| `BE-010` | `RDL-01-US-001` | `DONE` | 19 passed (`pytest`), `ruff` clean, `make db-seed` idempotent | Nạp 25 tiêu chí `BM-02` (`CK25 critical`), 3 users (`admin`/`salesperson`/`technician` bcrypt) & 3 device models qua `app/db/seed.py` |
| `BE-011` | `RDL-01-US-005` | `DONE` | 25 passed (`pytest` `TC-01`..`TC-03`), `ruff` clean | JWT `HS256`, `POST /auth/login`, `GET /auth/me`, `require_roles` RBAC, chặn nền tảng Web/Android (`403`), token thiếu/hết hạn (`401`) |
| `BE-012` | `RDL-02-US-001` | `DONE` | 42 passed (`pytest` `TC-01`..`TC-03`), `ruff` clean | `DeviceRepository`, `DeviceService`, `POST /api/v1/devices/receive` (`BR-01` Partial IMEI, regex 15 số, `REC-YYYYMMDD-XXXX`, masking SĐT/CCCD, `AuditLog`) |
| `BE-013` | `RDL-02-US-002` | `DONE` | 46 passed (`pytest` `TC-01`/`TC-02`), `ruff` clean | `ImageStorageService` (`UPLOAD_DIR`, mount `/uploads`), `POST /api/v1/devices/{id}/images` & cổng đủ 4 ảnh góc `TR-01` |
| `BE-014` | `RDL-02-US-003` | `DONE` | 49 passed (`pytest` `TC-01`/`TC-02`), `ruff` clean | `LifecycleTimelineService`, masking SĐT/CCCD (`privacy.py`), `GET /api/v1/devices` & `GET /api/v1/devices/{device_id}` |
| `BE-015` | `RDL-03-US-001` | `DONE` | 53 passed (`pytest` `TC-01`/`TC-02`), `ruff` clean | `GET /api/v1/criteria` (25 mục `CK01–CK25`), `POST /api/v1/devices/{device_id}/start-inspection` (`SELECT ... FOR UPDATE`, HTTP `409` chống trùng thợ) |
| `WEB-001` | `RDL-07-US-002` | `DONE` | N/A (Survey) | Khảo sát `n = 54` (`Bảng 2.1b`, `Hình PL1.1–PL1.9`) |
| `WEB-002` | `RDL-01-US-003` | `DONE` | N/A (Mockup) | Mockup Web Dashboard (`Hình 3.8–3.11`) & QR (`Hình 3.14`) |
| `WEB-003` | `RDL-01-US-003` | `DONE` | Build pending | Khởi tạo `web-frontend` (`React 19 + Vite + AntD 6 + Axios + Router`) |
| `WEB-004` | `RDL-01-US-003` | `DONE` | `eslint` clean, `vite build` pass, Playwright 6 viewports | Axios JWT Interceptor + JSON Envelope + AntD Enterprise Layout + tách `/trace/:qrCode` Mobile-First (`TC-01`/`TC-02`) |
| `WEB-005` | `RDL-01-US-005` | `DONE` | Playwright E2E pass (`TC-01`/`TC-02`), zero console errors | Trang Login + Route Guard chỉ cho `ADMIN`/`SALESPERSON`, chặn `TECHNICIAN` (`403`) và ẩn menu không thuộc vai trò |
| `WEB-006` | `RDL-02-US-001` | `DONE` | `eslint` clean, `vite build` pass, Playwright `TC-01`..`TC-03` + 24 checks `1440..360px` + `55 passed` (`pytest`) | Form `BM-01` (`/admin/intake`) quét USB IMEI `Enter` chuyển focus, chọn `device_models` qua `GET /api/v1/device-models`, seller mới/`seller_id`, xử lý `409`/`422`, xác nhận `REC-...` + masking PII |
| `AND-001` | `RDL-03-US-002` | `DONE` | N/A (Design) | Chuẩn hóa 25 hạng mục `BM-02` (`CK01–CK25`) |
| `AND-002` | `RDL-03-US-001` | `DONE` | N/A (Mockup) | Mockup Android Material 3 (`Hình 3.12–3.13`) |
| `AND-003` | `RDL-01-US-004` | `DONE` | Scaffold ready | Khởi tạo `android-app` (`com.hienvla05.deviceinspection`, Compose, `minSdk=26`) |
| `AI-001` | `RDL-04-US-001` | `DONE` | N/A (Research) | Phân tích điểm nghẽn `KS04` & kiến trúc Function Calling |
| `AI-002` | `RDL-04-US-001` | `DONE` | N/A (Design) | Đặc tả System Prompt, `search_compatible_spare_parts` & Fallback 5s |
