from __future__ import annotations

import argparse
import http.client
import json
import re
import socket
import ssl
import sys
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from openai import APIConnectionError, APIStatusError, APITimeoutError, OpenAI
from sqlalchemy import case, or_, select
from sqlalchemy.orm import Session

_BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from app.core.config import settings  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.models import DeviceModel, InspectionCriterion, PartCompatibility, SparePart  # noqa: E402

PART_CATEGORIES: tuple[str, ...] = (
    "PIN",
    "MAN_HINH",
    "CAMERA",
    "IC_BO_MACH",
    "CONG_SAC",
    "AM_THANH",
)

FALLBACK_BANNER_MESSAGE = (
    "Dịch vụ suy luận AI tạm thời gián đoạn, hiển thị danh sách linh kiện tương thích từ kho"
)

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
DEFAULT_OPENAI_MODEL = "gpt-4o-mini"

SEARCH_TOOL_PARAMETERS: dict[str, Any] = {
    "type": "object",
    "properties": {
        "model_id": {
            "type": "string",
            "description": "UUID của dòng máy trong bảng device_models",
        },
        "category": {
            "type": "string",
            "enum": list(PART_CATEGORIES),
            "description": "Nhóm linh kiện cần lọc",
        },
        "keyword": {
            "type": "string",
            "description": "Từ khóa tên linh kiện hoặc mã IC",
        },
    },
    "required": ["model_id"],
}

SEARCH_TOOL_OPENAI_SCHEMA: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "search_compatible_spare_parts",
        "description": (
            "Truy vấn danh sách linh kiện tương thích với dòng máy hiện tại trong kho "
            "cùng tồn kho thực tế và đơn giá."
        ),
        "parameters": SEARCH_TOOL_PARAMETERS,
    },
}

SEARCH_TOOL_GEMINI_DECLARATION: dict[str, Any] = {
    "name": "search_compatible_spare_parts",
    "description": (
        "Truy vấn danh sách linh kiện tương thích với dòng máy hiện tại trong kho "
        "cùng tồn kho thực tế và đơn giá."
    ),
    "parameters": SEARCH_TOOL_PARAMETERS,
}

_PART_CODE_PATTERN = re.compile(r"\b[A-Z]{2,6}-[A-Z0-9]{2,8}(?:-[A-Z0-9]{1,6})*\b")

_SYMPTOM_CATEGORY_HINTS: tuple[tuple[tuple[str, ...], str], ...] = (
    (("ic", "pmic", "hydra", "u2", "baseband", "mainboard", "chạm áp", "ăn dòng"), "IC_BO_MACH"),
    (("màn hình", "màn", "sọc", "ám", "cảm ứng", "liệt", "đốm"), "MAN_HINH"),
    (("camera", "cam", "mờ", "lidar", "ois", "lấy nét"), "CAMERA"),
    (("chân sạc", "cổng sạc", "cáp sạc", "lightning", "usb-c", "usb"), "CONG_SAC"),
    (("loa", "mic", "rè", "âm thanh"), "AM_THANH"),
    (("pin", "phồng", "tụt", "chai", "nóng", "sạc"), "PIN"),
)


@dataclass(frozen=True)
class NetworkProbeResult:
    """Kết quả đo độ trễ mạng thực tế (DNS + TLS + HTTP) từ máy hiện tại tới endpoint LLM."""

    provider: str
    url: str
    reachable: bool
    dns_ms: float
    tls_ms: float
    http_status: int | None
    total_ms: float
    error: str | None = None


@dataclass(frozen=True)
class SpikeContext:
    """Ngữ cảnh dòng máy và danh sách hạng mục BM-02 lỗi nạp từ PostgreSQL."""

    model_id: str
    model_name: str
    failed_criteria_list: str


