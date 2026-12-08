from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

LLMProviderName = Literal["gemini", "openai"]
LLMToolMode = Literal["auto", "any", "none"]
FailedCriterionStatus = Literal["DEGRADED", "FAIL_REPLACE"]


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
