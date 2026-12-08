from __future__ import annotations

import json
import re
import threading
import time
from collections.abc import Generator
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from uuid import uuid4

import pytest
from alembic.config import Config
from pydantic import ValidationError
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.core.config import BACKEND_DIR, Settings, settings
from app.core.exceptions import NotFoundError
from app.db.seed import seed_base_data
from app.db.seed_inventory import seed_early_inventory_data
from app.models import (
    Customer,
    CustomerType,
    Device,
    DeviceStatus,
    InspectionDetail,
    InspectionRecord,
    InspectionResultStatus,
    OverallGrade,
    User,
)
from app.repositories.criteria_repository import CriteriaRepository
from app.schemas.ai import (
    DeviceDiagnosticContext,
    FailedCriterionContextItem,
    FailedCriterionInput,
    LLMMessage,
    LLMToolResult,
    LLMToolSpec,
)
from app.services.ai_context_service import (
    MAX_SYSTEM_PROMPT_WORDS,
    AIContextService,
    SystemPromptBuilder,
    count_words,
)
from app.services.llm_client import (
    GeminiKeepAliveLLMClient,
    LLMMissingApiKeyError,
    LLMTimeoutError,
    LLMUpstreamError,
    MonotonicDeadline,
    OpenAILLMClient,
    create_llm_client,
)

ROOT_DIR = BACKEND_DIR.parent

_SAMPLE_SEARCH_TOOL = LLMToolSpec(
    name="search_compatible_spare_parts",
    description="Truy vấn danh sách linh kiện tương thích trong kho kèm tồn kho và đơn giá.",
    parameters={
        "type": "object",
        "properties": {
            "model_id": {"type": "string"},
            "category": {
                "type": "string",
                "enum": ["PIN", "MAN_HINH", "CAMERA", "IC_BO_MACH", "CONG_SAC", "AM_THANH"],
            },
            "keyword": {"type": "string"},
        },
        "required": ["model_id"],
    },
)


@pytest.fixture
def ai_phase1_session() -> Generator[Session]:
    """Tạo DB PostgreSQL tạm đã migrate và seed BE-010 + BE-017 cho kiểm thử Phase 1 AI."""
    base_url = make_url(settings.DATABASE_URL)
    admin_url = base_url.set(database="postgres")
    temp_db_name = f"test_ai004_006_{uuid4().hex[:10]}"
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


def _create_sample_device(
    session: Session,
    *,
    model_id: str = "mdl-apple-ip14pro-256",
) -> tuple[Device, Customer, User]:
    salesperson = session.query(User).filter(User.username == "salesperson").one()
    technician = session.query(User).filter(User.username == "technician").one()

    seller = Customer(
        customer_id=str(uuid4()),
        full_name="Nguyễn Văn Bí Mật",
        phone_number="0987654321",
        cccd_number="019200012345",
        address="Số 99 Đường Bảo Mật, Thái Nguyên",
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
        imei_1="358912345678901",
        color="Deep Purple",
        status=DeviceStatus.INSPECTING.value,
    )
    session.add(device)
    session.commit()
    return device, seller, technician


