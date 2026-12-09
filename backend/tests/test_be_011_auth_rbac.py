from collections.abc import Generator
from typing import Annotated
from uuid import uuid4

import pytest
from alembic.config import Config
from fastapi import Depends
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.api.deps import require_roles
from app.core.config import BACKEND_DIR, settings
from app.core.security import create_access_token, hash_password
from app.db.seed import seed_base_data
from app.db.session import get_db
from app.main import create_app
from app.models import User, UserRole


@pytest.fixture
def auth_test_context() -> Generator[tuple[TestClient, sessionmaker[Session]]]:
    """Cung cấp FastAPI TestClient gắn với PostgreSQL DB tạm đã migrate & seed BE-010."""
    base_url = make_url(settings.DATABASE_URL)
    admin_url = base_url.set(database="postgres")
    temp_db_name = f"test_be011_{uuid4().hex[:12]}"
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

    probe_app = create_app()

    @probe_app.post("/probe/inspections/lock")
    def probe_admin_only_lock(
        current_admin: Annotated[User, Depends(require_roles(UserRole.ADMIN))],
    ) -> dict[str, str]:
        return {"locked_by": current_admin.username, "role": current_admin.role}

    def override_get_db() -> Generator[Session]:
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    probe_app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(probe_app) as client:
            yield client, session_factory
    finally:
        probe_app.dependency_overrides.clear()
        temp_engine.dispose()
        with admin_engine.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{temp_db_name}" WITH (FORCE)'))
        admin_engine.dispose()


@pytest.mark.parametrize(
    ("username", "password", "platform", "expected_role"),
    [
        ("admin", "Admin@123", "WEB", "ADMIN"),
        ("salesperson", "Sales@123", "WEB", "SALESPERSON"),
        ("technician", "Tech@123", "ANDROID", "TECHNICIAN"),
        ("admin", "Admin@123", None, "ADMIN"),
    ],
)
def test_rdl_01_us_005_tc_01_login_success_and_me_profile(
    auth_test_context: tuple[TestClient, sessionmaker[Session]],
    username: str,
    password: str,
    platform: str | None,
    expected_role: str,
) -> None:
    """RDL-01-US-005-TC-01: Đăng nhập đúng vai trò nhận JWT và đọc GET /auth/me thành công."""
    client, _ = auth_test_context
    payload: dict[str, str] = {"username": username, "password": password}
    if platform is not None:
        payload["client_platform"] = platform

    login_res = client.post("/api/v1/auth/login", json=payload)
    assert login_res.status_code == 200
    body = login_res.json()
    assert set(body.keys()) == {"success", "code", "message", "data"}
    assert body["success"] is True
    assert body["code"] == 200
    assert body["data"]["token_type"] == "bearer"
    assert body["data"]["expires_in"] == settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    assert body["data"]["user"]["username"] == username
    assert body["data"]["user"]["role"] == expected_role
    assert "password_hash" not in body["data"]["user"]

    token = body["data"]["access_token"]
    me_res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_res.status_code == 200
    me_body = me_res.json()
    assert me_body["success"] is True
    assert me_body["data"]["username"] == username
    assert me_body["data"]["role"] == expected_role
    assert me_body["data"]["is_active"] is True


