from collections.abc import Generator
from decimal import Decimal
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
    AuditLog,
    DeviceImage,
    DeviceModel,
    ImageType,
    InspectionCriterion,
    SparePart,
    User,
    UserRole,
)

FORBIDDEN_PII_KEYS = {
    "full_name",
    "phone_number",
    "cccd_number",
    "address",
    "seller_id",
    "buyer_id",
}


@pytest.fixture
def notifications_context() -> Generator[tuple[TestClient, sessionmaker[Session]]]:
    """Khởi tạo DB PostgreSQL tạm đã migrate & seed cho BE-032 phần 2 (Thông báo In-app)."""
    base_url = make_url(settings.DATABASE_URL)
    admin_url = base_url.set(database="postgres")
    temp_db_name = f"test_be032_notif_{uuid4().hex[:10]}"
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
        seed_session.add(
            User(
                user_id=str(uuid4()),
                username="tech_backup",
                password_hash=hash_password("Tech@123"),
                full_name="Kỹ thuật viên dự phòng",
                role=UserRole.TECHNICIAN.value,
                is_active=True,
            )
        )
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


def _login(
    client: TestClient,
    username: str,
    password: str,
    client_platform: str | None = None,
) -> str:
    body: dict[str, str] = {"username": username, "password": password}
    if client_platform is not None:
        body["client_platform"] = client_platform
    response = client.post("/api/v1/auth/login", json=body)
    assert response.status_code == 200, response.text
    return str(response.json()["data"]["access_token"])


def _receive_and_start_inspection(
    client: TestClient,
    session_factory: sessionmaker[Session],
    *,
    sales_headers: dict[str, str],
    tech_headers: dict[str, str],
    model_id: str,
    imei_1: str,
) -> str:
    receive_resp = client.post(
        "/api/v1/devices/receive",
        headers=sales_headers,
        json={
            "model_id": model_id,
            "imei_1": imei_1,
            "color": "Titan tự nhiên",
            "seller": {
                "full_name": "Nguyễn Thị Minh",
                "phone_number": "0912345678",
                "cccd_number": "001098001234",
                "address": "45 Lê Lợi, Quận 1, TP.HCM",
            },
        },
    )
    assert receive_resp.status_code == 201, receive_resp.text
    device_id = str(receive_resp.json()["data"]["device_id"])

    with session_factory() as db:
        sales_user = db.scalar(select(User).where(User.username == "salesperson"))
        assert sales_user is not None
        for angle in (
            ImageType.FRONT,
            ImageType.BACK,
            ImageType.LEFT_EDGE,
            ImageType.RIGHT_EDGE,
        ):
            db.add(
                DeviceImage(
                    image_id=str(uuid4()),
                    device_id=device_id,
                    image_type=angle.value,
                    image_url=f"/uploads/test/{device_id}-{angle.value.lower()}.jpg",
                    uploaded_by=sales_user.user_id,
                )
            )
        db.commit()

    start_resp = client.post(
        f"/api/v1/devices/{device_id}/start-inspection",
        headers=tech_headers,
    )
    assert start_resp.status_code == 200, start_resp.text
    return device_id


def _build_all_pass_details(
    session_factory: sessionmaker[Session],
    *,
    reject_critical: bool = False,
) -> list[dict[str, Any]]:
    with session_factory() as db:
        criteria = list(
            db.scalars(
                select(InspectionCriterion).order_by(InspectionCriterion.display_order.asc())
            ).all()
        )
    assert len(criteria) == 25
    details: list[dict[str, Any]] = []
    for item in criteria:
        if reject_critical and item.criteria_id == "CK25":
            details.append(
                {
                    "criteria_id": item.criteria_id,
                    "result_status": "FAIL_REPLACE",
                    "deducted_points": item.max_deduction,
                    "note": "Thiết bị dính khóa iCloud kích hoạt",
                }
            )
        else:
            details.append(
                {
                    "criteria_id": item.criteria_id,
                    "result_status": "PASS",
                    "deducted_points": 0,
                }
            )
    return details


