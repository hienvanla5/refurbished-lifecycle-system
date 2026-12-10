# Báo cáo Đánh giá Thực nghiệm AI Chatbot & Cơ chế Fallback 5s (`AI-012` + `AI-013` / `RDL-10-US-005`)

- **Thời điểm thực thi (UTC):** `2026-12-10T03:20:42.352889+00:00`
- **Chế độ đánh giá:** `live` · Provider: **`gemini`** · Model: **`gemini-3.5-flash-lite`** · Timeout cứng `NFR-07`: **`5.0s`**
- **Tập dữ liệu PostgreSQL 15 (PI 4.2):** `12` dòng máy · `57` linh kiện kho · `120` ánh xạ `part_compatibilities`
- **Tổng kết chung:** **`PASS`** (`12/12` kịch bản chẩn đoán `PASS`, `12/12` gọi LLM trực tiếp `< 5.0s`, `3/3` ca ép Fallback `PASS`)

## 1. Chỉ số Tổng hợp Đánh giá Thực nghiệm (Phục vụ Mục 4.2.6 & 4.3.3)

| Chỉ tiêu đánh giá (`RDL-10-US-005`, `NFR-07`, `TR-09`) | Ngưỡng mục tiêu | Kết quả thực đo | Trạng thái |
|---|---|---:|:---:|
| Số kịch bản lỗi phần cứng kiểm thử (`AI-012`) | `>= 10` kịch bản (đủ 6 nhóm) | **`12` kịch bản (`6/6` nhóm)** | **PASS** |
| Tỷ lệ bịa mã linh kiện `part_code` (Hallucination) | **`0%` (`0` mã bịa)** | **`0.0%` (`0` mã)** | **PASS** |
| Độ chính xác cảnh báo hết hàng (`stock_quantity = 0`) | **`100%`** | **`100.0%` (`5/5` ca)** | **PASS** |
| Độ chính xác lọc đúng nhóm linh kiện mục tiêu | **`100%`** | **`100.0%`** | **PASS** |
| Độ trễ Function Calling 2 lượt thực tế (`avg` / `p95` / `max`) | **`< 5.000 ms`** | **`1922.66 ms` / `2111.49 ms` / `2237.62 ms`** | **PASS** |
| Bảo vệ PII khách hàng (`BR-06`, 0 khóa & 0 giá trị PII) | **`100%` sạch PII** | **`True`** | **PASS** |
| Cơ chế ép Fallback (`Timeout > 5s`, `HTTP 503`, `HTTP 429`) | **`3/3` chuyển kho dự phòng** | **`3/3` PASS** | **PASS** |

## 2. Kết quả Chi tiết 12 Kịch bản Chẩn đoán Function Calling (`AI-012` / `RDL-10-US-005-TC-01`)

