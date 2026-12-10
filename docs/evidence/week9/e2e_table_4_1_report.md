# Báo cáo Nghiệm thu Kiểm thử E2E — Bảng 4.1 (`BE-035` / `RDL-10-US-003-TC-01`)

- **Thời điểm thực thi (UTC):** `2026-12-10T00:30:08.793133+00:00`
- **Môi trường thực thi:** Docker Compose Production (`docker-compose.prod.yml` — `Nginx 1.27 HTTPS/HTTP2` -> `FastAPI Uvicorn 2 workers` -> `PostgreSQL 15`), đầu vào `https://localhost`
- **Tổng kết:** **`6/6` kịch bản Bảng 4.1 `PASS`** (tổng thời gian chạy `4530.18 ms`)

## 1. Bảng 4.1 — Kết quả Kiểm thử Chức năng End-to-End (PI 4.2)

| STT | Tên Use Case kiểm thử | Kết quả mong đợi | Kết quả kiểm thử thực tế | Thời gian | Trạng thái |
|---:|---|---|---|---:|:---:|
| 1 | **UC01 - Tiếp nhận thiết bị** | Lưu đúng IMEI 1/2, ảnh 4 góc và sinh mã phiếu | Tạo thành công phiếu REC-20261210-0002 (IMEI1=359837201188834, IMEI2=359951917364099), chặn trùng BR-01 (409), chặn thiếu 4 ảnh TR-01 (400), tải đủ 4 ảnh PNG qua Nginx và masking SĐT/CCCD người bán. | `589.26 ms` | **PASS** |
| 2 | **UC02 - Kiểm định trên App** | Đồng bộ 25 hạng mục BM-02, AI Chatbot và lưu nháp Room | Nhận máy INSPECTING (chặn trùng 409), gọi AI (Fallback DB kho, 6.71ms, 0 mã bịa), nộp đủ 25/25 BM-02 đạt 88đ/Hạng B và đồng bộ lặp client_offline_id không nhân bản phiếu. | `393.43 ms` | **PASS** |
| 3 | **UC03 - Định giá & Duyệt xuất kho** | Tự động tính điểm/giá, trừ kho nguyên tử và khóa phiếu | Cổng 2->WAITING_APPROVAL, rollback thiếu tồn BR-05 (409), Cổng 3 trừ kho nguyên tử (11->10), KTV complete-refurbish nâng điểm 88->96đ (giữ Hạng B), Admin khóa LOCKED sinh QR 64 hex. | `539.01 ms` | **PASS** |
| 4 | **UC04 - Cấp QR & Xuất bán lẻ** | Sinh token QR ngẫu nhiên, in tem và lập hóa đơn bán | GET /qr-label chỉ đọc xuất PNG thật giữ nguyên token, mark-ready->READY_FOR_SALE, lập hóa đơn INV-20261210-0002 (17.490.000đ) chuyển SOLD, BH 6 tháng. | `247.03 ms` | **PASS** |
| 5 | **UC05 - Bảo hành điện tử** | Kích hoạt bảo hành theo IMEI/QR và cập nhật tiến độ xử lý | Tra cứu IMEI/QR ACTIVE, lập phiếu WAR-20261210-0001 (chặn trùng 409 & chặn REPAIRING thiếu KTV 409), KTV xử lý tuần tự RECEIVED->DIAGNOSING->REPAIRING->COMPLETED và trả máy về SOLD. | `476.08 ms` | **PASS** |
| 6 | **Tra cứu vòng đời công khai qua QR** | Hiển thị lịch sử tân trang, ẩn toàn bộ PII người bán | SPA /trace/:qrCode & API public trace trả HTTP 200 (không JWT), hiển thị đủ 96đ/Hạng B, pin REPLACED_NEW, 1 lịch sử thay, 1 lịch sử BH, 25 tiêu chí, 4 ảnh; quét đệ quy 0 khóa & 0 giá trị PII rò rỉ; token giả 404; thu mua lại IMEI đã SOLD. | `237.98 ms` | **PASS** |

## 2. Xác minh Hạ tầng Production & Quy mô Tập dữ liệu PI 4.2

