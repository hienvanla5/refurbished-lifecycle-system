import time
from collections.abc import Generator
from datetime import date, datetime, timedelta
from decimal import Decimal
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
from app.db.session import get_db
from app.main import create_app
from app.models import (
    AuditLog,
    Customer,
    CustomerType,
    Device,
    DeviceImage,
    DeviceStatus,
    ImageType,
    InspectionRecord,
    OverallGrade,
    PaymentMethod,
    ReplacementHistory,
    SalesInvoice,
    SparePart,
    User,
    WarrantyTicket,
    WarrantyTicketStatus,
)
from app.models.common import generate_uuid_str


@pytest.fixture
def devices_query_context() -> Generator[tuple[TestClient, sessionmaker[Session]]]:
    """Tạo TestClient kết nối DB PostgreSQL tạm đã migrate & seed để test BE-014."""
    base_url = make_url(settings.DATABASE_URL)
    admin_url = base_url.set(database="postgres")
    temp_db_name = f"test_be014_{uuid4().hex[:12]}"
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
    return {"Authorization": f"Bearer {res.json()['data']['access_token']}"}


def test_list_devices_filters_all_statuses_search_queue_and_pagination(
    devices_query_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """RDL-02-US-003-TC-01: lọc 9 trạng thái, hàng đợi 4 ảnh TR-01, tìm IMEI/Serial & phân trang."""
    client, session_factory = devices_query_context
    sales_headers = _login_headers(client, "salesperson", "Sales@123")
    tech_headers = _login_headers(client, "technician", "Tech@123")
    admin_headers = _login_headers(client, "admin", "Admin@123")

    base_time = datetime(2026, 12, 1, 8, 0, 0)
    with session_factory() as session:
        sales_user = session.scalar(select(User).where(User.username == "salesperson"))
        assert sales_user is not None

        seller = Customer(
            customer_id=generate_uuid_str(),
            full_name="Nguyễn Thu Hà",
            phone_number="0909123456",
            cccd_number="001099000123",
            customer_type=CustomerType.SELLER.value,
            address="123 Nguyễn Trãi, Hà Nội",
        )
        session.add(seller)
        session.flush()

        all_statuses = list(DeviceStatus)
        created_devices: dict[str, str] = {}
        for idx, st in enumerate(all_statuses):
            dev_id = generate_uuid_str()
            imei_1 = f"3539123456789{idx:02d}"
            imei_2 = f"3539987654321{idx:02d}" if idx == 1 else None
            serial = f"SN-UNIQUE-{idx:02d}"
            dev = Device(
                device_id=dev_id,
                receipt_code=f"REC-20261201-{idx + 1:04d}",
                model_id="mdl-apple-ip14pro-256",
                seller_id=seller.customer_id,
                received_by=sales_user.user_id,
                imei_1=imei_1,
                imei_2=imei_2,
                serial_number=serial,
                color="Space Black",
                status=st.value,
                created_at=base_time + timedelta(minutes=idx),
                updated_at=base_time + timedelta(minutes=idx),
            )
            session.add(dev)
            created_devices[st.value] = dev_id

        # Thêm 1 máy PENDING_INSPECTION thứ 2 chỉ có 2/4 ảnh góc (không được vào queue TR-01)
        incomplete_id = generate_uuid_str()
        incomplete_dev = Device(
            device_id=incomplete_id,
            receipt_code="REC-20261201-0099",
            model_id="mdl-samsung-s23u-256",
            seller_id=seller.customer_id,
            received_by=sales_user.user_id,
            imei_1="353912345678988",
            serial_number="SN-INCOMPLETE",
            status=DeviceStatus.PENDING_INSPECTION.value,
            created_at=base_time + timedelta(minutes=20),
            updated_at=base_time + timedelta(minutes=20),
        )
        session.add(incomplete_dev)
        session.flush()

        # Máy PENDING_INSPECTION đầu tiên có đủ 4 ảnh góc -> ready_for_inspection_queue = True
        ready_dev_id = created_devices[DeviceStatus.PENDING_INSPECTION.value]
        for angle_idx, angle in enumerate(
            (ImageType.LEFT_EDGE, ImageType.FRONT, ImageType.BACK, ImageType.RIGHT_EDGE)
        ):
            session.add(
                DeviceImage(
                    image_id=generate_uuid_str(),
                    device_id=ready_dev_id,
                    image_type=angle.value,
                    image_url=f"/uploads/devices/{ready_dev_id}/{angle.value.lower()}.jpg",
                    uploaded_by=sales_user.user_id,
                    created_at=base_time + timedelta(minutes=30 + angle_idx),
                )
            )

        # Máy thứ 2 mới có 2 ảnh (thiếu BACK, RIGHT_EDGE)
        for angle in (ImageType.FRONT, ImageType.LEFT_EDGE):
            session.add(
                DeviceImage(
                    image_id=generate_uuid_str(),
                    device_id=incomplete_id,
                    image_type=angle.value,
                    image_url=f"/uploads/devices/{incomplete_id}/{angle.value.lower()}.jpg",
                    uploaded_by=sales_user.user_id,
                )
            )
        session.commit()

    # 1. Lọc lần lượt cả 9 trạng thái qua Endpoint GET /api/v1/devices (mỗi vai trò đều đọc được)
    for idx, st in enumerate(DeviceStatus):
        res = client.get(
            "/api/v1/devices",
            params={"status": st.value},
            headers=sales_headers if idx % 2 == 0 else admin_headers,
        )
        assert res.status_code == 200
        body = res.json()
        assert body["success"] is True
        expected_count = 2 if st == DeviceStatus.PENDING_INSPECTION else 1
        assert body["data"]["total"] == expected_count
        assert all(item["status"] == st.value for item in body["data"]["items"])

    # 2. Lọc hàng đợi kiểm định TR-01: chỉ trả máy PENDING_INSPECTION có đủ 4 ảnh góc
    queue_res = client.get(
        "/api/v1/devices",
        params={"ready_for_inspection_queue": "true"},
        headers=tech_headers,
    )
    assert queue_res.status_code == 200
    queue_data = queue_res.json()["data"]
    assert queue_data["total"] == 1
    queue_item = queue_data["items"][0]
    assert queue_item["device_id"] == ready_dev_id
    assert queue_item["has_required_images"] is True
    assert queue_item["ready_for_inspection_queue"] is True
    assert queue_item["thumbnail_url"] == f"/uploads/devices/{ready_dev_id}/front.jpg"

    # 3. Tìm kiếm theo IMEI 1, IMEI 2, Serial (case-insensitive), mã phiếu & chống wildcard %_
    assert (
        client.get("/api/v1/devices", params={"search": "353912345678900"}, headers=sales_headers)
        .json()["data"]["total"]
        == 1
    )
    assert (
        client.get("/api/v1/devices", params={"search": "353998765432101"}, headers=sales_headers)
        .json()["data"]["total"]
        == 1
    )
    assert (
        client.get("/api/v1/devices", params={"search": "sn-unique-03"}, headers=sales_headers)
        .json()["data"]["total"]
        == 1
    )
    assert (
        client.get("/api/v1/devices", params={"search": "REC-20261201-0099"}, headers=sales_headers)
        .json()["data"]["total"]
        == 1
    )
    assert (
        client.get("/api/v1/devices", params={"search": "%_"}, headers=sales_headers)
        .json()["data"]["total"]
        == 0
    )

    # 4. Phân trang & hiệu năng (< 200ms cho danh sách 10 thiết bị)
    start_perf = time.perf_counter()
    page1_res = client.get(
        "/api/v1/devices",
        params={"page": 1, "page_size": 4},
        headers=sales_headers,
    )
    elapsed_ms = (time.perf_counter() - start_perf) * 1000
    assert page1_res.status_code == 200
    assert elapsed_ms < 200.0
    p1 = page1_res.json()["data"]
    assert p1["total"] == 10
    assert p1["total_pages"] == 3
    assert len(p1["items"]) == 4

    page3_res = client.get(
        "/api/v1/devices",
        params={"page": 3, "page_size": 4},
        headers=sales_headers,
    )
    assert page3_res.status_code == 200
    assert len(page3_res.json()["data"]["items"]) == 2

    # 5. Không rò rỉ PII gốc trong danh sách
    raw_list_text = page1_res.text
    assert "0909123456" not in raw_list_text
    assert "001099000123" not in raw_list_text
    assert "123 Nguyễn Trãi" not in raw_list_text
    assert "******3456" in raw_list_text


def test_get_device_detail_timeline_across_all_tables_and_masking_pii(
    devices_query_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """RDL-02-US-003-TC-01 & TC-02: tổng hợp timeline 6 bảng & masking PII người bán/mua."""
    client, session_factory = devices_query_context
    sales_headers = _login_headers(client, "salesperson", "Sales@123")
    tech_headers = _login_headers(client, "technician", "Tech@123")

    t0 = datetime(2026, 12, 1, 9, 0, 0)
    dev_id = generate_uuid_str()
    record_id = generate_uuid_str()
    invoice_id = generate_uuid_str()
    ticket_id = generate_uuid_str()
    part_id = generate_uuid_str()

    with session_factory() as session:
        sales_user = session.scalar(select(User).where(User.username == "salesperson"))
        tech_user = session.scalar(select(User).where(User.username == "technician"))
        admin_user = session.scalar(select(User).where(User.username == "admin"))
        assert sales_user is not None and tech_user is not None and admin_user is not None

        seller = Customer(
            customer_id=generate_uuid_str(),
            full_name="Lê Văn Bình",
            phone_number="0909123456",
            cccd_number="001099000123",
            customer_type=CustomerType.SELLER.value,
            address="Số 10 Giải Phóng, Hà Nội",
        )
        buyer = Customer(
            customer_id=generate_uuid_str(),
            full_name="Phạm Minh Châu",
            phone_number="0987654321",
            cccd_number="001088112233",
            customer_type=CustomerType.BUYER.value,
            address="Số 99 Cầu Giấy, Hà Nội",
        )
        session.add_all([seller, buyer])
        session.flush()

        device = Device(
            device_id=dev_id,
            receipt_code="REC-20261201-0001",
            model_id="mdl-apple-ip14pro-256",
            seller_id=seller.customer_id,
            received_by=sales_user.user_id,
            imei_1="353912345678901",
            imei_2="353912345678902",
            serial_number="F2LX9876Q1MN",
            color="Deep Purple",
            qr_code="a" * 64,
            status=DeviceStatus.SOLD.value,
            created_at=t0,
            updated_at=t0 + timedelta(hours=7),
        )
        session.add(device)
        session.flush()

        for idx, angle in enumerate(
            (ImageType.FRONT, ImageType.BACK, ImageType.LEFT_EDGE, ImageType.RIGHT_EDGE)
        ):
            img_id = generate_uuid_str()
            session.add(
                DeviceImage(
                    image_id=img_id,
                    device_id=dev_id,
                    image_type=angle.value,
                    image_url=f"/uploads/devices/{dev_id}/{angle.value.lower()}.jpg",
                    uploaded_by=sales_user.user_id,
                    created_at=t0 + timedelta(minutes=10 + idx),
                )
            )
            session.add(
                AuditLog(
                    log_id=generate_uuid_str(),
                    actor_id=sales_user.user_id,
                    action="DEVICE_IMAGE_UPLOAD",
                    entity_name="device_images",
                    entity_id=img_id,
                    payload_json={
                        "device_id": dev_id,
                        "image_type": angle.value,
                        "image_url": f"/uploads/devices/{dev_id}/{angle.value.lower()}.jpg",
                    },
                    created_at=t0 + timedelta(minutes=10 + idx),
                )
            )

        # AuditLog tiếp nhận (sẽ được gộp vào sự kiện devices để tránh lặp đôi) & START_INSPECTION
        session.add_all(
            [
                AuditLog(
                    log_id=generate_uuid_str(),
                    actor_id=sales_user.user_id,
                    action="DEVICE_RECEIVE",
                    entity_name="devices",
                    entity_id=dev_id,
                    payload_json={"receipt_code": "REC-20261201-0001"},
                    created_at=t0,
                ),
                AuditLog(
                    log_id=generate_uuid_str(),
                    actor_id=tech_user.user_id,
                    action="START_INSPECTION",
                    entity_name="devices",
                    entity_id=dev_id,
                    payload_json={
                        "from_status": "PENDING_INSPECTION",
                        "to_status": "INSPECTING",
                        "phone_number": "0909123456",
                        "address": "Số 10 Giải Phóng, Hà Nội",
                    },
                    created_at=t0 + timedelta(hours=1),
                ),
                AuditLog(
                    log_id=generate_uuid_str(),
                    actor_id=sales_user.user_id,
                    action="DEVICE_MARK_READY",
                    entity_name="devices",
                    entity_id=dev_id,
                    payload_json=None,
                    created_at=t0 + timedelta(hours=5, minutes=30),
                ),
            ]
        )

        part = SparePart(
            part_id=part_id,
            part_code="BAT-IP14P-ORG",
            part_name="Pin iPhone 14 Pro Chính hãng",
            category="BATTERY",
            unit_price=Decimal("1200000.00"),
            stock_quantity=8,
            min_stock_threshold=3,
        )
        session.add(part)
        session.flush()

        record = InspectionRecord(
            record_id=record_id,
            device_id=dev_id,
            technician_id=tech_user.user_id,
            approved_by=admin_user.user_id,
            overall_score=92,
            overall_grade=OverallGrade.A.value,
            total_replacement_cost=Decimal("1200000.00"),
            suggested_price=Decimal("15800000.00"),
            final_retail_price=Decimal("16500000.00"),
            seller_agreed=True,
            is_locked=True,
            locked_at=t0 + timedelta(hours=5),
            created_at=t0 + timedelta(hours=2),
        )
        session.add(record)
        session.flush()

        session.add(
            ReplacementHistory(
                replacement_id=generate_uuid_str(),
                device_id=dev_id,
                record_id=record_id,
                part_id=part_id,
                criteria_id="CK08",
                quantity=1,
                unit_cost_snapshot=Decimal("1200000.00"),
                approved_by=admin_user.user_id,
                replaced_by=tech_user.user_id,
                replaced_at=t0 + timedelta(hours=4),
            )
        )

        session.add(
            SalesInvoice(
                invoice_id=invoice_id,
                invoice_code="INV-20261201-0001",
                device_id=dev_id,
                buyer_id=buyer.customer_id,
                salesperson_id=sales_user.user_id,
                sale_price=Decimal("16500000.00"),
                payment_method=PaymentMethod.BANK_TRANSFER.value,
                warranty_months=12,
                warranty_start_date=date(2026, 12, 1),
                warranty_end_date=date(2027, 12, 1),
                sold_at=t0 + timedelta(hours=6),
            )
        )
        session.flush()

        session.add(
            WarrantyTicket(
                ticket_id=ticket_id,
                ticket_code="WT-20261201-0001",
                device_id=dev_id,
                invoice_id=invoice_id,
                received_by=sales_user.user_id,
                technician_id=tech_user.user_id,
                issue_description="Kiểm tra loa rè nhẹ sau 2 ngày",
                ticket_status=WarrantyTicketStatus.COMPLETED.value,
                resolution_note="Vệ sinh màng loa và bàn giao lại khách",
                created_at=t0 + timedelta(hours=7),
                closed_at=t0 + timedelta(hours=8),
            )
        )
        session.commit()

    # Truy vấn chi tiết bởi TECHNICIAN (và SALESPERSON)
    detail_res = client.get(f"/api/v1/devices/{dev_id}", headers=tech_headers)
    assert detail_res.status_code == 200
    assert client.get(f"/api/v1/devices/{dev_id}", headers=sales_headers).status_code == 200

    body = detail_res.json()
    assert body["success"] is True
    assert body["code"] == 200
    data = body["data"]

    # Kiểm tra đủ 4 ảnh góc & masking PII người bán / người mua (RDL-02-US-003-TC-02)
    assert data["has_required_images"] is True
    assert data["total_images"] == 4
    assert [img["image_type"] for img in data["images"]] == [
        "FRONT",
        "BACK",
        "LEFT_EDGE",
        "RIGHT_EDGE",
    ]
    assert data["seller"]["masked_phone_number"] == "******3456"
    assert data["seller"]["masked_cccd_number"] == "********0123"
    assert data["sales_invoice"]["buyer"]["masked_phone_number"] == "******4321"
    assert data["sales_invoice"]["buyer"]["masked_cccd_number"] == "********2233"

    raw_response_text = detail_res.text
    for forbidden_pii in (
        "0909123456",
        "001099000123",
        "Số 10 Giải Phóng",
        "0987654321",
        "001088112233",
        "Số 99 Cầu Giấy",
    ):
        assert forbidden_pii not in raw_response_text

    # Kiểm tra cấu trúc tóm tắt & dòng thời gian tổng hợp từ cả 6 bảng nghiệp vụ + audit_logs
    assert data["latest_inspection"]["overall_grade"] == "A"
    assert len(data["replacements"]) == 1
    assert data["replacements"][0]["part_code"] == "BAT-IP14P-ORG"
    assert len(data["warranty_tickets"]) == 1

    timeline = data["timeline"]
    source_tables = {item["source_table"] for item in timeline}
    assert source_tables == {
        "devices",
        "inspection_records",
        "replacement_history",
        "sales_invoices",
        "warranty_tickets",
        "audit_logs",
    }

    event_types = [item["event_type"] for item in timeline]
    assert event_types.count("DEVICE_RECEIVED") == 1
    assert "START_INSPECTION" in event_types
    assert "DEVICE_IMAGE_UPLOAD" in event_types
    assert "INSPECTION_RECORDED" in event_types
    assert "PART_REPLACED" in event_types
    assert "INSPECTION_LOCKED" in event_types
    assert "DEVICE_MARK_READY" in event_types
    assert "DEVICE_SOLD" in event_types
    assert "WARRANTY_OPENED" in event_types
    assert "WARRANTY_CLOSED" in event_types

    occurred_timestamps = [datetime.fromisoformat(item["occurred_at"]) for item in timeline]
    assert occurred_timestamps == sorted(occurred_timestamps)


def test_devices_get_endpoints_error_and_auth_guards(
    devices_query_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Chặn 401 khi thiếu token và trả 404 đúng JSON Envelope khi device_id không tồn tại."""
    client, _ = devices_query_context

    assert client.get("/api/v1/devices").status_code == 401
    assert client.get("/api/v1/devices/non-existent-id").status_code == 401

    headers = _login_headers(client, "salesperson", "Sales@123")
    not_found_res = client.get("/api/v1/devices/non-existent-id", headers=headers)
    assert not_found_res.status_code == 404
    err_body = not_found_res.json()
    assert err_body["success"] is False
    assert err_body["code"] == 404
    assert err_body["errors"][0]["type"] == "device_not_found"


def test_list_devices_status_counts_multi_status_sort_and_pricing_fields(
    devices_query_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Kiểm chứng status_counts, all_total, lọc statuses nhiều trạng thái, sort & pricing."""
    client, session_factory = devices_query_context
    admin_headers = _login_headers(client, "admin", "Admin@123")
    t0 = datetime(2026, 12, 2, 9, 0, 0)

    with session_factory() as session:
        sales_user = session.scalar(select(User).where(User.username == "salesperson"))
        tech_user = session.scalar(select(User).where(User.username == "technician"))
        admin_user = session.scalar(select(User).where(User.username == "admin"))
        assert sales_user is not None and tech_user is not None and admin_user is not None

        seller = Customer(
            customer_id=generate_uuid_str(),
            full_name="Trần Quốc Bảo",
            phone_number="0911223344",
            cccd_number="001098765432",
            customer_type=CustomerType.SELLER.value,
        )
        session.add(seller)
        session.flush()

        part = SparePart(
            part_id=generate_uuid_str(),
            part_code="BAT-TEST-SORT",
            part_name="Pin thử nghiệm sắp xếp",
            category="PIN",
            unit_price=Decimal("1250000.00"),
            stock_quantity=10,
            min_stock_threshold=2,
        )
        session.add(part)
        session.flush()

        # Thiết bị 1: LOCKED, điểm 96, Hạng B (đã thay 1 pin), giá niêm yết 18.500.000
        d1 = Device(
            device_id=generate_uuid_str(),
            receipt_code="REC-20261202-0001",
            model_id="mdl-apple-ip14pro-256",
            seller_id=seller.customer_id,
            received_by=sales_user.user_id,
            imei_1="359900000000001",
            status=DeviceStatus.LOCKED.value,
            created_at=t0,
            updated_at=t0,
        )
        # Thiết bị 2: READY_FOR_SALE, điểm 92, Hạng A (0 linh kiện), giá niêm yết 21.000.000
        d2 = Device(
            device_id=generate_uuid_str(),
            receipt_code="REC-20261202-0002",
            model_id="mdl-samsung-s23u-256",
            seller_id=seller.customer_id,
            received_by=sales_user.user_id,
            imei_1="359900000000002",
            status=DeviceStatus.READY_FOR_SALE.value,
            created_at=t0 + timedelta(minutes=10),
            updated_at=t0 + timedelta(minutes=10),
        )
        # Thiết bị 3: WAITING_APPROVAL, điểm 72, Hạng C, giá đề xuất 9.500.000 (chưa khóa)
        d3 = Device(
            device_id=generate_uuid_str(),
            receipt_code="REC-20261202-0003",
            model_id="mdl-apple-ipadair5-64",
            seller_id=seller.customer_id,
            received_by=sales_user.user_id,
            imei_1="359900000000003",
            status=DeviceStatus.WAITING_APPROVAL.value,
            created_at=t0 + timedelta(minutes=20),
            updated_at=t0 + timedelta(minutes=20),
        )
        # Thiết bị 4: PENDING_INSPECTION, chưa kiểm định (score=None, lấy base_market_price)
        d4 = Device(
            device_id=generate_uuid_str(),
            receipt_code="REC-20261202-0004",
            model_id="mdl-apple-ip14pro-256",
            seller_id=seller.customer_id,
            received_by=sales_user.user_id,
            imei_1="359900000000004",
            status=DeviceStatus.PENDING_INSPECTION.value,
            created_at=t0 + timedelta(minutes=30),
            updated_at=t0 + timedelta(minutes=30),
        )
        session.add_all([d1, d2, d3, d4])
        session.flush()

        rec1 = InspectionRecord(
            record_id=generate_uuid_str(),
            device_id=d1.device_id,
            technician_id=tech_user.user_id,
            approved_by=admin_user.user_id,
            overall_score=96,
            overall_grade=OverallGrade.B.value,
            total_replacement_cost=Decimal("1250000.00"),
            suggested_price=Decimal("16000000.00"),
            final_retail_price=Decimal("18500000.00"),
            seller_agreed=True,
            is_locked=False,
            created_at=t0 + timedelta(hours=1),
        )
        rec2 = InspectionRecord(
            record_id=generate_uuid_str(),
            device_id=d2.device_id,
            technician_id=tech_user.user_id,
            approved_by=admin_user.user_id,
            overall_score=92,
            overall_grade=OverallGrade.A.value,
            total_replacement_cost=Decimal("0.00"),
            suggested_price=Decimal("18000000.00"),
            final_retail_price=Decimal("21000000.00"),
            seller_agreed=True,
            is_locked=True,
            locked_at=t0 + timedelta(hours=2),
            created_at=t0 + timedelta(hours=1, minutes=30),
        )
        rec3 = InspectionRecord(
            record_id=generate_uuid_str(),
            device_id=d3.device_id,
            technician_id=tech_user.user_id,
            overall_score=72,
            overall_grade=OverallGrade.C.value,
            total_replacement_cost=Decimal("0.00"),
            suggested_price=Decimal("9500000.00"),
            final_retail_price=None,
            seller_agreed=True,
            is_locked=False,
            created_at=t0 + timedelta(hours=2),
        )
        session.add_all([rec1, rec2, rec3])
        session.flush()

        session.add(
            ReplacementHistory(
                replacement_id=generate_uuid_str(),
                device_id=d1.device_id,
                record_id=rec1.record_id,
                part_id=part.part_id,
                criteria_id="CK08",
                quantity=1,
                unit_cost_snapshot=Decimal("1250000.00"),
                approved_by=admin_user.user_id,
                replaced_by=tech_user.user_id,
                replaced_at=t0 + timedelta(hours=1, minutes=20),
            )
        )
        session.flush()
        rec1.is_locked = True
        rec1.locked_at = t0 + timedelta(hours=1, minutes=40)
        session.commit()

    # 1. Lọc đa trạng thái (WAITING_APPROVAL + LOCKED) vẫn trả đủ all_total & status_counts
    res_group = client.get(
        "/api/v1/devices",
        params=[("statuses", "WAITING_APPROVAL"), ("statuses", "LOCKED")],
        headers=admin_headers,
    )
    assert res_group.status_code == 200
    g_data = res_group.json()["data"]
    assert g_data["total"] == 2
    assert g_data["all_total"] == 4
    assert g_data["status_counts"]["LOCKED"] == 1
    assert g_data["status_counts"]["WAITING_APPROVAL"] == 1
    assert g_data["status_counts"]["READY_FOR_SALE"] == 1
    assert g_data["status_counts"]["PENDING_INSPECTION"] == 1
    assert g_data["status_counts"]["SOLD"] == 0
    assert len(g_data["status_counts"]) == len(DeviceStatus)

    item_by_code = {it["receipt_code"]: it for it in g_data["items"]}
    assert item_by_code["REC-20261202-0001"]["replacement_count"] == 1
    assert Decimal(item_by_code["REC-20261202-0001"]["latest_final_retail_price"]) == Decimal(
        "18500000.00"
    )
    assert Decimal(item_by_code["REC-20261202-0003"]["latest_suggested_price"]) == Decimal(
        "9500000.00"
    )
    assert item_by_code["REC-20261202-0003"]["latest_final_retail_price"] is None
    assert item_by_code["REC-20261202-0003"]["replacement_count"] == 0

    # 2. Sắp xếp theo điểm giảm dần (NULL xuống cuối)
    res_score_desc = client.get(
        "/api/v1/devices",
        params={"sort_by": "latest_score", "sort_dir": "desc"},
        headers=admin_headers,
    )
    assert res_score_desc.status_code == 200
    scores_desc = [it["latest_score"] for it in res_score_desc.json()["data"]["items"]]
    assert scores_desc == [96, 92, 72, None]

    # 3. Sắp xếp theo điểm tăng dần (NULL vẫn xuống cuối)
    res_score_asc = client.get(
        "/api/v1/devices",
        params={"sort_by": "latest_score", "sort_dir": "asc"},
        headers=admin_headers,
    )
    assert res_score_asc.status_code == 200
    scores_asc = [it["latest_score"] for it in res_score_asc.json()["data"]["items"]]
    assert scores_asc == [72, 92, 96, None]

    # 4. Sắp xếp theo giá tăng dần (final_retail -> suggested -> base_market_price)
    res_price_asc = client.get(
        "/api/v1/devices",
        params={"sort_by": "price", "sort_dir": "asc"},
        headers=admin_headers,
    )
    assert res_price_asc.status_code == 200
    codes_price_asc = [it["receipt_code"] for it in res_price_asc.json()["data"]["items"]]
    # 9.5M (d3) < 18.0M base iPhone 14 Pro (d4) < 18.5M (d1) < 21.0M (d2)
    assert codes_price_asc == [
        "REC-20261202-0003",
        "REC-20261202-0004",
        "REC-20261202-0001",
        "REC-20261202-0002",
    ]
    assert "0911223344" not in res_price_asc.text
    assert "001098765432" not in res_price_asc.text
