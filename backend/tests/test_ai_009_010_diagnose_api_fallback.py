from __future__ import annotations

import json
import threading
import time
from collections.abc import Generator
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from uuid import uuid4

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.api.v1.ai import get_ai_llm_client_factory
from app.core.config import BACKEND_DIR, Settings, settings
from app.db.seed import seed_base_data
from app.db.seed_inventory import seed_early_inventory_data
from app.db.session import get_db
from app.main import create_app
from app.models import (
    Customer,
    CustomerType,
    Device,
    DeviceModel,
    DeviceStatus,
    DeviceType,
    User,
)
from app.schemas.ai import AIDiagnoseRequest, FailedCriterionInput
from app.services.ai_assistant_service import (
    FALLBACK_BANNER_MESSAGE,
    AIAssistantService,
)
from app.services.ai_tools import (
    SEARCH_COMPATIBLE_SPARE_PARTS_TOOL_NAME,
    find_unverified_part_codes,
)
from app.services.llm_client import (
    BaseLLMClient,
    GeminiKeepAliveLLMClient,
    OpenAILLMClient,
    clear_shared_llm_clients,
    create_llm_client,
)

FORBIDDEN_PII_KEYS = frozenset(
    {"full_name", "phone_number", "cccd_number", "address", "seller_id", "buyer_id"}
)


def _collect_dict_keys(payload: Any) -> set[str]:
    keys: set[str] = set()
    if isinstance(payload, dict):
        for key, value in payload.items():
            keys.add(key)
            keys.update(_collect_dict_keys(value))
    elif isinstance(payload, list):
        for item in payload:
            keys.update(_collect_dict_keys(item))
    return keys


class _MockHTTPServer:
    """HTTP server cục bộ phục vụ kiểm thử LLM 2 lượt, HTTP 503/429 và delay > 5s."""

    def __init__(self, handler_cls: type[BaseHTTPRequestHandler]) -> None:
        self._server = ThreadingHTTPServer(("127.0.0.1", 0), handler_cls)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    @property
    def base_url(self) -> str:
        host, port = self._server.server_address
        return f"http://{host}:{port}"

    def __enter__(self) -> _MockHTTPServer:
        self._thread.start()
        return self

    def __exit__(self, *_args: object) -> None:
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=2.0)


@pytest.fixture
def ai_phase3_context() -> Generator[tuple[TestClient, sessionmaker[Session], Any]]:
    """Tạo FastAPI TestClient gắn PostgreSQL DB tạm đã migrate & seed BE-010 + BE-017."""
    base_url = make_url(settings.DATABASE_URL)
    admin_url = base_url.set(database="postgres")
    temp_db_name = f"test_ai009_010_{uuid4().hex[:10]}"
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
            yield client, session_factory, app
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


def _create_inspecting_device(
    session_factory: sessionmaker[Session],
    *,
    model_id: str,
    imei_1: str,
) -> str:
    with session_factory() as session:
        salesperson = session.query(User).filter(User.username == "salesperson").one()
        seller = Customer(
            customer_id=str(uuid4()),
            full_name="Trần Minh Bảo Mật PII",
            phone_number="0912345678",
            cccd_number="001099012345",
            address="123 Đường Bảo Mật, Hà Nội",
            customer_type=CustomerType.SELLER.value,
        )
        session.add(seller)
        session.flush()

        device = Device(
            device_id=str(uuid4()),
            receipt_code=f"REC-20261208-{uuid4().hex[:4].upper()}",
            model_id=model_id,
            seller_id=seller.customer_id,
            received_by=salesperson.user_id,
            imei_1=imei_1,
            serial_number=f"SN-{uuid4().hex[:8].upper()}",
            color="Space Black",
            status=DeviceStatus.INSPECTING.value,
        )
        session.add(device)
        session.commit()
        return device.device_id


