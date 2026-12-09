# Đặc tả Quy tắc Nghiệp vụ & Kỹ thuật (Single Source of Truth)

> Nguồn đối chiếu: Chương 2–3 & Phụ lục 1 Báo cáo ĐATN, [Bảng Đối Soát & Chỉnh Sửa Đồng Bộ Báo Cáo ĐATN.md](../Bảng%20Đối%20Soát%20%26%20Chỉnh%20Sửa%20Đồng%20Bộ%20Báo%20Cáo%20%C4%90ATN.md) và tab `Business Rules (Quy tắc)` trong file WBS Excel.

---

## 1. Máy trạng thái vòng đời 9 bước (`BR-02`, `TR-02`, `TR-05`, `TR-06`)

```text
[Tiếp nhận BM-01 + đủ 4 ảnh góc]
        │
        ▼
PENDING_INSPECTION
        │  POST /devices/{id}/start-inspection (TECHNICIAN)
        ▼
   INSPECTING
        ├──(Cổng 1: REJECTED hoặc Cổng 2: Seller từ chối)──► RETURNED_TO_SELLER
        │
        └──(Cổng 2: Seller đồng ý)──► WAITING_APPROVAL
                                            ├──(Có linh kiện FAIL_REPLACE: POST /approve-parts)──► REFURBISHING
                                            │                                                           │
                                            │   POST /inspections/{id}/complete-refurbish (TECHNICIAN)  │
                                            │                                                           ▼
                                            └──(Nhánh tắt: 0 linh kiện thay, POST /lock)───────────► LOCKED
                                                                                                        │
                                                                    POST /devices/{id}/mark-ready       │
                                                                                                        ▼
                                                                                                  READY_FOR_SALE
                                                                                                        │
                                                                            POST /sales/invoices        ▼
                                                                                                      SOLD ◄──► IN_WARRANTY
```

**Lưu ý chuyển trạng thái nghiêm ngặt:**
- Không được bỏ qua `LOCKED`.
- Nếu thiết bị bị kẹt ở `INSPECTING` nhưng **chưa có phiếu kiểm định `BM-02`** nộp lên hệ thống (ví dụ kỹ thuật viên cũ nghỉ đột xuất), chỉ `ADMIN` mới được gọi `POST /api/v1/devices/{device_id}/release-inspection` (`SELECT ... FOR UPDATE`) để trả máy về `PENDING_INSPECTION` kèm nhật ký `RELEASE_INSPECTION`.
- Nếu máy đang ở `REFURBISHING`, **bắt buộc** Kỹ thuật viên gọi `complete-refurbish` (ghi `replacement_history.replaced_by`, hoàn điểm mục thay đạt chuẩn và tính lại `OverallScore`/`OverallGrade`) trước khi Admin gọi `POST /lock`.
- `GET /api/v1/devices/{device_id}/qr-label` là API chỉ đọc, KHÔNG tự chuyển sang `READY_FOR_SALE`.

---

## 2. Công thức Chấm điểm, Xếp hạng & Bảo hành (`BR-03`, `TR-07`)

### Công thức tính điểm & giá đề xuất
- **OverallScore** $= \max(0, 100 - \sum \text{deducted\_points})$ tính trên đủ 25 hạng mục `CK01–CK25` đang ở trạng thái `DEGRADED` hoặc `FAIL_REPLACE`.
- **SuggestedPrice** $= \max(0, \text{BaseMarketPrice} \times \frac{\text{OverallScore}}{100} - \text{TotalReplacementCost})$.
- Python (`backend`) và Kotlin (`android-app`) phải dùng chung bộ test vector `scoring_test_vectors.json`.

### Luật phân hạng (xét tuyệt đối từ trên xuống)
1. **`REJECTED`:** `OverallScore < 60` **HOẶC** hạng mục `CK25` (Mainboard & Ổn định nhiệt) ở trạng thái `FAIL_REPLACE` không thể khắc phục ổn định.
2. **`A` (Like New):** `OverallScore >= 90` **VÀ** không có bất kỳ hạng mục nào `FAIL_REPLACE` / thay thế (linh kiện nguyên bản 100%).
3. **`B` (Good):** `75 <= OverallScore <= 89`, **HOẶC** `OverallScore >= 90` nhưng có thay thế linh kiện hao mòn tiêu chuẩn (ví dụ: Pin `CK08`/`CK09`, mặt kính `CK02`) ghi nhận trong `replacement_history`.
4. **`C` (Fair):** `60 <= OverallScore <= 74`, **HOẶC** có thay thế mô-đun chức năng chính (màn hình, camera, cảm biến) nhưng vận hành ổn định.

