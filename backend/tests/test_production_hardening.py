from __future__ import annotations

import base64
from collections.abc import Generator
from pathlib import Path
from uuid import uuid4

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.core.config import BACKEND_DIR, DEFAULT_JWT_SECRET_KEY, Settings, settings
from app.core.security import hash_password, verify_password
from app.db.seed import (
    seed_base_data,
    seed_criteria_and_root_admin,
    seed_users,
)
from app.db.seed_inventory import seed_early_inventory_data
from app.db.session import get_db
from app.main import create_app
from app.models import (
    AuditLog,
    Device,
    DeviceModel,
    DeviceStatus,
    ImageType,
    InspectionCriterion,
    User,
    UserRole,
)

STRONG_PROD_SECRET = "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08"
VALID_JPEG_BYTES = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xd9"


def _make_valid_prod_settings(**overrides: object) -> Settings:
    params: dict[str, object] = {
        "_env_file": None,
        "APP_ENV": "production",
        "DEBUG": False,
        "JWT_SECRET_KEY": STRONG_PROD_SECRET,
        "CORS_ORIGINS": ["https://refurbcheck.vn"],
        "PUBLIC_TRACE_BASE_URL": "https://refurbcheck.vn/trace",
    }
    params.update(overrides)
    return Settings(**params)


@pytest.fixture
def temp_migrated_db(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[tuple[sessionmaker[Session], Path]]:
    """Tạo CSDL PostgreSQL tạm đã migrate Alembic (chưa seed) cho test Stage 1."""
    upload_dir = tmp_path / "uploads"
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(upload_dir))

    base_url = make_url(settings.DATABASE_URL)
    admin_url = base_url.set(database="postgres")
    temp_db_name = f"test_stage1_{uuid4().hex[:12]}"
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
    try:
        yield session_factory, upload_dir
    finally:
        temp_engine.dispose()
        with admin_engine.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{temp_db_name}" WITH (FORCE)'))
        admin_engine.dispose()


# ==============================================================================
# IMP-05: Production Fail-Fast Config Validation
# ==============================================================================


@pytest.mark.parametrize(
    "bad_secret",
    [
        DEFAULT_JWT_SECRET_KEY,
        "",
        "short-secret-under-32-chars",
        "change-me-super-long-placeholder-secret-value-123456",
        "   " + "a" * 20 + "   ",
    ],
)
def test_imp_05_prod_config_rejects_default_or_short_jwt_secret(bad_secret: str) -> None:
    """IMP-05: APP_ENV=production phải từ chối JWT_SECRET_KEY mẫu, rỗng hoặc < 32 ký tự."""
    with pytest.raises(ValidationError, match="JWT_SECRET_KEY"):
        _make_valid_prod_settings(JWT_SECRET_KEY=bad_secret)


@pytest.mark.parametrize(
    ("bad_field", "bad_value"),
    [
        ("PUBLIC_TRACE_BASE_URL", "http://localhost:5173/trace"),
        ("PUBLIC_TRACE_BASE_URL", "https://localhost/trace"),
        ("PUBLIC_TRACE_BASE_URL", "https://127.0.0.1/trace"),
        ("PUBLIC_TRACE_BASE_URL", "http://0.0.0.0:8000/trace"),
        ("PUBLIC_TRACE_BASE_URL", ""),
        ("CORS_ORIGINS", ["https://localhost"]),
        ("CORS_ORIGINS", ["https://refurbcheck.vn", "http://127.0.0.1:5173"]),
        ("CORS_ORIGINS", ["*"]),
        ("CORS_ORIGINS", []),
    ],
)
def test_imp_05_prod_config_rejects_localhost_cors_and_trace_url(
    bad_field: str,
    bad_value: object,
) -> None:
    """IMP-05: APP_ENV=production từ chối localhost/127.0.0.1/* khi chưa bật ALLOW_LOCALHOST."""
    with pytest.raises(ValidationError):
        _make_valid_prod_settings(**{bad_field: bad_value})


