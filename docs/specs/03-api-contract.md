# Đặc tả Hợp đồng RESTful API (Single Source of Truth)

> Nguồn: Báo cáo ĐATN Mục 3.3 (Bảng 3.7, Bảng 3.8) + [Bảng Đối Soát & Chỉnh Sửa Đồng Bộ Báo Cáo ĐATN.md](../Bảng%20Đối%20Soát%20%26%20Chỉnh%20Sửa%20Đồng%20Bộ%20Báo%20Cáo%20%C4%90ATN.md).
> Schema máy đọc tự động: [`openapi.json`](./openapi.json) (cập nhật qua `make export-openapi`).

---

## 1. Giao thức, Xác thực & JSON Envelope 4 trường

- **Định dạng:** `application/json` UTF-8; upload ảnh qua `multipart/form-data`.
- **JWT Bearer Auth:** Các endpoint nội bộ yêu cầu `Authorization: Bearer <access_token>` và kiểm tra RBAC (`ADMIN`, `TECHNICIAN`, `SALESPERSON`).
- **Endpoint công khai:** `GET /api/v1/public/trace/{qr_code}` không cần JWT, có Rate Limiting và dùng DTO độc lập không chứa PII (`seller_id`, `buyer_id`, `full_name`, `phone_number`, `cccd_number`, `address`).

**JSON Envelope chuẩn 4 trường (Thành công & Lỗi):**
```json
{
  "success": true,
  "code": 200,
  "message": "Mô tả kết quả",
  "data": {}
}
```
Khi có lỗi validation/nghiệp vụ, dùng `errors` kèm mã HTTP từ Bảng 3.7:
`200 OK` | `201 Created` | `400 Bad Request` | `401 Unauthorized` | `403 Forbidden` | `404 Not Found` | `409 Conflict` | `422 Unprocessable Entity` | `503 Service Unavailable`.

---

## 2. Danh mục Endpoint API đầy đủ (Cốt lõi Bảng 3.8 + Mở rộng đồng bộ)

### A. Xác thực & Tài khoản
| Method | Endpoint | RBAC | Mức ưu tiên | Mô tả & Ánh xạ |
|---|---|---|---|---|
| `POST` | `/api/v1/auth/login` | Public | Bắt buộc | Xác thực bcrypt và cấp JWT Access Token (`FR-01`) |
| `GET` | `/api/v1/auth/me` | All Auth Roles | Bắt buộc | Thông tin tài khoản hiện hành & quyền RBAC (`FR-01`) |
| `GET`, `POST`, `PATCH` | `/api/v1/users` | `ADMIN` | Nên có (T8) | Quản trị tài khoản nhân sự, tạo mới, đổi vai trò, khóa/mở khóa (`FR-14`) |

### B. Tiếp nhận & Định danh thiết bị (`BM-01`)
| Method | Endpoint | RBAC | Mức ưu tiên | Mô tả & Ánh xạ |
|---|---|---|---|---|
| `POST` | `/api/v1/devices/receive` | `SALESPERSON`, `ADMIN` | Bắt buộc | Tạo hồ sơ `BM-01` (IMEI 1/2 15 số, Partial Unique Index `BR-01`, sinh `REC-YYYYMMDD-XXXX`) |
| `POST` | `/api/v1/devices/{device_id}/images` | `SALESPERSON`, `TECHNICIAN` | Bắt buộc | Upload ảnh multipart (`FRONT`, `BACK`, `LEFT_EDGE`, `RIGHT_EDGE`, `INSPECTION_DEFECT`, `WARRANTY_INTAKE`); chặn vào hàng đợi kiểm định nếu thiếu 4 ảnh góc (`TR-01`) |
| `GET` | `/api/v1/devices` | All Auth Roles | Bắt buộc | Danh sách phân trang, lọc 9 trạng thái, tìm IMEI/Serial (`BR-02`) |
| `GET` | `/api/v1/devices/{device_id}` | All Auth Roles | Bắt buộc | Chi tiết thiết bị, ảnh 4 góc, timeline tổng hợp & masking CCCD/SĐT người bán (`NFR-03`) |

