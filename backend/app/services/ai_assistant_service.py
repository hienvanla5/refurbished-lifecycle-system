from __future__ import annotations

import re
import time
from collections.abc import Callable, Sequence

from sqlalchemy.orm import Session

from app.core.config import Settings, settings
from app.core.logging import get_logger
from app.models import SparePart
from app.repositories.part_repository import PartRepository
from app.schemas.ai import (
    AIDiagnoseDeviceSummaryPayload,
    AIDiagnoseRequest,
    AIDiagnoseResponsePayload,
    AIPartCategory,
    AISuggestedPartPayload,
    CompatibleSparePartRecord,
    DeviceDiagnosticContext,
    LLMMessage,
    LLMToolResult,
)
from app.services.ai_context_service import (
    MAX_AI_RESPONSE_WORDS,
    AIContextService,
    SystemPromptBuilder,
    count_words,
)
from app.services.ai_tools import (
    SparePartsToolExecutor,
    find_unverified_part_codes,
    get_ai_tool_specs,
)
from app.services.llm_client import (
    MAX_DEV_GATEWAY_TIMEOUT_SECONDS,
    MAX_LLM_TIMEOUT_SECONDS,
    BaseLLMClient,
    LLMClientError,
    LLMInvalidResponseError,
    MonotonicDeadline,
    create_llm_client,
)

logger = get_logger(__name__)

FALLBACK_BANNER_MESSAGE = (
    "Dịch vụ suy luận AI tạm thời gián đoạn, hiển thị danh sách linh kiện tương thích từ kho"
)
DEFAULT_MAX_SUGGESTED_PARTS = 10
MAX_TOOL_CALLS_PER_TURN = 3

_SYMPTOM_CATEGORY_HINTS: tuple[tuple[tuple[str, ...], AIPartCategory], ...] = (
    (
        (
            "ic",
            "pmic",
            "hydra",
            "u2",
            "tristar",
            "baseband",
            "sdr735",
            "pm8550",
            "338s",
            "mainboard",
            "main",
            "chạm áp",
            "ăn dòng",
            "sập nguồn",
            "nóng ic",
            "mất sóng",
            "mất imei",
            "lỗi sạc",
            "sạc không vào",
        ),
        "IC_BO_MACH",
    ),
    (
        (
            "màn hình",
            "màn",
            "sọc",
            "ám",
            "cảm ứng",
            "liệt",
            "đốm",
            "oled",
            "amoled",
            "true tone",
            "vỡ kính",
        ),
        "MAN_HINH",
    ),
    (("camera", "cam", "mờ", "lidar", "ois", "lấy nét", "tele"), "CAMERA"),
    (
        (
            "chân sạc",
            "cổng sạc",
            "cáp sạc",
            "lightning",
            "usb-c",
            "usb",
            "không nhận sạc",
            "sạc chập chờn",
            "báo ẩm",
            "lỗi sạc",
            "sạc không vào",
            "sạc chậm",
            "sạc",
        ),
        "CONG_SAC",
    ),
    (("loa", "mic", "rè", "âm thanh", "mất tiếng", "thoại"), "AM_THANH"),
    (("pin", "phồng", "tụt", "chai", "cell", "bms", "mah", "bảo trì"), "PIN"),
)

# Ánh xạ hạng mục BM-02 phổ biến sang nhóm linh kiện kho khi kích hoạt Fallback
_CRITERIA_CATEGORY_HINTS: dict[str, tuple[AIPartCategory, ...]] = {
    "CK04": ("MAN_HINH",),
    "CK05": ("MAN_HINH",),
    "CK06": ("MAN_HINH",),
    "CK07": ("MAN_HINH",),
    "CK08": ("PIN",),
    "CK09": ("PIN", "IC_BO_MACH"),
    "CK10": ("CONG_SAC", "IC_BO_MACH"),
    "CK11": ("CONG_SAC", "IC_BO_MACH"),
    "CK13": ("CAMERA",),
    "CK14": ("CAMERA",),
    "CK15": ("AM_THANH",),
    "CK16": ("AM_THANH",),
    "CK17": ("AM_THANH",),
    "CK18": ("IC_BO_MACH",),
    "CK19": ("IC_BO_MACH",),
    "CK23": ("IC_BO_MACH",),
    "CK24": ("IC_BO_MACH",),
    "CK25": ("IC_BO_MACH",),
}

_SPECIFIC_TECH_KEYWORD_PATTERN = re.compile(
    r"\b(?:PM8550|338S\w*|SDR735|SN2611\w*|HYDRA|TRISTAR|PMIC|U2|"
    r"[A-Z]{2,6}-[A-Z0-9]{2,10}(?:-[A-Z0-9]{1,8})+)\b",
    re.IGNORECASE,
)