def test_rdl_01_us_005_tc_02_platform_role_restriction_and_invalid_credentials(
    auth_test_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """RDL-01-US-005-TC-02: Chặn sai nền tảng Web/Android (403), sai mật khẩu (401) & khóa tk."""
    client, session_factory = auth_test_context

    # TECHNICIAN cố đăng nhập Web Dashboard -> 403 (thông báo thuần tiếng Việt, 0 mã role thô)
    tech_on_web = client.post(
        "/api/v1/auth/login",
        json={"username": "technician", "password": "Tech@123", "client_platform": "WEB"},
    )
    assert tech_on_web.status_code == 403
    assert tech_on_web.json()["success"] is False
    assert tech_on_web.json()["code"] == 403
    web_err_msg = tech_on_web.json()["message"]
    assert "Kỹ thuật viên" in web_err_msg
    for raw_role in ("TECHNICIAN", "SALESPERSON", "ADMIN"):
        assert raw_role not in web_err_msg

    # SALESPERSON hoặc ADMIN cố đăng nhập Android App -> 403 (0 mã role thô)
    for username, password in (("salesperson", "Sales@123"), ("admin", "Admin@123")):
        on_android = client.post(
            "/api/v1/auth/login",
            json={"username": username, "password": password, "client_platform": "ANDROID"},
        )
        assert on_android.status_code == 403
        assert on_android.json()["code"] == 403
        android_err_msg = on_android.json()["message"]
        assert "Kỹ thuật viên" in android_err_msg
        for raw_role in ("TECHNICIAN", "SALESPERSON", "ADMIN"):
            assert raw_role not in android_err_msg

    # Sai mật khẩu hoặc username không tồn tại -> 401 đồng nhất
    for bad_username, bad_pw in (("admin", "WrongPass"), ("ghost_user", "Admin@123")):
        bad_res = client.post(
            "/api/v1/auth/login",
            json={"username": bad_username, "password": bad_pw},
        )
        assert bad_res.status_code == 401
        assert bad_res.json()["success"] is False
        assert bad_res.json()["code"] == 401

    # Tài khoản is_active = False bị chặn ở cả /login lẫn /me dù có token cũ
    with session_factory() as db:
        locked_user = User(
            user_id="usr-locked-01",
            username="locked_sales",
            password_hash=hash_password("Locked@123"),
            full_name="Nhân sự Bị Khóa",
            role="SALESPERSON",
            is_active=False,
        )
        db.add(locked_user)
        db.commit()

    locked_login = client.post(
        "/api/v1/auth/login",
        json={"username": "locked_sales", "password": "Locked@123"},
    )
    assert locked_login.status_code == 403

    stale_token, _ = create_access_token(
        subject="usr-locked-01",
        role="SALESPERSON",
        username="locked_sales",
    )
    locked_me = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {stale_token}"},
    )
    assert locked_me.status_code == 403


def test_rdl_01_us_005_tc_03_rbac_require_roles_and_jwt_validation(
    auth_test_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """RDL-01-US-005-TC-03: Token thiếu/hết hạn trả 401; Technician gọi route Admin trả 403."""
    client, _ = auth_test_context

    # Thiếu header hoặc sai scheme -> 401
    assert client.get("/api/v1/auth/me").status_code == 401
    assert client.get("/api/v1/auth/me", headers={"Authorization": "Basic abc"}).status_code == 401
    assert client.post("/probe/inspections/lock").status_code == 401

    # Token giả mạo hoặc đã hết hạn -> 401
    assert (
        client.get(
            "/api/v1/auth/me",
            headers={"Authorization": "Bearer invalid.jwt.token"},
        ).status_code
        == 401
    )
    expired_token, _ = create_access_token(
        subject="usr-seed-admin-01",
        role="ADMIN",
        username="admin",
        expires_minutes=-5,
    )
    assert (
        client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {expired_token}"},
        ).status_code
        == 401
    )

    # Đăng nhập lấy JWT cho Technician, Salesperson và Admin
    tokens = {}
    for uname, pw in (
        ("technician", "Tech@123"),
        ("salesperson", "Sales@123"),
        ("admin", "Admin@123"),
    ):
        res = client.post("/api/v1/auth/login", json={"username": uname, "password": pw})
        assert res.status_code == 200
        tokens[uname] = res.json()["data"]["access_token"]

    # Technician & Salesperson gọi route chỉ cho ADMIN -> 403 Forbidden
    for non_admin in ("technician", "salesperson"):
        forbidden_res = client.post(
            "/probe/inspections/lock",
            headers={"Authorization": f"Bearer {tokens[non_admin]}"},
        )
        assert forbidden_res.status_code == 403
        err_body = forbidden_res.json()
        assert err_body["success"] is False
        assert err_body["code"] == 403

    # Admin gọi thành công -> 200 OK
    ok_res = client.post(
        "/probe/inspections/lock",
        headers={"Authorization": f"Bearer {tokens['admin']}"},
    )
    assert ok_res.status_code == 200
    assert ok_res.json() == {"locked_by": "admin", "role": "ADMIN"}
