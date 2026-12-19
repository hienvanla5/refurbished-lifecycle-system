# Acceptance Criteria (`Given / When / Then`)

> Đồng bộ từ `docs/Phân Rã Công Việc ĐATN - Refurbished Device Lifecycle & Inspection System.xlsx` (`Acceptance Criteria` — `75` kịch bản).

## `RDL-01-US-001` (3 kịch bản)

| AC ID | Scenario Type | Given | When | Then | Test Data | Severity |
|---|---|---|---|---|---|---|
| `RDL-01-US-001-TC-01` | Luồng thành công | PostgreSQL trống chưa có bảng | Chạy script migration Alembic khởi tạo schema | Tạo đủ 14 bảng (có suggested_part_id), Partial Unique IMEI, 13 chỉ mục nghiệp vụ và 3 Triggers khóa bất biến | DDL sửa đổi (Mục 3.2.3 & 3.2.4) | Cao |
| `RDL-01-US-001-TC-02` | Toàn vẹn dữ liệu | Thiết bị đã có phiếu kiểm định hoặc hóa đơn tham chiếu | Thực hiện lệnh DELETE vật lý trên bảng devices hoặc spare_parts | PostgreSQL từ chối xóa do ràng buộc ON DELETE RESTRICT | device_id đang được tham chiếu | Cao |
| `RDL-01-US-001-TC-03` | Tính bất biến 3 bảng (BR-04) | Phiếu inspection_records có is_locked = TRUE kèm dữ liệu ở 2 bảng con | Thực thi SQL UPDATE/DELETE trên cả 3 bảng: inspection_records, inspection_details, replacement_history | Cả 3 Trigger PostgreSQL kích hoạt ngoại lệ chặn thay đổi/xóa dữ liệu ở cả cha lẫn 2 bảng con | record_id đã is_locked=TRUE | Cao |

## `RDL-01-US-002` (2 kịch bản)

| AC ID | Scenario Type | Given | When | Then | Test Data | Severity |
|---|---|---|---|---|---|---|
| `RDL-01-US-002-TC-01` | Luồng thành công | Mã nguồn Backend có config .env, Exception Handler và Dockerfile | Khởi chạy FastAPI và build Docker image | GET /docs hiển thị Swagger UI; lỗi validation trả về JSON Envelope 4 trường đúng mã HTTP Bảng 3.8 | Payload lỗi Pydantic (422) | Cao |
| `RDL-01-US-002-TC-02` | Chuẩn hóa API | Backend phát sinh lỗi nghiệp vụ (409) hoặc lỗi thiếu quyền (403) | Global Exception Handler bắt ngoại lệ | Trả về cấu trúc {success: false, code, message, errors} đồng nhất | HTTP 403/409 test | Trung bình |

## `RDL-01-US-003` (2 kịch bản)

| AC ID | Scenario Type | Given | When | Then | Test Data | Severity |
|---|---|---|---|---|---|---|
| `RDL-01-US-003-TC-01` | Luồng thành công | Khung Web React 19 + Ant Design 6 + Axios Interceptor đã cấu hình | Chạy npm run build và mở app trong trình duyệt | Build không lỗi; request mang Bearer token; lỗi 401 tự động điều hướng về màn hình Login | web-frontend dev/build | Cao |
| `RDL-01-US-003-TC-02` | Phân tách vùng Web | Người dùng chưa đăng nhập mở /trace/:qrCode vs /admin | Truy cập cả 2 đường dẫn | /trace/:qrCode mở công khai không sidebar quản trị; /admin chuyển về trang Đăng nhập | Route public vs protected | Cao |

## `RDL-01-US-004` (2 kịch bản)

| AC ID | Scenario Type | Given | When | Then | Test Data | Severity |
|---|---|---|---|---|---|---|
| `RDL-01-US-004-TC-01` | Luồng thành công | Android Kotlin/Compose đã thêm CameraX, ML Kit, Room DB, Retrofit | Sync Gradle và biên dịch ứng dụng trên API 26+ | Biên dịch sạch sẽ không xung đột phiên bản; OkHttp Auth Interceptor chèn JWT vào header | android-app Gradle build | Cao |
| `RDL-01-US-004-TC-02` | Tương thích API 26 | Thiết bị chạy Android 8.0 (API 26) | Khởi chạy khung ứng dụng Compose M3 | Giao diện hiển thị chuẩn, điều hướng các màn hình không crash | Emulator/Device API 26 | Cao |

