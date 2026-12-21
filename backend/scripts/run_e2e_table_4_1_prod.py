"""Script chạy kiểm thử tích hợp End-to-End 6 kịch bản Bảng 4.1 trên Docker Production Stack.

Mục đích (BE-035 / RDL-10-US-003-TC-01):
- Thực thi toàn bộ 6 kịch bản Bảng 4.1 (`UC01–UC05` + `Tra cứu vòng đời công khai qua QR 0 PII`)
  trực tiếp qua Nginx HTTPS (`https://localhost`) -> FastAPI Production (`--workers 2`) ->
  PostgreSQL 15 đã nạp dữ liệu mẫu quy mô PI 4.2 (`>=100` máy, `>=200` phiếu, `>=50` LK, `>=50` BH).
- Kiểm chứng bổ sung tầng hạ tầng Production (HTTP 301 -> HTTPS, 6 Security Headers, `/uploads/...`
  phục vụ ảnh thật qua Nginx, SPA `/trace/{qr_code}`, và 3 Trigger khóa bất biến `BR-04` trực tiếp
  trên container `refurbished_prod_postgres`).
- Xuất báo cáo minh chứng cho Chương 4 (Bảng 4.1) tại `docs/evidence/week9/`.

Cách chạy:
    backend/venv/Scripts/python.exe backend/scripts/run_e2e_table_4_1_prod.py --verify-db-triggers
"""

from __future__ import annotations

import argparse
import base64
import io
import json
import random
import re
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import uuid4

import httpx
from PIL import Image

QR_HEX_64_RE = re.compile(r"^[0-9a-f]{64}$")
FORBIDDEN_PUBLIC_PII_KEYS = frozenset(
    {
        "full_name",
        "phone_number",
        "cccd_number",
        "address",
        "seller_id",
        "buyer_id",
        "seller",
        "buyer",
        "unit_cost_snapshot",
        "password_hash",
    }
)
REQUIRED_SECURITY_HEADERS = (
    "strict-transport-security",
    "x-content-type-options",
    "x-frame-options",
    "referrer-policy",
    "permissions-policy",
    "content-security-policy",
)


@dataclass
class StepMetric:
    name: str
    method: str
    path: str
    expected_status: str
    actual_status: int
    duration_ms: float
    passed: bool
    note: str = ""


@dataclass
class ScenarioReport:
    stt: int
    name: str
    expected: str
    status: str = "PASS"
    duration_ms: float = 0.0
    summary: str = ""
    steps: list[StepMetric] = field(default_factory=list)


def _make_png(color: tuple[int, int, int]) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (96, 96), color=color).save(buf, format="PNG")
    return buf.getvalue()


def _collect_all_keys(payload: Any) -> set[str]:
    keys: set[str] = set()
    if isinstance(payload, dict):
        for k, v in payload.items():
            keys.add(str(k))
            keys.update(_collect_all_keys(v))
    elif isinstance(payload, list):
        for item in payload:
            keys.update(_collect_all_keys(item))
    return keys


