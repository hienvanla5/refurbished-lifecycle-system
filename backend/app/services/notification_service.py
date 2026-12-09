from dataclasses import dataclass
from datetime import datetime

from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models import AuditLog, User, UserRole
from app.repositories.notification_repository import (
    NOTIFICATION_AUDIT_ENTITY,
    NOTIFICATION_READ_ACTION,
    NOTIFICATION_READ_ALL_ACTION,
    NotificationRepository,
)
from app.schemas.notification import (
    NotificationItemPayload,
    NotificationListPayload,
    NotificationReadRequest,
    NotificationReadResultPayload,
    NotificationSeverity,
    NotificationType,
)

SEVERITY_SORT_RANK: dict[NotificationSeverity, int] = {
    NotificationSeverity.CRITICAL: 0,
    NotificationSeverity.WARNING: 1,
    NotificationSeverity.INFO: 2,
}


@dataclass(frozen=True)
class _CandidateNotification:
    item: NotificationItemPayload
    stock_quantity: int | None = None


@dataclass
class _UserReadState:
    individual_reads: dict[str, tuple[datetime, int | None]]
    latest_read_all_at: datetime | None
    read_all_ids: set[str]
    read_all_part_stocks: dict[str, int]


def _format_model_label(brand: str, model_name: str, storage_capacity: str) -> str:
    clean_brand = brand.strip()
    clean_model = model_name.strip()
    clean_storage = storage_capacity.strip()
    if clean_brand and clean_model.lower().startswith(clean_brand.lower()):
        base = clean_model
    else:
        base = f"{clean_brand} {clean_model}".strip()
    return f"{base} {clean_storage}".strip()


def _truncate_snippet(raw_text: str | None, max_len: int = 88) -> str:
    if not raw_text:
        return ""
    compact = " ".join(raw_text.split())
    if len(compact) <= max_len:
        return compact
    return f"{compact[: max_len - 1].rstrip()}…"


