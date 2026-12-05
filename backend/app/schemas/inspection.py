from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import DeviceStatus, InspectionResultStatus, OverallGrade
from app.schemas.device import DeviceModelSummaryPayload


def _strip_optional_text(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


def _strip_required_text(value: str, *, label: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{label} không được để trống")
    return cleaned


class InspectionDetailSubmitItem(BaseModel):
    """Một hạng mục trong 25 tiêu chí BM-02 (CK01–CK25) khi Kỹ thuật viên nộp phiếu."""

    criteria_id: str = Field(
        min_length=1,
        max_length=10,
        examples=["CK08"],
        description="Mã tiêu chí BM-02 (CK01 đến CK25)",
    )
    result_status: InspectionResultStatus = Field(
        examples=[InspectionResultStatus.FAIL_REPLACE],
        description="Trạng thái đánh giá hạng mục (PASS, DEGRADED, FAIL_REPLACE)",
    )
    deducted_points: int = Field(
        ge=0,
        examples=[8],
        description="Điểm trừ áp dụng (0 với PASS, nằm trong [min, max] với DEGRADED/FAIL_REPLACE)",
    )
    suggested_part_id: str | None = Field(
        default=None,
        max_length=36,
        examples=["part-bat-ip14p-01"],
        description="Mã linh kiện kho đề xuất thay thế (chỉ dùng cho mục FAIL_REPLACE)",
    )
    note: str | None = Field(
        default=None,
        max_length=2000,
        examples=["Dung lượng pin thực tế còn 79%, cần thay pin mới"],
        description="Ghi chú kỹ thuật chi tiết tại hạng mục",
    )
    evidence_image_url: str | None = Field(
        default=None,
        max_length=1000,
        examples=["/uploads/defects/dev-41f82c10-ck08.jpg"],
        description="Đường dẫn ảnh minh chứng lỗi vừa tải lên",
    )

    @field_validator("criteria_id")
    @classmethod
    def validate_criteria_id(cls, value: str) -> str:
        return _strip_required_text(value, label="Mã tiêu chí BM-02").upper()

    @field_validator("suggested_part_id", "note", "evidence_image_url")
    @classmethod
    def strip_optional_fields(cls, value: str | None) -> str | None:
        return _strip_optional_text(value)


class InspectionSubmitRequest(BaseModel):
    """Payload nộp phiếu kiểm định kỹ thuật BM-02 (POST /api/v1/inspections)."""

    device_id: str = Field(
        min_length=1,
        max_length=36,
        examples=["dev-41f82c10-89ab-4d12-9011-77e812094501"],
        description="ID thiết bị đang ở trạng thái INSPECTING do kỹ thuật viên hiện tại nhận kiểm",
    )
    client_offline_id: str | None = Field(
        default=None,
        max_length=64,
        examples=["room-draft-20261128-009"],
        description=(
            "Khóa idempotency duy nhất từ Room DB Android chống nhân bản phiếu khi đồng bộ lại"
        ),
    )
    details: list[InspectionDetailSubmitItem] = Field(
        min_length=1,
        description="Danh sách đầy đủ 25/25 hạng mục BM-02 (CK01–CK25)",
    )

    @field_validator("device_id")
    @classmethod
    def validate_device_id(cls, value: str) -> str:
        return _strip_required_text(value, label="Mã thiết bị")

    @field_validator("client_offline_id")
    @classmethod
    def strip_client_offline_id(cls, value: str | None) -> str | None:
        return _strip_optional_text(value)


class SuggestedPartSummaryPayload(BaseModel):
    """Thông tin linh kiện đề xuất gắn tại một hạng mục kiểm định FAIL_REPLACE."""

    model_config = ConfigDict(from_attributes=True)

    part_id: str
    part_code: str
    part_name: str
    category: str
    unit_price: Decimal
    stock_quantity: int
    is_out_of_stock: bool


class InspectionDetailItemPayload(BaseModel):
    """Chi tiết một hạng mục kiểm định kèm thông số tiêu chí BM-02 & linh kiện đề xuất."""

    detail_id: str
    criteria_id: str
    group_name: str
    criteria_name: str
    pass_standard: str
    min_deduction: int
    max_deduction: int
    is_critical: bool
    display_order: int
    result_status: InspectionResultStatus
    deducted_points: int
    suggested_part_id: str | None = None
    suggested_part: SuggestedPartSummaryPayload | None = None
    note: str | None = None
    evidence_image_url: str | None = None


class InspectionRecordPayload(BaseModel):
    """Chi tiết đầy đủ phiếu kiểm định BM-02, điểm, hạng, giá đề xuất & 25 hạng mục."""

    record_id: str
    device_id: str
    receipt_code: str
    imei_1: str
    device_status: DeviceStatus
    device_model: DeviceModelSummaryPayload
    technician_id: str
    technician_name: str | None = None
    approved_by: str | None = None
    approved_by_name: str | None = None
    client_offline_id: str | None = None
    overall_score: int
    overall_grade: OverallGrade
    total_replacement_cost: Decimal
    suggested_price: Decimal | None = None
    final_retail_price: Decimal | None = None
    seller_agreed: bool | None = None
    is_locked: bool
    locked_at: datetime | None = None
    created_at: datetime
    is_rejected: bool
    requires_refurbish: bool
    recommended_warranty_months: int | None = None
    rejected_reasons: list[str] = Field(default_factory=list)
    is_idempotent_replay: bool = False
    details: list[InspectionDetailItemPayload]


class SellerDecisionRequest(BaseModel):
    """Payload ghi nhận quyết định đồng ý hoặc từ chối giá của người bán tại Cổng 2."""

    seller_agreed: bool = Field(
        examples=[True],
        description=(
            "True nếu người bán đồng ý giá thu mua (chuyển WAITING_APPROVAL); "
            "False nếu từ chối bán (chuyển RETURNED_TO_SELLER)"
        ),
    )
    note: str | None = Field(
        default=None,
        max_length=1000,
        examples=["Người bán đã xác nhận mức giá thu mua và đồng ý sửa chữa/tân trang"],
        description="Ghi chú thêm tại quầy về thỏa thuận với người bán",
    )

    @field_validator("note")
    @classmethod
    def strip_note(cls, value: str | None) -> str | None:
        return _strip_optional_text(value)


class SellerDecisionPayload(BaseModel):
    """Kết quả xử lý Cổng 2 sau khi ghi nhận seller_agreed (PATCH /seller-decision)."""

    record_id: str
    device_id: str
    receipt_code: str
    imei_1: str
    previous_device_status: DeviceStatus
    device_status: DeviceStatus
    overall_score: int
    overall_grade: OverallGrade
    total_replacement_cost: Decimal
    suggested_price: Decimal | None = None
    seller_agreed: bool
    requires_refurbish: bool
    decided_by: str
    decided_by_name: str | None = None
    decided_at: datetime
    next_step_hint: str


class ApprovePartItemOverride(BaseModel):
    """Điều chỉnh hoặc chỉ định linh kiện xuất kho cho một hạng mục FAIL_REPLACE tại Cổng 3."""

    criteria_id: str = Field(
        min_length=1,
        max_length=10,
        examples=["CK08"],
        description="Mã tiêu chí BM-02 đang ở trạng thái FAIL_REPLACE trên phiếu kiểm định",
    )
    part_id: str = Field(
        min_length=1,
        max_length=36,
        examples=["part-bat-ip14p-01"],
        description="ID linh kiện kho cần xuất (ghi đè suggested_part_id nếu Admin điều chỉnh)",
    )
    quantity: int = Field(
        default=1,
        ge=1,
        le=50,
        examples=[1],
        description="Số lượng linh kiện xuất kho cho hạng mục (mặc định 1, phải > 0)",
    )

    @field_validator("criteria_id")
    @classmethod
    def validate_criteria_id(cls, value: str) -> str:
        return _strip_required_text(value, label="Mã tiêu chí BM-02").upper()

    @field_validator("part_id")
    @classmethod
    def validate_part_id(cls, value: str) -> str:
        return _strip_required_text(value, label="Mã định danh linh kiện")


class ApprovePartsRequest(BaseModel):
    """Payload duyệt xuất kho linh kiện Cổng 3 (POST /inspections/{record_id}/approve-parts)."""

    items: list[ApprovePartItemOverride] | None = Field(
        default=None,
        min_length=1,
        description=(
            "Danh sách điều chỉnh linh kiện hoặc số lượng xuất theo từng criteria_id FAIL_REPLACE. "
            "Bỏ trống hoặc null để tự động xuất toàn bộ suggested_part_id (số lượng 1) trên phiếu."
        ),
    )
    note: str | None = Field(
        default=None,
        max_length=1000,
        examples=["Quản trị viên duyệt xuất kho linh kiện chuẩn cho kỹ thuật viên thay thế"],
        description="Ghi chú duyệt xuất kho tại Cổng 3",
    )

    @field_validator("note")
    @classmethod
    def strip_note(cls, value: str | None) -> str | None:
        return _strip_optional_text(value)


class ApprovedReplacementItemPayload(BaseModel):
    """Thông tin một dòng replacement_history vừa tạo kèm tồn kho còn lại sau xuất kho."""

    replacement_id: str
    criteria_id: str
    part_id: str
    part_code: str
    part_name: str
    category: str
    quantity: int
    unit_cost_snapshot: Decimal
    line_total_cost: Decimal
    remaining_stock: int
    min_stock_threshold: int
    is_low_stock: bool
    is_out_of_stock: bool
    is_overridden: bool
    original_suggested_part_id: str | None = None
    approved_by: str
    approved_by_name: str | None = None
    replaced_by: str | None = None
    replaced_at: datetime


class ApprovePartsPayload(BaseModel):
    """Kết quả duyệt xuất kho nguyên tử Cổng 3 (WAITING_APPROVAL -> REFURBISHING, BR-05)."""

    record_id: str
    device_id: str
    receipt_code: str
    imei_1: str
    previous_device_status: DeviceStatus
    device_status: DeviceStatus
    approved_by: str
    approved_by_name: str | None = None
    approved_at: datetime
    total_items_issued: int
    total_units_issued: int
    approved_total_cost: Decimal
    items: list[ApprovedReplacementItemPayload]
    next_step_hint: str