## `RDL-01-US-005` (3 kịch bản)

| AC ID | Scenario Type | Given | When | Then | Test Data | Severity |
|---|---|---|---|---|---|---|
| `RDL-01-US-005-TC-01` | Luồng thành công | Tài khoản is_active=true và đúng mật khẩu | Đăng nhập trên Web (Admin/Salesperson) hoặc Android (Technician) | Nhận JWT Access Token và vào đúng không gian làm việc theo vai trò | username, password hợp lệ | Cao |
| `RDL-01-US-005-TC-02` | Không có quyền nền tảng | Tài khoản SALESPERSON đăng nhập trên Android App hoặc TECHNICIAN vào Web Admin | Gửi thông tin đăng nhập | Bị từ chối truy cập với thông báo sai nền tảng/vai trò phù hợp | SALESPERSON trên Android | Cao |
| `RDL-01-US-005-TC-03` | Không có quyền API | Technician giữ JWT hợp lệ gọi POST /api/v1/inspections/{id}/lock | Middleware RBAC kiểm tra | Trả về HTTP 403 Forbidden | JWT role TECHNICIAN | Cao |

## `RDL-01-US-006` (2 kịch bản)

| AC ID | Scenario Type | Given | When | Then | Test Data | Severity |
|---|---|---|---|---|---|---|
| `RDL-01-US-006-TC-01` | Luồng thành công | Admin đang đăng nhập trên Web Dashboard | Tạo mới hoặc khóa tài khoản nhân sự | Admin tạo/sửa/khóa nhân sự hợp lệ; phân cấp Quản trị gốc (ROOT_ADMIN_USERNAME) bảo vệ chặn Quản trị ủy quyền sửa/khóa Admin khác (403) và chặn tự khóa/hạ quyền Admin cuối (409). | username mới / is_active=false | Trung bình |
| `RDL-01-US-006-TC-02` | Không có quyền | Salesperson gọi GET/POST /api/v1/users | Middleware RBAC kiểm tra | Từ chối với HTTP 403 Forbidden | JWT role SALESPERSON | Trung bình |

## `RDL-02-US-001` (3 kịch bản)

| AC ID | Scenario Type | Given | When | Then | Test Data | Severity |
|---|---|---|---|---|---|---|
| `RDL-02-US-001-TC-01` | Luồng thành công (USB Scan) | Salesperson mở Form BM-01 trên Web, con trỏ ở ô IMEI 1 | Quét mã vạch bằng đầu đọc USB (gửi 15 số + Enter) | Nhận đúng 15 chữ số IMEI, tự chuyển focus hợp lệ và lưu phiếu REC-YYYYMMDD-XXXX (HTTP 201) | IMEI 15 số từ scanner USB | Cao |
| `RDL-02-US-001-TC-02` | Thu mua lại IMEI cũ (BR-01) | IMEI 1 từng bán ra (SOLD) hoặc từng trả khách (RETURNED_TO_SELLER) trước đây | Salesperson tạo phiếu tiếp nhận mới với IMEI 1 này | Partial Unique Index cho phép tiếp nhận lượt mới thành công mà không báo trùng | IMEI đã SOLD ở lượt cũ | Cao |
| `RDL-02-US-001-TC-03` | Ngoại lệ trùng đang xử lý | IMEI 1 đang ở trạng thái INSPECTING hoặc WAITING_APPROVAL | Salesperson cố tạo hồ sơ tiếp nhận mới cùng IMEI 1 | Backend chặn với HTTP 409 Conflict báo hồ sơ thiết bị đang trong quy trình xử lý | IMEI đang INSPECTING | Cao |

## `RDL-02-US-002` (2 kịch bản)

| AC ID | Scenario Type | Given | When | Then | Test Data | Severity |
|---|---|---|---|---|---|---|
| `RDL-02-US-002-TC-01` | Luồng thành công | Hồ sơ tiếp nhận tải đủ 4 ảnh FRONT, BACK, LEFT_EDGE, RIGHT_EDGE | Gửi upload qua POST /devices/{id}/images và xác nhận tiếp nhận | Lưu 4 ảnh vào /app/uploads & device_images; máy đủ điều kiện vào hàng đợi PENDING_INSPECTION | 4 tệp ảnh JPG/PNG | Cao |
| `RDL-02-US-002-TC-02` | Chặn thiếu 4 ảnh phía Server | Thiết bị mới tải lên 3/4 ảnh góc (thiếu RIGHT_EDGE) | Gọi xác nhận đưa vào hàng đợi hoặc xem hàng đợi PENDING_INSPECTION của Technician | Backend từ chối xác nhận (HTTP 400/422) và chưa hiển thị máy sang hàng đợi kỹ thuật | Thiếu ảnh RIGHT_EDGE | Cao |

