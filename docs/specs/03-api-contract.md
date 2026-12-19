# Đặc tả Hợp đồng RESTful API (Single Source of Truth)

> Nguồn: Báo cáo ĐATN Mục 3.3 (Bảng 3.8, Bảng 3.9) + [Bảng Đối Soát & Chỉnh Sửa Đồng Bộ Báo Cáo ĐATN.md](../Bảng%20Đối%20Soát%20%26%20Chỉnh%20Sửa%20Đồng%20Bộ%20Báo%20Cáo%20%C4%90ATN.md).
> Schema máy đọc tự động (`39` paths): [`openapi.json`](./openapi.json) (cập nhật qua `make export-openapi`).

---

## 1. Giao thức, Xác thực & JSON Envelope 4 trường

- **Định dạng:** `application/json` UTF-8; upload ảnh qua `multipart/form-data` (JPG/PNG/WEBP, tối đa `10 MB`).
- **JWT Bearer Auth:** Các endpoint nội bộ yêu cầu `Authorization: Bearer <access_token>` và kiểm tra RBAC (`ADMIN`, `TECHNICIAN`, `SALESPERSON`).
- **Endpoint công khai:** `GET /api/v1/public/trace/{qr_code}` không cần JWT, có Rate Limiting (`Nginx`: `30 req/min` + `burst=15` trên `/api/v1/public/trace/`, `60 req/min` + `burst=30` trên `/api/` chung) và dùng DTO độc lập không chứa PII (`seller_id`, `buyer_id`, `full_name`, `phone_number`, `cccd_number`, `address`).
- **Bảo vệ Swagger/OpenAPI ở Production (`Stage 1 IMP-06`):** Biến `ENABLE_API_DOCS` (mặc định `true` ở dev, `false` khi `APP_ENV=production`) kiểm soát hiển thị `/docs`, `/redoc`, `/openapi.json`.

**JSON Envelope chuẩn 4 trường (Thành công & Lỗi):**
```json
{
  "success": true,
  "code": 200,
  "message": "Mô tả kết quả",
  "data": {}
}
```
Khi có lỗi validation/nghiệp vụ, dùng `errors` kèm mã HTTP từ **Bảng 3.8**:
`200 OK` | `201 Created` | `400 Bad Request` | `401 Unauthorized` | `403 Forbidden` | `404 Not Found` | `409 Conflict` | `422 Unprocessable Entity` | `503 Service Unavailable`.

---

## 2. Danh mục đầy đủ 39 Endpoint API (Khớp 100% `openapi.json` & Bảng 3.9)

### 0. Health Check & Trạng thái hệ thống (`2` paths)
| Method | Endpoint | RBAC | Mức ưu tiên | Mô tả & Ánh xạ |
|---|---|---|---|---|
| `GET` | `/` | Public | Bắt buộc | Root Health Check trả thông tin tên dịch vụ, phiên bản và trạng thái hoạt động |
| `GET` | `/api/v1/health` | Public | Bắt buộc | Kiểm tra kết nối PostgreSQL 15 và trạng thái sẵn sàng cho Docker `healthcheck` |

### A. Xác thực & Tài khoản (`4` paths)
| Method | Endpoint | RBAC | Mức ưu tiên | Mô tả & Ánh xạ |
|---|---|---|---|---|
| `POST` | `/api/v1/auth/login` | Public | Bắt buộc | Xác thực `bcrypt`, khóa nền tảng `client_platform` (`WEB`/`ANDROID`) và cấp JWT kèm cờ `is_root_admin` (`FR-01`) |
| `GET` | `/api/v1/auth/me` | All Auth Roles | Bắt buộc | Thông tin tài khoản hiện hành, vai trò RBAC và cờ `is_root_admin` (`FR-01`) |
| `GET`, `POST` | `/api/v1/users` | `ADMIN` | Nên có (T8) | Danh sách phân trang & tạo mới tài khoản nhân sự (chỉ Quản trị gốc tạo thêm `ADMIN`, `FR-14`) |
| `GET`, `PATCH` | `/api/v1/users/{user_id}` | `ADMIN` | Nên có (T8) | Chi tiết & cập nhật họ tên, vai trò, khóa/mở khóa hoặc đặt lại mật khẩu (bảo vệ Quản trị gốc `403`, chặn tự khóa `409`, `FR-14`) |

