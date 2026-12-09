import math
import re
from datetime import UTC, date, datetime
from typing import Literal

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.models import (
    AuditLog,
    Device,
    DeviceStatus,
    InspectionRecord,
    OverallGrade,
    PaymentMethod,
    SalesInvoice,
    User,
    UserRole,
    WarrantyTicket,
    WarrantyTicketStatus,
)
from app.models.common import generate_uuid_str
from app.repositories import (
    DeviceRepository,
    SalesRepository,
    UserRepository,
    WarrantyRepository,
)
from app.repositories.warranty_repository import OPEN_WARRANTY_TICKET_STATUSES
from app.schemas.device import DeviceModelSummaryPayload
from app.schemas.warranty import (
    WarrantyInvoiceSummaryPayload,
    WarrantyLookupPayload,
    WarrantyTechnicianListPayload,
    WarrantyTechnicianOptionPayload,
    WarrantyTicketCreateRequest,
    WarrantyTicketItemPayload,
    WarrantyTicketListPayload,
    WarrantyTicketStatusUpdateRequest,
)
from app.services.privacy import build_masked_customer
from app.services.qr_passport_service import QRPassportService

_MAX_TICKET_CODE_RETRIES = 5
_TRACE_URL_TOKEN_PATTERN = re.compile(r"/trace/([0-9a-fA-F]{64})(?:[/?#]|$)")

ALLOWED_WARRANTY_TRANSITIONS: dict[WarrantyTicketStatus, tuple[WarrantyTicketStatus, ...]] = {
    WarrantyTicketStatus.RECEIVED: (
        WarrantyTicketStatus.DIAGNOSING,
        WarrantyTicketStatus.REJECTED,
    ),
    WarrantyTicketStatus.DIAGNOSING: (
        WarrantyTicketStatus.REPAIRING,
        WarrantyTicketStatus.COMPLETED,
        WarrantyTicketStatus.REJECTED,
    ),
    WarrantyTicketStatus.REPAIRING: (
        WarrantyTicketStatus.COMPLETED,
        WarrantyTicketStatus.REJECTED,
    ),
    WarrantyTicketStatus.COMPLETED: (),
    WarrantyTicketStatus.REJECTED: (),
}

TERMINAL_WARRANTY_STATUSES: frozenset[WarrantyTicketStatus] = frozenset(
    {WarrantyTicketStatus.COMPLETED, WarrantyTicketStatus.REJECTED}
)


