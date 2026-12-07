# AGENTS.md — Refurbished Device Lifecycle & Inspection System

## 1. Tổng quan & Kiến trúc Monorepo
Hệ thống quản lý kiểm định và truy xuất vòng đời thiết bị điện tử cũ (Smartphone & Tablet hỗ trợ SIM) gồm 3 phân hệ ứng dụng dùng chung 1 Backend API:
- `backend/`: FastAPI (Python ASGI), SQLAlchemy, Alembic, PostgreSQL, LLM Function Calling (`AIAssistantService`).
- `web-frontend/`: React 19, Vite, Ant Design 6, Axios (Web Dashboard quản trị cho `ADMIN` / `SALESPERSON` + Trang tra cứu QR công khai Mobile-First `/trace/:qrCode`).
- `android-app/`: Kotlin, Jetpack Compose (Material 3), CameraX, ML Kit (Barcode + OCR), Retrofit, Room DB + WorkManager (chuyên biệt cho `TECHNICIAN`, `minSdk = 26`).

Bắt buộc đọc thêm `<module>/AGENTS.md` (`backend/AGENTS.md`, `web-frontend/AGENTS.md`, `android-app/AGENTS.md`) trước khi tạo hoặc sửa code trong phân hệ đó.

## 2. Nguồn chân lý (Single Source of Truth)
Trước khi triển khai bất kỳ Task ID nào, bắt buộc đối chiếu:
- Bộ nhớ tiến độ sống: `docs/STATE.md`
- Quy tắc nghiệp vụ (`BR-01..06` & `TR-01..10`): `docs/specs/01-business-rules.md`
- Lược đồ CSDL 14 bảng & 3 Triggers: `docs/specs/02-database-schema.sql`
- Hợp đồng RESTful API & HTTP Status: `docs/specs/03-api-contract.md` và `docs/specs/openapi.json`
- Đặc tả AI Chatbot, kết quả Spike Gemini & Tool kho linh kiện: `docs/specs/04-ai-chatbot-spec.md` và `docs/specs/04b-ai-spike-report.md`
- Seed chuẩn 25 hạng mục kiểm định `BM-02` & 16 vector chấm điểm dùng chung: `docs/specs/05-checklist-bm02.json` và `docs/specs/scoring_test_vectors.json`
- Danh sách WBS & Acceptance Criteria (`75` kịch bản): `docs/wbs/tasks-*.md`, `docs/wbs/stories.md`, `docs/wbs/acceptance-criteria.md`
- Bảng đối soát sửa báo cáo Word: `docs/Bảng Đối Soát & Chỉnh Sửa Đồng Bộ Báo Cáo ĐATN.md` (giữ nguyên file `.docx` gốc trừ khi người dùng yêu cầu sửa).

