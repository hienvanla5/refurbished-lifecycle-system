from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.enums import DeviceStatus
from app.schemas.device import DeviceModelSummaryPayload

CANONICAL_PART_CATEGORIES: tuple[str, ...] = (
    "PIN",
    "MAN_HINH",
    "CAMERA",
    "IC_BO_MACH",
    "CONG_SAC",
    "AM_THANH",
)


class StockWarningLevel(StrEnum):
    """Mức cảnh báo tồn kho linh kiện so với ngưỡng tối thiểu min_stock_threshold."""

    OK = "OK"
    LOW_STOCK = "LOW_STOCK"
    OUT_OF_STOCK = "OUT_OF_STOCK"


def _normalize_required_code(value: str, *, field_label: str) -> str:
    cleaned = value.strip().upper()
    if not cleaned:
        raise ValueError(f"{field_label} không được để trống")
    return cleaned


def _normalize_required_text(value: str, *, field_label: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_label} không được để trống")
    return cleaned


def _normalize_optional_text(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


def _validate_finite_non_negative_decimal(value: Decimal, *, field_label: str) -> Decimal:
    if not value.is_finite():
        raise ValueError(f"{field_label} phải là số thập phân hữu hạn")
    if value < Decimal("0"):
        raise ValueError(f"{field_label} không được âm")
    return value


class PartCompatibilityInput(BaseModel):
    """Dữ liệu ánh xạ tương thích linh kiện với một dòng máy (part_compatibilities)."""

    model_id: str = Field(
        min_length=1,
        max_length=36,
        examples=["mdl-apple-ip14pro-256"],
        description="Mã định danh dòng máy trong bảng device_models",
    )
    technical_note: str | None = Field(
        default=None,
        max_length=2000,
        examples=["Đo cell >= 3.85V và sang cổ cáp BMS trước khi đóng áp suất."],
        description="Ghi chú đo kiểm kỹ thuật khi thay linh kiện trên dòng máy này",
    )

    @field_validator("model_id")
    @classmethod
    def validate_model_id(cls, value: str) -> str:
        return _normalize_required_text(value, field_label="Mã dòng máy")

    @field_validator("technical_note")
    @classmethod
    def validate_technical_note(cls, value: str | None) -> str | None:
        return _normalize_optional_text(value)


class PartCompatibilityModelPayload(BaseModel):
    """Thông tin một dòng máy tương thích gắn với linh kiện."""

    compatibility_id: str
    part_id: str
    model_id: str
    technical_note: str | None = None
    device_model: DeviceModelSummaryPayload


class SparePartCreateRequest(BaseModel):
    """Payload tạo mới linh kiện trong kho (POST /api/v1/parts)."""

    part_code: str = Field(
        min_length=1,
        max_length=40,
        examples=["BAT-IP14P-OEM-02"],
        description="Mã linh kiện duy nhất trong kho (tự chuẩn hóa viết hoa)",
    )
    part_name: str = Field(
        min_length=1,
        max_length=150,
        examples=["Pin iPhone 14 Pro Cell Dung lượng cao (3200mAh)"],
        description="Tên hiển thị của linh kiện thay thế",
    )
    category: str = Field(
        min_length=1,
        max_length=50,
        examples=["PIN"],
        description=(
            "Nhóm linh kiện (khuyến nghị chuẩn AI: "
            "PIN, MAN_HINH, CAMERA, IC_BO_MACH, CONG_SAC, AM_THANH)"
        ),
    )
    unit_price: Decimal = Field(
        ge=Decimal("0"),
        max_digits=12,
        decimal_places=2,
        examples=["1250000.00"],
        description="Đơn giá linh kiện (VNĐ, bắt buộc >= 0)",
    )
    stock_quantity: int = Field(
        default=0,
        ge=0,
        examples=[10],
        description="Số lượng tồn kho hiện tại (>= 0)",
    )
    min_stock_threshold: int = Field(
        default=5,
        ge=0,
        examples=[5],
        description="Ngưỡng cảnh báo tồn kho thấp (cảnh báo khi stock_quantity <= ngưỡng)",
    )
    compatibilities: list[PartCompatibilityInput] | None = Field(
        default=None,
        description="Tùy chọn gán luôn danh sách dòng máy tương thích ngay khi tạo linh kiện",
    )

    @field_validator("part_code")
    @classmethod
    def validate_part_code(cls, value: str) -> str:
        return _normalize_required_code(value, field_label="Mã linh kiện")

    @field_validator("part_name")
    @classmethod
    def validate_part_name(cls, value: str) -> str:
        return _normalize_required_text(value, field_label="Tên linh kiện")

    @field_validator("category")
    @classmethod
    def validate_category(cls, value: str) -> str:
        return _normalize_required_code(value, field_label="Nhóm linh kiện")

    @field_validator("unit_price")
    @classmethod
    def validate_unit_price(cls, value: Decimal) -> Decimal:
        return _validate_finite_non_negative_decimal(value, field_label="Đơn giá linh kiện")

    @model_validator(mode="after")
    def validate_unique_compatibilities(self) -> "SparePartCreateRequest":
        if self.compatibilities is not None:
            seen_models: set[str] = set()
            for item in self.compatibilities:
                if item.model_id in seen_models:
                    raise ValueError(
                        f"Danh sách tương thích chứa dòng máy '{item.model_id}' bị trùng lặp"
                    )
                seen_models.add(item.model_id)
        return self


class SparePartUpdateRequest(BaseModel):
    """Payload cập nhật thông tin, đơn giá hoặc tồn kho (PATCH /api/v1/parts/{part_id})."""

    part_code: str | None = Field(default=None, min_length=1, max_length=40)
    part_name: str | None = Field(default=None, min_length=1, max_length=150)
    category: str | None = Field(default=None, min_length=1, max_length=50)
    unit_price: Decimal | None = Field(
        default=None,
        ge=Decimal("0"),
        max_digits=12,
        decimal_places=2,
    )
    stock_quantity: int | None = Field(
        default=None,
        ge=0,
        description="Đặt trực tiếp số lượng tồn kho mới (không dùng cùng stock_delta)",
    )
    stock_delta: int | None = Field(
        default=None,
        description="Điều chỉnh tăng/giảm tồn kho nguyên tử (ví dụ +10 nhập kho hoặc -1 kiểm kê)",
    )
    min_stock_threshold: int | None = Field(default=None, ge=0)

    @field_validator("part_code")
    @classmethod
    def validate_part_code(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _normalize_required_code(value, field_label="Mã linh kiện")

    @field_validator("part_name")
    @classmethod
    def validate_part_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _normalize_required_text(value, field_label="Tên linh kiện")

    @field_validator("category")
    @classmethod
    def validate_category(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _normalize_required_code(value, field_label="Nhóm linh kiện")

    @field_validator("unit_price")
    @classmethod
    def validate_unit_price(cls, value: Decimal | None) -> Decimal | None:
        if value is None:
            return None
        return _validate_finite_non_negative_decimal(value, field_label="Đơn giá linh kiện")

    @model_validator(mode="after")
    def validate_patch_fields(self) -> "SparePartUpdateRequest":
        if self.stock_quantity is not None and self.stock_delta is not None:
            raise ValueError(
                "Không thể truyền đồng thời cả 'stock_quantity' và 'stock_delta'"
            )
        has_any_change = any(
            value is not None
            for value in (
                self.part_code,
                self.part_name,
                self.category,
                self.unit_price,
                self.stock_quantity,
                self.stock_delta,
                self.min_stock_threshold,
            )
        )
        if not has_any_change:
            raise ValueError("Cần cung cấp ít nhất một trường dữ liệu để cập nhật linh kiện")
        return self


class SparePartItemPayload(BaseModel):
    """Thông tin linh kiện kèm trạng thái cảnh báo tồn kho và các dòng máy tương thích."""

    model_config = ConfigDict(from_attributes=True)

    part_id: str
    part_code: str
    part_name: str
    category: str
    unit_price: Decimal
    stock_quantity: int
    min_stock_threshold: int
    is_low_stock: bool = Field(
        description="True khi stock_quantity <= min_stock_threshold"
    )
    is_out_of_stock: bool = Field(description="True khi stock_quantity == 0")
    stock_warning_level: StockWarningLevel
    stock_warning_message: str | None = None
    updated_at: datetime
    compatibilities: list[PartCompatibilityModelPayload] = Field(default_factory=list)


class SparePartListPayload(BaseModel):
    """Dữ liệu phân trang kho linh kiện trả về cho GET /api/v1/parts."""

    items: list[SparePartItemPayload]
    total: int
    page: int
    page_size: int
    total_pages: int
    low_stock_count: int = Field(
        description="Tổng số linh kiện toàn kho có stock_quantity <= min_stock_threshold"
    )
    out_of_stock_count: int = Field(
        description="Tổng số linh kiện toàn kho đang hết hàng (stock_quantity == 0)"
    )


class PartCompatibilityAssignRequest(BaseModel):
    """Payload gán 1 hoặc nhiều dòng máy tương thích cho linh kiện."""

    model_id: str | None = Field(
        default=None,
        min_length=1,
        max_length=36,
        description="Dùng khi gán 1 dòng máy tương thích (không dùng cùng 'items')",
    )
    technical_note: str | None = Field(
        default=None,
        max_length=2000,
        description="Ghi chú đo kiểm kỹ thuật đi kèm 'model_id'",
    )
    items: list[PartCompatibilityInput] | None = Field(
        default=None,
        min_length=1,
        description="Dùng khi gán hàng loạt nhiều dòng máy tương thích trong 1 request",
    )

    @field_validator("model_id")
    @classmethod
    def validate_model_id(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _normalize_required_text(value, field_label="Mã dòng máy")

    @field_validator("technical_note")
    @classmethod
    def validate_technical_note(cls, value: str | None) -> str | None:
        return _normalize_optional_text(value)

    @model_validator(mode="after")
    def validate_assign_mode(self) -> "PartCompatibilityAssignRequest":
        if (self.model_id is None) == (self.items is None):
            raise ValueError(
                "Phải cung cấp đúng một trong hai dạng: 'model_id' đơn lẻ hoặc danh sách 'items'"
            )
        if self.model_id is None and self.technical_note is not None:
            raise ValueError(
                "Trường 'technical_note' ở cấp gốc chỉ áp dụng khi truyền 'model_id' đơn lẻ"
            )
        if self.items is not None:
            seen_models: set[str] = set()
            for item in self.items:
                if item.model_id in seen_models:
                    raise ValueError(
                        f"Danh sách 'items' chứa dòng máy '{item.model_id}' bị trùng lặp"
                    )
                seen_models.add(item.model_id)
        return self

    def normalized_items(self) -> list[PartCompatibilityInput]:
        if self.items is not None:
            return self.items
        assert self.model_id is not None
        return [
            PartCompatibilityInput(
                model_id=self.model_id,
                technical_note=self.technical_note,
            )
        ]


class PartCompatibilityListPayload(BaseModel):
    """Danh sách dòng máy tương thích với một linh kiện (GET /parts/{part_id}/compatibilities)."""

    part_id: str
    part_code: str
    part_name: str
    total: int
    items: list[PartCompatibilityModelPayload]


class PartCompatibilityAssignPayload(BaseModel):
    """Kết quả gán tương thích linh kiện - dòng máy (POST /parts/{part_id}/compatibilities)."""

    part_id: str
    part_code: str
    part_name: str
    created_count: int
    added_items: list[PartCompatibilityModelPayload]
    items: list[PartCompatibilityModelPayload]
    total: int


class PartCompatibilityDeletePayload(BaseModel):
    """Kết quả gỡ ánh xạ tương thích (DELETE /parts/{part_id}/compatibilities)."""

    part_id: str
    compatibility_id: str
    model_id: str
    deleted: bool = True
    remaining_total: int


class DeviceImeiSessionSummaryPayload(BaseModel):
    """Tóm tắt hồ sơ thiết bị gắn với IMEI (không chứa PII khách hàng theo BR-06)."""

    device_id: str
    receipt_code: str
    status: DeviceStatus
    imei_1: str
    imei_2: str | None = None
    serial_number: str | None = None
    color: str | None = None
    device_model: DeviceModelSummaryPayload
    created_at: datetime


class DeviceReplacementByImeiItemPayload(BaseModel):
    """Chi tiết một bản ghi xuất kho / thay thế linh kiện tra cứu theo IMEI."""

    replacement_id: str
    device_id: str
    receipt_code: str
    device_status: DeviceStatus
    record_id: str
    part_id: str
    part_code: str
    part_name: str
    part_category: str | None = None
    criteria_id: str | None = None
    quantity: int
    unit_cost_snapshot: Decimal
    line_total_cost: Decimal
    approved_by: str
    approved_by_name: str | None = None
    replaced_by: str | None = None
    replaced_by_name: str | None = None
    is_completed: bool
    replaced_at: datetime


class DeviceReplacementsByImeiPayload(BaseModel):
    """Kết quả tra cứu thay thế theo IMEI (GET /devices/by-imei/{imei}/replacements)."""

    matched_imei: str
    latest_device_id: str
    latest_receipt_code: str
    latest_status: DeviceStatus
    device_model: DeviceModelSummaryPayload
    matched_device_count: int
    device_sessions: list[DeviceImeiSessionSummaryPayload]
    total_replacements: int
    completed_replacements: int
    pending_replacements: int
    total_replacement_cost: Decimal
    items: list[DeviceReplacementByImeiItemPayload]
