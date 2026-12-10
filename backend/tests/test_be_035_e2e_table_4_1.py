"""Kiểm thử tích hợp End-to-End 6 kịch bản Bảng 4.1 (BE-035 / RDL-10-US-003-TC-01).

Bao phủ trọn vẹn luồng nghiệp vụ UC01–UC05 + Tra cứu vòng đời công khai qua QR (0 PII)
trên tập dữ liệu mẫu quy mô PI 4.2 (>= 100 máy, >= 200 phiếu, >= 50 linh kiện, >= 50 bảo hành)
cùng đầy đủ các quy tắc cốt lõi BR-01..BR-06, TR-01..TR-10 và 3 Trigger khóa bất biến PostgreSQL.
"""

from __future__ import annotations

import base64
import io
import json
import re
import sys
from collections.abc import Generator, Sequence
from decimal import Decimal
from typing import Any
from uuid import uuid4

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import InternalError, ProgrammingError
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.api.v1.ai import get_ai_llm_client_factory
from app.core.config import BACKEND_DIR, settings
from app.db.session import get_db
from app.main import create_app
from app.models import (
    AuditLog,
    Device,
    InspectionRecord,
    SalesInvoice,
    SparePart,
    WarrantyTicket,
)
from app.schemas.ai import (
    LLMMessage,
    LLMToolCall,
    LLMToolMode,
    LLMToolSpec,
    LLMTurnResult,
)
from app.services.ai_assistant_service import FALLBACK_BANNER_MESSAGE
from app.services.ai_tools import SEARCH_COMPATIBLE_SPARE_PARTS_TOOL_NAME
from app.services.llm_client import BaseLLMClient, LLMTimeoutError, MonotonicDeadline

_SCRIPTS_DIR = BACKEND_DIR / "scripts"
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

from seed_sample_data import seed_full_sample_data  # noqa: E402

QR_HEX_64_RE = re.compile(r"^[0-9a-f]{64}$")
FORBIDDEN_PUBLIC_PII_KEYS = frozenset(
    {
        "full_name",
        "phone_number",
        "cccd_number",
        "address",
        "seller_id",
        "buyer_id",
        "seller",
        "buyer",
        "unit_cost_snapshot",
        "password_hash",
    }
)


def _make_valid_png_bytes(color: tuple[int, int, int]) -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", (64, 64), color=color)
    img.save(buf, format="PNG")
    return buf.getvalue()


PNG_FRONT = _make_valid_png_bytes((22, 163, 74))
PNG_BACK = _make_valid_png_bytes((15, 23, 42))
PNG_LEFT = _make_valid_png_bytes((37, 99, 235))
PNG_RIGHT = _make_valid_png_bytes((217, 119, 6))
PNG_DEFECT = _make_valid_png_bytes((220, 38, 38))


def _collect_all_keys(payload: Any) -> set[str]:
    keys: set[str] = set()
    if isinstance(payload, dict):
        for k, v in payload.items():
            keys.add(str(k))
            keys.update(_collect_all_keys(v))
    elif isinstance(payload, list):
        for item in payload:
            keys.update(_collect_all_keys(item))
    return keys


