from collections.abc import Generator
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path
from threading import Barrier
from uuid import uuid4

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select, text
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
    Device,
    ImageType,
    InspectionDetail,
    InspectionRecord,
    User,
    UserRole,
)
from app.models.common import generate_uuid_str

VALID_JPEG_BYTES = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xd9"


@pytest.fixture
def be020_context(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[tuple[TestClient, sessionmaker[Session]]]:
    """Tạo TestClient kết nối PostgreSQL tạm đã migrate (0002) & seed đầy đủ cho BE-020."""
    upload_dir = tmp_path / "uploads"
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(upload_dir))

    base_url = make_url(settings.DATABASE_URL)
    admin_url = base_url.set(database="postgres")
    temp_db_name = f"test_be020_{uuid4().hex[:12]}"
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


def _prepare_inspecting_device(
    client: TestClient,
    sales_headers: dict[str, str],
    tech_headers: dict[str, str],
    *,
    imei_1: str,
    model_id: str = "mdl-apple-ip14pro-256",
    start_inspection: bool = True,
) -> str:
    receive_res = client.post(
        "/api/v1/devices/receive",
        json={
            "model_id": model_id,
            "imei_1": imei_1,
            "color": "Deep Purple",
            "seller": {
                "full_name": "Nguyễn Hữu Thành",
                "phone_number": "0909555666",
                "cccd_number": "001098000555",
            },
        },
        headers=sales_headers,
    )
    assert receive_res.status_code == 201
    device_id = receive_res.json()["data"]["device_id"]

    for angle in (ImageType.FRONT, ImageType.BACK, ImageType.LEFT_EDGE, ImageType.RIGHT_EDGE):
        img_res = client.post(
            f"/api/v1/devices/{device_id}/images",
            data={"image_type": angle.value},
            files={"file": (f"{angle.value.lower()}.jpg", VALID_JPEG_BYTES, "image/jpeg")},
            headers=sales_headers,
        )
        assert img_res.status_code == 201

    if start_inspection:
        start_res = client.post(
            f"/api/v1/devices/{device_id}/start-inspection",
            headers=tech_headers,
        )
        assert start_res.status_code == 200

    return device_id


def _build_25_details(overrides: dict[str, dict] | None = None) -> list[dict]:
    override_map = overrides or {}
    items: list[dict] = []
    for idx in range(1, 26):
        cid = f"CK{idx:02d}"
        base = {
            "criteria_id": cid,
            "result_status": "PASS",
            "deducted_points": 0,
        }
        if cid in override_map:
            base.update(override_map[cid])
        items.append(base)
    return items


