# android-app/AGENTS.md — Technician Android App Rules

Đọc cùng [AGENTS.md](../AGENTS.md). Mọi thay đổi trong `android-app/` phải tuân thủ quy ước dưới đây.

## 1. Cấu hình dự án & Tiền kiểm Gradle
- Namespace / Application ID: `com.hienvla05.deviceinspection` (`android-app/app/build.gradle.kts`).
- Stack: Kotlin `2.2.10`, Jetpack Compose (Material Design 3, BOM `2026.02.01`), `minSdk = 26`, `targetSdk/compileSdk = 37`, AGP `9.4.1`, Gradle Wrapper `gradlew.bat`.
- Tiền kiểm local: giữ `android-app/local.properties` không bị theo dõi (`git check-ignore -v android-app/local.properties`); mỗi khi cập nhật `gradle/libs.versions.toml` hoặc `build.gradle.kts`, chạy `android-app\gradlew.bat -p android-app --refresh-dependencies` (hoặc `make test-android`) để đồng bộ thư viện trước khi build/test.

## 2. Kiến trúc MVVM, Phân lớp & Chuẩn Thiết kế UI/UX
- `data/local/`: Room Database lưu cache danh mục 25 tiêu chí/linh kiện (`CachedCriteria`, `CachedPart`) và bản nháp ngoại tuyến (`InspectionDraft`, `DraftDetail` kèm `suggested_part_id` + đường dẫn ảnh lỗi cục bộ); WorkManager (`SyncWorker`) tự động upload ảnh trước rồi gửi `POST /api/v1/inspections` với `client_offline_id` duy nhất (`NFR-06`, `TR-03`).
- `data/remote/`: Retrofit + OkHttp Auth Interceptor + DTO bám sát `docs/specs/openapi.json` và JSON Envelope `{success, code, message, data}`.
- `ui/`: Jetpack Compose Material 3 tối ưu **thao tác một tay** tại bàn kỹ thuật (`NFR-05`, `minSdk = 26`).
- **Bắt buộc dùng Skill `design-taste-frontend` cho các task UI/UX Android:** Trước khi thiết kế hoặc xây dựng màn hình/component Compose (`AND-006..AND-017`), bắt buộc đọc `C:\Users\Lenovo\.gemini\config\skills\design-taste-frontend\SKILL.md` để áp dụng các nguyên tắc tạo hình hệ thống (nhất quán color token/card/radius/typography, tương phản cao, loại bỏ văn bản dư thừa và layout rỗng, phản hồi xúc giác/trạng thái tức thì, không dùng bảng màu tím/lavender mặc định của template) kết hợp với chuẩn Material Design 3 và kích thước vùng chạm thân thiện một tay.
- Lưu ý: Khi bật R8/minify ở release build (`AND-018`), cập nhật `app/src/main/keepRules/rules.keep` bảo vệ Retrofit, Room, Gson/Moshi/Kotlinx Serialization và ML Kit.

## 3. Giới hạn vai trò & Quy tắc nghiệp vụ Android
1. **Chỉ dành riêng cho `TECHNICIAN` (`A2`):** Màn hình Login kiểm tra trường `role == "TECHNICIAN"`; từ chối `ADMIN` và `SALESPERSON` (nhân viên quầy thao tác `BM-01` trên Web Dashboard).
2. **Nhận máy nguyên tử (`TR-02`):** Chọn máy từ hàng đợi `PENDING_INSPECTION` (hoặc quét CameraX + ML Kit Barcode/OCR `< 1s`) phải gọi `POST /api/v1/devices/{device_id}/start-inspection` (`-> INSPECTING`) để khóa không cho thợ thứ hai kiểm trùng.
3. **Chọn linh kiện độc lập với AI (`A3`):** Trên mọi hạng mục đánh dấu `FAIL_REPLACE`, Technician BẮT BUỘC có **Bộ chọn linh kiện kho tương thích** lấy từ Room/API (`suggested_part_id`), hoạt động đầy đủ ngay cả khi không dùng hoặc tắt AI Chatbot.
4. **Đồng bộ công thức chấm điểm (`BR-03`):** Hàm tính `OverallScore`, `OverallGrade` và `SuggestedPrice` preview trên Kotlin phải có JUnit test dùng chung bộ vector `scoring_test_vectors.json` với Backend Python (`AND-010`).
5. **Hoàn thiện luồng sau kiểm định:** Bao gồm màn hình Trợ lý AI Chatbot (thẻ tồn kho, cảnh báo `stock_quantity = 0`, nút điền nhanh `suggested_part_id`, banner Fallback), màn hình `REFURBISHING` xác nhận thay xong (`POST /complete-refurbish`), và màn hình xử lý phiếu bảo hành (`UC05`).

## 4. Lệnh kiểm chứng
- Chạy `make test-android` (`android-app\gradlew.bat -p android-app testDebugUnitTest assembleDebug`) sau mỗi chỉnh sửa Kotlin/Gradle.
