---
name: implement-task
description: >-
  Quy trình chuẩn 7 bước để thực thi trọn vẹn một WBS Task ID (IMP-00..27, Stage 0..6 từ WBS Cải tiến, hoặc BE-xxx, WEB-xxx, AND-xxx, AI-xxx từ WBS nền) từ kiểm tra trạng thái, tách nhánh Git, nạp đặc tả, viết code/test TC-xx, nghiệm thu UI/UX đến đồng bộ OpenAPI/WBS, cập nhật docs/STATE.md và mở Pull Request. Kích hoạt khi người dùng giao thực hiện một Task ID hoặc Stage cụ thể.
---

# Quy trình Thực thi 1 WBS Task ID / Stage (`implement-task`)

Áp dụng khi người dùng yêu cầu thực hiện một `Stage` hoặc `Task ID` cụ thể — hỗ trợ cả **WBS Cải tiến** (`Stage 0` → `Stage 6`, `IMP-00` → `IMP-27`) lẫn **WBS nền v1** (`BE-xxx`, `WEB-xxx`, `AND-xxx`, `AI-xxx`).

## Các bước bắt buộc

0. **Đọc trạng thái sống & Tiền kiểm Git / Môi trường (Pre-flight — thực hiện trước khi sửa file):**
   - **Kiểm tra `docs/STATE.md` trước khi đổi nhánh Git:** Đọc `docs/STATE.md` đầu tiên để nắm `Last Completed Tasks`, blocker, **`Paused Branch Marker`**, và **Bảng Điều phối Phase / Stage** theo 3 trạng thái: `[ ] Chưa hoàn thành` · `[~] Đang làm` · `[x] Đã hoàn thành`. Khi bắt đầu một Stage/Phase mới, chuyển dòng đó sang `[~] Đang làm` kèm tên nhánh đang thực hiện.
   - **Đồng bộ `main` hoặc Tiếp tục nhánh tạm dừng:** Cấm code hoặc commit trực tiếp trên `main`.
     - Nếu Task thuộc một nhánh đang tạm dừng được ghi trong `docs/STATE.md` hoặc người dùng chỉ định làm tiếp trên nhánh đang mở: `git checkout <paused-branch>`.
     - Ngược lại: kiểm tra trạng thái PR của nhánh cũ nếu có (`gh pr list --head <branch> --state merged`), chuyển về `main` -> `git pull --ff-only origin main` -> dọn nhánh local cũ đã merge (`git branch -d <old-branch>`) -> rồi tạo và chuyển sang nhánh mới từ `main` mới nhất: `feat/stage-<n>-<slug>`, `fix/imp-<nn>-<slug>`, `feat/<task-id>-<slug>` hoặc `chore/<slug>`.
   - **Docker & CSDL (task Backend, AI, Infra, integration test):** Kiểm tra `docker info` và `docker compose ps`. Nếu container `db` chưa chạy thì chạy `make up-db`; trên Windows nếu Docker daemon tắt, thử khởi động Docker Desktop hoặc dừng lại báo rõ để người dùng bật Docker trước khi migrate/test.
   - **Tự cài thư viện còn thiếu:** Python dùng `backend/venv` và cập nhật `requirements.txt` / `requirements-dev.txt` (**không chạy `uv`**); Web chạy `npm --prefix web-frontend install`; Android đồng bộ Gradle.
   - **File `.env` & Bảo vệ `.gitignore`:** Kiểm tra các file nhạy cảm (`backend/.env`, `web-frontend/.env`, `.env.prod`, `android-app/local.properties`, `keystore.properties`, `*.pem`, `*.key`, `*.jks`, `*.p12`); luôn chạy `git check-ignore -v <file>` xác minh đã bị chặn (giữ ngoại lệ `!.env*.example`).

1. **Nạp Phạm vi Task, Chuỗi Phụ thuộc & Quy tắc Phân hệ:**
   - Đọc `<module>/AGENTS.md` tương ứng (`backend/AGENTS.md`, `web-frontend/AGENTS.md`, hoặc `android-app/AGENTS.md`) — lưu ý khi đứng ở thư mục gốc, các file này không tự nạp tự động nên bắt buộc đọc trực tiếp.
   - **Với WBS Cải tiến (`IMP-00..27` / `Stage 0..6`):**
     - Đọc `docs/wbs/improvement/tasks-improvement.md` & `docs/wbs/improvement/README.md` *(hoặc trực tiếp các sheet `Chi tiết Công việc` & `Chuỗi Phụ thuộc (Stages)` của `docs/WBS Cải Tiến & Hoàn Thiện ĐATN - Refurbished Device Lifecycle & Inspection System.xlsx`)*.
     - **Kiểm tra chặt `Phụ thuộc trực tiếp (Depends On)` và `Tiền điều kiện (Blocked By)`:** Nếu bất kỳ Task/Stage tiền điều kiện nào chưa đạt `Hoàn thành` (ngoại trừ trường hợp người dùng chỉ định rõ), **dừng lại và báo cáo**.
     - Đối chiếu `docs/wbs/improvement/h01-scope-audit.md` (hoặc sheet `Đối chiếu H01 & Phạm vi`) và `docs/H01.DTC235210019.LaVanHien.KTPMK22B.docx` để bảo đảm **0 lan man sang Nhóm C**.
   - **Với WBS nền v1 (`BE/WEB/AND/AI-xxx`):** Tra cứu trong `docs/wbs/tasks-*.md`, `stories.md` và `acceptance-criteria.md`.

