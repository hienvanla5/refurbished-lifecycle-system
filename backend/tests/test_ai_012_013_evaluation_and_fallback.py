"""Kiểm thử chấp nhận AI-012 & AI-013 (RDL-10-US-005-TC-01, RDL-10-US-005-TC-02).

Kiểm chứng toàn diện trên PostgreSQL 15 đã migrate + nạp đủ dữ liệu PI 4.2 (`12` dòng máy,
`56` linh kiện, `120` ánh xạ `part_compatibilities`, `120` thiết bị):
- RDL-10-US-005-TC-01: 12 kịch bản phủ đủ 6 nhóm AI (PIN, MAN_HINH, CAMERA, IC_BO_MACH,
  CONG_SAC, AM_THANH), 5 ca hết hàng (`stock = 0`), kiểm chứng 0% mã bịa (kể cả khi LLM cố tình
  bịa mã `IC-HALLUCINATED-999-XX`), 100% cảnh báo `stock = 0` (kể cả khi LLM bỏ quên dòng cảnh
  báo), 100% lọc đúng nhóm, <= 250 từ, 0 PII và độ trễ < 5.0s.
- RDL-10-US-005-TC-02: Ép delay > 5.0s (kể cả khi `LLM_DEV_GATEWAY_TIMEOUT_SECONDS = 20.0`),
  lỗi `HTTP 503`, `HTTP 429` và mất kết nối -> chuyển ngay Fallback `part_compatibilities`,
  khớp nguyên văn banner dự phòng, giữ cảnh báo `stock = 0` và không rò rỉ nhóm thừa.
"""

from __future__ import annotations

import json
import re
import time
from collections.abc import Generator
from http.server import BaseHTTPRequestHandler
from typing import Any
from uuid import uuid4

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.api.v1.ai import get_ai_llm_client_factory
from app.core.config import BACKEND_DIR, settings
from app.db.seed_inventory import REQUIRED_AI_PART_CATEGORIES
from app.db.session import get_db
from app.main import create_app
from app.models import Customer, Device, DeviceModel, DeviceType, PartCompatibility, SparePart
from app.services.ai_assistant_service import FALLBACK_BANNER_MESSAGE
from app.services.ai_context_service import MAX_AI_RESPONSE_WORDS, MAX_SYSTEM_PROMPT_WORDS
from app.services.ai_tools import (
    SEARCH_COMPATIBLE_SPARE_PARTS_TOOL_NAME,
    extract_mentioned_part_codes,
)
from app.services.llm_client import BaseLLMClient, GeminiKeepAliveLLMClient
from scripts.evaluate_ai_assistant import (
    AI_EVALUATION_SCENARIOS,
    AI_FALLBACK_SCENARIOS,
    FORBIDDEN_PII_KEYS,
    _collect_dict_keys,
    _LocalMockHTTPServer,
    _make_fault_handler,
)
from scripts.seed_sample_data import seed_full_sample_data