def test_rdl_04_us_003_tc_01_diagnose_endpoint_six_step_loop_under_5s(
    ai_phase3_context: tuple[TestClient, sessionmaker[Session], Any],
) -> None:
    """RDL-04-US-003-TC-01: POST /api/v1/ai/diagnose 6 bước < 5s, trả thẻ linh kiện 0 PII."""
    client, session_factory, app = ai_phase3_context
    device_id = _create_inspecting_device(
        session_factory,
        model_id="mdl-apple-ip14pro-256",
        imei_1="351111222333444",
    )
    tech_headers = _login_headers(client, "technician", "Tech@123")
    captured_bodies: list[dict[str, Any]] = []

    class _ChargingTwoTurnHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def do_POST(self) -> None:  # noqa: N802
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            captured_bodies.append(body)

            if len(captured_bodies) == 1:
                resp_obj = {
                    "candidates": [
                        {
                            "content": {
                                "role": "model",
                                "parts": [
                                    {
                                        "functionCall": {
                                            "name": SEARCH_COMPATIBLE_SPARE_PARTS_TOOL_NAME,
                                            "args": {
                                                # Cố tình gửi sai dòng máy để test khóa model_id
                                                "model_id": "mdl-samsung-s23u-256",
                                                "category": "CONG_SAC",
                                            },
                                        },
                                        "thoughtSignature": "sig-charging-turn1",
                                    },
                                    {
                                        "functionCall": {
                                            "name": SEARCH_COMPATIBLE_SPARE_PARTS_TOOL_NAME,
                                            "args": {
                                                "model_id": "mdl-apple-ip14pro-256",
                                                "category": "IC_BO_MACH",
                                                "keyword": "Hydra",
                                            },
                                        },
                                    },
                                ],
                            }
                        }
                    ],
                    "usageMetadata": {
                        "promptTokenCount": 160,
                        "candidatesTokenCount": 30,
                        "totalTokenCount": 190,
                    },
                }
            else:
                diagnosis_reply = (
                    "Nguyên nhân: Nghi ngờ chạm mạch sạc USB hoặc lỗi cụm cáp "
                    "Lightning trên hạng mục BM-02.\n"
                    "Trình tự đo kiểm:\n"
                    "- Đo áp VBUS 5V tại chân sạc và tổng trở đường D+/D-.\n"
                    "- Kẹp nguồn kiểm tra dòng chờ (0.08A-0.2A chỉ điểm IC U2).\n"
                    "- Thay thử CHG-IP14P-01 (550,000đ, còn 15) trước khi đóng "
                    "IC-U2-HYDRA-01 (580,000đ, còn 3)."
                )
                resp_obj = {
                    "candidates": [
                        {
                            "content": {
                                "role": "model",
                                "parts": [{"text": diagnosis_reply}],
                            }
                        }
                    ],
                    "usageMetadata": {
                        "promptTokenCount": 310,
                        "candidatesTokenCount": 75,
                        "totalTokenCount": 385,
                    },
                }

            raw = json.dumps(resp_obj).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    with _MockHTTPServer(_ChargingTwoTurnHandler) as server:
        def _factory() -> BaseLLMClient:
            return GeminiKeepAliveLLMClient(
                api_key="test-gemini-phase3",
                model="gemini-3.5-flash-lite",
                timeout_seconds=5.0,
                base_url=server.base_url,
            )

        app.dependency_overrides[get_ai_llm_client_factory] = lambda: _factory
        try:
            res = client.post(
                "/api/v1/ai/diagnose",
                headers=tech_headers,
                json={
                    "device_id": device_id,
                    "symptom": "Triệu chứng lỗi sạc, ăn dòng chờ 0.12A ở cổng sạc",
                    "focus_criteria_id": "CK10",
                    "failed_criteria": [
                        {"criteria_id": "CK08", "result_status": "FAIL_REPLACE"},
                        {"criteria_id": "CK10", "result_status": "FAIL_REPLACE"},
                    ],
                },
            )
        finally:
            app.dependency_overrides.pop(get_ai_llm_client_factory, None)

    assert res.status_code == 200
    body = res.json()
    assert body["success"] is True
    assert body["code"] == 200

    data = body["data"]
    assert data["is_fallback"] is False
    assert data["fallback_message"] is None
    assert data["provider"] == "gemini"
    assert data["model"] == "gemini-3.5-flash-lite"
    assert data["tool_calls_count"] == 2
    assert data["latency_ms"] < 5000.0
    assert data["prompt_word_count"] <= 250
    assert data["response_word_count"] <= 250
    assert data["unverified_codes_stripped"] == []
    assert data["focus_criteria_id"] == "CK10"
    assert data["device"]["model_id"] == "mdl-apple-ip14pro-256"
    assert data["device"]["failed_criteria_ids"] == ["CK08", "CK10"]

    # Thứ tự gợi ý ưu tiên stock > 0 và stock cao hơn lên trước (CHG 15 -> IC-U2 3)
    returned_codes = [item["part_code"] for item in data["suggested_parts"]]
    assert returned_codes == ["CHG-IP14P-01", "IC-U2-HYDRA-01"]
    assert "CHG-IP14P-01" in data["diagnosis_text"]
    assert "IC-U2-HYDRA-01" in data["diagnosis_text"]
    assert data["suggested_parts"][1]["is_low_stock"] is True
    assert data["suggested_parts"][1]["stock_warning_message"] is not None

    # Kiểm tra lượt 1 ép ANY, lượt 2 ép NONE và bảo toàn thoughtSignature
    assert len(captured_bodies) == 2
    assert captured_bodies[0]["toolConfig"]["functionCallingConfig"]["mode"] == "ANY"
    assert captured_bodies[1]["toolConfig"]["functionCallingConfig"]["mode"] == "NONE"
    assert captured_bodies[1]["contents"][1]["parts"][0]["thoughtSignature"] == "sig-charging-turn1"

    # Bảo vệ PII tuyệt đối (BR-06)
    all_keys = _collect_dict_keys(body)
    assert FORBIDDEN_PII_KEYS.isdisjoint(all_keys)
    serialized_body = json.dumps(body, ensure_ascii=False)
    assert "Trần Minh Bảo Mật PII" not in serialized_body
    assert "0912345678" not in serialized_body
    assert "001099012345" not in serialized_body


