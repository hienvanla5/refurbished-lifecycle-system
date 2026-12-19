# web-frontend/AGENTS.md — Web Dashboard & Public QR DPP Rules

Đọc cùng [AGENTS.md](../AGENTS.md). Mọi thay đổi trong `web-frontend/` phải tuân thủ quy ước dưới đây.

## 1. Tech Stack, Môi trường & Hợp đồng API
- Stack thực tế (`web-frontend/package.json`): React `19.3.1`, Vite `8.3.6`, Ant Design `^6.7.2`, Recharts `^3.11.3`, Lucide React `^1.85.0`, Axios `^1.21.1`, React Router DOM `^7.18.7`, JavaScript/JSX ESM + ESLint (`npm run lint`, `npm run build`).
- Tiền kiểm Node & `.env`: nếu thiếu `web-frontend/node_modules` hoặc vừa thêm gói mới, chạy `npm --prefix web-frontend install`. Khi cấu hình URL Backend (`VITE_API_BASE_URL`), tạo `web-frontend/.env` từ `web-frontend/.env.example` và xác minh `git check-ignore -v web-frontend/.env` (trong Docker Production, Nginx truyền `VITE_API_BASE_URL=/` chạy same-origin trên mọi domain).
- Luôn đối chiếu DTO request/response từ `docs/specs/openapi.json` và `docs/specs/03-api-contract.md`.
- Axios client dùng chung phải tự đính kèm `Authorization: Bearer <token>`, giải nén JSON Envelope `{success, code, message, data}` và xử lý thống nhất HTTP `401` (về Login), `403`, `409`.

## 2. Quy chuẩn Thiết kế & Nghiệm thu UI/UX (Bộ Skills Web) & Phân tách giao diện
0. **Quy trình 3 chặng UI/UX bắt buộc (`~/.gemini/config/skills/`):**
   - **Thiết kế hệ thống & Tương tác (`ui-ux-pro-max` + `design-taste-frontend` + `emil-design-eng`):** Trước khi tạo/sửa màn hình, dùng `ui-ux-pro-max` (`scripts/search.py`) để chốt bảng màu tương phản WCAG >= 4.5:1, typography, layout dashboard/biểu đồ (`recharts`); giữ thống nhất **Ant Design 6** (không cài trộn `shadcn/ui`/`Radix`/`Sonner`); áp dụng chuẩn anti-slop của `design-taste-frontend` (1 họ card/button/radius, căn lề đều, không dùng màu tím/lavender mặc định) và tinh chỉnh hover/press/popover nhanh gọn (`150–250ms`) theo `emil-design-eng`, không lạm dụng hiệu ứng làm chậm thao tác lặp hàng ngày.
   - **Tối ưu Mobile Web (`mobile-native`):** Riêng trang công khai `/trace/:qrCode` phải dùng `100dvh`/`svh`, `env(safe-area-inset-*)`, input `>= 16px`, bọc `:hover` trong `@media (hover: hover) and (pointer: fine)` và chạm `>= 44x44px`.
   - **Stress-test, Audit & Playwright QA (`break-ui` + `impeccable` + `webapp-testing`):** Kiểm tra mọi bảng/form/card bằng dữ liệu biên tiếng Việt dài, giá trị `0`/rỗng/CCCD che bớt (`break-ui`), rà soát `audit`/`polish`/`harden` (`impeccable`), và dùng `webapp-testing` (Playwright) mở trình duyệt thật xác minh không lỗi console, không vỡ layout ở các mốc `1440px`, `1280px`, `1024px`, `768px`, `390px`, `360px`.