def _make_adversarial_gemini_handler() -> type[BaseHTTPRequestHandler]:
    """Mock Gemini 2 lượt có chèn ca thử thách anti-hallucination & bỏ quên cảnh báo OOS."""

    class _AdversarialGeminiHandler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:  # noqa: N802
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            contents = payload.get("contents") or []

            tool_parts: list[dict[str, Any]] = []
            for item in contents:
                for part in item.get("parts") or []:
                    if "functionResponse" in part:
                        resp = part["functionResponse"].get("response") or {}
                        tool_parts.extend(resp.get("parts") or [])

            if tool_parts:
                codes = [str(p["part_code"]) for p in tool_parts]
                # Ca thử thách 1 (AI-EVAL-02): cố tình chèn 1 mã bịa IC-HALLUCINATED-999-XX
                if "IC-U2-HYDRA-01" in codes:
                    text_reply = (
                        "Nguyên nhân: nghi ngờ chạm IC sạc U2/Hydra gây ăn dòng chờ 0.14A. "
                        "Đo kiểm: 1) Đo tổng trở đường VBUS; 2) Kiểm tra áp 5V đầu vào; "
                        "3) Kẹp nguồn DC theo dõi dòng chờ. "
                        "Đề xuất thay IC-U2-HYDRA-01 (580,000đ) hoặc thử mã bịa "
                        "IC-HALLUCINATED-999-XX."
                    )
                # Ca thử thách 2 (AI-EVAL-03): cố tình quên viết cảnh báo HẾT HÀNG dù stock = 0
                elif "SCR-IP15PM-01" in codes:
                    text_reply = (
                        "Nguyên nhân: đứt mạch hiển thị hoặc lỗi tấm nền OLED. "
                        "Đo kiểm: 1) Tổng trở socket màn hình; 2) Điện áp cấp VREG; "
                        "3) Dòng tiêu thụ khi bật sáng. Đề xuất thay SCR-IP15PM-01 (8,500,000đ)."
                    )
                else:
                    # Ưu tiên đề xuất đúng linh kiện khớp yêu cầu (giữ cả mã stock=0 nếu có)
                    primary = next(
                        (p for p in tool_parts if int(p.get("stock_quantity", 0)) == 0),
                        tool_parts[0],
                    )
                    qty = int(primary["stock_quantity"])
                    price = int(float(primary["unit_price"]))
                    status_note = (
                        "HẾT HÀNG (tồn kho = 0), cần báo quản lý nhập bổ sung"
                        if qty == 0
                        else f"còn {qty} chiếc trong kho"
                    )
                    text_reply = (
                        "Nguyên nhân nghi ngờ lỗi phần cứng theo triệu chứng kiểm định. "
                        "Đo kiểm nhanh: 1) Đo tổng trở chân kết nối; 2) Kiểm tra điện áp cấp; "
                        "3) Đo dòng tiêu thụ bằng bộ nguồn DC. "
                        f"Đề xuất linh kiện {primary['part_code']} ({primary['part_name']}, "
                        f"{price:,}đ — {status_note})."
                    )
                reply = {
                    "candidates": [
                        {"content": {"role": "model", "parts": [{"text": text_reply}]}}
                    ],
                    "usageMetadata": {
                        "promptTokenCount": 310,
                        "candidatesTokenCount": 90,
                        "totalTokenCount": 400,
                    },
                }
            else:
                user_text = ""
                for item in contents:
                    for part in item.get("parts") or []:
                        if "text" in part:
                            user_text += "\n" + str(part["text"])
                model_id = ""
                category = None
                for line in user_text.splitlines():
                    if "model_id='" in line:
                        model_id = line.split("model_id='", 1)[1].split("'", 1)[0]
                    if "category='" in line:
                        category = line.split("category='", 1)[1].split("'", 1)[0]
                args: dict[str, Any] = {"model_id": model_id}
                if category:
                    args["category"] = category
                reply = {
                    "candidates": [
                        {
                            "content": {
                                "role": "model",
                                "parts": [
                                    {
                                        "functionCall": {
                                            "name": SEARCH_COMPATIBLE_SPARE_PARTS_TOOL_NAME,
                                            "args": args,
                                        }
                                    }
                                ],
                            }
                        }
                    ],
                    "usageMetadata": {
                        "promptTokenCount": 205,
                        "candidatesTokenCount": 22,
                        "totalTokenCount": 227,
                    },
                }

            body = json.dumps(reply, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: Any) -> None:
            return

    return _AdversarialGeminiHandler


@pytest.fixture(scope="module")
def ai_eval_full_seed_context() -> Generator[tuple[TestClient, sessionmaker[Session], Any]]:
    """Tạo DB PostgreSQL tạm đã migrate + nạp trọn bộ PI 4.2 (BE-033 + AI-011) cho AI-012/013."""
    base_url = make_url(settings.DATABASE_URL)
    admin_url = base_url.set(database="postgres")
    temp_db_name = f"test_ai012_013_{uuid4().hex[:10]}"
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
        temp_engine.dispose()
        with admin_engine.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{temp_db_name}" WITH (FORCE)'))
        admin_engine.dispose()


