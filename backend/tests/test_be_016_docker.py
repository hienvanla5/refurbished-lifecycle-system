from pathlib import Path

import pytest
import yaml

from app.core.config import BACKEND_DIR, Settings

ROOT_DIR = BACKEND_DIR.parent


def test_be_016_dockerfile_and_dockerignore_contract() -> None:
    """BE-016 / RDL-01-US-002-TC-01: Kiểm tra Dockerfile Backend và .dockerignore bảo mật."""
    dockerfile = (BACKEND_DIR / "Dockerfile").read_text(encoding="utf-8")
    dockerignore_lines = {
        line.strip()
        for line in (BACKEND_DIR / ".dockerignore").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    }

    assert {"venv/", ".venv/", ".env", ".env.*", "!.env.example", "uploads/"} <= dockerignore_lines
    assert "__pycache__/" in dockerignore_lines
    assert ".pytest_cache/" in dockerignore_lines

    assert "FROM python:" in dockerfile
    assert "WORKDIR /app" in dockerfile
    assert "COPY requirements.txt ./" in dockerfile
    assert "pip install --no-cache-dir -r requirements.txt" in dockerfile
    assert "USER appuser" in dockerfile
    assert "/app/uploads" in dockerfile
    assert "EXPOSE 8000" in dockerfile
    assert "HEALTHCHECK" in dockerfile
    assert "/api/v1/health" in dockerfile
    assert '"uvicorn", "app.main:app"' in dockerfile


def test_be_016_docker_compose_network_and_services() -> None:
    """BE-016: docker-compose.yml kết nối db và backend-api qua mạng app-network."""
    compose_path = ROOT_DIR / "docker-compose.yml"
    compose = yaml.safe_load(compose_path.read_text(encoding="utf-8"))

    assert compose["networks"]["app-network"]["driver"] == "bridge"
    assert "postgres_data" in compose["volumes"]

    db_service = compose["services"]["db"]
    assert db_service["image"] == "postgres:15-alpine"
    assert db_service["container_name"] == "refurbished_postgres"
    assert "5432:5432" in db_service["ports"]
    assert "app-network" in db_service["networks"]
    assert "healthcheck" in db_service
    assert any("pg_isready" in str(part) for part in db_service["healthcheck"]["test"])

    backend_service = compose["services"]["backend-api"]
    assert backend_service["build"]["context"] == "./backend"
    assert backend_service["build"]["dockerfile"] == "Dockerfile"
    assert backend_service["container_name"] == "refurbished_backend_api"
    assert backend_service["depends_on"]["db"]["condition"] == "service_healthy"
    assert "8000:8000" in backend_service["ports"]
    assert "app-network" in backend_service["networks"]

    env_vars = backend_service["environment"]
    assert "@db:5432/" in env_vars["DATABASE_URL"]
    assert env_vars["UPLOAD_DIR"] == "/app/uploads"

    command_joined = " ".join(backend_service["command"])
    assert "alembic upgrade head" in command_joined
    assert "uvicorn app.main:app" in command_joined

    assert "./backend/uploads:/app/uploads" in backend_service["volumes"]
    assert "./docs/specs:/docs/specs:ro" in backend_service["volumes"]
    assert any("check_db=true" in str(part) for part in backend_service["healthcheck"]["test"])


def test_be_016_settings_container_env_override(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """BE-016: Biến môi trường container ghi đè cấu hình localhost từ .env."""
    abs_upload_dir = tmp_path.resolve()
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql+psycopg2://admin:adminpassword@db:5432/device_lifecycle_db",
    )
    monkeypatch.setenv("UPLOAD_DIR", "/app/uploads")
    monkeypatch.setenv(
        "CORS_ORIGINS",
        '["http://localhost:5173","http://127.0.0.1:5173"]',
    )

    container_settings = Settings()

    assert "@db:5432/" in container_settings.DATABASE_URL
    assert container_settings.UPLOAD_DIR == "/app/uploads"
    assert container_settings.CORS_ORIGINS == [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    monkeypatch.setenv("UPLOAD_DIR", str(abs_upload_dir))
    abs_settings = Settings()
    assert abs_settings.upload_path == abs_upload_dir
