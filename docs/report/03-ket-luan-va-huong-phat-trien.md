# KẾT LUẬN VÀ HƯỚNG PHÁT TRIỂN

> *Bản thảo hoàn thiện chuẩn học thuật (Tuần 10 — `BE-037`), sẵn sàng dán trực tiếp vào phần Kết luận và Hướng phát triển của Báo cáo ĐATN.*

---

## 1. Kết quả đạt được

Sau quá trình khảo sát thực trạng, phân tích thiết kế hướng đối tượng, thi công đa phân hệ và kiểm thử thực nghiệm khép kín theo kế hoạch 10 tuần, đề tài **“Xây dựng hệ thống quản lý kiểm định và truy xuất vòng đời thiết bị điện tử cũ (Smartphone và Tablet hỗ trợ SIM)”** đã hoàn thành toàn bộ các mục tiêu đề ra và đáp ứng đầy đủ chuẩn đầu ra học phần Đồ án tốt nghiệp (**H01: CLO 1 đến CLO 4**).

Các kết quả nổi bật đạt được về mặt khoa học kỹ thuật và ứng dụng thực tiễn gồm:

1. **Chuẩn hóa trọn vẹn vòng đời 9 trạng thái và giải quyết trực diện các điểm nghẽn khảo sát (`KS01`–`KS07`):**
   - Khép kín toàn trình từ tiếp nhận đầu vào `BM-01` (nhập nhanh bằng máy quét mã vạch USB kèm ràng buộc đủ 4 ảnh góc phía máy chủ `TR-01`, cho phép thu mua lại thiết bị cũ nhờ chỉ mục duy nhất bán phần `BR-01`) → kiểm định 25 hạng mục `BM-02` → định giá/xếp hạng tự động ưu tiên `REJECTED → A → B → C` đồng nhất 100% giữa Python Backend và Kotlin Android (`16/16` vector chuẩn `BR-03`) → duyệt xuất kho nguyên tử chống âm kho bằng `SELECT ... FOR UPDATE` (`BR-05`) → xác nhận hoàn tất thay thế và tính lại điểm/hạng → khóa bất biến trên cả 3 bảng bằng 3 PostgreSQL Triggers (`BR-04`) → cấp tem QR 64 ký tự và bán lẻ kích hoạt bảo hành điện tử (`12/6/3` tháng theo hạng).
2. **Xây dựng thành công hệ sinh thái đa nền tảng hoạt động đồng bộ, hiệu năng cao:**
   - **Backend & CSDL PostgreSQL 15:** 14 bảng chuẩn 3NF, 13 chỉ mục tối ưu nghiệp vụ (`6/6` truy vấn `EXPLAIN ANALYZE` `< 0,20 ms`), `39` đường dẫn RESTful API chuẩn OpenAPI 3.1, vượt qua **`176/176` bài kiểm thử Pytest** (chạy xanh tự động trên GitHub Actions CI) và đạt hiệu năng chịu tải **50 người dùng đồng thời (`5.897` requests, `0%` lỗi, `p95 = 120,0 ms < 200 ms`, `132,78 req/s`)**.
   - **Web Dashboard & Hộ chiếu Sản phẩm Số `/trace/:qrCode`:** Giao diện quản trị React 19 / Ant Design 6 hoàn chỉnh cho Quản trị viên và Nhân viên bán hàng (bao gồm Dashboard KPI `Recharts`, Quản lý nhân sự phân cấp Quản trị gốc/ủy quyền, Quản trị danh mục/tiêu chí/AuditLog, Chuông thông báo In-app và gói build Production sạch `0` mã mock). Trang truy xuất QR công khai Mobile-First vượt qua **`49/49` tổ hợp kiểm thử đa trình duyệt & đa kích thước (`1280px`–`360px`, `0 px` tràn ngang)** và đảm bảo **Zero-PII tuyệt đối (`BR-06`)** trên cả JSON lẫn DOM.
   - **Ứng dụng Android Kỹ thuật viên (`RefurbCheck`):** Kiến trúc MVVM Jetpack Compose Material 3 tối ưu thao tác một tay, tích hợp đầy đủ tính năng **Xem, in và chia sẻ ảnh tem kiểm định chỉ đọc** (`H01` Mục 7a), đóng gói bản phát hành **`app-release.apk` (`64,05 MB`, giảm `24,7%`) bật R8 Full-Mode và ký số v2/v3 trỏ `https://refurbcheck.store/`** (`62/62` JUnit). Thực nghiệm trên thiết bị vật lý **Xiaomi Android 16** đạt tốc độ giải mã **ML Kit Barcode `p95 = 76 ms`** và **OCR `p95 = 286 ms` (1 khung) / `531 ms` (2 khung)** (`< 1,0s`), bền vững ngoại tuyến đa máy qua Room SQLite + `WorkManager` + `filesDir` với `0` crash Logcat.