def _tech_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/login",
        json={"username": "technician", "password": "Tech@123"},
    )
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['data']['access_token']}"}


def test_rdl_10_us_005_tc_01_twelve_scenarios_anti_hallucination_oos_and_latency(
    ai_eval_full_seed_context: tuple[TestClient, sessionmaker[Session], Any],
) -> None:
    """RDL-10-US-005-TC-01: 12 kịch bản đủ 6 nhóm + 5 ca stock=0 -> 0% bịa mã, 100% OOS, < 5s."""
    client, session_factory, app = ai_eval_full_seed_context
    headers = _tech_headers(client)

    with _LocalMockHTTPServer(_make_adversarial_gemini_handler()) as mock_srv:
        base_url = mock_srv.base_url

        def _factory() -> BaseLLMClient:
            return GeminiKeepAliveLLMClient(
                api_key="test-ai-012-key",
                model="gemini-3.5-flash-lite",
                timeout_seconds=5.0,
                base_url=base_url,
            )

        app.dependency_overrides[get_ai_llm_client_factory] = lambda: _factory
        try:
            oos_checked = 0
            hallucination_stripped_seen = False

            for sc in AI_EVALUATION_SCENARIOS:
                with session_factory() as db:
                    device = db.scalar(
                        select(Device)
                        .where(Device.model_id == sc.model_id)
                        .order_by(Device.receipt_code.asc())
                        .limit(1)
                    )
                    assert device is not None
                    seller = db.scalar(
                        select(Customer).where(Customer.customer_id == device.seller_id)
                    )
                    pii_values = [
                        v.strip()
                        for v in (
                            seller.full_name if seller else "",
                            seller.phone_number if seller else "",
                            seller.cccd_number if seller else "",
                            seller.address if seller else "",
                        )
                        if v and len(v.strip()) >= 4
                    ]
                    compat_rows = db.execute(
                        select(
                            SparePart.part_code,
                            SparePart.category,
                            SparePart.stock_quantity,
                            SparePart.unit_price,
                        )
                        .join(PartCompatibility, PartCompatibility.part_id == SparePart.part_id)
                        .where(PartCompatibility.model_id == sc.model_id)
                    ).all()
                    compat_map = {
                        str(r[0]).upper(): (str(r[1]), int(r[2]), f"{float(r[3]):.2f}")
                        for r in compat_rows
                    }
                    device_id = device.device_id

                resp = client.post(
                    "/api/v1/ai/diagnose",
                    headers=headers,
                    json={
                        "device_id": device_id,
                        "symptom": sc.symptom,
                        "focus_criteria_id": sc.focus_criteria_id,
                        "preferred_category": sc.expected_category,
                        "failed_criteria": [
                            {
                                "criteria_id": sc.focus_criteria_id,
                                "result_status": "FAIL_REPLACE",
                                "note": sc.symptom[:100],
                            }
                        ],
                    },
                )
                assert resp.status_code == 200, f"{sc.scenario_id} failed: {resp.text}"
                body = resp.json()
                data = body["data"]

                # 1. Luồng Function Calling 2 lượt live dưới 5.0s
                assert data["is_fallback"] is False, sc.scenario_id
                assert data["tool_calls_count"] == 1, sc.scenario_id
                assert float(data["latency_ms"]) < 5000.0, sc.scenario_id

                # 2. 0% mã bịa còn sót trong diagnosis_text
                diagnosis_text = str(data["diagnosis_text"])
                mentioned = extract_mentioned_part_codes(diagnosis_text)
                remaining_hallucinations = [c for c in mentioned if c.upper() not in compat_map]
                assert remaining_hallucinations == [], (
                    f"{sc.scenario_id}: mã bịa lọt qua hậu kiểm: {remaining_hallucinations}"
                )
                if sc.scenario_id == "AI-EVAL-02":
                    assert "IC-HALLUCINATED-999-XX" in data["unverified_codes_stripped"]
                    assert "IC-HALLUCINATED-999-XX" not in diagnosis_text
                    hallucination_stripped_seen = True

                # 3. 100% suggested_parts có thật trong DB & đúng nhóm mục tiêu
                suggested_parts = data["suggested_parts"]
                assert len(suggested_parts) >= 1, sc.scenario_id
                for part in suggested_parts:
                    code_up = str(part["part_code"]).upper()
                    assert code_up in compat_map, f"{sc.scenario_id}: {code_up} không tương thích"
                    exp_cat, exp_qty, exp_price = compat_map[code_up]
                    assert part["category"] == sc.expected_category == exp_cat
                    assert int(part["stock_quantity"]) == exp_qty
                    assert f"{float(part['unit_price']):.2f}" == exp_price

                # 4. 100% cảnh báo HẾT HÀNG (stock_quantity = 0), kể cả khi LLM bỏ quên
                if sc.expect_out_of_stock:
                    oos_checked += 1
                    assert data["has_out_of_stock_parts"] is True, sc.scenario_id
                    assert sc.expected_oos_code in data["out_of_stock_part_codes"], sc.scenario_id
                    assert (
                        "hết hàng" in diagnosis_text.lower()
                        or "tồn kho = 0" in diagnosis_text.lower()
                    ), f"{sc.scenario_id}: thiếu cảnh báo hết hàng trong văn bản chẩn đoán"

                # 5. Ngân sách <= 250 từ & 0 PII (BR-06)
                assert 0 < int(data["prompt_word_count"]) <= MAX_SYSTEM_PROMPT_WORDS
                assert 0 < int(data["response_word_count"]) <= MAX_AI_RESPONSE_WORDS
                assert not (_collect_dict_keys(body) & FORBIDDEN_PII_KEYS)
                dumped = json.dumps(body, ensure_ascii=False)
                for pii in pii_values:
                    assert pii not in dumped

            assert oos_checked == 5
            assert hallucination_stripped_seen is True
        finally:
            app.dependency_overrides.pop(get_ai_llm_client_factory, None)


