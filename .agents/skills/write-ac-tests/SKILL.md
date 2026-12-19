---
name: write-ac-tests
description: >-
  Quy trình chuyển đổi kịch bản Acceptance Criteria (TC-xx trong docs/wbs/acceptance-criteria.md), tiêu chí DoD của WBS Cải tiến (IMP-00..27) và các Red Lines (BR-01..06, NFR-07, Production EC2) thành kiểm thử tự động thực thi thật trên Backend Pytest, Web ESLint/Playwright và Android JUnit. Kích hoạt khi viết test cho một Story, Stage hoặc Task ID.
---

# Quy trình Chuyển đổi Acceptance Criteria & DoD thành Test tự động (`write-ac-tests`)

Mục tiêu: Đảm bảo 100% kịch bản trong `docs/wbs/acceptance-criteria.md` và tiêu chí nghiệm thu (`DoD`) trong `docs/wbs/improvement/tasks-improvement.md` được kiểm chứng bằng mã kiểm thử tự động thực sự chạy qua.

## Quy trình

1. **Trích xuất kịch bản / tiêu chí DoD:**
   - Với Story/Task WBS nền: lấy đủ các dòng `AC ID` (`<STORY_ID>-TC-...`) kèm `Given`, `When`, `Then`, và `Dữ liệu kiểm thử` từ `docs/wbs/acceptance-criteria.md`.
   - Với Task WBS Cải tiến (`IMP-00..27`): lấy trực tiếp cột `Tiêu chí nghiệm thu (Definition of Done)` và `Cổng nghiệm thu (Exit Gate)` từ `docs/wbs/improvement/tasks-improvement.md` (hoặc `WBS Cải Tiến...xlsx`).

2. **Quy ước đặt tên & Phân loại test:**
   - **Backend & Infra (`backend/tests/`):** dùng `pytest` (`make test-be`), đặt tên hàm chứa mã Story/TC hoặc mã `imp_xx` viết thường (ví dụ: `test_rdl_01_us_005_tc_01_login_success_and_403_rbac`, `test_imp_05_prod_config_rejects_default_jwt_secret`).
   - **Web Frontend (`web-frontend/`):** kiểm tra ESLint + Vite build (`make test-web`), kiểm tra tự động `dist/assets/*.js` sạch `localhost:5173`/`DevFixtures` (`IMP-10`), kết hợp kiểm thử trình duyệt thực bằng Playwright (`webapp-testing`) qua các mốc `1440px`–`360px`.
   - **Android (`android-app/app/src/test/`):** dùng JUnit qua `make test-android` (`testDebugUnitTest assembleDebug`), bắt buộc bao gồm parity test với `docs/specs/scoring_test_vectors.json` và test ViewModel/Repository/Room/WorkManager offline queue.

3. **Các nhóm Assert bắt buộc theo Red Lines & WBS Cải tiến:**
   - **BR-01 (IMEI):** Kiểm tra từ chối IMEI sai 15 số (`400/422`), chặn trùng khi máy đang xử lý (`409`), và **cho phép nhận lại** IMEI của máy đã `SOLD` hoặc `RETURNED_TO_SELLER`.
   - **BR-03 (Scoring parity):** Kiểm tra đủ các nhánh biên `59 -> REJECTED`, `CK25=FAIL_REPLACE -> REJECTED`, `90 không thay -> A`, `>=90 có thay pin -> B`, `60..74 -> C`, và ví dụ tăng điểm sau `complete-refurbish` **`(88 -> 96)`** (khi `CK01=-4, CK08=-8` được hoàn `8` điểm pin nhưng vẫn giữ Hạng B theo `scoring_test_vectors.json`).
   - **BR-04 (3 Triggers bất biến):** Với `is_locked = true`, test cả tầng Service (`403/409`) lẫn SQL trực tiếp cố `UPDATE`/`DELETE` trên cả **3 bảng** `inspection_records`, `inspection_details`, `replacement_history`.
   - **BR-05 (Atomic Stock & Concurrency):** Test transaction xuất kho 2 linh kiện mà linh kiện thứ 2 thiếu tồn (`stock_quantity < quantity`) phải rollback cả linh kiện thứ 1 và không tạo bản ghi `replacement_history`; đồng thời test tranh chấp đồng thời 2 luồng (`Barrier(2)`) cùng xuất chiếc linh kiện cuối cùng (`stock_quantity = 1`) đảm bảo `SELECT ... FOR UPDATE` + `populate_existing=True` trả đúng `[200, 409]` và tồn kho dừng ở `0`.
   - **BR-06 (Zero PII trên QR công khai):** Parse JSON từ `GET /api/v1/public/trace/{qr_code}` và assert đệ quy không tồn tại cả 6 khóa `full_name`, `phone_number`, `cccd_number`, `address`, `seller_id`, `buyer_id`.
   - **NFR-07 (AI 5s Fallback):** Mock LLM với tình huống có hàng (`stock > 0`), hết hàng (`stock = 0`), lọc mã bịa hallucination, và lỗi/timeout `> 5s` kích hoạt fallback kho trực tiếp.
   - **Production Hardening & RBAC mở rộng (`IMP-05..08`, `IMP-16..17`):**
     - Assert fail-fast khi `APP_ENV=production` còn secret mẫu/`< 32` ký tự hoặc `localhost` (trừ `ALLOW_LOCALHOST_PROD=true`); assert `/docs` trả `404` khi `ENABLE_API_DOCS=false`.
     - Assert `seed.py` chạy lại **không ghi đè** mật khẩu Admin đã đổi; `--criteria-only` chỉ nạp 25 tiêu chí + Root Admin.
     - Assert `ADMIN` tải ảnh `POST /devices/{id}/images` trả `201`; `TECHNICIAN` gọi `GET /devices/{id}/qr-label` trả `200` (chỉ đọc, `can_mark_ready=false`, giữ nguyên trạng thái `LOCKED`) và gọi `POST /mark-ready` vẫn bị chặn `403`.
     - Assert `docker compose --env-file .env.prod -f docker-compose.prod.yml config` truyền đúng biến từ `.env.prod` (không bị ghi đè về `localhost`/secret mẫu) và mount `/var/www/certbot`.
   - **Android Offline Durability & Release Guard (`IMP-12..15`):**
     - Assert lưu offline 2 máy liên tiếp rồi chạy `InspectionSyncWorker` đồng bộ đủ cả 2 máy (`targetDeviceId = null`).
     - Assert `DefectPhotoCompressor` lưu ảnh lỗi chờ upload trong `filesDir/pending_defect_photos` (không nằm trong `cacheDir`) và dọn file sau khi upload thành công.
     - Assert build Release chặn `http://` / `10.0.2.2` khi không có `-PallowLocalRelease=true`.

4. **Báo cáo kết quả trung thực:**
   - Chạy toàn bộ bộ test sau lần chỉnh sửa cuối cùng và ghi đúng số lượng test pass/fail/skip vào `docs/STATE.md` (và cập nhật trạng thái trong `WBS Cải Tiến...xlsx`).
