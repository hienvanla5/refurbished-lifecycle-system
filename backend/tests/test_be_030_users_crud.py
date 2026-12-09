from collections.abc import Generator
from uuid import uuid4

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.core.config import BACKEND_DIR, settings
from app.core.security import verify_password
from app.db.seed import seed_base_data
from app.db.session import get_db
from app.main import create_app
from app.models import AuditLog, User


@pytest.fixture
def users_test_context() -> Generator[tuple[TestClient, sessionmaker[Session]]]:
    """Khởi tạo DB PostgreSQL tạm đã migrate & seed cho kiểm thử BE-030 (RDL-01-US-006)."""
    base_url = make_url(settings.DATABASE_URL)
    admin_url = base_url.set(database="postgres")
    temp_db_name = f"test_be030_{uuid4().hex[:12]}"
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


def _login(
    client: TestClient,
    username: str,
    password: str,
    client_platform: str | None = None,
) -> dict:
    payload: dict[str, str] = {"username": username, "password": password}
    if client_platform is not None:
        payload["client_platform"] = client_platform
    response = client.post("/api/v1/auth/login", json=payload)
    assert response.status_code == 200, response.text
    return response.json()["data"]


def _auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_rdl_01_us_006_tc_01_admin_crud_bcrypt_audit_and_locked_login_blocked(
    users_test_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """RDL-01-US-006-TC-01: Admin CRUD nhân sự, băm bcrypt, AuditLog & chặn login khi khóa."""
    client, session_factory = users_test_context
    admin_login = _login(client, "admin", "Admin@123", "WEB")
    assert admin_login["user"]["is_root_admin"] is True
    admin_token = admin_login["access_token"]
    headers = _auth_headers(admin_token)

    me_res = client.get("/api/v1/auth/me", headers=headers)
    assert me_res.status_code == 200
    assert me_res.json()["data"]["is_root_admin"] is True

    # 1. Tạo tài khoản nhân sự mới (SALESPERSON)
    create_res = client.post(
        "/api/v1/users",
        headers=headers,
        json={
            "username": "sales_linh",
            "full_name": "Nguyễn Thùy Linh",
            "password": "Sales@2026",
            "role": "SALESPERSON",
            "is_active": True,
        },
    )
    assert create_res.status_code == 201, create_res.text
    create_body = create_res.json()
    assert create_body["success"] is True
    assert create_body["code"] == 201
    created_user = create_body["data"]
    assert created_user["username"] == "sales_linh"
    assert created_user["full_name"] == "Nguyễn Thùy Linh"
    assert created_user["role"] == "SALESPERSON"
    assert created_user["is_active"] is True
    assert created_user["is_root_admin"] is False
    assert "password_hash" not in created_user
    assert "password" not in created_user
    created_user_id = created_user["user_id"]

    # Kiểm tra trực tiếp PostgreSQL: mật khẩu băm bcrypt + AuditLog USER_CREATE sạch mật khẩu
    with session_factory() as db:
        db_user = db.get(User, created_user_id)
        assert db_user is not None
        assert db_user.password_hash.startswith("$2")
        assert db_user.password_hash != "Sales@2026"
        assert verify_password("Sales@2026", db_user.password_hash) is True

        create_log = db.scalar(
            select(AuditLog).where(
                AuditLog.action == "USER_CREATE",
                AuditLog.entity_name == "users",
                AuditLog.entity_id == created_user_id,
            )
        )
        assert create_log is not None
        assert create_log.payload_json is not None
        assert create_log.payload_json["username"] == "sales_linh"
        assert create_log.payload_json["actor_is_root_admin"] is True
        assert create_log.payload_json["target_is_root_admin"] is False
        assert "password" not in create_log.payload_json
        assert "password_hash" not in create_log.payload_json

    # Nhân sự mới đăng nhập thành công trên Web
    new_user_login = _login(client, "sales_linh", "Sales@2026", "WEB")
    new_user_token = new_user_login["access_token"]
    assert new_user_login["user"]["user_id"] == created_user_id
    assert new_user_login["user"]["is_root_admin"] is False

    # 2. Danh sách GET /api/v1/users kèm lọc search/role/is_active & thống kê nhanh
    list_res = client.get(
        "/api/v1/users",
        headers=headers,
        params={"search": "Linh", "role": "SALESPERSON", "is_active": "true"},
    )
    assert list_res.status_code == 200
    list_data = list_res.json()["data"]
    assert list_data["total"] == 1
    assert list_data["all_total"] == 4
    assert list_data["active_count"] == 4
    assert list_data["inactive_count"] == 0
    assert list_data["role_counts"]["SALESPERSON"] == 2
    assert list_data["items"][0]["user_id"] == created_user_id
    assert "password_hash" not in list_data["items"][0]

    # Chi tiết GET /api/v1/users/{id}
    detail_res = client.get(f"/api/v1/users/{created_user_id}", headers=headers)
    assert detail_res.status_code == 200
    assert detail_res.json()["data"]["username"] == "sales_linh"

    # 3. Đổi vai trò sang TECHNICIAN, sửa họ tên & đặt lại mật khẩu
    update_res = client.patch(
        f"/api/v1/users/{created_user_id}",
        headers=headers,
        json={
            "full_name": "Nguyễn Thùy Linh (Kỹ thuật)",
            "role": "TECHNICIAN",
            "new_password": "TechNew@2026",
        },
    )
    assert update_res.status_code == 200, update_res.text
    updated_user = update_res.json()["data"]
    assert updated_user["full_name"] == "Nguyễn Thùy Linh (Kỹ thuật)"
    assert updated_user["role"] == "TECHNICIAN"
    assert updated_user["is_active"] is True

    # Mật khẩu cũ không đăng nhập được nữa (401), mật khẩu mới đăng nhập được trên ANDROID
    old_pw_res = client.post(
        "/api/v1/auth/login",
        json={"username": "sales_linh", "password": "Sales@2026", "client_platform": "ANDROID"},
    )
    assert old_pw_res.status_code == 401
    tech_login = _login(client, "sales_linh", "TechNew@2026", "ANDROID")
    tech_token = tech_login["access_token"]
    assert tech_login["user"]["role"] == "TECHNICIAN"

    # 4. Khóa tài khoản (is_active=false) -> chặn đăng nhập mới (403) & chặn token đang giữ (403)
    lock_res = client.patch(
        f"/api/v1/users/{created_user_id}",
        headers=headers,
        json={"is_active": False},
    )
    assert lock_res.status_code == 200, lock_res.text
    assert lock_res.json()["data"]["is_active"] is False

    blocked_login = client.post(
        "/api/v1/auth/login",
        json={"username": "sales_linh", "password": "TechNew@2026", "client_platform": "ANDROID"},
    )
    assert blocked_login.status_code == 403

    blocked_me_old = client.get("/api/v1/auth/me", headers=_auth_headers(new_user_token))
    blocked_me_new = client.get("/api/v1/auth/me", headers=_auth_headers(tech_token))
    assert blocked_me_old.status_code == 403
    assert blocked_me_new.status_code == 403

    # Thống kê inactive_count tăng lên 1
    after_lock_list = client.get(
        "/api/v1/users",
        headers=headers,
        params={"is_active": "false"},
    )
    assert after_lock_list.status_code == 200
    assert after_lock_list.json()["data"]["total"] == 1
    assert after_lock_list.json()["data"]["inactive_count"] == 1
    assert after_lock_list.json()["data"]["active_count"] == 3

    # 5. Mở khóa lại tài khoản (is_active=true) -> đăng nhập lại bình thường
    unlock_res = client.patch(
        f"/api/v1/users/{created_user_id}",
        headers=headers,
        json={"is_active": True},
    )
    assert unlock_res.status_code == 200
    assert unlock_res.json()["data"]["is_active"] is True
    _login(client, "sales_linh", "TechNew@2026", "ANDROID")

    # Kiểm tra đủ chuỗi AuditLog đã ghi nhận đầy đủ và không rò rỉ mật khẩu
    with session_factory() as db:
        logs = list(
            db.scalars(
                select(AuditLog)
                .where(
                    AuditLog.entity_name == "users",
                    AuditLog.entity_id == created_user_id,
                )
                .order_by(AuditLog.created_at.asc())
            ).all()
        )
        actions = [log.action for log in logs]
        assert actions == ["USER_CREATE", "USER_UPDATE", "USER_DEACTIVATE", "USER_ACTIVATE"]
        for log in logs:
            serialized = str(log.payload_json)
            assert "Sales@2026" not in serialized
            assert "TechNew@2026" not in serialized


def test_rdl_01_us_006_tc_02_rbac_blocks_non_admin_and_unauthenticated(
    users_test_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """RDL-01-US-006-TC-02: Chặn chưa đăng nhập (401) và chặn SALESPERSON/TECHNICIAN (403)."""
    client, _ = users_test_context

    # Chưa đăng nhập -> 401 trên mọi endpoint /users
    assert client.get("/api/v1/users").status_code == 401
    assert client.get("/api/v1/users/usr-seed-sales-01").status_code == 401
    assert (
        client.post(
            "/api/v1/users",
            json={
                "username": "unauth_user",
                "full_name": "Không xác thực",
                "password": "Password@123",
                "role": "SALESPERSON",
            },
        ).status_code
        == 401
    )
    assert (
        client.patch(
            "/api/v1/users/usr-seed-sales-01",
            json={"is_active": False},
        ).status_code
        == 401
    )

    # SALESPERSON & TECHNICIAN -> 403 Forbidden trên mọi thao tác /users
    sales_token = _login(client, "salesperson", "Sales@123", "WEB")["access_token"]
    tech_token = _login(client, "technician", "Tech@123", "ANDROID")["access_token"]

    for token in (sales_token, tech_token):
        headers = _auth_headers(token)
        get_res = client.get("/api/v1/users", headers=headers)
        assert get_res.status_code == 403
        assert get_res.json()["success"] is False
        assert get_res.json()["code"] == 403

        detail_res = client.get("/api/v1/users/usr-seed-sales-01", headers=headers)
        assert detail_res.status_code == 403

        post_res = client.post(
            "/api/v1/users",
            headers=headers,
            json={
                "username": "forbidden_new",
                "full_name": "Không đủ quyền",
                "password": "Password@123",
                "role": "SALESPERSON",
            },
        )
        assert post_res.status_code == 403
        assert post_res.json()["code"] == 403

        patch_res = client.patch(
            "/api/v1/users/usr-seed-sales-01",
            headers=headers,
            json={"is_active": False},
        )
        assert patch_res.status_code == 403
        assert patch_res.json()["code"] == 403


def test_be_030_root_admin_hierarchy_and_peer_admin_protection(
    users_test_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Biến thể 1B: Bảo vệ tuyệt đối Quản trị gốc & phân cấp Quản trị ủy quyền (HTTP 403)."""
    client, _ = users_test_context
    root_login = _login(client, "admin", "Admin@123", "WEB")
    root_id = root_login["user"]["user_id"]
    root_headers = _auth_headers(root_login["access_token"])
    assert root_login["user"]["is_root_admin"] is True

    # 1. Quản trị gốc tạo 2 tài khoản Quản trị ủy quyền
    del_1_res = client.post(
        "/api/v1/users",
        headers=root_headers,
        json={
            "username": "admin_ca_1",
            "full_name": "Quản lý Ca Sáng",
            "password": "AdminCa1@2026",
            "role": "ADMIN",
        },
    )
    assert del_1_res.status_code == 201
    del_1 = del_1_res.json()["data"]
    assert del_1["role"] == "ADMIN"
    assert del_1["is_root_admin"] is False

    del_2_res = client.post(
        "/api/v1/users",
        headers=root_headers,
        json={
            "username": "admin_ca_2",
            "full_name": "Quản lý Ca Chiều",
            "password": "AdminCa2@2026",
            "role": "ADMIN",
        },
    )
    assert del_2_res.status_code == 201
    del_2 = del_2_res.json()["data"]
    assert del_2["is_root_admin"] is False

    # Đăng nhập bằng Quản trị ủy quyền 1 (admin_ca_1)
    del_1_login = _login(client, "admin_ca_1", "AdminCa1@2026", "WEB")
    assert del_1_login["user"]["is_root_admin"] is False
    del_1_headers = _auth_headers(del_1_login["access_token"])

    # 2. Quản trị ủy quyền KHÔNG được tạo thêm tài khoản ADMIN -> HTTP 403 (root_admin_required)
    forbid_create_admin = client.post(
        "/api/v1/users",
        headers=del_1_headers,
        json={
            "username": "admin_illegal",
            "full_name": "Tạo Admin trái phép",
            "password": "Illegal@2026",
            "role": "ADMIN",
        },
    )
    assert forbid_create_admin.status_code == 403
    assert forbid_create_admin.json()["errors"][0]["type"] == "root_admin_required"

    # 3. Quản trị ủy quyền KHÔNG được nâng nhân sự thường lên ADMIN -> HTTP 403
    forbid_promote = client.patch(
        "/api/v1/users/usr-seed-sales-01",
        headers=del_1_headers,
        json={"role": "ADMIN"},
    )
    assert forbid_promote.status_code == 403
    assert forbid_promote.json()["errors"][0]["type"] == "root_admin_required"

    # 4. Quản trị ủy quyền KHÔNG được sửa/khóa/đổi MK/hạ quyền Quản trị gốc -> HTTP 403
    for attempt_payload in (
        {"is_active": False},
        {"role": "SALESPERSON"},
        {"full_name": "Cố đổi tên gốc"},
        {"new_password": "HackedRoot@2026"},
    ):
        forbid_root = client.patch(
            f"/api/v1/users/{root_id}",
            headers=del_1_headers,
            json=attempt_payload,
        )
        assert forbid_root.status_code == 403
        assert forbid_root.json()["errors"][0]["type"] == "root_admin_protected"

    # 5. Quản trị ủy quyền KHÔNG được sửa/khóa/hạ quyền Quản trị ủy quyền khác -> HTTP 403
    for attempt_payload in (
        {"is_active": False},
        {"role": "SALESPERSON"},
        {"full_name": "Cố sửa Admin ca chiều"},
        {"new_password": "HackedPeer@2026"},
    ):
        forbid_peer = client.patch(
            f"/api/v1/users/{del_2['user_id']}",
            headers=del_1_headers,
            json=attempt_payload,
        )
        assert forbid_peer.status_code == 403
        assert forbid_peer.json()["errors"][0]["type"] == "cannot_manage_peer_admin"

    # 6. Quản trị ủy quyền VẪN quản lý được SALESPERSON/TECHNICIAN và tự sửa thông tin chính mình
    staff_create = client.post(
        "/api/v1/users",
        headers=del_1_headers,
        json={
            "username": "sales_by_delegate",
            "full_name": "Nhân viên do Quản lý ca tạo",
            "password": "SalesStaff@2026",
            "role": "SALESPERSON",
        },
    )
    assert staff_create.status_code == 201
    staff_id = staff_create.json()["data"]["user_id"]

    staff_lock = client.patch(
        f"/api/v1/users/{staff_id}",
        headers=del_1_headers,
        json={"is_active": False},
    )
    assert staff_lock.status_code == 200
    assert staff_lock.json()["data"]["is_active"] is False

    self_rename = client.patch(
        f"/api/v1/users/{del_1['user_id']}",
        headers=del_1_headers,
        json={"full_name": "Quản lý Ca Sáng (Đã cập nhật)"},
    )
    assert self_rename.status_code == 200
    assert self_rename.json()["data"]["full_name"] == "Quản lý Ca Sáng (Đã cập nhật)"

    # Quản trị ủy quyền vẫn không được tự khóa hoặc tự hạ vai trò -> HTTP 409
    assert (
        client.patch(
            f"/api/v1/users/{del_1['user_id']}",
            headers=del_1_headers,
            json={"is_active": False},
        ).status_code
        == 409
    )
    assert (
        client.patch(
            f"/api/v1/users/{del_1['user_id']}",
            headers=del_1_headers,
            json={"role": "SALESPERSON"},
        ).status_code
        == 409
    )

    # 7. Quản trị gốc toàn quyền khóa/hạ vai trò/đặt lại MK/mở khóa Quản trị ủy quyền
    root_lock_del_1 = client.patch(
        f"/api/v1/users/{del_1['user_id']}",
        headers=root_headers,
        json={"is_active": False},
    )
    assert root_lock_del_1.status_code == 200
    assert root_lock_del_1.json()["data"]["is_active"] is False

    # Sau khi bị Quản trị gốc khóa, admin_ca_1 bị chặn đăng nhập ngay (403)
    blocked_del_1 = client.post(
        "/api/v1/auth/login",
        json={"username": "admin_ca_1", "password": "AdminCa1@2026", "client_platform": "WEB"},
    )
    assert blocked_del_1.status_code == 403

    # Quản trị gốc hạ vai trò admin_ca_2 xuống SALESPERSON thành công (200)
    root_demote_del_2 = client.patch(
        f"/api/v1/users/{del_2['user_id']}",
        headers=root_headers,
        json={"role": "SALESPERSON"},
    )
    assert root_demote_del_2.status_code == 200
    assert root_demote_del_2.json()["data"]["role"] == "SALESPERSON"


def test_be_030_users_guardrails_duplicate_self_lock_and_validation(
    users_test_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Kiểm tra biên BE-030: trùng username, chặn tự khóa/hạ quyền & validation 422/404."""
    client, _ = users_test_context
    admin_login = _login(client, "admin", "Admin@123", "WEB")
    admin_id = admin_login["user"]["user_id"]
    headers = _auth_headers(admin_login["access_token"])

    # 1. Trùng tên đăng nhập (kể cả khác hoa/thường) -> HTTP 409
    dup_res = client.post(
        "/api/v1/users",
        headers=headers,
        json={
            "username": "ADMIN",
            "full_name": "Quản trị trùng tên",
            "password": "Admin@2026",
            "role": "ADMIN",
        },
    )
    assert dup_res.status_code == 409
    assert dup_res.json()["code"] == 409

    # 2. Chặn tự khóa chính mình -> HTTP 409
    self_lock_res = client.patch(
        f"/api/v1/users/{admin_id}",
        headers=headers,
        json={"is_active": False},
    )
    assert self_lock_res.status_code == 409
    assert self_lock_res.json()["errors"][0]["type"] == "cannot_deactivate_self"

    # 3. Chặn tự hạ vai trò chính mình -> HTTP 409
    self_demote_res = client.patch(
        f"/api/v1/users/{admin_id}",
        headers=headers,
        json={"role": "SALESPERSON"},
    )
    assert self_demote_res.status_code == 409
    assert self_demote_res.json()["errors"][0]["type"] == "cannot_demote_self"

    # 4. Quản trị gốc vẫn có thể tự cập nhật họ tên của chính mình bình thường
    self_rename = client.patch(
        f"/api/v1/users/{admin_id}",
        headers=headers,
        json={"full_name": "Quản trị gốc Hệ thống"},
    )
    assert self_rename.status_code == 200
    assert self_rename.json()["data"]["full_name"] == "Quản trị gốc Hệ thống"
    assert self_rename.json()["data"]["is_root_admin"] is True

    # 5. Lỗi validation 422 & không tìm thấy 404
    invalid_username = client.post(
        "/api/v1/users",
        headers=headers,
        json={
            "username": "co khoang trang",
            "full_name": "Tên hợp lệ",
            "password": "ValidPassword1",
            "role": "SALESPERSON",
        },
    )
    assert invalid_username.status_code == 422

    short_password = client.post(
        "/api/v1/users",
        headers=headers,
        json={
            "username": "short_pw_user",
            "full_name": "Mật khẩu ngắn",
            "password": "123",
            "role": "SALESPERSON",
        },
    )
    assert short_password.status_code == 422

    empty_patch = client.patch(
        f"/api/v1/users/{admin_id}",
        headers=headers,
        json={},
    )
    assert empty_patch.status_code == 422

    missing_get = client.get("/api/v1/users/usr-not-found-999", headers=headers)
    assert missing_get.status_code == 404

    missing_patch = client.patch(
        "/api/v1/users/usr-not-found-999",
        headers=headers,
        json={"full_name": "Không tồn tại"},
    )
    assert missing_patch.status_code == 404
