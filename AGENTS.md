# AGENTS.md — Refurbished Device Lifecycle & Inspection System

## 1. Tổng quan & Kiến trúc Monorepo
Hệ thống quản lý kiểm định và truy xuất vòng đời thiết bị điện tử cũ (Smartphone & Tablet hỗ trợ SIM) gồm 3 phân hệ ứng dụng dùng chung 1 Backend API:
- `backend/`: FastAPI (Python ASGI), SQLAlchemy, Alembic, PostgreSQL 15, LLM Function Calling (`AIAssistantService`).
- `web-frontend/`: React 19, Vite, Ant Design 6, Recharts, Axios (Web Dashboard quản trị cho `ADMIN` / `SALESPERSON` + Trang tra cứu QR công khai Mobile-First `/trace/:qrCode`).
- `android-app/`: Kotlin, Jetpack Compose (Material 3), CameraX, ML Kit (Barcode + OCR), Retrofit, Room DB + WorkManager (chuyên biệt cho `TECHNICIAN`, `minSdk = 26`, có xem/in tem kiểm định chỉ đọc theo `H01` Mục 7a).

Bắt buộc đọc thêm `<module>/AGENTS.md` (`backend/AGENTS.md`, `web-frontend/AGENTS.md`, `android-app/AGENTS.md`) trước khi tạo hoặc sửa code trong phân hệ đó.

## 2. Nguồn chân lý (Single Source of Truth)
Trước khi triển khai bất kỳ Task ID (`BE/WEB/AND/AI-xxx` hay `IMP-00..27` / `Stage 0..6`) nào, bắt buộc đối chiếu:
- **Đề cương đã duyệt (chuẩn bất biến — `4` CLO / `12` PI):** `docs/H01.DTC235210019.LaVanHien.KTPMK22B.docx`
- **WBS Cải tiến & Lộ trình AWS EC2 (`Stage 0` → `Stage 6`, `IMP-00..27`):** `docs/WBS Cải Tiến & Hoàn Thiện ĐATN - Refurbished Device Lifecycle & Inspection System.xlsx` và bản Markdown đồng bộ tại `docs/wbs/improvement/` (`README.md`, `tasks-improvement.md`, `h01-scope-audit.md`, `ec2-checklist.md`)
- **Bộ nhớ tiến độ sống:** `docs/STATE.md`
- **Đặc tả kỹ thuật duy nhất (`docs/specs/` — TUYỆT ĐỐI không nhân bản thành thư mục `specs` thứ hai):**
  - Quy tắc nghiệp vụ (`BR-01..06` & `TR-01..10`): `docs/specs/01-business-rules.md`
  - Lược đồ CSDL 14 bảng 3NF & 3 Triggers (`PostgreSQL 15`): `docs/specs/02-database-schema.sql`
  - Hợp đồng RESTful API (`39` paths) & HTTP Status (`Bảng 3.8`): `docs/specs/03-api-contract.md` và `docs/specs/openapi.json`
  - Đặc tả AI Chatbot, kết quả Spike Gemini & Tool kho linh kiện: `docs/specs/04-ai-chatbot-spec.md` và `docs/specs/04b-ai-spike-report.md`
  - Seed chuẩn 25 hạng mục `BM-02` & 16 vector chấm điểm dùng chung: `docs/specs/05-checklist-bm02.json` và `docs/specs/scoring_test_vectors.json`
- **WBS nền v1 & Acceptance Criteria (`75` kịch bản `TC-xx`):** `docs/wbs/tasks-*.md`, `docs/wbs/stories.md`, `docs/wbs/acceptance-criteria.md`
- **Quy chuẩn trình bày Báo cáo ĐATN & Đối soát:** `docs/QUY_CHUAN_BAO_CAO_CHUAN.md` (`60–80` trang nội dung lõi, `< 100` trang tổng, `0%` in đậm thân bài/ô dữ liệu bảng) và `docs/Bảng Đối Soát & Chỉnh Sửa Đồng Bộ Báo Cáo ĐATN.md`. Chỉ chỉnh sửa `docs/Báo Cáo ĐATN - Refurbished Device Lifecycle & Inspection System.docx` tại task đồng bộ báo cáo chuyên trách (`IMP-26`) hoặc khi người dùng yêu cầu trực tiếp, và bắt buộc kiểm chứng lại qua Word COM + kiểm định XML.

