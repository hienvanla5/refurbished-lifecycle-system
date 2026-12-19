# android-app/AGENTS.md — Technician Android App Rules

Đọc cùng [AGENTS.md](../AGENTS.md). Mọi thay đổi trong `android-app/` phải tuân thủ quy ước dưới đây.

## 1. Cấu hình dự án, Release HTTPS & Tiền kiểm Gradle
- Namespace / Application ID: `com.hienvla05.deviceinspection` (`android-app/app/build.gradle.kts`).
- Stack: Kotlin `2.2.10`, Jetpack Compose (Material Design 3, BOM `2026.02.01`), `minSdk = 26`, `targetSdk/compileSdk = 37`, AGP `9.4.1`, Gradle Wrapper `gradlew.bat`.
- Tiền kiểm local & nhánh Git: luôn đọc `docs/STATE.md` trước khi chuyển nhánh (`main` đã chứa đầy đủ ứng dụng Android Tuần 10); giữ `android-app/local.properties`, `keystore.properties`, `*.jks`, `*.p12` bị `.gitignore` chặn (`git check-ignore -v`). Mỗi khi cập nhật `gradle/libs.versions.toml` hoặc `build.gradle.kts`, chạy `make test-android` để đồng bộ thư viện.
- **Kỷ luật Build Release & Kết nối Cloud (`IMP-15`):**
  - Truyền URL Production qua `make build-android-release API_BASE_URL=https://<domain>/` (hoặc `-PapiBaseUrl=https://<domain>/`).
  - Bản `assembleRelease` **bắt buộc từ chối** `apiBaseUrl` dùng `http://` hoặc `10.0.2.2`/`127.0.0.1` (trừ khi bật cờ tường minh `-PallowLocalRelease=true` để test cục bộ); khi thiếu scheme ở Release phải mặc định `https://`.
  - Giữ `0` quyền `READ/WRITE_EXTERNAL_STORAGE` (chỉ dùng `CAMERA`, `INTERNET`, `ACCESS_NETWORK_STATE`, `FileProvider` & Android Photo Picker), bật `allowBackup="false"`, `cleartextTrafficPermitted="false"` và R8 (`app/src/main/keepRules/rules.keep` bảo vệ 100% DTO `@SerializedName`, Retrofit, Room, WorkManager, CameraX, ML Kit).

## 2. Kiến trúc MVVM, Độ bền Offline & Chuẩn Thiết kế UI/UX
- `data/local/` & `data/sync/` (**Độ bền Offline bắt buộc — `IMP-12`, `IMP-13`**):
  - Room Database lưu cache 25 tiêu chí/linh kiện (`CachedCriteria`, `CachedPart`) và bản nháp ngoại tuyến (`InspectionDraft`, `DraftDetail` kèm `suggested_part_id` + đường dẫn ảnh lỗi cục bộ).
  - **Đồng bộ đa máy không bỏ sót (`IMP-12`):** `InspectionSyncWorker` khi chạy nền qua WorkManager **bắt buộc đồng bộ toàn bộ hàng đợi bản nháp `PENDING` (`targetDeviceId = null`)** — TUYỆT ĐỐI không enqueue `ExistingWorkPolicy.REPLACE` gắn 1 `target_device_id` đơn lẻ làm rơi máy kiểm định trước đó.
  - **Ảnh lỗi chờ đồng bộ bền vững (`IMP-13`):** `DefectPhotoCompressor` bắt buộc lưu ảnh lỗi chờ upload trong **`context.filesDir/pending_defect_photos`** (khai báo trong `res/xml/file_paths.xml`) và chỉ xóa sau khi upload thành công — TUYỆT ĐỐI không lưu vào `cacheDir` dễ bị Android OS xóa khi thiếu bộ nhớ.