### C. Kiểm định kỹ thuật (`BM-02`) & AI Chatbot
| Method | Endpoint | RBAC | Mức ưu tiên | Mô tả & Ánh xạ |
|---|---|---|---|---|
| `GET` | `/api/v1/criteria` | All Auth Roles | Bắt buộc | Danh mục 25 tiêu chí `CK01–CK25` (`FR-13`) |
| `POST` | `/api/v1/devices/{device_id}/start-inspection` | `TECHNICIAN` | Bắt buộc | Khóa nhận máy nguyên tử `PENDING_INSPECTION -> INSPECTING` tránh 2 thợ kiểm trùng (`UC02` Bước 2, `TR-02`) |
| `POST` | `/api/v1/devices/{device_id}/release-inspection` | `ADMIN` | Guardrail (T8) | Quản trị viên nhả khóa máy kẹt ở `INSPECTING` (chưa nộp `BM-02`) về lại `PENDING_INSPECTION` kèm `AuditLog` (`RELEASE_INSPECTION`) |
| `POST` | `/api/v1/inspections` | `TECHNICIAN` | Bắt buộc | Nộp đủ 25/25 hạng mục (có `suggested_part_id`), idempotent theo `client_offline_id`, tự động chấm điểm/hạng/giá đề xuất & xử lý Cổng 1 (`TR-02`, `TR-03`) |
| `GET` | `/api/v1/inspections/{record_id}` | All Auth Roles | Bắt buộc | Chi tiết phiếu kiểm định, điểm trừ và linh kiện đề xuất |
| `POST` | `/api/v1/ai/diagnose` | `TECHNICIAN` | Quan trọng | Trợ lý AI chẩn đoán lỗi IC/Mainboard qua Function Calling + Fallback `5s` (`FR-04`, `NFR-07`) |

### D. Định giá, Kho linh kiện, Thay thế & Khóa bất biến
| Method | Endpoint | RBAC | Mức ưu tiên | Mô tả & Ánh xạ |
|---|---|---|---|---|
| `PATCH` | `/api/v1/inspections/{record_id}/seller-decision` | `SALESPERSON`, `ADMIN` | Bắt buộc | Cổng 2: `seller_agreed = true -> WAITING_APPROVAL`; `false -> RETURNED_TO_SELLER` (`UC03`, `TR-04`) |
| `GET`, `POST`, `PATCH` | `/api/v1/parts` | `ADMIN` (`POST`/`PATCH`), `TECHNICIAN` (`GET`) | Bắt buộc | Quản lý tồn kho, cảnh báo tồn thấp, lọc linh kiện tương thích (`FR-06`) |
| `GET`, `POST`, `DELETE` | `/api/v1/parts/{part_id}/compatibilities` | `ADMIN`, `TECHNICIAN` (`GET`) | Bắt buộc | Gán/xóa ánh xạ linh kiện – `device_models` phục vụ picker & AI (`FR-06`) |
| `GET` | `/api/v1/devices/by-imei/{imei}/replacements` | All Auth Roles | Bắt buộc | Tra cứu lịch sử thay thế linh kiện theo IMEI (`FR-06`) |
| `POST` | `/api/v1/inspections/{record_id}/approve-parts` | `ADMIN` | Bắt buộc | Cổng 3: trừ kho nguyên tử (`SELECT FOR UPDATE`), ghi `replacement_history`, chuyển `REFURBISHING` (`BR-05`) |
| `POST` | `/api/v1/inspections/{record_id}/complete-refurbish` | `TECHNICIAN` | Bắt buộc | Xác nhận thay xong ở `REFURBISHING`, ghi `replaced_by`, hoàn điểm mục thay & tính lại `OverallScore/Grade` (`TR-05`) |
| `POST` | `/api/v1/inspections/{record_id}/lock` | `ADMIN` | Bắt buộc | Chốt `final_retail_price`, khóa bất biến (`is_locked=true`), sinh token `qr_code` 64 ký tự, ghi `audit_logs` (`BR-04`) |

### E. Tem QR, Tra cứu Công khai DPP & Bán lẻ
| Method | Endpoint | RBAC | Mức ưu tiên | Mô tả & Ánh xạ |
|---|---|---|---|---|
| `GET` | `/api/v1/devices/{device_id}/qr-label` | `SALESPERSON`, `ADMIN` | Bắt buộc | **Chỉ đọc**, xuất dữ liệu/ảnh tem QR (giữ nguyên token cố định) (`TR-06`) |
| `POST` | `/api/v1/devices/{device_id}/mark-ready` | `SALESPERSON`, `ADMIN` | Bắt buộc | Xác nhận đã in & dán tem QR, chuyển `LOCKED -> READY_FOR_SALE` (`TR-06`) |
| `POST` | `/api/v1/sales/invoices` | `SALESPERSON`, `ADMIN` | Bắt buộc | Lập hóa đơn `READY_FOR_SALE -> SOLD`, kích hoạt bảo hành theo hạng (`12/6/3` tháng) (`TR-07`) |
| `GET` | `/api/v1/public/trace/{qr_code}` | Public (No Auth) | Bắt buộc | Tra cứu Hộ chiếu Sản phẩm Số DPP; DTO độc lập **0 PII** (`BR-06`) |

