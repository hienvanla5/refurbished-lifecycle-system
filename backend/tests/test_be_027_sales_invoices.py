from collections.abc import Generator
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from decimal import Decimal
from pathlib import Path
from threading import Barrier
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
from app.models import AuditLog, Customer, CustomerType, Device, ImageType, SalesInvoice
from app.services.sales_service import SalesService

VALID_JPEG_BYTES = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xd9"
FORBIDDEN_PUBLIC_PII_KEYS = frozenset(
    {"full_name", "phone_number", "cccd_number", "address", "seller_id", "buyer_id"}
)


def _assert_no_forbidden_keys(payload: Any) -> None:
    if isinstance(payload, dict):
        for key, value in payload.items():
            assert key not in FORBIDDEN_PUBLIC_PII_KEYS, f"Rò rỉ khóa PII '{key}'"
            _assert_no_forbidden_keys(value)
    elif isinstance(payload, list):
        for item in payload:
            _assert_no_forbidden_keys(item)


@pytest.fixture
def be027_context(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[tuple[TestClient, sessionmaker[Session]]]:
    """Tạo TestClient kết nối PostgreSQL tạm đã migrate & seed phục vụ test BE-027."""
    upload_dir = tmp_path / "uploads"
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(upload_dir))

    base_url = make_url(settings.DATABASE_URL)
    admin_url = base_url.set(database="postgres")
    temp_db_name = f"test_be027_{uuid4().hex[:12]}"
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
    mark_ready: bool = True,
) -> dict[str, Any]:
    """Đưa thiết bị qua vòng đời tiếp nhận -> kiểm định -> (thay) -> khóa -> (sẵn sàng bán)."""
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
            "client_offline_id": f"be027-{imei_1}",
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
            comp = client.post(
                f"/api/v1/inspections/{record_id}/complete-refurbish",
                json={"note": "Thay linh kiện hoàn tất và đo kiểm đạt chuẩn"},
                headers=tech_headers,
            )
            assert comp.status_code == 200

    qr_code = None
    if lock_price is not None:
        lock_res = client.post(
            f"/api/v1/inspections/{record_id}/lock",
            json={"final_retail_price": lock_price, "note": "Chốt giá niêm yết"},
            headers=admin_headers,
        )
        assert lock_res.status_code == 200
        qr_code = lock_res.json()["data"]["qr_code"]

        if mark_ready:
            ready_res = client.post(
                f"/api/v1/devices/{device_id}/mark-ready",
                json={"note": "Đã dán tem QR"},
                headers=sales_headers,
            )
            assert ready_res.status_code == 200

    return {
        "device_id": device_id,
        "seller_id": seller_id,
        "record_id": record_id,
        "qr_code": qr_code,
    }