@dataclass(frozen=True)
class SpikeExecutionResult:
    """Kết quả 1 lượt chạy Spike Tool Calling hoặc Fallback 5s."""

    provider: str
    model: str
    status: str
    latency_ms: float
    prompt_word_count: int
    response_word_count: int
    tool_calls_count: int
    returned_part_codes: list[str]
    hallucinated_codes: list[str]
    zero_stock_codes: list[str]
    is_fallback: bool
    message: str
    answer_preview: str
    token_usage: dict[str, int] = field(default_factory=dict)
    parts: list[dict[str, Any]] = field(default_factory=list)


def count_words(text: str) -> int:
    """Đếm số từ tách theo khoảng trắng phục vụ kiểm tra giới hạn <= 250 từ."""
    return len(text.split())


def build_system_prompt(context: SpikeContext) -> str:
    """Dựng System Prompt chuẩn theo Mục 2 docs/specs/04-ai-chatbot-spec.md (<= 250 từ)."""
    return (
        "Bạn là kỹ sư sửa chữa phần cứng Smartphone/Tablet tại hệ thống kiểm định.\n"
        f"Thiết bị: {context.model_name} (model_id: {context.model_id}); "
        f"lỗi BM-02: {context.failed_criteria_list}.\n"
        "Nhiệm vụ:\n"
        "1. Nêu 1 câu nguyên nhân IC/Mainboard và 3 gạch đầu dòng ngắn đo kiểm "
        "(áp, tổng trở, dòng).\n"
        "2. BẮT BUỘC gọi search_compatible_spare_parts kiểm tra linh kiện kho.\n"
        "Ràng buộc:\n"
        "- Chỉ dùng part_code, tên, đơn giá từ tool; không tự bịa mã.\n"
        "- Nếu stock_quantity = 0, ghi rõ HẾT HÀNG để báo quản lý nhập.\n"
        "- Viết thật cô đọng 70-110 từ tiếng Việt (giới hạn <= 250 từ) cho màn hình di động."
    )


def load_spike_context_from_db(
    session: Session,
    model_id: str = "mdl-apple-ip14pro-256",
    failed_criteria_ids: tuple[str, ...] = ("CK08", "CK10"),
) -> SpikeContext:
    """Nạp tên dòng máy và tiêu chí lỗi BM-02 thực tế từ PostgreSQL."""
    model = session.get(DeviceModel, model_id)
    if model is None:
        raise ValueError(
            f"Không tìm thấy device_model '{model_id}'. Hãy chạy `make db-seed` trước."
        )

    criteria_rows = session.scalars(
        select(InspectionCriterion)
        .where(InspectionCriterion.criteria_id.in_(failed_criteria_ids))
        .order_by(InspectionCriterion.display_order.asc())
    ).all()
    if criteria_rows:
        failed_text = "; ".join(f"{c.criteria_id} ({c.criteria_name})" for c in criteria_rows)
    else:
        failed_text = ", ".join(failed_criteria_ids)

    return SpikeContext(
        model_id=model.model_id,
        model_name=f"{model.brand} {model.model_name} {model.storage_capacity}",
        failed_criteria_list=failed_text,
    )


def search_compatible_spare_parts(
    session: Session,
    model_id: str,
    category: str | None = None,
    keyword: str | None = None,
) -> list[dict[str, Any]]:
    """Truy vấn JOIN spare_parts & part_compatibilities theo idx_part_compat_model."""
    stmt = (
        select(SparePart, PartCompatibility.technical_note)
        .join(PartCompatibility, PartCompatibility.part_id == SparePart.part_id)
        .where(PartCompatibility.model_id == model_id)
    )
    if category and category in PART_CATEGORIES:
        stmt = stmt.where(SparePart.category == category)
    if keyword and keyword.strip():
        like_term = f"%{keyword.strip()}%"
        stmt = stmt.where(
            or_(
                SparePart.part_code.ilike(like_term),
                SparePart.part_name.ilike(like_term),
                PartCompatibility.technical_note.ilike(like_term),
            )
        )

    stmt = stmt.order_by(
        case((SparePart.stock_quantity > 0, 1), else_=0).desc(),
        SparePart.part_code.asc(),
    )

    results: list[dict[str, Any]] = []
    for part, note in session.execute(stmt).all():
        results.append(
            {
                "part_id": part.part_id,
                "part_code": part.part_code,
                "part_name": part.part_name,
                "category": part.category,
                "stock_quantity": int(part.stock_quantity),
                "unit_price": float(part.unit_price),
                "technical_note": note or "",
                "out_of_stock_warning": part.stock_quantity == 0,
            }
        )
    return results


