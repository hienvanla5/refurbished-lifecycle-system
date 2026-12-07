import calendar
import math
from datetime import UTC, date, datetime
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.models import (
    AuditLog,
    Customer,
    CustomerType,
    Device,
    DeviceStatus,
    InspectionRecord,
    OverallGrade,
    PaymentMethod,
    SalesInvoice,
    User,
    WarrantyTicketStatus,
)
from app.models.common import generate_uuid_str
from app.repositories import DeviceRepository, SalesRepository
from app.schemas.device import DeviceModelSummaryPayload
from app.schemas.sales import (
    SalesInvoiceCreateRequest,
    SalesInvoiceListPayload,
    SalesInvoicePayload,
)
from app.services.inspection_pricing_service import InspectionPricingService
from app.services.privacy import build_masked_customer
from app.services.qr_passport_service import QRPassportService

_MAX_INVOICE_CODE_RETRIES = 5
_TWO_DECIMAL_PLACES = Decimal("0.01")
_OPEN_WARRANTY_STATUSES: frozenset[str] = frozenset(
    {
        WarrantyTicketStatus.RECEIVED.value,
        WarrantyTicketStatus.DIAGNOSING.value,
        WarrantyTicketStatus.REPAIRING.value,
    }
)


class SalesService:
    """Dịch vụ bán lẻ: lập hóa đơn READY_FOR_SALE -> SOLD & kích hoạt bảo hành theo hạng (TR-07)."""

    @staticmethod
    def add_calendar_months(start_date: date, months: int) -> date:
        """Cộng số tháng lịch an toàn với ngày cuối tháng (vd 31/01 + 3 tháng -> 30/04)."""
        zero_based_month = (start_date.month - 1) + months
        target_year = start_date.year + (zero_based_month // 12)
        target_month = (zero_based_month % 12) + 1
        max_day = calendar.monthrange(target_year, target_month)[1]
        return date(target_year, target_month, min(start_date.day, max_day))

    @staticmethod
    def _build_next_invoice_code(session: Session, now_utc: datetime, offset: int = 0) -> str:
        """Sinh mã hóa đơn chuẩn INV-YYYYMMDD-XXXX tăng dần trong ngày."""
        prefix = f"INV-{now_utc.strftime('%Y%m%d')}-"
        latest_code = SalesRepository.get_latest_invoice_code_by_prefix(session, prefix)
        next_sequence = 1
        if latest_code is not None and latest_code.startswith(prefix):
            suffix = latest_code[len(prefix) :]
            if suffix.isdigit():
                next_sequence = int(suffix) + 1
        next_sequence += offset
        return f"{prefix}{next_sequence:04d}"

    @staticmethod
    def _extract_pg_constraint_name(exc: IntegrityError) -> str:
        orig = exc.orig
        diag = getattr(orig, "diag", None)
        return str(getattr(diag, "constraint_name", "") or "").lower()

    @staticmethod
    def _prepare_buyer(
        session: Session,
        payload: SalesInvoiceCreateRequest,
    ) -> tuple[Customer, bool]:
        if payload.buyer_id is not None:
            existing = DeviceRepository.get_customer_by_id(session, payload.buyer_id)
            if existing is None:
                raise NotFoundError(
                    f"Không tìm thấy khách hàng mua lẻ '{payload.buyer_id}'",
                    errors=[
                        {
                            "field": "buyer_id",
                            "message": "Khách hàng tham chiếu không tồn tại",
                            "type": "buyer_not_found",
                        }
                    ],
                )
            if existing.customer_type == CustomerType.SELLER.value:
                existing.customer_type = CustomerType.BOTH.value
            return existing, False

        assert payload.buyer is not None
        new_buyer = Customer(
            customer_id=generate_uuid_str(),
            full_name=payload.buyer.full_name,
            phone_number=payload.buyer.phone_number,
            cccd_number=payload.buyer.cccd_number,
            customer_type=CustomerType.BUYER.value,
            address=payload.buyer.address,
        )
        return new_buyer, True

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

    @classmethod
    def _to_payload(cls, invoice: SalesInvoice) -> SalesInvoicePayload:
        device = invoice.device
        locked_record = cls._resolve_latest_locked_record(device)
        grade = (
            OverallGrade(locked_record.overall_grade)
            if locked_record is not None
            else None
        )
        today = date.today()
        open_ticket_count = sum(
            1 for wt in invoice.warranty_tickets if wt.ticket_status in _OPEN_WARRANTY_STATUSES
        )
        public_trace_url = (
            QRPassportService.build_public_trace_url(device.qr_code)
            if device.qr_code
            else None
        )
        return SalesInvoicePayload(
            invoice_id=invoice.invoice_id,
            invoice_code=invoice.invoice_code,
            device_id=device.device_id,
            receipt_code=device.receipt_code,
            imei_1=device.imei_1,
            imei_2=device.imei_2,
            serial_number=device.serial_number,
            color=device.color,
            device_status=DeviceStatus(device.status),
            device_model=DeviceModelSummaryPayload.model_validate(device.device_model),
            overall_score=locked_record.overall_score if locked_record else None,
            overall_grade=grade,
            final_retail_price=locked_record.final_retail_price if locked_record else None,
            sale_price=invoice.sale_price,
            payment_method=PaymentMethod(invoice.payment_method),
            warranty_months=invoice.warranty_months,
            warranty_start_date=invoice.warranty_start_date,
            warranty_end_date=invoice.warranty_end_date,
            is_within_warranty=today <= invoice.warranty_end_date,
            sold_at=invoice.sold_at,
            salesperson_id=invoice.salesperson_id,
            salesperson_name=invoice.salesperson.full_name if invoice.salesperson else None,
            buyer=build_masked_customer(invoice.buyer),
            qr_code=device.qr_code,
            public_trace_url=public_trace_url,
            open_warranty_ticket_count=open_ticket_count,
        )

    @classmethod
    def create_invoice(
        cls,
        session: Session,
        *,
        payload: SalesInvoiceCreateRequest,
        actor: User,
    ) -> SalesInvoicePayload:
        """Lập hóa đơn bán lẻ nguyên tử: READY_FOR_SALE -> SOLD & kích hoạt bảo hành (TR-07)."""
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

        existing_invoice = SalesRepository.get_invoice_by_device_id(session, device.device_id)
        if existing_invoice is not None or device.status in (
            DeviceStatus.SOLD.value,
            DeviceStatus.IN_WARRANTY.value,
        ):
            code_hint = (
                f" (hóa đơn {existing_invoice.invoice_code})"
                if existing_invoice is not None
                else ""
            )
            session.rollback()
            raise ConflictError(
                f"Thiết bị '{device.receipt_code}' đã được xuất bán lẻ trước đó{code_hint}",
                errors=[
                    {
                        "field": "device_id",
                        "message": "Mỗi thiết bị chỉ được lập duy nhất một hóa đơn bán lẻ (BR-02)",
                        "type": "device_already_sold",
                    }
                ],
            )

        if device.status != DeviceStatus.READY_FOR_SALE.value:
            current_status = device.status
            session.rollback()
            if current_status == DeviceStatus.LOCKED.value:
                detail_msg = (
                    f"Thiết bị '{device.receipt_code}' mới ở trạng thái LOCKED, "
                    "cần xác nhận đã in và dán tem QR sang READY_FOR_SALE trước khi bán"
                )
            else:
                detail_msg = (
                    f"Không thể lập hóa đơn bán lẻ khi thiết bị đang ở trạng thái "
                    f"'{current_status}' (yêu cầu READY_FOR_SALE)"
                )
            raise ConflictError(
                detail_msg,
                errors=[
                    {
                        "field": "status",
                        "message": (
                            f"Chuyển trạng thái từ '{current_status}' sang SOLD "
                            "vi phạm vòng đời BR-02"
                        ),
                        "type": "invalid_device_status_for_sale",
                    }
                ],
            )

        locked_record = DeviceRepository.get_latest_locked_inspection_for_device(
            session,
            device.device_id,
            with_details=False,
        )
        if locked_record is None:
            session.rollback()
            raise ConflictError(
                "Thiết bị chưa có phiếu kiểm định khóa bất biến nên chưa xác định được bảo hành",
                errors=[
                    {
                        "field": "device_id",
                        "message": "Thiếu phiếu kiểm định is_locked=true để tính bảo hành (TR-07)",
                        "type": "missing_locked_inspection",
                    }
                ],
            )

        grade = OverallGrade(locked_record.overall_grade)
        warranty_months = InspectionPricingService.recommended_warranty_months(grade)
        if warranty_months is None:
            session.rollback()
            raise ConflictError(
                f"Thiết bị phân hạng '{grade.value}' không đủ điều kiện xuất bán lẻ và bảo hành",
                errors=[
                    {
                        "field": "overall_grade",
                        "message": "Chỉ thiết bị đạt Hạng A, B hoặc C mới được kích hoạt bảo hành",
                        "type": "invalid_grade_for_sale",
                    }
                ],
            )

        effective_sale_price = payload.sale_price
        if effective_sale_price is None:
            if locked_record.final_retail_price is None:
                session.rollback()
                raise BadRequestError(
                    "Vui lòng nhập giá bán thực tế do phiếu kiểm định chưa có giá bán lẻ niêm yết",
                    errors=[
                        {
                            "field": "sale_price",
                            "message": "Thiếu giá bán lẻ chốt trên hồ sơ thiết bị",
                            "type": "missing_sale_price",
                        }
                    ],
                )
            effective_sale_price = locked_record.final_retail_price.quantize(
                _TWO_DECIMAL_PLACES,
                rounding=ROUND_HALF_UP,
            )

        try:
            buyer, is_new_buyer = cls._prepare_buyer(session, payload)
        except Exception:
            session.rollback()
            raise

        now_utc = datetime.now(UTC)
        warranty_start_date = date.today()
        warranty_end_date = cls.add_calendar_months(warranty_start_date, warranty_months)

        if is_new_buyer:
            DeviceRepository.add_customer(session, buyer)
            session.flush()

        created_invoice_id: str | None = None
        for attempt in range(_MAX_INVOICE_CODE_RETRIES):
            invoice_code = cls._build_next_invoice_code(session, now_utc, offset=attempt)
            invoice_id = generate_uuid_str()
            invoice = SalesInvoice(
                invoice_id=invoice_id,
                invoice_code=invoice_code,
                device_id=device.device_id,
                buyer_id=buyer.customer_id,
                salesperson_id=actor.user_id,
                sale_price=effective_sale_price,
                payment_method=payload.payment_method.value,
                warranty_months=warranty_months,
                warranty_start_date=warranty_start_date,
                warranty_end_date=warranty_end_date,
            )
            audit_log = AuditLog(
                log_id=generate_uuid_str(),
                actor_id=actor.user_id,
                action="SALE_INVOICE_CREATE",
                entity_name="sales_invoices",
                entity_id=invoice_id,
                payload_json={
                    "device_id": device.device_id,
                    "receipt_code": device.receipt_code,
                    "invoice_id": invoice_id,
                    "invoice_code": invoice_code,
                    "buyer_id": buyer.customer_id,
                    "overall_grade": grade.value,
                    "sale_price": str(effective_sale_price),
                    "payment_method": payload.payment_method.value,
                    "warranty_months": warranty_months,
                    "warranty_start_date": warranty_start_date.isoformat(),
                    "warranty_end_date": warranty_end_date.isoformat(),
                    "from_status": DeviceStatus.READY_FOR_SALE.value,
                    "to_status": DeviceStatus.SOLD.value,
                    "note": payload.note,
                },
            )
            try:
                with session.begin_nested():
                    SalesRepository.add_invoice(session, invoice)
                    device.status = DeviceStatus.SOLD.value
                    device.updated_at = func.current_timestamp()
                    DeviceRepository.add_audit_log(session, audit_log)
                    session.flush()
                created_invoice_id = invoice_id
                break
            except IntegrityError as exc:
                constraint = cls._extract_pg_constraint_name(exc)
                error_text = str(exc.orig or exc).lower()
                combined = f"{constraint} {error_text}"
                if "invoice_code" in combined and attempt < _MAX_INVOICE_CODE_RETRIES - 1:
                    continue
                session.rollback()
                if "device_id" in combined:
                    raise ConflictError(
                        f"Thiết bị '{device.receipt_code}' đã được lập hóa đơn bán lẻ trước đó",
                        errors=[
                            {
                                "field": "device_id",
                                "message": "Mỗi thiết bị chỉ có duy nhất một hóa đơn bán lẻ",
                                "type": "device_already_sold",
                            }
                        ],
                    ) from exc
                raise ConflictError(
                    "Xung đột dữ liệu khi lập hóa đơn bán lẻ; vui lòng thử lại",
                    errors=[
                        {
                            "field": "invoice_code",
                            "message": "Không thể cấp mã hóa đơn bán lẻ duy nhất",
                            "type": "invoice_code_conflict",
                        }
                    ],
                ) from exc

        if created_invoice_id is None:
            session.rollback()
            raise ConflictError(
                "Không thể tạo mã hóa đơn bán lẻ duy nhất sau nhiều lần thử",
                errors=[
                    {
                        "field": "invoice_code",
                        "message": "Vui lòng thử lập lại hóa đơn",
                        "type": "invoice_code_conflict",
                    }
                ],
            )

        session.commit()
        loaded = SalesRepository.get_invoice_by_id(session, created_invoice_id)
        assert loaded is not None
        return cls._to_payload(loaded)

    @classmethod
    def list_invoices(
        cls,
        session: Session,
        *,
        search: str | None = None,
        payment_method: PaymentMethod | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> SalesInvoiceListPayload:
        """Lấy danh sách hóa đơn bán lẻ phân trang kèm tổng doanh thu."""
        invoices, total, all_total, total_revenue = SalesRepository.list_invoices(
            session,
            search=search,
            payment_method=payment_method,
            page=page,
            page_size=page_size,
        )
        total_pages = math.ceil(total / page_size) if total > 0 else 0
        return SalesInvoiceListPayload(
            total=total,
            all_total=all_total,
            total_revenue=total_revenue.quantize(_TWO_DECIMAL_PLACES, rounding=ROUND_HALF_UP),
            page=page,
            page_size=page_size,
            total_pages=total_pages,
            items=[cls._to_payload(inv) for inv in invoices],
        )

    @classmethod
    def get_invoice_detail(
        cls,
        session: Session,
        *,
        invoice_id: str,
    ) -> SalesInvoicePayload:
        """Lấy chi tiết một hóa đơn bán lẻ theo invoice_id."""
        invoice = SalesRepository.get_invoice_by_id(session, invoice_id)
        if invoice is None:
            raise NotFoundError(
                f"Không tìm thấy hóa đơn bán lẻ '{invoice_id}'",
                errors=[
                    {
                        "field": "invoice_id",
                        "message": "Hóa đơn bán lẻ không tồn tại",
                        "type": "invoice_not_found",
                    }
                ],
            )
        return cls._to_payload(invoice)
