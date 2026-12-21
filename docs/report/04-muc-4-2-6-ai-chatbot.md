# 4.2.6. Hoạt động thực tế của AI Chatbot

> *Bản thảo hoàn thiện chuẩn học thuật (Tuần 10 — `AI-014`), dán trực tiếp vào **Mục 4.2.6** của Chương 4 trong Báo cáo ĐATN. Toàn bộ số liệu và trích lục hội thoại được trích xuất nguyên bản từ kết quả đánh giá thực nghiệm sống tại `docs/evidence/week9/ai_evaluation_report.md` và `ai_evaluation_results.json`.*

---

Mô-đun **Trợ lý chẩn đoán AI (`AIAssistantService`)** được xây dựng phía Backend tại endpoint **`POST /api/v1/ai/diagnose`** (khóa phân quyền RBAC dành riêng cho `TECHNICIAN`, khóa API chỉ lưu trong `.env` phía máy chủ — tuyệt đối không nhúng trên ứng dụng Android), vận hành theo kiến trúc **LLM Function Calling 2 lượt** (Hình 3.7) gắn trực tiếp với công cụ **`search_compatible_spare_parts`** truy vấn kho linh kiện thực tế trên PostgreSQL 15 thông qua chỉ mục `idx_part_compat_model`.

### a) Cơ chế bảo đảm độ tin cậy và chống suy diễn (`NFR-07`, `TR-09`)

Nhằm khắc phục điểm nghẽn tra cứu lỗi phần cứng/IC mất `15–20` phút (`KS04`) đồng thời ngăn chặn tuyệt đối rủi ro mô hình ngôn ngữ bịa đặt mã linh kiện hoặc làm treo luồng kiểm định khi mạng không ổn định, hệ thống cài đặt 4 lớp kiểm soát thực tế:

1. **Nạp ngữ cảnh động không chứa PII (`AIContextService`):** Tự động lấy thông tin dòng máy (`model_id`, tên thương mại) và danh sách các hạng mục `BM-02` đang ghi nhận lỗi (`DEGRADED`/`FAIL_REPLACE`) từ CSDL và phiên chấm điểm hiện tại; giới hạn chặt System Prompt dưới `250` từ tiếng Việt (`134–140` từ thực tế) để giảm tối đa độ trễ xử lý token.
2. **Ép gọi công cụ kho và khóa cứng `model_id` (`SparePartsToolExecutor`):** Ở Lượt 1, mô hình bắt buộc gọi `search_compatible_spare_parts(model_id, category, keyword)` (lọc đúng 1 trong 6 nhóm `PIN`, `MAN_HINH`, `CAMERA`, `IC_BO_MACH`, `CONG_SAC`, `AM_THANH`, sắp xếp linh kiện còn hàng lên đầu). Tham số `model_id` bị khóa cứng phía máy chủ theo thiết bị đang kiểm định để AI không thể gợi ý nhầm linh kiện của dòng máy khác.
3. **Lớp hậu kiểm chống bịa mã & ép cảnh báo hết hàng (`stock_quantity = 0`):** Trước khi trả kết quả về ứng dụng Android, lớp hậu kiểm dùng biểu thức chính quy đối chiếu toàn bộ chuỗi định dạng mã linh kiện xuất hiện trong văn bản trả lời với tập mã thực do PostgreSQL vừa trả về; mọi mã không tồn tại trong kho bị tước bỏ ngay lập tức, đồng thời tự động chèn cảnh báo rõ **`HẾT HÀNG (stock_quantity = 0)`** nếu mô hình bỏ sót.
4. **Ngân sách thời gian đơn điệu cứng `5,0s` & Fallback kho trực tiếp (`MonotonicDeadline`):** Tổng thời gian chờ kết nối TLS và đọc phản hồi cho cả 2 lượt LLM bị giới hạn chặt trong `5,0` giây. Ngay khi vượt ngưỡng `5,0s`, mất mạng hoặc gặp lỗi upstream (`HTTP 503`/`HTTP 429`), hệ thống lập tức chuyển sang chế độ **Fallback** truy vấn thẳng bảng `part_compatibilities` theo nhóm mục tiêu (`preferred_category`) hoặc từ khóa triệu chứng và trả về danh sách thẻ linh kiện thực tế kèm thông báo dự phòng chuẩn.