def infer_categories_from_symptom(symptom: str) -> list[str]:
    """Suy luận các nhóm linh kiện phù hợp từ triệu chứng tiếng Việt cho nhánh Fallback."""
    lowered = symptom.lower()
    matched: list[str] = []
    for tokens, category in _SYMPTOM_CATEGORY_HINTS:
        if any(token in lowered for token in tokens) and category not in matched:
            matched.append(category)
    return matched


def fallback_query_parts(
    session: Session,
    model_id: str,
    symptom: str,
    reason_status: str,
    elapsed_ms: float,
    prompt_words: int,
    model_name: str,
) -> SpikeExecutionResult:
    """Fallback cứng khi LLM timeout (> 5s), hết quota (429) hoặc lỗi mạng."""
    started = time.perf_counter()
    categories = infer_categories_from_symptom(symptom)
    parts: list[dict[str, Any]] = []
    seen_codes: set[str] = set()
    for cat in categories:
        for item in search_compatible_spare_parts(session, model_id=model_id, category=cat):
            if item["part_code"] not in seen_codes:
                seen_codes.add(item["part_code"])
                parts.append(item)
    if not parts:
        parts = search_compatible_spare_parts(session, model_id=model_id)
    parts.sort(key=lambda item: (0 if item["stock_quantity"] > 0 else 1, item["part_code"]))
    total_ms = elapsed_ms + (time.perf_counter() - started) * 1000.0

    lines = [FALLBACK_BANNER_MESSAGE]
    for item in parts[:5]:
        stock_note = (
            "HẾT HÀNG (stock_quantity = 0)"
            if item["stock_quantity"] == 0
            else f"còn {item['stock_quantity']} chiếc"
        )
        lines.append(
            f"- {item['part_code']}: {item['part_name']} "
            f"({int(item['unit_price']):,}đ, {stock_note})"
        )
    answer_text = "\n".join(lines)

    return SpikeExecutionResult(
        provider="fallback_db",
        model=model_name,
        status=reason_status,
        latency_ms=round(total_ms, 2),
        prompt_word_count=prompt_words,
        response_word_count=count_words(answer_text),
        tool_calls_count=1,
        returned_part_codes=[p["part_code"] for p in parts],
        hallucinated_codes=[],
        zero_stock_codes=[p["part_code"] for p in parts if p["stock_quantity"] == 0],
        is_fallback=True,
        message=FALLBACK_BANNER_MESSAGE,
        answer_preview=answer_text,
        parts=parts,
    )


def detect_hallucinated_part_codes(
    answer_text: str,
    valid_codes: set[str],
    ignored_tokens: set[str] | None = None,
) -> list[str]:
    """Phát hiện mã part_code bịa ngoài kết quả CSDL (chống hallucination TR-09)."""
    ignored = ignored_tokens or set()
    candidates = set(_PART_CODE_PATTERN.findall(answer_text.upper()))
    # Bỏ qua mã tiêu chí hoặc cụm tên model như BM-02, USB-C, WI-FI, PP-VDD
    known_prefixes = ("BM-", "USB-", "WI-", "RF-", "LDO-", "PP-")
    hallucinated: list[str] = []
    for code in sorted(candidates):
        if code in valid_codes or code in ignored:
            continue
        if any(code.startswith(prefix) for prefix in known_prefixes):
            continue
        hallucinated.append(code)
    return hallucinated