def _create_rejected_inspection(
    client: TestClient,
    session_factory: sessionmaker[Session],
    *,
    sales_headers: dict[str, str],
    tech_headers: dict[str, str],
    model_id: str,
    imei_1: str,
) -> tuple[str, str]:
    device_id = _receive_and_start_inspection(
        client,
        session_factory,
        sales_headers=sales_headers,
        tech_headers=tech_headers,
        model_id=model_id,
        imei_1=imei_1,
    )
    submit_resp = client.post(
        "/api/v1/inspections",
        headers=tech_headers,
        json={
            "device_id": device_id,
            "client_offline_id": f"offline-rej-{uuid4().hex[:10]}",
            "details": _build_all_pass_details(session_factory, reject_critical=True),
        },
    )
    assert submit_resp.status_code == 201, submit_resp.text
    data = submit_resp.json()["data"]
    assert data["overall_grade"] == "REJECTED"
    return device_id, str(data["record_id"])


def _create_sold_device_and_warranty_ticket(
    client: TestClient,
    session_factory: sessionmaker[Session],
    *,
    admin_headers: dict[str, str],
    sales_headers: dict[str, str],
    tech_headers: dict[str, str],
    model_id: str,
    imei_1: str,
    assigned_tech_id: str | None,
    issue_description: str,
) -> tuple[str, str, str]:
    device_id = _receive_and_start_inspection(
        client,
        session_factory,
        sales_headers=sales_headers,
        tech_headers=tech_headers,
        model_id=model_id,
        imei_1=imei_1,
    )
    submit_resp = client.post(
        "/api/v1/inspections",
        headers=tech_headers,
        json={
            "device_id": device_id,
            "client_offline_id": f"offline-pass-{uuid4().hex[:10]}",
            "details": _build_all_pass_details(session_factory, reject_critical=False),
        },
    )
    assert submit_resp.status_code == 201, submit_resp.text
    record_id = str(submit_resp.json()["data"]["record_id"])

    agree_resp = client.patch(
        f"/api/v1/inspections/{record_id}/seller-decision",
        headers=sales_headers,
        json={"seller_agreed": True},
    )
    assert agree_resp.status_code == 200, agree_resp.text

    lock_resp = client.post(
        f"/api/v1/inspections/{record_id}/lock",
        headers=admin_headers,
        json={"final_retail_price": "16500000.00"},
    )
    assert lock_resp.status_code == 200, lock_resp.text

    ready_resp = client.post(
        f"/api/v1/devices/{device_id}/mark-ready",
        headers=sales_headers,
        json={},
    )
    assert ready_resp.status_code == 200, ready_resp.text

    sale_resp = client.post(
        "/api/v1/sales/invoices",
        headers=sales_headers,
        json={
            "device_id": device_id,
            "payment_method": "BANK_TRANSFER",
            "buyer": {
                "full_name": "Trần Quốc Bảo",
                "phone_number": "0987654321",
                "cccd_number": "079095009999",
                "address": "18 Nguyễn Huệ, Quận 1, TP.HCM",
            },
        },
    )
    assert sale_resp.status_code == 201, sale_resp.text

    ticket_body: dict[str, Any] = {
        "device_id": device_id,
        "issue_description": issue_description,
    }
    if assigned_tech_id is not None:
        ticket_body["technician_id"] = assigned_tech_id
    ticket_resp = client.post(
        "/api/v1/warranties/tickets",
        headers=sales_headers,
        json=ticket_body,
    )
    assert ticket_resp.status_code == 201, ticket_resp.text
    ticket_data = ticket_resp.json()["data"]
    return device_id, str(ticket_data["ticket_id"]), str(ticket_data["ticket_code"])


