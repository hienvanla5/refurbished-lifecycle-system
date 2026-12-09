from collections.abc import Sequence
from datetime import UTC, datetime

from app.models import AuditLog, Device, User, UserRole
from app.schemas.device import DeviceTimelineEventPayload
from app.services.privacy import mask_sensitive_tail, sanitize_audit_metadata

_EVENT_SORT_ORDER: dict[str, int] = {
    "DEVICE_RECEIVED": 10,
    "DEVICE_IMAGE_UPLOAD": 20,
    "START_INSPECTION": 30,
    "INSPECTION_START": 30,
    "RELEASE_INSPECTION": 35,
    "INSPECTION_RECORDED": 40,
    "INSPECTION_SUBMIT": 42,
    "GATE1_REJECTED": 45,
    "SELLER_DECISION": 50,
    "APPROVE_PARTS": 55,
    "PART_REPLACED": 60,
    "COMPLETE_REFURBISH": 65,
    "INSPECTION_LOCKED": 70,
    "INSPECTION_LOCK": 72,
    "DEVICE_MARK_READY": 75,
    "MARK_READY": 75,
    "DEVICE_SOLD": 80,
    "WARRANTY_OPENED": 90,
    "WARRANTY_CLOSED": 95,
}

_AUDIT_ACTION_TITLES: dict[str, str] = {
    "DEVICE_IMAGE_UPLOAD": "Tải ảnh thiết bị",
    "START_INSPECTION": "Kỹ thuật viên nhận máy kiểm định",
    "INSPECTION_START": "Kỹ thuật viên nhận máy kiểm định",
    "RELEASE_INSPECTION": "Quản trị viên nhả khóa kiểm định",
    "INSPECTION_SUBMIT": "Ghi nhận phiếu kiểm định BM-02",
    "GATE1_REJECTED": "Cổng 1 tự động hoàn trả thiết bị không đạt chuẩn (REJECTED)",
    "SELLER_DECISION": "Cập nhật quyết định người bán (Cổng 2)",
    "APPROVE_PARTS": "Duyệt xuất kho linh kiện (Cổng 3)",
    "COMPLETE_REFURBISH": "Hoàn tất thay linh kiện & tính lại điểm",
    "INSPECTION_LOCK": "Khóa bất biến & cấp mã QR Passport",
    "DEVICE_MARK_READY": "Xác nhận dán tem QR sẵn sàng bán",
    "MARK_READY": "Xác nhận dán tem QR sẵn sàng bán",
    "SALE_INVOICE_CREATE": "Lập hóa đơn bán lẻ & kích hoạt bảo hành",
    "WARRANTY_TICKET_CREATE": "Tiếp nhận phiếu bảo hành điện tử",
    "WARRANTY_TICKET_UPDATE": "Cập nhật xử lý phiếu bảo hành",
}


