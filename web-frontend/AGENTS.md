# web-frontend/AGENTS.md — Web Dashboard & Public QR DPP Rules

Đọc cùng [AGENTS.md](../AGENTS.md). Mọi thay đổi trong `web-frontend/` phải tuân thủ quy ước dưới đây.

## 1. Tech Stack, Môi trường & Hợp đồng API
- Stack thực tế (`web-frontend/package.json`): React `19.3.1`, Vite `8.3.6`, Ant Design `^6.7.2`, Lucide React `^1.85.0`, Axios `^1.21.1`, React Router DOM `^7.18.7`, JavaScript/JSX ESM + ESLint (`npm run lint`, `npm run build`). *(Thư viện biểu đồ `recharts` sẽ chỉ cài đặt khi triển khai `WEB-020`).*
- Tiền kiểm Node & `.env`: nếu thiếu `web-frontend/node_modules` hoặc vừa thêm gói mới, chạy `npm --prefix web-frontend install`. Khi cấu hình URL Backend (`VITE_API_BASE_URL`), tạo `web-frontend/.env` từ `web-frontend/.env.example` (hoặc tạo mẫu trước) và xác minh `git check-ignore -v web-frontend/.env`.
- Luôn đối chiếu DTO request/response từ `docs/specs/openapi.json` và `docs/specs/03-api-contract.md`. Nếu sau này nâng cấp sang TypeScript, sinh type tự động từ `openapi.json`.
- Axios client dùng chung phải tự đính kèm `Authorization: Bearer <token>`, giải nén JSON Envelope `{success, code, message, data}` và xử lý thống nhất HTTP `401` (về Login), `403`, `409`.

## 2. Quy chuẩn Thiết kế & Nghiệm thu UI/UX (Bộ Skills Web) & Phân tách giao diện
0. **Quy trình 3 chặng UI/UX bắt buộc (`~/.gemini/config/skills/`):**
   - **Thiết kế hệ thống & Tương tác (`ui-ux-pro-max` + `design-taste-frontend` + `emil-design-eng`):** Trước khi tạo/sửa màn hình, dùng `ui-ux-pro-max` (`scripts/search.py`) để chốt bảng màu tương phản WCAG >= 4.5:1, typography, layout dashboard/biểu đồ (`recharts` khi làm `WEB-020`); giữ thống nhất **Ant Design 6** (không cài trộn `shadcn/ui`/`Radix`/`Sonner`); áp dụng chuẩn anti-slop của `design-taste-frontend` (1 họ card/button/radius, căn lề đều, không dùng màu tím/lavender mặc định) và tinh chỉnh hover/press/popover nhanh gọn (`150–250ms`) theo `emil-design-eng`, không lạm dụng hiệu ứng làm chậm thao tác lặp hàng ngày.
   - **Tối ưu Mobile Web (`mobile-native`):** Riêng trang công khai `/trace/:qrCode` (`WEB-015`) phải dùng `100dvh`/`svh`, `env(safe-area-inset-*)`, input `>= 16px`, bọc `:hover` trong `@media (hover: hover) and (pointer: fine)` và chạm `>= 44x44px`.
   - **Stress-test, Audit & Playwright QA (`break-ui` + `impeccable` + `webapp-testing`):** Kiểm tra mọi bảng/form/card bằng dữ liệu biên tiếng Việt dài, giá trị `0`/rỗng/CCCD che bớt (`break-ui`), rà soát `audit`/`polish`/`harden` (`impeccable`), và dùng `webapp-testing` (Playwright) mở trình duyệt thật xác minh không lỗi console, không vỡ layout ở các mốc `1440px`, `1280px`, `1024px`, `768px`, `390px`, `360px`.
