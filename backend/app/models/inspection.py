from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    desc,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.common import CreatedAtCol, StrPK36, enum_check
from app.models.enums import InspectionResultStatus, OverallGrade

if TYPE_CHECKING:
    from app.models.device import Device
    from app.models.spare_part import SparePart
    from app.models.user import User


class InspectionCriterion(Base):
    """Bảng 6: Danh mục 25 tiêu chí kiểm định chuẩn BM-02 (inspection_criteria)."""

    __tablename__ = "inspection_criteria"

    criteria_id: Mapped[str] = mapped_column(String(10), primary_key=True)
    group_name: Mapped[str] = mapped_column(String(50), nullable=False)
    criteria_name: Mapped[str] = mapped_column(String(120), nullable=False)
    pass_standard: Mapped[str] = mapped_column(Text, nullable=False)
    min_deduction: Mapped[int] = mapped_column(Integer, nullable=False)
    max_deduction: Mapped[int] = mapped_column(Integer, nullable=False)
    is_critical: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    display_order: Mapped[int] = mapped_column(Integer, nullable=False)

    __table_args__ = (
        CheckConstraint("min_deduction >= 0", name="ck_inspection_criteria_min_deduction"),
        CheckConstraint(
            "max_deduction >= min_deduction",
            name="ck_inspection_criteria_max_deduction",
        ),
    )

    inspection_details: Mapped[list[InspectionDetail]] = relationship(
        back_populates="criterion",
        passive_deletes="all",
    )
    replacement_histories: Mapped[list[ReplacementHistory]] = relationship(
        back_populates="criterion",
        passive_deletes="all",
    )


class InspectionRecord(Base):
    """Bảng 7: Phiếu kiểm định tổng hợp, định giá và khóa bất biến (inspection_records)."""

    __tablename__ = "inspection_records"

    record_id: Mapped[StrPK36]
    device_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("devices.device_id", ondelete="RESTRICT"),
        nullable=False,
    )
    technician_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.user_id", ondelete="RESTRICT"),
        nullable=False,
    )
    approved_by: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("users.user_id", ondelete="RESTRICT"),
        nullable=True,
    )
    client_offline_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    overall_score: Mapped[int] = mapped_column(Integer, nullable=False)
    overall_grade: Mapped[str] = mapped_column(String(15), nullable=False)
    total_replacement_cost: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        default=Decimal("0.00"),
        server_default=text("0"),
    )
    suggested_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    final_retail_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    seller_agreed: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    is_locked: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    locked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[CreatedAtCol]

    __table_args__ = (
        CheckConstraint(
            "overall_score BETWEEN 0 AND 100",
            name="ck_inspection_records_overall_score",
        ),
        enum_check("overall_grade", OverallGrade, "inspection_records"),
        CheckConstraint(
            "total_replacement_cost >= 0",
            name="ck_inspection_records_total_replacement_cost",
        ),
        CheckConstraint(
            "suggested_price >= 0",
            name="ck_inspection_records_suggested_price",
        ),
        CheckConstraint(
            "final_retail_price >= 0",
            name="ck_inspection_records_final_retail_price",
        ),
        UniqueConstraint(
            "client_offline_id",
            name="uq_inspection_records_client_offline_id",
        ),
        Index(
            "idx_inspections_device_locked",
            "device_id",
            "is_locked",
            desc("created_at"),
        ),
    )

    device: Mapped[Device] = relationship(back_populates="inspection_records")
    technician: Mapped[User] = relationship(
        back_populates="inspections_conducted",
        foreign_keys=[technician_id],
    )
    approver: Mapped[User | None] = relationship(
        back_populates="inspections_approved",
        foreign_keys=[approved_by],
    )
    details: Mapped[list[InspectionDetail]] = relationship(
        back_populates="record",
        passive_deletes="all",
    )
    replacement_histories: Mapped[list[ReplacementHistory]] = relationship(
        back_populates="record",
        passive_deletes="all",
    )


class InspectionDetail(Base):
    """Bảng 8: Chi tiết 25 hạng mục kiểm định kèm suggested_part_id (inspection_details)."""

    __tablename__ = "inspection_details"

    detail_id: Mapped[StrPK36]
    record_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("inspection_records.record_id", ondelete="RESTRICT"),
        nullable=False,
    )
    criteria_id: Mapped[str] = mapped_column(
        String(10),
        ForeignKey("inspection_criteria.criteria_id", ondelete="RESTRICT"),
        nullable=False,
    )
    result_status: Mapped[str] = mapped_column(String(20), nullable=False)
    deducted_points: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    suggested_part_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("spare_parts.part_id", ondelete="RESTRICT"),
        nullable=True,
    )
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    evidence_image_url: Mapped[str | None] = mapped_column(Text, nullable=True)

    __table_args__ = (
        enum_check("result_status", InspectionResultStatus, "inspection_details"),
        CheckConstraint(
            "deducted_points >= 0",
            name="ck_inspection_details_deducted_points",
        ),
        UniqueConstraint(
            "record_id",
            "criteria_id",
            name="uq_inspection_details_record_criteria",
        ),
    )

    record: Mapped[InspectionRecord] = relationship(back_populates="details")
    criterion: Mapped[InspectionCriterion] = relationship(back_populates="inspection_details")
    suggested_part: Mapped[SparePart | None] = relationship(
        back_populates="suggested_in_details",
        foreign_keys=[suggested_part_id],
    )


class ReplacementHistory(Base):
    """Bảng 11: Lịch sử thay thế linh kiện gắn theo thiết bị (replacement_history)."""

    __tablename__ = "replacement_history"

    replacement_id: Mapped[StrPK36]
    device_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("devices.device_id", ondelete="RESTRICT"),
        nullable=False,
    )
    record_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("inspection_records.record_id", ondelete="RESTRICT"),
        nullable=False,
    )
    part_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("spare_parts.part_id", ondelete="RESTRICT"),
        nullable=False,
    )
    criteria_id: Mapped[str | None] = mapped_column(
        String(10),
        ForeignKey("inspection_criteria.criteria_id", ondelete="RESTRICT"),
        nullable=True,
    )
    quantity: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
        server_default=text("1"),
    )
    unit_cost_snapshot: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    approved_by: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.user_id", ondelete="RESTRICT"),
        nullable=False,
    )
    replaced_by: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("users.user_id", ondelete="RESTRICT"),
        nullable=True,
    )
    replaced_at: Mapped[CreatedAtCol]

    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_replacement_history_quantity"),
        CheckConstraint(
            "unit_cost_snapshot >= 0",
            name="ck_replacement_history_unit_cost_snapshot",
        ),
        Index("idx_replacement_device", "device_id", desc("replaced_at")),
    )

    device: Mapped[Device] = relationship(back_populates="replacement_histories")
    record: Mapped[InspectionRecord] = relationship(back_populates="replacement_histories")
    spare_part: Mapped[SparePart] = relationship(back_populates="replacement_histories")
    criterion: Mapped[InspectionCriterion | None] = relationship(
        back_populates="replacement_histories"
    )
    approver: Mapped[User] = relationship(
        back_populates="approved_replacements",
        foreign_keys=[approved_by],
    )
    replacer: Mapped[User | None] = relationship(
        back_populates="performed_replacements",
        foreign_keys=[replaced_by],
    )