## `RDL-02-US-003` (2 kịch bản)

| AC ID | Scenario Type | Given | When | Then | Test Data | Severity |
|---|---|---|---|---|---|---|
| `RDL-02-US-003-TC-01` | Luồng thành công | Hệ thống có thiết bị qua nhiều bước vòng đời | Lọc theo status hoặc tìm theo IMEI/Serial trên Web | Trả danh sách phân trang < 200ms; màn chi tiết dựng đủ dòng thời gian tổng hợp từ các bảng | status, IMEI keyword | Cao |
| `RDL-02-US-003-TC-02` | Bảo vệ PII nội bộ | Xem GET /api/v1/devices/{id} trên Web Dashboard | Mở hồ sơ chi tiết thiết bị | Hiển thị ảnh 4 góc và tự động masking SĐT/CCCD người bán (vd: ***2345) | Dữ liệu Seller có CCCD & SĐT | Cao |

## `RDL-03-US-001` (2 kịch bản)

| AC ID | Scenario Type | Given | When | Then | Test Data | Severity |
|---|---|---|---|---|---|---|
| `RDL-03-US-001-TC-01` | Luồng thành công & Khóa nhận máy | Thiết bị đang PENDING_INSPECTION (đủ 4 ảnh) | Technician dùng CameraX/ML Kit quét mã vạch IMEI và mở máy | Giải mã < 1s; gọi POST /start-inspection chuyển ngay sang INSPECTING | Tem mã vạch IMEI | Cao |
| `RDL-03-US-001-TC-02` | Luồng rẽ nhánh OCR & Chống trùng thợ | Mã vạch mờ hoặc máy đã được Technician A chuyển sang INSPECTING | Tech A chuyển chế độ OCR đọc màn hình / Tech B bấm nhận cùng máy | OCR đọc đúng 15 số < 1s; Tech B bị chặn nhận trùng với HTTP 409 Conflict | Ảnh màn hình IMEI / 2 Tech | Cao |

## `RDL-03-US-002` (2 kịch bản)

| AC ID | Scenario Type | Given | When | Then | Test Data | Severity |
|---|---|---|---|---|---|---|
| `RDL-03-US-002-TC-01` | Chọn linh kiện không cần AI | Technician đánh dấu CK08 = FAIL_REPLACE khi không dùng AI | Mở bộ chọn linh kiện tương thích ngay trên item checklist (dữ liệu từ kho/Room) | Chọn được suggested_part_id kèm giá/tồn kho và hiển thị điểm tạm tính live | Dòng máy + Pin tương thích | Cao |
| `RDL-03-US-002-TC-02` | Ngoại lệ thiếu mục | Mới đánh giá 24/25 hạng mục BM-02 | Technician bấm Gửi phiếu kiểm định | Android chặn gửi và tự động cuộn LazyColumn tới đúng mục còn thiếu | Checklist thiếu 1 mục | Cao |

## `RDL-03-US-003` (2 kịch bản)

| AC ID | Scenario Type | Given | When | Then | Test Data | Severity |
|---|---|---|---|---|---|---|
| `RDL-03-US-003-TC-01` | Ngoại tuyến (Offline) | Tắt Wi-Fi/4G khi đang chấm tới CK16 và đã chọn suggested_part_id | Thoát ứng dụng và mở lại khi vẫn mất mạng | 16 mục đã chấm, ảnh lỗi và suggested_part_id còn nguyên vẹn trong Room DB | Chế độ máy bay Android | Cao |
| `RDL-03-US-003-TC-02` | Đồng bộ chống trùng | Mạng chập chờn khiến SyncWorker gửi lặp 2 lần cùng client_offline_id | Có mạng trở lại và đồng bộ lên Server | Backend chỉ tạo đúng 1 InspectionRecord cho client_offline_id đó | client_offline_id trùng | Cao |

## `RDL-03-US-004` (2 kịch bản)