def test_rdl_03_us_004_tc_01_submit_25_items_suggested_part_gate1_pass_and_get_detail(
    be020_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """RDL-03-US-004-TC-01: Nộp đủ 25 mục BM-02 + suggested_part_id -> HTTP 201 & GET chi tiết."""
    client, session_factory = be020_context
    sales_headers = _login_headers(client, "salesperson", "Sales@123")
    tech_headers = _login_headers(client, "technician", "Tech@123")
    admin_headers = _login_headers(client, "admin", "Admin@123")

    device_id = _prepare_inspecting_device(
        client,
        sales_headers,
        tech_headers,
        imei_1="353912345600001",
    )

    payload = {
        "device_id": device_id,
        "client_offline_id": "room-draft-20261204-tc01",
        "details": _build_25_details(
            {
                "CK01": {
                    "result_status": "DEGRADED",
                    "deducted_points": 4,
                    "note": "Trầy nhẹ cạnh dưới",
                    "evidence_image_url": "/uploads/defects/ck01.jpg",
                },
                "CK08": {
                    "result_status": "FAIL_REPLACE",
                    "deducted_points": 8,
                    "suggested_part_id": "part-bat-ip14p-01",
                    "note": "Pin chai còn 78%",
                    "evidence_image_url": "/uploads/defects/ck08.jpg",
                },
            }
        ),
    }
    res = client.post("/api/v1/inspections", json=payload, headers=tech_headers)
    assert res.status_code == 201
    body = res.json()
    assert body["success"] is True
    assert body["code"] == 201

    data = body["data"]
    record_id = data["record_id"]
    assert data["device_id"] == device_id
    assert data["client_offline_id"] == "room-draft-20261204-tc01"
    assert data["overall_score"] == 88
    assert data["overall_grade"] == "B"
    assert Decimal(str(data["total_replacement_cost"])) == Decimal("1250000.00")
    assert Decimal(str(data["suggested_price"])) == Decimal("15030000.00")
    assert data["device_status"] == "INSPECTING"
    assert data["is_rejected"] is False
    assert data["requires_refurbish"] is True
    assert data["is_idempotent_replay"] is False
    assert data["recommended_warranty_months"] == 6
    assert len(data["details"]) == 25

    ck08 = next(item for item in data["details"] if item["criteria_id"] == "CK08")
    assert ck08["suggested_part_id"] == "part-bat-ip14p-01"
    assert ck08["suggested_part"]["part_code"] == "BAT-IP14P-01"

    # GET /api/v1/inspections/{record_id} cho mọi vai trò đã xác thực
    for hdrs in (tech_headers, sales_headers, admin_headers):
        detail_res = client.get(f"/api/v1/inspections/{record_id}", headers=hdrs)
        assert detail_res.status_code == 200
        detail_data = detail_res.json()["data"]
        assert detail_data["record_id"] == record_id
        assert len(detail_data["details"]) == 25
        assert [d["display_order"] for d in detail_data["details"]] == list(range(1, 26))

    # Xác nhận lưu đầy đủ trong PostgreSQL và timeline thiết bị
    with session_factory() as db:
        db_record = db.get(InspectionRecord, record_id)
        assert db_record is not None
        detail_count = db.scalar(
            select(func.count())
            .select_from(InspectionDetail)
            .where(InspectionDetail.record_id == record_id)
        )
        assert detail_count == 25
        submit_audit = db.scalar(
            select(AuditLog).where(
                AuditLog.entity_name == "inspection_records",
                AuditLog.entity_id == record_id,
                AuditLog.action == "INSPECTION_SUBMIT",
            )
        )
        assert submit_audit is not None

    dev_detail = client.get(f"/api/v1/devices/{device_id}", headers=sales_headers)
    assert dev_detail.status_code == 200
    assert dev_detail.json()["data"]["latest_inspection"]["record_id"] == record_id


def test_be_020_gate1_auto_reject_below_60_and_ck25_critical(
    be020_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Cổng 1 (TR-04): Score < 60 hoặc CK25 FAIL_REPLACE -> REJECTED -> RETURNED_TO_SELLER."""
    client, session_factory = be020_context
    sales_headers = _login_headers(client, "salesperson", "Sales@123")
    tech_headers = _login_headers(client, "technician", "Tech@123")

    # Ca 1: Tổng điểm trừ 45đ -> Score = 55 (< 60) -> REJECTED -> RETURNED_TO_SELLER
    dev_low_score = _prepare_inspecting_device(
        client,
        sales_headers,
        tech_headers,
        imei_1="353912345600002",
    )
    res_low = client.post(
        "/api/v1/inspections",
        json={
            "device_id": dev_low_score,
            "client_offline_id": "room-gate1-low-score",
            "details": _build_25_details(
                {
                    "CK04": {"result_status": "DEGRADED", "deducted_points": 25},
                    "CK06": {"result_status": "DEGRADED", "deducted_points": 20},
                }
            ),
        },
        headers=tech_headers,
    )
    assert res_low.status_code == 201
    low_data = res_low.json()["data"]
    assert low_data["overall_score"] == 55
    assert low_data["overall_grade"] == "REJECTED"
    assert low_data["is_rejected"] is True
    assert low_data["device_status"] == "RETURNED_TO_SELLER"
    assert low_data["recommended_warranty_months"] is None

    # Ca 2: Score = 85 (>= 60) nhưng CK25 FAIL_REPLACE (cho phép gắn linh kiện stock=0 ở hạng khác)
    dev_ck25 = _prepare_inspecting_device(
        client,
        sales_headers,
        tech_headers,
        imei_1="353912345600003",
        model_id="mdl-apple-ip15pm-256",
    )
    res_ck25 = client.post(
        "/api/v1/inspections",
        json={
            "device_id": dev_ck25,
            "client_offline_id": "room-gate1-ck25-critical",
            "details": _build_25_details(
                {
                    "CK04": {
                        "result_status": "FAIL_REPLACE",
                        "deducted_points": 10,
                        "suggested_part_id": "part-scr-ip15pm-01",
                    },
                    "CK25": {
                        "result_status": "FAIL_REPLACE",
                        "deducted_points": 15,
                        "note": "Mainboard có dấu hiệu câu dây IC nguồn",
                    },
                }
            ),
        },
        headers=tech_headers,
    )
    assert res_ck25.status_code == 201
    ck25_data = res_ck25.json()["data"]
    assert ck25_data["overall_score"] == 75
    assert ck25_data["overall_grade"] == "REJECTED"
    assert ck25_data["is_rejected"] is True
    assert ck25_data["device_status"] == "RETURNED_TO_SELLER"

    with session_factory() as db:
        for dev_id in (dev_low_score, dev_ck25):
            db_dev = db.get(Device, dev_id)
            assert db_dev is not None and db_dev.status == "RETURNED_TO_SELLER"
            gate1_log = db.scalar(
                select(AuditLog).where(
                    AuditLog.entity_name == "devices",
                    AuditLog.entity_id == dev_id,
                    AuditLog.action == "GATE1_REJECTED",
                )
            )
            assert gate1_log is not None
            assert gate1_log.payload_json["notify_roles"] == ["SALESPERSON", "ADMIN"]


def test_rdl_03_us_004_tc_02_invalid_payload_rolls_back_atomically(
    be020_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """RDL-03-US-004-TC-02: Thiếu 25 mục, sai khung [min..max], sai part, sai status -> rollback."""
    client, session_factory = be020_context
    sales_headers = _login_headers(client, "salesperson", "Sales@123")
    tech_headers = _login_headers(client, "technician", "Tech@123")

    # Tạo kỹ thuật viên thứ 2 để test khóa nhận máy TR-02
    with session_factory() as db:
        other_tech = User(
            user_id=generate_uuid_str(),
            username="tech2",
            password_hash=hash_password("Tech@123"),
            full_name="Kỹ thuật viên B",
            role=UserRole.TECHNICIAN.value,
            is_active=True,
        )
        db.add(other_tech)
        db.commit()
    tech2_headers = _login_headers(client, "tech2", "Tech@123")

    pending_device_id = _prepare_inspecting_device(
        client,
        sales_headers,
        tech_headers,
        imei_1="353912345600004",
        start_inspection=False,
    )
    active_device_id = _prepare_inspecting_device(
        client,
        sales_headers,
        tech_headers,
        imei_1="353912345600005",
        start_inspection=True,
    )

    # 1. Thiết bị chưa qua start-inspection (còn PENDING_INSPECTION) -> HTTP 409
    not_started_res = client.post(
        "/api/v1/inspections",
        json={"device_id": pending_device_id, "details": _build_25_details()},
        headers=tech_headers,
    )
    assert not_started_res.status_code == 409

    # 2. Kỹ thuật viên khác nộp cho máy đang do technician giữ -> HTTP 409
    wrong_tech_res = client.post(
        "/api/v1/inspections",
        json={"device_id": active_device_id, "details": _build_25_details()},
        headers=tech2_headers,
    )
    assert wrong_tech_res.status_code == 409

    # 3. Thiếu 1 mục (chỉ gửi 24/25) -> HTTP 400
    items_24 = _build_25_details()[:-1]
    res_24 = client.post(
        "/api/v1/inspections",
        json={"device_id": active_device_id, "details": items_24},
        headers=tech_headers,
    )
    assert res_24.status_code == 400

    # 4. Trùng criteria_id -> HTTP 400
    dup_items = _build_25_details()
    dup_items[-1]["criteria_id"] = "CK01"
    res_dup = client.post(
        "/api/v1/inspections",
        json={"device_id": active_device_id, "details": dup_items},
        headers=tech_headers,
    )
    assert res_dup.status_code == 400

    # 5. Điểm trừ vượt khung [min..max] (CK08 max=8) -> HTTP 400
    bad_pts = _build_25_details(
        {"CK08": {"result_status": "FAIL_REPLACE", "deducted_points": 99}}
    )
    res_bad_pts = client.post(
        "/api/v1/inspections",
        json={"device_id": active_device_id, "details": bad_pts},
        headers=tech_headers,
    )
    assert res_bad_pts.status_code == 400

    # 6. PASS có deducted_points > 0 hoặc gắn suggested_part_id -> HTTP 400
    pass_with_part = _build_25_details(
        {"CK08": {"result_status": "PASS", "suggested_part_id": "part-bat-ip14p-01"}}
    )
    assert (
        client.post(
            "/api/v1/inspections",
            json={"device_id": active_device_id, "details": pass_with_part},
            headers=tech_headers,
        ).status_code
        == 400
    )

    # 7. suggested_part_id không tồn tại -> HTTP 404
    missing_part = _build_25_details(
        {
            "CK08": {
                "result_status": "FAIL_REPLACE",
                "deducted_points": 8,
                "suggested_part_id": "part-khong-ton-tai",
            }
        }
    )
    assert (
        client.post(
            "/api/v1/inspections",
            json={"device_id": active_device_id, "details": missing_part},
            headers=tech_headers,
        ).status_code
        == 404
    )

    # Xác nhận rollback hoàn toàn: không có phiếu hay chi tiết nào bị lưu dở dang
    with session_factory() as db:
        count_records = db.scalar(select(func.count()).select_from(InspectionRecord))
        count_details = db.scalar(select(func.count()).select_from(InspectionDetail))
        assert count_records == 0
        assert count_details == 0


def test_rdl_03_us_003_tc_02_idempotent_client_offline_id_and_concurrency(
    be020_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """RDL-03-US-003-TC-02: Gửi lặp hoặc đồng thời cùng client_offline_id chỉ tạo đúng 1 phiếu."""
    client, session_factory = be020_context
    sales_headers = _login_headers(client, "salesperson", "Sales@123")
    tech_headers = _login_headers(client, "technician", "Tech@123")

    # 1. Thử với ca REJECTED ở Cổng 1 (device chuyển RETURNED_TO_SELLER ngay lần đầu)
    dev1 = _prepare_inspecting_device(
        client,
        sales_headers,
        tech_headers,
        imei_1="353912345600006",
    )
    offline_id_1 = "room-sync-be020-reject-01"
    payload_1 = {
        "device_id": dev1,
        "client_offline_id": offline_id_1,
        "details": _build_25_details(
            {"CK25": {"result_status": "FAIL_REPLACE", "deducted_points": 20}}
        ),
    }

    first_res = client.post("/api/v1/inspections", json=payload_1, headers=tech_headers)
    assert first_res.status_code == 201
    created_id = first_res.json()["data"]["record_id"]
    assert first_res.json()["data"]["device_status"] == "RETURNED_TO_SELLER"

    # Retry sau khi mất phản hồi -> vẫn trả về 200 OK & đúng record_id cũ
    replay_res = client.post("/api/v1/inspections", json=payload_1, headers=tech_headers)
    assert replay_res.status_code == 200
    assert replay_res.json()["data"]["record_id"] == created_id
    assert replay_res.json()["data"]["is_idempotent_replay"] is True

    # 2. Chặn dùng lại client_offline_id cho thiết bị khác -> HTTP 409
    dev2 = _prepare_inspecting_device(
        client,
        sales_headers,
        tech_headers,
        imei_1="353912345600007",
    )
    reuse_other_device = client.post(
        "/api/v1/inspections",
        json={
            "device_id": dev2,
            "client_offline_id": offline_id_1,
            "details": _build_25_details(),
        },
        headers=tech_headers,
    )
    assert reuse_other_device.status_code == 409

    # 3. Gửi 2 luồng đồng thời cùng client_offline_id cho dev2 -> chỉ tạo đúng 1 InspectionRecord
    concurrent_payload = {
        "device_id": dev2,
        "client_offline_id": "room-sync-concurrent-02",
        "details": _build_25_details(),
    }
    barrier = Barrier(2)

    def _submit_worker() -> int:
        barrier.wait(timeout=5)
        resp = client.post("/api/v1/inspections", json=concurrent_payload, headers=tech_headers)
        return resp.status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        statuses = list(pool.map(lambda _: _submit_worker(), range(2)))

    assert sorted(statuses) in ([200, 201], [201, 201]) or set(statuses) <= {200, 201}
    with session_factory() as db:
        dev2_records = db.scalars(
            select(InspectionRecord).where(InspectionRecord.device_id == dev2)
        ).all()
        assert len(dev2_records) == 1

    # 4. Nộp tiếp một client_offline_id KHÁC cho chính dev2 đã có phiếu -> HTTP 409
    second_distinct = client.post(
        "/api/v1/inspections",
        json={
            "device_id": dev2,
            "client_offline_id": "room-sync-duplicate-device-03",
            "details": _build_25_details(),
        },
        headers=tech_headers,
    )
    assert second_distinct.status_code == 409


def test_be_020_rbac_and_not_found(
    be020_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Kiểm tra RBAC (401/403) và 404 không tìm thấy phiếu/thiết bị."""
    client, _ = be020_context
    sales_headers = _login_headers(client, "salesperson", "Sales@123")
    admin_headers = _login_headers(client, "admin", "Admin@123")
    tech_headers = _login_headers(client, "technician", "Tech@123")

    sample_payload = {"device_id": "nonexistent", "details": _build_25_details()}
    assert client.post("/api/v1/inspections", json=sample_payload).status_code == 401
    assert client.get("/api/v1/inspections/nonexistent").status_code == 401

    assert (
        client.post("/api/v1/inspections", json=sample_payload, headers=sales_headers).status_code
        == 403
    )
    assert (
        client.post("/api/v1/inspections", json=sample_payload, headers=admin_headers).status_code
        == 403
    )
    assert (
        client.post("/api/v1/inspections", json=sample_payload, headers=tech_headers).status_code
        == 404
    )
    assert client.get("/api/v1/inspections/nonexistent", headers=admin_headers).status_code == 404
