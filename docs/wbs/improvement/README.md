# WBS Cải tiến & Triển khai AWS EC2 (`docs/wbs/improvement/`)

- **Nguồn đồng bộ:** `docs/WBS Cải Tiến & Hoàn Thiện ĐATN - Refurbished Device Lifecycle & Inspection System.xlsx`
- **Cập nhật lúc:** `2026-12-21 23:04:52`
- **Tiến độ tổng thể:** **28/28 tasks (100.0%)** | **30.0 giờ ước lượng** | Đang làm: `0` | Chờ EC2: `0` | Chưa làm: `0`

## Bản đồ 7 Chặng Phụ thuộc (`Stage 0` → `Stage 6`)

| Chặng | Tên Chặng | Dải Task | Tiền điều kiện | Cổng nghiệm thu (Exit Gate) | Lệnh kiểm chứng | CLO/PI H01 | Tiến độ |
|---|---|---|---|---|---|---|---|
| `Stage 0` | **Vệ sinh Git, Chuẩn hóa Agent/WBS gốc & Bộ Đặc tả** | `IMP-00 .. IMP-04` | Không có (Điểm bắt đầu) | git status sạch; WBS gốc đạt 100% không lỗi công thức; make sync-wbs & make validate-specs PASS. | `git status; make sync-wbs; make validate-specs` | CLO 1–4 (Truy vết H01) | 5/5 (100%) |
| `Stage 1` | **Vá Bảo mật, RBAC & Seed Production Backend** | `IMP-05 .. IMP-08` | Stage 0 (IMP-01) | Toàn bộ Pytest + ruff PASS 100%; OpenAPI 3.1 cập nhật sạch. | `make test-be; make export-openapi; make validate-specs` | CLO 3 (PI 3.2, 3.3) & CLO 4 (PI 4.1, 4.2) | 4/4 (100%) |
| `Stage 2` | **Hoàn thiện Web Dashboard & Dọn Production Bundle** | `IMP-09 .. IMP-11` | Stage 1 (IMP-08) | ESLint 0 lỗi, Vite build sạch, dist/assets/*.js có 0 chuỗi localhost:5173. | `make test-web + kiểm tra chuỗi trong web-frontend/dist/assets/` | CLO 3 (PI 3.2, 3.3) | 3/3 (100%) |
| `Stage 3` | **Vá Lỗi Offline, In Tem Kiểm Định & Release URL Android** | `IMP-12 .. IMP-15` | Stage 1 (IMP-08) | JUnit Android PASS 100%; assembleRelease chặn URL HTTP/10.0.2.2 và build sạch với HTTPS. | `make test-android; assembleRelease với -PapiBaseUrl=https://...` | CLO 3 (PI 3.2, 3.3 — H01 Mục 7a) & CLO 4 (PI 4.1) | 4/4 (100%) |
| `Stage 4` | **Sửa Hạ tầng Docker Prod, Certbot HTTPS, Backup & CI** | `IMP-16 .. IMP-19` | Stage 1 & Stage 2 (IMP-05..07, IMP-11) | docker compose --env-file .env.prod config đúng 100%; test_be_034 PASS; CI workflow xanh. | `docker compose --env-file .env.prod -f docker-compose.prod.yml config; pytest test_be_034` | CLO 4 (PI 4.1 — Bảo mật & triển khai Cloud) | 4/4 (100%) |
| `Stage 5` | **Triển khai Thực tế lên AWS EC2, Namecheap & APK 4G** | `IMP-20 .. IMP-24` | Stage 3 & Stage 4 (IMP-15, IMP-17, IMP-18) | https://<domain> khóa xanh SSL; 6/6 E2E PASS; APK cài máy thật chạy 4G & điện thoại thứ 2 quét QR mượt. | `Chạy smoke/E2E HTTPS thật + cài APK test 4G + quét tem QR giấy` | CLO 4 (PI 4.1, PI 4.2 — Server Online & APK thật) | 5/5 (100%) |
| `Stage 6` | **Đồng bộ Slide Bảo vệ, Kịch bản Demo & Báo cáo ĐATN** | `IMP-25 .. IMP-27` | Stage 0, Stage 3, Stage 4 (cập nhật cuối sau Stage 5) | 14/14 slide PNG sạch lỗi; Báo cáo .docx đạt 60–80 trang lõi / <100 trang tổng / 0 lỗi XML; make validate PASS. | `Xuất PNG Slide COM; verify_datn_xml.py; Word COM đếm trang; make validate` | CLO 1–4 (Hồ sơ bảo vệ & Báo cáo tốt nghiệp) | 3/3 (100%) |

## Tài liệu liên kết
- [tasks-improvement.md](./tasks-improvement.md) — Chi tiết toàn bộ công việc `IMP-00..27`
- [h01-scope-audit.md](./h01-scope-audit.md) — Ma trận đối chiếu 12/12 PI `H01` & Ranh giới chống lan man
- [ec2-checklist.md](./ec2-checklist.md) — Checklist thực chiến AWS EC2 + Namecheap + Ngày bảo vệ
- [../README.md](../README.md) — Quay lại mục lục tổng `docs/wbs/`