### b) Kết quả đánh giá thực nghiệm trên 12 kịch bản lỗi phần cứng (`AI-012`)

Đợt đánh giá tự động sống (`make eval-ai`) được thực thi trực tiếp với mô hình **Google Gemini (`gemini-3.5-flash-lite`, `thinkingLevel=minimal`, HTTP keep-alive, timeout cứng `5,0s`)** trên cơ sở dữ liệu PostgreSQL 15 PI 4.2 (`12` dòng máy gồm cả Smartphone và Tablet hỗ trợ SIM, `57` linh kiện kho, `120` ánh xạ `part_compatibilities`), bao phủ đủ **`6/6` nhóm linh kiện** và **`5` tình huống linh kiện hết hàng (`stock = 0`)**.

**Bảng 4.2a: Tổng hợp các chỉ tiêu nghiệm thu chất lượng mô-đun AI Chatbot (`RDL-10-US-005`)**

| Chỉ tiêu đánh giá (`NFR-07`, `TR-09`) | Ngưỡng mục tiêu | Kết quả thực đo | Đánh giá |
|---|---|---:|:---:|
| Quy mô kịch bản phần cứng kiểm thử | `>= 10` ca phủ đủ 6 nhóm | **`12` kịch bản (`6/6` nhóm, 12 dòng máy)** | **PASS** |
| Tỷ lệ phản hồi LLM trực tiếp thành công | Ổn định `< 5,0s` | **`12/12` (`100%`)**, `0` lần fallback ngoài ý muốn | **PASS** |
| **Tỷ lệ bịa mã linh kiện `part_code` (Hallucination)** | **`0%` (`0` mã bịa)** | **`0,0%` (`0` mã bịa)** | **PASS** |
| **Độ chính xác cảnh báo hết hàng (`stock_quantity = 0`)** | **`100%`** | **`100,0%` (`5/5` ca)** | **PASS** |
| Độ chính xác lọc đúng nhóm linh kiện mục tiêu | `100%` | **`100,0%` (`12/12` ca)** | **PASS** |
| **Độ trễ Function Calling 2 lượt (`avg` / `p95` / `max`)** | **`< 5.000 ms`** | **`1.922,7 ms` / `2.111,5 ms` / `2.237,6 ms`** | **PASS** |
| Độ dài System Prompt / Phản hồi tiếng Việt | `<= 250` từ | `134–140` từ / `76–121` từ | **PASS** |
| Bảo vệ dữ liệu cá nhân PII (`BR-06`) | `0` trường/giá trị PII | **`100%` sạch PII** | **PASS** |
| Ép lỗi Fallback (`Timeout > 5s`, `HTTP 503`, `HTTP 429`) | `3/3` chuyển kho dự phòng | **`3/3` `PASS`** (`5.015,6 ms` / `11,2 ms` / `8,2 ms`) | **PASS** |

![Hình 4.23: Tổng hợp kết quả đánh giá AI Chatbot 12 kịch bản phần cứng (0% bịa mã) và biểu đồ độ trễ < 5,0s](../evidence/week9/fig_4_2_6_ai_eval_summary_latency.png)
*Hình 4.23: Tổng hợp kết quả đánh giá AI Chatbot 12 kịch bản phần cứng (`0%` bịa mã) và biểu đồ độ trễ `< 5,0s`*

**Bảng 4.2b: Kết quả chi tiết 12 kịch bản chẩn đoán sống qua Function Calling (`gemini-3.5-flash-lite`)**

