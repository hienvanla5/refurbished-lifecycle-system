"""Kịch bản kiểm thử tải Locust 50 người dùng đồng thời (BE-036 / NFR-01 / Mục 4.3.3).

Tiêu chí nghiệm thu (Báo cáo ĐATN NFR-01 & RDL-10-US-003-TC-01):
- Chạy với 50 người dùng đồng thời (`-u 50 -r 10`) trên tập dữ liệu thử nghiệm quy mô PI 4.2
  (`>= 100` thiết bị, `>= 200` phiếu kiểm định, `>= 50` linh kiện, `>= 50` bảo hành).
- Thời gian phản hồi RESTful API tổng hợp đạt `p95 < 200 ms`, tỷ lệ lỗi `0%`.

Cách chạy mẫu:
    backend/venv/Scripts/locust.exe -f backend/scripts/locustfile.py \\
      --host http://127.0.0.1:8000 --headless -u 50 -r 10 -t 45s \\
      --csv docs/evidence/week9/locust --html docs/evidence/week9/locust_report.html
"""

from __future__ import annotations

import logging
import os
import random
from dataclasses import dataclass, field

import httpx
from locust import FastHttpUser, between, events, task
from locust.env import Environment

logger = logging.getLogger("be036.locust")

NFR01_P95_THRESHOLD_MS = float(os.getenv("LOCUST_P95_THRESHOLD_MS", "200"))
NFR01_MAX_FAIL_RATIO = float(os.getenv("LOCUST_MAX_FAIL_RATIO", "0.0"))


@dataclass
class WorkloadPool:
    """Bể dữ liệu thật (JWT + ID mẫu từ PI 4.2) dùng chung cho 50 virtual users."""

    admin_token: str = ""
    sales_token: str = ""
    tech_token: str = ""
    qr_codes: list[str] = field(default_factory=list)
    device_ids: list[str] = field(default_factory=list)
    imeis: list[str] = field(default_factory=list)
    model_ids: list[str] = field(default_factory=list)
    inspection_ids: list[str] = field(default_factory=list)
    initialized: bool = False


POOL = WorkloadPool()


def _login_once(
    client: httpx.Client,
    *,
    username: str,
    password: str,
    client_platform: str,
) -> str:
    resp = client.post(
        "/api/v1/auth/login",
        json={
            "username": username,
            "password": password,
            "client_platform": client_platform,
        },
    )
    resp.raise_for_status()
    return str(resp.json()["data"]["access_token"])


def bootstrap_workload_pool(host: str) -> WorkloadPool:
    """Đăng nhập 1 lần cho 3 vai trò và nạp ID thật từ tập dữ liệu PI 4.2."""
    verify_ssl = os.getenv("LOCUST_VERIFY_SSL", "false").lower() == "true"
    with httpx.Client(base_url=host.rstrip("/"), verify=verify_ssl, timeout=20.0) as client:
        admin_token = _login_once(
            client,
            username=os.getenv("LOCUST_ADMIN_USER", "admin"),
            password=os.getenv("LOCUST_ADMIN_PASS", "Admin@123"),
            client_platform="WEB",
        )
        sales_token = _login_once(
            client,
            username=os.getenv("LOCUST_SALES_USER", "salesperson"),
            password=os.getenv("LOCUST_SALES_PASS", "Sales@123"),
            client_platform="WEB",
        )
        tech_token = _login_once(
            client,
            username=os.getenv("LOCUST_TECH_USER", "technician"),
            password=os.getenv("LOCUST_TECH_PASS", "Tech@123"),
            client_platform="ANDROID",
        )

        admin_headers = {"Authorization": f"Bearer {admin_token}"}
        models_resp = client.get("/api/v1/device-models", headers=admin_headers)
        models_resp.raise_for_status()
        model_ids = [item["model_id"] for item in models_resp.json()["data"]["items"]]

        # Nạp danh sách thiết bị (tối đa 100 máy) để chọn ngẫu nhiên device_id & IMEI
        devices_resp = client.get(
            "/api/v1/devices",
            headers=admin_headers,
            params={"page": 1, "page_size": 100},
        )
        devices_resp.raise_for_status()
        device_items = devices_resp.json()["data"]["items"]
        device_ids = [item["device_id"] for item in device_items]
        imeis = [item["imei_1"] for item in device_items if item.get("imei_1")]

        # Nạp danh sách QR thật & phiếu kiểm định từ hóa đơn bán lẻ + thiết bị đã khóa
        qr_codes: list[str] = []
        inspection_ids: list[str] = []

        invoices_resp = client.get(
            "/api/v1/sales/invoices",
            headers=admin_headers,
            params={"page": 1, "page_size": 50},
        )
        invoices_resp.raise_for_status()
        for inv in invoices_resp.json()["data"]["items"]:
            if inv.get("qr_code"):
                qr_codes.append(str(inv["qr_code"]))

        # Lấy thêm record_id & qr_code từ chi tiết 20 máy mẫu đầu tiên
        for dev_id in device_ids[:20]:
            detail_resp = client.get(f"/api/v1/devices/{dev_id}", headers=admin_headers)
            if detail_resp.status_code != 200:
                continue
            detail_data = detail_resp.json()["data"]
            if detail_data.get("qr_code") and detail_data["qr_code"] not in qr_codes:
                qr_codes.append(str(detail_data["qr_code"]))
            latest_insp = detail_data.get("latest_inspection")
            if latest_insp and latest_insp.get("record_id"):
                inspection_ids.append(str(latest_insp["record_id"]))

    if not device_ids or not qr_codes or not model_ids:
        raise RuntimeError(
            "CSDL chưa đủ dữ liệu mẫu PI 4.2 (cần chạy `make db-seed-full` trước khi chạy Locust)."
        )

    POOL.admin_token = admin_token
    POOL.sales_token = sales_token
    POOL.tech_token = tech_token
    POOL.qr_codes = qr_codes
    POOL.device_ids = device_ids
    POOL.imeis = imeis
    POOL.model_ids = model_ids
    POOL.inspection_ids = inspection_ids
    POOL.initialized = True
    logger.info(
        "Đã nạp tập dữ liệu tải PI 4.2: %d devices, %d qr_codes, %d models, %d inspections",
        len(device_ids),
        len(qr_codes),
        len(model_ids),
        len(inspection_ids),
    )
    return POOL