## 3. Các quy tắc bất di bất dịch (10 Red Lines)
1. **Định danh IMEI & Ảnh 4 góc (BR-01, TR-01):** `imei_1` bắt buộc 15 chữ số (`^[0-9]{15}$`); dùng **Partial Unique Index** (`WHERE status NOT IN ('RETURNED_TO_SELLER', 'SOLD')`) để chặn trùng máy đang xử lý nhưng vẫn cho phép thu mua lại máy cũ đã bán/đã hoàn trả. Tiếp nhận `BM-01` trên Web Dashboard kết hợp đầu đọc mã vạch USB (Android App chỉ dành cho `TECHNICIAN`) và phía Server bắt buộc đủ 4 ảnh góc (`FRONT`, `BACK`, `LEFT_EDGE`, `RIGHT_EDGE`) trước khi máy vào hàng đợi kiểm định (`POST /devices/{id}/images` cho phép `SALESPERSON`, `TECHNICIAN` và `ADMIN`).
2. **Máy trạng thái 9 bước, Nhả khóa & Tem QR (BR-02, TR-02, TR-05, TR-06):** Chuyển trạng thái hợp lệ: `PENDING_INSPECTION` -> (`POST /start-inspection`) `INSPECTING` (có `POST /release-inspection` riêng cho `ADMIN` khi chưa nộp phiếu) -> `RETURNED_TO_SELLER` (Cổng 1/2) hoặc `WAITING_APPROVAL` -> (`POST /approve-parts`) `REFURBISHING` -> (`POST /complete-refurbish`, ghi `replaced_by` và tính lại điểm/hạng) -> (`POST /lock`) `LOCKED` (hoặc nhánh tắt `WAITING_APPROVAL -> LOCKED` khi không cần thay linh kiện) -> (`POST /mark-ready`, chỉ `SALESPERSON`/`ADMIN`) `READY_FOR_SALE` -> `SOLD` <-> `IN_WARRANTY`. `GET /qr-label` TUYỆT ĐỐI chỉ đọc (hỗ trợ `SALESPERSON`, `ADMIN` và chỉ đọc `TECHNICIAN` với `can_mark_ready=false` để in tem kiểm định trên Android theo `H01` Mục 7a).
3. **Chấm điểm & Xếp hạng (BR-03):** `OverallScore = max(0, 100 - sum(deducted_points))`, `SuggestedPrice = max(0, BaseMarketPrice * (OverallScore / 100) - TotalReplacementCost)`. Thứ tự ưu tiên tuyệt đối: `REJECTED -> A -> B -> C`. Python và Kotlin phải khớp 100% theo `scoring_test_vectors.json` (ví dụ hoàn `8` điểm pin `CK08` khi còn `CK01=-4` nâng điểm **`88 -> 96`**, vẫn giữ Hạng B theo luật thay linh kiện).
4. **Khóa bất biến trên cả 3 bảng (BR-04):** Khi `is_locked = true`, chặn mọi thao tác `UPDATE`/`DELETE` ở cả Backend Service (HTTP `403`/`409`) lẫn **3 PostgreSQL Triggers** trên `inspection_records` (có `client_offline_id`), `inspection_details` (có `suggested_part_id`) và `replacement_history`.
5. **Tồn kho nguyên tử (BR-05):** Trừ `spare_parts.stock_quantity` và ghi `replacement_history` tại Cổng 3 phải nằm trong cùng 1 ACID Transaction dùng `SELECT ... FOR UPDATE` kèm `.execution_options(populate_existing=True)` (khóa tăng dần theo `part_id ASC`); rollback toàn bộ và trả HTTP `409` nếu bất kỳ linh kiện nào thiếu tồn.
6. **Bảo vệ PII & Trang QR công khai (BR-06):** Token `qr_code` ngẫu nhiên 64 ký tự (`secrets.token_hex(32)`). Endpoint `GET /api/v1/public/trace/{qr_code}` dùng Response DTO độc lập, TUYỆT ĐỐI không chứa `full_name`, `phone_number`, `cccd_number`, `address`, `seller_id`, `buyer_id`; Web Admin masking CCCD/SĐT cả người bán lẫn người mua; ẩn `unit_cost_snapshot` với `TECHNICIAN`.
7. **Độ tin cậy AI Chatbot (NFR-07, TR-09):** `AIAssistantService` gọi LLM qua Backend với timeout cứng `5.0s`; khi lỗi hoặc timeout phải fallback truy vấn trực tiếp `part_compatibilities`; chỉ đề xuất `part_code`/`unit_price` có thực từ tool `search_compatible_spare_parts` và cảnh báo rõ khi `stock_quantity = 0`. Trên Android luôn phải chọn được linh kiện thủ công ngay cả khi không dùng AI.
8. **Chuẩn thiết kế & kiểm định UI/UX theo đúng phân hệ:** Mọi Task UI/UX phải đi qua quy trình 3 chặng trong `<module>/AGENTS.md` và `.agents/skills/implement-task/SKILL.md`:
   - **Web (`web-frontend/`):** (a) thiết kế hệ thống & thẩm mỹ chống rập khuôn (`ui-ux-pro-max` + `design-taste-frontend` + `emil-design-eng`, tránh tím/lavender mặc định; thêm `mobile-native` cho `/trace/:qrCode`); (b) stress-test dữ liệu xấu nhất (`break-ui`, cô lập `*DevFixtures.js` bằng dynamic import trong `DEV`); (c) rà soát `audit`/`polish` bằng `impeccable` và kiểm thử trình duyệt đa kích thước `1440px`–`360px` bằng `webapp-testing` (Playwright).
   - **Android (`android-app/`):** (a) thiết kế Compose một tay (`ui-ux-pro-max` + `design-taste-frontend`, tránh tím/lavender mặc định); (b) stress-test dữ liệu biên (`break-ui`); (c) rà soát bằng `impeccable` (`reference/android.md` & `reference/audit.native.md`).
   - **Chuẩn UI Copy thuần tiếng Việt, Tối giản & Chống trùng lặp (chung cả Web & Android):** ưu tiên tiếng Việt tự nhiên, chỉ giữ thuật ngữ chuyên môn cần thiết; mô tả ngắn gọn, dứt khoát hướng vào hành động; tuyệt đối không lộ mã Role, enum trạng thái CSDL, UUID/tên cột API, chuỗi token/hash rút gọn, mã WBS/Rule hoặc mã HTTP thô lên màn hình người dùng. Áp dụng nguyên tắc **1 thông tin = 1 vị trí** trong cùng một màn hình/Modal.
