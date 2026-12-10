# Báo cáo Kiểm thử E2E Web, Responsive Đa kích thước & Zero-PII (`WEB-022` / `RDL-10-US-003-TC-02`)

- **Thời điểm thực thi (UTC):** `2026-12-10T02:16:00.595981+00:00`
- **Môi trường kiểm thử:** Docker Compose Production (`https://localhost` — React 19 Vite Production Build phục vụ qua `Nginx 1.27 HTTPS/HTTP2` + `FastAPI` + `PostgreSQL 15` dữ liệu PI 4.2)
- **Trình duyệt kiểm chứng:** `chromium, msedge`
- **Thiết bị mẫu trang công khai:** `REC-SEED-0059` (`SOLD`, `1` thay linh kiện, `2` lịch sử bảo hành, token `64` ký tự hex)
- **Tổng kết:** **`49/49` tổ hợp màn hình × viewport `PASS`** · Đánh giá chung: **`PASS`**

## 1. Kết quả Xác minh Quy tắc Bảo mật, RBAC & Trang QR Công khai (`BR-06`, `NFR-02`, `NFR-03`, `NFR-04`)

| Hạng mục kiểm chứng | Kết quả thực tế | Trạng thái |
|---|---|:---:|
| Guest vào `/admin/dashboard` tự chuyển `/login` | `True` | **PASS** |
| Chặn `TECHNICIAN` đăng nhập Web (0 lộ mã vai trò) | `True` | **PASS** |
| `SALESPERSON` ẩn menu Quản trị & bị chặn `/admin/dashboard` | `True` | **PASS** |
| Masking PII (`***`) SĐT/CCCD trên Web Admin Detail | `0` số gốc rò rỉ (`True`) | **PASS** |
| Trang công khai `/trace/:qrCode` không JWT & 0 Sidebar Admin | `HTTP 200`, `sidebar = 0` | **PASS** |
| Zero-PII trên `/trace/:qrCode` (quét đệ quy JSON & DOM thật) | `0` khóa PII, `0` giá trị Seller/Buyer/IMEI rò rỉ | **PASS** |
| Accordion 25 mục `BM-02` & Ảnh 4 góc PNG thật qua Nginx | Accordion mở: `True`, ảnh tải đạt: `5/5` | **PASS** |
| Màn hình `404` thân thiện khi token QR giả | `True` | **PASS** |
| Thứ tự ưu tiên 7 khối Mobile `360px` tăng nghiêm ngặt | `True` | **PASS** |

## 2. Thứ tự Ưu tiên Vùng Đầu Trang `/trace/:qrCode` trên Mobile `360px` (Khớp Hình 3.14)

| Khối thông tin | Tọa độ dọc `Y` (`px`) trên `360×800` |
|---|---:|
| `battery` | `352.8 px` |
| `replacements` | `530.3 px` |
| `score_grade` | `765.6 px` |
| `privacy_banner` | `1036.2 px` |
| `warranty` | `1185.9 px` |
| `checklist_25` | `1833.8 px` |
| `four_angles` | `3526.0 px` |

## 3. Ma trận Kiểm thử Responsive & Sạch mã nội bộ (`1280px`, `768px`, `390px`, `360px`)

| Màn hình | Trình duyệt | Viewport | Tràn ngang (`px`) | Lỗi Console | Ảnh vỡ | Mã nội bộ | Kết quả |
|---|---|---|---:|---:|---:|---:|:---:|
| Public QR DPP (/trace/:qrCode) | `chromium` | `1280px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Public QR DPP (/trace/:qrCode) | `chromium` | `768px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Public QR DPP (/trace/:qrCode) | `chromium` | `390px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Public QR DPP (/trace/:qrCode) | `chromium` | `360px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Public QR 404 (/trace/fake) | `chromium` | `390px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Public QR 404 (/trace/fake) | `chromium` | `360px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Dashboard KPI | `chromium` | `1280px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Dashboard KPI | `chromium` | `768px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Dashboard KPI | `chromium` | `390px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Dashboard KPI | `chromium` | `360px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Tiếp nhận BM-01 | `chromium` | `1280px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Tiếp nhận BM-01 | `chromium` | `768px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Tiếp nhận BM-01 | `chromium` | `390px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Tiếp nhận BM-01 | `chromium` | `360px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Danh sách thiết bị | `chromium` | `1280px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Danh sách thiết bị | `chromium` | `768px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Danh sách thiết bị | `chromium` | `390px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Danh sách thiết bị | `chromium` | `360px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Chi tiết thiết bị | `chromium` | `1280px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Chi tiết thiết bị | `chromium` | `768px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Chi tiết thiết bị | `chromium` | `390px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Chi tiết thiết bị | `chromium` | `360px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Phê duyệt & Khóa phiếu | `chromium` | `1280px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Phê duyệt & Khóa phiếu | `chromium` | `768px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Phê duyệt & Khóa phiếu | `chromium` | `390px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Phê duyệt & Khóa phiếu | `chromium` | `360px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Kho linh kiện | `chromium` | `1280px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Kho linh kiện | `chromium` | `768px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Kho linh kiện | `chromium` | `390px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Kho linh kiện | `chromium` | `360px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Bán lẻ & Hóa đơn | `chromium` | `1280px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Bán lẻ & Hóa đơn | `chromium` | `768px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Bán lẻ & Hóa đơn | `chromium` | `390px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Bán lẻ & Hóa đơn | `chromium` | `360px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Bảo hành điện tử | `chromium` | `1280px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Bảo hành điện tử | `chromium` | `768px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Bảo hành điện tử | `chromium` | `390px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Bảo hành điện tử | `chromium` | `360px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Quản lý nhân sự | `chromium` | `1280px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Quản lý nhân sự | `chromium` | `768px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Quản lý nhân sự | `chromium` | `390px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Quản lý nhân sự | `chromium` | `360px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Danh mục & Nhật ký | `chromium` | `1280px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Danh mục & Nhật ký | `chromium` | `768px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Danh mục & Nhật ký | `chromium` | `390px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Danh mục & Nhật ký | `chromium` | `360px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Public QR DPP (Edge Cross-Browser) | `msedge` | `1280px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Public QR DPP (Edge Cross-Browser) | `msedge` | `360px` | `0 px` | `0` | `0` | `0` | **PASS** |
| Dashboard KPI (Edge Cross-Browser) | `msedge` | `1280px` | `0 px` | `0` | `0` | `0` | **PASS** |

## 4. Bộ Ảnh Minh chứng Chương 4 đã thu thập (`docs/evidence/week9/`)

- `fig_4_2_5_public_trace_desktop_1280.png`
- `fig_4_2_5_public_trace_mobile_390.png`
- `fig_4_2_5_public_trace_mobile_360.png`
- `fig_4_2_5_public_trace_404.png`
- `fig_4_2_3_web_dashboard_kpi.png`
- `fig_4_2_3_web_intake_bm01.png`
- `fig_4_2_3_web_devices_list.png`
- `fig_4_2_3_web_approvals_gate3.png`
- `fig_4_2_3_web_parts_inventory.png`
- `fig_4_2_3_web_sales_warranty.png`