0b. **Chuẩn Ngôn ngữ, Giọng văn UX & Sạch mã nội bộ (UI Copy Rules — BẮT BUỘC):**
   - **Ưu tiên 100% tiếng Việt tự nhiên:** Toàn bộ tiêu đề, menu, nhãn form, nút bấm, tag trạng thái, thông báo lỗi/thành công phải dùng tiếng Việt chuẩn, đồng nhất (ví dụ: `"Đen không gian"` thay vì `"Space Black"`, `"Nhật ký hệ thống"` thay vì `"Nhật ký Audit"`, `"Khách đã giao dịch"` thay vì `"seller_id"`, `"Cổng Quản lý Thiết bị"` thay vì `"Lifecycle & DPP Portal"`). Chỉ giữ tiếng Anh cho thuật ngữ chuyên ngành/phần cứng quen thuộc hoặc tên thương mại chính thức (`IMEI`, `Serial`, `QR`, `USB`, `RAM`, `GB`/`TB`, `mAh`, `Android`, `iPhone`, `Galaxy`, `iPad`). Không gắn chuỗi kiểm thử DEV lên giao diện chính (nếu có công tắc `break-ui` phải ẩn khỏi bản build và chỉ dùng chữ Việt gọn hoặc flag URL khi cần).
   - **Văn phong hướng dẫn đồng nghiệp — ngắn gọn, dứt khoát, hướng hành động:** Mọi dòng phụ đề, helper text và cảnh báo trên UI tối đa 1 câu ngắn, dễ quét mắt (dạng *"Làm gì -> Nhận kết quả gì"*, áp dụng `impeccable` `clarify`). Viết tự nhiên như một nhân viên hướng dẫn đồng nghiệp thao tác nhanh tại quầy (ví dụ: *"Đưa con trỏ vào ô IMEI 1 rồi quét — hệ thống tự nhảy sang ô tiếp theo."*), tuyệt đối tránh văn phong đặc tả kỹ thuật hay giải thích cơ chế nội bộ.
   - **Cấm hiển thị mã nội bộ hệ thống lên giao diện:** Tuyệt đối KHÔNG đưa các thông tin dành cho lập trình viên/báo cáo ĐATN lên màn hình người dùng:
     - Mã vai trò thô (`ADMIN`, `SALESPERSON`, `TECHNICIAN`) -> luôn hiển thị nhãn tiếng Việt (**Quản trị viên**, **Nhân viên kinh doanh**, **Kỹ thuật viên**).
     - Mã enum trạng thái CSDL (`PENDING_INSPECTION`, `INSPECTING`, `WAITING_APPROVAL`, `REFURBISHING`, `LOCKED`, `READY_FOR_SALE`, `SOLD`, `IN_WARRANTY`, `RETURNED_TO_SELLER`) hoặc mã loại ảnh (`FRONT`, `BACK`, `LEFT_EDGE`, `RIGHT_EDGE`) -> chỉ hiện tên tiếng Việt (**Chờ kiểm định**, **Đã bán**, **Mặt trước**, ...).
     - UUID/khóa chính kỹ thuật (`user_id`, `customer_id`, `model_id`, `device_id`), chuỗi token/hash rút gọn (ví dụ mã QR hex 64 ký tự rút gọn khi đã có nút `Sao chép liên kết` hoặc `Mở trang công khai`), tên trường API (`seller_id`, `suggested_part_id`), đường dẫn endpoint (`/auth/me`) hay trạng thái CSDL thô (`connected`). *(Chỉ giữ mã phiếu nghiệp vụ `REC-...` dùng để đối soát thực tế với khách).*
     - Mã Task WBS, mã quy tắc tài liệu ĐATN và mã HTTP thô (`WEB-006`, `BE-014`, `FR-02`, `BR-01`, `TR-01`, `NFR-03`, `BR-06`, `HTTP 409/422`) -> diễn đạt trực tiếp bằng câu nghiệp vụ thân thiện (*"IMEI này đang được xử lý ở phiếu REC-..., chưa thể tiếp nhận mới."*).
   - **Quy tắc Tối giản & Chống trùng lặp giao diện (Single-Occurrence UI — BẮT BUỘC):**
     - **1 thông tin = 1 vị trí trong cùng màn hình hoặc Modal:** Không lặp cùng một Tag trạng thái, điểm/hạng, giá bán lẻ, bộ đếm ký tự, hay bộ lọc tương đương ở nhiều khu vực cùng lúc trên một trang/modal. Trong danh sách đã lọc cứng theo 1 trạng thái (ví dụ hàng đợi 1 trạng thái), không lặp lại Tag trạng thái giống hệt nhau trên từng thẻ con.
     - **Không thêm Alert/banner giải thích thừa:** Nếu tiêu đề, phụ đề hoặc nhãn nút đã rõ nghĩa (ví dụ nút `In lại tem QR`, trạng thái `Sẵn sàng bán`), tuyệt đối không chèn thêm hộp `<Alert>` hoặc đoạn chú thích lặp lại cùng nội dung bên dưới. Các cảnh báo thao tác (như nhắc che PII khi chụp ảnh) chỉ hiển thị khi người dùng đang thực sự ở chế độ thao tác tương ứng.
     - **Modal/Dialog chỉ chứa đúng dữ liệu phục vụ hành động chính:** Khi đã có trang chi tiết thiết bị hoặc trang công khai `/trace/:qrCode`, Modal chỉ hiển thị thông tin nghiệp vụ tối thiểu để đối soát trước khi bấm (không nhồi lại toàn bộ chi tiết hay chèn banner xác nhận thừa sau khi bước đã hoàn tất).
     - **Trạng thái lỗi / không tìm thấy (`404`, `Empty`, `Error`):** Ẩn badge trạng thái ở thanh Header khi không có dữ liệu hợp lệ; phần thân chỉ giữ **1 tiêu đề rõ + tối đa 1 câu hướng hành động**, không lặp cùng một ý giữa badge, tiêu đề và mô tả.
