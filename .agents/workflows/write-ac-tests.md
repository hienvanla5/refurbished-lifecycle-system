# Workflow: Chuyển đổi Acceptance Criteria thành Test tự động (`write-ac-tests`)

Mục tiêu: Đảm bảo 100% các kịch bản trong `docs/wbs/acceptance-criteria.md` được kiểm chứng bằng mã kiểm thử tự động thực sự chạy qua.

## Quy trình

1. **Trích xuất kịch bản:**
   - Lấy toàn bộ các dòng `AC ID` (`<STORY_ID>-TC-...`) của Story đang làm từ `docs/wbs/acceptance-criteria.md`.
   - Ghi nhận đủ 3 phần `Given`, `When`, `Then`, và `Dữ liệu kiểm thử`.

2. **Quy ước đặt tên & Phân loại test:**
   - **Backend & AI (`backend/tests/`):** dùng `pytest`, đặt tên hàm chứa mã Story/TC viết thường (ví dụ: `test_rdl_01_us_005_tc_01_login_success_and_403_rbac`).
   - **Web Frontend (`web-frontend/`):** kiểm tra ESLint + Vite build (`make test-web`), kèm test unit/component (nếu có Vitest) và kịch bản kiểm tra DTO/UI masking PII & layout QR.
   - **Android (`android-app/app/src/test/`):** dùng JUnit (`./gradlew testDebugUnitTest`), bắt buộc bao gồm parity test với `scoring_test_vectors.json` cho logic chấm điểm/xếp hạng và test ViewModel/Repository/Room offline queue.

3. **Các nhóm Assert bắt buộc theo Red Lines:**
   - **BR-01 (IMEI):** Kiểm tra từ chối IMEI sai 15 số (`400/422`), chặn trùng khi máy đang xử lý (`409`), và **cho phép nhận lại** IMEI của máy đã `SOLD` hoặc `RETURNED_TO_SELLER`.
   - **BR-03 (Scoring parity):** Kiểm tra đủ các nhánh biên `59 -> REJECTED`, `CK25=FAIL_REPLACE -> REJECTED`, `90 không thay -> A`, `>=90 có thay pin -> B`, `60..74 -> C`, và ví dụ tăng điểm sau `complete-refurbish` (`88 -> 92`).
   - **BR-04 (3 Triggers bất biến):** Với `is_locked = true`, test cả tầng Service (`403/409`) lẫn SQL trực tiếp cố `UPDATE`/`DELETE` trên cả **3 bảng** `inspection_records`, `inspection_details`, `replacement_history`.
   - **BR-05 (Atomic Stock):** Test transaction xuất kho 2 linh kiện mà linh kiện thứ 2 thiếu tồn (`stock_quantity < quantity`) phải rollback cả linh kiện thứ 1 và không tạo bản ghi `replacement_history`.
   - **BR-06 (Zero PII trên QR công khai):** Parse JSON từ `GET /api/v1/public/trace/{qr_code}` và assert đệ quy không tồn tại các khóa `full_name`, `phone_number`, `cccd_number`, `seller_id`, `buyer_id`, `address`.
   - **NFR-07 (AI 5s Fallback):** Mock LLM với tình huống có hàng (`stock > 0`), hết hàng (`stock = 0`), hallucination filtering, và lỗi/timeout `> 5s` kích hoạt fallback kho trực tiếp.

4. **Báo cáo kết quả trung thực:**
   - Chạy toàn bộ bộ test sau lần chỉnh sửa cuối cùng và ghi đúng số lượng test pass/fail/skip vào `docs/STATE.md`.