def _start_mock_llm_server(
    mode: str = "ok",
    *,
    delay_seconds: float = 0.0,
) -> tuple[ThreadingHTTPServer, str, list[dict[str, Any]]]:
    """Khởi chạy HTTP server nội bộ mô phỏng Gemini/OpenAI keep-alive, 429, 503 và Timeout."""
    captured_requests: list[dict[str, Any]] = []

    class _MockHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def do_POST(self) -> None:  # noqa: N802
            content_length = int(self.headers.get("Content-Length", "0"))
            raw_body = self.rfile.read(content_length).decode("utf-8") if content_length else "{}"
            payload = json.loads(raw_body)
            captured_requests.append(
                {
                    "path": self.path,
                    "headers": {k.lower(): v for k, v in self.headers.items()},
                    "payload": payload,
                }
            )

            if delay_seconds > 0:
                time.sleep(delay_seconds)

            if mode == "quota_429":
                self._send_json(429, {"error": {"message": "Rate limit exceeded", "code": 429}})
                return

            if mode == "error_503":
                self._send_json(503, {"error": {"message": "High demand", "code": 503}})
                return

            if "/chat/completions" in self.path:
                messages = payload.get("messages", [])
                has_tool_result = any(m.get("role") == "tool" for m in messages)
                if not has_tool_result:
                    self._send_json(
                        200,
                        {
                            "id": "chatcmpl-ai004-1",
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
                                                            "model_id": "mdl-apple-ip14pro-256",
                                                            "category": "PIN",
                                                        }
                                                    ),
                                                },
                                            }
                                        ],
                                    },
                                }
                            ],
                            "usage": {
                                "prompt_tokens": 165,
                                "completion_tokens": 22,
                                "total_tokens": 187,
                            },
                        },
                    )
                    return

                self._send_json(
                    200,
                    {
                        "id": "chatcmpl-ai004-2",
                        "object": "chat.completions",
                        "choices": [
                            {
                                "index": 0,
                                "finish_reason": "stop",
                                "message": {
                                    "role": "assistant",
                                    "content": (
                                        "Đo áp đường VBAT và dòng chờ kẹp nguồn. "
                                        "Kho hiện có mã BAT-IP14P-01 (1.250.000đ, còn 12 chiếc)."
                                    ),
                                },
                            }
                        ],
                        "usage": {
                            "prompt_tokens": 230,
                            "completion_tokens": 36,
                            "total_tokens": 266,
                        },
                    },
                )
                return

            # Gemini :generateContent
            contents = payload.get("contents", [])
            has_fn_response = any(
                "functionResponse" in part
                for item in contents
                for part in item.get("parts", [])
                if isinstance(part, dict)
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
                                            "thoughtSignature": "sig-turn-1-preserved",
                                            "functionCall": {
                                                "name": "search_compatible_spare_parts",
                                                "args": {
                                                    "model_id": "mdl-apple-ip14pro-256",
                                                    "category": "PIN",
                                                },
                                            },
                                        }
                                    ],
                                }
                            }
                        ],
                        "usageMetadata": {
                            "promptTokenCount": 180,
                            "candidatesTokenCount": 25,
                            "totalTokenCount": 205,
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
                                            "Kiểm tra áp PP_VDD_MAIN và đo tổng trở chân pin. "
                                            "Đề xuất thay BAT-IP14P-01 (1.250.000đ, còn 12 chiếc)."
                                        )
                                    }
                                ],
                            }
                        }
                    ],
                    "usageMetadata": {
                        "promptTokenCount": 240,
                        "candidatesTokenCount": 38,
                        "totalTokenCount": 278,
                    },
                },
            )

        def _send_json(self, status_code: int, data: dict[str, Any]) -> None:
            raw = json.dumps(data).encode("utf-8")
            self.send_response(status_code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Connection", "keep-alive")
            self.end_headers()
            self.wfile.write(raw)

    server = ThreadingHTTPServer(("127.0.0.1", 0), _MockHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address
    return server, f"http://{host}:{port}", captured_requests


def test_ai_004_settings_defaults_model_resolution_and_timeout_guard() -> None:
    """AI-004: Mặc định Gemini Flash-Lite, resolve model đúng provider & chặn timeout > 5s."""
    default_cfg = Settings(_env_file=None)
    assert default_cfg.LLM_PROVIDER == "gemini"
    assert default_cfg.GEMINI_MODEL == "gemini-3.5-flash-lite"
    assert default_cfg.OPENAI_MODEL == "gpt-4o-mini"
    assert default_cfg.LLM_TIMEOUT_SECONDS == 5.0
    assert default_cfg.LLM_MAX_OUTPUT_TOKENS == 260
    assert default_cfg.active_llm_model == "gemini-3.5-flash-lite"

    # Không bao giờ truyền nhầm gpt-4o-mini sang Gemini hoặc gemini-* sang OpenAI
    legacy_openai_cfg = Settings(_env_file=None, LLM_PROVIDER="openai", LLM_MODEL="gpt-4o-mini")
    assert legacy_openai_cfg.resolve_llm_model("openai") == "gpt-4o-mini"
    assert legacy_openai_cfg.resolve_llm_model("gemini") == "gemini-3.5-flash-lite"

    custom_gemini_cfg = Settings(
        _env_file=None,
        LLM_PROVIDER="gemini",
        LLM_MODEL="gemini-3.1-flash-lite",
        GEMINI_API_KEY="test-g-key",
        OPENAI_API_KEY="test-o-key",
    )
    assert custom_gemini_cfg.resolve_llm_model("gemini") == "gemini-3.1-flash-lite"
    assert custom_gemini_cfg.resolve_llm_model("openai") == "gpt-4o-mini"

    gemini_client = create_llm_client(custom_gemini_cfg, provider="gemini")
    openai_client = create_llm_client(custom_gemini_cfg, provider="openai")
    assert isinstance(gemini_client, GeminiKeepAliveLLMClient)
    assert isinstance(openai_client, OpenAILLMClient)
    assert gemini_client.model == "gemini-3.1-flash-lite"
    assert openai_client.model == "gpt-4o-mini"
    gemini_client.close()
    openai_client.close()

    with pytest.raises(ValidationError):
        Settings(_env_file=None, LLM_TIMEOUT_SECONDS=5.1)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, LLM_TIMEOUT_SECONDS=0.0)
    with pytest.raises(ValueError, match="timeout_seconds"):
        create_llm_client(default_cfg, provider="gemini", timeout_seconds=5.5)


def test_ai_005_load_device_context_from_db_and_merge_inline_checklist(
    ai_phase1_session: Session,
) -> None:
    """AI-005: Nạp DeviceModel + hợp nhất lỗi BM-02 (DB & checklist) sạch 0 PII."""
    device, seller, technician = _create_sample_device(ai_phase1_session)

    # 1. Thiết bị chưa có phiếu kiểm định và không truyền inline
    ctx_none = AIContextService.load_device_context(
        ai_phase1_session,
        device_id=device.device_id,
    )
    assert ctx_none.device_id == device.device_id
    assert ctx_none.model_id == "mdl-apple-ip14pro-256"
    assert ctx_none.full_model_name == "Apple iPhone 14 Pro 256GB"
    assert ctx_none.failed_criteria == []
    assert ctx_none.context_source == "none"
    serialized_none = json.dumps(ctx_none.model_dump(), ensure_ascii=False)
    for pii_value in (seller.full_name, seller.phone_number, seller.cccd_number, seller.address):
        assert pii_value not in serialized_none

    # 2. Chỉ gửi hạng mục lỗi đang chấm dở trên Android (bỏ qua mã lạ không có trong BM-02)
    ctx_inline = AIContextService.load_device_context(
        ai_phase1_session,
        device_id=device.device_id,
        inline_failed_criteria=[
            FailedCriterionInput(
                criteria_id="ck10",
                result_status="DEGRADED",
                note="Cổng sạc chập chờn",
            ),
            FailedCriterionInput(
                criteria_id="CK08",
                result_status="FAIL_REPLACE",
                note="Pin chai 71%",
            ),
            FailedCriterionInput(criteria_id="CK99", result_status="FAIL_REPLACE"),
        ],
    )
    assert ctx_inline.context_source == "inline_checklist"
    assert [item.criteria_id for item in ctx_inline.failed_criteria] == ["CK08", "CK10"]
    assert ctx_inline.failed_criteria[0].result_status == "FAIL_REPLACE"
    assert ctx_inline.failed_criteria[0].note == "Pin chai 71%"
    assert ctx_inline.failed_criteria[1].result_status == "DEGRADED"

    # 3. Lưu phiếu kiểm định gần nhất trong DB (có PASS, DEGRADED, FAIL_REPLACE)
    record = InspectionRecord(
        record_id=str(uuid4()),
        device_id=device.device_id,
        technician_id=technician.user_id,
        overall_score=80,
        overall_grade=OverallGrade.B.value,
        total_replacement_cost=Decimal("1250000.00"),
    )
    ai_phase1_session.add(record)
    ai_phase1_session.flush()
    ai_phase1_session.add_all(
        [
            InspectionDetail(
                detail_id=str(uuid4()),
                record_id=record.record_id,
                criteria_id="CK01",
                result_status=InspectionResultStatus.PASS.value,
                deducted_points=0,
            ),
            InspectionDetail(
                detail_id=str(uuid4()),
                record_id=record.record_id,
                criteria_id="CK04",
                result_status=InspectionResultStatus.DEGRADED.value,
                deducted_points=5,
                note="Ám nhẹ cạnh màn hình",
            ),
            InspectionDetail(
                detail_id=str(uuid4()),
                record_id=record.record_id,
                criteria_id="CK08",
                result_status=InspectionResultStatus.DEGRADED.value,
                deducted_points=6,
                note="Pin cũ",
            ),
        ]
    )
    ai_phase1_session.commit()

    ctx_db = AIContextService.load_device_context(
        ai_phase1_session,
        device_id=device.device_id,
    )
    assert ctx_db.context_source == "latest_inspection"
    assert [item.criteria_id for item in ctx_db.failed_criteria] == ["CK04", "CK08"]

    # 4. Hợp nhất DB + inline (inline ghi đè CK08 và bổ sung CK10, giữ thứ tự display_order)
    ctx_merged = AIContextService.load_device_context(
        ai_phase1_session,
        device_id=device.device_id,
        inline_failed_criteria=[
            FailedCriterionInput(
                criteria_id="CK08",
                result_status="FAIL_REPLACE",
                note="Pin phồng nặng",
            ),
            FailedCriterionInput(criteria_id="CK10", result_status="FAIL_REPLACE"),
        ],
    )
    assert ctx_merged.context_source == "merged"
    assert [item.criteria_id for item in ctx_merged.failed_criteria] == ["CK04", "CK08", "CK10"]
    assert ctx_merged.failed_criteria[1].result_status == "FAIL_REPLACE"
    assert ctx_merged.failed_criteria[1].note == "Pin phồng nặng"

    # 5. Thiết bị không tồn tại -> NotFoundError (404)
    with pytest.raises(NotFoundError):
        AIContextService.load_device_context(ai_phase1_session, device_id="non-existent-device-id")


def test_rdl_04_us_001_tc_01_system_prompt_constraints_and_25_criteria_boundary(
    ai_phase1_session: Session,
) -> None:
    """RDL-04-US-001-TC-01 & AI-006: System Prompt đúng chuẩn chống suy diễn và luôn <= 250 từ."""
    device, seller, _ = _create_sample_device(ai_phase1_session)

    # Kịch bản tiêu chuẩn 2 hạng mục lỗi (CK08, CK10)
    ctx_two = AIContextService.load_device_context(
        ai_phase1_session,
        device_id=device.device_id,
        inline_failed_criteria=[
            FailedCriterionInput(criteria_id="CK08", result_status="FAIL_REPLACE"),
            FailedCriterionInput(criteria_id="CK10", result_status="DEGRADED"),
        ],
    )
    prompt_two = SystemPromptBuilder.build(ctx_two)
    assert count_words(prompt_two) <= MAX_SYSTEM_PROMPT_WORDS
    assert "mdl-apple-ip14pro-256" in prompt_two
    assert "Apple iPhone 14 Pro 256GB" in prompt_two
    assert "CK08" in prompt_two and "CK10" in prompt_two
    assert "search_compatible_spare_parts" in prompt_two
    assert "part_code" in prompt_two
    assert "stock_quantity = 0" in prompt_two
    assert "HẾT HÀNG" in prompt_two
    assert "250 từ" in prompt_two
    assert seller.full_name not in prompt_two
    assert seller.cccd_number not in prompt_two

    # Kịch bản biên: tất cả 25/25 tiêu chí BM-02 đều lỗi + tên dòng máy cực dài
    all_criteria = CriteriaRepository.list_criteria(ai_phase1_session)
    assert len(all_criteria) == 25
    extreme_ctx = DeviceDiagnosticContext(
        device_id=device.device_id,
        receipt_code=device.receipt_code,
        device_status=device.status,
        model_id=ctx_two.model_id,
        device_type=ctx_two.device_type,
        brand=ctx_two.brand,
        model_name=ctx_two.model_name,
        storage_capacity=ctx_two.storage_capacity,
        full_model_name=(
            "Apple iPhone 15 Pro Max Titanium Ultra Limited Edition Special Testing "
            "Extended Model Name 1TB International Dual SIM"
        ),
        failed_criteria=[
            FailedCriterionContextItem(
                criteria_id=c.criteria_id,
                criteria_name=c.criteria_name,
                group_name=c.group_name,
                result_status="FAIL_REPLACE",
                is_critical=c.is_critical,
            )
            for c in all_criteria
        ],
        context_source="inline_checklist",
    )
    prompt_extreme = SystemPromptBuilder.build(extreme_ctx)
    assert count_words(prompt_extreme) <= MAX_SYSTEM_PROMPT_WORDS
    assert "search_compatible_spare_parts" in prompt_extreme
    assert "stock_quantity = 0" in prompt_extreme
    assert "CK01" in prompt_extreme


def test_rdl_04_us_001_tc_01_gemini_keep_alive_two_turn_and_thinking_config(
    ai_phase1_session: Session,
) -> None:
    """RDL-04-US-001-TC-01: GeminiKeepAliveLLMClient 2 lượt ANY->NONE, thinkingLevel=minimal."""
    device, _, _ = _create_sample_device(ai_phase1_session)
    ctx = AIContextService.load_device_context(
        ai_phase1_session,
        device_id=device.device_id,
        inline_failed_criteria=[
            FailedCriterionInput(criteria_id="CK08", result_status="FAIL_REPLACE")
        ],
    )
    system_prompt = SystemPromptBuilder.build(ctx)

    server, base_url, captured = _start_mock_llm_server(mode="ok")
    try:
        with GeminiKeepAliveLLMClient(
            api_key="test-gemini-secret-key",
            model="gemini-3.5-flash-lite",
            timeout_seconds=5.0,
            max_output_tokens=260,
            base_url=base_url,
        ) as client:
            deadline = client.start_deadline()
            messages: list[LLMMessage] = [
                LLMMessage(role="user", text="Máy nóng và ăn dòng chờ 0.12A khi kẹp nguồn.")
            ]

            turn1 = client.generate_turn(
                system_prompt=system_prompt,
                messages=messages,
                tools=[_SAMPLE_SEARCH_TOOL],
                tool_mode="any",
                deadline=deadline,
            )
            assert turn1.provider == "gemini"
            assert turn1.has_tool_calls is True
            assert len(turn1.tool_calls) == 1
            assert turn1.tool_calls[0].name == "search_compatible_spare_parts"
            assert turn1.tool_calls[0].arguments["category"] == "PIN"
            assert turn1.raw_model_content is not None
            assert turn1.usage.total_tokens == 205

            messages.append(
                LLMMessage(
                    role="assistant",
                    tool_calls=turn1.tool_calls,
                    raw_content=turn1.raw_model_content,
                )
            )
            messages.append(
                LLMMessage(
                    role="tool",
                    tool_results=[
                        LLMToolResult(
                            call_id=turn1.tool_calls[0].call_id,
                            name=turn1.tool_calls[0].name,
                            content={
                                "items": [
                                    {
                                        "part_code": "BAT-IP14P-01",
                                        "stock_quantity": 12,
                                        "unit_price": 1250000,
                                    }
                                ],
                                "total": 1,
                            },
                        )
                    ],
                )
            )

            turn2 = client.generate_turn(
                system_prompt=system_prompt,
                messages=messages,
                tools=[_SAMPLE_SEARCH_TOOL],
                tool_mode="none",
                deadline=deadline,
            )
            assert turn2.has_tool_calls is False
            assert "BAT-IP14P-01" in turn2.text
            assert count_words(turn2.text) <= 250
            assert turn2.usage.total_tokens == 278

        assert len(captured) == 2
        req1, req2 = captured
        assert "test-gemini-secret-key" not in req1["path"]
        assert req1["headers"]["x-goog-api-key"] == "test-gemini-secret-key"
        assert req1["headers"]["connection"].lower() == "keep-alive"
        assert req1["payload"]["generationConfig"]["thinkingConfig"] == {
            "thinkingLevel": "minimal"
        }
        assert req1["payload"]["generationConfig"]["maxOutputTokens"] == 260
        assert req1["payload"]["toolConfig"]["functionCallingConfig"]["mode"] == "ANY"

        assert req2["payload"]["toolConfig"]["functionCallingConfig"]["mode"] == "NONE"
        # Bảo toàn thoughtSignature từ lượt 1 cho dòng Gemini 3.x
        assert (
            req2["payload"]["contents"][1]["parts"][0]["thoughtSignature"]
            == "sig-turn-1-preserved"
        )
    finally:
        server.shutdown()
        server.server_close()


def test_rdl_04_us_001_tc_01_openai_two_turn_and_error_mapping() -> None:
    """AI-004: OpenAILLMClient hỗ trợ 2 lượt Function Calling, map 429/503 và chặn thiếu API key."""
    with OpenAILLMClient(api_key="", model="gpt-4o-mini") as no_key_client:
        with pytest.raises(LLMMissingApiKeyError) as exc_info:
            no_key_client.generate_turn(
                system_prompt="System prompt",
                messages=[LLMMessage(role="user", text="Lỗi pin")],
            )
        assert exc_info.value.reason_code == "missing_api_key"

    with GeminiKeepAliveLLMClient(api_key="", model="gemini-3.5-flash-lite") as no_g_client:
        with pytest.raises(LLMMissingApiKeyError):
            no_g_client.generate_turn(
                system_prompt="System prompt",
                messages=[LLMMessage(role="user", text="Lỗi pin")],
            )

    ok_server, ok_url, captured = _start_mock_llm_server(mode="ok")
    try:
        with OpenAILLMClient(
            api_key="test-openai-key",
            model="gpt-4o-mini",
            timeout_seconds=5.0,
            max_output_tokens=260,
            base_url=f"{ok_url}/v1",
        ) as client:
            deadline = client.start_deadline()
            messages: list[LLMMessage] = [LLMMessage(role="user", text="Pin tụt nhanh")]

            t1 = client.generate_turn(
                system_prompt="System prompt",
                messages=messages,
                tools=[_SAMPLE_SEARCH_TOOL],
                tool_mode="any",
                deadline=deadline,
            )
            assert t1.has_tool_calls is True
            assert t1.tool_calls[0].call_id == "call_parts_1"

            messages.append(LLMMessage(role="assistant", tool_calls=t1.tool_calls))
            messages.append(
                LLMMessage(
                    role="tool",
                    tool_results=[
                        LLMToolResult(
                            call_id="call_parts_1",
                            name="search_compatible_spare_parts",
                            content={"items": [{"part_code": "BAT-IP14P-01"}], "total": 1},
                        )
                    ],
                )
            )
            t2 = client.generate_turn(
                system_prompt="System prompt",
                messages=messages,
                tools=[_SAMPLE_SEARCH_TOOL],
                tool_mode="none",
                deadline=deadline,
            )
            assert t2.has_tool_calls is False
            assert "BAT-IP14P-01" in t2.text

        assert captured[0]["payload"]["tool_choice"] == {
            "type": "function",
            "function": {"name": "search_compatible_spare_parts"},
        }
        assert captured[1]["payload"]["tool_choice"] == "none"
    finally:
        ok_server.shutdown()
        ok_server.server_close()

    for mode, expected_code, expected_rate_limited in (
        ("quota_429", 429, True),
        ("error_503", 503, False),
    ):
        err_server, err_url, _ = _start_mock_llm_server(mode=mode)
        try:
            with OpenAILLMClient(
                api_key="test-openai-key",
                base_url=f"{err_url}/v1",
            ) as o_client:
                with pytest.raises(LLMUpstreamError) as o_exc:
                    o_client.generate_turn(
                        system_prompt="Prompt",
                        messages=[LLMMessage(role="user", text="Test")],
                    )
                assert o_exc.value.status_code == expected_code
                assert o_exc.value.is_rate_limited is expected_rate_limited

            with GeminiKeepAliveLLMClient(
                api_key="test-gemini-key",
                base_url=err_url,
            ) as g_client:
                with pytest.raises(LLMUpstreamError) as g_exc:
                    g_client.generate_turn(
                        system_prompt="Prompt",
                        messages=[LLMMessage(role="user", text="Test")],
                    )
                assert g_exc.value.status_code == expected_code
                assert g_exc.value.is_rate_limited is expected_rate_limited
        finally:
            err_server.shutdown()
            err_server.server_close()


def test_ai_004_hard_timeout_enforcement_monotonic_deadline() -> None:
    """AI-004 & NFR-07: Cả Gemini và OpenAI ngắt đúng hạn bằng MonotonicDeadline không treo."""
    slow_server, slow_url, _ = _start_mock_llm_server(mode="ok", delay_seconds=0.8)
    try:
        with GeminiKeepAliveLLMClient(
            api_key="test-gemini-key",
            timeout_seconds=0.25,
            base_url=slow_url,
        ) as g_client:
            started = time.monotonic()
            with pytest.raises(LLMTimeoutError) as g_exc:
                g_client.generate_turn(
                    system_prompt="Prompt",
                    messages=[LLMMessage(role="user", text="Test timeout")],
                )
            elapsed = time.monotonic() - started
            assert g_exc.value.reason_code == "timeout_fallback"
            assert elapsed < 0.75

        with OpenAILLMClient(
            api_key="test-openai-key",
            timeout_seconds=0.25,
            base_url=f"{slow_url}/v1",
        ) as o_client:
            started = time.monotonic()
            with pytest.raises(LLMTimeoutError) as o_exc:
                o_client.generate_turn(
                    system_prompt="Prompt",
                    messages=[LLMMessage(role="user", text="Test timeout")],
                )
            elapsed = time.monotonic() - started
            assert o_exc.value.reason_code == "timeout_fallback"
            assert elapsed < 0.75
    finally:
        slow_server.shutdown()
        slow_server.server_close()

    # Ngân sách hết trước khi gửi lượt tiếp theo -> cắt ngay không mở socket
    expired = MonotonicDeadline(0.06)
    time.sleep(0.08)
    with pytest.raises(LLMTimeoutError):
        expired.require_remaining("gemini")


def test_rdl_04_us_001_tc_02_api_key_security_and_android_isolation() -> None:
    """RDL-04-US-001-TC-02: Tuyệt đối không lộ API Key LLM trên Android; khóa chỉ ở backend/.env."""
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
            normalized_path = str(file_path).replace("\\", "/")
            if "/build/" in normalized_path or "/.gradle/" in normalized_path:
                continue
            scanned_files += 1
            content = file_path.read_text(encoding="utf-8", errors="ignore")
            for pattern in forbidden_patterns:
                assert not pattern.search(content), (
                    f"Phát hiện rò rỉ khóa hoặc endpoint LLM trực tiếp tại {file_path}"
                )

    assert scanned_files >= 10
    assert 0.0 < settings.LLM_TIMEOUT_SECONDS <= 5.0

    env_example = (BACKEND_DIR / ".env.example").read_text(encoding="utf-8")
    assert "LLM_PROVIDER=gemini" in env_example
    assert "GEMINI_MODEL=gemini-3.5-flash-lite" in env_example
    assert "OPENAI_MODEL=gpt-4o-mini" in env_example
    assert "LLM_TIMEOUT_SECONDS=5.0" in env_example
    assert not re.search(r"GEMINI_API_KEY=\S+", env_example)
    assert not re.search(r"OPENAI_API_KEY=\S+", env_example)

    gitignore = (ROOT_DIR / ".gitignore").read_text(encoding="utf-8")
    assert ".env" in gitignore