### Chính sách bảo hành điện tử theo hạng (`TR-07`)
- Hạng `A`: `12` tháng | Hạng `B`: `6` tháng | Hạng `C`: `3` tháng (`CHECK warranty_months IN (3, 6, 12)`).

---

## 3. Bảng 6 Quy tắc Cốt lõi (`BR-01..06`) & 10 Quy tắc Triển khai (`TR-01..10`)

<!-- SYNC_RULES_START -->
| Mã | Tên quy tắc | Đối tượng dữ liệu | Quy chuẩn thực thi | Story liên quan |
|---|---|---|---|---|
| `BR-01` | [Báo cáo] Định danh thiết bị duy nhất theo luồng đang xử lý (IMEI 15 chữ số) | `devices.imei_1`, `devices.imei_2` | Regex `^[0-9]{15}$`; dùng Partial Unique Index `WHERE status NOT IN ('RETURNED_TO_SELLER', 'SOLD')` để cho phép thu mua lại máy cũ đã bán/đã trả. | `RDL-02-US-001`, `RDL-03-US-001` |
| `BR-02` | [Báo cáo] Vòng đời trạng thái thiết bị tuần tự (State Machine đầy đủ) | `devices.status` | 9 trạng thái tuần tự theo sơ đồ vòng đời (bao gồm nhánh tắt `WAITING_APPROVAL -> LOCKED` khi 0 thay thế); chặn nhảy cóc với HTTP `409`. | `RDL-02-US-001`..`RDL-08-US-001` |
| `BR-03` | [Báo cáo] Công thức chấm điểm, xếp hạng ưu tiên và định giá đề xuất | `inspection_records` | Thang 100 trừ dần 25 mục BM-02; xếp hạng ưu tiên `REJECTED -> A -> B -> C`; kiểm chứng chéo Python/Kotlin qua vector test chung. | `RDL-05-US-001`, `RDL-05-US-002`, `RDL-06-US-003` |
| `BR-04` | [Báo cáo] Tính bất biến của phiếu kiểm định sau khi Admin khóa (Trên cả 3 bảng) | `inspection_records`, `inspection_details`, `replacement_history` | Khi `is_locked = true`, chặn `UPDATE`/`DELETE` ở cả Service (`403`/`409`) lẫn **3 Trigger PostgreSQL** trên bảng cha và 2 bảng con. | `RDL-01-US-001`, `RDL-06-US-004`, `RDL-09-US-002` |
| `BR-05` | [Báo cáo] Toàn vẹn tồn kho linh kiện nguyên tử (Atomic Transaction) | `spare_parts`, `replacement_history` | Cổng 3 `approve-parts` dùng `SELECT ... FOR UPDATE` trong ACID transaction + `CHECK (stock_quantity >= 0)`; rollback toàn bộ và trả `409` nếu thiếu tồn. | `RDL-06-US-001`, `RDL-06-US-002` |
| `BR-06` | [Báo cáo] Bảo vệ quyền riêng tư PII và Token QR ngẫu nhiên 64 ký tự | `devices.qr_code`, `customers` | Token 64 ký tự sinh lúc khóa; public endpoint `GET /public/trace/{qr_code}` dùng DTO riêng ẩn tuyệt đối `seller_id/buyer_id/full_name/phone_number/cccd_number`; Web Admin masking CCCD/SĐT. | `RDL-02-US-003`, `RDL-06-US-004`, `RDL-07-US-001`, `RDL-07-US-002` |
| `TR-01` | [WBS] Bắt buộc đủ 4 ảnh góc BM-01 trước khi máy vào hàng đợi kiểm định | `devices`, `device_images` | Bắt buộc đủ 4 loại `FRONT`, `BACK`, `LEFT_EDGE`, `RIGHT_EDGE` kiểm tra phía Server trước khi thiết bị hiển thị ở hàng đợi `PENDING_INSPECTION`. | `RDL-02-US-001`, `RDL-02-US-002` |
| `TR-02` | [WBS] Khóa nhận máy `INSPECTING` tránh trùng thợ & Bắt buộc đủ 25/25 hạng mục BM-02 | `devices`, `inspection_records`, `inspection_details` | Gọi `POST /start-inspection` chuyển `INSPECTING` cho thợ đầu tiên (HTTP `409` nếu đã có thợ khác nhận); nộp đủ 25 mục kèm `suggested_part_id`. | `RDL-03-US-001`, `RDL-03-US-002`, `RDL-03-US-004` |
| `TR-03` | [WBS] Đồng bộ bản nháp ngoại tuyến Idempotent trên Android (Room DB) | Room Draft, `inspection_records` | Mỗi bản nháp mang `client_offline_id` UUID duy nhất để WorkManager gửi lại không bị nhân bản phiếu kiểm định. | `RDL-03-US-003` |
| `TR-04` | [WBS] Xử lý Cổng quyết định 1 & 2 và thông báo hoàn trả máy | `devices`, `inspection_records` | Máy `REJECTED` (Cổng 1) hoặc Seller từ chối giá (Cổng 2) chuyển ngay `RETURNED_TO_SELLER`, gửi thông báo và chặn xuất kho/khóa phiếu (`409`). | `RDL-05-US-001`, `RDL-05-US-002` |
| `TR-05` | [WBS] Technician xác nhận thay linh kiện (`REFURBISHING`) & Tự động tính lại điểm/hạng | `replacement_history`, `inspection_records` | `POST /complete-refurbish` ghi `replaced_by`, hoàn điểm mục thay đạt chuẩn và tính lại `OverallScore/Grade` (ví dụ `88 -> 92`); chặn khóa phiếu nếu chưa xác nhận xong. | `RDL-06-US-003`, `RDL-06-US-004` |
| `TR-06` | [WBS] Tách biệt GET xem/in tem QR chỉ đọc với thao tác xác nhận sẵn sàng bán | `devices.qr_code`, `devices.status` | `GET /qr-label` chỉ đọc và giữ nguyên token khi in lại; chỉ `POST /mark-ready` chuyển `LOCKED -> READY_FOR_SALE`. | `RDL-07-US-001` |
| `TR-07` | [WBS] Chính sách thời hạn bảo hành điện tử theo phân hạng thiết bị | `sales_invoices` | Chỉ bán máy `READY_FOR_SALE`; tự tính `warranty_months` theo hạng (`A=12`, `B=6`, `C=3`) và `warranty_end_date`. | `RDL-08-US-001` |
| `TR-08` | [WBS] Chặn mở trùng phiếu bảo hành đang xử lý & Gán kỹ thuật viên xử lý | `warranty_tickets` | Unique Partial Index `idx_warranty_open_unique` chặn 2 phiếu đang xử lý; hỗ trợ gán `technician_id` khi tiếp nhận hoặc thợ tự nhận khi `DIAGNOSING`; xử lý `REJECTED` nếu lỗi người dùng. | `RDL-08-US-002`, `RDL-08-US-003` |
| `TR-09` | [WBS] Ràng buộc AI chỉ tư vấn linh kiện kho & Cơ chế Fallback 5 giây | `AIAssistantService`, `spare_parts`, `part_compatibilities` | Bắt buộc gọi `search_compatible_spare_parts`, cảnh báo `stock_quantity = 0`, trả lời `<= 250` từ tiếng Việt; timeout cứng `5.0s` chuyển fallback truy vấn kho trực tiếp. | `RDL-04-US-001`..`RDL-04-US-004` |
| `TR-10` | [WBS] Bảo toàn `ON DELETE RESTRICT`, Lưu vết `AuditLog` & Phân quyền RBAC | Toàn bộ 14 bảng, `audit_logs` | Mọi FK vòng đời dùng `ON DELETE RESTRICT`; thao tác xuất kho, thay thế, khóa, bán lẻ, sửa danh mục/user ghi `audit_logs`; endpoint nội bộ kiểm tra JWT & RBAC (`401`/`403`). | `RDL-01-US-001`, `RDL-01-US-005`, `RDL-01-US-006`, `RDL-09-US-002` |
<!-- SYNC_RULES_END -->