### B. Tiếp nhận & Định danh thiết bị `BM-01` (`4` paths)
| Method | Endpoint | RBAC | Mức ưu tiên | Mô tả & Ánh xạ |
|---|---|---|---|---|
| `POST` | `/api/v1/devices/receive` | `SALESPERSON`, `ADMIN` | Bắt buộc | Tạo hồ sơ `BM-01` (IMEI 1/2 15 số, Partial Unique Index `BR-01`, sinh `REC-YYYYMMDD-XXXX`) |
| `POST` | `/api/v1/devices/{device_id}/images` | `SALESPERSON`, `TECHNICIAN`, `ADMIN` *(mở rộng `ADMIN` ở `Stage 1 IMP-08`)* | Bắt buộc | Upload ảnh multipart (`FRONT`, `BACK`, `LEFT_EDGE`, `RIGHT_EDGE`, `INSPECTION_DEFECT`, `WARRANTY_INTAKE`); kiểm tra `confirm_queue` đủ 4 ảnh góc (`TR-01`) |
| `GET` | `/api/v1/devices` | All Auth Roles | Bắt buộc | Danh sách phân trang, lọc 9 trạng thái, tìm IMEI/Serial/mã phiếu (`BR-02`) |
| `GET` | `/api/v1/devices/{device_id}` | All Auth Roles | Bắt buộc | Chi tiết thiết bị, ảnh 4 góc, timeline tổng hợp, masking CCCD/SĐT khách hàng (`NFR-03`) & ẩn `unit_cost_snapshot` với `TECHNICIAN` |

### C. Kiểm định kỹ thuật `BM-02` & AI Chatbot (`6` paths)
| Method | Endpoint | RBAC | Mức ưu tiên | Mô tả & Ánh xạ |
|---|---|---|---|---|
| `GET` | `/api/v1/criteria` | All Auth Roles | Bắt buộc | Danh mục 25 tiêu chí `CK01–CK25` (`FR-13`) |
| `POST` | `/api/v1/devices/{device_id}/start-inspection` | `TECHNICIAN` | Bắt buộc | Khóa nhận máy nguyên tử `PENDING_INSPECTION -> INSPECTING` tránh 2 thợ kiểm trùng (`UC02` Bước 2, `TR-02`) |
| `POST` | `/api/v1/devices/{device_id}/release-inspection` | `ADMIN` | Guardrail (T8) | Quản trị viên nhả khóa máy kẹt ở `INSPECTING` (chưa nộp `BM-02`) về lại `PENDING_INSPECTION` kèm `AuditLog` (`RELEASE_INSPECTION`) |
| `POST` | `/api/v1/inspections` | `TECHNICIAN` | Bắt buộc | Nộp đủ 25/25 hạng mục (có `suggested_part_id`), idempotent theo `client_offline_id`, tự động chấm điểm/hạng/giá đề xuất & xử lý Cổng 1 (`TR-02`, `TR-03`) |
| `GET` | `/api/v1/inspections/{record_id}` | All Auth Roles | Bắt buộc | Chi tiết phiếu kiểm định, điểm trừ và linh kiện đề xuất |
| `POST` | `/api/v1/ai/diagnose` | `TECHNICIAN` | Bắt buộc (`H01`) | Trợ lý AI chẩn đoán lỗi IC/Mainboard qua Function Calling (`locked_model_id`) + Fallback cứng `5.0s` (`FR-04`, `NFR-07`, `TR-09`) |