def probe_network_endpoint(provider: str, url: str, timeout: float = 5.0) -> NetworkProbeResult:
    """Đo độ trễ DNS, TLS handshake và HTTP tới API endpoint thực tế (không tốn token)."""
    parsed = urlparse(url)
    host = parsed.hostname or ""
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    total_started = time.perf_counter()

    try:
        dns_started = time.perf_counter()
        socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        dns_ms = (time.perf_counter() - dns_started) * 1000.0

        tls_ms = 0.0
        if parsed.scheme == "https":
            tls_started = time.perf_counter()
            context = ssl.create_default_context()
            with socket.create_connection((host, port), timeout=timeout) as sock:
                with context.wrap_socket(sock, server_hostname=host):
                    pass
            tls_ms = (time.perf_counter() - tls_started) * 1000.0

        req = urllib.request.Request(url, method="GET")
        status_code: int | None = None
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                status_code = resp.status
        except urllib.error.HTTPError as exc:
            status_code = exc.code

        total_ms = (time.perf_counter() - total_started) * 1000.0
        return NetworkProbeResult(
            provider=provider,
            url=url,
            reachable=True,
            dns_ms=round(dns_ms, 2),
            tls_ms=round(tls_ms, 2),
            http_status=status_code,
            total_ms=round(total_ms, 2),
        )
    except Exception as exc:
        total_ms = (time.perf_counter() - total_started) * 1000.0
        return NetworkProbeResult(
            provider=provider,
            url=url,
            reachable=False,
            dns_ms=0.0,
            tls_ms=0.0,
            http_status=None,
            total_ms=round(total_ms, 2),
            error=str(exc),
        )


def resolve_provider_model(provider: str, explicit_model: str | None = None) -> str:
    """Chọn tên model phù hợp cho từng provider dù .env đang để model mặc định khác."""
    if explicit_model:
        return explicit_model
    configured = (settings.LLM_MODEL or "").strip()
    if provider == "gemini":
        if configured.startswith("gemini-"):
            return configured
        return DEFAULT_GEMINI_MODEL
    if configured and not configured.startswith("gemini-"):
        return configured
    return DEFAULT_OPENAI_MODEL


class _GeminiHttpError(Exception):
    """Lỗi HTTP trả về từ Gemini REST endpoint (429, 404, 503...)."""

    def __init__(self, code: int, detail: str = "") -> None:
        super().__init__(f"HTTP {code}: {detail}")
        self.code = code
        self.detail = detail


class _GeminiKeepAliveClient:
    """Client HTTP/HTTPS dùng chung kết nối keep-alive giữa các lượt Function Calling."""

    def __init__(self, base_url: str) -> None:
        parsed = urlparse(base_url)
        self.scheme = parsed.scheme or "https"
        self.host = parsed.hostname or "generativelanguage.googleapis.com"
        self.port = parsed.port or (443 if self.scheme == "https" else 80)
        self.base_path = parsed.path.rstrip("/")
        self._conn: http.client.HTTPConnection | None = None

    def _ensure_conn(self, timeout_seconds: float) -> http.client.HTTPConnection:
        timeout = max(0.2, timeout_seconds)
        if self._conn is None:
            if self.scheme == "https":
                self._conn = http.client.HTTPSConnection(self.host, self.port, timeout=timeout)
            else:
                self._conn = http.client.HTTPConnection(self.host, self.port, timeout=timeout)
        else:
            self._conn.timeout = timeout
            if self._conn.sock is not None:
                self._conn.sock.settimeout(timeout)
        return self._conn

    def post_json(
        self,
        path: str,
        api_key: str,
        payload: dict[str, Any],
        timeout_seconds: float,
    ) -> dict[str, Any]:
        body = json.dumps(payload).encode("utf-8")
        full_path = f"{self.base_path}{path}"
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
            "Connection": "keep-alive",
        }
        for attempt in range(2):
            conn = self._ensure_conn(timeout_seconds)
            try:
                conn.request("POST", full_path, body=body, headers=headers)
                resp = conn.getresponse()
                raw = resp.read().decode("utf-8", errors="replace")
                if resp.status >= 400:
                    raise _GeminiHttpError(resp.status, raw[:300])
                return json.loads(raw)
            except (http.client.RemoteDisconnected, ConnectionResetError):
                self.close()
                if attempt == 1:
                    raise
        raise ConnectionError("Không thể kết nối tới Gemini API")

    def close(self) -> None:
        if self._conn is not None:
            self._conn.close()
            self._conn = None