def test_rdl_04_us_003_tc_02_timeout_5s_and_http_503_trigger_db_fallback(
    ai_phase3_context: tuple[TestClient, sessionmaker[Session], Any],
) -> None:
    """RDL-04-US-003-TC-02: Delay vượt ngưỡng, HTTP 503, 429 hoặc thiếu key -> Fallback kho ngay."""
    client, session_factory, app = ai_phase3_context
    ip14_device_id = _create_inspecting_device(
        session_factory,
        model_id="mdl-apple-ip14pro-256",
        imei_1="352222333444555",
    )
    ip15_device_id = _create_inspecting_device(
        session_factory,
        model_id="mdl-apple-ip15pm-256",
        imei_1="353333444555666",
    )
    tech_headers = _login_headers(client, "technician", "Tech@123")

    # --- Nhánh 1: Giả lập LLM trễ 6s (vượt ngưỡng timeout cứng) ---
    stop_slow = threading.Event()

    class _Slow6sHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def do_POST(self) -> None:  # noqa: N802
            length = int(self.headers.get("Content-Length", "0"))
            _ = self.rfile.read(length)
            stop_slow.wait(6.0)

    with _MockHTTPServer(_Slow6sHandler) as slow_server:
        try:
            def _slow_factory() -> BaseLLMClient:
                return GeminiKeepAliveLLMClient(
                    api_key="test-slow-key",
                    model="gemini-3.5-flash-lite",
                    timeout_seconds=0.35,
                    base_url=slow_server.base_url,
                )

            started = time.monotonic()
            with session_factory() as db_session:
                timeout_result = AIAssistantService.diagnose(
                    db_session,
                    AIDiagnoseRequest(
                        device_id=ip14_device_id,
                        symptom="Máy lỗi sạc không vào điện, ăn dòng 0.12A",
                        focus_criteria_id="CK10",
                    ),
                    llm_client_factory=_slow_factory,
                    timeout_seconds=0.35,
                )
            elapsed = time.monotonic() - started
        finally:
            stop_slow.set()

    assert elapsed < 2.0
    assert timeout_result.is_fallback is True
    assert timeout_result.fallback_message == FALLBACK_BANNER_MESSAGE
    assert timeout_result.fallback_reason == "timeout_fallback"
    assert timeout_result.provider == "fallback_db"
    assert FALLBACK_BANNER_MESSAGE in timeout_result.diagnosis_text
    assert timeout_result.response_word_count <= 250
    timeout_codes = [p.part_code for p in timeout_result.suggested_parts]
    assert "CHG-IP14P-01" in timeout_codes
    assert "IC-U2-HYDRA-01" in timeout_codes
    # Kiểm tra sắp xếp stock > 0 lên đầu
    stocks = [p.stock_quantity for p in timeout_result.suggested_parts]
    assert stocks == sorted(stocks, key=lambda qty: (0 if qty > 0 else 1, -qty))

    # --- Nhánh 2: Giả lập HTTP 503 trên POST /api/v1/ai/diagnose (màn hình hết hàng) ---
    class _Http503Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def do_POST(self) -> None:  # noqa: N802
            length = int(self.headers.get("Content-Length", "0"))
            _ = self.rfile.read(length)
            payload = json.dumps({"error": {"message": "High demand"}}).encode("utf-8")
            self.send_response(503)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

    with _MockHTTPServer(_Http503Handler) as err503_server:
        def _err503_factory() -> BaseLLMClient:
            return GeminiKeepAliveLLMClient(
                api_key="test-503-key",
                model="gemini-3.5-flash-lite",
                timeout_seconds=5.0,
                base_url=err503_server.base_url,
            )

        app.dependency_overrides[get_ai_llm_client_factory] = lambda: _err503_factory
        try:
            res_503 = client.post(
                "/api/v1/ai/diagnose",
                headers=tech_headers,
                json={
                    "device_id": ip15_device_id,
                    "symptom": "Màn hình sọc xanh dọc bên phải, liệt cảm ứng",
                    "focus_criteria_id": "CK04",
                    "preferred_category": "MAN_HINH",
                },
            )
        finally:
            app.dependency_overrides.pop(get_ai_llm_client_factory, None)

    assert res_503.status_code == 200
    body_503 = res_503.json()
    assert body_503["success"] is True
    assert body_503["message"] == FALLBACK_BANNER_MESSAGE
    data_503 = body_503["data"]
    assert data_503["is_fallback"] is True
    assert data_503["fallback_message"] == FALLBACK_BANNER_MESSAGE
    assert data_503["fallback_reason"] == "http_error_503"
    assert data_503["has_out_of_stock_parts"] is True
    assert data_503["out_of_stock_part_codes"] == ["SCR-IP15PM-01"]
    assert [p["part_code"] for p in data_503["suggested_parts"]] == ["SCR-IP15PM-01"]
    assert data_503["suggested_parts"][0]["out_of_stock_warning"] is True
    assert "HẾT HÀNG" in data_503["diagnosis_text"]

    # --- Nhánh 3: HTTP 429 & thiếu API Key đều Fallback mượt mà không trả HTTP 500 ---
    class _Http429Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def do_POST(self) -> None:  # noqa: N802
            length = int(self.headers.get("Content-Length", "0"))
            _ = self.rfile.read(length)
            payload = json.dumps({"error": {"message": "Quota exceeded"}}).encode("utf-8")
            self.send_response(429)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

    with _MockHTTPServer(_Http429Handler) as err429_server:
        def _err429_factory() -> BaseLLMClient:
            return GeminiKeepAliveLLMClient(
                api_key="test-429-key",
                model="gemini-3.5-flash-lite",
                timeout_seconds=5.0,
                base_url=err429_server.base_url,
            )

        with session_factory() as db_session:
            res_429 = AIAssistantService.diagnose(
                db_session,
                AIDiagnoseRequest(
                    device_id=ip14_device_id,
                    symptom="Pin tụt nhanh báo bảo trì",
                ),
                llm_client_factory=_err429_factory,
            )
            res_no_key = AIAssistantService.diagnose(
                db_session,
                AIDiagnoseRequest(
                    device_id=ip14_device_id,
                    symptom="Pin tụt nhanh báo bảo trì",
                ),
                llm_client_factory=lambda: GeminiKeepAliveLLMClient(
                    api_key="",
                    model="gemini-3.5-flash-lite",
                ),
            )

    assert res_429.is_fallback is True
    assert res_429.fallback_reason == "quota_exceeded_429"
    assert [p.part_code for p in res_429.suggested_parts] == ["BAT-IP14P-01"]

    assert res_no_key.is_fallback is True
    assert res_no_key.fallback_reason == "missing_api_key"
    assert [p.part_code for p in res_no_key.suggested_parts] == ["BAT-IP14P-01"]


