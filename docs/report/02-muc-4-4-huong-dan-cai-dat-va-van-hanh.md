# 4.4. Tài liệu hướng dẫn cài đặt và vận hành hệ thống

> *Bản thảo hoàn thiện chuẩn học thuật (Tuần 10 — `BE-037`, `WEB-023`, `AND-021`), sẵn sàng dán trực tiếp vào Mục 4.4 của Báo cáo ĐATN.*

---

## 4.4.1. Hướng dẫn thiết lập môi trường bằng Docker Compose

### a) Yêu cầu phần cứng và phần mềm tối thiểu
- **Máy chủ Cloud triển khai thực tế:** AWS EC2 Ubuntu `24.04.5 LTS` (`t3.micro` `2 vCPU`, `1 GiB RAM` + `2,0 GiB Swapfile` hoặc `t3.small`, ổ đĩa trống ≥ 20 GB), cài sẵn **Docker Engine 24+** kèm **Docker Compose v2**, **Certbot** và **Git** (xem hướng dẫn chi tiết từng lệnh tại `docs/deploy-aws-ec2.md`).
- **Cổng mạng mở ra bên ngoài (AWS Security Group):** Cổng `80/tcp` (ACME challenge + chuyển hướng `301 → HTTPS`) và `443/tcp` (HTTPS TLS 1.3), SSH `22` giới hạn IP quản trị. Hai cổng `5432` (PostgreSQL) và `8000` (FastAPI) **đóng tuyệt đối từ bên ngoài, chỉ giao tiếp trong mạng nội bộ `app-network`**.

### b) Quy trình triển khai Production HTTPS trong 5 bước

**Bước 1 — Tải mã nguồn về máy chủ:**
```bash
git clone https://github.com/hienvanla5/refurbished-lifecycle-system.git
cd refurbished-lifecycle-system
```

**Bước 2 — Cấu hình biến môi trường bảo mật (`.env.prod`):**
Sao chép tệp mẫu `.env.prod.example` thành `.env.prod` (tệp đã bị `.gitignore` chặn đẩy lên kho mã nguồn) và thay thế các giá trị nhạy cảm:
```bash
cp .env.prod.example .env.prod
```
Các thông số trọng yếu cần thiết lập trong `.env.prod`:
- `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`: tài khoản cơ sở dữ liệu PostgreSQL 15 nội bộ.
- `JWT_SECRET_KEY`: chuỗi bí mật ngẫu nhiên 64 ký tự hex (sinh bằng `python -c "import secrets; print(secrets.token_hex(32))"`).
- `ROOT_ADMIN_USERNAME=admin`: định danh tài khoản Quản trị gốc theo mô hình phân cấp Quản trị gốc và Quản trị ủy quyền.
- `ENABLE_API_DOCS=false`, `ALLOW_LOCALHOST_PROD=false`: tắt Swagger công khai (`404`) và bật kiểm tra fail-fast chống lộ cấu hình mặc định trên Internet.
- `DOMAIN_NAME=refurbcheck.store`, `CORS_ORIGINS=["https://refurbcheck.store"]`, `PUBLIC_TRACE_BASE_URL=https://refurbcheck.store/trace`, `LETSENCRYPT_DIR=/etc/letsencrypt`.
- `LLM_PROVIDER=gemini`, `GEMINI_MODEL=gemini-3.5-flash-lite`, `LLM_TIMEOUT_SECONDS=5.0` và khóa `GEMINI_API_KEY` (chỉ lưu phía máy chủ Backend; phân quyền `.env.prod` ở mức `chmod 600`).

**Bước 3 — Cấp chứng chỉ SSL Let's Encrypt (hoặc chứng chỉ dự phòng cục bộ):**
- **Trên AWS EC2 có tên miền thật (`refurbcheck.store`):** Trỏ bản ghi DNS `A Record @ -> <Elastic_IP>`, sau đó cấp chứng chỉ Let's Encrypt qua Webroot và thiết lập `crontab` tự gia hạn `03:30` (`nginx -s reload`) kèm sao lưu tự động `02:00` (`scripts/backup_prod.sh`):
  ```bash
  sudo certbot certonly --webroot -w ./certbot/www -d refurbcheck.store
  ```