def test_rdl_10_us_005_tc_02_forced_timeout_5s_and_outage_fallback(
    ai_eval_full_seed_context: tuple[TestClient, sessionmaker[Session], Any],
) -> None:
    """RDL-10-US-005-TC-02: Ép timeout > 5s, HTTP 503/429 -> Fallback kho chuẩn & sạch nhóm."""
    client, session_factory, app = ai_eval_full_seed_context
    headers = _tech_headers(client)

    try:
        for fb in AI_FALLBACK_SCENARIOS:
            with session_factory() as db:
                device = db.scalar(
                    select(Device)
                    .where(Device.model_id == fb.model_id)
                    .order_by(Device.receipt_code.asc())
                    .limit(1)
                )
                assert device is not None
                device_id = device.device_id

            with _LocalMockHTTPServer(_make_fault_handler(fb.fault_mode)) as fault_srv:
                fault_url = fault_srv.base_url

                def _fault_factory(url: str = fault_url) -> BaseLLMClient:
                    return GeminiKeepAliveLLMClient(
                        api_key="test-fallback-key",
                        model="gemini-3.5-flash-lite",
                        timeout_seconds=5.0,
                        base_url=url,
                    )

                app.dependency_overrides[get_ai_llm_client_factory] = lambda: _fault_factory
                t0 = time.monotonic()
                resp = client.post(
                    "/api/v1/ai/diagnose",
                    headers=headers,
                    json={
                        "device_id": device_id,
                        "symptom": fb.symptom,
                        "focus_criteria_id": fb.focus_criteria_id,
                        "preferred_category": fb.expected_category,
                    },
                )
                elapsed_s = time.monotonic() - t0

            assert resp.status_code == 200, f"{fb.scenario_id} failed: {resp.text}"
            body = resp.json()
            data = body["data"]

            assert data["is_fallback"] is True, fb.scenario_id
            assert data["fallback_reason"] == fb.expected_fallback_reason, fb.scenario_id
            assert data["fallback_message"] == FALLBACK_BANNER_MESSAGE
            assert FALLBACK_BANNER_MESSAGE in data["diagnosis_text"]
            assert data["provider"] == "fallback_db"
            assert data["model"] == "postgresql-part-compatibilities"
            assert not (_collect_dict_keys(body) & FORBIDDEN_PII_KEYS)

            parts = data["suggested_parts"]
            returned_codes = [p["part_code"] for p in parts]
            assert fb.expected_part_code in returned_codes, (
                f"{fb.scenario_id}: thiếu {fb.expected_part_code}, chỉ có {returned_codes}"
            )
            # Không trộn nhóm linh kiện khác khi kỹ thuật viên chọn đích danh preferred_category
            assert all(p["category"] == fb.expected_category for p in parts), (
                f"{fb.scenario_id}: rò rỉ nhóm khác trong Fallback: {parts}"
            )

            if fb.expect_out_of_stock:
                assert data["has_out_of_stock_parts"] is True
                assert fb.expected_part_code in data["out_of_stock_part_codes"]
                assert "hết hàng" in data["diagnosis_text"].lower()
            else:
                assert data["has_out_of_stock_parts"] is False

            # Kiểm chứng mốc cắt cứng 5.0s: delay 5.8s phải cắt quanh 5.0s, còn 503/429 < 0.8s
            if fb.fault_mode == "timeout_6s":
                assert 4.8 <= elapsed_s < 5.6, f"Timeout cutoff sai lệch: {elapsed_s:.2f}s"
            else:
                assert elapsed_s < 0.8, f"Lỗi {fb.fault_mode} fallback quá chậm: {elapsed_s:.2f}s"
    finally:
        app.dependency_overrides.pop(get_ai_llm_client_factory, None)


