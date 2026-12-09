from collections.abc import Generator
from datetime import date, datetime, timedelta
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
    DeviceImage,
    DeviceModel,
    ImageType,
    InspectionCriterion,
    User,
)


@pytest.fixture
def catalog_audit_context() -> Generator[tuple[TestClient, sessionmaker[Session]]]:
    """Khởi tạo DB PostgreSQL tạm đã migrate & seed cho BE-032 phần 1 (RDL-09-US-002)."""
    base_url = make_url(settings.DATABASE_URL)
    admin_url = base_url.set(database="postgres")
    temp_db_name = f"test_be032_{uuid4().hex[:12]}"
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


def _receive_and_prepare_device_for_inspection(
    client: TestClient,
    session_factory: sessionmaker[Session],
    *,
    sales_headers: dict[str, str],
    tech_headers: dict[str, str],
    model_id: str,
    imei_1: str,
) -> str:
    """Tiếp nhận thiết bị BM-01, gắn đủ 4 ảnh góc TR-01 và khóa nhận kiểm định."""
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


def _build_all_pass_details(session_factory: sessionmaker[Session]) -> list[dict[str, Any]]:
    with session_factory() as db:
        criteria = list(
            db.scalars(
                select(InspectionCriterion).order_by(InspectionCriterion.display_order.asc())
            ).all()
        )
    assert len(criteria) == 25
    return [
        {
            "criteria_id": item.criteria_id,
            "result_status": "PASS",
            "deducted_points": 0,
            "note": "Đạt chuẩn kiểm định",
        }
        for item in criteria
    ]


