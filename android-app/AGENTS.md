# android-app/AGENTS.md — Technician Android App Rules

Đọc cùng [AGENTS.md](../AGENTS.md). Mọi thay đổi trong `android-app/` phải tuân thủ quy ước dưới đây.

## 1. Cấu hình dự án & Tiền kiểm Gradle
- Namespace / Application ID: `com.hienvla05.deviceinspection` (`android-app/app/build.gradle.kts`).
- Stack: Kotlin `2.2.10`, Jetpack Compose (Material Design 3, BOM `2026.02.01`), `minSdk = 26`, `targetSdk/compileSdk = 37`, AGP `9.4.1`, Gradle Wrapper `gradlew.bat`.
- Tiền kiểm local & nhánh Git: giữ `android-app/local.properties` không bị theo dõi (`git check-ignore -v android-app/local.properties`); mỗi khi cập nhật `gradle/libs.versions.toml` hoặc `build.gradle.kts`, chạy `android-app\gradlew.bat -p android-app --refresh-dependencies` (hoặc `make test-android`) để đồng bộ thư viện trước khi build/test. **Lưu ý nhánh tạm dừng:** trước khi bắt đầu bất kỳ task `AND-*` nào, bắt buộc đọc `docs/STATE.md` (`Paused Branch Marker`) — nếu nhánh nền tảng Android (ví dụ `feat/and-004-006-foundation-auth` chứa `ksp`, `Room`, `Retrofit`, `CameraX`, `ML Kit`, `DataStore`) chưa merge vào `main` (vốn đang ở scaffold `AND-003`), phải checkout trực tiếp nhánh đó thay vì tách nhánh mới từ `main`.

## 2. Kiến trúc MVVM, Phân lớp & Chuẩn Thiết kế UI/UX
- `data/local/`: Room Database lưu cache danh mục 25 tiêu chí/linh kiện (`CachedCriteria`, `CachedPart`) và bản nháp ngoại tuyến (`InspectionDraft`, `DraftDetail` kèm `suggested_part_id` + đường dẫn ảnh lỗi cục bộ); WorkManager (`SyncWorker`) tự động upload ảnh trước rồi gửi `POST /api/v1/inspections` với `client_offline_id` duy nhất (`NFR-06`, `TR-03`).
- `data/remote/`: Retrofit + OkHttp Auth Interceptor + DTO bám sát `docs/specs/openapi.json` và JSON Envelope `{success, code, message, data}`.
- `ui/`: Jetpack Compose Material 3 tối ưu **thao tác một tay** tại bàn kỹ thuật (`NFR-05`, `minSdk = 26`).
- **Quy chuẩn Thiết kế & Audit UI/UX Android (`ui-ux-pro-max`, `design-taste-frontend`, `impeccable`, `break-ui`):** Trước khi thiết kế/code màn hình Compose (`AND-006..AND-017`), kết hợp `ui-ux-pro-max` (quy chuẩn UX mobile/tương phản) + `design-taste-frontend` (thống nhất token/card/radius/typography, không dùng tím/lavender mặc định) + `impeccable` (`reference/android.md` và `reference/audit.native.md`: vùng chạm tối thiểu `48x48dp` cách nhau `>= 8dp`, Material 3 color roles hỗ trợ sáng/tối, cỡ chữ `sp`, hỗ trợ predictive Back & `windowInsets`, dùng `Snackbar` đúng chỗ); đồng thời rà soát trường hợp tên máy/linh kiện dài, danh sách rỗng hoặc hết hàng (`break-ui`).
- **Chuẩn Ngôn ngữ, Giọng văn UX & Sạch mã nội bộ trên Compose UI (BẮT BUỘC):**
  - **Ưu tiên tiếng Việt tự nhiên 100%:** Mọi tiêu đề, nút bấm, Snackbar, chip trạng thái, danh mục kiểm định và cảnh báo phải viết bằng tiếng Việt thuần nhất; chỉ giữ tiếng Anh cho thuật ngữ chuyên ngành/phần cứng quen thuộc với kỹ thuật viên (`IMEI`, `Serial`, `QR`, `OCR`, `IC`, `Mainboard`, `RAM`, `GB`, `mAh`, tên hãng/model/linh kiện gốc).
  - **Văn phong thao tác một tay — ngắn gọn, dứt khoát & không trùng lặp (Single-Occurrence UI):** Hướng dẫn tại bàn kỹ thuật phải siêu súc tích, tập trung thẳng vào hành động (ví dụ: *"Quét IMEI trên máy để mở phiếu kiểm định"*, *"Hết hàng trong kho"*, *"Chọn linh kiện cần thay thế"*). Áp dụng nguyên tắc **1 thông tin = 1 vị trí**: không lặp chip trạng thái giữa TopAppBar và Card đầu tiên, không gắn banner/hộp giải thích lặp lại nhãn nút đã rõ nghĩa, không lặp cùng 1 thông báo ở trạng thái lỗi/rỗng, và tuyệt đối không phơi chuỗi token/hash rút gọn hay ID kỹ thuật lên màn hình.
  - **Cấm hiển thị mã nội bộ hệ thống lên màn hình ứng dụng:** Tuyệt đối KHÔNG phơi ra giao diện:
    - Mã vai trò (`TECHNICIAN`), mã trạng thái CSDL (`PENDING_INSPECTION`, `INSPECTING`, `REFURBISHING`, `IN_WARRANTY`), hoặc mã kết quả (`PASS`, `DEGRADED`, `FAIL_REPLACE`) -> luôn ánh xạ sang tiếng Việt (**Kỹ thuật viên**, **Chờ kiểm định**, **Đạt chuẩn**, **Giảm chất lượng**, **Cần thay linh kiện**).
    - Tên trường API/CSDL/Room (`suggested_part_id`, `client_offline_id`, `stock_quantity = 0`, `device_id`) hay mã lỗi HTTP thô (`HTTP 409`) -> luôn đổi sang thông báo nghiệp vụ dễ hiểu (*"Máy này đã có kỹ thuật viên khác nhận kiểm định."*).
    - Mã WBS & mã quy tắc ĐATN (`AND-007`, `BM-02`, `BR-03`, `TR-02`, `NFR-05`, `UC02`). *(Các mục kỹ thuật phục vụ debug LAN nếu cần chỉ để ở bản debug gọn gàng, không trộn vào câu chữ nghiệp vụ chính).*