| AC ID | Scenario Type | Given | When | Then | Test Data | Severity |
|---|---|---|---|---|---|---|
| `RDL-03-US-004-TC-01` | Luồng thành công | Payload có đủ 25 hạng mục và suggested_part_id cho mục FAIL_REPLACE | Gửi POST /api/v1/inspections | HTTP 201; lưu InspectionRecord + 25 InspectionDetail (có cột suggested_part_id) | Payload JSON 25 items | Cao |
| `RDL-03-US-004-TC-02` | Dữ liệu không hợp lệ | Payload thiếu 1 mục (24 items) hoặc điểm trừ vượt khung [min..max] | Gửi POST /api/v1/inspections | Backend từ chối với HTTP 400/422, rollback không lưu dở dang | 24 items / điểm trừ sai | Cao |

## `RDL-04-US-001` (2 kịch bản)

| AC ID | Scenario Type | Given | When | Then | Test Data | Severity |
|---|---|---|---|---|---|---|
| `RDL-04-US-001-TC-01` | Spike Tuần 4 & Prompt | Chạy LLM Spike từ Việt Nam ở Tuần 4 với System Prompt chuẩn | Gửi câu hỏi chẩn đoán kèm ngữ cảnh dòng máy & mục lỗi | Đo được thời gian phản hồi thực tế, xác nhận quota hợp lệ và Prompt <= 250 từ | Sample prompt + API key | Cao |
| `RDL-04-US-001-TC-02` | Bảo mật khóa API | Biên dịch mã nguồn Android và cấu hình backend/.env | Kiểm tra tệp cấu hình Android | Không chứa API Key LLM trên Android; mọi yêu cầu AI đi qua Backend FastAPI | android-app & backend/.env | Cao |

## `RDL-04-US-002` (2 kịch bản)

| AC ID | Scenario Type | Given | When | Then | Test Data | Severity |
|---|---|---|---|---|---|---|
| `RDL-04-US-002-TC-01` | Luồng thành công | Kho có Pin tương thích với dòng máy trong part_compatibilities | LLM gọi search_compatible_spare_parts(model_id, category='PIN') | Trả về JSON danh sách linh kiện thực tế sắp xếp stock_quantity > 0 lên đầu | model_id, category='PIN' | Cao |
| `RDL-04-US-002-TC-02` | Chống suy diễn (Hallucination) | Kho hết hàng (stock_quantity = 0) hoặc không có linh kiện phù hợp | Hỏi AI chẩn đoán lỗi IC/linh kiện | Không bịa part_code ngoài CSDL; cảnh báo rõ nếu stock_quantity = 0 | Linh kiện tồn 0 | Cao |

## `RDL-04-US-003` (2 kịch bản)

| AC ID | Scenario Type | Given | When | Then | Test Data | Severity |
|---|---|---|---|---|---|---|
| `RDL-04-US-003-TC-01` | Hiệu năng AI | Dịch vụ LLM hoạt động bình thường | Technician gửi POST /api/v1/ai/diagnose | Nhận hướng dẫn đo kiểm + thẻ linh kiện trong < 5 giây | Triệu chứng lỗi sạc | Cao |
| `RDL-04-US-003-TC-02` | Dự phòng 5 giây (Fallback) | Giả lập dịch vụ LLM lỗi hoặc trễ > 5 giây | Gửi POST /api/v1/ai/diagnose | Ngắt sau 5s, truy vấn trực tiếp part_compatibilities và trả danh sách linh kiện + thông báo dự phòng | Mock delay 6s / HTTP 503 | Cao |

## `RDL-04-US-004` (2 kịch bản)

| AC ID | Scenario Type | Given | When | Then | Test Data | Severity |
|---|---|---|---|---|---|---|
| `RDL-04-US-004-TC-01` | Luồng thành công | Technician mở AI Chatbot từ checklist Android | Hỏi triệu chứng và bấm chọn thẻ linh kiện gợi ý | Điền nhanh part_id vào suggested_part_id của mục FAIL_REPLACE đang kiểm tra | Thẻ part_id gợi ý | Trung bình |
| `RDL-04-US-004-TC-02` | Hiển thị Fallback trên Mobile | API trả về cờ fallback=true | Màn hình Chat Android nhận response | Hiển thị banner thông báo dự phòng rõ ràng kèm danh sách linh kiện kho thực tế | Response fallback=true | Trung bình |

## `RDL-05-US-001` (2 kịch bản)