| Mã ca | Thiết bị kiểm định | Nhóm lỗi | Tồn kho (`stock=0`) | Độ trễ (ms) | Mã linh kiện kho gợi ý | Mã bịa | Kết quả |
|---|---|---|:---:|---:|---|---:|:---:|
| `AI-EVAL-01` | Apple iPhone 14 Pro 256GB | `PIN` | Còn hàng | `1.987,5` | `BAT-IP14P-01` | `0` | **PASS** |
| `AI-EVAL-02` | Apple iPhone 14 Pro 256GB | `IC_BO_MACH` | Còn hàng | `1.840,7` | `IC-U2-HYDRA-01` | `0` | **PASS** |
| `AI-EVAL-03` | Apple iPhone 15 Pro Max 256GB | `MAN_HINH` | **Hết hàng (`0`)** | `2.008,3` | `SCR-IP15PM-01` | `0` | **PASS** |
| `AI-EVAL-04` | Samsung Galaxy S23 Ultra 256GB | `IC_BO_MACH` | **Hết hàng (`0`)** | `1.940,3` | `IC-PMIC-PM8550-01` | `0` | **PASS** |
| `AI-EVAL-05` | Samsung Galaxy S24 Ultra 256GB | `CAMERA` | **Hết hàng (`0`)** | `1.760,3` | `CAM-S24U-01` | `0` | **PASS** |
| `AI-EVAL-06` | Apple iPad Pro 11 M2 5G 128GB | `CONG_SAC` | **Hết hàng (`0`)** | `1.903,4` | `CHG-IPADPM2-01` | `0` | **PASS** |
| `AI-EVAL-07` | Samsung Galaxy Tab S9 5G 128GB | `MAN_HINH` | **Hết hàng (`0`)** | `1.948,9` | `SCR-TABS9-01` | `0` | **PASS** |
| `AI-EVAL-08` | Apple iPad Air 5 Wi-Fi + 5G 64GB | `PIN` | Còn hàng | `1.903,3` | `BAT-IPADAIR5-01` | `0` | **PASS** |
| `AI-EVAL-09` | Xiaomi 14 256GB | `CONG_SAC` | Còn hàng | `2.237,6` | `CHG-S23U-01` | `0` | **PASS** |
| `AI-EVAL-10` | Xiaomi 13 Pro 256GB | `AM_THANH` | Còn hàng | `1.901,7` | `SPK-XM13P-OP6P-01` | `0` | **PASS** |
| `AI-EVAL-11` | Apple iPhone 13 Pro 128GB | `CAMERA` | Còn hàng | `1.727,2` | `CAM-IP13P-01` | `0` | **PASS** |
| `AI-EVAL-12` | OPPO Find X6 Pro 256GB | `PIN` | Còn hàng | `1.912,7` | `BAT-XM13P-OP6P-01` | `0` | **PASS** |

### c) Trích lục kịch bản hội thoại thực tế (ca còn hàng & ca hết hàng `stock = 0`)

- **Tình huống 1 — Lỗi ăn dòng chờ IC sạc U2/Hydra trên iPhone 14 Pro (`AI-EVAL-02`, còn hàng, `1.840,7 ms`):**
  - *Kỹ thuật viên nhập:* “Máy ăn dòng chờ 0.14A trên bộ nguồn DC, nóng vùng IC sạc U2/Hydra và không nhận kết nối cáp máy tính.”
  - *Trợ lý AI phản hồi (`109` từ):* Xác định nguyên nhân chạm đường dữ liệu/rò áp trên IC sạc U2 (Hydra), hướng dẫn 3 bước đo kiểm nhanh (đo tổng trở `D+/D-`, kiểm tra áp cấp `VBUS 5V`, kẹp nguồn DC xác nhận dòng rò `0.14A`) và đề xuất chính xác mã kho **`IC-U2-HYDRA-01`** (*IC Sạc & Quản lý nguồn USB SN2611A0*, `580.000 VNĐ`, còn hàng) đi kèm thẻ gắn 1 chạm vào hạng mục kiểm định.
