from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any, cast

from sqlalchemy.orm import Session

from app.repositories.part_repository import PartRepository
from app.schemas.ai import (
    AI_PART_CATEGORIES,
    AIPartCategory,
    CompatibleSparePartRecord,
    LLMToolCall,
    LLMToolResult,
    LLMToolSpec,
    SearchCompatibleSparePartsOutput,
)

SEARCH_COMPATIBLE_SPARE_PARTS_TOOL_NAME = "search_compatible_spare_parts"
DEFAULT_TOOL_RESULT_LIMIT = 10
MAX_TOOL_RESULT_LIMIT = 25
MAX_KEYWORD_LENGTH = 100

_VALID_AI_CATEGORIES: frozenset[str] = frozenset(AI_PART_CATEGORIES)
# Khớp mã linh kiện có >= 2 dấu gạch ngang (vd BAT-IP14P-01, IC-PMIC-PM8550-01)
# hoặc mã 2 đoạn bắt đầu bằng tiền tố linh kiện chuẩn (tránh bắt nhầm BM-02, Wi-Fi, USB-C).
_PART_CODE_PATTERN = re.compile(
    r"\b(?:"
    r"[A-Z]{2,6}-[A-Z0-9]{2,16}(?:-[A-Z0-9]{1,10})+"
    r"|(?:BAT|PIN|SCR|LCD|OLED|CAM|IC|CHG|SPK|MIC|PART)-[A-Z0-9]{2,16}"
    r")\b"
)

SEARCH_COMPATIBLE_SPARE_PARTS_PARAMETERS: dict[str, Any] = {
    "type": "object",
    "properties": {
        "model_id": {
            "type": "string",
            "description": "UUID của dòng máy trong bảng device_models",
        },
        "category": {
            "type": "string",
            "enum": list(AI_PART_CATEGORIES),
            "description": (
                "Nhóm linh kiện mục tiêu theo triệu chứng đang hỏi (luôn truyền đúng 1 nhóm: "
                "PIN, MAN_HINH, CAMERA, IC_BO_MACH, CONG_SAC hoặc AM_THANH để tránh trả "
                "linh kiện nhóm khác)"
            ),
        },
        "keyword": {
            "type": "string",
            "description": "Từ khóa tên linh kiện hoặc mã IC",
        },
    },
    "required": ["model_id"],
}

SEARCH_COMPATIBLE_SPARE_PARTS_TOOL = LLMToolSpec(
    name=SEARCH_COMPATIBLE_SPARE_PARTS_TOOL_NAME,
    description=(
        "Truy vấn danh sách linh kiện tương thích với dòng máy hiện tại trong kho "
        "cùng tồn kho thực tế và đơn giá."
    ),
    parameters=SEARCH_COMPATIBLE_SPARE_PARTS_PARAMETERS,
)


def get_ai_tool_specs() -> list[LLMToolSpec]:
    """Danh sách chuẩn các công cụ Function Calling cung cấp cho LLM."""
    return [SEARCH_COMPATIBLE_SPARE_PARTS_TOOL]


def get_openai_tool_schemas() -> list[dict[str, Any]]:
    """Xuất danh sách Tool JSON Schema theo định dạng OpenAI Chat Completions."""
    return [spec.to_openai_schema() for spec in get_ai_tool_specs()]


def get_gemini_tool_declarations() -> list[dict[str, Any]]:
    """Xuất danh sách Function Declaration theo định dạng Gemini REST API."""
    return [spec.to_gemini_declaration() for spec in get_ai_tool_specs()]


def normalize_ai_part_category(
    raw_category: Any,
) -> tuple[AIPartCategory | None, str | None]:
    """Chuẩn hóa và kiểm tra nhóm linh kiện thuộc đúng 6 giá trị Bảng 3.9.

    Trả về `(applied_category, ignored_category)`:
    - Nếu hợp lệ: `(category, None)`
    - Nếu bỏ trống: `(None, None)`
    - Nếu nằm ngoài 6 nhóm chuẩn: `(None, normalized_text)` để không gây lỗi vòng gọi tool.
    """
    if raw_category is None:
        return None, None
    if not isinstance(raw_category, str):
        cleaned_other = str(raw_category).strip().upper()
        return None, cleaned_other or None

    cleaned = "_".join(raw_category.replace("-", " ").split()).strip().upper()
    if not cleaned:
        return None, None
    if cleaned in _VALID_AI_CATEGORIES:
        return cast(AIPartCategory, cleaned), None
    return None, cleaned


def normalize_search_keyword(raw_keyword: Any) -> str | None:
    """Làm sạch từ khóa tìm kiếm do LLM truyền vào (giới hạn độ dài an toàn)."""
    if raw_keyword is None or not isinstance(raw_keyword, str):
        return None
    cleaned = " ".join(raw_keyword.split()).strip()
    if not cleaned:
        return None
    return cleaned[:MAX_KEYWORD_LENGTH]


def extract_mentioned_part_codes(text: str) -> list[str]:
    """Trích xuất các chuỗi mang định dạng mã linh kiện (vd BAT-IP14P-01) trong phản hồi."""
    if not text:
        return []
    found = _PART_CODE_PATTERN.findall(text.upper())
    return list(dict.fromkeys(found))


def find_unverified_part_codes(
    text: str,
    verified_parts: Sequence[CompatibleSparePartRecord],
) -> list[str]:
    """Phát hiện mã part_code xuất hiện trong phản hồi nhưng không có trong kho đã truy vấn."""
    allowed_codes = {part.part_code.upper() for part in verified_parts}
    return [code for code in extract_mentioned_part_codes(text) if code not in allowed_codes]