### D. Định giá, Kho linh kiện, Thay thế & Khóa bất biến (`8` paths)
| Method | Endpoint | RBAC | Mức ưu tiên | Mô tả & Ánh xạ |
|---|---|---|---|---|
| `PATCH` | `/api/v1/inspections/{record_id}/seller-decision` | `SALESPERSON`, `ADMIN` | Bắt buộc | Cổng 2: `seller_agreed = true -> WAITING_APPROVAL`; `false -> RETURNED_TO_SELLER` (`UC03`, `TR-04`) |
| `GET`, `POST` | `/api/v1/parts` | `ADMIN` (`POST`), All Auth Roles (`GET`) | Bắt buộc | Danh sách tồn kho, lọc dòng máy tương thích, cảnh báo tồn thấp & tạo mới linh kiện (`FR-06`) |
| `GET`, `PATCH` | `/api/v1/parts/{part_id}` | `ADMIN` (`PATCH`), All Auth Roles (`GET`) | Bắt buộc | Chi tiết linh kiện, danh sách dòng máy tương thích & cập nhật đơn giá/tồn kho (`FR-06`) |
| `GET`, `POST`, `DELETE` | `/api/v1/parts/{part_id}/compatibilities` | `ADMIN` (`POST`/`DELETE`), All Auth Roles (`GET`) | Bắt buộc | Gán/xóa ánh xạ linh kiện – `device_models` phục vụ picker & AI (`FR-06`) |
| `GET` | `/api/v1/devices/by-imei/{imei}/replacements` | All Auth Roles | Bắt buộc | Tra cứu lịch sử thay thế linh kiện theo IMEI (ẩn `unit_cost_snapshot` với `TECHNICIAN`, `FR-06`) |
| `POST` | `/api/v1/inspections/{record_id}/approve-parts` | `ADMIN` | Bắt buộc | Cổng 3: trừ kho nguyên tử (`SELECT ... FOR UPDATE` theo `part_id ASC`), ghi `replacement_history`, chuyển `REFURBISHING` (`BR-05`) |
| `POST` | `/api/v1/inspections/{record_id}/complete-refurbish` | `TECHNICIAN` | Bắt buộc | Xác nhận thay xong ở `REFURBISHING`, ghi `replaced_by`, hoàn điểm mục thay & tính lại `OverallScore/Grade` (`88 -> 96` giữ Hạng `B`, `TR-05`) |
| `POST` | `/api/v1/inspections/{record_id}/lock` | `ADMIN` | Bắt buộc | Chốt `final_retail_price`, khóa bất biến (`is_locked=true`), sinh token `qr_code` 64 ký tự hex, ghi `audit_logs` (`BR-04`, `BR-06`) |

### E. Tem QR, Tra cứu Công khai DPP & Bán lẻ (`5` paths)
| Method | Endpoint | RBAC | Mức ưu tiên | Mô tả & Ánh xạ |
|---|---|---|---|---|
| `GET` | `/api/v1/devices/{device_id}/qr-label` | `SALESPERSON`, `ADMIN`, và chỉ đọc `TECHNICIAN` (`can_mark_ready=false`, `Stage 1 IMP-08`) | Bắt buộc | **Tuyệt đối chỉ đọc**, xuất dữ liệu & ảnh tem QR PNG (`public_trace_url`, giữ nguyên token cố định khi in lại) (`TR-06`, `H01` Mục 7a) |
| `POST` | `/api/v1/devices/{device_id}/mark-ready` | `SALESPERSON`, `ADMIN` | Bắt buộc | Xác nhận đã in & dán tem QR, chuyển `LOCKED -> READY_FOR_SALE` (`TR-06`) |
| `GET`, `POST` | `/api/v1/sales/invoices` | `SALESPERSON`, `ADMIN` | Bắt buộc | Danh sách hóa đơn phân trang (masking PII người mua) & lập hóa đơn bán lẻ `READY_FOR_SALE -> SOLD`, kích hoạt bảo hành theo hạng (`12/6/3` tháng, `TR-07`) |
| `GET` | `/api/v1/sales/invoices/{invoice_id}` | `SALESPERSON`, `ADMIN` | Bắt buộc | Chi tiết hóa đơn bán lẻ & thời hạn bảo hành điện tử (`FR-10`) |
| `GET` | `/api/v1/public/trace/{qr_code}` | Public (No Auth) | Bắt buộc | Tra cứu Hộ chiếu Sản phẩm Số DPP; DTO độc lập **0 PII** (`BR-06`) |

