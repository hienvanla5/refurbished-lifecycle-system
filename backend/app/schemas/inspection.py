from datetime import datetime
from decimal import Decimal
from typing import Literal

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
    total_replacements: int = 0
    completed_replacements: int = 0
    pending_replacements: int = 0
    is_refurbish_completed: bool = False
    ready_for_lock: bool = False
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


class CompleteRefurbishRequest(BaseModel):
    """Payload Technician xác nhận hoàn tất thay linh kiện (POST /complete-refurbish, TR-05)."""

    replacement_ids: list[str] | None = Field(
        default=None,
        min_length=1,
        examples=[["rep-11111111-2222-3333-4444-555555555555"]],
        description=(
            "Danh sách replacement_id cụ thể cần xác nhận hoàn tất thay thế. "
            "Bỏ trống hoặc null để xác nhận hoàn tất toàn bộ linh kiện đang chờ của phiếu."
        ),
    )
    note: str | None = Field(
        default=None,
        max_length=1000,
        examples=["Đã thay pin mới chính hãng, đo sạc ổn định 100%, thiết bị sẵn sàng khóa phiếu"],
        description="Ghi chú nghiệm thu kỹ thuật sau khi thay linh kiện",
    )

    @field_validator("replacement_ids")
    @classmethod
    def validate_replacement_ids(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        cleaned: list[str] = []
        for item in value:
            cleaned.append(_strip_required_text(item, label="Mã bản ghi thay thế linh kiện"))
        return cleaned

    @field_validator("note")
    @classmethod
    def strip_note(cls, value: str | None) -> str | None:
        return _strip_optional_text(value)


class RefurbishedReplacementItemPayload(BaseModel):
    """Thông tin một dòng replacement_history sau bước xác nhận hoàn tất thay thế (TR-05)."""

    replacement_id: str
    criteria_id: str | None = None
    part_id: str
    part_code: str
    part_name: str
    category: str
    quantity: int
    unit_cost_snapshot: Decimal | None = Field(
        default=None,
        description="Đơn giá vốn linh kiện tại thời điểm xuất kho (ẩn thành null với TECHNICIAN)",
    )
    approved_by: str
    approved_by_name: str | None = None
    replaced_by: str | None = None
    replaced_by_name: str | None = None
    replaced_at: datetime
    is_completed: bool
    completed_in_this_request: bool


class CompleteRefurbishPayload(BaseModel):
    """Kết quả xác nhận thay thế linh kiện & tính lại điểm/hạng (TR-05, BR-03)."""

    record_id: str
    device_id: str
    receipt_code: str
    imei_1: str
    device_status: DeviceStatus
    previous_overall_score: int
    overall_score: int
    restored_points: int
    previous_overall_grade: OverallGrade
    overall_grade: OverallGrade
    has_major_module_replacement: bool
    recommended_warranty_months: int | None = None
    total_replacement_cost: Decimal
    suggested_price: Decimal | None = None
    completed_by: str
    completed_by_name: str | None = None
    completed_at: datetime
    total_replacements: int
    completed_replacements: int
    pending_replacements: int
    is_refurbish_completed: bool
    ready_for_lock: bool
    restored_criteria_ids: list[str]
    items: list[RefurbishedReplacementItemPayload]
    next_step_hint: str


class LockInspectionRequest(BaseModel):
    """Payload chốt giá bán lẻ & khóa bất biến phiếu kiểm định (POST /lock, BR-04, BR-06)."""

    final_retail_price: Decimal = Field(
        gt=Decimal("0"),
        max_digits=12,
        decimal_places=2,
        examples=[Decimal("15990000.00")],
        description="Giá bán lẻ cuối cùng (VNĐ, > 0) do Quản trị viên duyệt trước khi niêm phong",
    )
    note: str | None = Field(
        default=None,
        max_length=1000,
        examples=["Quản trị viên duyệt giá bán lẻ và khóa bất biến hồ sơ kiểm định"],
        description="Ghi chú duyệt khóa bất biến lưu vào nhật ký kiểm toán",
    )

    @field_validator("note")
    @classmethod
    def strip_note(cls, value: str | None) -> str | None:
        return _strip_optional_text(value)


class LockInspectionPayload(BaseModel):
    """Kết quả khóa bất biến phiếu kiểm định & sinh token QR Passport 64 ký tự (BR-04, BR-06)."""

    record_id: str
    device_id: str
    receipt_code: str
    imei_1: str
    previous_device_status: DeviceStatus
    device_status: DeviceStatus
    lock_branch: Literal["DIRECT_WITHOUT_REPLACEMENT", "AFTER_REFURBISH"]
    overall_score: int
    overall_grade: OverallGrade
    recommended_warranty_months: int | None = None
    total_replacement_cost: Decimal
    suggested_price: Decimal | None = None
    final_retail_price: Decimal
    is_locked: bool
    locked_at: datetime
    approved_by: str
    approved_by_name: str | None = None
    qr_code: str
    public_trace_url: str
    next_step_hint: str
