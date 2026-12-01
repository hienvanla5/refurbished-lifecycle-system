import importlib
from collections.abc import Callable

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field

from app.core.config import BACKEND_DIR, ENV_FILE, settings
from app.core.exceptions import (
    AppException,
    BadRequestError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
    ServiceUnavailableError,
    UnauthorizedError,
    UnprocessableEntityError,
)
from app.core.logging import get_logger, setup_logging
from app.db.session import check_db_connection, get_db
from app.main import app, create_app


class _ValidationProbePayload(BaseModel):
    imei_1: str = Field(pattern=r"^[0-9]{15}$")


def test_be_006_settings_from_env_and_layered_structure() -> None:
    """BE-006: Kiểm tra nạp .env, cấu trúc phân tầng 3 lớp, logging và kết nối PostgreSQL."""
    assert (BACKEND_DIR / ".env.example").is_file()
    assert ENV_FILE.is_file()

    assert settings.API_V1_PREFIX == "/api/v1"
    assert settings.DATABASE_URL.startswith("postgresql+psycopg2://")
    assert settings.LLM_TIMEOUT_SECONDS <= 5.0
    assert isinstance(settings.CORS_ORIGINS, list)
    assert settings.upload_path == BACKEND_DIR / settings.UPLOAD_DIR

    for pkg in (
        "app.api.v1",
        "app.core",
        "app.db",
        "app.models",
        "app.repositories",
        "app.schemas",
        "app.services",
    ):
        assert importlib.import_module(pkg) is not None

    setup_logging(debug=settings.DEBUG)
    logger = get_logger("tests.be_006")
    logger.info("Kiểm tra logger hoạt động bình thường")

    assert check_db_connection() is True
    db_gen = get_db()
    session = next(db_gen)
    assert session is not None
    with pytest.raises(StopIteration):
        next(db_gen)


def test_be_006_007_health_endpoints_return_4_field_json_envelope(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """BE-006/BE-007: Endpoint / và /api/v1/health trả đúng JSON Envelope 4 trường."""
    client = TestClient(app)

    root_res = client.get("/")
    assert root_res.status_code == 200
    root_body = root_res.json()
    assert set(root_body.keys()) == {"success", "code", "message", "data"}
    assert root_body["success"] is True
    assert root_body["code"] == 200
    assert root_body["data"]["status"] == "ok"

    health_res = client.get("/api/v1/health")
    assert health_res.status_code == 200
    health_body = health_res.json()
    assert set(health_body.keys()) == {"success", "code", "message", "data"}
    assert health_body["data"]["database"] == "not_checked"

    health_db_res = client.get("/api/v1/health", params={"check_db": "true"})
    assert health_db_res.status_code == 200
    assert health_db_res.json()["data"]["database"] == "connected"

    monkeypatch.setattr("app.api.v1.health.check_db_connection", lambda: False)
    down_res = client.get("/api/v1/health", params={"check_db": "true"})
    assert down_res.status_code == 503
    down_body = down_res.json()
    assert set(down_body.keys()) == {"success", "code", "message", "errors"}
    assert down_body["success"] is False
    assert down_body["code"] == 503


def test_rdl_01_us_002_tc_01_swagger_docs_and_pydantic_422_envelope() -> None:
    """RDL-01-US-002-TC-01: Swagger UI /docs hoạt động và lỗi Pydantic 422 chuẩn 4 trường."""
    probe_app = create_app()

    @probe_app.post("/_probe/validation")
    def _probe_validation(payload: _ValidationProbePayload) -> dict[str, str]:
        return {"imei_1": payload.imei_1}

    client = TestClient(probe_app, raise_server_exceptions=False)

    docs_res = client.get("/docs")
    assert docs_res.status_code == 200
    assert "SwaggerUIBundle" in docs_res.text

    schema_res = client.get("/openapi.json")
    assert schema_res.status_code == 200
    openapi_doc = schema_res.json()
    assert "/api/v1/health" in openapi_doc["paths"]
    assert "ErrorResponse" in openapi_doc["components"]["schemas"]

    invalid_res = client.post("/_probe/validation", json={"imei_1": "abc123"})
    assert invalid_res.status_code == 422
    body = invalid_res.json()
    assert set(body.keys()) == {"success", "code", "message", "errors"}
    assert body["success"] is False
    assert body["code"] == 422
    assert isinstance(body["errors"], list) and len(body["errors"]) == 1
    assert body["errors"][0]["field"] == "body.imei_1"


@pytest.mark.parametrize(
    ("exc_factory", "expected_status"),
    [
        (lambda: BadRequestError("Thiếu ảnh 4 góc"), 400),
        (lambda: UnauthorizedError("Token hết hạn"), 401),
        (lambda: ForbiddenError("Vai trò TECHNICIAN không có quyền khóa phiếu"), 403),
        (lambda: NotFoundError("Không tìm thấy thiết bị"), 404),
        (lambda: ConflictError("IMEI đang nằm trong luồng xử lý"), 409),
        (lambda: UnprocessableEntityError("Dữ liệu checklist không hợp lệ"), 422),
        (lambda: ServiceUnavailableError("LLM timeout quá 5s"), 503),
    ],
)
def test_rdl_01_us_002_tc_02_business_exceptions_table_3_7_envelope(
    exc_factory: Callable[[], AppException],
    expected_status: int,
) -> None:
    """RDL-01-US-002-TC-02: Mọi lỗi Bảng 3.7 đều trả {success: false, code, message, errors}."""
    probe_app = create_app()

    @probe_app.get("/_probe/error")
    def _probe_error() -> None:
        raise exc_factory()

    client = TestClient(probe_app, raise_server_exceptions=False)
    res = client.get("/_probe/error")
    assert res.status_code == expected_status
    body = res.json()
    assert set(body.keys()) == {"success", "code", "message", "errors"}
    assert body["success"] is False
    assert body["code"] == expected_status
    assert body["message"]
    assert isinstance(body["errors"], list) and len(body["errors"]) >= 1


def test_rdl_01_us_002_tc_02_http_and_unhandled_exceptions_envelope() -> None:
    """RDL-01-US-002-TC-02: Bắt HTTPException chuẩn, 404 route lạ và lỗi 500 không rò trace."""
    probe_app = create_app()

    @probe_app.get("/_probe/http-403")
    def _probe_http_403() -> None:
        raise HTTPException(status_code=403, detail="Chỉ ADMIN mới được thao tác")

    @probe_app.get("/_probe/crash")
    def _probe_crash() -> None:
        raise RuntimeError("sensitive internal stacktrace detail")

    client = TestClient(probe_app, raise_server_exceptions=False)

    res_403 = client.get("/_probe/http-403")
    assert res_403.status_code == 403
    body_403 = res_403.json()
    assert set(body_403.keys()) == {"success", "code", "message", "errors"}
    assert body_403["success"] is False
    assert body_403["code"] == 403
    assert "ADMIN" in body_403["message"]

    res_404 = client.get("/api/v1/does-not-exist")
    assert res_404.status_code == 404
    body_404 = res_404.json()
    assert set(body_404.keys()) == {"success", "code", "message", "errors"}
    assert body_404["success"] is False
    assert body_404["code"] == 404

    res_500 = client.get("/_probe/crash")
    assert res_500.status_code == 500
    body_500 = res_500.json()
    assert set(body_500.keys()) == {"success", "code", "message", "errors"}
    assert body_500["success"] is False
    assert body_500["code"] == 500
    assert "sensitive internal stacktrace detail" not in res_500.text
