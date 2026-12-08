---
name: implement-task
description: >-
  Quy trình chuẩn 7 bước để thực thi trọn vẹn một WBS Task ID (BE-xxx, WEB-xxx, AND-xxx, AI-xxx) từ kiểm tra trạng thái, tách nhánh Git, nạp đặc tả, viết code/test TC-xx, nghiệm thu UI/UX đến đồng bộ OpenAPI, cập nhật docs/STATE.md và mở Pull Request. Kích hoạt khi người dùng giao thực hiện một Task ID cụ thể.
---

# Quy trình Thực thi 1 WBS Task ID (`implement-task`)

Áp dụng khi người dùng yêu cầu thực hiện một `Task ID` cụ thể (ví dụ: `BE-006`, `WEB-004`, `AND-004`, `AI-003`).

## Các bước bắt buộc

0. **Đọc trạng thái sống & Tiền kiểm Git / Môi trường (Pre-flight — thực hiện trước khi sửa file):**
   - **Kiểm tra `docs/STATE.md` trước khi đổi nhánh Git:** Đọc `docs/STATE.md` đầu tiên để nắm `Last Completed Tasks`, blocker, **`Paused Branch Marker`**, và **Bảng Điều phối Phase (`Phase Execution Board` nếu có)** theo 3 trạng thái: `[ ] Chưa hoàn thành` · `[~] Đang làm` · `[x] Đã hoàn thành`. Khi bắt đầu một Phase mới, chuyển dòng Phase đó sang `[~] Đang làm` kèm tên nhánh đang thực hiện.
   - **Đồng bộ `main` hoặc Tiếp tục nhánh tạm dừng:** Cấm code hoặc commit trực tiếp trên `main`.
     - Nếu Task thuộc một nhánh đang tạm dừng được ghi trong `docs/STATE.md` (ví dụ `feat/and-004-006-foundation-auth` cho các task `AND-*`) hoặc người dùng chỉ định làm tiếp trên nhánh đang mở: `git checkout <paused-branch>`.
     - Ngược lại: kiểm tra trạng thái PR của nhánh cũ nếu có (`gh pr list --head <branch> --state merged`), chuyển về `main` -> `git pull --ff-only origin main` -> dọn nhánh local cũ đã merge (`git branch -d <old-branch>`) -> rồi mới tạo và chuyển sang nhánh mới `feat/<task-id>-<slug>` từ `main` mới nhất (chữ thường, ví dụ `feat/be-022-approve-parts`; dùng `chore/<slug>` khi sửa cấu hình/quy trình ngoài WBS).
   - **Docker & CSDL (task Backend, AI, integration test):** Kiểm tra `docker info` và `docker compose ps`. Nếu container `db` chưa chạy thì chạy `make up-db`; trên Windows nếu Docker daemon tắt, thử khởi động Docker Desktop hoặc dừng lại báo rõ để người dùng bật Docker trước khi migrate/test.
   - **Tự cài thư viện còn thiếu:** Kiểm tra môi trường trước khi chạy code/test và tự cài gói thiếu theo `<module>/AGENTS.md` (Python dùng `backend/venv` và cập nhật `requirements.txt` / `requirements-dev.txt`, **không chạy `uv`**; Web chạy `npm --prefix web-frontend install` nếu thiếu `node_modules` hoặc gói mới; Android đồng bộ Gradle).
   - **File `.env` & Bảo vệ `.gitignore`:** Kiểm tra các `.env` cần thiết (`backend/.env`, `web-frontend/.env`) và `android-app/local.properties`; nếu thiếu `.env` thì tự tạo từ `.env.example` khớp `docker-compose.yml`. Luôn chạy `git check-ignore -v <file>` xác minh file nhạy cảm đã bị chặn (giữ ngoại lệ `!.env.example`).
1. **Nạp Phạm vi Task & Quy tắc Phân hệ:**
   - Đọc `<module>/AGENTS.md` tương ứng (`backend/AGENTS.md`, `web-frontend/AGENTS.md`, hoặc `android-app/AGENTS.md`) — lưu ý khi đứng ở thư mục gốc, các file này không tự nạp vào ngữ cảnh nên bắt buộc mở đọc trực tiếp.
   - Tra cứu `<TASK_ID>` trong `docs/wbs/tasks-backend.md`, `tasks-web.md`, `tasks-android.md`, hoặc `tasks-ai.md` để lấy `Story ID`, `Module`, `Expected Result`, `Ánh xạ Tài liệu`, và `Ghi chú`.
2. **Nạp Story, Acceptance Criteria & Specs:**
   - Đọc `Story ID` tương ứng trong `docs/wbs/stories.md` (lưu ý cột `Dependency`). Nếu một Story hoặc Task tiền điều kiện trong `docs/STATE.md` chưa hoàn thành, **dừng lại và báo cáo người dùng**.
   - Đọc toàn bộ các kịch bản `Given/When/Then` (`TC-xx`) thuộc `Story ID` đó trong `docs/wbs/acceptance-criteria.md`.
   - Đối chiếu các file liên quan trong `docs/specs/` (`01-business-rules.md`, `02-database-schema.sql`, `03-api-contract.md`, `04-ai-chatbot-spec.md`, `04b-ai-spike-report.md`, `05-checklist-bm02.json`, `scoring_test_vectors.json`, `openapi.json`).
   - Nếu task liên quan đến **giao diện UI/UX**, bắt buộc đọc và áp dụng đúng bộ skill của phân hệ (tại `~/.gemini/config/skills/`):
     - **Web (`web-frontend/`):** `ui-ux-pro-max`, `design-taste-frontend`, `emil-design-eng`, `impeccable`, `break-ui`, `webapp-testing` (thêm `mobile-native` cho `/trace/:qrCode`).
     - **Android (`android-app/`):** `ui-ux-pro-max`, `design-taste-frontend`, `impeccable` (`reference/android.md` & `reference/audit.native.md`), `break-ui`.
