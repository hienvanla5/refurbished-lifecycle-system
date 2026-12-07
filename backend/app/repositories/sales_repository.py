from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models import Customer, Device, PaymentMethod, SalesInvoice


class SalesRepository:
    """Repository SQLAlchemy cho hóa đơn bán lẻ (sales_invoices)."""

    @staticmethod
    def _escape_like_keyword(keyword: str) -> str:
        return keyword.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")

    @staticmethod
    def _base_eager_options():
        return (
            joinedload(SalesInvoice.buyer),
            joinedload(SalesInvoice.salesperson),
            joinedload(SalesInvoice.device).joinedload(Device.device_model),
            joinedload(SalesInvoice.device).selectinload(Device.inspection_records),
            selectinload(SalesInvoice.warranty_tickets),
        )

    @classmethod
    def get_invoice_by_id(cls, session: Session, invoice_id: str) -> SalesInvoice | None:
        stmt = (
            select(SalesInvoice)
            .options(*cls._base_eager_options())
            .where(SalesInvoice.invoice_id == invoice_id)
        )
        return session.scalars(stmt).unique().one_or_none()

    @staticmethod
    def get_invoice_by_device_id(session: Session, device_id: str) -> SalesInvoice | None:
        stmt = select(SalesInvoice).where(SalesInvoice.device_id == device_id).limit(1)
        return session.scalar(stmt)

    @staticmethod
    def get_latest_invoice_code_by_prefix(session: Session, prefix: str) -> str | None:
        """Lấy mã hóa đơn lớn nhất trong ngày theo tiền tố INV-YYYYMMDD-."""
        stmt = (
            select(SalesInvoice.invoice_code)
            .where(SalesInvoice.invoice_code.like(f"{prefix}%"))
            .order_by(SalesInvoice.invoice_code.desc())
            .limit(1)
        )
        return session.scalar(stmt)

    @staticmethod
    def add_invoice(session: Session, invoice: SalesInvoice) -> SalesInvoice:
        session.add(invoice)
        return invoice

    @classmethod
    def list_invoices(
        cls,
        session: Session,
        *,
        search: str | None = None,
        payment_method: PaymentMethod | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[SalesInvoice], int, int, Decimal]:
        """Truy vấn danh sách hóa đơn phân trang kèm tổng số lượng và doanh thu."""
        all_total = int(session.scalar(select(func.count()).select_from(SalesInvoice)) or 0)

        base_join = (
            select(SalesInvoice.invoice_id)
            .join(Device, SalesInvoice.device_id == Device.device_id)
            .join(Customer, SalesInvoice.buyer_id == Customer.customer_id)
        )
        conditions = []
        if payment_method is not None:
            conditions.append(SalesInvoice.payment_method == payment_method.value)
        if search and search.strip():
            pattern = f"%{cls._escape_like_keyword(search.strip())}%"
            conditions.append(
                or_(
                    SalesInvoice.invoice_code.ilike(pattern, escape="\\"),
                    Device.receipt_code.ilike(pattern, escape="\\"),
                    Device.imei_1.ilike(pattern, escape="\\"),
                    Device.imei_2.ilike(pattern, escape="\\"),
                    Customer.full_name.ilike(pattern, escape="\\"),
                )
            )

        filtered_ids_subq = base_join.where(*conditions).subquery()

        agg_stmt = select(
            func.count(SalesInvoice.invoice_id),
            func.coalesce(func.sum(SalesInvoice.sale_price), Decimal("0.00")),
        ).where(SalesInvoice.invoice_id.in_(select(filtered_ids_subq.c.invoice_id)))
        total_raw, revenue_raw = session.execute(agg_stmt).one()
        total = int(total_raw or 0)
        total_revenue = Decimal(str(revenue_raw or "0.00"))

        if total == 0:
            return [], 0, all_total, Decimal("0.00")

        stmt = (
            select(SalesInvoice)
            .options(*cls._base_eager_options())
            .where(SalesInvoice.invoice_id.in_(select(filtered_ids_subq.c.invoice_id)))
            .order_by(SalesInvoice.sold_at.desc(), SalesInvoice.invoice_id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        items = list(session.scalars(stmt).unique().all())
        return items, total, all_total, total_revenue