def infer_categories_from_symptom(symptom: str) -> list[AIPartCategory]:
    """Suy luận danh sách nhóm linh kiện phù hợp từ mô tả triệu chứng tiếng Việt."""
    lowered = symptom.lower()
    matched: list[AIPartCategory] = []
    for tokens, category in _SYMPTOM_CATEGORY_HINTS:
        if any(token in lowered for token in tokens) and category not in matched:
            matched.append(category)
    return matched


def _infer_categories_from_criteria(
    context: DeviceDiagnosticContext,
    focus_criteria_id: str | None,
) -> list[AIPartCategory]:
    matched: list[AIPartCategory] = []
    ordered_ids: list[str] = []
    if focus_criteria_id:
        ordered_ids.append(focus_criteria_id.upper())
    for item in context.failed_criteria:
        if item.criteria_id not in ordered_ids:
            ordered_ids.append(item.criteria_id)

    for cid in ordered_ids:
        for cat in _CRITERIA_CATEGORY_HINTS.get(cid, ()):
            if cat not in matched:
                matched.append(cat)
    return matched


def _extract_specific_keywords(symptom: str) -> list[str]:
    """Trích xuất mã IC hoặc mã linh kiện cụ thể trong triệu chứng để ưu tiên tìm khi Fallback."""
    matches = _SPECIFIC_TECH_KEYWORD_PATTERN.findall(symptom)
    return list(dict.fromkeys(m.strip().upper() for m in matches if m.strip()))[:3]


def _sort_compatible_records(
    records: Sequence[CompatibleSparePartRecord],
    *,
    limit: int = DEFAULT_MAX_SUGGESTED_PARTS,
) -> list[CompatibleSparePartRecord]:
    deduped: dict[str, CompatibleSparePartRecord] = {}
    for record in records:
        deduped.setdefault(record.part_id, record)
    ordered = sorted(
        deduped.values(),
        key=lambda item: (
            0 if item.stock_quantity > 0 else 1,
            -item.stock_quantity,
            item.part_code,
            item.part_id,
        ),
    )
    return ordered[:limit]


def _to_suggested_part_payload(record: CompatibleSparePartRecord) -> AISuggestedPartPayload:
    warning_message: str | None = None
    if record.out_of_stock_warning:
        warning_message = "Hết hàng (tồn kho = 0) — cần báo quản lý nhập bổ sung"
    elif record.is_low_stock:
        warning_message = f"Tồn kho thấp (còn {record.stock_quantity} chiếc)"

    return AISuggestedPartPayload(
        part_id=record.part_id,
        part_code=record.part_code,
        part_name=record.part_name,
        category=record.category,
        unit_price=record.unit_price,
        stock_quantity=record.stock_quantity,
        min_stock_threshold=record.min_stock_threshold,
        is_low_stock=record.is_low_stock,
        is_out_of_stock=record.out_of_stock_warning,
        out_of_stock_warning=record.out_of_stock_warning,
        stock_warning_message=warning_message,
        technical_note=record.technical_note,
    )


def _trim_to_word_limit(text: str, max_words: int = MAX_AI_RESPONSE_WORDS) -> str:
    words = text.split()
    if len(words) <= max_words:
        return text.strip()
    return " ".join(words[:max_words]).rstrip(",.;:-") + "..."


def _sanitize_diagnosis_text(
    raw_text: str,
    verified_parts: Sequence[CompatibleSparePartRecord],
) -> tuple[str, list[str]]:
    """Hậu kiểm chống bịa mã linh kiện, bảo đảm cảnh báo stock=0 và giới hạn <= 250 từ."""
    cleaned = raw_text.strip()
    unverified_codes = find_unverified_part_codes(cleaned, verified_parts)

    if unverified_codes:
        for fake_code in unverified_codes:
            cleaned = re.sub(
                rf"\b{re.escape(fake_code)}\b",
                "[mã chưa có trong kho]",
                cleaned,
                flags=re.IGNORECASE,
            )

    out_of_stock_codes = [p.part_code for p in verified_parts if p.out_of_stock_warning]
    if out_of_stock_codes:
        lowered = cleaned.lower()
        has_explicit_warning = (
            "hết hàng" in lowered
            or "stock_quantity = 0" in lowered
            or "tồn kho = 0" in lowered
            or "tồn 0" in lowered
        )
        if not has_explicit_warning:
            suffix = (
                f"\nCảnh báo kho: {', '.join(out_of_stock_codes)} hiện HẾT HÀNG "
                "(tồn kho = 0), cần báo quản lý nhập bổ sung."
            )
            suffix_words = count_words(suffix)
            base_budget = max(20, MAX_AI_RESPONSE_WORDS - suffix_words)
            cleaned = _trim_to_word_limit(cleaned, max_words=base_budget) + suffix

    cleaned = _trim_to_word_limit(cleaned, max_words=MAX_AI_RESPONSE_WORDS)
    return cleaned, unverified_codes