3. **Lập kế hoạch ngắn & Triển khai đúng phạm vi:**
   - Nêu rõ các file dự kiến tạo/sửa và danh sách mã `TC-xx` sẽ kiểm thử.
   - Viết code đúng chuẩn kiến trúc trong `<module>/AGENTS.md`; không tự ý đổi tên bảng, tên trường API hay bỏ qua các ràng buộc trong `AGENTS.md`.
4. **Viết & Chạy test theo Acceptance Criteria (+ Nghiệm thu UI/UX nếu có):**
   - Áp dụng skill `write-ac-tests` (`.agents/skills/write-ac-tests/SKILL.md`) để viết test ánh xạ 1-1 với các `TC-xx` liên quan.
   - Với task **giao diện UI/UX**: kiểm tra dữ liệu biên xấu nhất (`break-ui`), thực hiện rà soát `audit`/`polish`/`clarify` (`impeccable`), kiểm tra quy chuẩn **UI Copy thuần tiếng Việt, súc tích, sạch mã nội bộ và chống trùng lặp (Single-Occurrence UI)** trong `<module>/AGENTS.md` (1 thông tin = 1 vị trí, không hiện token/hash rút gọn, không Alert giải thích thừa, không lặp badge/tiêu đề ở `404`/`Empty`), và với Web phải kiểm chứng giao diện thực trên trình duyệt đa kích thước (`1440px`, `1280px`, `1024px`, `768px`, `390px`, `360px`) bằng `webapp-testing` (Playwright).
   - Chạy lệnh kiểm chứng của phân hệ (`make test-be`, `make test-web`, `make test-android`); sửa lỗi cho đến khi **pass 100%** (tuyệt đối không tắt assert hay bỏ qua test để báo pass).
5. **Đồng bộ OpenAPI & Tự soát Guardrails:**
   - Nếu có thay đổi Backend routes hoặc Pydantic schemas, chạy `make export-openapi && make validate-specs` để cập nhật và kiểm tra `docs/specs/openapi.json`.
   - Kiểm tra toàn bộ checklist trong `.agents/skills/review-guardrails/SKILL.md`.
6. **Cập nhật Bộ nhớ & Báo cáo cho Reviewer:**
   - Cập nhật trạng thái `<TASK_ID>`, `Last Completed Tasks`, `Next Recommended Tasks`, và kết quả test vào `docs/STATE.md`. Nếu đang thực thi theo `Phase Execution Board`, cập nhật Phase từ `[~] Đang làm` sang `[x] Đã hoàn thành` (chỉ khi test pass 100%) kèm đủ 3 ý trong cột kết quả: **Sản phẩm bàn giao**, **Số liệu kiểm chứng** (`TC-xx`, lệnh test) và **Tham chiếu Git** (commit/PR).
   - Báo cáo súc tích bằng các gạch đầu dòng ngắn gọn (không viết thành đoạn văn dài), gồm 4 mục:
     - **Nghiệp vụ & Ngưỡng/Quy tắc đã đặt:** 2–5 gạch đầu dòng ngắn, dễ hiểu — nêu bài toán thực tế giải quyết được (ai dùng, làm được gì) và các con số/ngưỡng mặc định hoặc quy tắc cốt lõi vừa thiết lập (VD: ngưỡng cảnh báo `<= 5`, `timeout 5s`, thứ tự ưu tiên, quy tắc chặn lỗi...).
     - **Thay đổi chính:** danh sách file tạo/sửa theo nhóm chức năng.
     - **Kết quả kiểm thử thực tế:** lệnh đã chạy (`make test-be` / `make test-web` / `make test-android`, `make validate-specs`...) và số lượng pass.
     - **Hướng dẫn Reviewer tự kiểm tra:** 2–5 bước copy-paste chạy được ngay (`make up-db`, migrate/seed nếu có -> test tự động -> thao tác kiểm tra & kết quả kỳ vọng; riêng task **Backend API mới** phải kèm mẫu đăng nhập JWT và lệnh `curl`/`Invoke-RestMethod` hoặc Swagger `/docs`).
7. **Mở Pull Request cho Reviewer (khi commit/push xong hoặc được yêu cầu):**
   - Tạo PR vào `main` với PR Description súc tích bằng gạch đầu dòng ngắn theo 3 mục:
     - `## Tóm tắt`: 2–4 gạch đầu dòng (mục tiêu Task ID, nghiệp vụ giải quyết & ngưỡng/quy tắc chính nếu có).
     - `## Hướng dẫn Reviewer tự kiểm tra`: 2–5 bước chạy test tự động + test tay (`curl`/Swagger `/docs`/Web UI/Android) kèm kết quả mong đợi.
     - `## Kiểm chứng & Checklist`: 1 dòng kết quả test/lint/build thực tế + checkbox ngắn gọn (không lộ `.env`/secret, đã sync `openapi.json` & `docs/STATE.md`).
