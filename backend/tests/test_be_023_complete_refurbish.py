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
from app.core.exceptions import ConflictError
from app.core.security import hash_password
from app.db.seed import seed_base_data
from app.db.seed_inventory import seed_early_inventory_data
from app.db.session import get_db
from app.main import create_app
from app.models import (
    AuditLog,
    Device,
    ImageType,
    InspectionRecord,
    ReplacementHistory,
    User,
    UserRole,
)
from app.services import InspectionService

VALID_JPEG_BYTES = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xd9"


@pytest.fixture
def be023_context(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[tuple[TestClient, sessionmaker[Session]]]:
    """Tạo TestClient kết nối PostgreSQL tạm đã migrate (0002) & seed phục vụ test BE-023."""
    upload_dir = tmp_path / "uploads"
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(upload_dir))

    base_url = make_url(settings.DATABASE_URL)
    admin_url = base_url.set(database="postgres")
    temp_db_name = f"test_be023_{uuid4().hex[:12]}"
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
        # Thêm Kỹ thuật viên thứ 2 để kiểm thử phân công thay linh kiện & tranh chấp đồng thời
        seed_session.add(
            User(
                user_id="usr-technician-02",
                username="technician2",
                password_hash=hash_password("Tech@123"),
                full_name="Kỹ thuật viên Tân trang 2",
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


def _create_record_through_stage(
    client: TestClient,
    sales_headers: dict[str, str],
    tech_headers: dict[str, str],
    admin_headers: dict[str, str],
    *,
    imei_1: str,
    model_id: str = "mdl-apple-ip14pro-256",
    overrides: dict[str, dict] | None = None,
    agree_gate2: bool = True,
    approve_gate3: bool = True,
    approve_body: dict | None = None,
) -> tuple[str, str, dict | None]:
    """Đưa thiết bị qua BM-01 -> 4 ảnh -> kiểm định -> Cổng 2 -> Cổng 3 REFURBISHING."""
    receive_res = client.post(
        "/api/v1/devices/receive",
        json={
            "model_id": model_id,
            "imei_1": imei_1,
            "color": "Deep Purple",
            "seller": {
                "full_name": "Trần Văn Hùng",
                "phone_number": "0988777666",
                "cccd_number": "001093000777",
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
            json={"seller_agreed": True, "note": "Người bán đồng ý mức giá đề xuất"},
            headers=sales_headers,
        )
        assert gate2_res.status_code == 200
        assert gate2_res.json()["data"]["device_status"] == "WAITING_APPROVAL"

    approve_data: dict | None = None
    if agree_gate2 and approve_gate3:
        gate3_res = client.post(
            f"/api/v1/inspections/{record_id}/approve-parts",
            json=approve_body,
            headers=admin_headers,
        )
        assert gate3_res.status_code == 200
        approve_data = gate3_res.json()["data"]
        assert approve_data["device_status"] == "REFURBISHING"

    return device_id, record_id, approve_data


def test_rdl_06_us_003_tc_01_complete_refurbish_recalculates_score_and_grade(
    be023_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """RDL-06-US-003-TC-01: Ghi replaced_by, hoàn điểm (88->96, 88->92, 75->95 C, 72->80 C->B)."""
    client, session_factory = be023_context
    sales_headers = _login_headers(client, "salesperson", "Sales@123")
    tech1_headers = _login_headers(client, "technician", "Tech@123")
    tech2_headers = _login_headers(client, "technician2", "Tech@123")
    admin_headers = _login_headers(client, "admin", "Admin@123")

    with session_factory() as db:
        tech1 = db.scalar(select(User).where(User.username == "technician"))
        tech2 = db.scalar(select(User).where(User.username == "technician2"))
        assert tech1 is not None and tech2 is not None
        tech1_id, tech2_id = tech1.user_id, tech2.user_id

    # Ca 1 (RDL-06-US-003-TC-01): CK01=-4đ, CK08 Pin=-8đ -> Score=88 -> hoàn 8đ thành 96, giữ B
    imei_1 = "353977777700001"
    dev1_id, rec1_id, _ = _create_record_through_stage(
        client,
        sales_headers,
        tech1_headers,
        admin_headers,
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
    before_detail = client.get(f"/api/v1/inspections/{rec1_id}", headers=admin_headers).json()[
        "data"
    ]
    assert before_detail["overall_score"] == 88
    assert before_detail["overall_grade"] == "B"
    original_suggested_price = Decimal(str(before_detail["suggested_price"]))

    res1 = client.post(
        f"/api/v1/inspections/{rec1_id}/complete-refurbish",
        json={"note": "Đã thay pin iPhone 14 Pro mới, test sạc ổn định 100%"},
        headers=tech1_headers,
    )
    assert res1.status_code == 200
    body1 = res1.json()
    assert body1["success"] is True
    assert body1["code"] == 200

    data1 = body1["data"]
    assert data1["record_id"] == rec1_id
    assert data1["device_id"] == dev1_id
    assert data1["imei_1"] == imei_1
    assert data1["device_status"] == "REFURBISHING"
    assert data1["previous_overall_score"] == 88
    assert data1["overall_score"] == 96
    assert data1["restored_points"] == 8
    assert data1["previous_overall_grade"] == "B"
    assert data1["overall_grade"] == "B"
    assert data1["has_major_module_replacement"] is False
    assert data1["recommended_warranty_months"] == 6
    assert Decimal(str(data1["total_replacement_cost"])) == Decimal("1250000.00")
    # Giữ nguyên suggested_price đã chốt với người bán ở Cổng 2
    assert Decimal(str(data1["suggested_price"])) == original_suggested_price
    assert data1["completed_by"] == tech1_id
    assert data1["total_replacements"] == 1
    assert data1["completed_replacements"] == 1
    assert data1["pending_replacements"] == 0
    assert data1["is_refurbish_completed"] is True
    assert data1["ready_for_lock"] is True
    assert data1["restored_criteria_ids"] == ["CK08"]
    assert len(data1["items"]) == 1
    assert data1["items"][0]["criteria_id"] == "CK08"
    assert data1["items"][0]["part_code"] == "BAT-IP14P-01"
    assert data1["items"][0]["replaced_by"] == tech1_id
    assert data1["items"][0]["is_completed"] is True
    assert data1["items"][0]["completed_in_this_request"] is True

    # Kiểm chứng trực tiếp trong PostgreSQL
    with session_factory() as db:
        db_rec = db.get(InspectionRecord, rec1_id)
        db_dev = db.get(Device, dev1_id)
        assert db_rec is not None and db_dev is not None
        assert db_rec.overall_score == 96
        assert db_rec.overall_grade == "B"
        assert db_rec.suggested_price == original_suggested_price
        assert db_rec.is_locked is False
        assert db_dev.status == "REFURBISHING"

        reps = list(
            db.scalars(
                select(ReplacementHistory).where(ReplacementHistory.record_id == rec1_id)
            ).all()
        )
        assert len(reps) == 1
        assert reps[0].replaced_by == tech1_id

        audit = db.scalar(
            select(AuditLog).where(
                AuditLog.entity_name == "inspection_records",
                AuditLog.entity_id == rec1_id,
                AuditLog.action == "COMPLETE_REFURBISH",
            )
        )
        assert audit is not None
        assert audit.actor_id == tech1_id
        assert audit.payload_json["previous_overall_score"] == 88
        assert audit.payload_json["overall_score"] == 96
        assert audit.payload_json["ready_for_lock"] is True

    # Kiểm chứng GET /inspections/{id}, GET /devices/{id} Timeline & GET /by-imei/{imei}
    after_detail = client.get(f"/api/v1/inspections/{rec1_id}", headers=admin_headers).json()[
        "data"
    ]
    assert after_detail["overall_score"] == 96
    assert after_detail["overall_grade"] == "B"
    assert after_detail["requires_refurbish"] is False
    assert after_detail["is_refurbish_completed"] is True
    assert after_detail["ready_for_lock"] is True

    device_detail = client.get(f"/api/v1/devices/{dev1_id}", headers=admin_headers).json()["data"]
    assert device_detail["latest_inspection"]["overall_score"] == 96
    assert device_detail["replacements"][0]["replaced_by"] == tech1_id
    assert device_detail["replacements"][0]["replaced_by_name"] is not None
    timeline_types = {ev["event_type"] for ev in device_detail["timeline"]}
    assert "COMPLETE_REFURBISH" in timeline_types
    part_event = next(
        ev for ev in device_detail["timeline"] if ev["event_type"] == "PART_REPLACED"
    )
    assert "Đã hoàn tất thay thế" in part_event["description"]

    imei_res = client.get(f"/api/v1/devices/by-imei/{imei_1}/replacements", headers=tech1_headers)
    assert imei_res.status_code == 200
    assert imei_res.json()["data"]["items"][0]["replaced_by"] == tech1_id

    # Ca 2 (Ví dụ đồng bộ 88 -> 92 trong Mục 3.3.3a-b & scoring_test_vectors.json):
    # CK01=-8đ, CK08=-4đ -> Score=88 -> hoàn 4đ Pin thành 92, giữ Hạng B
    _, rec2_id, _ = _create_record_through_stage(
        client,
        sales_headers,
        tech1_headers,
        admin_headers,
        imei_1="353977777700002",
        overrides={
            "CK01": {"result_status": "DEGRADED", "deducted_points": 8},
            "CK08": {
                "result_status": "FAIL_REPLACE",
                "deducted_points": 4,
                "suggested_part_id": "part-bat-ip14p-01",
            },
        },
    )
    res2 = client.post(
        f"/api/v1/inspections/{rec2_id}/complete-refurbish",
        headers=tech1_headers,
    )
    assert res2.status_code == 200
    data2 = res2.json()["data"]
    assert data2["previous_overall_score"] == 88
    assert data2["overall_score"] == 92
    assert data2["restored_points"] == 4
    assert data2["overall_grade"] == "B"
    assert data2["recommended_warranty_months"] == 6

    # Ca 3 (Major module CK04 Màn hình): CK01=-5đ, CK04=-20đ -> Score 75 -> 95 nhưng GIỮ Hạng C
    _, rec3_id, _ = _create_record_through_stage(
        client,
        sales_headers,
        tech1_headers,
        admin_headers,
        imei_1="353977777700003",
        overrides={
            "CK01": {"result_status": "DEGRADED", "deducted_points": 5},
            "CK04": {
                "result_status": "FAIL_REPLACE",
                "deducted_points": 20,
                "suggested_part_id": "part-scr-ip14p-01",
            },
        },
    )
    res3 = client.post(
        f"/api/v1/inspections/{rec3_id}/complete-refurbish",
        headers=tech1_headers,
    )
    assert res3.status_code == 200
    data3 = res3.json()["data"]
    assert data3["previous_overall_score"] == 75
    assert data3["overall_score"] == 95
    assert data3["previous_overall_grade"] == "C"
    assert data3["overall_grade"] == "C"
    assert data3["has_major_module_replacement"] is True
    assert data3["recommended_warranty_months"] == 3

    # Ca 4 (Nâng hạng C -> B + Partial Refurbish bởi 2 kỹ thuật viên khác nhau):
    # CK01=-8, CK03=-5, CK14=-2, CK15=-5 (FAIL_REPLACE Loa), CK08=-8 (FAIL_REPLACE Pin)
    # Tổng trừ=28 -> Score=72 (Hạng C). Thay CK08 trước (-8 hoàn -> 80, Hạng B), sau đó thay CK15
    # (-5 hoàn -> 85, Hạng B, ready_for_lock=True)
    _, rec4_id, approve4 = _create_record_through_stage(
        client,
        sales_headers,
        tech1_headers,
        admin_headers,
        imei_1="353977777700004",
        overrides={
            "CK01": {"result_status": "DEGRADED", "deducted_points": 8},
            "CK03": {"result_status": "DEGRADED", "deducted_points": 5},
            "CK14": {"result_status": "DEGRADED", "deducted_points": 2},
            "CK08": {
                "result_status": "FAIL_REPLACE",
                "deducted_points": 8,
                "suggested_part_id": "part-bat-ip14p-01",
            },
            "CK15": {
                "result_status": "FAIL_REPLACE",
                "deducted_points": 5,
                "suggested_part_id": "part-spk-apple-01",
            },
        },
    )
    assert approve4 is not None
    rep_by_criteria = {item["criteria_id"]: item["replacement_id"] for item in approve4["items"]}

    step4a = client.post(
        f"/api/v1/inspections/{rec4_id}/complete-refurbish",
        json={"replacement_ids": [rep_by_criteria["CK08"]], "note": "Thợ 1 thay xong Pin CK08"},
        headers=tech1_headers,
    )
    assert step4a.status_code == 200
    d4a = step4a.json()["data"]
    assert d4a["previous_overall_score"] == 72
    assert d4a["overall_score"] == 80
    assert d4a["previous_overall_grade"] == "C"
    assert d4a["overall_grade"] == "B"
    assert d4a["completed_replacements"] == 1
    assert d4a["pending_replacements"] == 1
    assert d4a["is_refurbish_completed"] is False
    assert d4a["ready_for_lock"] is False
    assert d4a["restored_criteria_ids"] == ["CK08"]

    # Kỹ thuật viên thứ 2 hoàn tất nốt Loa CK15 (gửi body rỗng -> lấy hết mục pending còn lại)
    step4b = client.post(
        f"/api/v1/inspections/{rec4_id}/complete-refurbish",
        headers=tech2_headers,
    )
    assert step4b.status_code == 200
    d4b = step4b.json()["data"]
    assert d4b["previous_overall_score"] == 80
    assert d4b["overall_score"] == 85
    assert d4b["restored_points"] == 13
    assert d4b["overall_grade"] == "B"
    assert d4b["completed_replacements"] == 2
    assert d4b["pending_replacements"] == 0
    assert d4b["is_refurbish_completed"] is True
    assert d4b["ready_for_lock"] is True
    assert d4b["restored_criteria_ids"] == ["CK08", "CK15"]

    items_by_cid = {item["criteria_id"]: item for item in d4b["items"]}
    assert items_by_cid["CK08"]["replaced_by"] == tech1_id
    assert items_by_cid["CK08"]["completed_in_this_request"] is False
    assert items_by_cid["CK15"]["replaced_by"] == tech2_id
    assert items_by_cid["CK15"]["completed_in_this_request"] is True


def test_rdl_06_us_003_tc_02_block_lock_while_refurbish_incomplete(
    be023_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """RDL-06-US-003-TC-02: Chặn khóa phiếu HTTP 409 khi REFURBISHING còn replaced_by IS NULL."""
    client, session_factory = be023_context
    sales_headers = _login_headers(client, "salesperson", "Sales@123")
    tech_headers = _login_headers(client, "technician", "Tech@123")
    admin_headers = _login_headers(client, "admin", "Admin@123")

    dev_id, rec_id, approve_data = _create_record_through_stage(
        client,
        sales_headers,
        tech_headers,
        admin_headers,
        imei_1="353977777700005",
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
    )
    assert approve_data is not None
    rep_by_criteria = {
        item["criteria_id"]: item["replacement_id"] for item in approve_data["items"]
    }

    # 1. Trước khi complete-refurbish: GET /inspections báo chưa sẵn sàng khóa & guard ném 409
    inspect_before = client.get(f"/api/v1/inspections/{rec_id}", headers=admin_headers).json()[
        "data"
    ]
    assert inspect_before["device_status"] == "REFURBISHING"
    assert inspect_before["total_replacements"] == 2
    assert inspect_before["completed_replacements"] == 0
    assert inspect_before["pending_replacements"] == 2
    assert inspect_before["is_refurbish_completed"] is False
    assert inspect_before["ready_for_lock"] is False

    with session_factory() as db:
        db_rec = db.get(InspectionRecord, rec_id)
        db_dev = db.get(Device, dev_id)
        assert db_rec is not None and db_dev is not None
        with pytest.raises(ConflictError) as exc_info:
            InspectionService.ensure_refurbish_ready_for_lock(db, record=db_rec, device=db_dev)
        assert exc_info.value.status_code == 409
        assert "xác nhận hoàn tất thay linh kiện trước khi khóa phiếu" in exc_info.value.message
        assert exc_info.value.errors[0]["type"] == "refurbish_not_completed"
        assert len(exc_info.value.errors[0]["pending_replacement_ids"]) == 2

    # 2. Mới hoàn tất 1/2 linh kiện (CK08) -> vẫn bị chặn khóa 409 vì CK15 còn replaced_by IS NULL
    assert (
        client.post(
            f"/api/v1/inspections/{rec_id}/complete-refurbish",
            json={"replacement_ids": [rep_by_criteria["CK08"]]},
            headers=tech_headers,
        ).status_code
        == 200
    )
    inspect_partial = client.get(f"/api/v1/inspections/{rec_id}", headers=admin_headers).json()[
        "data"
    ]
    assert inspect_partial["pending_replacements"] == 1
    assert inspect_partial["ready_for_lock"] is False

    with session_factory() as db:
        db_rec = db.get(InspectionRecord, rec_id)
        db_dev = db.get(Device, dev_id)
        assert db_rec is not None and db_dev is not None
        with pytest.raises(ConflictError) as exc_partial:
            InspectionService.ensure_refurbish_ready_for_lock(db, record=db_rec, device=db_dev)
        assert exc_partial.value.status_code == 409
        assert exc_partial.value.errors[0]["pending_replacement_ids"] == [rep_by_criteria["CK15"]]

    # 3. Hoàn tất nốt linh kiện còn lại -> ready_for_lock = True và guard mở cho phép BE-024 khóa
    assert (
        client.post(
            f"/api/v1/inspections/{rec_id}/complete-refurbish",
            headers=tech_headers,
        ).status_code
        == 200
    )
    inspect_ready = client.get(f"/api/v1/inspections/{rec_id}", headers=admin_headers).json()[
        "data"
    ]
    assert inspect_ready["pending_replacements"] == 0
    assert inspect_ready["is_refurbish_completed"] is True
    assert inspect_ready["ready_for_lock"] is True

    with session_factory() as db:
        db_rec = db.get(InspectionRecord, rec_id)
        db_dev = db.get(Device, dev_id)
        assert db_rec is not None and db_dev is not None
        InspectionService.ensure_refurbish_ready_for_lock(db, record=db_rec, device=db_dev)

    # 4. Kiểm tra nhánh tắt WAITING_APPROVAL không cần thay linh kiện -> ready_for_lock = True ngay
    _, rec_clean_id, _ = _create_record_through_stage(
        client,
        sales_headers,
        tech_headers,
        admin_headers,
        imei_1="353977777700006",
        overrides=None,
        agree_gate2=True,
        approve_gate3=False,
    )
    inspect_clean = client.get(f"/api/v1/inspections/{rec_clean_id}", headers=admin_headers).json()[
        "data"
    ]
    assert inspect_clean["device_status"] == "WAITING_APPROVAL"
    assert inspect_clean["requires_refurbish"] is False
    assert inspect_clean["ready_for_lock"] is True


def test_be_023_rbac_state_guards_validation_and_concurrency(
    be023_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """RBAC (401/403), chặn trạng thái/lỗi nhập liệu (400/404/409/422) & tranh chấp đồng thời."""
    client, session_factory = be023_context
    sales_headers = _login_headers(client, "salesperson", "Sales@123")
    tech1_headers = _login_headers(client, "technician", "Tech@123")
    tech2_headers = _login_headers(client, "technician2", "Tech@123")
    admin_headers = _login_headers(client, "admin", "Admin@123")

    _, rec_ok_id, approve_ok = _create_record_through_stage(
        client,
        sales_headers,
        tech1_headers,
        admin_headers,
        imei_1="353977777700007",
        overrides={
            "CK01": {"result_status": "DEGRADED", "deducted_points": 4},
            "CK08": {
                "result_status": "FAIL_REPLACE",
                "deducted_points": 8,
                "suggested_part_id": "part-bat-ip14p-01",
            },
        },
    )
    assert approve_ok is not None
    rep_ok_id = approve_ok["items"][0]["replacement_id"]

    # 1. RBAC: 401 chưa đăng nhập, 403 ADMIN và SALESPERSON
    assert client.post(f"/api/v1/inspections/{rec_ok_id}/complete-refurbish").status_code == 401
    assert (
        client.post(
            f"/api/v1/inspections/{rec_ok_id}/complete-refurbish",
            headers=admin_headers,
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/inspections/{rec_ok_id}/complete-refurbish",
            headers=sales_headers,
        ).status_code
        == 403
    )

    # 2. Validation & Not Found (404/422/400)
    assert (
        client.post(
            "/api/v1/inspections/nonexistent-record/complete-refurbish",
            headers=tech1_headers,
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/v1/inspections/{rec_ok_id}/complete-refurbish",
            json={"replacement_ids": []},
            headers=tech1_headers,
        ).status_code
        == 422
    )
    assert (
        client.post(
            f"/api/v1/inspections/{rec_ok_id}/complete-refurbish",
            json={"replacement_ids": ["   "]},
            headers=tech1_headers,
        ).status_code
        == 422
    )
    assert (
        client.post(
            f"/api/v1/inspections/{rec_ok_id}/complete-refurbish",
            json={"replacement_ids": [rep_ok_id, rep_ok_id]},
            headers=tech1_headers,
        ).status_code
        == 400
    )
    assert (
        client.post(
            f"/api/v1/inspections/{rec_ok_id}/complete-refurbish",
            json={"replacement_ids": ["rep-khong-ton-tai"]},
            headers=tech1_headers,
        ).status_code
        == 404
    )

    # 3. Chặn các trạng thái sai vòng đời -> HTTP 409
    # 3a. Máy đang INSPECTING (chưa Cổng 2/3)
    _, rec_inspecting_id, _ = _create_record_through_stage(
        client,
        sales_headers,
        tech1_headers,
        admin_headers,
        imei_1="353977777700008",
        overrides={
            "CK08": {
                "result_status": "FAIL_REPLACE",
                "deducted_points": 8,
                "suggested_part_id": "part-bat-ip14p-01",
            }
        },
        agree_gate2=False,
        approve_gate3=False,
    )
    assert (
        client.post(
            f"/api/v1/inspections/{rec_inspecting_id}/complete-refurbish",
            headers=tech1_headers,
        ).status_code
        == 409
    )

    # 3b. Máy đang WAITING_APPROVAL (chưa Cổng 3 duyệt xuất kho)
    _, rec_waiting_id, _ = _create_record_through_stage(
        client,
        sales_headers,
        tech1_headers,
        admin_headers,
        imei_1="353977777700009",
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
    assert (
        client.post(
            f"/api/v1/inspections/{rec_waiting_id}/complete-refurbish",
            headers=tech1_headers,
        ).status_code
        == 409
    )

    # 3c. Máy bị loại Cổng 1 REJECTED -> RETURNED_TO_SELLER
    _, rec_rejected_id, _ = _create_record_through_stage(
        client,
        sales_headers,
        tech1_headers,
        admin_headers,
        imei_1="353977777700010",
        overrides={
            "CK08": {
                "result_status": "FAIL_REPLACE",
                "deducted_points": 8,
                "suggested_part_id": "part-bat-ip14p-01",
            },
            "CK25": {"result_status": "FAIL_REPLACE", "deducted_points": 15},
        },
        agree_gate2=False,
        approve_gate3=False,
    )
    assert (
        client.post(
            f"/api/v1/inspections/{rec_rejected_id}/complete-refurbish",
            headers=tech1_headers,
        ).status_code
        == 409
    )

    # 3d. Phiếu đã khóa bất biến is_locked = True (BR-04) -> HTTP 409
    _, rec_locked_id, _ = _create_record_through_stage(
        client,
        sales_headers,
        tech1_headers,
        admin_headers,
        imei_1="353977777700011",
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
            f"/api/v1/inspections/{rec_locked_id}/complete-refurbish",
            headers=tech1_headers,
        ).status_code
        == 409
    )

    # 4. Tranh chấp đồng thời 2 Kỹ thuật viên bấm complete-refurbish trên cùng 1 phiếu (Barrier(2))
    # Bảo đảm SELECT ... FOR UPDATE + populate_existing=True trả đúng [200, 409]
    race_barrier = Barrier(2)

    def _race_worker(headers: dict[str, str]) -> int:
        race_barrier.wait(timeout=5)
        return client.post(
            f"/api/v1/inspections/{rec_ok_id}/complete-refurbish",
            headers=headers,
        ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        race_statuses = list(pool.map(_race_worker, [tech1_headers, tech2_headers]))

    assert sorted(race_statuses) == [200, 409]

    # Gọi lại sau khi đã hoàn tất (dù không body hay truyền đích danh rep_ok_id) đều trả HTTP 409
    assert (
        client.post(
            f"/api/v1/inspections/{rec_ok_id}/complete-refurbish",
            headers=tech1_headers,
        ).status_code
        == 409
    )
    assert (
        client.post(
            f"/api/v1/inspections/{rec_ok_id}/complete-refurbish",
            json={"replacement_ids": [rep_ok_id]},
            headers=tech2_headers,
        ).status_code
        == 409
    )

    with session_factory() as db:
        db_rec = db.get(InspectionRecord, rec_ok_id)
        assert db_rec is not None
        assert db_rec.overall_score == 96
        assert db_rec.overall_grade == "B"
        audits = list(
            db.scalars(
                select(AuditLog).where(
                    AuditLog.entity_name == "inspection_records",
                    AuditLog.entity_id == rec_ok_id,
                    AuditLog.action == "COMPLETE_REFURBISH",
                )
            ).all()
        )
        assert len(audits) == 1