def test_imp_05_prod_config_accepts_valid_domain_and_localhost_escape_hatch() -> None:
    """IMP-05: Khởi động sạch với domain HTTPS thật hoặc cờ dự phòng ALLOW_LOCALHOST_PROD=true."""
    valid_prod = _make_valid_prod_settings()
    assert valid_prod.APP_ENV == "production"
    assert valid_prod.api_docs_enabled is False

    local_backup_prod = _make_valid_prod_settings(
        ALLOW_LOCALHOST_PROD=True,
        CORS_ORIGINS=["https://localhost", "https://127.0.0.1"],
        PUBLIC_TRACE_BASE_URL="https://localhost/trace",
    )
    assert local_backup_prod.ALLOW_LOCALHOST_PROD is True

    # Ngay cả khi bật ALLOW_LOCALHOST_PROD=true, JWT_SECRET_KEY yếu vẫn bắt buộc bị chặn
    with pytest.raises(ValidationError, match="JWT_SECRET_KEY"):
        _make_valid_prod_settings(
            ALLOW_LOCALHOST_PROD=True,
            JWT_SECRET_KEY=DEFAULT_JWT_SECRET_KEY,
            CORS_ORIGINS=["https://localhost"],
            PUBLIC_TRACE_BASE_URL="https://localhost/trace",
        )


def test_imp_05_dev_environment_allows_local_defaults() -> None:
    """IMP-05: Môi trường development/test vẫn nạp mặc định cục bộ bình thường."""
    dev_cfg = Settings(_env_file=None, APP_ENV="development")
    assert dev_cfg.APP_ENV == "development"
    assert dev_cfg.api_docs_enabled is True


# ==============================================================================
# IMP-06: ENABLE_API_DOCS Controls /docs, /redoc, /openapi.json
# ==============================================================================


def test_imp_06_api_docs_disabled_by_default_in_production_and_toggleable(
    tmp_path: Path,
) -> None:
    """IMP-06: /docs, /redoc, /openapi.json trả 404 khi tắt và 200 khi ENABLE_API_DOCS=true."""
    prod_default_cfg = _make_valid_prod_settings(UPLOAD_DIR=str(tmp_path / "uploads_off"))
    assert prod_default_cfg.api_docs_enabled is False
    prod_default_client = TestClient(create_app(prod_default_cfg))
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert prod_default_client.get(path).status_code == 404
    assert prod_default_client.get("/api/v1/health").status_code == 200

    prod_enabled_cfg = _make_valid_prod_settings(
        ENABLE_API_DOCS=True,
        UPLOAD_DIR=str(tmp_path / "uploads_on"),
    )
    assert prod_enabled_cfg.api_docs_enabled is True
    prod_enabled_client = TestClient(create_app(prod_enabled_cfg))
    assert prod_enabled_client.get("/docs").status_code == 200
    assert prod_enabled_client.get("/redoc").status_code == 200
    openapi_res = prod_enabled_client.get("/openapi.json")
    assert openapi_res.status_code == 200
    assert "/api/v1/health" in openapi_res.json()["paths"]

    dev_disabled_cfg = Settings(
        _env_file=None,
        APP_ENV="development",
        ENABLE_API_DOCS=False,
        UPLOAD_DIR=str(tmp_path / "uploads_dev_off"),
    )
    dev_disabled_client = TestClient(create_app(dev_disabled_cfg))
    assert dev_disabled_client.get("/docs").status_code == 404
    assert dev_disabled_client.get("/openapi.json").status_code == 404


# ==============================================================================
# IMP-07: Non-Destructive seed.py & --criteria-only Production Bootstrap
# ==============================================================================