def test_rdl_08_us_001_tc_01_create_invoices_and_auto_warranty_by_grade_abc(
    be027_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """RDL-08-US-001-TC-01: Bán máy READY_FOR_SALE Hạng A/B/C kích hoạt BH 12/6/3 tháng & SOLD."""
    client, session_factory = be027_context
    sales_headers = _login_headers(client, "salesperson", "Sales@123")
    tech_headers = _login_headers(client, "technician", "Tech@123")
    admin_headers = _login_headers(client, "admin", "Admin@123")

    # 1. Hạng A (Score 96, không thay thế -> BH 12 tháng)
    dev_a = _prepare_device(
        client,
        sales_headers,
        tech_headers,
        admin_headers,
        imei_1="353988000000001",
        overrides={"CK01": {"result_status": "DEGRADED", "deducted_points": 4}},
        lock_price=18500000.0,
        mark_ready=True,
    )
    res_a = client.post(
        "/api/v1/sales/invoices",
        json={
            "device_id": dev_a["device_id"],
            "payment_method": "BANK_TRANSFER",
            "buyer": {
                "full_name": "Lê Minh Khang",
                "phone_number": "0988777666",
                "cccd_number": "001201008899",
                "address": "45 Cầu Giấy, Hà Nội",
            },
            "note": "Khách chuyển khoản đủ",
        },
        headers=sales_headers,
    )
    assert res_a.status_code == 201
    inv_a = res_a.json()["data"]
    assert inv_a["invoice_code"].startswith("INV-")
    assert inv_a["device_status"] == "SOLD"
    assert inv_a["overall_grade"] == "A"
    assert inv_a["warranty_months"] == 12
    assert Decimal(str(inv_a["sale_price"])) == Decimal("18500000.00")
    assert inv_a["payment_method"] == "BANK_TRANSFER"
    assert inv_a["warranty_start_date"] == date.today().isoformat()
    assert (
        inv_a["warranty_end_date"]
        == SalesService.add_calendar_months(date.today(), 12).isoformat()
    )
    assert inv_a["is_within_warranty"] is True
    # Masking PII người mua (BR-06, NFR-03)
    assert inv_a["buyer"]["full_name"] == "Lê Minh Khang"
    assert inv_a["buyer"]["masked_phone_number"].endswith("7666")
    assert "0988777666" not in str(inv_a)
    assert "001201008899" not in str(inv_a)
    assert "45 Cầu Giấy" not in str(inv_a)

    # 2. Hạng B (Score 92 sau thay Pin CK08 -> BH 6 tháng), tái sử dụng buyer_id từng là SELLER
    dev_b = _prepare_device(
        client,
        sales_headers,
        tech_headers,
        admin_headers,
        imei_1="353988000000002",
        overrides={
            "CK01": {"result_status": "DEGRADED", "deducted_points": 4},
            "CK08": {
                "result_status": "FAIL_REPLACE",
                "deducted_points": 8,
                "suggested_part_id": "part-bat-ip14p-01",
            },
        },
        approve_parts=True,
        complete_refurbish=True,
        lock_price=16900000.0,
        mark_ready=True,
    )
    res_b = client.post(
        "/api/v1/sales/invoices",
        json={
            "device_id": dev_b["device_id"],
            "buyer_id": dev_b["seller_id"],
            "payment_method": "CASH",
            "sale_price": "16500000.00",
        },
        headers=admin_headers,
    )
    assert res_b.status_code == 201
    inv_b = res_b.json()["data"]
    assert inv_b["overall_grade"] == "B"
    assert inv_b["warranty_months"] == 6
    assert Decimal(str(inv_b["sale_price"])) == Decimal("16500000.00")
    assert inv_b["buyer"]["customer_type"] == CustomerType.BOTH.value
    assert (
        inv_b["warranty_end_date"]
        == SalesService.add_calendar_months(date.today(), 6).isoformat()
    )

    # 3. Hạng C (Score 70, trừ 30 điểm hao mòn -> BH 3 tháng)
    dev_c = _prepare_device(
        client,
        sales_headers,
        tech_headers,
        admin_headers,
        imei_1="353988000000003",
        overrides={
            "CK01": {"result_status": "DEGRADED", "deducted_points": 5},
            "CK02": {"result_status": "DEGRADED", "deducted_points": 3},
            "CK04": {"result_status": "DEGRADED", "deducted_points": 15},
            "CK08": {"result_status": "DEGRADED", "deducted_points": 7},
        },
        lock_price=12500000.0,
        mark_ready=True,
    )
    res_c = client.post(
        "/api/v1/sales/invoices",
        json={
            "device_id": dev_c["device_id"],
            "payment_method": "CARD",
            "buyer": {
                "full_name": "Trần Bảo Ngọc",
                "phone_number": "0912334455",
            },
        },
        headers=sales_headers,
    )
    assert res_c.status_code == 201
    inv_c = res_c.json()["data"]
    assert inv_c["overall_grade"] == "C"
    assert inv_c["warranty_months"] == 3
    assert (
        inv_c["warranty_end_date"]
        == SalesService.add_calendar_months(date.today(), 3).isoformat()
    )

    # 4. Kiểm tra trang công khai /public/trace/{qr_code} hiển thị bảo hành ACTIVE & 0 PII
    trace_a = client.get(f"/api/v1/public/trace/{dev_a['qr_code']}")
    assert trace_a.status_code == 200
    trace_data = trace_a.json()["data"]
    _assert_no_forbidden_keys(trace_data)
    assert trace_data["device_status"] == "SOLD"
    assert trace_data["electronic_warranty"]["status"] == "ACTIVE"
    assert trace_data["electronic_warranty"]["warranty_months"] == 12
    assert trace_data["electronic_warranty"]["start_date"] == date.today().isoformat()
    assert trace_data["electronic_warranty"]["repair_count"] == 0
    assert "Lê Minh Khang" not in str(trace_data)
    assert "0988777666" not in str(trace_data)

    # 5. Kiểm tra AuditLog & không lặp đôi sự kiện DEVICE_SOLD trong timeline chi tiết
    detail_a = client.get(f"/api/v1/devices/{dev_a['device_id']}", headers=sales_headers)
    assert detail_a.status_code == 200
    timeline_types = [ev["event_type"] for ev in detail_a.json()["data"]["timeline"]]
    assert timeline_types.count("DEVICE_SOLD") == 1
    assert "SALE_INVOICE_CREATE" not in timeline_types

    with session_factory() as db:
        logs = list(
            db.scalars(
                select(AuditLog).where(
                    AuditLog.action == "SALE_INVOICE_CREATE",
                    AuditLog.entity_id == inv_a["invoice_id"],
                )
            ).all()
        )
        assert len(logs) == 1
        buyer_b = db.get(Customer, dev_b["seller_id"])
        assert buyer_b is not None and buyer_b.customer_type == CustomerType.BOTH.value


def test_rdl_08_us_001_tc_02_reject_invalid_device_status_and_duplicate_sale(
    be027_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """RDL-08-US-001-TC-02: Chặn HTTP 409 khi máy ở LOCKED, REFURBISHING hoặc đã SOLD."""
    client, session_factory = be027_context
    sales_headers = _login_headers(client, "salesperson", "Sales@123")
    tech_headers = _login_headers(client, "technician", "Tech@123")
    admin_headers = _login_headers(client, "admin", "Admin@123")

    # Ca 1: Thiết bị mới ở trạng thái LOCKED (chưa mark-ready)
    dev_locked = _prepare_device(
        client,
        sales_headers,
        tech_headers,
        admin_headers,
        imei_1="353988000000011",
        lock_price=17900000.0,
        mark_ready=False,
    )
    res_locked = client.post(
        "/api/v1/sales/invoices",
        json={
            "device_id": dev_locked["device_id"],
            "payment_method": "CASH",
            "buyer": {"full_name": "Nguyễn Văn A", "phone_number": "0901234567"},
        },
        headers=sales_headers,
    )
    assert res_locked.status_code == 409
    assert res_locked.json()["success"] is False

    # Ca 2: Thiết bị đang REFURBISHING
    dev_ref = _prepare_device(
        client,
        sales_headers,
        tech_headers,
        admin_headers,
        imei_1="353988000000012",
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
        mark_ready=False,
    )
    res_ref = client.post(
        "/api/v1/sales/invoices",
        json={
            "device_id": dev_ref["device_id"],
            "payment_method": "CASH",
            "buyer": {"full_name": "Nguyễn Văn B", "phone_number": "0901234568"},
        },
        headers=sales_headers,
    )
    assert res_ref.status_code == 409

    # Ca 3: Máy READY_FOR_SALE bán lần 1 thành công, lần 2 chặn HTTP 409
    dev_ready = _prepare_device(
        client,
        sales_headers,
        tech_headers,
        admin_headers,
        imei_1="353988000000013",
        lock_price=17500000.0,
        mark_ready=True,
    )
    first = client.post(
        "/api/v1/sales/invoices",
        json={
            "device_id": dev_ready["device_id"],
            "payment_method": "CASH",
            "buyer": {"full_name": "Khách 1", "phone_number": "0901112233"},
        },
        headers=sales_headers,
    )
    assert first.status_code == 201

    second = client.post(
        "/api/v1/sales/invoices",
        json={
            "device_id": dev_ready["device_id"],
            "payment_method": "BANK_TRANSFER",
            "buyer": {"full_name": "Khách 2", "phone_number": "0902223344"},
        },
        headers=sales_headers,
    )
    assert second.status_code == 409

    # Máy ở LOCKED vẫn giữ nguyên LOCKED, tổng hóa đơn đúng 1
    with session_factory() as db:
        locked_db = db.get(Device, dev_locked["device_id"])
        assert locked_db is not None and locked_db.status == "LOCKED"
        invoices_count = len(list(db.scalars(select(SalesInvoice)).all()))
        assert invoices_count == 1


def test_be_027_calendar_months_rbac_validation_and_list_detail(
    be027_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """BE-027: Kiểm tra cộng tháng cuối tháng, RBAC 401/403, validation 422 và GET list/detail."""
    # Kiểm tra ngày biên cuối tháng & năm nhuận
    assert SalesService.add_calendar_months(date(2026, 1, 31), 3) == date(2026, 4, 30)
    assert SalesService.add_calendar_months(date(2028, 2, 29), 12) == date(2029, 2, 28)
    assert SalesService.add_calendar_months(date(2026, 8, 31), 6) == date(2027, 2, 28)

    client, _ = be027_context
    sales_headers = _login_headers(client, "salesperson", "Sales@123")
    tech_headers = _login_headers(client, "technician", "Tech@123")
    admin_headers = _login_headers(client, "admin", "Admin@123")

    dev = _prepare_device(
        client,
        sales_headers,
        tech_headers,
        admin_headers,
        imei_1="353988000000021",
        lock_price=16800000.0,
        mark_ready=True,
    )

    # Không JWT -> 401
    assert client.get("/api/v1/sales/invoices").status_code == 401

    # Technician -> 403
    assert client.get("/api/v1/sales/invoices", headers=tech_headers).status_code == 403
    assert (
        client.post(
            "/api/v1/sales/invoices",
            json={
                "device_id": dev["device_id"],
                "payment_method": "CASH",
                "buyer": {"full_name": "Khách Test", "phone_number": "0909998887"},
            },
            headers=tech_headers,
        ).status_code
        == 403
    )

    # Giá âm hoặc thiếu buyer -> 422
    neg_price = client.post(
        "/api/v1/sales/invoices",
        json={
            "device_id": dev["device_id"],
            "payment_method": "CASH",
            "sale_price": "-100000",
            "buyer": {"full_name": "Khách Test", "phone_number": "0909998887"},
        },
        headers=sales_headers,
    )
    assert neg_price.status_code == 422

    missing_buyer = client.post(
        "/api/v1/sales/invoices",
        json={"device_id": dev["device_id"], "payment_method": "CASH"},
        headers=sales_headers,
    )
    assert missing_buyer.status_code == 422

    # Tạo thành công và tra cứu list/detail
    created = client.post(
        "/api/v1/sales/invoices",
        json={
            "device_id": dev["device_id"],
            "payment_method": "BANK_TRANSFER",
            "buyer": {"full_name": "Hoàng Gia Huy", "phone_number": "0933445566"},
        },
        headers=sales_headers,
    )
    assert created.status_code == 201
    invoice_id = created.json()["data"]["invoice_id"]
    invoice_code = created.json()["data"]["invoice_code"]

    list_res = client.get(
        "/api/v1/sales/invoices",
        params={"search": invoice_code, "payment_method": "BANK_TRANSFER"},
        headers=admin_headers,
    )
    assert list_res.status_code == 200
    list_data = list_res.json()["data"]
    assert list_data["total"] == 1
    assert Decimal(str(list_data["total_revenue"])) == Decimal("16800000.00")
    assert list_data["items"][0]["invoice_id"] == invoice_id

    detail_res = client.get(f"/api/v1/sales/invoices/{invoice_id}", headers=sales_headers)
    assert detail_res.status_code == 200
    assert detail_res.json()["data"]["invoice_code"] == invoice_code

    not_found_res = client.get(
        "/api/v1/sales/invoices/nonexistent",
        headers=sales_headers,
    )
    assert not_found_res.status_code == 404


def test_be_027_concurrent_invoice_creation_single_winner(
    be027_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """BE-027: 2 luồng cùng bán 1 máy READY_FOR_SALE -> SELECT FOR UPDATE chỉ cho [201, 409]."""
    client, session_factory = be027_context
    sales_headers = _login_headers(client, "salesperson", "Sales@123")
    tech_headers = _login_headers(client, "technician", "Tech@123")
    admin_headers = _login_headers(client, "admin", "Admin@123")

    dev = _prepare_device(
        client,
        sales_headers,
        tech_headers,
        admin_headers,
        imei_1="353988000000031",
        lock_price=18200000.0,
        mark_ready=True,
    )

    barrier = Barrier(2)

    def _sell(idx: int) -> int:
        barrier.wait()
        res = client.post(
            "/api/v1/sales/invoices",
            json={
                "device_id": dev["device_id"],
                "payment_method": "CASH",
                "buyer": {
                    "full_name": f"Khách đồng thời {idx}",
                    "phone_number": f"090888000{idx}",
                },
            },
            headers=sales_headers,
        )
        return res.status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        statuses = sorted(list(executor.map(_sell, [1, 2])))

    assert statuses == [201, 409]
    with session_factory() as db:
        invoices = list(
            db.scalars(
                select(SalesInvoice).where(SalesInvoice.device_id == dev["device_id"])
            ).all()
        )
        assert len(invoices) == 1