- `data/remote/`: Retrofit + OkHttp Auth Interceptor + DTO (`@SerializedName` đầy đủ) bám sát `docs/specs/openapi.json` và JSON Envelope `{success, code, message, data}`. Giữ `OkHttp connectTimeout >= 12s` (`RetrofitClientFactory.kt`) để ổn định TLS qua mạng 4G/5G gọi tới AWS EC2.
- `ui/`: Jetpack Compose Material 3 tối ưu **thao tác một tay** tại bàn kỹ thuật (`NFR-05`, `minSdk = 26`).
- **Quy chuẩn Thiết kế & Audit UI/UX Android (`ui-ux-pro-max`, `design-taste-frontend`, `impeccable`, `break-ui`):** Áp dụng `ui-ux-pro-max` + `design-taste-frontend` (không dùng tím/lavender mặc định) + `impeccable` (`reference/android.md` và `reference/audit.native.md`: vùng chạm tối thiểu `48x48dp` cách nhau `>= 8dp`, Material 3 color roles, cỡ chữ `sp`, hỗ trợ predictive Back & `windowInsets`, dùng `Snackbar` đúng chỗ); stress-test dữ liệu dài/rỗng/hết hàng (`break-ui`) ở cả `font_scale = 1.25`.
- **Chuẩn Ngôn ngữ, Giọng văn UX & Sạch mã nội bộ trên Compose UI (BẮT BUỘC):**
  - **Ưu tiên tiếng Việt tự nhiên 100%:** Chỉ giữ tiếng Anh cho thuật ngữ chuyên ngành/phần cứng quen thuộc (`IMEI`, `Serial`, `QR`, `OCR`, `IC`, `Mainboard`, `RAM`, `GB`, `mAh`, tên hãng/model/linh kiện gốc).
  - **Văn phong thao tác một tay — ngắn gọn, dứt khoát & không trùng lặp (Single-Occurrence UI):** Áp dụng nguyên tắc **1 thông tin = 1 vị trí**; cấm hiển thị mã vai trò (`TECHNICIAN`), mã trạng thái CSDL (`PENDING_INSPECTION`, `INSPECTING`, `REFURBISHING`, `LOCKED`, `IN_WARRANTY`), mã kết quả (`PASS`, `DEGRADED`, `FAIL_REPLACE`), tên cột API/Room, mã lỗi HTTP thô hoặc mã WBS/Rule (`AND-xxx`, `IMP-xx`, `BM-02`, `BR-03`).

## 3. Giới hạn vai trò & Quy tắc nghiệp vụ Android
1. **Chỉ dành riêng cho `TECHNICIAN` (`A2`):** Màn hình Login kiểm tra trường `role == "TECHNICIAN"`; từ chối `ADMIN` và `SALESPERSON` (nhân viên quầy thao tác `BM-01` trên Web Dashboard).
2. **Nhận máy nguyên tử (`TR-02`):** Chọn máy từ hàng đợi `PENDING_INSPECTION` (hoặc quét CameraX + ML Kit Barcode/OCR `< 1s`) gọi `POST /api/v1/devices/{device_id}/start-inspection` (`-> INSPECTING`) để khóa không cho thợ thứ hai kiểm trùng.
3. **Chọn linh kiện độc lập với AI (`A3`):** Trên mọi hạng mục đánh dấu `FAIL_REPLACE`, Technician BẮT BUỘC có **Bộ chọn linh kiện kho tương thích** lấy từ Room/API (`suggested_part_id`), hoạt động đầy đủ ngay cả khi không dùng hoặc tắt AI Chatbot.
4. **Đồng bộ công thức chấm điểm (`BR-03`):** Hàm tính `OverallScore`, `OverallGrade` và `SuggestedPrice` preview trên Kotlin phải có JUnit test dùng chung bộ vector `scoring_test_vectors.json` với Backend Python (`88 -> 96` giữ Hạng B khi hoàn `8` điểm pin `CK08`).
5. **Hoàn thiện luồng sau kiểm định & In tem kiểm định (`H01` Mục 7a, `IMP-14`):**
   - Màn hình Trợ lý AI Chatbot (thẻ tồn kho, cảnh báo `stock_quantity = 0`, nút điền nhanh `suggested_part_id`, banner Fallback `< 5s`).
   - Màn hình `REFURBISHING` xác nhận thay xong (`POST /complete-refurbish`), **tuyệt đối ẩn `unit_cost_snapshot`** trên giao diện kỹ thuật viên.
   - Màn hình xử lý phiếu bảo hành (`UC05`, ghi chú đóng phiếu tối thiểu 15 ký tự).
   - **Xem & In tem kiểm định chỉ đọc (`IMP-14`):** Với máy đã khóa (`LOCKED` / `READY_FOR_SALE`), cho phép KTV mở hộp thoại tem QR từ `GET /api/v1/devices/{id}/qr-label` và in/xuất PDF qua Android `PrintManager` — **chỉ đọc, tuyệt đối không đổi trạng thái máy** (`POST /mark-ready` vẫn thuộc quyền `SALESPERSON`/`ADMIN` theo `BR-04`).

## 4. Lệnh kiểm chứng
- Kiểm thử Debug sau mỗi chỉnh sửa Kotlin/Gradle: `make test-android` (`testDebugUnitTest assembleDebug`).
- Đóng gói & Kiểm định Release APK trỏ HTTPS thật: `make build-android-release API_BASE_URL=https://<domain>/` và `make verify-android-release`.