- **Trên máy cá nhân (Plan B dự phòng cục bộ):** Chạy `make up-prod-local` để tự sinh chứng chỉ tự ký SAN `localhost`/`127.0.0.1`.

**Bước 4 — Xây dựng image và khởi chạy toàn bộ cụm 3 container:**
```bash
docker compose --env-file .env.prod -f docker-compose.prod.yml up -d --build
# Hoặc dùng lệnh tắt Makefile:
make up-prod
```
Quá trình khởi động sẽ tự động: (1) khởi tạo PostgreSQL 15 khỏe mạnh; (2) chạy `alembic upgrade head` dựng đủ 14 bảng 3NF, 13 chỉ mục tối ưu và 3 Trigger `BR-04` trên `backend-api`; (3) biên dịch React 19 + Vite bằng Node 22 multi-stage và phục vụ qua Nginx 1.27 HTTPS.

**Bước 5 — Nạp dữ liệu nền / dữ liệu mẫu PI 4.2 và xác minh hệ thống:**
```bash
# Nạp đủ dữ liệu mẫu PI 4.2 (>=100 máy, >=200 phiếu, >=50 linh kiện & bảo hành, chạy lặp an toàn)
make db-seed-prod

# Kiểm tra trạng thái khỏe mạnh 3 container (db, backend-api, nginx)
docker compose -f docker-compose.prod.yml ps

# Xác minh Health Check HTTPS và chạy kiểm thử E2E 6 kịch bản Bảng 4.1
curl -k https://localhost/api/v1/health?check_db=true
make e2e-prod
```
Khi cần dừng cụm Production để bảo trì hoặc chuyển sang môi trường phát triển (`make up-db`), chạy `make down-prod` (dữ liệu trong volume `postgres_prod_data` vẫn được bảo toàn).

**Bảng 4.4: Tài khoản mẫu mặc định sau khi khởi tạo dữ liệu**

| Vai trò | Tên đăng nhập | Mật khẩu mặc định | Phân hệ được phép truy cập |
|---|---|---|---|
| Quản trị viên gốc (`Admin`) | `admin` | `Admin@123` | Web Dashboard (`/admin/*`) — toàn quyền gồm quản lý nhân sự |
| Nhân viên bán hàng (`Salesperson`) | `salesperson` | `Sales@123` | Web Dashboard (Tiếp nhận `BM-01`, In tem QR, Bán lẻ, Bảo hành) |
| Kỹ thuật viên (`Technician`) | `technician` | `Tech@123` | Ứng dụng di động Android (**RefurbCheck**) |

*(Khuyến nghị: Đổi mật khẩu mặc định ngay trên màn hình Quản lý nhân sự khi đưa vào vận hành thực tế.)*

---

## 4.4.2. Hướng dẫn cài đặt file `.apk` và cấp quyền Camera

### a) Yêu cầu thiết bị Android
- Điện thoại hoặc máy tính bảng chạy **Android 8.0 Oreo (API level 26) trở lên**, có camera sau hỗ trợ lấy nét tự động để quét mã vạch/OCR IMEI và chụp ảnh minh chứng lỗi.

### b) Biên dịch, ký số và kiểm chứng bản phát hành (dành cho Quản trị / Kỹ sư triển khai)
```powershell
# 1. Sinh Release Keystore PKCS12 RSA-2048 & android-app/keystore.properties cục bộ (gitignored)
make android-keystore

# 2. Biên dịch và ký số app-release.apk trỏ trực tiếp HTTPS AWS EC2 (bật full-app R8 & v2/v3)
make build-android-release API_BASE_URL=https://refurbcheck.store/

# 3. Xác minh tự động chữ ký apksigner v2/v3, zipalign -p 4, quyền Manifest & R8 mapping/seeds
make verify-android-release
```
Tệp phát hành nằm tại `android-app/app/build/outputs/apk/release/app-release.apk` (`~64,05 MB`, không chứa mã debug, đã ký số chứng chỉ `CN=RefurbCheck Release`, chạy trực tiếp qua mạng 4G/5G).

### c) Hai cách cài đặt trên thiết bị Android thật

