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
from app.core.exceptions import ConflictError
from app.core.security import hash_password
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
    User,
    UserRole,
)
from app.models.common import generate_uuid_str
from app.services import DeviceService

VALID_JPEG_BYTES = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xd9"


@pytest.fixture
def be015_context(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[tuple[TestClient, sessionmaker[Session]]]:
    """Tạo TestClient gắn PostgreSQL DB tạm đã migrate & seed để test BE-015."""
    upload_dir = tmp_path / "uploads"
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(upload_dir))

    base_url = make_url(settings.DATABASE_URL)
    admin_url = base_url.set(database="postgres")
    temp_db_name = f"test_be015_{uuid4().hex[:12]}"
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


def _create_ready_device(
    client: TestClient,
    sales_headers: dict[str, str],
    *,
    imei_1: str,
    upload_all_four: bool = True,
) -> str:
    receive_res = client.post(
        "/api/v1/devices/receive",
        json={
            "model_id": "mdl-apple-ip14pro-256",
            "imei_1": imei_1,
            "color": "Space Black",
            "seller": {
                "full_name": "Ngô Quang Minh",
                "phone_number": "0909123456",
                "cccd_number": "001099000123",
            },
        },
        headers=sales_headers,
    )
    assert receive_res.status_code == 201
    device_id = receive_res.json()["data"]["device_id"]

    angles = (
        (ImageType.FRONT, ImageType.BACK, ImageType.LEFT_EDGE, ImageType.RIGHT_EDGE)
        if upload_all_four
        else (ImageType.FRONT, ImageType.BACK, ImageType.LEFT_EDGE)
    )
    for angle in angles:
        upload_res = client.post(
            f"/api/v1/devices/{device_id}/images",
            data={"image_type": angle.value},
            files={"file": (f"{angle.value.lower()}.jpg", VALID_JPEG_BYTES, "image/jpeg")},
            headers=sales_headers,
        )
        assert upload_res.status_code == 201
    return device_id


