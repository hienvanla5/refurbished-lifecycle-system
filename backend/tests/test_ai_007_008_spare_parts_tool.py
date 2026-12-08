from __future__ import annotations

import json
import threading
from collections.abc import Generator
from decimal import Decimal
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
from app.models import (
    Customer,
    CustomerType,
    Device,
    DeviceStatus,
    PartCompatibility,
    SparePart,
    User,
)
from app.repositories.part_repository import PartRepository
from app.schemas.ai import (
    AI_PART_CATEGORIES,
    FailedCriterionInput,
    LLMMessage,
    LLMToolCall,
)
from app.services.ai_context_service import AIContextService, SystemPromptBuilder
from app.services.ai_tools import (
    SEARCH_COMPATIBLE_SPARE_PARTS_TOOL,
    SEARCH_COMPATIBLE_SPARE_PARTS_TOOL_NAME,
    SparePartsToolExecutor,
    extract_mentioned_part_codes,
    find_unverified_part_codes,
    get_ai_tool_specs,
    get_gemini_tool_declarations,
    get_openai_tool_schemas,
    normalize_ai_part_category,
    normalize_search_keyword,
)
from app.services.llm_client import GeminiKeepAliveLLMClient, MonotonicDeadline


@pytest.fixture
def ai_phase2_session() -> Generator[Session]:
    """Tạo PostgreSQL DB tạm đã migrate và seed BE-010 + BE-017 cho Phase 2 AI."""
    base_url = make_url(settings.DATABASE_URL)
    admin_url = base_url.set(database="postgres")
    temp_db_name = f"test_ai007_008_{uuid4().hex[:10]}"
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


def _create_device_for_model(session: Session, *, model_id: str) -> Device:
    salesperson = session.query(User).filter(User.username == "salesperson").one()
    seller = Customer(
        customer_id=str(uuid4()),
        full_name="Nguyễn Văn Bán Test",
        phone_number="0988777666",
        cccd_number="001202009999",
        address="Hà Nội",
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
        imei_1="358888111222333",
        serial_number="SN-PHASE2-TEST",
        color="Space Black",
        status=DeviceStatus.INSPECTING.value,
    )
    session.add(device)
    session.commit()
    return device


class _MockGeminiServer:
    """HTTP Server cục bộ mô phỏng Gemini Function Calling 2 lượt với Tool thật từ Phase 2."""

    def __init__(self, handler_cls: type[BaseHTTPRequestHandler]) -> None:
        self._server = ThreadingHTTPServer(("127.0.0.1", 0), handler_cls)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    @property
    def base_url(self) -> str:
        host, port = self._server.server_address
        return f"http://{host}:{port}"

    def __enter__(self) -> _MockGeminiServer:
        self._thread.start()
        return self

    def __exit__(self, *_args: object) -> None:
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=2.0)