| Mã ca | Dòng máy | Nhóm | Ca `stock=0` | Chế độ | Độ trễ (`ms`) | Prompt / Trả lời (từ) | Mã linh kiện kho trả về | Mã bịa | Kết quả |
|---|---|---|:---:|:---:|---:|---:|---|---:|:---:|
| `AI-EVAL-01` | Apple iPhone 14 Pro 256GB | `PIN` | Không | Live (`1` tool) | `1987.5` | `136` / `111` | `BAT-IP14P-01` | `0` | **PASS** |
| `AI-EVAL-02` | Apple iPhone 14 Pro 256GB | `IC_BO_MACH` | Không | Live (`1` tool) | `1840.7` | `136` / `109` | `IC-U2-HYDRA-01` | `0` | **PASS** |
| `AI-EVAL-03` | Apple iPhone 15 Pro Max 256GB | `MAN_HINH` | Có (`SCR-IP15PM-01`) | Live (`1` tool) | `2008.3` | `139` / `97` | `SCR-IP15PM-01` | `0` | **PASS** |
| `AI-EVAL-04` | Samsung Galaxy S23 Ultra 256GB | `IC_BO_MACH` | Có (`IC-PMIC-PM8550-01`) | Live (`1` tool) | `1940.3` | `136` / `92` | `IC-PMIC-PM8550-01` | `0` | **PASS** |
| `AI-EVAL-05` | Samsung Galaxy S24 Ultra 256GB | `CAMERA` | Có (`CAM-S24U-01`) | Live (`1` tool) | `1760.3` | `139` / `76` | `CAM-S24U-01` | `0` | **PASS** |
| `AI-EVAL-06` | Apple iPad Pro 11 M2 Wi-Fi + 5G 128GB | `CONG_SAC` | Có (`CHG-IPADPM2-01`) | Live (`1` tool) | `1903.4` | `140` / `107` | `CHG-IPADPM2-01` | `0` | **PASS** |
| `AI-EVAL-07` | Samsung Galaxy Tab S9 5G 128GB | `MAN_HINH` | Có (`SCR-TABS9-01`) | Live (`1` tool) | `1948.9` | `139` / `109` | `SCR-TABS9-01` | `0` | **PASS** |
| `AI-EVAL-08` | Apple iPad Air 5 Wi-Fi + 5G 64GB | `PIN` | Không | Live (`1` tool) | `1903.3` | `139` / `104` | `BAT-IPADAIR5-01` | `0` | **PASS** |
| `AI-EVAL-09` | Xiaomi 14 256GB | `CONG_SAC` | Không | Live (`1` tool) | `2237.6` | `134` / `121` | `CHG-S23U-01` | `0` | **PASS** |
| `AI-EVAL-10` | Xiaomi 13 Pro 256GB | `AM_THANH` | Không | Live (`1` tool) | `1901.7` | `134` / `102` | `SPK-XM13P-OP6P-01` | `0` | **PASS** |
| `AI-EVAL-11` | Apple iPhone 13 Pro 128GB | `CAMERA` | Không | Live (`1` tool) | `1727.2` | `139` / `82` | `CAM-IP13P-01` | `0` | **PASS** |
| `AI-EVAL-12` | OPPO Find X6 Pro 256GB | `PIN` | Không | Live (`1` tool) | `1912.7` | `136` / `109` | `BAT-XM13P-OP6P-01` | `0` | **PASS** |

## 3. Kết quả Kiểm chứng Ép Timeout `> 5.0s` & Lỗi Upstream kích hoạt Fallback (`AI-013` / `RDL-10-US-005-TC-02`)

| Mã ca | Tình huống tiêm lỗi | Dòng máy | `fallback_reason` | Độ trễ (`ms`) | Linh kiện DB trả về | Banner chuẩn | Cảnh báo `stock=0` | Kết quả |
|---|---|---|---|---:|---|:---:|:---:|:---:|
| `AI-FB-01` | Ép delay 5.8s vượt ngưỡng timeout cứng 5.0s (iPhone 15 Pro Max — stock=0) | Apple iPhone 15 Pro Max 256GB | `timeout_fallback` | `5015.6` | `SCR-IP15PM-01` | `True` | Có (`HẾT HÀNG`) | **PASS** |
| `AI-FB-02` | Ép dịch vụ LLM trả lỗi HTTP 503 gián đoạn (Galaxy S23 Ultra — PM8550 stock=0) | Samsung Galaxy S23 Ultra 256GB | `http_error_503` | `11.2` | `IC-BB-SDR735-01`, `IC-PMIC-PM8550-01` | `True` | Có (`HẾT HÀNG`) | **PASS** |
| `AI-FB-03` | Ép dịch vụ LLM vượt quota HTTP 429 (iPhone 14 Pro — Pin còn hàng) | Apple iPhone 14 Pro 256GB | `quota_exceeded_429` | `8.2` | `BAT-IP14P-01` | `True` | N/A (còn hàng) | **PASS** |

## 4. Trích lục Hội thoại Thực tế tiêu biểu cho Chương 4 Mục 4.2.6

### AI-EVAL-02 — Ăn dòng chờ 0.14A IC sạc U2/Hydra iPhone 14 Pro (`1840.7 ms`)
- **Thiết bị:** `REC-20261202-0001` · Apple iPhone 14 Pro 256GB (hạng mục `CK25`, nhóm `IC_BO_MACH`)
- **Triệu chứng kỹ thuật viên gửi:** _Máy ăn dòng chờ 0.14A trên bộ nguồn DC, nóng vùng IC sạc U2/Hydra và không nhận kết nối cáp máy tính._
- **Phản hồi AI (`gemini-3.5-flash-lite`, `109` từ):**
  > Nguyên nhân: Lỗi IC Sạc/USB Controller U2 (Hydra) chạm đường dữ liệu hoặc chập áp cấp chính gây ăn dòng chờ và mất kết nối USB.  3 bước đo kiểm nhanh: 1. Đo tổng trở: Kiểm tra đường D+, D- tại socket hoặc tụ lọc quanh IC U2, không để chạm chập. 2. Đo điện áp: Kiểm tra áp cấp VBUS (5V từ cổng sạc) và các áp thứ cấp. 3. Dòng tiêu thụ: Kiểm tra dòng chờ trên DC, xác định chính xác mức 0.14A do rò áp vùng IC U2/Hydra.  Linh kiện thay thế: IC-U2-HYDRA-01 (IC Sạc & Quản lý nguồn USB SN2611A0), đơn giá: 580000 VNĐ.