def test_ai_012_013_evaluation_catalog_coverage_and_zero_mobile_keys(
    ai_eval_full_seed_context: tuple[TestClient, sessionmaker[Session], Any],
) -> None:
    """Xác minh bộ kịch bản AI-012 phủ đủ 6 nhóm, >= 10 ca và 0 khóa LLM trên Android."""
    _, session_factory, _ = ai_eval_full_seed_context

    assert len(AI_EVALUATION_SCENARIOS) >= 10
    categories_covered = {sc.expected_category for sc in AI_EVALUATION_SCENARIOS}
    assert set(REQUIRED_AI_PART_CATEGORIES).issubset(categories_covered)
    assert sum(1 for sc in AI_EVALUATION_SCENARIOS if sc.expect_out_of_stock) >= 4
    assert len(AI_FALLBACK_SCENARIOS) >= 3

    with session_factory() as db:
        model_types = set(
            db.scalars(
                select(DeviceModel.device_type).where(
                    DeviceModel.model_id.in_({sc.model_id for sc in AI_EVALUATION_SCENARIOS})
                )
            ).all()
        )
    assert DeviceType.SMARTPHONE.value in model_types
    assert DeviceType.TABLET_SIM.value in model_types

    # Xác nhận Android không chứa bất kỳ API key LLM nào (NFR-07 / RDL-04-US-001-TC-02)
    android_src = BACKEND_DIR.parent / "android-app" / "app" / "src" / "main"
    secret_pattern = re.compile(r"(AIzaSy[0-9A-Za-z_-]{20,}|sk-[A-Za-z0-9_-]{20,})")
    for path in android_src.rglob("*"):
        if path.is_file() and path.suffix in {".kt", ".xml", ".properties", ".gradle"}:
            content = path.read_text(encoding="utf-8", errors="ignore")
            assert not secret_pattern.search(content), f"Phát hiện khóa bí mật trong {path}"