def test_ai_007_tool_schema_matches_spec_for_openai_and_gemini() -> None:
    """AI-007: JSON Schema search_compatible_spare_parts khớp Bảng 3.9 trên cả OpenAI & Gemini."""
    expected_categories = [
        "PIN",
        "MAN_HINH",
        "CAMERA",
        "IC_BO_MACH",
        "CONG_SAC",
        "AM_THANH",
    ]
    assert list(AI_PART_CATEGORIES) == expected_categories
    assert SEARCH_COMPATIBLE_SPARE_PARTS_TOOL.name == SEARCH_COMPATIBLE_SPARE_PARTS_TOOL_NAME
    assert get_ai_tool_specs() == [SEARCH_COMPATIBLE_SPARE_PARTS_TOOL]

    openai_schemas = get_openai_tool_schemas()
    assert len(openai_schemas) == 1
    fn_schema = openai_schemas[0]
    assert fn_schema["type"] == "function"
    assert fn_schema["function"]["name"] == "search_compatible_spare_parts"
    params = fn_schema["function"]["parameters"]
    assert params["type"] == "object"
    assert params["required"] == ["model_id"]
    assert set(params["properties"].keys()) == {"model_id", "category", "keyword"}
    assert params["properties"]["category"]["enum"] == expected_categories

    gemini_decls = get_gemini_tool_declarations()
    assert len(gemini_decls) == 1
    assert gemini_decls[0]["name"] == "search_compatible_spare_parts"
    assert gemini_decls[0]["parameters"] == params
    # Đảm bảo serialize JSON sạch
    assert json.loads(json.dumps(openai_schemas)) == openai_schemas
    assert json.loads(json.dumps(gemini_decls)) == gemini_decls

    # Chuẩn hóa category & keyword
    assert normalize_ai_part_category("pin") == ("PIN", None)
    assert normalize_ai_part_category("ic-bo-mach") == ("IC_BO_MACH", None)
    assert normalize_ai_part_category("  man hinh ") == ("MAN_HINH", None)
    assert normalize_ai_part_category("   ") == (None, None)
    assert normalize_ai_part_category(None) == (None, None)
    assert normalize_ai_part_category("BATTERY") == (None, "BATTERY")

    assert normalize_search_keyword("  IC   PMIC  338S  ") == "IC PMIC 338S"
    assert normalize_search_keyword("   ") is None
    assert normalize_search_keyword(None) is None
    assert len(normalize_search_keyword("A" * 200) or "") == 100


