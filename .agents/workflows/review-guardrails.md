# Workflow: Checklist Tự soát An toàn & Guardrails (`review-guardrails`)

Chạy checklist này trước khi đánh dấu bất kỳ Task ID nào là `DONE` trong `docs/STATE.md`.

## Checklist Rà soát

- [ ] **Phạm vi Task:** Chỉ thay đổi các file thuộc đúng Task ID được giao; không sửa tay file Word `.docx` (mọi sai lệch cần ghi chú vào `docs/Bảng Đối Soát & Chỉnh Sửa Đồng Bộ Báo Cáo ĐATN.md` nếu phát sinh mới).
- [ ] **Bảo vệ PII (`BR-06`, `NFR-03`):**
  - Endpoint `GET /api/v1/public/trace/{qr_code}` dùng Schema độc lập và hoàn toàn sạch `seller_id`, `buyer_id`, `full_name`, `phone_number`, `cccd_number`, `address`.
  - Web Dashboard nội bộ che bớt (masking) CCCD và SĐT người bán/người mua.
- [ ] **Toàn vẹn CSDL & Bất biến (`BR-01`, `BR-04`, `BR-05`):**
  - `inspection_details` có cột `suggested_part_id` tham chiếu `spare_parts(part_id)`.
  - `devices` dùng Partial Unique Index cho `imei_1` / `imei_2` thay vì `UNIQUE` cứng toàn bảng.
  - Đủ 3 Trigger chặn sửa/xóa sau khi khóa trên `inspection_records`, `inspection_details`, và `replacement_history`.
  - Xuất kho dùng `SELECT ... FOR UPDATE` trong 1 ACID transaction; mọi khóa ngoại vòng đời dùng `ON DELETE RESTRICT`.
- [ ] **Luồng trạng thái & Role (`BR-02`, `TR-01`, `TR-02`, `TR-05`, `TR-06`):**
  - `SALESPERSON` thao tác `BM-01` trên Web (USB Scanner + đủ 4 ảnh góc có server check); Android App khóa chặt chỉ cho `TECHNICIAN`.
  - Android chọn máy qua `POST /start-inspection` (`INSPECTING`) và luôn có bộ chọn linh kiện kho thủ công kể cả khi không dùng AI.
  - Máy `REFURBISHING` bắt buộc qua `POST /complete-refurbish` (ghi `replaced_by`, tính lại điểm/hạng) trước khi Admin `POST /lock`; nhánh không thay linh kiện cho phép `WAITING_APPROVAL -> LOCKED`.
  - `GET /qr-label` chỉ đọc; chuyển `READY_FOR_SALE` chỉ xảy ra tại `POST /mark-ready`.
- [ ] **AI Reliability (`NFR-07`, `TR-09`):**
  - Timeout LLM cứng `<= 5.0s`, API Key chỉ đọc từ `.env`, luôn có nhánh fallback truy vấn trực tiếp `part_compatibilities`.
- [ ] **UI/UX QA (chỉ áp dụng task `web-frontend/`, `android-app/`):** Đã kiểm tra dữ liệu biên xấu nhất (`break-ui`), rà soát `audit`/`polish`/`clarify` (`impeccable`), kiểm chứng đa kích thước (`1440px`–`360px`) bằng `webapp-testing` (Playwright) với Web Dashboard / `/trace/:qrCode`, và xác nhận **UI Copy thuần tiếng Việt tự nhiên, hướng dẫn ngắn gọn tập trung hành động, không lộ mã nội bộ** (Role enum, Status enum, UUID/tên cột API, mã WBS/Rule/HTTP thô).
- [ ] **Đồng bộ Hợp đồng & Tài liệu:**
  - Nếu đổi API Backend: đã chạy `make export-openapi` cập nhật `docs/specs/openapi.json`.
  - Đã chạy lệnh kiểm chứng thực tế (`make test-be` / `make test-web` / `make test-android`) sau lần sửa cuối và cập nhật `docs/STATE.md`.
- [ ] **Báo cáo & PR cho Reviewer:**
  - Báo cáo hoàn tất (và PR Description khi mở PR) ngắn gọn, dễ hiểu và có mục **Hướng dẫn tự kiểm tra** (lệnh chạy, bước test tay, kết quả kỳ vọng; riêng task xây dựng API bắt buộc kèm hướng dẫn cơ bản test endpoint qua Swagger `/docs` hoặc `curl`) để reviewer tự tay kiểm chứng trước khi merge vào `main`.