def _build_25_details(overrides: dict[str, dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    ov = overrides or {}
    items: list[dict[str, Any]] = []
    for idx in range(1, 26):
        cid = f"CK{idx:02d}"
        row: dict[str, Any] = {
            "criteria_id": cid,
            "result_status": "PASS",
            "deducted_points": 0,
        }
        if cid in ov:
            row.update(ov[cid])
        items.append(row)
    return items


def _random_e2e_imei(prefix: str = "3598") -> str:
    return prefix + "".join(str(random.randint(0, 9)) for _ in range(15 - len(prefix)))


def _request_timed(
    client: httpx.Client,
    scenario: ScenarioReport,
    step_name: str,
    method: str,
    path: str,
    expected_statuses: tuple[int, ...],
    *,
    note: str = "",
    **kwargs: Any,
) -> httpx.Response:
    t0 = time.perf_counter()
    resp = client.request(method, path, **kwargs)
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    ok = resp.status_code in expected_statuses
    scenario.steps.append(
        StepMetric(
            name=step_name,
            method=method,
            path=path,
            expected_status="/".join(str(s) for s in expected_statuses),
            actual_status=resp.status_code,
            duration_ms=elapsed_ms,
            passed=ok,
            note=note if ok else f"FAILED: {resp.text[:300]}",
        )
    )
    if not ok:
        scenario.status = "FAIL"
        raise RuntimeError(
            f"[{scenario.name}] Step '{step_name}' failed: "
            f"{method} {path} -> HTTP {resp.status_code} (expected {expected_statuses}): "
            f"{resp.text[:400]}"
        )
    return resp


def _verify_prod_db_counts_and_triggers(
    db_container: str,
    db_user: str,
    db_name: str,
    locked_record_id: str,
) -> dict[str, Any]:
    """Kiểm chứng quy mô PI 4.2 và 3 Trigger khóa bất biến BR-04 trực tiếp trong container DB."""
    count_sql = (
        "SELECT "
        "(SELECT COUNT(*) FROM devices) AS devices, "
        "(SELECT COUNT(*) FROM inspection_records) AS inspections, "
        "(SELECT COUNT(*) FROM spare_parts) AS spare_parts, "
        "(SELECT COUNT(*) FROM warranty_tickets) AS warranties, "
        "(SELECT COUNT(*) FROM sales_invoices) AS invoices, "
        "(SELECT COUNT(*) FROM audit_logs) AS audit_logs;"
    )
    proc = subprocess.run(
        [
            "docker",
            "exec",
            db_container,
            "psql",
            "-U",
            db_user,
            "-d",
            db_name,
            "-t",
            "-A",
            "-F",
            ",",
            "-c",
            count_sql,
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    parts = [int(x.strip()) for x in proc.stdout.strip().splitlines()[-1].split(",")]
    counts = {
        "devices": parts[0],
        "inspection_records": parts[1],
        "spare_parts": parts[2],
        "warranty_tickets": parts[3],
        "sales_invoices": parts[4],
        "audit_logs": parts[5],
    }
    assert counts["devices"] >= 100, f"devices < 100: {counts}"
    assert counts["inspection_records"] >= 200, f"inspections < 200: {counts}"
    assert counts["spare_parts"] >= 50, f"spare_parts < 50: {counts}"
    assert counts["warranty_tickets"] >= 50, f"warranties < 50: {counts}"

    trigger_checks: dict[str, str] = {}
    trigger_queries = {
        "inspection_records": (
            f"UPDATE inspection_records SET overall_score = 10 "
            f"WHERE record_id = '{locked_record_id}';"
        ),
        "inspection_details": (
            f"UPDATE inspection_details SET deducted_points = 0 "
            f"WHERE record_id = '{locked_record_id}';"
        ),
        "replacement_history": (
            f"DELETE FROM replacement_history WHERE record_id = '{locked_record_id}';"
        ),
    }
    for table_name, sql in trigger_queries.items():
        res = subprocess.run(
            ["docker", "exec", db_container, "psql", "-U", db_user, "-d", db_name, "-c", sql],
            capture_output=True,
            text=True,
            check=False,
        )
        if res.returncode == 0:
            raise RuntimeError(f"BR-04 Trigger KHÔNG chặn sửa/xóa trên bảng {table_name}!")
        err_line = (res.stderr or res.stdout).strip().splitlines()[0]
        trigger_checks[table_name] = err_line

    return {"counts": counts, "triggers_blocked": trigger_checks}


def run_e2e_suite(
    *,
    base_url: str,
    http_url: str,
    verify_tls: bool = False,
    expect_docs_disabled: bool = False,
    verify_db_triggers: bool,
    db_container: str,
    db_user: str,
    db_name: str,
) -> dict[str, Any]:
    started_utc = datetime.now(UTC).isoformat()
    suite_t0 = time.perf_counter()

    # Tầng hạ tầng Nginx HTTPS & Security Headers
    infra_checks: dict[str, Any] = {
        "tls_verified": verify_tls,
        "http_url": f"{http_url.rstrip('/')}/",
    }
    with httpx.Client(verify=verify_tls, follow_redirects=False, timeout=15.0) as http_client:
        redir = http_client.get(f"{http_url.rstrip('/')}/")
        assert redir.status_code == 301, f"Expected 301 redirect, got {redir.status_code}"
        assert redir.headers.get("location", "").startswith("https://")
        infra_checks["http_to_https_301"] = redir.headers["location"]

    scenarios: list[ScenarioReport] = []

    with httpx.Client(
        base_url=base_url.rstrip("/"),
        verify=verify_tls,
        timeout=20.0,
    ) as client:
        # Health & Security Headers
        health_resp = client.get("/api/v1/health", params={"check_db": "true"})
        assert health_resp.status_code == 200, health_resp.text
        health_json = health_resp.json()
        assert health_json["data"]["database"] == "connected"
        lower_headers = {k.lower(): v for k, v in health_resp.headers.items()}
        missing_sec = [h for h in REQUIRED_SECURITY_HEADERS if h not in lower_headers]
        assert not missing_sec, f"Thiếu Security Headers trên Nginx: {missing_sec}"
        infra_checks["health_database"] = health_json["data"]["database"]
        infra_checks["security_headers_count"] = len(REQUIRED_SECURITY_HEADERS)
        infra_checks["server_header"] = lower_headers.get("server", "")

        docs_resp = client.get("/docs")
        expected_docs_status = 404 if expect_docs_disabled else 200
        assert docs_resp.status_code == expected_docs_status, (
            f"Expected /docs HTTP {expected_docs_status}, got {docs_resp.status_code}"
        )
        infra_checks["swagger_docs_status"] = docs_resp.status_code

        # Đăng nhập 3 vai trò 1 lần duy nhất (dưới ngưỡng auth_login_limit burst=5 của Nginx)
        def login(username: str, password: str, platform: str) -> dict[str, str]:
            r = client.post(
                "/api/v1/auth/login",
                json={"username": username, "password": password, "client_platform": platform},
            )
            assert r.status_code == 200, f"Login {username} failed: {r.status_code} {r.text}"
            return {"Authorization": f"Bearer {r.json()['data']['access_token']}"}

        sales_h = login("salesperson", "Sales@123", "WEB")
        admin_h = login("admin", "Admin@123", "WEB")
        tech_h = login("technician", "Tech@123", "ANDROID")

        # ---------------------------------------------------------------------
        # KỊCH BẢN 1: UC01 - Tiếp nhận thiết bị
        # ---------------------------------------------------------------------
        s1 = ScenarioReport(
            stt=1,
            name="UC01 - Tiếp nhận thiết bị",
            expected="Lưu đúng IMEI 1/2, ảnh 4 góc và sinh mã phiếu",
        )
        s1_t0 = time.perf_counter()

        imei_1 = _random_e2e_imei("3598")
        imei_2 = _random_e2e_imei("3599")
        seller_pii = {
            "full_name": "Nguyễn Thị Hồng Nhung ProdE2E",
            "phone_number": "0912999888",
            "cccd_number": "001197005432",
            "address": "102 Thái Thịnh, Đống Đa, Hà Nội",
        }

        _request_timed(
            client,
            s1,
            "Chặn IMEI sai định dạng (< 15 số)",
            "POST",
            "/api/v1/devices/receive",
            (422,),
            headers=sales_h,
            json={"model_id": "mdl-apple-ip14pro-256", "imei_1": "123456", "seller": seller_pii},
        )
        rec_resp = _request_timed(
            client,
            s1,
            "Tiếp nhận BM-01 (USB IMEI 1 kèm CRLF + IMEI 2)",
            "POST",
            "/api/v1/devices/receive",
            (201,),
            headers=sales_h,
            json={
                "model_id": "mdl-apple-ip14pro-256",
                "imei_1": f"{imei_1}\r\n",
                "imei_2": imei_2,
                "serial_number": f"PROD-{imei_1[-6:]}",
                "color": "Deep Purple",
                "accessories_note": "Máy trần + hộp gốc",
                "initial_condition_note": "Khung xước nhẹ, pin cần đo kiểm",
                "specs_json": {"ram": "6GB", "battery_design_mah": 3200},
                "seller": seller_pii,
            },
        )
        rec_data = rec_resp.json()["data"]
        device_id = rec_data["device_id"]
        receipt_code = rec_data["receipt_code"]
        assert rec_data["imei_1"] == imei_1 and rec_data["imei_2"] == imei_2
        assert seller_pii["phone_number"] not in rec_resp.text
        assert seller_pii["cccd_number"] not in rec_resp.text

        _request_timed(
            client,
            s1,
            "Chặn trùng IMEI đang xử lý (BR-01)",
            "POST",
            "/api/v1/devices/receive",
            (409,),
            headers=sales_h,
            json={"model_id": "mdl-apple-ip14pro-256", "imei_1": imei_1, "seller": seller_pii},
        )

        # Upload 3 ảnh đầu -> kiểm tra bị chặn start-inspection (TR-01)
        angle_colors = [
            ("FRONT", (22, 163, 74)),
            ("BACK", (15, 23, 42)),
            ("LEFT_EDGE", (37, 99, 235)),
            ("RIGHT_EDGE", (217, 119, 6)),
        ]
        uploaded_urls: list[str] = []
        for idx, (angle, rgb) in enumerate(angle_colors):
            up_r = _request_timed(
                client,
                s1,
                f"Upload ảnh góc {angle} ({idx + 1}/4)",
                "POST",
                f"/api/v1/devices/{device_id}/images",
                (201,),
                headers=sales_h,
                data={"image_type": angle},
                files={"file": (f"{angle.lower()}.png", _make_png(rgb), "image/png")},
            )
            uploaded_urls.append(up_r.json()["data"]["image"]["image_url"])
            if idx == 2:
                _request_timed(
                    client,
                    s1,
                    "Chặn vào kiểm định khi mới có 3/4 ảnh (TR-01)",
                    "POST",
                    f"/api/v1/devices/{device_id}/start-inspection",
                    (400,),
                    headers=tech_h,
                )

        # Truy xuất ảnh thật qua Nginx /uploads/...
        img_r = _request_timed(
            client,
            s1,
            "Tải ảnh tĩnh qua Nginx /uploads/...",
            "GET",
            uploaded_urls[0],
            (200,),
        )
        assert img_r.content.startswith(b"\x89PNG")

        q_r = _request_timed(
            client,
            s1,
            "Xác nhận máy vào hàng đợi PENDING_INSPECTION",
            "GET",
            "/api/v1/devices",
            (200,),
            headers=tech_h,
            params={"ready_for_inspection_queue": "true", "search": imei_1},
        )
        assert q_r.json()["data"]["total"] == 1
        s1.duration_ms = round((time.perf_counter() - s1_t0) * 1000.0, 2)
        s1.summary = (
            f"Tạo thành công phiếu {receipt_code} (IMEI1={imei_1}, IMEI2={imei_2}), "
            f"chặn trùng BR-01 (409), chặn thiếu 4 ảnh TR-01 (400), tải đủ 4 ảnh PNG qua Nginx "
            f"và masking SĐT/CCCD người bán."
        )
        scenarios.append(s1)

        # ---------------------------------------------------------------------
        # KỊCH BẢN 2: UC02 - Kiểm định trên App (BM-02, AI Chatbot, Idempotent Room)
        # ---------------------------------------------------------------------
        s2 = ScenarioReport(
            stt=2,
            name="UC02 - Kiểm định trên App",
            expected="Đồng bộ 25 hạng mục BM-02, AI Chatbot và lưu nháp Room",
        )
        s2_t0 = time.perf_counter()

        crit_r = _request_timed(
            client,
            s2,
            "Lấy danh mục 25 tiêu chí BM-02",
            "GET",
            "/api/v1/criteria",
            (200,),
            headers=tech_h,
        )
        assert len(crit_r.json()["data"]["items"]) == 25

        start_r = _request_timed(
            client,
            s2,
            "Khóa nhận máy PENDING_INSPECTION -> INSPECTING (TR-02)",
            "POST",
            f"/api/v1/devices/{device_id}/start-inspection",
            (200,),
            headers=tech_h,
        )
        assert start_r.json()["data"]["status"] == "INSPECTING"

        _request_timed(
            client,
            s2,
            "Chặn nhận trùng máy đang INSPECTING (HTTP 409)",
            "POST",
            f"/api/v1/devices/{device_id}/start-inspection",
            (409,),
            headers=tech_h,
        )

        defect_r = _request_timed(
            client,
            s2,
            "Upload ảnh minh chứng lỗi CK08",
            "POST",
            f"/api/v1/devices/{device_id}/images",
            (201,),
            headers=tech_h,
            data={"image_type": "INSPECTION_DEFECT"},
            files={"file": ("defect_ck08.png", _make_png((220, 38, 38)), "image/png")},
        )
        defect_url = defect_r.json()["data"]["image"]["image_url"]

        # Gọi AI Chatbot thực tế (hoạt động live LLM hoặc Fallback DB < 5s, 0 mã bịa)
        ai_r = _request_timed(
            client,
            s2,
            "Gọi Trợ lý AI POST /api/v1/ai/diagnose (< 5s / Fallback DB)",
            "POST",
            "/api/v1/ai/diagnose",
            (200,),
            headers=tech_h,
            json={
                "device_id": device_id,
                "symptom": "Pin chai chỉ còn 78%, cần tra pin iPhone 14 Pro tương thích trong kho",
                "focus_criteria_id": "CK08",
                "preferred_category": "PIN",
                "failed_criteria": [
                    {"criteria_id": "CK08", "result_status": "FAIL_REPLACE", "note": "Pin chai 78%"}
                ],
            },
        )
        ai_data = ai_r.json()["data"]
        assert ai_data["unverified_codes_stripped"] == []
        assert len(ai_data["suggested_parts"]) >= 1
        ai_mode = (
            "Fallback DB kho"
            if ai_data["is_fallback"]
            else f"LLM ({ai_data['provider']}/{ai_data['model']})"
        )

        # Đọc kho linh kiện thủ công (chọn Pin iPhone 14 Pro)
        parts_r = _request_timed(
            client,
            s2,
            "Tra cứu linh kiện tương thích từ kho (độc lập AI)",
            "GET",
            "/api/v1/parts",
            (200,),
            headers=tech_h,
            params={"model_id": "mdl-apple-ip14pro-256", "category": "PIN"},
        )
        bat_part = next(
            p for p in parts_r.json()["data"]["items"] if p["part_id"] == "part-bat-ip14p-01"
        )
        initial_bat_stock = int(bat_part["stock_quantity"])
        if initial_bat_stock < 1:
            # Bổ sung tồn kho an toàn nếu đã cạn sau nhiều lần chạy test
            client.patch(
                "/api/v1/parts/part-bat-ip14p-01",
                headers=admin_h,
                json={"stock_delta": 5},
            )
            initial_bat_stock += 5

        _request_timed(
            client,
            s2,
            "Chặn nộp phiếu thiếu tiêu chí (24/25 -> 422)",
            "POST",
            "/api/v1/inspections",
            (400, 422),
            headers=tech_h,
            json={"device_id": device_id, "details": _build_25_details()[:24]},
        )

        offline_id = f"room-prod-e2e-{uuid4().hex[:12]}"
        submit_body = {
            "device_id": device_id,
            "client_offline_id": offline_id,
            "details": _build_25_details(
                {
                    "CK01": {
                        "result_status": "DEGRADED",
                        "deducted_points": 4,
                        "note": "Trầy xước nhẹ khung viền",
                    },
                    "CK08": {
                        "result_status": "FAIL_REPLACE",
                        "deducted_points": 8,
                        "suggested_part_id": "part-bat-ip14p-01",
                        "note": "Dung lượng pin còn 78%, cần thay pin chính hãng",
                        "evidence_image_url": defect_url,
                    },
                }
            ),
        }
        sub_r = _request_timed(
            client,
            s2,
            "Nộp đủ 25/25 hạng mục BM-02 kèm suggested_part_id & client_offline_id",
            "POST",
            "/api/v1/inspections",
            (201,),
            headers=tech_h,
            json=submit_body,
        )
        sub_data = sub_r.json()["data"]
        record_id = sub_data["record_id"]
        assert sub_data["overall_score"] == 88 and sub_data["overall_grade"] == "B"

        rep_r = _request_timed(
            client,
            s2,
            "Đồng bộ lặp cùng client_offline_id (Idempotent Room DB, TR-03)",
            "POST",
            "/api/v1/inspections",
            (200, 201),
            headers=tech_h,
            json=submit_body,
        )
        assert rep_r.json()["data"]["record_id"] == record_id
        assert rep_r.json()["data"]["is_idempotent_replay"] is True

        s2.duration_ms = round((time.perf_counter() - s2_t0) * 1000.0, 2)
        s2.summary = (
            f"Nhận máy INSPECTING (chặn trùng 409), gọi AI ({ai_mode}, "
            f"{ai_data['latency_ms']}ms, 0 mã bịa), nộp đủ 25/25 BM-02 đạt 88đ/Hạng B và "
            f"đồng bộ lặp client_offline_id không nhân bản phiếu."
        )
        scenarios.append(s2)

        # ---------------------------------------------------------------------
        # KỊCH BẢN 3: UC03 - Định giá, Duyệt xuất kho nguyên tử & Khóa bất biến
        # ---------------------------------------------------------------------
        s3 = ScenarioReport(
            stt=3,
            name="UC03 - Định giá & Duyệt xuất kho",
            expected="Tự động tính điểm/giá, trừ kho nguyên tử và khóa phiếu",
        )
        s3_t0 = time.perf_counter()

        g2_r = _request_timed(
            client,
            s3,
            "Cổng 2: Seller đồng ý giá thu mua -> WAITING_APPROVAL",
            "PATCH",
            f"/api/v1/inspections/{record_id}/seller-decision",
            (200,),
            headers=sales_h,
            json={"seller_agreed": True, "note": "Người bán đồng ý mức giá đề xuất"},
        )
        assert g2_r.json()["data"]["device_status"] == "WAITING_APPROVAL"

        # Kiểm chứng rollback BR-05 với linh kiện hết hàng (stock = 0)
        zero_parts = client.get(
            "/api/v1/parts", headers=admin_h, params={"out_of_stock_only": "true"}
        ).json()["data"]["items"]
        assert len(zero_parts) >= 1
        _request_timed(
            client,
            s3,
            "BR-05: Chặn xuất kho linh kiện hết hàng (stock=0 -> Rollback 409)",
            "POST",
            f"/api/v1/inspections/{record_id}/approve-parts",
            (409,),
            headers=admin_h,
            json={
                "items": [
                    {"criteria_id": "CK08", "part_id": zero_parts[0]["part_id"], "quantity": 1}
                ]
            },
        )

        g3_r = _request_timed(
            client,
            s3,
            "Cổng 3: Duyệt xuất kho nguyên tử Pin -> REFURBISHING (BR-05)",
            "POST",
            f"/api/v1/inspections/{record_id}/approve-parts",
            (200,),
            headers=admin_h,
            json={"note": "Duyệt xuất kho pin iPhone 14 Pro nguyên tử"},
        )
        g3_data = g3_r.json()["data"]
        assert g3_data["device_status"] == "REFURBISHING"
        assert g3_data["items"][0]["remaining_stock"] == initial_bat_stock - 1

        _request_timed(
            client,
            s3,
            "TR-05: Chặn Admin khóa sớm khi KTV chưa hoàn tất thay linh kiện (409)",
            "POST",
            f"/api/v1/inspections/{record_id}/lock",
            (409,),
            headers=admin_h,
            json={"final_retail_price": "17490000.00"},
        )

        ref_r = _request_timed(
            client,
            s3,
            "TR-05: Technician xác nhận hoàn tất thay pin (88 -> 96đ, giữ Hạng B)",
            "POST",
            f"/api/v1/inspections/{record_id}/complete-refurbish",
            (200,),
            headers=tech_h,
            json={"note": "Đã thay pin mới chính hãng và kiểm tra dòng sạc ổn định"},
        )
        ref_data = ref_r.json()["data"]
        assert ref_data["overall_score"] == 96 and ref_data["overall_grade"] == "B"
        assert ref_data["items"][0]["unit_cost_snapshot"] is None

        _request_timed(
            client,
            s3,
            "RBAC: Chặn Technician gọi /lock (HTTP 403)",
            "POST",
            f"/api/v1/inspections/{record_id}/lock",
            (403,),
            headers=tech_h,
            json={"final_retail_price": "17490000.00"},
        )

        lock_r = _request_timed(
            client,
            s3,
            "Admin chốt giá 17.490.000đ & Khóa bất biến -> LOCKED + QR 64 hex",
            "POST",
            f"/api/v1/inspections/{record_id}/lock",
            (200,),
            headers=admin_h,
            json={"final_retail_price": "17490000.00", "note": "Khóa bất biến E2E Production"},
        )
        lock_data = lock_r.json()["data"]
        qr_code = lock_data["qr_code"]
        assert lock_data["device_status"] == "LOCKED"
        assert QR_HEX_64_RE.fullmatch(qr_code)

        _request_timed(
            client,
            s3,
            "BR-04: Chặn khóa/sửa lại phiếu đã khóa ở tầng API (409)",
            "POST",
            f"/api/v1/inspections/{record_id}/lock",
            (409,),
            headers=admin_h,
            json={"final_retail_price": "17990000.00"},
        )

        s3.duration_ms = round((time.perf_counter() - s3_t0) * 1000.0, 2)
        s3.summary = (
            f"Cổng 2->WAITING_APPROVAL, rollback thiếu tồn BR-05 (409), Cổng 3 trừ kho nguyên tử "
            f"({initial_bat_stock}->{initial_bat_stock - 1}), KTV complete-refurbish nâng điểm "
            f"88->96đ (giữ Hạng B), Admin khóa LOCKED sinh QR 64 hex."
        )
        scenarios.append(s3)

        # ---------------------------------------------------------------------
        # KỊCH BẢN 4: UC04 - Cấp QR & Xuất bán lẻ
        # ---------------------------------------------------------------------
        s4 = ScenarioReport(
            stt=4,
            name="UC04 - Cấp QR & Xuất bán lẻ",
            expected="Sinh token QR ngẫu nhiên, in tem và lập hóa đơn bán",
        )
        s4_t0 = time.perf_counter()

        qr_r1 = _request_timed(
            client,
            s4,
            "GET /qr-label lần 1 (chỉ đọc, giữ nguyên LOCKED)",
            "GET",
            f"/api/v1/devices/{device_id}/qr-label",
            (200,),
            headers=sales_h,
        )
        qr_r2 = _request_timed(
            client,
            s4,
            "GET /qr-label lần 2 (xác nhận token bất biến & ảnh PNG hợp lệ)",
            "GET",
            f"/api/v1/devices/{device_id}/qr-label",
            (200,),
            headers=sales_h,
        )
        assert qr_r1.json()["data"]["status"] == "LOCKED"
        assert qr_r1.json()["data"]["qr_code"] == qr_code == qr_r2.json()["data"]["qr_code"]
        assert base64.b64decode(qr_r1.json()["data"]["qr_image_base64"]).startswith(b"\x89PNG")

        buyer_pii = {
            "full_name": "Phạm Quốc Bảo ProdE2E",
            "phone_number": "0977555444",
            "cccd_number": "001201008765",
            "address": "18 Duy Tân, Cầu Giấy, Hà Nội",
        }

        _request_timed(
            client,
            s4,
            "BR-02: Chặn lập hóa đơn khi máy chưa mark-ready (LOCKED -> 409)",
            "POST",
            "/api/v1/sales/invoices",
            (409,),
            headers=sales_h,
            json={"device_id": device_id, "payment_method": "BANK_TRANSFER", "buyer": buyer_pii},
        )

        mr_r = _request_timed(
            client,
            s4,
            "TR-06: Xác nhận dán tem QR -> READY_FOR_SALE",
            "POST",
            f"/api/v1/devices/{device_id}/mark-ready",
            (200,),
            headers=sales_h,
            json={"note": "Đã dán tem QR mặt lưng và kiểm tra quét"},
        )
        assert mr_r.json()["data"]["status"] == "READY_FOR_SALE"

        inv_r = _request_timed(
            client,
            s4,
            "Lập hóa đơn bán lẻ -> SOLD & kích hoạt BH 6 tháng (Hạng B, TR-07)",
            "POST",
            "/api/v1/sales/invoices",
            (201,),
            headers=sales_h,
            json={"device_id": device_id, "payment_method": "BANK_TRANSFER", "buyer": buyer_pii},
        )
        inv_data = inv_r.json()["data"]
        assert inv_data["device_status"] == "SOLD"
        assert inv_data["warranty_months"] == 6
        assert Decimal(str(inv_data["sale_price"])) == Decimal("17490000.00")
        assert buyer_pii["phone_number"] not in inv_r.text

        s4.duration_ms = round((time.perf_counter() - s4_t0) * 1000.0, 2)
        s4.summary = (
            "GET /qr-label chỉ đọc xuất PNG thật giữ nguyên token, mark-ready->READY_FOR_SALE, "
            f"lập hóa đơn {inv_data['invoice_code']} (17.490.000đ) chuyển SOLD, BH 6 tháng."
        )
        scenarios.append(s4)

        # ---------------------------------------------------------------------
        # KỊCH BẢN 5: UC05 - Bảo hành điện tử
        # ---------------------------------------------------------------------
        s5 = ScenarioReport(
            stt=5,
            name="UC05 - Bảo hành điện tử",
            expected="Kích hoạt bảo hành theo IMEI/QR và cập nhật tiến độ xử lý",
        )
        s5_t0 = time.perf_counter()

        lu_imei = _request_timed(
            client,
            s5,
            "Tra cứu bảo hành theo IMEI",
            "GET",
            "/api/v1/warranties/lookup",
            (200,),
            headers=sales_h,
            params={"query": imei_1},
        )
        lu_qr = _request_timed(
            client,
            s5,
            "Tra cứu bảo hành theo mã QR",
            "GET",
            "/api/v1/warranties/lookup",
            (200,),
            headers=sales_h,
            params={"query": qr_code},
        )
        assert lu_imei.json()["data"]["warranty_status"] == "ACTIVE"
        assert lu_qr.json()["data"]["can_create_ticket"] is True

        tk_r = _request_timed(
            client,
            s5,
            "Lập phiếu bảo hành -> RECEIVED & máy IN_WARRANTY",
            "POST",
            "/api/v1/warranties/tickets",
            (201,),
            headers=sales_h,
            json={
                "device_id": device_id,
                "issue_description": "Loa thoại rè khi bật tối đa, ngoại quan nguyên vẹn",
            },
        )
        tk_data = tk_r.json()["data"]
        ticket_id = tk_data["ticket_id"]
        assert tk_data["device_status"] == "IN_WARRANTY"

        _request_timed(
            client,
            s5,
            "TR-08: Chặn mở trùng phiếu bảo hành đang mở (409)",
            "POST",
            "/api/v1/warranties/tickets",
            (409,),
            headers=sales_h,
            json={
                "device_id": device_id,
                "issue_description": (
                    "Mở phiếu bảo hành trùng để kiểm chứng idx_warranty_open_unique"
                ),
            },
        )

        _request_timed(
            client,
            s5,
            "Guardrail: Chặn chuyển REPAIRING khi chưa có kỹ thuật viên (409)",
            "PATCH",
            f"/api/v1/warranties/tickets/{ticket_id}/status",
            (409,),
            headers=sales_h,
            json={"ticket_status": "REPAIRING"},
        )

        _request_timed(
            client,
            s5,
            "Technician tự nhận xử lý -> DIAGNOSING",
            "PATCH",
            f"/api/v1/warranties/tickets/{ticket_id}/status",
            (200,),
            headers=tech_h,
            json={
                "ticket_status": "DIAGNOSING",
                "resolution_note": "Tiếp nhận kiểm tra loa thoại tại bàn bảo hành",
            },
        )
        _request_timed(
            client,
            s5,
            "Cập nhật tiến độ -> REPAIRING",
            "PATCH",
            f"/api/v1/warranties/tickets/{ticket_id}/status",
            (200,),
            headers=tech_h,
            json={
                "ticket_status": "REPAIRING",
                "resolution_note": "Vệ sinh và thay thế mô-đun loa thoại bảo hành",
            },
        )
        done_r = _request_timed(
            client,
            s5,
            "Hoàn tất bảo hành -> COMPLETED & trả máy về SOLD",
            "PATCH",
            f"/api/v1/warranties/tickets/{ticket_id}/status",
            (200,),
            headers=tech_h,
            json={
                "ticket_status": "COMPLETED",
                "resolution_note": (
                    "Đã khắc phục hoàn toàn lỗi loa thoại miễn phí, kiểm thử đạt chuẩn"
                ),
            },
        )
        assert done_r.json()["data"]["device_status"] == "SOLD"

        s5.duration_ms = round((time.perf_counter() - s5_t0) * 1000.0, 2)
        s5.summary = (
            f"Tra cứu IMEI/QR ACTIVE, lập phiếu {tk_data['ticket_code']} (chặn trùng 409 & chặn "
            "REPAIRING thiếu KTV 409), KTV xử lý tuần tự RECEIVED->DIAGNOSING->REPAIRING->"
            "COMPLETED và trả máy về SOLD."
        )
        scenarios.append(s5)

        # ---------------------------------------------------------------------
        # KỊCH BẢN 6: Tra cứu vòng đời công khai qua QR (0 PII, BR-06)
        # ---------------------------------------------------------------------
        s6 = ScenarioReport(
            stt=6,
            name="Tra cứu vòng đời công khai qua QR",
            expected="Hiển thị lịch sử tân trang, ẩn toàn bộ PII người bán",
        )
        s6_t0 = time.perf_counter()

        spa_r = _request_timed(
            client,
            s6,
            "Mở trang SPA công khai /trace/{qr_code} qua Nginx HTTPS",
            "GET",
            f"/trace/{qr_code}",
            (200,),
        )
        assert "<!doctype html>" in spa_r.text.lower() or '<div id="root"' in spa_r.text.lower()

        pub_r = _request_timed(
            client,
            s6,
            "Gọi API công khai GET /api/v1/public/trace/{qr_code} (không JWT)",
            "GET",
            f"/api/v1/public/trace/{qr_code}",
            (200,),
        )
        pub_json = pub_r.json()
        pub_data = pub_json["data"]
        assert pub_data["inspection_summary"]["overall_score"] == 96
        assert pub_data["inspection_summary"]["overall_grade"] == "B"
        assert pub_data["inspection_summary"]["battery_status"] == "REPLACED_NEW"
        assert len(pub_data["replacement_history"]) == 1
        assert pub_data["electronic_warranty"]["repair_count"] == 1
        assert len(pub_data["inspection_details"]) == 25
        assert len(pub_data["device_images"]) == 4

        leaked_keys = _collect_all_keys(pub_json) & FORBIDDEN_PUBLIC_PII_KEYS
        assert not leaked_keys, f"Rò rỉ khóa PII: {leaked_keys}"
        pub_dump = json.dumps(pub_json, ensure_ascii=False)
        for val in (
            seller_pii["full_name"],
            seller_pii["phone_number"],
            seller_pii["cccd_number"],
            seller_pii["address"],
            buyer_pii["full_name"],
            buyer_pii["phone_number"],
            buyer_pii["cccd_number"],
            buyer_pii["address"],
            imei_1,
            imei_2,
        ):
            assert val not in pub_dump, f"Rò rỉ giá trị PII '{val}'"

        _request_timed(
            client,
            s6,
            "Token QR giả trả HTTP 404 theo JSON Envelope",
            "GET",
            "/api/v1/public/trace/ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff",
            (404,),
        )

        # Kiểm chứng thêm Dashboard KPI & BR-01 thu mua lại máy cũ đã bán
        _request_timed(
            client,
            s6,
            "BR-01: Thu mua lại máy cũ sau khi SOLD (Partial Unique Index)",
            "POST",
            "/api/v1/devices/receive",
            (201,),
            headers=sales_h,
            json={
                "model_id": "mdl-apple-ip14pro-256",
                "imei_1": imei_1,
                "color": "Deep Purple",
                "initial_condition_note": "Kiểm chứng thu mua lại vòng đời thứ 2 trên Production",
                "seller": buyer_pii,
            },
        )
        dash_r = _request_timed(
            client,
            s6,
            "Kiểm chứng Dashboard KPI trên tập dữ liệu Production",
            "GET",
            "/api/v1/dashboard/stats",
            (200,),
            headers=admin_h,
        )
        assert dash_r.json()["data"]["kpi"]["total_devices"] >= 100

        s6.duration_ms = round((time.perf_counter() - s6_t0) * 1000.0, 2)
        s6.summary = (
            "SPA /trace/:qrCode & API public trace trả HTTP 200 (không JWT), hiển thị đủ "
            "96đ/Hạng B, pin REPLACED_NEW, 1 lịch sử thay, 1 lịch sử BH, 25 tiêu chí, 4 ảnh; "
            "quét đệ quy 0 khóa & 0 giá trị PII rò rỉ; token giả 404; thu mua lại IMEI đã SOLD."
        )
        scenarios.append(s6)

    db_verification: dict[str, Any] = {}
    if verify_db_triggers:
        db_verification = _verify_prod_db_counts_and_triggers(
            db_container=db_container,
            db_user=db_user,
            db_name=db_name,
            locked_record_id=record_id,
        )

    total_ms = round((time.perf_counter() - suite_t0) * 1000.0, 2)
    return {
        "executed_at_utc": started_utc,
        "base_url": base_url,
        "total_duration_ms": total_ms,
        "all_passed": all(s.status == "PASS" for s in scenarios),
        "passed_count": sum(1 for s in scenarios if s.status == "PASS"),
        "total_scenarios": len(scenarios),
        "infra_checks": infra_checks,
        "db_verification": db_verification,
        "scenarios": [asdict(s) for s in scenarios],
    }


def _render_markdown_report(result: dict[str, Any]) -> str:
    env_line = (
        "- **Môi trường thực thi:** Docker Compose Production (`docker-compose.prod.yml` — "
        "`Nginx 1.27 HTTPS/HTTP2` -> `FastAPI Uvicorn 2 workers` -> `PostgreSQL 15`), "
        f"đầu vào `{result['base_url']}`"
    )
    summary_line = (
        f"- **Tổng kết:** **`{result['passed_count']}/{result['total_scenarios']}` "
        f"kịch bản Bảng 4.1 `PASS`** (tổng thời gian chạy `{result['total_duration_ms']} ms`)"
    )
    table_header = (
        "| STT | Tên Use Case kiểm thử | Kết quả mong đợi | "
        "Kết quả kiểm thử thực tế | Thời gian | Trạng thái |"
    )
    lines: list[str] = [
        "# Báo cáo Nghiệm thu Kiểm thử E2E — Bảng 4.1 (`BE-035` / `RDL-10-US-003-TC-01`)",
        "",
        f"- **Thời điểm thực thi (UTC):** `{result['executed_at_utc']}`",
        env_line,
        summary_line,
        "",
        "## 1. Bảng 4.1 — Kết quả Kiểm thử Chức năng End-to-End (PI 4.2)",
        "",
        table_header,
        "|---:|---|---|---|---:|:---:|",
    ]
    for s in result["scenarios"]:
        row = (
            f"| {s['stt']} | **{s['name']}** | {s['expected']} | "
            f"{s['summary']} | `{s['duration_ms']} ms` | **{s['status']}** |"
        )
        lines.append(row)

    infra = result.get("infra_checks", {})
    http_origin = infra.get("http_url", "http://localhost/")
    redir_to = infra.get("http_to_https_301", "")
    health_db = infra.get("health_database", "")
    sec_cnt = infra.get("security_headers_count", 0)
    srv_hdr = infra.get("server_header", "")
    lines.extend(
        [
            "",
            "## 2. Xác minh Hạ tầng Production & Quy mô Tập dữ liệu PI 4.2",
            "",
            f"- **Chuyển hướng HTTPS (`301`):** `{http_origin}` -> `{redir_to}`",
            f"- **Health Check DB:** `/api/v1/health?check_db=true` -> `database = {health_db}`",
            (
                f"- **Security Headers & Ẩn phiên bản Nginx:** đủ `{sec_cnt}/6` headers "
                "(HSTS, CSP, XFO, nosniff, Referrer-Policy, Permissions-Policy), "
                f"`Server: {srv_hdr}`"
            ),
            f"- **Swagger UI `/docs` qua HTTPS:** HTTP `{infra.get('swagger_docs_status', '')}`",
        ]
    )

    db_ver = result.get("db_verification") or {}
    if db_ver.get("counts"):
        c = db_ver["counts"]
        counts_line = (
            "- **Quy mô dữ liệu thực tế trong PostgreSQL Production (`PI 4.2`):** "
            f"`{c['devices']}` thiết bị (`>=100`), "
            f"`{c['inspection_records']}` phiếu kiểm định (`>=200`), "
            f"`{c['spare_parts']}` linh kiện (`>=50`), "
            f"`{c['sales_invoices']}` hóa đơn bán lẻ, "
            f"`{c['warranty_tickets']}` phiếu bảo hành (`>=50`), "
            f"`{c['audit_logs']}` nhật ký đối soát."
        )
        lines.append(counts_line)
    if db_ver.get("triggers_blocked"):
        lines.extend(
            [
                "",
                "### Xác minh 3 PostgreSQL Triggers khóa bất biến (`BR-04`) trên Production DB",
                "",
                "| Bảng mục tiêu | Thao tác thử vi phạm | Kết quả PostgreSQL Trigger |",
                "|---|---|---|",
            ]
        )
        for tbl, err in db_ver["triggers_blocked"].items():
            safe_err = err.replace("|", "\\|")
            trig_row = (
                f"| `{tbl}` | `UPDATE` / `DELETE` sau khi `is_locked = true` "
                f"| Đã chặn: `{safe_err}` |"
            )
            lines.append(trig_row)

    lines.extend(
        [
            "",
            "## 3. Chi tiết từng bước kiểm chứng API & Thời gian phản hồi",
            "",
            "| Kịch bản | Bước kiểm chứng | Endpoint | HTTP (Kỳ vọng / Thực tế) | Thời gian |",
            "|---|---|---|---:|---:|",
        ]
    )
    for s in result["scenarios"]:
        for step in s["steps"]:
            step_row = (
                f"| STT {s['stt']} | {step['name']} | `{step['method']} {step['path']}` | "
                f"`{step['expected_status']}` / `{step['actual_status']}` | "
                f"`{step['duration_ms']} ms` |"
            )
            lines.append(step_row)

    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Chạy kiểm thử E2E 6 kịch bản Bảng 4.1 trực tiếp trên Docker Production Stack."
    )
    parser.add_argument(
        "--base-url", default="https://localhost", help="HTTPS URL của Nginx Production"
    )
    parser.add_argument(
        "--http-url", default="http://localhost", help="HTTP URL kiểm tra redirect 301"
    )
    parser.add_argument(
        "--output-dir", default="docs/evidence/week9", help="Thư mục lưu báo cáo minh chứng"
    )
    parser.add_argument(
        "--verify-tls",
        action="store_true",
        help="Xác minh chứng chỉ TLS qua Root CA hệ thống (bật khi test HTTPS Let's Encrypt thật)",
    )
    parser.add_argument(
        "--expect-docs-disabled",
        action="store_true",
        help="Yêu cầu /docs trả HTTP 404 (khi ENABLE_API_DOCS=false trên Production)",
    )
    parser.add_argument(
        "--verify-db-triggers",
        action="store_true",
        help="Xác minh thêm số liệu PI 4.2 & 3 Trigger BR-04 trực tiếp trong container PostgreSQL",
    )
    parser.add_argument("--db-container", default="refurbished_prod_postgres")
    parser.add_argument("--db-user", default="rdl_admin")
    parser.add_argument("--db-name", default="device_lifecycle_db")
    args = parser.parse_args()

    result = run_e2e_suite(
        base_url=args.base_url,
        http_url=args.http_url,
        verify_tls=args.verify_tls,
        expect_docs_disabled=args.expect_docs_disabled,
        verify_db_triggers=args.verify_db_triggers,
        db_container=args.db_container,
        db_user=args.db_user,
        db_name=args.db_name,
    )

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "e2e_table_4_1_results.json"
    md_path = out_dir / "e2e_table_4_1_report.md"

    json_path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    md_path.write_text(_render_markdown_report(result), encoding="utf-8")

    passed = result["passed_count"]
    total = result["total_scenarios"]
    elapsed = result["total_duration_ms"]
    print(f"E2E Table 4.1 Production Suite: {passed}/{total} PASS ({elapsed} ms)")
    print(f"JSON evidence : {json_path}")
    print(f"Markdown report: {md_path}")
    return 0 if result["all_passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