def test_rdl_04_us_002_tc_01_search_compatible_pin_sorts_in_stock_first(
    ai_phase2_session: Session,
) -> None:
    """RDL-04-US-002-TC-01: Truy vấn Pin tương thích trả đúng dữ liệu thực, stock > 0 lên đầu."""
    model_id = "mdl-apple-ip14pro-256"

    # Chèn thêm 1 pin hết hàng có mã đứng TRƯỚC theo bảng chữ cái và 1 pin tồn cao hơn đứng SAU
    oos_part = SparePart(
        part_id="part-bat-ip14p-00-oos",
        part_code="BAT-IP14P-00-OOS",
        part_name="Pin iPhone 14 Pro OEM (Hết hàng kiểm thử)",
        category="PIN",
        unit_price=Decimal("950000.00"),
        stock_quantity=0,
        min_stock_threshold=3,
    )
    high_stock_part = SparePart(
        part_id="part-bat-ip14p-99-high",
        part_code="BAT-IP14P-99-HIGH",
        part_name="Pin iPhone 14 Pro Dung lượng chuẩn (Tồn cao)",
        category="PIN",
        unit_price=Decimal("1350000.00"),
        stock_quantity=20,
        min_stock_threshold=4,
    )
    ai_phase2_session.add_all([oos_part, high_stock_part])
    ai_phase2_session.flush()
    ai_phase2_session.add_all(
        [
            PartCompatibility(
                compatibility_id=str(uuid4()),
                part_id=oos_part.part_id,
                model_id=model_id,
                technical_note="Lô OEM tạm hết, chờ nhập kho tuần sau.",
            ),
            PartCompatibility(
                compatibility_id=str(uuid4()),
                part_id=high_stock_part.part_id,
                model_id=model_id,
                technical_note="Cell mới 100%, đo áp mở mạch >= 3.9V.",
            ),
        ]
    )
    ai_phase2_session.commit()

    # 1. Kiểm chứng trực tiếp Repository (AI-008)
    repo_rows = PartRepository.search_compatible_spare_parts(
        ai_phase2_session,
        model_id=model_id,
        category="PIN",
    )
    repo_codes = [part.part_code for part, _note in repo_rows]
    assert repo_codes == ["BAT-IP14P-99-HIGH", "BAT-IP14P-01", "BAT-IP14P-00-OOS"]
    assert "BAT-S23U-01" not in repo_codes

    # 2. Kiểm chứng qua SparePartsToolExecutor & payload JSON Bảng 3.9
    output = SparePartsToolExecutor.execute_search_compatible_spare_parts(
        ai_phase2_session,
        raw_arguments={"model_id": model_id, "category": "PIN"},
    )
    assert output.model_id == model_id
    assert output.applied_category == "PIN"
    assert output.total == 3
    assert output.in_stock_count == 2
    assert output.out_of_stock_count == 1
    assert [p.part_code for p in output.parts] == [
        "BAT-IP14P-99-HIGH",
        "BAT-IP14P-01",
        "BAT-IP14P-00-OOS",
    ]
    assert output.parts[0].stock_quantity == 20
    assert output.parts[0].out_of_stock_warning is False
    assert output.parts[1].stock_quantity == 12
    assert output.parts[1].out_of_stock_warning is False
    assert output.parts[2].stock_quantity == 0
    assert output.parts[2].out_of_stock_warning is True

    # Payload gửi lại LLM phải có đủ 7 trường chuẩn Bảng 3.9 và JSON-serializable
    llm_payload = output.to_llm_payload()
    serialized = json.dumps(llm_payload, ensure_ascii=False)
    decoded = json.loads(serialized)
    assert decoded["total"] == 3
    assert decoded["in_stock_count"] == 2
    assert decoded["out_of_stock_count"] == 1
    required_item_keys = {
        "part_id",
        "part_code",
        "part_name",
        "category",
        "stock_quantity",
        "unit_price",
        "technical_note",
    }
    for item in decoded["parts"]:
        assert required_item_keys.issubset(item.keys())
    assert decoded["parts"][1]["part_code"] == "BAT-IP14P-01"
    assert decoded["parts"][1]["unit_price"] == 1250000.0
    assert "BMS" in decoded["parts"][1]["technical_note"]

    # 3. Xác minh chỉ mục idx_part_compat_model tồn tại và có thể dùng bởi PostgreSQL planner
    index_exists = ai_phase2_session.execute(
        text(
            "SELECT 1 FROM pg_indexes "
            "WHERE tablename = 'part_compatibilities' AND indexname = 'idx_part_compat_model'"
        )
    ).scalar()
    assert index_exists == 1

    ai_phase2_session.execute(text("SET LOCAL enable_seqscan = off"))
    plan_lines = ai_phase2_session.execute(
        text(
            "EXPLAIN "
            "SELECT sp.part_id, sp.part_code, pc.technical_note "
            "FROM spare_parts sp "
            "JOIN part_compatibilities pc ON pc.part_id = sp.part_id "
            "WHERE pc.model_id = :mid AND sp.category = 'PIN' "
            "ORDER BY CASE WHEN sp.stock_quantity > 0 THEN 1 ELSE 0 END DESC, "
            "sp.stock_quantity DESC, sp.part_code ASC"
        ),
        {"mid": model_id},
    ).scalars().all()
    plan_text = "\n".join(plan_lines)
    assert "idx_part_compat_model" in plan_text


