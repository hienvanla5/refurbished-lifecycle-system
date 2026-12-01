from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.common import CreatedAtCol, StrPK36, enum_check
from app.models.enums import CustomerType

if TYPE_CHECKING:
    from app.models.device import Device
    from app.models.sales_warranty import SalesInvoice


class Customer(Base):
    """Bảng 2: Khách hàng giao dịch — người bán & người mua (customers)."""

    __tablename__ = "customers"

    customer_id: Mapped[StrPK36]
    full_name: Mapped[str] = mapped_column(String(100), nullable=False)
    phone_number: Mapped[str] = mapped_column(String(15), nullable=False)
    cccd_number: Mapped[str | None] = mapped_column(String(20), nullable=True)
    customer_type: Mapped[str] = mapped_column(String(20), nullable=False)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[CreatedAtCol]

    __table_args__ = (enum_check("customer_type", CustomerType, "customers"),)

    sold_devices_to_store: Mapped[list[Device]] = relationship(
        back_populates="seller",
        foreign_keys="Device.seller_id",
        passive_deletes="all",
    )
    purchased_invoices: Mapped[list[SalesInvoice]] = relationship(
        back_populates="buyer",
        foreign_keys="SalesInvoice.buyer_id",
        passive_deletes="all",
    )
