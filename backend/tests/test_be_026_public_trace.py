import json
from collections.abc import Generator
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any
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
    Customer,
    CustomerType,
    Device,
    DeviceStatus,
    ImageType,
    PaymentMethod,
    SalesInvoice,
    User,
    WarrantyTicket,
    WarrantyTicketStatus,
)
from app.models.common import generate_uuid_str
from app.services import QRPassportService

VALID_JPEG_BYTES = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xd9"

FORBIDDEN_PII_KEYS: frozenset[str] = frozenset(
    {
        "full_name",
        "phone_number",
        "cccd_number",
        "address",
        "seller_id",
        "buyer_id",
    }
)


def _collect_all_keys(obj: Any) -> set[str]:
    """Đệ quy thu thập toàn bộ tên khóa JSON ở mọi cấp độ lồng nhau."""
    found: set[str] = set()
    if isinstance(obj, dict):
        for key, value in obj.items():
            found.add(str(key))
            found.update(_collect_all_keys(value))
    elif isinstance(obj, list):
        for item in obj:
            found.update(_collect_all_keys(item))
    return found


@pytest.fixture
def be026_context(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[tuple[TestClient, sessionmaker[Session]]]:
    """Tạo TestClient kết nối PostgreSQL tạm đã migrate & seed phục vụ test BE-026."""
    upload_dir = tmp_path / "uploads"
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(upload_dir))

    base_url = make_url(settings.DATABASE_URL)
    admin_url = base_url.set(database="postgres")
    temp_db_name = f"test_be026_{uuid4().hex[:12]}"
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


def _create_locked_device(
    client: TestClient,
    sales_headers: dict[str, str],
    tech_headers: dict[str, str],
    admin_headers: dict[str, str],
    *,
    imei_1: str,
    seller_payload: dict[str, str],
    overrides: dict[str, dict] | None = None,
    with_refurbish: bool = False,
    final_price: float = 15990000.0,
) -> tuple[str, str, str]:
    """Tạo máy đầy đủ 4 ảnh góc -> kiểm định -> (thay thế) -> khóa bất biến -> mark-ready."""
    recv = client.post(
        "/api/v1/devices/receive",
        json={
            "model_id": "mdl-apple-ip14pro-256",
            "imei_1": imei_1,
            "color": "Tím đậm",
            "accessories_note": "Thân máy kèm cáp sạc mới",
            "specs_json": {
                "ram": "6GB",
                "battery_design_mah": 3200,
                # Trường PII giả lập trong specs_json để test lớp lọc defense-in-depth
                "phone_number": "0999888777",
                "full_name": "Chuỗi PII trong specs",
            },
            "seller": seller_payload,
        },
        headers=sales_headers,
    )
    assert recv.status_code == 201
    recv_data = recv.json()["data"]
    device_id = recv_data["device_id"]
    seller_id = recv_data["seller_id"]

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
            "client_offline_id": f"be026-{imei_1}",
            "details": _build_25_details(overrides),
        },
        headers=tech_headers,
    )
    assert insp.status_code == 201
    record_id = insp.json()["data"]["record_id"]

    assert (
        client.patch(
            f"/api/v1/inspections/{record_id}/seller-decision",
            json={"seller_agreed": True},
            headers=sales_headers,
        ).status_code
        == 200
    )

    if with_refurbish:
        assert (
            client.post(
                f"/api/v1/inspections/{record_id}/approve-parts",
                headers=admin_headers,
            ).status_code
            == 200
        )
        assert (
            client.post(
                f"/api/v1/inspections/{record_id}/complete-refurbish",
                json={"note": "Đã thay pin mới hoàn tất"},
                headers=tech_headers,
            ).status_code
            == 200
        )

    lock_res = client.post(
        f"/api/v1/inspections/{record_id}/lock",
        json={"final_retail_price": final_price},
        headers=admin_headers,
    )
    assert lock_res.status_code == 200
    qr_code = lock_res.json()["data"]["qr_code"]

    assert (
        client.post(f"/api/v1/devices/{device_id}/mark-ready", headers=sales_headers).status_code
        == 200
    )
    return device_id, qr_code, seller_id