def test_rdl_04_us_002_tc_02_out_of_stock_warning_and_anti_hallucination(
    ai_phase2_session: Session,
) -> None:
    """RDL-04-US-002-TC-02: Cảnh báo rõ stock_quantity=0 và chống suy diễn mã part_code giả."""
    # Ca 1: Màn hình iPhone 15 Pro Max hết hàng trong seed BE-017 (stock_quantity = 0)
    screen_output = SparePartsToolExecutor.execute_search_compatible_spare_parts(
        ai_phase2_session,
        raw_arguments={"model_id": "mdl-apple-ip15pm-256", "category": "MAN_HINH"},
    )
    assert screen_output.total == 1
    assert screen_output.in_stock_count == 0
    assert screen_output.out_of_stock_count == 1
    screen_part = screen_output.parts[0]
    assert screen_part.part_code == "SCR-IP15PM-01"
    assert screen_part.stock_quantity == 0
    assert screen_part.out_of_stock_warning is True
    assert screen_part.is_low_stock is True

    screen_payload = screen_output.to_llm_payload()
    assert screen_payload["parts"][0]["out_of_stock_warning"] is True
    assert "HẾT HÀNG" in (screen_payload["parts"][0]["stock_warning"] or "")
    assert "HẾT HÀNG" in (screen_payload["notice"] or "")

    # Ca 2: IC nguồn Qualcomm PM8550 trên Galaxy S23 Ultra (stock_quantity = 0)
    ic_output = SparePartsToolExecutor.execute_search_compatible_spare_parts(
        ai_phase2_session,
        raw_arguments={
            "model_id": "mdl-samsung-s23u-256",
            "category": "IC_BO_MACH",
            "keyword": "PM8550",
        },
    )
    assert ic_output.total == 1
    assert ic_output.parts[0].part_code == "IC-PMIC-PM8550-01"
    assert ic_output.parts[0].out_of_stock_warning is True

    # Ca 3: Không có linh kiện phù hợp trong kho -> trả mảng rỗng, notice cấm bịa part_code
    empty_output = SparePartsToolExecutor.execute_search_compatible_spare_parts(
        ai_phase2_session,
        raw_arguments={
            "model_id": "mdl-apple-ip14pro-256",
            "keyword": "IC-KHONG-TON-TAI-999",
        },
    )
    assert empty_output.total == 0
    assert empty_output.parts == []
    empty_payload = empty_output.to_llm_payload()
    assert empty_payload["parts"] == []
    assert "không tự bịa" in (empty_payload["notice"] or "").lower()

    # Ca 4: Bộ phát hiện mã part_code ngoài CSDL (anti-hallucination) không bắt nhầm BM-02 / Wi-Fi
    clean_answer = (
        "Theo hạng mục BM-02 trên máy Wi-Fi dùng cổng USB-C, màn hình mã SCR-IP15PM-01 "
        "hiện HẾT HÀNG (stock_quantity = 0), cần báo quản lý nhập bổ sung."
    )
    assert extract_mentioned_part_codes(clean_answer) == ["SCR-IP15PM-01"]
    assert find_unverified_part_codes(clean_answer, screen_output.parts) == []

    hallucinated_answer = (
        "Đề xuất thay SCR-IP15PM-01 hoặc mã thay thế SCR-IP15PM-99 và IC-FAKE-01 ngoài kho."
    )
    assert find_unverified_part_codes(hallucinated_answer, screen_output.parts) == [
        "SCR-IP15PM-99",
        "IC-FAKE-01",
    ]


def test_ai_007_008_locked_model_id_guards_against_cross_model_injection(
    ai_phase2_session: Session,
) -> None:
    """AI-007: Khóa chặt model_id theo thiết bị hiện tại, chặn LLM truy vấn nhầm dòng máy khác."""
    tool_call = LLMToolCall(
        call_id="call_cross_model_1",
        name=SEARCH_COMPATIBLE_SPARE_PARTS_TOOL_NAME,
        arguments={
            "model_id": "mdl-samsung-s23u-256",
            "category": "PIN",
        },
    )
    tool_result, parts = SparePartsToolExecutor.dispatch_tool_call(
        ai_phase2_session,
        tool_call=tool_call,
        locked_model_id="mdl-apple-ip14pro-256",
    )
    assert tool_result.content["model_id"] == "mdl-apple-ip14pro-256"
    assert [p.part_code for p in parts] == ["BAT-IP14P-01"]
    assert all(p.part_code != "BAT-S23U-01" for p in parts)

    direct_output = SparePartsToolExecutor.execute_search_compatible_spare_parts(
        ai_phase2_session,
        raw_arguments={"model_id": "mdl-samsung-s23u-256", "category": "PIN"},
        locked_model_id="mdl-apple-ip14pro-256",
    )
    assert direct_output.model_id == "mdl-apple-ip14pro-256"
    assert direct_output.model_id_overridden is True

    # Thiếu cả locked_model_id lẫn arguments.model_id -> ValueError rõ ràng
    with pytest.raises(ValueError, match="model_id"):
        SparePartsToolExecutor.execute_search_compatible_spare_parts(
            ai_phase2_session,
            raw_arguments={"category": "PIN"},
            locked_model_id=None,
        )

    # Tool không tồn tại -> không crash, trả LLMToolResult lỗi an toàn
    unknown_result, unknown_parts = SparePartsToolExecutor.dispatch_tool_call(
        ai_phase2_session,
        tool_call=LLMToolCall(
            call_id="call_unknown",
            name="drop_spare_parts",
            arguments={},
        ),
        locked_model_id="mdl-apple-ip14pro-256",
    )
    assert unknown_parts == []
    assert "error" in unknown_result.content
    assert unknown_result.content["parts"] == []