**Cách 1 — Cài đặt trực tiếp bằng tệp `.apk` (không cần máy tính):**
1. Chuyển tệp `app-release.apk` vào thư mục `Download` trên điện thoại (qua cáp USB, thẻ nhớ hoặc liên kết nội bộ HTTPS).
2. Mở ứng dụng **Quản lý tệp (Files)** trên điện thoại và chạm vào `app-release.apk`.
3. Nếu hệ thống cảnh báo lần đầu, chọn **Cài đặt → Cho phép cài đặt ứng dụng từ nguồn không xác định (Install unknown apps)** cho ứng dụng Quản lý tệp rồi quay lại bấm **Cài đặt (Install)**.

**Cách 2 — Cài đặt sạch qua ADB (USB hoặc Wireless Debugging khi demo/triển khai tại cửa hàng):**
```powershell
adb install -r android-app\app\build\outputs\apk\release\app-release.apk
# Nếu kết nối tới Backend cục bộ qua cáp USB/Wireless ADB khi kiểm thử:
make adb-reverse
```

### d) Cấp quyền Camera và xác minh vận hành ban đầu
1. Mở biểu tượng **RefurbCheck** trên màn hình chính. Màn hình Đăng nhập hiển thị thông báo *"Dành riêng cho Kỹ thuật viên"* (không hiển thị mục cấu hình debug trên bản Release).
2. Đăng nhập bằng tài khoản kỹ thuật viên (`technician` / `Tech@123`).
3. Tại màn hình **Hàng đợi kiểm định**, chạm nút nổi **Quét IMEI** ở góc dưới bên phải. Hệ thống sẽ hiển thị hộp thoại xin quyền Camera của Android — chọn **Trong khi dùng ứng dụng (While using the app)**.
4. Nếu người dùng lỡ bấm từ chối quyền Camera, ứng dụng tự động hiển thị màn hình hướng dẫn mở nhanh **Cài đặt ứng dụng** để cấp lại quyền, đồng thời luôn duy trì nút **Nhập IMEI hoặc mã phiếu thủ công** để không gián đoạn công việc tại bàn kiểm định.
5. Kiểm tra khả năng lưu nháp ngoại tuyến: khi vào màn hình Checklist 25 hạng mục, mọi lựa chọn đều hiển thị trạng thái *"Đã tự động lưu nháp trên máy"* trong Room SQLite; ngay cả khi bật **Chế độ máy bay** và tắt ứng dụng, phiếu vẫn được giữ nguyên để đồng bộ tự động qua `WorkManager` ngay khi có mạng trở lại.

---

## 4.4.3. Tài liệu hướng dẫn sử dụng chi tiết theo từng vai trò

Quy trình vận hành chuẩn phân tách rõ trách nhiệm cho **4 vai trò** xuyên suốt vòng đời 9 trạng thái (`BR-02`):

### 1. Nhân viên bán hàng (`Salesperson`) — Thao tác trên Web Dashboard
1. **Tiếp nhận thiết bị đầu vào (`BM-01`):** Đăng nhập Web Dashboard → chọn mục **Tiếp nhận thiết bị**. Đặt con trỏ tại ô **IMEI 1** và bấm cò đầu đọc mã vạch USB (hoặc nhập tay 15 chữ số); chọn dòng máy, màu sắc, ghi chú phụ kiện/ngoại quan và thông tin người bán. Nhấn lưu để sinh mã phiếu `REC-YYYYMMDD-XXXX`.
2. **Tải bắt buộc 4 ảnh góc hiện trạng (`TR-01`):** Tải đầy đủ 4 ảnh **Mặt trước**, **Mặt sau**, **Cạnh trái**, **Cạnh phải** ngay trên biểu mẫu (hoặc trang Chi tiết thiết bị). Chỉ sau khi đủ 4 ảnh góc, máy mới tự động xuất hiện trong hàng đợi kiểm định của Kỹ thuật viên.
3. **Thỏa thuận giá thu mua với người bán (Cổng 2):** Sau khi kỹ thuật viên nộp phiếu `BM-02`, xem điểm sức khỏe, phân hạng và **Giá thu mua đề xuất** tại trang Chi tiết thiết bị:
   - Nếu máy bị từ chối ở Cổng 1 (`< 60 điểm` hoặc lỗi nặng Mainboard `CK25`), chuông thông báo sẽ báo cảnh báo để nhân viên làm thủ tục hoàn trả máy cho người bán (`Đã hoàn trả`).
   - Nếu đạt chuẩn, trao đổi giá với người bán và ghi nhận **Đồng ý bán** (chuyển `Chờ phê duyệt`) hoặc **Từ chối giá** (chuyển `Đã hoàn trả`).
