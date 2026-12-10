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
    extract_mentioned_part_codes,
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

_CATEGORY_LABELS_VI: dict[AIPartCategory, str] = {
    "PIN": "Pin",
    "MAN_HINH": "Màn hình",
    "CAMERA": "Camera",
    "IC_BO_MACH": "IC & Bo mạch",
    "CONG_SAC": "Cổng sạc",
    "AM_THANH": "Âm thanh",
}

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
            "bo mạch",
            "chạm áp",
            "ăn dòng",
            "sập nguồn",
            "nóng ic",
            "mất sóng",
            "mất imei",
        ),
        "IC_BO_MACH",
    ),
    (
        (
            "màn hình",
            "sọc màn",
            "sọc xanh",
            "ám màn",
            "lưu ảnh",
            "cảm ứng",
            "liệt cảm ứng",
            "đèn nền",
            "đốm màn",
            "oled",
            "amoled",
            "true tone",
            "vỡ kính",
        ),
        "MAN_HINH",
    ),
    (("camera", "cam sau", "cam trước", "lidar", "ois", "lấy nét", "tele", "ống kính"), "CAMERA"),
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
            "ngắt sạc",
        ),
        "CONG_SAC",
    ),
    (("loa", "mic", "micro", "rè", "âm thanh", "mất tiếng", "thoại"), "AM_THANH"),
    (
        (
            "pin",
            "chai pin",
            "tụt pin",
            "sụt pin",
            "phồng",
            "cell",
            "bms",
            "mah",
            "bảo trì",
            "phần trăm pin",
        ),
        "PIN",
    ),
)

# Ánh xạ hạng mục BM-02 phổ biến sang nhóm linh kiện kho khi kích hoạt Fallback
_CRITERIA_CATEGORY_HINTS: dict[str, tuple[AIPartCategory, ...]] = {
    "CK04": ("MAN_HINH",),
    "CK05": ("MAN_HINH",),
    "CK06": ("MAN_HINH",),
    "CK07": ("MAN_HINH",),
    "CK08": ("PIN",),
    "CK09": ("PIN",),
    "CK10": ("CONG_SAC", "IC_BO_MACH"),
    "CK11": ("CONG_SAC", "IC_BO_MACH"),
    "CK12": ("CAMERA",),
    "CK13": ("CAMERA",),
    "CK14": ("CAMERA",),
    "CK15": ("AM_THANH",),
    "CK16": ("AM_THANH",),
    "CK17": ("AM_THANH",),
    "CK18": ("IC_BO_MACH",),
    "CK19": ("IC_BO_MACH",),
    "CK20": ("IC_BO_MACH",),
    "CK21": ("IC_BO_MACH",),
    "CK22": ("IC_BO_MACH",),
    "CK23": ("IC_BO_MACH",),
    "CK24": ("CONG_SAC", "IC_BO_MACH"),
    "CK25": ("IC_BO_MACH",),
}

_SPECIFIC_TECH_KEYWORD_PATTERN = re.compile(
    r"\b(?:PM8550|338S\w*|SDR735|SN2611\w*|HYDRA|TRISTAR|PMIC|U2|"
    r"[A-Z]{2,6}-[A-Z0-9]{2,10}(?:-[A-Z0-9]{1,8})+)\b",
    re.IGNORECASE,
)


def _match_hint_token(lowered_symptom: str, token: str) -> bool:
    """Khớp từ khóa theo ranh giới từ cho mã ngắn (ic, u2, cam) để tránh khớp nhầm chuỗi con."""
    if len(token) <= 3 and token.isascii() and token.isalnum():
        pattern = rf"(?<![a-z0-9]){re.escape(token)}(?![a-z0-9])"
        return re.search(pattern, lowered_symptom) is not None
    return token in lowered_symptom


def infer_categories_from_symptom(symptom: str) -> list[AIPartCategory]:
    """Suy luận danh sách nhóm linh kiện phù hợp từ mô tả triệu chứng tiếng Việt."""
    lowered = symptom.lower()
    matched: list[AIPartCategory] = []
    for tokens, category in _SYMPTOM_CATEGORY_HINTS:
        if any(_match_hint_token(lowered, token) for token in tokens) and category not in matched:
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
    else:
        for item in context.failed_criteria:
            if item.criteria_id not in ordered_ids:
                ordered_ids.append(item.criteria_id)

    for cid in ordered_ids:
        for cat in _CRITERIA_CATEGORY_HINTS.get(cid, ()):
            if cat not in matched:
                matched.append(cat)
    return matched