def test_ai_009_010_anti_hallucination_strips_fake_codes_and_enforces_oos_warning(
    ai_phase3_context: tuple[TestClient, sessionmaker[Session], Any],
) -> None:
    """TR-09: Lớp hậu kiểm lọc mã part_code bịa ngoài kho và ép cảnh báo HẾT HÀNG khi stock=0."""
    client, session_factory, app = ai_phase3_context
    ip15_device_id = _create_inspecting_device(
        session_factory,
        model_id="mdl-apple-ip15pm-256",
        imei_1="354444555666777",
    )
    tech_headers = _login_headers(client, "technician", "Tech@123")
    turn_counter = {"count": 0}

    class _HallucinatingHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def do_POST(self) -> None:  # noqa: N802
            length = int(self.headers.get("Content-Length", "0"))
            _ = self.rfile.read(length)
            turn_counter["count"] += 1

            if turn_counter["count"] == 1:
                resp_obj = {
                    "candidates": [
                        {
                            "content": {
                                "role": "model",
                                "parts": [
                                    {
                                        "functionCall": {
                                            "name": SEARCH_COMPATIBLE_SPARE_PARTS_TOOL_NAME,
                                            "args": {
                                                "model_id": "mdl-apple-ip15pm-256",
                                                "category": "MAN_HINH",
                                            },
                                        }
                                    }
                                ],
                            }
                        }
                    ]
                }
            else:
                # Cố tình bịa thêm SCR-IP15PM-99 và quên cảnh báo HẾT HÀNG cho SCR-IP15PM-01
                resp_obj = {
                    "candidates": [
                        {
                            "content": {
                                "role": "model",
                                "parts": [
                                    {
                                        "text": (
                                            "Đo áp cấp màn hình và kiểm tra cáp hiển thị BM-02. "
                                            "Có thể thay mã SCR-IP15PM-01 hoặc mã dự phòng "
                                            "SCR-IP15PM-99 (giá 7,200,000đ)."
                                        )
                                    }
                                ],
                            }
                        }
                    ]
                }

            raw = json.dumps(resp_obj).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    with _MockHTTPServer(_HallucinatingHandler) as server:
        def _factory() -> BaseLLMClient:
            return GeminiKeepAliveLLMClient(
                api_key="test-hallucination-key",
                model="gemini-3.5-flash-lite",
                timeout_seconds=5.0,
                base_url=server.base_url,
            )

        app.dependency_overrides[get_ai_llm_client_factory] = lambda: _factory
        try:
            res = client.post(
                "/api/v1/ai/diagnose",
                headers=tech_headers,
                json={
                    "device_id": ip15_device_id,
                    "symptom": "Màn hình sọc xanh góc phải",
                    "failed_criteria": [
                        {"criteria_id": "CK04", "result_status": "FAIL_REPLACE"}
                    ],
                },
            )
        finally:
            app.dependency_overrides.pop(get_ai_llm_client_factory, None)

    assert res.status_code == 200
    data = res.json()["data"]
    assert data["is_fallback"] is False
    assert data["unverified_codes_stripped"] == ["SCR-IP15PM-99"]
    assert "SCR-IP15PM-99" not in data["diagnosis_text"]
    assert "SCR-IP15PM-01" in data["diagnosis_text"]
    assert "HẾT HÀNG" in data["diagnosis_text"]
    assert data["has_out_of_stock_parts"] is True
    assert data["out_of_stock_part_codes"] == ["SCR-IP15PM-01"]
    assert data["response_word_count"] <= 250
    assert find_unverified_part_codes(data["diagnosis_text"], []) == ["SCR-IP15PM-01"]


def test_ai_009_rbac_validation_and_not_found_envelope(
    ai_phase3_context: tuple[TestClient, sessionmaker[Session], Any],
) -> None:
    """AI-009: Endpoint /api/v1/ai/diagnose khóa chặt RBAC TECHNICIAN, 401/403/404/422 Envelope."""
    client, session_factory, _app = ai_phase3_context
    device_id = _create_inspecting_device(
        session_factory,
        model_id="mdl-apple-ip14pro-256",
        imei_1="355555666777888",
    )

    valid_payload = {
        "device_id": device_id,
        "symptom": "Máy không nhận sạc nhanh, nóng khu vực IC nguồn",
    }

    # 1. Thiếu JWT -> 401
    res_unauth = client.post("/api/v1/ai/diagnose", json=valid_payload)
    assert res_unauth.status_code == 401
    assert res_unauth.json()["success"] is False

    # 2. ADMIN bị chặn -> 403 Forbidden
    admin_headers = _login_headers(client, "admin", "Admin@123")
    res_admin = client.post("/api/v1/ai/diagnose", headers=admin_headers, json=valid_payload)
    assert res_admin.status_code == 403
    assert res_admin.json()["success"] is False

    # 3. SALESPERSON bị chặn -> 403 Forbidden
    sales_headers = _login_headers(client, "salesperson", "Sales@123")
    res_sales = client.post("/api/v1/ai/diagnose", headers=sales_headers, json=valid_payload)
    assert res_sales.status_code == 403
    assert res_sales.json()["success"] is False

    # 4. TECHNICIAN gửi device_id không tồn tại -> 404 Not Found
    tech_headers = _login_headers(client, "technician", "Tech@123")
    res_404 = client.post(
        "/api/v1/ai/diagnose",
        headers=tech_headers,
        json={
            "device_id": "dev-khong-ton-tai-999",
            "symptom": "Mất sóng SIM 5G",
        },
    )
    assert res_404.status_code == 404
    assert res_404.json()["success"] is False

    # 5. Payload validation lỗi (triệu chứng quá ngắn / trường thừa) -> 422
    res_422_short = client.post(
        "/api/v1/ai/diagnose",
        headers=tech_headers,
        json={"device_id": device_id, "symptom": "ab"},
    )
    assert res_422_short.status_code == 422
    assert res_422_short.json()["success"] is False

    res_422_extra = client.post(
        "/api/v1/ai/diagnose",
        headers=tech_headers,
        json={
            "device_id": device_id,
            "symptom": "Pin tụt nhanh",
            "unexpected_field": True,
        },
    )
    assert res_422_extra.status_code == 422
    assert res_422_extra.json()["success"] is False


