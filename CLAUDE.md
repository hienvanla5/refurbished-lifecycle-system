# CLAUDE.md — Project Entry Point

Toàn bộ hiến pháp dự án, danh mục Nguồn chân lý (`docs/specs/*`, `docs/wbs/*`), 9 quy tắc bất di bất dịch (Red Lines) và các lệnh `Makefile` được quản lý tập trung tại một nguồn duy nhất: [AGENTS.md](./AGENTS.md).

Trước khi thực hiện bất kỳ thao tác Git hay sửa code nào, **bắt buộc đọc tuần tự**:
1. [AGENTS.md](./AGENTS.md) — Hiến pháp gốc của Monorepo.
2. [docs/STATE.md](./docs/STATE.md) — Trạng thái tiến độ sống & kiểm tra `Paused Branch Marker` trước khi chuyển nhánh Git.
3. Quy tắc chuyên biệt theo phân hệ đang làm việc:
   - Backend & AI (`backend/`): [backend/AGENTS.md](./backend/AGENTS.md)
   - Web Dashboard & QR công khai (`web-frontend/`): [web-frontend/AGENTS.md](./web-frontend/AGENTS.md)
   - Android Technician App (`android-app/`): [android-app/AGENTS.md](./android-app/AGENTS.md)
4. Bộ quy trình chuẩn (Workspace Skills):
   - Thực thi Task WBS: [.agents/skills/implement-task/SKILL.md](./.agents/skills/implement-task/SKILL.md)
   - Viết test Acceptance Criteria: [.agents/skills/write-ac-tests/SKILL.md](./.agents/skills/write-ac-tests/SKILL.md)
   - Tự soát an toàn trước khi chốt Task: [.agents/skills/review-guardrails/SKILL.md](./.agents/skills/review-guardrails/SKILL.md)
