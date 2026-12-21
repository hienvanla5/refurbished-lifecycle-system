# Báo cáo Minh chứng Triển khai Thực tế AWS EC2, Namecheap HTTPS & APK 4G (`Stage 5` · `IMP-20`..`IMP-24`)

> **Thời điểm xác minh:** `2026-12-21` (UTC+7)  
> **Tên miền Production:** `https://refurbcheck.store` (Namecheap DNS `A Record @ -> 52.65.131.136`)  
> **Máy chủ Cloud:** AWS EC2 `t3.micro` (`2 vCPU`, `1 GiB RAM` + `2,0 GiB Swapfile`, `20 GiB EBS gp3`, Ubuntu `24.04.5 LTS`, `/opt/refurbcheck`)

---

## 1. Hạ tầng AWS EC2, Bảo mật Mạng & Chứng chỉ Let's Encrypt (`IMP-20`..`IMP-22`)

| Hạng mục kiểm chứng | Kết quả thực đo trên Production | Trạng thái |
|---|---|---|
| **Hạ tầng EC2 & Swap** | Ubuntu `24.04.5 LTS`, Docker `29.10.2`, Compose `v5.8.1`, RAM dùng `608 MiB / 909 MiB`, Swap `267 MiB / 2,0 GiB`, ổ đĩa `6,5 GiB / 19 GiB` (`36%`) | **PASS** |
| **Security Group tối thiểu** | Mở công khai `80`/`443`, SSH `22`; quét từ ngoài Internet xác nhận cổng `5432` (PostgreSQL) và `8000` (FastAPI) đều **đóng** | **PASS** |
| **Chứng chỉ SSL Let's Encrypt** | `CN = refurbcheck.store`, `Issuer = Let's Encrypt (YE2)`, giao thức `TLSv1.3` (`TLS_AES_256_GCM_SHA384`), hiệu lực đến **`2027-03-21`**; symlink `/etc/nginx/ssl/*.pem -> /etc/letsencrypt/live/refurbcheck.store/*.pem` | **PASS** |
| **Container Health & Tự động hóa** | `3/3` container `healthy` (`refurbished_prod_postgres`, `refurbished_prod_backend`, `refurbished_prod_nginx`); `certbot renew --dry-run` PASS; `root crontab` chạy gia hạn SSL `03:30` (`nginx -s reload`) & sao lưu `02:00` (`scripts/backup_prod.sh`) | **PASS** |
| **Sao lưu & Kiểm chứng SHA-256** | Đã chạy sao lưu đầu tiên trên EC2: `db_*.sql.gz` (`265 KB`) + `uploads_*.tar.gz` (`195 KB`), `sha256sum -c backup_*.sha256` đạt `OK` | **PASS** |

---

## 2. Kiểm thử Sống qua HTTPS Thực (`IMP-23`)

| Kịch bản kiểm chứng trên `https://refurbcheck.store` | Kết quả thực đo | Trạng thái |
|---|---|---|
| **HTTP → HTTPS & Ẩn Swagger** | `http://refurbcheck.store/` trả `301 -> https://refurbcheck.store/`; `/docs` trả `404` (`ENABLE_API_DOCS=false`); đủ `6/6` Security Headers; `Server: nginx` ẩn phiên bản | **PASS** |
| **Tập dữ liệu PI 4.2 trên EC2** | `120` thiết bị (`>=100`), `220` phiếu kiểm định (`>=200`), `5.500` chi tiết, `56` linh kiện (`>=50`), `120` tương thích, `54` hóa đơn, `60` phiếu bảo hành (`>=50`), `490` nhật ký đối soát | **PASS** |
| **E2E Bảng 4.1 (`--verify-tls`)** | **`6/6` kịch bản PASS** trong `12.001,65 ms` (xem chi tiết tại [`e2e_table_4_1_report.md`](./e2e_table_4_1_report.md)), `0` khóa & `0` giá trị PII rò rỉ trên `/api/v1/public/trace/*` | **PASS** |
| **3 Triggers `BR-04` trên DB sống** | Chặn `UPDATE`/`DELETE` thành công trên cả `3/3` bảng (`inspection_records`, `inspection_details`, `replacement_history`) với hồ sơ đã khóa | **PASS** |
| **Tem QR chỉ đọc cho KTV (`H01` Mục 7a)** | `GET /api/v1/devices/{id}/qr-label` với `TECHNICIAN` trả `200`, `can_mark_ready = false`, `public_trace_url` trỏ đúng `https://refurbcheck.store/trace/...`; `POST /mark-ready` bị chặn `403` | **PASS** |
| **AI Chatbot Live (`NFR-07`)** | Google Gemini `gemini-3.5-flash-lite` qua Function Calling (`tool_calls_count = 1`) trả lời sống trong **`2.970,85 ms < 5.000 ms`** (`fallback = False`, gợi ý đúng `SCR-IP14P-01`, `0%` bịa mã); khi gặp độ trễ vượt trần `5,0s`, Fallback PostgreSQL tự kích hoạt tại `5.058,71 ms` và vẫn trả đúng `BAT-IP14P-01` | **PASS** |
| **Nginx Rate Limit (`429`)** | Gửi đồng thời `24` yêu cầu vào `/api/v1/public/trace/...` → `12 × 404` + `12 × 429`, header `Retry-After: 5`, phản hồi JSON Envelope tiếng Việt | **PASS** |
| **Trình duyệt Chromium thật (không bỏ qua SSL)** | Playwright kiểm chứng `/trace/<qr>` ở Mobile `390×844` (`HTTP 200`, `0px` tràn ngang, `0` lỗi Console/SSL) và `/login` ở Desktop `1440×900` (`HTTP 200`, `0` lỗi) | **PASS** |

---

## 3. Đóng gói & Ký số `app-release.apk` trỏ AWS EC2 (`IMP-24`)

- **Cấu hình bản dựng:** `API_BASE_URL = "https://refurbcheck.store/"` (xác minh trong `BuildConfig.java` Release và qua `VerifyReleaseApiUrlTask`).
- **Kết quả kiểm định 4 lớp (`scripts/verify_android_release_apk.py` → `OVERALL_PASSED=True`):**
  - Dung lượng & cấu trúc: **`64,05 MB`**, `1` `classes.dex`, `minSdk = 26`, `targetSdk = 37`, `debuggable = False`, `0` quyền Storage.
  - Chữ ký số (`apksigner`): `v2 = True`, `v3 = True`, `RSA 2048-bit`, `is_debug = False`, `CN = RefurbCheck Release, O = ICTU DATN`.
  - Căn chỉnh bộ nhớ (`zipalign -c -p 4`): **`True`**.
  - Tối ưu R8: **`286` lớp UI obfuscated**, bảo toàn `4/4` lớp lõi (`InspectionApiService`, `RefurbCheckDatabase_Impl`, `InspectionSyncWorker`, `LoginTokenPayloadDto`).
- **Tình trạng cài máy thật & test 4G (`IMP-24`):** Đã gỡ sạch `adb reverse`; bước cài qua `adb install` bị HyperOS yêu cầu bấm **Cho phép** trực tiếp trên màn hình điện thoại Xiaomi `24069RA21C`, nên bước nghiệm thu 4G & quét tem QR bằng điện thoại thứ 2 được bàn giao cho sinh viên xác nhận trực tiếp trên máy thật.
