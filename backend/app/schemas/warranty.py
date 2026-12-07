from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.enums import (
    DeviceStatus,
    OverallGrade,
    PaymentMethod,
    WarrantyTicketStatus,
)
from app.schemas.device import DeviceModelSummaryPayload, MaskedSellerPayload

WarrantyCoverageStatus = Literal["NO_INVOICE", "ACTIVE", "IN_WARRANTY", "EXPIRED"]


def _strip_optional_text(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


class WarrantyTechnicianOptionPayload(BaseModel):
    """Thông tin gọn kỹ thuật viên đang hoạt động để gán phiếu bảo hành."""

    user_id: str
    full_name: str
    open_ticket_count: int = 0


class WarrantyTechnicianListPayload(BaseModel):
    """Danh sách kỹ thuật viên sẵn sàng tiếp nhận xử lý bảo hành."""

    total: int
    items: list[WarrantyTechnicianOptionPayload]


class WarrantyInvoiceSummaryPayload(BaseModel):
    """Thông tin hóa đơn bán lẻ & hạn bảo hành điện tử (che PII người mua)."""

    invoice_id: str
    invoice_code: str
    sale_price: Decimal
    payment_method: PaymentMethod
    warranty_months: int
    warranty_start_date: date
    warranty_end_date: date
    sold_at: datetime
    salesperson_id: str
    salesperson_name: str | None = None
    buyer: MaskedSellerPayload


class WarrantyTicketItemPayload(BaseModel):
    """Thông tin chi tiết một phiếu bảo hành điện tử."""

    ticket_id: str
    ticket_code: str
    device_id: str
    receipt_code: str
    imei_1: str
    imei_2: str | None = None
    color: str | None = None
    device_status: DeviceStatus
    device_model: DeviceModelSummaryPayload
    invoice_id: str
    invoice_code: str
    warranty_months: int
    warranty_start_date: date
    warranty_end_date: date
    is_within_warranty: bool
    buyer: MaskedSellerPayload
    received_by: str
    received_by_name: str | None = None
    technician_id: str | None = None
    technician_name: str | None = None
    issue_description: str
    intake_image_url: str | None = None
    ticket_status: WarrantyTicketStatus
    previous_status: WarrantyTicketStatus | None = None
    resolution_note: str | None = None
    created_at: datetime
    closed_at: datetime | None = None
    allowed_next_statuses: list[WarrantyTicketStatus] = Field(default_factory=list)
    qr_code: str | None = None
    public_trace_url: str | None = None


class WarrantyLookupPayload(BaseModel):
    """Kết quả tra cứu hạn bảo hành điện tử theo IMEI, mã QR, mã hóa đơn hoặc mã phiếu."""

    query_normalized: str
    device_id: str
    receipt_code: str
    imei_1: str
    imei_2: str | None = None
    serial_number: str | None = None
    color: str | None = None
    device_status: DeviceStatus
    device_model: DeviceModelSummaryPayload
    overall_score: int | None = None
    overall_grade: OverallGrade | None = None
    qr_code: str | None = None
    public_trace_url: str | None = None
    has_invoice: bool
    sales_invoice: WarrantyInvoiceSummaryPayload | None = None
    warranty_status: WarrantyCoverageStatus
    is_within_warranty: bool
    days_remaining: int = 0
    days_expired: int = 0
    can_create_ticket: bool
    ineligible_reason: str | None = None
    open_ticket: WarrantyTicketItemPayload | None = None
    warranty_tickets: list[WarrantyTicketItemPayload] = Field(default_factory=list)
    available_technicians: list[WarrantyTechnicianOptionPayload] = Field(default_factory=list)


class WarrantyTicketCreateRequest(BaseModel):
    """Payload tạo phiếu tiếp nhận bảo hành (POST /api/v1/warranties/tickets)."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "device_id": "dev-41f82c10-89ab-4d12-9011-77e812094501",
                "issue_description": "Loa ngoài bị rè khi bật âm lượng trên 70%, máy không rơi vỡ",
                "technician_id": None,
                "intake_image_url": "/uploads/warranty/dev-41f82c10-intake.jpg",
            }
        }
    )

    device_id: str = Field(
        min_length=1,
        max_length=36,
        description="Mã thiết bị đang ở trạng thái SOLD và còn hạn bảo hành",
    )
    issue_description: str = Field(
        min_length=5,
        max_length=2000,
        description="Mô tả chi tiết tình trạng sự cố khách hàng phản ánh (tối thiểu 5 ký tự)",
    )
    technician_id: str | None = Field(
        default=None,
        max_length=36,
        description="Mã kỹ thuật viên được phân công xử lý (tùy chọn; để trống vào hàng chờ)",
    )
    intake_image_url: str | None = Field(
        default=None,
        max_length=1000,
        description="Đường dẫn ảnh tiếp nhận bảo hành (WARRANTY_INTAKE) vừa tải lên (tùy chọn)",
    )

    @field_validator("device_id")
    @classmethod
    def validate_device_id(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("device_id không được để trống")
        return cleaned

    @field_validator("issue_description")
    @classmethod
    def validate_issue_description(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 5:
            raise ValueError("Mô tả sự cố bảo hành cần tối thiểu 5 ký tự rõ ràng")
        return cleaned

    @field_validator("technician_id", "intake_image_url")
    @classmethod
    def validate_optional_fields(cls, value: str | None) -> str | None:
        return _strip_optional_text(value)


class WarrantyTicketStatusUpdateRequest(BaseModel):
    """Payload cập nhật tiến độ hoặc đóng phiếu bảo hành (PATCH /warranties/tickets/{id}/status)."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "ticket_status": "COMPLETED",
                "resolution_note": (
                    "Đã vệ sinh và thay loa ngoài bảo hành miễn phí, kiểm tra đạt chuẩn"
                ),
            }
        }
    )

    ticket_status: WarrantyTicketStatus = Field(
        description="Trạng thái đích (DIAGNOSING, REPAIRING, COMPLETED hoặc REJECTED)",
    )
    technician_id: str | None = Field(
        default=None,
        max_length=36,
        description="Phân công hoặc cập nhật kỹ thuật viên phụ trách (tùy chọn)",
    )
    resolution_note: str | None = Field(
        default=None,
        max_length=2000,
        description=(
            "Ghi chú chẩn đoán hoặc kết quả xử lý; BẮT BUỘC tối thiểu 5 ký tự khi đóng "
            "COMPLETED hoặc REJECTED"
        ),
    )

    @field_validator("technician_id", "resolution_note")
    @classmethod
    def validate_optional_fields(cls, value: str | None) -> str | None:
        return _strip_optional_text(value)

    @model_validator(mode="after")
    def validate_transition_payload(self) -> "WarrantyTicketStatusUpdateRequest":
        if self.ticket_status == WarrantyTicketStatus.RECEIVED:
            raise ValueError("Không thể chuyển phiếu bảo hành quay lại trạng thái RECEIVED")
        if self.ticket_status in (
            WarrantyTicketStatus.COMPLETED,
            WarrantyTicketStatus.REJECTED,
        ):
            if not self.resolution_note or len(self.resolution_note) < 5:
                raise ValueError(
                    "Khi đóng phiếu COMPLETED hoặc REJECTED bắt buộc nhập kết quả/lý do "
                    "(tối thiểu 5 ký tự)"
                )
        return self


class WarrantyTicketListPayload(BaseModel):
    """Danh sách phiếu bảo hành phân trang kèm bộ đếm trạng thái."""

    total: int
    all_total: int
    status_counts: dict[str, int]
    open_count: int
    unassigned_count: int
    page: int
    page_size: int
    total_pages: int
    items: list[WarrantyTicketItemPayload]
