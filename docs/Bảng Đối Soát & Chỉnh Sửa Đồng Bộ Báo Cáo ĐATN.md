# Bảng Đối Soát & Chỉnh Sửa Đồng Bộ Báo Cáo ĐATN

Tài liệu này ghi nhận toàn bộ lịch sử đối soát và đồng bộ giữa [Báo Cáo ĐATN - Refurbished Device Lifecycle & Inspection System.docx](file:///E:/ICTU/DOAN/refurbished-lifecycle-system/docs/B%C3%A1o%20C%C3%A1o%20%C4%90ATN%20-%20Refurbished%20Device%20Lifecycle%20%26%20Inspection%20System.docx) (phiên bản v3 chuẩn `QUY_CHUAN_BAO_CAO_CHUAN.md`), đề cương đã duyệt [H01.DTC235210019.LaVanHien.KTPMK22B.docx](file:///E:/ICTU/DOAN/refurbished-lifecycle-system/docs/H01.DTC235210019.LaVanHien.KTPMK22B.docx), bộ đặc tả [`docs/specs/`](./specs/), [WBS nền v1](./wbs/README.md) và [WBS Cải tiến](./wbs/improvement/README.md).

---

## 1. Bảng theo dõi đồng bộ Báo cáo Word (12 hạng mục nền + 3 hạng mục Cải tiến)

| STT | Vị trí trong Báo cáo Word | Nội dung cần đồng bộ | Trạng thái hiện tại | Ghi chú kiểm chứng |
|---:|---|---|---|---|
| 1 | **Mục 3.2.3** — DDL bảng `inspection_details` | Bổ sung cột `suggested_part_id VARCHAR(36) REFERENCES spare_parts(part_id) ON DELETE RESTRICT` phục vụ Cổng 3 duyệt xuất kho. | **Đã đồng bộ (v3)** | Khớp `02-database-schema.sql` & Migration `0001`. |
| 2 | **Mục 3.2.3 & 3.2.4** — DDL bảng `devices` & `BR-01` | Bỏ `UNIQUE` trực tiếp trên `imei_1`/`imei_2`, thay bằng 2 Partial Unique Index `WHERE status NOT IN ('RETURNED_TO_SELLER', 'SOLD')`. | **Đã đồng bộ (v3)** | Khớp `02-database-schema.sql` & `BE-014`. |
| 3 | **Mục 3.2.4** — Trigger khóa bất biến (`BR-04`) | Bổ sung hàm `prevent_locked_child_modification()` và 2 trigger trên `inspection_details`, `replacement_history` (đủ **3 Triggers**). | **Đã đồng bộ (v3)** | Khớp `02-database-schema.sql` & E2E Bảng 4.1. |
| 4 | **Mục 2.1.3 (`BR-02`)** — Vòng đời 9 trạng thái | Bổ sung đầy đủ `LOCKED`, nhánh tắt `WAITING_APPROVAL -> LOCKED` (0 linh kiện thay) và thao tác `release-inspection` của `ADMIN` khi kẹt `INSPECTING`. | **Đã đồng bộ (v3)** | Khớp `01-business-rules.md` & `openapi.json`. |
| 5 | **Bảng 2.4 (`FR-02`)** & **Bảng 2.6 (`UC01`)** | Thống nhất `SALESPERSON` thao tác `BM-01` trên Web Dashboard + đầu đọc mã vạch USB; Android App chuyên biệt cho `TECHNICIAN`. | **Đã đồng bộ (v3)** | Khớp Platform Login Lock (`auth_service.py`). |
| 6 | **Bảng 2.8 (`UC03`)**, **Bảng 3.9** & **Mục 3.3.3** | Bổ sung `POST /complete-refurbish` (ghi `replaced_by`, hoàn điểm và tính lại điểm/hạng). **Lưu ý:** chỉnh số học ví dụ Mục 3.3.3 từ `88 -> 92` sang **`88 -> 96`** (giữ Hạng `B`). | **Đã đồng bộ API; sửa số `88 -> 96` tại `IMP-26`** | `docs/specs/` & `scoring_test_vectors.json` đã chuẩn `88 -> 96`; `.docx` cập nhật dứt điểm ở `Stage 6 IMP-26`. |
| 7 | **Bảng 2.9 (`UC04`)** & **Bảng 3.9** | Tách `GET /qr-label` **chỉ đọc** với `POST /mark-ready` (`LOCKED -> READY_FOR_SALE`). | **Đã đồng bộ (v3)** | Bổ sung mục in tem kiểm định chỉ đọc trên Android (`H01` Mục 7a) ở `Stage 3 IMP-14` & `Stage 6 IMP-26`. |
| 8 | **Bảng 2.7 (`UC02`)** & **Bảng 3.9** | Bổ sung `POST /start-inspection` (`PENDING_INSPECTION -> INSPECTING`) khóa hàng nguyên tử tránh 2 thợ kiểm trùng. | **Đã đồng bộ (v3)** | Khớp `devices.py` & `TR-02`. |
| 9 | **Bảng 3.9** — Danh mục Endpoint RESTful API | Bổ sung đầy đủ nhóm API lõi và mở rộng, khớp `39` paths trong `docs/specs/openapi.json`. | **Đã đồng bộ (v3)** | `03-api-contract.md` liệt kê đầy đủ `39/39` paths. |
| 10 | **Bảng 2.4 (`FR-02`)** & **Mục 3.3.2** | Ghi rõ ràng buộc phía Server bắt buộc đủ 4 ảnh góc (`FRONT`, `BACK`, `LEFT_EDGE`, `RIGHT_EDGE`) trước khi vào hàng đợi `PENDING_INSPECTION`. | **Đã đồng bộ (v3)** | Khớp `TR-01` & `devices.py`. |
| 11 | **Mục 3.2.3 & 3.2.4** — `client_offline_id` (`TR-03`) | Bổ sung cột `client_offline_id VARCHAR(64)` và ràng buộc `uq_inspection_records_client_offline_id` trên `inspection_records`. | **Đã đồng bộ `docs/specs/` (`IMP-04`)** | Khớp Migration `0002_add_client_offline_id.py`; đối chiếu cuối vào `.docx` tại `IMP-26`. |
| 12 | **Chương 4 & 5** — Ảnh chụp thực tế, E2E, Locust, AI Eval & Kết luận | Hoàn tất chụp ảnh thực tế, số liệu E2E (`6/6`), Locust (`50` VU, `0%` error), AI Eval (`12+3`), chuẩn hóa quy chuẩn `74` trang lõi / `91` trang tổng (`0%` in đậm thân bài, Kết luận 3 phần với Phần 1 `62.7%`). | **Đã đồng bộ (v3)** | Cập nhật thêm kết quả triển khai thật trên **AWS EC2 HTTPS + 4G APK** & in tem kiểm định Android tại **`Stage 6 IMP-26`**. |
| 13 | **Đối soát đề cương `H01` (`4` CLO / `12` PI)** | Đảm bảo 100% tính năng bám sát `H01`, không chứa thuật ngữ WBS nội bộ (`Biến thể 1B`, `BE-0xx`, `IMP-xx`, `RDL-*`) trong `.docx` & `.pptx`, không lan man sang Nhóm C. | **Đã kiểm toán (`v3` & `IMP-00`)** | Chi tiết tại [`docs/wbs/improvement/h01-scope-audit.md`](./wbs/improvement/h01-scope-audit.md). |

---

## 2. Nguồn SQL & API chuẩn hiện hành

Thay vì nhân bản đoạn DDL hoặc bảng Endpoint tại nhiều tài liệu, toàn bộ chuẩn kỹ thuật duy nhất được duy trì đồng bộ tại thư mục [`docs/specs/`](./specs/):
- **Lược đồ CSDL 14 bảng 3NF, 13 chỉ mục nghiệp vụ & 3 Triggers (`PostgreSQL 15`):** [`docs/specs/02-database-schema.sql`](./specs/02-database-schema.sql)
- **Quy tắc nghiệp vụ (`BR-01..06`, `TR-01..10`) & Quy tắc vận hành mở rộng:** [`docs/specs/01-business-rules.md`](./specs/01-business-rules.md)
- **Hợp đồng RESTful API đầy đủ (`39` paths) & Payload chuẩn (`88 -> 96`):** [`docs/specs/03-api-contract.md`](./specs/03-api-contract.md) và [`docs/specs/openapi.json`](./specs/openapi.json)
- **Đặc tả AI Chatbot Function Calling (`locked_model_id`, Regex hậu kiểm, Fallback `5.0s`):** [`docs/specs/04-ai-chatbot-spec.md`](./specs/04-ai-chatbot-spec.md)
- **Seed 25 tiêu chí `BM-02` & 16 Vector chấm điểm Python/Kotlin:** [`docs/specs/05-checklist-bm02.json`](./specs/05-checklist-bm02.json) và [`docs/specs/scoring_test_vectors.json`](./specs/scoring_test_vectors.json)
