from collections.abc import Generator
from datetime import UTC, datetime, timedelta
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
from app.db.seed import seed_base_data
from app.db.seed_inventory import seed_early_inventory_data
from app.db.session import get_db
from app.main import create_app
from app.models import (
    AuditLog,
    Customer,
    CustomerType,
    Device,
    DeviceStatus,
    InspectionRecord,
    OverallGrade,
    ReplacementHistory,
    User,
)
from app.models.common import generate_uuid_str

FORBIDDEN_PII_KEYS = frozenset(
    {"full_name", "phone_number", "cccd_number", "address", "seller_id", "buyer_id"}
)


@pytest.fixture
def be018_context() -> Generator[tuple[TestClient, sessionmaker[Session]]]:
    """Tạo TestClient gắn PostgreSQL DB tạm đã migrate & seed (BE-010 + BE-017) cho BE-018."""
    base_url = make_url(settings.DATABASE_URL)
    admin_url = base_url.set(database="postgres")
    temp_db_name = f"test_be018_{uuid4().hex[:12]}"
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


def _collect_dict_keys(payload: Any) -> set[str]:
    keys: set[str] = set()
    if isinstance(payload, dict):
        for key, value in payload.items():
            keys.add(key)
            keys.update(_collect_dict_keys(value))
    elif isinstance(payload, list):
        for item in payload:
            keys.update(_collect_dict_keys(item))
    return keys


