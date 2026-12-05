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
from sqlalchemy.exc import InternalError, ProgrammingError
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
    User,
)
from app.services import QRPassportService

VALID_JPEG_BYTES = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xd9"


@pytest.fixture
def be024_context(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[tuple[TestClient, sessionmaker[Session]]]:
    """Tạo TestClient kết nối PostgreSQL tạm đã migrate (0002) & seed phục vụ test BE-024."""
    upload_dir = tmp_path / "uploads"
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(upload_dir))

    base_url = make_url(settings.DATABASE_URL)
    admin_url = base_url.set(database="postgres")
    temp_db_name = f"test_be024_{uuid4().hex[:12]}"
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


def _prepare_device_record(
    client: TestClient,
    sales_headers: dict[str, str],
    tech_headers: dict[str, str],
    admin_headers: dict[str, str],
    *,
    imei_1: str,
    model_id: str = "mdl-apple-ip14pro-256",
    overrides: dict[str, dict] | None = None,
    agree_gate2: bool = True,
    approve_gate3: bool = False,
    complete_refurbish: bool = False,
) -> tuple[str, str, dict | None]:
    """Đưa thiết bị tới trạng thái mong muốn: INSPECTING / WAITING_APPROVAL / REFURBISHING."""
    receive_res = client.post(
        "/api/v1/devices/receive",
        json={
            "model_id": model_id,
            "imei_1": imei_1,
            "color": "Space Black",
            "seller": {
                "full_name": "Lê Thị Mai",
                "phone_number": "0977111222",
                "cccd_number": "001094000888",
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
            json={"seller_agreed": True, "note": "Người bán đồng ý giá thu mua"},
            headers=sales_headers,
        )
        assert gate2_res.status_code == 200
        assert gate2_res.json()["data"]["device_status"] == "WAITING_APPROVAL"

    approve_data: dict | None = None
    if agree_gate2 and approve_gate3:
        gate3_res = client.post(
            f"/api/v1/inspections/{record_id}/approve-parts",
            headers=admin_headers,
        )
        assert gate3_res.status_code == 200
        approve_data = gate3_res.json()["data"]
        assert approve_data["device_status"] == "REFURBISHING"

        if complete_refurbish:
            refurb_res = client.post(
                f"/api/v1/inspections/{record_id}/complete-refurbish",
                json={"note": "Hoàn tất thay linh kiện đạt chuẩn"},
                headers=tech_headers,
            )
            assert refurb_res.status_code == 200
            assert refurb_res.json()["data"]["ready_for_lock"] is True

    return device_id, record_id, approve_data


def test_rdl_06_us_004_tc_01_lock_both_branches_and_qr_passport(
    be024_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """RDL-06-US-004-TC-01: Khóa phiếu cả 2 nhánh hợp lệ, sinh token QR 64 ký tự & AuditLog."""
    client, session_factory = be024_context
    sales_headers = _login_headers(client, "salesperson", "Sales@123")
    tech_headers = _login_headers(client, "technician", "Tech@123")
    admin_headers = _login_headers(client, "admin", "Admin@123")

    # 0. Kiểm tra QRPassportService sinh token 64 ký tự hex ngẫu nhiên an toàn (BR-06)
    generated_tokens = {QRPassportService.generate_token() for _ in range(30)}
    assert len(generated_tokens) == 30
    for token in generated_tokens:
        assert len(token) == 64
        assert QRPassportService.is_valid_token_format(token) is True
    assert QRPassportService.is_valid_token_format("short-token") is False
    assert QRPassportService.is_valid_token_format("G" * 64) is False

    with session_factory() as db:
        admin_user = db.scalar(select(User).where(User.username == "admin"))
        assert admin_user is not None
        admin_id = admin_user.user_id

    # 1. Nhánh 1 (Nhánh tắt): WAITING_APPROVAL (0 FAIL_REPLACE) -> LOCKED
    dev_direct_id, rec_direct_id, _ = _prepare_device_record(
        client,
        sales_headers,
        tech_headers,
        admin_headers,
        imei_1="353988888800001",
        overrides=None,
        agree_gate2=True,
        approve_gate3=False,
    )
    direct_res = client.post(
        f"/api/v1/inspections/{rec_direct_id}/lock",
        json={
            "final_retail_price": 18290000.00,
            "note": "Máy nguyên bản Hạng A 100 điểm, duyệt chốt giá và khóa bất biến",
        },
        headers=admin_headers,
    )
    assert direct_res.status_code == 200
    direct_body = direct_res.json()
    assert direct_body["success"] is True
    assert direct_body["code"] == 200

    d1 = direct_body["data"]
    assert d1["record_id"] == rec_direct_id
    assert d1["device_id"] == dev_direct_id
    assert d1["previous_device_status"] == "WAITING_APPROVAL"
    assert d1["device_status"] == "LOCKED"
    assert d1["lock_branch"] == "DIRECT_WITHOUT_REPLACEMENT"
    assert d1["overall_score"] == 100
    assert d1["overall_grade"] == "A"
    assert d1["recommended_warranty_months"] == 12
    assert Decimal(str(d1["final_retail_price"])) == Decimal("18290000.00")
    assert d1["is_locked"] is True
    assert d1["locked_at"] is not None
    assert d1["approved_by"] == admin_id
    qr_direct = d1["qr_code"]
    assert QRPassportService.is_valid_token_format(qr_direct) is True
    assert d1["public_trace_url"] == QRPassportService.build_public_trace_url(qr_direct)

    # 2. Nhánh 2 (Có thay linh kiện): REFURBISHING (đã complete-refurbish) -> LOCKED
    dev_refurb_id, rec_refurb_id, _ = _prepare_device_record(
        client,
        sales_headers,
        tech_headers,
        admin_headers,
        imei_1="353988888800002",
        overrides={
            "CK01": {"result_status": "DEGRADED", "deducted_points": 4},
            "CK08": {
                "result_status": "FAIL_REPLACE",
                "deducted_points": 8,
                "suggested_part_id": "part-bat-ip14p-01",
            },
        },
        agree_gate2=True,
        approve_gate3=True,
        complete_refurbish=True,
    )
    before_lock = client.get(f"/api/v1/inspections/{rec_refurb_id}", headers=admin_headers).json()[
        "data"
    ]
    assert before_lock["overall_score"] == 96
    assert before_lock["overall_grade"] == "B"
    assert before_lock["ready_for_lock"] is True
    original_suggested = Decimal(str(before_lock["suggested_price"]))

    refurb_lock_res = client.post(
        f"/api/v1/inspections/{rec_refurb_id}/lock",
        json={
            "final_retail_price": 16490000.00,
            "note": "Chốt giá bán lẻ sau khi thay pin chính hãng, niêm phong hồ sơ",
        },
        headers=admin_headers,
    )
    assert refurb_lock_res.status_code == 200
    d2 = refurb_lock_res.json()["data"]
    assert d2["previous_device_status"] == "REFURBISHING"
    assert d2["device_status"] == "LOCKED"
    assert d2["lock_branch"] == "AFTER_REFURBISH"
    assert d2["overall_score"] == 96
    assert d2["overall_grade"] == "B"
    assert d2["recommended_warranty_months"] == 6
    assert Decimal(str(d2["suggested_price"])) == original_suggested
    assert Decimal(str(d2["final_retail_price"])) == Decimal("16490000.00")
    assert d2["is_locked"] is True
    assert d2["locked_at"] is not None
    qr_refurb = d2["qr_code"]
    assert QRPassportService.is_valid_token_format(qr_refurb) is True
    assert qr_refurb != qr_direct

    # 3. Kiểm chứng PostgreSQL + GET /inspections/{id} + GET /devices/{id} Timeline
    with session_factory() as db:
        db_dev1 = db.get(Device, dev_direct_id)
        db_rec1 = db.get(InspectionRecord, rec_direct_id)
        db_dev2 = db.get(Device, dev_refurb_id)
        db_rec2 = db.get(InspectionRecord, rec_refurb_id)
        assert db_dev1 is not None and db_dev1.status == "LOCKED" and db_dev1.qr_code == qr_direct
        assert db_rec1 is not None and db_rec1.is_locked is True and db_rec1.locked_at is not None
        assert db_rec1.final_retail_price == Decimal("18290000.00")
        assert db_dev2 is not None and db_dev2.status == "LOCKED" and db_dev2.qr_code == qr_refurb
        assert db_rec2 is not None and db_rec2.is_locked is True and db_rec2.locked_at is not None
        assert db_rec2.final_retail_price == Decimal("16490000.00")

        for target_rec_id, expected_branch, expected_qr in (
            (rec_direct_id, "DIRECT_WITHOUT_REPLACEMENT", qr_direct),
            (rec_refurb_id, "AFTER_REFURBISH", qr_refurb),
        ):
            audit = db.scalar(
                select(AuditLog).where(
                    AuditLog.entity_name == "inspection_records",
                    AuditLog.entity_id == target_rec_id,
                    AuditLog.action == "INSPECTION_LOCK",
                )
            )
            assert audit is not None
            assert audit.actor_id == admin_id
            assert audit.payload_json["lock_branch"] == expected_branch
            assert audit.payload_json["qr_code"] == expected_qr

    after_lock = client.get(f"/api/v1/inspections/{rec_refurb_id}", headers=admin_headers).json()[
        "data"
    ]
    assert after_lock["device_status"] == "LOCKED"
    assert after_lock["is_locked"] is True
    assert after_lock["ready_for_lock"] is False
    assert Decimal(str(after_lock["final_retail_price"])) == Decimal("16490000.00")

    dev2_detail = client.get(f"/api/v1/devices/{dev_refurb_id}", headers=admin_headers).json()[
        "data"
    ]
    assert dev2_detail["status"] == "LOCKED"
    assert dev2_detail["qr_code"] == qr_refurb
    assert dev2_detail["latest_inspection"]["is_locked"] is True
    timeline_types = {ev["event_type"] for ev in dev2_detail["timeline"]}
    assert "APPROVE_PARTS" in timeline_types
    assert "COMPLETE_REFURBISH" in timeline_types
    assert "INSPECTION_LOCKED" in timeline_types
    assert "INSPECTION_LOCK" in timeline_types


def test_rdl_06_us_004_tc_02_immutability_api_and_three_triggers_br04(
    be024_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """RDL-06-US-004-TC-02: Phiếu đã khóa bị chặn sửa/xóa cả API (409) lẫn 3 Trigger BR-04."""
    client, session_factory = be024_context
    sales_headers = _login_headers(client, "salesperson", "Sales@123")
    tech_headers = _login_headers(client, "technician", "Tech@123")
    admin_headers = _login_headers(client, "admin", "Admin@123")

    _, rec_id, approve_data = _prepare_device_record(
        client,
        sales_headers,
        tech_headers,
        admin_headers,
        imei_1="353988888800003",
        overrides={
            "CK01": {"result_status": "DEGRADED", "deducted_points": 4},
            "CK08": {
                "result_status": "FAIL_REPLACE",
                "deducted_points": 8,
                "suggested_part_id": "part-bat-ip14p-01",
            },
        },
        agree_gate2=True,
        approve_gate3=True,
        complete_refurbish=True,
    )
    assert approve_data is not None
    rep_id = approve_data["items"][0]["replacement_id"]

    lock_res = client.post(
        f"/api/v1/inspections/{rec_id}/lock",
        json={"final_retail_price": 16200000.00, "note": "Khóa kiểm chứng BR-04"},
        headers=admin_headers,
    )
    assert lock_res.status_code == 200
    original_qr = lock_res.json()["data"]["qr_code"]

    # 1. Tầng API Service chặn mọi thao tác sửa đổi trên phiếu đã khóa (HTTP 409)
    assert (
        client.post(
            f"/api/v1/inspections/{rec_id}/lock",
            json={"final_retail_price": 19900000.00},
            headers=admin_headers,
        ).status_code
        == 409
    )
    assert (
        client.patch(
            f"/api/v1/inspections/{rec_id}/seller-decision",
            json={"seller_agreed": False},
            headers=admin_headers,
        ).status_code
        == 409
    )
    assert (
        client.post(
            f"/api/v1/inspections/{rec_id}/approve-parts",
            headers=admin_headers,
        ).status_code
        == 409
    )
    assert (
        client.post(
            f"/api/v1/inspections/{rec_id}/complete-refurbish",
            headers=tech_headers,
        ).status_code
        == 409
    )

    # 2. Tầng CSDL PostgreSQL: 3 Triggers BR-04 chặn UPDATE & DELETE trên cả 3 bảng
    with session_factory() as db:
        det_ck08 = db.scalar(
            select(InspectionDetail).where(
                InspectionDetail.record_id == rec_id,
                InspectionDetail.criteria_id == "CK08",
            )
        )
        assert det_ck08 is not None
        detail_id = det_ck08.detail_id
        engine = db.get_bind()

    blocked_sql_cases = [
        (
            "UPDATE inspection_records SET overall_score = 50 WHERE record_id = :id",
            {"id": rec_id},
        ),
        (
            "DELETE FROM inspection_records WHERE record_id = :id",
            {"id": rec_id},
        ),
        (
            "UPDATE inspection_details SET deducted_points = 0 WHERE detail_id = :id",
            {"id": detail_id},
        ),
        (
            "DELETE FROM inspection_details WHERE detail_id = :id",
            {"id": detail_id},
        ),
        (
            "UPDATE replacement_history SET quantity = 5 WHERE replacement_id = :id",
            {"id": rep_id},
        ),
        (
            "DELETE FROM replacement_history WHERE replacement_id = :id",
            {"id": rep_id},
        ),
    ]
    for sql_stmt, params in blocked_sql_cases:
        with pytest.raises((InternalError, ProgrammingError)) as exc_info:
            with engine.begin() as conn:
                conn.execute(text(sql_stmt), params)
        assert "BR-04" in str(exc_info.value)

    # 3. Xác nhận dữ liệu gốc trên cả 3 bảng và token QR nguyên vẹn 100%
    with session_factory() as db:
        db_rec = db.get(InspectionRecord, rec_id)
        db_det = db.get(InspectionDetail, detail_id)
        db_rep = db.get(ReplacementHistory, rep_id)
        assert db_rec is not None
        assert db_rec.overall_score == 96
        assert db_rec.final_retail_price == Decimal("16200000.00")
        assert db_rec.is_locked is True
        assert db.get(Device, db_rec.device_id).qr_code == original_qr
        assert db_det is not None and db_det.deducted_points == 8
        assert db_rep is not None and db_rep.quantity == 1


def test_be_024_rbac_incomplete_refurbish_guards_retry_and_concurrency(
    be024_context: tuple[TestClient, sessionmaker[Session]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """RBAC (401/403), RDL-06-US-003-TC-02 (HTTP 409), chặn nhánh sai, QR retry & race."""
    client, session_factory = be024_context
    sales_headers = _login_headers(client, "salesperson", "Sales@123")
    tech_headers = _login_headers(client, "technician", "Tech@123")
    admin_headers = _login_headers(client, "admin", "Admin@123")

    # Chuẩn bị 1 phiếu sẵn sàng khóa trực tiếp (WAITING_APPROVAL, 0 thay thế)
    dev_ready_id, rec_ready_id, _ = _prepare_device_record(
        client,
        sales_headers,
        tech_headers,
        admin_headers,
        imei_1="353988888800004",
        overrides=None,
        agree_gate2=True,
        approve_gate3=False,
    )

    # 1. RBAC (khớp RDL-01-US-005-TC-03): 401 chưa đăng nhập, 403 TECHNICIAN & SALESPERSON
    assert (
        client.post(
            f"/api/v1/inspections/{rec_ready_id}/lock",
            json={"final_retail_price": 17500000.00},
        ).status_code
        == 401
    )
    assert (
        client.post(
            f"/api/v1/inspections/{rec_ready_id}/lock",
            json={"final_retail_price": 17500000.00},
            headers=tech_headers,
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/inspections/{rec_ready_id}/lock",
            json={"final_retail_price": 17500000.00},
            headers=sales_headers,
        ).status_code
        == 403
    )

    # 2. Validation & Not Found (404 / 422)
    assert (
        client.post(
            "/api/v1/inspections/nonexistent-record/lock",
            json={"final_retail_price": 17500000.00},
            headers=admin_headers,
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/v1/inspections/{rec_ready_id}/lock",
            json={},
            headers=admin_headers,
        ).status_code
        == 422
    )
    assert (
        client.post(
            f"/api/v1/inspections/{rec_ready_id}/lock",
            json={"final_retail_price": 0},
            headers=admin_headers,
        ).status_code
        == 422
    )
    assert (
        client.post(
            f"/api/v1/inspections/{rec_ready_id}/lock",
            json={"final_retail_price": -100000},
            headers=admin_headers,
        ).status_code
        == 422
    )

    # 3. RDL-06-US-003-TC-02 E2E qua HTTP: REFURBISHING chưa complete-refurbish -> HTTP 409
    _, rec_incomplete_id, approve_inc = _prepare_device_record(
        client,
        sales_headers,
        tech_headers,
        admin_headers,
        imei_1="353988888800005",
        overrides={
            "CK08": {
                "result_status": "FAIL_REPLACE",
                "deducted_points": 8,
                "suggested_part_id": "part-bat-ip14p-01",
            },
            "CK15": {
                "result_status": "FAIL_REPLACE",
                "deducted_points": 4,
                "suggested_part_id": "part-spk-apple-01",
            },
        },
        agree_gate2=True,
        approve_gate3=True,
        complete_refurbish=False,
    )
    assert approve_inc is not None
    rep_map = {item["criteria_id"]: item["replacement_id"] for item in approve_inc["items"]}

    block_0_res = client.post(
        f"/api/v1/inspections/{rec_incomplete_id}/lock",
        json={"final_retail_price": 16000000.00},
        headers=admin_headers,
    )
    assert block_0_res.status_code == 409
    assert "xác nhận hoàn tất thay linh kiện trước khi khóa phiếu" in block_0_res.json()["message"]
    assert block_0_res.json()["errors"][0]["type"] == "refurbish_not_completed"

    # Mới xác nhận 1/2 linh kiện -> gọi POST /lock vẫn bị chặn HTTP 409
    assert (
        client.post(
            f"/api/v1/inspections/{rec_incomplete_id}/complete-refurbish",
            json={"replacement_ids": [rep_map["CK08"]]},
            headers=tech_headers,
        ).status_code
        == 200
    )
    block_1_res = client.post(
        f"/api/v1/inspections/{rec_incomplete_id}/lock",
        json={"final_retail_price": 16000000.00},
        headers=admin_headers,
    )
    assert block_1_res.status_code == 409
    assert block_1_res.json()["errors"][0]["pending_replacement_ids"] == [rep_map["CK15"]]

    # 4. Chặn các trạng thái sai nhánh vòng đời -> HTTP 409
    # 4a. WAITING_APPROVAL nhưng có FAIL_REPLACE (chưa qua Cổng 3 approve-parts)
    _, rec_need_parts_id, _ = _prepare_device_record(
        client,
        sales_headers,
        tech_headers,
        admin_headers,
        imei_1="353988888800006",
        overrides={
            "CK08": {
                "result_status": "FAIL_REPLACE",
                "deducted_points": 8,
                "suggested_part_id": "part-bat-ip14p-01",
            }
        },
        agree_gate2=True,
        approve_gate3=False,
    )
    need_parts_res = client.post(
        f"/api/v1/inspections/{rec_need_parts_id}/lock",
        json={"final_retail_price": 15800000.00},
        headers=admin_headers,
    )
    assert need_parts_res.status_code == 409
    assert need_parts_res.json()["errors"][0]["type"] == "refurbish_required_before_lock"

    # 4b. INSPECTING (chưa Cổng 2)
    _, rec_inspecting_id, _ = _prepare_device_record(
        client,
        sales_headers,
        tech_headers,
        admin_headers,
        imei_1="353988888800007",
        overrides=None,
        agree_gate2=False,
        approve_gate3=False,
    )
    assert (
        client.post(
            f"/api/v1/inspections/{rec_inspecting_id}/lock",
            json={"final_retail_price": 17500000.00},
            headers=admin_headers,
        ).status_code
        == 409
    )

    # 4c. REJECTED -> RETURNED_TO_SELLER (Cổng 1)
    _, rec_rejected_id, _ = _prepare_device_record(
        client,
        sales_headers,
        tech_headers,
        admin_headers,
        imei_1="353988888800008",
        overrides={"CK25": {"result_status": "FAIL_REPLACE", "deducted_points": 15}},
        agree_gate2=False,
        approve_gate3=False,
    )
    assert (
        client.post(
            f"/api/v1/inspections/{rec_rejected_id}/lock",
            json={"final_retail_price": 10000000.00},
            headers=admin_headers,
        ).status_code
        == 409
    )

    # 5. Tranh chấp đồng thời 2 Admin bấm POST /lock trên cùng 1 phiếu (Barrier(2))
    lock_barrier = Barrier(2)

    def _lock_worker(price: float) -> tuple[float, int]:
        lock_barrier.wait(timeout=5)
        res = client.post(
            f"/api/v1/inspections/{rec_ready_id}/lock",
            json={"final_retail_price": price},
            headers=admin_headers,
        )
        return price, res.status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(_lock_worker, [18100000.00, 18500000.00]))

    assert sorted(code for _, code in results) == [200, 409]
    winner_price = next(price for price, code in results if code == 200)

    with session_factory() as db:
        db_dev = db.get(Device, dev_ready_id)
        db_rec = db.get(InspectionRecord, rec_ready_id)
        assert db_dev is not None and db_dev.status == "LOCKED"
        assert QRPassportService.is_valid_token_format(db_dev.qr_code) is True
        existing_qr = db_dev.qr_code
        assert db_rec is not None and db_rec.is_locked is True
        assert db_rec.final_retail_price == Decimal(f"{winner_price:.2f}")
        lock_audits = list(
            db.scalars(
                select(AuditLog).where(
                    AuditLog.entity_name == "inspection_records",
                    AuditLog.entity_id == rec_ready_id,
                    AuditLog.action == "INSPECTION_LOCK",
                )
            ).all()
        )
        assert len(lock_audits) == 1

    # 6. Kiểm chứng cơ chế chống trùng token QR trong QRPassportService
    _, rec_retry_id, _ = _prepare_device_record(
        client,
        sales_headers,
        tech_headers,
        admin_headers,
        imei_1="353988888800009",
        overrides=None,
        agree_gate2=True,
        approve_gate3=False,
    )
    fresh_token = "a" * 64
    tokens_iter = iter([existing_qr, fresh_token])
    monkeypatch.setattr(
        QRPassportService,
        "generate_token",
        staticmethod(lambda: next(tokens_iter)),
    )

    retry_res = client.post(
        f"/api/v1/inspections/{rec_retry_id}/lock",
        json={"final_retail_price": 17900000.00},
        headers=admin_headers,
    )
    assert retry_res.status_code == 200
    assert retry_res.json()["data"]["qr_code"] == fresh_token