def run_gemini_spike(
    session: Session,
    context: SpikeContext,
    symptom: str,
    api_key: str,
    model: str = DEFAULT_GEMINI_MODEL,
    timeout_seconds: float = 5.0,
    base_url: str = "https://generativelanguage.googleapis.com",
) -> SpikeExecutionResult:
    """Thực thi Function Calling end-to-end với Google Gemini kèm Fallback 5s."""
    system_prompt = build_system_prompt(context)
    prompt_words = count_words(system_prompt)
    if not api_key.strip():
        return SpikeExecutionResult(
            provider="gemini",
            model=model,
            status="missing_api_key",
            latency_ms=0.0,
            prompt_word_count=prompt_words,
            response_word_count=0,
            tool_calls_count=0,
            returned_part_codes=[],
            hallucinated_codes=[],
            zero_stock_codes=[],
            is_fallback=False,
            message="Chưa cấu hình GEMINI_API_KEY trong backend/.env để chạy đo thực tế.",
            answer_preview="",
        )

    path = f"/v1beta/models/{model}:generateContent"
    started = time.perf_counter()
    deadline = started + timeout_seconds

    generation_config: dict[str, Any] = {"temperature": 0.2, "maxOutputTokens": 260}
    if "flash-lite" in model and not model.endswith("-tts"):
        generation_config["thinkingConfig"] = {"thinkingLevel": "minimal"}

    contents: list[dict[str, Any]] = [
        {"role": "user", "parts": [{"text": symptom}]},
    ]
    tool_calls_count = 0
    collected_parts: list[dict[str, Any]] = []
    answer_text = ""
    token_usage: dict[str, int] = {}
    client = _GeminiKeepAliveClient(base_url)

    try:
        for _turn in range(3):
            remaining = deadline - time.perf_counter()
            if remaining <= 0.1:
                raise TimeoutError(
                    "Vượt quá ngưỡng timeout 5.0s trước khi hoàn tất lượt gọi Gemini"
                )

            if _turn == 0:
                tool_config: dict[str, Any] = {
                    "functionCallingConfig": {
                        "mode": "ANY",
                        "allowedFunctionNames": ["search_compatible_spare_parts"],
                    }
                }
            else:
                tool_config = {"functionCallingConfig": {"mode": "NONE"}}

            response_json = client.post_json(
                path,
                api_key=api_key,
                payload={
                    "systemInstruction": {"parts": [{"text": system_prompt}]},
                    "contents": contents,
                    "tools": [{"functionDeclarations": [SEARCH_TOOL_GEMINI_DECLARATION]}],
                    "toolConfig": tool_config,
                    "generationConfig": generation_config,
                },
                timeout_seconds=remaining,
            )

            usage_meta = response_json.get("usageMetadata") or {}
            token_usage = {
                "prompt_tokens": int(usage_meta.get("promptTokenCount", 0)),
                "output_tokens": int(usage_meta.get("candidatesTokenCount", 0)),
                "total_tokens": int(usage_meta.get("totalTokenCount", 0)),
            }

            candidates = response_json.get("candidates") or []
            if not candidates:
                raise ValueError("Gemini trả về danh sách candidates rỗng")

            model_content = candidates[0].get("content") or {}
            parts = model_content.get("parts") or []
            function_calls = [p["functionCall"] for p in parts if "functionCall" in p]
            if not function_calls:
                text_chunks = [p.get("text", "") for p in parts if p.get("text")]
                answer_text = "\n".join(text_chunks).strip()
                break

            contents.append(model_content)
            response_parts: list[dict[str, Any]] = []
            for fc in function_calls:
                tool_calls_count += 1
                args = fc.get("args") or {}
                found = search_compatible_spare_parts(
                    session,
                    model_id=context.model_id,
                    category=args.get("category"),
                    keyword=args.get("keyword"),
                )
                collected_parts.extend(found)
                response_parts.append(
                    {
                        "functionResponse": {
                            "name": fc["name"],
                            "response": {"items": found, "total": len(found)},
                        }
                    }
                )
            contents.append({"role": "user", "parts": response_parts})
        else:
            raise TimeoutError("Vượt quá số vòng gọi tool cho phép")

        elapsed_ms = (time.perf_counter() - started) * 1000.0
        unique_parts = {item["part_code"]: item for item in collected_parts}
        valid_codes = set(unique_parts.keys())
        hallucinated = detect_hallucinated_part_codes(answer_text, valid_codes)

        return SpikeExecutionResult(
            provider="gemini",
            model=model,
            status="ok",
            latency_ms=round(elapsed_ms, 2),
            prompt_word_count=prompt_words,
            response_word_count=count_words(answer_text),
            tool_calls_count=tool_calls_count,
            returned_part_codes=sorted(valid_codes),
            hallucinated_codes=hallucinated,
            zero_stock_codes=[
                code for code, item in unique_parts.items() if item["stock_quantity"] == 0
            ],
            is_fallback=False,
            message="Gọi Gemini Function Calling thành công",
            answer_preview=answer_text,
            token_usage=token_usage,
            parts=list(unique_parts.values()),
        )
    except _GeminiHttpError as exc:
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        reason = "quota_exceeded_429" if exc.code == 429 else f"http_error_{exc.code}"
        return fallback_query_parts(
            session,
            model_id=context.model_id,
            symptom=symptom,
            reason_status=reason,
            elapsed_ms=elapsed_ms,
            prompt_words=prompt_words,
            model_name=model,
        )
    except (TimeoutError, OSError, http.client.HTTPException, ValueError) as exc:
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        is_timeout = isinstance(exc, TimeoutError) or isinstance(
            getattr(exc, "reason", None),
            TimeoutError,
        )
        reason = "timeout_fallback" if is_timeout else "network_fallback"
        return fallback_query_parts(
            session,
            model_id=context.model_id,
            symptom=symptom,
            reason_status=reason,
            elapsed_ms=elapsed_ms,
            prompt_words=prompt_words,
            model_name=model,
        )
    finally:
        client.close()


