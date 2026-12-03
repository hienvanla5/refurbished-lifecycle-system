from __future__ import annotations

import json
import re
import threading
import time
from collections.abc import Generator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from uuid import uuid4

import pytest
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.core.config import BACKEND_DIR, settings
from app.db.seed import seed_base_data
from app.db.seed_inventory import seed_early_inventory_data
from scripts import llm_spike

ROOT_DIR = BACKEND_DIR.parent


@pytest.fixture
def ai_spike_session() -> Generator[Session]:
    """Tạo DB PostgreSQL tạm đã migrate và seed BE-010 + BE-017 cho test AI-003."""
    base_url = make_url(settings.DATABASE_URL)
    admin_url = base_url.set(database="postgres")
    temp_db_name = f"test_ai003_{uuid4().hex[:12]}"
    temp_url = base_url.set(database=temp_db_name).render_as_string(hide_password=False)

    admin_engine = create_engine(admin_url, isolation_level="AUTOCOMMIT", future=True)
    with admin_engine.connect() as conn:
        conn.execute(text(f'CREATE DATABASE "{temp_db_name}"'))

    temp_engine = create_engine(temp_url, future=True)
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", temp_url)
    command.upgrade(cfg, "head")

    factory = sessionmaker(autocommit=False, autoflush=False, bind=temp_engine)
    session = factory()
    try:
        seed_base_data(session)
        seed_early_inventory_data(session)
        yield session
    finally:
        session.close()
        temp_engine.dispose()
        with admin_engine.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{temp_db_name}" WITH (FORCE)'))
        admin_engine.dispose()


