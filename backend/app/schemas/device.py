import re
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.enums import (
    CustomerType,
    DeviceStatus,
    DeviceType,
    ImageType,
    OverallGrade,
    PaymentMethod,
    UserRole,
    WarrantyTicketStatus,
)

IMEI_PATTERN = re.compile(r"^[0-9]{15}$")
PHONE_PATTERN = re.compile(r"^\+?[0-9]{8,15}$")
CCCD_PATTERN = re.compile(r"^[A-Za-z0-9]{6,20}$")


def _strip_optional_text(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


def _validate_imei_value(value: str) -> str:
    cleaned = value.strip()
    if not IMEI_PATTERN.fullmatch(cleaned):
        raise ValueError("IMEI phải gồm đúng 15 chữ số ASCII (0-9)")
    return cleaned


class SellerReceiveInput(BaseModel):
    """Thông tin người bán (Seller) nhập trực tiếp trên biểu mẫu BM-01."""

    full_name: str = Field(
        min_length=1,
        max_length=100,
        examples=["Nguyễn Văn An"],
        description="Họ tên người bán hoặc đại diện nguồn thu",
    )
    phone_number: str = Field(
        min_length=8,
        max_length=15,
        examples=["0909123456"],
        description="Số điện thoại liên hệ người bán (8-15 chữ số, có thể bắt đầu bằng +)",
    )
    cccd_number: str | None = Field(
        default=None,
        max_length=20,
        examples=["001099000123"],
        description="Số CCCD/CMND hoặc giấy tờ định danh người bán",
    )
    address: str | None = Field(
        default=None,
        max_length=500,
        examples=["123 Nguyễn Trãi, Thanh Xuân, Hà Nội"],
        description="Địa chỉ liên hệ người bán",
    )

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Họ tên người bán không được để trống")
        return cleaned

    @field_validator("phone_number")
    @classmethod
    def validate_phone_number(cls, value: str) -> str:
        cleaned = value.strip()
        if not PHONE_PATTERN.fullmatch(cleaned):
            raise ValueError("Số điện thoại người bán phải gồm 8-15 chữ số hợp lệ")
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


class DeviceReceiveRequest(BaseModel):
    """Payload tạo hồ sơ tiếp nhận thiết bị cũ BM-01 (POST /api/v1/devices/receive)."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "model_id": "mdl-apple-ip14pro-256",
                "imei_1": "353912345678901",
                "imei_2": "353912345678902",
                "serial_number": "F2LX9876Q1MN",
                "color": "Deep Purple",
                "accessories_note": "Thân máy trần, kèm hộp gốc",
                "initial_condition_note": "Trầy nhẹ góc dưới, màn hình không nứt",
                "specs_json": {"ram": "6GB", "battery_design_mah": 3200},
                "seller": {
                    "full_name": "Nguyễn Văn An",
                    "phone_number": "0909123456",
                    "cccd_number": "001099000123",
                    "address": "123 Nguyễn Trãi, Thanh Xuân, Hà Nội",
                },
            }
        }
    )

    model_id: str = Field(
        min_length=1,
        max_length=36,
        examples=["mdl-apple-ip14pro-256"],
        description="Mã dòng máy tham chiếu trong bảng device_models",
    )
    imei_1: str = Field(
        examples=["353912345678901"],
        description="IMEI khe SIM 1 gồm đúng 15 chữ số (cắt khoảng trắng/Enter từ máy quét USB)",
    )
    imei_2: str | None = Field(
        default=None,
        examples=["353912345678902"],
        description="IMEI khe SIM 2 tùy chọn (đúng 15 chữ số)",
    )
    serial_number: str | None = Field(
        default=None,
        max_length=50,
        examples=["F2LX9876Q1MN"],
        description="Số Serial của thiết bị",
    )
    color: str | None = Field(
        default=None,
        max_length=30,
        examples=["Deep Purple"],
        description="Màu sắc ngoại quan",
    )
    accessories_note: str | None = Field(
        default=None,
        examples=["Thân máy trần, kèm hộp gốc"],
        description="Ghi chú phụ kiện đi kèm",
    )
    initial_condition_note: str | None = Field(
        default=None,
        examples=["Trầy nhẹ góc dưới, màn hình không nứt"],
        description="Mô tả tình trạng ngoại quan ban đầu tại quầy",
    )
    specs_json: dict[str, Any] | None = Field(
        default=None,
        examples=[{"ram": "6GB", "battery_design_mah": 3200}],
        description="Thông số phần cứng bổ sung dạng JSON",
    )
    seller_id: str | None = Field(
        default=None,
        max_length=36,
        description="Mã khách hàng đã tồn tại nếu tái sử dụng hồ sơ customers",
    )
    seller: SellerReceiveInput | None = Field(
        default=None,
        description="Thông tin người bán mới trên phiếu BM-01",
    )

    @field_validator("model_id")
    @classmethod
    def validate_model_id(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("model_id không được để trống")
        return cleaned

    @field_validator("imei_1")
    @classmethod
    def validate_imei_1(cls, value: str) -> str:
        return _validate_imei_value(value)

    @field_validator("imei_2")
    @classmethod
    def validate_imei_2(cls, value: str | None) -> str | None:
        cleaned = _strip_optional_text(value)
        if cleaned is None:
            return None
        return _validate_imei_value(cleaned)

    @field_validator(
        "serial_number",
        "color",
        "accessories_note",
        "initial_condition_note",
        "seller_id",
    )
    @classmethod
    def strip_optional_fields(cls, value: str | None) -> str | None:
        return _strip_optional_text(value)

    @model_validator(mode="after")
    def validate_business_consistency(self) -> "DeviceReceiveRequest":
        if (self.seller is None) == (self.seller_id is None):
            raise ValueError(
                "Phải cung cấp đúng một trong hai trường: 'seller' mới hoặc 'seller_id' có sẵn"
            )
        if self.imei_2 is not None and self.imei_2 == self.imei_1:
            raise ValueError("IMEI 2 không được trùng với IMEI 1")
        return self


class DeviceModelSummaryPayload(BaseModel):
    """Thông tin dòng máy tham chiếu gắn kèm phiếu tiếp nhận & danh mục quản trị."""

    model_config = ConfigDict(from_attributes=True)

    model_id: str
    device_type: DeviceType
    brand: str
    model_name: str
    storage_capacity: str
    base_market_price: Decimal
    updated_at: datetime | None = None


class DeviceModelCreateRequest(BaseModel):
    """Payload thêm mới dòng máy & giá tham chiếu thị trường (POST /api/v1/device-models)."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "device_type": "SMARTPHONE",
                "brand": "Apple",
                "model_name": "iPhone 16 Pro",
                "storage_capacity": "256GB",
                "base_market_price": "24500000.00",
            }
        }
    )

    device_type: DeviceType = Field(
        description="Loại thiết bị được hỗ trợ (SMARTPHONE hoặc TABLET_SIM)",
    )
    brand: str = Field(
        min_length=1,
        max_length=50,
        description="Tên hãng sản xuất (vd: Apple, Samsung, Xiaomi)",
    )
    model_name: str = Field(
        min_length=1,
        max_length=100,
        description="Tên dòng máy thương mại",
    )
    storage_capacity: str = Field(
        min_length=1,
        max_length=20,
        description="Dung lượng bộ nhớ (vd: 128GB, 256GB, 512GB, 1TB)",
    )
    base_market_price: Decimal = Field(
        ge=Decimal("0"),
        max_digits=12,
        decimal_places=2,
        description="Giá tham chiếu thị trường gốc (VNĐ, >= 0) dùng tính SuggestedPrice (BR-03)",
    )

    @field_validator("brand", "model_name", "storage_capacity")
    @classmethod
    def validate_required_catalog_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Trường thông tin danh mục dòng máy không được để trống")
        return cleaned

    @field_validator("base_market_price")
    @classmethod
    def normalize_base_market_price(cls, value: Decimal) -> Decimal:
        return value.quantize(Decimal("0.01"))


