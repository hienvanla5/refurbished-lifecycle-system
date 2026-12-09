from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from app.models import (
    AuditLog,
    Device,
    InspectionRecord,
    OverallGrade,
    SparePart,
    WarrantyTicket,
    WarrantyTicketStatus,
)

NOTIFICATION_AUDIT_ENTITY = "notifications"
NOTIFICATION_READ_ACTION = "NOTIFICATION_READ"
NOTIFICATION_READ_ALL_ACTION = "NOTIFICATION_READ_ALL"


class NotificationRepository:
    """Repository tổng hợp sự kiện thông báo live từ 14 bảng chuẩn 3NF (0 JOIN bảng PII)."""

    @staticmethod
    def list_rejected_inspections(
        session: Session,
        *,
        limit: int = 50,
    ) -> list[InspectionRecord]:
        """Lấy các phiếu kiểm định bị loại REJECTED (UC02-E2) mới nhất, không JOIN khách hàng."""
        stmt = (
            select(InspectionRecord)
            .options(joinedload(InspectionRecord.device).joinedload(Device.device_model))
            .where(InspectionRecord.overall_grade == OverallGrade.REJECTED.value)
            .order_by(InspectionRecord.created_at.desc(), InspectionRecord.record_id.desc())
            .limit(limit)
        )
        return list(session.scalars(stmt).unique().all())

    @staticmethod
    def list_new_warranty_tickets(
        session: Session,
        *,
        technician_id: str | None = None,
        limit: int = 50,
    ) -> list[WarrantyTicket]:
        """Lấy phiếu bảo hành mới tiếp nhận RECEIVED (UC05), không JOIN thông tin khách mua."""
        stmt = (
            select(WarrantyTicket)
            .options(
                joinedload(WarrantyTicket.device).joinedload(Device.device_model),
                joinedload(WarrantyTicket.technician),
            )
            .where(WarrantyTicket.ticket_status == WarrantyTicketStatus.RECEIVED.value)
        )
        if technician_id is not None:
            stmt = stmt.where(
                or_(
                    WarrantyTicket.technician_id.is_(None),
                    WarrantyTicket.technician_id == technician_id,
                )
            )
        stmt = stmt.order_by(
            WarrantyTicket.created_at.desc(),
            WarrantyTicket.ticket_id.desc(),
        ).limit(limit)
        return list(session.scalars(stmt).unique().all())

    @staticmethod
    def list_low_stock_parts(
        session: Session,
        *,
        limit: int = 50,
    ) -> list[SparePart]:
        """Lấy linh kiện dưới ngưỡng tồn kho tận dụng Partial Index idx_spare_parts_low_stock."""
        stmt = (
            select(SparePart)
            .where(SparePart.stock_quantity <= SparePart.min_stock_threshold)
            .order_by(
                SparePart.stock_quantity.asc(),
                SparePart.updated_at.desc(),
                SparePart.part_code.asc(),
            )
            .limit(limit)
        )
        return list(session.scalars(stmt).all())

    @staticmethod
    def list_user_read_logs(
        session: Session,
        *,
        actor_id: str,
    ) -> list[AuditLog]:
        """Lấy lịch sử đánh dấu đã đọc thông báo của đúng nhân sự hiện hành trên audit_logs."""
        stmt = (
            select(AuditLog)
            .where(
                AuditLog.actor_id == actor_id,
                AuditLog.entity_name == NOTIFICATION_AUDIT_ENTITY,
                AuditLog.action.in_((NOTIFICATION_READ_ACTION, NOTIFICATION_READ_ALL_ACTION)),
            )
            .order_by(AuditLog.created_at.asc(), AuditLog.log_id.asc())
        )
        return list(session.scalars(stmt).all())

    @staticmethod
    def add_audit_log(session: Session, log: AuditLog) -> None:
        session.add(log)
