# Bộ Bản thảo Hoàn thiện Báo cáo ĐATN (`docs/report/`)

> Bộ bản thảo Markdown chuẩn hóa đồng bộ với báo cáo Word cuối (`docs/Báo Cáo ĐATN - Refurbished Device Lifecycle & Inspection System.docx` — `75` trang lõi / `92` trang vật lý).  
> Toàn bộ số liệu định lượng, bảng biểu và ảnh chụp được đối soát 100% từ kết quả thực thi sống trong `docs/evidence/week9/`, `docs/evidence/week10/` và `docs/evidence/stage5_ec2/`.

## 1. Cấu trúc bộ tài liệu bàn giao Tuần 10

| Tệp bản thảo | Task WBS | Phạm vi ánh xạ trong Báo cáo ĐATN | Trạng thái |
|---|---|---|:---:|
| [`01-chuong-4-trien-khai-va-thu-nghiem.md`](01-chuong-4-trien-khai-va-thu-nghiem.md) | `BE-037`, `WEB-023`, `AND-021` | **CHƯƠNG 4:** Mục `4.1` (4.1.1–4.1.3), Mục `4.2` (4.2.1–4.2.5), Mục `4.3` (4.3.1–4.3.3 & **Bảng 4.1**) | Hoàn tất (Phase 10.2) |
| [`02-muc-4-4-huong-dan-cai-dat-va-van-hanh.md`](02-muc-4-4-huong-dan-cai-dat-va-van-hanh.md) | `BE-037`, `WEB-023`, `AND-021` | **Mục 4.4:** Hướng dẫn triển khai Docker Compose (`4.4.1`), Cài `.apk` & cấp quyền Camera (`4.4.2`), Hướng dẫn sử dụng 4 vai trò (`4.4.3`) | Hoàn tất (Phase 10.2) |
| [`03-ket-luan-va-huong-phat-trien.md`](03-ket-luan-va-huong-phat-trien.md) | `BE-037` | **KẾT LUẬN VÀ HƯỚNG PHÁT TRIỂN:** Kết quả đạt được (`1`), Hạn chế (`2`), Hướng phát triển tiếp theo (`3`) | Hoàn tất (Phase 10.2) |
| [`04-muc-4-2-6-ai-chatbot.md`](04-muc-4-2-6-ai-chatbot.md) | `AI-014` | **Mục 4.2.6:** Hoạt động thực tế AI Chatbot (`12+3` ca đánh giá, `0%` bịa mã, Fallback `5s`, `Hình 4.23`–`4.25`) | Hoàn tất (Phase 10.3) |
| [`05-kich-ban-demo-va-qa-bao-ve.md`](05-kich-ban-demo-va-qa-bao-ve.md) | `AI-014`, `IMP-25` | **Kịch bản Diễn tập Demo E2E 10 phút** (Plan A AWS EC2 `refurbcheck.store` + APK 4G & Plan B `localhost`) & **16 Câu hỏi Q&A Phản biện Hội đồng** | Hoàn tất (`Stage 6`) |
| [`RefurbCheck_Slide_Bao_Ve_DATN.pptx`](RefurbCheck_Slide_Bao_Ve_DATN.pptx) | `AI-014`, `IMP-25` | **Bộ 14 Slide trình chiếu bảo vệ ĐATN (16:9)** đồng bộ `H01` (`CLO 1–4`, `5` UC, Rate Limit, AWS EC2 HTTPS) & `14/14` Speaker Notes | Hoàn tất (`Stage 6`) |

---

## 2. Bảng ánh xạ Danh mục 28 Hình ảnh Chương 4 (`Hình 4.1` – `Hình 4.28`)