def _assert_zero_pii_recursive(node: Any) -> None:
    if isinstance(node, dict):
        for key, value in node.items():
            assert key not in FORBIDDEN_PII_KEYS, f"Lộ khóa PII '{key}' trong response thông báo"
            _assert_zero_pii_recursive(value)
    elif isinstance(node, list):
        for item in node:
            _assert_zero_pii_recursive(item)
    elif isinstance(node, str):
        for forbidden_value in (
            "Nguyễn Thị Minh",
            "0912345678",
            "001098001234",
            "Trần Quốc Bảo",
            "0987654321",
            "079095009999",
            "45 Lê Lợi",
            "18 Nguyễn Huệ",
        ):
            assert forbidden_value not in node, (
                f"Lộ dữ liệu PII '{forbidden_value}' trong thông báo"
            )


def test_rdl_09_us_002_tc_01_rejected_warranty_and_low_stock_notifications_by_role(
    notifications_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """RDL-09-US-002-TC-01: Tổng hợp live REJECTED (UC02-E2), BH mới (UC05) & tồn thấp theo vai trò.

    Đồng thời kiểm chứng lọc unread_only/notification_type/limit và bảo đảm Zero PII (BR-06).
    """
    client, session_factory = notifications_context
    admin_headers = {"Authorization": f"Bearer {_login(client, 'admin', 'Admin@123', 'WEB')}"}
    sales_headers = {"Authorization": f"Bearer {_login(client, 'salesperson', 'Sales@123', 'WEB')}"}
    tech_headers = {
        "Authorization": f"Bearer {_login(client, 'technician', 'Tech@123', 'ANDROID')}"
    }
    tech2_headers = {
        "Authorization": f"Bearer {_login(client, 'tech_backup', 'Tech@123', 'ANDROID')}"
    }

    with session_factory() as db:
        model = db.scalar(select(DeviceModel).order_by(DeviceModel.model_id.asc()))
        tech_user = db.scalar(select(User).where(User.username == "technician"))
        low_stock_count = len(
            list(
                db.scalars(
                    select(SparePart).where(
                        SparePart.stock_quantity <= SparePart.min_stock_threshold
                    )
                ).all()
            )
        )
    assert model is not None
    assert tech_user is not None
    assert low_stock_count >= 2

    rejected_device_id, rejected_record_id = _create_rejected_inspection(
        client,
        session_factory,
        sales_headers=sales_headers,
        tech_headers=tech_headers,
        model_id=model.model_id,
        imei_1="358401110000101",
    )
    _, assigned_ticket_id, assigned_ticket_code = _create_sold_device_and_warranty_ticket(
        client,
        session_factory,
        admin_headers=admin_headers,
        sales_headers=sales_headers,
        tech_headers=tech_headers,
        model_id=model.model_id,
        imei_1="358401110000102",
        assigned_tech_id=tech_user.user_id,
        issue_description="Màn hình thỉnh thoảng bị chớp nhẹ khi giảm độ sáng",
    )
    _, unassigned_ticket_id, unassigned_ticket_code = _create_sold_device_and_warranty_ticket(
        client,
        session_factory,
        admin_headers=admin_headers,
        sales_headers=sales_headers,
        tech_headers=tech_headers,
        model_id=model.model_id,
        imei_1="358401110000103",
        assigned_tech_id=None,
        issue_description="Loa ngoài rè nhẹ khi mở âm lượng tối đa",
    )

    # 1. ADMIN thấy đủ cả 3 nhóm: REJECTED + 2 phiếu BH mới + linh kiện dưới ngưỡng tồn
    admin_resp = client.get("/api/v1/notifications?limit=50", headers=admin_headers)
    assert admin_resp.status_code == 200, admin_resp.text
    admin_data = admin_resp.json()["data"]
    _assert_zero_pii_recursive(admin_data)

    assert admin_data["by_type_counts"]["INSPECTION_REJECTED"] == 1
    assert admin_data["by_type_counts"]["WARRANTY_NEW"] == 2
    assert admin_data["by_type_counts"]["PART_LOW_STOCK"] == low_stock_count
    assert admin_data["total"] == 1 + 2 + low_stock_count
    assert admin_data["unread_count"] == admin_data["total"]

    rejected_item = next(
        item
        for item in admin_data["items"]
        if item["notification_id"] == f"rejected:{rejected_record_id}"
    )
    assert rejected_item["notification_type"] == "INSPECTION_REJECTED"
    assert rejected_item["severity"] == "CRITICAL"
    assert rejected_item["target_url"] == f"/admin/devices/{rejected_device_id}"
    assert rejected_item["is_read"] is False

    assigned_war_item = next(
        item
        for item in admin_data["items"]
        if item["notification_id"] == f"warranty:{assigned_ticket_id}"
    )
    assert assigned_war_item["reference_code"] == assigned_ticket_code
    assert assigned_war_item["target_url"] == f"/admin/warranties?q={assigned_ticket_code}"

    low_stock_items = [
        item for item in admin_data["items"] if item["notification_type"] == "PART_LOW_STOCK"
    ]
    assert any(item["severity"] == "CRITICAL" for item in low_stock_items)
    assert any(item["severity"] == "WARNING" for item in low_stock_items)

    # Bộ lọc type + limit vẫn giữ nguyên tổng unread_count toàn cục cho Badge trên Header
    filtered_resp = client.get(
        "/api/v1/notifications?notification_type=INSPECTION_REJECTED&limit=1",
        headers=admin_headers,
    )
    assert filtered_resp.status_code == 200
    filtered_data = filtered_resp.json()["data"]
    assert filtered_data["total"] == 1
    assert len(filtered_data["items"]) == 1
    assert filtered_data["unread_count"] == admin_data["unread_count"]

    # 2. SALESPERSON thấy REJECTED + 2 phiếu BH mới, KHÔNG thấy cảnh báo tồn kho ADMIN
    sales_resp = client.get("/api/v1/notifications?limit=50", headers=sales_headers)
    assert sales_resp.status_code == 200, sales_resp.text
    sales_data = sales_resp.json()["data"]
    _assert_zero_pii_recursive(sales_data)
    assert sales_data["by_type_counts"]["INSPECTION_REJECTED"] == 1
    assert sales_data["by_type_counts"]["WARRANTY_NEW"] == 2
    assert sales_data["by_type_counts"]["PART_LOW_STOCK"] == 0
    assert sales_data["total"] == 3
    assert sales_data["unread_count"] == 3

    # 3. TECHNICIAN thấy phiếu BH được giao cho mình + phiếu chưa phân công (0 REJECTED, 0 tồn kho)
    tech_resp = client.get("/api/v1/notifications?limit=50", headers=tech_headers)
    assert tech_resp.status_code == 200, tech_resp.text
    tech_data = tech_resp.json()["data"]
    _assert_zero_pii_recursive(tech_data)
    assert tech_data["by_type_counts"]["INSPECTION_REJECTED"] == 0
    assert tech_data["by_type_counts"]["PART_LOW_STOCK"] == 0
    assert tech_data["by_type_counts"]["WARRANTY_NEW"] == 2
    assert {item["reference_code"] for item in tech_data["items"]} == {
        assigned_ticket_code,
        unassigned_ticket_code,
    }

    # 4. Kỹ thuật viên khác chỉ thấy phiếu chưa phân công (không thấy phiếu đã giao cho technician)
    tech2_resp = client.get("/api/v1/notifications?limit=50", headers=tech2_headers)
    assert tech2_resp.status_code == 200, tech2_resp.text
    tech2_data = tech2_resp.json()["data"]
    assert tech2_data["total"] == 1
    assert tech2_data["items"][0]["notification_id"] == f"warranty:{unassigned_ticket_id}"


def test_be_032_notifications_mark_read_single_and_mark_all_per_user_persistence(
    notifications_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Đánh dấu đã đọc từng mục/tất cả lưu bền vững theo user trên audit_logs & báo sự kiện mới."""
    client, session_factory = notifications_context
    admin_headers = {"Authorization": f"Bearer {_login(client, 'admin', 'Admin@123', 'WEB')}"}
    sales_headers = {"Authorization": f"Bearer {_login(client, 'salesperson', 'Sales@123', 'WEB')}"}
    tech_headers = {
        "Authorization": f"Bearer {_login(client, 'technician', 'Tech@123', 'ANDROID')}"
    }

    with session_factory() as db:
        model = db.scalar(select(DeviceModel).order_by(DeviceModel.model_id.asc()))
        low_part_nonzero = db.scalar(
            select(SparePart)
            .where(
                SparePart.stock_quantity > 0,
                SparePart.stock_quantity <= SparePart.min_stock_threshold,
            )
            .order_by(SparePart.part_code.asc())
        )
    assert model is not None
    assert low_part_nonzero is not None

    _, rejected_record_id = _create_rejected_inspection(
        client,
        session_factory,
        sales_headers=sales_headers,
        tech_headers=tech_headers,
        model_id=model.model_id,
        imei_1="358401110000201",
    )
    rejected_nid = f"rejected:{rejected_record_id}"

    before_admin = client.get(
        "/api/v1/notifications?limit=50",
        headers=admin_headers,
    ).json()["data"]
    initial_admin_unread = before_admin["unread_count"]
    assert initial_admin_unread >= 2

    # 1. ADMIN đọc 1 thông báo REJECTED -> giảm unread 1 và ghi đúng 1 AuditLog NOTIFICATION_READ
    mark_one = client.patch(
        "/api/v1/notifications",
        headers=admin_headers,
        json={"notification_id": rejected_nid},
    )
    assert mark_one.status_code == 200, mark_one.text
    mark_one_data = mark_one.json()["data"]
    assert mark_one_data["marked_count"] == 1
    assert mark_one_data["unread_count"] == initial_admin_unread - 1
    assert mark_one_data["marked_notification_id"] == rejected_nid
    assert mark_one_data["mark_all"] is False

    # Gọi lặp lại idempotent -> không ghi thêm AuditLog trùng
    mark_one_replay = client.patch(
        "/api/v1/notifications",
        headers=admin_headers,
        json={"notification_id": rejected_nid},
    )
    assert mark_one_replay.status_code == 200
    assert mark_one_replay.json()["data"]["marked_count"] == 0

    # Cô lập theo từng tài khoản: SALESPERSON vẫn thấy thông báo REJECTED là chưa đọc
    sales_after = client.get("/api/v1/notifications", headers=sales_headers).json()["data"]
    sales_rej = next(
        item for item in sales_after["items"] if item["notification_id"] == rejected_nid
    )
    assert sales_rej["is_read"] is False

    # 2. ADMIN đánh dấu đọc toàn bộ -> unread_count về 0
    mark_all = client.patch(
        "/api/v1/notifications",
        headers=admin_headers,
        json={"mark_all": True},
    )
    assert mark_all.status_code == 200, mark_all.text
    mark_all_data = mark_all.json()["data"]
    assert mark_all_data["marked_count"] == initial_admin_unread - 1
    assert mark_all_data["unread_count"] == 0
    assert mark_all_data["mark_all"] is True

    unread_list = client.get(
        "/api/v1/notifications?unread_only=true",
        headers=admin_headers,
    ).json()["data"]
    assert unread_list["unread_count"] == 0
    assert unread_list["items"] == []

    # Gọi mark_all lần 2 khi đã 0 chưa đọc -> idempotent không ghi thêm AuditLog
    mark_all_replay = client.patch(
        "/api/v1/notifications",
        headers=admin_headers,
        json={"mark_all": True},
    )
    assert mark_all_replay.status_code == 200
    assert mark_all_replay.json()["data"]["marked_count"] == 0

    # 3. Phát sinh sự kiện mới SAU mark_all + linh kiện tồn thấp tụt về 0 -> hiện lại chưa đọc
    _, second_rejected_id = _create_rejected_inspection(
        client,
        session_factory,
        sales_headers=sales_headers,
        tech_headers=tech_headers,
        model_id=model.model_id,
        imei_1="358401110000202",
    )
    drop_stock_resp = client.patch(
        f"/api/v1/parts/{low_part_nonzero.part_id}",
        headers=admin_headers,
        json={"stock_quantity": 0},
    )
    assert drop_stock_resp.status_code == 200, drop_stock_resp.text

    after_new_events = client.get(
        "/api/v1/notifications?unread_only=true&limit=50",
        headers=admin_headers,
    ).json()["data"]
    unread_ids = {item["notification_id"] for item in after_new_events["items"]}
    assert f"rejected:{second_rejected_id}" in unread_ids
    assert f"low-stock:{low_part_nonzero.part_id}" in unread_ids
    assert rejected_nid not in unread_ids
    assert after_new_events["unread_count"] == 2

    # Kiểm tra AuditLog ghi đúng 1 NOTIFICATION_READ + 1 NOTIFICATION_READ_ALL, sạch dữ liệu
    with session_factory() as db:
        notif_logs = list(
            db.scalars(
                select(AuditLog).where(AuditLog.entity_name == "notifications")
            ).all()
        )
    actions = [log.action for log in notif_logs]
    assert actions.count("NOTIFICATION_READ") == 1
    assert actions.count("NOTIFICATION_READ_ALL") == 1


def test_be_032_notifications_auth_validation_and_scope_guardrails(
    notifications_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Chặn 401 chưa đăng nhập, 422 payload sai, 404 mã không tồn tại hoặc ngoài quyền vai trò."""
    client, session_factory = notifications_context
    admin_headers = {"Authorization": f"Bearer {_login(client, 'admin', 'Admin@123', 'WEB')}"}
    sales_headers = {"Authorization": f"Bearer {_login(client, 'salesperson', 'Sales@123', 'WEB')}"}

    # 401 khi không có token
    assert client.get("/api/v1/notifications").status_code == 401
    assert client.patch("/api/v1/notifications", json={"mark_all": True}).status_code == 401

    # 422 khi payload PATCH mơ hồ hoặc thiếu trường
    assert client.patch("/api/v1/notifications", headers=admin_headers, json={}).status_code == 422
    assert (
        client.patch(
            "/api/v1/notifications",
            headers=admin_headers,
            json={"notification_id": "   "},
        ).status_code
        == 422
    )
    assert (
        client.patch(
            "/api/v1/notifications",
            headers=admin_headers,
            json={"notification_id": "rejected:abc", "mark_all": True},
        ).status_code
        == 422
    )

    # 404 với mã thông báo không tồn tại
    missing_resp = client.patch(
        "/api/v1/notifications",
        headers=admin_headers,
        json={"notification_id": "rejected:00000000-0000-0000-0000-000000000000"},
    )
    assert missing_resp.status_code == 404

    # SALESPERSON không được đánh dấu đọc thông báo tồn kho vốn chỉ thuộc ADMIN -> 404
    with session_factory() as db:
        low_part = db.scalar(
            select(SparePart)
            .where(SparePart.stock_quantity <= SparePart.min_stock_threshold)
            .order_by(SparePart.part_code.asc())
        )
    assert low_part is not None
    forbidden_scope_resp = client.patch(
        "/api/v1/notifications",
        headers=sales_headers,
        json={"notification_id": f"low-stock:{low_part.part_id}"},
    )
    assert forbidden_scope_resp.status_code == 404

    # ADMIN đánh dấu đọc thông báo tồn kho -> kiểm tra hiển thị trong GET /api/v1/audit-logs
    ok_resp = client.patch(
        "/api/v1/notifications",
        headers=admin_headers,
        json={"notification_id": f"low-stock:{low_part.part_id}"},
    )
    assert ok_resp.status_code == 200
    audit_resp = client.get(
        "/api/v1/audit-logs?action=NOTIFICATION_READ&entity_name=notifications",
        headers=admin_headers,
    )
    assert audit_resp.status_code == 200, audit_resp.text
    audit_items = audit_resp.json()["data"]["items"]
    assert len(audit_items) == 1
    assert audit_items[0]["action"] == "NOTIFICATION_READ"
    assert audit_items[0]["entity_name"] == "notifications"
    assert audit_items[0]["entity_id"] == low_part.part_id
    assert Decimal(str(audit_items[0]["payload_json"]["stock_quantity"])) == Decimal(
        str(low_part.stock_quantity)
    )