def resolve_target_categories(
    payload: AIDiagnoseRequest,
    context: DeviceDiagnosticContext,
) -> list[AIPartCategory]:
    """Xác định nhóm linh kiện mục tiêu có thứ bậc, tránh cộng dồn nhiễu từ các mục lỗi khác.

    Thứ tự ưu tiên:
    1. `preferred_category` do Android/client truyền rõ + nhóm mạnh suy ra từ chính triệu chứng.
    2. `focus_criteria_id` đang mở + nhóm suy ra từ chính triệu chứng.
    3. Nhóm suy ra trực tiếp từ mô tả triệu chứng `payload.symptom`.
    4. Chỉ dùng toàn bộ `context.failed_criteria` khi 3 nguồn trên đều rỗng (câu hỏi chung chung).
    """
    symptom_categories = infer_categories_from_symptom(payload.symptom)

    if payload.preferred_category is not None:
        return [payload.preferred_category]

    if payload.focus_criteria_id:
        resolved = list(_infer_categories_from_criteria(context, payload.focus_criteria_id))
        for cat in symptom_categories:
            if cat not in resolved:
                resolved.append(cat)
        if resolved:
            return resolved

    if symptom_categories:
        return symptom_categories

    return _infer_categories_from_criteria(context, None)


def _extract_specific_keywords(symptom: str) -> list[str]:
    """Trích xuất mã IC hoặc mã linh kiện cụ thể trong triệu chứng để ưu tiên tìm khi Fallback."""
    matches = _SPECIFIC_TECH_KEYWORD_PATTERN.findall(symptom)
    return list(dict.fromkeys(m.strip().upper() for m in matches if m.strip()))[:3]


def _sort_compatible_records(
    records: Sequence[CompatibleSparePartRecord],
    *,
    target_categories: Sequence[AIPartCategory] = (),
    mentioned_codes: Sequence[str] = (),
    limit: int = DEFAULT_MAX_SUGGESTED_PARTS,
) -> list[CompatibleSparePartRecord]:
    deduped: dict[str, CompatibleSparePartRecord] = {}
    for record in records:
        deduped.setdefault(record.part_id, record)

    mentioned_set = {code.upper() for code in mentioned_codes}
    category_rank = {cat: idx for idx, cat in enumerate(target_categories)}
    fallback_rank = len(category_rank)

    ordered = sorted(
        deduped.values(),
        key=lambda item: (
            0 if item.part_code.upper() in mentioned_set else 1,
            category_rank.get(item.category, fallback_rank),
            0 if item.stock_quantity > 0 else 1,
            -item.stock_quantity,
            item.part_code,
            item.part_id,
        ),
    )
    return ordered[:limit]