def _start_mock_llm_server(
    mode: str,
    delay_seconds: float = 0.0,
) -> tuple[ThreadingHTTPServer, str]:
    """Khởi chạy HTTP server nội bộ mô phỏng Gemini/OpenAI Tool Calling, 429 và Timeout."""

    class _MockHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def do_POST(self) -> None:  # noqa: N802
            content_length = int(self.headers.get("Content-Length", "0"))
            raw_body = self.rfile.read(content_length).decode("utf-8") if content_length else "{}"
            payload = json.loads(raw_body)

            if delay_seconds > 0:
                time.sleep(delay_seconds)

            if mode == "quota_429":
                self._send_json(
                    429,
                    {"error": {"message": "Rate limit / Quota exceeded", "code": 429}},
                )
                return

            # Mô phỏng OpenAI /chat/completions 2 lượt (tool_calls -> final synthesis)
            if "/chat/completions" in self.path:
                messages = payload.get("messages", [])
                has_tool_result = any(m.get("role") == "tool" for m in messages)
                if not has_tool_result:
                    self._send_json(
                        200,
                        {
                            "id": "chatcmpl-spike-1",
                            "object": "chat.completions",
                            "choices": [
                                {
                                    "index": 0,
                                    "finish_reason": "tool_calls",
                                    "message": {
                                        "role": "assistant",
                                        "content": None,
                                        "tool_calls": [
                                            {
                                                "id": "call_parts_1",
                                                "type": "function",
                                                "function": {
                                                    "name": "search_compatible_spare_parts",
                                                    "arguments": json.dumps(
                                                        {
                                                            "model_id": "mdl-apple-ip15pm-256",
                                                            "category": "MAN_HINH",
                                                        }
                                                    ),
                                                },
                                            }
                                        ],
                                    },
                                }
                            ],
                            "usage": {
                                "prompt_tokens": 180,
                                "completion_tokens": 24,
                                "total_tokens": 204,
                            },
                        },
                    )
                    return

                self._send_json(
                    200,
                    {
                        "id": "chatcmpl-spike-2",
                        "object": "chat.completions",
                        "choices": [
                            {
                                "index": 0,
                                "finish_reason": "stop",
                                "message": {
                                    "role": "assistant",
                                    "content": (
                                        "Đo tổng trở đường hiển thị và áp cấp màn hình. "
                                        "Kho gợi ý mã SCR-IP15PM-01 giá 8.500.000đ nhưng "
                                        "hiện HẾT HÀNG (stock_quantity = 0), "
                                        "cần báo quản lý nhập bổ sung."
                                    ),
                                },
                            }
                        ],
                        "usage": {
                            "prompt_tokens": 250,
                            "completion_tokens": 45,
                            "total_tokens": 295,
                        },
                    },
                )
                return

            # Mô phỏng Gemini :generateContent 2 lượt (functionCall -> functionResponse)
            contents = payload.get("contents", [])
            has_fn_response = any(
                "functionResponse" in part
                for item in contents
                for part in item.get("parts", [])
            )
            if not has_fn_response:
                self._send_json(
                    200,
                    {
                        "candidates": [
                            {
                                "content": {
                                    "role": "model",
                                    "parts": [
                                        {
                                            "functionCall": {
                                                "name": "search_compatible_spare_parts",
                                                "args": {
                                                    "model_id": "mdl-apple-ip15pm-256",
                                                    "category": "MAN_HINH",
                                                },
                                            }
                                        }
                                    ],
                                }
                            }
                        ],
                        "usageMetadata": {
                            "promptTokenCount": 190,
                            "candidatesTokenCount": 20,
                            "totalTokenCount": 210,
                        },
                    },
                )
                return

            self._send_json(
                200,
                {
                    "candidates": [
                        {
                            "content": {
                                "role": "model",
                                "parts": [
                                    {
                                        "text": (
                                            "Kiểm tra áp PP_DISPLAY và socket màn hình trên main. "
                                            "Linh kiện SCR-IP15PM-01 (8.500.000đ) hiện đang "
                                            "HẾT HÀNG (stock_quantity = 0), "
                                            "vui lòng đề nghị nhập kho."
                                        )
                                    }
                                ],
                            }
                        }
                    ],
                    "usageMetadata": {
                        "promptTokenCount": 260,
                        "candidatesTokenCount": 42,
                        "totalTokenCount": 302,
                    },
                },
            )

        def _send_json(self, status_code: int, data: dict[str, Any]) -> None:
            raw = json.dumps(data).encode("utf-8")
            self.send_response(status_code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    server = ThreadingHTTPServer(("127.0.0.1", 0), _MockHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address
    return server, f"http://{host}:{port}"


def test_rdl_04_us_001_tc_01_prompt_word_limit_and_db_ordering(ai_spike_session: Session) -> None:
    """RDL-04-US-001-TC-01: System Prompt <= 250 từ và tool DB xếp còn hàng lên trước."""
    context_two = llm_spike.load_spike_context_from_db(
        ai_spike_session,
        model_id="mdl-apple-ip14pro-256",
        failed_criteria_ids=("CK08", "CK10"),
    )
    prompt_two = llm_spike.build_system_prompt(context_two)
    assert llm_spike.count_words(prompt_two) <= 250
    assert "mdl-apple-ip14pro-256" in prompt_two
    assert "search_compatible_spare_parts" in prompt_two
    assert "stock_quantity = 0" in prompt_two

    context_five = llm_spike.load_spike_context_from_db(
        ai_spike_session,
        model_id="mdl-apple-ip15pm-256",
        failed_criteria_ids=("CK01", "CK04", "CK08", "CK10", "CK25"),
    )
    prompt_five = llm_spike.build_system_prompt(context_five)
    assert llm_spike.count_words(prompt_five) <= 250

    parts = llm_spike.search_compatible_spare_parts(
        ai_spike_session,
        model_id="mdl-apple-ip15pm-256",
    )
    assert len(parts) >= 5
    stock_flags = [item["stock_quantity"] > 0 for item in parts]
    assert stock_flags == sorted(stock_flags, reverse=True)
    assert any(
        item["part_code"] == "SCR-IP15PM-01" and item["out_of_stock_warning"]
        for item in parts
    )


def test_rdl_04_us_001_tc_01_gemini_and_openai_tool_calling_roundtrip(
    ai_spike_session: Session,
) -> None:
    """RDL-04-US-001-TC-01: Tool Calling 2 lượt cho Gemini & OpenAI gắn kho PostgreSQL thật."""
    server, base_url = _start_mock_llm_server(mode="ok")
    try:
        context = llm_spike.load_spike_context_from_db(
            ai_spike_session,
            model_id="mdl-apple-ip15pm-256",
            failed_criteria_ids=("CK04", "CK05"),
        )
        symptom = "Màn hình iPhone 15 Pro Max xuất hiện sọc xanh và loạn cảm ứng."

        gemini_res = llm_spike.run_gemini_spike(
            ai_spike_session,
            context=context,
            symptom=symptom,
            api_key="test-gemini-key",
            model="gemini-3.5-flash-lite",
            timeout_seconds=5.0,
            base_url=base_url,
        )
        assert gemini_res.status == "ok"
        assert gemini_res.is_fallback is False
        assert gemini_res.tool_calls_count == 1
        assert gemini_res.returned_part_codes == ["SCR-IP15PM-01"]
        assert gemini_res.zero_stock_codes == ["SCR-IP15PM-01"]
        assert gemini_res.hallucinated_codes == []
        assert gemini_res.prompt_word_count <= 250
        assert gemini_res.response_word_count <= 250
        assert gemini_res.latency_ms < 5000.0
        assert gemini_res.token_usage["total_tokens"] > 0

        openai_res = llm_spike.run_openai_spike(
            ai_spike_session,
            context=context,
            symptom=symptom,
            api_key="test-openai-key",
            model="gpt-4o-mini",
            timeout_seconds=5.0,
            base_url=f"{base_url}/v1",
        )
        assert openai_res.status == "ok"
        assert openai_res.is_fallback is False
        assert openai_res.tool_calls_count == 1
        assert openai_res.returned_part_codes == ["SCR-IP15PM-01"]
        assert openai_res.zero_stock_codes == ["SCR-IP15PM-01"]
        assert openai_res.hallucinated_codes == []
        assert openai_res.response_word_count <= 250
        assert openai_res.latency_ms < 5000.0
    finally:
        server.shutdown()
        server.server_close()


def test_rdl_04_us_001_tc_01_quota_429_and_timeout_fallback(ai_spike_session: Session) -> None:
    """RDL-04-US-001-TC-01: Chạm quota 429 hoặc vượt timeout kích hoạt Fallback truy vấn kho."""
    context = llm_spike.load_spike_context_from_db(
        ai_spike_session,
        model_id="mdl-apple-ip14pro-256",
        failed_criteria_ids=("CK08", "CK10"),
    )
    symptom = "Máy ăn dòng chờ 0.12A khi kẹp nguồn, nghi chạm IC nguồn hoặc hỏng cáp sạc."

    quota_server, quota_url = _start_mock_llm_server(mode="quota_429")
    try:
        g_quota = llm_spike.run_gemini_spike(
            ai_spike_session,
            context=context,
            symptom=symptom,
            api_key="test-gemini-key",
            timeout_seconds=5.0,
            base_url=quota_url,
        )
        o_quota = llm_spike.run_openai_spike(
            ai_spike_session,
            context=context,
            symptom=symptom,
            api_key="test-openai-key",
            timeout_seconds=5.0,
            base_url=f"{quota_url}/v1",
        )
        for res in (g_quota, o_quota):
            assert res.status == "quota_exceeded_429"
            assert res.is_fallback is True
            assert res.message == llm_spike.FALLBACK_BANNER_MESSAGE
            assert "IC-PMIC-338S-01" in res.returned_part_codes
            assert res.hallucinated_codes == []
    finally:
        quota_server.shutdown()
        quota_server.server_close()

    slow_server, slow_url = _start_mock_llm_server(mode="ok", delay_seconds=0.9)
    try:
        g_timeout = llm_spike.run_gemini_spike(
            ai_spike_session,
            context=context,
            symptom=symptom,
            api_key="test-gemini-key",
            timeout_seconds=0.3,
            base_url=slow_url,
        )
        assert g_timeout.is_fallback is True
        assert "timeout" in g_timeout.status
        assert g_timeout.latency_ms < 850.0
        assert len(g_timeout.returned_part_codes) >= 1
    finally:
        slow_server.shutdown()
        slow_server.server_close()


def test_rdl_04_us_001_tc_01_hallucination_detector() -> None:
    """TR-09: Phát hiện chính xác mã linh kiện bịa ngoài kết quả tool DB."""
    valid = {"BAT-IP14P-01", "IC-PMIC-338S-01"}
    clean_text = "Kiểm tra BM-02, thay pin BAT-IP14P-01 hoặc IC-PMIC-338S-01 qua cổng USB-C."
    assert llm_spike.detect_hallucinated_part_codes(clean_text, valid) == []

    hallucinated_text = "Đề xuất thay IC-PMIC-338S-01 hoặc mã tự đoán FAKE-IC-999."
    assert llm_spike.detect_hallucinated_part_codes(hallucinated_text, valid) == ["FAKE-IC-999"]


def test_rdl_04_us_001_tc_02_api_key_security_isolation() -> None:
    """RDL-04-US-001-TC-02: Android không chứa API Key LLM; chỉ backend/.env giữ cấu hình."""
    android_dir = ROOT_DIR / "android-app"
    assert android_dir.is_dir()

    forbidden_patterns = (
        re.compile(r"OPENAI_API_KEY|GEMINI_API_KEY", re.IGNORECASE),
        re.compile(r"api\.openai\.com|generativelanguage\.googleapis\.com", re.IGNORECASE),
        re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),
        re.compile(r"\bAIza[0-9A-Za-z_-]{20,}\b"),
    )

    scanned_files = 0
    for ext in ("*.kt", "*.kts", "*.xml", "*.properties", "*.java"):
        for file_path in android_dir.rglob(ext):
            if "\\build\\" in str(file_path) or "/build/" in str(file_path):
                continue
            if "\\.gradle\\" in str(file_path) or "/.gradle/" in str(file_path):
                continue
            scanned_files += 1
            content = file_path.read_text(encoding="utf-8", errors="ignore")
            for pattern in forbidden_patterns:
                assert not pattern.search(content), (
                    f"Phát hiện rò rỉ khóa/endpoint AI tại {file_path}"
                )

    assert scanned_files >= 5
    assert 0.0 < settings.LLM_TIMEOUT_SECONDS <= 5.0
    gitignore = (ROOT_DIR / ".gitignore").read_text(encoding="utf-8")
    assert ".env" in gitignore
