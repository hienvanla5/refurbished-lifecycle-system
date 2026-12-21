# Báo cáo Nghiệm thu Kiểm thử E2E — Bảng 4.1 (`BE-035` / `RDL-10-US-003-TC-01`)

- **Thời điểm thực thi (UTC):** `2026-12-21T14:41:46.854961+00:00`
- **Môi trường thực thi:** Docker Compose Production (`docker-compose.prod.yml` — `Nginx 1.27 HTTPS/HTTP2` -> `FastAPI Uvicorn 2 workers` -> `PostgreSQL 15`), đầu vào `https://refurbcheck.store`
- **Tổng kết:** **`6/6` kịch bản Bảng 4.1 `PASS`** (tổng thời gian chạy `12001.65 ms`)

## 1. Bảng 4.1 — Kết quả Kiểm thử Chức năng End-to-End (PI 4.2)

| STT | Tên Use Case kiểm thử | Kết quả mong đợi | Kết quả kiểm thử thực tế | Thời gian | Trạng thái |
|---:|---|---|---|---:|:---:|
| 1 | **UC01 - Tiếp nhận thiết bị** | Lưu đúng IMEI 1/2, ảnh 4 góc và sinh mã phiếu | Tạo thành công phiếu REC-20261221-0001 (IMEI1=359856497611987, IMEI2=359931167228974), chặn trùng BR-01 (409), chặn thiếu 4 ảnh TR-01 (400), tải đủ 4 ảnh PNG qua Nginx và masking SĐT/CCCD người bán. | `1876.91 ms` | **PASS** |
| 2 | **UC02 - Kiểm định trên App** | Đồng bộ 25 hạng mục BM-02, AI Chatbot và lưu nháp Room | Nhận máy INSPECTING (chặn trùng 409), gọi AI (Fallback DB kho, 60.97ms, 0 mã bịa), nộp đủ 25/25 BM-02 đạt 88đ/Hạng B và đồng bộ lặp client_offline_id không nhân bản phiếu. | `1665.24 ms` | **PASS** |
| 3 | **UC03 - Định giá & Duyệt xuất kho** | Tự động tính điểm/giá, trừ kho nguyên tử và khóa phiếu | Cổng 2->WAITING_APPROVAL, rollback thiếu tồn BR-05 (409), Cổng 3 trừ kho nguyên tử (12->11), KTV complete-refurbish nâng điểm 88->96đ (giữ Hạng B), Admin khóa LOCKED sinh QR 64 hex. | `1534.1 ms` | **PASS** |
| 4 | **UC04 - Cấp QR & Xuất bán lẻ** | Sinh token QR ngẫu nhiên, in tem và lập hóa đơn bán | GET /qr-label chỉ đọc xuất PNG thật giữ nguyên token, mark-ready->READY_FOR_SALE, lập hóa đơn INV-20261221-0001 (17.490.000đ) chuyển SOLD, BH 6 tháng. | `976.76 ms` | **PASS** |
| 5 | **UC05 - Bảo hành điện tử** | Kích hoạt bảo hành theo IMEI/QR và cập nhật tiến độ xử lý | Tra cứu IMEI/QR ACTIVE, lập phiếu WAR-20261221-0001 (chặn trùng 409 & chặn REPAIRING thiếu KTV 409), KTV xử lý tuần tự RECEIVED->DIAGNOSING->REPAIRING->COMPLETED và trả máy về SOLD. | `1475.98 ms` | **PASS** |
| 6 | **Tra cứu vòng đời công khai qua QR** | Hiển thị lịch sử tân trang, ẩn toàn bộ PII người bán | SPA /trace/:qrCode & API public trace trả HTTP 200 (không JWT), hiển thị đủ 96đ/Hạng B, pin REPLACED_NEW, 1 lịch sử thay, 1 lịch sử BH, 25 tiêu chí, 4 ảnh; quét đệ quy 0 khóa & 0 giá trị PII rò rỉ; token giả 404; thu mua lại IMEI đã SOLD. | `893.26 ms` | **PASS** |

## 2. Xác minh Hạ tầng Production & Quy mô Tập dữ liệu PI 4.2

- **Chuyển hướng HTTPS (`301`):** `http://refurbcheck.store/` -> `https://refurbcheck.store/`
- **Health Check DB:** `/api/v1/health?check_db=true` -> `database = connected`
- **Security Headers & Ẩn phiên bản Nginx:** đủ `6/6` headers (HSTS, CSP, XFO, nosniff, Referrer-Policy, Permissions-Policy), `Server: nginx`
- **Swagger UI `/docs` qua HTTPS:** HTTP `404`

## 3. Chi tiết từng bước kiểm chứng API & Thời gian phản hồi

