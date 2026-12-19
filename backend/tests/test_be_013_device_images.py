from collections.abc import Generator
from pathlib import Path
from uuid import uuid4

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.core.config import BACKEND_DIR, settings
from app.core.exceptions import BadRequestError
from app.db.seed import seed_base_data
from app.db.session import get_db
from app.main import create_app
from app.models import AuditLog, Device, DeviceImage, DeviceStatus
from app.repositories import DeviceRepository
from app.services import DeviceService
from app.services.image_storage import MAX_UPLOAD_IMAGE_BYTES

VALID_JPEG_BYTES = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xd9"
VALID_PNG_BYTES = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02"
VALID_WEBP_BYTES = b"RIFF\x18\x00\x00\x00WEBPVP8 \x0c\x00\x00\x00\x00\x00\x00\x00"


@pytest.fixture
def images_test_context(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[tuple[TestClient, sessionmaker[Session], Path]]:
    """Tạo TestClient gắn PostgreSQL DB tạm và thư mục UPLOAD_DIR cô lập."""
    upload_dir = tmp_path / "uploads"
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(upload_dir))

    base_url = make_url(settings.DATABASE_URL)
    admin_url = base_url.set(database="postgres")
    temp_db_name = f"test_be013_{uuid4().hex[:12]}"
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
            yield client, session_factory, upload_dir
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


def _create_received_device(
    client: TestClient,
    headers: dict[str, str],
    *,
    imei_1: str = "353912345611111",
) -> str:
    res = client.post(
        "/api/v1/devices/receive",
        json={
            "model_id": "mdl-apple-ip14pro-256",
            "imei_1": imei_1,
            "color": "Deep Purple",
            "seller": {
                "full_name": "Lê Văn Cường",
                "phone_number": "0909888777",
                "cccd_number": "001098000321",
            },
        },
        headers=headers,
    )
    assert res.status_code == 201
    return str(res.json()["data"]["device_id"])


def test_rdl_02_us_002_tc_01_upload_four_angle_images_and_open_queue(
    images_test_context: tuple[TestClient, sessionmaker[Session], Path],
) -> None:
    """RDL-02-US-002-TC-01: Upload đủ 4 ảnh góc vào UPLOAD_DIR, mở hàng đợi PENDING_INSPECTION."""
    client, session_factory, upload_dir = images_test_context
    sales_headers = _login_headers(client, "salesperson", "Sales@123")
    device_id = _create_received_device(client, sales_headers)

    with session_factory() as db:
        assert DeviceRepository.list_inspection_queue_devices(db) == []

    uploads = [
        ("FRONT", "front.jpg", VALID_JPEG_BYTES, "image/jpeg", "false"),
        ("BACK", "back.png", VALID_PNG_BYTES, "image/png", "false"),
        ("LEFT_EDGE", "left.webp", VALID_WEBP_BYTES, "image/webp", "false"),
        ("RIGHT_EDGE", "right.jpg", VALID_JPEG_BYTES, "image/jpeg", "true"),
    ]

    saved_urls: list[tuple[str, bytes]] = []
    for idx, (angle, filename, content, mime, confirm_flag) in enumerate(uploads, start=1):
        res = client.post(
            f"/api/v1/devices/{device_id}/images",
            data={"image_type": angle, "confirm_queue": confirm_flag},
            files={"file": (filename, content, mime)},
            headers=sales_headers,
        )
        assert res.status_code == 201
        body = res.json()
        assert set(body.keys()) == {"success", "code", "message", "data"}
        assert body["success"] is True
        assert body["code"] == 201

        data = body["data"]
        assert data["device_id"] == device_id
        assert data["status"] == DeviceStatus.PENDING_INSPECTION.value
        assert data["total_images"] == idx
        assert data["image"]["image_type"] == angle
        assert data["image"]["image_url"].startswith(f"/uploads/devices/{device_id}/")
        saved_urls.append((data["image"]["image_url"], content))

        if idx < 4:
            assert data["has_required_images"] is False
            assert data["ready_for_inspection_queue"] is False
        else:
            assert data["has_required_images"] is True
            assert data["ready_for_inspection_queue"] is True
            assert data["missing_image_types"] == []

    # Tệp thực tế tồn tại trên ổ đĩa và phục vụ được qua StaticFiles /uploads
    disk_files = [p for p in upload_dir.rglob("*") if p.is_file()]
    assert len(disk_files) == 4
    for image_url, expected_bytes in saved_urls:
        fetch_res = client.get(image_url)
        assert fetch_res.status_code == 200
        assert fetch_res.content == expected_bytes

    with session_factory() as db:
        img_count = db.scalar(
            select(func.count()).select_from(DeviceImage).where(DeviceImage.device_id == device_id)
        )
        assert img_count == 4
        audit_count = db.scalar(
            select(func.count())
            .select_from(AuditLog)
            .where(AuditLog.action == "DEVICE_IMAGE_UPLOAD")
        )
        assert audit_count == 4

        completed = DeviceService.ensure_four_angle_images_complete(db, device_id)
        assert len(completed) == 4
        queue_ids = [item.device_id for item in DeviceRepository.list_inspection_queue_devices(db)]
        assert queue_ids == [device_id]