9. **Kỷ luật Git & Bảo mật tệp nhạy cảm:** Áp dụng luồng 2 lớp `feat/*` hoặc `fix/*` -> `main`; cấm code hoặc commit trực tiếp trên `main`. Trước khi bắt đầu mỗi Task/Stage mới, **đọc `docs/STATE.md` trước tiên** để kiểm tra `Paused Branch Marker`: nếu thuộc nhánh đang tạm dừng hoặc người dùng chỉ định làm tiếp trên nhánh đang mở thì checkout đúng nhánh đó; ngược lại đồng bộ `main` mới nhất (`git checkout main && git pull --ff-only origin main`, dọn nhánh local cũ nếu PR đã merge) rồi tách nhánh `feat/stage-<n>-<slug>`, `fix/imp-<nn>-<slug>`, `feat/<task-id>-<slug>` hoặc `chore/<slug>`. Xác nhận qua `git check-ignore -v <file>` rằng mọi `.env*` (giữ ngoại lệ `!.env*.example`), `*.pem`, `*.key`, `*.jks`, `*.p12`, `keystore.properties`, `android-app/local.properties` và file sao lưu tạm `docs/báo cáo cũ.docx` không bao giờ bị đẩy lên Git.
10. **Chống lan man theo `H01` & An toàn Production AWS EC2:**
    - **Khóa cứng phạm vi `H01`:** Bám sát `12/12 PI` của `H01`; **CẤM mở rộng thêm tính năng Nhóm C** (Microservices/K8s, Redis, đa chi nhánh multi-tenant, thanh toán VNPay/VietQR thật, tự huấn luyện AI Computer Vision, Zalo OA/SMS) — chỉ giữ ở mục Hướng phát triển. Tuyệt đối không đưa mã WBS hay thuật ngữ nội bộ (`Biến thể 1B`, `BE-0xx`, `WEB-0xx`, `AND-0xx`, `AI-0xx`, `IMP-xx`, `RDL-*`) vào Báo cáo `.docx`, Slide bảo vệ `.pptx` hoặc giao diện người dùng.
    - **An toàn Production & AWS EC2:** `docker-compose.prod.yml` phải đọc đúng biến từ `--env-file .env.prod` (không để `environment:` ghi đè bằng giá trị mẫu yếu/`localhost`); Backend fail-fast khi `APP_ENV=production` còn secret mặc định/`< 32` ký tự hoặc `localhost` (trừ cờ `ALLOW_LOCALHOST_PROD=true`); `seed.py` tuyệt đối không ghi đè mật khẩu tài khoản đã tồn tại; Certbot webroot `/var/www/certbot` và reload cert không dùng bản copy tĩnh; Android Release APK phải trỏ `https://` thật (chặn `http://`/`10.0.2.2` trừ `-PallowLocalRelease=true`).

