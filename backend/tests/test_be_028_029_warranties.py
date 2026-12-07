from collections.abc import Generator
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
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
from app.core.security import hash_password
from app.db.seed import seed_base_data
from app.db.seed_inventory import seed_early_inventory_data
from app.db.session import get_db
from app.main import create_app
from app.models import (
    Device,
    ImageType,
    SalesInvoice,
    User,
    UserRole,
    WarrantyTicket,
)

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
def be028_context(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[tuple[TestClient, sessionmaker[Session]]]:
    """Tạo TestClient kết nối PostgreSQL tạm đã migrate & seed phục vụ test BE-028/029."""
    upload_dir = tmp_path / "uploads"
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(upload_dir))

    base_url = make_url(settings.DATABASE_URL)
    admin_url = base_url.set(database="postgres")
    temp_db_name = f"test_be028_{uuid4().hex[:12]}"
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
        # Thêm Kỹ thuật viên thứ 2 để kiểm thử phân công và khóa đụng độ giữa 2 thợ
        second_tech = User(
            user_id="usr-tech-002",
            username="technician2",
            password_hash=hash_password("Tech2@123"),
            full_name="Phạm Quốc Bảo",
            role=UserRole.TECHNICIAN.value,
            is_active=True,
        )
        seed_session.add(second_tech)
        seed_session.commit()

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


def _build_25_details() -> list[dict]:
    return [
        {"criteria_id": f"CK{idx:02d}", "result_status": "PASS", "deducted_points": 0}
        for idx in range(1, 26)
    ]


