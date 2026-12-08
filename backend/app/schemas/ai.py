from __future__ import annotations

from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.part import CANONICAL_PART_CATEGORIES

LLMProviderName = Literal["gemini", "openai"]
LLMToolMode = Literal["auto", "any", "none"]
FailedCriterionStatus = Literal["DEGRADED", "FAIL_REPLACE"]
AIPartCategory = Literal["PIN", "MAN_HINH", "CAMERA", "IC_BO_MACH", "CONG_SAC", "AM_THANH"]
AI_PART_CATEGORIES: tuple[str, ...] = CANONICAL_PART_CATEGORIES


class FailedCriterionInput(BaseModel):
    """Hạng mục BM-02 đang ghi nhận lỗi do kỹ thuật viên gửi kèm khi kiểm định."""

    model_config = ConfigDict(extra="forbid")

    criteria_id: str = Field(
        min_length=2,
        max_length=10,
        description="Mã tiêu chí kiểm định BM-02 (ví dụ: CK04, CK08, CK10).",
    )
    result_status: FailedCriterionStatus = Field(
        default="FAIL_REPLACE",
        description="Mức độ lỗi của tiêu chí (DEGRADED hoặc FAIL_REPLACE).",
    )
    note: str | None = Field(
        default=None,
        max_length=250,
        description="Ghi chú triệu chứng ngắn tại hạng mục kiểm định.",
    )

    @field_validator("criteria_id", mode="before")
    @classmethod
    def normalize_criteria_id(cls, value: str) -> str:
        return str(value).strip().upper()

    @field_validator("note", mode="before")
    @classmethod
    def normalize_note(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = " ".join(str(value).split()).strip()
        return cleaned or None


class FailedCriterionContextItem(BaseModel):
    """Tiêu chí BM-02 lỗi đã đối chiếu đầy đủ metadata từ bảng inspection_criteria."""

    criteria_id: str
    criteria_name: str
    group_name: str
    result_status: FailedCriterionStatus
    is_critical: bool = False
    note: str | None = None


class DeviceDiagnosticContext(BaseModel):
    """Ngữ cảnh kỹ thuật thiết bị nạp từ PostgreSQL cho System Prompt (tuyệt đối 0 PII)."""

    device_id: str
    receipt_code: str
    device_status: str
    model_id: str
    device_type: str
    brand: str
    model_name: str
    storage_capacity: str
    full_model_name: str
    failed_criteria: list[FailedCriterionContextItem] = Field(default_factory=list)
    context_source: Literal["inline_checklist", "latest_inspection", "merged", "none"] = "none"


class LLMToolSpec(BaseModel):
    """Định nghĩa công cụ Function Calling dùng chung cho cả Gemini và OpenAI."""

    name: str = Field(min_length=1, max_length=64)
    description: str = Field(min_length=1, max_length=1000)
    parameters: dict[str, Any] = Field(default_factory=dict)

    def to_openai_schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }

    def to_gemini_declaration(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": self.parameters,
        }


class LLMToolCall(BaseModel):
    """Yêu cầu gọi công cụ trả về từ mô hình LLM."""

    call_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    arguments: dict[str, Any] = Field(default_factory=dict)


class LLMToolResult(BaseModel):
    """Kết quả thực thi công cụ Backend gửi trả về cho lượt tiếp theo của LLM."""

    call_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    content: dict[str, Any] = Field(default_factory=dict)


class LLMMessage(BaseModel):
    """Một thông điệp trong phiên hội thoại Function Calling với LLM."""

    role: Literal["user", "assistant", "tool"]
    text: str = ""
    tool_calls: list[LLMToolCall] = Field(default_factory=list)
    tool_results: list[LLMToolResult] = Field(default_factory=list)
    raw_content: dict[str, Any] | None = None


class LLMTokenUsage(BaseModel):
    """Thống kê số lượng token tiêu thụ của một lượt gọi LLM."""

    prompt_tokens: int = Field(default=0, ge=0)
    output_tokens: int = Field(default=0, ge=0)
    total_tokens: int = Field(default=0, ge=0)


class LLMTurnResult(BaseModel):
    """Kết quả chuẩn hóa của một lượt suy luận hoặc yêu cầu gọi công cụ từ LLM."""

    provider: LLMProviderName
    model: str
    text: str = ""
    tool_calls: list[LLMToolCall] = Field(default_factory=list)
    usage: LLMTokenUsage = Field(default_factory=LLMTokenUsage)
    latency_ms: float = Field(default=0.0, ge=0.0)
    raw_model_content: dict[str, Any] | None = None

    @property
    def has_tool_calls(self) -> bool:
        return bool(self.tool_calls)


class CompatibleSparePartRecord(BaseModel):
    """Một linh kiện kho tương thích dòng máy trả về từ tool search_compatible_spare_parts."""

    part_id: str
    part_code: str
    part_name: str
    category: str
    stock_quantity: int = Field(ge=0)
    min_stock_threshold: int = Field(default=5, ge=0)
    unit_price: Decimal = Field(ge=Decimal("0"))
    technical_note: str | None = None
    out_of_stock_warning: bool = Field(
        description="True khi stock_quantity == 0 (bắt buộc cảnh báo hết hàng)"
    )
    is_low_stock: bool = Field(
        description="True khi stock_quantity <= min_stock_threshold"
    )

    def to_tool_dict(self) -> dict[str, Any]:
        """Xuất dict chuẩn JSON (Bảng 3.9) phục vụ trả về cho LLM Function Calling."""
        return {
            "part_id": self.part_id,
            "part_code": self.part_code,
            "part_name": self.part_name,
            "category": self.category,
            "stock_quantity": self.stock_quantity,
            "unit_price": float(self.unit_price),
            "technical_note": self.technical_note or "",
            "out_of_stock_warning": self.out_of_stock_warning,
            "stock_warning": (
                "HẾT HÀNG (stock_quantity = 0) — cần báo quản lý nhập bổ sung"
                if self.out_of_stock_warning
                else None
            ),
        }


class SearchCompatibleSparePartsOutput(BaseModel):
    """Kết quả chuẩn hóa sau khi thực thi tool search_compatible_spare_parts (AI-007/AI-008)."""

    model_id: str
    applied_category: AIPartCategory | None = None
    applied_keyword: str | None = None
    ignored_category: str | None = None
    model_id_overridden: bool = False
    total: int = Field(ge=0)
    in_stock_count: int = Field(ge=0)
    out_of_stock_count: int = Field(ge=0)
    parts: list[CompatibleSparePartRecord] = Field(default_factory=list)

    def to_llm_payload(self) -> dict[str, Any]:
        """Đóng gói JSON sạch cho lượt phản hồi Function Calling gửi ngược về LLM."""
        notice: str | None = None
        if self.total == 0:
            notice = (
                "Không tìm thấy linh kiện tương thích trong kho theo điều kiện đã lọc; "
                "tuyệt đối không tự bịa mã linh kiện (part_code) ngoài cơ sở dữ liệu."
            )
        elif self.out_of_stock_count > 0:
            notice = (
                "Có linh kiện đã HẾT HÀNG (stock_quantity = 0); bắt buộc cảnh báo rõ "
                "để kỹ thuật viên báo quản lý nhập bổ sung."
            )

        return {
            "model_id": self.model_id,
            "applied_category": self.applied_category,
            "applied_keyword": self.applied_keyword,
            "total": self.total,
            "in_stock_count": self.in_stock_count,
            "out_of_stock_count": self.out_of_stock_count,
            "parts": [part.to_tool_dict() for part in self.parts],
            "notice": notice,
        }
