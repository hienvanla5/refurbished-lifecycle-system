import re
from collections.abc import Generator
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.core.config import BACKEND_DIR, settings
from app.db.seed import seed_base_data
from app.db.session import get_db
from app.main import create_app
from app.models import AuditLog, Customer, CustomerType, Device, DeviceStatus


@pytest.fixture
def receive_test_context() -> Generator[tuple[TestClient, sessionmaker[Session]]]:
    """Cung cấp FastAPI TestClient gắn với PostgreSQL DB tạm đã migrate & seed BE-010."""
    base_url = make_url(settings.DATABASE_URL)
    admin_url = base_url.set(database="postgres")
    temp_db_name = f"test_be012_{uuid4().hex[:12]}"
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
    token = res.json()["data"]["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _build_receive_payload(
    *,
    imei_1: str = "353912345678901",
    imei_2: str | None = "353912345678902",
    model_id: str = "mdl-apple-ip14pro-256",
    seller_id: str | None = None,
    phone_number: str = "0909123456",
    cccd_number: str | None = "001099000123",
) -> dict[str, object]:
    payload: dict[str, object] = {
        "model_id": model_id,
        "imei_1": imei_1,
        "imei_2": imei_2,
        "serial_number": "F2LX9876Q1MN",
        "color": "Deep Purple",
        "accessories_note": "Máy trần kèm hộp",
        "initial_condition_note": "Viền trầy xước nhẹ",
        "specs_json": {"ram": "6GB", "battery_design_mah": 3200},
    }
    if seller_id is not None:
        payload["seller_id"] = seller_id
    else:
        payload["seller"] = {
            "full_name": "Nguyễn Văn An",
            "phone_number": phone_number,
            "cccd_number": cccd_number,
            "address": "123 Nguyễn Trãi, Hà Nội",
        }
    return payload