def test_ai_008_keyword_multi_token_technical_note_and_like_escape(
    ai_phase2_session: Session,
) -> None:
    """AI-008: Lọc keyword nhiều từ, technical_note, escape LIKE an toàn & giới hạn limit."""
    model_id = "mdl-apple-ip14pro-256"

    # Tìm nhiều từ rời nhau trong part_name
    multi_token = PartRepository.search_compatible_spare_parts(
        ai_phase2_session,
        model_id=model_id,
        keyword="Pin 3200mAh",
    )
    assert [part.part_code for part, _ in multi_token] == ["BAT-IP14P-01"]

    # Tìm theo từ khóa kỹ thuật trong technical_note (PP_VDD_MAIN)
    by_note = PartRepository.search_compatible_spare_parts(
        ai_phase2_session,
        model_id=model_id,
        keyword="PP_VDD_MAIN",
    )
    assert [part.part_code for part, _ in by_note] == ["IC-PMIC-338S-01"]

    # Tìm theo mã part_code không phân biệt chữ hoa/thường
    by_code = PartRepository.search_compatible_spare_parts(
        ai_phase2_session,
        model_id=model_id,
        keyword="ic-u2-hydra-01",
    )
    assert [part.part_code for part, _ in by_code] == ["IC-U2-HYDRA-01"]

    # Ký tự wildcard LIKE ('%', '_', '\') phải được escape — không khớp tràn lan toàn bảng
    percent_only = PartRepository.search_compatible_spare_parts(
        ai_phase2_session,
        model_id=model_id,
        keyword="5%",
    )
    # Chỉ khớp SCR-IP14P-01 có technical_note "...nền xám 5%."
    assert [part.part_code for part, _ in percent_only] == ["SCR-IP14P-01"]

    underscore_only = PartRepository.search_compatible_spare_parts(
        ai_phase2_session,
        model_id=model_id,
        keyword="___",
    )
    assert underscore_only == []

    backslash_only = PartRepository.search_compatible_spare_parts(
        ai_phase2_session,
        model_id=model_id,
        keyword="\\",
    )
    assert backslash_only == []

    # Category lạ ngoài 6 nhóm Bảng 3.9 -> bỏ qua filter category an toàn, ghi nhận ignored_category
    invalid_cat_output = SparePartsToolExecutor.execute_search_compatible_spare_parts(
        ai_phase2_session,
        raw_arguments={"model_id": model_id, "category": "UNKNOWN_GROUP", "keyword": "Hydra"},
    )
    assert invalid_cat_output.applied_category is None
    assert invalid_cat_output.ignored_category == "UNKNOWN_GROUP"
    assert [p.part_code for p in invalid_cat_output.parts] == ["IC-U2-HYDRA-01"]

    # Giới hạn số dòng trả về (limit)
    limited_output = SparePartsToolExecutor.execute_search_compatible_spare_parts(
        ai_phase2_session,
        raw_arguments={"model_id": model_id},
        limit=2,
    )
    assert limited_output.total == 2


