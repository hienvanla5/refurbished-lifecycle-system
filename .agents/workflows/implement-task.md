# Workflow: Thực thi 1 WBS Task ID (`implement-task`)

Áp dụng khi người dùng yêu cầu thực hiện một `Task ID` cụ thể (ví dụ: `BE-006`, `WEB-004`, `AND-004`, `AI-003`).

## Các bước bắt buộc

1. **Nạp trạng thái & Phạm vi Task:**
   - Đọc `docs/STATE.md` để nắm task vừa xong, blocker và quyết định kỹ thuật gần nhất.
   - Tra cứu `<TASK_ID>` trong `docs/wbs/tasks-backend.md`, `tasks-web.md`, `tasks-android.md`, hoặc `tasks-ai.md` để lấy `Story ID`, `Module`, `Expected Result`, `Ánh xạ Tài liệu`, và `Ghi chú`.
2. **Nạp Story, Acceptance Criteria & Specs:**
   - Đọc `Story ID` tương ứng trong `docs/wbs/stories.md` (lưu ý cột `Dependency`). Nếu một Story hoặc Task tiền điều kiện trong `docs/STATE.md` chưa hoàn thành, **dừng lại và báo cáo người dùng**.
   - Đọc toàn bộ các kịch bản `Given/When/Then` (`TC-xx`) thuộc `Story ID` đó trong `docs/wbs/acceptance-criteria.md`.
   - Đối chiếu các file liên quan trong `docs/specs/` (`01-business-rules.md`, `02-database-schema.sql`, `03-api-contract.md`, `04-ai-chatbot-spec.md`, `05-checklist-bm02.json`, `openapi.json`) và đọc `<module>/AGENTS.md`.
   - Nếu task liên quan đến **giao diện UI/UX**, bắt buộc đọc và áp dụng skill **`design-taste-frontend`** (`C:\Users\Lenovo\.gemini\config\skills\design-taste-frontend\SKILL.md`) trước khi thiết kế và code.
3. **Lập kế hoạch ngắn & Triển khai đúng phạm vi:**
   - Nêu rõ các file dự kiến tạo/sửa và danh sách mã `TC-xx` sẽ kiểm thử.
   - Viết code đúng chuẩn kiến trúc trong `<module>/AGENTS.md`; không tự ý đổi tên bảng, tên trường API hay bỏ qua các ràng buộc trong `AGENTS.md`.
4. **Viết & Chạy test theo Acceptance Criteria:**
   - Chạy theo quy trình `.agents/workflows/write-ac-tests.md` để viết test ánh xạ 1-1 với các `TC-xx` liên quan.
   - Chạy lệnh kiểm chứng của phân hệ (`make test-be`, `make test-web`, `make test-android`); sửa lỗi cho đến khi **pass 100%** (tuyệt đối không tắt assert hay bỏ qua test để báo pass).
5. **Đồng bộ OpenAPI & Tự soát Guardrails:**
   - Nếu có thay đổi Backend routes hoặc Pydantic schemas, chạy `make export-openapi` để cập nhật `docs/specs/openapi.json`.
   - Kiểm tra toàn bộ checklist trong `.agents/workflows/review-guardrails.md`.
6. **Cập nhật Bộ nhớ & Báo cáo:**
   - Cập nhật trạng thái `<TASK_ID>`, `Last Completed Task`, `Next Recommended Task`, và kết quả test vào `docs/STATE.md`.
   - Báo cáo ngắn gọn cho người dùng: các file đã tạo/sửa, lệnh kiểm thử đã chạy và kết quả thực tế.