def test_rdl_02_us_002_tc_02_reject_confirm_and_hide_from_queue_when_missing_angle(
    images_test_context: tuple[TestClient, sessionmaker[Session], Path],
) -> None:
    """RDL-02-US-002-TC-02 / TR-01: Thiếu 1 trong 4 ảnh góc -> HTTP 400 & chưa vào hàng đợi."""
    client, session_factory, upload_dir = images_test_context
    sales_headers = _login_headers(client, "salesperson", "Sales@123")
    device_id = _create_received_device(client, sales_headers, imei_1="353912345622222")

    # Tải 2 ảnh đầu
    for angle, fname, data in (
        ("FRONT", "front.jpg", VALID_JPEG_BYTES),
        ("BACK", "back.png", VALID_PNG_BYTES),
    ):
        res = client.post(
            f"/api/v1/devices/{device_id}/images",
            data={"image_type": angle, "confirm_queue": "false"},
            files={"file": (fname, data, "image/jpeg")},
            headers=sales_headers,
        )
        assert res.status_code == 201

    # Tải ảnh thứ 3 (LEFT_EDGE, vẫn thiếu RIGHT_EDGE) nhưng gửi confirm_queue=true -> chặn 400
    confirm_early_res = client.post(
        f"/api/v1/devices/{device_id}/images",
        data={"image_type": "LEFT_EDGE", "confirm_queue": "true"},
        files={"file": ("left.png", VALID_PNG_BYTES, "image/png")},
        headers=sales_headers,
    )
    assert confirm_early_res.status_code == 400
    err_body = confirm_early_res.json()
    assert set(err_body.keys()) == {"success", "code", "message", "errors"}
    assert err_body["success"] is False
    assert err_body["code"] == 400
    assert "RIGHT_EDGE" in err_body["message"]

    # Rollback sạch: vẫn chỉ có 2 file trên ổ đĩa và 2 bản ghi trong device_images
    assert len([p for p in upload_dir.rglob("*") if p.is_file()]) == 2

    # Tải hợp lệ LEFT_EDGE với confirm_queue=false (3/4 ảnh)
    res_3 = client.post(
        f"/api/v1/devices/{device_id}/images",
        data={"image_type": "LEFT_EDGE", "confirm_queue": "false"},
        files={"file": ("left.png", VALID_PNG_BYTES, "image/png")},
        headers=sales_headers,
    )
    assert res_3.status_code == 201
    assert res_3.json()["data"]["missing_image_types"] == ["RIGHT_EDGE"]
    assert res_3.json()["data"]["ready_for_inspection_queue"] is False

    # Thử upload trùng FRONT (đủ 4 file nhưng thiếu RIGHT_EDGE) với confirm_queue=true -> vẫn chặn
    dup_front_confirm = client.post(
        f"/api/v1/devices/{device_id}/images",
        data={"image_type": "FRONT", "confirm_queue": "true"},
        files={"file": ("front2.jpg", VALID_JPEG_BYTES, "image/jpeg")},
        headers=sales_headers,
    )
    assert dup_front_confirm.status_code == 400
    assert "RIGHT_EDGE" in dup_front_confirm.json()["message"]

    with session_factory() as db:
        with pytest.raises(BadRequestError) as exc_info:
            DeviceService.ensure_four_angle_images_complete(db, device_id)
        assert "RIGHT_EDGE" in exc_info.value.message
        assert DeviceRepository.list_inspection_queue_devices(db) == []