def test_ai_010_turn2_failure_keeps_turn1_parts_and_empty_inventory_fallback(
    ai_phase3_context: tuple[TestClient, sessionmaker[Session], Any],
) -> None:
    """AI-010: Lỗi ở Turn 2 vẫn giữ linh kiện đã tra Turn 1; dòng máy trống kho fallback an toàn."""
    _client, session_factory, _app = ai_phase3_context
    s23_device_id = _create_inspecting_device(
        session_factory,
        model_id="mdl-samsung-s23u-256",
        imei_1="356666777888999",
    )

    # Tạo 1 dòng máy mới hoàn toàn chưa có bất kỳ part_compatibility nào
    with session_factory() as session:
        orphan_model = DeviceModel(
            model_id="mdl-orphan-no-parts-128",
            device_type=DeviceType.SMARTPHONE.value,
            brand="Sony",
            model_name="Xperia 1 V",
            storage_capacity="128GB",
            base_market_price=Decimal("14000000.00"),
        )
        session.add(orphan_model)
        session.commit()
    orphan_device_id = _create_inspecting_device(
        session_factory,
        model_id="mdl-orphan-no-parts-128",
        imei_1="357777888999000",
    )

    # Ca 1: Turn 1 gọi tool thành công lấy IC-PMIC-PM8550-01, Turn 2 lỗi HTTP 503
    turn_state = {"calls": 0}

    class _Turn2Fail503Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def do_POST(self) -> None:  # noqa: N802
            length = int(self.headers.get("Content-Length", "0"))
            _ = self.rfile.read(length)
            turn_state["calls"] += 1
            if turn_state["calls"] == 1:
                resp_obj = {
                    "candidates": [
                        {
                            "content": {
                                "role": "model",
                                "parts": [
                                    {
                                        "functionCall": {
                                            "name": SEARCH_COMPATIBLE_SPARE_PARTS_TOOL_NAME,
                                            "args": {
                                                "model_id": "mdl-samsung-s23u-256",
                                                "category": "IC_BO_MACH",
                                                "keyword": "PM8550",
                                            },
                                        }
                                    }
                                ],
                            }
                        }
                    ]
                }
                raw = json.dumps(resp_obj).encode("utf-8")
                self.send_response(200)
            else:
                raw = json.dumps({"error": {"message": "Upstream overloaded"}}).encode("utf-8")
                self.send_response(503)

            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    with _MockHTTPServer(_Turn2Fail503Handler) as server, session_factory() as db_session:
        turn2_fallback = AIAssistantService.diagnose(
            db_session,
            AIDiagnoseRequest(
                device_id=s23_device_id,
                symptom="Máy sập nguồn nóng khu vực IC nguồn PM8550",
                failed_criteria=[
                    FailedCriterionInput(criteria_id="CK25", result_status="FAIL_REPLACE")
                ],
            ),
            llm_client_factory=lambda: GeminiKeepAliveLLMClient(
                api_key="test-turn2-503",
                model="gemini-3.5-flash-lite",
                base_url=server.base_url,
            ),
        )

    assert turn2_fallback.is_fallback is True
    assert turn2_fallback.fallback_reason == "http_error_503"
    assert [p.part_code for p in turn2_fallback.suggested_parts] == ["IC-PMIC-PM8550-01"]
    assert turn2_fallback.has_out_of_stock_parts is True
    assert "HẾT HÀNG" in turn2_fallback.diagnosis_text

    # Ca 2: Dòng máy chưa có linh kiện tương thích nào -> Fallback trả mảng rỗng an toàn
    with session_factory() as db_session:
        orphan_fallback = AIAssistantService.diagnose(
            db_session,
            AIDiagnoseRequest(
                device_id=orphan_device_id,
                symptom="Sạc không vào điện",
            ),
            llm_client_factory=lambda: GeminiKeepAliveLLMClient(
                api_key="",
                model="gemini-3.5-flash-lite",
            ),
        )

    assert orphan_fallback.is_fallback is True
    assert orphan_fallback.fallback_message == FALLBACK_BANNER_MESSAGE
    assert orphan_fallback.suggested_parts == []
    assert orphan_fallback.has_out_of_stock_parts is False
    assert "chưa có linh kiện tương thích" in orphan_fallback.diagnosis_text.lower()


