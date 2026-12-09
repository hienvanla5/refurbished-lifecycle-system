from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class InspectionCriterionPayload(BaseModel):
    """Thông tin một hạng mục trong danh mục 25 tiêu chí kiểm định BM-02."""

    model_config = ConfigDict(from_attributes=True)

    criteria_id: str
    group_name: str
    criteria_name: str
    pass_standard: str
    min_deduction: int
    max_deduction: int
    is_critical: bool
    display_order: int


class CriteriaListPayload(BaseModel):
    """Danh mục tiêu chí kiểm định BM-02 trả về cho GET /api/v1/criteria."""

    form_code: str = "BM-02"
    total: int
    items: list[InspectionCriterionPayload]


class InspectionCriterionUpdateRequest(BaseModel):
    """Payload cập nhật cấu hình khung điểm cho 1 tiêu chí (PATCH /api/v1/criteria/{id})."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "min_deduction": 4,
                "max_deduction": 10,
                "pass_standard": "Dung lượng pin còn từ 85% trở lên, không phồng pin.",
            }
        }
    )

    criteria_name: str | None = Field(
        default=None,
        min_length=1,
        max_length=120,
        description="Tên hạng mục kiểm định",
    )
    pass_standard: str | None = Field(
        default=None,
        min_length=1,
        max_length=1000,
        description="Tiêu chuẩn đạt (PASS) hiển thị cho kỹ thuật viên",
    )
    min_deduction: int | None = Field(
        default=None,
        ge=0,
        le=100,
        description="Điểm trừ tối thiểu (>= 0)",
    )
    max_deduction: int | None = Field(
        default=None,
        ge=0,
        le=100,
        description="Điểm trừ tối đa (>= min_deduction, <= 100)",
    )
    is_critical: bool | None = Field(
        default=None,
        description="Đánh dấu tiêu chí điểm liệt (nếu FAIL_REPLACE sẽ loại máy ở Cổng 1)",
    )

    @field_validator("criteria_name", "pass_standard")
    @classmethod
    def strip_required_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Nội dung tiêu chí không được để trống")
        return cleaned

    @model_validator(mode="after")
    def validate_bounds_and_non_empty(self) -> "InspectionCriterionUpdateRequest":
        if not self.model_fields_set or all(
            getattr(self, field_name) is None
            for field_name in (
                "criteria_name",
                "pass_standard",
                "min_deduction",
                "max_deduction",
                "is_critical",
            )
        ):
            raise ValueError("Cần cung cấp ít nhất một trường hợp lệ để cập nhật tiêu chí")

        if (
            self.min_deduction is not None
            and self.max_deduction is not None
            and self.max_deduction < self.min_deduction
        ):
            raise ValueError(
                "Điểm trừ tối đa (max_deduction) không được nhỏ hơn "
                "điểm trừ tối thiểu (min_deduction)"
            )
        return self
