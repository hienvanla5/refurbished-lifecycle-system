from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    desc,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.common import CreatedAtCol, StrPK36, UpdatedAtCol, enum_check
from app.models.enums import DeviceStatus, DeviceType, ImageType

if TYPE_CHECKING:
    from app.models.customer import Customer
    from app.models.inspection import InspectionRecord, ReplacementHistory
    from app.models.sales_warranty import SalesInvoice, WarrantyTicket
    from app.models.spare_part import PartCompatibility
    from app.models.user import User


class DeviceModel(Base):
    """Bảng 3: Danh mục hãng/dòng máy & giá thị trường tham chiếu (device_models)."""

    __tablename__ = "device_models"

    model_id: Mapped[StrPK36]
    device_type: Mapped[str] = mapped_column(String(20), nullable=False)
    brand: Mapped[str] = mapped_column(String(50), nullable=False)
    model_name: Mapped[str] = mapped_column(String(100), nullable=False)
    storage_capacity: Mapped[str] = mapped_column(String(20), nullable=False)
    base_market_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    updated_at: Mapped[UpdatedAtCol]

    __table_args__ = (
        enum_check("device_type", DeviceType, "device_models"),
        CheckConstraint("base_market_price >= 0", name="ck_device_models_base_market_price"),
        UniqueConstraint(
            "brand",
            "model_name",
            "storage_capacity",
            name="uq_device_models_brand_name_storage",
        ),
    )

    devices: Mapped[list[Device]] = relationship(
        back_populates="device_model",
        passive_deletes="all",
    )
    part_compatibilities: Mapped[list[PartCompatibility]] = relationship(
        back_populates="device_model",
        passive_deletes="all",
    )


class Device(Base):
    """Bảng 4: Thiết bị điện tử cũ theo vòng đời 9 trạng thái (devices)."""

    __tablename__ = "devices"

    device_id: Mapped[StrPK36]
    receipt_code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    model_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("device_models.model_id", ondelete="RESTRICT"),
        nullable=False,
    )
    seller_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("customers.customer_id", ondelete="RESTRICT"),
        nullable=False,
    )
    received_by: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.user_id", ondelete="RESTRICT"),
        nullable=False,
    )
    imei_1: Mapped[str] = mapped_column(String(15), nullable=False)
    imei_2: Mapped[str | None] = mapped_column(String(15), nullable=True)
    serial_number: Mapped[str | None] = mapped_column(String(50), nullable=True)
    color: Mapped[str | None] = mapped_column(String(30), nullable=True)
    accessories_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    initial_condition_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    qr_code: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    specs_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default=DeviceStatus.PENDING_INSPECTION.value,
        server_default=text("'PENDING_INSPECTION'"),
    )
    created_at: Mapped[CreatedAtCol]
    updated_at: Mapped[UpdatedAtCol]

    __table_args__ = (
        CheckConstraint("imei_1 ~ '^[0-9]{15}$'", name="ck_devices_imei_1"),
        CheckConstraint(
            "imei_2 IS NULL OR imei_2 ~ '^[0-9]{15}$'",
            name="ck_devices_imei_2",
        ),
        enum_check("status", DeviceStatus, "devices"),
        Index(
            "uq_devices_active_imei1",
            "imei_1",
            unique=True,
            postgresql_where=text("status NOT IN ('RETURNED_TO_SELLER', 'SOLD')"),
        ),
        Index(
            "uq_devices_active_imei2",
            "imei_2",
            unique=True,
            postgresql_where=text(
                "imei_2 IS NOT NULL AND status NOT IN ('RETURNED_TO_SELLER', 'SOLD')"
            ),
        ),
        Index("idx_devices_imei1", "imei_1"),
        Index("idx_devices_imei2", "imei_2"),
        Index("idx_devices_serial", "serial_number"),
        Index("idx_devices_status_created", "status", desc("created_at")),
    )

    device_model: Mapped[DeviceModel] = relationship(back_populates="devices")
    seller: Mapped[Customer] = relationship(
        back_populates="sold_devices_to_store",
        foreign_keys=[seller_id],
    )
    receiver: Mapped[User] = relationship(
        back_populates="received_devices",
        foreign_keys=[received_by],
    )
    images: Mapped[list[DeviceImage]] = relationship(
        back_populates="device",
        passive_deletes="all",
    )
    inspection_records: Mapped[list[InspectionRecord]] = relationship(
        back_populates="device",
        passive_deletes="all",
    )
    replacement_histories: Mapped[list[ReplacementHistory]] = relationship(
        back_populates="device",
        passive_deletes="all",
    )
    sales_invoice: Mapped[SalesInvoice | None] = relationship(
        back_populates="device",
        uselist=False,
        passive_deletes="all",
    )
    warranty_tickets: Mapped[list[WarrantyTicket]] = relationship(
        back_populates="device",
        passive_deletes="all",
    )


class DeviceImage(Base):
    """Bảng 5: Hình ảnh thiết bị 4 góc BM-01, lỗi kiểm định & bảo hành (device_images)."""

    __tablename__ = "device_images"

    image_id: Mapped[StrPK36]
    device_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("devices.device_id", ondelete="RESTRICT"),
        nullable=False,
    )
    image_type: Mapped[str] = mapped_column(String(30), nullable=False)
    image_url: Mapped[str] = mapped_column(Text, nullable=False)
    uploaded_by: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.user_id", ondelete="RESTRICT"),
        nullable=False,
    )
    created_at: Mapped[CreatedAtCol]

    __table_args__ = (enum_check("image_type", ImageType, "device_images"),)

    device: Mapped[Device] = relationship(back_populates="images")
    uploader: Mapped[User] = relationship(
        back_populates="uploaded_images",
        foreign_keys=[uploaded_by],
    )