def test_imp_07_seed_never_overwrites_changed_admin_password_and_guards_reset(
    temp_migrated_db: tuple[sessionmaker[Session], Path],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """IMP-07: Chạy lại seed.py bảo toàn mật khẩu Admin đã đổi; chặn --reset-passwords ở prod."""
    session_factory, _ = temp_migrated_db

    with session_factory() as db:
        seed_base_data(db)
        admin = db.scalar(select(User).where(User.username == "admin"))
        assert admin is not None
        assert verify_password("Admin@123", admin.password_hash) is True

        # Quản trị viên đổi sang mật khẩu Production mạnh
        new_prod_password = "ProdAdmin#2026!StrongKey"
        admin.password_hash = hash_password(new_prod_password)
        db.commit()

        # Chạy lại seed_base_data() mặc định -> TUYỆT ĐỐI không ghi đè mật khẩu mới
        seed_base_data(db)
        db.refresh(admin)
        assert verify_password(new_prod_password, admin.password_hash) is True
        assert verify_password("Admin@123", admin.password_hash) is False

        # Chặn cờ reset_passwords=True nếu APP_ENV == production
        monkeypatch.setattr(settings, "APP_ENV", "production")
        with pytest.raises(RuntimeError, match="APP_ENV=production"):
            seed_users(db, reset_passwords=True)

        # Ở môi trường dev/test, cờ tường minh reset_passwords=True mới đặt lại mật khẩu mẫu
        monkeypatch.setattr(settings, "APP_ENV", "development")
        seed_base_data(db, reset_passwords=True)
        db.refresh(admin)
        assert verify_password("Admin@123", admin.password_hash) is True


def test_imp_07_seed_criteria_only_bootstraps_clean_ec2_without_demo_accounts(
    temp_migrated_db: tuple[sessionmaker[Session], Path],
) -> None:
    """IMP-07: --criteria-only nạp 25 tiêu chí BM-02 + đúng 1 Quản trị gốc với mật khẩu mạnh."""
    session_factory, _ = temp_migrated_db

    with session_factory() as db:
        # Từ chối mật khẩu yếu hoặc bỏ trống khi chưa có tài khoản Quản trị gốc
        with pytest.raises(ValueError, match="SEED_ADMIN_PASSWORD"):
            seed_criteria_and_root_admin(db, admin_password="Admin@123")
        with pytest.raises(ValueError, match="SEED_ADMIN_PASSWORD"):
            seed_criteria_and_root_admin(db, admin_password="short123")

        strong_pw = "Ec2RootOwner!2026#Secure"
        summary = seed_criteria_and_root_admin(
            db,
            admin_username="admin",
            admin_password=strong_pw,
            admin_full_name="Quản trị gốc EC2",
        )
        assert summary.criteria_inserted == 25
        assert summary.users_inserted == 1
        assert summary.device_models_inserted == 0

        # Chỉ có 25 tiêu chí, đúng 1 tài khoản ADMIN, 0 tài khoản demo yếu, 0 dòng máy mẫu
        assert db.scalar(select(func.count()).select_from(InspectionCriterion)) == 25
        users = db.scalars(select(User)).all()
        assert len(users) == 1
        assert users[0].username == "admin"
        assert users[0].role == UserRole.ADMIN.value
        assert verify_password(strong_pw, users[0].password_hash) is True
        assert db.scalar(select(func.count()).select_from(DeviceModel)) == 0

        # Chạy lại --criteria-only không cần truyền mật khẩu mới và vẫn giữ nguyên mật khẩu cũ
        rotated_pw = "Ec2RootOwner!2026#Rotated99"
        users[0].password_hash = hash_password(rotated_pw)
        db.commit()

        second = seed_criteria_and_root_admin(db, admin_username="admin", admin_password="")
        assert second.criteria_updated == 25
        assert second.users_inserted == 0
        db.refresh(users[0])
        assert verify_password(rotated_pw, users[0].password_hash) is True


# ==============================================================================
# IMP-08: ADMIN Image Upload & TECHNICIAN Read-Only GET /qr-label (H01 Mục 7a)
# ==============================================================================


def _login_headers(client: TestClient, username: str, password: str) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/login",
        json={"username": username, "password": password},
    )
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['data']['access_token']}"}


def _build_25_pass_details() -> list[dict]:
    return [
        {"criteria_id": f"CK{i:02d}", "result_status": "PASS", "deducted_points": 0}
        for i in range(1, 26)
    ]


