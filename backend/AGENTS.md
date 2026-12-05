# backend/AGENTS.md — FastAPI, PostgreSQL & AI Assistant Rules

Đọc cùng [AGENTS.md](../AGENTS.md). Mọi thay đổi trong `backend/` phải tuân thủ quy ước dưới đây.

## 1. Môi trường, Thư viện & Tiền kiểm local
- Python virtual environment: `backend/venv/Scripts/python.exe` (Windows) hoặc `backend/venv/bin/python` (POSIX).
- Phụ thuộc tách làm 2 file: `backend/requirements.txt` (runtime: FastAPI `0.165.0`, Uvicorn `0.54.0`, SQLAlchemy `2.1.9`, Alembic `1.20.1`, Pydantic `2.14.4`, `pydantic-settings`, `psycopg2-binary`, `python-multipart`, `python-jose`, `bcrypt`, `passlib`, `openai` + Gemini REST keep-alive) và `backend/requirements-dev.txt` (kế thừa `-r requirements.txt` + `pytest`, `pytest-asyncio`, `httpx`, `ruff`). Nếu thêm gói mới qua `backend/venv`, cập nhật phiên bản chốt vào đúng file (`requirements.txt` cho runtime, thêm `asyncpg` nếu dùng async engine; `requirements-dev.txt` cho dev/test). **Tuyệt đối không chạy `uv`** trong `backend/` để tránh sinh thêm `.venv` và `uv.lock` lệch khỏi `backend/venv`.
- Tiền kiểm PostgreSQL & `.env`: kiểm tra `docker info` / `docker compose ps` (`make up-db` khởi động service `db` `postgres:15-alpine`, db `device_lifecycle_db`, port `5432`); đảm bảo `backend/.env` tồn tại (tạo từ `backend/.env.example`) và bị `.gitignore` chặn (`git check-ignore -v backend/.env`).

## 2. Kiến trúc 3 tầng bắt buộc
Không viết truy vấn SQL hoặc logic nghiệp vụ trong Router:
- `app/api/v1/`: Chỉ nhận request, validate Pydantic schema (`app/schemas/`), kiểm tra JWT + `require_roles(...)` (`ADMIN`, `TECHNICIAN`, `SALESPERSON`), gọi `services/` và đóng gói JSON Envelope 4 trường `{success, code, message, data}` (hoặc `errors`).
- `app/services/`: Xử lý State Machine 9 trạng thái (`BR-02`), công thức chấm điểm/xếp hạng/định giá (`BR-03`), quy trình Cổng 1–2–3, `complete-refurbish` (`TR-05`), tạo token QR 64 ký tự `secrets.token_hex(32)` (`BR-06`), và điều phối LLM + Fallback (`AIAssistantService`, `TR-09`).
- `app/repositories/`: Chỉ thực hiện truy vấn SQLAlchemy tới `app/models/`, giữ nguyên giao dịch ACID và `SELECT ... FOR UPDATE` (`BR-05`). **Bắt buộc gắn `.execution_options(populate_existing=True)` cho mọi truy vấn `with_for_update(...)`** (và khóa danh sách `SparePart` theo thứ tự `part_id ASC`) để SQLAlchemy luôn nạp lại dữ liệu mới nhất sau khi giành khóa dòng dưới mức cô lập `READ COMMITTED`, tránh đọc nhầm cache cũ trong Identity Map và chống deadlock PostgreSQL.
- `app/core/`: Cấu hình `pydantic-settings` đọc `.env`, bảo mật JWT/bcrypt, Global Exception Handler khớp mã HTTP Bảng 3.7 (`200, 201, 400, 401, 403, 404, 409, 422, 503`).

## 3. Ràng buộc dữ liệu & Luồng API bắt buộc
1. **14 bảng chuẩn (`docs/specs/02-database-schema.sql`):** Bắt buộc có cột `suggested_part_id` trên `inspection_details`, Partial Unique Index `uq_devices_active_imei1`/`2` (`WHERE status NOT IN ('RETURNED_TO_SELLER', 'SOLD')`), `ON DELETE RESTRICT` trên mọi khóa ngoại vòng đời, và đủ **3 Trigger bất biến** (`inspection_records`, `inspection_details`, `replacement_history`).
2. **Tiếp nhận đủ 4 ảnh (`TR-01`):** Thiết bị chỉ vào hàng đợi `PENDING_INSPECTION` hợp lệ khi có đủ `FRONT`, `BACK`, `LEFT_EDGE`, `RIGHT_EDGE`.
3. **Nhận máy & Kiểm định (`TR-02`, `TR-03`):** `POST /api/v1/devices/{device_id}/start-inspection` chuyển nguyên tử `PENDING_INSPECTION -> INSPECTING` (trả `409` nếu đã có thợ nhận). `POST /api/v1/inspections` bắt buộc đủ 25/25 tiêu chí `CK01–CK25` và idempotent theo `client_offline_id`.
4. **Thay linh kiện & Khóa (`TR-05`):** Cổng 3 `approve-parts` trừ kho và tạo `replacement_history` với `replaced_by = NULL`. Khi ở `REFURBISHING`, chỉ sau `POST /api/v1/inspections/{record_id}/complete-refurbish` (ghi `replaced_by`, hoàn điểm mục thay đạt chuẩn và tính lại `OverallScore/Grade`) mới cho phép `POST /lock` (`WAITING_APPROVAL -> LOCKED` vẫn đi thẳng nếu 0 linh kiện cần thay).
5. **Tem QR & Bảo vệ PII (`TR-06`, `BR-06`):** `GET /api/v1/devices/{device_id}/qr-label` TUYỆT ĐỐI chỉ đọc (không đổi trạng thái). Chuyển `LOCKED -> READY_FOR_SALE` thực hiện riêng qua `POST /api/v1/devices/{device_id}/mark-ready`. Public endpoint `GET /api/v1/public/trace/{qr_code}` dùng Response DTO tách biệt hoàn toàn với dữ liệu `Customer` PII.
6. **AI Chatbot (`docs/specs/04-ai-chatbot-spec.md` & `04b-ai-spike-report.md`):** Provider phát triển mặc định là Google Gemini `gemini-3.5-flash-lite` (`GEMINI_API_KEY`, `thinkingLevel: "minimal"`, HTTP keep-alive, ép tool mode `ANY -> NONE`, `maxOutputTokens: 260`; vẫn hỗ trợ chuyển đổi `OPENAI_API_KEY` qua `.env`). Timeout LLM cứng `5.0s`; khi timeout/lỗi quay về truy vấn trực tiếp `part_compatibilities` theo `idx_part_compat_model` và gắn thông báo dự phòng chuẩn.

## 4. Quy tắc kiểm chứng
- Mỗi Business Rule (`BR-01..06`, `TR-01..10`) phải có `pytest` tương ứng (kèm `scoring_test_vectors.json` dùng chung với Android Kotlin).
- Mọi thay đổi router hoặc Pydantic schema đều phải chạy `make export-openapi && make validate-specs` ngay sau khi hoàn tất.
