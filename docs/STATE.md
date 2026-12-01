# Project Progress State (`docs/STATE.md`)

> File bộ nhớ sống phục vụ bàn giao giữa các phiên làm việc của AI Agent. Đọc đầu phiên và cập nhật ngay sau khi hoàn thành mỗi Task ID.

## Current Phase
- **Active Sprint:** Tuần 3 (26/11/2026 – 02/12/2026) — Backend Foundation, Schema 14 bảng & Khung Web/Android
- **Project Snapshot:** `19/95` tasks hoàn thành (`13/95` trên WBS Excel trước khi cập nhật sheet Tuần 3), `0` đang làm dở, `76` chưa thực hiện (`311 SP` tổng)
- **Last Completed Tasks:** `BE-011` (JWT Access Token `HS256`, `POST /api/v1/auth/login`, `GET /api/v1/auth/me`, `get_current_user` & `require_roles` RBAC, hoàn tất trọn bộ Backend Tuần 3)
- **Next Recommended Tasks:** `WEB-004` (Axios Interceptor & Layout Enterprise) -> `WEB-005` (Web Login & Route Guard) -> `AND-004` / `AND-005` / `AND-006` (Android Framework, Auth & Login)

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
  - `docs/specs/openapi.json` đã cập nhật từ `backend/app/main.py` (`4` paths gồm `/`, `/api/v1/health`, `/api/v1/auth/login`, `/api/v1/auth/me` kèm `BearerAuth` securityScheme).

## Active Week 3 Queue
| Task ID | Sheet | Story ID | Status | Dependency / Notes |
| :--- | :--- | :--- | :--- | :--- |
| `WEB-004` | Web | `RDL-01-US-003` | `TODO` | Phụ thuộc `WEB-003` — Axios Interceptor, Layout Enterprise, tách `/trace/:qrCode` |
| `WEB-005` | Web | `RDL-01-US-005` | `TODO` | Phụ thuộc `BE-011`, `WEB-004` — Login & Route Guard (`ADMIN` / `SALESPERSON` only) |
| `AND-004` | Android | `RDL-01-US-004` | `TODO` | Phụ thuộc `AND-003` — Dependencies CameraX, ML Kit, Room, Retrofit, Navigation |
| `AND-005` | Android | `RDL-01-US-004` | `TODO` | Phụ thuộc `AND-004` — Retrofit Client, Auth Interceptor, JSON Envelope DTO |
| `AND-006` | Android | `RDL-01-US-005` | `TODO` | Phụ thuộc `BE-011`, `AND-005` — Login (`TECHNICIAN` only) & DataStore JWT |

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
| `WEB-001` | `RDL-07-US-002` | `DONE` | N/A (Survey) | Khảo sát `n = 54` (`Bảng 2.1b`, `Hình PL1.1–PL1.9`) |
| `WEB-002` | `RDL-01-US-003` | `DONE` | N/A (Mockup) | Mockup Web Dashboard (`Hình 3.8–3.11`) & QR (`Hình 3.14`) |
| `WEB-003` | `RDL-01-US-003` | `DONE` | Build pending | Khởi tạo `web-frontend` (`React 19 + Vite + AntD 6 + Axios + Router`) |
| `AND-001` | `RDL-03-US-002` | `DONE` | N/A (Design) | Chuẩn hóa 25 hạng mục `BM-02` (`CK01–CK25`) |
| `AND-002` | `RDL-03-US-001` | `DONE` | N/A (Mockup) | Mockup Android Material 3 (`Hình 3.12–3.13`) |
| `AND-003` | `RDL-01-US-004` | `DONE` | Scaffold ready | Khởi tạo `android-app` (`com.hienvla05.deviceinspection`, Compose, `minSdk=26`) |
| `AI-001` | `RDL-04-US-001` | `DONE` | N/A (Research) | Phân tích điểm nghẽn `KS04` & kiến trúc Function Calling |
| `AI-002` | `RDL-04-US-001` | `DONE` | N/A (Design) | Đặc tả System Prompt, `search_compatible_spare_parts` & Fallback 5s |