def run_openai_spike(
    session: Session,
    context: SpikeContext,
    symptom: str,
    api_key: str,
    model: str = DEFAULT_OPENAI_MODEL,
    timeout_seconds: float = 5.0,
    base_url: str | None = None,
) -> SpikeExecutionResult:
    """Thực thi Function Calling end-to-end với OpenAI SDK kèm Fallback 5s."""
    system_prompt = build_system_prompt(context)
    prompt_words = count_words(system_prompt)
    if not api_key.strip():
        return SpikeExecutionResult(
            provider="openai",
            model=model,
            status="missing_api_key",
            latency_ms=0.0,
            prompt_word_count=prompt_words,
            response_word_count=0,
            tool_calls_count=0,
            returned_part_codes=[],
            hallucinated_codes=[],
            zero_stock_codes=[],
            is_fallback=False,
            message="Chưa cấu hình OPENAI_API_KEY trong backend/.env để chạy đo thực tế.",
            answer_preview="",
        )

    started = time.perf_counter()
    deadline = started + timeout_seconds
    client = OpenAI(api_key=api_key, timeout=timeout_seconds, base_url=base_url)

    messages: list[dict[str, Any]] = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": symptom},
    ]
    tool_calls_count = 0
    collected_parts: list[dict[str, Any]] = []
    answer_text = ""
    token_usage: dict[str, int] = {}

    try:
        for _turn in range(3):
            remaining = deadline - time.perf_counter()
            if remaining <= 0.1:
                raise TimeoutError(
                    "Vượt quá ngưỡng timeout 5.0s trước khi hoàn tất lượt gọi OpenAI"
                )

            if _turn == 0:
                openai_tool_choice: Any = {
                    "type": "function",
                    "function": {"name": "search_compatible_spare_parts"},
                }
            else:
                openai_tool_choice = "none"

            completion = client.with_options(timeout=max(0.2, remaining)).chat.completions.create(
                model=model,
                messages=messages,
                tools=[SEARCH_TOOL_OPENAI_SCHEMA],
                tool_choice=openai_tool_choice,
                temperature=0.2,
                max_tokens=350,
            )

            if completion.usage is not None:
                token_usage = {
                    "prompt_tokens": int(completion.usage.prompt_tokens),
                    "output_tokens": int(completion.usage.completion_tokens),
                    "total_tokens": int(completion.usage.total_tokens),
                }

            message = completion.choices[0].message
            if not message.tool_calls:
                answer_text = (message.content or "").strip()
                break

            messages.append(
                {
                    "role": "assistant",
                    "content": message.content or "",
                    "tool_calls": [
                        {
                            "id": tc.id,
                            "type": "function",
                            "function": {
                                "name": tc.function.name,
                                "arguments": tc.function.arguments,
                            },
                        }
                        for tc in message.tool_calls
                    ],
                }
            )

            for tc in message.tool_calls:
                tool_calls_count += 1
                raw_args = json.loads(tc.function.arguments or "{}")
                found = search_compatible_spare_parts(
                    session,
                    model_id=context.model_id,
                    category=raw_args.get("category"),
                    keyword=raw_args.get("keyword"),
                )
                collected_parts.extend(found)
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": json.dumps(
                            {"items": found, "total": len(found)},
                            ensure_ascii=False,
                        ),
                    }
                )
        else:
            raise TimeoutError("Vượt quá số vòng gọi tool cho phép")

        elapsed_ms = (time.perf_counter() - started) * 1000.0
        unique_parts = {item["part_code"]: item for item in collected_parts}
        valid_codes = set(unique_parts.keys())
        hallucinated = detect_hallucinated_part_codes(answer_text, valid_codes)

        return SpikeExecutionResult(
            provider="openai",
            model=model,
            status="ok",
            latency_ms=round(elapsed_ms, 2),
            prompt_word_count=prompt_words,
            response_word_count=count_words(answer_text),
            tool_calls_count=tool_calls_count,
            returned_part_codes=sorted(valid_codes),
            hallucinated_codes=hallucinated,
            zero_stock_codes=[
                code for code, item in unique_parts.items() if item["stock_quantity"] == 0
            ],
            is_fallback=False,
            message="Gọi OpenAI Function Calling thành công",
            answer_preview=answer_text,
            token_usage=token_usage,
            parts=list(unique_parts.values()),
        )
    except APITimeoutError:
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        return fallback_query_parts(
            session,
            model_id=context.model_id,
            symptom=symptom,
            reason_status="timeout_fallback",
            elapsed_ms=elapsed_ms,
            prompt_words=prompt_words,
            model_name=model,
        )
    except APIStatusError as exc:
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        reason = "quota_exceeded_429" if exc.status_code == 429 else f"http_error_{exc.status_code}"
        return fallback_query_parts(
            session,
            model_id=context.model_id,
            symptom=symptom,
            reason_status=reason,
            elapsed_ms=elapsed_ms,
            prompt_words=prompt_words,
            model_name=model,
        )
    except (APIConnectionError, TimeoutError, ValueError):
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        return fallback_query_parts(
            session,
            model_id=context.model_id,
            symptom=symptom,
            reason_status="network_or_timeout_fallback",
            elapsed_ms=elapsed_ms,
            prompt_words=prompt_words,
            model_name=model,
        )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "AI-003 LLM Function Calling Spike "
            "(Gemini/OpenAI + Vietnam latency & fallback)"
        ),
    )
    parser.add_argument(
        "--provider",
        choices=("auto", "gemini", "openai", "all"),
        default="all",
        help="Provider cần đo kiểm (mặc định: all)",
    )
    parser.add_argument(
        "--model-id",
        default="mdl-apple-ip14pro-256",
        help="Mã model_id trong bảng device_models để nạp ngữ cảnh",
    )
    parser.add_argument(
        "--failed-criteria",
        default="CK08,CK10",
        help="Danh sách mã criteria_id đang lỗi, ngăn cách bằng dấu phẩy (mặc định: CK08,CK10)",
    )
    parser.add_argument(
        "--symptom",
        default=(
            "Máy ăn dòng chờ 0.12A khi kẹp nguồn, pin tụt nhanh và sạc chập chờn; "
            "cần kiểm tra đường cấp nguồn hay IC sạc và đề xuất linh kiện trong kho."
        ),
        help="Triệu chứng kỹ thuật gửi tới LLM",
    )
    parser.add_argument(
        "--gemini-model",
        default=None,
        help="Tên model Gemini (mặc định: gemini-3.5-flash-lite)",
    )
    parser.add_argument(
        "--openai-model",
        default=None,
        help="Tên model OpenAI (mặc định: gpt-4o-mini)",
    )
    parser.add_argument(
        "--skip-network-probe",
        action="store_true",
        help="Bỏ qua bước đo TLS/HTTP tới endpoint công khai",
    )
    parser.add_argument(
        "--include-fallback-drill",
        action="store_true",
        help="Chạy thêm bài kiểm chứng Fallback 5s trên dữ liệu kho PostgreSQL",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    network_probes: list[NetworkProbeResult] = []
    if not args.skip_network_probe:
        network_probes.extend(
            [
                probe_network_endpoint(
                    "gemini",
                    "https://generativelanguage.googleapis.com/v1beta/models",
                    timeout=settings.LLM_TIMEOUT_SECONDS,
                ),
                probe_network_endpoint(
                    "openai",
                    "https://api.openai.com/v1/models",
                    timeout=settings.LLM_TIMEOUT_SECONDS,
                ),
            ]
        )

    criteria_tuple = tuple(
        item.strip() for item in args.failed_criteria.split(",") if item.strip()
    ) or ("CK08", "CK10")

    with SessionLocal() as session:
        context = load_spike_context_from_db(
            session,
            model_id=args.model_id,
            failed_criteria_ids=criteria_tuple,
        )
        system_prompt = build_system_prompt(context)
        prompt_words = count_words(system_prompt)

        target_providers: list[str]
        if args.provider == "all":
            target_providers = ["gemini", "openai"]
        elif args.provider == "auto":
            target_providers = [settings.LLM_PROVIDER]
        else:
            target_providers = [args.provider]

        runs: list[SpikeExecutionResult] = []
        for provider in target_providers:
            if provider == "gemini":
                runs.append(
                    run_gemini_spike(
                        session,
                        context=context,
                        symptom=args.symptom,
                        api_key=settings.GEMINI_API_KEY,
                        model=resolve_provider_model("gemini", args.gemini_model),
                        timeout_seconds=settings.LLM_TIMEOUT_SECONDS,
                    )
                )
            elif provider == "openai":
                runs.append(
                    run_openai_spike(
                        session,
                        context=context,
                        symptom=args.symptom,
                        api_key=settings.OPENAI_API_KEY,
                        model=resolve_provider_model("openai", args.openai_model),
                        timeout_seconds=settings.LLM_TIMEOUT_SECONDS,
                    )
                )

        if args.include_fallback_drill:
            runs.append(
                fallback_query_parts(
                    session,
                    model_id=context.model_id,
                    symptom=args.symptom,
                    reason_status="simulated_5s_fallback_drill",
                    elapsed_ms=0.0,
                    prompt_words=prompt_words,
                    model_name="direct_postgres_query",
                )
            )

    summary = {
        "context": asdict(context),
        "system_prompt_word_count": prompt_words,
        "system_prompt_within_250_words": prompt_words <= 250,
        "timeout_seconds": settings.LLM_TIMEOUT_SECONDS,
        "network_probes": [asdict(item) for item in network_probes],
        "spike_runs": [asdict(item) for item in runs],
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