def test_imp_08_admin_image_upload_and_technician_readonly_qr_label(
    temp_migrated_db: tuple[sessionmaker[Session], Path],
) -> None:
    """IMP-08: ADMIN tải đủ 4 ảnh BM-01/bảo hành (201); TECHNICIAN đọc QR chỉ đọc, cấm ready."""
    session_factory, _ = temp_migrated_db
    with session_factory() as db:
        seed_base_data(db)
        seed_early_inventory_data(db)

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
            admin_headers = _login_headers(client, "admin", "Admin@123")
            tech_headers = _login_headers(client, "technician", "Tech@123")
            sales_headers = _login_headers(client, "salesperson", "Sales@123")

            # 1. ADMIN trực tiếp tiếp nhận BM-01 và tải trọn bộ 4 ảnh góc -> 201 + vào hàng đợi
            recv = client.post(
                "/api/v1/devices/receive",
                json={
                    "model_id": "mdl-apple-ip14pro-256",
                    "imei_1": "353988888800108",
                    "color": "Bạc",
                    "seller": {
                        "full_name": "Trần Bảo Anh",
                        "phone_number": "0912345678",
                        "cccd_number": "001099008877",
                    },
                },
                headers=admin_headers,
            )
            assert recv.status_code == 201
            device_id = recv.json()["data"]["device_id"]

            angles = (
                ImageType.FRONT,
                ImageType.BACK,
                ImageType.LEFT_EDGE,
                ImageType.RIGHT_EDGE,
            )
            for idx, angle in enumerate(angles):
                confirm = "true" if idx == 3 else "false"
                up = client.post(
                    f"/api/v1/devices/{device_id}/images",
                    data={"image_type": angle.value, "confirm_queue": confirm},
                    files={"file": (f"{angle.value.lower()}.jpg", VALID_JPEG_BYTES, "image/jpeg")},
                    headers=admin_headers,
                )
                assert up.status_code == 201
                if idx == 3:
                    assert up.json()["data"]["has_required_images"] is True
                    assert up.json()["data"]["ready_for_inspection_queue"] is True

            # 2. Hoàn tất kiểm định -> Cổng 2 -> khóa bất biến (LOCKED)
            assert (
                client.post(
                    f"/api/v1/devices/{device_id}/start-inspection",
                    headers=tech_headers,
                ).status_code
                == 200
            )
            insp = client.post(
                "/api/v1/inspections",
                json={
                    "device_id": device_id,
                    "client_offline_id": "imp08-offline-001",
                    "details": _build_25_pass_details(),
                },
                headers=tech_headers,
            )
            assert insp.status_code == 201
            record_id = insp.json()["data"]["record_id"]

            assert (
                client.patch(
                    f"/api/v1/inspections/{record_id}/seller-decision",
                    json={"seller_agreed": True, "note": "Khách đồng ý giá thu mua"},
                    headers=admin_headers,
                ).status_code
                == 200
            )
            lock_res = client.post(
                f"/api/v1/inspections/{record_id}/lock",
                json={"final_retail_price": 17500000.0, "note": "Khóa bất biến sinh tem QR"},
                headers=admin_headers,
            )
            assert lock_res.status_code == 200
            locked_token = lock_res.json()["data"]["qr_code"]

            # 3. TECHNICIAN gọi GET /qr-label -> 200 chỉ đọc (can_mark_ready=False, giữ LOCKED)
            tech_qr = client.get(f"/api/v1/devices/{device_id}/qr-label", headers=tech_headers)
            assert tech_qr.status_code == 200
            qr_payload = tech_qr.json()["data"]
            assert qr_payload["qr_code"] == locked_token
            assert qr_payload["status"] == DeviceStatus.LOCKED.value
            assert qr_payload["can_mark_ready"] is False
            assert qr_payload["is_reprint"] is False
            png_bytes = base64.b64decode(qr_payload["qr_image_base64"])
            assert png_bytes.startswith(b"\x89PNG\r\n\x1a\n")

            # SALESPERSON vẫn nhận can_mark_ready=True trên cùng thiết bị LOCKED
            sales_qr = client.get(f"/api/v1/devices/{device_id}/qr-label", headers=sales_headers)
            assert sales_qr.status_code == 200
            assert sales_qr.json()["data"]["can_mark_ready"] is True

            # TECHNICIAN gọi POST /mark-ready vẫn bị chặn HTTP 403
            tech_mark_ready = client.post(
                f"/api/v1/devices/{device_id}/mark-ready",
                headers=tech_headers,
            )
            assert tech_mark_ready.status_code == 403

            with session_factory() as db:
                db_device = db.get(Device, device_id)
                assert db_device is not None
                assert db_device.status == DeviceStatus.LOCKED.value
                mark_logs = db.scalars(
                    select(AuditLog).where(
                        AuditLog.entity_id == device_id,
                        AuditLog.action == "DEVICE_MARK_READY",
                    )
                ).all()
                assert len(mark_logs) == 0

                # Chuyển máy sang SOLD để kiểm chứng ADMIN cũng tải được ảnh WARRANTY_INTAKE
                db_device.status = DeviceStatus.SOLD.value
                db.commit()

            warranty_img = client.post(
                f"/api/v1/devices/{device_id}/images",
                data={"image_type": ImageType.WARRANTY_INTAKE.value},
                files={"file": ("warranty_admin.jpg", VALID_JPEG_BYTES, "image/jpeg")},
                headers=admin_headers,
            )
            assert warranty_img.status_code == 201
    finally:
        app.dependency_overrides.clear()