def test_rdl_09_us_002_tc_01_model_crud_price_applies_to_future_inspections_and_audit_logs(
    catalog_audit_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """RDL-09-US-002-TC-01: CRUD dòng máy, sửa BaseMarketPrice chỉ áp phiếu sau & ghi AuditLog."""
    client, session_factory = catalog_audit_context
    admin_headers = {"Authorization": f"Bearer {_login(client, 'admin', 'Admin@123', 'WEB')}"}
    sales_headers = {
        "Authorization": f"Bearer {_login(client, 'salesperson', 'Sales@123', 'WEB')}"
    }
    tech_headers = {
        "Authorization": f"Bearer {_login(client, 'technician', 'Tech@123', 'ANDROID')}"
    }

    # 1. Tạo mới dòng máy thành công (HTTP 201)
    create_resp = client.post(
        "/api/v1/device-models",
        headers=admin_headers,
        json={
            "device_type": "SMARTPHONE",
            "brand": "Apple",
            "model_name": "iPhone 16 Pro",
            "storage_capacity": "256GB",
            "base_market_price": "20000000.00",
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    created = create_resp.json()["data"]
    model_id = created["model_id"]
    assert created["brand"] == "Apple"
    assert created["model_name"] == "iPhone 16 Pro"
    assert created["storage_capacity"] == "256GB"
    assert Decimal(str(created["base_market_price"])) == Decimal("20000000.00")
    assert created["updated_at"] is not None

    # 2. Chặn tạo trùng tổ hợp (brand, model_name, storage_capacity) không phân biệt hoa thường
    dup_resp = client.post(
        "/api/v1/device-models",
        headers=admin_headers,
        json={
            "device_type": "SMARTPHONE",
            "brand": "apple",
            "model_name": "iphone 16 pro",
            "storage_capacity": "256gb",
            "base_market_price": "21000000.00",
        },
    )
    assert dup_resp.status_code == 409
    assert dup_resp.json()["success"] is False

    # 3. Chặn giá tham chiếu âm (HTTP 422)
    neg_resp = client.post(
        "/api/v1/device-models",
        headers=admin_headers,
        json={
            "device_type": "TABLET_SIM",
            "brand": "Samsung",
            "model_name": "Galaxy Tab S9 5G",
            "storage_capacity": "256GB",
            "base_market_price": "-500000",
        },
    )
    assert neg_resp.status_code == 422

    # 4. Nộp phiếu kiểm định #1 trước khi đổi giá -> SuggestedPrice = 20,000,000
    all_pass = _build_all_pass_details(session_factory)
    dev_before_id = _receive_and_prepare_device_for_inspection(
        client,
        session_factory,
        sales_headers=sales_headers,
        tech_headers=tech_headers,
        model_id=model_id,
        imei_1="359000000000101",
    )
    insp_before_resp = client.post(
        "/api/v1/inspections",
        headers=tech_headers,
        json={
            "device_id": dev_before_id,
            "client_offline_id": f"be032-before-{uuid4().hex[:8]}",
            "details": all_pass,
        },
    )
    assert insp_before_resp.status_code == 201, insp_before_resp.text
    insp_before_id = insp_before_resp.json()["data"]["record_id"]
    assert Decimal(str(insp_before_resp.json()["data"]["suggested_price"])) == Decimal(
        "20000000.00"
    )

    # 5. Admin cập nhật BaseMarketPrice mới = 18,500,000 (HTTP 200)
    patch_resp = client.patch(
        f"/api/v1/device-models/{model_id}",
        headers=admin_headers,
        json={"base_market_price": "18500000.00"},
    )
    assert patch_resp.status_code == 200, patch_resp.text
    patched = patch_resp.json()["data"]
    assert Decimal(str(patched["base_market_price"])) == Decimal("18500000.00")

    # 6. Phiếu cũ vẫn giữ giá đề xuất cũ 20,000,000
    get_old_insp = client.get(f"/api/v1/inspections/{insp_before_id}", headers=admin_headers)
    assert get_old_insp.status_code == 200
    assert Decimal(str(get_old_insp.json()["data"]["suggested_price"])) == Decimal("20000000.00")

    # 7. Phiếu kiểm định #2 sau khi đổi giá tự động áp dụng BaseMarketPrice mới = 18,500,000
    dev_after_id = _receive_and_prepare_device_for_inspection(
        client,
        session_factory,
        sales_headers=sales_headers,
        tech_headers=tech_headers,
        model_id=model_id,
        imei_1="359000000000102",
    )
    insp_after_resp = client.post(
        "/api/v1/inspections",
        headers=tech_headers,
        json={
            "device_id": dev_after_id,
            "client_offline_id": f"be032-after-{uuid4().hex[:8]}",
            "details": all_pass,
        },
    )
    assert insp_after_resp.status_code == 201, insp_after_resp.text
    assert Decimal(str(insp_after_resp.json()["data"]["suggested_price"])) == Decimal(
        "18500000.00"
    )

    # 8. Tra cứu GET /api/v1/audit-logs xác nhận ghi đầy đủ actor & payload before/after
    audit_resp = client.get(
        "/api/v1/audit-logs",
        headers=admin_headers,
        params={"entity_name": "device_models", "page": 1, "page_size": 10},
    )
    assert audit_resp.status_code == 200, audit_resp.text
    audit_data = audit_resp.json()["data"]
    assert audit_data["total"] >= 2
    assert "DEVICE_MODEL_CREATE" in audit_data["available_actions"]
    assert "DEVICE_MODEL_UPDATE" in audit_data["available_actions"]
    assert "device_models" in audit_data["available_entities"]
    assert any(opt["username"] == "admin" for opt in audit_data["available_actors"])

    update_logs = [item for item in audit_data["items"] if item["action"] == "DEVICE_MODEL_UPDATE"]
    assert len(update_logs) == 1
    assert update_logs[0]["actor_username"] == "admin"
    assert update_logs[0]["entity_id"] == model_id
    price_change = update_logs[0]["payload_json"]["changes"]["base_market_price"]
    assert Decimal(str(price_change["before"])) == Decimal("20000000.00")
    assert Decimal(str(price_change["after"])) == Decimal("18500000.00")

    # 9. Kiểm tra bộ lọc search + action + ngày hôm nay
    today_str = date.today().isoformat()
    filtered_resp = client.get(
        "/api/v1/audit-logs",
        headers=admin_headers,
        params={
            "action": "DEVICE_MODEL_UPDATE",
            "date_from": today_str,
            "date_to": today_str,
            "search": "iPhone 16 Pro",
        },
    )
    assert filtered_resp.status_code == 200
    assert filtered_resp.json()["data"]["total"] == 1


def test_rdl_09_us_002_tc_02_criteria_update_and_deduction_bounds_validation(
    catalog_audit_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """RDL-09-US-002-TC-02: Cập nhật tiêu chí BM-02 & chặn max_deduction < min_deduction (422)."""
    client, _ = catalog_audit_context
    admin_headers = {"Authorization": f"Bearer {_login(client, 'admin', 'Admin@123', 'WEB')}"}

    # 1. Cập nhật hợp lệ tiêu chí CK08 (hỗ trợ lowercase trong path)
    ok_resp = client.patch(
        "/api/v1/criteria/ck08",
        headers=admin_headers,
        json={
            "min_deduction": 4,
            "max_deduction": 12,
            "pass_standard": "Dung lượng pin tối đa >= 85%, không phồng và sạc ổn định.",
        },
    )
    assert ok_resp.status_code == 200, ok_resp.text
    updated = ok_resp.json()["data"]
    assert updated["criteria_id"] == "CK08"
    assert updated["min_deduction"] == 4
    assert updated["max_deduction"] == 12
    assert "85%" in updated["pass_standard"]

    # Kiểm tra GET /api/v1/criteria phản ánh khung điểm mới
    list_resp = client.get("/api/v1/criteria", headers=admin_headers)
    assert list_resp.status_code == 200
    ck08 = next(item for item in list_resp.json()["data"]["items"] if item["criteria_id"] == "CK08")
    assert ck08["min_deduction"] == 4
    assert ck08["max_deduction"] == 12

    # 2. TC-02 chính: gửi min_deduction=10, max_deduction=5 -> từ chối HTTP 422
    invalid_both = client.patch(
        "/api/v1/criteria/CK08",
        headers=admin_headers,
        json={"min_deduction": 10, "max_deduction": 5},
    )
    assert invalid_both.status_code == 422
    assert invalid_both.json()["success"] is False

    # 3. TC-02 chéo với DB: hiện min=4, chỉ gửi max_deduction=2 -> HTTP 422
    invalid_max_only = client.patch(
        "/api/v1/criteria/CK08",
        headers=admin_headers,
        json={"max_deduction": 2},
    )
    assert invalid_max_only.status_code == 422

    # 4. TC-02 chéo với DB: hiện max=12, chỉ gửi min_deduction=15 -> HTTP 422
    invalid_min_only = client.patch(
        "/api/v1/criteria/CK08",
        headers=admin_headers,
        json={"min_deduction": 15},
    )
    assert invalid_min_only.status_code == 422

    # 5. Âm điểm, payload rỗng -> HTTP 422; mã không tồn tại -> HTTP 404
    assert (
        client.patch(
            "/api/v1/criteria/CK08",
            headers=admin_headers,
            json={"min_deduction": -1},
        ).status_code
        == 422
    )
    assert client.patch("/api/v1/criteria/CK08", headers=admin_headers, json={}).status_code == 422
    assert (
        client.patch(
            "/api/v1/criteria/CK99",
            headers=admin_headers,
            json={"min_deduction": 1, "max_deduction": 5},
        ).status_code
        == 404
    )

    # 6. Xác nhận AuditLog đã ghi nhận CRITERIA_UPDATE
    audit_resp = client.get(
        "/api/v1/audit-logs",
        headers=admin_headers,
        params={"action": "CRITERIA_UPDATE"},
    )
    assert audit_resp.status_code == 200
    items = audit_resp.json()["data"]["items"]
    assert len(items) == 1
    assert items[0]["entity_name"] == "inspection_criteria"
    assert items[0]["entity_id"] == "CK08"
    assert items[0]["payload_json"]["changes"]["max_deduction"]["after"] == 12


def test_be_032_rbac_and_edge_validations(
    catalog_audit_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """RBAC 401/403 cho các endpoint quản trị + 404/409/422 ở biên."""
    client, session_factory = catalog_audit_context
    admin_headers = {"Authorization": f"Bearer {_login(client, 'admin', 'Admin@123', 'WEB')}"}
    sales_headers = {
        "Authorization": f"Bearer {_login(client, 'salesperson', 'Sales@123', 'WEB')}"
    }
    tech_headers = {
        "Authorization": f"Bearer {_login(client, 'technician', 'Tech@123', 'ANDROID')}"
    }

    with session_factory() as db:
        models = list(db.scalars(select(DeviceModel).order_by(DeviceModel.model_id.asc())).all())
        assert len(models) >= 2
        first_model_id = models[0].model_id
        second_model = models[1]
        second_signature = (
            second_model.brand,
            second_model.model_name,
            second_model.storage_capacity,
        )

    # Chưa đăng nhập -> HTTP 401
    assert (
        client.post(
            "/api/v1/device-models",
            json={
                "device_type": "SMARTPHONE",
                "brand": "Apple",
                "model_name": "Test Unauth",
                "storage_capacity": "128GB",
                "base_market_price": "10000000",
            },
        ).status_code
        == 401
    )
    assert (
        client.patch(
            f"/api/v1/device-models/{first_model_id}",
            json={"base_market_price": "10000000"},
        ).status_code
        == 401
    )
    assert client.patch("/api/v1/criteria/CK01", json={"max_deduction": 6}).status_code == 401
    assert client.get("/api/v1/audit-logs").status_code == 401

    # SALESPERSON & TECHNICIAN bị chặn 403 khi ghi danh mục hoặc xem AuditLog
    for non_admin_headers in (sales_headers, tech_headers):
        assert (
            client.post(
                "/api/v1/device-models",
                headers=non_admin_headers,
                json={
                    "device_type": "SMARTPHONE",
                    "brand": "Apple",
                    "model_name": "Forbidden Model",
                    "storage_capacity": "128GB",
                    "base_market_price": "10000000",
                },
            ).status_code
            == 403
        )
        assert (
            client.patch(
                f"/api/v1/device-models/{first_model_id}",
                headers=non_admin_headers,
                json={"base_market_price": "10000000"},
            ).status_code
            == 403
        )
        assert (
            client.patch(
                "/api/v1/criteria/CK01",
                headers=non_admin_headers,
                json={"max_deduction": 6},
            ).status_code
            == 403
        )
        assert client.get("/api/v1/audit-logs", headers=non_admin_headers).status_code == 403

        # Nhưng vẫn được đọc danh mục dòng máy & tiêu chí BM-02
        assert client.get("/api/v1/device-models", headers=non_admin_headers).status_code == 200
        assert client.get("/api/v1/criteria", headers=non_admin_headers).status_code == 200

    # Cập nhật dòng máy không tồn tại -> 404
    assert (
        client.patch(
            "/api/v1/device-models/mdl-khong-ton-tai",
            headers=admin_headers,
            json={"base_market_price": "9999000"},
        ).status_code
        == 404
    )

    # Cập nhật dòng máy trùng tổ hợp (brand, model_name, storage_capacity) của dòng khác -> 409
    assert (
        client.patch(
            f"/api/v1/device-models/{first_model_id}",
            headers=admin_headers,
            json={
                "brand": second_signature[0],
                "model_name": second_signature[1],
                "storage_capacity": second_signature[2],
            },
        ).status_code
        == 409
    )

    # Khoảng ngày không hợp lệ trên GET /api/v1/audit-logs -> 422
    today = date.today()
    invalid_range = client.get(
        "/api/v1/audit-logs",
        headers=admin_headers,
        params={
            "date_from": today.isoformat(),
            "date_to": (today - timedelta(days=3)).isoformat(),
        },
    )
    assert invalid_range.status_code == 422


def test_be_032_audit_logs_sanitizes_pii_and_secrets_recursively(
    catalog_audit_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Đảm bảo GET /api/v1/audit-logs che/loại bỏ mọi PII & mật khẩu lồng sâu (BR-06, NFR-03)."""
    client, session_factory = catalog_audit_context
    admin_headers = {"Authorization": f"Bearer {_login(client, 'admin', 'Admin@123', 'WEB')}"}

    with session_factory() as db:
        admin_user = db.scalar(select(User).where(User.username == "admin"))
        assert admin_user is not None
        sentinel_id = f"sentinel-{uuid4().hex[:8]}"
        db.add(
            AuditLog(
                log_id=str(uuid4()),
                actor_id=admin_user.user_id,
                action="DEVICE_RECEIVE",
                entity_name="devices",
                entity_id=sentinel_id,
                payload_json={
                    "receipt_code": "REC-TEST-9999",
                    "phone_number": "0988777666",
                    "cccd_number": "001099008877",
                    "address": "99 Đường Láng, Đống Đa, Hà Nội",
                    "password": "PlainSecretPassword!",
                    "password_hash": "$2b$12$fakehashvalue",
                    "nested": {
                        "seller_phone": "0911222333",
                        "seller_address": "123 Cầu Giấy",
                        "access_token": "jwt.secret.token",
                    },
                    "items": [
                        {
                            "buyer_cccd": "079099004455",
                            "secret": "top-secret-key",
                            "note": "Ghi chú an toàn",
                        }
                    ],
                },
                created_at=datetime.now(),
            )
        )
        db.commit()

    resp = client.get(
        "/api/v1/audit-logs",
        headers=admin_headers,
        params={"search": sentinel_id},
    )
    assert resp.status_code == 200, resp.text
    items = resp.json()["data"]["items"]
    assert len(items) == 1
    payload = items[0]["payload_json"]
    raw_text = str(payload)

    # Không bao giờ lọt chuỗi PII/secret gốc
    for forbidden_value in (
        "0988777666",
        "001099008877",
        "99 Đường Láng",
        "PlainSecretPassword!",
        "$2b$12$fakehashvalue",
        "0911222333",
        "123 Cầu Giấy",
        "jwt.secret.token",
        "079099004455",
        "top-secret-key",
    ):
        assert forbidden_value not in raw_text

    # Các trường nhạy cảm đã được redact/mask đúng chuẩn
    assert "address" not in payload
    assert "password" not in payload
    assert "password_hash" not in payload
    assert payload["phone_number"] == "******7666"
    assert payload["cccd_number"] == "********8877"
    assert payload["nested"]["seller_phone"] == "******2333"
    assert "seller_address" not in payload["nested"]
    assert "access_token" not in payload["nested"]
    assert payload["items"][0]["buyer_cccd"] == "********4455"
    assert "secret" not in payload["items"][0]
    assert payload["items"][0]["note"] == "Ghi chú an toàn"
