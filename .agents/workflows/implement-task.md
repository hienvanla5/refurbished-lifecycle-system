# Workflow: Thực thi 1 WBS Task ID (`implement-task`)

Áp dụng khi người dùng yêu cầu thực hiện một `Task ID` cụ thể (ví dụ: `BE-006`, `WEB-004`, `AND-004`, `AI-003`).

## Các bước bắt buộc

0. **Tiền kiểm Git & Môi trường (Pre-flight — thực hiện trước khi sửa file):**
   - **Tách nhánh Git:** Kiểm tra `git branch --show-current`. Cấm code hoặc commit trực tiếp trên `main`. Nếu đang ở `main` hoặc khác nhánh mục tiêu của task, tạo/chuyển sang nhánh mới `feat/<task-id>-<slug>` (chữ thường, ví dụ `feat/be-006-core-config` hoặc `feat/be-006-007-foundation`), trừ khi người dùng chỉ định làm tiếp trên nhánh đang mở.
   - **Docker & CSDL (task Backend, AI, integration test):** Kiểm tra `docker info` và `docker compose ps`. Nếu container `db` chưa chạy thì chạy `make up-db`; trên Windows nếu Docker daemon tắt, thử khởi động Docker Desktop hoặc dừng lại báo rõ để người dùng bật Docker trước khi migrate/test.
   - **Tự cài thư viện còn thiếu:** Kiểm tra môi trường trước khi chạy code/test và tự cài gói thiếu theo `<module>/AGENTS.md` (Python dùng `backend/venv` và cập nhật `requirements.txt` / `requirements-dev.txt`; Web chạy `npm --prefix web-frontend install` nếu thiếu `node_modules` hoặc gói mới; Android đồng bộ Gradle).
   - **File `.env` & Bảo vệ `.gitignore`:** Kiểm tra các `.env` cần thiết (`backend/.env`, `web-frontend/.env`); nếu chưa có thì tự tạo từ `.env.example` khớp `docker-compose.yml` (hoặc tạo `.env.example` mẫu trước nếu thiếu). Luôn chạy `git check-ignore -v <file>` xác minh `.env` mới tạo đã bị chặn; nếu chưa bị chặn, bổ sung ngay vào `.gitignore` (giữ ngoại lệ `!.env.example`).
1. **Nạp trạng thái & Phạm vi Task:**
   - Đọc `docs/STATE.md` để nắm task vừa xong, blocker và quyết định kỹ thuật gần nhất.
   - Tra cứu `<TASK_ID>` trong `docs/wbs/tasks-backend.md`, `tasks-web.md`, `tasks-android.md`, hoặc `tasks-ai.md` để lấy `Story ID`, `Module`, `Expected Result`, `Ánh xạ Tài liệu`, và `Ghi chú`.
2. **Nạp Story, Acceptance Criteria & Specs:**
   - Đọc `Story ID` tương ứng trong `docs/wbs/stories.md` (lưu ý cột `Dependency`). Nếu một Story hoặc Task tiền điều kiện trong `docs/STATE.md` chưa hoàn thành, **dừng lại và báo cáo người dùng**.
   - Đọc toàn bộ các kịch bản `Given/When/Then` (`TC-xx`) thuộc `Story ID` đó trong `docs/wbs/acceptance-criteria.md`.
   - Đối chiếu các file liên quan trong `docs/specs/` (`01-business-rules.md`, `02-database-schema.sql`, `03-api-contract.md`, `04-ai-chatbot-spec.md`, `05-checklist-bm02.json`, `openapi.json`) và đọc `<module>/AGENTS.md`.
   - Nếu task liên quan đến **giao diện UI/UX**, bắt buộc đọc và áp dụng bộ skill tại `C:\Users\Lenovo\.gemini\config\skills\` theo đúng phân hệ (`ui-ux-pro-max`, `design-taste-frontend`, `emil-design-eng`, `impeccable`, cộng thêm `mobile-native` cho `/trace/:qrCode`) ngay từ bước thiết kế trước khi viết code.
3. **Lập kế hoạch ngắn & Triển khai đúng phạm vi:**
   - Nêu rõ các file dự kiến tạo/sửa và danh sách mã `TC-xx` sẽ kiểm thử.
   - Viết code đúng chuẩn kiến trúc trong `<module>/AGENTS.md`; không tự ý đổi tên bảng, tên trường API hay bỏ qua các ràng buộc trong `AGENTS.md`.
4. **Viết & Chạy test theo Acceptance Criteria (+ Nghiệm thu UI/UX nếu có):**
   - Chạy theo quy trình `.agents/workflows/write-ac-tests.md` để viết test ánh xạ 1-1 với các `TC-xx` liên quan.
   - Với task **giao diện UI/UX**: kiểm tra dữ liệu biên xấu nhất (`break-ui`), thực hiện rà soát `audit`/`polish` (`impeccable`), và với Web phải kiểm chứng giao diện thực trên trình duyệt đa kích thước (`1440px`, `1280px`, `1024px`, `768px`, `390px`, `360px`) bằng `webapp-testing` (Playwright).
   - Chạy lệnh kiểm chứng của phân hệ (`make test-be`, `make test-web`, `make test-android`); sửa lỗi cho đến khi **pass 100%** (tuyệt đối không tắt assert hay bỏ qua test để báo pass).
5. **Đồng bộ OpenAPI & Tự soát Guardrails:**
   - Nếu có thay đổi Backend routes hoặc Pydantic schemas, chạy `make export-openapi` để cập nhật `docs/specs/openapi.json`.
   - Kiểm tra toàn bộ checklist trong `.agents/workflows/review-guardrails.md`.
6. **Cập nhật Bộ nhớ & Báo cáo:**
   - Cập nhật trạng thái `<TASK_ID>`, `Last Completed Task`, `Next Recommended Task`, và kết quả test vào `docs/STATE.md`.
   - Báo cáo ngắn gọn cho người dùng: các file đã tạo/sửa, lệnh kiểm thử đã chạy và kết quả thực tế.