| AC ID | Scenario Type | Given | When | Then | Test Data | Severity |
|---|---|---|---|---|---|---|
| `RDL-05-US-001-TC-01` | Đồng nhất Python & Kotlin | Cùng bộ vector test scoring_test_vectors.json (vd: Base 15tr, Score 88, Pin 650k) | Chạy Pytest (Backend) và JUnit (Android) | Cả 2 nền tảng tính ra OverallScore=88, Grade='B', SuggestedPrice=12.550.000 khớp 100% | scoring_test_vectors.json | Cao |
| `RDL-05-US-001-TC-02` | Thứ tự ưu tiên REJECTED -> A -> B -> C | Score=92 nhưng có thay pin CK08; hoặc Score=58 / CK25 FAIL_REPLACE | Chạy engine xếp hạng | Ca 1 xếp Hạng B (không phải A); Ca 2 xếp REJECTED -> RETURNED_TO_SELLER | 2 vector biên trong AC | Cao |

## `RDL-05-US-002` (2 kịch bản)

| AC ID | Scenario Type | Given | When | Then | Test Data | Severity |
|---|---|---|---|---|---|---|
| `RDL-05-US-002-TC-01` | Cổng quyết định 2 (Đồng ý / Từ chối) | Máy đạt Cổng 1; Seller đồng ý giá hoặc từ chối giá | Salesperson gọi PATCH /seller-decision | Đồng ý -> WAITING_APPROVAL; Từ chối -> RETURNED_TO_SELLER và chặn duyệt xuất kho | seller_agreed=true/false | Cao |
| `RDL-05-US-002-TC-02` | Ngoại lệ Cổng 1 bị loại | Thiết bị đã chuyển RETURNED_TO_SELLER do REJECTED ở Cổng 1 | Gọi PATCH /seller-decision | Backend từ chối với HTTP 409 do vi phạm vòng đời BR-02 | device REJECTED | Cao |

## `RDL-06-US-001` (2 kịch bản)

| AC ID | Scenario Type | Given | When | Then | Test Data | Severity |
|---|---|---|---|---|---|---|
| `RDL-06-US-001-TC-01` | Luồng thành công & Seed tối thiểu | Admin thao tác kho ở Tuần 5 | Chạy seed tối thiểu (5 model, ~20 linh kiện), tạo linh kiện & gán tương thích | Dữ liệu kho sẵn sàng cho định giá & AI; cảnh báo nếu stock <= min_stock_threshold | part_code, model_id | Cao |
| `RDL-06-US-001-TC-02` | Dữ liệu không hợp lệ | Tạo trùng part_code hoặc unit_price < 0 | Gửi POST /api/v1/parts | Trả về HTTP 409/422 không cho lưu dữ liệu sai | part_code trùng | Trung bình |

## `RDL-06-US-002` (2 kịch bản)

| AC ID | Scenario Type | Given | When | Then | Test Data | Severity |
|---|---|---|---|---|---|---|
| `RDL-06-US-002-TC-01` | Xuất kho nguyên tử Cổng 3 | Pin tồn=5; phiếu kiểm định có suggested_part_id=Pin ở trạng thái WAITING_APPROVAL | Admin duyệt xuất kho (POST /approve-parts) | Tồn kho Pin còn 4, tạo replacement_history (replaced_by=NULL) và máy chuyển REFURBISHING | approve-parts | Cao |
| `RDL-06-US-002-TC-02` | Rollback thiếu tồn kho | Màn hình tồn=0 (hoặc nhỏ hơn số lượng xuất) | Admin bấm duyệt xuất kho | Transaction rollback toàn bộ, không trừ kho, trả HTTP 409 báo 'Linh kiện trong kho không đủ' | stock_quantity=0 | Cao |

## `RDL-06-US-003` (2 kịch bản)

| AC ID | Scenario Type | Given | When | Then | Test Data | Severity |
|---|---|---|---|---|---|---|
| `RDL-06-US-003-TC-01` | Xác nhận thay xong & Tính lại điểm | Máy ở REFURBISHING, ban đầu Score=88 (trừ CK01=4đ, CK08 pin=8đ) | Technician bấm hoàn tất thay Pin (POST /complete-refurbish) | Ghi replaced_by=tech_id, hoàn 8đ pin -> OverallScore tính lại thành 96 (giữ Hạng B theo BR-03 vì có thay pin), giữ Grade='B' theo luật thay pin | record_id REFURBISHING | Cao |
| `RDL-06-US-003-TC-02` | Chặn khóa khi chưa thay xong | Máy đang REFURBISHING nhưng Technician chưa xác nhận complete-refurbish (replaced_by IS NULL) | Admin gọi POST /inspections/{id}/lock | Backend từ chối với HTTP 409 yêu cầu kỹ thuật viên xác nhận hoàn tất thay linh kiện trước | replaced_by IS NULL | Cao |