4. **In tem QR & Xác nhận sẵn sàng bán (`UC04`):** Với thiết bị đã được Admin khóa phiếu (`Đã khóa`), mở hộp thoại **Xem/In tem QR** (thao tác chỉ đọc, có thể in lại nhiều lần nếu tem mờ mà không đổi mã QR), dán tem lên thân máy rồi bấm **Xác nhận đã dán tem** để chuyển sang trạng thái `Sẵn sàng bán`.
5. **Xuất kho bán lẻ & Tiếp nhận bảo hành (`UC04`, `UC05`):** Tại mục **Bán lẻ & Hóa đơn**, chọn thiết bị `Sẵn sàng bán`, nhập thông tin khách mua và phương thức thanh toán để lập hóa đơn `INV-*` (tự động kích hoạt bảo hành điện tử 12/6/3 tháng theo Hạng A/B/C và chuyển máy sang `Đã bán`). Khi khách quay lại bảo hành, vào mục **Bảo hành điện tử**, tra cứu theo IMEI/mã QR, kiểm tra thời hạn, tải ảnh ngoại quan tiếp nhận, chọn kỹ thuật viên phụ trách và lập phiếu `WAR-*`.

### 2. Kỹ thuật viên (`Technician`) — Thao tác trên Ứng dụng Android (RefurbCheck)
1. **Nhận thiết bị kiểm định (`UC02`):** Mở tab **Hàng đợi**, kéo xuống để làm mới hoặc chạm nút **Quét IMEI** (chọn chế độ `Mã vạch / QR` hoặc `Đọc chữ OCR` khi tem bị mờ). Chạm **Nhận kiểm định** để khóa thiết bị sang trạng thái `Đang kiểm định` (tránh hai kỹ thuật viên kiểm trùng một máy).
2. **Thực hiện Checklist 25 hạng mục `BM-02` & Chọn linh kiện:** Bấm **Bắt đầu chấm 25 hạng mục**. Đánh giá từng hạng mục theo 3 mức (`Đạt chuẩn`, `Hao mòn`, `Cần thay`), chọn điểm trừ đúng khung chuẩn và chụp ảnh minh chứng lỗi nếu có.
   - Với mọi hạng mục chọn **`Cần thay`**, bấm **Chọn linh kiện kho** để gắn linh kiện tương thích theo dòng máy (`suggested_part_id`) hoạt động độc lập hoàn toàn với AI.
   - Khi gặp ca lỗi phức tạp (ăn dòng, chập IC nguồn/sạc, mất sóng...), chạm biểu tượng **Trợ lý chẩn đoán (✨)** góc trên phải, mô tả triệu chứng để nhận hướng dẫn đo kiểm 3 bước và thẻ linh kiện kho (có cảnh báo đỏ khi `Hết hàng`), rồi bấm **Gắn vào hạng mục** chỉ với 1 chạm.
   - Khi đủ `25/25` hạng mục, đối chiếu thanh tính điểm/hạng/giá trực tiếp ở đáy màn hình và bấm **Gửi phiếu kiểm định** (nếu mất mạng, phiếu tự lưu Room DB và tự đồng bộ khi có mạng lại).
