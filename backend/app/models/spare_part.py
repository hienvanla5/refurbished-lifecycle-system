from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.common import StrPK36, UpdatedAtCol

if TYPE_CHECKING:
    from app.models.device import DeviceModel
    from app.models.inspection import InspectionDetail, ReplacementHistory


class SparePart(Base):
    """Bảng 9: Kho linh kiện thay thế (spare_parts)."""

    __tablename__ = "spare_parts"

    part_id: Mapped[StrPK36]
    part_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    part_name: Mapped[str] = mapped_column(String(150), nullable=False)
    category: Mapped[str] = mapped_column(String(50), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    stock_quantity: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    min_stock_threshold: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=5,
        server_default=text("5"),
    )
    updated_at: Mapped[UpdatedAtCol]

    __table_args__ = (
        CheckConstraint("unit_price >= 0", name="ck_spare_parts_unit_price"),
        CheckConstraint("stock_quantity >= 0", name="ck_spare_parts_stock_quantity"),
        CheckConstraint(
            "min_stock_threshold >= 0",
            name="ck_spare_parts_min_stock_threshold",
        ),
        Index(
            "idx_spare_parts_low_stock",
            "stock_quantity",
            postgresql_where=text("stock_quantity <= min_stock_threshold"),
        ),
    )

    compatibilities: Mapped[list[PartCompatibility]] = relationship(
        back_populates="spare_part",
        passive_deletes="all",
    )
    suggested_in_details: Mapped[list[InspectionDetail]] = relationship(
        back_populates="suggested_part",
        foreign_keys="InspectionDetail.suggested_part_id",
        passive_deletes="all",
    )
    replacement_histories: Mapped[list[ReplacementHistory]] = relationship(
        back_populates="spare_part",
        passive_deletes="all",
    )


class PartCompatibility(Base):
    """Bảng 10: Ánh xạ tương thích linh kiện - dòng máy (part_compatibilities)."""

    __tablename__ = "part_compatibilities"

    compatibility_id: Mapped[StrPK36]
    part_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("spare_parts.part_id", ondelete="RESTRICT"),
        nullable=False,
    )
    model_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("device_models.model_id", ondelete="RESTRICT"),
        nullable=False,
    )
    technical_note: Mapped[str | None] = mapped_column(Text, nullable=True)

    __table_args__ = (
        UniqueConstraint("part_id", "model_id", name="uq_part_compatibilities_part_model"),
        Index("idx_part_compat_model", "model_id", "part_id"),
    )

    spare_part: Mapped[SparePart] = relationship(back_populates="compatibilities")
    device_model: Mapped[DeviceModel] = relationship(back_populates="part_compatibilities")