### F. Bảo hành điện tử & Quản trị mở rộng
| Method | Endpoint | RBAC | Mức ưu tiên | Mô tả & Ánh xạ |
|---|---|---|---|---|
| `GET` | `/api/v1/warranties/lookup` | All Auth Roles | Bắt buộc | Tra cứu thông tin hóa đơn & hạn bảo hành theo IMEI/QR (`FR-11`) |
| `GET`, `POST` | `/api/v1/warranties/tickets` | `SALESPERSON`, `ADMIN`, `TECHNICIAN` | Bắt buộc | Danh sách phiếu (lọc theo thợ được giao/chưa nhận) & lập phiếu bảo hành (`IN_WARRANTY`, chặn trùng `TR-08`) |
| `PATCH` | `/api/v1/warranties/tickets/{ticket_id}/status` | `TECHNICIAN`, `SALESPERSON`, `ADMIN` | Bắt buộc | Tự nhận (`DIAGNOSING`), cập nhật sửa chữa (`REPAIRING`, chặn `409` nếu `technician_id IS NULL`) & đóng (`COMPLETED`/`REJECTED` -> trả máy `SOLD`) |
| `GET` | `/api/v1/dashboard/stats` | `ADMIN` | Nên có (T8) | KPI tổng quan, tỷ lệ lỗi 7 nhóm, tồn kho thấp, doanh thu (`FR-12`) |
| `GET`, `POST`, `PATCH` | `/api/v1/device-models` | `ADMIN` (`POST`/`PATCH`), All (`GET`) | Nên có (T8) | Quản trị danh mục dòng máy & `BaseMarketPrice` (`FR-13`) |
| `PATCH` | `/api/v1/criteria/{criteria_id}` | `ADMIN` | Nên có (T8) | Cập nhật khung điểm trừ 25 tiêu chí `BM-02` (`FR-13`) |
| `GET` | `/api/v1/audit-logs` | `ADMIN` | Nên có (T8) | Tra cứu nhật ký thao tác đối soát (`FR-14`) |
| `GET`, `PATCH` | `/api/v1/notifications` | All Auth Roles | Nên có (T8) | Thông báo nội bộ cho máy `REJECTED` (`UC02-E2`) và phiếu bảo hành mới (`UC05`) |

---

## 3. Payload mẫu trọng tâm (Mục 3.3.3 Báo cáo ĐATN)

### `POST /api/v1/inspections`
```json
{
  "device_id": "dev-41f82c10-89ab-4d12-9011-77e812094501",
  "client_offline_id": "room-draft-20261128-009",
  "details": [
    {
      "criteria_id": "CK01",
      "result_status": "DEGRADED",
      "deducted_points": 4,
      "note": "Trầy xước nhẹ góc dưới bên phải khung viền",
      "evidence_image_url": "/uploads/defects/dev-41f82c10-ck01.jpg"
    },
    {
      "criteria_id": "CK08",
      "result_status": "FAIL_REPLACE",
      "deducted_points": 8,
      "note": "Dung lượng pin thực tế còn 79%, cần thay pin mới",
      "suggested_part_id": "part-bat-ip14p-01",
      "evidence_image_url": "/uploads/defects/dev-41f82c10-ck08.jpg"
    }
  ]
}
```
*(Yêu cầu thực tế trên runtime gửi đủ toàn bộ 25 phần tử `CK01–CK25`.)*

### `GET /api/v1/public/trace/{qr_code}` (HTTP 200 OK — Zero PII)
```json
{
  "success": true,
  "code": 200,
  "message": "Truy xuất Hộ chiếu Sản phẩm Số thành công",
  "data": {
    "device_info": {
      "brand": "Apple",
      "model_name": "iPhone 14 Pro",
      "storage_capacity": "256GB",
      "color": "Deep Purple",
      "masked_imei": "***********2345"
    },
    "inspection_summary": {
      "overall_score": 92,
      "overall_grade": "B",
      "is_locked": true,
      "locked_at": "2026-11-26T15:30:00Z",
      "battery_health_note": "100% (Pin chính hãng mới thay thế)"
    },
    "replacement_history": [
      {
        "criteria_id": "CK08",
        "part_name": "Pin iPhone 14 Pro Chính hãng",
        "quantity": 1,
        "replaced_at": "2026-11-25T10:15:00Z"
      }
    ],
    "electronic_warranty": {
      "status": "ACTIVE",
      "warranty_months": 6,
      "start_date": "2026-11-28",
      "end_date": "2027-05-28",
      "repair_count": 0
    }
  }
}
```
*(Ghi chú đồng bộ `88 -> 92`: sau khi thay pin `CK08` xong qua `complete-refurbish`, 8 điểm trừ của pin được hoàn lại giúp `overall_score` tăng từ `88` lúc gửi phiếu lên `92`, nhưng giữ hạng `B` theo `BR-03` vì có thay linh kiện hao mòn.)*