### F. Bảo hành điện tử & Quản trị mở rộng (`10` paths)
| Method | Endpoint | RBAC | Mức ưu tiên | Mô tả & Ánh xạ |
|---|---|---|---|---|
| `GET` | `/api/v1/warranties/technicians` | All Auth Roles | Bắt buộc | Danh sách kỹ thuật viên đang hoạt động kèm số phiếu bảo hành đang mở để phân công (`FR-11`) |
| `GET` | `/api/v1/warranties/lookup` | All Auth Roles | Bắt buộc | Tra cứu thông tin hóa đơn & hạn bảo hành theo IMEI, URL/token QR, mã `INV-...` hoặc `REC-...` (`FR-11`) |
| `GET`, `POST` | `/api/v1/warranties/tickets` | `GET`: All Auth Roles \| `POST`: `SALESPERSON`, `ADMIN` | Bắt buộc | Danh sách phiếu (lọc theo thợ được giao/chưa nhận/trạng thái) & lập phiếu bảo hành (`SOLD -> IN_WARRANTY`, chặn mở trùng `TR-08`) |
| `PATCH` | `/api/v1/warranties/tickets/{ticket_id}/status` | All Auth Roles | Bắt buộc | Tự nhận (`DIAGNOSING`), cập nhật sửa chữa (`REPAIRING`, chặn `409` nếu `technician_id IS NULL`) & đóng (`COMPLETED`/`REJECTED` -> trả máy `SOLD`) |
| `GET` | `/api/v1/dashboard/stats` | `ADMIN` | Nên có (T8) | KPI tổng quan theo khoảng ngày (`date_from`, `date_to`, `low_stock_limit`), tỷ lệ lỗi 7 nhóm `BM-02`, tồn kho thấp, doanh thu (`FR-12`) |
| `GET`, `POST` | `/api/v1/device-models` | `ADMIN` (`POST`), All Auth Roles (`GET`) | Nên có (T8) | Danh mục & thêm mới dòng máy hỗ trợ + `BaseMarketPrice` (`FR-13`) |
| `PATCH` | `/api/v1/device-models/{model_id}` | `ADMIN` | Nên có (T8) | Cập nhật thông tin dòng máy & giá tham chiếu thị trường (`FR-13`) |
| `PATCH` | `/api/v1/criteria/{criteria_id}` | `ADMIN` | Nên có (T8) | Cập nhật khung điểm trừ & tiêu chuẩn đạt của 25 tiêu chí `BM-02` (`FR-13`) |
| `GET` | `/api/v1/audit-logs` | `ADMIN` | Nên có (T8) | Tra cứu nhật ký thao tác đối soát trách nhiệm (`FR-14`) |
| `GET`, `PATCH` | `/api/v1/notifications` | All Auth Roles | Nên có (T8) | Thông báo nội bộ (`INSPECTION_REJECTED`, `WARRANTY_NEW`, `PART_LOW_STOCK` riêng `ADMIN`; lọc `unread_only`, đánh dấu `mark_all`) |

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

### `GET /api/v1/public/trace/{qr_code}` (HTTP 200 OK — Khớp `PublicTracePayload`, Zero PII)
```json
{
  "success": true,
  "code": 200,
  "message": "Truy xuất Hộ chiếu Sản phẩm Số thành công",
  "data": {
    "qr_code": "a1b2c3d4e5f60718293a4b5c6d7e8f90a1b2c3d4e5f60718293a4b5c6d7e8f90",
    "device_status": "SOLD",
    "device_info": {
      "device_type": "SMARTPHONE",
      "brand": "Apple",
      "model_name": "iPhone 14 Pro",
      "storage_capacity": "256GB",
      "color": "Deep Purple",
      "masked_imei": "***********2345",
      "accessories_note": "Máy trần kèm cáp sạc USB-C to Lightning",
      "specs_json": null
    },
    "inspection_summary": {
      "overall_score": 96,
      "overall_grade": "B",
      "is_locked": true,
      "locked_at": "2026-11-26T15:30:00Z",
      "final_retail_price": "16900000.00",
      "recommended_warranty_months": 6,
      "battery_status": "REPLACED_NEW",
      "battery_replaced": true,
      "battery_health_note": "100% (Pin chính hãng mới thay thế)",
      "passed_criteria_count": 23,
      "degraded_criteria_count": 1,
      "replaced_criteria_count": 1,
      "total_criteria_count": 25
    },
    "replacement_history": [
      {
        "criteria_id": "CK08",
        "criteria_name": "Độ chai pin & chu kỳ sạc",
        "part_category": "PIN",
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
      "repair_count": 0,
      "warranty_history": []
    },
    "inspection_details": [],
    "device_images": [],
    "privacy_commitment": "Hộ chiếu Sản phẩm Số chỉ công khai thông số kỹ thuật kiểm định, lịch sử thay thế linh kiện và bảo hành điện tử; tuyệt đối không hiển thị thông tin cá nhân (họ tên, SĐT, CCCD, địa chỉ) của người bán và người mua."
  }
}
```
*(Ghi chú đồng bộ số học `88 -> 96` theo `scoring_test_vectors.json`: khi máy có `CK01 = -4` và `CK08 = -8` thì điểm ban đầu là `100 - 4 - 8 = 88`; sau khi thay pin `CK08` xong qua `POST /complete-refurbish`, `8` điểm trừ của pin được hoàn lại giúp `overall_score` tăng từ **`88` lên `96`**, nhưng vẫn giữ **Hạng `B`** theo `BR-03` vì thiết bị có thay thế linh kiện hao mòn.)*