0b. **Chuẩn Ngôn ngữ, Giọng văn UX & Sạch mã nội bộ (UI Copy Rules — BẮT BUỘC):**
   - **Ưu tiên 100% tiếng Việt tự nhiên:** Toàn bộ tiêu đề, menu, nhãn form, nút bấm, tag trạng thái, thông báo lỗi/thành công phải dùng tiếng Việt chuẩn, đồng nhất (ví dụ: `"Đen không gian"` thay vì `"Space Black"`, `"Nhật ký hệ thống"` thay vì `"Nhật ký Audit"`, `"Khách đã giao dịch"` thay vì `"seller_id"`, `"Cổng Quản lý Thiết bị"` thay vì `"Lifecycle & DPP Portal"`). Chỉ giữ tiếng Anh cho thuật ngữ chuyên ngành/phần cứng quen thuộc hoặc tên thương mại chính thức (`IMEI`, `Serial`, `QR`, `USB`, `RAM`, `GB`/`TB`, `mAh`, `Android`, `iPhone`, `Galaxy`, `iPad`).
   - **Văn phong hướng dẫn đồng nghiệp — ngắn gọn, dứt khoát, hướng hành động:** Mọi dòng phụ đề, helper text và cảnh báo trên UI tối đa 1 câu ngắn, dễ quét mắt (dạng *"Làm gì -> Nhận kết quả gì"*, áp dụng `impeccable` `clarify`). Tuyệt đối tránh văn phong đặc tả kỹ thuật hay giải thích cơ chế nội bộ.
   - **Cấm hiển thị mã nội bộ hệ thống lên giao diện:** Tuyệt đối KHÔNG đưa các thông tin dành cho lập trình viên/báo cáo ĐATN lên màn hình người dùng:
     - Mã vai trò thô (`ADMIN`, `SALESPERSON`, `TECHNICIAN`) -> luôn hiển thị nhãn tiếng Việt (**Quản trị viên**, **Nhân viên kinh doanh**, **Kỹ thuật viên**).
     - Mã enum trạng thái CSDL (`PENDING_INSPECTION`, `INSPECTING`, `WAITING_APPROVAL`, `REFURBISHING`, `LOCKED`, `READY_FOR_SALE`, `SOLD`, `IN_WARRANTY`, `RETURNED_TO_SELLER`) hoặc mã loại ảnh (`FRONT`, `BACK`, `LEFT_EDGE`, `RIGHT_EDGE`) -> chỉ hiện tên tiếng Việt (**Chờ kiểm định**, **Đã bán**, **Mặt trước**, ...).
     - UUID/khóa chính kỹ thuật (`user_id`, `customer_id`, `model_id`, `device_id`), chuỗi token/hash rút gọn (như QR hex 64 ký tự khi đã có nút `Sao chép liên kết` hoặc `Mở trang công khai`), tên trường API (`seller_id`, `suggested_part_id`), đường dẫn endpoint (`/auth/me`) hay trạng thái CSDL thô (`connected`). *(Chỉ giữ mã phiếu nghiệp vụ `REC-...`, `INV-...`, `WAR-...` dùng đối soát thực tế).*
     - Mã Task WBS, mã quy tắc tài liệu ĐATN và mã HTTP thô (`WEB-006`, `IMP-09`, `FR-02`, `BR-01`, `TR-01`, `NFR-03`, `HTTP 409/422`) -> diễn đạt trực tiếp bằng câu nghiệp vụ thân thiện.
   - **Quy tắc Tối giản & Chống trùng lặp giao diện (Single-Occurrence UI — BẮT BUỘC):**
     - **1 thông tin = 1 vị trí trong cùng màn hình hoặc Modal:** Không lặp cùng một Tag trạng thái, điểm/hạng, giá bán lẻ, bộ đếm ký tự, hay bộ lọc tương đương ở nhiều khu vực cùng lúc trên một trang/modal.
     - **Không thêm Alert/banner giải thích thừa:** Nếu tiêu đề, phụ đề hoặc nhãn nút đã rõ nghĩa, không chèn thêm hộp `<Alert>` lặp lại cùng nội dung bên dưới.
     - **Modal/Dialog chỉ chứa đúng dữ liệu phục vụ hành động chính** và **trạng thái lỗi/404/Empty** chỉ giữ 1 tiêu đề rõ + tối đa 1 câu hướng hành động.