| Số hình | Mục báo cáo | Tên hình chuẩn hóa (dán vào Caption Word) | Tệp ảnh minh chứng |
|---|---|---|---|
| **Hình 4.1** | `4.2.1` | Lược đồ 14 bảng chuẩn 3NF, 13 chỉ mục tối ưu nghiệp vụ và 3 PostgreSQL Triggers khóa bất biến (`BR-04`) | [`../evidence/week9/fig_4_2_1_db_schema_indexes.png`](../evidence/week9/fig_4_2_1_db_schema_indexes.png) |
| **Hình 4.2** | `4.2.1` | Kết quả phân tích kế hoạch thực thi `EXPLAIN (ANALYZE, BUFFERS)` của 6 truy vấn cốt lõi trên dữ liệu PI 4.2 | [`../evidence/week9/fig_4_2_1_explain_analyze.png`](../evidence/week9/fig_4_2_1_explain_analyze.png) |
| **Hình 4.3** | `4.2.2` | Tổng quan giao diện tài liệu RESTful API tự động chuẩn OpenAPI 3.1 (Swagger UI `/docs`) | [`../evidence/week9/fig_4_2_2_swagger_overview.png`](../evidence/week9/fig_4_2_2_swagger_overview.png) |
| **Hình 4.4** | `4.2.2` | Chi tiết nhóm Endpoint cốt lõi và cấu trúc phản hồi JSON Envelope 4 trường trên Swagger UI | [`../evidence/week9/fig_4_2_2_swagger_endpoints.png`](../evidence/week9/fig_4_2_2_swagger_endpoints.png) |
| **Hình 4.5** | `4.2.3` | Giao diện Bảng điều khiển thống kê KPI, biểu đồ tỷ lệ lỗi 7 nhóm `BM-02` và cảnh báo tồn kho thấp trên Web Admin | [`../evidence/week9/fig_4_2_3_web_dashboard_kpi.png`](../evidence/week9/fig_4_2_3_web_dashboard_kpi.png) |
| **Hình 4.6** | `4.2.3` | Giao diện Biểu mẫu tiếp nhận thiết bị đầu vào (`BM-01`) hỗ trợ máy quét mã vạch USB và tải đủ 4 ảnh góc | [`../evidence/week9/fig_4_2_3_web_intake_bm01.png`](../evidence/week9/fig_4_2_3_web_intake_bm01.png) |
| **Hình 4.7** | `4.2.3` | Giao diện Danh sách thiết bị theo 9 trạng thái vòng đời, bộ lọc nhanh và tìm kiếm theo IMEI/Serial | [`../evidence/week9/fig_4_2_3_web_devices_list.png`](../evidence/week9/fig_4_2_3_web_devices_list.png) |
| **Hình 4.8** | `4.2.3` | Giao diện Phê duyệt xuất kho linh kiện nguyên tử Cổng 3 và chốt giá khóa phiếu bất biến | [`../evidence/week9/fig_4_2_3_web_approvals_gate3.png`](../evidence/week9/fig_4_2_3_web_approvals_gate3.png) |
| **Hình 4.9** | `4.2.3` | Giao diện Quản lý kho linh kiện thay thế, cảnh báo tồn kho dưới ngưỡng và tương thích dòng máy `N-M` | [`../evidence/week9/fig_4_2_3_web_parts_inventory.png`](../evidence/week9/fig_4_2_3_web_parts_inventory.png) |
| **Hình 4.10** | `4.2.3` | Giao diện Quản lý hóa đơn bán lẻ và tra cứu/xử lý phiếu bảo hành điện tử trên Web Dashboard | [`../evidence/week9/fig_4_2_3_web_sales_warranty.png`](../evidence/week9/fig_4_2_3_web_sales_warranty.png) |
| **Hình 4.11** | `4.2.4` | Màn hình Đăng nhập ứng dụng Android bản Release (R8) giới hạn riêng cho vai trò Kỹ thuật viên | [`../evidence/week9/fig_4_2_4_android_login.png`](../evidence/week9/fig_4_2_4_android_login.png) |
| **Hình 4.12** | `4.2.4` | Màn hình Hàng đợi chờ kiểm định (`PENDING_INSPECTION` đủ 4 ảnh góc) và điều hướng 3 phân hệ trên thiết bị thật | [`../evidence/week9/fig_4_2_4_android_queue_home.png`](../evidence/week9/fig_4_2_4_android_queue_home.png) |
| **Hình 4.13** | `4.2.4` | Màn hình CameraX + ML Kit hỗ trợ chuyển đổi 1 chạm giữa quét mã vạch/QR và đọc chữ OCR IMEI | [`../evidence/week9/fig_4_2_4_android_scanner_camerax.png`](../evidence/week9/fig_4_2_4_android_scanner_camerax.png) |
| **Hình 4.14** | `4.2.4` | Màn hình Checklist 25 hạng mục `BM-02` tối ưu một tay, bộ chọn linh kiện kho độc lập AI và thanh tính điểm/giá trực tiếp | [`../evidence/week9/fig_4_2_4_android_checklist_bm02.png`](../evidence/week9/fig_4_2_4_android_checklist_bm02.png) |
| **Hình 4.15** | `4.2.4` | Màn hình Trợ lý chẩn đoán AI trả về hướng dẫn đo kiểm 3 bước và thẻ linh kiện tồn kho thực tế trên máy thật | [`../evidence/week9/fig_4_2_4_android_ai_assistant.png`](../evidence/week9/fig_4_2_4_android_ai_assistant.png) |
| **Hình 4.16** | `4.2.4` | Minh chứng lưu nháp ngoại tuyến Room SQLite (`Chờ có mạng`) và đồng bộ tự động trên bản Release APK bật R8 | [`../evidence/week9/fig_4_2_4_android_offline_room_sync.png`](../evidence/week9/fig_4_2_4_android_offline_room_sync.png) |
| **Hình 4.17** | `4.2.4` | Màn hình Xác nhận hoàn tất thay thế linh kiện (`REFURBISHING`) đã ẩn đơn giá vốn đối với Kỹ thuật viên | [`../evidence/week9/fig_4_2_4_android_refurbish.png`](../evidence/week9/fig_4_2_4_android_refurbish.png) |
| **Hình 4.18** | `4.2.4` | Màn hình Chi tiết xử lý phiếu bảo hành (`IN_WARRANTY`) với tiến trình 4 bước và che bớt số điện thoại khách mua | [`../evidence/week9/fig_4_2_4_android_warranty.png`](../evidence/week9/fig_4_2_4_android_warranty.png) |
| **Hình 4.19** | `4.2.5` | Trang công khai Hộ chiếu Sản phẩm Số `/trace/:qrCode` trên điện thoại di động (`390px`) hiển thị đầy đủ 7 khối ưu tiên | [`../evidence/week9/fig_4_2_5_public_trace_mobile_390.png`](../evidence/week9/fig_4_2_5_public_trace_mobile_390.png) |
| **Hình 4.20** | `4.2.5` | Bố cục Responsive trên màn hình hẹp `360px` không tràn ngang, ưu tiên đầu trang Pin – Thay linh kiện – Điểm/Hạng | [`../evidence/week9/fig_4_2_5_public_trace_mobile_360.png`](../evidence/week9/fig_4_2_5_public_trace_mobile_360.png) |
| **Hình 4.21** | `4.2.5` | Hiển thị Trang tra cứu công khai `/trace/:qrCode` trên màn hình máy tính (`1280px`) hoàn toàn không lộ PII | [`../evidence/week9/fig_4_2_5_public_trace_desktop_1280.png`](../evidence/week9/fig_4_2_5_public_trace_desktop_1280.png) |
| **Hình 4.22** | `4.2.5` | Màn hình thông báo `404` thân thiện khi khách hàng quét mã QR không hợp lệ hoặc không tồn tại | [`../evidence/week9/fig_4_2_5_public_trace_404.png`](../evidence/week9/fig_4_2_5_public_trace_404.png) |
| **Hình 4.23** | `4.2.6` | Tổng hợp kết quả đánh giá AI Chatbot 12 kịch bản phần cứng (`0%` bịa mã) và biểu đồ độ trễ `< 5,0s` | [`../evidence/week9/fig_4_2_6_ai_eval_summary_latency.png`](../evidence/week9/fig_4_2_6_ai_eval_summary_latency.png) |
| **Hình 4.24** | `4.2.6` | Minh họa hội thoại chẩn đoán thực tế với ca còn hàng và ca hết hàng (`stock_quantity = 0`) | [`../evidence/week9/fig_4_2_6_ai_dialogue_normal_and_oos.png`](../evidence/week9/fig_4_2_6_ai_dialogue_normal_and_oos.png) |
| **Hình 4.25** | `4.2.6` | Minh chứng ép lỗi Timeout `> 5,0s`, HTTP `503` và HTTP `429` kích hoạt chế độ Fallback kho linh kiện | [`../evidence/week9/fig_4_2_6_ai_fallback_5s_evidence.png`](../evidence/week9/fig_4_2_6_ai_fallback_5s_evidence.png) |
| **Hình 4.26** | `4.3.3` | Bảng tổng hợp kết quả kiểm thử tải Locust 50 người dùng đồng thời (`5.897` requests, `0%` lỗi, `p95 = 120 ms`) | [`../evidence/week9/fig_4_3_3_locust_summary.png`](../evidence/week9/fig_4_3_3_locust_summary.png) |
| **Hình 4.27** | `4.3.3` | Biểu đồ biến thiên thông lượng (`req/s`) và độ trễ (`p50`/`p95`) trong phiên kiểm thử tải 45 giây | [`../evidence/week9/fig_4_3_3_locust_charts.png`](../evidence/week9/fig_4_3_3_locust_charts.png) |
| **Hình 4.28** | `4.3.3` | Biểu đồ hiệu năng đo trên thiết bị vật lý Xiaomi Android 16 (ML Kit Barcode/OCR `< 1,0s`, Release R8 & Room DB) | [`../evidence/week9/fig_4_3_3_android_scan_offline_metrics.png`](../evidence/week9/fig_4_3_3_android_scan_offline_metrics.png) |

