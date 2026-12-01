# web-frontend/AGENTS.md — Web Dashboard & Public QR DPP Rules

Đọc cùng [AGENTS.md](../AGENTS.md). Mọi thay đổi trong `web-frontend/` phải tuân thủ quy ước dưới đây.

## 1. Tech Stack, Môi trường & Hợp đồng API
- Stack thực tế (`web-frontend/package.json`): React `19.3.1`, Vite `8.3.6`, Ant Design `^6.7.2`, Axios `^1.21.1`, React Router DOM `^7.18.7`, JavaScript/JSX ESM + ESLint (`npm run lint`, `npm run build`).
- Tiền kiểm Node & `.env`: nếu thiếu `web-frontend/node_modules` hoặc vừa thêm gói mới, chạy `npm --prefix web-frontend install`. Khi cấu hình URL Backend (`VITE_API_BASE_URL`), tạo `web-frontend/.env` từ `web-frontend/.env.example` (hoặc tạo mẫu trước) và xác minh `git check-ignore -v web-frontend/.env`.
- Luôn đối chiếu DTO request/response từ `docs/specs/openapi.json` và `docs/specs/03-api-contract.md`. Nếu sau này nâng cấp sang TypeScript, sinh type tự động từ `openapi.json`.
- Axios client dùng chung phải tự đính kèm `Authorization: Bearer <token>`, giải nén JSON Envelope `{success, code, message, data}` và xử lý thống nhất HTTP `401` (về Login), `403`, `409`.

## 2. Quy chuẩn Thiết kế UI/UX (`design-taste-frontend`) & Phân tách giao diện
0. **Bắt buộc dùng Skill `design-taste-frontend` cho mọi task UI/UX:**
   - Trước khi thiết kế hoặc code bất kỳ màn hình/component nào trên `web-frontend/`, bắt buộc đọc `C:\Users\Lenovo\.gemini\config\skills\design-taste-frontend\SKILL.md` (cùng các file `references/` liên quan).
   - Áp dụng triệt để chuẩn thẩm mỹ chống giao diện rập khuôn ("anti-slop"): một design system thống nhất (1 bộ button, 1 họ card, 1 thang radius, 1 thang chữ rõ tương phản), căn lề trái/phải đều nhau không tràn ngang, dùng ngôn ngữ tiếng Việt mạch lạc không chứa từ thừa/placeholder, phản hồi tương tác mượt nhưng không lạm dụng scroll reveal hay màu tím/lavender mặc định.
   - Kiểm chứng hiển thị sạch ở các mốc `1440px`, `1024px`, `768px`, `390px`/`360px` (tap target đủ lớn `>= 44px`, không đè chữ); ưu tiên dùng ảnh thiết bị thật từ API khi hiển thị sản phẩm/hồ sơ và chạy các script kiểm tra của skill nếu phù hợp với trang web công khai/landing.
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