| Kịch bản | Bước kiểm chứng | Endpoint | HTTP (Kỳ vọng / Thực tế) | Thời gian |
|---|---|---|---:|---:|
| STT 1 | Chặn IMEI sai định dạng (< 15 số) | `POST /api/v1/devices/receive` | `422` / `422` | `182.35 ms` |
| STT 1 | Tiếp nhận BM-01 (USB IMEI 1 kèm CRLF + IMEI 2) | `POST /api/v1/devices/receive` | `201` / `201` | `246.91 ms` |
| STT 1 | Chặn trùng IMEI đang xử lý (BR-01) | `POST /api/v1/devices/receive` | `409` / `409` | `161.97 ms` |
| STT 1 | Upload ảnh góc FRONT (1/4) | `POST /api/v1/devices/a8863371-97c2-4aa7-91fe-a7757cc7a4a7/images` | `201` / `201` | `183.71 ms` |
| STT 1 | Upload ảnh góc BACK (2/4) | `POST /api/v1/devices/a8863371-97c2-4aa7-91fe-a7757cc7a4a7/images` | `201` / `201` | `170.52 ms` |
| STT 1 | Upload ảnh góc LEFT_EDGE (3/4) | `POST /api/v1/devices/a8863371-97c2-4aa7-91fe-a7757cc7a4a7/images` | `201` / `201` | `168.32 ms` |
| STT 1 | Chặn vào kiểm định khi mới có 3/4 ảnh (TR-01) | `POST /api/v1/devices/a8863371-97c2-4aa7-91fe-a7757cc7a4a7/start-inspection` | `400` / `400` | `166.99 ms` |
| STT 1 | Upload ảnh góc RIGHT_EDGE (4/4) | `POST /api/v1/devices/a8863371-97c2-4aa7-91fe-a7757cc7a4a7/images` | `201` / `201` | `164.7 ms` |
| STT 1 | Tải ảnh tĩnh qua Nginx /uploads/... | `GET /uploads/devices/a8863371-97c2-4aa7-91fe-a7757cc7a4a7/front_f4d248f374b2.png` | `200` / `200` | `190.1 ms` |
| STT 1 | Xác nhận máy vào hàng đợi PENDING_INSPECTION | `GET /api/v1/devices` | `200` / `200` | `207.82 ms` |
| STT 2 | Lấy danh mục 25 tiêu chí BM-02 | `GET /api/v1/criteria` | `200` / `200` | `184.12 ms` |
| STT 2 | Khóa nhận máy PENDING_INSPECTION -> INSPECTING (TR-02) | `POST /api/v1/devices/a8863371-97c2-4aa7-91fe-a7757cc7a4a7/start-inspection` | `200` / `200` | `174.35 ms` |
| STT 2 | Chặn nhận trùng máy đang INSPECTING (HTTP 409) | `POST /api/v1/devices/a8863371-97c2-4aa7-91fe-a7757cc7a4a7/start-inspection` | `409` / `409` | `163.2 ms` |
| STT 2 | Upload ảnh minh chứng lỗi CK08 | `POST /api/v1/devices/a8863371-97c2-4aa7-91fe-a7757cc7a4a7/images` | `201` / `201` | `169.75 ms` |
| STT 2 | Gọi Trợ lý AI POST /api/v1/ai/diagnose (< 5s / Fallback DB) | `POST /api/v1/ai/diagnose` | `200` / `200` | `233.38 ms` |
| STT 2 | Tra cứu linh kiện tương thích từ kho (độc lập AI) | `GET /api/v1/parts` | `200` / `200` | `173.64 ms` |
| STT 2 | Chặn nộp phiếu thiếu tiêu chí (24/25 -> 422) | `POST /api/v1/inspections` | `400/422` / `400` | `177.6 ms` |
| STT 2 | Nộp đủ 25/25 hạng mục BM-02 kèm suggested_part_id & client_offline_id | `POST /api/v1/inspections` | `201` / `201` | `224.44 ms` |
| STT 2 | Đồng bộ lặp cùng client_offline_id (Idempotent Room DB, TR-03) | `POST /api/v1/inspections` | `200/201` / `200` | `163.53 ms` |
| STT 3 | Cổng 2: Seller đồng ý giá thu mua -> WAITING_APPROVAL | `PATCH /api/v1/inspections/10968145-f67a-43df-8b7b-f842e41e70eb/seller-decision` | `200` / `200` | `185.01 ms` |
| STT 3 | BR-05: Chặn xuất kho linh kiện hết hàng (stock=0 -> Rollback 409) | `POST /api/v1/inspections/10968145-f67a-43df-8b7b-f842e41e70eb/approve-parts` | `409` / `409` | `169.21 ms` |
| STT 3 | Cổng 3: Duyệt xuất kho nguyên tử Pin -> REFURBISHING (BR-05) | `POST /api/v1/inspections/10968145-f67a-43df-8b7b-f842e41e70eb/approve-parts` | `200` / `200` | `181.95 ms` |
| STT 3 | TR-05: Chặn Admin khóa sớm khi KTV chưa hoàn tất thay linh kiện (409) | `POST /api/v1/inspections/10968145-f67a-43df-8b7b-f842e41e70eb/lock` | `409` / `409` | `160.48 ms` |
| STT 3 | TR-05: Technician xác nhận hoàn tất thay pin (88 -> 96đ, giữ Hạng B) | `POST /api/v1/inspections/10968145-f67a-43df-8b7b-f842e41e70eb/complete-refurbish` | `200` / `200` | `183.57 ms` |
| STT 3 | RBAC: Chặn Technician gọi /lock (HTTP 403) | `POST /api/v1/inspections/10968145-f67a-43df-8b7b-f842e41e70eb/lock` | `403` / `403` | `155.93 ms` |
| STT 3 | Admin chốt giá 17.490.000đ & Khóa bất biến -> LOCKED + QR 64 hex | `POST /api/v1/inspections/10968145-f67a-43df-8b7b-f842e41e70eb/lock` | `200` / `200` | `173.75 ms` |
| STT 3 | BR-04: Chặn khóa/sửa lại phiếu đã khóa ở tầng API (409) | `POST /api/v1/inspections/10968145-f67a-43df-8b7b-f842e41e70eb/lock` | `409` / `409` | `161.35 ms` |
| STT 4 | GET /qr-label lần 1 (chỉ đọc, giữ nguyên LOCKED) | `GET /api/v1/devices/a8863371-97c2-4aa7-91fe-a7757cc7a4a7/qr-label` | `200` / `200` | `273.48 ms` |
| STT 4 | GET /qr-label lần 2 (xác nhận token bất biến & ảnh PNG hợp lệ) | `GET /api/v1/devices/a8863371-97c2-4aa7-91fe-a7757cc7a4a7/qr-label` | `200` / `200` | `177.04 ms` |
| STT 4 | BR-02: Chặn lập hóa đơn khi máy chưa mark-ready (LOCKED -> 409) | `POST /api/v1/sales/invoices` | `409` / `409` | `167.17 ms` |
| STT 4 | TR-06: Xác nhận dán tem QR -> READY_FOR_SALE | `POST /api/v1/devices/a8863371-97c2-4aa7-91fe-a7757cc7a4a7/mark-ready` | `200` / `200` | `166.27 ms` |
| STT 4 | Lập hóa đơn bán lẻ -> SOLD & kích hoạt BH 6 tháng (Hạng B, TR-07) | `POST /api/v1/sales/invoices` | `201` / `201` | `191.13 ms` |
| STT 5 | Tra cứu bảo hành theo IMEI | `GET /api/v1/warranties/lookup` | `200` / `200` | `185.85 ms` |
| STT 5 | Tra cứu bảo hành theo mã QR | `GET /api/v1/warranties/lookup` | `200` / `200` | `171.04 ms` |
| STT 5 | Lập phiếu bảo hành -> RECEIVED & máy IN_WARRANTY | `POST /api/v1/warranties/tickets` | `201` / `201` | `195.26 ms` |
| STT 5 | TR-08: Chặn mở trùng phiếu bảo hành đang mở (409) | `POST /api/v1/warranties/tickets` | `409` / `409` | `160.1 ms` |
| STT 5 | Guardrail: Chặn chuyển REPAIRING khi chưa có kỹ thuật viên (409) | `PATCH /api/v1/warranties/tickets/9a100c66-29f2-4d30-9290-46bf24ac57ab/status` | `409` / `409` | `169.22 ms` |
| STT 5 | Technician tự nhận xử lý -> DIAGNOSING | `PATCH /api/v1/warranties/tickets/9a100c66-29f2-4d30-9290-46bf24ac57ab/status` | `200` / `200` | `247.5 ms` |
| STT 5 | Cập nhật tiến độ -> REPAIRING | `PATCH /api/v1/warranties/tickets/9a100c66-29f2-4d30-9290-46bf24ac57ab/status` | `200` / `200` | `172.99 ms` |
| STT 5 | Hoàn tất bảo hành -> COMPLETED & trả máy về SOLD | `PATCH /api/v1/warranties/tickets/9a100c66-29f2-4d30-9290-46bf24ac57ab/status` | `200` / `200` | `173.64 ms` |
| STT 6 | Mở trang SPA công khai /trace/{qr_code} qua Nginx HTTPS | `GET /trace/dc2adf6ee3f3f59b7269b3455eda970f540ac4109edb4ff8890d9b23119f46df` | `200` / `200` | `149.75 ms` |
| STT 6 | Gọi API công khai GET /api/v1/public/trace/{qr_code} (không JWT) | `GET /api/v1/public/trace/dc2adf6ee3f3f59b7269b3455eda970f540ac4109edb4ff8890d9b23119f46df` | `200` / `200` | `204.81 ms` |
| STT 6 | Token QR giả trả HTTP 404 theo JSON Envelope | `GET /api/v1/public/trace/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff` | `404` / `404` | `155.1 ms` |
| STT 6 | BR-01: Thu mua lại máy cũ sau khi SOLD (Partial Unique Index) | `POST /api/v1/devices/receive` | `201` / `201` | `171.86 ms` |
| STT 6 | Kiểm chứng Dashboard KPI trên tập dữ liệu Production | `GET /api/v1/dashboard/stats` | `200` / `200` | `209.7 ms` |
