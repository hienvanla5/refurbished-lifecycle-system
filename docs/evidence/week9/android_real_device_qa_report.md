# Báo cáo Kiểm thử Thiết bị thật Android (`AND-019` · `RDL-10-US-004`)

> **Thời điểm thực hiện:** `2026-12-10`  
> **Thiết bị vật lý:** **Xiaomi `24069RA21C`** (`peridot`, **Android 16 / API 36** ≥ Android 8.0 / API 26, `1220×2712 px`, `480 dpi`, cỡ chữ hệ thống `1.25x`, kết nối Wireless Debugging)  
> **Bản dựng nghiệm thu:** `app-release.apk` (`64,01 MB`, bật full-app R8 shrink/obfuscate & tối ưu tài nguyên, `lintVitalRelease` `0` lỗi) + bộ kiểm thử phần cứng `RealDeviceBarcodeOcrAndOfflineSyncTest`  
> **Cơ sở dữ liệu sống:** PostgreSQL 15 nạp dữ liệu mẫu PI 4.2 (`169` máy, `258` phiếu, `57` linh kiện, `68` bảo hành) qua FastAPI + Gemini Live (`gemini-3.5-flash-lite`)

---

## 1. Tổng hợp đạt chuẩn Acceptance Criteria (`RDL-10-US-004`)

| Hạng mục kiểm chứng | Ngưỡng mục tiêu | Kết quả đo thực tế trên Xiaomi Android 16 | Đánh giá |
|---|---|---|---|
| **Cài đặt sạch `app-release.apk` (R8)** | Cài sạch API 26+, không xin quyền bộ nhớ ngoài, `allowBackup=false` | `64,01 MB` (`-24,7%` so với Debug `84,96 MB`), `flags=[HAS_CODE ALLOW_CLEAR_USER_DATA]`, chỉ `INTERNET`/`ACCESS_NETWORK_STATE`/`CAMERA`, khởi động lạnh **`239 ms`** (`3,5x` nhanh hơn Debug `842 ms`) | **PASS** |
| **Quét mã vạch ML Kit (`Code-128` & `Code-39`)** | `NFR-01` / `NFR-05`: `< 1.000 ms` | `10/10` chính xác 100% (`1280×720`): cold **`212 ms`**, ấm **`min = 36 ms` · `avg = 53 ms` · `p50 = 53 ms` · `p95 = 76 ms` · `max = 76 ms`** | **PASS** |
| **Đọc chữ OCR ML Kit (`*#06#`, 2 SIM, tem mờ)** | `NFR-01` / `NFR-05`: `< 1.000 ms` | `10/10` chính xác 100% (`1280×720`): cold **`401 ms`**, chốt 1 khung **`avg = 220 ms` / `p95 = 286 ms`**, đồng thuận 2 khung **`avg = 474 ms` / `p95 = 531 ms` / `max = 531 ms`** | **PASS** |
| **Lưu nháp Room SQLite & Nén ảnh lỗi** | `NFR-06` / `TR-03`: 0 mất dữ liệu khi đóng/mở lại DB | Nén ảnh `2400×1800` -> `<= 1600px` mất **`107 ms`** (`21,4 KB <= 1,5 MB`); đóng & mở lại SQLite bảo toàn `25/25` tiêu chí, `25/25` chi tiết, `suggested_part_id` & `client_offline_id`; `WorkManager` lập lịch `NetworkType.CONNECTED`; upload ảnh `1` lần & replay chống trùng `2` lượt (`383 ms`) | **PASS** |
| **Offline + Ép tắt (`force-stop`) + Đồng bộ thật trên `app-release.apk`** | `RDL-10-US-004-TC-02`: 0 crash R8, đồng bộ sạch lên PostgreSQL | Phiếu `REC-SEED-0002` (`Samsung Galaxy S23 Ultra 256GB`) gửi lúc ngắt mạng -> lưu `Chờ có mạng`, sống sót qua `am force-stop` & khởi động lại lạnh **`187 ms`**, khôi phục mạng đồng bộ thẳng vào PostgreSQL (`25/25` chi tiết, `1` `suggested_part_id`, `client_offline_id = and-c7cb6d05-...`, khớp tuyệt đối **`92/100 · Hạng B · 14.030.000 ₫`**) | **PASS** |
| **Kiểm toán ổn định & UI Copy tiếng Việt** | `0` crash Logcat, `0` lộ mã nội bộ/đơn giá vốn | `adb logcat -d -s AndroidRuntime:E` **`0` lỗi**; quét `uiautomator` **`0` mã nội bộ** trên `8/8` màn hình; ẩn hoàn toàn `unit_cost_snapshot` trên màn Thay linh kiện | **PASS** |