def _prepare_sold_device(
    client: TestClient,
    sales_headers: dict[str, str],
    tech_headers: dict[str, str],
    admin_headers: dict[str, str],
    *,
    imei_1: str,
) -> dict[str, Any]:
    """Đưa thiết bị trọn vòng đời tới SOLD có hóa đơn và bảo hành điện tử."""
    recv = client.post(
        "/api/v1/devices/receive",
        json={
            "model_id": "mdl-apple-ip14pro-256",
            "imei_1": imei_1,
            "color": "Titan tự nhiên",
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
    receipt_code = recv.json()["data"]["receipt_code"]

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
            "client_offline_id": f"be028-{imei_1}",
            "details": _build_25_details(),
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
    lock_res = client.post(
        f"/api/v1/inspections/{record_id}/lock",
        json={"final_retail_price": 17900000.0},
        headers=admin_headers,
    )
    assert lock_res.status_code == 200
    qr_code = lock_res.json()["data"]["qr_code"]

    assert (
        client.post(f"/api/v1/devices/{device_id}/mark-ready", headers=sales_headers).status_code
        == 200
    )

    sale_res = client.post(
        "/api/v1/sales/invoices",
        json={
            "device_id": device_id,
            "payment_method": "BANK_TRANSFER",
            "buyer": {
                "full_name": "Đỗ Hải Đăng",
                "phone_number": "0966554433",
                "cccd_number": "001199004455",
            },
        },
        headers=sales_headers,
    )
    assert sale_res.status_code == 201
    inv = sale_res.json()["data"]
    return {
        "device_id": device_id,
        "receipt_code": receipt_code,
        "imei_1": imei_1,
        "qr_code": qr_code,
        "invoice_id": inv["invoice_id"],
        "invoice_code": inv["invoice_code"],
    }


def test_rdl_08_us_002_tc_01_lookup_imei_qr_and_create_ticket_with_technician(
    be028_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """RDL-08-US-002-TC-01: Tra cứu IMEI/QR/URL, tạo phiếu BH gán thợ + ảnh -> IN_WARRANTY."""
    client, _ = be028_context
    sales_headers = _login_headers(client, "salesperson", "Sales@123")
    tech_headers = _login_headers(client, "technician", "Tech@123")
    admin_headers = _login_headers(client, "admin", "Admin@123")

    sold = _prepare_sold_device(
        client, sales_headers, tech_headers, admin_headers, imei_1="353999000000001"
    )

    # Lấy danh sách kỹ thuật viên hoạt động
    techs_res = client.get("/api/v1/warranties/technicians", headers=sales_headers)
    assert techs_res.status_code == 200
    tech_items = techs_res.json()["data"]["items"]
    assert len(tech_items) >= 2
    tech2 = next(item for item in tech_items if item["user_id"] == "usr-tech-002")

    # Tra cứu bằng IMEI, mã QR thô, URL /trace/<token> và mã hóa đơn INV-...
    for q in (
        sold["imei_1"],
        sold["qr_code"],
        f"https://shop.example.com/trace/{sold['qr_code']}",
        sold["invoice_code"],
    ):
        lk = client.get("/api/v1/warranties/lookup", params={"query": q}, headers=sales_headers)
        assert lk.status_code == 200
        data = lk.json()["data"]
        assert data["device_id"] == sold["device_id"]
        assert data["warranty_status"] == "ACTIVE"
        assert data["is_within_warranty"] is True
        assert data["can_create_ticket"] is True
        assert data["sales_invoice"]["warranty_months"] == 12
        assert data["sales_invoice"]["buyer"]["masked_phone_number"].endswith("4433")
        assert "0966554433" not in str(data)

    # Tải ảnh tiếp nhận bảo hành (WARRANTY_INTAKE) rồi lập phiếu có gán kỹ thuật viên
    up = client.post(
        f"/api/v1/devices/{sold['device_id']}/images",
        data={"image_type": ImageType.WARRANTY_INTAKE.value},
        files={"file": ("warranty_intake.jpg", VALID_JPEG_BYTES, "image/jpeg")},
        headers=sales_headers,
    )
    assert up.status_code == 201
    intake_url = up.json()["data"]["image"]["image_url"]

    create_res = client.post(
        "/api/v1/warranties/tickets",
        json={
            "device_id": sold["device_id"],
            "issue_description": "Loa ngoài bị rè khi nghe nhạc trên 70%, máy không cấn móp",
            "technician_id": tech2["user_id"],
            "intake_image_url": intake_url,
        },
        headers=sales_headers,
    )
    assert create_res.status_code == 201
    ticket = create_res.json()["data"]
    assert ticket["ticket_code"].startswith("WAR-")
    assert ticket["ticket_status"] == "RECEIVED"
    assert ticket["device_status"] == "IN_WARRANTY"
    assert ticket["technician_id"] == "usr-tech-002"
    assert ticket["technician_name"] == "Phạm Quốc Bảo"
    assert ticket["intake_image_url"] == intake_url
    assert ticket["allowed_next_statuses"] == ["DIAGNOSING", "REJECTED"]

    # Trang công khai /public/trace/{qr_code} phản ánh ngay IN_WARRANTY và 0 PII
    trace = client.get(f"/api/v1/public/trace/{sold['qr_code']}")
    assert trace.status_code == 200
    trace_data = trace.json()["data"]
    _assert_no_forbidden_keys(trace_data)
    assert trace_data["device_status"] == "IN_WARRANTY"
    assert trace_data["electronic_warranty"]["status"] == "IN_WARRANTY"
    assert trace_data["electronic_warranty"]["repair_count"] == 1
    assert "Đỗ Hải Đăng" not in str(trace_data)


def test_rdl_08_us_002_tc_02_block_duplicate_open_warranty_ticket_and_race(
    be028_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """RDL-08-US-002-TC-02: Chặn mở trùng phiếu BH đang mở (HTTP 409) kể cả 2 request đồng thời."""
    client, session_factory = be028_context
    sales_headers = _login_headers(client, "salesperson", "Sales@123")
    tech_headers = _login_headers(client, "technician", "Tech@123")
    admin_headers = _login_headers(client, "admin", "Admin@123")

    sold = _prepare_sold_device(
        client, sales_headers, tech_headers, admin_headers, imei_1="353999000000002"
    )

    # 1. Tranh chấp 2 request tạo phiếu đồng thời -> đúng [201, 409]
    barrier = Barrier(2)

    def _create_concurrent(idx: int) -> int:
        barrier.wait()
        res = client.post(
            "/api/v1/warranties/tickets",
            json={
                "device_id": sold["device_id"],
                "issue_description": f"Màn hình nhấp nháy nhẹ lần gửi đồng thời {idx}",
            },
            headers=sales_headers,
        )
        return res.status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        codes = sorted(list(executor.map(_create_concurrent, [1, 2])))
    assert codes == [201, 409]

    # 2. Chuyển phiếu sang DIAGNOSING rồi tiếp tục thử mở phiếu thứ 2 -> 409
    list_res = client.get(
        "/api/v1/warranties/tickets",
        params={"device_id": sold["device_id"]},
        headers=tech_headers,
    )
    assert list_res.status_code == 200
    ticket_id = list_res.json()["data"]["items"][0]["ticket_id"]

    diag = client.patch(
        f"/api/v1/warranties/tickets/{ticket_id}/status",
        json={"ticket_status": "DIAGNOSING"},
        headers=tech_headers,
    )
    assert diag.status_code == 200

    dup = client.post(
        "/api/v1/warranties/tickets",
        json={
            "device_id": sold["device_id"],
            "issue_description": "Thử mở trùng phiếu thứ 2 khi đang kiểm tra lỗi",
        },
        headers=admin_headers,
    )
    assert dup.status_code == 409

    lk = client.get(
        "/api/v1/warranties/lookup",
        params={"query": sold["imei_1"]},
        headers=sales_headers,
    )
    assert lk.status_code == 200
    assert lk.json()["data"]["can_create_ticket"] is False
    assert lk.json()["data"]["warranty_status"] == "IN_WARRANTY"
    assert lk.json()["data"]["open_ticket"]["ticket_id"] == ticket_id

    with session_factory() as db:
        count = len(
            list(
                db.scalars(
                    select(WarrantyTicket).where(WarrantyTicket.device_id == sold["device_id"])
                ).all()
            )
        )
        assert count == 1


def test_rdl_08_us_002_tc_03_expired_warranty_lookup_and_reject_free_ticket(
    be028_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """RDL-08-US-002-TC-03: Máy quá warranty_end_date -> cảnh báo hết hạn & chặn mở BH miễn phí."""
    client, session_factory = be028_context
    sales_headers = _login_headers(client, "salesperson", "Sales@123")
    tech_headers = _login_headers(client, "technician", "Tech@123")
    admin_headers = _login_headers(client, "admin", "Admin@123")

    sold = _prepare_sold_device(
        client, sales_headers, tech_headers, admin_headers, imei_1="353999000000003"
    )

    # Đặt hạn bảo hành đã hết từ 15 ngày trước
    past_end = date.today() - timedelta(days=15)
    past_start = past_end - timedelta(days=365)
    with session_factory() as db:
        inv = db.get(SalesInvoice, sold["invoice_id"])
        assert inv is not None
        inv.warranty_start_date = past_start
        inv.warranty_end_date = past_end
        db.commit()

    lk = client.get(
        "/api/v1/warranties/lookup",
        params={"query": sold["imei_1"]},
        headers=sales_headers,
    )
    assert lk.status_code == 200
    lk_data = lk.json()["data"]
    assert lk_data["warranty_status"] == "EXPIRED"
    assert lk_data["is_within_warranty"] is False
    assert lk_data["days_expired"] == 15
    assert lk_data["can_create_ticket"] is False
    assert "dịch vụ" in (lk_data["ineligible_reason"] or "").lower()

    create_expired = client.post(
        "/api/v1/warranties/tickets",
        json={
            "device_id": sold["device_id"],
            "issue_description": "Pin tụt nhanh sau khi đã quá thời hạn bảo hành",
        },
        headers=sales_headers,
    )
    assert create_expired.status_code == 409
    assert "hết hạn bảo hành" in create_expired.json()["message"].lower()


def test_rdl_08_us_003_tc_01_auto_assign_technician_progress_and_close_completed(
    be028_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """RDL-08-US-003-TC-01: Tự nhận phiếu khi DIAGNOSING -> REPAIRING -> COMPLETED & trả về SOLD."""
    client, session_factory = be028_context
    sales_headers = _login_headers(client, "salesperson", "Sales@123")
    tech_headers = _login_headers(client, "technician", "Tech@123")
    tech2_headers = _login_headers(client, "technician2", "Tech2@123")
    admin_headers = _login_headers(client, "admin", "Admin@123")

    sold = _prepare_sold_device(
        client, sales_headers, tech_headers, admin_headers, imei_1="353999000000004"
    )

    # Tạo phiếu không gán kỹ thuật viên (vào hàng chờ)
    created = client.post(
        "/api/v1/warranties/tickets",
        json={
            "device_id": sold["device_id"],
            "issue_description": "Cổng sạc tiếp xúc lỏng, nhận sạc chậm bất thường",
        },
        headers=sales_headers,
    )
    assert created.status_code == 201
    ticket_id = created.json()["data"]["ticket_id"]
    assert created.json()["data"]["technician_id"] is None

    # Technician lọc hàng chờ chưa gán
    queue = client.get(
        "/api/v1/warranties/tickets",
        params={"unassigned_only": True, "open_only": True},
        headers=tech_headers,
    )
    assert queue.status_code == 200
    assert queue.json()["data"]["total"] == 1
    assert queue.json()["data"]["unassigned_count"] == 1

    # Technician 1 tự nhận chuyển sang DIAGNOSING -> tự động gán technician_id
    step1 = client.patch(
        f"/api/v1/warranties/tickets/{ticket_id}/status",
        json={
            "ticket_status": "DIAGNOSING",
            "resolution_note": "Đang đo dòng cổng sạc và kiểm tra chân tiếp xúc",
        },
        headers=tech_headers,
    )
    assert step1.status_code == 200
    step1_data = step1.json()["data"]
    assert step1_data["ticket_status"] == "DIAGNOSING"
    assert step1_data["technician_id"] is not None
    assert step1_data["device_status"] == "IN_WARRANTY"

    # Technician 2 không được ghi đè phiếu đã gán cho Technician 1 -> 409
    hijack = client.patch(
        f"/api/v1/warranties/tickets/{ticket_id}/status",
        json={"ticket_status": "REPAIRING"},
        headers=tech2_headers,
    )
    assert hijack.status_code == 409

    # Technician 1 chuyển REPAIRING -> COMPLETED
    step2 = client.patch(
        f"/api/v1/warranties/tickets/{ticket_id}/status",
        json={"ticket_status": "REPAIRING", "resolution_note": "Vệ sinh và hàn lại chân sạc"},
        headers=tech_headers,
    )
    assert step2.status_code == 200
    assert step2.json()["data"]["ticket_status"] == "REPAIRING"

    step3 = client.patch(
        f"/api/v1/warranties/tickets/{ticket_id}/status",
        json={
            "ticket_status": "COMPLETED",
            "resolution_note": "Đã xử lý triệt để cổng sạc và kiểm tra sạc nhanh ổn định",
        },
        headers=tech_headers,
    )
    assert step3.status_code == 200
    step3_data = step3.json()["data"]
    assert step3_data["ticket_status"] == "COMPLETED"
    assert step3_data["closed_at"] is not None
    assert step3_data["device_status"] == "SOLD"
    assert step3_data["allowed_next_statuses"] == []

    # Kiểm tra trạng thái DB & trang công khai /public/trace/{qr_code}
    with session_factory() as db:
        dev_db = db.get(Device, sold["device_id"])
        assert dev_db is not None and dev_db.status == "SOLD"

    trace = client.get(f"/api/v1/public/trace/{sold['qr_code']}")
    assert trace.status_code == 200
    ew = trace.json()["data"]["electronic_warranty"]
    assert ew["status"] == "ACTIVE"
    assert ew["repair_count"] == 1
    assert ew["warranty_history"][0]["ticket_status"] == "COMPLETED"
    assert "cổng sạc" in ew["warranty_history"][0]["resolution_note"].lower()
    assert ew["warranty_history"][0]["closed_at"] is not None

    # Sau khi đóng xong, nếu khách gặp lỗi mới trong hạn BH vẫn mở được phiếu lượt 2 hợp lệ
    second_ticket = client.post(
        "/api/v1/warranties/tickets",
        json={
            "device_id": sold["device_id"],
            "issue_description": "Nút giảm âm lượng phản hồi cứng sau thời gian sử dụng",
        },
        headers=sales_headers,
    )
    assert second_ticket.status_code == 201


def test_rdl_08_us_003_tc_02_reject_user_damage_transitions_and_rbac(
    be028_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """RDL-08-US-003-TC-02: Từ chối BH do lỗi người dùng (REJECTED -> SOLD), chặn nhảy cóc/RBAC."""
    client, _ = be028_context
    sales_headers = _login_headers(client, "salesperson", "Sales@123")
    tech_headers = _login_headers(client, "technician", "Tech@123")
    admin_headers = _login_headers(client, "admin", "Admin@123")

    sold = _prepare_sold_device(
        client, sales_headers, tech_headers, admin_headers, imei_1="353999000000005"
    )

    # Technician không được lập phiếu tiếp nhận tại quầy -> 403
    tech_create = client.post(
        "/api/v1/warranties/tickets",
        json={
            "device_id": sold["device_id"],
            "issue_description": "Thử lập phiếu bảo hành bằng vai trò kỹ thuật viên",
        },
        headers=tech_headers,
    )
    assert tech_create.status_code == 403

    # Tạo phiếu hợp lệ
    created = client.post(
        "/api/v1/warranties/tickets",
        json={
            "device_id": sold["device_id"],
            "issue_description": "Máy tắt nguồn đột ngột không lên màn hình",
        },
        headers=sales_headers,
    )
    assert created.status_code == 201
    ticket_id = created.json()["data"]["ticket_id"]

    # Chặn nhảy cóc RECEIVED -> COMPLETED -> 409
    skip_err = client.patch(
        f"/api/v1/warranties/tickets/{ticket_id}/status",
        json={
            "ticket_status": "COMPLETED",
            "resolution_note": "Cố đóng phiếu mà chưa qua bước kiểm tra lỗi",
        },
        headers=sales_headers,
    )
    assert skip_err.status_code == 409

    # Chặn đóng REJECTED thiếu resolution_note -> 422
    no_note = client.patch(
        f"/api/v1/warranties/tickets/{ticket_id}/status",
        json={"ticket_status": "REJECTED"},
        headers=tech_headers,
    )
    assert no_note.status_code == 422

    # Đóng phiếu REJECTED do rơi vỡ/vào nước -> lưu lý do & trả máy về SOLD
    rej = client.patch(
        f"/api/v1/warranties/tickets/{ticket_id}/status",
        json={
            "ticket_status": "REJECTED",
            "resolution_note": (
                "Phát hiện máy vào nước làm oxy hóa bo mạch và giấy quỳ đổi đỏ; "
                "từ chối bảo hành miễn phí theo điều khoản"
            ),
        },
        headers=tech_headers,
    )
    assert rej.status_code == 200
    rej_data = rej.json()["data"]
    assert rej_data["ticket_status"] == "REJECTED"
    assert rej_data["device_status"] == "SOLD"
    assert rej_data["closed_at"] is not None
    assert "vào nước" in rej_data["resolution_note"].lower()

    # Chặn sửa tiếp phiếu đã đóng -> 409
    reopen = client.patch(
        f"/api/v1/warranties/tickets/{ticket_id}/status",
        json={"ticket_status": "DIAGNOSING"},
        headers=admin_headers,
    )
    assert reopen.status_code == 409