- **Chuyển hướng HTTPS (`301`):** `http://localhost/` -> `https://localhost/`
- **Health Check DB:** `/api/v1/health?check_db=true` -> `database = connected`
- **Security Headers & Ẩn phiên bản Nginx:** đủ `6/6` headers (HSTS, CSP, XFO, nosniff, Referrer-Policy, Permissions-Policy), `Server: nginx`
- **Swagger UI `/docs` qua HTTPS:** HTTP `200`
- **Quy mô dữ liệu thực tế trong PostgreSQL Production (`PI 4.2`):** `123` thiết bị (`>=100`), `222` phiếu kiểm định (`>=200`), `56` linh kiện (`>=50`), `56` hóa đơn bán lẻ, `61` phiếu bảo hành (`>=50`), `523` nhật ký đối soát.

### Xác minh 3 PostgreSQL Triggers khóa bất biến (`BR-04`) trên Production DB

| Bảng mục tiêu | Thao tác thử vi phạm | Kết quả PostgreSQL Trigger |
|---|---|---|
| `inspection_records` | `UPDATE` / `DELETE` sau khi `is_locked = true` | Đã chặn: `ERROR:  Phieu kiem dinh 04323599-6288-4313-9b1c-0f856f4f469f da duoc khoa bat bien (BR-04), khong the chinh sua hoac xoa.` |
| `inspection_details` | `UPDATE` / `DELETE` sau khi `is_locked = true` | Đã chặn: `ERROR:  Phieu kiem dinh 04323599-6288-4313-9b1c-0f856f4f469f da duoc khoa bat bien (BR-04), khong the chinh sua hoac xoa du lieu con.` |
| `replacement_history` | `UPDATE` / `DELETE` sau khi `is_locked = true` | Đã chặn: `ERROR:  Phieu kiem dinh 04323599-6288-4313-9b1c-0f856f4f469f da duoc khoa bat bien (BR-04), khong the chinh sua hoac xoa du lieu con.` |

## 3. Chi tiết từng bước kiểm chứng API & Thời gian phản hồi