---

## 3. Lưu ý rà soát đồng bộ Chương 2–3 trước khi in Báo cáo Word

Khi cập nhật Chương 4 và Kết luận vào file `.docx` gốc, sinh viên đồng thời áp dụng đủ **12 mục hiệu đính Chương 2–3** đã liệt kê chi tiết trong [`../Bảng Đối Soát & Chỉnh Sửa Đồng Bộ Báo Cáo ĐATN.md`](../B%E1%BA%A3ng%20%C4%90%E1%BB%91i%20So%C3%A1t%20%26%20Ch%E1%BB%89nh%20S%E1%BB%ADa%20%C4%90%E1%BB%93ng%20B%E1%BB%99%20B%C3%A1o%20C%C3%A1o%20%C4%90ATN.md) (bổ sung cột `suggested_part_id`, đổi IMEI sang Partial Unique Index `BR-01`, đủ 3 Trigger khóa bất biến `BR-04`, bổ sung trạng thái `LOCKED` & nhánh tắt `BR-02`, tách `GET /qr-label` chỉ đọc với `POST /mark-ready`, và bổ sung `POST /start-inspection`, `POST /complete-refurbish` vào Bảng 3.8) để toàn bộ quyển báo cáo đồng nhất 100% với mã nguồn triển khai.