## `RDL-06-US-004` (2 kịch bản)

| AC ID | Scenario Type | Given | When | Then | Test Data | Severity |
|---|---|---|---|---|---|---|
| `RDL-06-US-004-TC-01` | Khóa phiếu cả 2 nhánh trạng thái | Máy WAITING_APPROVAL (không có FAIL_REPLACE) HOẶC REFURBISHING đã complete-refurbish | Admin chốt giá bán và gọi POST /inspections/{id}/lock | is_locked=true, sinh ngay qr_code 64 ký tự, chuyển LOCKED và ghi AuditLog | 2 nhánh hợp lệ | Cao |
| `RDL-06-US-004-TC-02` | Bất biến cha & con (BR-04) | Phiếu đã khóa (is_locked = true) | Cố sửa/xóa trên inspection_records, inspection_details hoặc replacement_history | Bị chặn ở cả API (HTTP 403/409) lẫn 3 Trigger PostgreSQL | record_id đã khóa | Cao |

## `RDL-07-US-001` (2 kịch bản)

| AC ID | Scenario Type | Given | When | Then | Test Data | Severity |
|---|---|---|---|---|---|---|
| `RDL-07-US-001-TC-01` | GET chỉ đọc & Mark-Ready | Thiết bị ở trạng thái LOCKED | Gọi GET /qr-label để xem/in tem, sau đó gọi POST /mark-ready | GET giữ nguyên status=LOCKED và dùng lại đúng token cũ khi in lại; POST chuyển READY_FOR_SALE | device LOCKED | Cao |
| `RDL-07-US-001-TC-02` | Ngoại lệ chưa khóa | Thiết bị vẫn ở trạng thái WAITING_APPROVAL (chưa LOCKED) | Gọi GET /qr-label hoặc POST /mark-ready | Từ chối với HTTP 409 báo 'Phiếu kiểm định chưa được duyệt khóa' | device chưa khóa | Cao |

## `RDL-07-US-002` (2 kịch bản)

| AC ID | Scenario Type | Given | When | Then | Test Data | Severity |
|---|---|---|---|---|---|---|
| `RDL-07-US-002-TC-01` | Tra cứu DPP Mobile-First & Ẩn PII | Khách chưa đăng nhập quét QR dán trên máy đã khóa | Mở /trace/{qr_code} gọi GET /api/v1/public/trace/{qr_code} | Hiển thị chuẩn trên 360px: pin, thay thế linh kiện, điểm/hạng, BH, 25 mục & 4 ảnh; JSON payload không chứa PII | qr_code hợp lệ | Cao |
| `RDL-07-US-002-TC-02` | Ngoại lệ token giả | Mã QR bị sửa hoặc không tồn tại | Gọi GET /api/v1/public/trace/fake-token | API trả HTTP 404 và trang Web hiển thị 'Không tìm thấy hồ sơ thiết bị hợp lệ' | qr_code='fake' | Cao |

## `RDL-08-US-001` (2 kịch bản)

| AC ID | Scenario Type | Given | When | Then | Test Data | Severity |
|---|---|---|---|---|---|---|
| `RDL-08-US-001-TC-01` | Lập hóa đơn & Bảo hành theo hạng | Máy Hạng A, B hoặc C ở trạng thái READY_FOR_SALE | Salesperson gọi POST /api/v1/sales/invoices | Tự gán warranty_months (A=12, B=6, C=3), tạo SalesInvoice, chuyển SOLD | Máy hạng A/B/C | Cao |
| `RDL-08-US-001-TC-02` | Ngoại lệ trạng thái bán | Máy vẫn đang LOCKED (chưa mark-ready) hoặc REFURBISHING | Salesperson cố lập hóa đơn | Từ chối HTTP 409 Conflict theo BR-02 | device status='LOCKED' | Cao |

## `RDL-08-US-002` (3 kịch bản)

