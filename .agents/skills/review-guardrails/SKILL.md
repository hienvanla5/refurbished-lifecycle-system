---
name: review-guardrails
description: >-
  Checklist tự soát an toàn, bảo mật PII, tính toàn vẹn CSDL, luồng trạng thái, chuẩn UI Copy tiếng Việt và đồng bộ OpenAPI trước khi đánh dấu bất kỳ Task ID nào là DONE hoặc mở Pull Request.
---

# Checklist Tự soát An toàn & Guardrails (`review-guardrails`)

Chạy checklist này trước khi đánh dấu bất kỳ Task ID nào là `DONE` trong `docs/STATE.md`.

## Checklist Rà soát

- [ ] **Phạm vi Task & Bí mật môi trường:**
  - Chỉ thay đổi các file thuộc đúng Task ID được giao; không sửa tay file Word `.docx` (mọi sai lệch cần ghi chú vào `docs/Bảng Đối Soát & Chỉnh Sửa Đồng Bộ Báo Cáo ĐATN.md` nếu phát sinh mới).
  - Xác nhận mọi file `.env` và `android-app/local.properties` đã bị `.gitignore` chặn (`git check-ignore -v <file>`), `git status` không lọt khóa bí mật hay file tạm kiểm thử.
- [ ] **Bảo vệ PII (`BR-06`, `NFR-03`):**
  - Endpoint `GET /api/v1/public/trace/{qr_code}` dùng Schema độc lập và hoàn toàn sạch cả 6 trường `seller_id`, `buyer_id`, `full_name`, `phone_number`, `cccd_number`, `address`.
  - Web Dashboard nội bộ che bớt (masking) CCCD và SĐT của cả người bán lẫn người mua.
- [ ] **Toàn vẹn CSDL, Bất biến & Đồng thời (`BR-01`, `BR-04`, `BR-05`):**
  - `inspection_details` có cột `suggested_part_id` tham chiếu `spare_parts(part_id)`.
  - `devices` dùng Partial Unique Index cho `imei_1` / `imei_2` thay vì `UNIQUE` cứng toàn bảng.
  - Đủ 3 Trigger chặn sửa/xóa sau khi khóa trên `inspection_records`, `inspection_details`, và `replacement_history`.
  - Xuất kho và cập nhật trạng thái nhạy cảm dùng `SELECT ... FOR UPDATE` kèm `.execution_options(populate_existing=True)` (khóa nhiều `spare_parts` theo thứ tự `part_id ASC`) trong 1 ACID transaction; mọi khóa ngoại vòng đời dùng `ON DELETE RESTRICT`.
- [ ] **Luồng trạng thái & Role (`BR-02`, `TR-01`, `TR-02`, `TR-05`, `TR-06`):**
  - `SALESPERSON` thao tác `BM-01` trên Web (USB Scanner + đủ 4 ảnh góc có server check); Android App khóa chặt chỉ cho `TECHNICIAN`.
  - Android chọn máy qua `POST /start-inspection` (`INSPECTING`) và luôn có bộ chọn linh kiện kho thủ công kể cả khi không dùng AI.
  - Máy `REFURBISHING` bắt buộc qua `POST /complete-refurbish` (ghi `replaced_by`, tính lại điểm/hạng) trước khi Admin `POST /lock`; nhánh không thay linh kiện cho phép `WAITING_APPROVAL -> LOCKED`.
  - `GET /qr-label` chỉ đọc; chuyển `READY_FOR_SALE` chỉ xảy ra tại `POST /mark-ready`.
- [ ] **AI Reliability (`NFR-07`, `TR-09`):**
  - Timeout LLM cứng `<= 5.0s`, API Key chỉ đọc từ `.env`, luôn có nhánh fallback truy vấn trực tiếp `part_compatibilities`.
- [ ] **UI/UX QA (chỉ áp dụng task `web-frontend/`, `android-app/`):** Đã kiểm tra dữ liệu biên xấu nhất (`break-ui`), rà soát `audit`/`polish`/`clarify` (`impeccable`), kiểm chứng đa kích thước (`1440px`–`360px`) bằng `webapp-testing` (Playwright) với Web Dashboard / `/trace/:qrCode`, và xác nhận **UI Copy thuần tiếng Việt tự nhiên, hướng dẫn ngắn gọn tập trung hành động, không lộ mã nội bộ & không trùng lặp UI** (0 lộ Role/Status enum kể cả `SOLD`, UUID/tên cột API, chuỗi token/hash rút gọn khi đã có nút sao chép liên kết, mã WBS/Rule/HTTP thô; mỗi trạng thái/điểm/giá chỉ hiện 1 lần trên cùng màn hình/Modal, không có Alert thừa và không lặp tiêu đề/badge ở màn `404`/`Empty`).
- [ ] **Đồng bộ Hợp đồng & Tài liệu:**
  - Nếu đổi API Backend: đã chạy `make export-openapi && make validate-specs` cập nhật và kiểm tra `docs/specs/openapi.json`.
  - Đã chạy lệnh kiểm chứng thực tế (`make test-be` / `make test-web` / `make test-android`) sau lần sửa cuối và cập nhật `docs/STATE.md`.
- [ ] **Báo cáo cuối task & PR cho Reviewer:**
  - Tuân thủ đúng **Khung báo cáo 5 mục** trong Mục 6 của `AGENTS.md` và Bước 6–7 của `.agents/skills/implement-task/SKILL.md`.
  - Đã tự đọc lại Mục 1 (*Hệ thống làm được gì*): mỗi dòng `<= 25` từ, 1 ý, dùng nhãn tiếng Việt như trên UI, không chứa `SELECT`/`FOR UPDATE`, enum DB, tên vai trò in hoa hay mã `BR-`/`TR-` trong câu.
  - Hướng dẫn tự kiểm tra API chỉ dùng **Swagger UI** (`http://127.0.0.1:8000/docs`, bắt đầu bằng `POST /api/v1/auth/login` → `Authorize`), mọi endpoint mới đã có ví dụ request điền sẵn trong OpenAPI, đầu vào tự đủ (không viết `"giả sử đã có..."`), không viết script `PowerShell`/`curl`, và các ca đồng thời/idempotent/rollback chỉ dẫn thẳng tên test trong `make test-be`.
