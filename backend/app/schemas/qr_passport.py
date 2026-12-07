from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from app.models.enums import (
    DeviceStatus,
    DeviceType,
    ImageType,
    InspectionResultStatus,
    OverallGrade,
    WarrantyTicketStatus,
)


class DeviceQrLabelPayload(BaseModel):
    """Dữ liệu & ảnh tem QR PNG chỉ đọc trả về cho GET /api/v1/devices/{id}/qr-label (TR-06)."""

    device_id: str
    receipt_code: str
    status: DeviceStatus
    device_type: DeviceType
    brand: str
    model_name: str
    storage_capacity: str
    color: str | None = None
    masked_imei: str = Field(
        description="IMEI đã che các chữ số đầu để in trên tem dán thiết bị",
    )
    overall_score: int = Field(ge=0, le=100)
    overall_grade: OverallGrade
    final_retail_price: Decimal | None = None
    recommended_warranty_months: int | None = None
    locked_at: datetime
    qr_code: str = Field(
        min_length=64,
        max_length=64,
        description="Token QR Passport 64 ký tự hex cố định sau khi khóa bất biến (BR-06)",
    )
    public_trace_url: str = Field(
        description="Đường dẫn trang Hộ chiếu Sản phẩm Số được mã hóa trực tiếp trong ảnh QR",
    )
    qr_image_mime_type: Literal["image/png"] = "image/png"
    qr_image_base64: str = Field(
        description="Chuỗi Base64 thuần của ảnh tem QR PNG tạo bởi thư viện qrcode",
    )
    qr_image_data_url: str = Field(
        description="Data URI ảnh PNG (data:image/png;base64,...) dùng hiển thị và in tem ngay",
    )
    can_mark_ready: bool = Field(
        description="True khi máy đang ở LOCKED và chờ xác nhận dán tem chuyển READY_FOR_SALE",
    )
    is_reprint: bool = Field(
        description="True khi máy đã vượt qua LOCKED (in lại tem với cùng token QR cố định)",
    )


class MarkDeviceReadyRequest(BaseModel):
    """Payload tùy chọn khi xác nhận đã dán tem QR (POST /api/v1/devices/{id}/mark-ready)."""

    note: str | None = Field(
        default=None,
        max_length=500,
        examples=["Đã in và dán tem QR lên mặt lưng thiết bị, đưa lên kệ bán lẻ"],
        description="Ghi chú xác nhận dán tem QR (không bắt buộc)",
    )

    @field_validator("note")
    @classmethod
    def strip_note(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class MarkDeviceReadyPayload(BaseModel):
    """Kết quả chuyển trạng thái LOCKED -> READY_FOR_SALE sau khi dán tem QR (TR-06)."""

    device_id: str
    receipt_code: str
    previous_status: DeviceStatus
    status: DeviceStatus
    qr_code: str
    public_trace_url: str
    marked_by: str
    marked_by_name: str
    marked_at: datetime
    note: str | None = None
    next_step_hint: str


# ---------------------------------------------------------------------------
# Public DPP Trace DTOs — Hoàn toàn độc lập, TUYỆT ĐỐI 0 PII (BR-06, NFR-03)
# ---------------------------------------------------------------------------


class PublicTraceDeviceInfoPayload(BaseModel):
    """Thông tin thiết bị công khai trên trang tra cứu QR (không chứa PII khách hàng)."""

    device_type: DeviceType
    brand: str
    model_name: str
    storage_capacity: str
    color: str | None = None
    masked_imei: str = Field(
        description="IMEI đã che các chữ số đầu, chỉ hiển thị 4 số cuối để đối chiếu tại quầy",
    )
    accessories_note: str | None = None
    specs_json: dict[str, Any] | None = None


class PublicTraceInspectionSummaryPayload(BaseModel):
    """Tóm tắt chất lượng kiểm định & tình trạng pin hiển thị đầu trang DPP."""

    overall_score: int = Field(ge=0, le=100)
    overall_grade: OverallGrade
    is_locked: bool
    locked_at: datetime
    final_retail_price: Decimal | None = None
    recommended_warranty_months: int | None = None
    battery_status: Literal["REPLACED_NEW", "ORIGINAL_GOOD", "DEGRADED"]
    battery_replaced: bool
    battery_health_note: str
    passed_criteria_count: int = Field(ge=0, le=25)
    degraded_criteria_count: int = Field(ge=0, le=25)
    replaced_criteria_count: int = Field(ge=0, le=25)
    total_criteria_count: int = Field(ge=0, le=25)


class PublicTraceReplacementItemPayload(BaseModel):
    """Một linh kiện đã thay thế công khai trên trang DPP (không lộ đơn giá vốn/nhân sự)."""

    criteria_id: str | None = None
    criteria_name: str | None = None
    part_category: str | None = None
    part_name: str
    quantity: int = Field(ge=1)
    replaced_at: datetime


class PublicTraceWarrantyHistoryItemPayload(BaseModel):
    """Tóm tắt một lượt bảo hành điện tử công khai (không chứa thông tin cá nhân)."""

    ticket_status: WarrantyTicketStatus
    issue_summary: str
    resolution_note: str | None = None
    created_at: datetime
    closed_at: datetime | None = None


class PublicTraceWarrantyPayload(BaseModel):
    """Thông tin bảo hành điện tử công khai theo hạng thiết bị (TR-07)."""

    status: Literal["NOT_ACTIVATED", "ACTIVE", "EXPIRED", "IN_WARRANTY"]
    warranty_months: int | None = None
    start_date: date | None = None
    end_date: date | None = None
    repair_count: int = Field(ge=0)
    warranty_history: list[PublicTraceWarrantyHistoryItemPayload] = Field(default_factory=list)


class PublicTraceCriteriaItemPayload(BaseModel):
    """Chi tiết một hạng mục trong bảng 25 tiêu chí BM-02 trên trang DPP công khai."""

    display_order: int
    group_name: str
    criteria_name: str
    pass_standard: str
    result_status: InspectionResultStatus
    deducted_points: int = Field(ge=0)
    was_replaced: bool = False
    note: str | None = None
    evidence_image_url: str | None = None


class PublicTraceImageItemPayload(BaseModel):
    """Ảnh hiện trạng 4 góc thiết bị hiển thị công khai trên trang DPP."""

    image_type: ImageType
    image_url: str
    captured_at: datetime


class PublicTracePayload(BaseModel):
    """Hộ chiếu Sản phẩm Số công khai cho GET /api/v1/public/trace/{qr_code} (0 PII, BR-06)."""

    qr_code: str = Field(min_length=64, max_length=64)
    device_status: DeviceStatus
    device_info: PublicTraceDeviceInfoPayload
    inspection_summary: PublicTraceInspectionSummaryPayload
    replacement_history: list[PublicTraceReplacementItemPayload] = Field(default_factory=list)
    electronic_warranty: PublicTraceWarrantyPayload
    inspection_details: list[PublicTraceCriteriaItemPayload] = Field(default_factory=list)
    device_images: list[PublicTraceImageItemPayload] = Field(default_factory=list)
    privacy_commitment: str
