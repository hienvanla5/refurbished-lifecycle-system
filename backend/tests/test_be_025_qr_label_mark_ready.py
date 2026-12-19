import base64
import io
from collections.abc import Generator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from uuid import uuid4

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.core.config import BACKEND_DIR, settings
from app.db.seed import seed_base_data
from app.db.seed_inventory import seed_early_inventory_data
from app.db.session import get_db
from app.main import create_app
from app.models import AuditLog, Device, ImageType

VALID_JPEG_BYTES = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xd9"


@pytest.fixture
def be025_context(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[tuple[TestClient, sessionmaker[Session]]]:
    """Tạo TestClient kết nối PostgreSQL tạm đã migrate & seed phục vụ test BE-025."""
    upload_dir = tmp_path / "uploads"
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(upload_dir))

    base_url = make_url(settings.DATABASE_URL)
    admin_url = base_url.set(database="postgres")
    temp_db_name = f"test_be025_{uuid4().hex[:12]}"
    temp_url = base_url.set(database=temp_db_name).render_as_string(hide_password=False)

    admin_engine = create_engine(admin_url, isolation_level="AUTOCOMMIT", future=True)
    with admin_engine.connect() as conn:
        conn.execute(text(f'CREATE DATABASE "{temp_db_name}"'))

    temp_engine = create_engine(temp_url, future=True)
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", temp_url)
    command.upgrade(cfg, "head")

    session_factory = sessionmaker(autocommit=False, autoflush=False, bind=temp_engine)
    with session_factory() as seed_session:
        seed_base_data(seed_session)
        seed_early_inventory_data(seed_session)

    app = create_app()

    def override_get_db() -> Generator[Session]:
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as client:
            yield client, session_factory
    finally:
        app.dependency_overrides.clear()
        temp_engine.dispose()
        with admin_engine.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{temp_db_name}" WITH (FORCE)'))
        admin_engine.dispose()


def _login_headers(client: TestClient, username: str, password: str) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/login",
        json={"username": username, "password": password},
    )
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['data']['access_token']}"}


def _build_25_details(overrides: dict[str, dict] | None = None) -> list[dict]:
    override_map = overrides or {}
    items: list[dict] = []
    for idx in range(1, 26):
        cid = f"CK{idx:02d}"
        base = {"criteria_id": cid, "result_status": "PASS", "deducted_points": 0}
        if cid in override_map:
            base.update(override_map[cid])
        items.append(base)
    return items


def _prepare_device(
    client: TestClient,
    sales_headers: dict[str, str],
    tech_headers: dict[str, str],
    admin_headers: dict[str, str],
    *,
    imei_1: str,
    overrides: dict[str, dict] | None = None,
    approve_parts: bool = False,
    complete_refurbish: bool = False,
    lock_price: float | None = 17990000.0,
) -> tuple[str, str, str | None]:
    """Đưa thiết bị qua vòng đời tiếp nhận -> kiểm định -> (thay linh kiện) -> khóa phiếu."""
    recv = client.post(
        "/api/v1/devices/receive",
        json={
            "model_id": "mdl-apple-ip14pro-256",
            "imei_1": imei_1,
            "color": "Đen không gian",
            "seller": {
                "full_name": "Nguyễn Minh Quân",
                "phone_number": "0988123456",
                "cccd_number": "001095001234",
            },
        },
        headers=sales_headers,
    )
    assert recv.status_code == 201
    device_id = recv.json()["data"]["device_id"]

    for angle in (ImageType.FRONT, ImageType.BACK, ImageType.LEFT_EDGE, ImageType.RIGHT_EDGE):
        up = client.post(
            f"/api/v1/devices/{device_id}/images",
            data={"image_type": angle.value},
            files={"file": (f"{angle.value.lower()}.jpg", VALID_JPEG_BYTES, "image/jpeg")},
            headers=sales_headers,
        )
        assert up.status_code == 201

    assert (
        client.post(f"/api/v1/devices/{device_id}/start-inspection", headers=tech_headers)
        .status_code
        == 200
    )

    insp = client.post(
        "/api/v1/inspections",
        json={
            "device_id": device_id,
            "client_offline_id": f"be025-{imei_1}",
            "details": _build_25_details(overrides),
        },
        headers=tech_headers,
    )
    assert insp.status_code == 201
    record_id = insp.json()["data"]["record_id"]

    gate2 = client.patch(
        f"/api/v1/inspections/{record_id}/seller-decision",
        json={"seller_agreed": True, "note": "Đồng ý giá thu mua"},
        headers=sales_headers,
    )
    assert gate2.status_code == 200

    if approve_parts:
        gate3 = client.post(
            f"/api/v1/inspections/{record_id}/approve-parts",
            headers=admin_headers,
        )
        assert gate3.status_code == 200
        if complete_refurbish:
            refurb = client.post(
                f"/api/v1/inspections/{record_id}/complete-refurbish",
                json={"note": "Thay linh kiện đạt chuẩn"},
                headers=tech_headers,
            )
            assert refurb.status_code == 200

    qr_code: str | None = None
    if lock_price is not None:
        lock_res = client.post(
            f"/api/v1/inspections/{record_id}/lock",
            json={"final_retail_price": lock_price, "note": "Chốt giá bán lẻ & khóa bất biến"},
            headers=admin_headers,
        )
        assert lock_res.status_code == 200
        qr_code = lock_res.json()["data"]["qr_code"]

    return device_id, record_id, qr_code