- Lưu ý: Khi bật R8/minify ở release build (`AND-018`), cập nhật `app/src/main/keepRules/rules.keep` bảo vệ Retrofit, Room, Gson/Moshi/Kotlinx Serialization và ML Kit.

## 3. Giới hạn vai trò & Quy tắc nghiệp vụ Android
1. **Chỉ dành riêng cho `TECHNICIAN` (`A2`):** Màn hình Login kiểm tra trường `role == "TECHNICIAN"`; từ chối `ADMIN` và `SALESPERSON` (nhân viên quầy thao tác `BM-01` trên Web Dashboard).
2. **Nhận máy nguyên tử (`TR-02`):** Chọn máy từ hàng đợi `PENDING_INSPECTION` (hoặc quét CameraX + ML Kit Barcode/OCR `< 1s`) phải gọi `POST /api/v1/devices/{device_id}/start-inspection` (`-> INSPECTING`) để khóa không cho thợ thứ hai kiểm trùng.
3. **Chọn linh kiện độc lập với AI (`A3`):** Trên mọi hạng mục đánh dấu `FAIL_REPLACE`, Technician BẮT BUỘC có **Bộ chọn linh kiện kho tương thích** lấy từ Room/API (`suggested_part_id`), hoạt động đầy đủ ngay cả khi không dùng hoặc tắt AI Chatbot.
4. **Đồng bộ công thức chấm điểm (`BR-03`):** Hàm tính `OverallScore`, `OverallGrade` và `SuggestedPrice` preview trên Kotlin phải có JUnit test dùng chung bộ vector `scoring_test_vectors.json` với Backend Python (`AND-010`).
5. **Hoàn thiện luồng sau kiểm định:** Bao gồm màn hình Trợ lý AI Chatbot (thẻ tồn kho, cảnh báo `stock_quantity = 0`, nút điền nhanh `suggested_part_id`, banner Fallback), màn hình `REFURBISHING` xác nhận thay xong (`POST /complete-refurbish`), và màn hình xử lý phiếu bảo hành (`UC05`).

## 4. Lệnh kiểm chứng
- Chạy `make test-android` (`android-app\gradlew.bat -p android-app testDebugUnitTest assembleDebug`) sau mỗi chỉnh sửa Kotlin/Gradle.