def _normalize_sort_dt(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value
    return value.astimezone(UTC).replace(tzinfo=None)


def _actor_fields(
    actor: User | None,
    fallback_actor_id: str | None,
) -> tuple[str | None, str | None, UserRole | None]:
    if actor is None:
        return fallback_actor_id, None, None
    return actor.user_id, actor.full_name, UserRole(actor.role)


def _make_event(
    *,
    event_type: str,
    source_table: str,
    source_id: str,
    title: str,
    description: str,
    occurred_at: datetime,
    actor: User | None = None,
    fallback_actor_id: str | None = None,
    metadata: dict | None = None,
) -> DeviceTimelineEventPayload:
    actor_id, actor_name, actor_role = _actor_fields(actor, fallback_actor_id)
    return DeviceTimelineEventPayload(
        event_id=f"{source_table}:{source_id}:{event_type}",
        event_type=event_type,
        source_table=source_table,
        source_id=source_id,
        title=title,
        description=description,
        actor_id=actor_id,
        actor_name=actor_name,
        actor_role=actor_role,
        occurred_at=occurred_at,
        metadata=metadata,
    )


class LifecycleTimelineService:
    """Tổng hợp dòng thời gian vòng đời thiết bị từ 6 bảng nghiệp vụ & audit_logs."""

    @classmethod
    def build_timeline(
        cls,
        device: Device,
        audit_logs: Sequence[AuditLog],
        *,
        hide_unit_cost: bool = False,
    ) -> list[DeviceTimelineEventPayload]:
        """Dựng danh sách sự kiện theo thứ tự thời gian từ DB records và audit_logs."""
        events: list[DeviceTimelineEventPayload] = []

        # Tránh lặp đôi sự kiện DEVICE_RECEIVED từ cả `devices` và `audit_logs`.
        intake_audit_id = next(
            (
                log.log_id
                for log in audit_logs
                if log.action == "DEVICE_RECEIVE"
                and log.entity_name == "devices"
                and log.entity_id == device.device_id
            ),
            None,
        )
        intake_metadata: dict[str, object] = {
            "receipt_code": device.receipt_code,
            "imei_1": device.imei_1,
            "model_id": device.model_id,
        }
        if intake_audit_id is not None:
            intake_metadata["audit_log_id"] = intake_audit_id

        receiver_name = device.receiver.full_name if device.receiver else device.received_by
        seller_name = device.seller.full_name if device.seller else device.seller_id
        events.append(
            _make_event(
                event_type="DEVICE_RECEIVED",
                source_table="devices",
                source_id=device.device_id,
                title=f"Tiếp nhận thiết bị BM-01 ({device.receipt_code})",
                description=(
                    f"Nhân viên {receiver_name} tiếp nhận máy IMEI {device.imei_1} "
                    f"từ người bán {seller_name}"
                ),
                occurred_at=device.created_at,
                actor=device.receiver,
                fallback_actor_id=device.received_by,
                metadata=intake_metadata,
            )
        )

        cls._append_inspection_events(events, device)
        cls._append_replacement_events(events, device, hide_unit_cost=hide_unit_cost)
        cls._append_sales_event(events, device)
        cls._append_warranty_events(events, device)
        cls._append_audit_events(events, device, audit_logs)

        events.sort(
            key=lambda item: (
                _normalize_sort_dt(item.occurred_at),
                _EVENT_SORT_ORDER.get(item.event_type, 50),
                item.event_id,
            )
        )
        return events

    @staticmethod
    def _append_inspection_events(
        events: list[DeviceTimelineEventPayload],
        device: Device,
    ) -> None:
        sorted_records = sorted(
            device.inspection_records,
            key=lambda rec: (_normalize_sort_dt(rec.created_at), rec.record_id),
        )
        for rec in sorted_records:
            tech_name = rec.technician.full_name if rec.technician else rec.technician_id
            agreed_note = ""
            if rec.seller_agreed is True:
                agreed_note = " • Người bán đồng ý định giá"
            elif rec.seller_agreed is False:
                agreed_note = " • Người bán từ chối định giá"

            events.append(
                _make_event(
                    event_type="INSPECTION_RECORDED",
                    source_table="inspection_records",
                    source_id=rec.record_id,
                    title=f"Kiểm định BM-02 — Hạng {rec.overall_grade} ({rec.overall_score}/100)",
                    description=(
                        f"Kỹ thuật viên {tech_name} hoàn tất phiếu kiểm định; "
                        f"chi phí linh kiện dự kiến {rec.total_replacement_cost}, "
                        f"giá đề xuất {rec.suggested_price}{agreed_note}"
                    ),
                    occurred_at=rec.created_at,
                    actor=rec.technician,
                    fallback_actor_id=rec.technician_id,
                    metadata={
                        "overall_score": rec.overall_score,
                        "overall_grade": rec.overall_grade,
                        "total_replacement_cost": str(rec.total_replacement_cost),
                        "suggested_price": (
                            str(rec.suggested_price) if rec.suggested_price is not None else None
                        ),
                        "seller_agreed": rec.seller_agreed,
                        "is_locked": rec.is_locked,
                    },
                )
            )
            if rec.is_locked and rec.locked_at is not None:
                events.append(
                    _make_event(
                        event_type="INSPECTION_LOCKED",
                        source_table="inspection_records",
                        source_id=rec.record_id,
                        title="Khóa bất biến phiếu kiểm định & cấp QR Passport",
                        description=(
                            f"Phiếu kiểm định đã được khóa bất biến (BR-04); "
                            f"giá bán lẻ chốt: {rec.final_retail_price}"
                        ),
                        occurred_at=rec.locked_at,
                        actor=rec.approver,
                        fallback_actor_id=rec.approved_by,
                        metadata={
                            "final_retail_price": (
                                str(rec.final_retail_price)
                                if rec.final_retail_price is not None
                                else None
                            ),
                            "qr_code": device.qr_code,
                        },
                    )
                )

    @staticmethod
    def _append_replacement_events(
        events: list[DeviceTimelineEventPayload],
        device: Device,
        *,
        hide_unit_cost: bool = False,
    ) -> None:
        sorted_replacements = sorted(
            device.replacement_histories,
            key=lambda rep: (_normalize_sort_dt(rep.replaced_at), rep.replacement_id),
        )
        for rep in sorted_replacements:
            part_code = rep.spare_part.part_code if rep.spare_part else rep.part_id
            part_name = rep.spare_part.part_name if rep.spare_part else rep.part_id
            actor = rep.replacer or rep.approver
            fallback_actor_id = rep.replaced_by or rep.approved_by
            stage_text = "Đã hoàn tất thay thế" if rep.replaced_by else "Đã duyệt xuất kho"
            if hide_unit_cost:
                description = f"{part_name} (SL: {rep.quantity}) • {stage_text}"
                metadata: dict[str, object] = {
                    "part_id": rep.part_id,
                    "part_code": part_code,
                    "criteria_id": rep.criteria_id,
                    "quantity": rep.quantity,
                }
            else:
                description = (
                    f"{part_name} (SL: {rep.quantity}, đơn giá: {rep.unit_cost_snapshot}) "
                    f"• {stage_text}"
                )
                metadata = {
                    "part_id": rep.part_id,
                    "part_code": part_code,
                    "criteria_id": rep.criteria_id,
                    "quantity": rep.quantity,
                    "unit_cost_snapshot": str(rep.unit_cost_snapshot),
                }

            events.append(
                _make_event(
                    event_type="PART_REPLACED",
                    source_table="replacement_history",
                    source_id=rep.replacement_id,
                    title=f"Thay thế linh kiện {part_code}",
                    description=description,
                    occurred_at=rep.replaced_at,
                    actor=actor,
                    fallback_actor_id=fallback_actor_id,
                    metadata=metadata,
                )
            )

    @staticmethod
    def _append_sales_event(
        events: list[DeviceTimelineEventPayload],
        device: Device,
    ) -> None:
        invoice = device.sales_invoice
        if invoice is None:
            return

        masked_buyer_phone = (
            mask_sensitive_tail(invoice.buyer.phone_number) if invoice.buyer else None
        )
        buyer_name = invoice.buyer.full_name if invoice.buyer else invoice.buyer_id
        events.append(
            _make_event(
                event_type="DEVICE_SOLD",
                source_table="sales_invoices",
                source_id=invoice.invoice_id,
                title=f"Xuất hóa đơn bán lẻ ({invoice.invoice_code})",
                description=(
                    f"Bán cho khách {buyer_name} ({masked_buyer_phone or '****'}) "
                    f"giá {invoice.sale_price}; bảo hành {invoice.warranty_months} tháng"
                ),
                occurred_at=invoice.sold_at,
                actor=invoice.salesperson,
                fallback_actor_id=invoice.salesperson_id,
                metadata={
                    "invoice_code": invoice.invoice_code,
                    "sale_price": str(invoice.sale_price),
                    "payment_method": invoice.payment_method,
                    "warranty_months": invoice.warranty_months,
                    "warranty_start_date": invoice.warranty_start_date.isoformat(),
                    "warranty_end_date": invoice.warranty_end_date.isoformat(),
                    "buyer_customer_id": invoice.buyer_id,
                    "masked_buyer_phone": masked_buyer_phone,
                },
            )
        )

    @staticmethod
    def _append_warranty_events(
        events: list[DeviceTimelineEventPayload],
        device: Device,
    ) -> None:
        sorted_tickets = sorted(
            device.warranty_tickets,
            key=lambda wt: (_normalize_sort_dt(wt.created_at), wt.ticket_id),
        )
        for ticket in sorted_tickets:
            events.append(
                _make_event(
                    event_type="WARRANTY_OPENED",
                    source_table="warranty_tickets",
                    source_id=ticket.ticket_id,
                    title=f"Tiếp nhận bảo hành ({ticket.ticket_code})",
                    description=(
                        f"Trạng thái: {ticket.ticket_status} • "
                        f"Mô tả lỗi: {ticket.issue_description}"
                    ),
                    occurred_at=ticket.created_at,
                    actor=ticket.receiver,
                    fallback_actor_id=ticket.received_by,
                    metadata={
                        "ticket_code": ticket.ticket_code,
                        "ticket_status": ticket.ticket_status,
                    },
                )
            )
            if ticket.closed_at is not None:
                events.append(
                    _make_event(
                        event_type="WARRANTY_CLOSED",
                        source_table="warranty_tickets",
                        source_id=ticket.ticket_id,
                        title=(
                            f"Đóng phiếu bảo hành ({ticket.ticket_code} — {ticket.ticket_status})"
                        ),
                        description=(
                            ticket.resolution_note
                            or f"Hoàn tất xử lý phiếu bảo hành {ticket.ticket_code}"
                        ),
                        occurred_at=ticket.closed_at,
                        actor=ticket.technician or ticket.receiver,
                        fallback_actor_id=ticket.technician_id or ticket.received_by,
                        metadata={
                            "ticket_code": ticket.ticket_code,
                            "ticket_status": ticket.ticket_status,
                        },
                    )
                )

    @staticmethod
    def _append_audit_events(
        events: list[DeviceTimelineEventPayload],
        device: Device,
        audit_logs: Sequence[AuditLog],
    ) -> None:
        ticket_ids = {ticket.ticket_id for ticket in device.warranty_tickets}
        closed_ticket_ids = {
            ticket.ticket_id for ticket in device.warranty_tickets if ticket.closed_at is not None
        }
        for log in audit_logs:
            if (
                log.action == "DEVICE_RECEIVE"
                and log.entity_name == "devices"
                and log.entity_id == device.device_id
            ):
                continue
            if (
                log.action == "SALE_INVOICE_CREATE"
                and device.sales_invoice is not None
                and log.entity_name == "sales_invoices"
                and log.entity_id == device.sales_invoice.invoice_id
            ):
                continue
            if (
                log.action == "WARRANTY_TICKET_CREATE"
                and log.entity_name == "warranty_tickets"
                and log.entity_id in ticket_ids
            ):
                continue
            if (
                log.action == "WARRANTY_TICKET_UPDATE"
                and log.entity_name == "warranty_tickets"
                and log.entity_id in closed_ticket_ids
                and isinstance(log.payload_json, dict)
                and log.payload_json.get("to_status") in ("COMPLETED", "REJECTED")
            ):
                continue

            payload = sanitize_audit_metadata(log.payload_json)
            if log.action == "DEVICE_IMAGE_UPLOAD" and payload:
                img_type = payload.get("image_type", "")
                title = f"Tải ảnh thiết bị ({img_type})"
                description = f"Lưu ảnh {img_type} vào hệ thống ({payload.get('image_url', '')})"
            elif log.action == "RELEASE_INSPECTION" and payload:
                title = _AUDIT_ACTION_TITLES["RELEASE_INSPECTION"]
                actor_label = log.actor.full_name if log.actor else log.actor_id
                previous_holder = payload.get("previous_holder_name")
                reason = payload.get("reason")
                holder_part = f" từ {previous_holder}" if previous_holder else ""
                reason_part = f": {reason}" if reason else ""
                description = (
                    f"{actor_label} nhả khóa kiểm định{holder_part} "
                    f"và trả thiết bị về hàng đợi{reason_part}"
                )
            elif log.action == "WARRANTY_TICKET_UPDATE" and payload:
                ticket_code = payload.get("ticket_code", "")
                to_status = payload.get("to_status", "")
                title = f"Cập nhật phiếu bảo hành ({ticket_code} — {to_status})".strip()
                actor_label = log.actor.full_name if log.actor else log.actor_id
                note = payload.get("resolution_note")
                description = (
                    f"{actor_label} chuyển trạng thái bảo hành sang {to_status}"
                    + (f": {note}" if note else "")
                )
            else:
                title = _AUDIT_ACTION_TITLES.get(
                    log.action, f"Nhật ký thao tác: {log.action}"
                )
                actor_label = log.actor.full_name if log.actor else log.actor_id
                description = f"{actor_label} thực hiện {log.action} trên {log.entity_name}"

            events.append(
                _make_event(
                    event_type=log.action,
                    source_table="audit_logs",
                    source_id=log.log_id,
                    title=title,
                    description=description,
                    occurred_at=log.created_at,
                    actor=log.actor,
                    fallback_actor_id=log.actor_id,
                    metadata=payload,
                )
            )