@events.test_start.add_listener
def on_test_start(environment: Environment, **_kwargs: object) -> None:
    if not environment.host:
        logger.error("Thiếu tham số --host (vd: --host http://127.0.0.1:8000)")
        environment.process_exit_code = 1
        if environment.runner is not None:
            environment.runner.quit()
        return
    try:
        bootstrap_workload_pool(environment.host)
    except httpx.HTTPError as exc:
        logger.error(
            "Không kết nối được tới Backend API tại %s (%s). "
            "Hãy chạy 'make up' hoặc bật uvicorn cổng 8000 trước khi chạy 'make loadtest'.",
            environment.host,
            exc,
        )
        environment.process_exit_code = 1
        if environment.runner is not None:
            environment.runner.quit()
    except Exception as exc:
        logger.error("Không thể khởi tạo tập dữ liệu tải PI 4.2: %s", exc)
        environment.process_exit_code = 1
        if environment.runner is not None:
            environment.runner.quit()


@events.quitting.add_listener
def on_quitting(environment: Environment, **_kwargs: object) -> None:
    """Tự động nghiệm thu ngưỡng NFR-01: p95 < 200ms và fail_ratio <= 0%."""
    if not POOL.initialized:
        environment.process_exit_code = 1
        return
    stats = environment.stats.total
    if stats.num_requests == 0:
        environment.process_exit_code = 1
        return
    p95_ms = float(stats.get_response_time_percentile(0.95) or 0.0)
    fail_ratio = float(stats.fail_ratio)
    logger.info(
        "Tổng kết NFR-01: requests=%d, rps=%.2f, avg=%.1fms, p95=%.1fms (ngưỡng < %.1fms), "
        "fail_ratio=%.4f",
        stats.num_requests,
        stats.total_rps,
        stats.avg_response_time,
        p95_ms,
        NFR01_P95_THRESHOLD_MS,
        fail_ratio,
    )
    if fail_ratio > NFR01_MAX_FAIL_RATIO:
        logger.error("KHÔNG ĐẠT NFR-01: tỷ lệ lỗi %.4f > %.4f", fail_ratio, NFR01_MAX_FAIL_RATIO)
        environment.process_exit_code = 1
    elif p95_ms >= NFR01_P95_THRESHOLD_MS:
        logger.error(
            "KHÔNG ĐẠT NFR-01: p95 tổng hợp %.2f ms >= %.2f ms",
            p95_ms,
            NFR01_P95_THRESHOLD_MS,
        )
        environment.process_exit_code = 1


class BaseApiLoadUser(FastHttpUser):
    """Lớp nền chung: thiết lập TLS self-signed an toàn cho local & nghĩ giữa thao tác."""

    abstract = True
    insecure = True
    wait_time = between(0.15, 0.45)

    def on_start(self) -> None:
        if not POOL.initialized:
            self.stop(force=True)