def test_rdl_06_us_001_tc_01_parts_crud_low_stock_warning_and_compatibility_flow(
    be018_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """RDL-06-US-001-TC-01: Seed tối thiểu, GET/POST/PATCH /parts, cảnh báo tồn & tương thích."""
    client, session_factory = be018_context
    admin_headers = _login_headers(client, "admin", "Admin@123")

    # 1. Đọc danh sách linh kiện đã seed từ BE-017 (20 linh kiện, có cảnh báo tồn thấp & hết hàng)
    list_res = client.get("/api/v1/parts?page=1&page_size=50", headers=admin_headers)
    assert list_res.status_code == 200
    list_data = list_res.json()["data"]
    assert list_data["total"] == 20
    assert len(list_data["items"]) == 20
    assert list_data["low_stock_count"] > 0
    assert list_data["out_of_stock_count"] >= 2

    # Lọc tương thích theo dòng máy cho Picker/AI (ưu tiên hàng còn tồn kho lên trước)
    ip15pm_res = client.get(
        "/api/v1/parts?model_id=mdl-apple-ip15pm-256",
        headers=admin_headers,
    )
    assert ip15pm_res.status_code == 200
    ip15pm_items = ip15pm_res.json()["data"]["items"]
    assert len(ip15pm_items) >= 3
    ip15pm_codes = [item["part_code"] for item in ip15pm_items]
    assert "SCR-IP15PM-01" in ip15pm_codes
    assert ip15pm_items[-1]["part_code"] == "SCR-IP15PM-01"
    assert ip15pm_items[-1]["is_out_of_stock"] is True
    assert ip15pm_items[-1]["stock_warning_level"] == "OUT_OF_STOCK"

    # Lọc tồn thấp, hết hàng, theo category & search
    low_only_res = client.get("/api/v1/parts?low_stock_only=true", headers=admin_headers)
    assert low_only_res.status_code == 200
    assert all(item["is_low_stock"] is True for item in low_only_res.json()["data"]["items"])

    out_only_res = client.get("/api/v1/parts?out_of_stock_only=true", headers=admin_headers)
    assert out_only_res.status_code == 200
    assert all(item["stock_quantity"] == 0 for item in out_only_res.json()["data"]["items"])

    cat_search_res = client.get(
        "/api/v1/parts?category=PIN&search=BAT-IP14P",
        headers=admin_headers,
    )
    assert cat_search_res.status_code == 200
    assert cat_search_res.json()["data"]["total"] == 1
    assert cat_search_res.json()["data"]["items"][0]["part_code"] == "BAT-IP14P-01"

    # 2. Admin tạo linh kiện mới dưới ngưỡng (stock=3 <= threshold=5) -> cảnh báo LOW_STOCK
    create_res = client.post(
        "/api/v1/parts",
        headers=admin_headers,
        json={
            "part_code": "  spk-ip14p-top-01  ",
            "part_name": "Loa trong FaceID iPhone 14 Pro (OEM)",
            "category": "am_thanh",
            "unit_price": "420000.00",
            "stock_quantity": 3,
            "min_stock_threshold": 5,
        },
    )
    assert create_res.status_code == 201
    created_part = create_res.json()["data"]
    part_id = created_part["part_id"]
    assert created_part["part_code"] == "SPK-IP14P-TOP-01"
    assert created_part["category"] == "AM_THANH"
    assert created_part["is_low_stock"] is True
    assert created_part["is_out_of_stock"] is False
    assert created_part["stock_warning_level"] == "LOW_STOCK"
    assert created_part["stock_warning_message"]

    # Xem chi tiết linh kiện
    detail_res = client.get(f"/api/v1/parts/{part_id}", headers=admin_headers)
    assert detail_res.status_code == 200
    assert detail_res.json()["data"]["part_code"] == "SPK-IP14P-TOP-01"

    # 3. Gán tương thích đơn lẻ và hàng loạt nhiều dòng máy
    assign_single_res = client.post(
        f"/api/v1/parts/{part_id}/compatibilities",
        headers=admin_headers,
        json={
            "model_id": "mdl-apple-ip14pro-256",
            "technical_note": "Kiểm tra cáp cảm biến tiệm cận trước khi ép màn.",
        },
    )
    assert assign_single_res.status_code == 201
    assert assign_single_res.json()["data"]["created_count"] == 1
    assert assign_single_res.json()["data"]["total"] == 1

    assign_batch_res = client.post(
        f"/api/v1/parts/{part_id}/compatibilities",
        headers=admin_headers,
        json={
            "items": [
                {
                    "model_id": "mdl-apple-ip15pm-256",
                    "technical_note": "Đo trở kháng loa tai >= 8 Ohm.",
                },
                {
                    "model_id": "mdl-samsung-s23u-256",
                    "technical_note": "Test loa thoại khi gọi thử.",
                },
            ]
        },
    )
    assert assign_batch_res.status_code == 201
    assert assign_batch_res.json()["data"]["created_count"] == 2
    assert assign_batch_res.json()["data"]["total"] == 3

    compat_list_res = client.get(f"/api/v1/parts/{part_id}/compatibilities", headers=admin_headers)
    assert compat_list_res.status_code == 200
    compat_items = compat_list_res.json()["data"]["items"]
    assert {item["model_id"] for item in compat_items} == {
        "mdl-apple-ip14pro-256",
        "mdl-apple-ip15pm-256",
        "mdl-samsung-s23u-256",
    }

    # Kiểm tra GET /parts?model_id=... trả ngay linh kiện vừa gán
    filtered_new = client.get(
        "/api/v1/parts?model_id=mdl-apple-ip14pro-256&category=AM_THANH&search=SPK-IP14P",
        headers=admin_headers,
    )
    assert filtered_new.status_code == 200
    assert filtered_new.json()["data"]["total"] == 1
    assert filtered_new.json()["data"]["items"][0]["part_id"] == part_id

    # 4. Cập nhật nhập kho (+7 -> 10 > threshold 5 -> OK) rồi đặt về 0 (OUT_OF_STOCK)
    restock_res = client.patch(
        f"/api/v1/parts/{part_id}",
        headers=admin_headers,
        json={"stock_delta": 7, "unit_price": "450000.00"},
    )
    assert restock_res.status_code == 200
    restocked = restock_res.json()["data"]
    assert restocked["stock_quantity"] == 10
    assert Decimal(str(restocked["unit_price"])) == Decimal("450000.00")
    assert restocked["is_low_stock"] is False
    assert restocked["stock_warning_level"] == "OK"
    assert restocked["stock_warning_message"] is None

    zero_res = client.patch(
        f"/api/v1/parts/{part_id}",
        headers=admin_headers,
        json={"stock_quantity": 0},
    )
    assert zero_res.status_code == 200
    assert zero_res.json()["data"]["is_low_stock"] is True
    assert zero_res.json()["data"]["is_out_of_stock"] is True
    assert zero_res.json()["data"]["stock_warning_level"] == "OUT_OF_STOCK"

    # 5. Xóa tương thích theo model_id và theo compatibility_id
    del_by_model_res = client.delete(
        f"/api/v1/parts/{part_id}/compatibilities?model_id=mdl-samsung-s23u-256",
        headers=admin_headers,
    )
    assert del_by_model_res.status_code == 200
    assert del_by_model_res.json()["data"]["deleted"] is True
    assert del_by_model_res.json()["data"]["remaining_total"] == 2

    remaining_compats = client.get(
        f"/api/v1/parts/{part_id}/compatibilities",
        headers=admin_headers,
    ).json()["data"]["items"]
    first_compat_id = remaining_compats[0]["compatibility_id"]
    del_by_id_res = client.delete(
        f"/api/v1/parts/{part_id}/compatibilities?compatibility_id={first_compat_id}",
        headers=admin_headers,
    )
    assert del_by_id_res.status_code == 200
    assert del_by_id_res.json()["data"]["remaining_total"] == 1

    # AuditLog đã ghi nhận các thao tác tạo & cập nhật
    with session_factory() as db:
        actions = set(
            db.scalars(
                select(AuditLog.action).where(AuditLog.entity_id == part_id)
            ).all()
        )
        assert {"PART_CREATE", "PART_UPDATE"} <= actions


def test_rdl_06_us_001_tc_02_invalid_parts_payload_returns_409_or_422(
    be018_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """RDL-06-US-001-TC-02: Trùng part_code, unit_price < 0, tồn âm -> 409/422."""
    client, _ = be018_context
    admin_headers = _login_headers(client, "admin", "Admin@123")

    # Trùng part_code (kể cả viết thường / dư khoảng trắng) -> HTTP 409
    dup_res = client.post(
        "/api/v1/parts",
        headers=admin_headers,
        json={
            "part_code": " bat-ip14p-01 ",
            "part_name": "Pin trùng mã",
            "category": "PIN",
            "unit_price": "990000.00",
            "stock_quantity": 5,
        },
    )
    assert dup_res.status_code == 409
    assert dup_res.json()["success"] is False

    # unit_price < 0 -> HTTP 422
    neg_price_res = client.post(
        "/api/v1/parts",
        headers=admin_headers,
        json={
            "part_code": "NEW-NEG-PRICE-01",
            "part_name": "Linh kiện giá âm",
            "category": "PIN",
            "unit_price": "-1000.00",
            "stock_quantity": 2,
        },
    )
    assert neg_price_res.status_code == 422

    # stock_quantity < 0 -> HTTP 422
    neg_stock_res = client.post(
        "/api/v1/parts",
        headers=admin_headers,
        json={
            "part_code": "NEW-NEG-STOCK-01",
            "part_name": "Linh kiện tồn âm",
            "category": "PIN",
            "unit_price": "100000.00",
            "stock_quantity": -1,
        },
    )
    assert neg_stock_res.status_code == 422

    # PATCH rỗng & xung đột stock_quantity + stock_delta -> HTTP 422
    empty_patch = client.patch(
        "/api/v1/parts/part-bat-ip14p-01",
        headers=admin_headers,
        json={},
    )
    assert empty_patch.status_code == 422

    both_stock_patch = client.patch(
        "/api/v1/parts/part-bat-ip14p-01",
        headers=admin_headers,
        json={"stock_quantity": 10, "stock_delta": 2},
    )
    assert both_stock_patch.status_code == 422

    # PATCH trừ quá tồn kho hiện có -> HTTP 409
    over_deduct_patch = client.patch(
        "/api/v1/parts/part-bat-ip14p-01",
        headers=admin_headers,
        json={"stock_delta": -999},
    )
    assert over_deduct_patch.status_code == 409

    # PATCH đổi part_code trùng linh kiện khác -> HTTP 409
    dup_patch_code = client.patch(
        "/api/v1/parts/part-bat-ip14p-01",
        headers=admin_headers,
        json={"part_code": "SCR-IP15PM-01"},
    )
    assert dup_patch_code.status_code == 409

    # Gán trùng cặp (part_id, model_id) đã có sẵn trong seed -> HTTP 409
    dup_compat_res = client.post(
        "/api/v1/parts/part-bat-ip14p-01/compatibilities",
        headers=admin_headers,
        json={"model_id": "mdl-apple-ip14pro-256"},
    )
    assert dup_compat_res.status_code == 409

    # Gán model_id không tồn tại hoặc part_id không tồn tại -> HTTP 404
    missing_model_res = client.post(
        "/api/v1/parts/part-bat-ip14p-01/compatibilities",
        headers=admin_headers,
        json={"model_id": "mdl-khong-ton-tai"},
    )
    assert missing_model_res.status_code == 404

    missing_part_res = client.get("/api/v1/parts/part-khong-ton-tai", headers=admin_headers)
    assert missing_part_res.status_code == 404

    # Xóa compatibility thiếu tham số -> HTTP 400; không tìm thấy -> HTTP 404
    del_missing_param = client.delete(
        "/api/v1/parts/part-bat-ip14p-01/compatibilities",
        headers=admin_headers,
    )
    assert del_missing_param.status_code == 400

    del_not_found = client.delete(
        "/api/v1/parts/part-bat-ip14p-01/compatibilities?model_id=mdl-xiaomi-14-256",
        headers=admin_headers,
    )
    assert del_not_found.status_code == 404


def test_be_018_parts_and_compatibilities_rbac(
    be018_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """RBAC: TECHNICIAN chỉ đọc kho/tương thích (403 khi ghi); SALESPERSON bị chặn (403)."""
    client, _ = be018_context
    tech_headers = _login_headers(client, "technician", "Tech@123")
    sales_headers = _login_headers(client, "salesperson", "Sales@123")

    # Chưa xác thực -> 401
    assert client.get("/api/v1/parts").status_code == 401

    # TECHNICIAN đọc được danh sách, chi tiết và tương thích
    assert client.get("/api/v1/parts", headers=tech_headers).status_code == 200
    assert (
        client.get("/api/v1/parts/part-bat-ip14p-01", headers=tech_headers).status_code == 200
    )
    assert (
        client.get(
            "/api/v1/parts/part-bat-ip14p-01/compatibilities",
            headers=tech_headers,
        ).status_code
        == 200
    )

    # TECHNICIAN không được phép tạo/sửa linh kiện hoặc gán/xóa tương thích (HTTP 403)
    assert (
        client.post(
            "/api/v1/parts",
            headers=tech_headers,
            json={
                "part_code": "TECH-FORBIDDEN-01",
                "part_name": "Test RBAC",
                "category": "PIN",
                "unit_price": "100000.00",
                "stock_quantity": 1,
            },
        ).status_code
        == 403
    )
    assert (
        client.patch(
            "/api/v1/parts/part-bat-ip14p-01",
            headers=tech_headers,
            json={"stock_quantity": 99},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/parts/part-bat-ip14p-01/compatibilities",
            headers=tech_headers,
            json={"model_id": "mdl-xiaomi-14-256"},
        ).status_code
        == 403
    )
    assert (
        client.delete(
            "/api/v1/parts/part-bat-ip14p-01/compatibilities?model_id=mdl-apple-ip14pro-256",
            headers=tech_headers,
        ).status_code
        == 403
    )

    # SALESPERSON bị chặn 403 trên các endpoint quản lý kho linh kiện
    assert client.get("/api/v1/parts", headers=sales_headers).status_code == 403
    assert (
        client.get("/api/v1/parts/part-bat-ip14p-01", headers=sales_headers).status_code == 403
    )
    assert (
        client.get(
            "/api/v1/parts/part-bat-ip14p-01/compatibilities",
            headers=sales_headers,
        ).status_code
        == 403
    )


def test_be_018_device_replacements_by_imei_lifecycle_and_zero_pii(
    be018_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """GET /devices/by-imei/{imei}/replacements: all roles, nhiều vòng đời BR-01, 0 PII."""
    client, session_factory = be018_context
    admin_headers = _login_headers(client, "admin", "Admin@123")
    tech_headers = _login_headers(client, "technician", "Tech@123")
    sales_headers = _login_headers(client, "salesperson", "Sales@123")

    # 1. IMEI sai định dạng -> 422; IMEI chưa tồn tại -> 404
    assert (
        client.get("/api/v1/devices/by-imei/12345/replacements", headers=sales_headers).status_code
        == 422
    )
    assert (
        client.get(
            "/api/v1/devices/by-imei/359999999999999/replacements",
            headers=sales_headers,
        ).status_code
        == 404
    )

    with session_factory() as db:
        admin_user = db.scalar(select(User).where(User.username == "admin"))
        tech_user = db.scalar(select(User).where(User.username == "technician"))
        sales_user = db.scalar(select(User).where(User.username == "salesperson"))
        assert admin_user is not None and tech_user is not None and sales_user is not None

        seller = Customer(
            customer_id=generate_uuid_str(),
            full_name="Lê Thị Hồng Nhung",
            phone_number="0988777666",
            cccd_number="001199887766",
            customer_type=CustomerType.SELLER.value,
            address="99 Cầu Giấy, Hà Nội",
        )
        db.add(seller)
        db.flush()

        # Thiết bị có 0 lần thay linh kiện
        empty_imei = "353900000000101"
        empty_device = Device(
            device_id=generate_uuid_str(),
            receipt_code="REC-20261204-0901",
            model_id="mdl-apple-ip14pro-256",
            seller_id=seller.customer_id,
            received_by=sales_user.user_id,
            imei_1=empty_imei,
            status=DeviceStatus.PENDING_INSPECTION.value,
        )
        db.add(empty_device)

        # Thiết bị 2 chu kỳ vòng đời trùng IMEI (BR-01): chu kỳ 1 SOLD, chu kỳ 2 REFURBISHING
        target_imei_1 = "353911111111201"
        target_imei_2 = "353911111111202"
        t_old = datetime(2026, 6, 1, 9, 0, tzinfo=UTC).replace(tzinfo=None)
        t_new = t_old + timedelta(days=120)

        old_device_id = generate_uuid_str()
        old_device = Device(
            device_id=old_device_id,
            receipt_code="REC-20260601-0001",
            model_id="mdl-apple-ip14pro-256",
            seller_id=seller.customer_id,
            received_by=sales_user.user_id,
            imei_1=target_imei_1,
            imei_2=target_imei_2,
            status=DeviceStatus.SOLD.value,
            created_at=t_old,
            updated_at=t_old,
        )
        new_device_id = generate_uuid_str()
        new_device = Device(
            device_id=new_device_id,
            receipt_code="REC-20260929-0008",
            model_id="mdl-apple-ip14pro-256",
            seller_id=seller.customer_id,
            received_by=sales_user.user_id,
            imei_1=target_imei_1,
            imei_2=target_imei_2,
            status=DeviceStatus.REFURBISHING.value,
            created_at=t_new,
            updated_at=t_new,
        )
        db.add_all([old_device, new_device])
        db.flush()

        old_record = InspectionRecord(
            record_id=generate_uuid_str(),
            device_id=old_device_id,
            technician_id=tech_user.user_id,
            approved_by=admin_user.user_id,
            overall_score=92,
            overall_grade=OverallGrade.B.value,
            total_replacement_cost=Decimal("1250000.00"),
            suggested_price=Decimal("15770000.00"),
            final_retail_price=Decimal("16200000.00"),
            seller_agreed=True,
            is_locked=True,
            locked_at=t_old,
            created_at=t_old,
        )
        new_record = InspectionRecord(
            record_id=generate_uuid_str(),
            device_id=new_device_id,
            technician_id=tech_user.user_id,
            approved_by=admin_user.user_id,
            overall_score=80,
            overall_grade=OverallGrade.B.value,
            total_replacement_cost=Decimal("580000.00"),
            suggested_price=Decimal("14220000.00"),
            seller_agreed=True,
            is_locked=False,
            created_at=t_new,
        )
        db.add_all([old_record, new_record])
        db.flush()

        rep_old = ReplacementHistory(
            replacement_id=generate_uuid_str(),
            device_id=old_device_id,
            record_id=old_record.record_id,
            part_id="part-bat-ip14p-01",
            criteria_id="CK08",
            quantity=1,
            unit_cost_snapshot=Decimal("1250000.00"),
            approved_by=admin_user.user_id,
            replaced_by=tech_user.user_id,
            replaced_at=t_old + timedelta(hours=2),
        )
        rep_new = ReplacementHistory(
            replacement_id=generate_uuid_str(),
            device_id=new_device_id,
            record_id=new_record.record_id,
            part_id="part-ic-u2-hydra-01",
            criteria_id="CK10",
            quantity=2,
            unit_cost_snapshot=Decimal("580000.00"),
            approved_by=admin_user.user_id,
            replaced_by=None,
            replaced_at=t_new + timedelta(hours=1),
        )
        db.add_all([rep_old, rep_new])
        db.commit()

    # 2. Máy chưa có lịch sử thay thế vẫn trả 200 với items=[]
    empty_res = client.get(
        f"/api/v1/devices/by-imei/{empty_imei}/replacements",
        headers=tech_headers,
    )
    assert empty_res.status_code == 200
    empty_data = empty_res.json()["data"]
    assert empty_data["matched_device_count"] == 1
    assert empty_data["total_replacements"] == 0
    assert empty_data["items"] == []

    # 3. Cả 3 vai trò đều tra cứu được qua imei_1 hoặc imei_2
    for headers, query_imei in (
        (admin_headers, target_imei_1),
        (tech_headers, target_imei_2),
        (sales_headers, target_imei_1),
    ):
        res = client.get(
            f"/api/v1/devices/by-imei/{query_imei}/replacements",
            headers=headers,
        )
        assert res.status_code == 200
        body = res.json()
        data = body["data"]
        assert data["matched_imei"] == query_imei
        assert data["latest_receipt_code"] == "REC-20260929-0008"
        assert data["latest_status"] == "REFURBISHING"
        assert data["matched_device_count"] == 2
        assert data["total_replacements"] == 2
        assert data["completed_replacements"] == 1
        assert data["pending_replacements"] == 1
        assert Decimal(str(data["total_replacement_cost"])) == Decimal("2410000.00")

        # Sắp xếp mới nhất trước
        items = data["items"]
        assert items[0]["part_code"] == "IC-U2-HYDRA-01"
        assert items[0]["is_completed"] is False
        assert items[0]["quantity"] == 2
        assert Decimal(str(items[0]["line_total_cost"])) == Decimal("1160000.00")
        assert items[1]["part_code"] == "BAT-IP14P-01"
        assert items[1]["is_completed"] is True
        assert items[1]["replaced_by_name"] is not None

        # Zero PII người bán/mua (BR-06)
        all_keys = _collect_dict_keys(body)
        assert FORBIDDEN_PII_KEYS.isdisjoint(all_keys)
        serialized = res.text
        for pii_value in ("Lê Thị Hồng Nhung", "0988777666", "001199887766", "99 Cầu Giấy"):
            assert pii_value not in serialized
