# refurbished-lifecycle-system

Hệ thống quản lý kiểm định và truy xuất vòng đời thiết bị điện tử cũ (**Refurbished Device Lifecycle & Inspection System**).

## Cấu trúc Monorepo
- `backend/`: FastAPI, SQLAlchemy, Alembic, PostgreSQL & dịch vụ trợ lý AI (`AIAssistantService`)
- `web-frontend/`: React 19, Vite, Ant Design 6 (Web Dashboard quản trị + Trang tra cứu QR công khai `/trace/:qrCode`)
- `android-app/`: Kotlin, Jetpack Compose Material 3, CameraX, ML Kit, Room DB & WorkManager (dành cho Kỹ thuật viên)
- `docs/`: Đặc tả hệ thống (`docs/specs/`), WBS Markdown đồng bộ (`docs/wbs/`), bộ nhớ tiến độ (`docs/STATE.md`) và tài liệu ĐATN
- `scripts/`: Script đồng bộ WBS `.xlsx -> docs/wbs/*.md` (`sync_wbs_to_md.py`)

## Khởi chạy & Kiểm chứng nhanh
Xem danh sách lệnh tại `Makefile` và hướng dẫn chi tiết cho AI Agent tại [AGENTS.md](./AGENTS.md):
- `make up-db` — Khởi động PostgreSQL container
- `make sync-wbs` — Đồng bộ file WBS `.xlsx` sang `docs/wbs/*.md`
- `make export-openapi` — Xuất `docs/specs/openapi.json` từ FastAPI
- `make validate` — Kiểm tra đồng bộ WBS, OpenAPI và đặc tả `BM-02`
- `make test-web` — Chạy ESLint + Vite build trên `web-frontend/`