class PublicQrCustomerUser(BaseApiLoadUser):
    """Khách hàng vãng lai quét tem QR công khai (không JWT — trọng số cao nhất)."""

    weight = 4

    @task(8)
    def trace_public_qr_passport(self) -> None:
        qr_code = random.choice(POOL.qr_codes)
        with self.client.get(
            f"/api/v1/public/trace/{qr_code}",
            name="GET /api/v1/public/trace/{qr_code}",
            catch_response=True,
        ) as resp:
            if resp.status_code != 200:
                resp.failure(f"HTTP {resp.status_code}")

    @task(1)
    def health_check(self) -> None:
        with self.client.get(
            "/api/v1/health",
            name="GET /api/v1/health",
            catch_response=True,
        ) as resp:
            if resp.status_code != 200:
                resp.failure(f"HTTP {resp.status_code}")


class SalespersonWebUser(BaseApiLoadUser):
    """Nhân viên bán hàng thao tác tra cứu thiết bị, bảo hành và lịch sử IMEI."""

    weight = 3

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {POOL.sales_token}"}

    @task(4)
    def list_devices_paginated(self) -> None:
        status_choice = random.choice(
            ["PENDING_INSPECTION", "WAITING_APPROVAL", "READY_FOR_SALE", "SOLD"]
        )
        self.client.get(
            f"/api/v1/devices?status={status_choice}&page=1&page_size=20",
            headers=self._headers(),
            name="GET /api/v1/devices?status=...",
        )

    @task(3)
    def get_device_detail(self) -> None:
        device_id = random.choice(POOL.device_ids)
        self.client.get(
            f"/api/v1/devices/{device_id}",
            headers=self._headers(),
            name="GET /api/v1/devices/{device_id}",
        )

    @task(2)
    def lookup_warranty_by_imei(self) -> None:
        imei = random.choice(POOL.imeis)
        self.client.get(
            f"/api/v1/warranties/lookup?query={imei}",
            headers=self._headers(),
            name="GET /api/v1/warranties/lookup",
        )

    @task(1)
    def lookup_replacements_by_imei(self) -> None:
        imei = random.choice(POOL.imeis)
        self.client.get(
            f"/api/v1/devices/by-imei/{imei}/replacements",
            headers=self._headers(),
            name="GET /api/v1/devices/by-imei/{imei}/replacements",
        )


class TechnicianAndroidUser(BaseApiLoadUser):
    """Kỹ thuật viên thao tác trên Android: hàng đợi, 25 tiêu chí, kho linh kiện & phiếu BH."""

    weight = 2

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {POOL.tech_token}"}

    @task(3)
    def poll_inspection_queue(self) -> None:
        self.client.get(
            "/api/v1/devices?ready_for_inspection_queue=true&page=1&page_size=20",
            headers=self._headers(),
            name="GET /api/v1/devices?ready_for_inspection_queue=true",
        )

    @task(3)
    def list_compatible_parts(self) -> None:
        model_id = random.choice(POOL.model_ids)
        self.client.get(
            f"/api/v1/parts?model_id={model_id}",
            headers=self._headers(),
            name="GET /api/v1/parts?model_id=...",
        )

    @task(2)
    def list_bm02_criteria(self) -> None:
        self.client.get(
            "/api/v1/criteria",
            headers=self._headers(),
            name="GET /api/v1/criteria",
        )

    @task(1)
    def list_warranty_tickets(self) -> None:
        self.client.get(
            "/api/v1/warranties/tickets?page=1&page_size=20",
            headers=self._headers(),
            name="GET /api/v1/warranties/tickets",
        )

    @task(1)
    def get_inspection_detail(self) -> None:
        if not POOL.inspection_ids:
            return
        record_id = random.choice(POOL.inspection_ids)
        self.client.get(
            f"/api/v1/inspections/{record_id}",
            headers=self._headers(),
            name="GET /api/v1/inspections/{record_id}",
        )


class AdminDashboardUser(BaseApiLoadUser):
    """Quản trị viên theo dõi Dashboard KPI, tồn kho thấp, thông báo và AuditLog."""

    weight = 1

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {POOL.admin_token}"}

    @task(3)
    def get_dashboard_stats(self) -> None:
        self.client.get(
            "/api/v1/dashboard/stats",
            headers=self._headers(),
            name="GET /api/v1/dashboard/stats",
        )

    @task(2)
    def list_low_stock_parts(self) -> None:
        self.client.get(
            "/api/v1/parts?low_stock_only=true",
            headers=self._headers(),
            name="GET /api/v1/parts?low_stock_only=true",
        )

    @task(2)
    def list_notifications(self) -> None:
        self.client.get(
            "/api/v1/notifications",
            headers=self._headers(),
            name="GET /api/v1/notifications",
        )

    @task(1)
    def list_audit_logs(self) -> None:
        self.client.get(
            "/api/v1/audit-logs?page=1&page_size=20",
            headers=self._headers(),
            name="GET /api/v1/audit-logs",
        )