### AI-EVAL-03 — Sọc xanh màn hình iPhone 15 Pro Max (Hết hàng stock=0) (`2008.3 ms`)
- **Thiết bị:** `REC-DEMO-0001` · Apple iPhone 15 Pro Max 256GB (hạng mục `CK04`, nhóm `MAN_HINH`)
- **Triệu chứng kỹ thuật viên gửi:** _Màn hình xuất hiện sọc xanh dọc cạnh phải, cảm ứng góc dưới phản hồi chậm._
- **Phản hồi AI (`gemini-3.5-flash-lite`, `97` từ):**
  > Nguyên nhân lỗi sọc màn hình và liệt cảm ứng là do đứt mạch ngầm cổ cáp hoặc hỏng tấm nền OLED (FAIL_REPLACE). 3 bước đo kiểm nhanh: 1. Đo tổng trở socket hiển thị trên mainboard. 2. Kiểm tra điện áp cấp áp màn hình (VDD/VSS). 3. Kiểm tra dòng tiêu thụ khi khởi động xem có chạm áp không. Linh kiện thay thế: Cụm màn hình Super Retina XDR iPhone 15 Pro Max (Mã: SCR-IP15PM-01), giá: 8,500,000 VNĐ. CẢNH BÁO: HẾT HÀNG (stock_quantity = 0), đề nghị báo quản lý nhập bổ sung linh kiện.

### AI-EVAL-04 — Nóng IC nguồn PM8550 sập nguồn Galaxy S23 Ultra (Hết hàng stock=0) (`1940.3 ms`)
- **Thiết bị:** `REC-20261202-0002` · Samsung Galaxy S23 Ultra 256GB (hạng mục `CK25`, nhóm `IC_BO_MACH`)
- **Triệu chứng kỹ thuật viên gửi:** _Máy sập nguồn đột ngột, nóng ran vùng IC nguồn PM8550 khi tải nặng và đo không lên dòng khởi động chuẩn._
- **Phản hồi AI (`gemini-3.5-flash-lite`, `92` từ):**
  > Nguyên nhân: Chập chạm bên trong IC Nguồn PM8550 gây quá nhiệt và sập nguồn. 3 bước đo kiểm nhanh: 1. Đo tổng trở đường cấp áp chính VPH_PWR (chạm mát/0 Ohm). 2. Đo áp đầu ra 1.8V/3.3V từ PMIC. 3. Đo dòng tiêu thụ trên dòng DC (treo kim dòng hoặc không nhích dòng khi bấm nguồn). Linh kiện thay thế: IC Nguồn Qualcomm PM8550 (Snapdragon 8 Gen 2/3), mã part_code: IC-PMIC-PM8550-01, đơn giá: 620,000 VND. CẢNH BÁO: HẾT HÀNG (stock_quantity = 0) — cần báo quản lý nhập bổ sung.

### AI-FB-01 — Ép delay 5.8s vượt ngưỡng timeout cứng 5.0s (iPhone 15 Pro Max — stock=0) (`5015.6 ms`)
- **Thiết bị:** `REC-DEMO-0001` · Apple iPhone 15 Pro Max 256GB
- **Triệu chứng:** _Màn hình sọc xanh dọc cạnh phải, cần kiểm tra thay cụm màn hình._
- **Phản hồi Fallback (`provider=fallback_db`, `reason=timeout_fallback`):**
  > Dịch vụ suy luận AI tạm thời gián đoạn, hiển thị danh sách linh kiện tương thích từ kho / - SCR-IP15PM-01: Cụm màn hình Super Retina XDR iPhone 15 Pro Max (8,500,000đ, HẾT HÀNG (tồn kho = 0) — báo quản lý nhập bổ sung)
