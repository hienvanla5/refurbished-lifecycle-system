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
from app.core.security import hash_password
from app.db.seed import seed_base_data
from app.db.seed_inventory import seed_early_inventory_data
from app.db.session import get_db
from app.main import create_app
from app.models import (
    AuditLog,
    Device,
    DeviceStatus,
    ImageType,
    InspectionRecord,
    ReplacementHistory,
    User,
    UserRole,
    WarrantyTicket,
)

VALID_JPEG_BYTES = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xd9"


@pytest.fixture
def w85_context(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[tuple[TestClient, sessionmaker[Session]]]:
    """Tạo TestClient kết nối PostgreSQL tạm đã migrate & seed phục vụ test Phase 8.5."""
    upload_dir = tmp_path / "uploads"
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(upload_dir))

    base_url = make_url(settings.DATABASE_URL)
    admin_url = base_url.set(database="postgres")
    temp_db_name = f"test_w85_{uuid4().hex[:12]}"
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
                user_id="usr-w85-tech-02",
                username="technician2",
                password_hash=hash_password("Tech2@123"),
                full_name="Phạm Hoàng Nam",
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


def _create_ready_queue_device(
    client: TestClient,
    sales_headers: dict[str, str],
    *,
    imei_1: str,
) -> tuple[str, str]:
    """Tạo thiết bị BM-01 đủ 4 ảnh góc sẵn sàng trong hàng đợi kiểm định."""
    receive_res = client.post(
        "/api/v1/devices/receive",
        json={
            "model_id": "mdl-apple-ip14pro-256",
            "imei_1": imei_1,
            "color": "Tím đậm",
            "seller": {
                "full_name": "Nguyễn Quốc Thịnh",
                "phone_number": "0909555111",
                "cccd_number": "001092004455",
            },
        },
        headers=sales_headers,
    )
    assert receive_res.status_code == 201
    device_id = receive_res.json()["data"]["device_id"]
    receipt_code = receive_res.json()["data"]["receipt_code"]

    for angle in (ImageType.FRONT, ImageType.BACK, ImageType.LEFT_EDGE, ImageType.RIGHT_EDGE):
        up = client.post(
            f"/api/v1/devices/{device_id}/images",
            data={"image_type": angle.value},
            files={"file": (f"{angle.value.lower()}.jpg", VALID_JPEG_BYTES, "image/jpeg")},
            headers=sales_headers,
        )
        assert up.status_code == 201
    return device_id, receipt_code


