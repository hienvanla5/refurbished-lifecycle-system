from collections.abc import Generator
from uuid import uuid4

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.core.config import BACKEND_DIR, settings
from app.db.seed import seed_base_data
from app.db.session import get_db
from app.main import create_app


@pytest.fixture
def device_models_client() -> Generator[TestClient]:
    """Tạo TestClient gắn PostgreSQL DB tạm đã migrate & seed để test GET /device-models."""
    base_url = make_url(settings.DATABASE_URL)
    admin_url = base_url.set(database="postgres")
    temp_db_name = f"test_web006_{uuid4().hex[:12]}"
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
            yield client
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


def test_list_device_models_requires_auth(device_models_client: TestClient) -> None:
    res = device_models_client.get("/api/v1/device-models")
    assert res.status_code == 401
    assert res.json()["success"] is False


def test_list_device_models_returns_seeded_catalog_and_filters(
    device_models_client: TestClient,
) -> None:
    sales_headers = _login_headers(device_models_client, "salesperson", "Sales@123")
    admin_headers = _login_headers(device_models_client, "admin", "Admin@123")
    tech_headers = _login_headers(device_models_client, "technician", "Tech@123")

    for headers in (sales_headers, admin_headers, tech_headers):
        res = device_models_client.get("/api/v1/device-models", headers=headers)
        assert res.status_code == 200
        body = res.json()
        assert body["success"] is True
        assert body["code"] == 200
        assert body["data"]["total"] == 3
        items = body["data"]["items"]
        assert [(item["brand"], item["model_name"]) for item in items] == [
            ("Apple", "iPad Air 5 Wi-Fi + 5G"),
            ("Apple", "iPhone 14 Pro"),
            ("Samsung", "Galaxy S23 Ultra"),
        ]

    tablet_res = device_models_client.get(
        "/api/v1/device-models",
        params={"device_type": "TABLET_SIM"},
        headers=sales_headers,
    )
    assert tablet_res.status_code == 200
    assert tablet_res.json()["data"]["total"] == 1
    assert tablet_res.json()["data"]["items"][0]["model_id"] == "mdl-apple-ipadair5-64"

    search_res = device_models_client.get(
        "/api/v1/device-models",
        params={"search": "s23"},
        headers=sales_headers,
    )
    assert search_res.status_code == 200
    assert search_res.json()["data"]["total"] == 1
    assert search_res.json()["data"]["items"][0]["model_id"] == "mdl-samsung-s23u-256"