def _select_relevant_parts(
    records: Sequence[CompatibleSparePartRecord],
    *,
    raw_answer: str | None = None,
    target_categories: Sequence[AIPartCategory] = (),
    limit: int = DEFAULT_MAX_SUGGESTED_PARTS,
) -> list[CompatibleSparePartRecord]:
    """Lọc bỏ linh kiện khác nhóm không liên quan trước khi trả suggested_parts & cảnh báo OOS."""
    if not records:
        return []

    deduped: list[CompatibleSparePartRecord] = list(
        {item.part_id: item for item in records}.values()
    )
    target_set = set(target_categories)
    mentioned_codes = extract_mentioned_part_codes(raw_answer) if raw_answer else []
    mentioned_set = {code.upper() for code in mentioned_codes}

    if raw_answer is not None:
        mentioned_records = [
            item for item in deduped if item.part_code.upper() in mentioned_set
        ]
        if target_set:
            target_records = [item for item in deduped if item.category in target_set]
            # Nếu LLM đã chỉ rõ mã cụ thể (VD: BAT-S23U-01) -> giữ đúng các mã được LLM nhắc
            # (và chỉ giữ trong nhóm mục tiêu hoặc mã thật LLM đề xuất), loại sạch nhóm thừa.
            if mentioned_records:
                selected = mentioned_records
            elif target_records:
                selected = target_records
            else:
                selected = deduped
        elif mentioned_records:
            selected = mentioned_records
        else:
            selected = deduped
    else:
        # Nhánh Fallback: khóa chặt theo target_categories nếu đã xác định được nhóm mục tiêu.
        if target_set:
            selected = [item for item in deduped if item.category in target_set]
        else:
            selected = deduped

    return _sort_compatible_records(
        selected,
        target_categories=target_categories,
        mentioned_codes=mentioned_codes,
        limit=limit,
    )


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
    *,
    oos_check_parts: Sequence[CompatibleSparePartRecord] | None = None,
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

    parts_for_oos = verified_parts if oos_check_parts is None else oos_check_parts
    out_of_stock_codes = [p.part_code for p in parts_for_oos if p.out_of_stock_warning]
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
    target_categories: Sequence[AIPartCategory] = (),
) -> str:
    parts = [f"Triệu chứng/mã lỗi kỹ thuật viên ghi nhận: {payload.symptom}"]
    if payload.focus_criteria_id:
        parts.append(f"Hạng mục BM-02 đang kiểm tra: {payload.focus_criteria_id}.")
    effective_category = (
        payload.preferred_category
        or (target_categories[0] if target_categories else None)
    )
    if effective_category:
        parts.append(f"Nhóm linh kiện mục tiêu cần tra kho: {effective_category}.")
        parts.append(
            f"Hãy gọi công cụ search_compatible_spare_parts với model_id='{context.model_id}' "
            f"và category='{effective_category}' trước khi đề xuất linh kiện."
        )
    else:
        parts.append(
            f"Hãy gọi công cụ search_compatible_spare_parts với model_id='{context.model_id}' "
            "kèm đúng category phù hợp triệu chứng trước khi đề xuất linh kiện."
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
        target_categories = resolve_target_categories(payload, context)
        default_category = target_categories[0] if target_categories else None
        user_text = _build_user_message_text(
            payload,
            context,
            target_categories=target_categories,
        )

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
            # Khóa deadline tổng không vượt ngưỡng timeout riêng của client được tiêm vào
            client_timeout = getattr(client, "timeout_seconds", None)
            if isinstance(client_timeout, (int, float)) and client_timeout < effective_timeout:
                effective_timeout = float(client_timeout)
                client_ceiling = getattr(
                    client,
                    "max_allowed_timeout_seconds",
                    max_timeout_ceiling,
                )
                deadline = MonotonicDeadline(
                    effective_timeout,
                    max_timeout_seconds=float(client_ceiling),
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
                            default_category=default_category,
                            relax_keyword_within_category=True,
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
                        cls._query_fallback_parts(
                            session,
                            context=context,
                            payload=payload,
                            target_categories=target_categories,
                        )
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
                target_categories=target_categories,
                pre_queried_records=queried_records,
            )

        all_verified_parts = _sort_compatible_records(
            queried_records,
            target_categories=target_categories,
            limit=DEFAULT_MAX_SUGGESTED_PARTS,
        )
        relevant_parts = _select_relevant_parts(
            queried_records,
            raw_answer=raw_answer,
            target_categories=target_categories,
            limit=DEFAULT_MAX_SUGGESTED_PARTS,
        )
        sanitized_text, unverified_codes = _sanitize_diagnosis_text(
            raw_answer,
            all_verified_parts,
            oos_check_parts=relevant_parts,
        )
        suggested_payloads = [_to_suggested_part_payload(item) for item in relevant_parts]
        out_of_stock_codes = [
            item.part_code for item in relevant_parts if item.out_of_stock_warning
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
        target_categories: Sequence[AIPartCategory] | None = None,
    ) -> list[CompatibleSparePartRecord]:
        """Truy vấn trực tiếp part_compatibilities theo đúng nhóm mục tiêu & từ khóa kỹ thuật."""
        resolved_categories = (
            list(target_categories)
            if target_categories is not None
            else resolve_target_categories(payload, context)
        )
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

        # 2. Lọc đúng theo nhóm linh kiện mục tiêu (không cộng dồn các nhóm không liên quan)
        for category in resolved_categories:
            rows = PartRepository.search_compatible_spare_parts(
                session,
                model_id=context.model_id,
                category=category,
                limit=DEFAULT_MAX_SUGGESTED_PARTS,
            )
            collected.extend(_records_from_repo_rows(rows))

        # 3. Chỉ trả toàn bộ kho tương thích khi câu hỏi không xác định được nhóm cụ thể nào
        if not collected and not resolved_categories:
            rows = PartRepository.search_compatible_spare_parts(
                session,
                model_id=context.model_id,
                limit=DEFAULT_MAX_SUGGESTED_PARTS,
            )
            collected.extend(_records_from_repo_rows(rows))

        return _sort_compatible_records(
            collected,
            target_categories=resolved_categories,
            limit=DEFAULT_MAX_SUGGESTED_PARTS,
        )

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
        target_categories: Sequence[AIPartCategory] | None = None,
        pre_queried_records: Sequence[CompatibleSparePartRecord] = (),
    ) -> AIDiagnoseResponsePayload:
        """Bước 6 (NFR-07, TR-09): Truy vấn kho trực tiếp & trả banner Fallback chuẩn."""
        resolved_categories = (
            list(target_categories)
            if target_categories is not None
            else resolve_target_categories(payload, context)
        )
        filtered_pre_queried = _select_relevant_parts(
            pre_queried_records,
            raw_answer=None,
            target_categories=resolved_categories,
            limit=DEFAULT_MAX_SUGGESTED_PARTS,
        )
        fallback_parts = (
            filtered_pre_queried
            if filtered_pre_queried
            else cls._query_fallback_parts(
                session,
                context=context,
                payload=payload,
                target_categories=resolved_categories,
            )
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
        elif resolved_categories:
            group_names = ", ".join(
                _CATEGORY_LABELS_VI.get(cat, cat) for cat in resolved_categories
            )
            lines.append(
                f"Hiện kho chưa có linh kiện tương thích thuộc nhóm {group_names} "
                f"cho dòng máy {context.full_model_name}."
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
