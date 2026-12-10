# Báo cáo Kiểm thử Tải RESTful API 50 Người dùng Đồng thời (`BE-036` / `NFR-01`)

- **Thời điểm chạy (UTC):** `2026-12-10T01:13:58.169721+00:00`
- **Mục tiêu kiểm thử:** `http://127.0.0.1:8000` (`FastAPI Uvicorn --workers 2, DB Pool 20+20`)
- **Cấu hình tải Locust:** **`50` concurrent users**, spawn rate `10 users/s`, thời lượng `45s`
- **Quy mô tập dữ liệu PI 4.2:** `169` thiết bị (`>=100`), `258` phiếu kiểm định (`>=200`), `57` linh kiện (`>=50`), `68` bảo hành (`>=50`)

## 1. Kết quả Nghiệm thu Tiêu chí `NFR-01` (Mục 4.3.3)

| Chỉ số hiệu năng | Kết quả đo thực tế | Ngưỡng nghiệm thu (`NFR-01`) | Đánh giá |
|---|---:|---:|:---:|
| Tổng số yêu cầu xử lý | **5,897** requests | Tải ổn định 50 đồng thời | **PASS** |
| Tỷ lệ lỗi HTTP | **0** (0.00%) | `0%` | **PASS** |
| Thông lượng trung bình | **132.78 req/s** | Ổn định liên tục | **PASS** |
| Độ trễ trung vị (`p50`) | **31.0 ms** | Tham chiếu | **PASS** |
| Độ trễ trung bình (`avg`) | **45.0 ms** | Tham chiếu | **PASS** |
| **Độ trễ phân vị 95 (`p95`)** | **`120.0 ms`** | **`< 200 ms`** | **PASS** |
| Độ trễ phân vị 99 (`p99`) | **280.0 ms** | Tham chiếu biên | **PASS** |

## 2. Chi tiết Hiệu năng theo từng Endpoint RESTful API

| Endpoint | Số lượt | Lỗi | RPS | Avg (ms) | p50 (ms) | **p95 (ms)** | p99 (ms) | Max (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `GET /api/v1/audit-logs` | 71 | 0 | 1.60 | 58.8 | 36.0 | **240.0** | 300.0 | 300.4 |
| `GET /api/v1/criteria` | 219 | 0 | 4.93 | 31.3 | 19.0 | **100.0** | 280.0 | 364.0 |
| `GET /api/v1/dashboard/stats` | 205 | 0 | 4.62 | 73.4 | 57.0 | **200.0** | 350.0 | 548.3 |
| `GET /api/v1/devices/by-imei/{imei}/replacements` | 156 | 0 | 3.51 | 35.8 | 27.0 | **91.0** | 150.0 | 187.7 |
| `GET /api/v1/devices/{device_id}` | 536 | 0 | 12.07 | 52.4 | 38.0 | **130.0** | 300.0 | 447.8 |
| `GET /api/v1/devices?ready_for_inspection_queue=true` | 345 | 0 | 7.77 | 57.5 | 39.0 | **160.0** | 300.0 | 413.2 |
| `GET /api/v1/devices?status=...` | 693 | 0 | 15.60 | 53.9 | 37.0 | **150.0** | 330.0 | 397.9 |
| `GET /api/v1/health` | 285 | 0 | 6.42 | 11.1 | 7.0 | **30.0** | 120.0 | 184.8 |
| `GET /api/v1/inspections/{record_id}` | 146 | 0 | 3.29 | 38.5 | 27.0 | **97.0** | 230.0 | 265.4 |
| `GET /api/v1/notifications` | 161 | 0 | 3.63 | 38.1 | 27.0 | **100.0** | 200.0 | 303.2 |
| `GET /api/v1/parts?low_stock_only=true` | 132 | 0 | 2.97 | 46.4 | 29.0 | **120.0** | 290.0 | 345.8 |
| `GET /api/v1/parts?model_id=...` | 350 | 0 | 7.88 | 48.7 | 29.0 | **130.0** | 360.0 | 419.9 |
| `GET /api/v1/public/trace/{qr_code}` | 2,117 | 0 | 47.67 | 40.9 | 29.0 | **110.0** | 230.0 | 426.6 |
| `GET /api/v1/warranties/lookup` | 367 | 0 | 8.26 | 44.6 | 32.0 | **100.0** | 310.0 | 395.3 |
| `GET /api/v1/warranties/tickets` | 114 | 0 | 2.57 | 65.4 | 52.0 | **160.0** | 200.0 | 202.7 |
| **Tổng hợp (Aggregated)** | 5,897 | 0 | 132.78 | 45.0 | 31.0 | **120.0** | 280.0 | 548.3 |

## 3. Tối ưu áp dụng trong `BE-036`

- Nâng cấu hình SQLAlchemy Connection Pool trong `backend/app/db/session.py` và `backend/app/core/config.py` lên `DB_POOL_SIZE=20`, `DB_MAX_OVERFLOW=20`, `DB_POOL_RECYCLE=1800` (tối đa 40 kết nối/worker, tổng 80 kết nối với 2 workers < `max_connections=100` của PostgreSQL 15) tránh xếp hàng kết nối ở tải 50 đồng thời.
- Xác nhận toàn bộ 12+ chỉ mục Bảng 3.6 hoạt động hiệu quả trên tập dữ liệu PI 4.2 (chi tiết tại `docs/evidence/week9/db_indexes_and_explain.md`).