def test_get_criteria_returns_25_ordered_bm02_items_and_filters(
    be015_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """GET /api/v1/criteria trả đúng 25 tiêu chí CK01-CK25 cho mọi role đã đăng nhập."""
    client, _ = be015_context

    assert client.get("/api/v1/criteria").status_code == 401

    tech_headers = _login_headers(client, "technician", "Tech@123")
    sales_headers = _login_headers(client, "salesperson", "Sales@123")
    admin_headers = _login_headers(client, "admin", "Admin@123")

    for hdrs in (tech_headers, sales_headers, admin_headers):
        res = client.get("/api/v1/criteria", headers=hdrs)
        assert res.status_code == 200
        body = res.json()
        assert body["success"] is True
        assert body["code"] == 200
        data = body["data"]
        assert data["form_code"] == "BM-02"
        assert data["total"] == 25
        items = data["items"]
        assert len(items) == 25
        assert [item["criteria_id"] for item in items] == [f"CK{i:02d}" for i in range(1, 26)]
        assert [item["display_order"] for item in items] == list(range(1, 26))
        critical_ids = [item["criteria_id"] for item in items if item["is_critical"]]
        assert critical_ids == ["CK25"]

    crit_res = client.get("/api/v1/criteria", params={"is_critical": "true"}, headers=tech_headers)
    assert crit_res.status_code == 200
    assert crit_res.json()["data"]["total"] == 1
    assert crit_res.json()["data"]["items"][0]["criteria_id"] == "CK25"

    group_res = client.get(
        "/api/v1/criteria",
        params={"group_name": "Ngoại quan"},
        headers=tech_headers,
    )
    assert group_res.status_code == 200
    assert group_res.json()["data"]["total"] >= 1
    assert all(item["group_name"] == "Ngoại quan" for item in group_res.json()["data"]["items"])


def test_rdl_03_us_001_tc_01_start_inspection_success_and_rbac(
    be015_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """RDL-03-US-001-TC-01: Technician nhận máy INSPECTING và chặn role trái quyền."""
    client, session_factory = be015_context
    sales_headers = _login_headers(client, "salesperson", "Sales@123")
    tech_headers = _login_headers(client, "technician", "Tech@123")
    admin_headers = _login_headers(client, "admin", "Admin@123")

    device_id = _create_ready_device(client, sales_headers, imei_1="353912345678901")

    # Chỉ TECHNICIAN được phép gọi start-inspection
    assert client.post(f"/api/v1/devices/{device_id}/start-inspection").status_code == 401
    assert (
        client.post(
            f"/api/v1/devices/{device_id}/start-inspection",
            headers=sales_headers,
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/devices/{device_id}/start-inspection",
            headers=admin_headers,
        ).status_code
        == 403
    )

    queue_before = client.get(
        "/api/v1/devices",
        params={"ready_for_inspection_queue": "true"},
        headers=tech_headers,
    )
    assert queue_before.json()["data"]["total"] == 1

    start_res = client.post(
        f"/api/v1/devices/{device_id}/start-inspection",
        headers=tech_headers,
    )
    assert start_res.status_code == 200
    body = start_res.json()
    assert body["success"] is True
    assert body["code"] == 200
    payload = body["data"]
    assert payload["device_id"] == device_id
    assert payload["previous_status"] == "PENDING_INSPECTION"
    assert payload["status"] == "INSPECTING"
    assert payload["has_required_images"] is True
    assert payload["device_model"]["model_id"] == "mdl-apple-ip14pro-256"

    # Sau khi chuyển INSPECTING: biến mất khỏi hàng đợi PENDING_INSPECTION và hiện trong timeline
    queue_after = client.get(
        "/api/v1/devices",
        params={"ready_for_inspection_queue": "true"},
        headers=tech_headers,
    )
    assert queue_after.json()["data"]["total"] == 0

    detail_res = client.get(f"/api/v1/devices/{device_id}", headers=tech_headers)
    assert detail_res.status_code == 200
    timeline_events = [e["event_type"] for e in detail_res.json()["data"]["timeline"]]
    assert "START_INSPECTION" in timeline_events

    with session_factory() as session:
        refreshed = session.get(Device, device_id)
        assert refreshed is not None
        assert refreshed.status == DeviceStatus.INSPECTING.value


def test_rdl_03_us_001_tc_02_prevent_duplicate_claim_sequential_and_concurrent(
    be015_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """RDL-03-US-001-TC-02: Chặn 2 thợ nhận trùng máy (tuần tự & đồng thời HTTP 409)."""
    client, session_factory = be015_context
    sales_headers = _login_headers(client, "salesperson", "Sales@123")
    tech_a_headers = _login_headers(client, "technician", "Tech@123")

    with session_factory() as session:
        tech_b = User(
            user_id=generate_uuid_str(),
            username="technician2",
            password_hash=hash_password("TechB@123"),
            full_name="Kỹ thuật viên B",
            role=UserRole.TECHNICIAN.value,
            is_active=True,
        )
        session.add(tech_b)
        session.commit()
    tech_b_headers = _login_headers(client, "technician2", "TechB@123")

    # 1. Kiểm thử tuần tự qua API
    dev_seq_id = _create_ready_device(client, sales_headers, imei_1="353912345678902")
    assert (
        client.post(
            f"/api/v1/devices/{dev_seq_id}/start-inspection",
            headers=tech_a_headers,
        ).status_code
        == 200
    )

    dup_res = client.post(
        f"/api/v1/devices/{dev_seq_id}/start-inspection",
        headers=tech_b_headers,
    )
    assert dup_res.status_code == 409
    err_body = dup_res.json()
    assert err_body["success"] is False
    assert err_body["code"] == 409
    assert err_body["errors"][0]["type"] == "inspection_already_started"
    assert "Kỹ thuật viên Kiểm định" in err_body["message"]

    # 2. Kiểm thử cạnh tranh thực tế (2 luồng đồng thời với SELECT ... FOR UPDATE trên PostgreSQL)
    dev_race_id = _create_ready_device(client, sales_headers, imei_1="353912345678903")
    with session_factory() as session:
        tech_a_user = session.scalar(select(User).where(User.username == "technician"))
        tech_b_user = session.scalar(select(User).where(User.username == "technician2"))
        assert tech_a_user is not None and tech_b_user is not None
        session.expunge_all()

    barrier = Barrier(2)

    def _claim(actor: User) -> str:
        barrier.wait(timeout=5)
        with session_factory() as thread_session:
            try:
                DeviceService.start_inspection(
                    session=thread_session,
                    device_id=dev_race_id,
                    actor=actor,
                )
                return "SUCCESS"
            except ConflictError:
                return "CONFLICT_409"

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_claim, tech_a_user)
        f2 = pool.submit(_claim, tech_b_user)
        outcomes = sorted([f1.result(timeout=15), f2.result(timeout=15)])

    assert outcomes == ["CONFLICT_409", "SUCCESS"]

    with session_factory() as session:
        start_logs = session.scalars(
            select(AuditLog).where(
                AuditLog.entity_name == "devices",
                AuditLog.entity_id == dev_race_id,
                AuditLog.action == "START_INSPECTION",
            )
        ).all()
        assert len(start_logs) == 1


def test_start_inspection_blocks_missing_images_invalid_status_and_404(
    be015_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Chặn HTTP 400 nếu thiếu 4 ảnh góc (TR-01), 409 nếu sai trạng thái (BR-02) và 404."""
    client, session_factory = be015_context
    sales_headers = _login_headers(client, "salesperson", "Sales@123")
    tech_headers = _login_headers(client, "technician", "Tech@123")

    # 1. Thiếu ảnh góc RIGHT_EDGE -> HTTP 400
    incomplete_id = _create_ready_device(
        client,
        sales_headers,
        imei_1="353912345678904",
        upload_all_four=False,
    )
    missing_img_res = client.post(
        f"/api/v1/devices/{incomplete_id}/start-inspection",
        headers=tech_headers,
    )
    assert missing_img_res.status_code == 400
    assert missing_img_res.json()["errors"][0]["type"] == "missing_four_angle_images"

    # 2. Thiết bị đang ở trạng thái sai (VD: LOCKED) -> HTTP 409
    locked_id = generate_uuid_str()
    with session_factory() as session:
        sales_user = session.scalar(select(User).where(User.username == "salesperson"))
        assert sales_user is not None
        seller = Customer(
            customer_id=generate_uuid_str(),
            full_name="Đỗ Thị Lan",
            phone_number="0912345678",
            customer_type=CustomerType.SELLER.value,
        )
        session.add(seller)
        session.flush()
        session.add(
            Device(
                device_id=locked_id,
                receipt_code="REC-20261202-9001",
                model_id="mdl-apple-ip14pro-256",
                seller_id=seller.customer_id,
                received_by=sales_user.user_id,
                imei_1="353912345678905",
                status=DeviceStatus.LOCKED.value,
            )
        )
        for angle in (ImageType.FRONT, ImageType.BACK, ImageType.LEFT_EDGE, ImageType.RIGHT_EDGE):
            session.add(
                DeviceImage(
                    image_id=generate_uuid_str(),
                    device_id=locked_id,
                    image_type=angle.value,
                    image_url=f"/uploads/devices/{locked_id}/{angle.value.lower()}.jpg",
                    uploaded_by=sales_user.user_id,
                )
            )
        session.commit()

    wrong_status_res = client.post(
        f"/api/v1/devices/{locked_id}/start-inspection",
        headers=tech_headers,
    )
    assert wrong_status_res.status_code == 409
    assert wrong_status_res.json()["errors"][0]["type"] == "invalid_device_status_transition"

    # 3. Không tồn tại -> HTTP 404
    not_found_res = client.post(
        "/api/v1/devices/missing-device-id/start-inspection",
        headers=tech_headers,
    )
    assert not_found_res.status_code == 404
    assert not_found_res.json()["errors"][0]["type"] == "device_not_found"