def test_rdl_07_us_002_tc_01_public_trace_dpp_zero_pii_and_complete_data(
    be026_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """RDL-07-US-002-TC-01: Tra cứu công khai không JWT, đủ DPP (Pin/Thay/25 mục/4 ảnh) & 0 PII."""
    client, session_factory = be026_context
    sales_headers = _login_headers(client, "salesperson", "Sales@123")
    tech_headers = _login_headers(client, "technician", "Tech@123")
    admin_headers = _login_headers(client, "admin", "Admin@123")

    seller_pii = {
        "full_name": "Nguyễn Văn Bí Mật",
        "phone_number": "0988776655",
        "cccd_number": "001098765432",
        "address": "Số 88 Đường Bảo Mật, Cầu Giấy, Hà Nội",
    }
    imei_1 = "353966666600001"
    device_id, qr_code, seller_id = _create_locked_device(
        client,
        sales_headers,
        tech_headers,
        admin_headers,
        imei_1=imei_1,
        seller_payload=seller_pii,
        overrides={
            "CK01": {
                "result_status": "DEGRADED",
                "deducted_points": 4,
                "note": "Trầy dăm nhẹ góc dưới khung viền",
            },
            "CK08": {
                "result_status": "FAIL_REPLACE",
                "deducted_points": 8,
                "suggested_part_id": "part-bat-ip14p-01",
                "note": "Dung lượng pin ban đầu còn 79%",
            },
        },
        with_refurbish=True,
        final_price=15990000.0,
    )

    # 1. Gọi GET /api/v1/public/trace/{qr_code} KHÔNG KÈM JWT (trạng thái READY_FOR_SALE)
    res = client.get(f"/api/v1/public/trace/{qr_code}")
    assert res.status_code == 200
    body = res.json()
    assert body["success"] is True
    assert body["code"] == 200

    data = body["data"]
    assert data["qr_code"] == qr_code
    assert data["device_status"] == "READY_FOR_SALE"

    # Kiểm tra thông tin máy & IMEI đã che
    dev_info = data["device_info"]
    assert dev_info["brand"] == "Apple"
    assert dev_info["model_name"] == "iPhone 14 Pro"
    assert dev_info["storage_capacity"] == "256GB"
    assert dev_info["color"] == "Tím đậm"
    assert dev_info["masked_imei"] == "***********0001"
    assert dev_info["specs_json"] == {"ram": "6GB", "battery_design_mah": 3200}

    # Kiểm tra tóm tắt kiểm định & tình trạng pin ưu tiên đầu trang
    summary = data["inspection_summary"]
    assert summary["overall_score"] == 96
    assert summary["overall_grade"] == "B"
    assert summary["is_locked"] is True
    assert summary["locked_at"] is not None
    assert summary["final_retail_price"] == "15990000.00"
    assert summary["recommended_warranty_months"] == 6
    assert summary["battery_status"] == "REPLACED_NEW"
    assert summary["battery_replaced"] is True
    assert "100%" in summary["battery_health_note"]
    assert summary["total_criteria_count"] == 25
    assert summary["passed_criteria_count"] == 23
    assert summary["replaced_criteria_count"] == 1
    assert summary["degraded_criteria_count"] == 1

    # Kiểm tra lịch sử thay thế (không lộ giá vốn hay nhân sự)
    replacements = data["replacement_history"]
    assert len(replacements) == 1
    assert replacements[0]["criteria_id"] == "CK08"
    assert replacements[0]["quantity"] == 1
    assert "unit_cost_snapshot" not in replacements[0]
    assert "approved_by" not in replacements[0]
    assert "replaced_by" not in replacements[0]

    # Kiểm tra bảo hành chưa kích hoạt (máy đang niêm yết)
    warranty_pre = data["electronic_warranty"]
    assert warranty_pre["status"] == "NOT_ACTIVATED"
    assert warranty_pre["warranty_months"] == 6
    assert warranty_pre["start_date"] is None
    assert warranty_pre["end_date"] is None
    assert warranty_pre["repair_count"] == 0

    # Kiểm tra đủ 25 hạng mục & 4 ảnh góc đúng thứ tự
    details = data["inspection_details"]
    assert len(details) == 25
    assert [d["display_order"] for d in details] == list(range(1, 26))
    ck08_item = details[7]
    assert ck08_item["was_replaced"] is True
    assert ck08_item["deducted_points"] == 0

    images = data["device_images"]
    assert [img["image_type"] for img in images] == [
        "FRONT",
        "BACK",
        "LEFT_EDGE",
        "RIGHT_EDGE",
    ]

    # 2. Gắn thêm hóa đơn bán lẻ + người mua (có PII) & 1 phiếu bảo hành đã đóng
    buyer_id = generate_uuid_str()
    buyer_pii = {
        "full_name": "Trần Thị Khách Mua",
        "phone_number": "0911223344",
        "cccd_number": "002095556677",
        "address": "99 Phố Huế, Hai Bà Trưng, Hà Nội",
    }
    with session_factory() as db:
        sales_user = db.scalar(select(User).where(User.username == "salesperson"))
        tech_user = db.scalar(select(User).where(User.username == "technician"))
        assert sales_user is not None and tech_user is not None

        buyer = Customer(
            customer_id=buyer_id,
            full_name=buyer_pii["full_name"],
            phone_number=buyer_pii["phone_number"],
            cccd_number=buyer_pii["cccd_number"],
            customer_type=CustomerType.BUYER.value,
            address=buyer_pii["address"],
        )
        db.add(buyer)
        db.flush()

        start_d = date.today() - timedelta(days=10)
        end_d = date.today() + timedelta(days=170)
        invoice = SalesInvoice(
            invoice_id=generate_uuid_str(),
            invoice_code="HD-20261207-0001",
            device_id=device_id,
            buyer_id=buyer_id,
            salesperson_id=sales_user.user_id,
            sale_price=Decimal("15990000.00"),
            payment_method=PaymentMethod.BANK_TRANSFER.value,
            warranty_months=6,
            warranty_start_date=start_d,
            warranty_end_date=end_d,
        )
        db.add(invoice)
        db.flush()

        ticket = WarrantyTicket(
            ticket_id=generate_uuid_str(),
            ticket_code="BH-20261207-0001",
            device_id=device_id,
            invoice_id=invoice.invoice_id,
            received_by=sales_user.user_id,
            technician_id=tech_user.user_id,
            issue_description="Loa ngoài có tiếng rè nhẹ khi bật tối đa",
            ticket_status=WarrantyTicketStatus.COMPLETED.value,
            resolution_note="Đã vệ sinh màng loa và kiểm tra âm thanh đạt chuẩn",
            closed_at=datetime.now(UTC).replace(tzinfo=None),
        )
        db.add(ticket)

        db_device = db.get(Device, device_id)
        assert db_device is not None
        db_device.status = DeviceStatus.SOLD.value
        db.commit()

    res_sold = client.get(f"/api/v1/public/trace/{qr_code}")
    assert res_sold.status_code == 200
    sold_body = res_sold.json()
    sold_data = sold_body["data"]
    assert sold_data["device_status"] == "SOLD"
    assert sold_data["electronic_warranty"]["status"] == "ACTIVE"
    assert sold_data["electronic_warranty"]["warranty_months"] == 6
    assert sold_data["electronic_warranty"]["repair_count"] == 1
    assert len(sold_data["electronic_warranty"]["warranty_history"]) == 1
    assert (
        sold_data["electronic_warranty"]["warranty_history"][0]["resolution_note"]
        == "Đã vệ sinh màng loa và kiểm tra âm thanh đạt chuẩn"
    )

    # 3. KIỂM CHỨNG ĐỆ QUY TUYỆT ĐỐI 0 PII (BR-06) trên cả payload trước và sau bán
    for checked_body in (body, sold_body):
        all_keys = _collect_all_keys(checked_body)
        leaked_keys = all_keys.intersection(FORBIDDEN_PII_KEYS)
        assert not leaked_keys, f"Rò rỉ khóa PII trên endpoint công khai: {leaked_keys}"

        raw_json = json.dumps(checked_body, ensure_ascii=False)
        for sensitive_val in (
            seller_pii["full_name"],
            seller_pii["phone_number"],
            seller_pii["cccd_number"],
            seller_pii["address"],
            buyer_pii["full_name"],
            buyer_pii["phone_number"],
            buyer_pii["cccd_number"],
            buyer_pii["address"],
            seller_id,
            buyer_id,
            imei_1,
            "0999888777",
            "Chuỗi PII trong specs",
        ):
            assert sensitive_val not in raw_json, f"Rò rỉ giá trị nhạy cảm: {sensitive_val}"


def test_rdl_07_us_002_tc_02_fake_invalid_and_unlocked_qr_returns_404(
    be026_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """RDL-07-US-002-TC-02: Token giả, sai định dạng hoặc máy chưa khóa đều trả HTTP 404."""
    client, session_factory = be026_context
    sales_headers = _login_headers(client, "salesperson", "Sales@123")

    # 1. Token giả ngắn, token sai định dạng hex 64 ký tự, token hợp lệ nhưng không tồn tại
    for bad_token in ("fake-token", "Z" * 64, "a" * 64, "12345"):
        res = client.get(f"/api/v1/public/trace/{bad_token}")
        assert res.status_code == 404
        body = res.json()
        assert body["success"] is False
        assert body["code"] == 404
        assert "Không tìm thấy hồ sơ thiết bị hợp lệ" in body["message"]

    # 2. Máy chưa được khóa bất biến dù có gán qr_code trong DB -> vẫn trả 404
    recv = client.post(
        "/api/v1/devices/receive",
        json={
            "model_id": "mdl-apple-ip14pro-256",
            "imei_1": "353966666600009",
            "seller": {"full_name": "Khách Test", "phone_number": "0900112233"},
        },
        headers=sales_headers,
    )
    assert recv.status_code == 201
    unlocked_device_id = recv.json()["data"]["device_id"]
    manual_token = QRPassportService.generate_token()

    with session_factory() as db:
        dev = db.get(Device, unlocked_device_id)
        assert dev is not None
        dev.qr_code = manual_token
        db.commit()

    unlocked_res = client.get(f"/api/v1/public/trace/{manual_token}")
    assert unlocked_res.status_code == 404
    assert "Không tìm thấy hồ sơ thiết bị hợp lệ" in unlocked_res.json()["message"]