class DeviceModelUpdateRequest(BaseModel):
    """Payload cập nhật dòng máy / BaseMarketPrice (PATCH /api/v1/device-models/{model_id})."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "base_market_price": "16500000.00",
            }
        }
    )

    device_type: DeviceType | None = Field(
        default=None,
        description="Cập nhật loại thiết bị (SMARTPHONE hoặc TABLET_SIM)",
    )
    brand: str | None = Field(
        default=None,
        min_length=1,
        max_length=50,
        description="Cập nhật tên hãng sản xuất",
    )
    model_name: str | None = Field(
        default=None,
        min_length=1,
        max_length=100,
        description="Cập nhật tên dòng máy",
    )
    storage_capacity: str | None = Field(
        default=None,
        min_length=1,
        max_length=20,
        description="Cập nhật dung lượng lưu trữ",
    )
    base_market_price: Decimal | None = Field(
        default=None,
        ge=Decimal("0"),
        max_digits=12,
        decimal_places=2,
        description="Cập nhật giá tham chiếu thị trường (>= 0); chỉ áp dụng cho phiếu sau",
    )

    @field_validator("brand", "model_name", "storage_capacity")
    @classmethod
    def validate_optional_catalog_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Trường thông tin danh mục dòng máy không được để trống")
        return cleaned

    @field_validator("base_market_price")
    @classmethod
    def normalize_optional_price(cls, value: Decimal | None) -> Decimal | None:
        if value is None:
            return None
        return value.quantize(Decimal("0.01"))

    @model_validator(mode="after")
    def validate_has_any_field(self) -> "DeviceModelUpdateRequest":
        if not self.model_fields_set:
            raise ValueError("Cần cung cấp ít nhất một trường để cập nhật dòng máy")
        if all(
            getattr(self, field_name) is None
            for field_name in (
                "device_type",
                "brand",
                "model_name",
                "storage_capacity",
                "base_market_price",
            )
        ):
            raise ValueError("Cần cung cấp ít nhất một giá trị hợp lệ để cập nhật dòng máy")
        return self


class MaskedSellerPayload(BaseModel):
    """Thông tin người bán đã masking SĐT/CCCD theo quy tắc bảo vệ PII (BR-06, NFR-03)."""

    customer_id: str
    full_name: str
    customer_type: CustomerType
    masked_phone_number: str
    masked_cccd_number: str | None = None


class DeviceReceivePayload(BaseModel):
    """Dữ liệu hồ sơ thiết bị trả về sau khi tiếp nhận BM-01 thành công (HTTP 201)."""

    device_id: str
    receipt_code: str
    model_id: str
    seller_id: str
    received_by: str
    imei_1: str
    imei_2: str | None = None
    serial_number: str | None = None
    color: str | None = None
    accessories_note: str | None = None
    initial_condition_note: str | None = None
    specs_json: dict[str, Any] | None = None
    status: DeviceStatus
    has_required_images: bool = Field(
        default=False,
        description="Cờ xác nhận thiết bị đã đủ 4 ảnh góc BM-01 theo TR-01 hay chưa",
    )
    missing_image_types: list[ImageType] = Field(
        description="Danh sách góc ảnh bắt buộc còn thiếu trước khi vào hàng đợi kiểm định",
    )
    created_at: datetime
    device_model: DeviceModelSummaryPayload
    seller: MaskedSellerPayload


class DeviceImageItemPayload(BaseModel):
    """Thông tin một ảnh đã lưu trong bảng device_images."""

    model_config = ConfigDict(from_attributes=True)

    image_id: str
    device_id: str
    image_type: ImageType
    image_url: str
    uploaded_by: str
    created_at: datetime


class DeviceImageUploadPayload(BaseModel):
    """Dữ liệu trả về sau khi upload ảnh thiết bị & đánh giá cổng 4 ảnh TR-01."""

    image: DeviceImageItemPayload
    device_id: str
    status: DeviceStatus
    has_required_images: bool = Field(
        description=(
            "True khi thiết bị đã đủ 4 ảnh góc BM-01 (FRONT, BACK, LEFT_EDGE, RIGHT_EDGE)"
        )
    )
    ready_for_inspection_queue: bool = Field(
        description="True khi thiết bị ở trạng thái PENDING_INSPECTION và đã đủ 4 ảnh góc"
    )
    uploaded_required_image_types: list[ImageType]
    missing_image_types: list[ImageType]
    total_images: int


class DeviceListItemPayload(BaseModel):
    """Thông tin tóm tắt thiết bị trên danh sách tra cứu & hàng đợi kiểm định."""

    device_id: str
    receipt_code: str
    model_id: str
    imei_1: str
    imei_2: str | None = None
    serial_number: str | None = None
    color: str | None = None
    status: DeviceStatus
    has_required_images: bool = Field(
        description="True khi thiết bị đã đủ 4 ảnh góc BM-01 (FRONT, BACK, LEFT_EDGE, RIGHT_EDGE)"
    )
    ready_for_inspection_queue: bool = Field(
        description="True khi thiết bị đang ở PENDING_INSPECTION và đã đủ 4 ảnh góc"
    )
    uploaded_required_image_types: list[ImageType]
    missing_image_types: list[ImageType]
    total_images: int
    thumbnail_url: str | None = Field(
        default=None,
        description="Ảnh đại diện ưu tiên góc FRONT hoặc ảnh đầu tiên đã tải lên",
    )
    latest_grade: OverallGrade | None = None
    latest_score: int | None = None
    latest_suggested_price: Decimal | None = None
    latest_final_retail_price: Decimal | None = None
    replacement_count: int = 0
    created_at: datetime
    updated_at: datetime
    device_model: DeviceModelSummaryPayload
    seller: MaskedSellerPayload


class DeviceListPayload(BaseModel):
    """Dữ liệu phân trang trả về cho GET /api/v1/devices."""

    items: list[DeviceListItemPayload]
    total: int
    all_total: int = 0
    status_counts: dict[str, int] = Field(default_factory=dict)
    page: int
    page_size: int
    total_pages: int


class DeviceInspectionSummaryPayload(BaseModel):
    """Thông tin tóm tắt phiếu kiểm định gần nhất gắn với hồ sơ thiết bị."""

    record_id: str
    technician_id: str
    technician_name: str | None = None
    approved_by: str | None = None
    overall_score: int
    overall_grade: OverallGrade
    total_replacement_cost: Decimal
    suggested_price: Decimal | None = None
    final_retail_price: Decimal | None = None
    seller_agreed: bool | None = None
    is_locked: bool
    locked_at: datetime | None = None
    created_at: datetime


class DeviceReplacementSummaryPayload(BaseModel):
    """Thông tin một lần xuất kho / thay thế linh kiện trên thiết bị."""

    replacement_id: str
    record_id: str
    part_id: str
    part_code: str
    part_name: str
    criteria_id: str | None = None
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


class DeviceSalesSummaryPayload(BaseModel):
    """Thông tin hóa đơn bán lẻ & bảo hành điện tử (đã masking PII người mua)."""

    invoice_id: str
    invoice_code: str
    salesperson_id: str
    salesperson_name: str | None = None
    sale_price: Decimal
    payment_method: PaymentMethod
    warranty_months: int
    warranty_start_date: date
    warranty_end_date: date
    sold_at: datetime
    buyer: MaskedSellerPayload


class DeviceWarrantySummaryPayload(BaseModel):
    """Thông tin phiếu bảo hành điện tử gắn với thiết bị."""

    ticket_id: str
    ticket_code: str
    invoice_id: str
    received_by: str
    received_by_name: str | None = None
    technician_id: str | None = None
    technician_name: str | None = None
    issue_description: str
    intake_image_url: str | None = None
    ticket_status: WarrantyTicketStatus
    resolution_note: str | None = None
    created_at: datetime
    closed_at: datetime | None = None


class DeviceTimelineEventPayload(BaseModel):
    """Một sự kiện trong dòng thời gian vòng đời do LifecycleTimelineService tổng hợp."""

    event_id: str
    event_type: str
    source_table: str
    source_id: str
    title: str
    description: str
    actor_id: str | None = None
    actor_name: str | None = None
    actor_role: UserRole | None = None
    occurred_at: datetime
    metadata: dict[str, Any] | None = None


class DeviceDetailPayload(BaseModel):
    """Hồ sơ chi tiết thiết bị, ảnh, tóm tắt vòng đời, timeline & masking PII."""

    device_id: str
    receipt_code: str
    model_id: str
    seller_id: str
    received_by: str
    received_by_name: str | None = None
    imei_1: str
    imei_2: str | None = None
    serial_number: str | None = None
    color: str | None = None
    accessories_note: str | None = None
    initial_condition_note: str | None = None
    qr_code: str | None = None
    specs_json: dict[str, Any] | None = None
    status: DeviceStatus
    has_required_images: bool
    ready_for_inspection_queue: bool
    uploaded_required_image_types: list[ImageType]
    missing_image_types: list[ImageType]
    total_images: int
    created_at: datetime
    updated_at: datetime
    device_model: DeviceModelSummaryPayload
    seller: MaskedSellerPayload
    images: list[DeviceImageItemPayload]
    latest_inspection: DeviceInspectionSummaryPayload | None = None
    replacements: list[DeviceReplacementSummaryPayload]
    sales_invoice: DeviceSalesSummaryPayload | None = None
    warranty_tickets: list[DeviceWarrantySummaryPayload]
    timeline: list[DeviceTimelineEventPayload]


class DeviceModelListPayload(BaseModel):
    """Danh mục dòng máy hỗ trợ tiếp nhận BM-01 trả về cho GET /api/v1/device-models."""

    total: int
    items: list[DeviceModelSummaryPayload]


class StartInspectionPayload(BaseModel):
    """Dữ liệu trả về khi Technician khóa nhận máy chuyển sang INSPECTING (TR-02)."""

    device_id: str
    receipt_code: str
    model_id: str
    imei_1: str
    imei_2: str | None = None
    serial_number: str | None = None
    color: str | None = None
    previous_status: DeviceStatus
    status: DeviceStatus
    started_by: str
    started_by_name: str
    started_at: datetime
    has_required_images: bool
    device_model: DeviceModelSummaryPayload


class ReleaseInspectionRequest(BaseModel):
    """Payload Quản trị viên nhả khóa máy kẹt ở INSPECTING về PENDING_INSPECTION."""

    reason: str | None = Field(
        default=None,
        max_length=500,
        examples=["Kỹ thuật viên nghỉ đột xuất, trả thiết bị về hàng đợi để phân công lại"],
        description="Lý do nhả khóa kiểm định (tùy chọn, lưu vào nhật ký hệ thống)",
    )

    @field_validator("reason")
    @classmethod
    def strip_reason(cls, value: str | None) -> str | None:
        return _strip_optional_text(value)


class ReleaseInspectionPayload(BaseModel):
    """Kết quả Quản trị viên nhả khóa máy kẹt kiểm định (INSPECTING -> PENDING_INSPECTION)."""

    device_id: str
    receipt_code: str
    model_id: str
    imei_1: str
    previous_status: DeviceStatus
    status: DeviceStatus
    previous_holder_id: str | None = None
    previous_holder_name: str | None = None
    released_by: str
    released_by_name: str
    released_at: datetime
    reason: str | None = None
    ready_for_inspection_queue: bool
    device_model: DeviceModelSummaryPayload