def _build_user_message_text(
    payload: AIDiagnoseRequest,
    context: DeviceDiagnosticContext,
) -> str:
    parts = [f"Triệu chứng/mã lỗi kỹ thuật viên ghi nhận: {payload.symptom}"]
    if payload.focus_criteria_id:
        parts.append(f"Hạng mục BM-02 đang kiểm tra: {payload.focus_criteria_id}.")
    if payload.preferred_category:
        parts.append(f"Nhóm linh kiện ưu tiên cần tra kho: {payload.preferred_category}.")
    parts.append(
        f"Hãy gọi công cụ search_compatible_spare_parts với model_id='{context.model_id}' "
        "trước khi đề xuất linh kiện."
    )
    return "\n".join(parts)


def _records_from_repo_rows(
    rows: Sequence[tuple[SparePart, str | None]],
) -> list[CompatibleSparePartRecord]:
    records: list[CompatibleSparePartRecord] = []
    for part, technical_note in rows:
        stock_qty = int(part.stock_quantity)
        min_threshold = int(part.min_stock_threshold)
        records.append(
            CompatibleSparePartRecord(
                part_id=part.part_id,
                part_code=part.part_code,
                part_name=part.part_name,
                category=part.category,
                stock_quantity=stock_qty,
                min_stock_threshold=min_threshold,
                unit_price=part.unit_price,
                technical_note=technical_note,
                out_of_stock_warning=stock_qty == 0,
                is_low_stock=stock_qty <= min_threshold,
            )
        )
    return records