def _prepare_sold_device(
    client: TestClient,
    sales_headers: dict[str, str],
    tech_headers: dict[str, str],
    admin_headers: dict[str, str],
    *,
    imei_1: str,
) -> str:
    """Đưa thiết bị trọn vòng đời đến SOLD để kiểm thử bảo hành."""
    device_id, _ = _create_ready_queue_device(client, sales_headers, imei_1=imei_1)
    assert (
        client.post(f"/api/v1/devices/{device_id}/start-inspection", headers=tech_headers)
        .status_code
        == 200
    )
    insp = client.post(
        "/api/v1/inspections",
        json={
            "device_id": device_id,
            "client_offline_id": f"w85-sold-{imei_1}",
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
    assert (
        client.post(
            f"/api/v1/inspections/{record_id}/lock",
            json={"final_retail_price": 17500000.0},
            headers=admin_headers,
        ).status_code
        == 200
    )
    assert (
        client.post(f"/api/v1/devices/{device_id}/mark-ready", headers=sales_headers).status_code
        == 200
    )
    sale = client.post(
        "/api/v1/sales/invoices",
        json={
            "device_id": device_id,
            "payment_method": "BANK_TRANSFER",
            "buyer": {
                "full_name": "Lê Minh Khôi",
                "phone_number": "0977888999",
                "cccd_number": "001099008877",
            },
        },
        headers=sales_headers,
    )
    assert sale.status_code == 201
    return device_id


def test_guardrail_a_release_inspection_rbac_state_guards_and_concurrency(
    w85_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Mục (a): ADMIN nhả khóa INSPECTING -> PENDING_INSPECTION, chặn sau khi nộp phiếu & race."""
    client, session_factory = w85_context
    admin_headers = _login_headers(client, "admin", "Admin@123")
    sales_headers = _login_headers(client, "salesperson", "Sales@123")
    tech1_headers = _login_headers(client, "technician", "Tech@123")
    tech2_headers = _login_headers(client, "technician2", "Tech2@123")

    with session_factory() as db:
        tech1 = db.scalar(select(User).where(User.username == "technician"))
        assert tech1 is not None
        tech1_id, tech1_name = tech1.user_id, tech1.full_name

    device_id, receipt_code = _create_ready_queue_device(
        client,
        sales_headers,
        imei_1="353985000000001",
    )

    # 1. Chặn 409 khi máy vẫn đang PENDING_INSPECTION (chưa ai khóa nhận)
    pre_release = client.post(
        f"/api/v1/devices/{device_id}/release-inspection",
        headers=admin_headers,
    )
    assert pre_release.status_code == 409
    assert pre_release.json()["errors"][0]["type"] == "invalid_device_status_for_release_inspection"

    # 2. Kỹ thuật viên 1 nhận máy kiểm định -> INSPECTING
    assert (
        client.post(f"/api/v1/devices/{device_id}/start-inspection", headers=tech1_headers)
        .status_code
        == 200
    )

    # 3. Kiểm tra RBAC (401/403), 404 & 422 validation
    assert client.post(f"/api/v1/devices/{device_id}/release-inspection").status_code == 401
    assert (
        client.post(f"/api/v1/devices/{device_id}/release-inspection", headers=sales_headers)
        .status_code
        == 403
    )
    assert (
        client.post(f"/api/v1/devices/{device_id}/release-inspection", headers=tech1_headers)
        .status_code
        == 403
    )
    assert (
        client.post("/api/v1/devices/nonexistent-device/release-inspection", headers=admin_headers)
        .status_code
        == 404
    )
    assert (
        client.post(
            f"/api/v1/devices/{device_id}/release-inspection",
            json={"reason": "x" * 501},
            headers=admin_headers,
        ).status_code
        == 422
    )

    # 4. ADMIN nhả khóa thành công kèm lý do
    reason_text = "Kỹ thuật viên nghỉ đột xuất, chuyển máy về hàng đợi để điều phối lại"
    rel_res = client.post(
        f"/api/v1/devices/{device_id}/release-inspection",
        json={"reason": reason_text},
        headers=admin_headers,
    )
    assert rel_res.status_code == 200
    rel_data = rel_res.json()["data"]
    assert rel_data["device_id"] == device_id
    assert rel_data["receipt_code"] == receipt_code
    assert rel_data["previous_status"] == "INSPECTING"
    assert rel_data["status"] == "PENDING_INSPECTION"
    assert rel_data["previous_holder_id"] == tech1_id
    assert rel_data["previous_holder_name"] == tech1_name
    assert rel_data["reason"] == reason_text
    assert rel_data["ready_for_inspection_queue"] is True

    # Kiểm chứng trực tiếp trong PostgreSQL & AuditLog
    with session_factory() as db:
        db_dev = db.get(Device, device_id)
        assert db_dev is not None
        assert db_dev.status == DeviceStatus.PENDING_INSPECTION.value

        release_audit = db.scalar(
            select(AuditLog).where(
                AuditLog.entity_name == "devices",
                AuditLog.entity_id == device_id,
                AuditLog.action == "RELEASE_INSPECTION",
            )
        )
        assert release_audit is not None
        assert release_audit.payload_json["from_status"] == "INSPECTING"
        assert release_audit.payload_json["to_status"] == "PENDING_INSPECTION"
        assert release_audit.payload_json["previous_holder_id"] == tech1_id
        assert release_audit.payload_json["previous_holder_name"] == tech1_name
        assert release_audit.payload_json["reason"] == reason_text

    # 5. Máy quay lại hàng đợi & timeline ghi nhận RELEASE_INSPECTION
    queue_res = client.get(
        "/api/v1/devices",
        params={"ready_for_inspection_queue": True},
        headers=tech2_headers,
    )
    assert queue_res.status_code == 200
    assert any(item["device_id"] == device_id for item in queue_res.json()["data"]["items"])

    detail_res = client.get(f"/api/v1/devices/{device_id}", headers=admin_headers)
    assert detail_res.status_code == 200
    release_events = [
        ev
        for ev in detail_res.json()["data"]["timeline"]
        if ev["event_type"] == "RELEASE_INSPECTION"
    ]
    assert len(release_events) == 1
    assert reason_text in release_events[0]["description"]

    # 6. Kỹ thuật viên cũ không còn nộp được bản nháp cũ -> 409
    stale_submit = client.post(
        "/api/v1/inspections",
        json={
            "device_id": device_id,
            "client_offline_id": "w85-stale-tech1",
            "details": _build_25_details(),
        },
        headers=tech1_headers,
    )
    assert stale_submit.status_code == 409

    # 7. Kỹ thuật viên 2 nhận lại máy & nộp phiếu thành công; sau đó chặn Tech 1 và chặn nhả khóa
    assert (
        client.post(f"/api/v1/devices/{device_id}/start-inspection", headers=tech2_headers)
        .status_code
        == 200
    )
    # Sau khi Tech 2 đã nhận máy, Tech 1 cố nộp -> 409 inspection_held_by_another_technician
    hijack_submit = client.post(
        "/api/v1/inspections",
        json={
            "device_id": device_id,
            "client_offline_id": "w85-hijack-tech1",
            "details": _build_25_details(),
        },
        headers=tech1_headers,
    )
    assert hijack_submit.status_code == 409
    assert hijack_submit.json()["errors"][0]["type"] == "inspection_held_by_another_technician"

    # Tech 2 nộp phiếu kiểm định BM-02 thành công (máy vẫn ở INSPECTING chờ Cổng 2)
    tech2_submit = client.post(
        "/api/v1/inspections",
        json={
            "device_id": device_id,
            "client_offline_id": "w85-valid-tech2",
            "details": _build_25_details(),
        },
        headers=tech2_headers,
    )
    assert tech2_submit.status_code == 201

    # Cổng chặn quan trọng: máy đã có phiếu BM-02 (chờ Cổng 2) -> KHÔNG ĐƯỢC nhả khóa -> 409
    blocked_after_submit = client.post(
        f"/api/v1/devices/{device_id}/release-inspection",
        headers=admin_headers,
    )
    assert blocked_after_submit.status_code == 409
    assert blocked_after_submit.json()["errors"][0]["type"] == "inspection_already_submitted"

    # 8. Tranh chấp đồng thời Barrier(2): 2 request release-inspection cùng lúc -> đúng [200, 409]
    race_dev_id, _ = _create_ready_queue_device(
        client,
        sales_headers,
        imei_1="353985000000002",
    )
    assert (
        client.post(f"/api/v1/devices/{race_dev_id}/start-inspection", headers=tech1_headers)
        .status_code
        == 200
    )
    barrier = Barrier(2)

    def _concurrent_release(_idx: int) -> int:
        barrier.wait(timeout=5)
        return client.post(
            f"/api/v1/devices/{race_dev_id}/release-inspection",
            json={"reason": "Kiểm thử tranh chấp nhả khóa"},
            headers=admin_headers,
        ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        race_codes = sorted(list(pool.map(_concurrent_release, [1, 2])))
    assert race_codes == [200, 409]

    # 9. Tranh chấp giữa ADMIN release-inspection và TECHNICIAN submit phiếu -> nhất quán tuyệt đối
    race2_dev_id, _ = _create_ready_queue_device(
        client,
        sales_headers,
        imei_1="353985000000003",
    )
    assert (
        client.post(f"/api/v1/devices/{race2_dev_id}/start-inspection", headers=tech1_headers)
        .status_code
        == 200
    )
    barrier2 = Barrier(2)

    def _call_release() -> tuple[str, int]:
        barrier2.wait(timeout=5)
        r = client.post(
            f"/api/v1/devices/{race2_dev_id}/release-inspection",
            headers=admin_headers,
        )
        return ("release", r.status_code)

    def _call_submit() -> tuple[str, int]:
        barrier2.wait(timeout=5)
        r = client.post(
            "/api/v1/inspections",
            json={
                "device_id": race2_dev_id,
                "client_offline_id": "w85-race-submit",
                "details": _build_25_details(),
            },
            headers=tech1_headers,
        )
        return ("submit", r.status_code)

    with ThreadPoolExecutor(max_workers=2) as pool:
        f_rel = pool.submit(_call_release)
        f_sub = pool.submit(_call_submit)
        results = dict([f_rel.result(), f_sub.result()])

    assert (results["release"], results["submit"]) in ((200, 409), (409, 201))
    with session_factory() as db:
        dev_after = db.get(Device, race2_dev_id)
        rec_after = db.scalar(
            select(InspectionRecord).where(InspectionRecord.device_id == race2_dev_id)
        )
        assert dev_after is not None
        if results["release"] == 200:
            assert dev_after.status == DeviceStatus.PENDING_INSPECTION.value
            assert rec_after is None
        else:
            assert dev_after.status == DeviceStatus.INSPECTING.value
            assert rec_after is not None


def test_guardrail_b_block_warranty_repairing_without_technician(
    w85_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Mục (b): Chặn HTTP 409 chuyển phiếu bảo hành sang REPAIRING khi technician_id IS NULL."""
    client, session_factory = w85_context
    admin_headers = _login_headers(client, "admin", "Admin@123")
    sales_headers = _login_headers(client, "salesperson", "Sales@123")
    tech1_headers = _login_headers(client, "technician", "Tech@123")

    # Ca 1: SALESPERSON/ADMIN chuyển DIAGNOSING -> REPAIRING khi chưa phân công KTV -> 409
    dev1_id = _prepare_sold_device(
        client, sales_headers, tech1_headers, admin_headers, imei_1="353985000000010"
    )
    t1_create = client.post(
        "/api/v1/warranties/tickets",
        json={
            "device_id": dev1_id,
            "issue_description": "Loa thoại bị nhỏ tiếng bất thường khi gọi điện",
        },
        headers=sales_headers,
    )
    assert t1_create.status_code == 201
    t1_id = t1_create.json()["data"]["ticket_id"]
    assert t1_create.json()["data"]["technician_id"] is None

    # Chuyển sang DIAGNOSING mà chưa gán KTV
    diag_res = client.patch(
        f"/api/v1/warranties/tickets/{t1_id}/status",
        json={"ticket_status": "DIAGNOSING"},
        headers=sales_headers,
    )
    assert diag_res.status_code == 200
    assert diag_res.json()["data"]["technician_id"] is None

    # Thử chuyển sang REPAIRING không gán technician_id (cả SALESPERSON và ADMIN đều bị chặn 409)
    for role_headers in (sales_headers, admin_headers):
        blocked = client.patch(
            f"/api/v1/warranties/tickets/{t1_id}/status",
            json={
                "ticket_status": "REPAIRING",
                "resolution_note": "Định chuyển sửa nhưng quên gán kỹ thuật viên",
            },
            headers=role_headers,
        )
        assert blocked.status_code == 409
        body = blocked.json()
        assert body["errors"][0]["type"] == "warranty_technician_required_for_repairing"
        assert "kỹ thuật viên" in body["message"].lower()

    with session_factory() as db:
        t1_db = db.get(WarrantyTicket, t1_id)
        assert t1_db is not None
        assert t1_db.ticket_status == "DIAGNOSING"
        assert t1_db.technician_id is None

    # Khi ADMIN gán technician_id hợp lệ đồng thời chuyển REPAIRING -> 200 thành công
    ok_assign = client.patch(
        f"/api/v1/warranties/tickets/{t1_id}/status",
        json={
            "ticket_status": "REPAIRING",
            "technician_id": "usr-w85-tech-02",
            "resolution_note": "Phân công kỹ thuật viên Phạm Hoàng Nam thay loa thoại",
        },
        headers=admin_headers,
    )
    assert ok_assign.status_code == 200
    ok_data = ok_assign.json()["data"]
    assert ok_data["ticket_status"] == "REPAIRING"
    assert ok_data["technician_id"] == "usr-w85-tech-02"
    assert ok_data["technician_name"] == "Phạm Hoàng Nam"

    # Ca 2: Phiếu chưa gán ở DIAGNOSING được chính TECHNICIAN bấm REPAIRING -> tự gán & 200
    dev2_id = _prepare_sold_device(
        client, sales_headers, tech1_headers, admin_headers, imei_1="353985000000011"
    )
    t2_create = client.post(
        "/api/v1/warranties/tickets",
        json={
            "device_id": dev2_id,
            "issue_description": "Cảm biến tiệm cận không tắt màn hình khi nghe gọi",
        },
        headers=sales_headers,
    )
    assert t2_create.status_code == 201
    t2_id = t2_create.json()["data"]["ticket_id"]

    assert (
        client.patch(
            f"/api/v1/warranties/tickets/{t2_id}/status",
            json={"ticket_status": "DIAGNOSING"},
            headers=sales_headers,
        ).status_code
        == 200
    )

    tech_claim_repair = client.patch(
        f"/api/v1/warranties/tickets/{t2_id}/status",
        json={"ticket_status": "REPAIRING", "resolution_note": "KTV tự nhận xử lý cảm biến"},
        headers=tech1_headers,
    )
    assert tech_claim_repair.status_code == 200
    assert tech_claim_repair.json()["data"]["ticket_status"] == "REPAIRING"
    assert tech_claim_repair.json()["data"]["technician_id"] is not None


def test_guardrail_c_mask_unit_cost_snapshot_for_technician_only(
    w85_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Mục (c): Ẩn unit_cost_snapshot (null) với TECHNICIAN ở 2 endpoint & giữ nguyên với ADMIN."""
    client, session_factory = w85_context
    admin_headers = _login_headers(client, "admin", "Admin@123")
    sales_headers = _login_headers(client, "salesperson", "Sales@123")
    tech_headers = _login_headers(client, "technician", "Tech@123")

    device_id, _ = _create_ready_queue_device(
        client,
        sales_headers,
        imei_1="353985000000020",
    )
    assert (
        client.post(f"/api/v1/devices/{device_id}/start-inspection", headers=tech_headers)
        .status_code
        == 200
    )
    insp_res = client.post(
        "/api/v1/inspections",
        json={
            "device_id": device_id,
            "client_offline_id": "w85-unit-cost-mask",
            "details": _build_25_details(
                {
                    "CK01": {"result_status": "DEGRADED", "deducted_points": 4},
                    "CK08": {
                        "result_status": "FAIL_REPLACE",
                        "deducted_points": 8,
                        "suggested_part_id": "part-bat-ip14p-01",
                    },
                }
            ),
        },
        headers=tech_headers,
    )
    assert insp_res.status_code == 201
    record_id = insp_res.json()["data"]["record_id"]

    assert (
        client.patch(
            f"/api/v1/inspections/{record_id}/seller-decision",
            json={"seller_agreed": True},
            headers=sales_headers,
        ).status_code
        == 200
    )
    approve_res = client.post(
        f"/api/v1/inspections/{record_id}/approve-parts",
        headers=admin_headers,
    )
    assert approve_res.status_code == 200
    expected_cost = Decimal(str(approve_res.json()["data"]["items"][0]["unit_cost_snapshot"]))
    assert expected_cost == Decimal("1250000.00")

    # 1. GET /api/v1/devices/{device_id} trước khi complete-refurbish
    tech_detail_before = client.get(f"/api/v1/devices/{device_id}", headers=tech_headers)
    assert tech_detail_before.status_code == 200
    tech_data_before = tech_detail_before.json()["data"]
    assert len(tech_data_before["replacements"]) == 1
    assert tech_data_before["replacements"][0]["unit_cost_snapshot"] is None
    part_events_tech = [
        ev for ev in tech_data_before["timeline"] if ev["event_type"] == "PART_REPLACED"
    ]
    assert len(part_events_tech) == 1
    assert "1250000" not in part_events_tech[0]["description"]
    assert "unit_cost_snapshot" not in (part_events_tech[0]["metadata"] or {})

    for privileged_headers in (admin_headers, sales_headers):
        priv_detail = client.get(f"/api/v1/devices/{device_id}", headers=privileged_headers)
        assert priv_detail.status_code == 200
        priv_data = priv_detail.json()["data"]
        assert Decimal(str(priv_data["replacements"][0]["unit_cost_snapshot"])) == expected_cost
        part_events_priv = [
            ev for ev in priv_data["timeline"] if ev["event_type"] == "PART_REPLACED"
        ]
        assert Decimal(str(part_events_priv[0]["metadata"]["unit_cost_snapshot"])) == expected_cost

    # 2. POST /api/v1/inspections/{record_id}/complete-refurbish bởi TECHNICIAN -> null
    complete_res = client.post(
        f"/api/v1/inspections/{record_id}/complete-refurbish",
        json={"note": "Đã lắp đặt pin mới chính hãng hoàn chỉnh"},
        headers=tech_headers,
    )
    assert complete_res.status_code == 200
    complete_data = complete_res.json()["data"]
    assert len(complete_data["items"]) == 1
    assert complete_data["items"][0]["unit_cost_snapshot"] is None
    assert complete_data["overall_score"] == 96
    assert complete_data["overall_grade"] == "B"

    # Giá trị snapshot trong PostgreSQL vẫn toàn vẹn cho hạch toán & kiểm toán
    with session_factory() as db:
        rep_db = db.scalar(
            select(ReplacementHistory).where(ReplacementHistory.record_id == record_id)
        )
        assert rep_db is not None
        assert rep_db.unit_cost_snapshot == expected_cost

    # 3. GET /api/v1/devices/{device_id} sau khi complete-refurbish vẫn ẩn với TECHNICIAN
    tech_detail_after = client.get(f"/api/v1/devices/{device_id}", headers=tech_headers).json()[
        "data"
    ]
    assert tech_detail_after["replacements"][0]["unit_cost_snapshot"] is None

    admin_detail_after = client.get(f"/api/v1/devices/{device_id}", headers=admin_headers).json()[
        "data"
    ]
    admin_after_cost = Decimal(
        str(admin_detail_after["replacements"][0]["unit_cost_snapshot"])
    )
    assert admin_after_cost == expected_cost
