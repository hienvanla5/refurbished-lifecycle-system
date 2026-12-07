from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models import (
    Customer,
    Device,
    DeviceStatus,
    SalesInvoice,
    User,
    UserRole,
    WarrantyTicket,
    WarrantyTicketStatus,
)

OPEN_WARRANTY_TICKET_STATUSES: tuple[str, ...] = (
    WarrantyTicketStatus.RECEIVED.value,
    WarrantyTicketStatus.DIAGNOSING.value,
    WarrantyTicketStatus.REPAIRING.value,
)


class WarrantyRepository:
    """Repository SQLAlchemy cho tra cứu và xử lý phiếu bảo hành điện tử (warranty_tickets)."""

    @staticmethod
    def _escape_like_keyword(keyword: str) -> str:
        return keyword.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")

    @staticmethod
    def _ticket_eager_options():
        return (
            joinedload(WarrantyTicket.device).joinedload(Device.device_model),
            joinedload(WarrantyTicket.invoice).joinedload(SalesInvoice.buyer),
            joinedload(WarrantyTicket.invoice).joinedload(SalesInvoice.salesperson),
            joinedload(WarrantyTicket.receiver),
            joinedload(WarrantyTicket.technician),
        )

    @staticmethod
    def _device_lookup_options():
        return (
            joinedload(Device.device_model),
            selectinload(Device.inspection_records),
            joinedload(Device.sales_invoice).joinedload(SalesInvoice.buyer),
            joinedload(Device.sales_invoice).joinedload(SalesInvoice.salesperson),
            selectinload(Device.warranty_tickets).joinedload(WarrantyTicket.receiver),
            selectinload(Device.warranty_tickets).joinedload(WarrantyTicket.technician),
            selectinload(Device.warranty_tickets)
            .joinedload(WarrantyTicket.invoice)
            .joinedload(SalesInvoice.buyer),
        )

    @classmethod
    def find_device_for_warranty_lookup(
        cls,
        session: Session,
        *,
        normalized_query: str,
        is_qr_token: bool = False,
    ) -> Device | None:
        """Tìm thiết bị theo token QR, IMEI 1/2, mã hóa đơn INV-... hoặc mã phiếu REC-...."""
        if is_qr_token:
            stmt = (
                select(Device)
                .options(*cls._device_lookup_options())
                .where(Device.qr_code == normalized_query)
            )
            return session.scalars(stmt).unique().one_or_none()

        upper_q = normalized_query.upper()
        if upper_q.startswith("INV-"):
            stmt = (
                select(Device)
                .join(SalesInvoice, SalesInvoice.device_id == Device.device_id)
                .options(*cls._device_lookup_options())
                .where(func.upper(SalesInvoice.invoice_code) == upper_q)
            )
            return session.scalars(stmt).unique().one_or_none()

        stmt = (
            select(Device)
            .options(*cls._device_lookup_options())
            .where(
                or_(
                    Device.imei_1 == normalized_query,
                    Device.imei_2 == normalized_query,
                    func.upper(Device.receipt_code) == upper_q,
                    func.upper(Device.serial_number) == upper_q,
                )
            )
            .order_by(Device.created_at.desc(), Device.device_id.desc())
        )
        candidates = list(session.scalars(stmt).unique().all())
        if not candidates:
            return None

        def _priority_key(dev: Device) -> tuple[int, int, float]:
            status_rank = 0
            if dev.status == DeviceStatus.IN_WARRANTY.value:
                status_rank = 3
            elif dev.status == DeviceStatus.SOLD.value:
                status_rank = 2
            elif dev.sales_invoice is not None:
                status_rank = 1
            has_invoice_rank = 1 if dev.sales_invoice is not None else 0
            ts = (
                dev.sales_invoice.sold_at.timestamp()
                if dev.sales_invoice is not None
                else dev.created_at.timestamp()
            )
            return (status_rank, has_invoice_rank, ts)

        candidates.sort(key=_priority_key, reverse=True)
        return candidates[0]

    @staticmethod
    def get_open_ticket_by_device_id(
        session: Session,
        device_id: str,
    ) -> WarrantyTicket | None:
        stmt = (
            select(WarrantyTicket)
            .where(
                WarrantyTicket.device_id == device_id,
                WarrantyTicket.ticket_status.in_(OPEN_WARRANTY_TICKET_STATUSES),
            )
            .limit(1)
        )
        return session.scalar(stmt)

    @classmethod
    def get_ticket_by_id(cls, session: Session, ticket_id: str) -> WarrantyTicket | None:
        stmt = (
            select(WarrantyTicket)
            .options(*cls._ticket_eager_options())
            .where(WarrantyTicket.ticket_id == ticket_id)
        )
        return session.scalars(stmt).unique().one_or_none()

    @staticmethod
    def get_ticket_for_update(session: Session, ticket_id: str) -> WarrantyTicket | None:
        """Khóa hàng phiếu bảo hành bằng SELECT ... FOR UPDATE (tránh ghi đè đồng thời)."""
        stmt = (
            select(WarrantyTicket)
            .where(WarrantyTicket.ticket_id == ticket_id)
            .with_for_update(of=WarrantyTicket)
            .execution_options(populate_existing=True)
        )
        return session.scalar(stmt)

    @staticmethod
    def get_latest_ticket_code_by_prefix(session: Session, prefix: str) -> str | None:
        """Lấy mã phiếu bảo hành lớn nhất trong ngày theo tiền tố WAR-YYYYMMDD-."""
        stmt = (
            select(WarrantyTicket.ticket_code)
            .where(WarrantyTicket.ticket_code.like(f"{prefix}%"))
            .order_by(WarrantyTicket.ticket_code.desc())
            .limit(1)
        )
        return session.scalar(stmt)

    @staticmethod
    def add_ticket(session: Session, ticket: WarrantyTicket) -> WarrantyTicket:
        session.add(ticket)
        return ticket

    @staticmethod
    def list_active_technicians_with_open_counts(
        session: Session,
    ) -> list[tuple[User, int]]:
        """Lấy danh sách kỹ thuật viên đang hoạt động kèm số phiếu bảo hành đang mở."""
        techs_stmt = (
            select(User)
            .where(User.role == UserRole.TECHNICIAN.value, User.is_active.is_(True))
            .order_by(User.full_name.asc(), User.user_id.asc())
        )
        techs = list(session.scalars(techs_stmt).all())
        if not techs:
            return []

        counts_stmt = (
            select(WarrantyTicket.technician_id, func.count())
            .where(
                WarrantyTicket.technician_id.is_not(None),
                WarrantyTicket.ticket_status.in_(OPEN_WARRANTY_TICKET_STATUSES),
            )
            .group_by(WarrantyTicket.technician_id)
        )
        open_counts: dict[str, int] = {
            str(tech_id): int(cnt or 0) for tech_id, cnt in session.execute(counts_stmt).all()
        }
        return [(tech, open_counts.get(tech.user_id, 0)) for tech in techs]

    @classmethod
    def list_tickets(
        cls,
        session: Session,
        *,
        ticket_status: WarrantyTicketStatus | None = None,
        open_only: bool = False,
        technician_id: str | None = None,
        unassigned_only: bool = False,
        mine_or_unassigned_user_id: str | None = None,
        device_id: str | None = None,
        search: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[WarrantyTicket], int, int, dict[str, int], int, int]:
        """Truy vấn danh sách phiếu bảo hành phân trang, đếm trạng thái & lọc đa chiều."""
        base_join = (
            select(WarrantyTicket.ticket_id)
            .join(Device, WarrantyTicket.device_id == Device.device_id)
            .join(SalesInvoice, WarrantyTicket.invoice_id == SalesInvoice.invoice_id)
            .join(Customer, SalesInvoice.buyer_id == Customer.customer_id)
        )

        scope_conditions = []
        if device_id:
            scope_conditions.append(WarrantyTicket.device_id == device_id)
        if technician_id:
            scope_conditions.append(WarrantyTicket.technician_id == technician_id)
        if unassigned_only:
            scope_conditions.append(WarrantyTicket.technician_id.is_(None))
        if mine_or_unassigned_user_id:
            scope_conditions.append(
                or_(
                    WarrantyTicket.technician_id == mine_or_unassigned_user_id,
                    WarrantyTicket.technician_id.is_(None),
                )
            )
        if search and search.strip():
            pattern = f"%{cls._escape_like_keyword(search.strip())}%"
            scope_conditions.append(
                or_(
                    WarrantyTicket.ticket_code.ilike(pattern, escape="\\"),
                    WarrantyTicket.issue_description.ilike(pattern, escape="\\"),
                    SalesInvoice.invoice_code.ilike(pattern, escape="\\"),
                    Device.receipt_code.ilike(pattern, escape="\\"),
                    Device.imei_1.ilike(pattern, escape="\\"),
                    Device.imei_2.ilike(pattern, escape="\\"),
                    Customer.full_name.ilike(pattern, escape="\\"),
                )
            )

        scope_subq = base_join.where(*scope_conditions).subquery()

        status_counts: dict[str, int] = {st.value: 0 for st in WarrantyTicketStatus}
        group_stmt = (
            select(WarrantyTicket.ticket_status, func.count())
            .where(WarrantyTicket.ticket_id.in_(select(scope_subq.c.ticket_id)))
            .group_by(WarrantyTicket.ticket_status)
        )
        all_total = 0
        for st_val, cnt in session.execute(group_stmt).all():
            cnt_int = int(cnt or 0)
            status_counts[str(st_val)] = cnt_int
            all_total += cnt_int

        open_count = sum(status_counts.get(st, 0) for st in OPEN_WARRANTY_TICKET_STATUSES)
        unassigned_stmt = select(func.count()).select_from(WarrantyTicket).where(
            WarrantyTicket.ticket_id.in_(select(scope_subq.c.ticket_id)),
            WarrantyTicket.technician_id.is_(None),
            WarrantyTicket.ticket_status.in_(OPEN_WARRANTY_TICKET_STATUSES),
        )
        unassigned_count = int(session.scalar(unassigned_stmt) or 0)

        page_conditions = [WarrantyTicket.ticket_id.in_(select(scope_subq.c.ticket_id))]
        if ticket_status is not None:
            page_conditions.append(WarrantyTicket.ticket_status == ticket_status.value)
        elif open_only:
            page_conditions.append(WarrantyTicket.ticket_status.in_(OPEN_WARRANTY_TICKET_STATUSES))

        total = int(
            session.scalar(
                select(func.count()).select_from(WarrantyTicket).where(*page_conditions)
            )
            or 0
        )
        if total == 0:
            return [], 0, all_total, status_counts, open_count, unassigned_count

        stmt = (
            select(WarrantyTicket)
            .options(*cls._ticket_eager_options())
            .where(*page_conditions)
            .order_by(WarrantyTicket.created_at.desc(), WarrantyTicket.ticket_id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        items = list(session.scalars(stmt).unique().all())
        return items, total, all_total, status_counts, open_count, unassigned_count