3. **Xác nhận hoàn tất thay thế linh kiện (`UC03` Bước 4):** Chuyển sang tab **Thay linh kiện** (hiển thị số máy đang chờ lắp ráp), mở chi tiết máy, đối chiếu mã linh kiện Admin đã xuất kho, đánh dấu từng linh kiện đã thay xong và bấm **Xác nhận đã thay xong** để hệ thống ghi nhận người thực hiện và tự động tính lại điểm/hạng trước khi Admin khóa phiếu.
4. **Xem, in và chia sẻ ảnh tem kiểm định chỉ đọc (`H01` Mục 7a):** Khi thiết bị đã khóa (`LOCKED`) hoặc sẵn sàng bán (`READY_FOR_SALE`), quét IMEI hoặc nhập mã phiếu để mở màn hình **Xem & in tem kiểm định**, chọn **In / Lưu PDF tem kiểm định** (khổ A6–A4 qua `Android PrintManager`) hoặc **Chia sẻ / Lưu ảnh tem (PNG)** mà không làm thay đổi trạng thái thiết bị.
5. **Xử lý phiếu bảo hành (`UC05`):** Chuyển sang tab **Bảo hành**, nhận xử lý các phiếu được giao hoặc chưa phân công, cập nhật tuần tự từng bước `Tiếp nhận → Kiểm tra → Sửa chữa → Hoàn tất/Từ chối` kèm biên bản xử lý (tối thiểu 15 ký tự) và xác nhận đóng phiếu.

### 3. Quản trị viên (`Admin`) — Thao tác trên Web Dashboard
1. **Phê duyệt xuất kho nguyên tử (Cổng 3) & Khóa bất biến (`UC03`):** Vào mục **Phê duyệt & Khóa phiếu**. Với máy cần thay linh kiện ở trạng thái `Chờ phê duyệt`, rà soát danh sách đề xuất và bấm **Duyệt xuất kho** (hệ thống khóa dòng kho và trừ tồn nguyên tử; tự động hủy toàn bộ nếu bất kỳ linh kiện nào thiếu tồn). Sau khi kỹ thuật viên hoàn tất lắp ráp (hoặc ngay lập tức đối với máy không cần thay linh kiện), kiểm tra điểm/hạng sau tân trang, nhập **Giá bán lẻ cuối cùng** và xác nhận **Khóa phiếu bất biến** để niêm phong dữ liệu trên 3 bảng và sinh mã QR 64 ký tự.
2. **Quản lý kho linh kiện & Tương thích `N-M`:** Tại mục **Kho linh kiện**, thêm/cập nhật mã linh kiện, điều chỉnh số lượng nhập kho, cấu hình ngưỡng cảnh báo tồn tối thiểu, thiết lập tương thích theo dòng máy (cung cấp nguồn dữ liệu thực cho cả định giá lẫn AI Chatbot) và tra cứu lịch sử thay thế theo IMEI.
3. **Giám sát vận hành & Quản trị hệ thống:** Theo dõi doanh thu, tỷ lệ lỗi 7 nhóm `BM-02` và cảnh báo tồn thấp trên **Bảng điều khiển KPI**; quản lý tài khoản nhân sự tại **Quản lý nhân sự** (Quản trị gốc quản lý cả Quản trị ủy quyền; khóa tài khoản nghỉ việc ngay lập tức); điều chỉnh giá tham chiếu `BaseMarketPrice` / khung điểm trừ 25 tiêu chí và đối soát lịch sử thao tác tại **Danh mục & Nhật ký**; xử lý nhả khóa trường hợp máy bị kẹt ở trạng thái `Đang kiểm định`.

### 4. Khách hàng mua lẻ (`Customer`) — Trang công khai Hộ chiếu Sản phẩm Số
1. Dùng **camera mặc định của điện thoại** (iOS/Android) hoặc ứng dụng quét QR bất kỳ để quét tem QR dán trên thân máy tại cửa hàng — **không cần cài đặt ứng dụng và không cần đăng nhập**.
2. Trình duyệt tự động mở trang công khai `/trace/:qrCode` tối ưu di động, cho phép xem ngay từ trên xuống: **Tình trạng pin**, **Lịch sử thay thế linh kiện chính hãng**, **Điểm sức khỏe & Phân hạng chất lượng**, **Thông điệp cam kết bảo vệ dữ liệu cá nhân (ẩn hoàn toàn PII)**, **Thời hạn & lịch sử bảo hành điện tử**, **Chi tiết 25 hạng mục kiểm định `BM-02`** (mở rộng từng nhóm) và **4 ảnh chụp góc máy nguyên trạng lúc tiếp nhận**.