---

## 2. Bảng chi tiết tốc độ giải mã ML Kit Barcode & OCR (`1280×720`)

### 2.1. ML Kit Barcode (`Code-128` & `Code-39`) — Cold start: `212 ms`

| Mã kịch bản | Chuẩn mã | Chuỗi dữ liệu thực tế | Thời gian giải mã (ms) | Đạt `< 1.000 ms` |
|---|---|---|---:|:---:|
| `CODE128_IMEI_01` | Code-128 | `359200010000101` | 36 | PASS |
| `CODE128_IMEI_02` | Code-128 | `359200010000102` | 62 | PASS |
| `CODE128_IMEI_03` | Code-128 | `359200010000103` | 55 | PASS |
| `CODE128_IMEI_04` | Code-128 | `353912345678901` | 43 | PASS |
| `CODE128_IMEI_05` | Code-128 | `353912345678902` | 51 | PASS |
| `CODE128_REC_06` | Code-128 | `REC-20261210-0001` | 76 | PASS |
| `CODE128_REC_07` | Code-128 | `REC-20261210-0002` | 53 | PASS |
| `CODE39_IMEI_08` | Code-39 | `359200010000108` | 56 | PASS |
| `CODE39_IMEI_09` | Code-39 | `359200010000109` | 66 | PASS |
| `CODE39_REC_10` | Code-39 | `REC-20261210-0010` | 38 | PASS |

### 2.2. ML Kit Text Recognition (OCR) — Cold start: `401 ms`

| Mã kịch bản | Bối cảnh ảnh thử nghiệm | Mã trích xuất chuẩn | Chốt 1 khung (ms) | Đồng thuận 2 khung (ms) | Đạt `< 1.000 ms` |
|---|---|---|---:|---:|:---:|
| `OCR_DIAL_LIGHT_01` | Màn `*#06#` nền sáng | `359200010000101` | 209 | 446 | PASS |
| `OCR_DIAL_DARK_02` | Màn `*#06#` nền tối | `359200010000102` | 177 | 424 | PASS |
| `OCR_GROUPED_03` | IMEI tách nhóm khoảng trắng | `359200010000103` | 286 | 531 | PASS |
| `OCR_HYPHEN_04` | Tem hộp gạch nối tương phản thấp | `359200010000104` | 232 | 506 | PASS |
| `OCR_SLASH_SV_05` | Định dạng `IMEI / 01` kèm `EID` | `353912345678901` | 263 | 500 | PASS |
| `OCR_DUAL_SIM_06` | Máy 2 SIM (`IMEI 1` & `IMEI 2`) | `353912345678902` | 262 | 496 | PASS |
| `OCR_FADED_STICKER_07` | Tem giấy mờ tương phản thấp | `359200010000107` | 193 | 459 | PASS |
| `OCR_TABLET_SIM_08` | Tablet SIM `iPad Air 5` nền tối | `359200010000108` | 193 | 448 | PASS |
| `OCR_RECEIPT_09` | Tem phiếu tiếp nhận `REC-*` | `REC-20261210-0009` | 147 | 432 | PASS |
| `OCR_CLEAN_10` | Cài đặt hệ thống chuẩn | `359200010000110` | 241 | 504 | PASS |