def test_ai_007_008_tool_integrates_with_phase1_llm_client_two_turn_loop(
    ai_phase2_session: Session,
) -> None:
    """Tích hợp liền mạch Phase 1 (Context + Prompt + GeminiClient) với Phase 2 (Tool + Repo)."""
    device = _create_device_for_model(ai_phase2_session, model_id="mdl-apple-ip14pro-256")
    context = AIContextService.load_device_context(
        ai_phase2_session,
        device_id=device.device_id,
        inline_failed_criteria=[
            FailedCriterionInput(criteria_id="CK08", result_status="FAIL_REPLACE"),
        ],
    )
    system_prompt = SystemPromptBuilder.build(context)

    captured_requests: list[dict[str, Any]] = []

    class _TwoTurnGeminiHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def do_POST(self) -> None:  # noqa: N802
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            captured_requests.append(body)

            if len(captured_requests) == 1:
                response_obj = {
                    "candidates": [
                        {
                            "content": {
                                "role": "model",
                                "parts": [
                                    {
                                        "functionCall": {
                                            "name": SEARCH_COMPATIBLE_SPARE_PARTS_TOOL_NAME,
                                            "args": {
                                                "model_id": context.model_id,
                                                "category": "PIN",
                                            },
                                        },
                                        "thoughtSignature": "sig-phase2-test",
                                    }
                                ],
                            }
                        }
                    ],
                    "usageMetadata": {
                        "promptTokenCount": 140,
                        "candidatesTokenCount": 20,
                        "totalTokenCount": 160,
                    },
                }
            else:
                tool_response = body["contents"][-1]["parts"][0]["functionResponse"]["response"]
                part = tool_response["parts"][0]
                response_obj = {
                    "candidates": [
                        {
                            "content": {
                                "role": "model",
                                "parts": [
                                    {
                                        "text": (
                                            "Nguyên nhân: Pin chai sâu, cần kiểm tra áp cell >= "
                                            "3.85V và dòng chờ trước khi thay.\n"
                                            f"Linh kiện kho: {part['part_code']} "
                                            f"(tồn {part['stock_quantity']}, "
                                            f"giá {int(part['unit_price']):,}đ)."
                                        )
                                    }
                                ],
                            }
                        }
                    ],
                    "usageMetadata": {
                        "promptTokenCount": 260,
                        "candidatesTokenCount": 45,
                        "totalTokenCount": 305,
                    },
                }

            payload = json.dumps(response_obj).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

    with (
        _MockGeminiServer(_TwoTurnGeminiHandler) as server,
        GeminiKeepAliveLLMClient(
            api_key="test-gemini-phase2",
            model="gemini-3.5-flash-lite",
            base_url=server.base_url,
        ) as client,
    ):
        deadline = MonotonicDeadline(5.0)
        messages = [LLMMessage(role="user", text="Pin tụt nhanh và báo bảo trì ở hạng mục CK08")]

        turn1 = client.generate_turn(
            system_prompt=system_prompt,
            messages=messages,
            tools=get_ai_tool_specs(),
            tool_mode="any",
            deadline=deadline,
        )
        assert turn1.has_tool_calls is True
        tool_result, queried_parts = SparePartsToolExecutor.dispatch_tool_call(
            ai_phase2_session,
            tool_call=turn1.tool_calls[0],
            locked_model_id=context.model_id,
        )
        assert [p.part_code for p in queried_parts] == ["BAT-IP14P-01"]

        messages.append(
            LLMMessage(
                role="assistant",
                tool_calls=turn1.tool_calls,
                raw_content=turn1.raw_model_content,
            )
        )
        messages.append(LLMMessage(role="tool", tool_results=[tool_result]))

        turn2 = client.generate_turn(
            system_prompt=system_prompt,
            messages=messages,
            tools=get_ai_tool_specs(),
            tool_mode="none",
            deadline=deadline,
        )

    assert "BAT-IP14P-01" in turn2.text
    assert find_unverified_part_codes(turn2.text, queried_parts) == []
    assert captured_requests[0]["tools"][0]["functionDeclarations"] == (
        get_gemini_tool_declarations()
    )