- **Tình huống 2 — Sọc xanh màn hình iPhone 15 Pro Max (`AI-EVAL-03`, hết hàng `stock = 0`, `2.008,3 ms`):**
  - *Kỹ thuật viên nhập:* “Màn hình xuất hiện sọc xanh dọc cạnh phải, cảm ứng góc dưới phản hồi chậm.”
  - *Trợ lý AI phản hồi (`97` từ):* Hướng dẫn đo tổng trở socket hiển thị và kiểm tra áp `VDD/VSS`, gợi ý đúng mã kho **`SCR-IP15PM-01`** (*Cụm màn hình Super Retina XDR iPhone 15 Pro Max*, `8.500.000 VNĐ`) kèm cảnh báo tường minh **`HẾT HÀNG (stock_quantity = 0), đề nghị báo quản lý nhập bổ sung linh kiện`**.

![Hình 4.24: Minh họa hội thoại chẩn đoán thực tế với ca còn hàng và ca hết hàng (stock_quantity = 0)](../evidence/week9/fig_4_2_6_ai_dialogue_normal_and_oos.png)
*Hình 4.24: Minh họa hội thoại chẩn đoán thực tế với ca còn hàng và ca hết hàng (`stock_quantity = 0`)*

### d) Kiểm chứng cơ chế ép Timeout `> 5,0s` và kích hoạt Fallback (`AI-013`)

Để nghiệm thu kịch bản ngoại lệ `UC02-E3` và `RDL-10-US-005-TC-02`, bộ kiểm thử dựng máy chủ giả lập tiêm 3 loại sự cố dịch vụ LLM trực tiếp trên luồng `AIAssistantService`:

**Bảng 4.2c: Kết quả kiểm chứng ép lỗi kích hoạt cơ chế Fallback kho trực tiếp**

| Mã ca | Tình huống tiêm lỗi upstream | Lý do Fallback (`fallback_reason`) | Thời gian phản hồi (ms) | Linh kiện kho trả về | Cảnh báo `stock=0` | Kết quả |
|---|---|---|---:|---|:---:|:---:|
| `AI-FB-01` | Ép máy chủ LLM trễ `5,8s > 5,0s` (iPhone 15 Pro Max — Màn hình) | `timeout_fallback` | **`5.015,6`** | `SCR-IP15PM-01` | Có (`HẾT HÀNG`) | **PASS** |
| `AI-FB-02` | Ép máy chủ LLM trả `HTTP 503` (Galaxy S23 Ultra — IC nguồn) | `http_error_503` | **`11,2`** | `IC-BB-SDR735-01`, `IC-PMIC-PM8550-01` | Có (`HẾT HÀNG`) | **PASS** |
| `AI-FB-03` | Ép máy chủ LLM vượt quota `HTTP 429` (iPhone 14 Pro — Pin) | `quota_exceeded_429` | **`8,2`** | `BAT-IP14P-01` | N/A (còn hàng) | **PASS** |

Trong cả 3 trường hợp, hệ thống đều trả về `HTTP 200` kèm cờ `is_fallback = true`, thông báo dự phòng chuẩn tiếng Việt (*“Dịch vụ suy luận AI tạm thời gián đoạn, hiển thị danh sách linh kiện tương thích từ kho”*), lọc đúng nhóm linh kiện mục tiêu không bị trộn chéo sang nhóm khác và duy trì cảnh báo tồn kho bằng `0`, đảm bảo công tác kiểm định của kỹ thuật viên không bao giờ bị gián đoạn. Bổ sung kiểm chứng trực tiếp trên môi trường **AWS EC2 `https://refurbcheck.store`** xác nhận Gemini `gemini-3.5-flash-lite` phản hồi sống trong **`2.970,85 ms < 5.000 ms`** (`0%` bịa mã, gợi ý đúng `SCR-IP14P-01`) và tự động chuyển Fallback PostgreSQL tại `5.058,71 ms` khi độ trễ mạng chạm ngưỡng `5,0s`.

![Hình 4.25: Minh chứng ép lỗi Timeout > 5,0s, HTTP 503 và HTTP 429 kích hoạt chế độ Fallback kho linh kiện](../evidence/week9/fig_4_2_6_ai_fallback_5s_evidence.png)
*Hình 4.25: Minh chứng ép lỗi Timeout `> 5,0s`, HTTP `503` và HTTP `429` kích hoạt chế độ Fallback kho linh kiện*