2. **Nạp Acceptance Criteria, Specs & Bộ Skills UI/UX:**
   - Đối chiếu các file liên quan trong nguồn chân lý duy nhất `docs/specs/` (`01-business-rules.md`, `02-database-schema.sql`, `03-api-contract.md`, `04-ai-chatbot-spec.md`, `04b-ai-spike-report.md`, `05-checklist-bm02.json`, `scoring_test_vectors.json`, `openapi.json`) và các `TC-xx` liên quan trong `docs/wbs/acceptance-criteria.md`.
   - Nếu task liên quan đến **giao diện UI/UX**, bắt buộc đọc và áp dụng đúng bộ skill của phân hệ (tại `~/.gemini/config/skills/`):
     - **Web (`web-frontend/`):** `ui-ux-pro-max`, `design-taste-frontend`, `emil-design-eng`, `impeccable`, `break-ui`, `webapp-testing` (thêm `mobile-native` cho `/trace/:qrCode`).
     - **Android (`android-app/`):** `ui-ux-pro-max`, `design-taste-frontend`, `impeccable` (`reference/android.md` & `reference/audit.native.md`), `break-ui`.

3. **Lập kế hoạch ngắn & Triển khai đúng phạm vi:**
   - Nêu rõ các file dự kiến tạo/sửa và danh sách kiểm thử (`TC-xx` / `DoD` của `IMP-xx`).
   - Viết code đúng chuẩn kiến trúc trong `<module>/AGENTS.md`; không tự ý đổi tên bảng, tên trường API hay mở rộng ngoài đề cương `H01`.

4. **Viết & Chạy test theo Acceptance Criteria / DoD (+ Nghiệm thu UI/UX nếu có):**
   - Áp dụng skill `write-ac-tests` (`.agents/skills/write-ac-tests/SKILL.md`) để viết test thực thi thật cho các `TC-xx` và tiêu chí `DoD` của `IMP-xx`.
   - Với task **giao diện UI/UX**: kiểm tra `break-ui`, `impeccable` (`audit`/`polish`/`clarify`), chuẩn **UI Copy thuần tiếng Việt, tối giản, sạch mã nội bộ & chống trùng lặp (Single-Occurrence UI)**, và kiểm chứng đa kích thước bằng Playwright với Web.
   - Chạy lệnh kiểm chứng thực tế của phân hệ (`make test-be`, `make test-web`, `make test-android`, Docker compose config / CI checks); sửa lỗi cho đến khi **pass 100%** và vượt `Exit Gate` của Stage (tuyệt đối không tắt assert hay bỏ qua test để báo pass).

5. **Đồng bộ OpenAPI, WBS & Tự soát Guardrails:**
   - Nếu đổi Backend routes hoặc Pydantic schemas: chạy `make export-openapi && make validate-specs`.
   - Nếu cập nhật file WBS `.xlsx` (gốc hoặc cải tiến): chạy `make sync-wbs && make validate-specs` (và kiểm chứng Excel COM `0` lỗi công thức khi sửa công thức `.xlsx`).
   - Kiểm tra toàn bộ checklist trong `.agents/skills/review-guardrails/SKILL.md`.

6. **Cập nhật Bộ nhớ, Trạng thái WBS & Báo cáo cho Reviewer:**
   - Cập nhật trạng thái `IMP-xx` sang `Hoàn thành` trong `docs/WBS Cải Tiến & Hoàn Thiện ĐATN...xlsx` (và chạy `make sync-wbs` khi `IMP-03` đã kích hoạt) + cập nhật `docs/STATE.md` (đủ 3 ý: **Sản phẩm bàn giao**, **Số liệu kiểm chứng**, **Tham chiếu Git**).
   - Báo cáo súc tích bằng các gạch đầu dòng ngắn gọn gồm 4 mục:
     - **Nghiệp vụ & Ngưỡng/Quy tắc đã đặt:** 2–5 gạch đầu dòng ngắn nêu rõ bài toán giải quyết và quy tắc/ngưỡng cốt lõi.
     - **Thay đổi chính:** danh sách file tạo/sửa theo nhóm chức năng.
     - **Kết quả kiểm thử thực tế:** lệnh đã chạy (`make test-be` / `make test-web` / `make test-android` / `make validate-specs`...) và số lượng pass.
     - **Hướng dẫn Reviewer tự kiểm tra:** 2–5 bước copy-paste chạy được ngay kèm kết quả kỳ vọng.

7. **Mở Pull Request cho Reviewer (khi commit/push xong hoặc được yêu cầu):**
   - Tạo PR vào `main` với mô tả súc tích gồm 3 mục: `## Tóm tắt`, `## Hướng dẫn Reviewer tự kiểm tra`, và `## Kiểm chứng & Checklist` (xác nhận sạch bí mật, pass 100% test, đã sync `openapi.json`, WBS & `docs/STATE.md`).