def _build_25_bm02_details(
    overrides: dict[str, dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    override_map = overrides or {}
    details: list[dict[str, Any]] = []
    for idx in range(1, 26):
        cid = f"CK{idx:02d}"
        item: dict[str, Any] = {
            "criteria_id": cid,
            "result_status": "PASS",
            "deducted_points": 0,
        }
        if cid in override_map:
            item.update(override_map[cid])
        details.append(item)
    return details


class _FakeToolCallingLLMClient(BaseLLMClient):
    """Giả lập LLM 2 lượt gọi đúng tool search_compatible_spare_parts (0 mã bịa)."""

    provider = "gemini"

    def __init__(self) -> None:
        super().__init__(
            api_key="fake-e2e-key",
            model="gemini-3.5-flash-lite",
            timeout_seconds=5.0,
        )
        self.turn = 0

    def generate_turn(
        self,
        *,
        system_prompt: str,
        messages: Sequence[LLMMessage],
        tools: Sequence[LLMToolSpec] = (),
        tool_mode: LLMToolMode = "auto",
        deadline: MonotonicDeadline | None = None,
    ) -> LLMTurnResult:
        _ = (system_prompt, tools, tool_mode, deadline)
        self.turn += 1
        if self.turn == 1:
            return LLMTurnResult(
                provider="gemini",
                model=self.model,
                text="",
                tool_calls=[
                    LLMToolCall(
                        call_id="call-e2e-pin-01",
                        name=SEARCH_COMPATIBLE_SPARE_PARTS_TOOL_NAME,
                        arguments={"category": "PIN", "keyword": "Pin"},
                    )
                ],
                finish_reason="tool_calls",
            )
        tool_msg = next((m for m in reversed(messages) if m.role == "tool"), None)
        part_code = "BAT-IP14P-01"
        if tool_msg is not None and tool_msg.tool_results:
            tool_payload = tool_msg.tool_results[0].content
            if isinstance(tool_payload, dict):
                parts = tool_payload.get("parts") or tool_payload.get("items") or []
                if parts:
                    part_code = parts[0]["part_code"]
        return LLMTurnResult(
            provider="gemini",
            model=self.model,
            text=(
                f"Kiểm tra dòng sạc và độ chai pin thực tế ở mục CK08. "
                f"Kho hiện có linh kiện tương thích {part_code} để thay thế ngay."
            ),
            tool_calls=[],
            finish_reason="stop",
        )

    def close(self) -> None:
        return None


class _TimeoutLLMClient(BaseLLMClient):
    """Giả lập LLM quá ngưỡng 5.0s để kích hoạt Fallback DB theo NFR-07."""

    provider = "gemini"

    def __init__(self) -> None:
        super().__init__(
            api_key="fake-timeout-key",
            model="gemini-3.5-flash-lite",
            timeout_seconds=5.0,
        )

    def generate_turn(
        self,
        *,
        system_prompt: str,
        messages: Sequence[LLMMessage],
        tools: Sequence[LLMToolSpec] = (),
        tool_mode: LLMToolMode = "auto",
        deadline: MonotonicDeadline | None = None,
    ) -> LLMTurnResult:
        _ = (system_prompt, messages, tools, tool_mode, deadline)
        raise LLMTimeoutError(provider="gemini", detail="Simulated > 5.0s timeout for E2E NFR-07")

    def close(self) -> None:
        return None


@pytest.fixture(scope="module")
def e2e_pi42_context(
    tmp_path_factory: pytest.TempPathFactory,
) -> Generator[tuple[TestClient, sessionmaker[Session], Any]]:
    """Tạo DB PostgreSQL tạm, migrate 0002 và nạp dữ liệu mẫu PI 4.2 (>=100 máy / 200 phiếu)."""
    upload_dir = tmp_path_factory.mktemp("be035_e2e_uploads")
    original_upload_dir = settings.UPLOAD_DIR
    settings.UPLOAD_DIR = str(upload_dir)

    base_url = make_url(settings.DATABASE_URL)
    admin_url = base_url.set(database="postgres")
    temp_db_name = f"test_be035_e2e_{uuid4().hex[:10]}"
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
        seed_full_sample_data(seed_session)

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
        settings.UPLOAD_DIR = original_upload_dir
        temp_engine.dispose()
        with admin_engine.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{temp_db_name}" WITH (FORCE)'))
        admin_engine.dispose()


def _login(
    client: TestClient,
    username: str,
    password: str,
    *,
    client_platform: str | None = None,
) -> dict[str, str]:
    body: dict[str, Any] = {"username": username, "password": password}
    if client_platform is not None:
        body["client_platform"] = client_platform
    res = client.post("/api/v1/auth/login", json=body)
    assert res.status_code == 200, res.text
    token = res.json()["data"]["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _upload_four_angles(
    client: TestClient,
    sales_headers: dict[str, str],
    device_id: str,
) -> list[str]:
    uploads = [
        ("FRONT", "front.png", PNG_FRONT),
        ("BACK", "back.png", PNG_BACK),
        ("LEFT_EDGE", "left.png", PNG_LEFT),
        ("RIGHT_EDGE", "right.png", PNG_RIGHT),
    ]
    urls: list[str] = []
    for idx, (image_type, filename, content) in enumerate(uploads):
        res = client.post(
            f"/api/v1/devices/{device_id}/images",
            headers=sales_headers,
            data={"image_type": image_type},
            files={"file": (filename, content, "image/png")},
        )
        assert res.status_code == 201, res.text
        data = res.json()["data"]
        urls.append(data["image"]["image_url"])
        if idx < 3:
            assert data["has_required_images"] is False
            assert data["ready_for_inspection_queue"] is False
        else:
            assert data["has_required_images"] is True
            assert data["ready_for_inspection_queue"] is True
    return urls


def test_rdl_10_us_003_tc_01_table_4_1_full_6_scenarios_e2e_lifecycle(
    e2e_pi42_context: tuple[TestClient, sessionmaker[Session], Any],
) -> None:
    """RDL-10-US-003-TC-01 (BE-035): Thông suốt 6/6 kịch bản Bảng 4.1 trên tập dữ liệu PI 4.2."""
    client, session_factory, app = e2e_pi42_context

    # Tiền điều kiện PI 4.2: >= 100 máy, >= 200 phiếu, >= 50 linh kiện, >= 50 bảo hành
    with session_factory() as db:
        assert db.scalar(select(func.count(Device.device_id))) >= 100
        assert db.scalar(select(func.count(InspectionRecord.record_id))) >= 200
        assert db.scalar(select(func.count(SparePart.part_id))) >= 50
        assert db.scalar(select(func.count(WarrantyTicket.ticket_id))) >= 50

    # Kiểm chứng phân quyền nền tảng (Web chỉ ADMIN/SALESPERSON, Android chỉ TECHNICIAN)
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"username": "technician", "password": "Tech@123", "client_platform": "WEB"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"username": "salesperson", "password": "Sales@123", "client_platform": "ANDROID"},
        ).status_code
        == 403
    )

    sales_headers = _login(client, "salesperson", "Sales@123", client_platform="WEB")
    admin_headers = _login(client, "admin", "Admin@123", client_platform="WEB")
    tech_headers = _login(client, "technician", "Tech@123", client_platform="ANDROID")
    tech2_headers = _login(client, "tech_nam", "Staff@123", client_platform="ANDROID")

    # =========================================================================
    # KỊCH BẢN 1 (Bảng 4.1 STT 1): UC01 — Tiếp nhận thiết bị (BM-01, BR-01, TR-01)
    # =========================================================================
    imei_1 = "359701234560001"
    imei_2 = "359701234560002"
    seller_pii = {
        "full_name": "Nguyễn Thị Hồng Nhung E2E",
        "phone_number": "0912888777",
        "cccd_number": "001198004567",
        "address": "88 Láng Hạ, Đống Đa, Hà Nội",
    }

    # Chặn IMEI sai chuẩn 15 chữ số
    bad_imei_res = client.post(
        "/api/v1/devices/receive",
        headers=sales_headers,
        json={
            "model_id": "mdl-apple-ip14pro-256",
            "imei_1": "35970123456",
            "seller": seller_pii,
        },
    )
    assert bad_imei_res.status_code == 422

    # Tiếp nhận hợp lệ mô phỏng đầu đọc mã vạch USB (\r\n) kèm IMEI 2
    receive_res = client.post(
        "/api/v1/devices/receive",
        headers=sales_headers,
        json={
            "model_id": "mdl-apple-ip14pro-256",
            "imei_1": f"{imei_1}\r\n",
            "imei_2": imei_2,
            "serial_number": "E2E-IP14P-0001",
            "color": "Deep Purple",
            "accessories_note": "Thân máy và cáp sạc USB-C",
            "initial_condition_note": "Khung viền xước nhẹ, pin chai cần kiểm tra",
            "specs_json": {"ram": "6GB", "battery_design_mah": 3200},
            "seller": seller_pii,
        },
    )
    assert receive_res.status_code == 201, receive_res.text
    device_data = receive_res.json()["data"]
    device_id = device_data["device_id"]
    assert device_data["imei_1"] == imei_1
    assert device_data["imei_2"] == imei_2
    assert device_data["receipt_code"].startswith("REC-")
    assert device_data["status"] == "PENDING_INSPECTION"
    assert device_data["has_required_images"] is False
    # Kiểm tra masking PII người bán ngay khi tiếp nhận
    assert seller_pii["phone_number"] not in json.dumps(device_data, ensure_ascii=False)
    assert seller_pii["cccd_number"] not in json.dumps(device_data, ensure_ascii=False)
    assert device_data["seller"]["masked_phone_number"].endswith("8777")
    assert device_data["seller"]["masked_cccd_number"].endswith("4567")

    # BR-01: Chặn tiếp nhận trùng IMEI 1 đang xử lý (HTTP 409)
    dup_res = client.post(
        "/api/v1/devices/receive",
        headers=sales_headers,
        json={
            "model_id": "mdl-apple-ip14pro-256",
            "imei_1": imei_1,
            "seller": seller_pii,
        },
    )
    assert dup_res.status_code == 409

    # TR-01: Upload 3/4 ảnh góc -> chưa vào hàng đợi và bị chặn start-inspection (HTTP 400)
    for img_type, fname, raw in (
        ("FRONT", "front.png", PNG_FRONT),
        ("BACK", "back.png", PNG_BACK),
        ("LEFT_EDGE", "left.png", PNG_LEFT),
    ):
        up_res = client.post(
            f"/api/v1/devices/{device_id}/images",
            headers=sales_headers,
            data={"image_type": img_type},
            files={"file": (fname, raw, "image/png")},
        )
        assert up_res.status_code == 201
        assert up_res.json()["data"]["ready_for_inspection_queue"] is False

    queue_before = client.get(
        "/api/v1/devices",
        headers=tech_headers,
        params={"ready_for_inspection_queue": "true", "search": imei_1},
    )
    assert queue_before.status_code == 200
    assert queue_before.json()["data"]["total"] == 0

    blocked_start = client.post(
        f"/api/v1/devices/{device_id}/start-inspection",
        headers=tech_headers,
    )
    assert blocked_start.status_code == 400

    # Upload ảnh góc thứ 4 (RIGHT_EDGE) -> đủ 4 ảnh góc -> xuất hiện trên hàng đợi
    up_4th = client.post(
        f"/api/v1/devices/{device_id}/images",
        headers=sales_headers,
        data={"image_type": "RIGHT_EDGE"},
        files={"file": ("right.png", PNG_RIGHT, "image/png")},
    )
    assert up_4th.status_code == 201
    assert up_4th.json()["data"]["has_required_images"] is True
    assert up_4th.json()["data"]["ready_for_inspection_queue"] is True
    fourth_image_url = up_4th.json()["data"]["image"]["image_url"]

    # Truy xuất file ảnh tĩnh qua /uploads/...
    img_fetch = client.get(fourth_image_url)
    assert img_fetch.status_code == 200
    assert img_fetch.content.startswith(b"\x89PNG")

    queue_after = client.get(
        "/api/v1/devices",
        headers=tech_headers,
        params={"ready_for_inspection_queue": "true", "search": imei_1},
    )
    assert queue_after.status_code == 200
    assert queue_after.json()["data"]["total"] == 1

    # =========================================================================
    # KỊCH BẢN 2 (Bảng 4.1 STT 2): UC02 — Kiểm định trên App (BM-02, AI, Offline)
    # =========================================================================
    criteria_res = client.get("/api/v1/criteria", headers=tech_headers)
    assert criteria_res.status_code == 200
    criteria_items = criteria_res.json()["data"]["items"]
    assert len(criteria_items) == 25
    assert any(c["criteria_id"] == "CK25" and c["is_critical"] is True for c in criteria_items)

    # Khóa nhận máy nguyên tử PENDING_INSPECTION -> INSPECTING & chặn thợ thứ 2 nhận trùng (409)
    start_res = client.post(
        f"/api/v1/devices/{device_id}/start-inspection",
        headers=tech_headers,
    )
    assert start_res.status_code == 200, start_res.text
    assert start_res.json()["data"]["status"] == "INSPECTING"

    dup_start_res = client.post(
        f"/api/v1/devices/{device_id}/start-inspection",
        headers=tech2_headers,
    )
    assert dup_start_res.status_code == 409

    # Upload ảnh minh chứng lỗi cho CK08
    defect_up = client.post(
        f"/api/v1/devices/{device_id}/images",
        headers=tech_headers,
        data={"image_type": "INSPECTION_DEFECT"},
        files={"file": ("defect_ck08.png", PNG_DEFECT, "image/png")},
    )
    assert defect_up.status_code == 201
    defect_url = defect_up.json()["data"]["image"]["image_url"]

    # Gọi AI Chatbot (có Function Calling tool search_compatible_spare_parts -> 0 mã bịa)
    app.dependency_overrides[get_ai_llm_client_factory] = lambda: _FakeToolCallingLLMClient
    try:
        ai_ok_res = client.post(
            "/api/v1/ai/diagnose",
            headers=tech_headers,
            json={
                "device_id": device_id,
                "symptom": "Pin chai chỉ còn 78%, sụt nguồn đột ngột dưới 20%",
                "focus_criteria_id": "CK08",
                "preferred_category": "PIN",
                "failed_criteria": [
                    {
                        "criteria_id": "CK08",
                        "result_status": "FAIL_REPLACE",
                        "note": "Pin chai 78%",
                    }
                ],
            },
        )
        assert ai_ok_res.status_code == 200, ai_ok_res.text
        ai_ok_data = ai_ok_res.json()["data"]
        assert ai_ok_data["is_fallback"] is False
        assert ai_ok_data["unverified_codes_stripped"] == []
        assert any(p["part_id"] == "part-bat-ip14p-01" for p in ai_ok_data["suggested_parts"])

        # Kiểm chứng nhánh Fallback 5s (NFR-07) -> vẫn trả linh kiện kho thực tế
        app.dependency_overrides[get_ai_llm_client_factory] = lambda: _TimeoutLLMClient
        ai_fb_res = client.post(
            "/api/v1/ai/diagnose",
            headers=tech_headers,
            json={
                "device_id": device_id,
                "symptom": "Pin tụt nhanh và máy nóng khi sạc nhanh",
                "focus_criteria_id": "CK08",
                "preferred_category": "PIN",
            },
        )
        assert ai_fb_res.status_code == 200, ai_fb_res.text
        ai_fb_data = ai_fb_res.json()["data"]
        assert ai_fb_data["is_fallback"] is True
        assert ai_fb_data["fallback_message"] == FALLBACK_BANNER_MESSAGE
        assert len(ai_fb_data["suggested_parts"]) >= 1
    finally:
        app.dependency_overrides.pop(get_ai_llm_client_factory, None)

    # Chọn linh kiện kho thủ công độc lập với AI (GET /parts?model_id=...)
    parts_res = client.get(
        "/api/v1/parts",
        headers=tech_headers,
        params={"model_id": "mdl-apple-ip14pro-256", "category": "PIN"},
    )
    assert parts_res.status_code == 200
    battery_part = next(
        p for p in parts_res.json()["data"]["items"] if p["part_id"] == "part-bat-ip14p-01"
    )
    initial_bat_stock = int(battery_part["stock_quantity"])
    battery_unit_price = Decimal(str(battery_part["unit_price"]))
    assert initial_bat_stock >= 2

    # Chặn nộp thiếu mục (24/25 -> 422)
    incomplete_res = client.post(
        "/api/v1/inspections",
        headers=tech_headers,
        json={
            "device_id": device_id,
            "details": _build_25_bm02_details()[:24],
        },
    )
    assert incomplete_res.status_code in (400, 422)

    # Nộp đủ 25/25 hạng mục kèm suggested_part_id & client_offline_id (giả lập Room DB sync)
    offline_id = f"room-e2e-{uuid4().hex[:12]}"
    submit_payload = {
        "device_id": device_id,
        "client_offline_id": offline_id,
        "details": _build_25_bm02_details(
            {
                "CK01": {
                    "result_status": "DEGRADED",
                    "deducted_points": 4,
                    "note": "Trầy xước nhẹ góc dưới bên phải khung viền",
                },
                "CK08": {
                    "result_status": "FAIL_REPLACE",
                    "deducted_points": 8,
                    "suggested_part_id": "part-bat-ip14p-01",
                    "note": "Dung lượng pin còn 78%, cần thay pin chính hãng",
                    "evidence_image_url": defect_url,
                },
            }
        ),
    }
    submit_res = client.post("/api/v1/inspections", headers=tech_headers, json=submit_payload)
    assert submit_res.status_code == 201, submit_res.text
    insp_data = submit_res.json()["data"]
    record_id = insp_data["record_id"]
    assert insp_data["overall_score"] == 88
    assert insp_data["overall_grade"] == "B"
    assert insp_data["requires_refurbish"] is True
    assert insp_data["is_idempotent_replay"] is False
    expected_suggested = (Decimal("18500000.00") * Decimal("0.88") - battery_unit_price).quantize(
        Decimal("0.01")
    )
    assert Decimal(str(insp_data["suggested_price"])) == expected_suggested
    assert len(insp_data["details"]) == 25

    # TR-03: Đồng bộ lặp từ Room DB cùng client_offline_id -> trả lại đúng record_id cũ (0 nhân bản)
    replay_res = client.post("/api/v1/inspections", headers=tech_headers, json=submit_payload)
    assert replay_res.status_code in (200, 201)
    replay_data = replay_res.json()["data"]
    assert replay_data["record_id"] == record_id
    assert replay_data["is_idempotent_replay"] is True

    # =========================================================================
    # KỊCH BẢN 3 (Bảng 4.1 STT 3): UC03 — Định giá, Xuất kho nguyên tử & Khóa bất biến
    # =========================================================================
    # Cổng 2: Seller đồng ý giá thu mua -> WAITING_APPROVAL
    gate2_res = client.patch(
        f"/api/v1/inspections/{record_id}/seller-decision",
        headers=sales_headers,
        json={"seller_agreed": True, "note": "Khách bán xác nhận đồng ý mức giá đề xuất"},
    )
    assert gate2_res.status_code == 200, gate2_res.text
    assert gate2_res.json()["data"]["device_status"] == "WAITING_APPROVAL"

    # BR-05: Thử duyệt xuất kho với linh kiện hết hàng (stock = 0) -> Rollback nguyên tử HTTP 409
    with session_factory() as db:
        zero_part = db.scalar(select(SparePart).where(SparePart.stock_quantity == 0).limit(1))
        assert zero_part is not None
        zero_part_id = zero_part.part_id

    fail_approve_res = client.post(
        f"/api/v1/inspections/{record_id}/approve-parts",
        headers=admin_headers,
        json={
            "items": [
                {
                    "criteria_id": "CK08",
                    "part_id": zero_part_id,
                    "quantity": 1,
                }
            ]
        },
    )
    assert fail_approve_res.status_code == 409
    # Kiểm chứng tồn kho pin & trạng thái máy không bị thay đổi sau rollback
    with session_factory() as db:
        bat_after_rollback = db.get(SparePart, "part-bat-ip14p-01")
        assert bat_after_rollback is not None
        assert bat_after_rollback.stock_quantity == initial_bat_stock
        dev_after_rollback = db.get(Device, device_id)
        assert dev_after_rollback is not None
        assert dev_after_rollback.status == "WAITING_APPROVAL"

    # Cổng 3 thành công: Admin duyệt xuất kho linh kiện chuẩn -> REFURBISHING
    approve_res = client.post(
        f"/api/v1/inspections/{record_id}/approve-parts",
        headers=admin_headers,
        json={"note": "Duyệt xuất kho pin iPhone 14 Pro cho kỹ thuật viên thay thế"},
    )
    assert approve_res.status_code == 200, approve_res.text
    approve_data = approve_res.json()["data"]
    assert approve_data["device_status"] == "REFURBISHING"
    assert approve_data["total_items_issued"] == 1
    assert approve_data["items"][0]["remaining_stock"] == initial_bat_stock - 1
    assert approve_data["items"][0]["replaced_by"] is None

    # Guardrail Phase 8.5: Ẩn đơn giá vốn với TECHNICIAN, hiển thị đủ với ADMIN
    tech_dev_detail = client.get(f"/api/v1/devices/{device_id}", headers=tech_headers).json()[
        "data"
    ]
    admin_dev_detail = client.get(f"/api/v1/devices/{device_id}", headers=admin_headers).json()[
        "data"
    ]
    assert tech_dev_detail["replacements"][0]["unit_cost_snapshot"] is None
    assert (
        Decimal(str(admin_dev_detail["replacements"][0]["unit_cost_snapshot"]))
        == battery_unit_price
    )

    # TR-05: Chặn Admin khóa phiếu sớm khi Technician chưa xác nhận complete-refurbish (409)
    early_lock_res = client.post(
        f"/api/v1/inspections/{record_id}/lock",
        headers=admin_headers,
        json={"final_retail_price": "17490000.00"},
    )
    assert early_lock_res.status_code == 409

    # TR-05: Technician xác nhận thay pin xong -> hoàn 8đ (88 -> 96), giữ Hạng B theo BR-03
    refurb_res = client.post(
        f"/api/v1/inspections/{record_id}/complete-refurbish",
        headers=tech_headers,
        json={"note": "Đã thay pin mới chính hãng, kiểm tra dòng sạc và 3uTools đạt 100%"},
    )
    assert refurb_res.status_code == 200, refurb_res.text
    refurb_data = refurb_res.json()["data"]
    assert refurb_data["previous_overall_score"] == 88
    assert refurb_data["overall_score"] == 96
    assert refurb_data["restored_points"] == 8
    assert refurb_data["overall_grade"] == "B"
    assert refurb_data["is_refurbish_completed"] is True
    assert refurb_data["ready_for_lock"] is True
    assert refurb_data["items"][0]["replaced_by"] is not None
    assert refurb_data["items"][0]["unit_cost_snapshot"] is None

    # RBAC: Technician bị chặn gọi /lock (HTTP 403)
    assert (
        client.post(
            f"/api/v1/inspections/{record_id}/lock",
            headers=tech_headers,
            json={"final_retail_price": "17490000.00"},
        ).status_code
        == 403
    )

    # Admin chốt giá bán lẻ & khóa bất biến -> sinh token QR 64 hex, chuyển LOCKED
    lock_res = client.post(
        f"/api/v1/inspections/{record_id}/lock",
        headers=admin_headers,
        json={
            "final_retail_price": "17490000.00",
            "note": "Chốt giá bán lẻ và niêm phong hồ sơ E2E",
        },
    )
    assert lock_res.status_code == 200, lock_res.text
    lock_data = lock_res.json()["data"]
    qr_code = lock_data["qr_code"]
    assert lock_data["device_status"] == "LOCKED"
    assert lock_data["lock_branch"] == "AFTER_REFURBISH"
    assert lock_data["is_locked"] is True
    assert QR_HEX_64_RE.fullmatch(qr_code)

    # BR-04: Kiểm chứng tính bất biến cả tầng API (409) lẫn 3 Trigger SQL trên cả 3 bảng!
    assert (
        client.post(
            f"/api/v1/inspections/{record_id}/lock",
            headers=admin_headers,
            json={"final_retail_price": "17990000.00"},
        ).status_code
        == 409
    )

    with session_factory() as db:
        # Trigger 1: inspection_records
        with pytest.raises((InternalError, ProgrammingError)):
            db.execute(
                text("UPDATE inspection_records SET overall_score = 50 WHERE record_id = :rid"),
                {"rid": record_id},
            )
            db.commit()
        db.rollback()

        # Trigger 2: inspection_details
        with pytest.raises((InternalError, ProgrammingError)):
            db.execute(
                text("UPDATE inspection_details SET deducted_points = 0 WHERE record_id = :rid"),
                {"rid": record_id},
            )
            db.commit()
        db.rollback()

        # Trigger 3: replacement_history
        with pytest.raises((InternalError, ProgrammingError)):
            db.execute(
                text("DELETE FROM replacement_history WHERE record_id = :rid"),
                {"rid": record_id},
            )
            db.commit()
        db.rollback()

    # =========================================================================
    # KỊCH BẢN 4 (Bảng 4.1 STT 4): UC04 — Cấp QR (Read-only GET) & Xuất bán lẻ
    # =========================================================================
    qr1_res = client.get(f"/api/v1/devices/{device_id}/qr-label", headers=sales_headers)
    qr2_res = client.get(f"/api/v1/devices/{device_id}/qr-label", headers=sales_headers)
    assert qr1_res.status_code == 200 and qr2_res.status_code == 200
    qr1_data = qr1_res.json()["data"]
    qr2_data = qr2_res.json()["data"]
    # TR-06: GET /qr-label hoàn toàn chỉ đọc, giữ nguyên LOCKED & token cố định
    assert qr1_data["status"] == "LOCKED"
    assert qr2_data["status"] == "LOCKED"
    assert qr1_data["qr_code"] == qr_code == qr2_data["qr_code"]
    assert qr1_data["can_mark_ready"] is True
    assert qr1_data["is_reprint"] is False
    qr_png_bytes = base64.b64decode(qr1_data["qr_image_base64"])
    assert qr_png_bytes.startswith(b"\x89PNG")

    buyer_pii = {
        "full_name": "Phạm Quốc Bảo E2E",
        "phone_number": "0977666555",
        "cccd_number": "001200009876",
        "address": "22 Trần Duy Hưng, Cầu Giấy, Hà Nội",
    }

    # BR-02: Chặn lập hóa đơn bán lẻ khi máy vẫn đang LOCKED (chưa mark-ready) -> HTTP 409
    premature_sale = client.post(
        "/api/v1/sales/invoices",
        headers=sales_headers,
        json={
            "device_id": device_id,
            "payment_method": "BANK_TRANSFER",
            "buyer": buyer_pii,
        },
    )
    assert premature_sale.status_code == 409

    # TR-06: Xác nhận đã in & dán tem QR -> READY_FOR_SALE
    ready_res = client.post(
        f"/api/v1/devices/{device_id}/mark-ready",
        headers=sales_headers,
        json={"note": "Đã dán tem QR mặt lưng và trưng bày quầy"},
    )
    assert ready_res.status_code == 200, ready_res.text
    assert ready_res.json()["data"]["status"] == "READY_FOR_SALE"

    # In lại tem sau mark-ready -> giữ đúng token cũ & gắn is_reprint=True
    qr_reprint = client.get(f"/api/v1/devices/{device_id}/qr-label", headers=sales_headers).json()[
        "data"
    ]
    assert qr_reprint["qr_code"] == qr_code
    assert qr_reprint["is_reprint"] is True

    # Lập hóa đơn bán lẻ -> SOLD & tự động kích hoạt bảo hành Hạng B = 6 tháng (TR-07)
    sale_res = client.post(
        "/api/v1/sales/invoices",
        headers=sales_headers,
        json={
            "device_id": device_id,
            "payment_method": "BANK_TRANSFER",
            "buyer": buyer_pii,
            "note": "Khách quét kiểm tra QR trước khi thanh toán",
        },
    )
    assert sale_res.status_code == 201, sale_res.text
    invoice_data = sale_res.json()["data"]
    assert invoice_data["invoice_code"].startswith("INV-")
    assert invoice_data["device_status"] == "SOLD"
    assert invoice_data["overall_grade"] == "B"
    assert invoice_data["warranty_months"] == 6
    assert invoice_data["is_within_warranty"] is True
    assert Decimal(str(invoice_data["sale_price"])) == Decimal("17490000.00")
    # Masking PII người mua
    assert buyer_pii["phone_number"] not in json.dumps(invoice_data, ensure_ascii=False)
    assert buyer_pii["cccd_number"] not in json.dumps(invoice_data, ensure_ascii=False)
    assert invoice_data["buyer"]["masked_phone_number"].endswith("6555")

    # =========================================================================
    # KỊCH BẢN 5 (Bảng 4.1 STT 5): UC05 — Bảo hành điện tử (Lookup, Mở, Đóng)
    # =========================================================================
    lookup_imei = client.get(
        "/api/v1/warranties/lookup",
        headers=sales_headers,
        params={"query": imei_1},
    )
    lookup_qr = client.get(
        "/api/v1/warranties/lookup",
        headers=sales_headers,
        params={"query": qr_code},
    )
    assert lookup_imei.status_code == 200 and lookup_qr.status_code == 200
    assert lookup_imei.json()["data"]["device_id"] == device_id
    assert lookup_qr.json()["data"]["device_id"] == device_id
    assert lookup_qr.json()["data"]["warranty_status"] == "ACTIVE"
    assert lookup_qr.json()["data"]["can_create_ticket"] is True

    # Lập phiếu bảo hành (chưa gán KTV) -> RECEIVED, máy chuyển IN_WARRANTY
    ticket_res = client.post(
        "/api/v1/warranties/tickets",
        headers=sales_headers,
        json={
            "device_id": device_id,
            "issue_description": "Loa thoại rè nhẹ khi đàm thoại, máy không có dấu hiệu rơi vỡ",
        },
    )
    assert ticket_res.status_code == 201, ticket_res.text
    ticket_data = ticket_res.json()["data"]
    ticket_id = ticket_data["ticket_id"]
    assert ticket_data["ticket_code"].startswith("WAR-")
    assert ticket_data["ticket_status"] == "RECEIVED"
    assert ticket_data["device_status"] == "IN_WARRANTY"
    assert ticket_data["technician_id"] is None

    # Kiểm tra chuông thông báo In-app có sự kiện WARRANTY_NEW
    notif_res = client.get("/api/v1/notifications", headers=tech_headers)
    assert notif_res.status_code == 200
    assert any(
        n["notification_type"] == "WARRANTY_NEW" and n["reference_id"] == ticket_id
        for n in notif_res.json()["data"]["items"]
    )

    # TR-08: Chặn mở trùng phiếu bảo hành thứ 2 khi máy đang IN_WARRANTY (HTTP 409)
    dup_ticket_res = client.post(
        "/api/v1/warranties/tickets",
        headers=sales_headers,
        json={
            "device_id": device_id,
            "issue_description": "Thử mở trùng phiếu bảo hành thứ 2 khi chưa đóng phiếu cũ",
        },
    )
    assert dup_ticket_res.status_code == 409

    # Guardrail Phase 8.5: Chặn chuyển sang REPAIRING khi chưa có technician_id (HTTP 409)
    assert (
        client.patch(
            f"/api/v1/warranties/tickets/{ticket_id}/status",
            headers=sales_headers,
            json={"ticket_status": "REPAIRING"},
        ).status_code
        == 409
    )

    # Technician tự nhận DIAGNOSING -> REPAIRING -> COMPLETED -> máy quay lại SOLD
    diag_res = client.patch(
        f"/api/v1/warranties/tickets/{ticket_id}/status",
        headers=tech_headers,
        json={
            "ticket_status": "DIAGNOSING",
            "resolution_note": "Tiếp nhận kiểm tra loa thoại trong khu vực bảo hành",
        },
    )
    assert diag_res.status_code == 200
    assert diag_res.json()["data"]["technician_id"] is not None

    repair_res = client.patch(
        f"/api/v1/warranties/tickets/{ticket_id}/status",
        headers=tech_headers,
        json={
            "ticket_status": "REPAIRING",
            "resolution_note": "Tiến hành vệ sinh lưới loa và cân chỉnh mô-đun âm thanh",
        },
    )
    assert repair_res.status_code == 200
    assert repair_res.json()["data"]["ticket_status"] == "REPAIRING"

    complete_res = client.patch(
        f"/api/v1/warranties/tickets/{ticket_id}/status",
        headers=tech_headers,
        json={
            "ticket_status": "COMPLETED",
            "resolution_note": (
                "Đã vệ sinh và thay loa thoại bảo hành miễn phí, kiểm thử âm thanh đạt chuẩn"
            ),
        },
    )
    assert complete_res.status_code == 200
    complete_data = complete_res.json()["data"]
    assert complete_data["ticket_status"] == "COMPLETED"
    assert complete_data["device_status"] == "SOLD"
    assert complete_data["closed_at"] is not None

    # =========================================================================
    # KỊCH BẢN 6 (Bảng 4.1 STT 6): Tra cứu vòng đời công khai qua QR (0 PII, BR-06)
    # =========================================================================
    public_res = client.get(f"/api/v1/public/trace/{qr_code}")
    assert public_res.status_code == 200, public_res.text
    public_json = public_res.json()
    public_data = public_json["data"]

    assert public_data["qr_code"] == qr_code
    assert public_data["device_status"] == "SOLD"
    assert public_data["device_info"]["masked_imei"].endswith(imei_1[-4:])
    assert public_data["inspection_summary"]["overall_score"] == 96
    assert public_data["inspection_summary"]["overall_grade"] == "B"
    assert public_data["inspection_summary"]["is_locked"] is True
    assert public_data["inspection_summary"]["battery_status"] == "REPLACED_NEW"
    assert public_data["inspection_summary"]["battery_replaced"] is True
    assert len(public_data["replacement_history"]) == 1
    assert public_data["replacement_history"][0]["criteria_id"] == "CK08"
    assert public_data["electronic_warranty"]["status"] == "ACTIVE"
    assert public_data["electronic_warranty"]["warranty_months"] == 6
    assert public_data["electronic_warranty"]["repair_count"] == 1
    assert len(public_data["electronic_warranty"]["warranty_history"]) == 1
    assert len(public_data["inspection_details"]) == 25
    assert len(public_data["device_images"]) == 4

    # Quét đệ quy 100% cây JSON xác nhận TUYỆT ĐỐI 0 khóa PII & 0 giá trị PII rò rỉ
    all_public_keys = _collect_all_keys(public_json)
    leaked_keys = all_public_keys & FORBIDDEN_PUBLIC_PII_KEYS
    assert not leaked_keys, f"Rò rỉ khóa PII trên public trace: {leaked_keys}"

    serialized_public = json.dumps(public_json, ensure_ascii=False)
    for sensitive_val in (
        seller_pii["full_name"],
        seller_pii["phone_number"],
        seller_pii["cccd_number"],
        seller_pii["address"],
        buyer_pii["full_name"],
        buyer_pii["phone_number"],
        buyer_pii["cccd_number"],
        buyer_pii["address"],
        imei_1,
        imei_2,
    ):
        assert sensitive_val not in serialized_public, (
            f"Rò rỉ dữ liệu nhạy cảm '{sensitive_val}' trên GET /public/trace/{{qr_code}}"
        )

    # Token QR giả trả HTTP 404 theo JSON Envelope 4 trường
    fake_qr_res = client.get(
        "/api/v1/public/trace/0000000000000000000000000000000000000000000000000000000000000000"
    )
    assert fake_qr_res.status_code == 404
    fake_body = fake_qr_res.json()
    assert fake_body["success"] is False and fake_body["code"] == 404

    # =========================================================================
    # KIỂM CHỨNG THU MUA LẠI MÁY CŨ ĐÃ BÁN (BR-01 Partial Unique Index)
    # =========================================================================
    reintake_res = client.post(
        "/api/v1/devices/receive",
        headers=sales_headers,
        json={
            "model_id": "mdl-apple-ip14pro-256",
            "imei_1": imei_1,
            "color": "Deep Purple",
            "initial_condition_note": "Khách bán lại máy cũ đã mua ở vòng đời trước",
            "seller": buyer_pii,
        },
    )
    assert reintake_res.status_code == 201, reintake_res.text
    assert reintake_res.json()["data"]["device_id"] != device_id

    # Tra cứu lịch sử thay thế theo IMEI trên nhiều vòng đời không lộ PII
    imei_history_res = client.get(
        f"/api/v1/devices/by-imei/{imei_1}/replacements",
        headers=admin_headers,
    )
    assert imei_history_res.status_code == 200
    assert imei_history_res.json()["data"]["matched_device_count"] == 2
    assert imei_history_res.json()["data"]["total_replacements"] == 1