1. **Khu quản trị nội bộ (Ant Design Enterprise, nền sáng, Sidebar trái):**
   - Chỉ cho phép vai trò `ADMIN` và `SALESPERSON` đăng nhập Web Admin; chặn vai trò `TECHNICIAN` ngay ở Route Guard và ẩn các menu không thuộc quyền.
   - **Form tiếp nhận BM-01 (`FR-02`) & Tải ảnh (`IMP-08`/`IMP-11`):** Hỗ trợ đầu đọc mã vạch USB (`^[0-9]{15}$`) hoặc gõ tay; bắt buộc upload & xem trước đủ 4 ảnh góc cho cả `SALESPERSON` lẫn `ADMIN`; hiển thị cảnh báo bảo vệ PII.
   - **Masking PII (`NFR-03`):** Che bớt CCCD và SĐT người bán/người mua trên màn hình danh sách/chi tiết thiết bị.
   - **Luồng duyệt, Liên kết QR & In tem (`TR-05`, `TR-06`, `IMP-09`):** Hiển thị trạng thái `REFURBISHING` (chỉ bật nút Khóa bất biến sau khi Technician đã hoàn tất thay thế hoặc khi 0 linh kiện phải thay); tách rõ thao tác **Xem/In tem QR** (`GET /qr-label`) với nút **"Xác nhận đã dán tem"** (`POST /mark-ready`). Trong `QrLabelModal`, nút *Sao chép liên kết* **bắt buộc dùng `public_trace_url` trả về từ Backend** (chống lệch với ảnh QR PNG); trong `printQrStickers.js`, bắt buộc lắng nghe sự kiện `afterprint` + timeout an toàn thay vì hủy `iframe` cứng sau `1200ms`.
2. **Trang tra cứu QR công khai (`/trace/:qrCode` — Mobile-First `360px–430px`):**
   - TUYỆT ĐỐI không dùng Sidebar hay Layout Admin; không gọi API cần đăng nhập.
   - Thứ tự hiển thị ưu tiên vùng đầu trang (khớp **Hình 3.11** & khảo sát `n = 54`): **Tình trạng pin thực tế -> Lịch sử linh kiện đã thay thế -> Điểm & Hạng chất lượng -> Banner ẩn PII** -> **Bảo hành điện tử -> Accordion 25 hạng mục BM-02 -> Thư viện ảnh 4 góc**.
   - Bắt buộc có màn hình `404` thân thiện khi token QR không tồn tại hoặc máy chưa được khóa bất biến.

## 2b. Lưu ý kỹ thuật React 19, Ant Design 6 & Bundle Production (`IMP-10`)
- **`eslint-plugin-react-hooks`:** Không gọi `setState` đồng bộ trực tiếp ở cấp cao nhất trong `useEffect` (dùng state dẫn xuất hoặc hẹn callback bất đồng bộ có `clearTimeout` khi cleanup).
- **Xác nhận thao tác bên trong `<Modal>`:** Không dùng `<Popconfirm>` lồng trong AntD `<Modal>` vì focus trap dễ làm rơi sự kiện click xác nhận; ưu tiên cụm nút xác nhận 2 bước hiển thị ngay tại dòng thao tác.
- **Validate số âm trên `<InputNumber>`:** Với trường đơn giá cần báo lỗi tường minh khi nhập số âm, không gắn `min={0}` và giữ dấu `-` trong `formatter`/`parser`.
- **Responsive `360px`:** Bọc `marginBottom: 20` cho `Input.TextArea` bật `showCount` và giữ nhãn `Tabs` ngắn gọn không bị thu gọn thành `"..."`.
- **Sạch Production Bundle (`IMP-10`):** Mọi tệp `*DevFixtures.js` dùng cho `break-ui` **bắt buộc phải tải động bằng `import()` bên trong nhánh `if (import.meta.env.DEV)`** (cấm static top-level import) để `vite build` tree-shake triệt để — bản `dist/assets/*.js` phải có **`0` chuỗi `localhost:5173`** và **`0` dữ liệu DevFixtures**.

## 3. Lệnh kiểm chứng
- Chạy `make test-web` (`npm --prefix web-frontend run lint && npm --prefix web-frontend run build`) và đảm bảo pass `0` lỗi, `0` cảnh báo, `0` rò rỉ `DevFixtures`/`localhost:5173` trong `dist/assets/` trước khi kết thúc Task.
