from collections.abc import Generator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from uuid import uuid4

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.core.config import BACKEND_DIR, settings
from app.db.seed import seed_base_data
from app.db.seed_inventory import seed_early_inventory_data
from app.db.session import get_db
from app.main import create_app
from app.models import (
    AuditLog,
    Device,
    ImageType,
    InspectionRecord,
)

VALID_JPEG_BYTES = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xd9"


@pytest.fixture
def be021_context(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[tuple[TestClient, sessionmaker[Session]]]:
    """Tạo TestClient kết nối PostgreSQL tạm đã migrate (0002) & seed phục vụ test BE-021."""
    upload_dir = tmp_path / "uploads"
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(upload_dir))

    base_url = make_url(settings.DATABASE_URL)
    admin_url = base_url.set(database="postgres")
    temp_db_name = f"test_be021_{uuid4().hex[:12]}"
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


def _create_inspected_record(
    client: TestClient,
    sales_headers: dict[str, str],
    tech_headers: dict[str, str],
    *,
    imei_1: str,
    overrides: dict[str, dict] | None = None,
) -> tuple[str, str, str]:
    receive_res = client.post(
        "/api/v1/devices/receive",
        json={
            "model_id": "mdl-apple-ip14pro-256",
            "imei_1": imei_1,
            "color": "Gold",
            "seller": {
                "full_name": "Trần Văn Bình",
                "phone_number": "0912000111",
                "cccd_number": "001095000222",
            },
        },
        headers=sales_headers,
    )
    assert receive_res.status_code == 201
    device_data = receive_res.json()["data"]
    device_id = device_data["device_id"]
    seller_id = device_data["seller_id"]

    for angle in (ImageType.FRONT, ImageType.BACK, ImageType.LEFT_EDGE, ImageType.RIGHT_EDGE):
        img_res = client.post(
            f"/api/v1/devices/{device_id}/images",
            data={"image_type": angle.value},
            files={"file": (f"{angle.value.lower()}.jpg", VALID_JPEG_BYTES, "image/jpeg")},
            headers=sales_headers,
        )
        assert img_res.status_code == 201

    assert (
        client.post(
            f"/api/v1/devices/{device_id}/start-inspection",
            headers=tech_headers,
        ).status_code
        == 200
    )
    insp_res = client.post(
        "/api/v1/inspections",
        json={
            "device_id": device_id,
            "client_offline_id": f"room-{imei_1}",
            "details": _build_25_details(overrides),
        },
        headers=tech_headers,
    )
    assert insp_res.status_code == 201
    return device_id, insp_res.json()["data"]["record_id"], seller_id


