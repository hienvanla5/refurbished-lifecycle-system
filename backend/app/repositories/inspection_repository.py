from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models import (
    AuditLog,
    Device,
    InspectionCriterion,
    InspectionDetail,
    InspectionRecord,
    SparePart,
)


class InspectionRepository:
    """Repository SQLAlchemy cho phiếu kiểm định BM-02 và 25 hạng mục chi tiết."""

    @staticmethod
    def list_all_criteria(session: Session) -> list[InspectionCriterion]:
        """Lấy toàn bộ danh mục tiêu chí BM-02 sắp xếp theo display_order."""
        stmt = select(InspectionCriterion).order_by(
            InspectionCriterion.display_order.asc(),
            InspectionCriterion.criteria_id.asc(),
        )
        return list(session.scalars(stmt).all())

    @staticmethod
    def get_spare_parts_by_ids(session: Session, part_ids: list[str]) -> dict[str, SparePart]:
        if not part_ids:
            return {}
        stmt = select(SparePart).where(SparePart.part_id.in_(part_ids))
        parts = session.scalars(stmt).all()
        return {part.part_id: part for part in parts}

    @staticmethod
    def get_record_for_update(session: Session, record_id: str) -> InspectionRecord | None:
        """Khóa hàng phiếu kiểm định bằng SELECT ... FOR UPDATE để cập nhật trạng thái an toàn."""
        stmt = (
            select(InspectionRecord)
            .where(InspectionRecord.record_id == record_id)
            .with_for_update(of=InspectionRecord)
        )
        return session.scalar(stmt)

    @staticmethod
    def get_record_by_id_with_details(
        session: Session,
        record_id: str,
    ) -> InspectionRecord | None:
        """Tải đầy đủ phiếu kiểm định, thiết bị, người thực hiện và 25 chi tiết + linh kiện."""
        stmt = (
            select(InspectionRecord)
            .options(
                joinedload(InspectionRecord.device).joinedload(Device.device_model),
                joinedload(InspectionRecord.technician),
                joinedload(InspectionRecord.approver),
                selectinload(InspectionRecord.details).joinedload(InspectionDetail.criterion),
                selectinload(InspectionRecord.details).joinedload(InspectionDetail.suggested_part),
                selectinload(InspectionRecord.replacement_histories),
            )
            .where(InspectionRecord.record_id == record_id)
        )
        return session.scalars(stmt).unique().one_or_none()

    @staticmethod
    def get_record_by_client_offline_id(
        session: Session,
        client_offline_id: str,
    ) -> InspectionRecord | None:
        """Tìm phiếu kiểm định đã lưu theo khóa idempotent ngoại tuyến TR-03."""
        stmt = (
            select(InspectionRecord)
            .options(
                joinedload(InspectionRecord.device).joinedload(Device.device_model),
                joinedload(InspectionRecord.technician),
                joinedload(InspectionRecord.approver),
                selectinload(InspectionRecord.details).joinedload(InspectionDetail.criterion),
                selectinload(InspectionRecord.details).joinedload(InspectionDetail.suggested_part),
                selectinload(InspectionRecord.replacement_histories),
            )
            .where(InspectionRecord.client_offline_id == client_offline_id)
        )
        return session.scalars(stmt).unique().one_or_none()

    @staticmethod
    def get_latest_record_by_device_id(
        session: Session,
        device_id: str,
    ) -> InspectionRecord | None:
        """Kiểm tra thiết bị đã có phiếu kiểm định nộp trước đó hay chưa."""
        stmt = (
            select(InspectionRecord)
            .where(InspectionRecord.device_id == device_id)
            .order_by(InspectionRecord.created_at.desc(), InspectionRecord.record_id.desc())
            .limit(1)
        )
        return session.scalar(stmt)

    @staticmethod
    def count_fail_replace_details(session: Session, record_id: str) -> int:
        """Đếm số hạng mục FAIL_REPLACE cần thay thế linh kiện trong phiếu kiểm định."""
        stmt = (
            select(func.count())
            .select_from(InspectionDetail)
            .where(
                InspectionDetail.record_id == record_id,
                InspectionDetail.result_status == "FAIL_REPLACE",
            )
        )
        return int(session.scalar(stmt) or 0)

    @staticmethod
    def add_record(session: Session, record: InspectionRecord) -> InspectionRecord:
        session.add(record)
        return record

    @staticmethod
    def add_details(session: Session, details: list[InspectionDetail]) -> list[InspectionDetail]:
        session.add_all(details)
        return details

    @staticmethod
    def add_audit_log(session: Session, audit_log: AuditLog) -> AuditLog:
        session.add(audit_log)
        return audit_log