## 3. Các quy tắc bất di bất dịch (Red Lines)
1. **Định danh IMEI & Ảnh 4 góc (BR-01, TR-01):** `imei_1` bắt buộc 15 chữ số (`^[0-9]{15}$`); dùng **Partial Unique Index** (`WHERE status NOT IN ('RETURNED_TO_SELLER', 'SOLD')`) để chặn trùng máy đang xử lý nhưng vẫn cho phép thu mua lại máy cũ đã bán/đã hoàn trả. Tiếp nhận `BM-01` trên Web Dashboard kết hợp đầu đọc mã vạch USB (Android App chỉ dành cho `TECHNICIAN`) và phía Server bắt buộc đủ 4 ảnh góc (`FRONT`, `BACK`, `LEFT_EDGE`, `RIGHT_EDGE`) trước khi máy vào hàng đợi kiểm định.
2. **Máy trạng thái 9 bước & Xác nhận thay thế (BR-02, TR-02, TR-05, TR-06):** Chuyển trạng thái hợp lệ: `PENDING_INSPECTION` -> (`POST /start-inspection`) `INSPECTING` -> `RETURNED_TO_SELLER` (Cổng 1/2) hoặc `WAITING_APPROVAL` -> (`POST /approve-parts`) `REFURBISHING` -> (`POST /complete-refurbish`, ghi `replaced_by` và tính lại điểm/hạng) -> (`POST /lock`) `LOCKED` (hoặc nhánh tắt `WAITING_APPROVAL -> LOCKED` khi không cần thay linh kiện) -> (`POST /mark-ready`) `READY_FOR_SALE` -> `SOLD` <-> `IN_WARRANTY`. `GET /qr-label` phải chỉ đọc.
3. **Chấm điểm & Xếp hạng (BR-03):** `OverallScore = max(0, 100 - sum(deducted_points))`, `SuggestedPrice = max(0, BaseMarketPrice * (OverallScore / 100) - TotalReplacementCost)`. Thứ tự ưu tiên tuyệt đối: `REJECTED -> A -> B -> C`. Python và Kotlin phải khớp 100% theo `scoring_test_vectors.json`.
4. **Khóa bất biến trên cả 3 bảng (BR-04):** Khi `is_locked = true`, chặn mọi thao tác `UPDATE`/`DELETE` ở cả Backend Service (HTTP `403`/`409`) lẫn **3 PostgreSQL Triggers** trên `inspection_records`, `inspection_details` (có cột `suggested_part_id`) và `replacement_history`.
5. **Tồn kho nguyên tử (BR-05):** Trừ `spare_parts.stock_quantity` và ghi `replacement_history` tại Cổng 3 phải nằm trong cùng 1 ACID Transaction dùng `SELECT ... FOR UPDATE`; rollback toàn bộ và trả HTTP `409` nếu bất kỳ linh kiện nào thiếu tồn.
6. **Bảo vệ PII & Trang QR công khai (BR-06):** Token `qr_code` ngẫu nhiên 64 ký tự (`secrets.token_hex(32)`). Endpoint `GET /api/v1/public/trace/{qr_code}` dùng Response DTO độc lập, TUYỆT ĐỐI không chứa `full_name`, `phone_number`, `cccd_number`, `address`, `seller_id`, `buyer_id`; Web Admin masking CCCD/SĐT cả người bán lẫn người mua.
7. **Độ tin cậy AI Chatbot (NFR-07, TR-09):** `AIAssistantService` gọi LLM qua Backend với timeout cứng `5.0s`; khi lỗi hoặc timeout phải fallback truy vấn trực tiếp `part_compatibilities`; chỉ đề xuất `part_code`/`unit_price` có thực từ tool `search_compatible_spare_parts` và cảnh báo rõ khi `stock_quantity = 0`. Trên Android luôn phải chọn được linh kiện thủ công ngay cả khi không dùng AI.
8. **Chuẩn thiết kế & kiểm định UI/UX theo đúng phân hệ:** Mọi Task UI/UX phải đi qua quy trình 3 chặng trong `<module>/AGENTS.md` và `.agents/skills/implement-task/SKILL.md`:
   - **Web (`web-frontend/`):** (a) thiết kế hệ thống & thẩm mỹ chống rập khuôn (`ui-ux-pro-max` + `design-taste-frontend` + `emil-design-eng`, tránh tím/lavender mặc định; thêm `mobile-native` cho `/trace/:qrCode`); (b) stress-test dữ liệu xấu nhất (`break-ui`); (c) rà soát `audit`/`polish` bằng `impeccable` và kiểm thử trình duyệt đa kích thước `1440px`–`360px` bằng `webapp-testing` (Playwright).
   - **Android (`android-app/`):** (a) thiết kế Compose một tay (`ui-ux-pro-max` + `design-taste-frontend`, tránh tím/lavender mặc định); (b) stress-test dữ liệu biên (`break-ui`); (c) rà soát bằng `impeccable` (`reference/android.md` & `reference/audit.native.md`).
   - **Chuẩn UI Copy thuần tiếng Việt, Tối giản & Chống trùng lặp (chung cả Web & Android):** ưu tiên tiếng Việt tự nhiên, chỉ giữ thuật ngữ chuyên môn cần thiết; mô tả ngắn gọn, dứt khoát hướng vào hành động; tuyệt đối không lộ mã Role, enum trạng thái CSDL, UUID/tên cột API, chuỗi token/hash rút gọn (như QR hex khi đã có nút sao chép liên kết), mã WBS/Rule hoặc mã HTTP thô lên màn hình người dùng. Áp dụng nguyên tắc **1 thông tin = 1 vị trí** trong cùng một màn hình/Modal (không lặp nhãn trạng thái, điểm số, giá bán, bộ đếm, Alert giải thích thừa hay lặp nội dung lỗi/404 giữa header và phần thân).
9. **Kỷ luật Git & Bảo mật `.env`:** Áp dụng luồng 2 lớp `feat/* -> main`; cấm code hoặc commit trực tiếp trên `main`. Trước khi bắt đầu mỗi Task mới, **đọc `docs/STATE.md` trước tiên** để kiểm tra `Paused Branch Marker`: nếu Task thuộc nhánh đang tạm dừng hoặc người dùng chỉ định làm tiếp trên nhánh đang mở thì checkout đúng nhánh đó; ngược lại phải đồng bộ về `main` mới nhất (`git checkout main && git pull --ff-only origin main`, dọn nhánh local cũ nếu PR đã merge) rồi mới tách sang nhánh `feat/<task-id>-<slug>` (hoặc `chore/<slug>` khi chỉnh cấu hình/quy trình). Mọi file `.env` tạo mới phải bám `.env.example` và xác nhận đã bị chặn qua `git check-ignore -v <file>` (giữ ngoại lệ `!.env.example`), tuyệt đối không đẩy secret/API key lên Git.