def test_rdl_05_us_002_tc_01_gate2_seller_agreed_and_declined_transitions(
    be021_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """RDL-05-US-002-TC-01: Cổng 2 đồng ý -> WAITING_APPROVAL; từ chối -> RETURNED_TO_SELLER."""
    client, session_factory = be021_context
    sales_headers = _login_headers(client, "salesperson", "Sales@123")
    tech_headers = _login_headers(client, "technician", "Tech@123")
    admin_headers = _login_headers(client, "admin", "Admin@123")

    # Ca 1: Grade B có thay Pin (requires_refurbish=True) + SALESPERSON xác nhận đồng ý
    dev1_id, rec1_id, _ = _create_inspected_record(
        client,
        sales_headers,
        tech_headers,
        imei_1="353922222200001",
        overrides={
            "CK01": {"result_status": "DEGRADED", "deducted_points": 4},
            "CK08": {
                "result_status": "FAIL_REPLACE",
                "deducted_points": 8,
                "suggested_part_id": "part-bat-ip14p-01",
            },
        },
    )
    agree_res = client.patch(
        f"/api/v1/inspections/{rec1_id}/seller-decision",
        json={"seller_agreed": True, "note": "Người bán đồng ý bán theo giá đề xuất"},
        headers=sales_headers,
    )
    assert agree_res.status_code == 200
    agree_data = agree_res.json()["data"]
    assert agree_data["previous_device_status"] == "INSPECTING"
    assert agree_data["device_status"] == "WAITING_APPROVAL"
    assert agree_data["seller_agreed"] is True
    assert agree_data["requires_refurbish"] is True
    assert agree_data["overall_score"] == 88
    assert agree_data["overall_grade"] == "B"

    # Không cho gọi lại Cổng 2 lần nữa trên máy đã WAITING_APPROVAL -> HTTP 409
    assert (
        client.patch(
            f"/api/v1/inspections/{rec1_id}/seller-decision",
            json={"seller_agreed": False},
            headers=admin_headers,
        ).status_code
        == 409
    )

    # Ca 2: Grade A (0 linh kiện cần thay -> requires_refurbish=False) + ADMIN xác nhận đồng ý
    dev2_id, rec2_id, _ = _create_inspected_record(
        client,
        sales_headers,
        tech_headers,
        imei_1="353922222200002",
        overrides=None,
    )
    agree_clean = client.patch(
        f"/api/v1/inspections/{rec2_id}/seller-decision",
        json={"seller_agreed": True},
        headers=admin_headers,
    )
    assert agree_clean.status_code == 200
    assert agree_clean.json()["data"]["device_status"] == "WAITING_APPROVAL"
    assert agree_clean.json()["data"]["requires_refurbish"] is False

    # Ca 3: Người bán từ chối giá -> RETURNED_TO_SELLER & cho phép thu mua lại theo BR-01
    decline_imei = "353922222200003"
    dev3_id, rec3_id, seller3_id = _create_inspected_record(
        client,
        sales_headers,
        tech_headers,
        imei_1=decline_imei,
        overrides={"CK01": {"result_status": "DEGRADED", "deducted_points": 4}},
    )
    decline_res = client.patch(
        f"/api/v1/inspections/{rec3_id}/seller-decision",
        json={"seller_agreed": False, "note": "Khách kỳ vọng giá cao hơn"},
        headers=sales_headers,
    )
    assert decline_res.status_code == 200
    decline_data = decline_res.json()["data"]
    assert decline_data["seller_agreed"] is False
    assert decline_data["device_status"] == "RETURNED_TO_SELLER"

    # Chặn cập nhật tiếp khi đã RETURNED_TO_SELLER -> HTTP 409
    assert (
        client.patch(
            f"/api/v1/inspections/{rec3_id}/seller-decision",
            json={"seller_agreed": True},
            headers=sales_headers,
        ).status_code
        == 409
    )

    # Kiểm tra BR-01: máy RETURNED_TO_SELLER có thể thu mua lại ở lượt mới
    reintake_res = client.post(
        "/api/v1/devices/receive",
        json={
            "model_id": "mdl-apple-ip14pro-256",
            "imei_1": decline_imei,
            "seller_id": seller3_id,
        },
        headers=sales_headers,
    )
    assert reintake_res.status_code == 201

    # Xác nhận DB, AuditLog & timeline chi tiết thiết bị
    with session_factory() as db:
        assert db.get(Device, dev1_id).status == "WAITING_APPROVAL"
        assert db.get(InspectionRecord, rec1_id).seller_agreed is True
        assert db.get(Device, dev2_id).status == "WAITING_APPROVAL"
        assert db.get(Device, dev3_id).status == "RETURNED_TO_SELLER"
        assert db.get(InspectionRecord, rec3_id).seller_agreed is False

        decline_audit = db.scalar(
            select(AuditLog).where(
                AuditLog.entity_name == "inspection_records",
                AuditLog.entity_id == rec3_id,
                AuditLog.action == "SELLER_DECISION",
            )
        )
        assert decline_audit is not None
        assert decline_audit.payload_json["notify_roles"] == ["SALESPERSON", "ADMIN"]

    dev1_detail = client.get(f"/api/v1/devices/{dev1_id}", headers=sales_headers)
    assert dev1_detail.status_code == 200
    timeline_types = {ev["event_type"] for ev in dev1_detail.json()["data"]["timeline"]}
    assert "SELLER_DECISION" in timeline_types


def test_rdl_05_us_002_tc_02_gate1_rejected_device_blocks_seller_decision_with_409(
    be021_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """RDL-05-US-002-TC-02: Máy bị REJECTED ở Cổng 1 (RETURNED_TO_SELLER) -> chặn HTTP 409."""
    client, session_factory = be021_context
    sales_headers = _login_headers(client, "salesperson", "Sales@123")
    tech_headers = _login_headers(client, "technician", "Tech@123")

    # Ca A: Score < 60
    dev_low_id, rec_low_id, _ = _create_inspected_record(
        client,
        sales_headers,
        tech_headers,
        imei_1="353922222200004",
        overrides={
            "CK04": {"result_status": "DEGRADED", "deducted_points": 25},
            "CK06": {"result_status": "DEGRADED", "deducted_points": 20},
        },
    )
    # Ca B: CK25 = FAIL_REPLACE
    dev_ck25_id, rec_ck25_id, _ = _create_inspected_record(
        client,
        sales_headers,
        tech_headers,
        imei_1="353922222200005",
        overrides={"CK25": {"result_status": "FAIL_REPLACE", "deducted_points": 20}},
    )

    for rec_id in (rec_low_id, rec_ck25_id):
        for agreed in (True, False):
            res = client.patch(
                f"/api/v1/inspections/{rec_id}/seller-decision",
                json={"seller_agreed": agreed},
                headers=sales_headers,
            )
            assert res.status_code == 409
            assert res.json()["success"] is False

    with session_factory() as db:
        assert db.get(Device, dev_low_id).status == "RETURNED_TO_SELLER"
        assert db.get(Device, dev_ck25_id).status == "RETURNED_TO_SELLER"
        assert db.get(InspectionRecord, rec_low_id).seller_agreed is None
        assert db.get(InspectionRecord, rec_ck25_id).seller_agreed is None


def test_be_021_rbac_validation_locked_state_and_concurrency(
    be021_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """RBAC (401/403), 404/422, chặn phiếu đã khóa BR-04 và khóa cạnh tranh SELECT FOR UPDATE."""
    client, session_factory = be021_context
    sales_headers = _login_headers(client, "salesperson", "Sales@123")
    tech_headers = _login_headers(client, "technician", "Tech@123")
    admin_headers = _login_headers(client, "admin", "Admin@123")

    dev_id, rec_id, _ = _create_inspected_record(
        client,
        sales_headers,
        tech_headers,
        imei_1="353922222200006",
        overrides={"CK01": {"result_status": "DEGRADED", "deducted_points": 4}},
    )

    # 401, 403 TECHNICIAN, 404, 422
    assert (
        client.patch(
            f"/api/v1/inspections/{rec_id}/seller-decision",
            json={"seller_agreed": True},
        ).status_code
        == 401
    )
    assert (
        client.patch(
            f"/api/v1/inspections/{rec_id}/seller-decision",
            json={"seller_agreed": True},
            headers=tech_headers,
        ).status_code
        == 403
    )
    assert (
        client.patch(
            "/api/v1/inspections/nonexistent/seller-decision",
            json={"seller_agreed": True},
            headers=sales_headers,
        ).status_code
        == 404
    )
    assert (
        client.patch(
            f"/api/v1/inspections/{rec_id}/seller-decision",
            json={},
            headers=sales_headers,
        ).status_code
        == 422
    )

    # Cạnh tranh đồng thời 2 người gọi Cổng 2 cùng lúc -> đúng 1 luồng 200 OK, 1 luồng 409 Conflict
    barrier = Barrier(2)

    def _race_worker(agreed: bool) -> int:
        barrier.wait(timeout=5)
        hdrs = sales_headers if agreed else admin_headers
        resp = client.patch(
            f"/api/v1/inspections/{rec_id}/seller-decision",
            json={"seller_agreed": agreed},
            headers=hdrs,
        )
        return resp.status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        statuses = list(pool.map(_race_worker, [True, False]))

    assert sorted(statuses) == [200, 409]

    # Tạo bản ghi đã khóa is_locked=True trực tiếp để kiểm tra guard khóa bất biến BR-04
    dev_locked_id, rec_locked_id, _ = _create_inspected_record(
        client,
        sales_headers,
        tech_headers,
        imei_1="353922222200007",
    )
    with session_factory() as db:
        rec_locked = db.get(InspectionRecord, rec_locked_id)
        assert rec_locked is not None
        rec_locked.is_locked = True
        db.commit()

    assert (
        client.patch(
            f"/api/v1/inspections/{rec_locked_id}/seller-decision",
            json={"seller_agreed": True},
            headers=admin_headers,
        ).status_code
        == 409
    )
    _ = dev_id
    _ = dev_locked_id
