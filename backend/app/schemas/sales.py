from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.enums import (
    DeviceStatus,
    OverallGrade,
    PaymentMethod,
)
from app.schemas.device import (
    CCCD_PATTERN,
    PHONE_PATTERN,
    DeviceModelSummaryPayload,
    MaskedSellerPayload,
)

_TWO_DECIMAL_PLACES = Decimal("0.01")


def _strip_optional_text(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


class BuyerReceiveInput(BaseModel):
    """Thông tin khách hàng mua lẻ (Buyer) nhập khi lập hóa đơn bán hàng."""

    full_name: str = Field(
        min_length=1,
        max_length=100,
        examples=["Lê Minh Khang"],
        description="Họ tên khách hàng mua thiết bị",
    )
    phone_number: str = Field(
        min_length=8,
        max_length=15,
        examples=["0988777666"],
        description="Số điện thoại khách hàng (8-15 chữ số, có thể bắt đầu bằng +)",
    )
    cccd_number: str | None = Field(
        default=None,
        max_length=20,
        examples=["001201008899"],
        description="Số CCCD/giấy tờ định danh người mua (tùy chọn)",
    )
    address: str | None = Field(
        default=None,
        max_length=500,
        examples=["45 Cầu Giấy, Hà Nội"],
        description="Địa chỉ liên hệ người mua (tùy chọn)",
    )

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Họ tên người mua không được để trống")
        return cleaned

    @field_validator("phone_number")
    @classmethod
    def validate_phone_number(cls, value: str) -> str:
        cleaned = value.strip()
        if not PHONE_PATTERN.fullmatch(cleaned):
            raise ValueError("Số điện thoại người mua phải gồm 8-15 chữ số hợp lệ")
        return cleaned

    @field_validator("cccd_number")
    @classmethod
    def validate_cccd_number(cls, value: str | None) -> str | None:
        cleaned = _strip_optional_text(value)
        if cleaned is not None and not CCCD_PATTERN.fullmatch(cleaned):
            raise ValueError("Số CCCD/giấy tờ định danh phải gồm 6-20 ký tự chữ hoặc số")
        return cleaned

    @field_validator("address")
    @classmethod
    def validate_address(cls, value: str | None) -> str | None:
        return _strip_optional_text(value)


class SalesInvoiceCreateRequest(BaseModel):
    """Payload lập hóa đơn bán lẻ & kích hoạt bảo hành điện tử (POST /api/v1/sales/invoices)."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "device_id": "dev-41f82c10-89ab-4d12-9011-77e812094501",
                "payment_method": "BANK_TRANSFER",
                "sale_price": "15900000.00",
                "buyer": {
                    "full_name": "Lê Minh Khang",
                    "phone_number": "0988777666",
                    "cccd_number": "001201008899",
                    "address": "45 Cầu Giấy, Hà Nội",
                },
                "note": "Khách kiểm tra tem QR và phụ kiện tại quầy",
            }
        }
    )

    device_id: str = Field(
        min_length=1,
        max_length=36,
        description="Mã thiết bị đang ở trạng thái READY_FOR_SALE cần lập hóa đơn bán lẻ",
    )
    buyer_id: str | None = Field(
        default=None,
        max_length=36,
        description=(
            "Mã khách hàng đã tồn tại trong bảng customers (tùy chọn thay cho object buyer)"
        ),
    )
    buyer: BuyerReceiveInput | None = Field(
        default=None,
        description="Thông tin người mua mới (bắt buộc nếu không truyền buyer_id)",
    )
    sale_price: Decimal | None = Field(
        default=None,
        ge=Decimal("0"),
        description=(
            "Giá bán thực tế (VND); nếu bỏ trống hệ thống tự lấy giá bán lẻ đã chốt "
            "trên phiếu kiểm định khóa bất biến"
        ),
    )
    payment_method: PaymentMethod = Field(
        description="Phương thức thanh toán (CASH, BANK_TRANSFER, CARD)",
    )
    note: str | None = Field(
        default=None,
        max_length=500,
        description="Ghi chú bổ sung khi giao máy tại quầy (tùy chọn)",
    )

    @field_validator("device_id")
    @classmethod
    def validate_device_id(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("device_id không được để trống")
        return cleaned

    @field_validator("buyer_id", "note")
    @classmethod
    def validate_optional_strings(cls, value: str | None) -> str | None:
        return _strip_optional_text(value)

    @field_validator("sale_price")
    @classmethod
    def normalize_sale_price(cls, value: Decimal | None) -> Decimal | None:
        if value is None:
            return None
        if not value.is_finite():
            raise ValueError("Giá bán phải là số hợp lệ")
        if value < Decimal("0"):
            raise ValueError("Giá bán không được nhỏ hơn 0")
        return value.quantize(_TWO_DECIMAL_PLACES, rounding=ROUND_HALF_UP)

    @model_validator(mode="after")
    def validate_buyer_source(self) -> "SalesInvoiceCreateRequest":
        if self.buyer is None and self.buyer_id is None:
            raise ValueError("Cần cung cấp thông tin người mua (`buyer`) hoặc `buyer_id`")
        if self.buyer is not None and self.buyer_id is not None:
            raise ValueError("Chỉ cung cấp một trong hai trường `buyer` hoặc `buyer_id`")
        return self


class SalesInvoicePayload(BaseModel):
    """Thông tin chi tiết hóa đơn bán lẻ & bảo hành điện tử đã kích hoạt (che PII người mua)."""

    invoice_id: str
    invoice_code: str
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
    final_retail_price: Decimal | None = None
    sale_price: Decimal
    payment_method: PaymentMethod
    warranty_months: int
    warranty_start_date: date
    warranty_end_date: date
    is_within_warranty: bool
    sold_at: datetime
    salesperson_id: str
    salesperson_name: str | None = None
    buyer: MaskedSellerPayload
    qr_code: str | None = None
    public_trace_url: str | None = None
    open_warranty_ticket_count: int = 0


class SalesInvoiceListPayload(BaseModel):
    """Danh sách hóa đơn bán lẻ phân trang kèm tổng doanh thu trong phạm vi lọc."""

    total: int
    all_total: int
    total_revenue: Decimal
    page: int
    page_size: int
    total_pages: int
    items: list[SalesInvoicePayload]