class NotificationService:
    """Service tổng hợp thông báo nội bộ thời gian thực & lưu trạng thái đã đọc trên audit_logs."""

    @staticmethod
    def _extract_read_state(logs: list[AuditLog]) -> _UserReadState:
        individual_reads: dict[str, tuple[datetime, int | None]] = {}
        latest_read_all_at: datetime | None = None
        read_all_ids: set[str] = set()
        read_all_part_stocks: dict[str, int] = {}

        for log in logs:
            payload = log.payload_json if isinstance(log.payload_json, dict) else {}
            if log.action == NOTIFICATION_READ_ACTION:
                raw_nid = payload.get("notification_id")
                if isinstance(raw_nid, str) and raw_nid.strip():
                    raw_stock = payload.get("stock_quantity")
                    stock_val = int(raw_stock) if isinstance(raw_stock, int) else None
                    individual_reads[raw_nid.strip()] = (log.created_at, stock_val)
            elif log.action == NOTIFICATION_READ_ALL_ACTION:
                if latest_read_all_at is None or log.created_at >= latest_read_all_at:
                    latest_read_all_at = log.created_at
                raw_ids = payload.get("notification_ids")
                if isinstance(raw_ids, list):
                    for entry in raw_ids:
                        if isinstance(entry, str) and entry.strip():
                            read_all_ids.add(entry.strip())
                raw_stocks = payload.get("part_stocks")
                if isinstance(raw_stocks, dict):
                    for key, value in raw_stocks.items():
                        if isinstance(key, str) and isinstance(value, int):
                            read_all_part_stocks[key] = value

        return _UserReadState(
            individual_reads=individual_reads,
            latest_read_all_at=latest_read_all_at,
            read_all_ids=read_all_ids,
            read_all_part_stocks=read_all_part_stocks,
        )

    @staticmethod
    def _resolve_read_status(
        *,
        notification_id: str,
        notification_type: NotificationType,
        event_created_at: datetime,
        stock_quantity: int | None,
        read_state: _UserReadState,
    ) -> tuple[bool, datetime | None]:
        individual = read_state.individual_reads.get(notification_id)
        if notification_type == NotificationType.PART_LOW_STOCK:
            if individual is not None:
                ind_at, ind_stock = individual
                if ind_stock is None or ind_stock == stock_quantity:
                    return True, ind_at
            if read_state.latest_read_all_at is not None:
                if notification_id in read_state.read_all_part_stocks:
                    if read_state.read_all_part_stocks[notification_id] == stock_quantity:
                        return True, read_state.latest_read_all_at
                elif event_created_at <= read_state.latest_read_all_at:
                    return True, read_state.latest_read_all_at
            return False, None

        if individual is not None:
            return True, individual[0]
        if read_state.latest_read_all_at is not None and (
            notification_id in read_state.read_all_ids
            or event_created_at <= read_state.latest_read_all_at
        ):
            return True, read_state.latest_read_all_at
        return False, None

    @classmethod
    def _collect_visible_candidates(
        cls,
        session: Session,
        *,
        actor: User,
    ) -> list[_CandidateNotification]:
        role = UserRole(actor.role)
        read_logs = NotificationRepository.list_user_read_logs(session, actor_id=actor.user_id)
        read_state = cls._extract_read_state(read_logs)

        candidates: list[_CandidateNotification] = []

        if role in (UserRole.ADMIN, UserRole.SALESPERSON):
            rejected_records = NotificationRepository.list_rejected_inspections(session)
            for record in rejected_records:
                device = record.device
                model = device.device_model if device is not None else None
                model_label = (
                    _format_model_label(model.brand, model.model_name, model.storage_capacity)
                    if model is not None
                    else "Thiết bị kiểm định"
                )
                receipt_code = device.receipt_code if device is not None else record.record_id[:8]
                notification_id = f"rejected:{record.record_id}"
                is_read, read_at = cls._resolve_read_status(
                    notification_id=notification_id,
                    notification_type=NotificationType.INSPECTION_REJECTED,
                    event_created_at=record.created_at,
                    stock_quantity=None,
                    read_state=read_state,
                )
                candidates.append(
                    _CandidateNotification(
                        item=NotificationItemPayload(
                            notification_id=notification_id,
                            notification_type=NotificationType.INSPECTION_REJECTED,
                            severity=NotificationSeverity.CRITICAL,
                            title=f"Máy không đạt chuẩn — {receipt_code}",
                            message=(
                                f"{model_label} đạt {record.overall_score}/100 điểm, "
                                "cần liên hệ hoàn trả cho người bán."
                            ),
                            reference_id=record.record_id,
                            reference_code=receipt_code,
                            target_url=f"/admin/devices/{record.device_id}",
                            is_read=is_read,
                            read_at=read_at,
                            created_at=record.created_at,
                        )
                    )
                )

        technician_filter = actor.user_id if role == UserRole.TECHNICIAN else None
        warranty_tickets = NotificationRepository.list_new_warranty_tickets(
            session,
            technician_id=technician_filter,
        )
        for ticket in warranty_tickets:
            device = ticket.device
            model = device.device_model if device is not None else None
            model_label = (
                _format_model_label(model.brand, model.model_name, model.storage_capacity)
                if model is not None
                else "Thiết bị bảo hành"
            )
            issue_snippet = _truncate_snippet(ticket.issue_description)
            if ticket.technician is not None:
                assignee_text = f"Phụ trách: {ticket.technician.full_name}"
            else:
                assignee_text = "Chưa phân công kỹ thuật viên"
            message_parts = [model_label, assignee_text]
            if issue_snippet:
                message_parts.append(issue_snippet)

            notification_id = f"warranty:{ticket.ticket_id}"
            is_read, read_at = cls._resolve_read_status(
                notification_id=notification_id,
                notification_type=NotificationType.WARRANTY_NEW,
                event_created_at=ticket.created_at,
                stock_quantity=None,
                read_state=read_state,
            )
            candidates.append(
                _CandidateNotification(
                    item=NotificationItemPayload(
                        notification_id=notification_id,
                        notification_type=NotificationType.WARRANTY_NEW,
                        severity=NotificationSeverity.INFO,
                        title=f"Phiếu bảo hành mới — {ticket.ticket_code}",
                        message=" · ".join(message_parts),
                        reference_id=ticket.ticket_id,
                        reference_code=ticket.ticket_code,
                        target_url=f"/admin/warranties?q={ticket.ticket_code}",
                        is_read=is_read,
                        read_at=read_at,
                        created_at=ticket.created_at,
                    )
                )
            )

        if role == UserRole.ADMIN:
            low_stock_parts = NotificationRepository.list_low_stock_parts(session)
            for part in low_stock_parts:
                is_out = part.stock_quantity == 0
                notification_id = f"low-stock:{part.part_id}"
                is_read, read_at = cls._resolve_read_status(
                    notification_id=notification_id,
                    notification_type=NotificationType.PART_LOW_STOCK,
                    event_created_at=part.updated_at,
                    stock_quantity=part.stock_quantity,
                    read_state=read_state,
                )
                if is_out:
                    title = f"Hết hàng linh kiện — {part.part_name}"
                    detail_msg = (
                        f"Mã {part.part_code} đã hết tồn kho (0 / ngưỡng "
                        f"{part.min_stock_threshold}), cần nhập bổ sung."
                    )
                    severity = NotificationSeverity.CRITICAL
                    stock_param = "out"
                else:
                    title = f"Sắp hết linh kiện — {part.part_name}"
                    detail_msg = (
                        f"Mã {part.part_code} còn {part.stock_quantity} "
                        f"(ngưỡng tối thiểu {part.min_stock_threshold})."
                    )
                    severity = NotificationSeverity.WARNING
                    stock_param = "low"

                candidates.append(
                    _CandidateNotification(
                        item=NotificationItemPayload(
                            notification_id=notification_id,
                            notification_type=NotificationType.PART_LOW_STOCK,
                            severity=severity,
                            title=title,
                            message=detail_msg,
                            reference_id=part.part_id,
                            reference_code=part.part_code,
                            target_url=f"/admin/parts?stock={stock_param}&q={part.part_code}",
                            is_read=is_read,
                            read_at=read_at,
                            created_at=part.updated_at,
                        ),
                        stock_quantity=part.stock_quantity,
                    )
                )

        candidates.sort(
            key=lambda entry: (
                entry.item.created_at,
                -SEVERITY_SORT_RANK[entry.item.severity],
                entry.item.notification_id,
            ),
            reverse=True,
        )
        return candidates

    @classmethod
    def list_notifications(
        cls,
        session: Session,
        *,
        actor: User,
        unread_only: bool = False,
        notification_type: NotificationType | None = None,
        limit: int = 20,
    ) -> NotificationListPayload:
        """Trả danh sách thông báo nội bộ theo vai trò hiện hành kèm tổng số chưa đọc."""
        candidates = cls._collect_visible_candidates(session, actor=actor)
        all_items = [entry.item for entry in candidates]

        unread_count = sum(1 for item in all_items if not item.is_read)
        by_type_counts = {member.value: 0 for member in NotificationType}
        for item in all_items:
            by_type_counts[item.notification_type.value] += 1

        filtered = all_items
        if notification_type is not None:
            filtered = [item for item in filtered if item.notification_type == notification_type]
        if unread_only:
            filtered = [item for item in filtered if not item.is_read]

        return NotificationListPayload(
            unread_count=unread_count,
            total=len(filtered),
            by_type_counts=by_type_counts,
            items=filtered[:limit],
        )

    @classmethod
    def mark_notifications_read(
        cls,
        session: Session,
        *,
        actor: User,
        payload: NotificationReadRequest,
    ) -> NotificationReadResultPayload:
        """Đánh dấu đã đọc một hoặc tất cả thông báo bằng cách ghi AuditLog bền vững."""
        candidates = cls._collect_visible_candidates(session, actor=actor)
        unread_candidates = [entry for entry in candidates if not entry.item.is_read]

        if payload.mark_all:
            if not unread_candidates:
                return NotificationReadResultPayload(
                    marked_count=0,
                    unread_count=0,
                    marked_notification_id=None,
                    mark_all=True,
                )

            part_stocks = {
                entry.item.notification_id: entry.stock_quantity
                for entry in unread_candidates
                if entry.item.notification_type == NotificationType.PART_LOW_STOCK
                and entry.stock_quantity is not None
            }
            audit_payload = {
                "marked_count": len(unread_candidates),
                "notification_ids": [entry.item.notification_id for entry in unread_candidates],
            }
            if part_stocks:
                audit_payload["part_stocks"] = part_stocks

            NotificationRepository.add_audit_log(
                session,
                AuditLog(
                    actor_id=actor.user_id,
                    action=NOTIFICATION_READ_ALL_ACTION,
                    entity_name=NOTIFICATION_AUDIT_ENTITY,
                    entity_id=actor.user_id,
                    payload_json=audit_payload,
                ),
            )
            session.commit()
            return NotificationReadResultPayload(
                marked_count=len(unread_candidates),
                unread_count=0,
                marked_notification_id=None,
                mark_all=True,
            )

        target_id = payload.notification_id
        assert target_id is not None
        matched = next(
            (entry for entry in candidates if entry.item.notification_id == target_id),
            None,
        )
        if matched is None:
            raise NotFoundError(
                "Không tìm thấy thông báo phù hợp hoặc bạn không có quyền xem thông báo này",
                errors=[
                    {
                        "field": "notification_id",
                        "message": "Thông báo không tồn tại trong phạm vi quyền của tài khoản",
                        "type": "notification_not_found",
                    }
                ],
            )

        current_unread = len(unread_candidates)
        if matched.item.is_read:
            return NotificationReadResultPayload(
                marked_count=0,
                unread_count=current_unread,
                marked_notification_id=matched.item.notification_id,
                mark_all=False,
            )

        audit_payload = {
            "notification_id": matched.item.notification_id,
            "notification_type": matched.item.notification_type.value,
            "reference_code": matched.item.reference_code,
            "title": matched.item.title,
        }
        if (
            matched.item.notification_type == NotificationType.PART_LOW_STOCK
            and matched.stock_quantity is not None
        ):
            audit_payload["stock_quantity"] = matched.stock_quantity

        NotificationRepository.add_audit_log(
            session,
            AuditLog(
                actor_id=actor.user_id,
                action=NOTIFICATION_READ_ACTION,
                entity_name=NOTIFICATION_AUDIT_ENTITY,
                entity_id=matched.item.reference_id,
                payload_json=audit_payload,
            ),
        )
        session.commit()
        return NotificationReadResultPayload(
            marked_count=1,
            unread_count=max(0, current_unread - 1),
            marked_notification_id=matched.item.notification_id,
            mark_all=False,
        )