def test_rdl_10_us_003_tc_01_table_4_1_branch_exceptions_and_prod_readiness(
    e2e_pi42_context: tuple[TestClient, sessionmaker[Session], Any],
) -> None:
    """BE-035: Kiểm chứng các nhánh rẽ nghiệp vụ (Cổng 1/2, Hạng A, BH hết hạn/từ chối, Docker)."""
    client, session_factory, _app = e2e_pi42_context

    sales_headers = _login(client, "salesperson", "Sales@123", client_platform="WEB")
    admin_headers = _login(client, "admin", "Admin@123", client_platform="WEB")
    tech_headers = _login(client, "technician", "Tech@123", client_platform="ANDROID")

    # 1. Nhánh Cổng 1 (CK25 FAIL_REPLACE -> REJECTED -> RETURNED_TO_SELLER) & Thông báo UC02-E2
    rej_imei = "359701234560101"
    rej_dev_id = client.post(
        "/api/v1/devices/receive",
        headers=sales_headers,
        json={
            "model_id": "mdl-samsung-s23u-256",
            "imei_1": rej_imei,
            "seller": {"full_name": "Trần Văn Cổng Một", "phone_number": "0901112233"},
        },
    ).json()["data"]["device_id"]
    _upload_four_angles(client, sales_headers, rej_dev_id)

    # Nhánh Admin nhả khóa máy kẹt ở INSPECTING (Phase 8.5)
    assert (
        client.post(
            f"/api/v1/devices/{rej_dev_id}/start-inspection", headers=tech_headers
        ).status_code
        == 200
    )
    rel_res = client.post(
        f"/api/v1/devices/{rej_dev_id}/release-inspection",
        headers=admin_headers,
        json={"reason": "KTV đổi ca, trả máy về hàng đợi E2E"},
    )
    assert rel_res.status_code == 200
    assert rel_res.json()["data"]["status"] == "PENDING_INSPECTION"

    # Nhận lại máy và nộp phiếu CK25 FAIL_REPLACE -> tự chuyển RETURNED_TO_SELLER
    assert (
        client.post(
            f"/api/v1/devices/{rej_dev_id}/start-inspection", headers=tech_headers
        ).status_code
        == 200
    )
    rej_insp = client.post(
        "/api/v1/inspections",
        headers=tech_headers,
        json={
            "device_id": rej_dev_id,
            "details": _build_25_bm02_details(
                {
                    "CK25": {
                        "result_status": "FAIL_REPLACE",
                        "deducted_points": 35,
                        "note": "Mainboard chạm nguồn không ổn định",
                    }
                }
            ),
        },
    )
    assert rej_insp.status_code == 201
    rej_insp_data = rej_insp.json()["data"]
    assert rej_insp_data["overall_grade"] == "REJECTED"
    assert rej_insp_data["device_status"] == "RETURNED_TO_SELLER"
    # Chặn Cổng 2 trên máy đã bị loại ở Cổng 1 (HTTP 409)
    assert (
        client.patch(
            f"/api/v1/inspections/{rej_insp_data['record_id']}/seller-decision",
            headers=sales_headers,
            json={"seller_agreed": True},
        ).status_code
        == 409
    )
    # Chuông thông báo cho Salesperson ghi nhận INSPECTION_REJECTED
    sales_notifs = client.get("/api/v1/notifications", headers=sales_headers).json()["data"][
        "items"
    ]
    assert any(
        n["notification_type"] == "INSPECTION_REJECTED"
        and n["reference_id"] == rej_insp_data["record_id"]
        and n["target_url"] == f"/admin/devices/{rej_dev_id}"
        for n in sales_notifs
    )

    # 2. Nhánh tắt 0 linh kiện thay thế (WAITING_APPROVAL -> LOCKED) Hạng A -> Bảo hành 12 tháng
    grade_a_imei = "359701234560201"
    a_dev_id = client.post(
        "/api/v1/devices/receive",
        headers=sales_headers,
        json={
            "model_id": "mdl-apple-ip15pm-256",
            "imei_1": grade_a_imei,
            "seller": {"full_name": "Lê Hạng A Nguyên Bản", "phone_number": "0902223344"},
        },
    ).json()["data"]["device_id"]
    _upload_four_angles(client, sales_headers, a_dev_id)
    assert (
        client.post(
            f"/api/v1/devices/{a_dev_id}/start-inspection", headers=tech_headers
        ).status_code
        == 200
    )
    a_rec_id = client.post(
        "/api/v1/inspections",
        headers=tech_headers,
        json={
            "device_id": a_dev_id,
            "details": _build_25_bm02_details(
                {"CK01": {"result_status": "DEGRADED", "deducted_points": 2, "note": "Vết nhẹ"}}
            ),
        },
    ).json()["data"]["record_id"]
    assert (
        client.patch(
            f"/api/v1/inspections/{a_rec_id}/seller-decision",
            headers=sales_headers,
            json={"seller_agreed": True},
        ).status_code
        == 200
    )
    a_lock = client.post(
        f"/api/v1/inspections/{a_rec_id}/lock",
        headers=admin_headers,
        json={"final_retail_price": "23990000.00"},
    )
    assert a_lock.status_code == 200
    assert a_lock.json()["data"]["lock_branch"] == "DIRECT_WITHOUT_REPLACEMENT"
    assert a_lock.json()["data"]["overall_grade"] == "A"
    assert (
        client.post(
            f"/api/v1/devices/{a_dev_id}/mark-ready", headers=sales_headers, json={}
        ).status_code
        == 200
    )
    a_sale = client.post(
        "/api/v1/sales/invoices",
        headers=sales_headers,
        json={
            "device_id": a_dev_id,
            "payment_method": "CARD",
            "buyer": {"full_name": "Đỗ Khách Hạng A", "phone_number": "0981112233"},
        },
    )
    assert a_sale.status_code == 201
    assert a_sale.json()["data"]["warranty_months"] == 12

    # Nhánh bảo hành REJECTED (lỗi người dùng rơi vỡ) -> trả máy về SOLD
    a_ticket_id = client.post(
        "/api/v1/warranties/tickets",
        headers=sales_headers,
        json={
            "device_id": a_dev_id,
            "issue_description": "Màn hình nứt góc sau khi khách làm rơi xuống nền gạch",
        },
    ).json()["data"]["ticket_id"]
    a_rej_close = client.patch(
        f"/api/v1/warranties/tickets/{a_ticket_id}/status",
        headers=tech_headers,
        json={
            "ticket_status": "REJECTED",
            "resolution_note": (
                "Từ chối bảo hành miễn phí do phát hiện tác động ngoại lực làm nứt kính"
            ),
        },
    )
    assert a_rej_close.status_code == 200
    assert a_rej_close.json()["data"]["device_status"] == "SOLD"

    # 3. Nhánh Cổng 2 Seller từ chối giá -> RETURNED_TO_SELLER & chặn approve-parts (409)
    decline_dev_id = client.post(
        "/api/v1/devices/receive",
        headers=sales_headers,
        json={
            "model_id": "mdl-xiaomi-14-256",
            "imei_1": "359701234560301",
            "seller": {"full_name": "Vũ Từ Chối Giá", "phone_number": "0903334455"},
        },
    ).json()["data"]["device_id"]
    _upload_four_angles(client, sales_headers, decline_dev_id)
    assert (
        client.post(
            f"/api/v1/devices/{decline_dev_id}/start-inspection", headers=tech_headers
        ).status_code
        == 200
    )
    decline_rec_id = client.post(
        "/api/v1/inspections",
        headers=tech_headers,
        json={"device_id": decline_dev_id, "details": _build_25_bm02_details()},
    ).json()["data"]["record_id"]
    dec_res = client.patch(
        f"/api/v1/inspections/{decline_rec_id}/seller-decision",
        headers=sales_headers,
        json={"seller_agreed": False, "note": "Người bán không đồng ý giá thu mua"},
    )
    assert dec_res.status_code == 200
    assert dec_res.json()["data"]["device_status"] == "RETURNED_TO_SELLER"
    assert (
        client.post(
            f"/api/v1/inspections/{decline_rec_id}/approve-parts",
            headers=admin_headers,
            json={},
        ).status_code
        == 409
    )

    # 4. Nhánh hết hạn bảo hành (trên dữ liệu PI 4.2 đã seed) -> chặn mở phiếu miễn phí (409)
    with session_factory() as db:
        expired_invoice = db.scalar(
            select(SalesInvoice)
            .join(Device, Device.device_id == SalesInvoice.device_id)
            .where(
                SalesInvoice.warranty_end_date < func.current_date(),
                Device.status == "SOLD",
            )
            .limit(1)
        )
        assert expired_invoice is not None
        expired_device = db.get(Device, expired_invoice.device_id)
        assert expired_device is not None
        expired_imei = expired_device.imei_1
        expired_device_id = expired_device.device_id

    exp_lookup = client.get(
        "/api/v1/warranties/lookup",
        headers=sales_headers,
        params={"query": expired_imei},
    )
    assert exp_lookup.status_code == 200
    assert exp_lookup.json()["data"]["warranty_status"] == "EXPIRED"
    assert exp_lookup.json()["data"]["can_create_ticket"] is False
    assert (
        client.post(
            "/api/v1/warranties/tickets",
            headers=sales_headers,
            json={
                "device_id": expired_device_id,
                "issue_description": "Thử mở phiếu bảo hành miễn phí cho máy đã hết hạn",
            },
        ).status_code
        == 409
    )

    # 5. Kiểm chứng Dashboard KPI, AuditLog sạch PII & Dockerfile đã đóng gói scripts/ (Buffer fix)
    dash_admin = client.get("/api/v1/dashboard/stats", headers=admin_headers)
    assert dash_admin.status_code == 200
    assert dash_admin.json()["data"]["kpi"]["total_devices"] >= 100
    assert client.get("/api/v1/dashboard/stats", headers=tech_headers).status_code == 403

    audit_res = client.get("/api/v1/audit-logs", headers=admin_headers, params={"page_size": 20})
    assert audit_res.status_code == 200
    audit_text = json.dumps(audit_res.json(), ensure_ascii=False)
    assert "password_hash" not in audit_text
    assert "001198004567" not in audit_text
    assert "001200009876" not in audit_text

    with session_factory() as db:
        assert db.scalar(select(func.count(AuditLog.log_id))) >= 10

    dockerfile_text = (BACKEND_DIR / "Dockerfile").read_text(encoding="utf-8")
    assert "COPY scripts ./scripts" in dockerfile_text