class WarrantyService:
    """Dịch vụ bảo hành điện tử: tra cứu, lập phiếu (TR-08) & cập nhật tiến độ xử lý."""

    @staticmethod
    def _normalize_lookup_query(raw_query: str) -> tuple[str, bool]:
        """Chuẩn hóa chuỗi tra cứu (IMEI, URL/token QR, mã INV/REC) và nhận diện token QR."""
        cleaned = raw_query.replace("\r", "").replace("\n", "").strip()
        if not cleaned:
            raise BadRequestError(
                "Vui lòng nhập IMEI, mã QR, mã hóa đơn hoặc mã phiếu tiếp nhận để tra cứu",
                errors=[
                    {
                        "field": "query",
                        "message": "Từ khóa tra cứu bảo hành không được để trống",
                        "type": "empty_warranty_query",
                    }
                ],
            )
        url_match = _TRACE_URL_TOKEN_PATTERN.search(cleaned)
        if url_match is not None:
            return url_match.group(1).lower(), True
        lowered = cleaned.lower()
        if QRPassportService.is_valid_token_format(lowered):
            return lowered, True
        return cleaned, False

    @staticmethod
    def _extract_pg_constraint_name(exc: IntegrityError) -> str:
        orig = exc.orig
        diag = getattr(orig, "diag", None)
        return str(getattr(diag, "constraint_name", "") or "").lower()

    @staticmethod
    def _build_next_ticket_code(session: Session, now_utc: datetime, offset: int = 0) -> str:
        """Sinh mã phiếu bảo hành chuẩn WAR-YYYYMMDD-XXXX tăng dần trong ngày."""
        prefix = f"WAR-{now_utc.strftime('%Y%m%d')}-"
        latest_code = WarrantyRepository.get_latest_ticket_code_by_prefix(session, prefix)
        next_sequence = 1
        if latest_code is not None and latest_code.startswith(prefix):
            suffix = latest_code[len(prefix) :]
            if suffix.isdigit():
                next_sequence = int(suffix) + 1
        next_sequence += offset
        return f"{prefix}{next_sequence:04d}"

    @staticmethod
    def _validate_technician(session: Session, technician_id: str) -> User:
        tech = UserRepository.get_by_id(session, technician_id)
        if tech is None:
            raise NotFoundError(
                f"Không tìm thấy kỹ thuật viên '{technician_id}'",
                errors=[
                    {
                        "field": "technician_id",
                        "message": "Tài khoản kỹ thuật viên không tồn tại",
                        "type": "technician_not_found",
                    }
                ],
            )
        if tech.role != UserRole.TECHNICIAN.value:
            raise BadRequestError(
                "Người được phân công xử lý bảo hành phải có vai trò Kỹ thuật viên",
                errors=[
                    {
                        "field": "technician_id",
                        "message": "Tài khoản được chọn không thuộc vai trò Kỹ thuật viên",
                        "type": "invalid_technician_role",
                    }
                ],
            )
        if not tech.is_active:
            raise BadRequestError(
                "Tài khoản kỹ thuật viên được chọn hiện đang tạm khóa, không thể phân công",
                errors=[
                    {
                        "field": "technician_id",
                        "message": "Kỹ thuật viên đang ngưng hoạt động",
                        "type": "inactive_technician",
                    }
                ],
            )
        return tech

    @staticmethod
    def _resolve_latest_locked_record(device: Device) -> InspectionRecord | None:
        locked = [rec for rec in device.inspection_records if rec.is_locked]
        if not locked:
            return None
        locked.sort(
            key=lambda rec: (rec.locked_at or rec.created_at, rec.record_id),
            reverse=True,
        )
        return locked[0]

    @staticmethod
    def _to_invoice_summary(invoice: SalesInvoice) -> WarrantyInvoiceSummaryPayload:
        return WarrantyInvoiceSummaryPayload(
            invoice_id=invoice.invoice_id,
            invoice_code=invoice.invoice_code,
            sale_price=invoice.sale_price,
            payment_method=PaymentMethod(invoice.payment_method),
            warranty_months=invoice.warranty_months,
            warranty_start_date=invoice.warranty_start_date,
            warranty_end_date=invoice.warranty_end_date,
            sold_at=invoice.sold_at,
            salesperson_id=invoice.salesperson_id,
            salesperson_name=invoice.salesperson.full_name if invoice.salesperson else None,
            buyer=build_masked_customer(invoice.buyer),
        )

    @classmethod
    def _to_ticket_payload(
        cls,
        ticket: WarrantyTicket,
        *,
        previous_status: WarrantyTicketStatus | None = None,
    ) -> WarrantyTicketItemPayload:
        device = ticket.device
        invoice = ticket.invoice
        status_enum = WarrantyTicketStatus(ticket.ticket_status)
        today = date.today()
        public_trace_url = (
            QRPassportService.build_public_trace_url(device.qr_code)
            if device.qr_code
            else None
        )
        return WarrantyTicketItemPayload(
            ticket_id=ticket.ticket_id,
            ticket_code=ticket.ticket_code,
            device_id=device.device_id,
            receipt_code=device.receipt_code,
            imei_1=device.imei_1,
            imei_2=device.imei_2,
            color=device.color,
            device_status=DeviceStatus(device.status),
            device_model=DeviceModelSummaryPayload.model_validate(device.device_model),
            invoice_id=invoice.invoice_id,
            invoice_code=invoice.invoice_code,
            warranty_months=invoice.warranty_months,
            warranty_start_date=invoice.warranty_start_date,
            warranty_end_date=invoice.warranty_end_date,
            is_within_warranty=today <= invoice.warranty_end_date,
            buyer=build_masked_customer(invoice.buyer),
            received_by=ticket.received_by,
            received_by_name=ticket.receiver.full_name if ticket.receiver else None,
            technician_id=ticket.technician_id,
            technician_name=ticket.technician.full_name if ticket.technician else None,
            issue_description=ticket.issue_description,
            intake_image_url=ticket.intake_image_url,
            ticket_status=status_enum,
            previous_status=previous_status,
            resolution_note=ticket.resolution_note,
            created_at=ticket.created_at,
            closed_at=ticket.closed_at,
            allowed_next_statuses=list(ALLOWED_WARRANTY_TRANSITIONS.get(status_enum, ())),
            qr_code=device.qr_code,
            public_trace_url=public_trace_url,
        )

    @classmethod
    def list_technicians(cls, session: Session) -> WarrantyTechnicianListPayload:
        """Lấy danh sách kỹ thuật viên hoạt động kèm số phiếu bảo hành đang phụ trách."""
        rows = WarrantyRepository.list_active_technicians_with_open_counts(session)
        items = [
            WarrantyTechnicianOptionPayload(
                user_id=user.user_id,
                full_name=user.full_name,
                open_ticket_count=open_cnt,
            )
            for user, open_cnt in rows
        ]
        return WarrantyTechnicianListPayload(total=len(items), items=items)

    @classmethod
    def lookup_warranty(
        cls,
        session: Session,
        *,
        raw_query: str,
    ) -> WarrantyLookupPayload:
        """Tra cứu hóa đơn & điều kiện bảo hành điện tử theo IMEI/QR/INV/REC."""
        normalized_query, is_qr_token = cls._normalize_lookup_query(raw_query)
        device = WarrantyRepository.find_device_for_warranty_lookup(
            session,
            normalized_query=normalized_query,
            is_qr_token=is_qr_token,
        )
        if device is None:
            raise NotFoundError(
                "Không tìm thấy hồ sơ thiết bị hoặc hóa đơn khớp với mã tra cứu",
                errors=[
                    {
                        "field": "query",
                        "message": "Không tìm thấy thiết bị theo IMEI, mã QR hoặc mã hóa đơn",
                        "type": "warranty_device_not_found",
                    }
                ],
            )

        locked_record = cls._resolve_latest_locked_record(device)
        invoice = device.sales_invoice
        sorted_tickets = sorted(
            device.warranty_tickets,
            key=lambda wt: (wt.created_at, wt.ticket_id),
            reverse=True,
        )
        ticket_payloads = [cls._to_ticket_payload(wt) for wt in sorted_tickets]
        open_ticket_payload = next(
            (
                wt
                for wt in ticket_payloads
                if wt.ticket_status.value in OPEN_WARRANTY_TICKET_STATUSES
            ),
            None,
        )

        today = date.today()
        days_remaining = 0
        days_expired = 0
        is_within_warranty = False
        can_create_ticket = False
        ineligible_reason: str | None = None
        warranty_status: Literal["NO_INVOICE", "ACTIVE", "IN_WARRANTY", "EXPIRED"]

        if invoice is None:
            warranty_status = "NO_INVOICE"
            ineligible_reason = (
                "Thiết bị chưa có hóa đơn bán lẻ nên chưa kích hoạt bảo hành điện tử."
            )
        else:
            delta_days = (invoice.warranty_end_date - today).days
            is_within_warranty = delta_days >= 0
            if is_within_warranty:
                days_remaining = delta_days
            else:
                days_expired = abs(delta_days)

            if open_ticket_payload is not None or device.status == DeviceStatus.IN_WARRANTY.value:
                warranty_status = "IN_WARRANTY"
                code_hint = (
                    f" ({open_ticket_payload.ticket_code})" if open_ticket_payload else ""
                )
                ineligible_reason = (
                    f"Thiết bị đang có phiếu bảo hành{code_hint} chưa đóng; "
                    "cần hoàn tất phiếu hiện tại trước khi tiếp nhận lượt mới."
                )
            elif not is_within_warranty:
                warranty_status = "EXPIRED"
                end_str = invoice.warranty_end_date.strftime("%d/%m/%Y")
                ineligible_reason = (
                    f"Thiết bị đã hết hạn bảo hành miễn phí từ ngày {end_str} "
                    f"(quá hạn {days_expired} ngày); đề xuất chuyển sang sửa chữa dịch vụ tính phí."
                )
            elif device.status != DeviceStatus.SOLD.value:
                warranty_status = "ACTIVE"
                ineligible_reason = (
                    "Thiết bị hiện không ở trạng thái đã bán lẻ để mở phiếu bảo hành."
                )
            else:
                warranty_status = "ACTIVE"
                can_create_ticket = True

        techs = cls.list_technicians(session).items
        public_trace_url = (
            QRPassportService.build_public_trace_url(device.qr_code)
            if device.qr_code
            else None
        )
        return WarrantyLookupPayload(
            query_normalized=normalized_query,
            device_id=device.device_id,
            receipt_code=device.receipt_code,
            imei_1=device.imei_1,
            imei_2=device.imei_2,
            serial_number=device.serial_number,
            color=device.color,
            device_status=DeviceStatus(device.status),
            device_model=DeviceModelSummaryPayload.model_validate(device.device_model),
            overall_score=locked_record.overall_score if locked_record else None,
            overall_grade=(
                OverallGrade(locked_record.overall_grade) if locked_record else None
            ),
            qr_code=device.qr_code,
            public_trace_url=public_trace_url,
            has_invoice=invoice is not None,
            sales_invoice=cls._to_invoice_summary(invoice) if invoice is not None else None,
            warranty_status=warranty_status,
            is_within_warranty=is_within_warranty,
            days_remaining=days_remaining,
            days_expired=days_expired,
            can_create_ticket=can_create_ticket,
            ineligible_reason=ineligible_reason,
            open_ticket=open_ticket_payload,
            warranty_tickets=ticket_payloads,
            available_technicians=techs,
        )

    @classmethod
    def list_tickets(
        cls,
        session: Session,
        *,
        actor: User,
        ticket_status: WarrantyTicketStatus | None = None,
        open_only: bool = False,
        technician_id: str | None = None,
        unassigned_only: bool = False,
        mine_or_unassigned: bool = False,
        device_id: str | None = None,
        search: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> WarrantyTicketListPayload:
        """Lấy danh sách phiếu bảo hành phân trang kèm bộ đếm theo 5 trạng thái."""
        mine_user_id = actor.user_id if mine_or_unassigned else None
        (
            tickets,
            total,
            all_total,
            status_counts,
            open_count,
            unassigned_count,
        ) = WarrantyRepository.list_tickets(
            session,
            ticket_status=ticket_status,
            open_only=open_only,
            technician_id=technician_id,
            unassigned_only=unassigned_only,
            mine_or_unassigned_user_id=mine_user_id,
            device_id=device_id,
            search=search,
            page=page,
            page_size=page_size,
        )
        total_pages = math.ceil(total / page_size) if total > 0 else 0
        return WarrantyTicketListPayload(
            total=total,
            all_total=all_total,
            status_counts=status_counts,
            open_count=open_count,
            unassigned_count=unassigned_count,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
            items=[cls._to_ticket_payload(wt) for wt in tickets],
        )

    @classmethod
    def create_ticket(
        cls,
        session: Session,
        *,
        payload: WarrantyTicketCreateRequest,
        actor: User,
    ) -> WarrantyTicketItemPayload:
        """Tạo phiếu bảo hành điện tử nguyên tử: SOLD -> IN_WARRANTY & chặn mở trùng (TR-08)."""
        device = DeviceRepository.get_device_for_update(session, payload.device_id)
        if device is None:
            session.rollback()
            raise NotFoundError(
                f"Không tìm thấy thiết bị '{payload.device_id}'",
                errors=[
                    {
                        "field": "device_id",
                        "message": "Hồ sơ thiết bị không tồn tại",
                        "type": "device_not_found",
                    }
                ],
            )

        invoice = SalesRepository.get_invoice_by_device_id(session, device.device_id)
        if invoice is None:
            session.rollback()
            raise ConflictError(
                f"Thiết bị '{device.receipt_code}' chưa có hóa đơn bán lẻ nên chưa kích hoạt "
                "bảo hành điện tử",
                errors=[
                    {
                        "field": "device_id",
                        "message": "Không tìm thấy hóa đơn bán lẻ gắn với thiết bị",
                        "type": "warranty_invoice_missing",
                    }
                ],
            )

        open_ticket = WarrantyRepository.get_open_ticket_by_device_id(session, device.device_id)
        if open_ticket is not None or device.status == DeviceStatus.IN_WARRANTY.value:
            code_hint = f" ({open_ticket.ticket_code})" if open_ticket is not None else ""
            session.rollback()
            raise ConflictError(
                f"Thiết bị '{device.receipt_code}' đang có phiếu bảo hành{code_hint} chưa đóng; "
                "không thể mở thêm phiếu trùng lặp",
                errors=[
                    {
                        "field": "device_id",
                        "message": (
                            "Thiết bị đang có phiếu bảo hành mở chưa hoàn tất (TR-08)"
                        ),
                        "type": "warranty_open_ticket_exists",
                    }
                ],
            )

        if device.status != DeviceStatus.SOLD.value:
            current_status = device.status
            session.rollback()
            raise ConflictError(
                f"Chỉ có thể tạo phiếu bảo hành cho thiết bị đã bán lẻ (trạng thái hiện tại: "
                f"{current_status})",
                errors=[
                    {
                        "field": "status",
                        "message": (
                            f"Chuyển từ '{current_status}' sang IN_WARRANTY vi phạm vòng đời BR-02"
                        ),
                        "type": "invalid_device_status_for_warranty",
                    }
                ],
            )

        today = date.today()
        if today > invoice.warranty_end_date:
            end_str = invoice.warranty_end_date.strftime("%d/%m/%Y")
            session.rollback()
            raise ConflictError(
                f"Thiết bị đã hết hạn bảo hành miễn phí từ ngày {end_str}; "
                "vui lòng chuyển sang sửa chữa dịch vụ tính phí",
                errors=[
                    {
                        "field": "warranty_end_date",
                        "message": f"Hết hạn bảo hành điện tử kể từ {end_str}",
                        "type": "warranty_expired",
                    }
                ],
            )

        assigned_tech_id: str | None = None
        if payload.technician_id is not None:
            try:
                tech = cls._validate_technician(session, payload.technician_id)
                assigned_tech_id = tech.user_id
            except Exception:
                session.rollback()
                raise

        now_utc = datetime.now(UTC)
        created_ticket_id: str | None = None
        for attempt in range(_MAX_TICKET_CODE_RETRIES):
            ticket_code = cls._build_next_ticket_code(session, now_utc, offset=attempt)
            ticket_id = generate_uuid_str()
            ticket = WarrantyTicket(
                ticket_id=ticket_id,
                ticket_code=ticket_code,
                device_id=device.device_id,
                invoice_id=invoice.invoice_id,
                received_by=actor.user_id,
                technician_id=assigned_tech_id,
                issue_description=payload.issue_description,
                intake_image_url=payload.intake_image_url,
                ticket_status=WarrantyTicketStatus.RECEIVED.value,
            )
            audit_log = AuditLog(
                log_id=generate_uuid_str(),
                actor_id=actor.user_id,
                action="WARRANTY_TICKET_CREATE",
                entity_name="warranty_tickets",
                entity_id=ticket_id,
                payload_json={
                    "device_id": device.device_id,
                    "receipt_code": device.receipt_code,
                    "invoice_id": invoice.invoice_id,
                    "invoice_code": invoice.invoice_code,
                    "ticket_id": ticket_id,
                    "ticket_code": ticket_code,
                    "technician_id": assigned_tech_id,
                    "ticket_status": WarrantyTicketStatus.RECEIVED.value,
                    "from_status": DeviceStatus.SOLD.value,
                    "to_status": DeviceStatus.IN_WARRANTY.value,
                },
            )
            try:
                with session.begin_nested():
                    WarrantyRepository.add_ticket(session, ticket)
                    device.status = DeviceStatus.IN_WARRANTY.value
                    device.updated_at = func.current_timestamp()
                    DeviceRepository.add_audit_log(session, audit_log)
                    session.flush()
                created_ticket_id = ticket_id
                break
            except IntegrityError as exc:
                constraint = cls._extract_pg_constraint_name(exc)
                error_text = str(exc.orig or exc).lower()
                combined = f"{constraint} {error_text}"
                if "ticket_code" in combined and attempt < _MAX_TICKET_CODE_RETRIES - 1:
                    continue
                session.rollback()
                if "idx_warranty_open_unique" in combined:
                    raise ConflictError(
                        "Thiết bị đang có phiếu bảo hành chưa đóng; không thể mở trùng lặp",
                        errors=[
                            {
                                "field": "device_id",
                                "message": "Vi phạm ràng buộc chỉ mục idx_warranty_open_unique",
                                "type": "warranty_open_ticket_exists",
                            }
                        ],
                    ) from exc
                raise ConflictError(
                    "Xung đột dữ liệu khi tạo phiếu bảo hành; vui lòng thử lại",
                    errors=[
                        {
                            "field": "ticket_code",
                            "message": "Không thể tạo mã phiếu bảo hành duy nhất",
                            "type": "ticket_code_conflict",
                        }
                    ],
                ) from exc

        if created_ticket_id is None:
            session.rollback()
            raise ConflictError(
                "Không thể tạo mã phiếu bảo hành duy nhất sau nhiều lần thử",
                errors=[
                    {
                        "field": "ticket_code",
                        "message": "Vui lòng thử tạo lại phiếu bảo hành",
                        "type": "ticket_code_conflict",
                    }
                ],
            )

        session.commit()
        loaded = WarrantyRepository.get_ticket_by_id(session, created_ticket_id)
        assert loaded is not None
        return cls._to_ticket_payload(loaded)

    @classmethod
    def update_ticket_status(
        cls,
        session: Session,
        *,
        ticket_id: str,
        payload: WarrantyTicketStatusUpdateRequest,
        actor: User,
    ) -> WarrantyTicketItemPayload:
        """Cập nhật tiến độ phiếu bảo hành, tự gán thợ & đóng phiếu trả máy về SOLD (BE-029)."""
        ticket = WarrantyRepository.get_ticket_for_update(session, ticket_id)
        if ticket is None:
            session.rollback()
            raise NotFoundError(
                f"Không tìm thấy phiếu bảo hành '{ticket_id}'",
                errors=[
                    {
                        "field": "ticket_id",
                        "message": "Phiếu bảo hành không tồn tại",
                        "type": "warranty_ticket_not_found",
                    }
                ],
            )

        device = DeviceRepository.get_device_for_update(session, ticket.device_id)
        if device is None:
            session.rollback()
            raise NotFoundError(
                f"Không tìm thấy thiết bị '{ticket.device_id}' gắn với phiếu bảo hành",
                errors=[
                    {
                        "field": "device_id",
                        "message": "Hồ sơ thiết bị không tồn tại",
                        "type": "device_not_found",
                    }
                ],
            )

        current_status = WarrantyTicketStatus(ticket.ticket_status)
        target_status = payload.ticket_status

        if current_status in TERMINAL_WARRANTY_STATUSES:
            session.rollback()
            raise ConflictError(
                f"Phiếu bảo hành '{ticket.ticket_code}' đã đóng ở trạng thái "
                f"'{current_status.value}', không thể cập nhật thêm",
                errors=[
                    {
                        "field": "ticket_status",
                        "message": "Phiếu bảo hành đã kết thúc xử lý",
                        "type": "warranty_ticket_already_closed",
                    }
                ],
            )

        allowed_targets = ALLOWED_WARRANTY_TRANSITIONS.get(current_status, ())
        if target_status not in allowed_targets:
            session.rollback()
            raise ConflictError(
                f"Không thể chuyển phiếu '{ticket.ticket_code}' từ '{current_status.value}' "
                f"sang '{target_status.value}'",
                errors=[
                    {
                        "field": "ticket_status",
                        "message": (
                            f"Trạng thái kế tiếp hợp lệ từ '{current_status.value}' gồm: "
                            f"{', '.join(st.value for st in allowed_targets)}"
                        ),
                        "type": "invalid_warranty_status_transition",
                    }
                ],
            )

        # Kiểm tra quyền phụ trách khi Kỹ thuật viên cập nhật
        if actor.role == UserRole.TECHNICIAN.value:
            if ticket.technician_id is not None and ticket.technician_id != actor.user_id:
                session.rollback()
                raise ConflictError(
                    f"Phiếu bảo hành '{ticket.ticket_code}' đã được giao cho kỹ thuật viên khác",
                    errors=[
                        {
                            "field": "technician_id",
                            "message": "Không thể nhận xử lý phiếu đã gán cho kỹ thuật viên khác",
                            "type": "warranty_ticket_assigned_to_other",
                        }
                    ],
                )
            if payload.technician_id is not None and payload.technician_id != actor.user_id:
                session.rollback()
                raise BadRequestError(
                    "Kỹ thuật viên chỉ có thể tự nhận phiếu về tài khoản của mình",
                    errors=[
                        {
                            "field": "technician_id",
                            "message": "Không thể tự chuyển giao phiếu sang kỹ thuật viên khác",
                            "type": "technician_reassignment_forbidden",
                        }
                    ],
                )
            if ticket.technician_id is None:
                ticket.technician_id = actor.user_id
        elif payload.technician_id is not None:
            try:
                tech = cls._validate_technician(session, payload.technician_id)
                ticket.technician_id = tech.user_id
            except Exception:
                session.rollback()
                raise

        if target_status == WarrantyTicketStatus.REPAIRING and ticket.technician_id is None:
            session.rollback()
            raise ConflictError(
                "Cần phân công kỹ thuật viên phụ trách trước khi chuyển phiếu bảo hành "
                "sang trạng thái đang sửa chữa",
                errors=[
                    {
                        "field": "technician_id",
                        "message": (
                            "Không thể chuyển phiếu bảo hành sang REPAIRING khi chưa gán "
                            "kỹ thuật viên phụ trách"
                        ),
                        "type": "warranty_technician_required_for_repairing",
                    }
                ],
            )

        if payload.resolution_note is not None:
            ticket.resolution_note = payload.resolution_note

        ticket.ticket_status = target_status.value
        device_status_changed_to_sold = False
        if target_status in TERMINAL_WARRANTY_STATUSES:
            ticket.closed_at = datetime.now(UTC).replace(tzinfo=None)
            device.status = DeviceStatus.SOLD.value
            device.updated_at = func.current_timestamp()
            device_status_changed_to_sold = True

        audit_log = AuditLog(
            log_id=generate_uuid_str(),
            actor_id=actor.user_id,
            action="WARRANTY_TICKET_UPDATE",
            entity_name="warranty_tickets",
            entity_id=ticket.ticket_id,
            payload_json={
                "device_id": device.device_id,
                "receipt_code": device.receipt_code,
                "ticket_id": ticket.ticket_id,
                "ticket_code": ticket.ticket_code,
                "from_status": current_status.value,
                "to_status": target_status.value,
                "technician_id": ticket.technician_id,
                "resolution_note": ticket.resolution_note,
                "device_returned_to_sold": device_status_changed_to_sold,
            },
        )
        DeviceRepository.add_audit_log(session, audit_log)
        session.commit()

        loaded = WarrantyRepository.get_ticket_by_id(session, ticket.ticket_id)
        assert loaded is not None
        return cls._to_ticket_payload(loaded, previous_status=current_status)