def test_be_013_defect_and_warranty_images_respect_device_status(
    images_test_context: tuple[TestClient, sessionmaker[Session], Path],
) -> None:
    """BE-013: INSPECTION_DEFECT và WARRANTY_INTAKE lưu đúng thư mục và chặn sai trạng thái."""
    client, session_factory, _ = images_test_context
    sales_headers = _login_headers(client, "salesperson", "Sales@123")
    tech_headers = _login_headers(client, "technician", "Tech@123")
    device_id = _create_received_device(client, sales_headers, imei_1="353912345633333")

    # Đang PENDING_INSPECTION không được tải INSPECTION_DEFECT
    wrong_stage = client.post(
        f"/api/v1/devices/{device_id}/images",
        data={"image_type": "INSPECTION_DEFECT"},
        files={"file": ("defect.jpg", VALID_JPEG_BYTES, "image/jpeg")},
        headers=tech_headers,
    )
    assert wrong_stage.status_code == 409

    with session_factory() as db:
        device = db.get(Device, device_id)
        assert device is not None
        device.status = DeviceStatus.INSPECTING.value
        db.commit()

    defect_res = client.post(
        f"/api/v1/devices/{device_id}/images",
        data={"image_type": "INSPECTION_DEFECT"},
        files={"file": ("defect.jpg", VALID_JPEG_BYTES, "image/jpeg")},
        headers=tech_headers,
    )
    assert defect_res.status_code == 201
    assert defect_res.json()["data"]["image"]["image_url"].startswith(
        f"/uploads/defects/{device_id}/"
    )

    with session_factory() as db:
        device = db.get(Device, device_id)
        assert device is not None
        device.status = DeviceStatus.SOLD.value
        db.commit()

    warranty_res = client.post(
        f"/api/v1/devices/{device_id}/images",
        data={"image_type": "WARRANTY_INTAKE"},
        files={"file": ("warranty.png", VALID_PNG_BYTES, "image/png")},
        headers=sales_headers,
    )
    assert warranty_res.status_code == 201

    locked_corner_res = client.post(
        f"/api/v1/devices/{device_id}/images",
        data={"image_type": "FRONT"},
        files={"file": ("front.jpg", VALID_JPEG_BYTES, "image/jpeg")},
        headers=sales_headers,
    )
    assert locked_corner_res.status_code == 409


def test_be_013_security_rbac_and_file_validation_errors(
    images_test_context: tuple[TestClient, sessionmaker[Session], Path],
) -> None:
    """BE-013: Kiểm tra 401/403 RBAC, 404 device_id, và từ chối file giả/rỗng/quá 10MB (422)."""
    client, _, upload_dir = images_test_context
    sales_headers = _login_headers(client, "salesperson", "Sales@123")
    admin_headers = _login_headers(client, "admin", "Admin@123")
    device_id = _create_received_device(client, sales_headers, imei_1="353912345644444")

    unauth = client.post(
        f"/api/v1/devices/{device_id}/images",
        data={"image_type": "FRONT"},
        files={"file": ("front.jpg", VALID_JPEG_BYTES, "image/jpeg")},
    )
    assert unauth.status_code == 401

    # IMP-08: ADMIN có quyền tải ảnh tương ứng quyền tiếp nhận BM-01 và bảo hành
    admin_allowed = client.post(
        f"/api/v1/devices/{device_id}/images",
        data={"image_type": "FRONT"},
        files={"file": ("front_admin.jpg", VALID_JPEG_BYTES, "image/jpeg")},
        headers=admin_headers,
    )
    assert admin_allowed.status_code == 201
    admin_file_count = len([p for p in upload_dir.rglob("*") if p.is_file()])
    assert admin_file_count == 1

    not_found = client.post(
        "/api/v1/devices/dev-nonexistent/images",
        data={"image_type": "FRONT"},
        files={"file": ("front.jpg", VALID_JPEG_BYTES, "image/jpeg")},
        headers=sales_headers,
    )
    assert not_found.status_code == 404

    empty_file = client.post(
        f"/api/v1/devices/{device_id}/images",
        data={"image_type": "FRONT"},
        files={"file": ("empty.jpg", b"", "image/jpeg")},
        headers=sales_headers,
    )
    assert empty_file.status_code == 422

    disguised_script = client.post(
        f"/api/v1/devices/{device_id}/images",
        data={"image_type": "FRONT"},
        files={"file": ("evil.jpg", b"<html><script>alert(1)</script></html>", "image/jpeg")},
        headers=sales_headers,
    )
    assert disguised_script.status_code == 422

    oversized_payload = VALID_JPEG_BYTES + (b"\x00" * (MAX_UPLOAD_IMAGE_BYTES + 1))
    too_large = client.post(
        f"/api/v1/devices/{device_id}/images",
        data={"image_type": "FRONT"},
        files={"file": ("huge.jpg", oversized_payload, "image/jpeg")},
        headers=sales_headers,
    )
    assert too_large.status_code == 422

    bad_enum = client.post(
        f"/api/v1/devices/{device_id}/images",
        data={"image_type": "UNKNOWN_ANGLE"},
        files={"file": ("front.jpg", VALID_JPEG_BYTES, "image/jpeg")},
        headers=sales_headers,
    )
    assert bad_enum.status_code == 422

    # Các yêu cầu lỗi 404/422 phía trên không được rò rỉ thêm tệp rác xuống đĩa
    assert len([p for p in upload_dir.rglob("*") if p.is_file()]) == admin_file_count