---

## 3. Lỗi nhỏ phát hiện & khắc phục ngay từ kiểm thử thiết bị thật (`1.25x` font scale)

Trong quá trình kiểm chứng sau `force-stop` ở trạng thái ngoại tuyến trên màn hình thực (`1220×2712`, `font_scale = 1.25x`), kiểm thử phát hiện 3 điểm giao diện nhỏ trên `InspectionQueueContent.kt` và đã vá triệt để:
1. Tiêu đề `"Phiếu đang lưu trên máy (1)"` bị cắt `"Phiếu đang lưu ..."` do `maxLines = 1` đứng cạnh nút `"Đồng bộ ngay"` -> nâng lên `maxLines = 2`.
2. Dòng `"IMEI: 359200001000002 · 25/25 mục"` bị cắt cuối khi đứng chung hàng với chip `"Chờ có mạng"` -> tách riêng full-width bên dưới (`maxLines = 2`) để luôn đọc trọn 15 số IMEI và tiến độ `25/25`.
3. Chặn lặp thẻ lỗi kết nối đỏ bên dưới thẻ nháp khi dải `"Đang ngoại tuyến · Kết nối mạng..."` phía trên đã hiển thị (`Single-Occurrence UI`).

---

## 4. Danh mục ảnh minh chứng Chương 4 (`docs/evidence/week9/`)

- **Mục 4.2.4 — Giao diện Ứng dụng Android Kỹ thuật viên (chụp thực tế trên Xiaomi Android 16):**
  1. `fig_4_2_4_android_login.png` — Đăng nhập bản Release R8 (ẩn panel debug, chỉ dành cho Kỹ thuật viên).
  2. `fig_4_2_4_android_queue_home.png` — Hàng đợi kiểm định (`PENDING_INSPECTION` đủ 4 ảnh góc, tìm kiếm, badge 3 tab, nút quét IMEI).
  3. `fig_4_2_4_android_scanner_camerax.png` — CameraX + ML Kit Quét mã vạch / Đọc chữ OCR + đèn pin + nhập thủ công.
  4. `fig_4_2_4_android_checklist_bm02.png` — Checklist 25 hạng mục `BM-02`, chọn linh kiện kho thủ công (`BAT-IP14P-01`), thanh tính điểm/hạng/giá live (`90/100 · Hạng B · 15.400.000 ₫`).
  5. `fig_4_2_4_android_ai_assistant.png` — Trợ lý AI Chatbot chẩn đoán sống trên máy thật (`IC-PMIC-338S-01 · Còn 14 cái · 650.000 ₫`).
  6. `fig_4_2_4_android_offline_room_sync.png` — Lưu nháp ngoại tuyến Room SQLite (`Chờ có mạng`) trên bản Release R8 (`REC-SEED-0002 · 92/100 · Hạng B`).
  7. `fig_4_2_4_android_refurbish.png` — Xác nhận thay thế linh kiện `REFURBISHING` (`REC-SEED-0029`, ẩn đơn giá vốn).
  8. `fig_4_2_4_android_warranty.png` — Chi tiết xử lý Bảo hành `IN_WARRANTY` (`WAR-SEED-0099-O1`, Stepper 4 bước, masking SĐT `******8083`).
- **Mục 4.3.3 — Biểu đồ & Bảng số liệu hiệu năng Android (Retina 2x):**
  9. `fig_4_3_3_android_scan_offline_metrics.png` — Tổng hợp độ trễ Barcode (`p95 = 76 ms`) / OCR (`p95 = 286 ms` & `531 ms`) `< 1.000 ms`, so sánh R8 Release APK (`64,01 MB`, khởi động `239 ms`) và kết quả đồng bộ Offline Room SQLite.