def test_ai_009_openai_compatible_gateway_deepseek_v4_1_flash_1017(
    ai_phase3_context: tuple[TestClient, sessionmaker[Session], Any],
) -> None:
    """Chuyển sang OpenAI-compatible Gateway (api.x-apikey.com/v1 + deepseek-v4.1-flash-1017)."""
    client, session_factory, app = ai_phase3_context
    s23_device_id = _create_inspecting_device(
        session_factory,
        model_id="mdl-samsung-s23u-256",
        imei_1="358888999000111",
    )
    tech_headers = _login_headers(client, "technician", "Tech@123")
    captured: list[dict[str, Any]] = []

    class _DeepSeekGatewayHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def do_POST(self) -> None:  # noqa: N802
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            captured.append(
                {
                    "path": self.path,
                    "auth": self.headers.get("Authorization"),
                    "payload": payload,
                }
            )

            # Lần đầu giả lập gateway từ chối trường extra_body.thinking -> trả HTTP 400
            # để kiểm chứng cơ chế tự động retry sạch không kèm thinking trong deadline.
            if len(captured) == 1 and "thinking" in payload:
                err = json.dumps({"error": {"message": "Unknown parameter: thinking"}}).encode()
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(err)))
                self.end_headers()
                self.wfile.write(err)
                return

            has_tool_result = any(m.get("role") == "tool" for m in payload.get("messages", []))
            if not has_tool_result:
                resp_obj = {
                    "id": "chatcmpl-ds-1",
                    "object": "chat.completions",
                    "choices": [
                        {
                            "index": 0,
                            "finish_reason": "tool_calls",
                            "message": {
                                "role": "assistant",
                                "content": None,
                                "reasoning_content": "Kiểm tra kho IC PM8550 của Galaxy S23 Ultra.",
                                "tool_calls": [
                                    {
                                        "id": "call_ds_1",
                                        "type": "function",
                                        "function": {
                                            "name": SEARCH_COMPATIBLE_SPARE_PARTS_TOOL_NAME,
                                            "arguments": json.dumps(
                                                {
                                                    "model_id": "mdl-samsung-s23u-256",
                                                    "category": "IC_BO_MACH",
                                                    "keyword": "PM8550",
                                                }
                                            ),
                                        },
                                    }
                                ],
                            },
                        }
                    ],
                    "usage": {"prompt_tokens": 210, "completion_tokens": 30, "total_tokens": 240},
                }
            else:
                resp_obj = {
                    "id": "chatcmpl-ds-2",
                    "object": "chat.completions",
                    "choices": [
                        {
                            "index": 0,
                            "finish_reason": "stop",
                            "message": {
                                "role": "assistant",
                                "content": (
                                    "Nguyên nhân: Nghi chạm đường áp phụ quanh PM8550. "
                                    "Đo dòng chờ DC, đo tổng trở tụ lọc VDD và kiểm tra áp cấp RF. "
                                    "Kho ghi nhận IC-PMIC-PM8550-01 (620,000đ) hiện HẾT HÀNG, "
                                    "cần báo quản lý nhập bổ sung."
                                ),
                            },
                        }
                    ],
                    "usage": {"prompt_tokens": 320, "completion_tokens": 60, "total_tokens": 380},
                }

            raw = json.dumps(resp_obj).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    with _MockHTTPServer(_DeepSeekGatewayHandler) as server:
        gateway_cfg = Settings(
            _env_file=None,
            APP_ENV="development",
            LLM_PROVIDER="openai",
            OPENAI_API_BASE_URL=f"{server.base_url}/v1",
            OPENAI_MODEL="deepseek-v4.1-flash-1017",
            LLM_MODEL="deepseek-v4.1-flash-1017",
            OPENAI_API_KEY="sk-xapikey-abc",
            OPENAI_DISABLE_THINKING=True,
            LLM_TIMEOUT_SECONDS=5.0,
            LLM_DEV_GATEWAY_TIMEOUT_SECONDS=20.0,
        )
        assert gateway_cfg.effective_llm_timeout_seconds == 20.0
        assert "sk-xapikey-abc" not in repr(gateway_cfg)

        prod_cfg = Settings(
            _env_file=None,
            APP_ENV="production",
            JWT_SECRET_KEY="a" * 64,
            CORS_ORIGINS=["https://refurbcheck.vn"],
            PUBLIC_TRACE_BASE_URL="https://refurbcheck.vn/trace",
            LLM_TIMEOUT_SECONDS=5.0,
            LLM_DEV_GATEWAY_TIMEOUT_SECONDS=20.0,
        )
        assert prod_cfg.effective_llm_timeout_seconds == 5.0

        c1 = create_llm_client(gateway_cfg)
        c2 = create_llm_client(gateway_cfg)
        assert isinstance(c1, OpenAILLMClient)
        assert isinstance(c2, OpenAILLMClient)
        assert c1._get_client() is c2._get_client()

        app.dependency_overrides[get_ai_llm_client_factory] = lambda: (
            lambda: create_llm_client(gateway_cfg)
        )
        try:
            res = client.post(
                "/api/v1/ai/diagnose",
                headers=tech_headers,
                json={
                    "device_id": s23_device_id,
                    "symptom": "Máy mất sóng 5G chập chờn và nóng khu vực IC nguồn PM8550.",
                    "focus_criteria_id": "CK25",
                    "preferred_category": "IC_BO_MACH",
                },
            )
        finally:
            app.dependency_overrides.pop(get_ai_llm_client_factory, None)
            clear_shared_llm_clients()

    assert res.status_code == 200
    data = res.json()["data"]
    assert data["is_fallback"] is False
    assert data["provider"] == "openai"
    assert data["model"] == "deepseek-v4.1-flash-1017"
    assert data["tool_calls_count"] == 1
    assert data["latency_ms"] < 5000.0
    assert data["prompt_word_count"] <= 160
    assert [p["part_code"] for p in data["suggested_parts"]] == ["IC-PMIC-PM8550-01"]
    assert data["has_out_of_stock_parts"] is True
    assert "HẾT HÀNG" in data["diagnosis_text"]

    # Xác minh gọi đúng /v1/chat/completions với Bearer sk-xapikey-abc, gửi thinking=disabled
    # & parallel_tool_calls=False ở lần đầu -> tự retry bỏ khi bị 400 -> giữ reasoning_content.
    assert captured[0]["path"] == "/v1/chat/completions"
    assert captured[0]["auth"] == "Bearer sk-xapikey-abc"
    assert captured[0]["payload"]["model"] == "deepseek-v4.1-flash-1017"
    assert captured[0]["payload"]["thinking"] == {"type": "disabled"}
    assert captured[0]["payload"]["parallel_tool_calls"] is False
    assert "thinking" not in captured[1]["payload"]
    assert "parallel_tool_calls" not in captured[1]["payload"]
    assistant_msg = [
        m for m in captured[-1]["payload"]["messages"] if m.get("role") == "assistant"
    ][0]
    assert assistant_msg["reasoning_content"] == "Kiểm tra kho IC PM8550 của Galaxy S23 Ultra."