1. **Khu quản trị nội bộ (Ant Design Enterprise, nền sáng, Sidebar trái):**
   - Chỉ cho phép vai trò `ADMIN` và `SALESPERSON` đăng nhập Web Admin; chặn vai trò `TECHNICIAN` ngay ở Route Guard và ẩn các menu không thuộc quyền.
   - **Form tiếp nhận BM-01 (`FR-02`):** Thu thập IMEI 1/2 hỗ trợ **đầu đọc mã vạch USB** (nhập chuỗi 15 chữ số kết thúc bằng phím Enter + validate regex `^[0-9]{15}$`) hoặc gõ tay; bắt buộc upload & xem trước đủ 4 ảnh góc (`FRONT`, `BACK`, `LEFT_EDGE`, `RIGHT_EDGE`); hiển thị banner cảnh báo bảo vệ PII.
   - **Masking PII (`NFR-03`):** Che bớt CCCD và SĐT người bán/người mua trên màn hình danh sách/chi tiết thiết bị.
   - **Luồng duyệt & In tem QR (`TR-05`, `TR-06`):** Hiển thị trạng thái `REFURBISHING` (chỉ bật nút Khóa bất biến sau khi Technician đã hoàn tất thay thế hoặc khi không có linh kiện phải thay); tách rõ thao tác **Xem/In tem QR** (`GET /qr-label`) với nút **"Xác nhận đã dán tem"** (`POST /mark-ready`).
2. **Trang tra cứu QR công khai (`/trace/:qrCode` — Mobile-First `360px–430px`):**
   - TUYỆT ĐỐI không dùng Sidebar hay Layout Admin; không gọi API cần đăng nhập.
   - Thứ tự hiển thị ưu tiên vùng đầu trang (khớp Hình 3.14 & khảo sát `n = 54`): **Tình trạng pin thực tế -> Lịch sử linh kiện đã thay thế -> Điểm & Hạng chất lượng -> Banner ẩn PII** -> **Bảo hành điện tử -> Accordion 25 hạng mục BM-02 -> Thư viện ảnh 4 góc**.
   - Bắt buộc có màn hình `404` thân thiện khi token QR không tồn tại hoặc máy chưa được khóa bất biến.

## 2b. Lưu ý kỹ thuật React 19 & Ant Design 6 (Ngừa lỗi lặp lại)
- **`eslint-plugin-react-hooks`:** Không gọi `setState` đồng bộ trực tiếp ở cấp cao nhất trong `useEffect` (dùng state dẫn xuất hoặc hẹn callback bất đồng bộ có `clearTimeout` khi cleanup).
- **Xác nhận thao tác bên trong `<Modal>`:** Không dùng `<Popconfirm>` lồng trong AntD `<Modal>` vì focus trap dễ làm rơi sự kiện click xác nhận; ưu tiên cụm nút xác nhận 2 bước hiển thị ngay tại dòng thao tác.
- **Validate số âm trên `<InputNumber>`:** Với trường đơn giá cần báo lỗi tường minh khi nhập số âm, không gắn `min={0}` (vì AntD tự kẹp về `0` lúc `blur` trước khi rule `Form` kịp chạy) và giữ dấu `-` trong `formatter`/`parser`.
- **Responsive `360px`:** Bọc `marginBottom: 20` cho `Input.TextArea` bật `showCount` (đếm ký tự render bên dưới khung dễ đè lên nút kế tiếp) và giữ nhãn `Tabs` ngắn gọn để không bị thu gọn thành `"..."`.

## 3. Lệnh kiểm chứng
- Chạy `make test-web` (tức `npm --prefix web-frontend run lint && npm --prefix web-frontend run build`) và đảm bảo pass `0` lỗi trước khi kết thúc Task.