| AC ID | Scenario Type | Given | When | Then | Test Data | Severity |
|---|---|---|---|---|---|---|
| `RDL-08-US-002-TC-01` | Luồng thành công & Gán thợ | Máy SOLD còn hạn bảo hành và chưa có phiếu mở | Salesperson tra cứu & tạo phiếu bảo hành (chọn technician_id) | Tạo WarrantyTicket (RECEIVED), lưu technician_id và chuyển máy sang IN_WARRANTY | IMEI/QR còn hạn BH | Cao |
| `RDL-08-US-002-TC-02` | Chặn trùng phiếu mở | Máy đang IN_WARRANTY có phiếu ở trạng thái DIAGNOSING | Salesperson cố mở thêm phiếu bảo hành thứ 2 | idx_warranty_open_unique & Service chặn tạo mới (HTTP 409) | device đang IN_WARRANTY | Cao |
| `RDL-08-US-002-TC-03` | Ngoại lệ hết hạn bảo hành | Thiết bị đã quá ngày warranty_end_date | Salesperson tra cứu và thử tạo phiếu bảo hành miễn phí | Hệ thống cảnh báo đã hết hạn bảo hành và từ chối tạo phiếu miễn phí (gợi ý sửa dịch vụ) | warranty_end_date < today | Trung bình |

## `RDL-08-US-003` (2 kịch bản)

| AC ID | Scenario Type | Given | When | Then | Test Data | Severity |
|---|---|---|---|---|---|---|
| `RDL-08-US-003-TC-01` | Cập nhật tiến độ & Tự nhận phiếu | Phiếu BH ở trạng thái RECEIVED (chưa hoặc đã gán thợ) | Technician bấm nhận xử lý & cập nhật DIAGNOSING -> REPAIRING -> COMPLETED | Ghi technician_id, resolution_note, closed_at; máy trở về SOLD và hiện lịch sử lên trang QR | ticket_id hợp lệ | Trung bình |
| `RDL-08-US-003-TC-02` | Từ chối BH do lỗi người dùng | Máy còn hạn BH nhưng Technician kiểm tra phát hiện rơi vỡ/vào nước | Technician/Salesperson cập nhật phiếu sang REJECTED kèm resolution_note | Đóng phiếu REJECTED, lưu lý do cụ thể và trả máy về trạng thái SOLD | ticket_status='REJECTED' | Trung bình |

## `RDL-09-US-001` (2 kịch bản)

| AC ID | Scenario Type | Given | When | Then | Test Data | Severity |
|---|---|---|---|---|---|---|
| `RDL-09-US-001-TC-01` | Dashboard KPI | Có dữ liệu thiết bị, phiếu, kho và hóa đơn | Admin mở Dashboard gọi GET /api/v1/dashboard/stats | Hiển thị đúng số liệu theo 9 trạng thái, tỷ lệ lỗi 7 nhóm, tồn thấp & doanh thu | Dataset 100 máy | Thấp |
| `RDL-09-US-001-TC-02` | Không có quyền | Technician gọi GET /api/v1/dashboard/stats | Kiểm tra RBAC | Từ chối HTTP 403 Forbidden | JWT role TECHNICIAN | Thấp |

## `RDL-09-US-002` (2 kịch bản)

| AC ID | Scenario Type | Given | When | Then | Test Data | Severity |
|---|---|---|---|---|---|---|
| `RDL-09-US-002-TC-01` | Quản trị danh mục, Thông báo & AuditLog | Admin/Salesperson đăng nhập Web | Sửa BaseMarketPrice, xem AuditLog, nhận thông báo khi máy bị REJECTED | Giá mới áp dụng cho phiếu sau; AuditLog ghi actor/payload; chuông thông báo hiển thị cảnh báo | model_id + REJECTED event | Thấp |
| `RDL-09-US-002-TC-02` | Toàn vẹn cấu hình | Admin sửa tiêu chí với max_deduction < min_deduction | Gửi PATCH /api/v1/criteria/{id} | Từ chối HTTP 400/422 theo ràng buộc CHECK | min=10, max=5 | Thấp |

## `RDL-10-US-001` (2 kịch bản)