def test_ai_part_relevance_pin_question_never_leaks_other_categories_live_or_fallback(
    ai_phase3_context: tuple[TestClient, sessionmaker[Session], Any],
) -> None:
    """Hồi quy: Hỏi Pin không bao giờ trả nhầm 5 nhóm khác dù LLM bỏ trống category hay Fallback."""
    _client, session_factory, _app = ai_phase3_context
    s23_device_id = _create_inspecting_device(
        session_factory,
        model_id="mdl-samsung-s23u-256",
        imei_1="359900112233445",
    )

    # Ca 1 (Live): LLM ở Turn 1 bỏ trống category & keyword; máy có thêm lỗi CK04/CK15/CK25
    live_turns = {"count": 0}
    captured_tool_responses: list[dict[str, Any]] = []

    class _OmittedCategoryLiveHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def do_POST(self) -> None:  # noqa: N802
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            live_turns["count"] += 1
            if live_turns["count"] == 1:
                resp_obj = {
                    "candidates": [
                        {
                            "content": {
                                "role": "model",
                                "parts": [
                                    {
                                        "functionCall": {
                                            "name": SEARCH_COMPATIBLE_SPARE_PARTS_TOOL_NAME,
                                            "args": {"model_id": "mdl-samsung-s23u-256"},
                                        }
                                    }
                                ],
                            }
                        }
                    ]
                }
            else:
                fn_resp = body["contents"][-1]["parts"][0]["functionResponse"]["response"]
                captured_tool_responses.append(fn_resp)
                resp_obj = {
                    "candidates": [
                        {
                            "content": {
                                "role": "model",
                                "parts": [
                                    {
                                        "text": (
                                            "Nguyên nhân: Pin chai sâu gây nóng khi sạc. "
                                            "Đo áp cell pin, kiểm tra dòng sạc và nhiệt độ cell. "
                                            "Đề xuất thay BAT-S23U-01 (1,150,000đ, còn 10 chiếc)."
                                        )
                                    }
                                ],
                            }
                        }
                    ]
                }
            raw = json.dumps(resp_obj).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    pin_request = AIDiagnoseRequest(
        device_id=s23_device_id,
        symptom="Pin chai tụt nhanh, nóng máy khi sạc",
        focus_criteria_id="CK08",
        preferred_category="PIN",
        failed_criteria=[
            FailedCriterionInput(criteria_id="CK04", result_status="DEGRADED"),
            FailedCriterionInput(criteria_id="CK08", result_status="FAIL_REPLACE"),
            FailedCriterionInput(criteria_id="CK15", result_status="DEGRADED"),
            FailedCriterionInput(criteria_id="CK25", result_status="DEGRADED"),
        ],
    )

    with _MockHTTPServer(_OmittedCategoryLiveHandler) as server, session_factory() as db_session:
        live_res = AIAssistantService.diagnose(
            db_session,
            pin_request,
            llm_client_factory=lambda: GeminiKeepAliveLLMClient(
                api_key="test-pin-live",
                model="gemini-3.5-flash-lite",
                base_url=server.base_url,
            ),
        )

    assert live_res.is_fallback is False
    assert live_res.prompt_word_count <= 250
    assert captured_tool_responses[0]["applied_category"] == "PIN"
    assert [p.part_code for p in live_res.suggested_parts] == ["BAT-S23U-01"]
    assert [p.category for p in live_res.suggested_parts] == ["PIN"]
    assert live_res.has_out_of_stock_parts is False
    assert "HẾT HÀNG" not in live_res.diagnosis_text

    # Ca 2 (Fallback Turn 2 lỗi 503): Không kéo CONG_SAC / MAN_HINH / AM_THANH / IC_BO_MACH
    fb_turns = {"count": 0}

    class _Turn2FailOmittedCategoryHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def do_POST(self) -> None:  # noqa: N802
            length = int(self.headers.get("Content-Length", "0"))
            _ = self.rfile.read(length)
            fb_turns["count"] += 1
            if fb_turns["count"] == 1:
                resp_obj = {
                    "candidates": [
                        {
                            "content": {
                                "role": "model",
                                "parts": [
                                    {
                                        "functionCall": {
                                            "name": SEARCH_COMPATIBLE_SPARE_PARTS_TOOL_NAME,
                                            "args": {"model_id": "mdl-samsung-s23u-256"},
                                        }
                                    }
                                ],
                            }
                        }
                    ]
                }
                raw = json.dumps(resp_obj).encode("utf-8")
                self.send_response(200)
            else:
                raw = json.dumps({"error": {"message": "Timeout"}}).encode("utf-8")
                self.send_response(503)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    with (
        _MockHTTPServer(_Turn2FailOmittedCategoryHandler) as fb_server,
        session_factory() as db_session,
    ):
        fb_res = AIAssistantService.diagnose(
            db_session,
            pin_request,
            llm_client_factory=lambda: GeminiKeepAliveLLMClient(
                api_key="test-pin-fb",
                model="gemini-3.5-flash-lite",
                base_url=fb_server.base_url,
            ),
        )
        # Ca 3 (No-focus Fallback): mở tổng quát hỏi đúng câu Pin trên máy có lỗi Màn hình + Loa
        no_focus_fb = AIAssistantService.diagnose(
            db_session,
            AIDiagnoseRequest(
                device_id=s23_device_id,
                symptom="Pin chai tụt nhanh, nóng máy khi sạc",
                failed_criteria=[
                    FailedCriterionInput(criteria_id="CK04", result_status="DEGRADED"),
                    FailedCriterionInput(criteria_id="CK15", result_status="DEGRADED"),
                ],
            ),
            llm_client_factory=lambda: GeminiKeepAliveLLMClient(
                api_key="",
                model="gemini-3.5-flash-lite",
            ),
        )

    assert fb_res.is_fallback is True
    assert [p.part_code for p in fb_res.suggested_parts] == ["BAT-S23U-01"]
    assert no_focus_fb.is_fallback is True
    assert [p.part_code for p in no_focus_fb.suggested_parts] == ["BAT-S23U-01"]