class AIAssistantService:
    """Điều phối vòng lặp Function Calling 6 bước & Fallback cứng 5.0s (AI-009 & AI-010)."""

    @classmethod
    def diagnose(
        cls,
        session: Session,
        payload: AIDiagnoseRequest,
        *,
        app_settings: Settings | None = None,
        llm_client_factory: Callable[[], BaseLLMClient] | None = None,
        timeout_seconds: float | None = None,
    ) -> AIDiagnoseResponsePayload:
        """Thực thi 6 bước Hình 3.7: Nạp ngữ cảnh -> LLM Turn 1 -> Tool kho -> Turn 2 -> Hậu kiểm.

        Nếu LLM timeout (> 5.0s), hết quota (429), lỗi 503/mạng hoặc thiếu API key,
        chuyển ngay sang Fallback truy vấn trực tiếp `part_compatibilities` (NFR-07, TR-09).
        """
        started_at = time.monotonic()
        cfg = app_settings or settings

        # Bước 1 & 2: Nạp ngữ cảnh thiết bị + hạng mục BM-02 lỗi từ PostgreSQL (0 PII)
        context = AIContextService.load_device_context(
            session,
            device_id=payload.device_id,
            inline_failed_criteria=payload.failed_criteria,
        )
        system_prompt = SystemPromptBuilder.build(context)
        prompt_word_count = count_words(system_prompt)
        user_text = _build_user_message_text(payload, context)

        allow_extended_timeout = (
            timeout_seconds is None
            and cfg.APP_ENV != "production"
            and cfg.LLM_DEV_GATEWAY_TIMEOUT_SECONDS is not None
        )
        max_timeout_ceiling = (
            MAX_DEV_GATEWAY_TIMEOUT_SECONDS
            if allow_extended_timeout
            else MAX_LLM_TIMEOUT_SECONDS
        )
        effective_timeout = min(
            float(
                cfg.effective_llm_timeout_seconds
                if timeout_seconds is None
                else timeout_seconds
            ),
            max_timeout_ceiling,
        )
        deadline = MonotonicDeadline(
            effective_timeout,
            max_timeout_seconds=max_timeout_ceiling,
        )
        tools = get_ai_tool_specs()

        queried_records: list[CompatibleSparePartRecord] = []
        tool_calls_count = 0

        try:
            client = (
                llm_client_factory()
                if llm_client_factory is not None
                else create_llm_client(
                    app_settings=cfg,
                    timeout_seconds=None if allow_extended_timeout else effective_timeout,
                )
            )

            with client:
                messages: list[LLMMessage] = [LLMMessage(role="user", text=user_text)]

                # Bước 3: Lượt 1 ép gọi công cụ search_compatible_spare_parts (tool_mode="any")
                turn1 = client.generate_turn(
                    system_prompt=system_prompt,
                    messages=messages,
                    tools=tools,
                    tool_mode="any",
                    deadline=deadline,
                )

                final_provider = turn1.provider
                final_model = turn1.model

                if turn1.has_tool_calls:
                    # Bước 4: Thực thi công cụ truy vấn kho qua idx_part_compat_model
                    tool_results: list[LLMToolResult] = []
                    executed_calls = turn1.tool_calls[:MAX_TOOL_CALLS_PER_TURN]
                    for tool_call in executed_calls:
                        tool_result, found_parts = SparePartsToolExecutor.dispatch_tool_call(
                            session,
                            tool_call=tool_call,
                            locked_model_id=context.model_id,
                            limit=DEFAULT_MAX_SUGGESTED_PARTS,
                        )
                        tool_results.append(tool_result)
                        queried_records.extend(found_parts)
                        tool_calls_count += 1

                    # Bước 5: Gửi kết quả tool lại cho LLM ở lượt 2 (tool_mode="none")
                    messages.append(
                        LLMMessage(
                            role="assistant",
                            tool_calls=executed_calls,
                            raw_content=turn1.raw_model_content,
                        )
                    )
                    messages.append(LLMMessage(role="tool", tool_results=tool_results))

                    turn2 = client.generate_turn(
                        system_prompt=system_prompt,
                        messages=messages,
                        tools=tools,
                        tool_mode="none",
                        deadline=deadline,
                    )
                    raw_answer = turn2.text
                    final_provider = turn2.provider
                    final_model = turn2.model
                else:
                    # Dự phòng trường hợp LLM bỏ qua tool_mode="any" và trả lời thẳng
                    raw_answer = turn1.text
                    queried_records.extend(
                        cls._query_fallback_parts(session, context=context, payload=payload)
                    )
                    tool_calls_count += 1

                if not raw_answer or not raw_answer.strip():
                    raise LLMInvalidResponseError(
                        provider=final_provider,
                        detail="LLM trả về nội dung chẩn đoán rỗng",
                    )

        except LLMClientError as exc:
            logger.warning(
                "AI fallback kích hoạt (provider=%s, reason=%s, elapsed_ms=%.2f): %s",
                exc.provider,
                exc.reason_code,
                (time.monotonic() - started_at) * 1000.0,
                exc.detail or str(exc),
            )
            return cls._build_fallback_response(
                session,
                context=context,
                payload=payload,
                reason_code=exc.reason_code,
                started_at=started_at,
                prompt_word_count=prompt_word_count,
                pre_queried_records=queried_records,
            )

        verified_parts = _sort_compatible_records(
            queried_records,
            limit=DEFAULT_MAX_SUGGESTED_PARTS,
        )
        sanitized_text, unverified_codes = _sanitize_diagnosis_text(raw_answer, verified_parts)
        suggested_payloads = [_to_suggested_part_payload(item) for item in verified_parts]
        out_of_stock_codes = [
            item.part_code for item in verified_parts if item.out_of_stock_warning
        ]

        return AIDiagnoseResponsePayload(
            device=AIDiagnoseDeviceSummaryPayload(
                device_id=context.device_id,
                receipt_code=context.receipt_code,
                model_id=context.model_id,
                full_model_name=context.full_model_name,
                failed_criteria_ids=[item.criteria_id for item in context.failed_criteria],
            ),
            diagnosis_text=sanitized_text,
            suggested_parts=suggested_payloads,
            is_fallback=False,
            fallback_message=None,
            fallback_reason=None,
            has_out_of_stock_parts=bool(out_of_stock_codes),
            out_of_stock_part_codes=out_of_stock_codes,
            provider=final_provider,
            model=final_model,
            tool_calls_count=tool_calls_count,
            latency_ms=round((time.monotonic() - started_at) * 1000.0, 2),
            prompt_word_count=prompt_word_count,
            response_word_count=count_words(sanitized_text),
            unverified_codes_stripped=unverified_codes,
            focus_criteria_id=payload.focus_criteria_id,
        )

    @staticmethod
    def _query_fallback_parts(
        session: Session,
        *,
        context: DeviceDiagnosticContext,
        payload: AIDiagnoseRequest,
    ) -> list[CompatibleSparePartRecord]:
        """Truy vấn trực tiếp part_compatibilities theo từ khóa triệu chứng & hạng mục lỗi."""
        collected: list[CompatibleSparePartRecord] = []

        # 1. Ưu tiên mã IC/linh kiện cụ thể xuất hiện trong câu hỏi triệu chứng
        for keyword in _extract_specific_keywords(payload.symptom):
            rows = PartRepository.search_compatible_spare_parts(
                session,
                model_id=context.model_id,
                keyword=keyword,
                limit=DEFAULT_MAX_SUGGESTED_PARTS,
            )
            collected.extend(_records_from_repo_rows(rows))

        # 2. Lọc theo nhóm linh kiện ưu tiên (preferred_category -> symptom -> criteria BM-02)
        categories: list[AIPartCategory] = []
        if payload.preferred_category is not None:
            categories.append(payload.preferred_category)
        for cat in infer_categories_from_symptom(payload.symptom):
            if cat not in categories:
                categories.append(cat)
        for cat in _infer_categories_from_criteria(context, payload.focus_criteria_id):
            if cat not in categories:
                categories.append(cat)

        for category in categories:
            rows = PartRepository.search_compatible_spare_parts(
                session,
                model_id=context.model_id,
                category=category,
                limit=DEFAULT_MAX_SUGGESTED_PARTS,
            )
            collected.extend(_records_from_repo_rows(rows))

        # 3. Nếu vẫn rỗng -> trả toàn bộ linh kiện tương thích của dòng máy
        if not collected:
            rows = PartRepository.search_compatible_spare_parts(
                session,
                model_id=context.model_id,
                limit=DEFAULT_MAX_SUGGESTED_PARTS,
            )
            collected.extend(_records_from_repo_rows(rows))

        return _sort_compatible_records(collected, limit=DEFAULT_MAX_SUGGESTED_PARTS)

    @classmethod
    def _build_fallback_response(
        cls,
        session: Session,
        *,
        context: DeviceDiagnosticContext,
        payload: AIDiagnoseRequest,
        reason_code: str,
        started_at: float,
        prompt_word_count: int,
        pre_queried_records: Sequence[CompatibleSparePartRecord] = (),
    ) -> AIDiagnoseResponsePayload:
        """Bước 6 (NFR-07, TR-09): Truy vấn kho trực tiếp & trả banner Fallback chuẩn."""
        fallback_parts = (
            _sort_compatible_records(pre_queried_records, limit=DEFAULT_MAX_SUGGESTED_PARTS)
            if pre_queried_records
            else cls._query_fallback_parts(session, context=context, payload=payload)
        )

        lines = [FALLBACK_BANNER_MESSAGE]
        if fallback_parts:
            for item in fallback_parts[:5]:
                stock_label = (
                    "HẾT HÀNG (tồn kho = 0) — báo quản lý nhập bổ sung"
                    if item.out_of_stock_warning
                    else f"còn {item.stock_quantity} chiếc"
                )
                lines.append(
                    f"- {item.part_code}: {item.part_name} "
                    f"({int(item.unit_price):,}đ, {stock_label})"
                )
        else:
            lines.append(
                f"Hiện kho chưa có linh kiện tương thích cho dòng máy {context.full_model_name}."
            )

        diagnosis_text = _trim_to_word_limit("\n".join(lines), max_words=MAX_AI_RESPONSE_WORDS)
        suggested_payloads = [_to_suggested_part_payload(item) for item in fallback_parts]
        out_of_stock_codes = [
            item.part_code for item in fallback_parts if item.out_of_stock_warning
        ]

        return AIDiagnoseResponsePayload(
            device=AIDiagnoseDeviceSummaryPayload(
                device_id=context.device_id,
                receipt_code=context.receipt_code,
                model_id=context.model_id,
                full_model_name=context.full_model_name,
                failed_criteria_ids=[item.criteria_id for item in context.failed_criteria],
            ),
            diagnosis_text=diagnosis_text,
            suggested_parts=suggested_payloads,
            is_fallback=True,
            fallback_message=FALLBACK_BANNER_MESSAGE,
            fallback_reason=reason_code,
            has_out_of_stock_parts=bool(out_of_stock_codes),
            out_of_stock_part_codes=out_of_stock_codes,
            provider="fallback_db",
            model="postgresql-part-compatibilities",
            tool_calls_count=1,
            latency_ms=round((time.monotonic() - started_at) * 1000.0, 2),
            prompt_word_count=prompt_word_count,
            response_word_count=count_words(diagnosis_text),
            unverified_codes_stripped=[],
            focus_criteria_id=payload.focus_criteria_id,
        )
