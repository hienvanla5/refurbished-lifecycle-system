# web-frontend/AGENTS.md — Web Dashboard & Public QR DPP Rules

Đọc cùng [AGENTS.md](../AGENTS.md). Mọi thay đổi trong `web-frontend/` phải tuân thủ quy ước dưới đây.

## 1. Tech Stack, Môi trường & Hợp đồng API
- Stack thực tế (`web-frontend/package.json`): React `19.3.1`, Vite `8.3.6`, Ant Design `^6.7.2`, Axios `^1.21.1`, React Router DOM `^7.18.7`, JavaScript/JSX ESM + ESLint (`npm run lint`, `npm run build`).
- Tiền kiểm Node & `.env`: nếu thiếu `web-frontend/node_modules` hoặc vừa thêm gói mới, chạy `npm --prefix web-frontend install`. Khi cấu hình URL Backend (`VITE_API_BASE_URL`), tạo `web-frontend/.env` từ `web-frontend/.env.example` (hoặc tạo mẫu trước) và xác minh `git check-ignore -v web-frontend/.env`.
- Luôn đối chiếu DTO request/response từ `docs/specs/openapi.json` và `docs/specs/03-api-contract.md`. Nếu sau này nâng cấp sang TypeScript, sinh type tự động từ `openapi.json`.
- Axios client dùng chung phải tự đính kèm `Authorization: Bearer <token>`, giải nén JSON Envelope `{success, code, message, data}` và xử lý thống nhất HTTP `401` (về Login), `403`, `409`.

## 2. Quy chuẩn Thiết kế & Nghiệm thu UI/UX (Bộ Skills Web) & Phân tách giao diện
0. **Quy trình 3 chặng UI/UX bắt buộc (`C:\Users\Lenovo\.gemini\config\skills\`):**
   - **Thiết kế hệ thống & Tương tác (`ui-ux-pro-max` + `design-taste-frontend` + `emil-design-eng`):** Trước khi tạo/sửa màn hình, chạy `ui-ux-pro-max` (`scripts/search.py`) để chốt bảng màu tương phản WCAG >= 4.5:1, typography, layout dashboard/biểu đồ (`recharts` cho `WEB-020`); giữ thống nhất **Ant Design 6** (không cài trộn `shadcn/ui`/`Radix`/`Sonner`); áp dụng chuẩn anti-slop của `design-taste-frontend` (1 họ card/button/radius, căn lề đều, không dùng màu tím/lavender mặc định) và tinh chỉnh hover/press/popover nhanh gọn (`150–250ms`) theo `emil-design-eng`, không lạm dụng hiệu ứng làm chậm thao tác lặp hàng ngày.
   - **Tối ưu Mobile Web (`mobile-native`):** Riêng trang công khai `/trace/:qrCode` (`WEB-015`) phải dùng `100dvh`/`svh`, `env(safe-area-inset-*)`, input `>= 16px`, bọc `:hover` trong `@media (hover: hover) and (pointer: fine)` và chạm `>= 44x44px`.
   - **Stress-test, Audit & Playwright QA (`break-ui` + `impeccable` + `webapp-testing`):** Kiểm tra mọi bảng/form/card bằng dữ liệu biên tiếng Việt dài, giá trị `0`/rỗng/CCCD che bớt (`break-ui`), rà soát `audit`/`polish`/`harden` (`impeccable`), và dùng `webapp-testing` (Playwright) mở trình duyệt thật xác minh không lỗi console, không vỡ layout ở các mốc `1440px`, `1280px`, `1024px`, `768px`, `390px`, `360px`.
1. **Khu quản trị nội bộ (Ant Design Enterprise, nền sáng, Sidebar trái):**
   - Chỉ cho phép vai trò `ADMIN` và `SALESPERSON` đăng nhập Web Admin; chặn vai trò `TECHNICIAN` ngay ở Route Guard và ẩn các menu không thuộc quyền.
   - **Form tiếp nhận BM-01 (`FR-02`):** Thu thập IMEI 1/2 hỗ trợ **đầu đọc mã vạch USB** (nhập chuỗi 15 chữ số kết thúc bằng phím Enter + validate regex `^[0-9]{15}$`) hoặc gõ tay; bắt buộc upload & xem trước đủ 4 ảnh góc (`FRONT`, `BACK`, `LEFT_EDGE`, `RIGHT_EDGE`); hiển thị banner cảnh báo bảo vệ PII.
   - **Masking PII (`NFR-03`):** Che bớt CCCD và SĐT người bán/người mua trên màn hình danh sách/chi tiết thiết bị.
   - **Luồng duyệt & In tem QR (`TR-05`, `TR-06`):** Hiển thị trạng thái `REFURBISHING` (chỉ bật nút Khóa bất biến sau khi Technician đã hoàn tất thay thế hoặc khi không có linh kiện phải thay); tách rõ thao tác **Xem/In tem QR** (`GET /qr-label`) với nút **"Xác nhận đã dán tem"** (`POST /mark-ready`).
2. **Trang tra cứu QR công khai (`/trace/:qrCode` — Mobile-First `360px–430px`):**
   - TUYỆT ĐỐI không dùng Sidebar hay Layout Admin; không gọi API cần đăng nhập.
   - Thứ tự hiển thị ưu tiên vùng đầu trang (khớp Hình 3.14 & khảo sát `n = 54`): **Tình trạng pin thực tế -> Lịch sử linh kiện đã thay thế -> Điểm & Hạng chất lượng -> Banner ẩn PII** -> **Bảo hành điện tử -> Accordion 25 hạng mục BM-02 -> Thư viện ảnh 4 góc**.
   - Bắt buộc có màn hình `404` thân thiện khi token QR không tồn tại hoặc máy chưa được khóa bất biến.

## 3. Lệnh kiểm chứng
- Chạy `make test-web` (tức `npm --prefix web-frontend run lint && npm --prefix web-frontend run build`) và đảm bảo pass `0` lỗi trước khi kết thúc Task.
