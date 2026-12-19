---
name: review-guardrails
description: >-
  Checklist tự soát an toàn, phạm vi H01, bảo mật PII, bảo mật Production AWS EC2, tính toàn vẹn CSDL, luồng trạng thái, độ bền Offline Android, chuẩn UI Copy tiếng Việt và đồng bộ OpenAPI/WBS trước khi đánh dấu bất kỳ Task ID / Stage nào là DONE hoặc mở Pull Request.
---

# Checklist Tự soát An toàn & Guardrails (`review-guardrails`)

Chạy checklist này trước khi đánh dấu bất kỳ Task ID (`IMP-00..27`, `BE/WEB/AND/AI-xxx`) hay `Stage` nào là `Hoàn thành` trong file WBS `.xlsx` và `docs/STATE.md`.

## Checklist Rà soát

- [ ] **Phạm vi `H01`, Chống lan man & Bí mật môi trường:**
  - Chỉ thay đổi các file thuộc đúng Task/Stage được giao; **KHÔNG** mở rộng thêm tính năng Nhóm C ngoài đề cương `H01` (Microservices/K8s, Redis, đa chi nhánh, VNPay thật, tự train CV, Zalo OA/SMS).
  - Chỉ chỉnh sửa `docs/Báo Cáo ĐATN...docx` tại task đồng bộ báo cáo (`IMP-26`) hoặc khi người dùng yêu cầu, tuân thủ `docs/QUY_CHUAN_BAO_CAO_CHUAN.md` (`60–80` trang lõi, `< 100` tổng, `0%` in đậm thân bài/ô dữ liệu bảng, `0` lỗi XML & Word COM); không để mã WBS/jargon nội bộ (`Biến thể 1B`, `BE-0xx`, `WEB-0xx`, `AND-0xx`, `AI-0xx`, `IMP-xx`, `RDL-*`) lọt vào Báo cáo `.docx`, Slide `.pptx` hoặc UI.
  - Xác nhận qua `git check-ignore -v <file>` rằng mọi `.env*` (trừ `!.env*.example`), `android-app/local.properties`, `keystore.properties`, `*.jks`, `*.p12`, `*.pem`, `*.key` đã bị chặn; `git status` không dính bí mật hay file sao lưu tạm `docs/báo cáo cũ.docx`.
- [ ] **An toàn Production & AWS EC2 (`IMP-05..07`, `IMP-16..18`):**
  - `docker-compose.prod.yml` không ghi đè `.env.prod` bằng giá trị mẫu yếu/`localhost`; chạy thống nhất với `--env-file .env.prod`.
  - `backend/app/core/config.py` fail-fast khi `APP_ENV=production` còn secret mặc định/`< 32` ký tự hoặc `localhost` (trừ `ALLOW_LOCALHOST_PROD=true`); `ENABLE_API_DOCS` mặc định `false` ở `production`.
  - `backend/app/db/seed.py` tuyệt đối không ghi đè mật khẩu tài khoản đã tồn tại (trừ cờ tường minh `--reset-passwords` ở dev).
  - Nginx dùng `envsubst` gắn `${DOMAIN_NAME}`, mount `/var/www/certbot` cho ACME HTTP-01 và dùng symlink chứng chỉ để `nginx -s reload` gia hạn ngay.
- [ ] **Bảo vệ PII & Ẩn giá vốn (`BR-06`, `NFR-03`):**
  - Endpoint `GET /api/v1/public/trace/{qr_code}` dùng Schema độc lập và sạch tuyệt đối cả 6 trường `seller_id`, `buyer_id`, `full_name`, `phone_number`, `cccd_number`, `address`.
  - Web Dashboard nội bộ che bớt (masking) CCCD và SĐT cả người bán lẫn người mua; Backend & Android ẩn `unit_cost_snapshot` đối với `TECHNICIAN`.
