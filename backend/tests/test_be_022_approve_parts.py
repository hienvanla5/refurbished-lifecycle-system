from collections.abc import Generator
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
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
    ReplacementHistory,
    SparePart,
    User,
)

VALID_JPEG_BYTES = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xd9"


@pytest.fixture
def be022_context(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[tuple[TestClient, sessionmaker[Session]]]:
    """Tạo TestClient kết nối PostgreSQL tạm đã migrate (0002) & seed phục vụ test BE-022."""
    upload_dir = tmp_path / "uploads"
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(upload_dir))

    base_url = make_url(settings.DATABASE_URL)
    admin_url = base_url.set(database="postgres")
    temp_db_name = f"test_be022_{uuid4().hex[:12]}"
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


def _create_record_at_gate2(
    client: TestClient,
    sales_headers: dict[str, str],
    tech_headers: dict[str, str],
    *,
    imei_1: str,
    model_id: str = "mdl-apple-ip14pro-256",
    overrides: dict[str, dict] | None = None,
    agree_gate2: bool = True,
) -> tuple[str, str]:
    receive_res = client.post(
        "/api/v1/devices/receive",
        json={
            "model_id": model_id,
            "imei_1": imei_1,
            "color": "Gold",
            "seller": {
                "full_name": "Nguyễn Thị Minh",
                "phone_number": "0912333444",
                "cccd_number": "001092000333",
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

    assert (
        client.post(
            f"/api/v1/devices/{device_id}/start-inspection",
            headers=tech_headers,
        ).status_code
        == 200
    )

    insp_res = client.post(
        "/api/v1/inspections",
        json={
            "device_id": device_id,
            "client_offline_id": f"room-{imei_1}",
            "details": _build_25_details(overrides),
        },
        headers=tech_headers,
    )
    assert insp_res.status_code == 201
    record_id = insp_res.json()["data"]["record_id"]

    if agree_gate2:
        gate2_res = client.patch(
            f"/api/v1/inspections/{record_id}/seller-decision",
            json={"seller_agreed": True, "note": "Người bán đồng ý thu mua"},
            headers=sales_headers,
        )
        assert gate2_res.status_code == 200
        assert gate2_res.json()["data"]["device_status"] == "WAITING_APPROVAL"

    return device_id, record_id


def test_rdl_06_us_002_tc_01_gate3_atomic_approve_parts_and_override(
    be022_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """RDL-06-US-002-TC-01: Trừ kho Pin (5->4), replacement_history replaced_by=NULL & override."""
    client, session_factory = be022_context
    sales_headers = _login_headers(client, "salesperson", "Sales@123")
    tech_headers = _login_headers(client, "technician", "Tech@123")
    admin_headers = _login_headers(client, "admin", "Admin@123")

    # Đặt tồn Pin part-bat-ip14p-01 = 5 đúng như Given của RDL-06-US-002-TC-01
    with session_factory() as db:
        pin = db.get(SparePart, "part-bat-ip14p-01")
        assert pin is not None
        pin.stock_quantity = 5
        db.commit()

    imei_1 = "353966666600001"
    dev1_id, rec1_id = _create_record_at_gate2(
        client,
        sales_headers,
        tech_headers,
        imei_1=imei_1,
        overrides={
            "CK01": {"result_status": "DEGRADED", "deducted_points": 4},
            "CK08": {
                "result_status": "FAIL_REPLACE",
                "deducted_points": 8,
                "suggested_part_id": "part-bat-ip14p-01",
            },
        },
    )

    # Admin duyệt xuất kho mặc định (không cần body) -> đọc suggested_part_id & trừ 5 -> 4
    approve_res = client.post(
        f"/api/v1/inspections/{rec1_id}/approve-parts",
        headers=admin_headers,
    )
    assert approve_res.status_code == 200
    body = approve_res.json()
    assert body["success"] is True
    assert body["code"] == 200

    data = body["data"]
    assert data["record_id"] == rec1_id
    assert data["device_id"] == dev1_id
    assert data["imei_1"] == imei_1
    assert data["previous_device_status"] == "WAITING_APPROVAL"
    assert data["device_status"] == "REFURBISHING"
    assert data["total_items_issued"] == 1
    assert data["total_units_issued"] == 1
    assert Decimal(str(data["approved_total_cost"])) == Decimal("1250000.00")

    issued = data["items"][0]
    assert issued["criteria_id"] == "CK08"
    assert issued["part_id"] == "part-bat-ip14p-01"
    assert issued["part_code"] == "BAT-IP14P-01"
    assert issued["quantity"] == 1
    assert Decimal(str(issued["unit_cost_snapshot"])) == Decimal("1250000.00")
    assert issued["remaining_stock"] == 4
    assert issued["is_overridden"] is False
    assert issued["original_suggested_part_id"] == "part-bat-ip14p-01"
    assert issued["replaced_by"] is None

    # Kiểm chứng trực tiếp trong PostgreSQL
    with session_factory() as db:
        admin_user = db.scalar(select(User).where(User.username == "admin"))
        assert admin_user is not None
        db_pin = db.get(SparePart, "part-bat-ip14p-01")
        db_dev = db.get(Device, dev1_id)
        db_rec = db.get(InspectionRecord, rec1_id)
        assert db_pin is not None and db_pin.stock_quantity == 4
        assert db_dev is not None and db_dev.status == "REFURBISHING"
        assert db_rec is not None and db_rec.approved_by == admin_user.user_id

        reps = list(
            db.scalars(
                select(ReplacementHistory).where(ReplacementHistory.record_id == rec1_id)
            ).all()
        )
        assert len(reps) == 1
        assert reps[0].part_id == "part-bat-ip14p-01"
        assert reps[0].criteria_id == "CK08"
        assert reps[0].quantity == 1
        assert reps[0].unit_cost_snapshot == Decimal("1250000.00")
        assert reps[0].approved_by == admin_user.user_id
        assert reps[0].replaced_by is None

        audit = db.scalar(
            select(AuditLog).where(
                AuditLog.entity_name == "inspection_records",
                AuditLog.entity_id == rec1_id,
                AuditLog.action == "APPROVE_PARTS",
            )
        )
        assert audit is not None
        assert audit.payload_json["new_status"] == "REFURBISHING"

    # Kiểm chứng Timeline & Endpoint tra cứu IMEI hiển thị bản ghi đã duyệt xuất kho (0 PII)
    detail_res = client.get(f"/api/v1/devices/{dev1_id}", headers=admin_headers)
    assert detail_res.status_code == 200
    event_types = {ev["event_type"] for ev in detail_res.json()["data"]["timeline"]}
    assert "APPROVE_PARTS" in event_types
    assert "PART_REPLACED" in event_types

    imei_res = client.get(f"/api/v1/devices/by-imei/{imei_1}/replacements", headers=tech_headers)
    assert imei_res.status_code == 200
    assert imei_res.json()["data"]["total_replacements"] == 1
    assert imei_res.json()["data"]["items"][0]["replaced_by"] is None

    # Ca 2: Admin điều chỉnh suggested_part_id (hết hàng/None -> linh kiện còn tồn & SL=2)
    dev2_id, rec2_id = _create_record_at_gate2(
        client,
        sales_headers,
        tech_headers,
        imei_1="353966666600002",
        model_id="mdl-apple-ip15pm-256",
        overrides={
            "CK04": {
                "result_status": "FAIL_REPLACE",
                "deducted_points": 10,
                "suggested_part_id": "part-scr-ip15pm-01",  # stock = 0
            },
            "CK15": {
                "result_status": "FAIL_REPLACE",
                "deducted_points": 4,
                "suggested_part_id": None,  # kỹ thuật viên chưa chọn sẵn
            },
        },
    )
    override_res = client.post(
        f"/api/v1/inspections/{rec2_id}/approve-parts",
        json={
            "items": [
                {"criteria_id": "CK04", "part_id": "part-scr-ip14p-01", "quantity": 1},
                {"criteria_id": "CK15", "part_id": "part-spk-apple-01", "quantity": 2},
            ],
            "note": "Admin điều chỉnh màn hình thay thế & chọn 2 cụm loa cho CK15",
        },
        headers=admin_headers,
    )
    assert override_res.status_code == 200
    ov_data = override_res.json()["data"]
    assert ov_data["total_items_issued"] == 2
    assert ov_data["total_units_issued"] == 3
    by_criteria = {item["criteria_id"]: item for item in ov_data["items"]}
    assert by_criteria["CK04"]["is_overridden"] is True
    assert by_criteria["CK04"]["original_suggested_part_id"] == "part-scr-ip15pm-01"
    assert by_criteria["CK04"]["part_id"] == "part-scr-ip14p-01"
    assert by_criteria["CK04"]["remaining_stock"] == 4  # 5 - 1
    assert by_criteria["CK15"]["is_overridden"] is True
    assert by_criteria["CK15"]["original_suggested_part_id"] is None
    assert by_criteria["CK15"]["quantity"] == 2

    with session_factory() as db:
        det_ck04 = db.scalar(
            select(InspectionDetail).where(
                InspectionDetail.record_id == rec2_id,
                InspectionDetail.criteria_id == "CK04",
            )
        )
        det_ck15 = db.scalar(
            select(InspectionDetail).where(
                InspectionDetail.record_id == rec2_id,
                InspectionDetail.criteria_id == "CK15",
            )
        )
        assert det_ck04 is not None and det_ck04.suggested_part_id == "part-scr-ip14p-01"
        assert det_ck15 is not None and det_ck15.suggested_part_id == "part-spk-apple-01"
        assert db.get(Device, dev2_id).status == "REFURBISHING"


def test_rdl_06_us_002_tc_02_rollback_insufficient_stock_single_and_multi_part(
    be022_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """RDL-06-US-002-TC-02 & BR-05: Hết tồn/thiếu tồn ở linh kiện thứ 2 phải rollback toàn bộ."""
    client, session_factory = be022_context
    sales_headers = _login_headers(client, "salesperson", "Sales@123")
    tech_headers = _login_headers(client, "technician", "Tech@123")
    admin_headers = _login_headers(client, "admin", "Admin@123")

    with session_factory() as db:
        pin = db.get(SparePart, "part-bat-ip14p-01")
        cam = db.get(SparePart, "part-cam-ip14p-01")
        assert pin is not None and cam is not None
        pin.stock_quantity = 5
        cam.stock_quantity = 1
        db.commit()

    # Ca 1: Màn hình tồn = 0 kết hợp với Pin tồn = 5 -> phải rollback cả Pin, trả HTTP 409
    dev1_id, rec1_id = _create_record_at_gate2(
        client,
        sales_headers,
        tech_headers,
        imei_1="353966666600003",
        overrides={
            "CK08": {
                "result_status": "FAIL_REPLACE",
                "deducted_points": 8,
                "suggested_part_id": "part-bat-ip14p-01",  # tồn=5 (linh kiện 1 đủ)
            },
            "CK04": {
                "result_status": "FAIL_REPLACE",
                "deducted_points": 10,
                "suggested_part_id": "part-scr-ip15pm-01",  # tồn=0 (linh kiện 2 hết)
            },
        },
    )
    res_zero = client.post(
        f"/api/v1/inspections/{rec1_id}/approve-parts",
        json={"note": "Thử duyệt khi màn hình hết tồn"},
        headers=admin_headers,
    )
    assert res_zero.status_code == 409
    err_zero = res_zero.json()
    assert err_zero["success"] is False
    assert "Linh kiện trong kho không đủ" in err_zero["message"]
    assert err_zero["errors"][0]["part_id"] == "part-scr-ip15pm-01"
    assert err_zero["errors"][0]["available_stock"] == 0
    assert err_zero["errors"][0]["requested_quantity"] == 1

    # Ca 2: 0 < stock < quantity (Pin tồn=5 cần 1, Camera tồn=1 nhưng xuất 2; kèm override CK08)
    dev2_id, rec2_id = _create_record_at_gate2(
        client,
        sales_headers,
        tech_headers,
        imei_1="353966666600004",
        overrides={
            "CK08": {
                "result_status": "FAIL_REPLACE",
                "deducted_points": 8,
                "suggested_part_id": "part-bat-ip15pm-01",
            },
            "CK12": {
                "result_status": "FAIL_REPLACE",
                "deducted_points": 8,
                "suggested_part_id": "part-cam-ip14p-01",
            },
        },
    )
    res_less = client.post(
        f"/api/v1/inspections/{rec2_id}/approve-parts",
        json={
            "items": [
                {"criteria_id": "CK08", "part_id": "part-bat-ip14p-01", "quantity": 1},
                {"criteria_id": "CK12", "part_id": "part-cam-ip14p-01", "quantity": 2},
            ]
        },
        headers=admin_headers,
    )
    assert res_less.status_code == 409
    assert "Linh kiện trong kho không đủ" in res_less.json()["message"]

    # Ca 3: Hai tiêu chí cùng dùng 1 mã linh kiện (tổng cần 2 > tồn 1 của Camera) -> 409
    dev3_id, rec3_id = _create_record_at_gate2(
        client,
        sales_headers,
        tech_headers,
        imei_1="353966666600005",
        overrides={
            "CK12": {
                "result_status": "FAIL_REPLACE",
                "deducted_points": 8,
                "suggested_part_id": "part-cam-ip14p-01",
            },
            "CK13": {
                "result_status": "FAIL_REPLACE",
                "deducted_points": 5,
                "suggested_part_id": "part-cam-ip14p-01",
            },
        },
    )
    assert (
        client.post(
            f"/api/v1/inspections/{rec3_id}/approve-parts",
            headers=admin_headers,
        ).status_code
        == 409
    )

    # Rollback tuyệt đối: tồn Pin = 5, Camera = 1, 0 replacement_history, giữ WAITING_APPROVAL
    with session_factory() as db:
        assert db.get(SparePart, "part-bat-ip14p-01").stock_quantity == 5
        assert db.get(SparePart, "part-cam-ip14p-01").stock_quantity == 1
        assert db.get(SparePart, "part-scr-ip15pm-01").stock_quantity == 0
        for rec_id, dev_id in ((rec1_id, dev1_id), (rec2_id, dev2_id), (rec3_id, dev3_id)):
            assert db.get(Device, dev_id).status == "WAITING_APPROVAL"
            rec = db.get(InspectionRecord, rec_id)
            assert rec is not None and rec.approved_by is None
            assert (
                db.scalar(
                    select(ReplacementHistory).where(ReplacementHistory.record_id == rec_id)
                )
                is None
            )
        # Override trong Ca 2 fail không được ghi đè suggested_part_id trên DB
        det2_ck08 = db.scalar(
            select(InspectionDetail).where(
                InspectionDetail.record_id == rec2_id,
                InspectionDetail.criteria_id == "CK08",
            )
        )
        assert det2_ck08 is not None and det2_ck08.suggested_part_id == "part-bat-ip15pm-01"


def test_be_022_rbac_state_guards_validation_and_concurrency(
    be022_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """RBAC (401/403), chặn trạng thái/lỗi nhập liệu (400/404/409/422) & tranh chấp FOR UPDATE."""
    client, session_factory = be022_context
    sales_headers = _login_headers(client, "salesperson", "Sales@123")
    tech_headers = _login_headers(client, "technician", "Tech@123")
    admin_headers = _login_headers(client, "admin", "Admin@123")

    # Thiết bị sẵn sàng Cổng 3
    dev_ok_id, rec_ok_id = _create_record_at_gate2(
        client,
        sales_headers,
        tech_headers,
        imei_1="353966666600006",
        overrides={
            "CK01": {"result_status": "DEGRADED", "deducted_points": 4},
            "CK08": {
                "result_status": "FAIL_REPLACE",
                "deducted_points": 8,
                "suggested_part_id": "part-bat-ip14p-01",
            },
        },
    )

    # 1. RBAC: 401 chưa đăng nhập, 403 TECHNICIAN và SALESPERSON
    assert client.post(f"/api/v1/inspections/{rec_ok_id}/approve-parts").status_code == 401
    assert (
        client.post(
            f"/api/v1/inspections/{rec_ok_id}/approve-parts",
            headers=tech_headers,
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/inspections/{rec_ok_id}/approve-parts",
            headers=sales_headers,
        ).status_code
        == 403
    )

    # 2. 404 & 422 & 400 validation
    assert (
        client.post(
            "/api/v1/inspections/nonexistent-record/approve-parts",
            headers=admin_headers,
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/v1/inspections/{rec_ok_id}/approve-parts",
            json={"items": []},
            headers=admin_headers,
        ).status_code
        == 422
    )
    assert (
        client.post(
            f"/api/v1/inspections/{rec_ok_id}/approve-parts",
            json={
                "items": [{"criteria_id": "CK08", "part_id": "part-bat-ip14p-01", "quantity": 0}]
            },
            headers=admin_headers,
        ).status_code
        == 422
    )
    assert (
        client.post(
            f"/api/v1/inspections/{rec_ok_id}/approve-parts",
            json={
                "items": [
                    {"criteria_id": "CK08", "part_id": "part-bat-ip14p-01"},
                    {"criteria_id": "CK08", "part_id": "part-bat-ip15pm-01"},
                ]
            },
            headers=admin_headers,
        ).status_code
        == 400
    )
    assert (
        client.post(
            f"/api/v1/inspections/{rec_ok_id}/approve-parts",
            json={"items": [{"criteria_id": "CK01", "part_id": "part-bat-ip14p-01"}]},
            headers=admin_headers,
        ).status_code
        == 400
    )
    assert (
        client.post(
            f"/api/v1/inspections/{rec_ok_id}/approve-parts",
            json={"items": [{"criteria_id": "CK08", "part_id": "part-khong-ton-tai"}]},
            headers=admin_headers,
        ).status_code
        == 404
    )

    # 3. Chặn các trạng thái sai vòng đời -> HTTP 409
    # 3a. Máy đang INSPECTING (chưa qua Cổng 2)
    _, rec_inspecting_id = _create_record_at_gate2(
        client,
        sales_headers,
        tech_headers,
        imei_1="353966666600007",
        overrides={
            "CK08": {
                "result_status": "FAIL_REPLACE",
                "deducted_points": 8,
                "suggested_part_id": "part-bat-ip14p-01",
            }
        },
        agree_gate2=False,
    )
    assert (
        client.post(
            f"/api/v1/inspections/{rec_inspecting_id}/approve-parts",
            headers=admin_headers,
        ).status_code
        == 409
    )

    # 3b. Máy ở WAITING_APPROVAL nhưng có 0 mục FAIL_REPLACE -> 409 (chỉ được đi nhánh LOCKED)
    _, rec_clean_id = _create_record_at_gate2(
        client,
        sales_headers,
        tech_headers,
        imei_1="353966666600008",
        overrides=None,
    )
    assert (
        client.post(
            f"/api/v1/inspections/{rec_clean_id}/approve-parts",
            headers=admin_headers,
        ).status_code
        == 409
    )

    # 3c. Máy bị loại Cổng 1 REJECTED -> 409
    _, rec_rejected_id = _create_record_at_gate2(
        client,
        sales_headers,
        tech_headers,
        imei_1="353966666600009",
        overrides={
            "CK08": {
                "result_status": "FAIL_REPLACE",
                "deducted_points": 8,
                "suggested_part_id": "part-bat-ip14p-01",
            },
            "CK25": {"result_status": "FAIL_REPLACE", "deducted_points": 15},
        },
        agree_gate2=False,
    )
    assert (
        client.post(
            f"/api/v1/inspections/{rec_rejected_id}/approve-parts",
            headers=admin_headers,
        ).status_code
        == 409
    )

    # 3d. Phiếu FAIL_REPLACE thiếu suggested_part_id khi không truyền override -> HTTP 400
    _, rec_missing_part_id = _create_record_at_gate2(
        client,
        sales_headers,
        tech_headers,
        imei_1="353966666600010",
        overrides={"CK08": {"result_status": "FAIL_REPLACE", "deducted_points": 8}},
    )
    assert (
        client.post(
            f"/api/v1/inspections/{rec_missing_part_id}/approve-parts",
            headers=admin_headers,
        ).status_code
        == 400
    )

    # 3e. Phiếu đã khóa bất biến is_locked=True (BR-04) trên hồ sơ riêng -> HTTP 409
    _, rec_locked_id = _create_record_at_gate2(
        client,
        sales_headers,
        tech_headers,
        imei_1="353966666600013",
        overrides={
            "CK08": {
                "result_status": "FAIL_REPLACE",
                "deducted_points": 8,
                "suggested_part_id": "part-bat-ip14p-01",
            }
        },
    )
    with session_factory() as db:
        locked_rec = db.get(InspectionRecord, rec_locked_id)
        assert locked_rec is not None
        locked_rec.is_locked = True
        db.commit()
    assert (
        client.post(
            f"/api/v1/inspections/{rec_locked_id}/approve-parts",
            headers=admin_headers,
        ).status_code
        == 409
    )

    # 4. Tranh chấp đồng thời trên CÙNG 1 phiếu -> đúng 1 luồng 200, 1 luồng 409
    with session_factory() as db:
        db.get(SparePart, "part-bat-ip14p-01").stock_quantity = 5
        db.commit()

    same_rec_barrier = Barrier(2)

    def _same_rec_worker(_: int) -> int:
        same_rec_barrier.wait(timeout=5)
        return client.post(
            f"/api/v1/inspections/{rec_ok_id}/approve-parts",
            headers=admin_headers,
        ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        same_rec_statuses = list(pool.map(_same_rec_worker, [1, 2]))

    assert sorted(same_rec_statuses) == [200, 409]
    assert (
        client.post(
            f"/api/v1/inspections/{rec_ok_id}/approve-parts",
            headers=admin_headers,
        ).status_code
        == 409
    )

    # 5. Tranh chấp đồng thời trên 2 thiết bị khác nhau cùng giành chiếc cuối cùng (stock=1)
    # Bảo đảm SELECT ... FOR UPDATE giữ tồn cuối = 0, không bị âm kho
    with session_factory() as db:
        last_part = db.get(SparePart, "part-ic-u2-hydra-01")
        assert last_part is not None
        last_part.stock_quantity = 1
        db.commit()

    race_dev_a, race_rec_a = _create_record_at_gate2(
        client,
        sales_headers,
        tech_headers,
        imei_1="353966666600011",
        overrides={
            "CK10": {
                "result_status": "FAIL_REPLACE",
                "deducted_points": 5,
                "suggested_part_id": "part-ic-u2-hydra-01",
            }
        },
    )
    race_dev_b, race_rec_b = _create_record_at_gate2(
        client,
        sales_headers,
        tech_headers,
        imei_1="353966666600012",
        overrides={
            "CK10": {
                "result_status": "FAIL_REPLACE",
                "deducted_points": 5,
                "suggested_part_id": "part-ic-u2-hydra-01",
            }
        },
    )

    stock_race_barrier = Barrier(2)

    def _stock_race_worker(target_rec_id: str) -> tuple[str, int]:
        stock_race_barrier.wait(timeout=5)
        res = client.post(
            f"/api/v1/inspections/{target_rec_id}/approve-parts",
            headers=admin_headers,
        )
        return target_rec_id, res.status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        race_results = list(pool.map(_stock_race_worker, [race_rec_a, race_rec_b]))

    assert sorted(code for _, code in race_results) == [200, 409]
    winner_rec_id = next(rid for rid, code in race_results if code == 200)
    loser_rec_id = next(rid for rid, code in race_results if code == 409)
    winner_dev_id = race_dev_a if winner_rec_id == race_rec_a else race_dev_b
    loser_dev_id = race_dev_b if winner_rec_id == race_rec_a else race_dev_a

    with session_factory() as db:
        assert db.get(SparePart, "part-ic-u2-hydra-01").stock_quantity == 0
        assert db.get(SparePart, "part-bat-ip14p-01").stock_quantity == 4
        assert db.get(Device, winner_dev_id).status == "REFURBISHING"
        assert db.get(Device, loser_dev_id).status == "WAITING_APPROVAL"
        assert db.get(Device, dev_ok_id).status == "REFURBISHING"
        assert (
            len(
                db.scalars(
                    select(ReplacementHistory).where(ReplacementHistory.record_id == winner_rec_id)
                ).all()
            )
            == 1
        )
        assert (
            len(
                db.scalars(
                    select(ReplacementHistory).where(ReplacementHistory.record_id == loser_rec_id)
                ).all()
            )
            == 0
        )