3. **Ứng dụng hiệu quả AI Chatbot (LLM Function Calling) gắn kho linh kiện thực tế và có cơ chế an toàn:**
   - Rút ngắn thời gian tra cứu lỗi phần cứng/IC từ 15–20 phút xuống trung bình **`1,92 giây`** (`p95 = 2,11s < 5,0s`, `12/12` ca live đạt chuẩn trên 6/6 nhóm linh kiện; xác minh trực tuyến trên AWS EC2 đạt **`2,97 giây`**), triệt tiêu **`0,0%` hiện tượng bịa mã linh kiện**, cảnh báo **`100%` (`5/5`) ca hết hàng (`stock = 0`)**, và chuyển mượt sang chế độ **Fallback truy vấn trực tiếp CSDL** trong cả 3 kịch bản sự cố (`Timeout > 5s`, `HTTP 503`, `HTTP 429`). Luồng chọn linh kiện thủ công trên Android luôn vận hành độc lập không phụ thuộc AI.
4. **Triển khai thực tế trên AWS EC2 HTTPS, tự động hóa vận hành và đầy đủ bộ tài liệu nghiệm thu:**
   - Triển khai thành công cụm Docker Compose Production (`db`, `backend-api`, `nginx`) lên **AWS EC2 Ubuntu `24.04.5 LTS`** gắn tên miền Namecheap **`https://refurbcheck.store`** với chứng chỉ **Let's Encrypt HTTPS** tự gia hạn (`crontab` `03:30`), sao lưu tự động hằng đêm (`02:00`, kiểm chứng `SHA-256`), tắt `/docs` công khai (`404`), 6 Security Headers, 3 vùng Rate Limiting (`10r/m · 5r/s · 60r/s`), GitHub Actions CI `3/3` luồng xanh và nghiệm thu **`6/6` kịch bản E2E PASS** trên cả Docker cục bộ (`4,53s`) lẫn AWS EC2 (`12,00s`, `--verify-tls`).

**Bảng 4.5: Đối chiếu tổng hợp mục tiêu đề tài và kết quả nghiệm thu thực tế**

| Tiêu chí nghiệm thu (FR / NFR / PI) | Mục tiêu đề ra | Kết quả đạt được thực tế | Mức đạt |
|---|---|---|:---:|
| Quy mô dữ liệu thử nghiệm (`PI 4.2`) | `>=100` máy, `>=200` phiếu, `>=50` LK, `>=50` BH | `169` máy, `258` phiếu, `57` LK (`120` tương thích), `68` BH | **Vượt mốc** |
| Kiểm thử chức năng E2E (`Bảng 4.1`) | `6/6` kịch bản cốt lõi `PASS` | `6/6` `PASS` trên Docker Production HTTPS (`45/45` bước, `3/3` Trigger) | **Đạt 100%** |
| Hiệu năng tải RESTful API (`NFR-01`) | `p95 < 200 ms` ở `50` đồng thời, `0%` lỗi | **`p95 = 120,0 ms`**, `132,78 req/s`, `0,00%` lỗi (`5.897` req) | **Đạt 100%** |
| Tốc độ quét IMEI/OCR Android (`NFR-01`/`05`) | `< 1.000 ms` trên Android 8.0+ | Barcode **`p95 = 76 ms`**, OCR **`p95 = 286 / 531 ms`** (Xiaomi Android 16) | **Đạt 100%** |
| Lưu nháp ngoại tuyến & bản Release R8 (`NFR-06`) | Không mất dữ liệu, không crash R8 | Sống sót `force-stop`, đồng bộ `25/25` lên DB, `0` crash, `apksigner` v2/v3 | **Đạt 100%** |
| Bảo vệ PII & Trang QR Mobile-First (`BR-06`, `NFR-03`/`04`) | `0` PII rò rỉ, không tràn ngang `360–430px` | `0` khóa & `0` giá trị PII, `49/49` viewport `0 px` tràn ngang | **Đạt 100%** |
| Độ tin cậy AI Chatbot (`NFR-07`, `TR-09`) | `< 5s`, `0%` bịa mã, `100%` cảnh báo `stock=0`, Fallback | **`avg = 1,92s`**, **`0%` bịa mã**, `5/5` cảnh báo OOS, `3/3` Fallback `PASS` | **Đạt 100%** |