## 4. Quy trình thực thi bắt buộc cho mỗi Task / Stage
Khi nhận một `Task ID` (`IMP-00..27`, `Stage 0..6`, hoặc `BE/WEB/AND/AI-xxx`):
1. **Đọc trạng thái, Tiền kiểm (Pre-flight) & Nạp ngữ cảnh:** Đọc `docs/STATE.md` đầu tiên, thực hiện **Bước 0** trong `.agents/skills/implement-task/SKILL.md` (nhánh Git, Docker/DB, thư viện, `.env`), sau đó đọc `<module>/AGENTS.md` tương ứng.
   - Với **`IMP-xx` / `Stage N`**: đọc `docs/wbs/improvement/tasks-improvement.md` & `README.md` (hoặc file `WBS Cải Tiến...xlsx`), xác minh toàn bộ `Phụ thuộc trực tiếp (Depends On)` đã hoàn thành và kiểm tra `h01-scope-audit.md` để không vượt phạm vi `H01`.
   - Với **`BE/WEB/AND/AI-xxx`**: đọc `docs/wbs/tasks-*.md`, `stories.md` và `acceptance-criteria.md`.
2. Lập kế hoạch ngắn trong đúng phạm vi Task/Stage (không sửa lan sang Stage khác nếu không có phụ thuộc bắt buộc).
3. Viết code tuân thủ `<module>/AGENTS.md` và viết test tự động theo `.agents/skills/write-ac-tests/SKILL.md`.
4. Chạy lệnh kiểm chứng thực tế cho phân hệ (`make test-be`, `make test-web`, `make test-android`, Docker/CI checks); chỉ hoàn tất khi test pass 100% và đạt `Exit Gate` của Stage.
5. Nếu Backend API đổi route/schema hoặc WBS `.xlsx` thay đổi, chạy `make export-openapi && make sync-wbs && make validate-specs`.
6. Rà soát `.agents/skills/review-guardrails/SKILL.md`, cập nhật trạng thái trong `docs/WBS Cải Tiến...xlsx` + `docs/STATE.md`, kiểm tra `git status` sạch bí mật và báo cáo ngắn gọn theo khung chuẩn.

## 5. Lệnh kiểm chứng chuẩn (Verification Commands)
- Khởi động PostgreSQL Dev: `make up-db`
- Đồng bộ cả 2 file WBS `.xlsx -> docs/wbs/*.md & docs/wbs/improvement/*.md`: `make sync-wbs`
- Migrate & Seed DB: `make db-migrate`, `make db-seed`, `make db-seed-full`
- Kiểm thử Backend: `make test-be` (`pytest` + `ruff check`)
- Export & Kiểm tra OpenAPI/Specs: `make export-openapi` và `make validate-specs`
- Kiểm thử Web Frontend: `make test-web` (`npm --prefix web-frontend run lint` + `build`)
- Kiểm thử Android App: `make test-android` (`testDebugUnitTest assembleDebug`)
- Đóng gói & Kiểm định Android Release APK: `make build-android-release API_BASE_URL=https://<domain>/` và `make verify-android-release`
- Khởi chạy cụm Production (EC2 / Local backup): `make up-prod` (EC2 với `--env-file .env.prod`) và `make up-prod-local` (self-signed dự phòng)
- Đánh giá AI Chatbot & Đồng bộ nhanh toàn repo: `make eval-ai` và `make validate`