def test_ai_part_relevance_empty_category_and_keyword_relax_and_mention_filter(
    ai_phase3_context: tuple[TestClient, sessionmaker[Session], Any],
) -> None:
    """Hồi quy: Không đổ nhóm khác khi nhóm hỏi trống kho; nới keyword trong cùng category."""
    _client, session_factory, _app = ai_phase3_context
    ipad_device_id = _create_inspecting_device(
        session_factory,
        model_id="mdl-apple-ipadair5-64",
        imei_1="359911223344556",
    )
    s23_device_id = _create_inspecting_device(
        session_factory,
        model_id="mdl-samsung-s23u-256",
        imei_1="359922334455667",
    )

    # 1. iPad Air 5 có Pin & Cổng sạc trong kho nhưng không có Camera -> hỏi Camera trả rỗng
    with session_factory() as db_session:
        cam_empty = AIAssistantService.diagnose(
            db_session,
            AIDiagnoseRequest(
                device_id=ipad_device_id,
                symptom="Camera sau mờ không lấy nét được",
                focus_criteria_id="CK13",
                preferred_category="CAMERA",
            ),
            llm_client_factory=lambda: GeminiKeepAliveLLMClient(
                api_key="",
                model="gemini-3.5-flash-lite",
            ),
        )
    assert cam_empty.is_fallback is True
    assert cam_empty.suggested_parts == []
    assert "nhóm Camera" in cam_empty.diagnosis_text

    # 2. LLM truyền keyword dài trong category="PIN" + gọi thêm 1 tool nhóm MAN_HINH,
    #    nhưng câu trả lời chỉ nêu BAT-S23U-01 -> nới keyword trong PIN và lọc sạch MAN_HINH.
    turns = {"count": 0}

    class _KeywordRelaxAndFilterHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def do_POST(self) -> None:  # noqa: N802
            length = int(self.headers.get("Content-Length", "0"))
            _ = self.rfile.read(length)
            turns["count"] += 1
            if turns["count"] == 1:
                resp_obj = {
                    "candidates": [
                        {
                            "content": {
                                "role": "model",
                                "parts": [
                                    {
                                        "functionCall": {
                                            "name": SEARCH_COMPATIBLE_SPARE_PARTS_TOOL_NAME,
                                            "args": {
                                                "model_id": "mdl-samsung-s23u-256",
                                                "category": "PIN",
                                                "keyword": "pin chinh hang sieu ben 5000mAh",
                                            },
                                        }
                                    },
                                    {
                                        "functionCall": {
                                            "name": SEARCH_COMPATIBLE_SPARE_PARTS_TOOL_NAME,
                                            "args": {
                                                "model_id": "mdl-samsung-s23u-256",
                                                "category": "MAN_HINH",
                                            },
                                        }
                                    },
                                ],
                            }
                        }
                    ]
                }
            else:
                resp_obj = {
                    "candidates": [
                        {
                            "content": {
                                "role": "model",
                                "parts": [
                                    {
                                        "text": (
                                            "Kiểm tra áp cell pin và nội trở. "
                                            "Đề xuất thay BAT-S23U-01 (1,150,000đ, còn 10 chiếc)."
                                        )
                                    }
                                ],
                            }
                        }
                    ]
                }
            raw = json.dumps(resp_obj).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    with (
        _MockHTTPServer(_KeywordRelaxAndFilterHandler) as server,
        session_factory() as db_session,
    ):
        filtered_res = AIAssistantService.diagnose(
            db_session,
            AIDiagnoseRequest(
                device_id=s23_device_id,
                symptom="Pin chai dưới 80%, tụt nhanh",
                focus_criteria_id="CK08",
                preferred_category="PIN",
            ),
            llm_client_factory=lambda: GeminiKeepAliveLLMClient(
                api_key="test-relax",
                model="gemini-3.5-flash-lite",
                base_url=server.base_url,
            ),
        )

    assert filtered_res.is_fallback is False
    assert [p.part_code for p in filtered_res.suggested_parts] == ["BAT-S23U-01"]
