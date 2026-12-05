from pydantic import BaseModel, ConfigDict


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