| AC ID | Scenario Type | Given | When | Then | Test Data | Severity |
|---|---|---|---|---|---|---|
| `RDL-10-US-001-TC-01` | Triển khai Docker & Nginx | VPS/Local có Docker, .env, SSL cert | Chạy docker compose --env-file .env.prod -f docker-compose.prod.yml up -d --build | PostgreSQL, Backend, Web/Nginx Healthy trong app-network; cổng DB không lộ ra ngoài | docker-compose.prod.yml + .env.prod | Cao |
| `RDL-10-US-001-TC-02` | Rate Limiting Nginx | Gửi burst request vào /api/v1/public/trace/* | Nginx kiểm tra giới hạn tốc độ | Chặn dò quét trả về HTTP 429 Too Many Requests | Burst request | Cao |

## `RDL-10-US-002` (2 kịch bản)

| AC ID | Scenario Type | Given | When | Then | Test Data | Severity |
|---|---|---|---|---|---|---|
| `RDL-10-US-002-TC-01` | Full Seed PI 4.2 | CSDL đã migrate | Chạy script full seed và chạy lặp lại lần 2 | Đạt >=100 máy, >=200 phiếu, >=50 linh kiện (kèm AI compatibility), >=50 BH; chạy lại không lỗi trùng | seed_sample_data.py | Cao |
| `RDL-10-US-002-TC-02` | Nhất quán dữ liệu Seed | CSDL sau khi seed | Kiểm tra số liệu quan hệ và điểm/hạng ngẫu nhiên | Không vi phạm khóa ngoại/CHECK; máy LOCKED đều có qr_code 64 ký tự | SQL check script | Trung bình |

## `RDL-10-US-003` (2 kịch bản)

| AC ID | Scenario Type | Given | When | Then | Test Data | Severity |
|---|---|---|---|---|---|---|
| `RDL-10-US-003-TC-01` | E2E & Tải p95 < 200ms | Hệ thống chạy với dữ liệu >= 100 máy / 200 phiếu | Chạy 6 kịch bản Bảng 4.5 & Locust 50 concurrent users | 6/6 kịch bản PASS; API đạt p95 < 200ms; Responsive Web/QR chuẩn trên Desktop & 360–430px | Locust script + E2E suite | Cao |
| `RDL-10-US-003-TC-02` | Không vỡ layout Responsive | Trang Web Admin và /trace/:qrCode | Mở trên Chrome/Edge/Safari ở 1280px, 768px, 360px | Không tràn ngang hoặc che khuất thông tin ưu tiên đầu trang QR | Viewport 360px & 1280px | Cao |

## `RDL-10-US-004` (2 kịch bản)

| AC ID | Scenario Type | Given | When | Then | Test Data | Severity |
|---|---|---|---|---|---|---|
| `RDL-10-US-004-TC-01` | Android Release APK & Tương thích | Biên dịch app-release.apk với ProGuard/keepRules | Cài và test trên thiết bị Android 8.0+ (API 26+) | Cài thành công, cấp Camera, quét IMEI/OCR < 1.0s, lưu nháp & đồng bộ Room DB không crash | app-release.apk | Cao |
| `RDL-10-US-004-TC-02` | Offline & Chống crash Release | Bản APK release bật R8/Proguard | Chuyển chế độ máy bay giữa lúc kiểm định và bật mạng lại | Không mất dữ liệu do obfuscation DTO/Room và đồng bộ thành công | Release APK + Airplane mode | Cao |

## `RDL-10-US-005` (2 kịch bản)

| AC ID | Scenario Type | Given | When | Then | Test Data | Severity |
|---|---|---|---|---|---|---|
| `RDL-10-US-005-TC-01` | Đánh giá AI (Anti-Hallucination & Latency) | Bộ >= 10 tình huống lỗi IC/Pin/Màn hình/Sạc (kèm ca stock=0) | Chạy đánh giá qua POST /api/v1/ai/diagnose | 0 mã part_code bịa ngoài DB; cảnh báo đúng khi stock=0; latency thực < 5s | 10+ AI test cases | Cao |
| `RDL-10-US-005-TC-02` | Kiểm chứng Fallback bắt buộc | Ngắt hoặc giả lập delay > 5s từ LLM API | Gửi yêu cầu chẩn đoán AI | Chuyển ngay về danh sách linh kiện kho thực tế kèm thông báo dự phòng | Timeout mock > 5s | Cao |

## `RDL-10-US-006` (1 kịch bản)

| AC ID | Scenario Type | Given | When | Then | Test Data | Severity |
|---|---|---|---|---|---|---|
| `RDL-10-US-006-TC-01` | Hoàn thiện Báo cáo & Bảo vệ | Ảnh chụp thực tế Tuần 8–9 và kết quả test đầy đủ | Rà soát báo cáo Chương 4, Kết luận, Slide và chạy thử Demo | Báo cáo khớp số liệu thực tế; Slide rõ ràng; Demo E2E hoàn chỉnh không lỗi phát sinh | Báo cáo .docx (chuẩn ICTU thay ghi chú LaTeX trên mẫu H01) + Slide .pptx + Demo script | Cao |