def test_rdl_02_us_001_tc_01_receive_device_usb_scan_and_receipt_sequence(
    receive_test_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """RDL-02-US-001-TC-01: Quét IMEI USB kèm Enter/xuống dòng sinh REC-YYYYMMDD-XXXX (HTTP 201)."""
    client, session_factory = receive_test_context
    sales_headers = _login_headers(client, "salesperson", "Sales@123")
    admin_headers = _login_headers(client, "admin", "Admin@123")

    today_str = datetime.now(UTC).strftime("%Y%m%d")
    first_payload = _build_receive_payload(
        imei_1=" 353912345678901\r\n",
        imei_2="353912345678902\n",
    )
    first_res = client.post(
        "/api/v1/devices/receive",
        json=first_payload,
        headers=sales_headers,
    )

    assert first_res.status_code == 201
    body = first_res.json()
    assert set(body.keys()) == {"success", "code", "message", "data"}
    assert body["success"] is True
    assert body["code"] == 201

    data = body["data"]
    assert data["receipt_code"] == f"REC-{today_str}-0001"
    assert re.fullmatch(r"REC-\d{8}-\d{4}", data["receipt_code"])
    assert data["imei_1"] == "353912345678901"
    assert data["imei_2"] == "353912345678902"
    assert data["status"] == DeviceStatus.PENDING_INSPECTION.value
    assert data["received_by"] == "usr-seed-sales-01"
    assert data["has_required_images"] is False
    assert data["missing_image_types"] == ["FRONT", "BACK", "LEFT_EDGE", "RIGHT_EDGE"]
    assert data["device_model"]["model_id"] == "mdl-apple-ip14pro-256"
    assert data["seller"]["full_name"] == "Nguyễn Văn An"
    assert data["seller"]["masked_phone_number"] == "******3456"
    assert data["seller"]["masked_cccd_number"] == "********0123"
    assert "phone_number" not in data["seller"]
    assert "cccd_number" not in data["seller"]

    with session_factory() as db:
        saved_device = db.get(Device, data["device_id"])
        assert saved_device is not None
        assert saved_device.receipt_code == f"REC-{today_str}-0001"
        assert saved_device.status == DeviceStatus.PENDING_INSPECTION.value

        saved_seller = db.get(Customer, data["seller_id"])
        assert saved_seller is not None
        assert saved_seller.customer_type == CustomerType.SELLER.value
        assert saved_seller.phone_number == "0909123456"

        audit = db.scalar(
            select(AuditLog).where(
                AuditLog.entity_name == "devices",
                AuditLog.entity_id == saved_device.device_id,
                AuditLog.action == "DEVICE_RECEIVE",
            )
        )
        assert audit is not None
        assert audit.actor_id == "usr-seed-sales-01"
        assert "cccd_number" not in (audit.payload_json or {})

        # Tạo thêm 1 khách hàng BUYER để kiểm tra tái sử dụng seller_id & nâng hạng BOTH
        buyer_customer = Customer(
            customer_id="cus-existing-buyer-01",
            full_name="Trần Thị Bình",
            phone_number="0912345678",
            cccd_number="001188000456",
            customer_type=CustomerType.BUYER.value,
        )
        db.add(buyer_customer)
        db.commit()

    # Admin tiếp nhận máy thứ 2 dùng seller_id cũ -> tăng bộ đếm REC-...-0002
    second_payload = _build_receive_payload(
        imei_1="353912345678911",
        imei_2=None,
        model_id="mdl-samsung-s23u-256",
        seller_id="cus-existing-buyer-01",
    )
    second_res = client.post(
        "/api/v1/devices/receive",
        json=second_payload,
        headers=admin_headers,
    )
    assert second_res.status_code == 201
    second_data = second_res.json()["data"]
    assert second_data["receipt_code"] == f"REC-{today_str}-0002"
    assert second_data["seller"]["customer_type"] == CustomerType.BOTH.value
    assert second_data["seller"]["masked_phone_number"] == "******5678"


@pytest.mark.parametrize(
    ("previous_status", "old_imei_1", "old_imei_2", "new_imei_1", "new_imei_2"),
    [
        (
            DeviceStatus.SOLD,
            "353912345670001",
            "353912345670002",
            "353912345670001",
            "353912345670002",
        ),
        (
            DeviceStatus.RETURNED_TO_SELLER,
            "353912345670003",
            None,
            "353912345670003",
            None,
        ),
    ],
)
def test_rdl_02_us_001_tc_02_allow_rebuy_after_sold_or_returned_to_seller(
    receive_test_context: tuple[TestClient, sessionmaker[Session]],
    previous_status: DeviceStatus,
    old_imei_1: str,
    old_imei_2: str | None,
    new_imei_1: str,
    new_imei_2: str | None,
) -> None:
    """RDL-02-US-001-TC-02 / BR-01: Cho phép thu mua lại IMEI đã SOLD hoặc RETURNED_TO_SELLER."""
    client, session_factory = receive_test_context
    sales_headers = _login_headers(client, "salesperson", "Sales@123")

    with session_factory() as db:
        old_seller = Customer(
            customer_id=f"cus-old-{previous_status.value.lower()}",
            full_name="Khách Cũ",
            phone_number="0988777666",
            customer_type=CustomerType.SELLER.value,
        )
        db.add(old_seller)
        db.flush()
        db.add(
            Device(
                device_id=f"dev-old-{previous_status.value.lower()}",
                receipt_code=f"REC-20261101-{previous_status.value[:4]}",
                model_id="mdl-apple-ip14pro-256",
                seller_id=old_seller.customer_id,
                received_by="usr-seed-sales-01",
                imei_1=old_imei_1,
                imei_2=old_imei_2,
                status=previous_status.value,
            )
        )
        db.commit()

    res = client.post(
        "/api/v1/devices/receive",
        json=_build_receive_payload(imei_1=new_imei_1, imei_2=new_imei_2),
        headers=sales_headers,
    )
    assert res.status_code == 201
    body = res.json()
    assert body["success"] is True
    assert body["data"]["imei_1"] == new_imei_1
    assert body["data"]["status"] == DeviceStatus.PENDING_INSPECTION.value

    with session_factory() as db:
        total_for_imei = db.scalar(
            select(func.count()).select_from(Device).where(Device.imei_1 == new_imei_1)
        )
        assert total_for_imei == 2


@pytest.mark.parametrize(
    "active_status",
    [
        DeviceStatus.PENDING_INSPECTION,
        DeviceStatus.INSPECTING,
        DeviceStatus.WAITING_APPROVAL,
        DeviceStatus.REFURBISHING,
        DeviceStatus.LOCKED,
        DeviceStatus.READY_FOR_SALE,
        DeviceStatus.IN_WARRANTY,
    ],
)
def test_rdl_02_us_001_tc_03_reject_active_imei_conflict_409(
    receive_test_context: tuple[TestClient, sessionmaker[Session]],
    active_status: DeviceStatus,
) -> None:
    """RDL-02-US-001-TC-03 / BR-01: Chặn tiếp nhận trùng IMEI đang trong quy trình xử lý (409)."""
    client, session_factory = receive_test_context
    sales_headers = _login_headers(client, "salesperson", "Sales@123")

    with session_factory() as db:
        seller = Customer(
            customer_id=f"cus-act-{active_status.value.lower()}",
            full_name="Người Bán Hiện Tại",
            phone_number="0977111222",
            customer_type=CustomerType.SELLER.value,
        )
        db.add(seller)
        db.flush()
        db.add(
            Device(
                device_id=f"dev-act-{active_status.value.lower()}",
                receipt_code=f"REC-20261201-{active_status.value[:4]}",
                model_id="mdl-apple-ip14pro-256",
                seller_id=seller.customer_id,
                received_by="usr-seed-sales-01",
                imei_1="353912345680001",
                imei_2="353912345680002",
                status=active_status.value,
            )
        )
        db.commit()

    # Trùng IMEI 1 đang xử lý
    conflict_imei1 = client.post(
        "/api/v1/devices/receive",
        json=_build_receive_payload(imei_1="353912345680001", imei_2=None),
        headers=sales_headers,
    )
    assert conflict_imei1.status_code == 409
    err_body = conflict_imei1.json()
    assert set(err_body.keys()) == {"success", "code", "message", "errors"}
    assert err_body["success"] is False
    assert err_body["code"] == 409

    # Trùng chéo IMEI 2 của máy đang xử lý (gửi vào imei_1 mới)
    conflict_cross = client.post(
        "/api/v1/devices/receive",
        json=_build_receive_payload(imei_1="353912345680002", imei_2=None),
        headers=sales_headers,
    )
    assert conflict_cross.status_code == 409


@pytest.mark.parametrize(
    ("imei_1", "imei_2"),
    [
        ("12345", None),
        ("35391234567890a", None),
        ("3539123456789012", None),
        ("٣٥٣٩١٢٣٤٥٦٧٨٩٠١", None),
        ("353912345678901", "12345"),
        ("353912345678901", "353912345678901"),
    ],
)
def test_be_012_reject_invalid_imei_format_or_duplicate_slots_422(
    receive_test_context: tuple[TestClient, sessionmaker[Session]],
    imei_1: str,
    imei_2: str | None,
) -> None:
    """BE-012 / BR-01: Từ chối IMEI sai regex ^[0-9]{15}$ hoặc trùng 2 khe SIM (HTTP 422)."""
    client, _ = receive_test_context
    sales_headers = _login_headers(client, "salesperson", "Sales@123")

    res = client.post(
        "/api/v1/devices/receive",
        json=_build_receive_payload(imei_1=imei_1, imei_2=imei_2),
        headers=sales_headers,
    )
    assert res.status_code == 422
    body = res.json()
    assert body["success"] is False
    assert body["code"] == 422


def test_be_012_rbac_and_missing_references(
    receive_test_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """BE-012 / TR-10: Kiểm tra JWT/RBAC (401/403) và lỗi thiếu tham chiếu (404/422)."""
    client, _ = receive_test_context
    payload = _build_receive_payload(imei_1="353912345690001", imei_2=None)

    unauth_res = client.post("/api/v1/devices/receive", json=payload)
    assert unauth_res.status_code == 401

    tech_headers = _login_headers(client, "technician", "Tech@123")
    tech_res = client.post(
        "/api/v1/devices/receive",
        json=payload,
        headers=tech_headers,
    )
    assert tech_res.status_code == 403

    sales_headers = _login_headers(client, "salesperson", "Sales@123")
    both_seller_res = client.post(
        "/api/v1/devices/receive",
        json={
            **_build_receive_payload(imei_1="353912345690004"),
            "seller_id": "cus-existing-buyer-01",
        },
        headers=sales_headers,
    )
    assert both_seller_res.status_code == 422

    neither_seller_payload = _build_receive_payload(imei_1="353912345690005")
    del neither_seller_payload["seller"]
    neither_seller_res = client.post(
        "/api/v1/devices/receive",
        json=neither_seller_payload,
        headers=sales_headers,
    )
    assert neither_seller_res.status_code == 422
    missing_model_res = client.post(
        "/api/v1/devices/receive",
        json=_build_receive_payload(imei_1="353912345690002", model_id="mdl-nonexistent"),
        headers=sales_headers,
    )
    assert missing_model_res.status_code == 404

    missing_seller_res = client.post(
        "/api/v1/devices/receive",
        json=_build_receive_payload(imei_1="353912345690003", seller_id="cus-nonexistent"),
        headers=sales_headers,
    )
    assert missing_seller_res.status_code == 404
