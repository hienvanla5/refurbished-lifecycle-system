from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.common import CreatedAtCol, StrPK36, enum_check
from app.models.enums import PaymentMethod, WarrantyTicketStatus

if TYPE_CHECKING:
    from app.models.customer import Customer
    from app.models.device import Device
    from app.models.user import User


class SalesInvoice(Base):
    """Bảng 12: Hóa đơn bán lẻ & kích hoạt bảo hành điện tử (sales_invoices)."""

    __tablename__ = "sales_invoices"

    invoice_id: Mapped[StrPK36]
    invoice_code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    device_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("devices.device_id", ondelete="RESTRICT"),
        unique=True,
        nullable=False,
    )
    buyer_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("customers.customer_id", ondelete="RESTRICT"),
        nullable=False,
    )
    salesperson_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.user_id", ondelete="RESTRICT"),
        nullable=False,
    )
    sale_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    payment_method: Mapped[str] = mapped_column(String(30), nullable=False)
    warranty_months: Mapped[int] = mapped_column(Integer, nullable=False)
    warranty_start_date: Mapped[date] = mapped_column(Date, nullable=False)
    warranty_end_date: Mapped[date] = mapped_column(Date, nullable=False)
    sold_at: Mapped[CreatedAtCol]

    __table_args__ = (
        CheckConstraint("sale_price >= 0", name="ck_sales_invoices_sale_price"),
        enum_check("payment_method", PaymentMethod, "sales_invoices"),
        CheckConstraint(
            "warranty_months IN (3, 6, 12)",
            name="ck_sales_invoices_warranty_months",
        ),
        CheckConstraint(
            "warranty_end_date >= warranty_start_date",
            name="ck_sales_invoices_warranty_dates",
        ),
    )

    device: Mapped[Device] = relationship(back_populates="sales_invoice")
    buyer: Mapped[Customer] = relationship(
        back_populates="purchased_invoices",
        foreign_keys=[buyer_id],
    )
    salesperson: Mapped[User] = relationship(
        back_populates="sales_invoices",
        foreign_keys=[salesperson_id],
    )
    warranty_tickets: Mapped[list[WarrantyTicket]] = relationship(
        back_populates="invoice",
        passive_deletes="all",
    )


class WarrantyTicket(Base):
    """Bảng 13: Phiếu tiếp nhận và xử lý bảo hành điện tử (warranty_tickets)."""

    __tablename__ = "warranty_tickets"

    ticket_id: Mapped[StrPK36]
    ticket_code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    device_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("devices.device_id", ondelete="RESTRICT"),
        nullable=False,
    )
    invoice_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("sales_invoices.invoice_id", ondelete="RESTRICT"),
        nullable=False,
    )
    received_by: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.user_id", ondelete="RESTRICT"),
        nullable=False,
    )
    technician_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("users.user_id", ondelete="RESTRICT"),
        nullable=True,
    )
    issue_description: Mapped[str] = mapped_column(Text, nullable=False)
    intake_image_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    ticket_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=WarrantyTicketStatus.RECEIVED.value,
        server_default=text("'RECEIVED'"),
    )
    resolution_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[CreatedAtCol]
    closed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    __table_args__ = (
        enum_check("ticket_status", WarrantyTicketStatus, "warranty_tickets"),
        Index(
            "idx_warranty_open_unique",
            "device_id",
            unique=True,
            postgresql_where=text("ticket_status IN ('RECEIVED', 'DIAGNOSING', 'REPAIRING')"),
        ),
    )

    device: Mapped[Device] = relationship(back_populates="warranty_tickets")
    invoice: Mapped[SalesInvoice] = relationship(back_populates="warranty_tickets")
    receiver: Mapped[User] = relationship(
        back_populates="received_warranty_tickets",
        foreign_keys=[received_by],
    )
    technician: Mapped[User | None] = relationship(
        back_populates="assigned_warranty_tickets",
        foreign_keys=[technician_id],
    )