## 4. Quy trình thực thi bắt buộc cho mỗi Task
Khi nhận một `Task ID` (ví dụ `BE-006`, `WEB-004`, `AND-004`, `AI-003`):
1. **Đọc trạng thái, Tiền kiểm (Pre-flight) & Nạp ngữ cảnh:** Đọc `docs/STATE.md` đầu tiên (kiểm tra `Paused Branch Marker`), thực hiện **Bước 0** trong `.agents/skills/implement-task/SKILL.md` (checkout nhánh đang tạm dừng hoặc đồng bộ `main` -> tách nhánh `feat/<task-id>-<slug>`, kiểm tra Docker/DB khi cần, cài thư viện thiếu, tạo & kiểm tra `.env`), sau đó đọc `<module>/AGENTS.md` (lưu ý: khi đứng ở root monorepo, các `<module>/AGENTS.md` không tự động nạp nên bắt buộc gọi đọc trực tiếp), chi tiết task trong `docs/wbs/tasks-*.md`, User Story và `TC-xx` trong `docs/wbs/acceptance-criteria.md`. Với task UI/UX, nạp đúng bộ skill UI/UX của phân hệ theo `<module>/AGENTS.md`.
2. Lập kế hoạch ngắn trong phạm vi đúng Task ID đó (không sửa lan sang task hoặc phân hệ khác nếu không có phụ thuộc bắt buộc).
3. Viết code tuân thủ `<module>/AGENTS.md` và viết test tự động ánh xạ 1-1 tới các mã `TC-xx` của Story theo `.agents/skills/write-ac-tests/SKILL.md`.
4. Chạy lệnh kiểm chứng thực tế cho phân hệ (`make test-be`, `make test-web`, `make test-android`); chỉ hoàn tất khi test pass 100%.
5. Nếu Backend API đổi route hoặc schema, chạy `make export-openapi && make validate-specs` để cập nhật và kiểm tra `docs/specs/openapi.json`.
6. Rà soát `.agents/skills/review-guardrails/SKILL.md`, cập nhật `docs/STATE.md` (trạng thái, kết quả test, quyết định mới), kiểm tra `git status` sạch bí mật, viết báo cáo cuối task theo đúng **Mục 6** bên dưới; khi mở PR viết mô tả theo `.agents/skills/implement-task/SKILL.md`.

## 5. Lệnh kiểm chứng chuẩn (Verification Commands)
- Khởi động PostgreSQL: `make up-db`
- Đồng bộ WBS `.xlsx -> docs/wbs/*.md`: `make sync-wbs`
- Migrate & Seed DB: `make db-migrate` và `make db-seed`
- Kiểm thử Backend: `make test-be` (`pytest` + `ruff check`)
- Export & Kiểm tra OpenAPI/Specs: `make export-openapi` và `make validate-specs`
- Kiểm thử Web Frontend: `make test-web` (`npm --prefix web-frontend run lint` + `build`)
- Kiểm thử Android App: `make test-android` (`android-app\gradlew.bat -p android-app testDebugUnitTest assembleDebug`)
- Đồng bộ WBS + OpenAPI + Kiểm tra nhanh: `make validate`

## 6. Cách viết báo cáo cuối task
Mọi báo cáo kết thúc Task ID bắt buộc tuân thủ đúng 5 mục sau:
1. **Hệ thống làm được gì (cho người không đọc code):** mỗi chức năng 1 khối tối đa 5 dòng (`Ai làm · Điều kiện · Kết quả · Bị chặn khi · Riêng tư` nếu có), mỗi dòng `<= 25` từ, đúng một ý; dùng nhãn tiếng Việt như trên UI (`"Sẵn sàng bán"`, `"Kỹ thuật viên"`), cấm viết enum DB, vai trò in hoa, `SELECT`/`FOR UPDATE` hay `BR-`/`TR-` trong câu (mã quy tắc chỉ ghi trong ngoặc ở cuối khối nếu cần).
2. **Chi tiết kỹ thuật (`<= 5` dòng):** nêu ngắn gọn khóa dòng, transaction, migration và rủi ro đã xử lý.
3. **Thay đổi chính:** gom theo thư mục, không liệt kê từng file nếu thay đổi `> 8` file.
4. **Kết quả kiểm thử:** mỗi lệnh kiểm chứng một dòng kèm số liệu thực tế.
5. **Cách tự kiểm tra bằng Swagger UI (`http://127.0.0.1:8000/docs`):**
   - Bước 1 luôn là: `POST /api/v1/auth/login` → copy `data.access_token` → bấm `Authorize` → dán token.
   - Mỗi endpoint mới phải có ví dụ request điền sẵn trong OpenAPI để reviewer chỉ bấm `Execute`.
   - Điều kiện đầu vào phải tự đủ: chỉ rõ lấy ID từ đâu (vd `GET /api/v1/devices?statuses=...`) hoặc script seed in ra ID đúng trạng thái; không viết `"giả sử đã có..."`.
   - Mỗi bước ghi: endpoint · vai trò đăng nhập · body · kết quả kỳ vọng (mã HTTP + trường chính).
   - Ca không thể thử tay (đồng thời, idempotent, rollback): ghi *"đã có test `<tên test>` trong `make test-be`"*, cấm viết script `PowerShell`/`curl`.
   - CLI chỉ dùng cho: `make up-db`, `make test-be`, `make test-web`, `make validate-specs`, và khởi động `uvicorn`.
- **Tự kiểm tra trước khi gửi:** đọc lại Mục 1 — nếu còn `SELECT`, `FOR UPDATE`, enum/vai trò in hoa, `BR-`/`TR-` trong câu hoặc dòng `> 25` từ thì viết lại.
