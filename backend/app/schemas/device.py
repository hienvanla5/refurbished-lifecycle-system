import re
from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.enums import CustomerType, DeviceStatus, DeviceType, ImageType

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
    """Thông tin dòng máy tham chiếu gắn kèm phiếu tiếp nhận."""

    model_config = ConfigDict(from_attributes=True)

    model_id: str
    device_type: DeviceType
    brand: str
    model_name: str
    storage_capacity: str
    base_market_price: Decimal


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