class SparePartsToolExecutor:
    """Bộ chuẩn hóa tham số và thực thi Tool search_compatible_spare_parts (AI-007 & AI-008)."""

    @staticmethod
    def execute_search_compatible_spare_parts(
        session: Session,
        *,
        raw_arguments: Mapping[str, Any] | None = None,
        locked_model_id: str | None = None,
        default_category: AIPartCategory | None = None,
        relax_keyword_within_category: bool = False,
        limit: int = DEFAULT_TOOL_RESULT_LIMIT,
    ) -> SearchCompatibleSparePartsOutput:
        """Thực thi truy vấn kho linh kiện tương thích với khóa an toàn theo dòng máy hiện tại.

        Khi `locked_model_id` được cung cấp (từ `DeviceDiagnosticContext.model_id`),
        hàm luôn ép dùng `locked_model_id` nhằm ngăn LLM truy vấn nhầm sang dòng máy khác
        hoặc bị dẫn hướng sai qua prompt injection.

        Khi LLM bỏ trống cả `category` và `keyword` nhưng ngữ cảnh đã xác định `default_category`,
        hàm tự áp dụng `default_category` để tránh quét tràn toàn bộ 6 nhóm linh kiện của dòng máy.
        """
        args = dict(raw_arguments or {})
        raw_model = args.get("model_id")
        requested_model_id = raw_model.strip() if isinstance(raw_model, str) else ""

        model_id_overridden = False
        if locked_model_id is not None and locked_model_id.strip():
            effective_model_id = locked_model_id.strip()
            if requested_model_id and requested_model_id != effective_model_id:
                model_id_overridden = True
        else:
            if not requested_model_id:
                raise ValueError("Tham số bắt buộc 'model_id' không được để trống")
            effective_model_id = requested_model_id

        applied_category, ignored_category = normalize_ai_part_category(args.get("category"))
        applied_keyword = normalize_search_keyword(args.get("keyword"))
        if applied_category is None and applied_keyword is None and default_category is not None:
            applied_category = default_category

        safe_limit = max(1, min(int(limit), MAX_TOOL_RESULT_LIMIT))

        rows = PartRepository.search_compatible_spare_parts(
            session,
            model_id=effective_model_id,
            category=applied_category,
            keyword=applied_keyword,
            limit=safe_limit,
        )
        # Nếu LLM truyền keyword mô tả dài kèm category hợp lệ làm kết quả SQL rỗng,
        # tự nới bỏ keyword nhưng vẫn giữ khóa chặt đúng category (không làm rộng sang nhóm khác).
        if (
            not rows
            and relax_keyword_within_category
            and applied_category is not None
            and applied_keyword is not None
            and not extract_mentioned_part_codes(applied_keyword)
        ):
            rows = PartRepository.search_compatible_spare_parts(
                session,
                model_id=effective_model_id,
                category=applied_category,
                keyword=None,
                limit=safe_limit,
            )
            if rows:
                applied_keyword = None

        records = [
            CompatibleSparePartRecord(
                part_id=part.part_id,
                part_code=part.part_code,
                part_name=part.part_name,
                category=part.category,
                stock_quantity=int(part.stock_quantity),
                min_stock_threshold=int(part.min_stock_threshold),
                unit_price=part.unit_price,
                technical_note=technical_note,
                out_of_stock_warning=part.stock_quantity == 0,
                is_low_stock=part.stock_quantity <= part.min_stock_threshold,
            )
            for part, technical_note in rows
        ]

        in_stock_count = sum(1 for item in records if not item.out_of_stock_warning)
        out_of_stock_count = len(records) - in_stock_count

        return SearchCompatibleSparePartsOutput(
            model_id=effective_model_id,
            applied_category=applied_category,
            applied_keyword=applied_keyword,
            ignored_category=ignored_category,
            model_id_overridden=model_id_overridden,
            total=len(records),
            in_stock_count=in_stock_count,
            out_of_stock_count=out_of_stock_count,
            parts=records,
        )

    @classmethod
    def dispatch_tool_call(
        cls,
        session: Session,
        *,
        tool_call: LLMToolCall,
        locked_model_id: str,
        default_category: AIPartCategory | None = None,
        relax_keyword_within_category: bool = False,
        limit: int = DEFAULT_TOOL_RESULT_LIMIT,
    ) -> tuple[LLMToolResult, list[CompatibleSparePartRecord]]:
        """Điều phối yêu cầu gọi tool từ LLM và đóng gói LLMToolResult an toàn JSON."""
        if tool_call.name != SEARCH_COMPATIBLE_SPARE_PARTS_TOOL_NAME:
            return (
                LLMToolResult(
                    call_id=tool_call.call_id,
                    name=tool_call.name,
                    content={
                        "error": f"Công cụ '{tool_call.name}' không được hỗ trợ",
                        "allowed_tools": [SEARCH_COMPATIBLE_SPARE_PARTS_TOOL_NAME],
                        "parts": [],
                    },
                ),
                [],
            )

        output = cls.execute_search_compatible_spare_parts(
            session,
            raw_arguments=tool_call.arguments,
            locked_model_id=locked_model_id,
            default_category=default_category,
            relax_keyword_within_category=relax_keyword_within_category,
            limit=limit,
        )
        return (
            LLMToolResult(
                call_id=tool_call.call_id,
                name=tool_call.name,
                content=output.to_llm_payload(),
            ),
            output.parts,
        )
