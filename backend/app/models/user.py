from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Boolean, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.common import CreatedAtCol, StrPK36, enum_check
from app.models.enums import UserRole

if TYPE_CHECKING:
    from app.models.audit_log import AuditLog
    from app.models.device import Device, DeviceImage
    from app.models.inspection import InspectionRecord, ReplacementHistory
    from app.models.sales_warranty import SalesInvoice, WarrantyTicket


class User(Base):
    """Bảng 1: Tài khoản nhân sự & phân quyền RBAC (users)."""

    __tablename__ = "users"

    user_id: Mapped[StrPK36]
    username: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(100), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )
    created_at: Mapped[CreatedAtCol]

    __table_args__ = (enum_check("role", UserRole, "users"),)

    received_devices: Mapped[list[Device]] = relationship(
        back_populates="receiver",
        foreign_keys="Device.received_by",
        passive_deletes="all",
    )
    uploaded_images: Mapped[list[DeviceImage]] = relationship(
        back_populates="uploader",
        foreign_keys="DeviceImage.uploaded_by",
        passive_deletes="all",
    )
    inspections_conducted: Mapped[list[InspectionRecord]] = relationship(
        back_populates="technician",
        foreign_keys="InspectionRecord.technician_id",
        passive_deletes="all",
    )
    inspections_approved: Mapped[list[InspectionRecord]] = relationship(
        back_populates="approver",
        foreign_keys="InspectionRecord.approved_by",
        passive_deletes="all",
    )
    approved_replacements: Mapped[list[ReplacementHistory]] = relationship(
        back_populates="approver",
        foreign_keys="ReplacementHistory.approved_by",
        passive_deletes="all",
    )
    performed_replacements: Mapped[list[ReplacementHistory]] = relationship(
        back_populates="replacer",
        foreign_keys="ReplacementHistory.replaced_by",
        passive_deletes="all",
    )
    sales_invoices: Mapped[list[SalesInvoice]] = relationship(
        back_populates="salesperson",
        foreign_keys="SalesInvoice.salesperson_id",
        passive_deletes="all",
    )
    received_warranty_tickets: Mapped[list[WarrantyTicket]] = relationship(
        back_populates="receiver",
        foreign_keys="WarrantyTicket.received_by",
        passive_deletes="all",
    )
    assigned_warranty_tickets: Mapped[list[WarrantyTicket]] = relationship(
        back_populates="technician",
        foreign_keys="WarrantyTicket.technician_id",
        passive_deletes="all",
    )
    audit_logs: Mapped[list[AuditLog]] = relationship(
        back_populates="actor",
        foreign_keys="AuditLog.actor_id",
        passive_deletes="all",
    )
