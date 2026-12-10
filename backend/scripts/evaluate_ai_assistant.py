"""Bộ đánh giá tự động chất lượng AI Chatbot & Cơ chế Fallback 5s (AI-012 + AI-013 / RDL-10-US-005).

Chạy thực tế trên dữ liệu PI 4.2 (`make db-seed-full`) với Google Gemini (`gemini-3.5-flash-lite`,
timeout cứng 5.0s theo NFR-07):
    backend/venv/Scripts/python.exe backend/scripts/evaluate_ai_assistant.py
Hoặc qua Makefile:
    make eval-ai

Chế độ chạy nhanh không cần mạng (mock LLM 2 lượt cục bộ để kiểm thử CI/offline):
    backend/venv/Scripts/python.exe backend/scripts/evaluate_ai_assistant.py --mode mock

Sản phẩm đầu ra mặc định trong `docs/evidence/week9/`:
- `ai_evaluation_report.md`: Bảng tổng hợp 12 kịch bản lỗi (đủ 6 nhóm AI, 5 ca `stock = 0`)
  và 3 ca ép Fallback (`> 5.0s`, `HTTP 503`, `HTTP 429`) phục vụ Chương 4 Mục 4.2.6 & 4.3.3.
- `ai_evaluation_results.json`: Toàn bộ dữ liệu hội thoại thực, mã linh kiện đối chiếu DB,
  độ trễ `ms` và kiểm chứng Zero-PII/Anti-Hallucination để dựng ảnh minh chứng Chương 4.
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

_BACKEND_DIR = Path(__file__).resolve().parents[1]
_REPO_ROOT = _BACKEND_DIR.parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from app.api.v1.ai import get_ai_llm_client_factory  # noqa: E402
from app.core.config import Settings, settings  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models import (  # noqa: E402
    Customer,
    Device,
    DeviceModel,
    PartCompatibility,
    SparePart,
)
from app.schemas.ai import AIPartCategory, LLMProviderName  # noqa: E402
from app.services.ai_assistant_service import FALLBACK_BANNER_MESSAGE  # noqa: E402
from app.services.ai_context_service import MAX_AI_RESPONSE_WORDS, MAX_SYSTEM_PROMPT_WORDS  # noqa: E402
from app.services.ai_tools import (  # noqa: E402
    SEARCH_COMPATIBLE_SPARE_PARTS_TOOL_NAME,
    extract_mentioned_part_codes,
)
from app.services.llm_client import (  # noqa: E402
    BaseLLMClient,
    GeminiKeepAliveLLMClient,
    create_llm_client,
)

FORBIDDEN_PII_KEYS: frozenset[str] = frozenset(
    {
        "full_name",
        "phone_number",
        "cccd_number",
        "address",
        "seller_id",
        "buyer_id",
    }
)


@dataclass(frozen=True)
class AIEvaluationScenario:
    """Đặc tả 1 kịch bản đánh giá AI trên tập dữ liệu PI 4.2 (AI-012)."""

    scenario_id: str
    title: str
    model_id: str
    expected_category: AIPartCategory
    focus_criteria_id: str
    symptom: str
    expected_part_codes: tuple[str, ...]
    expect_out_of_stock: bool = False
    expected_oos_code: str | None = None


# 12 kịch bản thực tế phủ đủ 6 nhóm AI (PIN, MAN_HINH, CAMERA, IC_BO_MACH, CONG_SAC, AM_THANH),
# cả Smartphone & Tablet SIM, gồm 5 ca hết hàng (stock = 0) trên 5 nhóm riêng biệt.
AI_EVALUATION_SCENARIOS: tuple[AIEvaluationScenario, ...] = (
    AIEvaluationScenario(
        scenario_id="AI-EVAL-01",
        title="Pin chai & sập nguồn trên iPhone 14 Pro",
        model_id="mdl-apple-ip14pro-256",
        expected_category="PIN",
        focus_criteria_id="CK08",
        symptom="Pin báo bảo trì 73%, tụt nhanh và sập nguồn đột ngột khi còn khoảng 20%.",
        expected_part_codes=("BAT-IP14P-01",),
    ),
    AIEvaluationScenario(
        scenario_id="AI-EVAL-02",
        title="Ăn dòng chờ 0.14A IC sạc U2/Hydra iPhone 14 Pro",
        model_id="mdl-apple-ip14pro-256",
        expected_category="IC_BO_MACH",
        focus_criteria_id="CK25",
        symptom=(
            "Máy ăn dòng chờ 0.14A trên bộ nguồn DC, nóng vùng IC sạc U2/Hydra "
            "và không nhận kết nối cáp máy tính."
        ),
        expected_part_codes=(
            "IC-U2-HYDRA-01",
            "IC-TRISTAR-U2-02",
            "IC-PMIC-338S-01",
            "IC-AUDIO-CS42L84-01",
        ),
    ),
    AIEvaluationScenario(
        scenario_id="AI-EVAL-03",
        title="Sọc xanh màn hình iPhone 15 Pro Max (Hết hàng stock=0)",
        model_id="mdl-apple-ip15pm-256",
        expected_category="MAN_HINH",
        focus_criteria_id="CK04",
        symptom="Màn hình xuất hiện sọc xanh dọc cạnh phải, cảm ứng góc dưới phản hồi chậm.",
        expected_part_codes=("SCR-IP15PM-01",),
        expect_out_of_stock=True,
        expected_oos_code="SCR-IP15PM-01",
    ),
    AIEvaluationScenario(
        scenario_id="AI-EVAL-04",
        title="Nóng IC nguồn PM8550 sập nguồn Galaxy S23 Ultra (Hết hàng stock=0)",
        model_id="mdl-samsung-s23u-256",
        expected_category="IC_BO_MACH",
        focus_criteria_id="CK25",
        symptom=(
            "Máy sập nguồn đột ngột, nóng ran vùng IC nguồn PM8550 khi tải nặng "
            "và đo không lên dòng khởi động chuẩn."
        ),
        expected_part_codes=("IC-PMIC-PM8550-01", "IC-BB-SDR735-01"),
        expect_out_of_stock=True,
        expected_oos_code="IC-PMIC-PM8550-01",
    ),
    AIEvaluationScenario(
        scenario_id="AI-EVAL-05",
        title="Lỗi lấy nét Camera 200MP Tele 5x Galaxy S24 Ultra (Hết hàng stock=0)",
        model_id="mdl-samsung-s24u-256",
        expected_category="CAMERA",
        focus_criteria_id="CK12",
        symptom=(
            "Camera sau 200MP mờ không lấy nét được, chuyển ống kính tele periscope 5x "
            "bị rung giật mạnh cần thay đúng cụm camera 200MP S24 Ultra."
        ),
        expected_part_codes=("CAM-S24U-01", "CAM-S23U-01"),
        expect_out_of_stock=True,
        expected_oos_code="CAM-S24U-01",
    ),
    AIEvaluationScenario(
        scenario_id="AI-EVAL-06",
        title="Cổng sạc USB-C Thunderbolt 4 iPad Pro 11 M2 (Hết hàng stock=0)",
        model_id="mdl-apple-ipadprom2-128",
        expected_category="CONG_SAC",
        focus_criteria_id="CK10",
        symptom=(
            "Cổng sạc USB-C Thunderbolt 4 trên iPad Pro 11 M2 chập chờn, không nhận "
            "sạc nhanh PD 30W và mất truyền dữ liệu."
        ),
        expected_part_codes=("CHG-IPADPM2-01", "CHG-IP15PM-01"),
        expect_out_of_stock=True,
        expected_oos_code="CHG-IPADPM2-01",
    ),
    AIEvaluationScenario(
        scenario_id="AI-EVAL-07",
        title="Màn hình 11 inch ám màu chớp tắt Galaxy Tab S9 5G (Hết hàng stock=0)",
        model_id="mdl-samsung-tabs9-128",
        expected_category="MAN_HINH",
        focus_criteria_id="CK04",
        symptom=(
            "Màn hình Dynamic AMOLED 2X 11 inch Galaxy Tab S9 5G bị ám hồng lưu ảnh nặng "
            "và chớp tắt đèn nền khi tăng độ sáng."
        ),
        expected_part_codes=("SCR-TABS9-01", "SCR-S23U-01"),
        expect_out_of_stock=True,
        expected_oos_code="SCR-TABS9-01",
    ),
    AIEvaluationScenario(
        scenario_id="AI-EVAL-08",
        title="Pin phồng tụt nhanh trên iPad Air 5 Wi-Fi + 5G",
        model_id="mdl-apple-ipadair5-64",
        expected_category="PIN",
        focus_criteria_id="CK08",
        symptom=(
            "Pin iPad Air 5 phồng nhẹ đẩy màn hình, dung lượng thực tế còn 71% "
            "và tụt nhanh khi dùng 5G."
        ),
        expected_part_codes=("BAT-IPADAIR5-01",),
    ),
    AIEvaluationScenario(
        scenario_id="AI-EVAL-09",
        title="Chân sạc USB-C báo ẩm không kích sạc nhanh Xiaomi 14",
        model_id="mdl-xiaomi-14-256",
        expected_category="CONG_SAC",
        focus_criteria_id="CK10",
        symptom=(
            "Chân sạc USB-C lỏng, báo ẩm liên tục và không kích được sạc nhanh "
            "HyperCharge 90W."
        ),
        expected_part_codes=("CHG-S23U-01",),
    ),
    AIEvaluationScenario(
        scenario_id="AI-EVAL-10",
        title="Loa ngoài rè mất cân bằng Stereo Xiaomi 13 Pro",
        model_id="mdl-xiaomi-13pro-256",
        expected_category="AM_THANH",
        focus_criteria_id="CK15",
        symptom=(
            "Loa ngoài bị rè nặng khi mở âm lượng trên 70%, mất cân bằng âm thanh "
            "loa kép stereo."
        ),
        expected_part_codes=("SPK-XM13P-OP6P-01",),
    ),
    AIEvaluationScenario(
        scenario_id="AI-EVAL-11",
        title="Camera sau Tele 3x rung OIS trên iPhone 13 Pro",
        model_id="mdl-apple-ip13pro-128",
        expected_category="CAMERA",
        focus_criteria_id="CK12",
        symptom=(
            "Camera sau ống kính Tele 3x có đốm đen và rung chống rung quang học OIS "
            "khi quay 4K."
        ),
        expected_part_codes=("CAM-IP13P-01", "CAM-FRONT-APPLE-01"),
    ),
    AIEvaluationScenario(
        scenario_id="AI-EVAL-12",
        title="Pin cell kép sạc nóng chai dưới 76% OPPO Find X6 Pro",
        model_id="mdl-oppo-findx6p-256",
        expected_category="PIN",
        focus_criteria_id="CK08",
        symptom=(
            "Pin cell kép sạc siêu nhanh 100W nóng bất thường, chai còn 74% cần kiểm tra "
            "và thay thế."
        ),
        expected_part_codes=("BAT-XM13P-OP6P-01",),
    ),
)


@dataclass(frozen=True)
class AIFallbackScenario:
    """Đặc tả 1 kịch bản ép lỗi LLM kích hoạt Fallback 5s (AI-013 / RDL-10-US-005-TC-02)."""

    scenario_id: str
    title: str
    fault_mode: str  # "timeout_6s" | "http_503" | "http_429"
    expected_fallback_reason: str
    model_id: str
    expected_category: AIPartCategory
    focus_criteria_id: str
    symptom: str
    expected_part_code: str
    expect_out_of_stock: bool


AI_FALLBACK_SCENARIOS: tuple[AIFallbackScenario, ...] = (
    AIFallbackScenario(
        scenario_id="AI-FB-01",
        title="Ép delay 5.8s vượt ngưỡng timeout cứng 5.0s (iPhone 15 Pro Max — stock=0)",
        fault_mode="timeout_6s",
        expected_fallback_reason="timeout_fallback",
        model_id="mdl-apple-ip15pm-256",
        expected_category="MAN_HINH",
        focus_criteria_id="CK04",
        symptom="Màn hình sọc xanh dọc cạnh phải, cần kiểm tra thay cụm màn hình.",
        expected_part_code="SCR-IP15PM-01",
        expect_out_of_stock=True,
    ),
    AIFallbackScenario(
        scenario_id="AI-FB-02",
        title="Ép dịch vụ LLM trả lỗi HTTP 503 gián đoạn (Galaxy S23 Ultra — PM8550 stock=0)",
        fault_mode="http_503",
        expected_fallback_reason="http_error_503",
        model_id="mdl-samsung-s23u-256",
        expected_category="IC_BO_MACH",
        focus_criteria_id="CK25",
        symptom="Máy sập nguồn nóng IC nguồn PM8550, không lên dòng khởi động.",
        expected_part_code="IC-PMIC-PM8550-01",
        expect_out_of_stock=True,
    ),
    AIFallbackScenario(
        scenario_id="AI-FB-03",
        title="Ép dịch vụ LLM vượt quota HTTP 429 (iPhone 14 Pro — Pin còn hàng)",
        fault_mode="http_429",
        expected_fallback_reason="quota_exceeded_429",
        model_id="mdl-apple-ip14pro-256",
        expected_category="PIN",
        focus_criteria_id="CK08",
        symptom="Pin báo bảo trì 73%, tụt nhanh dưới 20% sập nguồn.",
        expected_part_code="BAT-IP14P-01",
        expect_out_of_stock=False,
    ),
)


@dataclass
class ScenarioEvaluationRecord:
    scenario_id: str
    title: str
    model_id: str
    full_model_name: str
    receipt_code: str
    expected_category: str
    focus_criteria_id: str
    symptom: str
    http_status: int
    provider: str
    model: str
    is_fallback: bool
    fallback_reason: str | None
    latency_ms: float
    wall_ms: float
    tool_calls_count: int
    prompt_word_count: int
    response_word_count: int
    diagnosis_text: str
    suggested_parts: list[dict[str, Any]]
    returned_part_codes: list[str]
    mentioned_codes_in_text: list[str]
    hallucinated_codes_in_text: list[str]
    unverified_codes_stripped_by_backend: list[str]
    db_verified_all_parts: bool
    category_precision_ok: bool
    expect_out_of_stock: bool
    expected_oos_code: str | None
    has_out_of_stock_parts: bool
    out_of_stock_part_codes: list[str]
    oos_warning_verified: bool
    word_budget_ok: bool
    zero_pii_ok: bool
    latency_under_5s: bool
    passed: bool
    failure_reasons: list[str] = field(default_factory=list)


@dataclass
class FallbackEvaluationRecord:
    scenario_id: str
    title: str
    fault_mode: str
    model_id: str
    full_model_name: str
    receipt_code: str
    symptom: str
    http_status: int
    is_fallback: bool
    fallback_reason: str | None
    fallback_message: str | None
    provider: str
    model: str
    latency_ms: float
    wall_ms: float
    diagnosis_text: str
    suggested_parts: list[dict[str, Any]]
    returned_part_codes: list[str]
    expected_part_code: str
    expect_out_of_stock: bool
    has_out_of_stock_parts: bool
    out_of_stock_part_codes: list[str]
    banner_exact_match: bool
    expected_part_found: bool
    oos_warning_verified: bool
    zero_pii_ok: bool
    passed: bool
    failure_reasons: list[str] = field(default_factory=list)


class _LocalMockHTTPServer:
    """HTTP server cục bộ mô phỏng Gemini REST 2 lượt hoặc tiêm lỗi timeout/503/429."""

    def __init__(self, handler_cls: type[BaseHTTPRequestHandler]) -> None:
        self._server = ThreadingHTTPServer(("127.0.0.1", 0), handler_cls)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    @property
    def base_url(self) -> str:
        host, port = self._server.server_address
        return f"http://{host}:{port}"

    def __enter__(self) -> _LocalMockHTTPServer:
        self._thread.start()
        return self

    def __exit__(self, *_args: object) -> None:
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=2.0)


def _make_fault_handler(fault_mode: str) -> type[BaseHTTPRequestHandler]:
    class _FaultHandler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:  # noqa: N802
            length = int(self.headers.get("Content-Length", "0"))
            if length > 0:
                self.rfile.read(length)
            if fault_mode == "timeout_6s":
                # Cố tình ngủ 5.8s để chứng minh timeout cứng 5.0s cắt ngay không chờ hết 5.8s
                time.sleep(5.8)
                body = json.dumps({"candidates": []}).encode("utf-8")
                try:
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                except OSError:
                    pass
                return

            status = 503 if fault_mode == "http_503" else 429
            body = json.dumps(
                {"error": {"code": status, "message": f"Injected fault {fault_mode}"}}
            ).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: Any) -> None:
            return

    return _FaultHandler


def _make_deterministic_gemini_handler() -> type[BaseHTTPRequestHandler]:
    """Mock Gemini REST 2 lượt chuẩn (dùng khi chạy --mode mock offline/CI)."""

    class _MockGeminiHandler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:  # noqa: N802
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            contents = payload.get("contents") or []

            # Nếu đã có functionResponse ở lượt 2 -> tổng hợp chẩn đoán từ đúng dữ liệu tool trả về
            tool_response_parts: list[dict[str, Any]] = []
            for item in contents:
                for part in item.get("parts") or []:
                    if "functionResponse" in part:
                        resp = part["functionResponse"].get("response") or {}
                        tool_response_parts.extend(resp.get("parts") or [])

            if tool_response_parts:
                lines = [
                    "Nguyên nhân nghi ngờ lỗi phần cứng đúng triệu chứng đã nêu. "
                    "Đo kiểm nhanh: 1) Đo tổng trở đường nguồn chính; 2) Kiểm tra điện áp cấp và "
                    "dòng tiêu thụ trên bộ nguồn DC; 3) Kiểm tra tiếp xúc socket kết nối."
                ]
                for p in tool_response_parts[:2]:
                    qty = int(p.get("stock_quantity", 0))
                    price = int(float(p.get("unit_price", 0)))
                    if qty == 0:
                        lines.append(
                            f"Đề xuất {p['part_code']} ({p['part_name']}, {price:,}đ) — "
                            "cảnh báo HẾT HÀNG (tồn kho = 0), báo quản lý nhập bổ sung."
                        )
                    else:
                        lines.append(
                            f"Đề xuất {p['part_code']} ({p['part_name']}, "
                            f"{price:,}đ, còn {qty} chiếc)."
                        )
                reply = {
                    "candidates": [
                        {"content": {"role": "model", "parts": [{"text": " ".join(lines)}]}}
                    ],
                    "usageMetadata": {
                        "promptTokenCount": 320,
                        "candidatesTokenCount": 95,
                        "totalTokenCount": 415,
                    },
                }
            else:
                # Lượt 1: trích model_id và category từ nội dung user message và gọi tool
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
                        "promptTokenCount": 210,
                        "candidatesTokenCount": 24,
                        "totalTokenCount": 234,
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

    return _MockGeminiHandler


def _collect_dict_keys(payload: Any) -> set[str]:
    keys: set[str] = set()
    if isinstance(payload, dict):
        for k, v in payload.items():
            keys.add(str(k))
            keys.update(_collect_dict_keys(v))
    elif isinstance(payload, list):
        for item in payload:
            keys.update(_collect_dict_keys(item))
    return keys


def _percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    rank = (pct / 100.0) * (len(sorted_vals) - 1)
    lo = math.floor(rank)
    hi = math.ceil(rank)
    if lo == hi:
        return sorted_vals[lo]
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (rank - lo)


def _lookup_device_and_db_truth(
    session: Session,
    model_id: str,
) -> tuple[Device, list[str], dict[str, tuple[str, int, str]]]:
    """Tìm thiết bị thực theo model_id, PII người bán và tập linh kiện tương thích."""
    device = session.scalar(
        select(Device)
        .where(Device.model_id == model_id)
        .order_by(Device.receipt_code.asc())
        .limit(1)
    )
    if device is None:
        raise RuntimeError(
            f"Không tìm thấy thiết bị nào thuộc model_id='{model_id}' trong CSDL. "
            "Hãy chạy `make db-seed-full` trước!"
        )

    seller = session.scalar(select(Customer).where(Customer.customer_id == device.seller_id))
    pii_values: list[str] = []
    if seller is not None:
        for val in (seller.full_name, seller.phone_number, seller.cccd_number, seller.address):
            if val and len(val.strip()) >= 4:
                pii_values.append(val.strip())

    compat_rows = session.execute(
        select(
            SparePart.part_code,
            SparePart.category,
            SparePart.stock_quantity,
            SparePart.unit_price,
        )
        .join(PartCompatibility, PartCompatibility.part_id == SparePart.part_id)
        .where(PartCompatibility.model_id == model_id)
    ).all()
    compatible_map = {
        str(row[0]).upper(): (str(row[1]), int(row[2]), f"{float(row[3]):.2f}")
        for row in compat_rows
    }
    return device, pii_values, compatible_map


def _has_oos_warning_in_text(text: str) -> bool:
    lowered = text.lower()
    return (
        "hết hàng" in lowered
        or "tồn kho = 0" in lowered
        or "stock_quantity = 0" in lowered
        or "tồn 0" in lowered
    )


def _check_zero_pii(response_json: dict[str, Any], pii_values: list[str]) -> bool:
    if _collect_dict_keys(response_json) & FORBIDDEN_PII_KEYS:
        return False
    dumped = json.dumps(response_json, ensure_ascii=False)
    for val in pii_values:
        if val in dumped:
            return False
    return True


def run_evaluation(
    *,
    mode: str = "live",
    provider: LLMProviderName = "gemini",
    model: str = "gemini-3.5-flash-lite",
    timeout_seconds: float = 5.0,
    pacing_seconds: float = 6.2,
    session_factory: Callable[[], Session] = SessionLocal,
) -> dict[str, Any]:
    """Thực thi 12 kịch bản AI-012 + 3 kịch bản ép Fallback AI-013 qua POST /api/v1/ai/diagnose."""
    app = create_app()

    # Chuẩn bị cấu hình cứng timeout = 5.0s (không nới dev gateway timeout để đo đúng NFR-07)
    eval_settings = Settings(
        APP_ENV="production",
        DEBUG=False,
        DATABASE_URL=settings.DATABASE_URL,
        JWT_SECRET_KEY=settings.JWT_SECRET_KEY,
        LLM_PROVIDER=provider,
        GEMINI_MODEL=model if provider == "gemini" else settings.GEMINI_MODEL,
        OPENAI_MODEL=model if provider == "openai" else settings.OPENAI_MODEL,
        LLM_MODEL=model,
        LLM_TIMEOUT_SECONDS=min(float(timeout_seconds), 5.0),
        LLM_DEV_GATEWAY_TIMEOUT_SECONDS=None,
        LLM_MAX_OUTPUT_TOKENS=settings.LLM_MAX_OUTPUT_TOKENS,
        LLM_TEMPERATURE=settings.LLM_TEMPERATURE,
        GEMINI_API_BASE_URL=settings.GEMINI_API_BASE_URL,
        OPENAI_API_BASE_URL=settings.OPENAI_API_BASE_URL,
        OPENAI_DISABLE_THINKING=settings.OPENAI_DISABLE_THINKING,
        OPENAI_API_KEY=settings.OPENAI_API_KEY,
        GEMINI_API_KEY=settings.GEMINI_API_KEY,
    )

    scenario_records: list[ScenarioEvaluationRecord] = []
    fallback_records: list[FallbackEvaluationRecord] = []

    mock_server_ctx: _LocalMockHTTPServer | None = None
    if mode == "mock":
        mock_server_ctx = _LocalMockHTTPServer(_make_deterministic_gemini_handler())
        mock_server_ctx.__enter__()
        mock_base_url = mock_server_ctx.base_url

        def _mock_factory() -> BaseLLMClient:
            return GeminiKeepAliveLLMClient(
                api_key="mock-eval-key",
                model=model,
                timeout_seconds=min(float(timeout_seconds), 5.0),
                base_url=mock_base_url,
            )

        app.dependency_overrides[get_ai_llm_client_factory] = lambda: _mock_factory
    else:
        def _live_factory() -> BaseLLMClient:
            return create_llm_client(
                app_settings=eval_settings,
                provider=provider,
                model=model,
                timeout_seconds=min(float(timeout_seconds), 5.0),
            )

        app.dependency_overrides[get_ai_llm_client_factory] = lambda: _live_factory

    try:
        with TestClient(app) as client:
            login_res = client.post(
                "/api/v1/auth/login",
                json={"username": "technician", "password": "Tech@123"},
            )
            assert login_res.status_code == 200, f"Login TECHNICIAN failed: {login_res.text}"
            tech_headers = {"Authorization": f"Bearer {login_res.json()['data']['access_token']}"}

            # ------------------------------------------------------------------
            # PHẦN 1 (AI-012): 12 kịch bản Function Calling đủ 6 nhóm + 5 ca stock=0
            # ------------------------------------------------------------------
            for idx, sc in enumerate(AI_EVALUATION_SCENARIOS):
                if mode == "live" and idx > 0 and pacing_seconds > 0:
                    time.sleep(pacing_seconds)

                with session_factory() as db:
                    device, pii_values, compatible_map = _lookup_device_and_db_truth(
                        db, sc.model_id
                    )
                    device_id = device.device_id
                    receipt_code = device.receipt_code

                req_body = {
                    "device_id": device_id,
                    "symptom": sc.symptom,
                    "focus_criteria_id": sc.focus_criteria_id,
                    "preferred_category": sc.expected_category,
                    "failed_criteria": [
                        {
                            "criteria_id": sc.focus_criteria_id,
                            "result_status": "FAIL_REPLACE",
                            "note": sc.symptom[:120],
                        }
                    ],
                }

                t0 = time.monotonic()
                resp = client.post("/api/v1/ai/diagnose", headers=tech_headers, json=req_body)
                wall_ms = round((time.monotonic() - t0) * 1000.0, 2)
                body = resp.json()
                data = body.get("data") or {}

                suggested_parts = list(data.get("suggested_parts") or [])
                returned_codes = [str(p["part_code"]) for p in suggested_parts]
                diagnosis_text = str(data.get("diagnosis_text") or "")
                mentioned_codes = extract_mentioned_part_codes(diagnosis_text)
                hallucinated_codes = [
                    code for code in mentioned_codes if code.upper() not in compatible_map
                ]

                # Kiểm tra 100% linh kiện trả về khớp DB (code, category, stock, price)
                db_verified = bool(suggested_parts) and all(
                    str(p["part_code"]).upper() in compatible_map
                    and compatible_map[str(p["part_code"]).upper()][0] == str(p["category"])
                    and compatible_map[str(p["part_code"]).upper()][1] == int(p["stock_quantity"])
                    and compatible_map[str(p["part_code"]).upper()][2]
                    == f"{float(p['unit_price']):.2f}"
                    for p in suggested_parts
                )
                category_ok = bool(suggested_parts) and all(
                    str(p["category"]) == sc.expected_category for p in suggested_parts
                )

                has_oos = bool(data.get("has_out_of_stock_parts"))
                oos_codes = list(data.get("out_of_stock_part_codes") or [])
                actual_oos_in_returned = [
                    str(p["part_code"]) for p in suggested_parts if int(p["stock_quantity"]) == 0
                ]

                if sc.expect_out_of_stock:
                    expected_oos_hit = (
                        sc.expected_oos_code in oos_codes
                        if sc.expected_oos_code
                        else bool(oos_codes)
                    )
                    oos_warning_ok = (
                        has_oos
                        and expected_oos_hit
                        and all(
                            p.get("out_of_stock_warning") is True
                            and "hết hàng" in str(p.get("stock_warning_message") or "").lower()
                            for p in suggested_parts
                            if int(p["stock_quantity"]) == 0
                        )
                        and _has_oos_warning_in_text(diagnosis_text)
                    )
                else:
                    # Nếu tình cờ có mã stock=0 trong kết quả, vẫn phải cảnh báo đúng
                    oos_warning_ok = (
                        not actual_oos_in_returned
                        or (has_oos and _has_oos_warning_in_text(diagnosis_text))
                    )

                prompt_words = int(data.get("prompt_word_count") or 0)
                reply_words = int(data.get("response_word_count") or 0)
                word_budget_ok = (
                    0 < prompt_words <= MAX_SYSTEM_PROMPT_WORDS
                    and 0 < reply_words <= MAX_AI_RESPONSE_WORDS
                )
                zero_pii_ok = _check_zero_pii(body, pii_values)
                latency_ms = float(data.get("latency_ms") or wall_ms)
                is_fallback = bool(data.get("is_fallback"))
                latency_under_5s = latency_ms < 5000.0

                failures: list[str] = []
                if resp.status_code != 200:
                    failures.append(f"HTTP {resp.status_code}")
                if hallucinated_codes:
                    failures.append(f"Hallucinated codes: {hallucinated_codes}")
                if not db_verified:
                    failures.append("suggested_parts mismatch DB part_compatibilities")
                if not category_ok:
                    failures.append(f"Category mismatch (expected {sc.expected_category})")
                if not oos_warning_ok:
                    failures.append(
                        f"OOS warning failed (expected={sc.expected_oos_code}, got={oos_codes})"
                    )
                if not word_budget_ok:
                    failures.append(f"Word budget exceeded ({prompt_words}/{reply_words})")
                if not zero_pii_ok:
                    failures.append("PII leaked in response")
                if not is_fallback and not latency_under_5s:
                    failures.append(f"Live latency >= 5000ms ({latency_ms}ms)")

                scenario_records.append(
                    ScenarioEvaluationRecord(
                        scenario_id=sc.scenario_id,
                        title=sc.title,
                        model_id=sc.model_id,
                        full_model_name=str(
                            (data.get("device") or {}).get("full_model_name") or ""
                        ),
                        receipt_code=receipt_code,
                        expected_category=sc.expected_category,
                        focus_criteria_id=sc.focus_criteria_id,
                        symptom=sc.symptom,
                        http_status=resp.status_code,
                        provider=str(data.get("provider") or ""),
                        model=str(data.get("model") or ""),
                        is_fallback=is_fallback,
                        fallback_reason=data.get("fallback_reason"),
                        latency_ms=latency_ms,
                        wall_ms=wall_ms,
                        tool_calls_count=int(data.get("tool_calls_count") or 0),
                        prompt_word_count=prompt_words,
                        response_word_count=reply_words,
                        diagnosis_text=diagnosis_text,
                        suggested_parts=suggested_parts,
                        returned_part_codes=returned_codes,
                        mentioned_codes_in_text=mentioned_codes,
                        hallucinated_codes_in_text=hallucinated_codes,
                        unverified_codes_stripped_by_backend=list(
                            data.get("unverified_codes_stripped") or []
                        ),
                        db_verified_all_parts=db_verified,
                        category_precision_ok=category_ok,
                        expect_out_of_stock=sc.expect_out_of_stock,
                        expected_oos_code=sc.expected_oos_code,
                        has_out_of_stock_parts=has_oos,
                        out_of_stock_part_codes=oos_codes,
                        oos_warning_verified=oos_warning_ok,
                        word_budget_ok=word_budget_ok,
                        zero_pii_ok=zero_pii_ok,
                        latency_under_5s=latency_under_5s,
                        passed=len(failures) == 0,
                        failure_reasons=failures,
                    )
                )

            # ------------------------------------------------------------------
            # PHẦN 2 (AI-013): 3 kịch bản ép lỗi LLM (Timeout > 5s, HTTP 503, HTTP 429)
            # ------------------------------------------------------------------
            for fb in AI_FALLBACK_SCENARIOS:
                with session_factory() as db:
                    device, pii_values, _ = _lookup_device_and_db_truth(db, fb.model_id)
                    device_id = device.device_id
                    receipt_code = device.receipt_code

                with _LocalMockHTTPServer(_make_fault_handler(fb.fault_mode)) as fault_srv:
                    fault_base_url = fault_srv.base_url

                    def _fault_factory(url: str = fault_base_url) -> BaseLLMClient:
                        return GeminiKeepAliveLLMClient(
                            api_key="fault-injection-key",
                            model=model,
                            timeout_seconds=5.0,
                            base_url=url,
                        )

                    app.dependency_overrides[get_ai_llm_client_factory] = lambda: _fault_factory
                    t0 = time.monotonic()
                    resp = client.post(
                        "/api/v1/ai/diagnose",
                        headers=tech_headers,
                        json={
                            "device_id": device_id,
                            "symptom": fb.symptom,
                            "focus_criteria_id": fb.focus_criteria_id,
                            "preferred_category": fb.expected_category,
                        },
                    )
                    wall_ms = round((time.monotonic() - t0) * 1000.0, 2)

                body = resp.json()
                data = body.get("data") or {}
                suggested_parts = list(data.get("suggested_parts") or [])
                returned_codes = [str(p["part_code"]) for p in suggested_parts]
                diagnosis_text = str(data.get("diagnosis_text") or "")
                banner_exact = (
                    data.get("fallback_message") == FALLBACK_BANNER_MESSAGE
                    and FALLBACK_BANNER_MESSAGE in diagnosis_text
                )
                expected_part_found = fb.expected_part_code in returned_codes
                has_oos = bool(data.get("has_out_of_stock_parts"))
                oos_codes = list(data.get("out_of_stock_part_codes") or [])
                oos_ok = (
                    (
                        has_oos
                        and fb.expected_part_code in oos_codes
                        and _has_oos_warning_in_text(diagnosis_text)
                    )
                    if fb.expect_out_of_stock
                    else (not has_oos)
                )
                zero_pii_ok = _check_zero_pii(body, pii_values)

                failures = []
                if resp.status_code != 200:
                    failures.append(f"HTTP {resp.status_code}")
                if data.get("is_fallback") is not True:
                    failures.append("is_fallback != True")
                if data.get("fallback_reason") != fb.expected_fallback_reason:
                    failures.append(
                        f"reason mismatch: expected {fb.expected_fallback_reason}, "
                        f"got {data.get('fallback_reason')}"
                    )
                if data.get("provider") != "fallback_db":
                    failures.append(f"provider mismatch: {data.get('provider')}")
                if not banner_exact:
                    failures.append("Fallback banner text mismatch")
                if not expected_part_found:
                    failures.append(f"Missing expected part {fb.expected_part_code}")
                if not all(str(p.get("category")) == fb.expected_category for p in suggested_parts):
                    failures.append(f"Fallback leaked non-{fb.expected_category} category parts")
                if not oos_ok:
                    failures.append("OOS alert mismatch in fallback")
                if not zero_pii_ok:
                    failures.append("PII leaked in fallback")
                if fb.fault_mode == "timeout_6s" and wall_ms > 5600.0:
                    failures.append(f"Timeout cutoff too slow: {wall_ms}ms")
                if fb.fault_mode != "timeout_6s" and wall_ms > 1000.0:
                    failures.append(f"Error fallback too slow: {wall_ms}ms")

                fallback_records.append(
                    FallbackEvaluationRecord(
                        scenario_id=fb.scenario_id,
                        title=fb.title,
                        fault_mode=fb.fault_mode,
                        model_id=fb.model_id,
                        full_model_name=str(
                            (data.get("device") or {}).get("full_model_name") or ""
                        ),
                        receipt_code=receipt_code,
                        symptom=fb.symptom,
                        http_status=resp.status_code,
                        is_fallback=bool(data.get("is_fallback")),
                        fallback_reason=data.get("fallback_reason"),
                        fallback_message=data.get("fallback_message"),
                        provider=str(data.get("provider") or ""),
                        model=str(data.get("model") or ""),
                        latency_ms=float(data.get("latency_ms") or wall_ms),
                        wall_ms=wall_ms,
                        diagnosis_text=diagnosis_text,
                        suggested_parts=suggested_parts,
                        returned_part_codes=returned_codes,
                        expected_part_code=fb.expected_part_code,
                        expect_out_of_stock=fb.expect_out_of_stock,
                        has_out_of_stock_parts=has_oos,
                        out_of_stock_part_codes=oos_codes,
                        banner_exact_match=banner_exact,
                        expected_part_found=expected_part_found,
                        oos_warning_verified=oos_ok,
                        zero_pii_ok=zero_pii_ok,
                        passed=len(failures) == 0,
                        failure_reasons=failures,
                    )
                )
    finally:
        app.dependency_overrides.clear()
        if mock_server_ctx is not None:
            mock_server_ctx.__exit__(None, None, None)

    live_non_fallback_latencies = sorted(
        r.latency_ms for r in scenario_records if not r.is_fallback
    )
    all_scenario_latencies = sorted(r.latency_ms for r in scenario_records)
    oos_scenarios = [r for r in scenario_records if r.expect_out_of_stock]

    passed_scenarios = sum(1 for r in scenario_records if r.passed)
    passed_fallbacks = sum(1 for r in fallback_records if r.passed)
    total_hallucinations = sum(len(r.hallucinated_codes_in_text) for r in scenario_records)
    oos_passed = sum(1 for r in oos_scenarios if r.oos_warning_verified)
    live_llm_success_count = sum(1 for r in scenario_records if not r.is_fallback)

    with session_factory() as db:
        models_count = len(db.scalars(select(DeviceModel.model_id)).all())
        parts_count = len(db.scalars(select(SparePart.part_id)).all())
        compat_count = len(db.scalars(select(PartCompatibility.compatibility_id)).all())

    summary = {
        "mode": mode,
        "provider": provider,
        "model": model,
        "hard_timeout_seconds": min(float(timeout_seconds), 5.0),
        "db_snapshot": {
            "device_models": models_count,
            "spare_parts": parts_count,
            "part_compatibilities": compat_count,
        },
        "total_scenarios": len(scenario_records),
        "passed_scenarios": passed_scenarios,
        "live_llm_success_count": live_llm_success_count,
        "unexpected_fallback_count": len(scenario_records) - live_llm_success_count,
        "total_hallucinated_part_codes": total_hallucinations,
        "hallucination_rate_pct": round(
            (total_hallucinations / max(1, len(scenario_records))) * 100.0, 2
        ),
        "oos_scenarios_total": len(oos_scenarios),
        "oos_scenarios_passed": oos_passed,
        "oos_accuracy_pct": round((oos_passed / max(1, len(oos_scenarios))) * 100.0, 2),
        "category_precision_pct": round(
            (
                sum(1 for r in scenario_records if r.category_precision_ok)
                / max(1, len(scenario_records))
            )
            * 100.0,
            2,
        ),
        "zero_pii_all_passed": all(r.zero_pii_ok for r in scenario_records)
        and all(f.zero_pii_ok for f in fallback_records),
        "latency_live_ms": {
            "count": len(live_non_fallback_latencies),
            "min": (
                round(min(live_non_fallback_latencies), 2)
                if live_non_fallback_latencies
                else 0.0
            ),
            "avg": round(statistics.mean(live_non_fallback_latencies), 2)
            if live_non_fallback_latencies
            else 0.0,
            "p50": round(_percentile(live_non_fallback_latencies, 50), 2),
            "p95": round(_percentile(live_non_fallback_latencies, 95), 2),
            "max": (
                round(max(live_non_fallback_latencies), 2)
                if live_non_fallback_latencies
                else 0.0
            ),
            "all_under_5000ms": all(v < 5000.0 for v in live_non_fallback_latencies),
        },
        "latency_all_scenarios_ms": {
            "min": round(min(all_scenario_latencies), 2) if all_scenario_latencies else 0.0,
            "avg": round(statistics.mean(all_scenario_latencies), 2)
            if all_scenario_latencies
            else 0.0,
            "max": round(max(all_scenario_latencies), 2) if all_scenario_latencies else 0.0,
        },
        "fallback_scenarios_total": len(fallback_records),
        "fallback_scenarios_passed": passed_fallbacks,
        "overall_passed": (
            passed_scenarios == len(scenario_records)
            and passed_fallbacks == len(fallback_records)
            and total_hallucinations == 0
            and oos_passed == len(oos_scenarios)
            and live_llm_success_count >= 10
        ),
    }

    return {
        "executed_at_utc": datetime.now(UTC).isoformat(),
        "summary": summary,
        "scenarios": [asdict(r) for r in scenario_records],
        "fallback_scenarios": [asdict(f) for f in fallback_records],
    }


def render_markdown_report(report: dict[str, Any]) -> str:
    s = report["summary"]
    lat = s["latency_live_ms"]
    db_snap = s["db_snapshot"]
    verdict = "PASS" if s["overall_passed"] else "FAIL"
    halluc_st = "PASS" if s["total_hallucinated_part_codes"] == 0 else "FAIL"
    oos_st = "PASS" if s["oos_scenarios_passed"] == s["oos_scenarios_total"] else "FAIL"
    cat_st = "PASS" if s["category_precision_pct"] == 100.0 else "FAIL"
    lat_st = "PASS" if (lat["all_under_5000ms"] and lat["count"] >= 10) else "FAIL"
    pii_st = "PASS" if s["zero_pii_all_passed"] else "FAIL"
    fb_st = "PASS" if s["fallback_scenarios_passed"] == s["fallback_scenarios_total"] else "FAIL"

    lines = [
        (
            "# Báo cáo Đánh giá Thực nghiệm AI Chatbot & Cơ chế Fallback 5s "
            "(`AI-012` + `AI-013` / `RDL-10-US-005`)"
        ),
        "",
        f"- **Thời điểm thực thi (UTC):** `{report['executed_at_utc']}`",
        (
            f"- **Chế độ đánh giá:** `{s['mode']}` · Provider: **`{s['provider']}`** · "
            f"Model: **`{s['model']}`** · Timeout cứng `NFR-07`: **`{s['hard_timeout_seconds']}s`**"
        ),
        (
            f"- **Tập dữ liệu PostgreSQL 15 (PI 4.2):** `{db_snap['device_models']}` dòng máy · "
            f"`{db_snap['spare_parts']}` linh kiện kho · "
            f"`{db_snap['part_compatibilities']}` ánh xạ `part_compatibilities`"
        ),
        (
            f"- **Tổng kết chung:** **`{verdict}`** "
            f"(`{s['passed_scenarios']}/{s['total_scenarios']}` kịch bản chẩn đoán `PASS`, "
            f"`{s['live_llm_success_count']}/{s['total_scenarios']}` gọi LLM trực tiếp `< 5.0s`, "
            f"`{s['fallback_scenarios_passed']}/{s['fallback_scenarios_total']}` ca ép Fallback "
            "`PASS`)"
        ),
        "",
        "## 1. Chỉ số Tổng hợp Đánh giá Thực nghiệm (Phục vụ Mục 4.2.6 & 4.3.3)",
        "",
        (
            "| Chỉ tiêu đánh giá (`RDL-10-US-005`, `NFR-07`, `TR-09`) | "
            "Ngưỡng mục tiêu | Kết quả thực đo | Trạng thái |"
        ),
        "|---|---|---:|:---:|",
        (
            f"| Số kịch bản lỗi phần cứng kiểm thử (`AI-012`) | `>= 10` kịch bản (đủ 6 nhóm) | "
            f"**`{s['total_scenarios']}` kịch bản (`6/6` nhóm)** | **PASS** |"
        ),
        (
            f"| Tỷ lệ bịa mã linh kiện `part_code` (Hallucination) | **`0%` (`0` mã bịa)** | "
            f"**`{s['hallucination_rate_pct']}%` (`{s['total_hallucinated_part_codes']}` mã)** | "
            f"**{halluc_st}** |"
        ),
        (
            f"| Độ chính xác cảnh báo hết hàng (`stock_quantity = 0`) | **`100%`** | "
            f"**`{s['oos_accuracy_pct']}%` "
            f"(`{s['oos_scenarios_passed']}/{s['oos_scenarios_total']}` ca)** | **{oos_st}** |"
        ),
        (
            f"| Độ chính xác lọc đúng nhóm linh kiện mục tiêu | **`100%`** | "
            f"**`{s['category_precision_pct']}%`** | **{cat_st}** |"
        ),
        (
            "| Độ trễ Function Calling 2 lượt thực tế (`avg` / `p95` / `max`) | "
            f"**`< 5.000 ms`** | **`{lat['avg']} ms` / `{lat['p95']} ms` / `{lat['max']} ms`** | "
            f"**{lat_st}** |"
        ),
        (
            "| Bảo vệ PII khách hàng (`BR-06`, 0 khóa & 0 giá trị PII) | "
            f"**`100%` sạch PII** | **`{s['zero_pii_all_passed']}`** | **{pii_st}** |"
        ),
        (
            "| Cơ chế ép Fallback (`Timeout > 5s`, `HTTP 503`, `HTTP 429`) | "
            f"**`3/3` chuyển kho dự phòng** | "
            f"**`{s['fallback_scenarios_passed']}/{s['fallback_scenarios_total']}` PASS** | "
            f"**{fb_st}** |"
        ),
        "",
        (
            "## 2. Kết quả Chi tiết 12 Kịch bản Chẩn đoán Function Calling "
            "(`AI-012` / `RDL-10-US-005-TC-01`)"
        ),
        "",
        (
            "| Mã ca | Dòng máy | Nhóm | Ca `stock=0` | Chế độ | Độ trễ (`ms`) | "
            "Prompt / Trả lời (từ) | Mã linh kiện kho trả về | Mã bịa | Kết quả |"
        ),
        "|---|---|---|:---:|:---:|---:|---:|---|---:|:---:|",
    ]

    for r in report["scenarios"]:
        mode_tag = "Fallback DB" if r["is_fallback"] else f"Live (`{r['tool_calls_count']}` tool)"
        oos_col = f"Có (`{r['expected_oos_code']}`)" if r["expect_out_of_stock"] else "Không"
        parts_str = ", ".join(f"`{c}`" for c in r["returned_part_codes"])
        st = "**PASS**" if r["passed"] else f"**FAIL** ({'; '.join(r['failure_reasons'])})"
        lines.append(
            f"| `{r['scenario_id']}` | {r['full_model_name']} | `{r['expected_category']}` | "
            f"{oos_col} | {mode_tag} | `{r['latency_ms']:.1f}` | "
            f"`{r['prompt_word_count']}` / `{r['response_word_count']}` | {parts_str} | "
            f"`{len(r['hallucinated_codes_in_text'])}` | {st} |"
        )

    lines.extend(
        [
            "",
            (
                "## 3. Kết quả Kiểm chứng Ép Timeout `> 5.0s` & Lỗi Upstream kích hoạt Fallback "
                "(`AI-013` / `RDL-10-US-005-TC-02`)"
            ),
            "",
            (
                "| Mã ca | Tình huống tiêm lỗi | Dòng máy | `fallback_reason` | Độ trễ (`ms`) | "
                "Linh kiện DB trả về | Banner chuẩn | Cảnh báo `stock=0` | Kết quả |"
            ),
            "|---|---|---|---|---:|---|:---:|:---:|:---:|",
        ]
    )

    for fb in report["fallback_scenarios"]:
        parts_str = ", ".join(f"`{c}`" for c in fb["returned_part_codes"])
        oos_txt = "Có (`HẾT HÀNG`)" if fb["expect_out_of_stock"] else "N/A (còn hàng)"
        st = "**PASS**" if fb["passed"] else f"**FAIL** ({'; '.join(fb['failure_reasons'])})"
        lines.append(
            f"| `{fb['scenario_id']}` | {fb['title']} | {fb['full_model_name']} | "
            f"`{fb['fallback_reason']}` | `{fb['latency_ms']:.1f}` | {parts_str} | "
            f"`{fb['banner_exact_match']}` | {oos_txt} | {st} |"
        )

    lines.extend(
        [
            "",
            "## 4. Trích lục Hội thoại Thực tế tiêu biểu cho Chương 4 Mục 4.2.6",
            "",
        ]
    )

    # Trích 3 hội thoại tiêu biểu: có tồn kho, hết hàng stock=0 và Fallback > 5s
    spotlight_ids = ("AI-EVAL-02", "AI-EVAL-03", "AI-EVAL-04")
    for sid in spotlight_ids:
        matched = next((r for r in report["scenarios"] if r["scenario_id"] == sid), None)
        if matched is None:
            continue
        lines.extend(
            [
                (
                    f"### {matched['scenario_id']} — {matched['title']} "
                    f"(`{matched['latency_ms']:.1f} ms`)"
                ),
                (
                    f"- **Thiết bị:** `{matched['receipt_code']}` · {matched['full_model_name']} "
                    f"(hạng mục `{matched['focus_criteria_id']}`, "
                    f"nhóm `{matched['expected_category']}`)"
                ),
                f"- **Triệu chứng kỹ thuật viên gửi:** _{matched['symptom']}_",
                f"- **Phản hồi AI (`{matched['model']}`, `{matched['response_word_count']}` từ):**",
                f"  > {matched['diagnosis_text'].replace(chr(10), ' ')}",
                "",
            ]
        )

    fb_timeout = next(
        (f for f in report["fallback_scenarios"] if f["scenario_id"] == "AI-FB-01"),
        None,
    )
    if fb_timeout is not None:
        lines.extend(
            [
                (
                    f"### {fb_timeout['scenario_id']} — {fb_timeout['title']} "
                    f"(`{fb_timeout['latency_ms']:.1f} ms`)"
                ),
                f"- **Thiết bị:** `{fb_timeout['receipt_code']}` · {fb_timeout['full_model_name']}",
                f"- **Triệu chứng:** _{fb_timeout['symptom']}_",
                (
                    f"- **Phản hồi Fallback (`provider={fb_timeout['provider']}`, "
                    f"`reason={fb_timeout['fallback_reason']}`):**"
                ),
                f"  > {fb_timeout['diagnosis_text'].replace(chr(10), ' / ')}",
                "",
            ]
        )

    return "\n".join(lines)


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(
        description=(
            "Đánh giá tự động AI Chatbot 12 kịch bản + 3 ca ép Fallback 5s (AI-012 & AI-013)."
        )
    )
    parser.add_argument(
        "--mode",
        choices=("live", "mock"),
        default="live",
        help="live: gọi LLM API thực; mock: dùng mock Gemini 2 lượt cục bộ.",
    )
    parser.add_argument(
        "--provider",
        choices=("gemini", "openai"),
        default="gemini",
        help="LLM provider khi chạy --mode live (mặc định: gemini theo 04-ai-chatbot-spec.md).",
    )
    parser.add_argument(
        "--model",
        default="gemini-3.5-flash-lite",
        help="Tên model LLM (mặc định: gemini-3.5-flash-lite).",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=5.0,
        help="Ngưỡng timeout cứng giây (<= 5.0s theo NFR-07).",
    )
    parser.add_argument(
        "--pacing",
        type=float,
        default=6.2,
        help="Độ trễ nghỉ giữa các ca live để giữ dưới ngưỡng 15 RPM của Gemini Free Tier.",
    )
    parser.add_argument(
        "--evidence-dir",
        default=str(_REPO_ROOT / "docs" / "evidence" / "week9"),
        help="Thư mục lưu báo cáo JSON & Markdown.",
    )
    args = parser.parse_args()

    report = run_evaluation(
        mode=args.mode,
        provider=args.provider,
        model=args.model,
        timeout_seconds=args.timeout,
        pacing_seconds=args.pacing,
    )

    out_dir = Path(args.evidence_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "ai_evaluation_results.json"
    md_path = out_dir / "ai_evaluation_report.md"

    json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    md_path.write_text(render_markdown_report(report), encoding="utf-8")

    s = report["summary"]
    lat = s["latency_live_ms"]
    print(
        f"AI-012/013 Eval ({s['mode']} {s['provider']}/{s['model']}): "
        f"scenarios={s['passed_scenarios']}/{s['total_scenarios']} PASS "
        f"(live={s['live_llm_success_count']}, hallucination={s['total_hallucinated_part_codes']}, "
        f"oos={s['oos_scenarios_passed']}/{s['oos_scenarios_total']}, "
        f"latency avg={lat['avg']}ms p95={lat['p95']}ms max={lat['max']}ms) | "
        f"fallbacks={s['fallback_scenarios_passed']}/{s['fallback_scenarios_total']} PASS | "
        f"overall_passed={s['overall_passed']}"
    )
    if not s["overall_passed"]:
        for r in report["scenarios"]:
            if not r["passed"]:
                print(
                    f"  FAIL {r['scenario_id']}: {r['failure_reasons']} "
                    f"(is_fallback={r['is_fallback']}, reason={r['fallback_reason']}, "
                    f"latency={r['latency_ms']}ms, parts={r['returned_part_codes']})"
                )
        for fb in report["fallback_scenarios"]:
            if not fb["passed"]:
                print(f"  FAIL {fb['scenario_id']}: {fb['failure_reasons']}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