- [ ] **Toàn vẹn CSDL, Bất biến & Đồng thời (`BR-01`, `BR-04`, `BR-05`):**
  - Giữ đúng 14 bảng 3NF (`PostgreSQL 15`), `inspection_records` có `client_offline_id` (Partial Unique Index), `inspection_details` có `suggested_part_id` tham chiếu `spare_parts(part_id)`.
  - `devices` dùng Partial Unique Index cho `imei_1` / `imei_2` (`WHERE status NOT IN ('RETURNED_TO_SELLER', 'SOLD')`).
  - Đủ 3 Trigger chặn sửa/xóa sau khi khóa trên `inspection_records`, `inspection_details`, và `replacement_history`.
  - Xuất kho và cập nhật trạng thái nhạy cảm dùng `SELECT ... FOR UPDATE` kèm `.execution_options(populate_existing=True)` (khóa nhiều `spare_parts` theo thứ tự `part_id ASC`) trong 1 ACID transaction; mọi khóa ngoại vòng đời dùng `ON DELETE RESTRICT`.
- [ ] **Luồng trạng thái & Phân quyền (`BR-02`, `TR-01..06`, `IMP-08`, `IMP-14`):**
  - `SALESPERSON` & `ADMIN` thao tác `BM-01` và tải ảnh trên Web (`POST /devices/{id}/images` cho phép `SALESPERSON`, `TECHNICIAN`, `ADMIN`); Android App khóa chặt chỉ cho `TECHNICIAN`.
  - Android nhận máy qua `POST /start-inspection` (`INSPECTING`), Admin có `POST /release-inspection` nhả máy kẹt chưa nộp phiếu; bảo hành chặn `409` chuyển `REPAIRING` khi `technician_id IS NULL`.
  - Máy `REFURBISHING` bắt buộc qua `POST /complete-refurbish` (ghi `replaced_by`, tính lại điểm/hạng — ví dụ `88 -> 96` giữ Hạng B) trước khi Admin `POST /lock`; nhánh 0 linh kiện cho phép `WAITING_APPROVAL -> LOCKED`.
  - `GET /qr-label` TUYỆT ĐỐI chỉ đọc (cho phép `SALESPERSON`, `ADMIN` và chỉ đọc `TECHNICIAN` với `can_mark_ready=false` phục vụ in tem kiểm định Android theo `H01` Mục 7a); chuyển `LOCKED -> READY_FOR_SALE` chỉ xảy ra tại `POST /mark-ready` (`SALESPERSON`/`ADMIN`, chặn `TECHNICIAN` `403`).
- [ ] **Độ bền Android & Web Production Bundle (`IMP-09..15`):**
  - `InspectionSyncWorker` đồng bộ toàn bộ hàng đợi bản nháp `PENDING` (`targetDeviceId = null`, không bỏ rơi máy trước); ảnh lỗi chờ sync lưu trong `filesDir/pending_defect_photos` (không dùng `cacheDir`).
  - Android Release APK chặn URL `http://` hoặc `10.0.2.2` (trừ `-PallowLocalRelease=true`), `OkHttp connectTimeout >= 12s`, `0` quyền Storage.
  - Web `QrLabelModal` sao chép đúng `public_trace_url` từ Backend; `printQrStickers.js` đợi `afterprint`; `web-frontend/dist/assets/*.js` có `0` chuỗi `localhost:5173` và `0` dữ liệu `DevFixtures`.
- [ ] **AI Reliability (`NFR-07`, `TR-09`):**
  - Timeout LLM cứng `<= 5.0s` (production), API Key chỉ đọc từ `.env`, luôn có nhánh fallback truy vấn trực tiếp `part_compatibilities` và hậu kiểm chống bịa mã linh kiện.
- [ ] **UI/UX QA (task `web-frontend/`, `android-app/`):** Đã kiểm tra `break-ui`, `impeccable` (`audit`/`polish`/`clarify`), Playwright đa kích thước (`1440px`–`360px`) với Web, và xác nhận **UI Copy thuần tiếng Việt tự nhiên, súc tích, sạch mã nội bộ & Single-Occurrence UI**.
- [ ] **Đồng bộ Hợp đồng, WBS & Báo cáo Reviewer:**
  - Nếu đổi API Backend hoặc WBS `.xlsx`: đã chạy `make export-openapi`, `make sync-wbs`, `make validate-specs`.
  - Đã chạy lệnh kiểm chứng thực tế (`make test-be` / `make test-web` / `make test-android`) sau lần sửa cuối, cập nhật trạng thái trong `WBS Cải Tiến...xlsx` + `docs/STATE.md` và viết báo cáo/PR súc tích theo khung chuẩn.
