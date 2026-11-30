# Bảng Đối Soát & Chỉnh Sửa Đồng Bộ Báo Cáo ĐATN

Tài liệu này tổng hợp toàn bộ các điểm cần cập nhật trong [Báo Cáo ĐATN - Refurbished Device Lifecycle & Inspection System.docx](file:///E:/ICTU/DOAN/refurbished-lifecycle-system/docs/B%C3%A1o%20C%C3%A1o%20%C4%90ATN%20-%20Refurbished%20Device%20Lifecycle%20%26%20Inspection%20System.docx) để khớp 100% với kiến trúc, luồng nghiệp vụ và kế hoạch 10 tuần đã chốt trong [Phân Rã Công Việc ĐATN - Refurbished Device Lifecycle & Inspection System.xlsx](file:///E:/ICTU/DOAN/refurbished-lifecycle-system/docs/Ph%C3%A2n%20R%C3%A3%20C%C3%B4ng%20Vi%E1%BB%87c%20%C4%90ATN%20-%20Refurbished%20Device%20Lifecycle%20%26%20Inspection%20System.xlsx).

---

## 1. Bảng tổng hợp các điểm cần sửa trong Báo cáo Word

| STT | Vị trí trong Báo cáo Word | Nội dung hiện tại (Chưa đồng bộ / Lỗ hổng) | Nội dung cần sửa đồng bộ | Mức độ |
|---:|---|---|---|---|
| 1 | **Mục 3.2.3** — DDL bảng `inspection_details` (Cột bảng số 8) | Bảng `inspection_details` chỉ có `detail_id, record_id, criteria_id, result_status, deducted_points, note, evidence_image_url`, **thiếu cột `suggested_part_id`** dù Mục 3.3.3a đã gửi trường này trong `POST /api/v1/inspections`. | Bổ sung cột:<br>`suggested_part_id VARCHAR(36) REFERENCES spare_parts(part_id) ON DELETE RESTRICT` | **Nghiêm trọng** |
| 2 | **Mục 3.2.3** — DDL bảng `devices` & **Mục 2.1.3 (BR-01)** | `imei_1 VARCHAR(15) UNIQUE NOT NULL` và `imei_2 VARCHAR(15) UNIQUE` khóa cứng toàn bảng, dẫn tới máy đã `SOLD` hoặc `RETURNED_TO_SELLER` không thể tiếp nhận thu mua lại ở lượt mới. | Bỏ `UNIQUE` trực tiếp trên cột `imei_1`, `imei_2` và thay bằng **Partial Unique Index** ở Mục 3.2.4:<br>`CREATE UNIQUE INDEX uq_devices_active_imei1 ON devices(imei_1) WHERE status NOT IN ('RETURNED_TO_SELLER', 'SOLD');`<br>`CREATE UNIQUE INDEX uq_devices_active_imei2 ON devices(imei_2) WHERE imei_2 IS NOT NULL AND status NOT IN ('RETURNED_TO_SELLER', 'SOLD');` | **Nghiêm trọng** |
| 3 | **Mục 3.2.4** — Trigger khóa bất biến (Điểm 2, `BR-04`) | Văn bản nêu chặn sửa/xóa cả `inspection_records` và 2 bảng con `inspection_details`, `replacement_history`, nhưng DDL mới chỉ tạo 1 trigger trên `inspection_records`. | Bổ sung hàm & 2 trigger trên 2 bảng con kiểm tra `is_locked` từ bảng cha `inspection_records` (xem đoạn SQL mẫu ở Mục 2 bên dưới). | **Nghiêm trọng** |
| 4 | **Mục 2.1.3 (`BR-02`)** — Vòng đời trạng thái thiết bị | Văn bản `BR-02` ghi `... -> REFURBISHING -> READY_FOR_SALE -> ...` (**thiếu `LOCKED`** so với Bảng 2.3 và `devices.status` CHECK) và chưa ghi rõ nhánh tắt khi không cần thay linh kiện. | Sửa `BR-02` thành:<br>`PENDING_INSPECTION -> INSPECTING -> RETURNED_TO_SELLER` (Cổng 1/2) hoặc `WAITING_APPROVAL -> REFURBISHING -> LOCKED` (nếu có thay linh kiện) hoặc `WAITING_APPROVAL -> LOCKED` (nếu không thay linh kiện) `-> READY_FOR_SALE -> SOLD <-> IN_WARRANTY`. | **Nghiêm trọng** |
| 5 | **Bảng 2.4 (`FR-02`)** & **Bảng 2.6 (`UC01` Bước 1, A1)** | `FR-02` và `UC01` ghi Salesperson quét mã vạch/OCR trên Web Dashboard hoặc Android App, trong khi ứng dụng Android chỉ cấp cho vai trò `Technician`. | Sửa thống nhất theo phương án đã chốt: `Salesperson` thao tác biểu mẫu `BM-01` **trên Web Dashboard kết hợp đầu đọc mã vạch USB** (nhập nhanh dạng bàn phím) hoặc gõ tay; giữ ứng dụng Android (CameraX + ML Kit Barcode/OCR) chuyên biệt cho `Technician` ở `UC02`. | **Nghiêm trọng** |
| 6 | **Bảng 2.8 (`UC03` Bước 4)**, **Bảng 3.8** & **Mục 3.3.3a–b** | Thiếu API để `Technician` xác nhận hoàn tất thay linh kiện (`replacement_history.replaced_by`), chưa mô tả cơ chế tính lại điểm sau thay linh kiện (ví dụ điểm `88` ở Mục 3.3.3a thành `92` ở Mục 3.3.3b). | Bổ sung mô tả: khi `Technician` xác nhận hoàn tất thay thế (`POST /api/v1/inspections/{record_id}/complete-refurbish`), hệ thống ghi `replaced_by`, hoàn điểm trừ của hạng mục đã thay đạt chuẩn, tính lại `OverallScore` và áp dụng quy tắc hạng B/C (Phụ lục 1) trước khi Admin bấm khóa phiếu; đồng thời làm rõ ví dụ Mục 3.3.3a–b. | **Nghiêm trọng** |
| 7 | **Bảng 2.9 (`UC04` Bước 2)** & **Bảng 3.8 (Endpoint 15)** | Ghi `GET /api/v1/devices/{device_id}/qr-label` đồng thời chuyển trạng thái máy sang `READY_FOR_SALE` (vi phạm chuẩn HTTP GET chỉ đọc). | Tách rõ trong Bảng 3.8 & UC04:<br>- `GET /api/v1/devices/{device_id}/qr-label`: chỉ đọc, xuất thông tin/ảnh tem QR.<br>- `POST /api/v1/devices/{device_id}/mark-ready`: xác nhận đã in/dán tem và chuyển `LOCKED -> READY_FOR_SALE`. | **Quan trọng** |
| 8 | **Bảng 2.7 (`UC02` Bước 2)** & **Bảng 3.8** | `UC02` Bước 2 chuyển máy sang `INSPECTING` khi bắt đầu kiểm tra, nhưng chưa có endpoint riêng để khóa nhận máy trước khi nộp phiếu. | Bổ sung endpoint `POST /api/v1/devices/{device_id}/start-inspection` (`PENDING_INSPECTION -> INSPECTING`) để khóa thiết bị cho 1 kỹ thuật viên ngay lúc mở phiếu. | **Quan trọng** |
| 9 | **Bảng 3.8** — Danh mục Endpoint RESTful API | Bảng 3.8 hiện ghi 20 endpoint gộp chung (thậm chí gộp 2 API ở STT 20) và thiếu một số API cần thiết cho `FR-06`, `FR-11`, `FR-13`, `FR-14`, `UC02-E2/UC05`. | Cập nhật/bổ sung danh mục endpoint mở rộng (xem Mục 3 bên dưới) để khớp giữa tài liệu đặc tả API và mã nguồn triển khai. | **Trung bình** |
| 10 | **Bảng 2.4 (`FR-02`)** & **Mục 3.3.2** | Quy định phải có đủ 4 ảnh góc `BM-01` nhưng thiếu mô tả ràng buộc phía Server trước khi máy vào hàng đợi `PENDING_INSPECTION`. | Ghi rõ ràng buộc: thiết bị chỉ hiển thị trong hàng đợi kiểm định của `Technician` sau khi đã tải đủ 4 loại ảnh (`FRONT`, `BACK`, `LEFT_EDGE`, `RIGHT_EDGE`). | **Trung bình** |
| 11 | **Mục 2.1.3 (`BR-01..06`)** vs WBS (`TR-01..10`) | Nếu giữ báo cáo ghi 6 quy tắc `BR-01..06`, cần ghi chú rằng khi triển khai chi tiết trong WBS có thêm 10 quy tắc kỹ thuật (`TR-01..TR-10`). | Giữ nguyên 6 `BR-01..06` trong báo cáo (sau khi sửa `BR-01`, `BR-02`, `BR-04`), hoặc dẫn chiếu sang phụ lục quy tắc kỹ thuật triển khai. | **Nhỏ** |
| 12 | **Chương 4 (Mục 4.2, 4.3, Bảng 4.1)** | Hiện để mốc `[Chờ thực hiện - Tuần 8/9]` cho ảnh chụp và kết quả test; khớp với WBS Tuần 9 (tuần đệm kiểm thử & chụp ảnh) và Tuần 10 (hoàn thiện văn bản/slide/bảo vệ). | Khi xong Tuần 8–9, cập nhật toàn bộ ảnh chụp thực tế, bảng kết quả E2E, số liệu `Locust` (`p95`), tốc độ quét IMEI/OCR (`< 1s`), kết quả đánh giá AI (`< 5s`) và phần Kết luận. | **Theo tiến độ** |

---

## 2. Đoạn SQL chuẩn cần cập nhật vào Mục 3.2.3 & Mục 3.2.4 của Báo cáo

### a) Cập nhật cột `suggested_part_id` trong bảng `inspection_details` (Mục 3.2.3)

```sql
CREATE TABLE inspection_details (
    detail_id VARCHAR(36) PRIMARY KEY,
    record_id VARCHAR(36) NOT NULL REFERENCES inspection_records(record_id) ON DELETE RESTRICT,
    criteria_id VARCHAR(10) NOT NULL REFERENCES inspection_criteria(criteria_id) ON DELETE RESTRICT,
    result_status VARCHAR(20) NOT NULL CHECK (result_status IN ('PASS', 'DEGRADED', 'FAIL_REPLACE')),
    deducted_points INT NOT NULL DEFAULT 0 CHECK (deducted_points >= 0),
    suggested_part_id VARCHAR(36) REFERENCES spare_parts(part_id) ON DELETE RESTRICT,
    note TEXT,
    evidence_image_url TEXT,
    UNIQUE (record_id, criteria_id)
);
```

### b) Đổi `imei_1` / `imei_2` sang Partial Unique Index (Mục 3.2.3 & 3.2.4)

Trong bảng `devices`, bỏ `UNIQUE` ở dòng định nghĩa `imei_1`, `imei_2` (giữ `CHECK`) và thêm 2 chỉ mục duy nhất bán phần:

```sql
CREATE UNIQUE INDEX uq_devices_active_imei1 ON devices(imei_1)
WHERE status NOT IN ('RETURNED_TO_SELLER', 'SOLD');

CREATE UNIQUE INDEX uq_devices_active_imei2 ON devices(imei_2)
WHERE imei_2 IS NOT NULL AND status NOT IN ('RETURNED_TO_SELLER', 'SOLD');
```

### c) Bổ sung Trigger khóa bất biến cho 2 bảng con (Mục 3.2.4 — `BR-04`)

```sql
CREATE OR REPLACE FUNCTION prevent_locked_child_modification()
RETURNS TRIGGER AS $$
DECLARE
    v_locked BOOLEAN;
BEGIN
    SELECT is_locked INTO v_locked
    FROM inspection_records
    WHERE record_id = OLD.record_id;

    IF v_locked IS TRUE THEN
        RAISE EXCEPTION 'Phieu kiem dinh % da duoc khoa bat bien (BR-04), khong the chinh sua hoac xoa du lieu con.', OLD.record_id;
    END IF;
    RETURN COALESCE(NEW, OLD);
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_lock_inspection_details
BEFORE UPDATE OR DELETE ON inspection_details
FOR EACH ROW EXECUTE FUNCTION prevent_locked_child_modification();

CREATE TRIGGER trg_lock_replacement_history
BEFORE UPDATE OR DELETE ON replacement_history
FOR EACH ROW EXECUTE FUNCTION prevent_locked_child_modification();
```

*(Lưu ý nhỏ: ở hàm `prevent_locked_inspection_modification()` trên bảng cha `inspection_records`, cũng nên trả `RETURN COALESCE(NEW, OLD);` để lệnh `DELETE` trên bản ghi chưa khóa hoạt động đúng chuẩn PostgreSQL khi cần.)*

---

## 3. Danh sách Endpoint cần cập nhật/bổ sung vào Bảng 3.8 của Báo cáo

| Endpoint | Method | Vai trò RBAC | Mục đích & Lý do bổ sung |
|---|---|---|---|
| `/api/v1/devices/{device_id}/start-inspection` | `POST` | `TECHNICIAN` | Khóa nhận máy (`PENDING_INSPECTION -> INSPECTING`) ngay khi kỹ thuật viên bắt đầu kiểm tra (`UC02` Bước 2, `TR-02`). |
| `/api/v1/inspections/{record_id}/complete-refurbish` | `POST` | `TECHNICIAN` | Xác nhận thay xong linh kiện (`REFURBISHING`), ghi `replacement_history.replaced_by`, hoàn điểm mục đã thay và tính lại `OverallScore/Grade` (`UC03` Bước 4, `TR-05`). |
| `/api/v1/devices/{device_id}/qr-label` | `GET` | `SALESPERSON`, `ADMIN` | Đổi thành **chỉ đọc** (trả thông tin/ảnh tem QR, không làm thay đổi trạng thái thiết bị). |
| `/api/v1/devices/{device_id}/mark-ready` | `POST` | `SALESPERSON`, `ADMIN` | Xác nhận đã in & dán tem QR, chuyển thiết bị từ `LOCKED -> READY_FOR_SALE` (`TR-06`). |
| `/api/v1/parts/{part_id}/compatibilities` | `GET`, `POST`, `DELETE` | `ADMIN`, `TECHNICIAN` (`GET`) | Quản lý ánh xạ tương thích linh kiện – dòng máy (`FR-06`, Hình 3.11). |
| `/api/v1/devices/by-imei/{imei}/replacements` | `GET` | `ADMIN`, `TECHNICIAN`, `SALESPERSON` | Tra cứu lịch sử thay thế linh kiện theo IMEI (`FR-06`, Hình 3.11). |
| `/api/v1/warranties/lookup` | `GET` | `SALESPERSON`, `ADMIN`, `TECHNICIAN` | Tra cứu thời hạn bảo hành điện tử theo IMEI/QR (`FR-11`, `UC05`). |
| `/api/v1/warranties/tickets` | `GET` | `SALESPERSON`, `ADMIN`, `TECHNICIAN` | Lấy danh sách phiếu bảo hành (lọc theo kỹ thuật viên được giao hoặc chưa nhận) (`FR-11`). |
| `/api/v1/device-models` | `GET`, `POST`, `PATCH` | `ADMIN` (`POST`/`PATCH`), All (`GET`) | Quản trị danh mục dòng máy & `BaseMarketPrice` (`FR-13`, mức *Nên có* Tuần 8). |
| `/api/v1/criteria/{criteria_id}` | `PATCH` | `ADMIN` | Cập nhật khung điểm trừ 25 tiêu chí `BM-02` (`FR-13`, mức *Nên có* Tuần 8). |
| `/api/v1/audit-logs` | `GET` | `ADMIN` | Tra cứu nhật ký thao tác đối soát (`FR-14`, mức *Nên có* Tuần 8). |
| `/api/v1/notifications` | `GET`, `PATCH` | `SALESPERSON`, `ADMIN`, `TECHNICIAN` | Lấy thông báo nội bộ cho ca máy bị từ chối `REJECTED` (`UC02-E2`) và phiếu bảo hành mới (`UC05`) (mức *Nên có* Tuần 8). |