def test_rdl_07_us_001_tc_01_qr_label_readonly_reprint_and_mark_ready(
    be025_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """RDL-07-US-001-TC-01: GET /qr-label chỉ đọc giữ token cố định; POST /mark-ready -> READY."""
    client, session_factory = be025_context
    sales_headers = _login_headers(client, "salesperson", "Sales@123")
    tech_headers = _login_headers(client, "technician", "Tech@123")
    admin_headers = _login_headers(client, "admin", "Admin@123")

    device_id, _, locked_qr_code = _prepare_device(
        client,
        sales_headers,
        tech_headers,
        admin_headers,
        imei_1="353977777700001",
        overrides={
            "CK01": {"result_status": "DEGRADED", "deducted_points": 4, "note": "Xước viền nhẹ"},
            "CK08": {
                "result_status": "FAIL_REPLACE",
                "deducted_points": 8,
                "suggested_part_id": "part-bat-ip14p-01",
                "note": "Pin 78% cần thay mới",
            },
        },
        approve_parts=True,
        complete_refurbish=True,
        lock_price=15990000.0,
    )
    assert locked_qr_code is not None

    # 1. Gọi GET /qr-label lần 1 (SALESPERSON) — phải chỉ đọc và render ảnh PNG thật bằng qrcode
    qr_res_1 = client.get(f"/api/v1/devices/{device_id}/qr-label", headers=sales_headers)
    assert qr_res_1.status_code == 200
    body_1 = qr_res_1.json()
    assert body_1["success"] is True
    assert body_1["code"] == 200

    label_1 = body_1["data"]
    assert label_1["device_id"] == device_id
    assert label_1["status"] == "LOCKED"
    assert label_1["qr_code"] == locked_qr_code
    assert label_1["public_trace_url"].endswith(f"/{locked_qr_code}")
    assert label_1["masked_imei"] == "***********0001"
    assert label_1["overall_score"] == 96
    assert label_1["overall_grade"] == "B"
    assert label_1["recommended_warranty_months"] == 6
    assert label_1["final_retail_price"] == "15990000.00"
    assert label_1["qr_image_mime_type"] == "image/png"
    assert label_1["qr_image_data_url"] == f"data:image/png;base64,{label_1['qr_image_base64']}"
    assert label_1["can_mark_ready"] is True
    assert label_1["is_reprint"] is False

    # Kiểm chứng byte PNG thật tạo từ thư viện qrcode
    png_bytes = base64.b64decode(label_1["qr_image_base64"])
    assert png_bytes.startswith(b"\x89PNG\r\n\x1a\n")
    with Image.open(io.BytesIO(png_bytes)) as qr_img:
        assert qr_img.format == "PNG"
        assert qr_img.width >= 150
        assert qr_img.height == qr_img.width

    # 2. Gọi lại GET /qr-label lần 2 (ADMIN) — phải trả đúng token & ảnh giống hệt, giữ LOCKED
    qr_res_2 = client.get(f"/api/v1/devices/{device_id}/qr-label", headers=admin_headers)
    assert qr_res_2.status_code == 200
    label_2 = qr_res_2.json()["data"]
    assert label_2["status"] == "LOCKED"
    assert label_2["qr_code"] == locked_qr_code
    assert label_2["qr_image_base64"] == label_1["qr_image_base64"]

    with session_factory() as db:
        db_device = db.get(Device, device_id)
        assert db_device is not None
        assert db_device.status == "LOCKED"
        assert db_device.qr_code == locked_qr_code
        mark_logs = db.scalars(
            select(AuditLog).where(
                AuditLog.entity_id == device_id,
                AuditLog.action == "DEVICE_MARK_READY",
            )
        ).all()
        assert len(mark_logs) == 0

    # 3. Gọi POST /mark-ready (SALESPERSON) — chuyển nguyên tử LOCKED -> READY_FOR_SALE
    ready_res = client.post(
        f"/api/v1/devices/{device_id}/mark-ready",
        json={"note": "Đã dán tem QR mặt lưng và đặt lên kệ trưng bày"},
        headers=sales_headers,
    )
    assert ready_res.status_code == 200
    ready_body = ready_res.json()
    assert ready_body["success"] is True
    ready_data = ready_body["data"]
    assert ready_data["device_id"] == device_id
    assert ready_data["previous_status"] == "LOCKED"
    assert ready_data["status"] == "READY_FOR_SALE"
    assert ready_data["qr_code"] == locked_qr_code
    assert ready_data["note"] == "Đã dán tem QR mặt lưng và đặt lên kệ trưng bày"
    assert ready_data["marked_by_name"]

    with session_factory() as db:
        db_device = db.get(Device, device_id)
        assert db_device is not None
        assert db_device.status == "READY_FOR_SALE"
        mark_logs = db.scalars(
            select(AuditLog).where(
                AuditLog.entity_id == device_id,
                AuditLog.action == "DEVICE_MARK_READY",
            )
        ).all()
        assert len(mark_logs) == 1
        assert mark_logs[0].payload_json["to_status"] == "READY_FOR_SALE"

    # 4. In lại tem sau khi đã chuyển READY_FOR_SALE — giữ nguyên token & ảnh QR cũ
    reprint_res = client.get(f"/api/v1/devices/{device_id}/qr-label", headers=sales_headers)
    assert reprint_res.status_code == 200
    reprint_data = reprint_res.json()["data"]
    assert reprint_data["status"] == "READY_FOR_SALE"
    assert reprint_data["qr_code"] == locked_qr_code
    assert reprint_data["qr_image_base64"] == label_1["qr_image_base64"]
    assert reprint_data["can_mark_ready"] is False
    assert reprint_data["is_reprint"] is True

    # Kiểm tra Timeline trên GET /devices/{id} có sự kiện DEVICE_MARK_READY
    detail_res = client.get(f"/api/v1/devices/{device_id}", headers=sales_headers)
    assert detail_res.status_code == 200
    timeline_types = [ev["event_type"] for ev in detail_res.json()["data"]["timeline"]]
    assert "DEVICE_MARK_READY" in timeline_types


def test_rdl_07_us_001_tc_02_reject_unlocked_devices_and_invalid_transitions(
    be025_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """RDL-07-US-001-TC-02: Máy WAITING_APPROVAL/REFURBISHING chưa khóa bị chặn HTTP 409."""
    client, _ = be025_context
    sales_headers = _login_headers(client, "salesperson", "Sales@123")
    tech_headers = _login_headers(client, "technician", "Tech@123")
    admin_headers = _login_headers(client, "admin", "Admin@123")

    # Máy 1: WAITING_APPROVAL (chưa khóa)
    dev_waiting_id, _, _ = _prepare_device(
        client,
        sales_headers,
        tech_headers,
        admin_headers,
        imei_1="353977777700002",
        overrides=None,
        lock_price=None,
    )
    qr_waiting = client.get(f"/api/v1/devices/{dev_waiting_id}/qr-label", headers=sales_headers)
    assert qr_waiting.status_code == 409
    assert "Phiếu kiểm định chưa được duyệt khóa" in qr_waiting.json()["message"]

    ready_waiting = client.post(
        f"/api/v1/devices/{dev_waiting_id}/mark-ready",
        headers=sales_headers,
    )
    assert ready_waiting.status_code == 409
    assert "Phiếu kiểm định chưa được duyệt khóa" in ready_waiting.json()["message"]

    # Máy 2: REFURBISHING (chưa khóa)
    dev_refurb_id, _, _ = _prepare_device(
        client,
        sales_headers,
        tech_headers,
        admin_headers,
        imei_1="353977777700003",
        overrides={
            "CK08": {
                "result_status": "FAIL_REPLACE",
                "deducted_points": 8,
                "suggested_part_id": "part-bat-ip14p-01",
            }
        },
        approve_parts=True,
        complete_refurbish=False,
        lock_price=None,
    )
    assert (
        client.get(f"/api/v1/devices/{dev_refurb_id}/qr-label", headers=admin_headers).status_code
        == 409
    )
    assert (
        client.post(f"/api/v1/devices/{dev_refurb_id}/mark-ready", headers=admin_headers)
        .status_code
        == 409
    )

    # Máy không tồn tại -> HTTP 404
    assert (
        client.get("/api/v1/devices/dev-khong-ton-tai/qr-label", headers=sales_headers).status_code
        == 404
    )
    assert (
        client.post(
            "/api/v1/devices/dev-khong-ton-tai/mark-ready",
            headers=sales_headers,
        ).status_code
        == 404
    )


def test_be_025_rbac_and_concurrent_mark_ready(
    be025_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Kiểm tra RBAC (401/403) & chống race condition 2 luồng gọi POST /mark-ready đồng thời."""
    client, session_factory = be025_context
    sales_headers = _login_headers(client, "salesperson", "Sales@123")
    tech_headers = _login_headers(client, "technician", "Tech@123")
    admin_headers = _login_headers(client, "admin", "Admin@123")

    device_id, _, _ = _prepare_device(
        client,
        sales_headers,
        tech_headers,
        admin_headers,
        imei_1="353977777700004",
        overrides=None,
        lock_price=18500000.0,
    )

    # 401 chưa đăng nhập; IMP-08: TECHNICIAN được xem/in tem chỉ đọc (can_mark_ready=False)
    # nhưng vẫn bị chặn 403 khi cố chuyển LOCKED -> READY_FOR_SALE qua POST /mark-ready
    assert client.get(f"/api/v1/devices/{device_id}/qr-label").status_code == 401
    assert client.post(f"/api/v1/devices/{device_id}/mark-ready").status_code == 401

    tech_qr_res = client.get(f"/api/v1/devices/{device_id}/qr-label", headers=tech_headers)
    assert tech_qr_res.status_code == 200
    tech_qr_data = tech_qr_res.json()["data"]
    assert tech_qr_data["status"] == "LOCKED"
    assert tech_qr_data["can_mark_ready"] is False
    assert tech_qr_data["qr_image_mime_type"] == "image/png"

    assert (
        client.post(f"/api/v1/devices/{device_id}/mark-ready", headers=tech_headers).status_code
        == 403
    )

    # 2 yêu cầu đồng thời gọi POST /mark-ready (không truyền body) -> đúng [200, 409]
    barrier = Barrier(2)

    def _call_mark_ready(headers: dict[str, str]) -> int:
        barrier.wait()
        resp = client.post(f"/api/v1/devices/{device_id}/mark-ready", headers=headers)
        return resp.status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_call_mark_ready, sales_headers)
        f2 = pool.submit(_call_mark_ready, admin_headers)
        statuses = sorted([f1.result(), f2.result()])

    assert statuses == [200, 409]

    with session_factory() as db:
        db_device = db.get(Device, device_id)
        assert db_device is not None
        assert db_device.status == "READY_FOR_SALE"
        logs = db.scalars(
            select(AuditLog).where(
                AuditLog.entity_id == device_id,
                AuditLog.action == "DEVICE_MARK_READY",
            )
        ).all()
        assert len(logs) == 1