---

## 2. Hạn chế của hệ thống

Bên cạnh các kết quả đã đạt được, hệ thống vẫn tồn tại một số hạn chế khách quan do phạm vi thời gian và điều kiện trang thiết bị thực nghiệm của đồ án:

1. **Định giá thu mua mới dừng ở mô hình tuyến tính theo giá gốc cấu hình tĩnh:** Công thức định giá đề xuất (`SuggestedPrice`) hiện dựa trên `BaseMarketPrice` do Quản trị viên cập nhật thủ công và tổng điểm trừ 25 tiêu chí, chưa tự động tổng hợp biến động giá thị trường thiết bị cũ theo thời gian thực hoặc theo mùa vụ.
2. **Đánh giá 25 hạng mục phần cứng vẫn thực hiện thủ công bởi kỹ thuật viên:** Quá trình đo dung lượng pin tối đa, số chu kỳ sạc, cảm biến và kiểm tra độ nguyên bản linh kiện chưa kết nối trực tiếp với công cụ đọc phần cứng chuyên dụng qua cáp USB/ADB hoặc giao thức chẩn đoán thiết bị.
3. **Phạm vi triển khai hiện tập trung cho mô hình một cửa hàng/một kho linh kiện:** Hệ thống chưa hỗ trợ quản trị đa chi nhánh (multi-tenant / phân tách tồn kho, chuyển kho giữa các cơ sở và đối soát doanh thu hợp nhất chuỗi cửa hàng).
4. **Giới hạn lưu lượng gọi API LLM ở gói miễn phí:** Khi sử dụng khóa API Gemini gói miễn phí, lưu lượng hỏi AI đồng thời cao vào giờ cao điểm có thể chạm ngưỡng giới hạn (`HTTP 429`) hoặc vượt trần `5,0s` và kích hoạt cơ chế Fallback truy vấn kho; đồng thời cấu hình chạy dự phòng cục bộ trên laptop (khi mất mạng Internet) vẫn sử dụng chứng chỉ tự ký.

---

## 3. Hướng phát triển tiếp theo

Để mở rộng giá trị ứng dụng thương mại và nâng cao mức độ tự động hóa trong giai đoạn tiếp theo, hệ thống có thể phát triển theo 4 hướng chính:

1. **Tự động hóa đọc thông số phần cứng qua kết nối USB (Ngắn hạn):** Xây dựng công cụ cầu nối (desktop agent / USB OTG) giao tiếp qua `ADB` (Android) và `libimobiledevice` (iOS) để tự động trích xuất IMEI, Serial, dung lượng pin thực tế, chu kỳ sạc và độ khớp mã linh kiện điền thẳng vào biểu mẫu `BM-01`/`BM-02`, giảm thêm sai số nhập liệu thủ công.
2. **Ứng dụng Học máy (Machine Learning) cho định giá động và phát hiện bất thường (Trung hạn):** Khai thác kho dữ liệu lịch sử phiếu kiểm định, tỷ lệ lỗi 7 nhóm và giá bán thực tế tích lũy trong PostgreSQL kết hợp thu thập dữ liệu giá thị trường để huấn luyện mô hình dự báo giá thu mua–bán lẻ tối ưu, đồng thời cảnh báo các phiếu chấm điểm có dấu hiệu bất thường so với mặt bằng chung.
3. **Mở rộng kiến trúc chuỗi đa chi nhánh và tích hợp hệ sinh thái thanh toán–hóa đơn (Trung hạn):** Bổ sung thực thể `branch_id` cho quản lý đa kho, điều chuyển thiết bị/linh kiện liên chi nhánh, tích hợp thanh toán không tiền mặt (VietQR/VNPay), xuất hóa đơn điện tử theo chuẩn cơ quan thuế và gửi tự động liên kết Hộ chiếu Sản phẩm Số qua Zalo OA / SMS khi kích hoạt bảo hành.
4. **Mở rộng phạm vi sản phẩm và tích hợp AI thị giác (Dài hạn):** Mở rộng bộ tiêu chí kiểm định linh hoạt sang các dòng thiết bị điện tử cũ khác (Laptop, Đồng hồ thông minh, thiết bị Smart Home) và nghiên cứu tích hợp mô hình thị giác máy tính (Computer Vision) đánh giá tự động mức độ trầy xước ngoại quan từ 4 ảnh góc máy tiếp nhận.