| Kịch bản | Bước kiểm chứng | Endpoint | HTTP (Kỳ vọng / Thực tế) | Thời gian |
|---|---|---|---:|---:|
| STT 1 | Chặn IMEI sai định dạng (< 15 số) | `POST /api/v1/devices/receive` | `422` / `422` | `53.2 ms` |
| STT 1 | Tiếp nhận BM-01 (USB IMEI 1 kèm CRLF + IMEI 2) | `POST /api/v1/devices/receive` | `201` / `201` | `65.16 ms` |
| STT 1 | Chặn trùng IMEI đang xử lý (BR-01) | `POST /api/v1/devices/receive` | `409` / `409` | `52.92 ms` |
| STT 1 | Upload ảnh góc FRONT (1/4) | `POST /api/v1/devices/9d3d65fd-aaba-4025-8ddf-b534ddbcc618/images` | `201` / `201` | `64.41 ms` |
| STT 1 | Upload ảnh góc BACK (2/4) | `POST /api/v1/devices/9d3d65fd-aaba-4025-8ddf-b534ddbcc618/images` | `201` / `201` | `64.58 ms` |
| STT 1 | Upload ảnh góc LEFT_EDGE (3/4) | `POST /api/v1/devices/9d3d65fd-aaba-4025-8ddf-b534ddbcc618/images` | `201` / `201` | `65.12 ms` |
| STT 1 | Chặn vào kiểm định khi mới có 3/4 ảnh (TR-01) | `POST /api/v1/devices/9d3d65fd-aaba-4025-8ddf-b534ddbcc618/start-inspection` | `400` / `400` | `57.01 ms` |
| STT 1 | Upload ảnh góc RIGHT_EDGE (4/4) | `POST /api/v1/devices/9d3d65fd-aaba-4025-8ddf-b534ddbcc618/images` | `201` / `201` | `61.03 ms` |
| STT 1 | Tải ảnh tĩnh qua Nginx /uploads/... | `GET /uploads/devices/9d3d65fd-aaba-4025-8ddf-b534ddbcc618/front_8773f477985d.png` | `200` / `200` | `49.22 ms` |
| STT 1 | Xác nhận máy vào hàng đợi PENDING_INSPECTION | `GET /api/v1/devices` | `200` / `200` | `28.85 ms` |
| STT 2 | Lấy danh mục 25 tiêu chí BM-02 | `GET /api/v1/criteria` | `200` / `200` | `10.94 ms` |
| STT 2 | Khóa nhận máy PENDING_INSPECTION -> INSPECTING (TR-02) | `POST /api/v1/devices/9d3d65fd-aaba-4025-8ddf-b534ddbcc618/start-inspection` | `200` / `200` | `62.25 ms` |
| STT 2 | Chặn nhận trùng máy đang INSPECTING (HTTP 409) | `POST /api/v1/devices/9d3d65fd-aaba-4025-8ddf-b534ddbcc618/start-inspection` | `409` / `409` | `57.2 ms` |
| STT 2 | Upload ảnh minh chứng lỗi CK08 | `POST /api/v1/devices/9d3d65fd-aaba-4025-8ddf-b534ddbcc618/images` | `201` / `201` | `65.6 ms` |
| STT 2 | Gọi Trợ lý AI POST /api/v1/ai/diagnose (< 5s / Fallback DB) | `POST /api/v1/ai/diagnose` | `200` / `200` | `17.54 ms` |
| STT 2 | Tra cứu linh kiện tương thích từ kho (độc lập AI) | `GET /api/v1/parts` | `200` / `200` | `59.26 ms` |
| STT 2 | Chặn nộp phiếu thiếu tiêu chí (24/25 -> 422) | `POST /api/v1/inspections` | `400/422` / `400` | `57.26 ms` |
| STT 2 | Nộp đủ 25/25 hạng mục BM-02 kèm suggested_part_id & client_offline_id | `POST /api/v1/inspections` | `201` / `201` | `43.49 ms` |
| STT 2 | Đồng bộ lặp cùng client_offline_id (Idempotent Room DB, TR-03) | `POST /api/v1/inspections` | `200/201` / `200` | `18.27 ms` |
| STT 3 | Cổng 2: Seller đồng ý giá thu mua -> WAITING_APPROVAL | `PATCH /api/v1/inspections/04323599-6288-4313-9b1c-0f856f4f469f/seller-decision` | `200` / `200` | `66.66 ms` |
| STT 3 | BR-05: Chặn xuất kho linh kiện hết hàng (stock=0 -> Rollback 409) | `POST /api/v1/inspections/04323599-6288-4313-9b1c-0f856f4f469f/approve-parts` | `409` / `409` | `61.13 ms` |
| STT 3 | Cổng 3: Duyệt xuất kho nguyên tử Pin -> REFURBISHING (BR-05) | `POST /api/v1/inspections/04323599-6288-4313-9b1c-0f856f4f469f/approve-parts` | `200` / `200` | `86.77 ms` |
| STT 3 | TR-05: Chặn Admin khóa sớm khi KTV chưa hoàn tất thay linh kiện (409) | `POST /api/v1/inspections/04323599-6288-4313-9b1c-0f856f4f469f/lock` | `409` / `409` | `56.84 ms` |
| STT 3 | TR-05: Technician xác nhận hoàn tất thay pin (88 -> 96đ, giữ Hạng B) | `POST /api/v1/inspections/04323599-6288-4313-9b1c-0f856f4f469f/complete-refurbish` | `200` / `200` | `77.74 ms` |
| STT 3 | RBAC: Chặn Technician gọi /lock (HTTP 403) | `POST /api/v1/inspections/04323599-6288-4313-9b1c-0f856f4f469f/lock` | `403` / `403` | `52.26 ms` |
| STT 3 | Admin chốt giá 17.490.000đ & Khóa bất biến -> LOCKED + QR 64 hex | `POST /api/v1/inspections/04323599-6288-4313-9b1c-0f856f4f469f/lock` | `200` / `200` | `68.82 ms` |
| STT 3 | BR-04: Chặn khóa/sửa lại phiếu đã khóa ở tầng API (409) | `POST /api/v1/inspections/04323599-6288-4313-9b1c-0f856f4f469f/lock` | `409` / `409` | `52.18 ms` |
| STT 4 | GET /qr-label lần 1 (chỉ đọc, giữ nguyên LOCKED) | `GET /api/v1/devices/9d3d65fd-aaba-4025-8ddf-b534ddbcc618/qr-label` | `200` / `200` | `29.71 ms` |
| STT 4 | GET /qr-label lần 2 (xác nhận token bất biến & ảnh PNG hợp lệ) | `GET /api/v1/devices/9d3d65fd-aaba-4025-8ddf-b534ddbcc618/qr-label` | `200` / `200` | `25.88 ms` |
| STT 4 | BR-02: Chặn lập hóa đơn khi máy chưa mark-ready (LOCKED -> 409) | `POST /api/v1/sales/invoices` | `409` / `409` | `57.32 ms` |
| STT 4 | TR-06: Xác nhận dán tem QR -> READY_FOR_SALE | `POST /api/v1/devices/9d3d65fd-aaba-4025-8ddf-b534ddbcc618/mark-ready` | `200` / `200` | `61.8 ms` |
| STT 4 | Lập hóa đơn bán lẻ -> SOLD & kích hoạt BH 6 tháng (Hạng B, TR-07) | `POST /api/v1/sales/invoices` | `201` / `201` | `71.7 ms` |
| STT 5 | Tra cứu bảo hành theo IMEI | `GET /api/v1/warranties/lookup` | `200` / `200` | `38.25 ms` |
| STT 5 | Tra cứu bảo hành theo mã QR | `GET /api/v1/warranties/lookup` | `200` / `200` | `26.19 ms` |
| STT 5 | Lập phiếu bảo hành -> RECEIVED & máy IN_WARRANTY | `POST /api/v1/warranties/tickets` | `201` / `201` | `81.18 ms` |
| STT 5 | TR-08: Chặn mở trùng phiếu bảo hành đang mở (409) | `POST /api/v1/warranties/tickets` | `409` / `409` | `56.22 ms` |
| STT 5 | Guardrail: Chặn chuyển REPAIRING khi chưa có kỹ thuật viên (409) | `PATCH /api/v1/warranties/tickets/ce0028aa-0db2-4dcc-ab0c-cc20c819b591/status` | `409` / `409` | `63.21 ms` |
| STT 5 | Technician tự nhận xử lý -> DIAGNOSING | `PATCH /api/v1/warranties/tickets/ce0028aa-0db2-4dcc-ab0c-cc20c819b591/status` | `200` / `200` | `72.46 ms` |
| STT 5 | Cập nhật tiến độ -> REPAIRING | `PATCH /api/v1/warranties/tickets/ce0028aa-0db2-4dcc-ab0c-cc20c819b591/status` | `200` / `200` | `69.6 ms` |
| STT 5 | Hoàn tất bảo hành -> COMPLETED & trả máy về SOLD | `PATCH /api/v1/warranties/tickets/ce0028aa-0db2-4dcc-ab0c-cc20c819b591/status` | `200` / `200` | `68.5 ms` |
| STT 6 | Mở trang SPA công khai /trace/{qr_code} qua Nginx HTTPS | `GET /trace/60f7f95a4d1e335050db4d3d392d9f2aeb434df9f04a8fb96b9d1b9050982f7d` | `200` / `200` | `28.92 ms` |
| STT 6 | Gọi API công khai GET /api/v1/public/trace/{qr_code} (không JWT) | `GET /api/v1/public/trace/60f7f95a4d1e335050db4d3d392d9f2aeb434df9f04a8fb96b9d1b9050982f7d` | `200` / `200` | `28.8 ms` |
| STT 6 | Token QR giả trả HTTP 404 theo JSON Envelope | `GET /api/v1/public/trace/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff` | `404` / `404` | `52.55 ms` |
| STT 6 | BR-01: Thu mua lại máy cũ sau khi SOLD (Partial Unique Index) | `POST /api/v1/devices/receive` | `201` / `201` | `65.32 ms` |
| STT 6 | Kiểm chứng Dashboard KPI trên tập dữ liệu Production | `GET /api/v1/dashboard/stats` | `200` / `200` | `61.27 ms` |
